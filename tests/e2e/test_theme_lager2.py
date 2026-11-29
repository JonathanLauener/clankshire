"""T2 (#41): the map lager2 of the theme lager and the figures of round 4 (twelve women, seven men) in the app.
Teleport onto lager2 (map and props drawn, dialog backgrounds of an area and of the map), through two doors into
interiors and back, every door's layout (spawns in front, no way back out with a held key) and doors walked through
with the key held, the close-ups and lines of the figures as the bake has them, the residents at their homes once a
space exists (only with the residents rule of B1 in the tree), performance with the player walking on lager2
(Spec 02 §13), a theme switch and the way back to lager without errors. The default map stays lager
(map_template); lager2 is reached by teleport."""
import os
import threading
import time

LAGER, BASE, MAP = 'lager', 'platzhalter', 'lager2'
GRID = {'format': 1, 'movement': 'grid'}      # one key tap = one tile: doors are entered by a tap
FRAME_LIMIT_MS = 4.0                          # Spec 02 §13: player walks, 20 figures, frame time under 4 ms
KEYS = {(1, 0): 'd', (-1, 0): 'a', (0, 1): 's', (0, -1): 'w'}
STEP = {'up': (0, -1), 'down': (0, 1), 'left': (-1, 0), 'right': (1, 0)}
DIRKEY = {'up': 'w', 'down': 's', 'left': 'a', 'right': 'd'}
DOORS = ('kommandozelt', 'zelt_selma')        # interiors entered from their spawn next to the door on lager2
HOLD_S = 0.8                                  # the key stays held this long after a door (fly-out came after 0.4 s)


# ---- helpers -------------------------------------------------------------------------------------
def info(d):
    ti = d.get('theme_info')
    assert ti, 'no theme_info in the dump'
    return ti


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def clean_world(e):
    e.write_state('world.json', {'format': 1, 'projects': {}})


def maps(e):
    """The maps of lager, each with "tiles": its tile grid as the engine derives it from the collision cells (W1)."""
    return {k: dict(v, tiles=e.tile_rows(v)) for k, v in e.manifest(LAGER)['maps'].items()}


def free(rows, x, y):
    return 0 <= y < len(rows) and 0 <= x < len(rows[y]) and rows[y][x] == '.'


def tp(e, x, y, map_id):
    e.clankshire('debug:tp:%d,%d,%s' % (x, y, map_id))
    return e.wait(lambda: (lambda d: d if d['player']['map'] == map_id and d['player']['tile'] == [x, y]
                           and not d['player']['moving'] else None)(e.dump()),
                  3, what='player on %s %d,%d' % (map_id, x, y))


def tap(e, key):
    e.clankshire('key:down:' + key)
    e.clankshire('key:up:' + key)


def key_towards(a, b):
    k = KEYS.get((b[0] - a[0], b[1] - a[1]))
    assert k, 'tiles %r and %r are not neighbours' % (a, b)
    return k


def on_map(e, map_id, timeout=3):
    return e.wait(lambda: (lambda d: d if d['map'] == map_id and d['player']['map'] == map_id
                           and d['portal']['phase'] is None and not d['player']['moving'] else None)(e.dump()),
                  timeout, what='map %s after the door' % map_id)


def drawn_props(d):
    return {i[5:] for i, _ in d['depth'] if i.startswith('prop-')}


def start(e, client=None):
    clean_world(e)
    d, _ = e.fresh(MAP, client=dict(client or GRID))
    assert (d['theme'], d['map']) == (LAGER, MAP), (d['theme'], d['map'])
    return d


def start_kept(e, client=None):
    """start() without emptying world.json."""
    d, _ = e.fresh(MAP, client=dict(client or GRID))
    assert (d['theme'], d['map']) == (LAGER, MAP), (d['theme'], d['map'])
    return d


def resting(e, timeout=8.0):
    return e.wait(lambda: (lambda d: d if not d['player']['moving'] and not d['input']['held']
                           and d['portal']['phase'] is None else None)(e.dump()), timeout, interval=0.05,
                  what='player at rest')


def reach(mp, start):
    """Tiles reachable on foot from start: stepping onto a door changes the map, so a door ends a way."""
    doors = {tuple(p['at']) for p in mp['portals']}
    rows, start = mp['tiles'], tuple(start)
    seen, todo = {start}, [start]
    while todo:
        x, y = todo.pop()
        if (x, y) in doors and (x, y) != start:
            continue
        for dx, dy in STEP.values():
            n = (x + dx, y + dy)
            if free(rows, *n) and n not in seen:
                seen.add(n)
                todo.append(n)
    return seen


