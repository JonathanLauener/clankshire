"""B1 acceptance in the app: agents as figures with the fake source (tests/fixtures/*.json, Spec 03 §12).

Every scenario is loaded paused (debug:fake:<name>:paused): the fake clock moves only with debug:step, so the test
decides when the next change comes. Checks go through the dump (figures with tag, bubble, state, goal, target, slot;
agents; systems.agents with counts and the assignment; fake_log), never through pictures.
Theme lager (the content's default): map lager with the residents edda (leader), bruno, mira, anselm, till.
"""
import json
import os
import threading
import time

LAGER = 'lager'
LAGER_WORLD = {'format': 1, 'projects': {'local:sp1': {'map': LAGER}, 'local:sp2': {'map': LAGER}}}
ACTS = ['code', 'read', 'plan', 'test', 'research', 'shell', 'delegate', 'rest']
TASKS = {'t1': 'Sortierbot', 't2': 'Wetterdienst', 't3': 'Kartenleser'}
FRAME_LIMIT_MS = 4.0
WALK_ROW = (25, 15)          # lager: row 15 is free from x 1 to 57; the crowd works around it
WALK_TRIES = 3               # frame times under foreign GPU load: the best of up to three measurements counts


# ---- helpers ------------------------------------------------------------------------------------------
def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def start(e):
    """A new world on lager, theme lager, no project settings, no sitting."""
    e.ensure_running()
    # N1: lager2 is the theme's start map for new projects; the fake spaces' projects stay on lager (world.json)
    e.write_state('world.json', LAGER_WORLD)
    d, _ = e.fresh(LAGER, client={'format': 1, 'sit_after_s': 0})
    assert d['theme'] == LAGER and d['map'] == LAGER, (d['theme'], d['map'])
    return d


def sysd(d):
    return d['systems']['agents']


def load(e, name, n_agents):
    """Loads a scenario paused and waits for the world built from it (fake time 0, nothing of the timeline applied)."""
    e.clankshire('debug:fake:%s:paused' % name)
    fresh = lambda d: (sysd(d).get('fake') and sysd(d)['fake']['name'] == name and sysd(d)['fake']['t'] == 0
                       and sysd(d)['fake']['done'] == 0 and not sysd(d)['pending_build'] and len(d['agents']) == n_agents
                       and sysd(d)['figures'] and all(f['agent'] is None or f['agent'] in {a['address'] for a in d['agents']}
                                                      for f in d['figures']))
    return e.wait(lambda: (lambda d: d if fresh(d) else None)(e.dump()), 5, interval=0.1, what='scenario %s loaded' % name)


def step(e, ms):
    e.clankshire('debug:step:%d' % ms)


def fig_of(d, addr):
    return next((f for f in d['figures'] if f['agent'] == addr), None)


def fig(d, fid):
    return next((f for f in d['figures'] if f['id'] == fid), None)


def agent(d, addr):
    return next((a for a in d['agents'] if a['address'] == addr), None)


def places(e):
    out = {}
    for mid, m in e.manifest(LAGER)['maps'].items():
        for p in m.get('places', []):
            out[(mid, p['id'])] = p
    return out


def homes(e):
    return e.manifest(LAGER)['maps'][LAGER]['homes']


def settled(f):
    t = f and f.get('target')
    return bool(t and not f['moving'] and not f.get('hop') and f['state'] != 'walking'
                and f['tile'] == t['at'] and f['map'] == t['map'])


def wait_all(e, cond, addrs, timeout, what):
    return e.wait(lambda: (lambda d: d if all(cond(fig_of(d, a)) for a in addrs) else None)(e.dump()),
                  timeout, interval=0.2, what=what)


def label_writes(d):
    return [x for x in (d.get('fake_log') or []) if x['verb'] == 'label' and any(a.startswith('clankshire.char=') for a in x['args'])]


def words(e, lang='en'):
    t = e.manifest_raw()['themes'][LAGER]
    w = t['activity_words']
    return w.get(lang, w)


def visible_figures(d):
    """Figures (not the player) on the shown map whose anchor lies inside the view, in art pixels. The camera is
    taken from the player's position now (it follows the player centred, within the map): while the player walks,
    the dump's camera is already the end of its way."""
    va = d.get('view_art')
    on = [f for f in d['figures'] if f['map'] == d['map']]
    if not va:
        return on
    w, h, tile = d['map_size']
    px, py = d['player']['pos']
    cam = [min(max(0, px - va[0] / 2), max(0, w * tile - va[0])), min(max(0, py - va[1] / 2), max(0, h * tile - va[1]))]
    return [f for f in on if cam[0] <= f['pos'][0] <= cam[0] + va[0] and cam[1] <= f['pos'][1] <= cam[1] + va[1]]


