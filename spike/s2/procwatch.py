#!/usr/bin/env python3
"""Polls /proc every ~2 ms for processes whose command line contains a needle; reports for each one
the program, the file, first and last time seen (epoch ms). With --sinks also counts PulseAudio
sink inputs every 20 ms (pactl). Used by run_sound.py.

  python3 procwatch.py <needle> <seconds> [--sinks]   -> JSON on stdout
"""
import json
import os
import subprocess
import sys
import threading
import time


def scan(needle, seen):
    now = int(time.time() * 1000)
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                argv = f.read().split(b"\0")
        except OSError:
            continue
        line = b" ".join(argv)
        if needle.encode() in line and b"procwatch" not in line:
            rec = seen.setdefault(pid, {"pid": int(pid), "prog": os.path.basename(argv[0].decode()), "argv": [a.decode() for a in argv if a][:6], "first": now})
            rec["last"] = now


def sinks(stop, out):
    while not stop.is_set():
        r = subprocess.run(["pactl", "list", "short", "sink-inputs"], capture_output=True, text=True)
        out.append([int(time.time() * 1000), len([l for l in r.stdout.splitlines() if l.strip()])])
        time.sleep(0.02)


def main():
    needle, secs = sys.argv[1], float(sys.argv[2])
    seen, sink_log, stop = {}, [], threading.Event()
    th = None
    if "--sinks" in sys.argv:
        th = threading.Thread(target=sinks, args=(stop, sink_log))
        th.start()
    t_end = time.time() + secs
    print(json.dumps({"ready": int(time.time() * 1000)}), flush=True)
    while time.time() < t_end:
        scan(needle, seen)
        time.sleep(0.002)
    stop.set()
    if th:
        th.join()
    print(json.dumps({"procs": sorted(seen.values(), key=lambda r: r["first"]), "sinks": sink_log}))


if __name__ == "__main__":
    main()
