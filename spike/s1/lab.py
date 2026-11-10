#!/usr/bin/env python3
"""Driver helpers for the s1lab mod: config, commands, dumps, screenshots, bench and CPU measurement.

Used by the run_*.py scripts. Instance: INST (default s1). Python stdlib only.
"""
import glob
import json
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
INST = os.environ.get('INST', 's1')
DEV = os.path.join(ROOT, '.dev', INST)
HOME = os.path.join(DEV, 'home')
BENCH = os.path.join(DEV, 'bench.jsonl')
RES = os.path.join(HERE, 'results')
SHOTS = os.path.join(HERE, 'results', 'shots')
os.makedirs(SHOTS, exist_ok=True)

ENV = dict(os.environ, HERDR_APP_HOME=HOME, HC_SESSION=f'castle-{INST}', HERDR_APP_BENCH=BENCH)
if not ENV.get('HYPRLAND_INSTANCE_SIGNATURE'):
    d = f"/run/user/{os.getuid()}/hypr"
    if os.path.isdir(d):
        ENV['HYPRLAND_INSTANCE_SIGNATURE'] = sorted(os.listdir(d), key=lambda n: os.path.getmtime(os.path.join(d, n)))[-1]
WS = os.environ.get('WS') or open(os.path.join(ROOT, '.dev', 'workspace')).read().strip()
CLK = os.sysconf('SC_CLK_TCK')


def sh(args, check=True, quiet=True):
    r = subprocess.run(args, env=ENV, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f'{args}: {r.stderr.strip()}')
    return r.stdout


def do(cmd, args=None):
    a = ['herdr-app', 'do', cmd] + ([json.dumps(args)] if args is not None else [])
    return sh(a)


def pid():
    for p in sh(['pgrep', '-x', 'herdr-app'], check=False).split():
        try:
            env = open(f'/proc/{p}/environ', 'rb').read().split(b'\0')
        except OSError:
            continue
        if f'HERDR_APP_HOME={HOME}'.encode() in env:
            return int(p)
    return None


def status():
    return json.loads(sh(['herdr-app', 'status']))


def cfg(d, settle=0.6):
    os.makedirs(os.path.join(HOME, 'data', 's1lab'), exist_ok=True)
    with open(os.path.join(HOME, 'data', 's1lab', 'cfg.json'), 'w') as f:
        json.dump(d, f)
    do('s1lab.load')
    time.sleep(settle)


def cmd(name):
    do(f's1lab.{name}')


def dump(timeout=5.0):
    p = os.path.join(HOME, 'data', 's1lab', 'state.json')
    before = os.path.getmtime(p) if os.path.exists(p) else 0
    t0 = time.time()
    do('s1lab.dump')
    while time.time() - t0 < timeout:
        if os.path.exists(p) and os.path.getmtime(p) != before:
            time.sleep(0.05)
            try:
                return json.load(open(p))
            except ValueError:
                pass
        time.sleep(0.05)
    raise RuntimeError('no dump')


def shot(name):
    path = name if os.path.isabs(name) else os.path.join(SHOTS, name)
    sh(['herdr-app', 'shot', path])
    return path


def hypr(cmd):
    return sh(['hyprctl', 'dispatch', cmd], check=False)


def focus():
    hypr(f'hl.dsp.focus({{ workspace = "{WS}" }})')
    time.sleep(0.4)


def unfocus(ws='1'):
    hypr(f'hl.dsp.focus({{ workspace = "{ws}" }})')
    time.sleep(0.4)


def active():
    try:
        a = json.loads(sh(['hyprctl', 'activewindow', '-j'], check=False) or '{}')
    except ValueError:
        return False
    return a.get('pid') == pid()


def visible():
    """Our workspace is the active one on some monitor."""
    mons = json.loads(sh(['hyprctl', 'monitors', '-j']))
    return any(str(m['activeWorkspace']['id']) == str(WS) for m in mons)


def proc_cpu(p):
    f = open(f'/proc/{p}/stat').read().rsplit(')', 1)[1].split()
    return (int(f[11]) + int(f[12])) / CLK  # utime + stime (fields 14, 15)