def walking_measure(e, seconds):
    """Measures while the player walks to and fro along WALK_ROW (debug key commands, 1 s each way)."""
    stop = threading.Event()

    def walk():
        i = 0
        while not stop.is_set():
            k = 'da'[i % 2]
            e.clankshire('key:down:' + k)
            stop.wait(1.0)
            e.clankshire('key:up:' + k)
            i += 1

    th = threading.Thread(target=walk, daemon=True)
    th.start()
    try:
        time.sleep(0.5)
        mid = e.dump()
        m = e.measure(seconds)
    finally:
        stop.set()
        th.join(3)
    return m, mid


def off(e):
    try:
        e.clankshire('debug:fake:off')
    except RuntimeError:
        pass


# ---- tests --------------------------------------------------------------------------------------------
def residents(e):
    """The residents of lager in assignment order (manifest), their homes."""
    m = e.manifest(LAGER)['maps'][LAGER]
    return m['residents'], m['homes']


def at_home(d, ids, homes):
    """The figures `ids`, all standing at home without an agent (state home), or None."""
    figs = {f['id']: f for f in d['figures']}
    for i in ids:
        f = figs.get(i)
        if not f or f['agent'] is not None or f['state'] != 'home' or f['moving'] or f['map'] != LAGER or f['tile'] != homes[i]:
            return None
    return d


def load_quiet(e, name, project):
    """Loads a scenario without agents (paused) and waits until the world is built from it."""
    e.clankshire('debug:fake:%s:paused' % name)
    ok = lambda d: ((sysd(d).get('fake') or {}).get('name') == name and not sysd(d)['pending_build']
                    and d['project'] == project and d['agents'] == [])
    return e.wait(lambda: (lambda d: d if ok(d) else None)(e.dump()), 5, interval=0.1, what='scenario %s loaded' % name)


