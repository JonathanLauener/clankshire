#!/usr/bin/env python3
"""S2 A4: a key is held, then something takes the keyboard before the key-up. Does on_key_up reach
the map, and what happens to the set of held keys? Needs the window visible and active."""
import subprocess
import time

import lab

ALL = "start,command,overlay,click,focused,lost,terminal"


def run_case(name, steal, close):
    lab.do("focuslab.debug:paths:" + ALL)
    lab.do("focuslab.focus")
    time.sleep(0.3)
    lab.guard()
    t0 = lab.now_ms()
    p = subprocess.Popen(["wtype", "-P", "d", "-s", "1500", "-p", "d"], env=lab.ENV)
    time.sleep(0.45)
    t_steal = lab.now_ms()
    steal()
    p.wait()
    time.sleep(0.3)
    d = lab.dump()
    ev = lab.events_since(d, t0)
    downs = [e for e in ev if e["type"] == "down" and e.get("key") == "d"]
    ups = [e for e in ev if e["type"] == "up" and e.get("key") == "d"]
    steps_after = [e for e in ev if e["type"] == "step" and e["t"] > t_steal + 200]
    row = {
        "case": name,
        "downs_at_map": len(downs), "repeats_at_map": sum(1 for e in downs if e.get("held")),
        "key_up_at_map": bool(ups),
        "held_cleared": [{"why": e["why"], "ms_after_steal": e["t"] - t_steal} for e in ev if e["type"] == "held-cleared"],
        "steps_more_than_200ms_after_steal": len(steps_after),
        "held_after": d["held"], "moving_after": d["player"]["moving"],
    }
    close()
    time.sleep(0.5)
    return row


def main():
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.2)
    term = lab.shell_terminal()
    rows = []
    rows.append(run_case("Terminal-Dialog aus dem Mod (open-terminal)", lambda: lab.do(f"focuslab.open-terminal:{term}"),
                         lambda: (lab.do("focuslab.close-terminal"), lab.hc("keys", term, "ctrl+u"))))
    rows.append(run_case("Befehlspalette (app.palette)", lambda: lab.do("app.palette"), lambda: lab.do("app.palette")))
    rows.append(run_case("tab.new von außen", lambda: lab.do("tab.new", {}), lambda: None))
    # Without the safety net: the timer's focus check and the clearing on open switched off would
    # leave the figure walking. Shown by a key-up that never comes: key:down via command, no key:up.
    for r in rows:
        print(r)
    lab.save("a4_held.json", {"rows": rows})


if __name__ == "__main__":
    main()
