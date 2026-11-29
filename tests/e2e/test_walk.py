"""A4 acceptance: walking, camera, doors, positions, E, hanging keys (Spec 02 §6, §10; Spec 04 §1, §5, §12).

Keys come as commands (clankshire.key:down|up:<key>, the same way as real keys); one test repeats the walk with real
keys (wtype), only while the test window is active (Spec 02 §12). Checks read the dump, never pictures.
Every test here runs in the movement mode grid (client.json "movement"; G2 made free the default): they pin the grid
rules of A4; test_walk_modes.py covers free, corner and snap.
"""
import json
import math
import os
import random
import subprocess
import time

WALK_TPS = 4.5
RUN_TPS = 8


# ---- helpers -------------------------------------------------------------------------------------
def rows(e, map_id):
    return e.tile_rows(e.manifest()['maps'][map_id])          # tile grid from the collision cells (W1)


def free(e, map_id, t):
    r = rows(e, map_id)
    x, y = t
    return 0 <= y < len(r) and 0 <= x < len(r[y]) and r[y][x] == '.'


def anchor(tile, t):
    """Spec 02 §3 / motion.tileCenter: bottom centre of the tile in drawing pixels."""
    return [t[0] * tile + tile // 2, t[1] * tile + tile - 1]


def tile_size(e, map_id):
    return e.manifest()['maps'][map_id]['tile']


def on_anchor(e, d):
    p = d['player']
    want = anchor(tile_size(e, p['map']), p['tile'])
    return [round(v, 3) for v in p['pos']] == want


def jround(v):
    """JavaScript Math.round."""
    return math.floor(v + 0.5)


def expected_camera(e, d):
    """Spec 02 §6 per axis in whole drawing pixels: a map smaller than the view stands in the middle, a larger one
    follows the player, clamped so that nothing beyond the map edge shows."""
    mp = e.manifest()['maps'][d['map']]
    out = []
    for i in range(2):
        mv, vv = mp['size'][i] * mp['tile'], d['view_art'][i]
        if mv <= vv:
            out.append(jround((mv - vv) / 2))
        else:
            out.append(min(math.floor(mv - vv), max(0, jround(d['player']['pos'][i] - vv / 2))))
    return out


def camera_settled(e, timeout=1.0):
    """The dump's camera is the one of the last render: after a command, wait for the render (bounded)."""
    last = []

    def ok():
        d = e.dump()
        last[:] = [d['camera'], expected_camera(e, d)]
        return d if d['camera'] == last[1] else None
    try:
        return e.wait(ok, timeout, interval=0.03, what='camera as Spec 02 §6 wants')
    except AssertionError:
        raise AssertionError('camera %r, Spec 02 §6 wants %r' % tuple(last))


def tap(e, key):
    e.clankshire('key:down:' + key)
    e.clankshire('key:up:' + key)


def close_projects(e):
    """C2: a gate opens the real project list, which then takes the keys. Close it (Esc) if it is open."""
    p = (e.dump() or {}).get('panel') or {}
    if p.get('id') == 'projects' and p.get('open'):
        tap(e, 'escape')
        e.wait(lambda: (lambda x: x if not ((x.get('panel') or {}).get('id') == 'projects' and (x.get('panel') or {}).get('open')) else None)(e.dump()),
               2, what='project list closed')


def resting(e, timeout=6.0):
    """Waits until the player stands (no leg, nothing held) and returns that dump."""
    return e.wait(lambda: (lambda d: d if not d['player']['moving'] and not d['input']['held'] else None)(e.dump()),
                  timeout, interval=0.05, what='player at rest')


def stands(e, timeout=6.0):
    """Waits until the player has no leg (keys may still be held) and returns that dump."""
    return e.wait(lambda: (lambda d: d if not d['player']['moving'] else None)(e.dump()),
                  timeout, interval=0.05, what='player standing')


def trace_pos(trace, t):
    """Position at time t from player.trace (the newest leg or teleport started at or before t)."""
    cur = None
    for leg in trace:
        if leg['t0'] <= t:
            cur = leg
    k = 1.0 if cur['dur'] <= 0 else max(0.0, min(1.0, (t - cur['t0']) / cur['dur']))
    return [cur['from'][i] + (cur['to'][i] - cur['from'][i]) * k for i in range(2)]


def moved_events(d, since_t):
    return [ev['data'] for ev in d['events'] if ev['type'] == 'player.moved' and ev['t'] >= since_t]


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def run_end(e, map_id, t, step):
    """Last free tile from t in direction step, stopping ON the first portal tile (player.js)."""
    portals = {tuple(p['at']) for p in e.manifest()['maps'][map_id].get('portals', [])}
    x, y = t
    while free(e, map_id, (x + step[0], y + step[1])):
        x, y = x + step[0], y + step[1]
        if (x, y) in portals:
            break
    return [x, y]


def edge_start(e, map_id, step):
    """A free tile near the middle of the map whose run in direction step reaches the outermost walkable line."""
    r = rows(e, map_id)
    cells = [(x, y) for y in range(len(r)) for x in range(len(r[y])) if r[y][x] == '.']
    axis = 0 if step[0] else 1
    sign = step[0] or step[1]
    extreme = (max if sign > 0 else min)(c[axis] for c in cells)
    mid = (len(r[0]) / 2, len(r) / 2)
    for c in sorted(cells, key=lambda c: (abs(c[0] - mid[0]) + abs(c[1] - mid[1]), c)):
        if run_end(e, map_id, c, step)[axis] == extreme:
            return list(c)
    raise AssertionError('no tile of %s reaches the edge in direction %r' % (map_id, step))


GRID = {'format': 1, 'movement': 'grid'}     # these tests pin the rules of the movement mode grid (G2: free is default)


def start(e, map_id, tile):
    e.fresh(map_id, client=dict(GRID))
    e.clankshire('debug:tp:%d,%d' % tuple(tile))
    d = resting(e)
    assert d['player']['tile'] == list(tile), d['player']
    return d


# ---- tests ---------------------------------------------------------------------------------------
def test_walk_hold_to_wall(e):
    """Holding a key walks to the wall and stops on a tile anchor, one long transition (one leg), facing right,
    slot walk while moving and idle after; player.moved once per tile."""
    start(e, 'testfeld', (10, 4))
    t0 = int(time.time() * 1000)
    e.clankshire('key:down:d')
    time.sleep(0.3)
    d = e.dump()
    assert d['player']['moving'] and d['player']['anim'] == 'walk' and d['player']['dir'] == 'right', d['player']
    assert d['player']['leg']['tile'] == run_end(e, 'testfeld', (10, 4), (1, 0)), d['player']['leg']
    d = stands(e)
    assert d['player']['tile'] == [18, 4] and on_anchor(e, d), d['player']
    assert d['player']['anim'] == 'idle' and d['player']['dir'] == 'right', d['player']
    assert d['player']['legs'] == 1, 'one transition for the whole run, got %d legs' % d['player']['legs']
    steps = moved_events(d, t0)
    assert [s['tile'] for s in steps] == [[x, 4] for x in range(11, 19)], steps
    time.sleep(0.5)
    d2 = e.dump()
    assert d2['player']['tile'] == [18, 4] and not d2['player']['moving']
    e.clankshire('key:up:d')
    no_errors(e, e.dump())


def test_walk_tap_one_tile(e):
    """A short tap walks exactly one tile, in every direction; a tap into a wall only turns the figure."""
    start(e, 'testfeld', (8, 4))
    for key, want in [('d', [9, 4]), ('s', [9, 5]), ('a', [8, 5]), ('w', [8, 4])]:
        tap(e, key)
        d = resting(e)
        assert d['player']['tile'] == want and on_anchor(e, d), (key, d['player'])
    e.clankshire('debug:tp:1,2')
    resting(e)
    tap(e, 'w')                                      # [1,1] is free, [1,0] wall: one tile up
    d = resting(e)
    assert d['player']['tile'] == [1, 1], d['player']
    tap(e, 'w')                                      # into the wall: turn only
    tap(e, 'a')
    d = resting(e)
    assert d['player']['tile'] == [1, 1] and d['player']['dir'] == 'left', d['player']
    no_errors(e, d)


def test_walk_taps_while_walking(e):
    """A tap while the figure still walks the tile of the tap before is not lost but does not pile up either (G2: no
    queue of taps): the run goes exactly one tile beyond the anchor ahead of the newest press. Two quick taps go two
    tiles; three quick taps go one tile beyond the anchor ahead of the third (two or three tiles, from the dump); a
    tap of another direction during the first tile is kept and walks one tile once the first one is done; a tap
    into the wall adds nothing."""
    start(e, 'testfeld', (5, 4))
    for pause in (0.05, 0.1, 0.15):
        e.clankshire('debug:tp:5,4')
        resting(e)
        tap(e, 'd')
        time.sleep(pause)
        tap(e, 'd')
        d = resting(e)
        assert d['player']['tile'] == [7, 4] and on_anchor(e, d), (pause, d['player'])
    e.clankshire('debug:tp:5,4')
    resting(e)
    t0 = int(time.time() * 1000)
    for _ in range(3):
        tap(e, 'd')
        time.sleep(0.07)
    d = resting(e)
    downs = [x['t'] for x in d['input']['presses'] if x['kind'] == 'down' and x['key'] == 'd' and x['t'] >= t0]
    assert len(downs) == 3, d['input']['presses'][-8:]
    T = tile_size(e, 'testfeld')
    third = trace_pos(d['player']['trace'], downs[2])
    i3 = (third[0] - T // 2) / T
    walking = any(x['t0'] < downs[2] < x['t0'] + x['dur'] for x in d['player']['trace'] if x['dur'] > 0)
    want = (math.floor(i3 + 1e-6) + 2) if walking else (round(i3) + 1)      # from rest a tap is one tile
    print('      drei Antipper: dritter bei x %.2f, steht auf %r' % (i3, d['player']['tile']))
    assert d['player']['tile'] == [want, 4] and on_anchor(e, d), (i3, d['player'])
    assert 7 <= want <= 8, want
    e.clankshire('debug:tp:5,4')
    resting(e)
    t0 = int(time.time() * 1000)
    tap(e, 'd')
    time.sleep(0.05)
    tap(e, 's')                                      # let go before the first tile is reached
    d = resting(e)
    assert d['player']['tile'] == [6, 5] and d['player']['dir'] == 'down' and on_anchor(e, d), d['player']
    assert [s['tile'] for s in moved_events(d, t0)] == [[6, 4], [6, 5]], moved_events(d, t0)
    e.clankshire('debug:tp:2,4')
    resting(e)
    tap(e, 'a')                                      # [1,4] free, [0,4] wall
    time.sleep(0.05)
    tap(e, 'a')
    d = resting(e)
    assert d['player']['tile'] == [1, 4] and on_anchor(e, d), d['player']
    no_errors(e, d)


def test_walk_turns_and_two_keys(e):
    """A turn while walking ends on tile anchors; with two keys the last pressed wins, letting it go hands back
    to the older one; every step goes to a neighbour tile."""
    d = start(e, 'testfeld', (2, 2))
    t0 = d['t']
    e.clankshire('key:down:d')
    time.sleep(0.45)
    e.clankshire('key:down:s')                           # newest: down (d still held)
    time.sleep(0.25)
    d = e.dump()
    assert d['player']['want'] == 'down', d['player']
    time.sleep(0.6)
    d = e.dump()
    assert d['player']['dir'] == 'down', d['player']
    e.clankshire('key:up:s')                             # back to the older key: right
    time.sleep(0.6)
    d = e.dump()
    assert d['player']['dir'] == 'right' and d['player']['want'] == 'right', d['player']
    e.clankshire('key:up:d')
    d = resting(e)
    assert on_anchor(e, d), d['player']
    steps = moved_events(d, t0)
    assert steps, 'no player.moved'
    prev = [2, 2]
    dirs = []
    for s in steps:
        t = s['tile']
        assert abs(t[0] - prev[0]) + abs(t[1] - prev[1]) == 1, 'jump from %r to %r' % (prev, t)
        assert free(e, 'testfeld', t), 'blocked tile %r' % t
        if not dirs or dirs[-1] != s['dir']:
            dirs.append(s['dir'])
        prev = t
    assert dirs == ['right', 'down', 'right'], dirs
    # Opposite keys: hold a, then d: d wins; let go of d: a again.
    e.clankshire('debug:tp:9,4')
    resting(e)
    e.clankshire('key:down:a')
    time.sleep(0.3)
    e.clankshire('key:down:d')
    time.sleep(0.6)
    d = e.dump()
    assert d['player']['dir'] == 'right', d['player']
    e.clankshire('key:up:d')
    e.clankshire('key:up:a')
    d = resting(e)
    assert on_anchor(e, d), d['player']
    no_errors(e, d)


def test_walk_run(e):
    """Shift held: 8 tiles/s; Shift changed while walking takes effect at the next tile anchor."""
    start(e, 'lager', (5, 10))
    e.clankshire('key:down:shift')
    e.clankshire('key:down:d')
    time.sleep(0.2)
    d = e.dump()
    assert d['player']['speed'] == RUN_TPS and d['player']['running'], d['player']
    e.clankshire('key:up:shift')
    time.sleep(0.5)
    d = e.dump()
    assert d['player']['speed'] == WALK_TPS and d['player']['moving'], d['player']
    e.clankshire('key:up:d')
    d = resting(e)
    assert on_anchor(e, d), d['player']
    no_errors(e, d)


def test_walk_run_real_shift(e):
    """Real Shift pressed or let go while a real direction key is held changes the speed at the next tile anchor
    (the key repeats carry the modifiers of the first press and must not undo it). Only with an active window."""
    start(e, 'lager', (5, 10))
    e.clankshire('focus')
    if not e.window_active():
        e.focus_window()
    for keys, phases in [
        (['-P', 'd', '-s', '450', '-M', 'shift', '-s', '700', '-m', 'shift', '-s', '700', '-p', 'd'], [WALK_TPS, RUN_TPS, WALK_TPS]),
        (['-M', 'shift', '-P', 'd', '-s', '600', '-m', 'shift', '-s', '800', '-p', 'd'], [RUN_TPS, WALK_TPS]),
    ]:
        e.clankshire('debug:tp:5,10')
        resting(e)
        e.guard()
        t0 = time.time()
        p = subprocess.Popen(['wtype'] + keys, env=e.env)  # one process: the key-up goes to the same window
        seen = []
        try:
            while p.poll() is None:
                d = e.dump()
                if d['player']['moving']:
                    seen.append((round(time.time() - t0, 2), d['player']['speed'], d['input']['shift']['key']))
                time.sleep(0.05)
        finally:
            p.wait(timeout=5)
        d = resting(e)
        speeds = []
        for _, sp, _ in seen:
            if not speeds or speeds[-1] != sp:
                speeds.append(sp)
        print('      %s: Tempo %r' % (' '.join(keys), speeds))
        assert speeds == phases, 'speeds %r, want %r: %r' % (speeds, phases, seen)
        assert on_anchor(e, d) and d['input']['shift']['key'] is False, (d['player'], d['input']['shift'])
    no_errors(e, d)


def test_walk_key_map_from_client_json(e):
    """The key map comes from Spec 04 §1 and can be overridden in client.json "keys" (action -> keys): also run
    (Space instead of Shift) and back (Q instead of Esc: it opens and closes the pause menu, Esc no longer does)."""
    e.fresh('testfeld', client=dict(GRID, keys={'up': ['i'], 'interact': ['x'], 'run': ['space'], 'back': ['q']}))
    e.clankshire('debug:tp:8,4')
    d = resting(e)
    assert d['input']['keys']['up'] == ['i'] and d['input']['keys']['down'] == ['s', 'down'], d['input']['keys']
    tap(e, 'i')
    d = resting(e)
    assert d['player']['tile'] == [8, 3], d['player']
    tap(e, 'w')                                      # no longer bound
    d = resting(e)
    assert d['player']['tile'] == [8, 3], d['player']
    t0 = int(time.time() * 1000)
    tap(e, 'x')
    time.sleep(0.2)
    d = e.dump()
    assert any(x['type'] == 'player.interact' and x['t'] >= t0 for x in d['events']), 'x did not interact'
    # run on Space: Space + D runs, Shift + D walks.
    e.clankshire('debug:tp:2,4')
    resting(e)
    e.clankshire('key:down:space')
    e.clankshire('key:down:d')
    time.sleep(0.15)
    d = e.dump()
    assert d['player']['speed'] == RUN_TPS and d['player']['running'], d['player']
    e.clankshire('key:up:d')
    e.clankshire('key:up:space')
    resting(e)
    e.clankshire('debug:tp:2,4')
    resting(e)
    e.clankshire('key:down:shift')
    e.clankshire('key:down:d')
    time.sleep(0.15)
    d = e.dump()
    assert d['player']['speed'] == WALK_TPS and not d['player']['running'], d['player']
    e.clankshire('key:up:d')
    e.clankshire('key:up:shift')
    resting(e)
    # back on Q: opens the pause menu in the world and closes it (also the help); Esc has no action now.
    tap(e, 'q')
    d = e.dump()
    assert d['panel'] and d['panel']['id'] == 'pause', d['panel']
    tap(e, 'q')
    d = e.dump()
    assert d['panel'] is None, d['panel']
    tap(e, 'h')
    tap(e, 'q')
    d = e.dump()
    assert d['panel'] is None, d['panel']
    tap(e, 'escape')
    d = e.dump()
    assert d['panel'] is None, d['panel']
    no_errors(e, d)


def test_walk_random_never_blocked(e):
    """Random walk over 60 s with a fixed seed: no blocked tile is ever entered (dump samples and the mod's own
    record of every tile passed, also through the door of testfeld)."""
    rnd = random.Random(4711)
    start(e, 'testfeld', (10, 4))
    keys = ['w', 'a', 's', 'd', 'up', 'down', 'left', 'right']
    held = []
    t_end = time.time() + 60
    samples = 0
    maps = set()
    try:
        while time.time() < t_end:
            r = rnd.random()
            if r < 0.35 or not held:
                k = rnd.choice(keys)
                if k not in held:
                    e.clankshire('key:down:' + k)
                    held.append(k)
            elif r < 0.7:
                k = held.pop(rnd.randrange(len(held)))
                e.clankshire('key:up:' + k)
            elif r < 0.8:
                k = rnd.choice(keys)
                tap(e, k)
            elif r < 0.85:
                e.clankshire('key:%s:shift' % rnd.choice(['down', 'up']))
            time.sleep(rnd.uniform(0.02, 0.35))
            if rnd.random() < 0.3:
                d = e.dump()
                samples += 1
                p = d['player']
                maps.add(p['map'])
                assert free(e, p['map'], p['tile']), 'on blocked tile %r of %s' % (p['tile'], p['map'])
                T = tile_size(e, p['map'])
                feet = [int(p['pos'][0] // T), int(p['pos'][1] // T)]
                assert free(e, p['map'], feet), 'feet on blocked tile %r (pos %r)' % (feet, p['pos'])
                assert p['blocked_entered'] == [], p['blocked_entered']
    finally:
        for k in held:
            e.clankshire('key:up:' + k)
        e.clankshire('key:up:shift')
    d = resting(e)
    print('      Zufallslauf: %d Proben, %d Kacheln gelaufen, %d Läufe, Karten %s' % (
        samples, d['player']['tiles_moved'], d['player']['runs'], sorted(maps)))
    assert d['player']['blocked_entered'] == [], d['player']['blocked_entered']
    assert on_anchor(e, d), d['player']
    assert d['player']['tiles_moved'] > 50, d['player']['tiles_moved']
    no_errors(e, d)


def test_walk_renders_20_tiles(e):
    """No timer per tile: a walk over 20 tiles costs fewer than 60 renders (the animation timer included)."""
    start(e, 'lager', (37, 10))
    assert run_end(e, 'lager', (37, 10), (1, 0)) == [57, 10]
    d0 = e.dump()
    e.clankshire('key:down:d')
    d = stands(e, 8)
    e.clankshire('key:up:d')
    n = d['renders'] - d0['renders']
    print('      20 Kacheln: %d Zeichnungen, %d Wegstücke, Fenster aktiv %s' % (n, d['player']['legs'] - d0['player']['legs'], d['window_active']))
    assert d['player']['tile'] == [57, 10], d['player']
    assert n < 60, '%d renders for 20 tiles' % n
    assert d['player']['legs'] - d0['player']['legs'] == 1, 'one leg for the run'
    no_errors(e, d)


def test_walk_real_keys(e):
    """The same walk with real key presses (wtype), only while the test window is active (Spec 02 §12)."""
    start(e, 'testfeld', (10, 4))
    e.clankshire('focus')
    if not e.window_active():
        e.focus_window()
    e.guard()
    e.key_down('d')
    try:
        time.sleep(0.3)
        d = e.dump()
        assert d['player']['moving'] and d['input']['held'] == [{'key': 'd', 'dir': 'right', 'via': 'key'}], d['input']['held']
        d = stands(e)
    finally:
        e.key_up('d')
    assert d['player']['tile'] == [18, 4] and on_anchor(e, d), d['player']
    e.key('a')                                       # a real tap: exactly one tile
    d = resting(e)
    assert d['player']['tile'] == [17, 4] and on_anchor(e, d), d['player']
    e.key_down('a')                                  # hold, let go after about two tiles
    time.sleep(0.4)
    e.key_up('a')
    d = resting(e)
    assert on_anchor(e, d) and d['player']['tile'][0] < 17, d['player']
    no_errors(e, d)


def test_camera_edges(e):
    """Camera clamped at all four map edges (walking into each), right after debug:tp, centred on testfeld; the
    camera moves only while the player is away from the edge (one segment per leg, same speed)."""
    start(e, 'lager', (30, 17))
    d = camera_settled(e)
    mp = e.manifest()['maps']['lager']
    lim = [math.floor(mp['size'][i] * mp['tile'] - d['view_art'][i]) for i in range(2)]
    for key, step, axis, edge in [('a', (-1, 0), 0, 0), ('d', (1, 0), 0, lim[0]), ('w', (0, -1), 1, 0), ('s', (0, 1), 1, lim[1])]:
        t_from = edge_start(e, 'lager', step)
        e.clankshire('debug:tp:%d,%d' % tuple(t_from))
        resting(e)
        d = camera_settled(e)                        # right after debug:tp (next render)
        e.clankshire('key:down:' + key)
        time.sleep(0.1)
        dm = e.dump()
        seg = dm['camera_seg']
        assert seg['phase'] in ('move', 'rest'), seg
        d = stands(e, 10)
        e.clankshire('key:up:' + key)
        want_tile = run_end(e, 'lager', t_from, step)
        assert d['player']['tile'] == want_tile, (key, d['player']['tile'], want_tile)
        close_projects(e)                            # C2: a run up to the gate opens the project list
        d = camera_settled(e)
        assert d['camera'][axis] == edge, '%s: camera %r, edge %d' % (key, d['camera'], edge)
        assert 0 <= d['camera'][0] <= lim[0] and 0 <= d['camera'][1] <= lim[1], d['camera']
    # Lockstep: walking from the middle to the right, the camera moves exactly until the player crosses the line
    # where the camera reaches the right edge, then stands (one segment, the player's speed).
    e.clankshire('debug:tp:30,15')
    d = resting(e)
    e.clankshire('key:down:d')
    time.sleep(0.1)
    d = e.dump()
    leg, seg = d['player']['leg'], d['camera_seg']
    px_per_ms = (leg['to'][0] - leg['from'][0]) / leg['dur']
    # The camera ends on whole pixels: the right edge is floor(map - view) also while moving (Spec 02 §6, G2-4), so
    # it reaches it when the player is at lim + view/2 (with a view of 947.5 px half a pixel before mv - view/2).
    t_clamp = (lim[0] + d['view_art'][0] / 2 - leg['from'][0]) / px_per_ms
    assert seg['phase'] == 'move' and seg['x'] == lim[0], seg
    # Same speed from the same render on: the figure's transition takes leg.dur from its first render, the camera
    # reaches the clamp line exactly when the drawn figure crosses it (not shorter by the render delay).
    assert abs(seg['dur'] - t_clamp) <= 2, 'camera %d ms, player reaches the clamp line after %.0f ms' % (seg['dur'], t_clamp)
    e.clankshire('key:up:d')
    resting(e)
    # From the left edge to the right: the camera waits while the player is within half a view of the edge.
    e.clankshire('debug:tp:1,10')
    resting(e)
    d = camera_settled(e)
    assert d['camera'][0] == 0, d['camera']
    e.clankshire('key:down:d')
    time.sleep(0.15)
    d = e.dump()
    assert d['camera_seg']['phase'] == 'wait' and d['camera'][0] == 0, d['camera_seg']
    time.sleep(3.4)                                  # beyond half the view width (about 15 tiles at 4.5/s)
    d = e.dump()
    assert d['camera_seg']['phase'] == 'move', d['camera_seg']
    e.clankshire('key:up:d')
    resting(e)
    camera_settled(e)
    # A map smaller than the window stands in the middle. N = 2 (client "n"): with lager's view.min_tiles (W1) a
    # 1080p window gets N = 3, and testfeld (20 x 12 tiles) is no longer smaller than that view.
    e.fresh('testfeld', client=dict(GRID, n=2))
    e.clankshire('debug:tp:10,4')
    resting(e)
    d = camera_settled(e)
    mp = e.manifest()['maps']['testfeld']
    # Per axis: the window may share its workspace with another one (tiled to half the width), then testfeld is
    # only smaller in one axis; camera_settled() already checked the value of Spec 02 §6 for both.
    small = [i for i in range(2) if mp['size'][i] * mp['tile'] < d['view_art'][i]]
    assert small, 'testfeld is not smaller than the view %r in any axis' % d['view_art']
    assert all(d['camera'][i] < 0 for i in small), (d['camera'], small)
    e.clankshire('debug:tp:2,9')
    resting(e)
    d2 = camera_settled(e)
    assert all(d2['camera'][i] == d['camera'][i] for i in small), 'a centred axis moved: %r -> %r' % (d['camera'], d2['camera'])
    no_errors(e, d2)


def test_camera_lockstep(e):
    """Camera and figure share duration and curve: letting go in the middle of the map re-aims both at the next tile
    anchor with the same duration; from the map edge the camera's wake-up job starts it when the drawn figure crosses
    the clamp line, also when nothing else draws (animations off, no command: the logic tick is 500 ms)."""
    start(e, 'lager', (20, 17))
    d = camera_settled(e)
    mp = e.manifest()['maps']['lager']
    T = mp['tile']
    e.clankshire('key:down:d')
    time.sleep(0.24)
    e.clankshire('key:up:d')                             # re-aimed at the next anchor, about 0.9 tiles away
    d = e.wait(lambda: (lambda x: x if x['camera_seg']['leg'] == x['player']['legs'] else None)(e.dump()), 0.5,
               interval=0.01, what='camera segment of the re-aimed leg')
    seg = d['camera_seg']
    assert seg['phase'] == 'move', seg
    assert abs(seg['dur'] - seg['leg_dur']) <= 1, 'camera %d ms, figure %d ms' % (seg['dur'], seg['leg_dur'])
    resting(e)
    camera_settled(e)
    # From the left edge: the clamp line lies at half the view; start 0.25 to 1.25 tiles before it, so that the
    # wake-up comes before the next logic tick most of the time (that tick's settle() would arm the job as well).
    e.clankshire('debug:set:animations:false')
    half = d['view_art'][0] / 2
    x0 = math.floor((half - T // 2) / T - 0.25)
    assert x0 >= 1 and run_end(e, 'lager', (x0, 10), (1, 0))[0] > x0 + 4, x0
    for _ in range(4):
        e.clankshire('debug:tp:%d,10' % x0)
        resting(e)
        d = camera_settled(e)
        assert d['camera'][0] == 0, d['camera']
        t_press = d['t']
        e.clankshire('key:down:d')
        time.sleep(0.8)                              # no command until well past the wake-up time
        d = e.dump()
        e.clankshire('key:up:d')
        seg = d['camera_seg']
        assert seg['phase'] == 'move' and seg['woke'] and seg['woke'] > t_press, (seg, t_press)
        late = seg['since'] - seg['woke']
        print('      Kamera fährt %d ms nach ihrem Weckzeitpunkt an' % late)
        assert 0 <= late <= 60, 'camera started %d ms after its wake-up time' % late
        resting(e)
    e.clankshire('debug:set:animations:true')
    no_errors(e, e.dump())


def test_camera_window_resize(e):
    """The camera follows a change of the window size: a second instance (INST=<inst>b) on the same workspace
    halves the window; the dump's view and camera follow, and again when it goes."""
    start(e, 'lager', (30, 17))
    d0 = camera_settled(e)
    other = dict(e.env, INST=e.inst + 'b')
    other.pop('FOCUS', None)
    dev = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools', 'dev.sh')
    subprocess.run([dev, 'start'], env=other, capture_output=True, text=True, check=True)
    try:
        d = e.wait(lambda: (lambda x: x if x and x['view'] != d0['view'] else None)(e.try_dump(0.5)),
                   5, interval=0.1, what='view size changed')
        d = camera_settled(e)
        print('      Fenster %r -> %r, Kamera %r -> %r' % (d0['view'], d['view'], d0['camera'], d['camera']))
    finally:
        subprocess.run([dev, 'stop-core'], env=other, capture_output=True, text=True)
    d = e.wait(lambda: (lambda x: x if x and x['view'] == d0['view'] else None)(e.try_dump(0.5)),
               5, interval=0.1, what='view size back')
    d = camera_settled(e)
    assert d['camera'] == d0['camera'], (d['camera'], d0['camera'])
    no_errors(e, d)


def test_door_and_positions(e):
    """Entering a door switches the map after a fade, the way back leads to the door; the position per map is
    saved in positions.json and restored when the world starts again."""
    start(e, 'testfeld', (15, 10))
    t0 = int(time.time() * 1000)
    tap(e, 'd')                                      # onto the door [16,10]
    time.sleep(0.05)
    d = e.dump()
    assert d['portal']['phase'] in ('out', 'in', None), d['portal']
    d = e.wait(lambda: (lambda x: x if x['map'] == 'testfeld/haus' and x['portal']['phase'] is None else None)(e.dump()),
               3, what='map testfeld/haus')
    haus = e.manifest()['maps']['testfeld/haus']
    assert d['player']['tile'] == haus['spawns']['tuer'][:2] and d['player']['map'] == 'testfeld/haus', d['player']
    assert any(ev['type'] == 'player.map' and ev['data']['map'] == 'testfeld/haus' and ev['t'] >= t0 for ev in d['events'])
    assert d['portal']['changes'] == 1, d['portal']
    tap(e, 's')                                      # the house door [4,5] leads back
    d = e.wait(lambda: (lambda x: x if x['map'] == 'testfeld' and x['portal']['phase'] is None else None)(e.dump()),
               3, what='back on testfeld')
    assert d['player']['tile'] == [16, 10], 'back at the door: %r' % d['player']['tile']
    time.sleep(0.3)
    d = e.dump()
    assert d['map'] == 'testfeld' and d['player']['tile'] == [16, 10], 'standing on the door must not trigger it'
    # Position saved and restored (the world starts from scratch: layout main -> clankshire).
    tap(e, 'a')
    resting(e)
    time.sleep(0.7)
    pos = e.read_json(e.state_path('positions.json'))
    assert pos['last'] == 'testfeld' and pos['maps']['testfeld'] == [15, 10, 'left'], pos
    restart_world(e)
    d = e.dump()
    assert d['map'] == 'testfeld' and d['player']['tile'] == [15, 10] and d['player']['dir'] == 'left', d['player']
    # Inside the house as well.
    tap(e, 'd')
    e.wait(lambda: e.dump()['map'] == 'testfeld/haus', 3, what='house again')
    resting(e)
    tap(e, 'a')
    resting(e)
    time.sleep(0.7)
    restart_world(e)
    d = e.dump()
    assert d['map'] == 'testfeld/haus' and d['player']['tile'] == [3, 4], d['player']
    pos = e.read_json(e.state_path('positions.json'))
    assert pos['maps']['testfeld'][:2] == [16, 10] and pos['maps']['testfeld/haus'][:2] == [3, 4], pos
    no_errors(e, d)


def test_positions_saved_on_close(e):
    """close() of the map saves the position at once: a layout switch right after a tap or while walking keeps the
    tile (no wait for the save 400 ms after the figure stands)."""
    start(e, 'testfeld', (8, 4))
    time.sleep(0.6)
    tap(e, 'd')
    d = e.dump()
    assert d['player']['moving'], d['player']
    switch_back(e, lambda pos: pos['maps'].get('testfeld') == [9, 4, 'right'])
    d = e.dump()
    assert d['map'] == 'testfeld' and d['player']['tile'] == [9, 4] and d['player']['dir'] == 'right', d['player']
    start(e, 'lager', (10, 10))
    time.sleep(0.6)
    e.clankshire('key:down:d')
    time.sleep(1.0)
    d = e.dump()
    assert d['player']['moving'], d['player']
    x = d['player']['tile'][0]
    pos = switch_back(e, lambda pos: (pos['maps'].get('lager') or [0])[0] > 10)
    saved = pos['maps']['lager']
    assert x <= saved[0] <= x + 2 and saved[1:] == [10, 'right'], (x, saved)
    d = e.dump()
    assert d['player']['tile'] == saved[:2] and not d['player']['moving'], (d['player'], saved)
    e.clankshire('key:up:d')
    no_errors(e, d)


def switch_back(e, saved):
    """Layout main (close() of the map), wait until positions.json shows `saved`, back to clankshire."""
    e.do('layout.switch', {'name': 'main'})
    e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main')
    pos = e.wait(lambda: (lambda p: p if p and saved(p) else None)(e.read_json(e.state_path('positions.json'))), 2,
                 what='positions.json written by close()')
    e.do('layout.switch', {'name': 'clankshire'})
    e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.5)),
           5, interval=0.02, what='first ready dump')
    return pos


def restart_world(e):
    """Layout main -> clankshire without writing state files: the mod starts from scratch and reads them."""
    e.do('layout.switch', {'name': 'main'})
    e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main')
    e.do('layout.switch', {'name': 'clankshire'})
    return e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.5)),
                  5, interval=0.02, what='first ready dump')


