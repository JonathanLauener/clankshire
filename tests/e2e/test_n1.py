"""N1 rework after the user's answers (2026-11-12, plan/prompts/N1-nacharbeit.md) in the app.

1. Theme lager starts new worlds and new projects on lager2 (map_template).
2. The dialog view's answer panel is half the view wide (the mockup) and lies in front of the close-up where they
   meet; checked in screenshots on lager2 at the full and at half the window width (a second instance on the same
   workspace halves the window).
3. The animation timer: visible but unfocused it runs; not on screen (another workspace shown on the monitor) and
   idle for 30 s (no input, no command but dumps, no agent change) it stands (0 draws/s); a command or an agent
   change wakes it at once. The switch On / Pause when hidden / Off in the settings, in English and German.
   Draws per second are printed for: lager2 visible and unfocused, hidden and quiet, hidden with a working agent.
Workspace moves only on the test workspace (WS) and one empty workspace beside it (WS + 10); the test workspace is
shown again afterwards. No real keys, no clicks.
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from px import Img  # noqa: E402

DEV = os.path.join(ROOT, 'tools', 'dev.sh')
LAGER, MAP = 'lager', 'lager2'
CLIENT = {'format': 1, 'sit_after_s': 0, 'free_drift_after_s': 0}
QUIET_S = 30


# ---- helpers ------------------------------------------------------------------------------------------------
def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def world_on(e, mp=MAP):
    """world.json: the fake spaces' projects on `mp`."""
    e.write_state('world.json', {'format': 1, 'projects': {'local:sp1': {'map': mp}, 'local:sp2': {'map': mp}}})


def start(e, client=None):
    e.ensure_running()
    world_on(e)
    d, _ = e.fresh(MAP, client=dict(client or CLIENT))
    assert d['theme'] == LAGER and d['map'] == MAP, (d['theme'], d['map'])
    return d


def sysd(d):
    return d['systems']['agents']


def load(e, name, n_agents):
    e.clankshire('debug:fake:%s:paused' % name)

    def ok(d):
        s = sysd(d)
        return (s.get('fake') and s['fake']['name'] == name and s['fake']['t'] == 0 and not s['pending_build']
                and len(d['agents']) == n_agents and s['figures'])
    return e.wait(lambda: (lambda d: d if ok(d) else None)(e.dump()), 6, interval=0.1, what='scenario %s' % name)


def panel(d):
    p = d.get('panel')
    return p if p and p.get('id') == 'dialog' and p.get('open') else None


def open_dialog(e, fig_id):
    e.clankshire('debug:open:dialog:' + fig_id)

    def ready(d):
        p = panel(d)
        return d if p and p['figure'] == fig_id and p['phase'] == 'shown' and p['layout'] is not None else None
    return e.wait(lambda: ready(e.dump()), 3, interval=0.05, what='dialog with %s shown' % fig_id)


def need_ws(e):
    ws = e.env.get('WS')
    if not ws:
        e.skip('WS not set: the test moves only its own workspace')
    return ws


def need_desk(e):
    """The test switches the monitor that shows WS to another workspace and back and moves the focus between windows
    for over a minute: only while nobody uses the desktop (FOCUS=1, as for real keys); otherwise skipped."""
    if e.env.get('FOCUS') != '1':
        e.skip('FOCUS=1 not set: the test switches the shown workspace and moves the focus (nobody at the desk only)')


class Other:
    """A second instance (<inst>b) on the same workspace: the windows tile, each gets about half the width."""

    def __init__(self, e):
        self.e = e
        self.env = dict(e.env, INST=e.inst + 'b')
        self.env.pop('FOCUS', None)
        self.pid = None

    def start(self):
        subprocess.run([DEV, 'start'], env=self.env, capture_output=True, text=True, check=True)
        self.pid = int(subprocess.run([DEV, 'pid'], env=self.env, capture_output=True, text=True).stdout.strip())
        return self

    def focus(self):
        self.e.hypr('dispatch', 'hl.dsp.focus({ window = "pid:%d" })' % self.pid)
        time.sleep(0.3)

    def stop(self):
        subprocess.run([DEV, 'stop-core'], env=self.env, capture_output=True, text=True)


def shown_on_monitor(e):
    """From outside (hyprctl): whether a monitor shows the test window's workspace."""
    me = next((c for c in json.loads(e.hypr('clients', '-j') or '[]') if c.get('pid') == e.pid()), None)
    ws = me['workspace']['id'] if me else None
    return any(m['activeWorkspace']['id'] == ws for m in json.loads(e.hypr('monitors', '-j') or '[]'))


