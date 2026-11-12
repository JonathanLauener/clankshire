#!/usr/bin/env python3
"""V1: facts check against herdr-app 0.1.15 (instance v1, workspace 10).

Run only while holding the app lock:  WS=10 INST=v1 python3 spike/v1/run_v1.py [steps...]
Steps (default: all, in this order): start docs install keys probe toast visibility chords hc claude stop
Results: spike/v1/results/v1.json (merged per step). Real keys only while the test window is active.
"""
import json
import os
import shutil
import subprocess
import sys
import time

os.environ.setdefault("INST", "v1")
os.environ.setdefault("WS", "10")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "s2"))
import lab  # noqa: E402  (spike/s2 helpers: dev.sh, hyprctl, guarded wtype)

ROOT = lab.ROOT
HOME = lab.HOME
OUT = os.path.join(HERE, "results", "v1.json")
DOCS = os.path.join(ROOT, "research", "herdr-app-0.1.15")
DOC_EXT = (".js", ".json", ".md", ".ts")


def doc_wanted(sub, rel):
    """Whether a shipped file under layouts/ or mods/ belongs in research/ (as for 0.1.14: text only).
    mods/<mod>/gpui-kit.d.ts is left out: gpui-shell writes it at run time into every mod folder that
    imports gpui-kit (gpui-kit.d.ts plus herdr.d.ts in one file), so it is neither shipped nor stable."""
    if not rel.endswith(DOC_EXT):
        return False
    return not (sub == "mods" and os.path.basename(rel) == "gpui-kit.d.ts")
WS = os.environ["WS"]


def load():
    try:
        with open(OUT) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(key, value):
    d = load()
    d[key] = value
    if not key.endswith("_error"):
        d.pop(key + "_error", None)  # a later successful run replaces an earlier failure
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
    print(f"== {key}:", json.dumps(value, ensure_ascii=False)[:1500])


def sh(*args, env=None, check=False):
    r = subprocess.run(list(args), env=env or lab.ENV, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"{args}: {r.returncode} {r.stderr}")
    return r


_n = [0]


def probe(timeout=3.0):
    """Dump of v1probe with a fresh token."""
    path = os.path.join(HOME, "data", "v1probe", "dump.json")
    _n[0] += 1
    tok = f"v1-{os.getpid()}-{_n[0]}"
    t0 = time.time()
    lab.do(f"v1probe.dump:{tok}")
    while time.time() - t0 < timeout:
        d = lab.read_json(path)
        if d and d.get("req") == tok:
            return d
        time.sleep(0.02)
    raise TimeoutError(f"no v1probe dump {tok}")


def layout_now():
    return lab.status().get("layout")


def switch(name, settle=1.0):
    lab.do("layout.switch", {"name": name})
    t0 = time.time()
    while time.time() - t0 < 5 and layout_now() != name:
        time.sleep(0.05)
    time.sleep(settle)
    return layout_now()


# ---- steps -------------------------------------------------------------------------------------
def step_start():
    fresh = not os.path.exists(os.path.join(HOME, "AGENTS.md"))
    r = subprocess.run([lab.DEV, "start"], env=dict(lab.ENV, FOCUS="1"), capture_output=True, text=True)
    time.sleep(2)
    vers = {k: sh(*cmd).stdout.strip() for k, cmd in
            {"herdr-app": ["herdr-app", "--version"], "hc": ["hc", "--version"], "claude": ["claude", "--version"],
             "hyprland": ["hyprctl", "version", "-j"]}.items()}
    try:
        vers["hyprland"] = json.loads(vers["hyprland"]).get("tag")
    except ValueError:
        pass
    save("start", {"fresh_home": fresh, "out": r.stdout.strip(), "err": r.stderr.strip(), "versions": vers,
                   "status": lab.status()})


