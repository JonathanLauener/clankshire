#!/bin/sh
# Spike S3 helper around tools/dev.sh for instance s3.
#   spike/s3/lab.sh install            copy the datalab mod into the instance home
#   spike/s3/lab.sh snap <state>       dump terminals()/spaces()/focused() to spike/s3/dumps/<state>.json
#   spike/s3/lab.sh req <cmd> <json>   write req-<cmd>.json, run datalab.<cmd>, print res-<cmd>.json
#   spike/s3/lab.sh hc <args...>       hc on the instance core
#   spike/s3/lab.sh screen <t>         visible screen text of terminal t
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
export INST=s3 WS=8
dev="$root/tools/dev.sh"
home="$root/.dev/s3/home"
data="$home/data/datalab"

cmd=${1:-}; [ $# -gt 0 ] && shift
case $cmd in
  install)
    mkdir -p "$home/mods"
    rm -rf "$home/mods/datalab"
    cp -r "$root/spike/s3/mods/datalab" "$home/mods/datalab"
    echo "installed datalab"
    ;;
  snap)
    name=$1
    rm -f "$data/latest.json"
    "$dev" do datalab.dump >/dev/null
    i=0; while [ ! -s "$data/latest.json" ] && [ "$i" -lt 40 ]; do sleep 0.1; i=$((i + 1)); done
    jq . "$data/latest.json" > "$root/spike/s3/dumps/$name.json"
    jq -c '.terminals[] | {address, status, report: (.report // null | if . then {state, kind, msg} else null end), records: ((.records // {}) | keys)}' "$root/spike/s3/dumps/$name.json"
    ;;
  req)
    c=$1; printf '%s\n' "$2" > "$data/req-$c.json"
    rm -f "$data/res-$c.json"
    "$dev" do "datalab.$c" >/dev/null
    i=0; while [ ! -s "$data/res-$c.json" ] && [ "$i" -lt 300 ]; do sleep 0.1; i=$((i + 1)); done
    cat "$data/res-$c.json"
    ;;
  hc) exec "$dev" hc "$@" ;;
  screen) "$dev" hc read "$1" --lines "${2:-40}" --json | jq -r .text ;;
  *) sed -n '2,7p' "$0" >&2; exit 2 ;;
esac
