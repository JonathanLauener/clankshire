#!/bin/sh
# Isolated dev instances of herdr-app for Clankshire.
#   INST=<name> tools/dev.sh start|stop|stop-core|status|check <mod>|shot <png>|do <cmd> [json]
#                            |hc <args...>|ls|install|install-spike|layout <name>|pid|env
# Every instance has its own app home, core session and bench file under .dev/<INST>.
# UPDATES=0 (tools/e2e.py sets it): the started window looks for no updates. Its update checks go to an address that
# refuses at once, so no "herdr-core <v> is ready" pill shows over the map (plan/facts/W2-update-toast.md). Without
# it (the user's instance) the app checks as usual.
# CORE=<name> makes the instance a client of core session clankshire-<name> instead of clankshire-<INST>: two instances
# with the same CORE are two windows (two people) on one shared core (plan/facts/F0.md).
set -eu

root=$(cd "$(dirname "$0")/.." && pwd)
INST=${INST:-main}
dev="$root/.dev/$INST"
mkdir -p "$dev/home"

export HERDR_APP_HOME="$dev/home"
export HC_SESSION="clankshire-${CORE:-$INST}"
export HERDR_APP_BENCH="$dev/bench.jsonl"
export HERDR_TELEMETRY=0
# E3: hook log, history and statistics of the instance stay in .dev/<INST>/state (never ~/.local/state/clankshire): the
# window, its core and every agent started in it inherit this.
export CLANKSHIRE_STATE_DIR="$dev/state"
[ "${SOUND:-0}" = 1 ] || export HERDR_APP_NO_SOUND=1
NO_RELEASES=http://127.0.0.1:9
if [ "${UPDATES:-1}" = 0 ]; then export HERDR_RELEASES_URL=$NO_RELEASES; else unset HERDR_RELEASES_URL; fi

# hyprctl needs the instance signature; shells started outside Hyprland lack it.
# Take the newest instance whose socket answers (stale folders are skipped).
hypr_dir="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/hypr"
if [ -z "${HYPRLAND_INSTANCE_SIGNATURE:-}" ] && [ -d "$hypr_dir" ]; then
  for sig in $(ls -t "$hypr_dir"); do
    if HYPRLAND_INSTANCE_SIGNATURE=$sig hyprctl version >/dev/null 2>&1; then
      HYPRLAND_INSTANCE_SIGNATURE=$sig; export HYPRLAND_INSTANCE_SIGNATURE; break
    fi
  done
fi

# WS=<n> overrides the test workspace for one instance (parallel packages that measure pixels).
workspace() { [ -n "${WS:-}" ] && echo "$WS" && return; cat "$root/.dev/workspace" 2>/dev/null || echo 9; }

# PID of this instance's window: the herdr-app process whose environment names our home.
pid() {
  for p in $(pgrep -x herdr-app 2>/dev/null || true); do
    if tr '\0' '\n' < "/proc/$p/environ" 2>/dev/null | grep -qx "HERDR_APP_HOME=$HERDR_APP_HOME"; then
      echo "$p"; return 0
    fi
  done
  return 1
}

wait_status() { # seconds
  i=0
  while [ "$i" -lt "$1" ]; do
    herdr-app status >/dev/null 2>&1 && return 0
    sleep 0.5; i=$((i + 1))
  done
  return 1
}

