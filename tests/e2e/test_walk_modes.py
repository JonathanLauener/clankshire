"""G2 rework, second user test: movement modes, instant reaction when mashing every key, the door fly-in.

User: "spamming left and up or left and down ... is still delayed. I want to be able to mash every key and it having
instant reaction time ... If I go into a tent, sometimes my character flys in from the side". He chose free movement
and asked for every mode to playtest (player.js head: free, corner, snap, grid; client.json "movement", debug:set,
pause menu "Bewegung").

  1. Switching: default free, debug:set:movement:<mode>, client.json, the pause menu (saved in client.json, kept
     after a restart of the world); a mode change while walking settles on the grid.
  2. Free: two keys walk diagonally at the normal speed, Shift 8 tiles/s; along a wall the figure slides instead of
     hanging; letting go leaves it where it is (third G2 user test, no snapping: whole drawing pixels, the foot box
     free, player.tile the tile under the foot point; test_walk_free.py covers resting, the drift and the rest).
  3. Never a blocked tile: a random walk per mode (fixed seed); in free mode the foot box is checked too.
  4. Doors: 20 times into the tent and out again per mode with the key held through the fade: the first position
     drawn on the new map (ui/figure.js mirror of GPUI's transition, dump player.drawn) is the spawn, the camera
     drawn there is the spawn's camera, and nothing is drawn off the straight way afterwards (no fly-in). The same
     after debug:tp while walking.
  5. Mashing (real keys, only with the test window active): all four keys at 15 presses per second in random order,
     overlapping, in every mode: every press does something at once (dump player.presses: a new transition or a
     jump; in grid a right angle waits for the next anchor as before), on_key_down -> the render that draws it:
     median <= 20 ms, max <= 35 ms; no press lost, no queue after the last release.
Times come from the mod: input.presses (key events), player.presses (what each press did), player.trace (legs and
jumps with the time of the render that drew them first).
The drift of mode free (player.js, client.json "free_drift_after_s") is off here unless a test sets it (client()):
these tests pin walking, test_walk_free.py the drift.
"""
import json
import math
import os
import random
import statistics
import subprocess
import time

MODES = ['free', 'corner', 'snap', 'grid']
WALK_TPS = 4.5
RUN_TPS = 8
EPS = 1e-6
KEYDIR = {'d': 'right', 'a': 'left', 's': 'down', 'w': 'up'}
STEP = {'right': (1, 0), 'left': (-1, 0), 'down': (0, 1), 'up': (0, -1)}
TENT = 'lager/zelt_kommando'


# ---- helpers -------------------------------------------------------------------------------------
def mp(e, map_id):
    return e.manifest()['maps'][map_id]


def tile_size(e, map_id):
    return mp(e, map_id)['tile']


