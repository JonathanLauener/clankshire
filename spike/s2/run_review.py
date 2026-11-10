#!/usr/bin/env python3
"""S2 review: repeats the reviewers' findings on plan/facts/S2.md (instance s2).

  python3 spike/s2/run_review.py <case> <label> [args]

Every case prints its rows and saves them under results/review_<case>_<label>.json. Real keys and
clicks only while the test window is active (lab.guard). Cases:
  tab [restarts]        Tab after an app start, then after a keys.json reload (touch)
  held_inactive [n]     key held, window loses activation before the release (own foot window s2-sink)
  palette_term_end [n]  palette or settings open, the focused tab's terminal ends
  start                 restart with s2f-{init,delay,none,both}: focus trace and a real key
  back [n]              palette/settings/help closed with Esc: when does the map have the keyboard again
  dump_race             a parallel reader while 300 dumps are written; drive.sh stamp on an empty file
  orphan                terminal dialog, then ctrl-shift-g twice (layout away and back), then a hot reload
  term_lost             terminal dialog, palette/settings/help over it, a click on the bar: does typing reach the terminal
  exit_tab              exit in a tab terminal (tab.new argv) and in an hc run --no-parent shell
  atonce                type right after open-terminal (0, 5, 20, 50 ms)
  window_close          kind window with and without the layout binding for ctrl-shift-w
  cost                  CPU with a terminal that writes 30 lines/s: world + dialog vs focuslab + dialog
  music_reload          s2lab music, then a hot reload of s2lab: does the old mpv stay?
"""
import json
import os
import subprocess
import sys
import threading
import time

import lab

ALL = "start,command,overlay,click,focused,lost,terminal"
TOASTS = ("toast", "s2toast")
ENV_APP = dict(lab.ENV, HERDR_APP_HOME=lab.HOME, HC_SESSION=f"castle-{lab.INST}")


def chord(*mk):
    *mods, key = mk
    a = []
    for m in mods:
        a += ["-M", m]
    a += ["-k", key]
    for m in reversed(mods):
        a += ["-m", m]
    return a


def foreign_overlays():
    return [o for o in lab.status()["overlays"] if o not in TOASTS]


def reset(paths=ALL):
    for _ in range(4):
        if not foreign_overlays():
            break
        lab.do("overlay.close")
        time.sleep(0.3)
    lab.do("focuslab.debug:paths:" + paths)
    lab.do("focuslab.focus")
    time.sleep(0.3)


def restart(layout=None):
    lab.dev("stop")
    time.sleep(0.5)
    if layout:
        p = os.path.join(lab.HOME, "shared.json")
        with open(p) as f:
            sh = json.load(f)
        sh["layout"] = layout
        with open(p, "w") as f:
            json.dump(sh, f)
    subprocess.run([lab.DEV, "start"], env=dict(lab.ENV, FOCUS="1"), check=True, capture_output=True)
    time.sleep(2.5)


def ensure_layout(name):
    if lab.status()["layout"] != name:
        lab.do("layout.switch", {"name": name})
        time.sleep(1.5)


def tabs():
    return [(t["name"], [x["terminal"] for x in t["terminals"]]) for s in json.loads(lab.dev("ls"))["spaces"] for t in s["tabs"]]


def has_space():
    return bool(json.loads(lab.dev("ls"))["spaces"])


def new_tab(argv=None, name=None):
    a = {}
    if argv:
        a["argv"] = argv
    if name:
        a["name"] = name
    if has_space():
        r = lab.do("tab.new", a)
    else:
        if name:
            a["tab"] = a.pop("name")
        r = lab.do("space.new", a)
    time.sleep(1.0)
    return r.get("terminal")


def probe(key="d", wait=0.25):
    t0 = lab.now_ms()
    lab.wtype("-k", key)
    time.sleep(wait)
    d = lab.dump()
    return bool(lab.events_since(d, t0, {"down"})), d


def save(case, label, obj):
    lab.save(f"review_{case}_{label}.json", obj)


