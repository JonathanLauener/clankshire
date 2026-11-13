#!/usr/bin/env python3
"""F0L helpers: several app instances (f0a, f0b on shared core castle-f0; f0c on its own core), dumps, stats.
Never focuses a window and never sends real keys."""
import json
import os
import statistics
import subprocess
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.join(ROOT, "spike", "f0l")
RESULTS = os.path.join(HERE, "results")
DEV = os.path.join(ROOT, "tools", "dev.sh")
WS = os.environ.get("WS", "10")
CORES = {"f0a": "f0", "f0b": "f0", "f0c": None}
HZ = os.sysconf("SC_CLK_TCK")
BASE_ENV = dict(os.environ, WS=WS, XDG_RUNTIME_DIR=os.environ.get("XDG_RUNTIME_DIR", "/run/user/%d" % os.getuid()))
BASE_ENV.pop("CORE", None)
BASE_ENV.pop("HC_SESSION", None)


def env(inst):
    e = dict(BASE_ENV, INST=inst)
    if CORES.get(inst):
        e["CORE"] = CORES[inst]
    return e


def home(inst):
    return os.path.join(ROOT, ".dev", inst, "home")


def dev(inst, *args, check=True, timeout=90):
    r = subprocess.run([DEV, *args], env=env(inst), capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"dev.sh {inst} {args}: {r.returncode} {r.stdout} {r.stderr}")
    return r.stdout


def do(inst, cmd, args=None):
    a = [cmd] + ([json.dumps(args)] if args is not None else [])
    out = dev(inst, "do", *a, check=False)
    try:
        return json.loads(out)
    except ValueError:
        return {"raw": out}


def hc(inst, *args):
    return dev(inst, "hc", *args)


def hcj(inst, *args):
    return json.loads(hc(inst, *args, "--json"))


def ls(inst):
    return json.loads(dev(inst, "ls"))


def status(inst):
    return json.loads(dev(inst, "status"))


def pid(inst):
    return int(dev(inst, "pid").strip())


_n = [0]


def dump(inst, timeout=4.0):
    path = os.path.join(home(inst), "data", "f0lnet", "dump.json")
    _n[0] += 1
    tok = f"{inst}-{os.getpid()}-{_n[0]}"
    t0 = time.time()
    do(inst, f"f0lnet.dump:{tok}")
    while time.time() - t0 < timeout:
        try:
            with open(path) as f:
                d = json.load(f)
            if d.get("req") == tok:
                return d
        except (OSError, ValueError):
            pass
        time.sleep(0.02)
    raise TimeoutError(f"no f0lnet dump {tok} from {inst}")


def cmd(inst, c):
    return do(inst, f"f0lnet.{c}")


def now_ms():
    return time.time() * 1000.0


def stats(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return {"n": 0}
    q = lambda p: xs[min(len(xs) - 1, int(round(p * (len(xs) - 1))))]
    return {"n": len(xs), "median": round(statistics.median(xs), 1), "p95": round(q(0.95), 1),
            "max": round(xs[-1], 1), "min": round(xs[0], 1)}


def save(name, obj):
    os.makedirs(RESULTS, exist_ok=True)
    p = os.path.join(RESULTS, name)
    with open(p, "w") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    print("saved", p)


def cpu_ticks(p):
    with open(f"/proc/{p}/stat") as f:
        parts = f.read().rsplit(")", 1)[1].split()
    return int(parts[11]) + int(parts[12])


def bench_rows(inst, t0, t1):
    rows = []
    try:
        with open(os.path.join(ROOT, ".dev", inst, "bench.jsonl")) as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if t0 <= r.get("t", 0) < t1:
                    rows.append(r)
    except OSError:
        pass
    return rows


def measure(inst, label, seconds=10):
    """CPU of the app process and draws per second (HERDR_APP_BENCH rows, one per second)."""
    p = pid(inst)
    t0 = int(time.time()) + 1
    while time.time() < t0:
        time.sleep(0.01)
    c0 = cpu_ticks(p)
    time.sleep(seconds)
    c1 = cpu_ticks(p)
    rows = bench_rows(inst, t0, t0 + seconds)
    n = max(len(rows), 1)
    res = {"inst": inst, "label": label, "seconds": seconds, "cpu_percent": round((c1 - c0) / HZ / seconds * 100, 2),
           "draws_per_s": round(sum(r.get("window", 0) for r in rows) / n, 2),
           "scripts_per_s": round(sum(r.get("scripts", 0) for r in rows) / n, 2), "bench_rows": len(rows)}
    print(res)
    return res