def clock(d):
    return d['anim_clock']


def wait_quiet(e, cond, what, timeout=QUIET_S + 15):
    """Dumps only (they are not input) until cond(anim_clock, dump)."""
    return e.wait(lambda: (lambda d: d if cond(clock(d), d) else None)(e.dump()), timeout, interval=1.0, what=what)


def border_hits(img, x, y0, y1, color, tol=24):
    """How many pixels of column x between y0 and y1 have the colour (the panel's line)."""
    want = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    n = 0
    for y in range(y0, y1):
        p = img.get(x, y)
        if all(abs(p[i] - want[i]) <= tol for i in range(3)):
            n += 1
    return n


# ---- 1. the start map --------------------------------------------------------------------------------------
def test_n1_default_map(e):
    """Without a saved position the theme lager starts on lager2; a project without its own map lives there too
    (its residents are lager2's)."""
    e.ensure_running()
    e.write_state('world.json', {'format': 1, 'projects': {}})
    assert e.manifest(LAGER).get('map_template', e.manifest_raw()['themes'][LAGER]['map_template']) == MAP
    d, _ = e.fresh(MAP, client=dict(CLIENT), positions={'format': 1, 'last': None, 'maps': {}})
    assert d['theme'] == LAGER and d['map'] == MAP, (d['theme'], d['map'])
    res = e.manifest_raw()['themes'][LAGER]['maps'][MAP]['residents']
    e.clankshire('debug:fake:residents:paused')

    def ok():
        x = e.dump()
        figs = [f for f in x['figures'] if not f.get('test') and f['agent'] is None]
        return x if x['project'] == 'local:sp1' and figs and {f['id'] for f in figs} <= set(res) \
            and all(f['map'] == MAP for f in figs) else None
    d = e.wait(ok, 6, interval=0.2, what='residents of lager2 for a project without a map')
    print('      Start ohne Position: %s; Projekt ohne Karte: %d Bewohner von %s' % (
        d['map'], len([f for f in d['figures'] if not f.get('test')]), MAP))
    e.clankshire('debug:fake:off')
    no_errors(e, e.dump())


# ---- 2. the answer panel -----------------------------------------------------------------------------------
def check_panel(e, d, where, shot):
    p = panel(d)
    lay, cu = p['layout'], p['closeup']
    W, H = lay['view']
    m = lay['margin']
    ax, ay, aw, ah = lay['answer']
    assert ax == m and aw == min(round(W * 0.5), W - 2 * m), (where, 'answer 50 %', lay['answer'], W)
    assert cu and cu['x'] + cu['rect']['w'] >= W - m, (where, 'close-up on the right', cu['x'], cu['rect'], W)
    assert cu['rect']['y'] == m or cu['rect']['y'] >= 0, (where, cu['rect'])
    assert cu['rect']['w'] == cu['size'][0] * cu['k'], (where, 'close-up at a whole factor', cu)
    assert lay['front'].index('answer') > lay['front'].index('closeup'), lay['front']
    overlap = ax + aw - cu['x']
    img = Img.load(e.shot(shot))
    assert abs(img.w - W) <= 1 and abs(img.h - H) <= 1, (where, img.w, img.h, W, H)
    # the answer panel's right line, also where it crosses the close-up (in front of it)
    x = ax + aw - 1 - lay['border'] // 2
    y0, y1 = ay - lay['lift'] + lay['radius'] + 2, ay - lay['lift'] + ah - lay['radius'] - 2
    hits = border_hits(img, x, y0, y1, lay['colors']['panel_border']) if lay['border'] > 0 and not lay['frames']['bubble'] else None
    print('      %s: Fenster %d px, Antwort %d px (%.1f %%), Nahansicht ab x %d (k %d), Überlappung %d px, Linie %s/%d' % (
        where, W, aw, 100.0 * aw / W, cu['x'], cu['k'], max(0, overlap), hits, y1 - y0))
    if hits is not None:
        assert hits >= (y1 - y0) * 0.9, (where, 'the answer panel\'s line is covered', hits, y1 - y0)
    return overlap


