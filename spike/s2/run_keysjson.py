#!/usr/bin/env python3
"""S2 A5: keys.json sections. mod:<map> chord and Tab, emergency chord in layout:<map>, a "terminal"
entry switching a binding off, the layout toggle chord. Uses spike/s2/keys.test.json (copied into the
instance home; keys.json reloads live). Needs the window visible and active."""
import time

import lab

ALL = "start,command,overlay,click,focused,lost,terminal"


def chord(*mods_and_key):
    *mods, key = mods_and_key
    args = []
    for m in mods:
        args += ["-M", m]
    args += ["-k", key]
    for m in reversed(mods):
        args += ["-m", m]
    lab.wtype(*args)


def map_events(t0, types):
    return [{k: e.get(k) for k in ("type", "c", "chord", "key", "keystroke", "why")} for e in lab.events_since(lab.dump(), t0, types)]


def main():
    out = {}
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.2)
    lab.do("focuslab.debug:paths:" + ALL)
    lab.do("focuslab.focus")
    time.sleep(0.3)
    term = lab.shell_terminal()
    lab.hc("keys", term, "ctrl+u")

    # mod section: Tab and a chord reach nextCommand, the map keeps the keyboard
    t0 = lab.now_ms()
    lab.wtype("-k", "Tab")
    chord("ctrl", "e")
    chord("ctrl", "shift", "y")                 # bound in global and mod:focuslab: mod wins
    time.sleep(0.4)
    d = lab.dump()
    out["mod_section"] = {"events": map_events(t0, {"command", "down", "up"}), "map_focused_after_tab": d["focused"]}

    # emergency chords in layout:<map> while the keyboard is on the window root (paths off)
    for name, keys in [("ctrl-shift-space", ("ctrl", "shift", "space")), ("f1", ("F1",))]:
        lab.do("focuslab.debug:paths:")
        lab.do("focuslab.debug:run:tab.new")
        time.sleep(0.8)
        lost = not lab.dump()["focused"]
        lab.do("focuslab.debug:paths:command")
        time.sleep(0.2)
        chord(*keys)
        time.sleep(0.4)
        out[f"emergency_{name}"] = {"keyboard_was_lost": lost, "map_focused_after": lab.dump()["focused"]}
        lab.do("focuslab.debug:paths:" + ALL)

    # inside the terminal dialog: what reaches the program (cat -v), what reaches the map
    lab.do(f"focuslab.open-terminal:{term}")
    time.sleep(0.6)
    lab.wtype("cat -v")
    lab.wtype("-k", "Return")
    time.sleep(0.3)
    # Each probe key is followed by a plain letter, so the program's line shows what came through.
    # (ctrl-shift-u is fcitx5's Unicode entry here and swallows the next keys: never use it.)
    probes = [("a", ("a",)), ("alt-y: global + terminal \"terminal\"", ("alt", "y")), ("b", ("b",)),
              ("alt-t: nur global", ("alt", "t")), ("c", ("c",)), ("f1: layout + terminal \"terminal\"", ("F1",)),
              ("d", ("d",)), ("escape", ("Escape",)), ("e", ("e",)), ("ctrl-shift-y: global, mod, terminal \"terminal\"", ("ctrl", "shift", "y")),
              ("f", ("f",))]
    rows = {"map_got": {}}
    for name, keys in probes:
        t0 = lab.now_ms()
        chord(*keys)
        time.sleep(0.25)
        got = [e.get("c") for e in lab.events_since(lab.dump(), t0, {"command"}) if not e["c"].startswith("debug")]
        if len(name) > 1:
            rows["map_got"][name] = got
    lab.wtype("-k", "Return")
    time.sleep(0.3)
    rows["program_line_cat_v"] = lab.screen(term, 3).splitlines()[-1]
    rows["overlay_open_after_escape"] = bool(lab.status()["overlays"])
    out["in_terminal_dialog"] = rows
    lab.hc("keys", term, "ctrl+c")
    time.sleep(0.2)
    # the emergency chord inside the dialog: closes the terminal, map gets the keyboard
    t0 = lab.now_ms()
    chord("ctrl", "shift", "space")
    time.sleep(0.5)
    d = lab.dump()
    out["ctrl_shift_space_in_dialog"] = {"overlays": lab.status()["overlays"], "map_focused": d["focused"], "mode": d["mode"]}

    # layout toggle: layout:<map> ctrl-shift-g -> main, global ctrl-shift-g -> map layout
    seq = []
    for _ in range(2):
        chord("ctrl", "shift", "g")
        time.sleep(1.5)
        seq.append(lab.status()["layout"])
    out["toggle_ctrl_shift_g"] = seq
    if lab.status()["layout"] != "s2f-both":
        lab.do("layout.switch", {"name": "s2f-both"})
        time.sleep(1.2)
    print(out)
    lab.save("a5_keysjson.json", out)


if __name__ == "__main__":
    main()