def anchor(T, t):
    return [t[0] * T + T // 2, t[1] * T + T - 1]


def free(e, map_id, t):
    r = e.tile_rows(mp(e, map_id))                    # tile grid from the collision cells (W1)
    x, y = t
    return 0 <= y < len(r) and 0 <= x < len(r[y]) and r[y][x] == '.'


def box_free(e, map_id, pos, fb):
    """The foot box (player.js / pure/freemove.js) overlaps no blocked collision cell by more than a hair (a cell is a
    tile unless the map has collision_px, W1)."""
    m = mp(e, map_id)
    C, r = m.get('collision_px') or tile_size(e, map_id), m['collision']
    x0, y0, x1, y1 = pos[0] - fb['hw'], pos[1] + 1 - fb['bh'], pos[0] + fb['hw'], pos[1] + 1
    for cy in range(int(math.floor((y0 + 1e-6) / C)), int(math.ceil((y1 - 1e-6) / C))):
        for cx in range(int(math.floor((x0 + 1e-6) / C)), int(math.ceil((x1 - 1e-6) / C))):
            if not (0 <= cy < len(r) and 0 <= cx < len(r[cy]) and r[cy][cx] == '.'):
                return False
    return True


def on_anchor(e, d):
    p = d['player']
    return [round(v, 3) for v in p['pos']] == anchor(tile_size(e, p['map']), p['tile'])


def rest_free(e, d):
    """Free mode at rest (third G2 user test): whole drawing pixels, the foot box free, player.tile = the tile under
    the foot point."""
    p = d['player']
    T = tile_size(e, p['map'])
    pos = p['pos']
    whole = all(abs(v - round(v)) < 1e-9 for v in pos)
    feet = [int(math.floor(pos[0] / T)), int(math.floor(pos[1] / T))]
    return whole and box_free(e, p['map'], pos, p['foot_box']) and p['tile'] == feet and not p['moving']


def rested_ok(e, d, mode):
    """At rest by the rules of the mode: free on whole pixels anywhere, the grid modes on an anchor."""
    return rest_free(e, d) if mode == 'free' else on_anchor(e, d)


def check_stop(d, t_up, label):
    """Free mode, the stop after the key-up at t_up (third G2 user test and its review): decided in the first render
    after it from where the figure was drawn (player.drawn: what each render drew), along the way it was drawn
    moving in the render before: never drawn back along that way afterwards (figure and camera), resting on whole
    pixels at most 2 px forward of that drawn point (one pixel more only so that the camera at rest does not go
    back), at most 0.5 px across. d: a dump at rest with the camera on whole pixels.
    -> (ms from the key-up to that render or None, px forward, px drawn back figure, px drawn back camera)"""
    p = d['player']
    final = p['pos']
    log = [x for x in p['drawn'] if x['map'] == d['map']]
    before = [x for x in log if x['t'] < t_up - 0.5]
    after = [x for x in log if x['t'] >= t_up - 0.5]
    assert before, (label, 'nothing drawn before the key-up')
    prev = before[-1]
    if not after:                                    # it stood before the key-up (a wall): nothing to decide
        assert abs(prev['x'] - final[0]) < 0.01 and abs(prev['y'] - final[1]) < 0.01, (label, prev, final)
        return None, 0.0, 0.0, 0.0
    first = after[0]
    way = [prev['to'][0] - prev['x'], prev['to'][1] - prev['y']]
    cam_end = after[-1]['cam']
    fwd, back_f, back_c = 0.0, 0.0, 0.0
    for c in (0, 1):
        f0 = (first['x'], first['y'])[c]
        if abs(way[c]) > 1e-3:
            s = 1 if way[c] > 0 else -1
            f = (final[c] - f0) * s
            fwd = max(fwd, f)
            assert -0.01 <= f <= 2.01, '%s: axis %d drawn at %.2f in the first render after the key-up, rests at %r' % (label, c, f0, final[c])
            back_f = max(back_f, max(((x['x'], x['y'])[c] - final[c]) * s for x in after))
            back_c = max(back_c, max((x['cam'][c] - cam_end[c]) * s for x in after if x['cam']))
        else:
            assert abs(final[c] - f0) <= 0.51, '%s: across axis %d drawn at %.2f, rests at %r' % (label, c, f0, final[c])
    assert back_f <= 0.01 and back_c <= 0.01, '%s: drawn %.2f px (figure) / %.2f px (camera) past the rest point (way %r; renders %r)' % (
        label, back_f, back_c, way, [(round(x['t'] - t_up), x['x'], x['y'], x['cam']) for x in [prev] + after[:4]])
    assert all(abs(v - round(v)) < 1e-9 for v in final), (label, final)
    return first['t'] - t_up, fwd, back_f, back_c


def whole_camera(e):
    """A dump at rest with the camera declared and drawn on whole pixels."""
    w = lambda v: v is not None and all(abs(x - round(x)) < 1e-9 for x in v)
    return e.wait(lambda: (lambda x: x if w(x['camera']) and w(x['camera_seg']['drawn']) and not x['player']['moving'] else None)(e.dump()),
                  6, interval=0.1, what='camera on whole pixels at rest')


def resting(e, timeout=8.0):
    return e.wait(lambda: (lambda d: d if not d['player']['moving'] and not d['input']['held']
                           and d['portal']['phase'] is None else None)(e.dump()), timeout, interval=0.05,
                  what='player at rest')


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def client(mode, **extra):
    return dict({'format': 1, 'movement': mode, 'free_drift_after_s': 0}, **extra)


def start(e, map_id, tile, mode, **extra):
    e.fresh(map_id, client=client(mode, **extra))
    e.clankshire('debug:tp:%d,%d' % tuple(tile))
    d = resting(e)
    assert d['player']['tile'] == list(tile) and d['player']['movement'] == mode, d['player']
    return d


def tap(e, key):
    e.clankshire('key:down:' + key)
    e.clankshire('key:up:' + key)


def legs(d):
    return [x for x in d['player']['trace'] if x['id'] is not None]


def leg_end(x):
    return min(x['t0'] + x['dur'], x['cut']) if x.get('cut') is not None else x['t0'] + x['dur']


def pos_at(trace, t):
    """Position at time t from player.trace (the newest leg or jump started at or before t; a cut leg stood)."""
    cur = None
    for x in trace:
        if x['t0'] <= t:
            cur = x
    if cur is None:
        return None
    if cur['dur'] <= 0:
        return list(cur['to'])
    tt = min(t, cur['cut']) if cur.get('cut') is not None else t
    k = max(0.0, min(1.0, (tt - cur['t0']) / cur['dur']))
    return [cur['from'][i] + (cur['to'][i] - cur['from'][i]) * k for i in range(2)]


def nearest(T, p):
    return [int(math.floor((p[0] - T // 2) / T + 0.5)), int(math.floor((p[1] - (T - 1)) / T + 0.5))]


def stats(v):
    v = [x for x in v if x is not None]
    if not v:
        return 'n=0'
    return 'n=%d Median %.1f ms, Max %.1f ms' % (len(v), statistics.median(v), max(v))


# ---- 1. switching --------------------------------------------------------------------------------
def test_walk_modes_switch(e):
    """Default free; debug:set:movement switches (an unknown name falls back to free); client.json "movement";
    the pause menu entry switches with E/Enter and left/right, writes client.json at once, and the mode is kept
    when the world starts again; a mode change while walking diagonally settles on a grid anchor first."""
    d, _ = e.fresh('testfeld', client={'format': 1})
    assert d['player']['movement'] == 'free', d['player']['movement']
    for m in ('corner', 'snap', 'grid', 'free'):
        e.clankshire('debug:set:movement:' + m)
        assert e.dump()['player']['movement'] == m
    e.clankshire('debug:set:movement:quer')
    assert e.dump()['player']['movement'] == 'free'
    d, _ = e.fresh('testfeld', client=client('snap'))
    assert d['player']['movement'] == 'snap', d['player']['movement']
    # Pause menu: Esc, down to "Bewegung", Enter: the next mode; right/left on that line too.
    d, _ = e.fresh('testfeld', client={'format': 1})
    tap(e, 'escape')
    d = e.dump()
    assert d['panel'] and d['panel']['id'] == 'pause' and 'movement' in d['panel']['items'], d['panel']
    tap(e, 's')
    assert e.dump()['panel']['item'] == 'movement'
    seen = []
    for key in ('enter', 'right', 'right', 'left'):
        tap(e, key)
        p = e.dump()['panel']
        seen.append(p['movement'])
    assert seen == ['corner', 'snap', 'grid', 'snap'], seen
    saved = e.wait(lambda: (lambda c: c if c and c.get('movement') == 'snap' else None)(
        e.read_json(e.state_path('client.json'))), 2, what='client.json movement snap')
    assert saved['format'] == 1, saved
    tap(e, 'escape')
    d = e.dump()
    assert d['panel'] is None and d['player']['movement'] == 'snap', (d['panel'], d['player']['movement'])
    e.do('layout.switch', {'name': 'main'})
    e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main')
    e.do('layout.switch', {'name': 'clankshire'})
    d = e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.5)), 5,
               interval=0.02, what='first ready dump')
    assert d['player']['movement'] == 'snap', d['player']['movement']
    print('      Pausenmenü: %s, gespeichert %r, nach Neustart der Welt %s' % (' -> '.join(seen), saved.get('movement'),
                                                                         d['player']['movement']))
    # Free, walking diagonally, switched to grid: it settles on an anchor and then walks by the grid rules.
    start(e, 'testfeld', (8, 4), 'free')
    e.clankshire('key:down:d')
    e.clankshire('key:down:s')
    time.sleep(0.15)
    e.clankshire('debug:set:movement:grid')
    e.clankshire('key:up:s')
    e.clankshire('key:up:d')
    d = resting(e)
    assert on_anchor(e, d) and d['player']['movement'] == 'grid', d['player']
    tap(e, 'd')
    d2 = resting(e)
    assert d2['player']['tile'] == [d['player']['tile'][0] + 1, d['player']['tile'][1]] and on_anchor(e, d2), d2['player']
    no_errors(e, d2)


# ---- 2. free -------------------------------------------------------------------------------------
def test_walk_free_diagonal_and_slide(e):
    """Free: d and s held walk diagonally at 4.5 tiles/s (Shift: 8) along the way; up and right held under the top
    wall slide right along it to the corner (no hanging), up and right held beside a block slide up along it and go
    diagonally again where it ends; the foot box never meets a blocked tile."""
    d = start(e, 'testfeld', (8, 4), 'free')
    T = tile_size(e, 'testfeld')
    fb = d['player']['foot_box']
    assert fb == {'hw': T // 4, 'bh': T // 2 + 1}, fb
    for shift, tps in ((False, WALK_TPS), (True, RUN_TPS)):
        e.clankshire('debug:tp:8,4')
        resting(e)
        if shift:
            e.clankshire('key:down:shift')
        e.clankshire('key:down:d')
        e.clankshire('key:down:s')
        time.sleep(0.25)
        d = e.dump()
        leg = d['player']['leg']
        e.clankshire('key:up:s')
        e.clankshire('key:up:d')
        if shift:
            e.clankshire('key:up:shift')
        assert leg and leg['kind'] == 'move', d['player']
        dx, dy = leg['to'][0] - leg['from'][0], leg['to'][1] - leg['from'][1]
        assert dx > 0 and dy > 0, leg
        v = math.hypot(dx, dy) / leg['dur'] * 1000
        print('      schräg %s: %.1f px/s (soll %.1f), Weg %r -> %r' % ('mit Umschalt' if shift else 'gehend', v, tps * T,
                                                                    leg['from'], leg['to']))
        assert abs(v - tps * T) <= tps * T * 0.01, v
        assert abs(abs(dx) - abs(dy)) < 0.6, 'not 45 degrees: %r' % leg
        d = resting(e)
        assert rest_free(e, d), d['player']
    # Under the top wall (row 0) on row 1: up-right slides right to the right wall.
    e.clankshire('debug:tp:13,2')
    resting(e)
    e.clankshire('key:down:w')
    e.clankshire('key:down:d')
    time.sleep(1.8)
    d = e.dump()
    e.clankshire('key:up:d')
    e.clankshire('key:up:w')
    kinds = [x['kind'] for x in legs(d) if x['t0'] >= d['t'] - 2000]
    assert 'slide' in kinds, kinds
    assert d['player']['tile'][0] == 18 and d['player']['tile'][1] == 1, d['player']
    assert box_free(e, 'testfeld', d['player']['pos'], fb), d['player']['pos']
    print('      oben rechts unter der Wand: Wegstücke %s, steht bei %r' % (kinds, [round(v, 1) for v in d['player']['pos']]))
    resting(e)
    # Beside the block [3,9] (row 9 has blocks at 3, 6, ...): up-right from [1,10] hits its left side, slides up
    # along it and goes diagonally again above it.
    e.clankshire('debug:tp:1,10')
    resting(e)
    e.clankshire('key:down:w')
    e.clankshire('key:down:d')
    time.sleep(1.0)
    d = e.dump()
    e.clankshire('key:up:d')
    e.clankshire('key:up:w')
    L = [x for x in legs(d) if x['t0'] >= d['t'] - 1200]
    kinds = [(x['kind'], x['end']) for x in L]
    print('      am Block [3,9] vorbei: %s, bei %r' % (kinds, [round(v, 1) for v in d['player']['pos']]))
    assert ('slide', 'open') in kinds, kinds
    i = kinds.index(('slide', 'open'))
    assert i + 1 < len(L) and L[i + 1]['kind'] == 'move', kinds
    nxt = L[i + 1]
    assert nxt['to'][0] > nxt['from'][0] and nxt['to'][1] < nxt['from'][1], 'not diagonal again: %r' % nxt
    for x in L:
        for k in range(0, 21):
            p = [x['from'][j] + (x['to'][j] - x['from'][j]) * k / 20 for j in range(2)]
            assert box_free(e, 'testfeld', p, fb), 'box on a blocked tile at %r (%r)' % (p, x)
    d = resting(e)
    assert rest_free(e, d), d['player']
    no_errors(e, d)


def test_walk_free_settle(e):
    """Free (third G2 user test, "I hate the snapping"): letting go leaves the figure where it is drawn (check_stop:
    whole pixels, never back, at most 2 px forward, a rest leg of a few ms or nothing), never a leg onto a tile
    anchor; a tap stays on its foot tile."""
    d = start(e, 'lager', (10, 12), 'free')
    T = tile_size(e, 'lager')
    out = []
    for keys, hold in ((('d',), 0.30), (('s',), 0.42), (('a', 'w'), 0.36), (('d', 's'), 0.5)):
        e.clankshire('debug:tp:10,12')
        resting(e)
        for k in keys:
            e.clankshire('key:down:' + k)
        time.sleep(hold)
        for k in keys:
            e.clankshire('key:up:' + k)
        resting(e)
        d = whole_camera(e)
        ups = [x['t'] for x in d['input']['presses'] if x['kind'] == 'up' and x['key'] == keys[-1] and x['via'] == 'command']
        at = pos_at(d['player']['trace'], ups[-1])
        pos = d['player']['pos']
        after = [x for x in legs(d) if x['t0'] >= ups[-1] - 1]
        out.append(('+'.join(keys), [round(v, 2) for v in at], pos, [x['kind'] for x in after]))
        assert rest_free(e, d), (keys, d['player'])
        # G2 review: where it is drawn when the first render after the key-up decides (check_stop: never back, at
        # most 2 px forward); near the release point (what GPUI drew until that render, a frame, plus those pixels).
        check_stop(d, ups[-1], '+'.join(keys))
        assert math.hypot(pos[0] - at[0], pos[1] - at[1]) <= 6.0, (keys, at, pos)
        # no snapping: after the release at most the rest leg onto whole pixels (a leg onto an anchor would be longer)
        assert all(x['kind'] == 'rest' and x['dur'] <= 1000 * 2.9 / (WALK_TPS * T) + 1 for x in after), (keys, after)
    print('      Loslassen -> bleibt: %s' % '; '.join('%s bei %r -> %r (%s)' % (k, a, p, ','.join(x) or '-') for k, a, p, x in out))
    e.clankshire('debug:tp:10,12')
    resting(e)
    tap(e, 'd')
    d = resting(e)
    assert d['player']['tile'] == [10, 12] and rest_free(e, d), d['player']
    no_errors(e, d)


# ---- 3. never blocked ----------------------------------------------------------------------------
def test_walk_modes_never_blocked(e):
    """A random walk of 15 s per mode (fixed seed, keys and Shift through commands, also through the door of
    testfeld): no blocked tile is ever entered (samples of the dump and the mod's own record of every tile passed); in
    free mode the foot box never overlaps a blocked tile and the tile under the foot point is free."""
    keys = ['w', 'a', 's', 'd', 'up', 'down', 'left', 'right']
    for n, mode in enumerate(MODES):
        rnd = random.Random(4711 + n)
        start(e, 'testfeld', (10, 4), mode)
        held = []
        samples = 0
        maps = set()
        t_end = time.time() + 15
        try:
            while time.time() < t_end:
                r = rnd.random()
                if r < 0.4 or not held:
                    k = rnd.choice(keys)
                    if k not in held:
                        e.clankshire('key:down:' + k)
                        held.append(k)
                elif r < 0.75:
                    k = held.pop(rnd.randrange(len(held)))
                    e.clankshire('key:up:' + k)
                elif r < 0.9:
                    tap(e, rnd.choice(keys))
                else:
                    e.clankshire('key:%s:shift' % rnd.choice(['down', 'up']))
                time.sleep(rnd.uniform(0.02, 0.3))
                if rnd.random() < 0.35:
                    d = e.dump()
                    samples += 1
                    p = d['player']
                    maps.add(p['map'])
                    T = tile_size(e, p['map'])
                    assert free(e, p['map'], p['tile']), '%s: on blocked tile %r of %s' % (mode, p['tile'], p['map'])
                    feet = [int(p['pos'][0] // T), int(p['pos'][1] // T)]
                    assert free(e, p['map'], feet), '%s: feet on blocked tile %r (pos %r)' % (mode, feet, p['pos'])
                    if mode == 'free':
                        assert box_free(e, p['map'], p['pos'], p['foot_box']), '%s: foot box at %r' % (mode, p['pos'])
                    assert p['blocked_entered'] == [], p['blocked_entered']
        finally:
            for k in held:
                e.clankshire('key:up:' + k)
            e.clankshire('key:up:shift')
        d = resting(e)
        print('      %s: %d Proben, %d Kacheln, Karten %s' % (mode, samples, d['player']['tiles_moved'], sorted(maps)))
        assert d['player']['blocked_entered'] == [] and rested_ok(e, d, mode), d['player']
        assert d['player']['tiles_moved'] > 15, d['player']['tiles_moved']
        no_errors(e, d)


# ---- 4. doors and teleports ----------------------------------------------------------------------
def first_drawn(d, map_id, t0):
    return [x for x in d['player']['drawn'] if x['map'] == map_id and x['t'] >= t0]


def expected_camera(e, d, map_id, pos):
    m = mp(e, map_id)
    out = []
    for i in range(2):
        mv, vv = m['size'][i] * m['tile'], d['view_art'][i]
        if mv <= vv:
            out.append(math.floor((mv - vv) / 2 + 0.5))
        else:
            out.append(min(math.floor(mv - vv), max(0, math.floor(pos[i] - vv / 2 + 0.5))))
    return out


def check_arrival(e, d, map_id, spawn, t_change, label):
    """The first render on the new map draws the figure on the spawn and the camera on the spawn's camera, both
    with duration 0; later renders draw it on the straight way from there (x of the spawn, inside the map)."""
    T = tile_size(e, map_id)
    sp = anchor(T, spawn)
    dr = first_drawn(d, map_id, t_change)
    assert dr, '%s: nothing drawn on %s after the change' % (label, map_id)
    f = dr[0]
    cam = expected_camera(e, d, map_id, sp)
    assert abs(f['x'] - sp[0]) < 0.01 and abs(f['y'] - sp[1]) < 0.01 and f['jump'] and f['dur'] == 0, \
        '%s: first drawn %r, spawn %r' % (label, f, sp)
    assert f['cam'] and abs(f['cam'][0] - cam[0]) < 0.01 and abs(f['cam'][1] - cam[1]) < 0.01, \
        '%s: camera first drawn at %r, want %r' % (label, f['cam'], cam)
    m = mp(e, map_id)
    for x in dr[1:]:
        assert abs(x['x'] - sp[0]) < 0.6 and abs(x['from'][0] - sp[0]) < 0.6, '%s: drawn off the way: %r' % (label, x)
        assert 0 <= x['y'] <= m['size'][1] * T, '%s: drawn outside the map: %r' % (label, x)
    return f


def test_walk_door_no_flyin(e):
    """20 times into the tent and out again per mode with the walking key held through the fade (the case of the user
    test: the new map's leg started in the same turn as the teleport and GPUI animated the figure from the old
    door's coordinates): the first position drawn on the new map is the spawn, camera included; afterwards only the
    straight way from there. Then debug:tp while walking: drawn on the target first."""
    lager = mp(e, 'lager')
    tent = mp(e, TENT)
    door_in = [p for p in lager['portals'] if p.get('to') == TENT][0]
    sp_tent = tent['spawns'][door_in.get('spawn') or 'default'][:2]
    door_out = [p for p in tent['portals'] if p.get('to') == 'lager'][0]
    sp_lager = lager['spawns'][door_out.get('spawn') or 'default'][:2]
    summary = []
    for mode in MODES:
        start(e, 'lager', tuple(sp_lager), mode)
        changes = 0
        firsts = []
        for i in range(20):
            for key, target, spawn in (('w', TENT, sp_tent), ('s', 'lager', sp_lager)):
                d0 = e.dump()
                t_press = d0['t']
                e.clankshire('key:down:' + key)
                d = e.wait(lambda: (lambda x: x if x['map'] == target else None)(e.dump()), 4, interval=0.02,
                           what='%s: map %s (cycle %d)' % (mode, target, i))
                time.sleep(0.3)                  # held on: the new map's leg starts (the fly-in case)
                e.clankshire('key:up:' + key)
                d = resting(e)
                tp = [x for x in d['player']['trace'] if x['kind'] == 'jump' and x['map'] == target and x['t0'] >= t_press]
                assert tp, '%s: no teleport onto %s in the trace' % (mode, target)
                f = check_arrival(e, d, target, spawn, tp[-1]['t0'], '%s cycle %d -> %s' % (mode, i, target))
                firsts.append(f['t'] - tp[-1]['t0'])
                walked = [x for x in legs(d) if x['t0'] >= tp[-1]['t0'] and x['why'] == 'teleport']
                assert walked and walked[0]['drawn'] and walked[0]['drawn'] > f['t'], \
                    '%s: the held key did not walk on after the jump frame: %r' % (mode, walked[:1])
                changes += 1
        assert changes == 40
        summary.append('%s 40 Wechsel, erstes Bild %s nach dem Wechsel' % (mode, stats(firsts)))
        no_errors(e, e.dump())
    print('      ' + '; '.join(summary))
    # debug:tp while walking (free and grid): the next render draws the target, the held key walks on from there.
    for mode in ('free', 'grid'):
        start(e, 'lager', (10, 15), mode)
        e.clankshire('key:down:d')
        time.sleep(0.3)
        t0 = int(time.time() * 1000)
        e.clankshire('debug:tp:30,20')
        time.sleep(0.3)
        e.clankshire('key:up:d')
        d = resting(e)
        tp = [x for x in d['player']['trace'] if x['kind'] == 'jump' and x['t0'] >= t0 - 5]
        assert tp, d['player']['trace'][-3:]
        T = tile_size(e, 'lager')
        f = first_drawn(d, 'lager', tp[-1]['t0'])[0]
        assert abs(f['x'] - anchor(T, (30, 20))[0]) < 0.01 and abs(f['y'] - anchor(T, (30, 20))[1]) < 0.01 and f['dur'] == 0, f
        assert f['cam'] == expected_camera(e, d, 'lager', anchor(T, (30, 20))), (f['cam'], expected_camera(e, d, 'lager', anchor(T, (30, 20))))
        no_errors(e, d)


# ---- 5. mashing with real keys -------------------------------------------------------------------
class Keys:
    """Real keys through wtype; the test window must be active before every group (else the test is skipped).
    Overlapping keys go out through ONE wtype process (separate processes lose presses, test_walk_response.py)."""

    def __init__(self, e):
        self.e = e
        if not e.window_active():
            e.focus_window()
        e.guard()
        self.pid = e.pid()

    def active(self):
        try:
            return json.loads(self.e.hypr('activewindow', '-j') or '{}').get('pid') == self.pid
        except ValueError:
            return False

    def run(self, events):
        """events: [(ms after start, 'P' | 'p', key)] in one wtype process (key 'shift': the modifier, -M / -m);
        returns the wall-clock start in ms."""
        events = sorted(events, key=lambda x: x[0])
        if not self.active():
            self.e.skip('test window no longer active: no real key sent')
        args, last = [], events[0][0]
        for at, kind, key in events:
            if at > last:
                args += ['-s', str(int(round(at - last)))]
            last = at
            if key == 'shift':
                args += ['-M' if kind == 'P' else '-m', 'shift']
            else:
                args += ['-' + kind, key]
        t0 = time.time() * 1000
        subprocess.run(['wtype'] + args, env=self.e.env, check=True)
        return t0


def mash_events(rnd, n, rate):
    """n presses of the four keys in random order at about `rate` per second, each held 60-260 ms (overlapping)."""
    keys = list(KEYDIR)
    ev, until, t = [], {k: -1 for k in keys}, 0.0
    period = 1000.0 / rate
    for _ in range(n):
        free_keys = [k for k in keys if until[k] < t]
        if not free_keys:
            t += period
            continue
        k = rnd.choice(free_keys)
        hold = rnd.uniform(60, 260)
        ev += [(round(t), 'P', k), (round(t + hold), 'p', k)]
        until[k] = t + hold + 1
        t += period * rnd.uniform(0.6, 1.4)
    return ev


def analyse(e, d, since, mode):
    """Every real press of a walking key since `since`: what it did (player.presses) and when the render drew it.
    -> list of { key, t, result, ms, ok, why }"""
    T = tile_size(e, d['map'])
    kd = [x for x in d['input']['presses'] if x['kind'] == 'down' and x['via'] == 'key' and x['t'] >= since
          and x['key'] in KEYDIR]
    pp = [x for x in d['player']['presses'] if x['t'] >= since - 2]
    trace = d['player']['trace']
    out = []
    for k in kd:
        r = {'key': k['key'], 't': k['t'], 'result': None, 'ms': None, 'ok': False, 'why': ''}
        out.append(r)
        m = [p for p in pp if abs(p['t'] - k['t']) <= 2 and p['dir'] == KEYDIR[k['key']]]
        if not m:
            r['why'] = 'no decision for the press'
            continue
        p = m[0]
        pp.remove(p)
        r['result'] = p['result']
        if p['result'] in ('leg', 'jump'):
            drawn = [x for x in trace if x['t0'] >= k['t'] - 1 and x['drawn']]
            r['ms'] = drawn[0]['drawn'] - k['t'] if drawn else None
            r['ok'] = r['ms'] is not None
            r['why'] = '' if r['ok'] else 'never drawn'
        elif p['result'] == 'pending':
            r['ok'] = mode == 'grid'
            r['why'] = '' if r['ok'] else 'a right angle waited'
        elif p['result'] == 'same':
            r['ok'] = mode != 'free'                         # the glide's or walk's own direction again
            r['why'] = '' if r['ok'] else 'no change'
        elif p['result'] == 'blocked':
            at = pos_at(trace, k['t'])
            n = nearest(T, at) if at else d['player']['tile']
            ahead = [n[0] + STEP[KEYDIR[k['key']]][0], n[1] + STEP[KEYDIR[k['key']]][1]]
            r['ok'] = not free(e, d['map'], ahead)
            r['why'] = '' if r['ok'] else 'blocked without a wall (%r ahead of %r)' % (ahead, n)
        else:
            r['why'] = p['result']
    return out


def test_walk_mash_reaction(e):
    """All four keys mashed (15 presses/s, random order, overlapping, real keys in one wtype process) in every mode,
    three bursts of 2 s in the open middle of the lager: every press acts at once (a new transition, a jump in snap;
    in grid a right angle waits for the next anchor as before), on_key_down -> the render that draws it: median <=
    20 ms, max <= 35 ms; no press lost; after the last release the figure stops within a short way (no queue)."""
    rnd = random.Random(20261110)
    T = tile_size(e, 'lager')
    lines = []
    for mode in MODES:
        start(e, 'lager', (11, 26), mode)
        k = Keys(e)
        res = []
        for burst in range(3):
            e.clankshire('debug:tp:11,26')
            resting(e)
            ev = mash_events(rnd, 30, 15)
            t_send = k.run(ev)
            d = resting(e, 10)
            a = analyse(e, d, t_send - 50, mode)
            n_down = sum(1 for x in ev if x[1] == 'P')
            assert len(a) == n_down, '%s burst %d: %d presses sent, %d seen in the mod' % (mode, burst, n_down, len(a))
            bad = [x for x in a if not x['ok']]
            assert not bad, '%s burst %d: %r' % (mode, burst, bad)
            ups = [x['t'] for x in d['input']['presses'] if x['kind'] == 'up' and x['via'] == 'key' and x['t'] >= t_send - 50]
            at = pos_at(d['player']['trace'], max(ups))
            gone = math.hypot(d['player']['pos'][0] - at[0], d['player']['pos'][1] - at[1]) / T
            assert gone <= 2.25, '%s burst %d: %.2f tiles after the last release (a queue)' % (mode, burst, gone)
            if mode == 'free':                       # third G2 user test: it stands where it is drawn
                d = whole_camera(e)
                check_stop(d, max(ups), '%s burst %d' % (mode, burst))
                # check_stop proves it stands where it was drawn (no pull back); the way from the key-up to the first
                # render after it depends on frame timing under load (6.8 px seen once at 144 px/s = one late frame)
                assert gone * T <= 12.0, '%s burst %d: %.2f px from the release point' % (mode, burst, gone * T)
            assert rested_ok(e, d, mode), d['player']
            res += a
        ms = [x['ms'] for x in res if x['ms'] is not None]
        kinds = {}
        for x in res:
            kinds[x['result']] = kinds.get(x['result'], 0) + 1
        lines.append('%s: %s; %s' % (mode, stats(ms), ', '.join('%s %d' % kv for kv in sorted(kinds.items()))))
        print('      %s' % lines[-1])
        assert ms and statistics.median(ms) <= 20 and max(ms) <= 35, '%s: %s' % (mode, stats(ms))
        if mode != 'grid':
            assert kinds.get('pending', 0) == 0, kinds
        no_errors(e, e.dump())
