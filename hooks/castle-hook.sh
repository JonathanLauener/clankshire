#!/bin/sh
# Herdr Castle hook for Claude Code (Spec 03 section 5): publishes what the agent is doing as terminal labels
# castle.act, castle.tool and castle.last. Registered for PreToolUse, UserPromptSubmit, Stop and SessionEnd.
# Runs on every tool call of every agent, so it must stay fast, silent and harmless:
#   - one jq process reads stdin and returns all fields; its cost does not grow with the length of a reply,
#   - labels are written only when the class changes, by a background writer that the hook never waits for,
#   - it never prints and always exits 0, whatever the input or the environment.
# Locations (tests redirect both): CASTLE_STATE_DIR holds events.jsonl, XDG_RUNTIME_DIR the wanted label state.
[ -n "${HC_TERMINAL_ID:-}" ] || exit 0
command -v jq >/dev/null 2>&1 || exit 0
# With stdin closed, the command substitution below would get fd 0 and jq would wait for its own output.
{ true 3<&0; } 2>/dev/null || exit 0
# Silence everything for good. A redirected { } block would not do: bash keeps copies of the old stdout and
# stderr, and the background writer below would inherit them, so Claude would wait for it.
exec >/dev/null 2>&1
# Fields joined by \037: a tab would merge empty fields when read back. Every field except the reply text is
# reduced to [A-Za-z0-9_.:-], so it is safe in file names and in the hand-written JSON line below. The reply
# text loses control characters and runs of white space, then it is cut to 300 code points (Spec 03 section 3).
# gsub costs grow with the square of its matches, so only a prefix of the reply goes through it; the prefix
# grows until it gives 300 code points or covers the whole reply, which yields the same text as the whole.
us=$(printf '\037')
fields=$(jq -r --arg term "$HC_TERMINAL_ID" --arg hcs "${HC_SESSION:-default}" '
  def id: tostring | .[0:200] | gsub("[^A-Za-z0-9_.:-]"; "_") | if . == "." or . == ".." then "_" else . end;
  def cmd: if (.tool_input | type) == "object" and (.tool_input.command | type) == "string"
           then .tool_input.command else "" end;
  def flat: gsub("[\\s\u0000-\u001f\u007f]+"; " ");
  def head300: . as $s | def go($k): ($s[0:$k] | flat) as $f
    | if ($f | length) >= 300 or $k >= ($s | length) then $f[0:300] else go($k * 4) end; go(600);
  [ (.hook_event_name // "" | id),
    (.tool_name // "" | id),
    (if .tool_name == "Bash" and (cmd | test("\\b(pytest|unittest|node --test|npm (run )?test|pnpm test|yarn test|vitest|jest|cargo test|go test|make (test|check)|ctest|phpunit|rspec|tox)\\b"))
     then "1" else "0" end),
    (.session_id // "" | id),
    (.agent_id // "" | id),
    (if (.background_tasks | type) == "array" then (.background_tasks | length) else 0 end | tostring),
    ($term | id),
    ($hcs | id),
    (now * 1000 | floor | tostring),
    (if .hook_event_name == "Stop" then (.last_assistant_message // "" | tostring | head300) else "" end)
  ] | join("\u001f")' 2>/dev/null) || exit 0
[ -n "$fields" ] || exit 0
IFS=$us read -r event tool istest session agent bg term hcs ts text <<EOF
$fields
EOF

act=
kind=
case $event in
  PreToolUse)
    kind=tool
    case $tool in
      ToolSearch) exit 0 ;;  # loading tool schemas is no activity, also in a sub-agent: no label, no event line
      Edit|Write|MultiEdit|NotebookEdit) act=code ;;
      Read|Grep|Glob|LS) act=read ;;
      WebSearch|WebFetch) act=research ;;
      TodoWrite|EnterPlanMode|ExitPlanMode|AskUserQuestion) act=plan ;;
      Agent|Task|SendMessage|Workflow) act=delegate ;;
      Bash) if [ "$istest" = 1 ]; then act=test; else act=shell; fi ;;
      *) act=shell ;;
    esac
    # A sub-agent's tool calls arrive here too (with agent_id): the agent of this terminal is delegating.
    # castle.tool keeps the real tool name (Spec 03 section 3).
    [ -n "$agent" ] && act=delegate ;;
  UserPromptSubmit) kind=prompt; act=plan; tool= ;;
  Stop) kind=stop; act=rest; tool=; [ "${bg:-0}" -gt 0 ] 2>/dev/null && act=delegate ;;
  SessionEnd) kind=end; tool= ;;
  *) exit 0 ;;
