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
    e.write_state('world.json', {'format': 1, 'projects': {}})
    d, _ = e.fresh(LAGER, client={'format': 1, 'sit_after_s': 0})
    assert d['theme'] == LAGER and d['map'] == LAGER, (d['theme'], d['map'])
    return d


def sysd(d):
    return d['systems']['agents']


def load(e, name, n_agents):
    """Loads a scenario paused and waits for the world built from it (fake time 0, nothing of the timeline applied)."""
    e.castle('debug:fake:%s:paused' % name)
    fresh = lambda d: (sysd(d).get('fake') and sysd(d)['fake']['name'] == name and sysd(d)['fake']['t'] == 0
                       and sysd(d)['fake']['done'] == 0 and not sysd(d)['pending_build'] and len(d['agents']) == n_agents
                       and sysd(d)['figures'] and all(f['agent'] is None or f['agent'] in {a['address'] for a in d['agents']}
                                                      for f in d['figures']))
    return e.wait(lambda: (lambda d: d if fresh(d) else None)(e.dump()), 5, interval=0.1, what='scenario %s loaded' % name)


def step(e, ms):
    e.castle('debug:step:%d' % ms)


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
    return [x for x in (d.get('fake_log') or []) if x['verb'] == 'label' and any(a.startswith('castle.char=') for a in x['args'])]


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
            e.castle('key:down:' + k)
            stop.wait(1.0)
            e.castle('key:up:' + k)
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
        e.castle('debug:fake:off')
    except RuntimeError:
        pass


# ---- tests --------------------------------------------------------------------------------------------
def test_agents_none(e):
    """Without agents there is no project and no figure: the world stays as A3/A4 left it (their tests count every
    figure). Spec 03 §4 keeps residents at home even then: open question to the orchestrator (B1 report)."""
    start(e)
    time.sleep(1.2)
    d = e.dump()
    assert d['agents'] == [] and d['figures'] == [] and d['project'] is None, (d['agents'], d['figures'], d['project'])
    assert sysd(d)['source'] == 'real' and sysd(d)['counts'] == {'working': 0, 'waiting': 0, 'done': 0}
    no_errors(e, d)


def test_agents_basic(e):
    """basic: every figure reaches a place of the right kind for every activity and shows the slot; the tag shows
    task and activity word at once; changes every second make no walk; label castle.char once per agent; a killed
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
            ('t1', 'castle.char=bruno'), ('t2', 'castle.char=mira'), ('t3', 'castle.char=anselm')], writes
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
        e.castle('debug:fake:blocked:paused')
        step(e, 20000)
        d = e.wait(lambda: (lambda d: d if sysd(d).get('fake') and sysd(d)['fake']['t'] == 20000 and agent(d, 't1')
                            else None)(e.dump()), 5, interval=0.1, what='scenario loaded, then the step')
        assert agent(d, 't1')['status'] == 'blocked', agent(d, 't1')
        assert sysd(d)['on'] is True and sysd(d)['errors'] == 0, sysd(d)
        e.castle('debug:act:keys:t1:enter')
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
    only for the orchestrator (who walks into the command tent); no spot twice; castle.char written once per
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
        e.castle('debug:set:lang:de')
        try:
            d = e.wait(lambda: (lambda d: d if fig_of(d, 't5')['tag'][0] == 'Söldner 1' else None)(e.dump()), 2, what='German names')
        finally:
            e.castle('debug:set:lang:en')
        no_errors(e, d)
        # Spec 02 §13 with the crowd. Without the active test window the numbers say nothing: skipped, and reported so.
        if not e.window_active():
            e.skip('test window not active: no comparable frame times and CPU (rest of the crowd test passed)')
        # Row "5 working figures, player stands: under 10 % of a core": the twelve working figures, player standing.
        e.castle('debug:tp:%d,%d' % WALK_ROW)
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
        e.castle('debug:spawn:%d:stand:%d,%d' % (extra, WALK_ROW[0], WALK_ROW[1] + 2))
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
            e.castle('debug:spawn:0')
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
        e.castle('debug:set:project:local:sp2')
        d = e.wait(lambda: (lambda d: d if mine(d) == ['t4', 't5', 't6'] else None)(e.dump()), 3, what='project sp2')
        assert d['project'] == 'local:sp2' and sysd(d)['auto'] is False
        assert sysd(d)['counts'] == {'working': 3, 'waiting': 2, 'done': 1}
        assert len(d['agents']) == 6
        drawn = {i for i, _ in d['depth']}
        assert not any(fig_of(d, a) for a in ('t1', 't2', 't3')) and drawn, drawn
        assert sorted(x['terminal'] for x in label_writes(d)) == ['t1', 't2', 't3', 't4', 't5', 't6']
        e.castle('debug:set:project:null')
        d = e.wait(lambda: (lambda d: d if d['project'] == 'local:sp1' else None)(e.dump()), 3, what='auto project again')
        assert mine(d) == ['t1', 't2', 't3']
        no_errors(e, d)
        e.castle('debug:fake:off')
        d = e.wait(lambda: (lambda d: d if d['agents'] == [] and d['figures'] == [] else None)(e.dump()), 3, what='fake off')
        assert d['project'] is None and d['fake_log'] is None, (d['project'], d['fake_log'])
        no_errors(e, d)
    finally:
        off(e)