# ---- F1: Tab ----------------------------------------------------------------------------------
def tab_once():
    reset()
    t0 = lab.now_ms()
    lab.wtype("-k", "Tab")
    time.sleep(0.1)
    f100 = lab.dump()["focused"]
    time.sleep(0.7)
    d = lab.dump()
    e = lab.events_since(d, t0)
    return {"focused_100ms": f100, "tab_cmds": sum(1 for x in e if x["type"] == "command" and x["c"] == "tab"),
            "tab_actions": sum(1 for x in e if x["type"] == "tab"),
            "ups": [x.get("key") for x in e if x["type"] == "up"], "downs": [x.get("key") for x in e if x["type"] == "down"],
            "refocus": [(x["why"], x["t"] - t0) for x in e if x["type"] == "refocus"]}


def case_tab(label, restarts="2"):
    rows = []
    for i in range(int(restarts)):
        restart("s2f-both")
        lab.guard()
        for _ in range(2):
            r = dict(when=f"nach Neustart {i + 1}", **tab_once())
            print(json.dumps(r))
            rows.append(r)
    os.utime(os.path.join(lab.HOME, "keys.json"))
    time.sleep(1.5)
    for _ in range(2):
        r = dict(when="nach touch keys.json", **tab_once())
        print(json.dumps(r))
        rows.append(r)
    save("tab", label, {"keys_json_has_tab": "tab" in json.load(open(os.path.join(lab.HOME, "keys.json"))).get("mod:focuslab", {}), "rows": rows})


# ---- F2: held key, window inactive -----------------------------------------------------------
def sink_pid():
    for c in json.loads(lab.hypr("clients", "-j")):
        if c.get("title") == "s2-sink":
            return c["pid"]
    lab.hypr("dispatch", 'hl.dsp.exec_cmd("foot --title s2-sink sh -c \'sleep 900\'", { workspace = "9 silent" })')
    for _ in range(30):
        time.sleep(0.2)
        for c in json.loads(lab.hypr("clients", "-j")):
            if c.get("title") == "s2-sink":
                return c["pid"]
    raise RuntimeError("no sink window")


def focus_pid(pid):
    lab.hypr("dispatch", f'hl.dsp.focus({{ window = "pid:{pid}" }})')
    time.sleep(0.4)


def case_held_inactive(label, n="2"):
    sink = sink_pid()
    hp = lab.app_pid()
    rows = []
    for _ in range(int(n)):
        focus_pid(hp)
        reset()
        lab.do("focuslab.debug:tp:10,10")
        lab.guard()
        t0 = lab.now_ms()
        p = subprocess.Popen(["wtype", "-P", "d", "-s", "1500", "-p", "d"], env=lab.ENV)
        time.sleep(0.45)
        ts = lab.now_ms()
        focus_pid(sink)
        p.wait()
        tr = lab.now_ms()
        time.sleep(1.5)
        d = lab.dump()
        e = lab.events_since(d, t0)
        row = {"window_active": d["window_active"], "focused": d["focused"], "held": d["held"], "player": d["player"],
               "ups": [x["t"] - ts for x in e if x["type"] == "up"],
               "cleared": [(x["why"], x["t"] - ts) for x in e if x["type"] == "held-cleared"],
               "steps_after_release": len([x for x in e if x["type"] == "step" and x["t"] > tr])}
        focus_pid(hp)
        lab.guard()
        lab.wtype("-k", "w")
        time.sleep(0.4)
        row["after_return_tap_w_held"] = lab.dump()["held"]
        if row["after_return_tap_w_held"]:
            lab.wtype("-k", "d")
            time.sleep(0.3)
        print(json.dumps(row))
        rows.append(row)
    subprocess.run(["kill", str(sink)])
    focus_pid(hp)
    save("held_inactive", label, rows)


# ---- F3: palette open, focused terminal ends ---------------------------------------------------
def case_palette_term_end(label, n="1"):
    rows = []
    for opener in (["app.palette", "app.settings"] * int(n)):
        reset()
        term = new_tab()
        time.sleep(0.5)
        reset()
        lab.do(opener)
        time.sleep(0.6)
        t0 = lab.now_ms()
        lab.hc("send", term, "exit\n")
        time.sleep(1.0)
        d = lab.dump()
        ov = lab.status()["overlays"]
        lab.guard()
        reached, _ = probe()
        lab.wtype("-k", "Escape")
        time.sleep(1.5)
        row = {"opener": opener, "terminal": term, "overlays_after_exit": ov, "focused": d["focused"],
               "refocus": [(x["why"], x["t"] - t0) for x in lab.events_since(d, t0, {"refocus"})],
               "lost_checks": [x.get("open") for x in lab.events_since(d, t0, {"lost-check", "focused-check"})],
               "real_key_reached_map": reached, "overlays_after_escape": lab.status()["overlays"]}
        print(json.dumps(row))
        rows.append(row)
        reset()
    save("palette_term_end", label, rows)


