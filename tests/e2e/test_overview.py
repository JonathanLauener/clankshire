"""C3 overview map (mod/clankshire/src/ui/overview.js, systems/filter.js; Spec 04 §7) with the fake source.

One marker per figure of the current project on the figure's tile, the list holds the agents of every project (the
current project first), markers walk with the figures (a snapshot in the logic tick), a figure in an interior stands at
the door with inside set; Enter teleports next to an agent of the same project and travels to another project first;
R sets the waypoint, T asks for the terminal; with crowd the open overview redraws no more often than the logic tick
(Spec 02 §13: the world is out of the tree while the opaque overview covers it). Theme lager, map lager; keys come as
commands (key:down:<key>, the same path as a real key).
"""
import json
import os
import struct
import time

LAGER = 'lager'
TENT = 'lager/zelt_kommando'
WORLD = {'format': 1, 'projects': {'local:sp1': {'map': LAGER}, 'local:sp2': {'map': LAGER}}}
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOGIC_PER_S = 2.0           # main.js LOGIC_MS 500
SETTLE_S = 1.2              # after opening the overview: the bench second of the key press is over


# ---- helpers ------------------------------------------------------------------------------------------------
def png_size(path):
    with open(path, 'rb') as f:
        head = f.read(24)
    assert head[:8] == b'\x89PNG\r\n\x1a\n', path
    return list(struct.unpack('>II', head[16:24]))


