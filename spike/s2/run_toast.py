#!/usr/bin/env python3
"""S2 B10: toast sink. Does 0.1.14 honour a layout root "toast"? Does an own mods/toast replace the
shipped one (while running, after a restart)? Which props does it get (notify, command errors, agent
alerts)? Can it close at once and hand the content to the map?"""
import filecmp
import json
import os
import shutil
import subprocess
import time

import lab

SINK = os.path.join(lab.ROOT, "spike", "s2", "mods", "s2toast", "main.js")
HOME_TOAST = os.path.join(lab.HOME, "mods", "toast")


def notices():
    return lab.dump()["notices"]


def main():
    out = {}
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.2)
    shipped = open(os.path.join(HOME_TOAST, "main.js")).read()
    out["home_toast_is_shipped_at_start"] = "How notifications look" in shipped

    # 1. layout root "toast": "s2toast" with the shipped toast in place
    if not out["home_toast_is_shipped_at_start"]:
        print("warning: home toast already replaced")
    n0 = len(notices())
    lab.do("s2lab.notify:info:Wurzel-Option")
    time.sleep(0.3)
    out["root_option"] = {"overlays": lab.status()["overlays"], "notice_reached_map": len(notices()) > n0}
    time.sleep(8.5)                                            # let the shipped toast time out

    # 2. own sink copied over mods/toast while running
    shutil.copy(SINK, os.path.join(HOME_TOAST, "main.js"))
    time.sleep(1.5)
    rows = []
    for level in ["info", "success", "warning", "error"]:
        t0 = lab.now_ms()
        lab.do(f"s2lab.notify:{level}:Stufe {level}")
        time.sleep(0.4)
        n = notices()[-1]
        rows.append({"level": level, "overlays_after_400ms": lab.status()["overlays"], "props": n.get("props"),
                     "notify_to_sink_ms": n.get("props", {}).get("sink_t", 0) - t0, "notify_to_map_ms": n["t"] - t0})
    out["sink_while_running"] = rows
    # app-made toasts: a failing command run by the mod, an agent that needs you
    t0 = lab.now_ms()
    lab.do('focuslab.debug:run:space.select:{"index":99}')
    time.sleep(0.5)
    out["command_error_toast"] = [n for n in notices() if n["t"] >= t0]
    agent = lab.fake_agent()
    time.sleep(0.5)
    t0 = lab.now_ms()
    lab.hc("send", agent, "printf '\\033]7501;state=blocked:kind=permission:msg=dGVzdA==\\033\\\\'")
    time.sleep(1.5)
    out["agent_blocked_toast"] = [n for n in notices() if n["t"] >= t0]
    lab.hc("send", "--force", agent, "printf '\\033]7501;state=idle\\033\\\\'")   # the fake agent is bash, not Claude
    time.sleep(0.5)

    # 3. restart: does Herdr put its own toast back?
    lab.dev("stop")
    time.sleep(1)
    subprocess.run([lab.DEV, "start"], env=dict(lab.ENV, FOCUS="1"), check=True, capture_output=True)
    time.sleep(4)
    now = open(os.path.join(HOME_TOAST, "main.js")).read()
    mods = sorted(os.listdir(os.path.join(lab.HOME, "mods")))
    out["after_restart"] = {"home_toast_is_shipped": "How notifications look" in now,
                            "home_toast_is_sink": "s2toast" in now,
                            "edited_folders": [m for m in mods if m.startswith("toast")]}
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.5)
    n0 = len(notices())
    lab.do("s2lab.notify:info:Nach Neustart")
    time.sleep(0.4)
    out["after_restart"]["overlays"] = lab.status()["overlays"]
    out["after_restart"]["notice_reached_map"] = len(notices()) > n0
    print(json.dumps(out, indent=1, ensure_ascii=False))
    lab.save("b10_toast.json", out)


if __name__ == "__main__":
    main()