# ---- F4: start --------------------------------------------------------------------------------
def case_start(label):
    rows = []
    for v in ["init", "delay", "none", "both"]:
        restart(f"s2f-{v}")
        if not lab.ours_active():
            rows.append({"layout": f"s2f-{v}", "error": "window not active"})
            continue
        reached, d = probe()
        first = d["events"][0]["t"] if d["events"] else 0
        row = {"layout": f"s2f-{v}", "paths": d["paths"], "has_space": has_space(), "key_reaches_map": reached,
               "trace": [(s["at"], s["ms"], s["focused"], s["active"]) for s in d["focus_trace"]],
               "early": [(x["t"] - first, x["type"], x.get("why")) for x in d["events"][:6]]}
        print(json.dumps(row))
        rows.append(row)
    save("start", label, rows)


# ---- F5: back after palette/settings/help ------------------------------------------------------
def case_back(label, n="2"):
    rows = []
    openers = {"palette": lambda: lab.do("app.palette"), "settings": lambda: lab.do("app.settings"), "help": lambda: lab.do("app.help")}
    for _ in range(int(n)):
        for name, op in openers.items():
            reset()
            op()
            time.sleep(0.5)
            lab.guard()
            tc = lab.now_ms()
            lab.wtype("-k", "Escape")
            time.sleep(1.0)
            d = lab.dump()
            back = [x["t"] - tc for x in lab.events_since(d, tc, {"refocus"})]
            row = {"case": name, "refocus_ms_after_esc": back[0] if back else None, "focused": d["focused"]}
            print(json.dumps(row))
            rows.append(row)
    probes = []
    for _ in range(3 * int(n)):
        reset()
        lab.do("app.palette")
        time.sleep(0.5)
        lab.guard()
        lab.wtype("-k", "Escape")
        time.sleep(0.1)
        r, _ = probe(wait=0.8)
        probes.append(r)
    print("key 100 ms after Esc reached the map:", probes)
    save("back", label, {"rows": rows, "key_100ms_after_esc": probes})


# ---- F6: dump race ----------------------------------------------------------------------------
def case_dump_race(label):
    path = os.path.join(lab.DATA, "focuslab", "dump.json")
    stop = [False]
    s = {"reads": 0, "empty": 0, "bad": 0}

    def reader():
        while not stop[0]:
            try:
                b = open(path, "rb").read()
            except OSError:
                s["missing"] = s.get("missing", 0) + 1
                continue
            s["reads"] += 1
            if not b:
                s["empty"] += 1
            else:
                try:
                    json.loads(b)
                except ValueError:
                    s["bad"] += 1

    t = threading.Thread(target=reader)
    t.start()
    for _ in range(300):
        lab.do("focuslab.debug:dump")
    stop[0] = True
    t.join()
    print(s)
    walk = subprocess.run([os.path.join(lab.ROOT, "spike", "s2", "drive.sh"), "walk", "10"], env=dict(lab.ENV, INST=lab.INST),
                          capture_output=True, text=True)
    print(walk.stdout.strip().splitlines()[-1])
    save("dump_race", label, {"parallel_reader": s, "drive_walk": walk.stdout.strip().splitlines()[-1], "drive_rc": walk.returncode})