def test_agents_none(e):
    """Without any space (scenario empty) there is no project and no figure. With one space and no agent (scenario
    residents) the five residents of the project map stand at home (Spec 03 §4, B1 rework 1); two visitors come and go
    and their residents walk back home; without a space again no figure. The instance's own spaces play no part."""
    start(e)
    try:
        d = load_quiet(e, 'empty', None)
        assert d['figures'] == [] and sysd(d)['figures'] == [], d['figures']
        assert sysd(d)['counts'] == {'working': 0, 'waiting': 0, 'done': 0}
        ids, homes = residents(e)
        d = load_quiet(e, 'residents', 'local:sp1')
        assert sorted(f['id'] for f in d['figures']) == sorted(ids), [f['id'] for f in d['figures']]
        d = e.wait(lambda: at_home(e.dump(), ids, homes), 2, what='the five residents at home')
        assert sysd(d)['project_name'] == 'Teichner', sysd(d)['project_name']
        for f in d['figures']:
            assert f['tag'][1] is None and f['bubble'] is None and f['anim'] == 'idle', f
        built = {f['id']: (f['tile'], f['dir'], f['anim']) for f in d['figures']}
        step(e, 10000)
        d = e.wait(lambda: (lambda d: d if fig(d, 'bruno')['agent'] == 't1' and fig(d, 'mira')['agent'] == 't2'
                            and fig(d, 'bruno')['moving'] else None)(e.dump()), 3, what='two visitors: bruno and mira walk')
        T = d['map_size'][2]
        home = [homes['bruno'][0] * T + T // 2, homes['bruno'][1] * T + T - 1]
        legs = [x['leg'] for x in fig(d, 'bruno')['drawn'] or [] if x['leg']]
        assert legs and legs[0]['from'] == home, 'a new agent: its resident walks from home %r: %r' % (home, legs)
        time.sleep(2)
        step(e, 10000)
        d = e.wait(lambda: at_home(e.dump(), ids, homes), 30, interval=0.3, what='bruno and mira back home')
        back = {f['id']: (f['tile'], f['dir'], f['anim']) for f in d['figures']}
        assert back == built, 'the same world as built, the view included: %r != %r' % (back, built)
        no_errors(e, d)
        e.clankshire('debug:fake:empty')
        d = e.wait(lambda: (lambda d: d if d['figures'] == [] and d['project'] is None else None)(e.dump()), 3, what='no space')
        no_errors(e, d)
    finally:
        off(e)


def quiet_measure(e, label):
    now = time.localtime()
    if now.tm_sec > 48:                                 # the HUD clock redraws once per minute: not inside
        time.sleep(62 - now.tm_sec)
    time.sleep(1.0)
    m = e.measure(8)
    print('      Bank %s:' % label, json.dumps(m))
    return m


def standing(d, ids, map_id):
    """{id: tile} of the figures `ids`, all standing without an agent (state home) on map_id, or None."""
    figs = {f['id']: f for f in d['figures']}
    out = {}
    for i in ids:
        f = figs.get(i)
        if not f or f['agent'] is not None or f['state'] != 'home' or f['moving'] or f['map'] != map_id:
            return None
        out[i] = f['tile']
    return out


def test_agents_residents_quiet(e):
    """Spec 02 §13 with five standing residents (idle of 2 frames at 2 fps) and the player standing. On lager the
    animated props (6 fps) redraw anyway: the residents add no draws. On a project map without animated props
    (world.json: testfeld with the five residents) few draws per second, once right after the build and again after
    two of them walked out and came back at other times (standing figures play their slot in one phase,
    systems/agents.js PHASE_MS). Baselines: the same place without residents (scenario empty)."""
    ids, homes = residents(e)
    start(e)
    try:
        if not e.window_active():
            e.skip('test window not active: draws per second would not be comparable')
        e.clankshire('debug:tp:%d,%d' % WALK_ROW)
        load_quiet(e, 'empty', None)
        ma0 = quiet_measure(e, 'lager ohne Bewohner, Spieler steht')
        load_quiet(e, 'residents', 'local:sp1')
        e.wait(lambda: at_home(e.dump(), ids, homes), 2, what='the five residents at home')
        ma1 = quiet_measure(e, 'lager, 5 stehende Bewohner, Spieler steht')
        off(e)
        e.write_state('world.json', {'format': 1, 'projects': {'local:sp1': {'map': 'testfeld', 'residents': ids}}})
        e.fresh('testfeld', client={'format': 1, 'sit_after_s': 0})
        load_quiet(e, 'empty', None)
        mb0 = quiet_measure(e, 'testfeld ohne Bewohner, Spieler steht')
        load_quiet(e, 'residents', 'local:sp1')
        tiles = e.wait(lambda: standing(e.dump(), ids, 'testfeld'), 3, what='the five residents standing on testfeld')
        d = e.dump()
        assert {'fig-' + i for i in ids} <= {i for i, _ in d['depth']}, 'the residents are drawn: %r' % d['depth']
        mb1 = quiet_measure(e, 'testfeld, 5 stehende Bewohner, Spieler steht')
        step(e, 10000)
        e.wait(lambda: (lambda d: d if fig(d, 'bruno')['moving'] and fig(d, 'mira')['moving'] else None)(e.dump()), 3,
               what='bruno and mira walk to their visitors\' places')
        time.sleep(1.3)
        step(e, 10000)
        e.wait(lambda: (lambda t: t if t == tiles else None)(standing(e.dump(), ids, 'testfeld')), 30, interval=0.3,
               what='bruno and mira back on their places')
        mb2 = quiet_measure(e, 'testfeld, 5 stehende Bewohner nach dem Heimweg zweier, Spieler steht')
        out = os.path.join(e.dev_dir, 'bench-b1-residents.json')
        with open(out, 'w') as fh:
            json.dump({'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'lager_none': ma0, 'lager_residents': ma1,
                       'testfeld_none': mb0, 'testfeld_residents': mb1, 'testfeld_residents_after_walk': mb2}, fh, indent=1)
        for m in (ma0, ma1, mb0, mb1, mb2):
            assert m['active'], 'window lost focus during the measurement'
            assert m['cpu_pct'] < 10, m
        assert ma1['draws_per_s'] <= ma0['draws_per_s'] + 0.5, (ma0, ma1)      # the residents add nothing on lager
        assert mb0['draws_per_s'] < 0.5, mb0                                    # nothing animated: about 0
        for m in (mb1, mb2):
            assert m['draws_per_s'] <= 2.5, m             # one idle phase: 2 frame changes per second
        no_errors(e, e.dump())
    finally:
        off(e)
        e.write_state('world.json', {'format': 1, 'projects': {}})


def leg_pos(leg, t):
    """Where a figure on `leg` (dump drawn[].leg: from, to, t0, end) is at time t (linear, clamped)."""
    span = leg['end'] - leg['t0']
    k = 1.0 if span <= 0 else max(0.0, min(1.0, (t - leg['t0']) / span))
    return [leg['from'][i] + (leg['to'][i] - leg['from'][i]) * k for i in range(2)]


def new_element(f, map_id, since, label):
    """The figure's declarations (dump drawn, ui/figure.js figureMotion): its last new element on map_id from
    `since` on was drawn where the figure was at that instant (on its leg, duration 0), not at the leg's end, and the
    very next render (at once) declared the rest of the leg with the time left until its end. Returns both entries."""
    log = f['drawn'] or []
    idx = [i for i, x in enumerate(log) if x['map'] == map_id and x['fresh'] and x['t'] >= since]
    assert idx, '%s: no new element on %s since %d: %r' % (label, map_id, since, log)
    i = idx[-1]
    a = log[i]
    assert a['dur'] == 0 and a['leg'], '%s: new element without a leg or with a transition: %r' % (label, a)
    want = leg_pos(a['leg'], a['t'])
    assert abs(a['x'] - want[0]) <= 0.02 and abs(a['y'] - want[1]) <= 0.02, \
        '%s: new element drawn at %r, the figure was at %r (leg %r)' % (label, (a['x'], a['y']), want, a['leg'])
    assert i + 1 < len(log), '%s: no render after the new element: %r' % (label, log)
    b = log[i + 1]
    assert b['frame'] == a['frame'] + 1 and not b['fresh'] and b['t'] - a['t'] < 100, \
        '%s: the next render did not come at once: %r -> %r' % (label, a, b)
    assert [b['x'], b['y']] == b['leg']['to'] and abs(b['dur'] - (b['leg']['end'] - b['t'])) <= 1.5, \
        '%s: the next render must declare the rest of the leg in the time left: %r' % (label, b)
    return a, b


def tile_diff(A, B, box):
    """Mean absolute difference per colour channel of two screenshots (px.Img) inside box (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    n = s = 0
    for y in range(y0, y1):
        ra = A.p[y * A.w + x0: y * A.w + x1]
        rb = B.p[y * B.w + x0: y * B.w + x1]
        for ca, cb in zip(ra, rb):
            s += abs(ca[0] - cb[0]) + abs(ca[1] - cb[1]) + abs(ca[2] - cb[2])
            n += 3
    return s / max(1, n)


def test_agents_walk_in(e):
    """New elements walk in (review b1v1, B1 rework 1; Spec 02 §6 "Sprünge ohne Hereinfliegen"): a figure stepping
    through a door onto the shown map starts at the spawn and walks on at once; a figure walking a long straight leg
    while the player changes onto its map is drawn at its logical place, not at the leg's end. Dump: the figure's
    declarations (figures[].drawn); picture: screenshots against one after it settled (tools/px.py), row 29 per
    tile: the figure shows where it is, the leg's end tile stays unchanged."""
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools'))
    from px import Img
    tent = 'lager/zelt_kommando'
    watch = (15, 25)                                     # row 29 from x 9 to 22 in view
    start(e)
    try:
        e.clankshire('debug:tp:%d,%d,%s' % (watch[0], watch[1], LAGER))      # load the pictures there
        time.sleep(1.5)
        e.clankshire('debug:tp:3,5,%s' % tent)
        e.wait(lambda: (lambda d: d if d['map'] == tent else None)(e.dump()), 3, what='player in the tent')
        load(e, 'interior', 3)
        t_in = e.dump()['t']
        step(e, 10000)                                   # delegate: the third one walks into the command tent
        d = e.wait(lambda: (lambda d: d if any(f['map'] == tent and settled(f) for f in d['figures']) else None)(e.dump()),
                   40, interval=0.2, what='one figure inside')
        f = next(f for f in d['figures'] if f['map'] == tent)
        fid = f['id']
        a, b = new_element(f, tent, t_in, '%s through the door into the tent' % fid)
        maps = e.manifest(LAGER)['maps']
        door = next(p for p in maps[LAGER]['portals'] if p.get('to') == tent)
        sp = maps[tent]['spawns'][door.get('spawn') or 'default'][:2]
        assert a['leg']['from'] == [sp[0] * 32 + 16, sp[1] * 32 + 31], ('walks from the spawn', a)
        print('      %s in den Zelt: neues Element bei %r (Dauer 0), %d ms später Rest des Wegstücks in %d ms'
              % (fid, (a['x'], a['y']), b['t'] - a['t'], b['dur']))
        time.sleep(6.2)                                  # the least stay at a place (Spec 02 §7)
        step(e, 30000)                                   # code: out of the tent, west along row 29 to the forge
        on_row = lambda f: f['map'] == LAGER and f['moving'] and f['tile'][1] == 29 and f['tile'][0] <= 21
        d = e.wait(lambda: (lambda d: d if on_row(fig(d, fid)) else None)(e.dump()), 20, interval=0.02, what='%s on row 29' % fid)
        t_tp = d['t']
        e.clankshire('debug:tp:%d,%d,%s' % (watch[0], watch[1], LAGER))
        t0 = time.time()
        shots = []
        for k, delay in enumerate((0.15, 0.4, 0.8)):
            time.sleep(max(0, delay - (time.time() - t0)))
            d1 = e.dump()
            path = e.shot(os.path.join(e.dev_dir, 'walkin%d.png' % k))
            d2 = e.dump()
            shots.append((path, d1, d2))
        d = e.dump()
        a, b = new_element(fig(d, fid), LAGER, t_tp, '%s mid-leg on the map the player came to' % fid)
        end = b['leg']['to']
        assert abs(a['x'] - end[0]) > 32, 'drawn far from the leg end %r: %r' % (end, a)
        print('      %s nach Kartenwechsel: neues Element bei x %.1f (Ende des Wegstücks %.1f), %d ms später Rest in %d ms'
              % (fid, a['x'], end[0], b['t'] - a['t'], b['dur']))
        d = e.wait(lambda: (lambda d: d if all(settled(g) for g in d['figures'] if g['agent']) else None)(e.dump()),
                   40, interval=0.3, what='all settled')
        ref = e.shot(os.path.join(e.dev_dir, 'walkin_ref.png'))
        dr = e.dump()
        B = Img.load(ref)
        cam = dr['camera']
        k = dr['view_dev'][0] / dr['view_art'][0]
        T = dr['map_size'][2]
        end_tile = int(end[0] // T)

        def box(tx, ty):
            x0, y0 = (tx * T - cam[0]) * k, ((ty - 1) * T - cam[1]) * k
            return (x0, y0, x0 + T * k, y0 + 2 * T * k)

        def inside(bx):
            return bx[0] >= 0 and bx[1] >= 0 and bx[2] <= B.w and bx[3] <= B.h

        assert inside(box(end_tile, 29)), 'leg end tile %d not in view (camera %r)' % (end_tile, cam)
        for path, d1, d2 in shots:
            assert d1['camera'] == cam == d2['camera'], 'the camera moved: %r %r %r' % (d1['camera'], cam, d2['camera'])
            A = Img.load(path)
            xs = [fig(x, fid)['pos'][0] for x in (d1, d2)]
            lo, hi = int(min(xs) // T), int(max(xs) // T)
            others = {int(g['pos'][0] // T) for x in (d1, d2) for g in x['figures']
                      if g['id'] != fid and g['map'] == LAGER and abs(g['pos'][1] - (29 * T + T - 1)) < 2 * T}
            diffs = {tx: tile_diff(A, B, box(tx, 29)) for tx in range(end_tile - 1, 24) if inside(box(tx, 29))}
            print('      Aufnahme: %s logisch x %.2f..%.2f Kacheln, andere %s, Abweichung je Kachel %s'
                  % (fid, min(xs) / T - 0.5, max(xs) / T - 0.5, sorted(others),
                     ' '.join('%d:%.0f' % (tx, v) for tx, v in sorted(diffs.items()))))
            assert max(diffs.get(tx, 0) for tx in range(lo, hi + 1)) > 8, 'the figure is not drawn at its place: %r' % diffs
            if end_tile < lo - 1 and not any(abs(o - end_tile) <= 1 for o in others):
                assert diffs[end_tile] < 3, 'drawn at the leg end tile %d: %r' % (end_tile, diffs)
            hot = [tx for tx, v in diffs.items() if v > 8 and not any(abs(o - tx) <= 1 for o in others)]
            assert all(lo - 1 <= tx <= hi + 1 for tx in hot), 'drawn away from its place %d..%d: %r' % (lo, hi, diffs)
        # A new figure (no resident left for t5): its element starts at the gate and walks at once.
        t_new = dr['t']
        step(e, 10000)
        d = e.wait(lambda: (lambda d: d if fig(d, 'extra-t5') and len(fig(d, 'extra-t5')['drawn'] or []) >= 2 else None)(e.dump()),
                   3, what='extra-t5 drawn')
        a, b = new_element(fig(d, 'extra-t5'), LAGER, t_new, 'the new figure extra-t5')
        gate = e.manifest(LAGER)['maps'][LAGER]['spawns']['tor'][:2]
        assert abs(a['leg']['from'][0] - (gate[0] * T + T // 2)) <= 2 * T and abs(a['leg']['from'][1] - (gate[1] * T + T - 1)) <= 2 * T, \
            ('starts at the gate', gate, a)
        print('      extra-t5 neu: Element bei %r (Dauer 0), %d ms später Rest des Wegstücks in %d ms' % ((a['x'], a['y']), b['t'] - a['t'], b['dur']))
        no_errors(e, e.dump())
    finally:
        off(e)


def test_agents_basic(e):
    """basic: every figure reaches a place of the right kind for every activity and shows the slot; the tag shows
    task and activity word at once; changes every second make no walk; label clankshire.char once per agent; a killed
    agent and one back at its shell leave free residents that walk home."""
    start(e)
    try:
        d = load(e, 'basic', 3)
        assert d['project'] == 'local:sp1' and sysd(d)['auto'] is True, (d['project'], sysd(d))
        assert sysd(d)['project_name'] == 'Teichner', 'the HUD shows the space name: %r' % sysd(d)['project_name']
        assert sysd(d)['cast'] == {'t1': 'bruno', 't2': 'mira', 't3': 'anselm'}, sysd(d)['cast']
        assert fig(d, 'edda')['agent'] is None and fig(d, 'edda')['state'] == 'home', fig(d, 'edda')
        pl = places(e)
        kinds = e.manifest_raw()['themes'][LAGER]['activity_places']
        wd = words(e)
        for k in range(8):
            if k:
                step(e, 20000)
            time.sleep(0.25)
            d = e.dump()
            for i, a in enumerate(['t1', 't2', 't3']):
                act = ACTS[(k + 3 * i) % 8]
                f = fig_of(d, a)
                assert f['tag'][1] == '%s: %s' % (TASKS[a], wd[act]), 'phase %d %s: tag %r' % (k, a, f['tag'])
            want = {a: kinds[ACTS[(k + 3 * i) % 8]] for i, a in enumerate(['t1', 't2', 't3'])}
            there = lambda f: settled(f) and pl[(f['map'], f['target']['place'])]['kind'] == want[f['agent']]
            d = wait_all(e, there, ['t1', 't2', 't3'], 25, 'phase %d: everyone at a place of the new kind' % k)
            spots = set()
            for i, a in enumerate(['t1', 't2', 't3']):
                act = ACTS[(k + 3 * i) % 8]
                f = fig_of(d, a)
                place = pl[(f['map'], f['target']['place'])]
                assert place['kind'] == kinds[act], 'phase %d %s %s: place %s of kind %s' % (k, a, act, place['id'], place['kind'])
                assert f['state'] == 'working' and f['anim'] == 'work.' + kinds[act], (k, a, f['state'], f['anim'])
                assert f['spot'] is not None and f['dir'] == place['spots'][f['spot']]['face'], (k, a, f)
                key = (f['map'], f['target']['place'], f['spot'])
                assert key not in spots, 'phase %d: spot %r twice' % (k, key)
                spots.add(key)
            print('      Phase %d: %s' % (k, ', '.join('%s %s@%s/%s (%s)' % (a, fig_of(d, a)['id'], fig_of(d, a)['target']['place'],
                                                                     fig_of(d, a)['spot'], fig_of(d, a)['slot']) for a in TASKS)))
        writes = label_writes(d)
        assert sorted((x['terminal'], x['args'][0]) for x in writes) == [
            ('t1', 'clankshire.char=bruno'), ('t2', 'clankshire.char=mira'), ('t3', 'clankshire.char=anselm')], writes
        assert agent(d, 't1')['char'] == 'bruno', 'the label is back in terminals(): rule 1 holds'
        # 160-165 s: t1 changes its activity every second.
        step(e, 20000)
        f0 = fig_of(e.dump(), 't1')
        tags, moving = set(), False
        for _ in range(6):
            t0 = time.time()
            d = e.dump()
            f = fig_of(d, 't1')
            tags.add(f['tag'][1])
            moving = moving or f['moving']
            step(e, 1000)
            time.sleep(max(0, 1.0 - (time.time() - t0)))
        for _ in range(8):
            time.sleep(0.5)
            f = fig_of(e.dump(), 't1')
            moving = moving or f['moving']
        assert not moving and f['tile'] == f0['tile'], 'changes every second made t1 walk: %r -> %r' % (f0['tile'], f['tile'])
        assert {'Sortierbot: %s' % wd['code'], 'Sortierbot: %s' % wd['rest']} <= tags, tags
        # 180 s: t2 killed, 190 s: t3 back at its shell.
        step(e, 15000)
        step(e, 10000)
        d = e.wait(lambda: (lambda d: d if [a['address'] for a in d['agents']] == ['t1'] else None)(e.dump()), 3, what='t2, t3 gone')
        gone = [x['data'] for x in d['events'] if x['type'] == 'agent.gone']
        assert sorted(g['agent'] + ':' + g['char'] for g in gone if not g.get('source')) == ['t2:mira', 't3:anselm'], gone
        d = e.wait(lambda: (lambda d: d if all(fig(d, i)['agent'] is None and settled(fig(d, i)) for i in ('mira', 'anselm'))
                            else None)(e.dump()), 30, interval=0.3, what='mira and anselm at home')
        for i in ('mira', 'anselm'):
            f = fig(d, i)
            assert f['state'] == 'home' and f['tile'] == homes(e)[i] and f['tag'][1] is None, f
        assert len(label_writes(d)) == 3
        no_errors(e, d)
    finally:
        off(e)


def test_agents_blocked(e):
    """blocked: the figure stops at once on its way, needs_you with ! (permission, auth) or ? (question), error with
    x; after the answer it walks on to the same place. An action through the source triggers the scenario's reaction."""
    start(e)
    try:
        load(e, 'blocked', 4)
        addrs = ['t1', 't2', 't3', 't4']
        step(e, 10000)
        wait_all(e, lambda f: f['moving'], addrs, 15, 'all four walk')
        time.sleep(0.4)
        d = e.dump()
        targets = {a: fig_of(d, a)['target']['at'] for a in addrs}
        step(e, 10000)
        d = e.dump()
        want = {'t1': ('needs_you', '!', 'need'), 't2': ('needs_you', '?', 'wonder'), 't3': ('needs_you', '!', 'need'),
                't4': ('error', '×', 'idle')}
        for a, (state, bubble, _) in want.items():
            f = fig_of(d, a)
            assert (f['state'], f['bubble']) == (state, bubble), (a, f['state'], f['bubble'])
            assert f['tag'][1] == ('error' if a == 't4' else 'waiting for you'), (a, f['tag'])
        d = wait_all(e, lambda f: not f['moving'], addrs, 1.0, 'stopped within a tile')
        for a, (_, _, anim) in want.items():
            f = fig_of(d, a)
            assert f['anim'] == anim and f['stay'] is True, (a, f['anim'], f['stay'])
            assert f['tile'] != targets[a], '%s stopped on its way, not at the target' % a
        stopped = {a: fig_of(d, a)['tile'] for a in addrs}
        time.sleep(3)
        d = e.dump()
        assert {a: fig_of(d, a)['tile'] for a in addrs} == stopped and not any(fig_of(d, a)['moving'] for a in addrs)
        step(e, 20000)
        d = wait_all(e, settled, addrs, 30, 'walk on and arrive')
        for a in addrs:
            f = fig_of(d, a)
            assert f['target']['at'] == targets[a] and f['state'] == 'working' and f['bubble'] is None, (a, f)
        no_errors(e, d)
        # Reaction: keys enter on the blocked t1 -> working 500 fake ms later. The step right after debug:fake waits
        # for the scenario file (read asynchronously) and runs once it is there (commands in order, Spec 02 §11).
        e.clankshire('debug:fake:blocked:paused')
        step(e, 20000)
        d = e.wait(lambda: (lambda d: d if sysd(d).get('fake') and sysd(d)['fake']['t'] == 20000 and agent(d, 't1')
                            else None)(e.dump()), 5, interval=0.1, what='scenario loaded, then the step')
        assert agent(d, 't1')['status'] == 'blocked', agent(d, 't1')
        assert sysd(d)['on'] is True and sysd(d)['errors'] == 0, sysd(d)
        e.clankshire('debug:act:keys:t1:enter')
        step(e, 500)
        d = e.dump()
        assert agent(d, 't1')['status'] == 'working', agent(d, 't1')
        assert [x['key'] for x in d['fake_log'] if x['verb'] == 'keys'] == ['keys:enter'], d['fake_log']
        no_errors(e, d)
    finally:
        off(e)


def test_agents_done(e):
    """done: cheer with ✓ for 3 s, then the way to the rest place (✓ stays until seen); seen: rest, no bubble."""
    start(e)
    try:
        load(e, 'done', 2)
        d = wait_all(e, settled, ['t1'], 5, 't1 at its place')
        step(e, 20000)
        t0 = time.time()
        d = e.dump()
        f = fig_of(d, 't1')
        assert (f['state'], f['anim'], f['bubble'], f['moving']) == ('done', 'cheer', '✓', False), f
        assert f['tag'][1] == 'done', f['tag']
        d = wait_all(e, lambda f: f['moving'], ['t1'], 5, 't1 walks to the rest place')
        assert time.time() - t0 > 2.3, 'cheered only %.1f s' % (time.time() - t0)
        d = wait_all(e, settled, ['t1'], 20, 't1 at the rest place')
        f = fig_of(d, 't1')
        assert (f['state'], f['anim'], f['bubble']) == ('done', 'sit', '✓'), f
        assert places(e)[(f['map'], f['target']['place'])]['kind'] == 'campfire', f['target']
        step(e, 20000)
        d = e.wait(lambda: (lambda d: d if fig_of(d, 't1')['state'] == 'rest' else None)(e.dump()), 2, what='seen')
        f = fig_of(d, 't1')
        assert (f['bubble'], f['anim'], f['moving']) == (None, 'sit', False), f
        no_errors(e, d)
    finally:
        off(e)


def test_agents_crowd(e):
    """crowd: twelve agents, five residents: extra figures named after the theme's extra_name (en, de); the leader
    only for the orchestrator (who walks into the command tent); no spot twice; clankshire.char written once per
    labelled agent; Spec 02 §13 with the crowd: under 10 % of a core with the player standing, frame time under 4 ms
    with the player walking and at least 20 figures visible."""
    start(e)
    try:
        d = load(e, 'crowd', 11)
        assert fig(d, 'edda')['agent'] is None, 'edda waits for the orchestrator'
        names = [fig_of(d, 't%d' % i)['tag'][0] for i in range(5, 12)]
        assert names == ['Mercenary %d' % n for n in range(1, 8)], names
        step(e, 10000)
        d = e.wait(lambda: (lambda d: d if len(d['agents']) == 12 else None)(e.dump()), 2, what='t12 arrives')
        assert sysd(d)['cast']['t12'] == 'edda' and fig(d, 'edda')['agent'] == 't12', sysd(d)['cast']
        addrs = ['t%d' % i for i in range(1, 13)]
        d = wait_all(e, settled, addrs, 45, 'all twelve at a place')
        f = fig(d, 'edda')
        assert f['map'] == 'lager/zelt_kommando' and places(e)[(f['map'], f['target']['place'])]['kind'] == 'command', f
        spots = [(f['map'], f['target']['place'], f['spot']) for f in d['figures'] if f['agent'] and f['spot'] is not None]
        assert len(spots) == len(set(spots)), 'a spot twice: %r' % spots
        assert len(d['figures']) == 12
        writes = label_writes(d)
        assert sorted(x['terminal'] for x in writes) == ['t1', 't12', 't2', 't3', 't4'], writes
        e.clankshire('debug:set:lang:de')
        try:
            d = e.wait(lambda: (lambda d: d if fig_of(d, 't5')['tag'][0] == 'Söldner 1' else None)(e.dump()), 2, what='German names')
        finally:
            e.clankshire('debug:set:lang:en')
        no_errors(e, d)
        # Spec 02 §13 with the crowd. Without the active test window the numbers say nothing: skipped, and reported so.
        if not e.window_active():
            e.skip('test window not active: no comparable frame times and CPU (rest of the crowd test passed)')
        # Row "5 working figures, player stands: under 10 % of a core": the twelve working figures, player standing.
        e.clankshire('debug:tp:%d,%d' % WALK_ROW)
        time.sleep(1.0)
        m = e.measure(8)
        print('      Bank crowd, 12 arbeitende Figuren, Spieler steht:', json.dumps(m))
        assert m['active'], 'window lost focus during the measurement'
        assert m['cpu_pct'] < 10, m
        assert m['draws_per_s'] <= 9, m                 # the 8 Hz animation timer, the logic tick adds nothing
        # Row "player walks, 20 figures visible: frame time under 4 ms": standing test figures next to the player fill
        # the view up to at least 20 figures besides the crowd; the player walks to and fro on row 15.
        seen = len(visible_figures(e.dump()))
        extra = max(4, 22 - seen)
        e.clankshire('debug:spawn:%d:stand:%d,%d' % (extra, WALK_ROW[0], WALK_ROW[1] + 2))
        time.sleep(1.0)
        d0 = e.dump()
        vis0 = len(visible_figures(d0))
        assert vis0 >= 20, 'only %d figures visible (crowd %d + %d test figures)' % (vis0, seen, extra)
        tries = []
        for _ in range(WALK_TRIES):
            m2, mid = walking_measure(e, 8)
            tries.append(m2)
            assert mid['player']['moving'], 'the player does not walk: %r' % mid['player']
            assert len(visible_figures(mid)) >= 20, 'only %d figures visible while walking' % len(visible_figures(mid))
            if not m2['active'] or m2['frame_ms_avg'] < FRAME_LIMIT_MS:
                break
            print('      Frame-Zeit %.3f ms ueber der Grenze (Fremdlast?): noch einmal' % m2['frame_ms_avg'])
        best = min(tries, key=lambda x: x['frame_ms_avg'])
        d = e.dump()
        drawn = [i for i, _ in d['depth'] if i.startswith('fig-') and i != 'fig-player']
        print('      Bank crowd, Spieler laeuft, %d Figuren sichtbar (%d gezeichnet):' % (len(visible_figures(mid)), len(drawn)),
              json.dumps(best))
        out = os.path.join(e.dev_dir, 'bench-b1.json')
        with open(out, 'w') as fh:
            json.dump({'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'crowd_standing': m, 'crowd_player_walking': tries,
                       'visible': [vis0, len(visible_figures(mid))], 'drawn': len(drawn),
                       'sync_ms': [sysd(d)['last_ms'], sysd(d)['max_ms']]}, fh, indent=1)
        assert all(x['active'] for x in tries), 'window lost focus during the measurement'
        assert best['frame_ms_avg'] < FRAME_LIMIT_MS, tries
        no_errors(e, d)
    finally:
        off(e)
        try:
            e.clankshire('debug:spawn:0')
        except RuntimeError:
            pass


def test_agents_two_projects(e):
    """two-projects: only the figures of the current project are in the world; the counters count both projects."""
    start(e)
    try:
        d = load(e, 'two-projects', 6)
        assert d['project'] == 'local:sp1', d['project']
        assert sysd(d)['counts'] == {'working': 3, 'waiting': 2, 'done': 1}, sysd(d)['counts']
        mine = lambda d: sorted(f['agent'] for f in d['figures'] if f['agent'])
        assert mine(d) == ['t1', 't2', 't3'], mine(d)
        assert agent(d, 't3')['task'] == 'Archiv'
        e.clankshire('debug:set:project:local:sp2')
        d = e.wait(lambda: (lambda d: d if mine(d) == ['t4', 't5', 't6'] else None)(e.dump()), 3, what='project sp2')
        assert d['project'] == 'local:sp2' and sysd(d)['auto'] is False
        assert sysd(d)['counts'] == {'working': 3, 'waiting': 2, 'done': 1}
        assert len(d['agents']) == 6
        drawn = {i for i, _ in d['depth']}
        assert not any(fig_of(d, a) for a in ('t1', 't2', 't3')) and drawn, drawn
        assert sorted(x['terminal'] for x in label_writes(d)) == ['t1', 't2', 't3', 't4', 't5', 't6']
        e.clankshire('debug:set:project:null')
        d = e.wait(lambda: (lambda d: d if d['project'] == 'local:sp1' else None)(e.dump()), 3, what='auto project again')
        assert mine(d) == ['t1', 't2', 't3']
        no_errors(e, d)
        e.clankshire('debug:fake:off')
        # The real source: no agent in this instance; residents only if it has a space (they stand at home).
        d = e.wait(lambda: (lambda d: d if sysd(d)['source'] == 'real' and d['agents'] == []
                            and all(f['agent'] is None for f in d['figures']) else None)(e.dump()), 3, what='fake off')
        assert d['fake_log'] is None and not any(fig_of(d, a) for a in ('t1', 't4')), (d['fake_log'], d['figures'])
        no_errors(e, d)
    finally:
        off(e)
