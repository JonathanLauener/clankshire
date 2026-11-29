#!/bin/sh
# Clankshire hook for Claude Code (Spec 03 section 5): publishes what the agent is doing as terminal labels
# clankshire.act, clankshire.tool and clankshire.last, and keeps the history of inputs and whole replies for the dialog view.
# Registered for PreToolUse, UserPromptSubmit, Stop and SessionEnd.
# Runs on every tool call of every agent, so it must stay fast, silent and harmless:
#   - one jq process reads stdin and returns all fields; its cost does not grow with the length of a reply (the
#     whole reply of the history goes from jq straight into its file, never through a shell variable),
#   - labels are written only when the class changes, by a background writer that the hook never waits for,
#   - it never prints and always exits 0, whatever the input or the environment.
# Locations (tests redirect both): CLANKSHIRE_STATE_DIR holds events.jsonl and history/, XDG_RUNTIME_DIR the wanted
# label state. An events.jsonl line names the core session (hcs, E3): terminal ids repeat across cores.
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
# History (Spec 03 section 5): every input (UserPromptSubmit, "prompt") and every whole reply (Stop,
# "last_assistant_message") as one line {"ts","session","role","text"} of
# $CLANKSHIRE_STATE_DIR/history/<HC_SESSION>/<terminal>.jsonl. jq writes that line to its stdout, which goes straight
# into the file; the fields come on its stderr. Herdr's ids are plain ([A-Za-z0-9_.:-]); other names get no history
# (they would have to be cleaned like the fields, which costs a process). Only a regular file is written (no link,
# no FIFO), in a folder that exists or can be made; otherwise the line goes to /dev/null.
regular() { [ ! -h "$1" ] && { [ ! -e "$1" ] || [ -f "$1" ]; }; }
state=${CLANKSHIRE_STATE_DIR:-$HOME/.local/state/clankshire}
# Before the rename to Clankshire the default folder was ~/.local/state/castle: moved once.
[ -n "${CLANKSHIRE_STATE_DIR:-}" ] || [ -e "$state" ] || [ ! -d "$HOME/.local/state/castle" ] \
  || mv "$HOME/.local/state/castle" "$state"