def step_docs():
    """Copy the shipped docs from the fresh home, as for 0.1.14 (no images, sounds, fonts)."""
    os.makedirs(DOCS, exist_ok=True)
    for f in ["AGENTS.md", "gpui-kit.d.ts", "herdr.d.ts", "keys.json"]:
        shutil.copy(os.path.join(HOME, f), os.path.join(DOCS, f))
    for sub in ["layouts", "mods"]:
        dst = os.path.join(DOCS, sub)
        shutil.rmtree(dst, ignore_errors=True)
        src = os.path.join(HOME, sub)
        for base, _dirs, files in os.walk(src):
            for f in files:
                rel = os.path.relpath(os.path.join(base, f), src)
                if doc_wanted(sub, rel):
                    os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
                    shutil.copy(os.path.join(base, f), os.path.join(dst, rel))
    cmds = sh("herdr-app", "commands").stdout
    with open(os.path.join(HERE, "results", "commands-0.1.15.txt"), "w") as f:
        f.write(cmds)
    save("docs", {"home_files": sorted(os.listdir(HOME)), "mods": sorted(os.listdir(os.path.join(HOME, "mods"))),
                  "layouts": sorted(os.listdir(os.path.join(HOME, "layouts"))), "commands_lines": len(cmds.splitlines())})


def step_install():
    r = lab.dev("install", check=False)
    for m in os.listdir(os.path.join(HERE, "mods")):
        dst = os.path.join(HOME, "mods", m)
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(os.path.join(HERE, "mods", m), dst)
    for l in os.listdir(os.path.join(HERE, "layouts")):
        shutil.copy(os.path.join(HERE, "layouts", l), os.path.join(HOME, "layouts", l))
    time.sleep(1.5)
    save("install", {"out": r[-400:], "layouts": sorted(os.listdir(os.path.join(HOME, "layouts")))})


def step_keys():
    with open(os.path.join(HOME, "keys.json")) as f:
        k = json.load(f)
    want = {"global": {"ctrl-g"}, "layout:castle": {"ctrl-space", "ctrl-q", "ctrl-shift-w", "ctrl-shift-x", "ctrl-g"},
            "mod:castle": {"tab", "shift-tab"}}
    save("keys", {"sections": sorted(k), "castle_entries": {s: {key: k.get(s, {}).get(key) for key in keys}
                                                             for s, keys in want.items()},
                  "missing": {s: sorted(keys - set(k.get(s, {}))) for s, keys in want.items()}})


def step_probe():
    got = switch("v1lab")
    d = probe()
    t0 = d["ticks"], d["renders"]
    time.sleep(2.0)
    d2 = probe()
    save("probe", {"layout": got, "window": d2["window"], "window_keys": d2["window_keys"],
                   "herdr_exports": d2["herdr_exports"], "base_exports": d2["base_exports"],
                   "ticks_2s": d2["ticks"] - t0[0], "renders_2s": d2["renders"] - t0[1], "events": d2["events"]})


def step_toast():
    out = {}
    switch("v1lab")
    n0 = len(probe()["notices"])
    t0 = lab.now_ms()
    lab.do("v1probe.notify:info:V1 Wurzel-Option")
    time.sleep(0.5)
    d = probe()
    out["root_option"] = {"overlays_after_500ms": lab.status().get("overlays"), "new_notices": d["notices"][n0:],
                          "notify_to_sink_ms": [n["props"].get("sink_t", 0) - t0 for n in d["notices"][n0:]]}
    # an app-made toast: a failing command run by the mod
    n0 = len(d["notices"])
    lab.do('v1probe.run:space.select:{"index":99}')
    time.sleep(0.8)
    d = probe()
    out["command_error"] = {"new_notices": d["notices"][n0:], "events": d["events"][-2:],
                            "overlays": lab.status().get("overlays")}
    # without the root option: the shipped toast shows (overlay "toast")
    switch("v1plain")
    lab.do("v1probe.notify:info:V1 ohne Senke")
    time.sleep(0.4)
    out["plain"] = {"overlays_after_400ms": lab.status().get("overlays")}
    shipped = open(os.path.join(HOME, "mods", "toast", "main.js")).read()
    out["home_toast_is_shipped"] = "v1toast" not in shipped
    time.sleep(8.5)  # let it time out
    save("toast", out)


def _move(ws):
    pid = lab.app_pid()
    lab.hypr("dispatch", f'hl.dsp.window.move({{ workspace = "{ws}", follow = false, window = "pid:{pid}" }})')
    time.sleep(0.8)
    c = next((c for c in json.loads(lab.hypr("clients", "-j")) if c.get("pid") == pid), {})
    return c.get("workspace", {}).get("name")