def mini_size(m):
    """systems/filter.js miniSize: the build's whole divisor and floor (tools/clankshirelib/bake.py minimap)."""
    q = max(1, round(1 / m['mini']['scale']))
    return [max(1, m['size'][0] * m['tile'] // q), max(1, m['size'][1] * m['tile'] // q)]


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def start(e):
    e.ensure_running()
    for _ in range(3):
        if not [o for o in e.status().get('overlays', []) if o != 'toast']:
            break
        e.do('overlay.close')
        time.sleep(0.3)
    if e.status().get('layout') == 'clankshire':
        e.do('layout.switch', {'name': 'main'})
        e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main')
        time.sleep(0.3)
    e.write_state('world.json', WORLD)
    d, _ = e.fresh(LAGER, client={'format': 1, 'sit_after_s': 0, 'free_drift_after_s': 0})
    assert d['theme'] == LAGER and d['map'] == LAGER, (d['theme'], d['map'])
    e.clankshire('debug:tp:40,20')
    return d


def here(e, key='local:sp1'):
    """The world shows the project `key` (travel there when the agents system picked the other one)."""
    d = e.dump()
    if d['project'] != key:
        e.clankshire('debug:projects:travel:' + key)
        d = e.wait(lambda: (lambda d: d if d['project'] == key and d['systems']['projects']['travel']['phase'] is None
                            and d['systems']['agents']['project'] == key else None)(e.dump()), 5, what='project %s' % key)
    return d


def load(e, name, n_agents, paused=True):
    e.clankshire('debug:fake:%s%s' % (name, ':paused' if paused else ''))

    def ok(d):
        s = d['systems']['agents']
        return (s.get('fake') and s['fake']['name'] == name and not s['pending_build'] and len(d['agents']) == n_agents
                and s['figures'])
    return e.wait(lambda: (lambda d: d if ok(d) else None)(e.dump()), 6, interval=0.1, what='scenario %s' % name)


def standing(e, timeout=20):
    return e.wait(lambda: (lambda d: d if not any(f['moving'] for f in d['figures']) else None)(e.dump()), timeout,
                  interval=0.2, what='figures standing')


def tap(e, key):
    e.clankshire('key:down:' + key)
    e.clankshire('key:up:' + key)


def panel(d, pid):
    p = d.get('panel') if d else None
    return p if p and p.get('id') == pid and p.get('open') else None


def ov(d):
    return panel(d, 'overview')


def open_overview(e):
    tap(e, 'm')
    return e.wait(lambda: (lambda d: d if ov(d) else None)(e.dump()), 3, what='overview open')


def fsys(d):
    return d['systems']['filter']


def figs_of_project(d):
    return [f for f in d['figures'] if not f.get('test')]


def check_markers(d):
    """One marker per figure; a figure on the shown map at its tile, one inside at the door with inside set."""
    p = ov(d)
    marks = {m['id']: m for m in p['markers'] if m['kind'] == 'figure'}
    figs = figs_of_project(d)
    assert sorted(marks) == sorted(f['id'] for f in figs), (sorted(marks), [f['id'] for f in figs])
    for f in figs:
        m = marks[f['id']]
        if f['map'] == d['map']:
            assert m['tile'] == f['tile'] and m['inside'] is None, (f['id'], m, f['tile'])
        else:
            assert m['inside'] == f['map'], (f['id'], m)
    pl = [m for m in p['markers'] if m['kind'] == 'player']
    assert len(pl) == 1 and pl[0]['tile'] == d['player']['tile'], (pl, d['player']['tile'])
    return marks


def beside(d, addr):
    f = next(x for x in d['figures'] if x['agent'] == addr)
    p = d['player']
    return p['map'] == f['map'] and abs(p['tile'][0] - f['tile'][0]) + abs(p['tile'][1] - f['tile'][1]) == 1


# ---- tests --------------------------------------------------------------------------------------------------
def test_overview_markers_and_list(e):
    """two-projects: one marker per figure of Teichner at its tile, the player's arrow, the list holds the six agents
    of both projects (Teichner first, heads per project); the mini map is drawn in a whole factor; M closes."""
    start(e)
    load(e, 'two-projects', 6)
    here(e)
    standing(e)
    open_overview(e)
    d = e.wait(lambda: (lambda d: d if ov(d) and ov(d)['mini'].get('k') else None)(e.dump()), 3, what='overview drawn')
    p = ov(d)
    marks = check_markers(d)
    agents = [r for r in p['rows'] if r['kind'] == 'agent']
    heads = [r for r in p['rows'] if r['kind'] == 'head']
    assert sorted(r['agent'] for r in agents) == ['t1', 't2', 't3', 't4', 't5', 't6'], agents
    assert [h['project'] for h in heads] == ['local:sp1', 'local:sp2'] and heads[0]['here'], heads
    assert [r['agent'] for r in agents[:3]] == ['t2', 't3', 't1'], 'tour order within the project: %r' % agents[:3]
    t1 = next(r for r in agents if r['agent'] == 't1')
    assert t1['task'] == 'Sortierbot' and t1['state'] == 'working' and t1['activity'], t1
    mini = p['mini']
    assert mini['file'] and isinstance(mini['k'], int) and mini['k'] >= 1, mini
    # the size the overview draws at k is the image's own pixel size (a size one pixel off would stretch it)
    assert mini['size'] == png_size(os.path.join(ROOT, 'build', mini['file'])), (mini, mini['file'])
    assert mini['box'][0] <= mini['size'][0] * mini['k'] and mini['box'][1] <= mini['size'][1] * mini['k'], mini
    assert d['world_hidden'] is True, 'the overview covers the world'
    assert p['sel'] in ('t2',), p['sel']
    sel = [m for m in p['markers'] if m.get('selected')]
    assert len(sel) == 1 and sel[0]['agent'] == p['sel'], sel
    print('      %d Marker (+Spieler), Liste %s, Minikarte k=%d %s' % (len(marks), [r['agent'] for r in agents], mini['k'],
                                                                     mini.get('size')))
    tap(e, 's')
    d = e.dump()
    assert ov(d)['sel'] == 't3', ov(d)['sel']
    tap(e, 'm')
    d = e.wait(lambda: (lambda d: d if not d.get('panel') else None)(e.dump()), 3, what='overview closed')
    assert d['world_hidden'] is False
    no_errors(e, d)


def test_overview_mini_sizes(e):
    """Every map of every theme with a mini map: the overview's size arithmetic (miniSize) gives the baked image's
    pixels, also where the scaled size is no whole number (lager2: 2048 * 0.2 = 409.6, the image has 409). No app."""
    raw = e.manifest_raw()
    n = 0
    for tid, th in sorted(raw['themes'].items()):
        for mid, m in sorted((th.get('maps') or {}).items()):
            if not m.get('mini'):
                continue
            got = png_size(os.path.join(ROOT, 'build', m['mini']['file']))
            assert mini_size(m) == got, (tid, mid, m['size'], m['tile'], m['mini'], got)
            n += 1
    lg2 = raw['themes']['lager']['maps']['lager2']
    assert mini_size(lg2) == [409, 230], mini_size(lg2)
    print('      %d Minikarten: Größe wie gebacken (lager2 %s)' % (n, mini_size(lg2)))


def test_overview_live_and_interior(e):
    """interior: the three figures walk at 10 s (one into the command tent); the markers follow in the logic tick, the
    one inside stands at the tent's door with inside = the tent."""
    start(e)
    load(e, 'interior', 3)
    here(e)
    standing(e)
    d = open_overview(e)
    before = {m['id']: m['tile'] for m in ov(d)['markers'] if m['kind'] == 'figure'}
    r0 = ov(d)['refreshes']
    e.clankshire('debug:step:10000')
    d = e.wait(lambda: (lambda d: d if any(f['map'] == TENT and not f['moving'] for f in d['figures']) else None)(e.dump()),
               40, interval=0.2, what='a figure inside the tent')
    d = standing(e, 30)
    time.sleep(0.7)                                         # one logic tick after the last step
    d = e.dump()
    marks = check_markers(d)
    inside = [m for m in marks.values() if m['inside']]
    door = next(p['at'] for p in e.manifest(LAGER)['maps'][LAGER]['portals'] if p.get('to') == TENT)
    assert len(inside) == 1 and inside[0]['tile'] == door and inside[0]['inside'] == TENT, (inside, door)
    moved = [k for k, t in before.items() if marks[k]['tile'] != t]
    assert moved, 'no marker moved: %r' % before
    p = ov(d)
    assert p['refreshes'] > r0 and p['ticks'] > 0, (r0, p['refreshes'], p['ticks'])
    print('      bewegt: %s, im Zelt: %s an der Tür %s' % (moved, inside[0]['id'], door))
    tap(e, 'escape')
    no_errors(e, e.wait(lambda: (lambda d: d if not d.get('panel') else None)(e.dump()), 3, what='closed'))


def test_overview_enter_travel_way_terminal(e):
    """Enter on an agent of the same project teleports next to its figure; on an agent of the other project travels
    there and stands next to it; R sets the waypoint; T asks for the terminal (the panel closes)."""
    start(e)
    load(e, 'two-projects', 6)
    here(e)
    standing(e)
    open_overview(e)
    e.clankshire('debug:filter:pick:t1')
    tap(e, 'enter')
    d = e.wait(lambda: (lambda d: d if not d.get('panel') and beside(d, 't1') else None)(e.dump()), 3,
               what='player next to t1')
    j = fsys(d)['jumps'][-1]
    assert j['what'] == 'teleport' and j['ok'] and j['agent'] == 't1', j
    open_overview(e)
    e.clankshire('debug:filter:pick:t2')
    tap(e, 'r')
    d = e.wait(lambda: (lambda d: d if not d.get('panel') and fsys(d)['jumps'][-1]['what'] == 'waypoint' else None)(e.dump()),
               3, what='waypoint')
    j = fsys(d)['jumps'][-1]
    assert j['ok'] and j['agent'] == 't2', j
    n = d['systems']['notices']
    wps = n['waypoints']
    # set (or ended at once by the notices system when the player already stands next to t2)
    assert (n['waypoint'] or {}).get('agent') == 't2' or (wps and wps[-1]['agent'] == 't2'), (n['waypoint'], wps)
    open_overview(e)
    e.clankshire('debug:filter:pick:t3')
    tap(e, 't')
    d = e.wait(lambda: (lambda d: d if not d.get('panel') and fsys(d)['jumps'][-1]['what'] == 'terminal' else None)(e.dump()),
               3, what='terminal asked for')
    assert fsys(d)['jumps'][-1]['agent'] == 't3'
    time.sleep(0.3)
    if e.dump().get('overlay'):
        e.clankshire('close-terminal')
        e.wait(lambda: (lambda d: d if d['overlay'] is None else None)(e.dump()), 3, what='terminal closed')
    open_overview(e)
    e.clankshire('debug:filter:pick:t4')
    tap(e, 'enter')
    d = e.wait(lambda: (lambda d: d if d['project'] == 'local:sp2' and d['systems']['projects']['travel']['phase'] is None
                        and any(f['agent'] == 't4' for f in d['figures']) and beside(d, 't4') else None)(e.dump()),
               6, what='travel to sp2, next to t4')
    j = fsys(d)['jumps'][-1]
    assert j['travel'] == 'local:sp2' and j['ok'], j
    print('      Enter t1 (gleiches Projekt), R t2, T t3, Enter t4: Reise nach sp2, Spieler %s' % d['player']['tile'])
    no_errors(e, d)


def walking_crowd(e):
    """crowd with every agent changing its activity at 2 s (and later again): the figures walk across the camp."""
    with open(os.path.join(ROOT, 'tests', 'fixtures', 'crowd.json')) as f:
        sc = json.load(f)
    acts = ['code', 'read', 'test', 'plan', 'research', 'delegate', 'shell']
    for k, at in enumerate((2000, 9000, 16000)):
        for i, t in enumerate(sc['terminals']):
            sc['timeline'].append({'at': at, 'terminal': t['address'], 'set': {'labels.clankshire.act': acts[(i + k + 1) % len(acts)]}})
    path = os.path.join(e.dev_dir, 'c3-crowd-walk.json')
    with open(path, 'w') as f:
        json.dump(sc, f)
    return path


def test_overview_redraws_crowd(e):
    """crowd, figures walking: with the world shown the window draws often; with the overview open the WINDOW redraws
    at most at the logic tick's pace (Spec 02 §13, HERDR_APP_BENCH window draws), while the markers still follow
    (refreshes in the logic tick). Measured from SETTLE_S after the opening: the bench second of the key press still
    holds the walking world's draws and the opening frame (probe 2026-11-13, per bench second: 10 or 18 there, then
    2, 2, 2, ... = the mod's renders; the walk jobs that go on under the cover draw nothing, plan/facts/F0.md 4d)."""
    start(e)
    path = walking_crowd(e)
    load(e, path, 11)
    here(e)
    time.sleep(6.2)                                         # the least stay at a place (Spec 02 §7) after the build
    e.clankshire('debug:step:2000')
    e.wait(lambda: (lambda d: d if sum(1 for f in d['figures'] if f['moving']) >= 3 else None)(e.dump()), 8,
           interval=0.2, what='figures walking')
    base = e.measure(1.5)
    open_overview(e)
    time.sleep(SETTLE_S)
    d0 = e.dump()
    m = e.measure(5)
    d1 = e.dump()
    moving = sum(1 for f in d0['figures'] if f['moving'])
    assert moving >= 1, 'nobody walked when the measurement began'
    renders = (d1['renders'] - d0['renders']) / m['seconds']
    print('      crowd: Welt %s Zeichnungen/s; Übersicht offen %s Fenster-Zeichnungen/s, %.2f Mod-Renders/s, %d Figuren '
          'laufen, refreshes %d -> %d, %s Messsekunden' % (base['draws_per_s'], m['draws_per_s'], renders, moving,
                                                          ov(d0)['refreshes'], ov(d1)['refreshes'], m['bench_seconds']))
    assert ov(d1), 'overview still open'
    assert d1['world_hidden'] is True
    assert ov(d1)['refreshes'] - ov(d0)['refreshes'] >= 6, 'refreshes in the logic tick'
    assert renders <= LOGIC_PER_S + 0.5, (renders, m)
    assert m['bench_seconds'] >= 2, ('no HERDR_APP_BENCH lines: window draws not measured', m)
    assert m['draws_per_s'] <= LOGIC_PER_S + 0.5, ('window draws above the logic tick', m)
    tap(e, 'escape')
    e.clankshire('debug:fake:off')
    no_errors(e, e.dump())
