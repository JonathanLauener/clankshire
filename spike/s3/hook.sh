#!/bin/sh
# Claude Code hook prototype (Spec 03 §5): publishes what the agent is doing as terminal labels.
# Events with labels: PreToolUse, UserPromptSubmit, Stop. Any other event is only recorded.
# Never prints, never fails, never makes Claude wait: label writes run in the background.
# Spike-only knobs (set through "env" in spike/s3/settings.json):
#   CASTLE_STATE      folder for events.jsonl   (default ~/.local/state/castle)
#   CASTLE_RUN        folder for the last-class cache (default ${XDG_RUNTIME_DIR:-/tmp}/castle)
#   CASTLE_HOOK_DUMP  if set: save each raw input as <dir>/<event>-<ms>.json
#   CASTLE_ALWAYS=1   write labels on every event (to count writes without the change guard)
[ -n "${HC_TERMINAL_ID:-}" ] || exit 0
{
  t0=$(date +%s%N)
  input=$(cat)
  state=${CASTLE_STATE:-$HOME/.local/state/castle}
  run=${CASTLE_RUN:-${XDG_RUNTIME_DIR:-/tmp}/castle}
  mkdir -p "$state" "$run"

  us=$(printf '\037')
  fields=$(printf '%s' "$input" | jq -r '[.hook_event_name // "", .tool_name // "",
      (if .tool_name == "Bash" then (.tool_input.command // "") else "" end | gsub("[\t\n\r]"; " ")),
      .session_id // "", .agent_id // "", (.background_tasks // [] | length | tostring)]
      | map(gsub("\u001f"; " ")) | join("\u001f")')
  IFS=$us read -r event tool cmd session agent bg <<EOF
$fields
EOF

  if [ -n "${CASTLE_HOOK_DUMP:-}" ]; then
    mkdir -p "$CASTLE_HOOK_DUMP"
    printf '%s\n' "$input" > "$CASTLE_HOOK_DUMP/${event:-unknown}${tool:+-$tool}-$(date +%s%3N).json"
  fi

  act=
  kind=
  case $event in
    PreToolUse)
      kind=tool
      # A sub-agent's own tool calls arrive here too (with agent_id): the parent is delegating.
      [ -n "$agent" ] && tool="Agent"
      case $tool in
        ToolSearch) act= ;;
        Edit|Write|MultiEdit|NotebookEdit) act=code ;;
        Read|Grep|Glob|LS) act=read ;;
        WebSearch|WebFetch) act=research ;;
        TodoWrite|EnterPlanMode|ExitPlanMode|AskUserQuestion) act=plan ;;
        Agent|Task|SendMessage|Workflow) act=delegate ;;
        Bash)
          if printf '%s' "$cmd" | grep -Eq '(^|[^A-Za-z0-9_])(pytest|unittest|node --test|npm (run )?test|pnpm test|yarn test|vitest|jest|cargo test|go test|make (test|check)|ctest|phpunit|rspec|tox)([^A-Za-z0-9_]|$)'; then
            act=test
          else
            act=shell
          fi ;;
        *) act=shell ;;
      esac ;;
    UserPromptSubmit) kind=prompt; act=plan ;;
    Stop) kind=stop; act=rest; [ "${bg:-0}" -gt 0 ] && act=delegate ;;
    SessionEnd) kind=end ;;
  esac
  if [ "$kind" = end ]; then
    hc label "$HC_TERMINAL_ID" castle.act= castle.tool= castle.last= >/dev/null 2>&1 &
    rm -f "$run/${HC_SESSION:-default}-$HC_TERMINAL_ID.act"
  fi

  wrote=false
  if [ -n "$act" ]; then
    # Cache per terminal and Claude session: a reused terminal id (core restart, new session) writes again.
    cache="$run/${HC_SESSION:-default}-$HC_TERMINAL_ID.act"
    now="$session $act"
    last=$(cat "$cache" 2>/dev/null || true)
    if [ "$kind" = stop ]; then
      text=$(printf '%s' "$input" | jq -r '(.last_assistant_message // "") | gsub("\\s+"; " ") | .[0:300]')
      hc label "$HC_TERMINAL_ID" "castle.act=$act" castle.tool= "castle.last=$text" >/dev/null 2>&1 &
      wrote=true
    elif [ "$now" != "$last" ] || [ "${CASTLE_ALWAYS:-0}" = 1 ]; then
      hc label "$HC_TERMINAL_ID" "castle.act=$act" "castle.tool=$tool" >/dev/null 2>&1 &
      wrote=true
    fi
    printf '%s\n' "$now" > "$cache"
  fi

  t1=$(date +%s%N)
  printf '{"ts":%s,"terminal":"%s","event":"%s","act":"%s","tool":"%s","wrote":%s,"hook_us":%s}\n' \
    "${t1%??????}" "$HC_TERMINAL_ID" "${kind:-$event}" "$act" "$tool" "$wrote" "$(( (t1 - t0) / 1000 ))" >> "$state/events.jsonl"
} >/dev/null 2>&1
exit 0