# ---- F7: orphaned dialog ----------------------------------------------------------------------
def case_orphan(label):
    G = chord("ctrl", "shift", "g")
    term = lab.shell_terminal()
    out = {}
    ensure_layout("s2f-both")
    reset()
    lab.do(f"focuslab.open-terminal:{term}:dialog")
    time.sleep(0.6)
    lab.guard()
    lab.wtype(*G)
    time.sleep(1.5)
    st = lab.status()
    out["after_first_g"] = {"layout": st["layout"], "overlays": st["overlays"]}
    lab.guard()
    lab.wtype(*G)
    time.sleep(1.5)
    st = lab.status()
    d = lab.dump()
    out["after_second_g"] = {"layout": st["layout"], "overlays": st["overlays"], "mode": d["mode"], "overlay": d["overlay"], "focused": d["focused"]}
    lab.guard()
    t0 = lab.now_ms()
    lab.wtype("-k", "d")
    time.sleep(0.3)
    out["key_d_moved_map"] = bool(lab.events_since(lab.dump(), t0, {"step"}))
    for name, keys in [("ctrl-shift-w", chord("ctrl", "shift", "w")), ("ctrl-shift-space", chord("ctrl", "shift", "space")), ("escape", ["-k", "Escape"])]:
        lab.guard()
        lab.wtype(*keys)
        time.sleep(0.6)
        out[f"overlays_after_{name}"] = lab.status()["overlays"]
    print(json.dumps(out))
    reset()
    # hot reload while the dialog is open
    lab.do(f"focuslab.open-terminal:{term}:dialog")
    time.sleep(0.6)
    js = os.path.join(lab.HOME, "mods", "focuslab", "main.js")
    src = open(js).read()
    open(js, "w").write(src + "\n// hot reload probe\n")
    time.sleep(2.0)
    st = lab.status()
    d = lab.dump()
    out["hot_reload"] = {"overlays": st["overlays"], "mode": d["mode"], "overlay": d["overlay"], "focused": d["focused"],
                         "orphan_events": [(x["type"], x.get("id"), x.get("why")) for x in d["events"] if x["type"].startswith(("orphan", "termbar"))]}
    open(js, "w").write(src)
    time.sleep(2.0)
    reset()
    out["final_overlays"] = lab.status()["overlays"]
    print(json.dumps(out["hot_reload"]))
    save("orphan", label, out)


# ---- F8: keyboard lost while the dialog is open -------------------------------------------------
def typed(term, mark):
    lab.guard()
    lab.wtype(f"echo {mark}")
    lab.wtype("-k", "Return")
    time.sleep(0.5)
    return ("\n" + mark) in lab.screen(term, 12)


def case_term_lost(label):
    term = lab.shell_terminal()
    ensure_layout("s2f-both")
    out = {}
    openers = {"palette": chord("ctrl", "shift", "p"), "settings": chord("ctrl", "comma"), "help": chord("ctrl", "shift", "question")}
    for name, keys in openers.items():
        reset()
        lab.do(f"focuslab.open-terminal:{term}:dialog")
        time.sleep(0.6)
        lab.hc("keys", term, "ctrl+u")
        d0 = lab.dump()
        lab.guard()
        lab.wtype(*keys)
        time.sleep(0.6)
        o1 = lab.status()["overlays"]
        lab.wtype("-k", "Escape")
        time.sleep(0.8)
        o2 = lab.status()["overlays"]
        ok = typed(term, f"pp{name}")
        d = lab.dump()
        out[name] = {"app_focused_open": d0["app_focused"], "with_opener": o1, "after_escape": o2, "typed_reached_terminal": ok,
                     "app_focused_after": d["app_focused"], "map_focused": d["focused"], "mode": d["mode"],
                     "term_refocus": [(x["type"], x.get("why")) for x in d["events"] if x["type"] in ("term-refocus", "term-check")][-3:]}
        print(name, json.dumps(out[name]))
        lab.do("focuslab.close-terminal")
        time.sleep(0.5)
    # click on the bar's title (not the close button)
    reset()
    lab.do(f"focuslab.open-terminal:{term}:dialog")
    time.sleep(0.6)
    lab.click(0.3, 0.075 + 17 / 818)
    time.sleep(0.8)
    ok = typed(term, "ppbar")
    d = lab.dump()
    out["bar_click"] = {"typed_reached_terminal": ok, "app_focused_after": d["app_focused"], "overlays": lab.status()["overlays"]}
    print("bar_click", json.dumps(out["bar_click"]))
    # pane.focus {terminal} as a way back (keyboard lost by the bar click when the pattern lacks it)
    r = lab.do("pane.focus", {"terminal": term})
    time.sleep(0.4)
    out["pane_focus"] = {"reply": r, "typed_reached_terminal": typed(term, "pppane"), "app_focused": lab.dump()["app_focused"]}
    print("pane_focus", json.dumps(out["pane_focus"]))
    lab.do("focuslab.close-terminal")
    time.sleep(0.5)
    reset()
    save("term_lost", label, out)