def threads_cpu(p):
    total = 0.0
    for t in glob.glob(f'/proc/{p}/task/*/stat'):
        try:
            f = open(t).read().rsplit(')', 1)[1].split()
            total += (int(f[11]) + int(f[12])) / CLK
        except OSError:
            pass
    return total


def rss_mb(p):
    for line in open(f'/proc/{p}/status'):
        if line.startswith('VmRSS:'):
            return int(line.split()[1]) / 1024
    return None


def gpu_mb(p):
    out = sh(['nvidia-smi', '--query-compute-apps=pid,used_memory', '--format=csv,noheader,nounits'], check=False)
    for line in out.splitlines():
        parts = [s.strip() for s in line.split(',')]
        if parts and parts[0] == str(p):
            return int(parts[1])
    return None


def bench_lines_after(offset):
    with open(BENCH) as f:
        f.seek(offset)
        return [json.loads(line) for line in f if line.strip()]


def measure(seconds=10, label='', settle=0.0):
    """Bench lines and process CPU over `seconds`. Returns a summary dict."""
    if settle:
        time.sleep(settle)
    p = pid()
    off = os.path.getsize(BENCH)
    c0, t0 = proc_cpu(p), time.time()
    act0, vis0 = active(), visible()
    time.sleep(seconds)
    c1, t1 = proc_cpu(p), time.time()
    act1, vis1 = active(), visible()
    lines = bench_lines_after(off)
    # drop partial first/last seconds
    lines = lines[1:-1] if len(lines) > 3 else lines
    n = max(1, len(lines))
    s = lambda k: sum(l.get(k, 0) for l in lines)
    win = s('window')
    out = {
        'label': label, 'seconds': round(t1 - t0, 2), 'cpu_pct': round(100 * (c1 - c0) / (t1 - t0), 1),
        'draws_per_s': round(win / n, 1), 'frame_ms_avg': round(s('frame_ms') / win, 3) if win else 0,
        'window_ms_avg': round(s('window_ms') / win, 3) if win else 0,
        'scripts_per_s': round(s('scripts') / n, 1), 'script_ms_avg': round(s('script_ms') / max(1, s('scripts')), 3),
        'materialize_per_s': round(s('materialize') / n, 1), 'materialize_ms_avg': round(s('materialize_ms') / max(1, s('materialize')), 3),
        'frame_ms_per_s': round(s('frame_ms') / n, 2),
        'rss_mb': round(rss_mb(p), 1), 'gpu_mb': gpu_mb(p), 'active': act0 and act1, 'visible': vis0 and vis1, 'bench_seconds': len(lines),
    }
    return out


def save(name, data):
    path = os.path.join(RES, name)
    with open(path, 'w') as f:
        json.dump(data, f, indent=1)
    return path


def load_info():
    return json.load(open(os.path.join(HERE, 'mods', 's1lab', 'a', 'info.json')))


def set_zoom(z, wait=0.8):
    p = os.path.join(HOME, 'settings.json')
    s = json.load(open(p))
    s['zoom'] = z
    with open(p, 'w') as f:
        json.dump(s, f, indent=2)
    time.sleep(wait)


def ensure_layout(name='s1lab'):
    st = status()
    if st.get('layout') != name:
        do('layout.switch', {'name': name})
        time.sleep(1.0)


def need_render(timeout=5.0):
    """Wait until the mod renders (window visible and screens on). Returns True when draws happen."""
    d0 = dump()['renders']
    do('s1lab.load')
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(0.25)
        if dump()['renders'] > 0:
            return True
    return False


def shots_burst(prefix, seconds, gap=0.0):
    """As many screenshots as possible for `seconds`; returns [(t, path)]."""
    out = []
    t_end = time.time() + seconds
    k = 0
    while time.time() < t_end:
        t = time.time()
        p = shot(f'{prefix}_{k:03d}.png')
        out.append((t, p))
        k += 1
        if gap:
            time.sleep(gap)
    return out
