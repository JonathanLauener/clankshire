#!/usr/bin/env python3
"""End-to-end tests of the clankshire mod in a dev instance of herdr-app (plan/specs/02-engine.md §12).

    INST=<name> python3 tools/e2e.py [pattern ...]

Runs every function test_*(e) of tests/e2e/test_*.py whose file name contains one of the patterns (all files
without a pattern), in file order and then in definition order. Exit code 1 if any test failed. A test calls
e.skip(reason) when it cannot run here (for example real keys without an active test window).

The instance is started if it is not running (tools/dev.sh start; FOCUS=1 from the environment is passed on).
The tests only use a launch that e2e started itself after writing update-notes.json for the running app version:
the first launch of a home (or the first after an app update) shows the app's "Updated to <version>" pill in
the bottom right corner for the whole launch (research/herdr-app-0.1.14/AGENTS.md "Updates"), over the map. A
launch started elsewhere (e.g. tools/dev.sh start on a new home) is restarted once; e2e-launch.json in the
instance folder names the launch e2e started (pid and process start).
Every instance e2e starts (also <inst>b of a test, through e.env) looks for no updates: UPDATES=0 for tools/dev.sh
points HERDR_RELEASES_URL at an address that refuses, so the app's own "herdr-core <v> is ready" pill never draws
over the map (plan/facts/W2-update-toast.md). A running launch without that variable is restarted like a foreign one.
The mod must be installed first: tools/clankshire build, then INST=<name> tools/dev.sh install. The tests read the
bake from the repository's build/ (e.manifest()); a run stops at once when the copy in the instance differs
from it (manifest.json not byte-equal: install again).

API of the object `e` handed to every test (template: spike/s2/drive.sh and spike/s2/lab.py):
    e.do(cmd, args=None)        app command (herdr-app do), returns the parsed answer
    e.clankshire(cmd)               command to the mod: clankshire.<cmd>; raises if not delivered (mod not shown)
    e.dump(timeout=3)           sends debug:dump:<token>, waits until valid JSON with that "req" is on disk
    e.shot(path)                screenshot in device pixels
    e.diff_box(a, b, crop=None) bounding box (x, y, w, h) of the pixels two screenshots differ in, None if equal; crop
                                (x, y, w, h) compares only that part (box still in whole-shot pixels). W2: a hint
                                drawn with other keys, where the dump does not carry the drawn text
    e.wait(cond, timeout, interval=0.05, what='')   polls cond() until it returns a true value
    e.fake(scenario)            fake agent source (package B1): debug:fake:<scenario>
    e.fresh(map='testfeld', client=None, positions=None)   new world: writes the state files (client.json gets
                                start_menu false and life false unless the test sets them: no start menu, M2;
                                residents stand at home, E2; E1: daynight false and weather "off" unless the
                                test sets them: every run looks the same at any hour; weather_url NO_WEATHER:
                                the real weather service is never asked; a key set to None is left out), switches the
                                layout to main and back to clankshire (the mod starts from scratch), waits for the
                                first ready dump; returns (dump, seconds from the switch to that dump)
    e.status(), e.pid(), e.state_path(name), e.write_state(name, obj)
    e.start()                   starts the instance without the update pills and records the launch
    e.seed_update_notes(), e.mark_launch()   the two halves of e.start() for a test that starts the app itself
    e.manifest(theme=None)      build/manifest.json of the repository (the bake, not the instance's copy) as one theme
                                sees it: "maps" and "characters" of that theme (own and inherited, package T1), default
                                the content's default theme (what the mod shows with a client.json without "theme")
    e.manifest_raw()            the whole bake: build/manifest.json with its theme files (every theme under "themes")
    e.tile_rows(mp)             tile grid ("."/"#" rows) of a manifest map, derived from collision_px cells (W1)
    e.installed_manifest_path() manifest.json of the copy in the instance
    e.window_active(), e.focus_window(), e.guard()   real keys only while the test window is active
    e.key(key)                  one real key press: wtype if the window is active, else
                                hl.dsp.send_shortcut to the window's pid (send clankshire.focus before that)
    e.key_down(key) / e.key_up(key)   held real keys (wtype -P / -p), only with an active window, else skip
    e.bench_offset(), e.bench_since(offset)   HERDR_APP_BENCH lines (one per second)
    e.launch_age()              seconds since the running app process started
    e.wait_launch_settled()     waits until the app's own start-up redraws are over (LAUNCH_SETTLED_S after the
                                process start, see there); returns the age
    e.measure(seconds)          draws per second, frame time and CPU of the app over `seconds`
    e.peer(suffix='b')          F1: a second window <inst><suffix> on the SAME core (CORE=<inst>, plan/facts/F0.md: two
                                people in one world): an E2E object with this whole API for that instance; the mod and
                                the bake are installed into its home and it is started like the first (no update
                                pills, no FOCUS). p.stop() ends that window (its core is the first one's).
Waiting times (Spec 02 §12): after Esc on palette, settings or help wait until the dump shows focused true
(e.wait_focused(), up to e.WAIT_FOCUS = 0.5 s plus the way of the dump); after opening a terminal
e.WAIT_TERMINAL (50 ms) before typing.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clankshirelib import collision as _collision  # noqa: E402  (tile grid from fine cells, W1)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'clankshirelib'))
from manifest import load_built  # noqa: E402  (build/manifest.json index plus theme files as one object, T5)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEV = os.path.join(ROOT, 'tools', 'dev.sh')
TESTS = os.path.join(ROOT, 'tests', 'e2e')
BUILD = os.path.join(ROOT, 'build')
CLK = os.sysconf('SC_CLK_TCK')
NO_RELEASES = 'HERDR_RELEASES_URL=http://127.0.0.1:9'    # what tools/dev.sh start passes with UPDATES=0
NO_WEATHER = 'http://127.0.0.1:9'                         # E1: client.json weather_url of every fresh world


class Skip(Exception):
    pass


class E2E:
    WAIT_FOCUS = 0.5
    WAIT_TERMINAL = 0.05
    # The app's update checker looks 10 s after the window starts (research/src/herdr-app/src/update.rs start()) and
    # redraws the window once when it is done: its status changes (window.rs poll -> refresh_mods). It does that with
    # UPDATES=0 too (the check fails at once) and whatever the layout shows (W2, measured: one draw 10-11 s after the
    # process start, nothing else up to 22 s with the start menu open). A draw count of a quiet world right after a
    # launch waits until then; 13 s leaves room for a slow start.
    LAUNCH_SETTLED_S = 13.0

    def __init__(self, inst, core=None):
        self.inst = inst
        self.core = core
        self.dev_dir = os.path.join(ROOT, '.dev', inst)
        self.home = os.path.join(self.dev_dir, 'home')
        self.state_dir = os.path.join(self.home, 'data', 'clankshire', 'state')
        self.dump_path = os.path.join(self.state_dir, 'dump.json')
        self.bench_path = os.path.join(self.dev_dir, 'bench.jsonl')
        self.launch_path = os.path.join(self.dev_dir, 'e2e-launch.json')
        self.env = dict(os.environ, INST=inst, UPDATES='0')
        if core:                                   # a client of another instance's core (tools/dev.sh CORE)
            self.env['CORE'] = core
            self.env.pop('FOCUS', None)
        else:
            self.env.pop('CORE', None)
        self.env.setdefault('XDG_RUNTIME_DIR', '/run/user/%d' % os.getuid())
        self._hypr_env()
        self._n = 0
        self._manifest = None
        self._version = None

    # ---- environment ---------------------------------------------------------------------------
    def _hypr_env(self):
        rt = self.env['XDG_RUNTIME_DIR']
        if 'HYPRLAND_INSTANCE_SIGNATURE' not in self.env:
            d = os.path.join(rt, 'hypr')
            if os.path.isdir(d):
                for sig in sorted(os.listdir(d), key=lambda s: -os.path.getmtime(os.path.join(d, s))):
                    r = subprocess.run(['hyprctl', 'version'], env=dict(self.env, HYPRLAND_INSTANCE_SIGNATURE=sig),
                                       capture_output=True)
                    if r.returncode == 0:
                        self.env['HYPRLAND_INSTANCE_SIGNATURE'] = sig
                        break
        if 'WAYLAND_DISPLAY' not in self.env and os.path.isdir(rt):
            socks = sorted(s for s in os.listdir(rt) if s.startswith('wayland-') and not s.endswith('.lock'))
            if socks:
                self.env['WAYLAND_DISPLAY'] = socks[0]

    def dev(self, *args, check=True):
        r = subprocess.run([DEV, *args], env=self.env, capture_output=True, text=True)
        if check and r.returncode != 0:
            raise RuntimeError('dev.sh %s: exit %d %s %s' % (' '.join(args), r.returncode, r.stdout.strip(), r.stderr.strip()))
        return r

    def hypr(self, *args):
        return subprocess.run(['hyprctl', *args], env=self.env, capture_output=True, text=True).stdout

    def running(self):
        return self.dev('pid', check=False).returncode == 0

    # ---- launch state --------------------------------------------------------------------------
    # A launch that finds no update-notes.json, or one with another "last_run", shows the app's "Updated to
    # <version>" pill in the bottom right corner until the app ends (no command, no status field shows or
    # closes it). The app rewrites the file at every launch, so a running launch cannot tell afterwards what it
    # found: e2e trusts only a launch it started after writing the file itself.
    def app_version(self):
        if self._version is None:
            out = subprocess.run(['herdr-app', '--version'], env=self.env, capture_output=True, text=True).stdout.split()
            if not out:
                raise RuntimeError('herdr-app --version printed nothing: cannot seed update-notes.json')
            self._version = out[-1]
        return self._version

    def seed_update_notes(self):
        """update-notes.json with last_run = the running app version (no pill at the next launch)."""
        path = os.path.join(self.home, 'update-notes.json')
        notes = self.read_json(path)
        notes = dict(notes) if isinstance(notes, dict) else {}
        version = self.app_version()
        if not version or notes.get('last_run') == version:
            return False
        notes['last_run'] = version
        notes.setdefault('presented', [])
        os.makedirs(self.home, exist_ok=True)
        with open(path + '.e2e', 'w') as f:
            json.dump(notes, f, indent=2)
        os.replace(path + '.e2e', path)
        return True

    def launch_id(self, pid):
        """pid and process start (clock ticks since boot): a restarted app never has both again."""
        st = open('/proc/%d/stat' % pid).read().rsplit(')', 1)[1].split()
        return [pid, int(st[19])]

    def mark_launch(self):
        with open(self.launch_path + '.tmp', 'w') as f:
            json.dump({'launch': self.launch_id(self.pid()), 'version': self.app_version()}, f)
        os.replace(self.launch_path + '.tmp', self.launch_path)

    def no_updates(self, pid):
        """Whether the app with this pid was started with UPDATES=0 (its environment names the refusing address)."""
        with open('/proc/%d/environ' % pid, 'rb') as f:
            return NO_RELEASES.encode() in f.read().split(b'\0')

    def own_launch(self):
        """Whether the running app is the launch e2e started with the seeded update notes and without updates."""
        try:
            pid = self.pid()
            mark = self.read_json(self.launch_path) or {}
            return (mark.get('launch') == self.launch_id(pid) and mark.get('version') == self.app_version()
                    and self.no_updates(pid))
        except (RuntimeError, OSError, ValueError):
            return False

    def start(self):
        self.seed_update_notes()
        self.dev('start')
        self.mark_launch()

    def ensure_running(self):
        if self.running():
            if self.own_launch():
                return False
            print('e2e: %s läuft, aber nicht von e2e gestartet (mögliche Update-Pille der App): Neustart'
                  % self.inst, flush=True)
            self.dev('stop')
        self.start()
        return True

    # ---- commands and dumps --------------------------------------------------------------------
    def do(self, cmd, args=None):
        a = [cmd] + ([json.dumps(args)] if args is not None else [])
        r = self.dev('do', *a, check=False)
        try:
            return json.loads(r.stdout)
        except ValueError:
            return {'ok': False, 'code': r.returncode, 'raw': (r.stdout + r.stderr).strip()}

    def clankshire(self, cmd):
        r = self.dev('do', 'clankshire.' + cmd, check=False)
        if r.returncode != 0:
            raise RuntimeError('clankshire.%s not delivered (mod not shown?): %s' % (cmd, (r.stdout + r.stderr).strip()))
        return True

    def read_json(self, path):
        try:
            with open(path) as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def dump(self, timeout=3.0):
        """Asks for a dump with a fresh token and waits for valid JSON with that token (not just a newer one)."""
        self._n += 1
        tok = 'e%d-%d-%d' % (os.getpid(), self._n, int(time.time() * 1000))
        t0 = time.time()
        self.clankshire('debug:dump:' + tok)
        while time.time() - t0 < timeout:
            d = self.read_json(self.dump_path)
            if isinstance(d, dict) and d.get('req') == tok:
                d['_wait_ms'] = round((time.time() - t0) * 1000, 1)
                return d
            time.sleep(0.01)
        raise TimeoutError('no dump %s within %.1f s' % (tok, timeout))

    def try_dump(self, timeout=1.0):
        try:
            return self.dump(timeout)
        except (RuntimeError, TimeoutError):
            return None

    def wait(self, cond, timeout, interval=0.05, what=''):
        t0 = time.time()
        last = None
        while time.time() - t0 < timeout:
            last = cond()
            if last:
                return last
            time.sleep(interval)
        raise AssertionError('timeout after %.1f s: %s (last: %r)' % (timeout, what or cond, last))

    def wait_focused(self, timeout=None):
        """After Esc on palette, settings or help: until the map has the keyboard again (dump focused true)."""
        t = self.WAIT_FOCUS + 0.5 if timeout is None else timeout
        return self.wait(lambda: (lambda d: d if d and d.get('focused') is True else None)(self.try_dump(0.5)),
                         t, interval=0.02, what='focused true')

    def shot(self, path):
        self.dev('shot', path)
        return path

    def diff_box(self, a, b, crop=None):
        cut = ['-crop', '%dx%d+%d+%d' % (crop[2], crop[3], crop[0], crop[1]), '+repage'] if crop else []
        # %@ (trim box) takes the background from the corner pixels, so a change in a corner gave 0x0 or the
        # inverted region; a 1-px black border keeps the corners background, hence the -1 on x and y below.
        r = subprocess.run(['magick', '(', a, *cut, ')', '(', b, *cut, ')', '-compose', 'difference', '-composite', '-threshold', '0',
                            '-bordercolor', 'black', '-compose', 'over', '-border', '1',
                            '-format', '%@', 'info:'], env=self.env, capture_output=True, text=True, check=True)
        m = re.fullmatch(r'(\d+)x(\d+)([+-]\d+)([+-]\d+)', r.stdout.strip())
        if not m:
            raise RuntimeError('magick diff box: %r' % r.stdout)
        w, h, x, y = (int(v) for v in m.groups())
        if w == 0 or h == 0:
            return None
        x, y = x - 1, y - 1
        return (x + crop[0], y + crop[1], w, h) if crop else (x, y, w, h)

    def fake(self, scenario):
        return self.clankshire('debug:fake:' + scenario)

    def status(self):
        return json.loads(self.dev('status').stdout)

    def pid(self):
        return int(self.dev('pid').stdout.strip())

    def manifest_raw(self):
        if self._manifest is None:
            self._manifest = load_built(BUILD)
        return self._manifest

    @staticmethod
    def tile_rows(mp):
        """The tile grid of a manifest map as rows of "." / "#", the way the engine derives it from its collision
        cells (collision_px, Spec 01 section 4; W1): the raw rows when a cell is a tile."""
        tile = mp['tile']
        k = tile // (mp.get('collision_px') or tile)
        return list(mp['collision']) if k == 1 else _collision.tile_rows(mp['collision'], k, tile)

    def manifest(self, theme=None):
        m = self.manifest_raw()
        themes = m.get('themes') or {}
        tid = next((t for t in (theme, m.get('default_theme'), m.get('base_theme')) if t in themes), next(iter(themes), None))
        t = themes.get(tid) or {}
        return dict(m, maps=t.get('maps', {}), characters=t.get('characters', {}), theme=tid)

    def installed_manifest_path(self):
        return os.path.join(self.home, 'data', 'clankshire', 'build', 'manifest.json')

    def install_current(self):
        """Whether the instance's copy of the bake is the repository's build/ (manifest.json byte-equal)."""
        try:
            with open(os.path.join(BUILD, 'manifest.json'), 'rb') as a, open(self.installed_manifest_path(), 'rb') as b:
                return a.read() == b.read()
        except OSError:
            return False

    # ---- state files ---------------------------------------------------------------------------
    def state_path(self, name):
        return os.path.join(self.state_dir, name)

    def write_state(self, name, obj):
        os.makedirs(self.state_dir, exist_ok=True)
        tmp = self.state_path(name) + '.e2e'
        with open(tmp, 'w') as f:
            json.dump(obj, f)
        os.replace(tmp, self.state_path(name))

    def fresh(self, map='testfeld', client=None, positions=None, timeout=5.0):
        """A new world: state files written, layout main -> clankshire (the mod starts from scratch)."""
        self.ensure_running()
        # Leave the world first: close() of the map writes positions.json, which must not overwrite ours.
        if self.status().get('layout') == 'clankshire':
            self.do('layout.switch', {'name': 'main'})
            self.wait(lambda: self.status().get('layout') == 'main', 5, what='layout main')
            time.sleep(0.3)
        self.write_state('positions.json', positions if positions is not None else {'format': 1, 'last': map, 'maps': {}})
        c = dict(client) if client is not None else {'format': 1}
        c.setdefault('start_menu', False)      # M2: no start menu unless the test asks for it
        c.setdefault('daynight', False)        # E1: no night after the real clock and no random weather (rain would
        c.setdefault('weather', 'off')         # redraw 8 times a second, night changes pictures) unless the test asks
        c.setdefault('weather_url', NO_WEATHER)   # E1: never the real weather service, also after a restart
        c.setdefault('life', False)            # E2: residents stand at home unless the test asks for their own life
        c.setdefault('music_on', False)        # E4: no music player (mpv) unless the test asks for it
        c = {k: v for k, v in c.items() if v is not None}   # a key set to None is left out (its default applies)
        self.write_state('client.json', c)
        t0 = time.time()
        self.do('layout.switch', {'name': 'clankshire'})
        try:
            d = self.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(self.try_dump(0.5)),
                          timeout, interval=0.02, what='first ready dump')
        except AssertionError:
            last = self.try_dump(1.0)
            if last and not last.get('renders'):
                try:
                    shown = {m['name']: m['activeWorkspace']['id'] for m in json.loads(self.hypr('monitors', '-j'))}
                except (ValueError, KeyError):
                    shown = '?'
                raise AssertionError('first ready dump: the window never drew (renders 0), is its workspace shown? '
                                     'monitors show %s' % shown) from None
            raise
        return d, time.time() - t0

    # ---- real keys -----------------------------------------------------------------------------
    def active(self):
        try:
            return json.loads(self.hypr('activewindow', '-j') or '{}')
        except ValueError:
            return {}

    def window_active(self):
        try:
            return self.active().get('pid') == self.pid()
        except (RuntimeError, ValueError):
            return False

    def focus_window(self):
        self.hypr('dispatch', 'hl.dsp.focus({ window = "pid:%d" })' % self.pid())
        time.sleep(0.3)
        return self.window_active()

    def guard(self):
        if not self.window_active():
            raise Skip('test window is not the active window: %s' % self.active().get('class'))

    def key(self, key):
        """One real key press. wtype goes to the ACTIVE window only, so check first; otherwise send_shortcut
        to our pid (single presses only: held keys are let go by the mod's check timer)."""
        if self.window_active():
            subprocess.run(['wtype', '-k', key], env=self.env, check=True)
        else:
            self.hypr('dispatch', 'hl.dsp.send_shortcut({ mods = "", key = "%s", window = "pid:%d" })' % (key, self.pid()))

    def key_down(self, key):
        self.guard()
        subprocess.run(['wtype', '-P', key], env=self.env, check=True)

    def key_up(self, key):
        self.guard()
        subprocess.run(['wtype', '-p', key], env=self.env, check=True)

    # ---- measuring -----------------------------------------------------------------------------
    def bench_offset(self):
        try:
            return os.path.getsize(self.bench_path)
        except OSError:
            return 0

    def bench_since(self, offset):
        try:
            with open(self.bench_path) as f:
                f.seek(offset)
                return [json.loads(line) for line in f if line.strip()]
        except OSError:
            return []

    def launch_age(self):
        st = open('/proc/%d/stat' % self.pid()).read().rsplit(')', 1)[1].split()
        up = float(open('/proc/uptime').read().split()[0])
        return up - int(st[19]) / CLK

    def wait_launch_settled(self):
        age = self.launch_age()
        if age < self.LAUNCH_SETTLED_S:
            time.sleep(self.LAUNCH_SETTLED_S - age)
        return self.launch_age()

    def proc_cpu(self, pid):
        f = open('/proc/%d/stat' % pid).read().rsplit(')', 1)[1].split()
        return (int(f[11]) + int(f[12])) / CLK

    def measure(self, seconds):
        p = self.pid()
        off = self.bench_offset()
        c0, t0 = self.proc_cpu(p), time.time()
        act0 = self.window_active()
        time.sleep(seconds)
        c1, t1 = self.proc_cpu(p), time.time()
        act1 = self.window_active()
        lines = self.bench_since(off)
        lines = lines[1:-1] if len(lines) > 3 else lines
        n = max(1, len(lines))
        s = lambda k: sum(x.get(k, 0) for x in lines)
        win = s('window')
        return {
            'seconds': round(t1 - t0, 2), 'cpu_pct': round(100 * (c1 - c0) / (t1 - t0), 2),
            'draws_per_s': round(win / n, 2), 'frame_ms_avg': round(s('frame_ms') / win, 3) if win else 0,
            'window_ms_avg': round(s('window_ms') / win, 3) if win else 0,
            'scripts_per_s': round(s('scripts') / n, 2),
            'script_ms_avg': round(s('script_ms') / max(1, s('scripts')), 3),
            'frame_ms_max_s': max((x.get('frame_ms', 0) / max(1, x.get('window', 0)) for x in lines), default=0),
            'bench_seconds': len(lines), 'active': act0 and act1,
        }

    def skip(self, reason):
        raise Skip(reason)

    # ---- a second window on the same core (F1) -------------------------------------------------------------------
    def peer(self, suffix='b'):
        """The second person: instance <inst><suffix> with CORE=<inst> (same herdr core, own window and app home).
        Installs the mod and the bake into its home (tools/dev.sh install), then starts it like ensure_running."""
        cache = self.__dict__.setdefault('_peers', {})
        p = cache.get(suffix)
        if p is None:
            p = E2E(self.inst + suffix, core=self.core or self.inst)
            p.dev('install')
            if not p.install_current():
                raise RuntimeError('peer %s: install did not copy build/' % p.inst)
            cache[suffix] = p
        p.ensure_running()
        return p

    def stop(self):
        """Ends this instance's window (a peer: its core is the first instance's and keeps running)."""
        self.dev('stop', check=False)


def load_tests(patterns):
    files = sorted(f for f in os.listdir(TESTS) if f.startswith('test_') and f.endswith('.py'))
    if patterns:
        files = [f for f in files if any(p in f for p in patterns)]
    out = []
    for f in files:
        spec = importlib.util.spec_from_file_location('e2e_' + f[:-3], os.path.join(TESTS, f))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        fns = [(n, fn) for n, fn in vars(mod).items() if n.startswith('test_') and callable(fn)]
        fns.sort(key=lambda x: x[1].__code__.co_firstlineno)
        out += [(f, n, fn) for n, fn in fns]
    return out


def main(argv):
    inst = os.environ.get('INST')
    if not inst:
        print('e2e.py: INST=<name> setzen (eigene Instanz, tools/dev.sh)', file=sys.stderr)
        return 2
    patterns = [a for a in argv if not a.startswith('-')]
    tests = load_tests(patterns)
    if not tests:
        print('e2e.py: keine Tests für %s' % (patterns or 'alle'), file=sys.stderr)
        return 1
    e = E2E(inst)
    e.ensure_running()
    if not os.path.isfile(os.path.join(e.home, 'mods', 'clankshire', 'main.js')):
        print('e2e.py: Mod fehlt in %s: tools/clankshire build && INST=%s tools/dev.sh install' % (e.home, inst), file=sys.stderr)
        return 1
    if not e.install_current():
        print('e2e.py: Inhalte in %s weichen von build/ ab: tools/clankshire build && INST=%s tools/dev.sh install'
              % (e.home, inst), file=sys.stderr)
        return 1
    failed, skipped, passed = [], [], []
    for f, name, fn in tests:
        label = '%s::%s' % (f, name)
        t0 = time.time()
        try:
            fn(e)
            passed.append(label)
            print('ok    %s (%.1f s)' % (label, time.time() - t0), flush=True)
        except Skip as s:
            skipped.append((label, str(s)))
            print('skip  %s: %s' % (label, s), flush=True)
        except Exception as ex:
            failed.append(label)
            print('FAIL  %s (%.1f s): %s' % (label, time.time() - t0, ex), flush=True)
            traceback.print_exc(limit=4)
    print('\n%d ok, %d übersprungen, %d fehlgeschlagen' % (len(passed), len(skipped), len(failed)))
    for label, why in skipped:
        print('  übersprungen: %s: %s' % (label, why))
    for label in failed:
        print('  FEHLER: %s' % label)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