# ---- F9: exit in a tab terminal -----------------------------------------------------------------
def proc_tree(term_pid_hint=None):
    r = subprocess.run(["ps", "-eo", "pid,ppid,args", "--forest"], capture_output=True, text=True).stdout
    lines = r.splitlines()
    out, keep = [], False
    for ln in lines:
        if "castle-s2.holder" in ln or f"castle-{lab.INST}" in ln:
            keep = True
            out.append(ln.strip())
            continue
        if keep and ("\\_" in ln):
            out.append(ln.strip())
        elif keep:
            keep = False
    return out[:12]


def case_exit_tab(label):
    out = {}
    ensure_layout("s2f-both")
    reset()
    term = new_tab(["bash", "--norc", "--noprofile", "-i"], name="s2exit")
    out["tab_terminal"] = term
    out["argv_in_hc"] = [t.get("argv") for t in json.loads(lab.hc("ls", "--json"))["terminals"] if t["address"] == term]
    reset()
    lab.do(f"focuslab.open-terminal:{term}:dialog")
    time.sleep(0.8)
    lab.guard()
    lab.wtype("exit")
    lab.wtype("-k", "Return")
    time.sleep(1.5)
    out["tab_exit_once"] = {"overlays": lab.status()["overlays"], "screen_tail": lab.screen(term, 4).strip().splitlines()[-2:],
                            "tab_still_there": any(term in ts for _, ts in tabs()), "mode": lab.dump()["mode"]}
    lab.guard()
    lab.wtype("exit")
    lab.wtype("-k", "Return")
    time.sleep(1.5)
    d = lab.dump()
    out["tab_exit_twice"] = {"overlays": lab.status()["overlays"], "tab_still_there": any(term in ts for _, ts in tabs()), "mode": d["mode"],
                             "focused": d["focused"]}
    print(json.dumps(out))
    reset()
    sh = lab.shell_terminal("s2exitshell")
    lab.do(f"focuslab.open-terminal:{sh}:dialog")
    time.sleep(0.8)
    lab.guard()
    lab.wtype("exit")
    lab.wtype("-k", "Return")
    time.sleep(1.5)
    d = lab.dump()
    out["hc_run_no_parent_exit_once"] = {"overlays": lab.status()["overlays"], "mode": d["mode"], "focused": d["focused"]}
    print(json.dumps(out["hc_run_no_parent_exit_once"]))
    reset()
    save("exit_tab", label, out)


# ---- F11: type at once ------------------------------------------------------------------------
def case_atonce(label):
    term = lab.shell_terminal()
    ensure_layout("s2f-both")
    res = {}
    k = 0
    for delay in [0, 0.005, 0.02, 0.05]:
        for _ in range(3):
            k += 1
            reset()
            lab.hc("keys", term, "ctrl+u")
            time.sleep(0.1)
            mark = "qb%03dxy" % k
            lab.guard()
            sh = f"herdr-app do focuslab.open-terminal:{term}:dialog >/dev/null; " + (f"sleep {delay}; " if delay else "") + \
                 f'wtype "echo {mark}"; wtype -k Return'
            subprocess.run(["sh", "-c", sh], env=ENV_APP, check=True)
            time.sleep(0.5)
            lines = [ln for ln in lab.screen(term, 8).splitlines() if mark in ln and "$" in ln]
            ok = bool(lines) and lines[-1].endswith("$ echo " + mark)
            res.setdefault(str(delay), []).append(True if ok else (lines[-1] if lines else None))
            lab.do("focuslab.close-terminal")
            time.sleep(0.5)
    print(json.dumps(res))
    save("atonce", label, res)


