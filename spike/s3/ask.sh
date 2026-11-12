#!/bin/sh
# spike/s3/ask.sh <terminal> <text>: send a task, wait until blocked (max 30 s), print report
t=$1; shift
R=$(cd "$(dirname "$0")/../.." && pwd)
H() { INST=s3 "$R/tools/dev.sh" hc "$@"; }
H send "$t" "$1" --json >/dev/null || H send "$t" "$1" --force --json >/dev/null
i=0; while [ $i -lt 60 ]; do s=$(H get "$t" --json | jq -c '.status'); case $s in *blocked*) break;; esac; sleep 0.5; i=$((i+1)); done
echo "$s after $((i/2))s"