def _measure(label, secs=2.0):
    d = probe()
    time.sleep(secs)
    d2 = probe()
    shown = [m["activeWorkspace"]["name"] for m in json.loads(lab.hypr("monitors", "-j"))]
    return {"state": label, "ticks": d2["ticks"] - d["ticks"], "renders": d2["renders"] - d["renders"],
            "window": d2["window"], "window_keys": d2["window_keys"], "shown_workspaces": shown,
            "active_window_is_ours": lab.ours_active()}


def step_visibility():
    switch("v1plain")
    rows = [_measure("start")]
    ws = _move("19")
    rows.append(dict(_measure("hidden (moved to workspace 19, not shown)"), workspace=ws))
    ws = _move(WS)
    rows.append(dict(_measure("back on test workspace"), workspace=ws))
    d = probe()
    save("visibility", {"rows": rows, "window_changes": d["windows"]})


def wkeys(*args):
    lab.wtype(*args)


def step_chords():
    out = {"active_window_is_ours": lab.ours_active()}
    if not out["active_window_is_ours"]:
        out["skipped"] = "test window not active (no focus taken while somebody may use the desktop)"
        save("chords", out)
        return
    switch("castle", settle=2.5)
    seq = []
    for i in range(2):
        before = layout_now()
        wkeys("-M", "ctrl", "-k", "g", "-m", "ctrl")
        time.sleep(1.2)
        seq.append({"before": before, "after": layout_now()})
    out["ctrl_g"] = seq
    save("chords", out)


def step_hc():
    out = {"version": lab.dev("hc", "--version").strip()}
    switch("v1plain")
    if not json.loads(lab.dev("ls"))["spaces"]:
        lab.do("space.new", {"tab": "v1fake", "argv": lab.FAKE_AGENT})
    else:
        lab.do("tab.new", {"name": "v1fake", "argv": lab.FAKE_AGENT})
    time.sleep(1.5)
    ls = json.loads(lab.dev("hc", "ls", "--json"))
    terms = ls.get("terminals", [])
    fake = next((t for t in terms if t.get("agent") == "s2fake"), terms[-1] if terms else {})
    addr = fake.get("address")
    out["ls_keys"] = sorted(fake)
    out["fake"] = {k: fake.get(k) for k in ("address", "agent", "state", "status", "labels")}
    lab.dev("hc", "label", addr, "castle.v1=ä ✓ x y", "herdr.seen=0", check=False)
    time.sleep(0.3)
    got = json.loads(lab.dev("hc", "get", addr, "--json"))
    out["labels_after"] = got.get("labels")
    lab.dev("hc", "send", addr, "echo v1-send-$((6*7))", check=False)
    time.sleep(0.5)
    lab.dev("hc", "keys", addr, "e", "c", "h", "o", "space", "g", "4", "k", "enter", check=False)
    time.sleep(0.5)
    screen = lab.dev("hc", "read", addr, check=False)
    out["send_ok"] = "v1-send-42" in screen
    out["keys_ok"] = "\nv1k" in screen or "v1k\n" in screen
    out["screen_tail"] = screen[-300:]
    # a raw state report: blocked with permission, as the S3 checks did
    lab.dev("hc", "send", addr, "printf '\\033]7501;state=blocked:kind=permission:msg=YXBwcm92ZSBCYXNoOiBkYXRl\\033\\\\'",
            check=False)
    time.sleep(1.0)
    got = json.loads(lab.dev("hc", "get", addr, "--json"))
    out["blocked_report"] = {k: got.get(k) for k in ("status", "state", "blocked", "ask", "labels")}
    r = subprocess.run([lab.DEV, "hc", "send", addr, "echo x"], env=lab.ENV, capture_output=True, text=True)
    out["send_while_blocked"] = {"rc": r.returncode, "err": (r.stderr or r.stdout).strip()[:200]}
    lab.dev("hc", "send", "--force", addr, "printf '\\033]7501;state=idle\\033\\\\'", check=False)
    time.sleep(0.5)
    lab.dev("hc", "kill", addr, check=False)
    time.sleep(0.5)
    out["after_kill"] = [t.get("state") for t in json.loads(lab.dev("hc", "ls", "--json", "--all")).get("terminals", [])
                         if t.get("address") == addr]
    save("hc", out)


