#!/usr/bin/env python3
"""S2 B6/B7: terminal over the map. Dialog: type at once, Esc to the program, every way to close and
where the keyboard goes. Window and layout stack compared. Needs the window visible and active."""
import json
import time

import lab

ALL = "start,command,overlay,click,focused,lost,terminal"
CHORD = {"ctrl-shift-w": ["-M", "ctrl", "-M", "shift", "-k", "w", "-m", "shift", "-m", "ctrl"],
         "ctrl-shift-x": ["-M", "ctrl", "-M", "shift", "-k", "x", "-m", "shift", "-m", "ctrl"],
         "ctrl-shift-y": ["-M", "ctrl", "-M", "shift", "-k", "y", "-m", "shift", "-m", "ctrl"]}


def tabs():
    return sum(len(s["tabs"]) for s in json.loads(lab.dev("ls"))["spaces"])


def wait_screen(term, needle, timeout=3.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if needle in lab.screen(term, 30):
            return round((time.time() - t0) * 1000)
        time.sleep(0.02)
    return None


def probe():
    t0 = lab.now_ms()
    lab.wtype("-k", "d")
    time.sleep(0.25)
    d = lab.dump()
    return bool(lab.events_since(d, t0, {"down"})), d


def type_marker(term, mark):
    lab.wtype(f"echo {mark}")
    lab.wtype("-k", "Return")
    return wait_screen(term, f"\n{mark}") is not None or mark in lab.screen(term, 30).split("echo")[-1]


def open_dialog(term, kind="dialog"):
    t0 = time.time()
    lab.do(f"focuslab.open-terminal:{term}:{kind}")
    return t0


def close_methods(term):
    W = lab.status
    return {
        "ctrl-shift-w (mitgeliefert: tab.close)": ("s2f-init", lambda: lab.wtype(*CHORD["ctrl-shift-w"])),
        "ctrl-shift-x (mitgeliefert: pane.close)": ("s2f-init", lambda: lab.wtype(*CHORD["ctrl-shift-x"])),
        "ctrl-shift-w in layout:<karte> auf focuslab.close-terminal": ("s2f-both", lambda: lab.wtype(*CHORD["ctrl-shift-w"])),
        "closeOverlay(id) über focuslab.close-terminal von außen": ("s2f-both", lambda: lab.do("focuslab.close-terminal")),
        "overlay.close (App-Befehl)": ("s2f-both", lambda: lab.do("overlay.close")),
        "Klick neben den Dialog": ("s2f-both", lambda: lab.click(0.02, 0.5)),
        "Klick auf ✕ in der Leiste": ("s2f-both", lambda: lab.click(0.95 - 22 / 1516, 0.075 + 17 / 818)),
        "Escape (soll nicht schließen)": ("s2f-both", lambda: lab.wtype("-k", "Escape")),
    }


def main():
    out = {"dialog": {}, "close": {}, "window": {}, "stack": {}}
    term = lab.shell_terminal()
    out["terminal"] = term
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.2)
    lab.do("focuslab.debug:paths:" + ALL)
    lab.do("focuslab.focus")
    time.sleep(0.3)
    lab.hc("keys", term, "ctrl+u")

    # --- dialog: type at once, Esc and a terminal-excluded chord reach the program
    t0 = open_dialog(term)
    lab.wtype("echo sofort-1")
    lab.wtype("-k", "Return")
    ms = wait_screen(term, "\nsofort-1")
    out["dialog"]["type_at_once_ms_from_open"] = round((time.time() - t0) * 1000) if ms is not None else None
    d = lab.dump()
    out["dialog"]["map_focused_while_open"] = d["focused"]
    out["dialog"]["app_focused_while_open"] = d["app_focused"]
    lab.wtype("cat -v")
    lab.wtype("-k", "Return")
    time.sleep(0.3)
    t1 = lab.now_ms()
    lab.wtype("-k", "Escape")
    lab.wtype(*CHORD["ctrl-shift-y"])
    lab.wtype("-k", "Return")
    time.sleep(0.4)
    scr = lab.screen(term, 6)
    out["dialog"]["escape_and_ctrl_shift_y_in_cat_v"] = scr.splitlines()[-3:]
    out["dialog"]["overlay_still_open_after_escape"] = lab.status()["overlays"]
    d = lab.dump()
    out["dialog"]["focuslab_got_chord"] = [e for e in lab.events_since(d, t1, {"chord", "command"}) if e["type"] == "chord" or "chord" in e.get("c", "")]
    lab.hc("keys", term, "ctrl+c")
    time.sleep(0.2)
    lab.do("focuslab.close-terminal")
    time.sleep(0.5)

    # --- every way to close: raw (no refocus paths) and with the pattern
    for name, (layout, fn) in close_methods(term).items():
        rows = {}
        for mode in ["roh", "muster"]:
            if lab.status()["layout"] != layout:
                lab.do("layout.switch", {"name": layout})
                time.sleep(1.2)
            lab.do("focuslab.debug:paths:" + ("" if mode == "roh" else ALL))
            lab.do("focuslab.focus") if mode == "muster" else None
            time.sleep(0.2)
            n_tabs = tabs()
            open_dialog(term)
            time.sleep(0.6)
            t0 = lab.now_ms()
            fn()
            time.sleep(0.6)
            st = lab.status()
            reached, d = probe()
            ev = lab.events_since(d, t0)
            rows[mode] = {"overlays_after": st["overlays"], "tabs_before": n_tabs, "tabs_after": tabs(),
                          "map_focused": d["focused"], "key_reaches_map": reached,
                          "termbar_close_seen": any(e.get("c", "").startswith("closed:") for e in ev),
                          "refocus": [e.get("why") for e in ev if e["type"] == "refocus"]}
            if st["overlays"]:
                lab.do("focuslab.close-terminal")
                time.sleep(0.4)
            if mode == "roh":
                lab.do("focuslab.debug:paths:" + ALL)
                lab.do("focuslab.focus")
                time.sleep(0.3)
            lab.hc("keys", term, "ctrl+u")
            print(name, mode, {k: rows[mode][k] for k in ("overlays_after", "tabs_before", "tabs_after", "map_focused", "termbar_close_seen", "refocus")})
        out["close"][name] = rows

    # --- the program ends: the dialog closes by itself
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.2)
    lab.do("focuslab.debug:paths:" + ALL)
    lab.do("focuslab.focus")
    time.sleep(0.2)
    tmp = json.loads(lab.hc("run", "--bg", "--json", "--name", "s2tmp", "--no-parent", "--", "bash", "--norc", "--noprofile", "-i"))["address"]
    time.sleep(0.5)
    open_dialog(tmp)
    time.sleep(0.6)
    t0 = lab.now_ms()
    lab.wtype("exit")
    lab.wtype("-k", "Return")
    time.sleep(0.8)
    reached, d = probe()
    out["close"]["Programm endet (exit)"] = {"muster": {"overlays_after": lab.status()["overlays"], "map_focused": d["focused"], "key_reaches_map": reached,
                                                       "termbar_close_seen": any(e.get("c", "").startswith("closed:") for e in lab.events_since(d, t0))}}
    print("exit", out["close"]["Programm endet (exit)"])

    # --- kind: window
    lab.do("focuslab.debug:paths:" + ALL)
    lab.do("focuslab.focus")
    time.sleep(0.2)
    t0 = time.time()
    lab.do(f"focuslab.open-terminal:{term}:window")
    time.sleep(0.5)
    reached, d = probe()
    out["window"]["map_keeps_keyboard_on_open"] = reached and d["focused"]
    lab.do("focuslab.debug:paths:")            # the map's mode is "terminal": no refocus anyway
    lab.click(0.5, 0.6)                         # into the window's terminal
    time.sleep(0.4)
    t1 = time.time()
    lab.wtype("echo fenster-1")
    lab.wtype("-k", "Return")
    out["window"]["type_after_click_ms"] = wait_screen(term, "\nfenster-1")
    out["window"]["click_to_text_ms"] = round((time.time() - t1) * 1000)
    lab.wtype("-k", "Escape")
    time.sleep(0.3)
    out["window"]["open_after_escape"] = lab.status()["overlays"]
    lab.click(0.02, 0.5)
    time.sleep(0.4)
    out["window"]["open_after_click_beside"] = lab.status()["overlays"]
    out["window"]["map_focused_after_click_beside"] = lab.dump()["focused"]
    lab.do("focuslab.debug:paths:" + ALL)
    t0 = lab.now_ms()
    lab.do("focuslab.close-terminal")
    time.sleep(0.6)
    reached, d = probe()
    out["window"]["after_close"] = {"overlays": lab.status()["overlays"], "map_focused": d["focused"], "key_reaches_map": reached,
                                    "refocus": [e.get("why") for e in lab.events_since(d, t0) if e["type"] == "refocus"]}
    lab.hc("keys", term, "ctrl+u")
    print("window", out["window"])

    lab.save("b6_overlay.json", out)