hsess=${HC_SESSION:-default}
hfile=/dev/null
case "$hsess:$HC_TERMINAL_ID" in
  *[!A-Za-z0-9_.:-]*|.:*|..:*|*:.|*:..) ;;
  *) if [ ${#hsess} -le 200 ] && [ ${#HC_TERMINAL_ID} -le 200 ]; then
       hdir=$state/history/$hsess
       { [ -d "$hdir" ] || mkdir -p "$hdir"; } && [ ! -h "$hdir" ] && regular "$hdir/$HC_TERMINAL_ID.jsonl" \
         && regular "$hdir/$HC_TERMINAL_ID.jsonl.n" && hfile=$hdir/$HC_TERMINAL_ID.jsonl
     fi ;;
esac
# A single entry larger than the file limit (HIST_BYTES below, minus its newline) loses the end of its text, marked
# "…", until its line fits, so the file never holds more than 1 MB (Spec 03 section 5). Only a line that may be that
# long (4 bytes per code point at most) pays for the byte count.
fields=$(jq -r --arg term "$HC_TERMINAL_ID" --arg hcs "${HC_SESSION:-default}" --argjson hmax 1048575 '
  def id: tostring | .[0:200] | gsub("[^A-Za-z0-9_.:-]"; "_") | if . == "." or . == ".." then "_" else . end;
  def fit: if length * 4 <= $hmax then . else until(utf8bytelength <= $hmax; utf8bytelength as $b
    | fromjson | .text |= (.[0:([(length * $hmax / $b | floor) - 8, 0] | max)] | rtrimstr("…")) + "…" | tojson) end;
  def cmd: if (.tool_input | type) == "object" and (.tool_input.command | type) == "string"
           then .tool_input.command else "" end;
  def flat: gsub("[\\s\u0000-\u001f\u007f]+"; " ");
  def head300: . as $s | def go($k): ($s[0:$k] | flat) as $f
    | if ($f | length) >= 300 or $k >= ($s | length) then $f[0:300] else go($k * 4) end; go(600);
  (if .hook_event_name == "UserPromptSubmit" then [.prompt, "user"]
   elif .hook_event_name == "Stop" then [.last_assistant_message, "agent"] else [null, null] end) as [$t, $r]
  | (if ($t | type) == "string" and ($t | length) > 0
     then {ts: (now * 1000 | floor), session: (.session_id // "" | tostring), role: $r, text: $t} | tojson | fit
     else null end) as $h
  | ([ (.hook_event_name // "" | id),
    (.tool_name // "" | id),
    (if .tool_name == "Bash" and (cmd | test("\\b(pytest|unittest|node --test|npm (run )?test|pnpm test|yarn test|vitest|jest|cargo test|go test|make (test|check)|ctest|phpunit|rspec|tox)\\b"))
     then "1" else "0" end),
    (.session_id // "" | id),
    (.agent_id // "" | id),
    (if (.background_tasks | type) == "array" then (.background_tasks | length) else 0 end | tostring),
    ($term | id),
    ($hcs | id),
    (now * 1000 | floor | tostring),
    ($h // "" | utf8bytelength | tostring),
    (if .hook_event_name == "Stop" then (.last_assistant_message // "" | tostring | head300) else "" end)
  ] | join("\u001f") + "\n" | stderr | empty),
  ($h | select(. != null))' 2>&1 >>"$hfile") || exit 0
[ -n "$fields" ] || exit 0
IFS=$us read -r event tool istest session agent bg term hcs ts hlen text <<EOF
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
    # clankshire.tool keeps the real tool name (Spec 03 section 3).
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
base=${XDG_RUNTIME_DIR:-/tmp}/clankshire
mine "$base" && mine "$base/$hcs" && want=$base/$hcs/$term.${session:-none}.act
rd() { w=; [ -n "$want" ] && [ -f "$want" ] && [ ! -h "$want" ] && read -r w <"$want"; }
wr() {
  [ -n "$want" ] || return 0
  { [ -h "$want" ] || { [ -e "$want" ] && [ ! -f "$want" ]; }; } && rm -f "$want"
  printf '%s\n' "$1" >"$want"
}
# put: one hc label call. A call that hangs is ended after CLANKSHIRE_HC_TIMEOUT seconds (5; no limit without sleep).
put() {
  hc label "$HC_TERMINAL_ID" "$@" </dev/null >/dev/null 2>&1 &
  p=$!
  ( trap 'kill $s 2>/dev/null; exit 0' TERM; sleep "${CLANKSHIRE_HC_TIMEOUT:-5}" & s=$!; wait $s && kill $p ) &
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
      end/) put clankshire.act= clankshire.tool= clankshire.last= ;;
      *) put "clankshire.act=${cur%%/*}" "clankshire.tool=${cur#*/}" ;;
    esac || return
  done
}

rd
case $kind in
  end) wr end/; publish end/ clankshire.act= clankshire.tool= clankshire.last= & ;;
  # clankshire.last changes with every reply, so Stop always writes.
  stop) wr "$act/"; publish "$act/" "clankshire.act=$act" clankshire.tool= "clankshire.last=$text" & ;;
  *) if [ "${w%%/*}" != "$act" ]; then
       wr "$act/$tool"; publish "$act/$tool" "clankshire.act=$act" "clankshire.tool=$tool" &
     fi ;;
esac

[ -d "$state" ] || mkdir -p "$state"
if [ ! -e "$state/events.jsonl" ] || [ -f "$state/events.jsonl" ]; then
  printf '{"ts":%s,"terminal":"%s","event":"%s","act":"%s","tool":"%s","hcs":"%s"}\n' \
    "$ts" "$term" "$kind" "$act" "$tool" "$hcs" >>"$state/events.jsonl"
fi

# History limits: at most HIST_MAX entries and HIST_BYTES bytes per file (the oldest go). A side file
# <terminal>.jsonl.n counts entries and bytes, so an append costs no process. Past a limit the file is recounted and
# cut to HIST_KEEP entries and HIST_KEEP_BYTES bytes (the newest entry always stays): it never holds more than the
# limits and is rewritten only once in a while. Claude runs the hooks of one session one after the other, so no two
# calls write the same file at once.
HIST_MAX=200 HIST_BYTES=1048576 HIST_KEEP=150 HIST_KEEP_BYTES=786432
case $hlen in ''|*[!0-9]*) hlen=0 ;; esac
if [ "$hfile" != /dev/null ] && [ "$hlen" -gt 0 ]; then
  n=0; b=0; known=0
  if [ -f "$hfile.n" ]; then read -r n b <"$hfile.n" && known=1; fi
  case "$n:$b" in *[!0-9:]*|:*|*:) known=0; n=0; b=0 ;; esac
  n=$((n + 1)); b=$((b + hlen + 1))
  # without a side file (or a broken one) the file is recounted below
  if [ "$known" = 0 ] || [ "$n" -gt "$HIST_MAX" ] || [ "$b" -gt "$HIST_BYTES" ]; then
    # jq writes "<entries> <bytes>" to stderr; past a limit it prints the lines to keep, which then replace the
    # history in one step (mv).
    t=$hfile.$$.tmp
    if jq -Rrn --argjson n "$HIST_MAX" --argjson b "$HIST_BYTES" --argjson kn "$HIST_KEEP" --argjson kb "$HIST_KEEP_BYTES" '
        [inputs] as $l | ($l | length) as $c | [$l[] | utf8bytelength + 1] as $s | ($s | add // 0) as $all
        | if $c <= $n and $all <= $b then ("\($c) \($all)\n" | stderr | empty)
          else (reduce range($c - 1; -1; -1) as $i ({k: 0, sum: 0, stop: false};
                  if .stop then . elif .k >= $kn or (.k > 0 and .sum + $s[$i] > $kb) then .stop = true
                  else .k += 1 | .sum += $s[$i] end)) as $r
               | ("\($r.k) \($r.sum)\n" | stderr | empty), $l[$c - $r.k:][] end' "$hfile" >"$t" 2>"$t.n"; then
      read -r n b <"$t.n" || { n=0; b=0; }
      [ -s "$t" ] && mv -f "$t" "$hfile"
    fi
    rm -f "$t" "$t.n"
  fi
  printf '%s %s\n' "$n" "$b" >"$hfile.n"
fi
exit 0
