#!/usr/bin/env python3
"""S2 A2: focus at start. handle.focus() in init, after 300 ms, both, none; at app start and after a
layout switch. Needs the window visible (FOCUS=1 start)."""
import subprocess
import time

import lab


def probe_key():
    """A real key: does it reach the map?"""
    if not lab.ours_active():
        return "fenster nicht aktiv"
    t0 = lab.now_ms()
    lab.wtype("-k", "d")
    time.sleep(0.25)
    d = lab.dump()
    return "erreicht" if lab.events_since(d, t0, {"down"}) else "nicht erreicht"


def restart():
    lab.dev("stop")
    time.sleep(1)
    env = dict(lab.ENV, FOCUS="1")
    subprocess.run([lab.DEV, "start"], env=env, check=True, capture_output=True)
    time.sleep(5)


def main():
    out = {"app_start": {}, "layout_switch": {}}
    for v in ["both", "init", "delay", "none"]:
        lab.do("layout.switch", {"name": f"s2f-{v}"})
        time.sleep(1)
        restart()
        d = lab.dump()
        out["app_start"][v] = {"trace": d["focus_trace"], "key": probe_key(), "status_layout": lab.status()["layout"]}
        print("start", v, [(s["at"], s["focused"], s["active"]) for s in d["focus_trace"]], out["app_start"][v]["key"])
    for v in ["both", "init", "delay", "none"]:
        lab.do("layout.switch", {"name": "s2stack"})
        time.sleep(0.8)
        lab.do("layout.switch", {"name": f"s2f-{v}"})
        time.sleep(4.5)
        d = lab.dump()
        out["layout_switch"][v] = {"trace": d["focus_trace"], "key": probe_key()}
        print("switch", v, [(s["at"], s["focused"], s["active"]) for s in d["focus_trace"]], out["layout_switch"][v]["key"])
    lab.do("layout.switch", {"name": "s2f-both"})
    lab.save("a2_start.json", out)


if __name__ == "__main__":
    main()
