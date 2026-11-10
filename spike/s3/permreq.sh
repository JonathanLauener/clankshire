#!/bin/sh
# Spike S3, task 10: PermissionRequest hook that waits for the world's answer in a file.
# Request:  $CASTLE_STATE/perm/<terminal>.req.json (the hook input) + label castle.ask=<tool>
# Answer:   $CASTLE_STATE/perm/<terminal>.answer containing "allow" or "deny"
# Timeout ($CASTLE_PERM_WAIT s, default 20): no output, Claude shows its own dialog.
[ -n "${HC_TERMINAL_ID:-}" ] || exit 0
state=${CASTLE_STATE:-$HOME/.local/state/castle}
dir="$state/perm"
mkdir -p "$dir"
req="$dir/$HC_TERMINAL_ID.req.json"
ans="$dir/$HC_TERMINAL_ID.answer"
rm -f "$ans"
input=$(cat)
printf '%s\n' "$input" > "$req"
tool=$(printf '%s' "$input" | jq -r '.tool_name // ""')
hc label "$HC_TERMINAL_ID" "castle.ask=$tool" >/dev/null 2>&1
i=0
limit=$(( ${CASTLE_PERM_WAIT:-20} * 10 ))
while [ "$i" -lt "$limit" ]; do
  if [ -s "$ans" ]; then
    a=$(cat "$ans")
    rm -f "$ans" "$req"
    hc label "$HC_TERMINAL_ID" castle.ask= >/dev/null 2>&1
    case $a in
      allow) printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PermissionRequest","decision":{"behavior":"allow"}}}' ;;
      deny) printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PermissionRequest","decision":{"behavior":"deny","message":"Abgelehnt in der Welt."}}}' ;;
    esac
    exit 0
  fi
  sleep 0.1
  i=$((i + 1))
done
rm -f "$req"
hc label "$HC_TERMINAL_ID" castle.ask= >/dev/null 2>&1
exit 0