def held_run(mp, start, d, own=None):
    """The portal a held key walks onto from start in direction d: any door on the first step, later only own."""
    doors = {tuple(p['at']): p for p in mp['portals']}
    (x, y), (dx, dy), n = start, STEP[d], 0
    while free(mp['tiles'], x + dx, y + dy):
        x, y, n = x + dx, y + dy, n + 1
        if (x, y) in doors:
            return doors[(x, y)] if n == 1 or own is None or (x, y) == own else None
    return None


def door_cases(mm):
    """(door, interior id, side tile, walking direction) for every door of lager2 and every side it is reached from."""
    mp = mm[MAP]
    world = reach(mp, mp['spawns']['default'][:2])
    doors = {tuple(p['at']) for p in mp['portals']}
    out = []
    for p in mp['portals']:
        if p['kind'] != 'door':
            continue
        x, y = p['at']
        for d, (dx, dy) in STEP.items():
            side = (x - dx, y - dy)
            if free(mp['tiles'], *side) and side in world and side not in doors:
                out.append((p, p['to'], side, d))
    return out


# ---- tests ---------------------------------------------------------------------------------------
def test_lager2_map(e):
    """lager2 loads as a map of lager (own part, 64 x 36 tiles of 32): ground chunks in the bake, props drawn and
    culled to the view, the player drawn; the dialog background is the area's at the bonfire and the map's in the
    forest; lager2 is the theme's default map (N1, the user 2026-11-12)."""
    d = start(e)
    mp = maps(e)[MAP]
    ti = info(d)
    assert d['map_size'] == [64, 36, 32] == mp['size'] + [mp['tile']], d['map_size']
    assert ti['parts'].get('maps.lager2') == LAGER, ti['parts'].get('maps.lager2')
    assert e.manifest_raw()['themes'][LAGER]['map_template'] == MAP, 'the default map is lager2 (N1)'
    chunks = mp['chunks'][str(d['n'])]
    files = [c['file'] for c in chunks['ground'] + chunks['front'] if c.get('file')]    # empty front chunks: no file
    assert chunks['ground'] and chunks['front'] and files, 'lager2 needs ground and front chunks at N=%s' % d['n']
    build = os.path.join(e.home, 'data', 'clankshire', 'build')
    for f in files:
        assert os.path.isfile(os.path.join(build, f)), 'chunk missing in the instance: %s' % f
    s = mp['spawns']['default']
    d = tp(e, s[0], s[1], MAP)
    d = e.wait(lambda: (lambda x: x if x['renders'] > 0 and drawn_props(x) else None)(e.dump()), 3, what='props drawn')
    ids = {p['id'] for p in mp['props']}
    got = drawn_props(d)
    assert got <= ids and 0 < len(got) < len(ids), 'props drawn %d of %d (culling): %r' % (len(got), len(ids), sorted(got - ids))
    assert 'fig-player' in {i for i, _ in d['depth']}, 'player not drawn'
    bg = info(d)['dialog_bg']
    area = next(a for a in mp['areas'] if a['rect'][0] <= s[0] < a['rect'][0] + a['rect'][2]
                and a['rect'][1] <= s[1] < a['rect'][1] + a['rect'][3])
    assert (bg['map'], bg['source'], bg['area'], bg['from'], bg['size']) == (MAP, 'area', area['id'], LAGER, [960, 540]), bg
    rows = mp['tiles']
    inside = lambda x, y: any(a['rect'][0] <= x < a['rect'][0] + a['rect'][2] and a['rect'][1] <= y < a['rect'][1] + a['rect'][3]
                              for a in mp['areas'])
    out = next((x, y) for y in range(len(rows)) for x in range(len(rows[y])) if free(rows, x, y) and not inside(x, y))
    bg = info(tp(e, out[0], out[1], MAP))['dialog_bg']
    assert (bg['source'], bg['area'], bg['from'], bg['size']) == ('map', None, LAGER, [960, 540]), bg
    no_errors(e, e.dump())


