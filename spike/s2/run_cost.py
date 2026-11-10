#!/usr/bin/env python3
"""S2 B8: cost of the running world (S1 renderlab: patrol, 8 Hz timer, camera) under a terminal
overlay. CPU of the app process and draws per second from HERDR_APP_BENCH. Needs the window visible
and active (an inactive window is throttled and renderlab stops its timer)."""
import json
import os
import time

import lab

SECONDS = 10
HZ = os.sysconf("SC_CLK_TCK")


def cpu_ticks(pid):
    with open(f"/proc/{pid}/stat") as f:
        parts = f.read().rsplit(")", 1)[1].split()
    return int(parts[11]) + int(parts[12])


def bench_since(t0):
    rows = []
    with open(os.path.join(lab.ROOT, ".dev", lab.INST, "bench.jsonl")) as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r["t"] >= t0:
                rows.append(r)
    return rows


def measure(label):
    pid = lab.app_pid()
    time.sleep(1.5)
    t0 = int(time.time()) + 1
    while time.time() < t0:
        time.sleep(0.01)
    c0 = cpu_ticks(pid)
    time.sleep(SECONDS)
    c1 = cpu_ticks(pid)
    rows = [r for r in bench_since(t0) if r["t"] < t0 + SECONDS]
    n = max(len(rows), 1)
    res = {"label": label, "cpu_percent": round((c1 - c0) / HZ / SECONDS * 100, 1),
           "draws_per_s": round(sum(r["window"] for r in rows) / n, 1),
           "scripts_per_s": round(sum(r["scripts"] for r in rows) / n, 1),
           "window_ms_per_s": round(sum(r["window_ms"] for r in rows) / n, 2),
           "frame_ms_avg": round(sum(r["frame_ms"] for r in rows) / n, 2), "seconds": len(rows),
           "active": lab.ours_active()}
    print(res)
    return res


def main():
    term = lab.shell_terminal()
    lab.do("layout.switch", {"name": "s2world"})
    time.sleep(2)
    lab.guard()
    out = {"terminal": term, "rows": []}
    out["rows"].append(measure("Welt allein (renderlab, 8 Hz)"))
    lab.do(f"s2lab.overlay:dialog:{term}")
    out["rows"].append(measure("Welt + Terminal-Dialog (Shell ruhig)"))
    lab.do("s2lab.overlay:close")
    time.sleep(0.5)
    lab.do(f"s2lab.overlay:window:{term}")
    out["rows"].append(measure("Welt + Terminal-Fenster (kind window)"))
    lab.do("s2lab.overlay:close")
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.5)
    out["rows"].append(measure("Karte focuslab ohne Takt (Vergleich)"))
    lab.do(f"focuslab.open-terminal:{term}")
    out["rows"].append(measure("focuslab + Terminal-Dialog"))
    lab.do("focuslab.close-terminal")
    lab.save("b8_cost.json", out)


if __name__ == "__main__":
    main()
