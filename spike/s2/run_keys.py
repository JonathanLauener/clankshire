#!/usr/bin/env python3
"""S2 A1: protocol of on_key_down / on_key_up for real keys (wtype), holding one and two keys,
key repeat under Hyprland. Needs the test window visible and active (layout s2f-both)."""
import statistics
import time

import lab

KEYS = [
    ("pfeil hoch", ["-k", "Up"]), ("pfeil runter", ["-k", "Down"]), ("pfeil links", ["-k", "Left"]),
    ("pfeil rechts", ["-k", "Right"]), ("w", ["-k", "w"]), ("a", ["-k", "a"]), ("s", ["-k", "s"]), ("d", ["-k", "d"]),
    *[(str(i), ["-k", str(i)]) for i in range(10)],
    ("leertaste", ["-k", "space"]), ("escape", ["-k", "Escape"]), ("slash", ["-k", "slash"]),
    ("umschalt+a", ["-M", "shift", "-k", "a", "-m", "shift"]), ("umschalt+w", ["-M", "shift", "-k", "w", "-m", "shift"]),
    ("f1", ["-k", "F1"]), ("enter", ["-k", "Return"]), ("tab", ["-k", "Tab"]),
]


def key_events(d, t0):
    return [{k: e.get(k) for k in ("t", "type", "key", "keystroke", "char", "held", "mods", "focused")}
            for e in lab.events_since(d, t0, {"down", "up"})]


def main():
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.5)
    lab.guard()
    lab.do("focuslab.debug:clear")
    out = {"keys": [], "hold": {}, "repeat_setting": lab.hypr("getoption", "input:repeat_rate").split()[1:2] + lab.hypr("getoption", "input:repeat_delay").split()[1:2]}
    for name, args in KEYS:
        if not lab.dump()["focused"]:
            lab.do("focuslab.focus")
            time.sleep(0.2)
        t0 = lab.now_ms()
        lab.wtype(*args)
        time.sleep(0.25)
        d = lab.dump()
        out["keys"].append({"name": name, "wtype": args, "events": key_events(d, t0), "focused_after": d["focused"], "mode_after": d["mode"]})
        if d["mode"] != "walk":
            lab.do("focuslab.debug:close")
            time.sleep(0.2)
    # hold one key 1.5 s
    lab.do("focuslab.focus"); time.sleep(0.2)
    t0 = lab.now_ms()
    lab.wtype("-P", "w", "-s", "1500", "-p", "w")
    time.sleep(0.3)
    d = lab.dump()
    ev = key_events(d, t0)
    downs = [e for e in ev if e["type"] == "down"]
    held = [e for e in downs if e["held"]]
    ups = [e for e in ev if e["type"] == "up"]
    gaps = [b["t"] - a["t"] for a, b in zip(downs, downs[1:])]
    steps = [e for e in lab.events_since(d, t0, {"step"})]
    out["hold"]["one"] = {"downs": len(downs), "repeats": len(held), "ups": len(ups),
                          "first_repeat_ms": (held[0]["t"] - downs[0]["t"]) if held else None,
                          "repeat_gap_median_ms": statistics.median(gaps[1:]) if len(gaps) > 1 else None,
                          "repeat_gap_min_max": [min(gaps[1:]), max(gaps[1:])] if len(gaps) > 1 else None,
                          "hold_to_up_ms": (ups[-1]["t"] - downs[0]["t"]) if ups else None,
                          "steps": len(steps), "player_after": d["player"]}
    # hold two keys: w, then d, release d, release w
    t0 = lab.now_ms()
    lab.wtype("-P", "w", "-s", "600", "-P", "d", "-s", "600", "-p", "d", "-s", "600", "-p", "w")
    time.sleep(0.3)
    d = lab.dump()
    ev = key_events(d, t0)
    seq = []
    for e in ev:
        tag = f"{e['type']}:{e['key']}{'*' if e.get('held') else ''}"
        if seq and seq[-1][0] == tag:
            seq[-1][1] += 1
        else:
            seq.append([tag, 1])
    out["hold"]["two"] = {"sequence": seq, "steps": [s["player"] for s in lab.events_since(d, t0, {"step"})][:3] + ["..."],
                          "step_dirs": summarize_steps(lab.events_since(d, t0, {"step"})), "held_after": d["held"]}
    lab.save("a1_keys.json", out)
    for k in out["keys"]:
        print(k["name"], [(e["type"], e["key"], e["keystroke"], e["char"], e["mods"]) for e in k["events"]], "focused" if k["focused_after"] else "NOT FOCUSED", k["mode_after"])
    print(out["hold"])


def summarize_steps(steps):
    dirs = []
    for a, b in zip(steps, steps[1:]):
        dx, dy = b["player"][0] - a["player"][0], b["player"][1] - a["player"][1]
        dirs.append({(0, -1): "hoch", (1, 0): "rechts", (0, 1): "runter", (-1, 0): "links"}.get((dx, dy), "steht"))
    out = []
    for x in dirs:
        if out and out[-1][0] == x:
            out[-1][1] += 1
        else:
            out.append([x, 1])
    return out


if __name__ == "__main__":
    main()