def test_n1_panel_width(e):
    """The answer panel takes half the window width at the full and at half the window width on lager2; the
    close-up stays on the right at its whole factor; where both meet the panel is in front (its line drawn)."""
    need_ws(e)
    start(e)
    d = load(e, 'dialog-states', 5)
    fig = next(f for f in d['figures'] if f['agent'])
    shots = os.path.join(e.dev_dir, 'n1')
    os.makedirs(shots, exist_ok=True)
    d = open_dialog(e, fig['id'])
    W0 = panel(d)['layout']['view'][0]
    check_panel(e, d, 'volle Breite', os.path.join(shots, 'dialog_full.png'))
    other = Other(e).start()
    try:
        d = e.wait(lambda: (lambda x: x if panel(x) and panel(x)['layout']['view'][0] < W0 * 0.7 else None)(e.dump()),
                   8, interval=0.2, what='window at half width')
        time.sleep(0.5)
        d = e.dump()
        ov = check_panel(e, d, 'halbe Breite', os.path.join(shots, 'dialog_half.png'))
        assert ov > 0, 'at half width the panel and the close-up should meet (nothing checked in front)'
    finally:
        other.stop()
        e.clankshire('debug:close')
    e.clankshire('debug:fake:off')
    no_errors(e, e.dump())


# ---- 3. the animation timer --------------------------------------------------------------------------------
def scenario_working(e, first_ms=5000, n=36):
    """One working agent on lager2 whose activity changes first after first_ms, then every 5 s, n times (agent
    events); after the last change it stays working without changes."""
    acts = ['code', 'read', 'test', 'shell']
    tl = [{'at': first_ms + 5000 * (i - 1), 'terminal': 'w1', 'set': {'labels.clankshire.act': acts[i % len(acts)],
                                                     'report': {'app': 'claude-code', 'state': 'working', 'msg': 'Step %d' % i}}}
          for i in range(1, n + 1)]
    sc = {
        'about': 'N1: one agent working on lager2, a new activity every 5 s from first_ms on',
        'spaces': [{'id': 'sp1', 'name': 'Teichner', 'machine': None, 'tabs': []}],
        'terminals': [{'address': 'w1', 'created_ms': -60000,
                       'labels': {'herdr.space': 'sp1', 'herdr.tab': 'tb1', 'herdr.seen': '0', 'clankshire.task': 'Arbeit',
                                  'clankshire.act': 'code'},
                       'status': 'working', 'reported': True, 'turn': 0,
                       'report': {'app': 'claude-code', 'state': 'working', 'msg': 'Step 0'},
                       'program': {'key': 'claude', 'name': 'Claude Code', 'shell': False, 'agent': True}}],
        'timeline': tl,
    }
    path = os.path.join(e.dev_dir, 'n1-working.json')
    with open(path, 'w') as f:
        json.dump(sc, f)
    return path