def stack_test():
    out = lab.read_json(f"{lab.RESULTS}/b6_overlay.json") or {}
    st = {}
    has_space = bool(json.loads(lab.dev("ls"))["spaces"])
    agent = lab.do("tab.new" if has_space else "space.new", {("name" if has_space else "tab"): "s2agent", "argv": ["bash", "--norc", "--noprofile", "-c",
                    "printf '\\033]7501;state=idle:app=s2fake\\033\\\\'; exec bash --norc --noprofile -i"]})
    time.sleep(1.0)
    addr = agent.get("terminal")
    st["agent"] = addr
    st["agents_seen"] = [t.get("status") for t in json.loads(lab.hc("ls", "--json"))["terminals"] if t["address"] == addr]
    lab.do("layout.switch", {"name": "s2stack"})
    time.sleep(1.5)
    lab.do("focuslab.debug:paths:command")
    lab.do("focuslab.focus")
    time.sleep(0.3)
    lab.do("focuslab.debug:paths:")             # the test drives the stack itself
    time.sleep(0.2)
    t0 = time.time()
    lab.do("agent.focus", {"terminal": addr})
    lab.do("layout.select", {"stack": "views", "child": "agent"})
    lab.wtype("echo stapel-1")
    lab.wtype("-k", "Return")
    ms = wait_screen(addr, "\nstapel-1")
    st["type_at_once_ms_from_select"] = round((time.time() - t0) * 1000) if ms is not None else None
    st["command_to_hidden_map"] = lab.do("focuslab.debug:dump")
    st["status_while_agent_shown"] = {k: lab.status()[k] for k in ("agent", "focused_pane", "overlays")}
    lab.do("layout.select", {"stack": "views", "child": "map"})
    time.sleep(0.5)
    reached, d = probe()
    st["back_to_map_raw"] = {"map_focused": d["focused"], "key_reaches_map": reached,
                             "refocus": [e.get("why") for e in d["events"] if e["type"] in ("refocus", "refocus-skipped")][-3:]}
    lab.do("focuslab.debug:paths:command")
    lab.do("focuslab.focus")
    time.sleep(0.3)
    reached, d = probe()
    st["back_to_map_after_focus_command"] = {"map_focused": d["focused"], "key_reaches_map": reached}
    lab.do("focuslab.debug:paths:" + ALL)
    print("stack", st)
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.0)
    lab.hc("kill", addr)
    out["stack"] = st
    lab.save("b6_overlay.json", out)


