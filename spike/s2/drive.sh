#!/bin/sh
# Drives the focuslab mod from outside, without a person (template for tools/e2e.py).
#   INST=s2 spike/s2/drive.sh key <key>       press and release a key (key:down:<key>, key:up:<key>)
#   INST=s2 spike/s2/drive.sh cmd <command>   any focuslab command, e.g. focus, open-terminal:t1, debug:tp:5,5
#   INST=s2 spike/s2/drive.sh dump            ask for a dump with a fresh token, wait for that dump, print it
#   INST=s2 spike/s2/drive.sh walk [n]        n times (default 10): key w, dump, check the player moved up one tile
# Commands go through `tools/dev.sh do focuslab.<command>` (into the mod's nextCommand(); the mod must be in the
# shown layout). The dump is <home>/data/focuslab/dump.json. `debug:dump:<token>` puts the token into the dump
# as "req"; the reader waits for valid JSON with its own token. Commands are handled in order, so that dump
# shows every command sent before it (a "newer" dump could be an older request still queued). focuslab writes
# through a temporary file and mv; a reader must still expect an empty or half file from writers that don't.
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
INST=${INST:-s2}
export INST
dev="$root/tools/dev.sh"
dump_file="$root/.dev/$INST/home/data/focuslab/dump.json"

send() { "$dev" do "focuslab.$1" >/dev/null || { echo "drive.sh: focuslab.$1 not delivered (mod not shown?)" >&2; exit 1; }; }

# The token of a valid dump, else "none" (missing, empty or half written: jq prints nothing then).
req_of() {
  r=$(printf '%s' "$1" | jq -r 'select(type == "object" and .req != null) | .req' 2>/dev/null) || r=
  [ -n "$r" ] && echo "$r" || echo none
}

dump() {
  tok="d$$-$(date +%s%N)"
  send "debug:dump:$tok"
  i=0
  while [ "$i" -lt 300 ]; do
    body=$(cat "$dump_file" 2>/dev/null) || body=
    if [ "$(req_of "$body")" = "$tok" ]; then printf '%s\n' "$body"; return 0; fi
    sleep 0.01
    i=$((i + 1))
  done
  echo "drive.sh: no new dump within 3 s" >&2
  return 1
}

key() { send "key:down:$1"; send "key:up:$1"; }

cmd=${1:-}
[ $# -gt 0 ] && shift
case $cmd in
  key) key "$1" ;;
  cmd) send "$1" ;;
  dump) dump ;;
  walk)
    n=${1:-10}
    send focus
    send debug:tp:10,15
    ok=0
    i=1
    while [ "$i" -le "$n" ]; do
      before=$(dump | jq -c '.player.tile')
      key w
      after=$(dump | jq -c '.player.tile')
      by=$(echo "$before" | jq '.[1]')
      ay=$(echo "$after" | jq '.[1]')
      if [ "$ay" -eq $((by - 1)) ]; then ok=$((ok + 1)); r=ok; else r=FEHLER; fi
      echo "$i: Taste w: $before -> $after $r"
      i=$((i + 1))
    done
    echo "drive.sh: $ok von $n Schritten richtig"
    [ "$ok" -eq "$n" ]
    ;;
  *) sed -n '2,9p' "$0" >&2; exit 2 ;;
esac
