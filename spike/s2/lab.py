#!/usr/bin/env python3
"""Spike S2 helpers (instance s2): commands to the app, dumps, guarded real keys.

Used by the test scripts in spike/s2/ (run_*.py). Real keys (wtype, hyprctl send_shortcut) are only
sent while the test window is the active window, otherwise the helpers raise NotOurs.
"""
import json
import os
import subprocess
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INST = os.environ.get("INST", "s2")
HOME = os.path.join(ROOT, ".dev", INST, "home")
DATA = os.path.join(HOME, "data")
RESULTS = os.path.join(ROOT, "spike", "s2", "results")
DEV = os.path.join(ROOT, "tools", "dev.sh")
ENV = dict(os.environ, INST=INST, XDG_RUNTIME_DIR=os.environ.get("XDG_RUNTIME_DIR", "/run/user/%d" % os.getuid()))


class NotOurs(Exception):
    pass


def _hypr_sig():
    d = os.path.join(ENV["XDG_RUNTIME_DIR"], "hypr")
    for sig in sorted(os.listdir(d), key=lambda s: -os.path.getmtime(os.path.join(d, s))):
        r = subprocess.run(["hyprctl", "version"], env=dict(ENV, HYPRLAND_INSTANCE_SIGNATURE=sig), capture_output=True)
        if r.returncode == 0:
            return sig
    raise RuntimeError("no Hyprland instance")


ENV.setdefault("HYPRLAND_INSTANCE_SIGNATURE", _hypr_sig())
if "WAYLAND_DISPLAY" not in ENV:
    socks = [s for s in os.listdir(ENV["XDG_RUNTIME_DIR"]) if s.startswith("wayland-") and not s.endswith(".lock")]
    ENV["WAYLAND_DISPLAY"] = sorted(socks)[0]


def dev(*args, check=True):
    r = subprocess.run([DEV, *args], env=ENV, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"dev.sh {args}: {r.returncode} {r.stdout} {r.stderr}")
    return r.stdout


def do(cmd, args=None):
    a = [cmd] + ([json.dumps(args)] if args is not None else [])
    out = dev("do", *a, check=False)
    try:
        return json.loads(out)
    except ValueError:
        return {"raw": out}


def hc(*args):
    return dev("hc", *args)


def status():
    return json.loads(dev("status"))


def app_pid():
    return int(dev("pid").strip())


def hypr(*args):
    r = subprocess.run(["hyprctl", *args], env=ENV, capture_output=True, text=True)
    return r.stdout


def active():
    try:
        return json.loads(hypr("activewindow", "-j"))
    except ValueError:
        return {}


def ours_active():
    a = active()
    return a.get("pid") == app_pid()


def guard():
    if not ours_active():
        raise NotOurs(f"active window is not the test window: {active().get('class')} {active().get('title')}")


def wtype(*args):
    """Real keys through the virtual keyboard: only while our window is active."""
    guard()
    subprocess.run(["wtype", *args], env=ENV, check=True)


def focus_window():
    pid = app_pid()
    hypr("dispatch", f'hl.dsp.focus({{ window = "pid:{pid}" }})')
    time.sleep(0.3)
    return ours_active()


_dump_n = [0]


def dump(mod="focuslab", timeout=3.0):
    """Asks the mod for a dump with a fresh token (debug:dump:<token>) and waits for that dump.

    The mod handles commands in order, so this dump shows every command sent before it. A half
    written or empty file reads as None and is skipped."""
    path = os.path.join(DATA, mod, "dump.json")
    _dump_n[0] += 1
    tok = f"p{os.getpid()}-{_dump_n[0]}"
    t0 = time.time()
    do(f"{mod}.debug:dump:{tok}")
    while time.time() - t0 < timeout:
        d = read_json(path)
        if d and d.get("req") == tok:
            d["_wait_ms"] = round((time.time() - t0) * 1000, 1)
            return d
        time.sleep(0.01)
    raise TimeoutError(f"no dump {tok} from {mod}")


def read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def events_since(d, t0_ms, types=None):
    return [e for e in d.get("events", []) if e["t"] >= t0_ms and (types is None or e["type"] in types)]


def now_ms():
    return int(time.time() * 1000)


def save(name, obj):
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, name), "w") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    print("saved", os.path.join(RESULTS, name))


def shell_terminal(name="s2shell"):
    """A running bash in the instance core (no tab, no agent): the overlay tests' terminal."""
    for t in json.loads(hc("ls", "--json")).get("terminals", []):
        if t.get("name") == name and t.get("state") in ("live", "running", None):
            return t["address"]
    out = json.loads(hc("run", "--bg", "--json", "--name", name, "--no-parent", "--", "bash", "--norc", "--noprofile", "-i"))
    return out["address"]


def screen(term, lines=15):
    return json.loads(hc("read", term, "--lines", str(lines), "--json")).get("text", "")


def _vp(*args):
    subprocess.run(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "vpointer.py"), *map(str, args)], env=ENV, check=True)


def click(fx, fy, button="left"):
    """Clicks at a fraction (fx, fy) of the test window, only while it is active; puts the pointer back."""
    guard()
    a = active()
    x = a["at"][0] + a["size"][0] * fx
    y = a["at"][1] + a["size"][1] * fy
    if not (a["at"][0] <= x < a["at"][0] + a["size"][0] and a["at"][1] <= y < a["at"][1] + a["size"][1]):
        raise NotOurs("point outside the test window")
    orig = [int(float(v)) for v in hypr("cursorpos").strip().split(",")]
    _vp("click", round(x), round(y), button)
    _vp("move", *orig)


FAKE_AGENT = ["bash", "--norc", "--noprofile", "-c",
              "printf '\\033]7501;state=idle:app=s2fake\\033\\\\'; exec bash --norc --noprofile -i"]


def fake_agent(name="s2agent"):
    """A shell that reports itself as an agent (OSC 7501 idle) in its own tab (space made if none)."""
    for t in json.loads(hc("ls", "--json")).get("terminals", []):
        if t.get("agent") == "s2fake" and t.get("state") == "live":
            return t["address"]
    has_space = bool(json.loads(dev("ls"))["spaces"])
    r = do("tab.new", {"name": name, "argv": FAKE_AGENT}) if has_space else do("space.new", {"tab": name, "argv": FAKE_AGENT})
    time.sleep(1.0)
    return r["terminal"]