cmd=${1:-}
[ $# -gt 0 ] && shift
case $cmd in
  start)
    if pid >/dev/null; then echo "dev.sh: $INST already running (pid $(pid))"; exit 0; fi
    # A fresh home opens the welcome overlay, which overlay.close cannot dismiss (plan/facts/S3.md).
    [ -f "$HERDR_APP_HOME/shared.json" ] || echo '{"frame.welcomed":"finished"}' > "$HERDR_APP_HOME/shared.json"
    # The first launch of a home draws an "Updated to <version>" pill for the whole run (A3 pixel probe).
    if [ ! -f "$HERDR_APP_HOME/update-notes.json" ]; then
      v=$(herdr-app --version 2>/dev/null | awk '{print $NF}')
      if [ -n "$v" ]; then printf '{"last_run":"%s","presented":[]}\n' "$v" > "$HERDR_APP_HOME/update-notes.json"; fi
    fi
    # Hyprland 0.56 takes Lua: exec with a rules table keeps the window on the test workspace.
    envs="HERDR_APP_HOME=$HERDR_APP_HOME HC_SESSION=$HC_SESSION CLANKSHIRE_STATE_DIR=$CLANKSHIRE_STATE_DIR HERDR_APP_BENCH=$HERDR_APP_BENCH HERDR_TELEMETRY=0${HERDR_APP_NO_SOUND:+ HERDR_APP_NO_SOUND=1}${HERDR_RELEASES_URL:+ HERDR_RELEASES_URL=$HERDR_RELEASES_URL}"
    hyprctl dispatch "hl.dsp.exec_cmd(\"env $envs herdr-app\", { workspace = \"$(workspace) silent\" })" >/dev/null
    wait_status 60 || { echo "dev.sh: $INST did not answer 'herdr-app status' within 30s" >&2; exit 1; }
    if [ "${FOCUS:-0}" = 1 ]; then
      hyprctl dispatch "hl.dsp.focus({ workspace = \"$(workspace)\" })" >/dev/null
    fi
    echo "dev.sh: $INST running (pid $(pid), workspace $(workspace))"
    ;;
  stop)
    p=$(pid) || { echo "dev.sh: $INST window not running"; exit 0; }
    herdr-app do window.close >/dev/null 2>&1 || true
    i=0; while kill -0 "$p" 2>/dev/null && [ "$i" -lt 20 ]; do sleep 0.25; i=$((i + 1)); done
    kill "$p" 2>/dev/null || true
    echo "dev.sh: $INST stopped"
    ;;
  stop-core)
    # The core keeps terminals alive after the window closes; this ends it too.
    "$0" stop
    hc server stop >/dev/null 2>&1 || true
    echo "dev.sh: core $HC_SESSION stopped"
    ;;
  status) exec herdr-app status ;;
  ls) exec herdr-app ls ;;
  check)
    # A bare mod name means the installed copy in this instance (check writes .d.ts files into the folder).
    if [ $# -ge 1 ] && [ ! -e "$1" ] && [ -d "$HERDR_APP_HOME/mods/$1" ]; then
      m=$1; shift; set -- "$HERDR_APP_HOME/mods/$m" "$@"
    fi
    exec herdr-app check "$@" ;;
  shot) exec herdr-app shot "$@" ;;
  do) exec herdr-app do "$@" ;;
  hc) exec hc "$@" ;;
  pid) pid ;;
  env) env | grep -E '^(HERDR_|HC_SESSION|CLANKSHIRE_STATE_DIR)' | sort ;;
  install)
    # Copies mod/, layouts/ and build/ into this instance's home (never links; plan/facts/S1.md).
    exec "$root/tools/clankshire" install --home "$HERDR_APP_HOME"
    ;;
  install-spike)
    # Copies the mods and layouts of spike/*/ (test packages) into this instance's home.
    mkdir -p "$HERDR_APP_HOME/mods" "$HERDR_APP_HOME/layouts"
    for m in "$root"/spike/*/mods/*/; do
      [ -d "$m" ] || continue
      rm -rf "$HERDR_APP_HOME/mods/$(basename "$m")"; cp -r "$m" "$HERDR_APP_HOME/mods/"
    done
    for l in "$root"/spike/*/layouts/*.json; do [ -f "$l" ] && cp "$l" "$HERDR_APP_HOME/layouts/"; done
    echo "dev.sh: spike mods installed into $HERDR_APP_HOME"
    ;;
  layout)
    [ $# -eq 1 ] || { echo "usage: tools/dev.sh layout <name>" >&2; exit 2; }
    exec herdr-app do layout.switch "{\"name\":\"$1\"}"
    ;;
  *)
    sed -n '2,5p' "$0" >&2; exit 2 ;;
esac