esac

# Wanted label state per core session, terminal and Claude session (terminal ids repeat after a core restart,
# and one terminal can host several Claude sessions): "<act>/<tool>", or "end/" after SessionEnd. Only
# directories of this user are used, so nobody else can plant a link or a FIFO there (/tmp fallback), and only
# a regular file is read or written.
mine() { { [ -d "$1" ] || mkdir -m 700 "$1" || [ -d "$1" ]; } && [ ! -h "$1" ] && [ -O "$1" ]; }
want=
[ -z "${XDG_RUNTIME_DIR:-}" ] || [ -d "$XDG_RUNTIME_DIR" ] || mkdir -p -m 700 "$XDG_RUNTIME_DIR"
base=${XDG_RUNTIME_DIR:-/tmp}/castle
mine "$base" && mine "$base/$hcs" && want=$base/$hcs/$term.${session:-none}.act
rd() { w=; [ -n "$want" ] && [ -f "$want" ] && [ ! -h "$want" ] && read -r w <"$want"; }
wr() {
  [ -n "$want" ] || return 0
  { [ -h "$want" ] || { [ -e "$want" ] && [ ! -f "$want" ]; }; } && rm -f "$want"
  printf '%s\n' "$1" >"$want"
}
# put: one hc label call. A call that hangs is ended after CASTLE_HC_TIMEOUT seconds (5; no limit without sleep).
put() {
  hc label "$HC_TERMINAL_ID" "$@" </dev/null >/dev/null 2>&1 &
  p=$!
  ( trap 'kill $s 2>/dev/null; exit 0' TERM; sleep "${CASTLE_HC_TIMEOUT:-5}" & s=$!; wait $s && kill $p ) &
  k=$!
  wait $p; r=$?
  kill $k 2>/dev/null
  return $r
}
# publish <state> <label arguments>: the background writer. hc calls can land out of order, so after each call it
# rereads the wanted state and, if a newer hook call changed it meanwhile, writes that one. Whichever call lands
# last, the label ends at the newest state.
publish() {
  cur=$1; shift; n=0
  put "$@" || return
  while [ $n -lt 4 ]; do
    rd
    { [ -z "$w" ] || [ "$w" = "$cur" ]; } && return
    cur=$w; n=$((n + 1))
    case $cur in
      end/) put castle.act= castle.tool= castle.last= ;;
      *) put "castle.act=${cur%%/*}" "castle.tool=${cur#*/}" ;;
    esac || return
  done
}

rd
case $kind in
  end) wr end/; publish end/ castle.act= castle.tool= castle.last= & ;;
  # castle.last changes with every reply, so Stop always writes.
  stop) wr "$act/"; publish "$act/" "castle.act=$act" castle.tool= "castle.last=$text" & ;;
  *) if [ "${w%%/*}" != "$act" ]; then
       wr "$act/$tool"; publish "$act/$tool" "castle.act=$act" "castle.tool=$tool" &
     fi ;;
esac

state=${CASTLE_STATE_DIR:-$HOME/.local/state/castle}
[ -d "$state" ] || mkdir -p "$state"
if [ ! -e "$state/events.jsonl" ] || [ -f "$state/events.jsonl" ]; then
  printf '{"ts":%s,"terminal":"%s","event":"%s","act":"%s","tool":"%s"}\n' \
    "$ts" "$term" "$kind" "$act" "$tool" >>"$state/events.jsonl"
fi
exit 0