def test_lager2_doors(e):
    """Two doors of lager2 lead into their interiors (own dialog background, props drawn) and the door inside leads
    back onto the spawn in front of the tent."""
    start(e)
    mm = maps(e)
    mp = mm[MAP]
    for iid in DOORS:
        to = '%s/%s' % (MAP, iid)
        door = next(p for p in mp['portals'] if p.get('to') == to)
        s = mp['spawns'][iid]
        tp(e, s[0], s[1], MAP)
        tap(e, key_towards(s, door['at']))
        d = on_map(e, to)
        im = mm[to]
        assert d['player']['tile'] == im['spawns'][door.get('spawn', 'default')][:2], d['player']
        own = {p['id'] for p in im['props']}
        d = e.wait(lambda: (lambda x: x if drawn_props(x) and drawn_props(x) <= own else None)(e.dump()), 3,
                   what='only props of %s drawn' % to)
        bg = info(d)['dialog_bg']
        assert (bg['map'], bg['source'], bg['from'], bg['size']) == (to, 'map', LAGER, [960, 540]), bg
        assert info(d)['parts'].get('maps.' + to) == LAGER, info(d)['parts'].get('maps.' + to)
        back = next(p for p in im['portals'] if p.get('to') == MAP)
        tap(e, key_towards(d['player']['tile'], back['at']))
        d = on_map(e, MAP)
        assert d['player']['tile'] == s[:2], 'back in front of %s: %r' % (iid, d['player']['tile'])
        no_errors(e, d)


def test_lager2_door_layout(e):
    """Every door of lager2 as the bake has it (no app needed): spawns, homes and bed spots lie on no door and are
    reachable on foot from spawns.default (a door ends a way); the way back out of every interior ends at most two
    steps from its door and reaches it on foot; the held key that leaves an interior (down) walks neither back onto
    that door nor onto any door on its first step; and whoever walks into a door with the key held does not reach
    the way out of the interior with that key (Spec 02 §6: a held key goes on after the door)."""
    mm = maps(e)
    mp = mm[MAP]
    doors = {tuple(p['at']): p for p in mp['portals']}
    world = reach(mp, mp['spawns']['default'][:2])
    spots = [('spawn ' + k, v[:2]) for k, v in mp['spawns'].items()] + [('home ' + k, v) for k, v in mp['homes'].items()]
    spots += [('spot ' + p['id'], s['at']) for p in mp['places'] for s in p['spots']]
    bad = []
    for what, at in spots:
        if tuple(at) in doors:
            bad.append('%s %r lies on the door to %s' % (what, at, doors[tuple(at)].get('to')))
        if tuple(at) not in world:
            bad.append('%s %r is reached only through a door' % (what, at))
    for p in mp['portals']:
        if p['kind'] != 'door':
            continue
        at, im = tuple(p['at']), mm[p['to']]
        back = next(q for q in im['portals'] if q.get('to') == MAP)
        ret = mp['spawns'][back.get('spawn', 'default')][:2]
        if at not in world:
            bad.append('door to %s %r is reached only through another door' % (p['to'], at))
        if abs(ret[0] - at[0]) + abs(ret[1] - at[1]) > 2 or at not in reach(mp, ret):
            bad.append('the way back from %s ends at %r, not in front of its door %r' % (p['to'], ret, at))
        hit = held_run(mp, ret, 'down', own=at)
        if hit:
            bad.append('leaving %s with the key held walks from %r onto the door to %s' % (p['to'], ret, hit.get('to')))
    for p, to, side, d in door_cases(mm):
        im = mm[to]
        if held_run(im, im['spawns'][p.get('spawn', 'default')][:2], d):
            bad.append('walking %s into %s from %r with the key held leads straight back out' % (d, to, side))
    assert not bad, '\n'.join(bad)