def test_n1_anim_clock(e):
    """Visible and unfocused: runs. Hidden and quiet for 30 s: 0 draws/s. A command wakes the timer at once while
    still hidden. Hidden and paused again, an agent change wakes it at once; a working agent (a change every 5 s)
    keeps it running. Draws per second printed for the three states."""
    ws = need_ws(e)
    need_desk(e)
    start(e)
    sp = e.manifest_raw()['themes'][LAGER]['maps'][MAP]['spawns']['default']
    e.clankshire('debug:spawn:5:stand:%d,%d' % (sp[0], sp[1] - 2))      # idle of several frames in view
    d = e.wait(lambda: (lambda x: x if x['timers']['anim'] else None)(e.dump()), 3, what='animation timer on')
    assert clock(d)['mode'] == 'hidden' and clock(d)['paused'] is None, clock(d)
    other = Other(e).start()
    hidden_ws = str(int(ws) + 10)
    results = {}
    try:
        other.focus()
        assert not e.window_active(), 'the test window is still active'
        # visible, unfocused, idle for longer than 30 s: keeps running
        d = wait_quiet(e, lambda c, d: c['quiet_ms'] >= (QUIET_S + 1) * 1000 and c['probes'] >= 1, 'idle 30 s, visible')
        c = clock(d)
        assert c['visible'] is True and c['paused'] is None and d['timers']['anim'] is True, (c, d['timers'])
        results['sichtbar, unfokussiert'] = m = e.measure(5)
        assert m['draws_per_s'] >= 1, m
        # another workspace on the monitor: the window is not on screen; idle already: it stands within ~1 s
        e.hypr('dispatch', 'hl.dsp.focus({ workspace = "%s" })' % hidden_ws)
        assert not shown_on_monitor(e), 'the test window is on a shown workspace'
        d = wait_quiet(e, lambda c, d: c['paused'] == 'hidden' and not d['timers']['anim'], 'paused when hidden', 6)
        assert clock(d)['visible'] is False and clock(d)['how'] == 'hyprctl', clock(d)
        time.sleep(0.5)
        results['verborgen, ruhig'] = m = e.measure(5)
        assert m['draws_per_s'] <= 0.4, m
        # a command lifts the pause and starts the timer at once, still hidden (settle() starts it: a window no
        # monitor shows gets no render, G4). The same turn loads a working agent whose first change comes only
        # after the quiet time (FIRST_MS): idle again, the timer stands after 30 s, not before
        t0 = time.time()
        e.clankshire('key:up:d')
        d = e.dump()
        assert not shown_on_monitor(e), 'the test window is on a shown workspace'
        assert clock(d)['paused'] is None and clock(d)['quiet_ms'] < 2000, clock(d)
        assert d['timers']['anim'] is True, ('timer not started by the command while hidden', d['timers'])
        first_ms, changes = (QUIET_S + 8) * 1000, 8      # changes from 38 s to 73 s after the load
        e.clankshire('debug:fake:%s' % scenario_working(e, first_ms, changes))
        t_load = time.time()
        d = wait_quiet(e, lambda c, d: c['paused'] == 'hidden' and not d['timers']['anim'] and len(d['agents']) == 1,
                       'paused again after 30 s idle')
        waited = time.time() - t0
        assert QUIET_S - 0.5 <= waited <= QUIET_S + 3, waited
        results['wieder angehalten nach s'] = round(waited, 1)
        # still hidden and paused, no command: the agent's first change starts the timer at once (logic tick)
        assert not shown_on_monitor(e), 'the test window is on a shown workspace'
        d = wait_quiet(e, lambda c, d: d['timers']['anim'] and c['paused'] is None, 'agent change wakes the timer',
                       first_ms / 1000.0 + 6 - (time.time() - t_load))
        late = time.time() - t_load - first_ms / 1000.0
        assert -0.5 <= late <= 1.5, ('the timer did not start with the agent change', late)
        results['Wiederanlauf nach Agenten-Änderung (verborgen) s'] = round(late, 2)
        time.sleep(QUIET_S + 2)                     # longer than the quiet time: only the agent's changes count
        d = e.dump()
        assert not shown_on_monitor(e), 'the test window is on a shown workspace'
        assert clock(d)['paused'] is None and d['timers']['anim'] is True and clock(d)['quiet_ms'] < 6000, (clock(d), d['timers'])
        results['verborgen, Agent arbeitet'] = m = e.measure(5)
        d = e.dump()
        assert d['timers']['anim'] is True, d['timers']
        # the agent's changes end: 30 s later it stands again; shown again (unfocused, no command) it runs at once
        last_change = t_load + (first_ms + 5000 * (changes - 1)) / 1000.0
        d = wait_quiet(e, lambda c, d: c['paused'] == 'hidden' and not d['timers']['anim'],
                       'paused 30 s after the last agent change', last_change + QUIET_S + 6 - time.time())
        assert time.time() - last_change >= QUIET_S - 1.5, ('paused before 30 s idle', time.time() - last_change)
        e.hypr('dispatch', 'hl.dsp.focus({ workspace = "%s" })' % ws)
        other.focus()
        t2 = time.time()
        d = e.wait(lambda: (lambda x: x if x['timers']['anim'] and clock(x)['paused'] is None else None)(e.dump()), 3,
                   interval=0.1, what='timer on when shown again')
        assert clock(d)['quiet_ms'] >= QUIET_S * 1000 and clock(d)['visible'] is True, clock(d)   # shown, no input
        results['Wiederanlauf nach Zeigen s'] = round(time.time() - t2, 2)
    finally:
        e.hypr('dispatch', 'hl.dsp.focus({ workspace = "%s" })' % ws)
        other.stop()
        try:
            e.clankshire('debug:fake:off')
            e.clankshire('debug:spawn:0')
        except RuntimeError:
            pass
    e.focus_window()
    print('      Zeichnungen/s: %s' % ', '.join('%s %s' % (k, v['draws_per_s'] if isinstance(v, dict) else v)
                                               for k, v in results.items()))
    print('      Messungen: %r' % results)
    no_errors(e, e.dump())