def test_interact_targets(e):
    """E finds the target in front (figure, door, sign, gate; a figure within 1.5 tiles) and sends
    player.interact; the HUD hint says what E would do; a gate sends ui.open projects; E on a door enters it."""
    d = start(e, 'testfeld', (4, 5))
    assert d['player']['dir'] == 'down', d['player']     # the spawn's direction, kept by debug:tp
    e.clankshire('debug:spawn:1:stand:4,6')
    time.sleep(0.6)                                  # the HUD hint follows in the logic tick (500 ms)
    d = e.dump()
    tgt = d['player']['target']
    assert tgt and tgt['kind'] == 'figure' and tgt['where'] == 'front', tgt
    hints = d['player']['hints']
    assert hints and hints[0]['key'] == 'E' and hints[0]['kind'] == 'figure', hints
    t0 = int(time.time() * 1000)
    tap(e, 'e')
    time.sleep(0.2)
    d = e.dump()
    ev = [x['data'] for x in d['events'] if x['type'] == 'player.interact' and x['t'] >= t0]
    assert ev and ev[-1]['target'] and ev[-1]['target']['kind'] == 'figure', ev
    tests = [f for f in d['figures'] if f.get('test')]     # not the residents of the instance's space (Spec 03 §4)
    assert ev[-1]['target']['id'] == tests[0]['id'], (ev, d['figures'])
    e.clankshire('debug:tp:5,7')                         # diagonal neighbour: within 1.5 tiles
    d = resting(e)
    assert d['player']['target'] and d['player']['target']['where'] == 'near', d['player']['target']
    e.clankshire('debug:tp:8,5')                         # nothing in reach
    d = resting(e)
    assert d['player']['target'] is None and d['player']['hints'] == [], (d['player']['target'], d['player']['hints'])
    t0 = int(time.time() * 1000)
    tap(e, 'e')
    time.sleep(0.2)
    d = e.dump()
    ev = [x['data'] for x in d['events'] if x['type'] == 'player.interact' and x['t'] >= t0]
    assert ev and ev[-1]['target'] is None, ev
    # A sign under the player (testfeld: forge sign [3,3]).
    e.clankshire('debug:spawn:0')
    e.clankshire('debug:tp:3,3')
    d = resting(e)
    assert d['player']['target'] and d['player']['target']['kind'] == 'sign', d['player']['target']
    assert d['player']['hints'][0]['kind'] == 'sign', d['player']['hints']
    # The gate [1,5]: standing on it, E sends ui.open projects.
    e.clankshire('debug:tp:1,5')
    resting(e)
    t0 = int(time.time() * 1000)
    tap(e, 'e')
    time.sleep(0.2)
    d = e.dump()
    opens = [x['data'] for x in d['events'] if x['type'] == 'ui.open' and x['t'] >= t0]
    assert opens and opens[-1]['panel'] == 'projects', opens
    close_projects(e)                                # C2: the list is a real panel now and would take the keys
    # Walking onto the gate sends it too.
    e.clankshire('debug:tp:3,5')
    resting(e)
    t0 = int(time.time() * 1000)
    e.clankshire('key:down:a')
    d = stands(e)
    e.clankshire('key:up:a')
    d = e.dump()
    assert d['player']['tile'] == [1, 5], d['player']
    assert any(x['type'] == 'ui.open' and x['data']['panel'] == 'projects' and x['t'] >= t0 for x in d['events'])
    close_projects(e)
    # Standing on the door [16,10] (a spawn lies there): the target, but no change of map until E.
    e.clankshire('debug:tp:16,10')
    d = resting(e)
    assert d['player']['target']['kind'] == 'door' and d['player']['target']['where'] == 'here', d['player']['target']
    assert d['map'] == 'testfeld'
    # The door in front (facing left after the walk to the gate): E walks in and the map changes.
    e.clankshire('debug:tp:17,10')
    d = resting(e)
    assert d['player']['dir'] == 'left' and d['player']['target']['where'] == 'front', d['player']
    tap(e, 'e')
    d = e.wait(lambda: (lambda x: x if x['map'] == 'testfeld/haus' else None)(e.dump()), 3, what='E entered the door')
    no_errors(e, d)