def test_lager2_doors_held_key(e):
    """Walking into a tent with the key held keeps the player inside, and leaving it with the key held brings him out
    once: every door of lager2 that is entered walking down (the way out of every interior lies below its spawn),
    the tent of mei (review of T2) and one door entered from the side, in free and in grid movement (key commands,
    held HOLD_S after each door). test_lager2_door_layout checks the same for every door from the map data."""
    mm = maps(e)
    every = door_cases(mm)
    cases = [c for c in every if c[3] == 'down' or c[1] == MAP + '/zelt_mei']
    cases += [c for c in every if c[3] in ('left', 'right') and c not in cases][:1]
    assert any(c[1] == MAP + '/zelt_mei' for c in cases), 'mei has no door on lager2'
    for mode in ('free', 'grid'):
        start(e, {'format': 1, 'movement': mode, 'free_drift_after_s': 0})
        for p, to, side, d in cases:
            tp(e, side[0], side[1], MAP)
            c0 = e.dump()['portal']['changes']
            e.clankshire('key:down:' + DIRKEY[d])
            try:
                e.wait(lambda: (lambda x: x if x['map'] == to else None)(e.dump()), 4, interval=0.02,
                       what='%s: into %s walking %s' % (mode, to, d))
                time.sleep(HOLD_S)
            finally:
                e.clankshire('key:up:' + DIRKEY[d])
            x = resting(e)
            assert (x['map'], x['portal']['changes'] - c0) == (to, 1), \
                '%s: walking %s into %s from %r: on %s after %d doors' % (mode, d, to, side, x['map'], x['portal']['changes'] - c0)
            back = next(q for q in mm[to]['portals'] if q.get('to') == MAP)
            if x['player']['tile'] != [back['at'][0], back['at'][1] - 1]:      # beside the way out: step above it
                e.clankshire('debug:tp:%d,%d,%s' % (back['at'][0], back['at'][1] - 1, to))
                resting(e)
            e.clankshire('key:down:s')
            try:
                e.wait(lambda: (lambda x: x if x['map'] == MAP else None)(e.dump()), 4, interval=0.02,
                       what='%s: out of %s' % (mode, to))
                time.sleep(HOLD_S)
            finally:
                e.clankshire('key:up:s')
            x = resting(e)
            assert (x['map'], x['portal']['changes'] - c0) == (MAP, 2), \
                '%s: leaving %s with the key held: on %s after %d doors' % (mode, to, x['map'], x['portal']['changes'] - c0)
            no_errors(e, x)


def test_lager2_figures(e):
    """The figures of round 4 as the bake has them: own sprite (32 x 32 cells), close-up one picture per slot
    (dialog.idle, dialog.think and the 26 reserved feelings, 512 x 672) where the transparency was ready, else the
    sprite enlarged; edda, mira, bruno and till keep their lines; the new figures speak their own."""
    d = start(e)
    chars = e.manifest(LAGER)['characters']
    cast = e.manifest_raw()['themes'][LAGER]['cast']
    cu, lines = info(d)['closeups'], info(d)['lines']
    figs = [c for c in cast if chars[c]['sprite']['cell'] == [32, 32]]
    assert len(figs) == 19 and 'anselm' not in figs, figs
    for c in figs:
        assert chars[c]['from'] == LAGER and not chars[c].get('fallback'), (c, chars[c].get('sprite_from'))
        want = chars[c]['closeup']
        got = cu[c]
        assert (got['source'], got['from'], got['size']) == (want['source'], want['from'], want['size']), (c, got, want)
        assert sorted(got['slots']) == sorted(want['anims']), (c, got['slots'])
        if want['source'] == 'closeup':
            # T3: baked are only the slots the view uses, the 26 feelings stay unbaked
            assert want['size'] == [512, 672] and set(want['anims']) == {'dialog.idle', 'dialog.talk', 'dialog.think'} \
                and len(want['unbaked']) == 26, (c, want['size'], sorted(want['anims']))
        else:
            assert (got['source'], got['size']) == ('sprite', [32, 32]), (c, got)
    assert lines['edda']['greeting'] == 'Speak. Time is running.', lines['edda']
    assert lines['mira']['ack'][0] == "Alright, I'll look into that.", lines['mira']
    assert lines['bruno']['greeting'] == 'Hammer or tongs?' and lines['till']['greeting'] == "I'm already running."
    for c in figs:
        own = chars[c]['lines']['en']
        assert lines[c] == {'greeting': own['greeting'], 'ack': own['ack']} and len(own['ack']) >= 3, (c, lines[c])
    no_errors(e, d)