# ---- F12: window kind and ctrl-shift-w --------------------------------------------------------
def case_window_close(label):
    out = []
    while len(tabs()) < 2:
        new_tab(["bash", "--norc", "--noprofile", "-i"])
    for layout in ["s2f-init", "s2f-both"]:
        ensure_layout(layout)
        reset()
        term = tabs()[0][1][0]
        before = tabs()
        lab.do(f"focuslab.open-terminal:{term}:window")
        time.sleep(0.8)
        lab.click(0.5, 0.6)
        time.sleep(0.4)
        st0 = lab.status()
        lab.guard()
        lab.wtype(*chord("ctrl", "shift", "w"))
        time.sleep(1.0)
        st = lab.status()
        row = {"layout": layout, "terminal": term, "tabs_before": before, "tabs_after": tabs(), "overlays_open": st0["overlays"],
               "overlays_after": st["overlays"], "focused_pane_before": st0["focused_pane"], "focused_pane_after": st["focused_pane"]}
        print(json.dumps(row))
        out.append(row)
        lab.do("focuslab.close-terminal")
        time.sleep(0.5)
        while len(tabs()) < 2:
            new_tab(["bash", "--norc", "--noprofile", "-i"])
    ensure_layout("s2f-both")
    reset()
    save("window_close", label, out)


# ---- F13: cost with a writing terminal --------------------------------------------------------
def case_cost(label):
    import run_cost
    busy = json.loads(lab.hc("run", "--bg", "--json", "--name", "s2busy", "--no-parent", "--", "sh", "-c",
                             "while :; do date +%s%N; sleep 0.03; done"))["address"]
    time.sleep(0.5)
    out = {"terminal": busy, "rows": []}
    ensure_layout("s2world")
    lab.guard()
    out["rows"].append(run_cost.measure("Welt läuft, ohne Dialog"))
    lab.do(f"s2lab.overlay:dialog:{busy}")
    out["rows"].append(run_cost.measure("Welt läuft + Dialog, Terminal schreibt 30 Zeilen/s"))
    lab.do("s2lab.overlay:close")
    time.sleep(0.5)
    ensure_layout("s2f-both")
    reset()
    lab.do(f"s2lab.overlay:dialog:{busy}")
    out["rows"].append(run_cost.measure("focuslab (steht) + Dialog, Terminal schreibt 30 Zeilen/s"))
    lab.do("s2lab.overlay:close")
    time.sleep(0.5)
    out["rows"].append(run_cost.measure("focuslab (steht), ohne Dialog"))
    lab.hc("kill", busy)
    reset()
    save("cost", label, out)


# ---- F10: music and hot reload ----------------------------------------------------------------
SILENT = os.path.join(lab.ROOT, "spike", "s2", "sounds", "long20.ogg")


def mpvs():
    out = []
    for pid in subprocess.run(["pgrep", "-x", "mpv"], capture_output=True, text=True).stdout.split():
        try:
            cl = open(f"/proc/{pid}/cmdline", "rb").read()
        except OSError:
            continue
        if b"long20.ogg" in cl and b"loop-file=inf" in cl:
            out.append(int(pid))
    return out


def case_music_reload(label):
    ensure_layout("s2f-both")
    out = {"before": mpvs()}
    lab.do(f"s2lab.music:start:{SILENT}:0")
    time.sleep(1.0)
    out["after_start"] = mpvs()
    js = os.path.join(lab.HOME, "mods", "s2lab", "main.js")
    src = open(js).read()
    open(js, "w").write(src + "\n// hot reload probe\n")
    time.sleep(2.5)
    out["after_hot_reload"] = mpvs()
    lab.do("s2lab.music:stop")
    time.sleep(0.8)
    out["after_stop_new_copy"] = mpvs()
    lab.do(f"s2lab.music:start:{SILENT}:0")
    time.sleep(1.0)
    out["after_second_start"] = mpvs()
    lab.do("s2lab.music:stop")
    time.sleep(0.8)
    out["after_second_stop"] = mpvs()
    open(js, "w").write(src)
    time.sleep(2.0)
    left = mpvs()
    for p in left:
        os.kill(p, 15)
    out["killed_by_test"] = left
    print(json.dumps(out))
    save("music_reload", label, out)


if __name__ == "__main__":
    case, label, *args = sys.argv[1:]
    globals()["case_" + case](label, *args)