def step_claude():
    """One short Claude session (haiku, default permissions) with the castle hook via --settings."""
    state = os.path.join(ROOT, ".dev", "v1", "castle-state")
    shutil.rmtree(state, ignore_errors=True)
    os.makedirs(state)
    settings = os.path.join(ROOT, ".dev", "v1", "claude-settings.json")
    if os.path.exists(settings):
        os.remove(settings)
    r = subprocess.run([os.path.join(ROOT, "tools", "castle"), "hooks", "install", "--file", settings],
                       capture_output=True, text=True)
    out = {"hooks_install": (r.stdout + r.stderr).strip()[-300:]}
    switch("v1plain")
    argv = ["env", f"CASTLE_STATE_DIR={state}", "claude", "--model", "haiku", "--permission-mode", "default",
            "--settings", settings, "Run the shell command `date` with the Bash tool, then answer with one word."]
    if json.loads(lab.dev("ls"))["spaces"]:
        r = lab.do("tab.new", {"name": "v1claude", "argv": argv, "folder": ROOT})
    else:
        r = lab.do("space.new", {"tab": "v1claude", "argv": argv, "folder": ROOT})
    addr = r.get("terminal")
    out["tab_new"] = r
    trace = []
    t0 = time.time()
    answered = False
    while time.time() - t0 < 90:
        g = json.loads(lab.dev("hc", "get", addr, "--json", check=False) or "{}")
        row = {"s": round(time.time() - t0, 1), "status": g.get("status"), "agent": g.get("agent"),
               "labels": {k: v for k, v in (g.get("labels") or {}).items() if k.startswith(("castle.", "herdr."))}}
        for k in ("blocked", "ask", "prompt"):
            if g.get(k) is not None:
                row[k] = g.get(k)
        try:
            mt = next((x for x in probe(1.0).get("terminals", []) if x.get("address") == addr or x.get("id") == addr), None)
        except TimeoutError:
            mt = None
        if mt:  # terminals() as the mod sees it (the fields the castle model reads)
            row["mod"] = {k: mt.get(k) for k in ("status", "report", "turn", "reported", "parent", "named", "status_ms")}
            row["mod"]["fg"] = (mt.get("foreground") or {}).get("name")
            row["mod"]["labels"] = {k: v for k, v in (mt.get("labels") or {}).items() if k.startswith(("castle.", "herdr.seen"))}
        if not trace or {k: v for k, v in row.items() if k != "s"} != {k: v for k, v in trace[-1].items() if k != "s"}:
            trace.append(row)
            if mt and "mod_keys" not in out:
                out["mod_keys"] = sorted(mt)
        if g.get("status") == "blocked" and not answered:
            time.sleep(0.5)
            lab.dev("hc", "keys", addr, "esc", check=False)
            answered = True
            out["answered_no_at_s"] = round(time.time() - t0, 1)
        if answered and g.get("status") in ("idle", "done") and time.time() - t0 > out["answered_no_at_s"] + 2:
            break
        time.sleep(0.25)
    out["trace"] = trace
    out["screen_tail"] = lab.dev("hc", "read", addr, check=False)[-600:]
    lab.dev("hc", "kill", addr, check=False)
    time.sleep(2.0)
    ev = os.path.join(state, "events.jsonl")
    out["events"] = open(ev).read().splitlines()[-20:] if os.path.exists(ev) else None
    out["state_files"] = sorted(os.path.relpath(os.path.join(b, f), state) for b, _d, fs in os.walk(state) for f in fs)
    g = json.loads(lab.dev("hc", "get", addr, "--json", check=False) or "{}")
    out["after_kill"] = {"state": g.get("state"), "labels": g.get("labels")}
    save("claude", out)


def step_stop():
    save("stop", {"out": lab.dev("stop-core", check=False).strip()})


STEPS = ["start", "docs", "install", "keys", "probe", "toast", "visibility", "chords", "hc", "claude", "stop"]

if __name__ == "__main__":
    for s in sys.argv[1:] or STEPS:
        try:
            globals()["step_" + s]()
        except Exception as e:  # keep going; the result names the failure
            save(s + "_error", repr(e))
