#!/usr/bin/env python3
"""S2 D15/D16: playSound with WAV, OGG, MP3 (delay to the player process, three at once, a 20 s file)
and music in its own detached mpv (start, volume, stop on close() and on a layout switch).
The instance must run with SOUND=1 (tools/dev.sh sets HERDR_APP_NO_SOUND otherwise). Test tones are
very quiet (spike/s2/sounds, made by Python's wave module, OGG/MP3 encoded with mpv)."""
import json
import os
import subprocess
import time

import lab

SND = os.path.join(lab.ROOT, "spike", "s2", "sounds")


def watch(secs, sinks=False):
    p = subprocess.Popen(["python3", os.path.join(os.path.dirname(__file__), "procwatch.py"), "spike/s2/sounds/", str(secs)] + (["--sinks"] if sinks else []),
                         stdout=subprocess.PIPE, text=True)
    p.stdout.readline()
    return p


PLAYERS = {"paplay", "pw-play", "ffplay", "mpg123", "mpv"}


def finish(p):
    r = json.loads(p.stdout.read().strip().splitlines()[-1])
    r["procs"] = [x for x in r["procs"] if x["prog"] in PLAYERS]
    return r


def s2lab_events(t0, types):
    lab.do("s2lab.dump")
    time.sleep(0.4)
    log = lab.read_json(f"{lab.DATA}/s2lab/log.json")
    return [e for e in log["events"] if e["t"] >= t0 and e["type"] in types], log


def main():
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.2)
    env_ok = "HERDR_APP_NO_SOUND=1" not in open(f"/proc/{lab.app_pid()}/environ", "rb").read().decode(errors="ignore").replace("\0", " ")
    out = {"sound_enabled_in_app_env": env_ok, "single": [], "three": None, "long": [], "music": {}}
    # 1. one short sound per format, 5 times each: delay from playSound() to the player process
    for fmt in ["wav", "ogg", "mp3"]:
        for i in range(5):
            w = watch(1.2)
            t0 = lab.now_ms()
            lab.do(f"s2lab.sound:{SND}/blip.{fmt}")
            r = finish(w)
            ev, _ = s2lab_events(t0, {"sound"})
            call = ev[-1]["t0"] if ev else None
            procs = [x for x in r["procs"] if x["argv"][-1].endswith(f"blip.{fmt}")]
            out["single"].append({"fmt": fmt, "players": [p["prog"] for p in procs],
                                  "call_to_player_ms": (procs[0]["first"] - call) if procs and call else None,
                                  "player_alive_ms": (procs[-1]["last"] - procs[0]["first"]) if procs else None})
    # 2. three sounds 40 ms apart: overlapping processes and sink inputs
    w = watch(1.5, sinks=True)
    t0 = lab.now_ms()
    lab.do(f"s2lab.sound3:{SND}/blip.wav|{SND}/blip2.wav|{SND}/blip3.wav")
    r = finish(w)
    procs = r["procs"]
    overlap = max((sum(1 for p in procs if p["first"] <= t <= p["last"]) for t in range(t0, t0 + 1500, 5)), default=0)
    out["three"] = {"players": [(p["prog"], os.path.basename(p["argv"][-1]), p["first"] - t0, p["last"] - p["first"]) for p in procs],
                    "max_concurrent_players": overlap, "max_sink_inputs": max((n for _, n in r["sinks"]), default=0)}
    # 3. a 20 s file: the player limit (15 s) and what comes after
    for fmt in ([] if SHORT else ["mp3"]):
        w = watch(48)
        t0 = lab.now_ms()
        lab.do(f"s2lab.sound:{SND}/long20.{fmt}")
        r = finish(w)
        out["long"].append({"fmt": fmt, "players": [(p["prog"], p["first"] - t0, p["last"] - p["first"]) for p in r["procs"]]})
    print(json.dumps(out, indent=1)[:2500])
    if SHORT:
        old = lab.read_json(f"{lab.RESULTS}/d15_sound.json") or {}
        out["long"] = old.get("long", [])
    lab.save("d15_sound.json", out)


def music():
    out = lab.read_json(f"{lab.RESULTS}/d15_sound.json") or {}
    m = {}
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.2)

    def mpv_pids():
        r = subprocess.run(["pgrep", "-f", "mpv --no-video --no-terminal --loop-file=inf"], capture_output=True, text=True)
        return [int(x) for x in r.stdout.split()]

    def started():
        t0 = lab.now_ms()
        lab.do(f"s2lab.music:start:{SND}/long20.ogg:20")
        time.sleep(1.0)
        ev, log = s2lab_events(t0, {"music-start"})
        return ev[-1] if ev else None, log

    # start, volume, stop by command
    st, _ = started()
    m["start"] = st
    m["running_after_start"] = mpv_pids()
    pid = st["pid"] if st else None
    m["pid_matches"] = pid in m["running_after_start"]
    m["parent_after_start"] = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[1] if pid and os.path.exists(f"/proc/{pid}") else None
    t0 = lab.now_ms()
    lab.do("s2lab.music:vol:35")
    time.sleep(0.6)
    ev, _ = s2lab_events(t0, {"music-vol"})
    m["volume"] = ev[-1] if ev else None
    time.sleep(32)                                   # longer than exec's 30 s default timeout
    m["running_after_32s"] = pid in mpv_pids()
    lab.do("s2lab.music:stop")
    time.sleep(0.6)
    m["running_after_stop"] = mpv_pids()
    # stop on a layout switch (the s2lab copy closes) and on window close (app quit)
    st, _ = started()
    pid = st["pid"]
    lab.do("layout.switch", {"name": "s2world"})
    time.sleep(1.0)
    m["after_layout_switch"] = {"pid": pid, "still_running": pid in mpv_pids(),
                                "close_marker": sorted(f for f in os.listdir(f"{lab.DATA}/s2lab") if f.startswith("closed-"))[-1:]}
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.5)
    st, _ = started()
    pid = st["pid"]
    lab.dev("stop")
    time.sleep(1.0)
    m["after_window_close"] = {"pid": pid, "still_running": pid in mpv_pids(),
                               "close_marker": sorted(f for f in os.listdir(f"{lab.DATA}/s2lab") if f.startswith("closed-"))[-1:]}
    for p in mpv_pids():
        os.kill(p, 15)
    subprocess.run([lab.DEV, "start"], env=dict(lab.ENV, FOCUS="1", SOUND="1"), check=True, capture_output=True)
    time.sleep(3)
    out["music"] = m
    print(json.dumps(m, indent=1))
    lab.save("d15_sound.json", out)


if __name__ == "__main__":
    import sys
    SHORT = sys.argv[1:] == ["short"]
    music() if sys.argv[1:] == ["music"] else main()
