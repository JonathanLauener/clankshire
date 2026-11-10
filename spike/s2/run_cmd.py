#!/usr/bin/env python3
"""S2 C11/C13: `herdr-app do <mod>.<command>` into nextCommand(): spelling, payloads, delay, dump
round trip and write speed. Works with the window hidden or inactive (no real keys)."""
import json
import statistics
import subprocess
import time

import lab


def do_raw(*args):
    t0 = time.time()
    r = subprocess.run([lab.DEV, "do", *args], env=lab.ENV, capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), round((time.time() - t0) * 1000, 1)


def main():
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.2)
    out = {}
    # 1. delay: CLI call to nextCommand()
    walls, delays = [], []
    for i in range(30):
        code, so, wall = do_raw(f"focuslab.ping:{lab.now_ms()}")
        walls.append(wall)
        time.sleep(0.05)
    d = lab.dump()
    delays = [e["delay_ms"] for e in d["events"] if e["type"] == "ping"][-30:]
    out["ping"] = {"n": len(delays), "delay_ms_median": statistics.median(delays), "delay_ms_max": max(delays),
                   "cli_wall_ms_median": statistics.median(walls), "cli_wall_ms_max": max(walls), "cli_reply": so}
    # 2. spelling: what arrives for which call
    t0 = lab.now_ms()
    cases = [["focuslab.key:down:w"], ["focuslab.key:up:w"], ["focuslab.notice:hallo welt.äö:x=1"],
             ["focuslab.notice:mit-json", '{"text":"wird das mitgeschickt?"}'], ["focuslab.notice:" + "x" * 2000]]
    replies = []
    for c in cases:
        code, so, wall = do_raw(*c)
        replies.append({"call": [x[:60] for x in c], "exit": code, "reply": so})
    time.sleep(0.3)
    d = lab.dump()
    got = [e["c"][:80] for e in lab.events_since(d, t0, {"command"}) if not e["c"].startswith("debug:dump")]
    out["spelling"] = {"replies": replies, "arrived": got}
    # 3. mod not in the shown layout
    lab.do("layout.switch", {"name": "s2world"})
    time.sleep(1.2)
    code, so, wall = do_raw("focuslab.ping:1")
    out["not_shown"] = {"exit": code, "reply": so}
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.5)
    # 4. round trip: key w down+up, dump, read (as drive.sh does)
    rts = []
    for i in range(10):
        t = time.time()
        p0 = lab.dump()["player"]["tile"]
        lab.do("focuslab.key:down:s")
        lab.do("focuslab.key:up:s")
        p1 = lab.dump()["player"]["tile"]
        rts.append({"ms": round((time.time() - t) * 1000, 1), "moved": p1 != p0})
    out["round_trip"] = {"runs": rts, "median_ms": statistics.median(r["ms"] for r in rts)}
    # 5. dump write time inside the mod and a write benchmark
    d = lab.dump()
    out["dump_write_ms"] = [e["write_ms"] for e in d["events"] if e["type"] == "dumped"][-10:]
    out["dump_bytes"] = len(json.dumps(d))
    lab.do("s2lab.write:20")
    time.sleep(3)
    lab.do("s2lab.dump")
    time.sleep(0.5)
    log = lab.read_json(f"{lab.DATA}/s2lab/log.json")
    out["write_bench"] = [e for e in log["events"] if e["type"] == "write-bench"][-1]
    print(json.dumps(out, indent=1, ensure_ascii=False)[:3000])
    lab.save("c11_commands.json", out)


if __name__ == "__main__":
    main()