def test_n1_anim_switch(e):
    """Settings, Display: the row Animations cycles On / Pause when hidden (default) / Off, in client.json as "on",
    "hidden", false; the texts in English and German; Off stops the timer, the old false reads as Off."""
    start(e, dict(CLIENT, lang='en'))
    e.clankshire('debug:open:settings')
    e.wait(lambda: (lambda d: d if d.get('panel') and d['panel'].get('id') == 'settings' else None)(e.dump()), 3,
           what='settings')

    def tap(k):
        e.clankshire('key:down:' + k)
        e.clankshire('key:up:' + k)

    def p():
        return e.dump()['panel']

    def to_row():
        for _ in range(len(p()['sections'])):
            if p()['sections'][p()['sel']] == 'display':
                break
            tap('down')
        tap('enter')
        assert p()['view'] == 'display', p()['view']
        ids = [r['id'] for r in p()['rows']]
        for _ in range(ids.index('animations') - p()['sel']):
            tap('down')
        assert p()['item'] == 'animations', p()['item']

    to_row()
    row = lambda: next(r for r in p()['rows'] if r['id'] == 'animations')
    client = lambda: e.read_json(e.state_path('client.json')) or {}
    assert (row()['value'], row()['text'], row()['label']) == ('hidden', 'Pause when hidden', 'Animations'), row()
    seen = []
    saved = {}
    for want_v, want_t, want_c in (('off', 'Off', False), ('on', 'On', 'on'), ('hidden', 'Pause when hidden', 'hidden')):
        tap('enter')
        e.wait(lambda: client().get('animations') == want_c, 2, what='client.json animations %r' % want_c)
        saved[want_v] = client()
        d = e.dump()
        assert (row()['value'], row()['text']) == (want_v, want_t), row()
        assert d['anim_clock']['mode'] == want_v, d['anim_clock']
        if want_v == 'off':
            assert d['anim_clock']['paused'] == 'off', d['anim_clock']
        seen.append(want_t)
    e.clankshire('debug:set:lang:de')
    texts = []
    for want_v, want_t in (('off', 'Aus'), ('on', 'An'), ('hidden', 'Pause, wenn verborgen')):
        tap('enter')
        e.wait(lambda: row()['value'] == want_v, 2, what='row %s' % want_v)
        assert row()['text'] == want_t and row()['label'] == 'Animationen', row()
        texts.append(want_t)
    e.clankshire('debug:close')
    e.clankshire('debug:set:lang:en')
    # a restart with the client.json the switch wrote for On (not the default): On again, in the dump and the row
    assert saved['on'].get('animations') == 'on', saved['on']
    d, _ = e.fresh(MAP, client=saved['on'])
    assert d['settings']['animations'] == 'on' and d['anim_clock']['mode'] == 'on', (d['settings'], d['anim_clock'])
    e.clankshire('debug:open:settings')
    e.wait(lambda: (lambda d: d if d.get('panel') and d['panel'].get('id') == 'settings' else None)(e.dump()), 3,
           what='settings after the restart')
    to_row()
    assert (row()['value'], row()['text']) == ('on', 'On'), row()
    e.clankshire('debug:close')
    # the value before N1: false is Off
    d, _ = e.fresh(MAP, client=dict(CLIENT, animations=False))
    assert d['anim_clock']['mode'] == 'off' and d['timers']['anim'] is False, (d['anim_clock'], d['timers'])
    print('      Schalter en: %s; de: %s; nach Neustart mit "on": On; animations false = Aus'
          % (' / '.join(seen), ' / '.join(texts)))
    no_errors(e, e.dump())


# ---- 4. the player's jump after a door (G2 rework) ---------------------------------------------------------
def test_n1_jump_node(e):
    """A door entered walking down whose exit lies right under the interior's spawn (tests/fixtures/
    n1-door-down.json): the first frame on the interior stands on the spawn's anchor (node --test
    tests/e2e/n1_logic.test.mjs; 140 tries over frame phases and render delays, walking and running)."""
    r = subprocess.run(['node', '--test', os.path.join(HERE, 'n1_logic.test.mjs')], capture_output=True, text=True)
    keep = ('pass ', 'fail ', 'tests ')
    lines = [ln.lstrip('#ℹ ').strip() for ln in r.stdout.splitlines() if ln.lstrip('#ℹ ').startswith(keep)]
    print('      node --test n1_logic.test.mjs: %s' % ', '.join(lines))
    assert r.returncode == 0, (r.stdout[-4000:] + r.stderr[-2000:])
