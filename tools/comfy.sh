#!/bin/sh
# comfy.sh: start, stop and check the local image generator (ComfyUI in ~/ComfyUI, FLUX.2 klein 4B).
# Only for asset work (clankshire-theme skill). Listens on 127.0.0.1 only. Stop it when done: it holds GPU memory
# that a dev instance of the app also needs.
#   tools/comfy.sh start | stop | status | log
set -eu
COMFY_DIR=${COMFY_DIR:-$HOME/ComfyUI}
PORT=${COMFY_PORT:-8188}
RUN=${XDG_RUNTIME_DIR:-/tmp}/clankshire-comfy
PIDF=$RUN/pid
LOG=$RUN/log
URL=http://127.0.0.1:$PORT

up() { curl -fsS -m 2 "$URL/system_stats" >/dev/null 2>&1; }

case "${1:-status}" in
start)
	if up; then echo "already running at $URL"; exit 0; fi
	[ -x "$COMFY_DIR/.venv/bin/python" ] || { echo "no ComfyUI in $COMFY_DIR (see handoff.md)" >&2; exit 1; }
	mkdir -p "$RUN"
	cd "$COMFY_DIR"
	nohup .venv/bin/python main.py --listen 127.0.0.1 --port "$PORT" --disable-auto-launch >"$LOG" 2>&1 &
	echo $! >"$PIDF"
	i=0
	until up; do
		i=$((i + 1))
		if [ $i -gt 180 ] || ! kill -0 "$(cat "$PIDF")" 2>/dev/null; then
			echo "ComfyUI did not come up, last log lines:" >&2; tail -n 20 "$LOG" >&2; exit 1
		fi
		sleep 1
	done
	echo "running at $URL (pid $(cat "$PIDF"), log $LOG)"
	;;
stop)
	if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF")" 2>/dev/null; then
		kill "$(cat "$PIDF")"; rm -f "$PIDF"; echo stopped
	elif up; then
		echo "running, but not started by this script (MCP launch_comfyui?): stop it with the MCP tool stop_comfyui" >&2
		exit 1
	else
		echo "not running"
	fi
	;;
status)
	if up; then
		curl -fsS -m 2 "$URL/system_stats" | jq -r '"running at '"$URL"': ComfyUI \(.system.comfyui_version), " +
			(.devices[0] | "\(.name), VRAM free \((.vram_free / 1048576) | floor) of \((.vram_total / 1048576) | floor) MiB")'
	else
		echo "not running"; exit 1
	fi
	;;
log) tail -n "${2:-40}" "$LOG" ;;
*) echo "usage: tools/comfy.sh start|stop|status|log [n]" >&2; exit 2 ;;
esac