def stack_hazard():
    """With the lost check on, a hidden map (other stack child shown) takes the keyboard from the agent block."""
    out = lab.read_json(f"{lab.RESULTS}/b6_overlay.json") or {}
    term = lab.fake_agent()
    lab.do("layout.switch", {"name": "s2stack"})
    time.sleep(1.5)
    lab.do("focuslab.debug:paths:" + ALL)
    lab.do("focuslab.focus")
    time.sleep(0.3)
    lab.do("agent.focus", {"terminal": term})
    lab.do("layout.select", {"stack": "views", "child": "agent"})
    time.sleep(0.3)
    lab.wtype("echo frueh-1")
    lab.wtype("-k", "Return")
    time.sleep(1.5)
    lab.wtype("echo spaet-1")
    lab.wtype("-k", "Return")
    time.sleep(0.4)
    scr = lab.screen(term, 10)
    lab.do("layout.select", {"stack": "views", "child": "map"})
    time.sleep(0.4)
    d = lab.dump()
    out["stack_hazard"] = {"early_reached_agent": "\nfrueh-1" in scr, "late_reached_agent": "\nspaet-1" in scr,
                           "map_refocus_while_hidden": [e.get("why") for e in d["events"] if e["type"] == "refocus"][-4:]}
    print(out["stack_hazard"])
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.0)
    lab.save("b6_overlay.json", out)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["stack"]:
        stack_test()
    elif sys.argv[1:] == ["hazard"]:
        stack_hazard()
    else:
        main(); stack_test(); stack_hazard()
