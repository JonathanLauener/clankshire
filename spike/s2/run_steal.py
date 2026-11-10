#!/usr/bin/env python3
"""S2 A3: who takes the keyboard from the map, where it ends up, and which return path brings it
back. Needs the window visible and active (real keys and clicks). Layout s2f-both, keys.test.json."""
import json
import time

import lab

ALL = "start,command,overlay,click,focused,lost,terminal"


def reset():
    for _ in range(3):
        if not lab.status()["overlays"]:
            break
        lab.do("overlay.close")
        time.sleep(0.3)
    lab.do("focuslab.debug:paths:" + ALL)
    lab.do("focuslab.focus")
    time.sleep(0.3)


def probe():
    t0 = lab.now_ms()
    lab.wtype("-k", "d")
    time.sleep(0.25)
    d = lab.dump()
    return bool(lab.events_since(d, t0, {"down"})), d


def state(label):
    reached, d = probe()
    st = lab.status()
    return {"at": label, "map_focused": d["focused"], "key_reaches_map": reached, "overlays": st["overlays"],
            "app_focused": d["app_focused"], "tab": st["tab"], "focused_pane": st["focused_pane"]}


def steal_ext_tab_new():
    lab.do("tab.new", {})
    time.sleep(0.8)


def steal_mod_tab_new():
    lab.do("focuslab.debug:run:tab.new")
    time.sleep(0.8)


def steal_palette():
    lab.do("app.palette")
    time.sleep(0.5)
    d = lab.dump()
    lab.wtype("-k", "Escape")
    time.sleep(0.5)
    return {"while_open_map_focused": d["focused"]}


def steal_palette_key():
    lab.wtype("-M", "ctrl", "-M", "shift", "-k", "p", "-m", "shift", "-m", "ctrl")
    time.sleep(0.5)
    d = lab.dump()
    lab.wtype("-k", "Escape")
    time.sleep(0.5)
    return {"while_open_map_focused": d["focused"], "overlays_open": lab.status()["overlays"]}


def steal_settings():
    lab.do("app.settings")
    time.sleep(0.6)
    st = lab.status()["overlays"]
    d = lab.dump()
    lab.wtype("-k", "Escape")
    time.sleep(0.5)
    still = lab.status()["overlays"]
    if still:
        lab.do("overlay.close")
        time.sleep(0.4)
    return {"while_open_map_focused": d["focused"], "overlays_open": st, "after_escape": still}


def steal_help():
    lab.do("app.help")
    time.sleep(0.5)
    st = lab.status()["overlays"]
    d = lab.dump()
    lab.wtype("-k", "Escape")
    time.sleep(0.5)
    still = lab.status()["overlays"]
    if still:
        lab.do("app.help")
        time.sleep(0.4)
    return {"while_open_map_focused": d["focused"], "overlays_open": st, "after_escape": still}


def steal_terminal_dialog():
    lab.do("focuslab.open-terminal:" + TERM)
    time.sleep(0.6)
    d = lab.dump()
    lab.do("overlay.close")           # app command, not the mod's own close-terminal
    time.sleep(0.6)
    return {"while_open_map_focused": d["focused"]}


def steal_kill_tab_terminal():
    lab.do("tab.new", {})
    time.sleep(0.8)
    lab.do("focuslab.focus")
    time.sleep(0.3)
    terms = json.loads(lab.hc("ls", "--json"))["terminals"]
    victim = [t["address"] for t in terms if t["address"] != TERM and t.get("state") == "live"][-1]
    lab.hc("kill", victim)
    time.sleep(0.8)
    return {"killed": victim}


def steal_click_bar():
    lab.click(0.5, 1 - 11 / 818)
    time.sleep(0.4)


STEALERS = {
    "tab.new von außen": steal_ext_tab_new,
    "tab.new aus dem Mod": steal_mod_tab_new,
    "Befehlspalette (app.palette, Esc)": steal_palette,
    "Befehlspalette (ctrl-shift-p, Esc)": steal_palette_key,
    "Einstellungen (app.settings, Esc)": steal_settings,
    "Tastenhilfe (app.help, Esc)": steal_help,
    "Terminal-Dialog, geschlossen mit overlay.close": steal_terminal_dialog,
    "Terminal in einem Tab endet (hc kill)": steal_kill_tab_terminal,
    "Klick auf die Leiste unter der Karte": steal_click_bar,
}


def main():
    global TERM
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.5)
    lab.guard()
    TERM = lab.shell_terminal()
    out = {"terminal": TERM, "stealers": {}, "return_paths": {}}
    for name, fn in STEALERS.items():
        rows = {}
        for mode in ["none", "all"]:
            reset()
            lab.do("focuslab.debug:paths:" + ("" if mode == "none" else ALL))
            time.sleep(0.2)
            t0 = lab.now_ms()
            extra = fn() or {}
            row = state("nach dem Ereignis")
            row.update(extra)
            d = lab.dump()
            row["log"] = [{k: e.get(k) for k in ("type", "why", "c", "before", "focused")} for e in lab.events_since(d, t0, {"refocus", "refocus-skipped", "refocus-blocked", "focused-changed", "command", "overlay-gone", "held-cleared"})]
            if mode == "all" and not row["map_focused"]:
                time.sleep(1.2)                # the lost check runs every 500 ms
                row["after_1200ms"] = state("1,2 s später")["map_focused"]
            if mode == "none" and not row["map_focused"]:
                lab.do("focuslab.debug:paths:command")
                time.sleep(0.2)
                lab.wtype("-M", "ctrl", "-M", "shift", "-k", "space", "-m", "shift", "-m", "ctrl")
                time.sleep(0.3)
                row["after_ctrl_shift_space"] = state("nach ctrl-shift-space")["key_reaches_map"]
            rows[mode] = row
            print(name, mode, {k: row[k] for k in ("map_focused", "key_reaches_map")}, row.get("after_ctrl_shift_space", ""), row.get("after_1200ms", ""), extra)
        out["stealers"][name] = rows
    # Return paths, one at a time (others off), after a stealer that leaves the window root focused.
    for path, how in [("command", "do"), ("command", "chord"), ("click", "click"), ("focused", "auto"), ("lost", "auto")]:
        reset()
        lab.do("focuslab.debug:paths:" + path)
        time.sleep(0.2)
        if path == "lost":
            steal_palette()
        else:
            steal_mod_tab_new()
        before = {"map_focused": lab.dump()["focused"]}
        if how == "do":
            lab.do("focuslab.focus")
        elif how == "chord":
            lab.wtype("-M", "ctrl", "-M", "shift", "-k", "space", "-m", "shift", "-m", "ctrl")
        elif how == "click":
            lab.click(0.5, 0.5)
        time.sleep(1.2 if path == "lost" else 0.4)
        after = state("nachher")
        out["return_paths"][f"{path}/{how}"] = {"before": before["map_focused"], "after": after["map_focused"], "key_after": after["key_reaches_map"]}
        print("return", path, how, out["return_paths"][f"{path}/{how}"])
    reset()
    lab.save("a3_steal.json", out)


if __name__ == "__main__":
    main()