def test_lager2_residents_at_home(e):
    """With one space (fake scenario residents, project local:sp1 on lager2 through world.json) the residents of
    lager2 stand at their homes. Needs the residents rule of package B1 (system agents); without it only the map
    load above is checked."""
    d = start(e)
    if 'agents' not in (d.get('systems') or {}):
        e.skip('residents rule of B1 not in this tree (no system "agents"): the map load is checked by test_lager2_map')
    mp = maps(e)[MAP]
    res, homes = mp['residents'], mp['homes']
    try:
        e.write_state('world.json', {'format': 1, 'projects': {'local:sp1': {'map': MAP}}})
        e.fresh(MAP, client=dict(GRID))
        e.clankshire('debug:fake:residents:paused')

        def ok():
            x = e.dump()
            figs = {f['id']: f for f in x['figures'] if not f.get('test')}
            if x['project'] != 'local:sp1':
                return None
            for r in res:
                f = figs.get(r)
                if not f or f['agent'] is not None or f['moving'] or f['map'] != MAP or f['tile'] != homes[r]:
                    return None
            return x
        d = e.wait(ok, 5, interval=0.2, what='the %d residents of lager2 at their homes' % len(res))
        no_errors(e, d)
    finally:
        try:
            e.clankshire('debug:fake:off')
        except RuntimeError:
            pass
        clean_world(e)


def test_lager2_walk_bench(e):
    """Spec 02 §13 on lager2: the player walks to and fro (key commands, 1 s each way) with 20 walking test figures
    around him: frame time under 4 ms. Needs the active test window (FOCUS=1)."""
    start(e)
    d = e.wait(lambda: (lambda x: x if x['systems']['agents']['syncs'] >= 2 else None)(e.dump()), 3, what='agents synced')
    if d.get('project'):
        # N1: lager2 is the start map of new projects: the residents of the instance's own space would stand here
        # too; that project lives on lager for this bench (world.json), so only the 20 test figures are on lager2
        e.write_state('world.json', {'format': 1, 'projects': {d['project']: {'map': 'lager'}}})
        d = start_kept(e)
    if not e.window_active():
        e.skip('test window not active: frame times would not be comparable')
    mp = maps(e)[MAP]
    rows, s = mp['tiles'], mp['spawns']['default']

    def run(x, y, dx):
        n = 0
        while free(rows, x + dx * (n + 1), y):
            n += 1
        return n
    cands = [(x, y) for y in range(len(rows)) for x in range(len(rows[y]))
             if free(rows, x, y) and run(x, y, 1) >= 5 and run(x, y, -1) >= 5]
    assert cands, 'no row on lager2 with 5 free tiles to both sides'
    x, y = min(cands, key=lambda t: abs(t[0] - s[0]) + abs(t[1] - s[1]))
    tp(e, x, y, MAP)
    e.clankshire('debug:spawn:20:walk:%d,%d' % (x, y))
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
        time.sleep(1.5)
        m = e.measure(10)
    finally:
        stop.set()
        th.join(3)
    d = e.dump()
    m['figures'] = len([f for f in d['figures'] if f['map'] == MAP])
    print('      Bank lager2, Spieler läuft, 20 Figuren:', m)
    assert m['active'], 'window lost focus during the measurement'
    assert m['figures'] == 20, m
    assert m['frame_ms_avg'] < FRAME_LIMIT_MS, m
    e.clankshire('debug:spawn:0')
    no_errors(e, e.dump())


def test_lager2_theme_switch(e):
    """From lager2 to the base theme (it has no lager2: its start map) and back to lager; then teleports onto lager2
    and onto lager work and nothing reports an error."""
    start(e)
    e.clankshire('debug:set:theme:%s' % BASE)
    d = e.wait(lambda: (lambda x: x if x['theme'] == BASE else None)(e.dump()), 3, what='theme platzhalter')
    assert d['map'] == 'testfeld' and d['figures'] == [], (d['map'], d['figures'])
    no_errors(e, d)
    e.clankshire('debug:set:theme:%s' % LAGER)
    d = e.wait(lambda: (lambda x: x if x['theme'] == LAGER else None)(e.dump()), 3, what='theme lager')
    assert info(d)['parts'].get('maps.lager2') == LAGER, info(d)['parts'].get('maps.lager2')
    s2 = maps(e)[MAP]['spawns']['default']
    tp(e, s2[0], s2[1], MAP)
    s = maps(e)[LAGER]['spawns']['default']
    d = tp(e, s[0], s[1], LAGER)
    assert d['map'] == LAGER and info(d)['dialog_bg']['map'] == LAGER, (d['map'], info(d)['dialog_bg'])
    no_errors(e, d)
    e.clankshire('debug:set:theme:%s' % LAGER)