def test_hanging_key(e):
    """key:down:w, then a panel opens and closes: the figure stands (an open panel empties the held keys)."""
    for panel in ('test', 'pause'):
        start(e, 'testfeld', (8, 10))
        e.clankshire('key:down:w')
        time.sleep(0.25)
        e.clankshire('debug:open:' + panel)
        d = e.dump()
        assert d['panel'] and d['panel']['id'] == panel and d['input']['held'] == [], (d['panel'], d['input']['held'])
        time.sleep(0.4)
        e.clankshire('debug:close')
        time.sleep(0.5)
        d = e.dump()
        assert not d['player']['moving'] and on_anchor(e, d), d['player']
        y = d['player']['tile'][1]
        assert y > 1, 'walked on to the wall: %r' % d['player']['tile']
        time.sleep(0.5)
        d2 = e.dump()
        assert d2['player']['tile'] == d['player']['tile'] and not d2['player']['moving'], d2['player']
        e.clankshire('key:up:w')
        # While a panel is open, keys do not walk.
        e.clankshire('debug:open:' + panel)
        e.clankshire('key:down:d')
        time.sleep(0.4)
        d = e.dump()
        assert not d['player']['moving'] and d['player']['tile'] == d2['player']['tile'], d['player']
        e.clankshire('key:up:d')
        e.clankshire('debug:close')
    no_errors(e, e.dump())
