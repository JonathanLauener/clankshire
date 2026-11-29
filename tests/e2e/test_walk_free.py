"""G2 rework 3, third user test of the movement mode free (player.js, pure/freemove.js; Spec 02 §6).

User: "Why does the settling have to happen at the nearest tile? Frei feels the best right now but I hate the
snapping. I do not want tile based movement only tile based collision. Wall behaviour can stay how it is in Frei. I
want the character to be completely free. Even if that means giving up the resting position. (or maybe, after 5
seconds you very slowly start drifting into the closest tile over around 10 seconds and then start sitting)"

  1. Letting go: the figure stays where it is drawn (G2 review: the stop is decided in the first render after the
     key-up from the drawn figure; never drawn back along the way, figure or camera, at most 2 px forward, whole
     pixels), camera and figure drawn on whole pixels at rest, nothing moves until the drift; with real keys (walking
     and running, straight and diagonal) and after a diagonal let go one key after the other no transition creeps on.
  2. Drift (client.json free_drift_after_s / free_drift_s, shortened here): one linear leg onto the nearest free
     anchor, slot idle, the camera in lockstep; then the figure sits; behind the pause menu the same.
  3. A press stops the drift at once from where the figure is (command keys; real keys in their own test, only with
     the test window active); Shift stops it without walking.
  4. Drift off (0): no move, the figure sits after sit_after_s where it stands.
  5. From a free position: E's target (a figure in front by drawing pixels, near within 1.5 tiles), the HUD hint,
     E into the tent door (walks in, arrives on the spawn without fly-in), walking into a door, E into the testfeld's
     side door from the upper half of the tile beside it, debug:tp.
  6. positions.json keeps the free position exactly over a restart of the app (last test: restarts the app); an old
     file with a tile still loads onto that tile.
Times come from the mod (input.presses, player.trace with the render that drew each leg first).
"""
import importlib.util
import math
import os
import time

_spec = importlib.util.spec_from_file_location(
    'e2e_walk_modes_helpers', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_walk_modes.py'))
_M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_M)

anchor, tile_size, resting, no_errors, legs, pos_at, nearest, mp = (
    _M.anchor, _M.tile_size, _M.resting, _M.no_errors, _M.legs, _M.pos_at, _M.nearest, _M.mp)
rest_free, on_anchor, free, check_arrival, first_drawn, Keys, check_stop = (
    _M.rest_free, _M.on_anchor, _M.free, _M.check_arrival, _M.first_drawn, _M.Keys, _M.check_stop)
TENT = _M.TENT
REACT_MS = 35


def start_free(e, map_id, tile, **client):
    c = dict({'format': 1, 'movement': 'free'}, **client)
    e.fresh(map_id, client=c)
    e.clankshire('debug:tp:%d,%d' % tuple(tile))
    d = resting(e)
    assert d['player']['tile'] == list(tile) and d['player']['movement'] == 'free', d['player']
    return d


def walk_off(e, keys=('d', 's'), hold=0.37):
    """Holds keys (commands) and lets go: the figure rests off the grid. -> (dump at rest, release time, release
    position from the trace)"""
    for k in keys:
        e.clankshire('key:down:' + k)
    time.sleep(hold)
    for k in keys:
        e.clankshire('key:up:' + k)
    d = resting(e)
    ups = [x['t'] for x in d['input']['presses'] if x['kind'] == 'up' and x['key'] == keys[-1] and x['via'] == 'command']
    return d, ups[-1], pos_at(d['player']['trace'], ups[-1])


def whole(v):
    return v is not None and all(abs(x - round(x)) < 1e-9 for x in v)


def wait_whole_camera(e):
    return e.wait(lambda: (lambda x: x if whole(x['camera']) and whole(x['camera_seg']['drawn']) and not x['player']['moving'] else None)(e.dump()),
                  6, interval=0.1, what='camera on whole pixels at rest')


def arrival_on_line(e, d, map_id, spawn, t_change, label, axis):
    """Like test_walk_modes.check_arrival, for a key held along `axis` (0: x) through the door: the first render on
    the new map draws figure and camera on the spawn with duration 0; later renders stay on the line through the
    spawn along that axis (no fly-in from the side)."""
    T = tile_size(e, map_id)
    sp = anchor(T, spawn)
    dr = first_drawn(d, map_id, t_change)
    assert dr, '%s: nothing drawn on %s' % (label, map_id)
    f = dr[0]
    cam = _M.expected_camera(e, d, map_id, sp)
    assert abs(f['x'] - sp[0]) < 0.01 and abs(f['y'] - sp[1]) < 0.01 and f['jump'] and f['dur'] == 0, (label, f, sp)
    assert f['cam'] and abs(f['cam'][0] - cam[0]) < 0.01 and abs(f['cam'][1] - cam[1]) < 0.01, (label, f['cam'], cam)
    o = 1 - axis
    for x in dr[1:]:
        v = [x['x'], x['y']]
        assert abs(v[o] - sp[o]) < 0.6 and abs(x['from'][o] - sp[o]) < 0.6, '%s: drawn off the way: %r' % (label, x)
    return f


def wait_drift(e, timeout):
    return e.wait(lambda: (lambda x: x if x['player']['leg'] and x['player']['leg']['kind'] == 'drift' else None)(e.dump()),
                  timeout, interval=0.05, what='drift')


# ---- 1. letting go -------------------------------------------------------------------------------
def test_walk_free_rest_stays(e):
    """Let go in free mode: the figure stays where it is drawn (check_stop: never drawn back, at most 2 px forward of
    the drawn point, whole pixels, the tile under the foot point), figure and camera are drawn on whole pixels, and
    nothing moves until the drift (here after 9 s)."""
    start_free(e, 'lager', (10, 12), free_drift_after_s=9, free_drift_s=10)
    T = tile_size(e, 'lager')
    out = []
    for keys, hold in ((('d', 's'), 0.37), (('a',), 0.29), (('w', 'a'), 0.41)):
        d, t_up, at = walk_off(e, keys, hold)
        p = d['player']
        after = [x for x in legs(d) if x['t0'] >= t_up - 1]
        d = wait_whole_camera(e)
        lat, fwd, bf, bc = check_stop(d, t_up, '+'.join(keys))
        out.append('%s %.2f px vor (Render %d ms nach dem Loslassen)' % ('+'.join(keys), fwd, lat))
        # Near the release point: what GPUI drew meanwhile (a frame) plus the forward pixels.
        assert math.hypot(p['pos'][0] - at[0], p['pos'][1] - at[1]) <= 6, (keys, at, p['pos'])
        assert rest_free(e, d), p
        assert not [x for x in after if x['kind'] != 'rest'], legs(d)[-3:]
    # At rest the camera stands on whole pixels; a target moved by a thousandth of a pixel against GPUI's
    # "reversing" (camera.js) gives way to the whole value when its transition ends (camera_seg.wake, at most the
    # rest of the cut leg's duration).
    d = e.wait(lambda: (lambda x: x if whole(x['camera']) and whole(x['camera_seg']['drawn']) else None)(e.dump()), 6,
               interval=0.1, what='camera on whole pixels at rest')
    rest = d['player']['pos']
    assert d['camera_seg']['phase'] in ('rest', 'jump') and not d['player']['moving'], (d['camera'], d['camera_seg'])
    last = d['player']['drawn'][-1]
    assert abs(last['x'] - rest[0]) < 0.01 and abs(last['y'] - rest[1]) < 0.01, (last, rest)
    n = d['player']['legs']
    assert d['player']['drift']['at'] is not None, d['player']['drift']
    left = d['player']['drift']['at'] - d['t']
    time.sleep(max(0, min(2.2, left / 1000 - 0.3)))  # quiet, before the drift: nothing moves
    d2 = e.dump()
    assert d2['player']['pos'] == rest and d2['player']['legs'] == n and not d2['player']['moving'], d2['player']
    print('      Loslassen: Ruheplatz zur gezeichneten Stelle %s; Kamera %r, Figur gezeichnet bei %r' % (
        ', '.join(out), d['camera'], [last['x'], last['y']]))
    no_errors(e, d2)



KD = {'d': (1, 0), 'a': (-1, 0), 's': (0, 1), 'w': (0, -1)}


def room(e, map_id, keyset, n):
    """A tile from which the way of keyset stays free for n tiles (and one tile to either side), the nearest to the
    middle of the map (where the camera follows)."""
    m = mp(e, map_id)
    v = (sum(KD[k][0] for k in keyset), sum(KD[k][1] for k in keyset))
    W, H = m['size']
    cands = sorted(((x, y) for y in range(2, H - 2) for x in range(2, W - 2)),
                   key=lambda t: abs(t[0] - W / 2) + abs(t[1] - H / 2))
    for x, y in cands:
        if all(free(e, map_id, (x + v[0] * i + a, y + v[1] * i + b)) for i in range(n + 1) for a in (-1, 0, 1) for b in (-1, 0, 1)):
            return (x, y)
    raise AssertionError('no room for %r on %s' % (keyset, map_id))


def test_walk_free_stop_real_keys(e):
    """Real keys (only with the test window active), walking and running with Shift, straight and diagonal: the
    figure and the camera are never drawn back after the key-up (G2 review: up to 4.5 px with the stop decided at the
    key-up), the rest lies at most 2 px forward of where the first render after the key-up drew the figure."""
    start_free(e, 'lager', (20, 15), free_drift_after_s=0, sit_after_s=0)
    k = Keys(e)
    res = {False: [], True: []}
    for run in (False, True):
        for i, keyset in enumerate((('d',), ('a',), ('s',), ('w',), ('d', 's'), ('a', 'w'))):
            e.clankshire('debug:tp:%d,%d' % room(e, 'lager', keyset, 5))
            resting(e)
            time.sleep(0.25)
            hold = 270 + 37 * i
            ev = [(0, 'P', 'shift')] if run else []
            for key in keyset:
                ev += [(20, 'P', key), (20 + hold, 'p', key)]
            if run:
                ev += [(40 + hold, 'p', 'shift')]
            t_send = k.run(ev)
            resting(e)
            d = wait_whole_camera(e)
            ups = [x['t'] for x in d['input']['presses'] if x['kind'] == 'up' and x['via'] == 'key' and x['key'] in keyset
                   and x['t'] >= t_send - 50]
            assert ups, d['input']['presses'][-4:]
            label = '%s %s' % ('rennen' if run else 'gehen', '+'.join(keyset))
            lat, fwd, bf, bc = check_stop(d, max(ups), label)
            res[run].append((label, lat, fwd, bf, bc))
            assert d['player']['blocked_entered'] == [], d['player']['blocked_entered']
    for run in (False, True):
        r = res[run]
        print('      %s: Render nach dem Loslassen %s ms; Ruheplatz vor der gezeichneten Stelle bis %.2f px; zurückgezogen '
              'Figur %.2f px, Kamera %.2f px' % ('rennen' if run else 'gehen', [x[1] for x in r], max(x[2] for x in r),
                                                   max(x[3] for x in r), max(x[4] for x in r)))
    no_errors(e, e.dump())


def test_walk_free_stop_no_creep(e):
    """A diagonal let go one key after the other (real keys, the second 8-40 ms later): after the stop no transition
    of the camera or the figure runs on (G2 review: the camera crept on for about 2 s and the map moved 1 device
    pixel late); 0.2 s and 2.5 s after the stop camera and figure stand on the same whole pixels."""
    start_free(e, 'lager', (20, 15), free_drift_after_s=0, sit_after_s=0)
    k = Keys(e)
    lines = []
    for a, b, hold, gap in (('d', 's', 300, 20), ('s', 'd', 320, 15), ('d', 's', 340, 40), ('a', 's', 300, 8)):
        e.clankshire('debug:tp:%d,%d' % room(e, 'lager', (a, b), 4))
        resting(e)
        time.sleep(0.4)
        t_send = k.run([(0, 'P', a), (0, 'P', b), (hold, 'p', a), (hold + gap, 'p', b)])
        d = resting(e)
        t_up = max(x['t'] for x in d['input']['presses'] if x['kind'] == 'up' and x['via'] == 'key' and x['t'] >= t_send - 50)
        time.sleep(max(0, 0.2 - (time.time() * 1000 - t_up) / 1000))
        d1 = e.dump()
        time.sleep(2.3)
        d2 = e.dump()
        label = '%s dann %s nach %d ms' % (a, b, gap)
        # camera: declared whole and unchanged; drawn (the value of the last render, a give-way of 0.002 px may
        # just have started there) within 0.01 px of it
        c1, c2 = d1['camera_seg']['drawn'], d2['camera_seg']['drawn']
        assert whole(d1['camera']) and d1['camera'] == d2['camera'], (label, d1['camera'], d2['camera'])
        assert all(abs(c[i] - d1['camera'][i]) <= 0.01 for c in (c1, c2) for i in (0, 1)), (label, c1, c2, d1['camera'])
        assert d1['player']['pos'] == d2['player']['pos'] and whole(d2['player']['pos']), (label, d1['player']['pos'], d2['player']['pos'])
        for x in (d1, d2):
            for who, end in (('Kamera', x['camera_seg']['moving_until']), ('Figur', x['player']['moving_until'])):
                assert end is None or end <= t_up + 150, '%s: %s moves until %d ms after the key-up' % (label, who, end - t_up)
        lines.append('%s: Kamera %r' % (label, c2))
    print('      ' + '; '.join(lines))
    no_errors(e, e.dump())


# ---- 2. the drift --------------------------------------------------------------------------------
def test_walk_free_drift_then_sit(e):
    """After free_drift_after_s without input one linear leg of free_drift_s onto the nearest free anchor, slot idle,
    the camera on the same leg; at its end the figure sits; nothing moves afterwards."""
    start_free(e, 'lager', (10, 12), free_drift_after_s=1, free_drift_s=2, sit_after_s=1)
    T = tile_size(e, 'lager')
    d0, t_up, at = walk_off(e)
    rest = d0['player']['pos']
    quiet = d0['player']['quiet_since']
    d = wait_drift(e, 2.5)
    leg = [x for x in legs(d) if x['kind'] == 'drift'][-1]
    want = nearest(T, rest)
    print('      Hingleiten: Start %d ms nach der Ruhe, Dauer %d ms, %r -> %r (Kachel %r)' % (
        leg['t0'] - quiet, leg['dur'], rest, leg['to'], want))
    assert 1000 - 1 <= leg['t0'] - quiet <= 1600, (leg['t0'], quiet)
    assert abs(leg['dur'] - 2000) < 1 and leg['from'] == rest and leg['to'] == anchor(T, want), leg
    assert d['player']['anim'] == 'idle' and d['player']['slot'] == 'idle', (d['player']['anim'], d['player']['slot'])
    assert d['player']['sit_at'] is not None and abs(d['player']['sit_at'] - (leg['t0'] + leg['dur'])) < 2, d['player']['sit_at']
    time.sleep(0.15)
    d = e.dump()
    cs = d['camera_seg']
    assert cs['leg'] == leg['id'], cs                # the camera follows the drift leg (lockstep)
    d = e.wait(lambda: (lambda x: x if x['player']['anim'] == 'sit' else None)(e.dump()), 3.0, interval=0.05,
               what='sitting after the drift')
    p = d['player']
    assert not p['moving'] and on_anchor(e, d) and p['tile'] == want and p['slot'] in ('sit', 'idle'), p
    assert d['t'] - (leg['t0'] + leg['dur']) <= 700, 'sat %d ms after the drift' % (d['t'] - (leg['t0'] + leg['dur']))
    n = p['legs']
    time.sleep(1.5)
    d2 = e.dump()
    assert d2['player']['legs'] == n and d2['player']['pos'] == p['pos'] and d2['player']['anim'] == 'sit', d2['player']
    assert whole(d2['camera']), d2['camera']
    no_errors(e, d2)


def test_walk_free_drift_behind_panel(e):
    """Behind the pause menu the world goes on (G2 review: the figure never sat there): the drift comes after
    free_drift_after_s and the figure sits at its end; sit_at never lies in the past while it stands."""
    start_free(e, 'lager', (10, 12), free_drift_after_s=1, free_drift_s=1, sit_after_s=1)
    d0, _, _ = walk_off(e)
    assert not on_anchor(e, d0), d0['player']['pos']
    e.clankshire('debug:open:pause')
    seen = []

    def sat():
        x = e.dump()
        p = x['player']
        assert x['panel'] and x['panel']['id'] == 'pause', x['panel']
        if p['anim'] != 'sit' and p['sit_at'] is not None:
            seen.append(p['sit_at'] - x['t'])
            assert p['sit_at'] >= x['t'] - 700, 'sit_at %d ms in the past' % (x['t'] - p['sit_at'])
        return x if p['anim'] == 'sit' else None
    d = e.wait(sat, 5, interval=0.1, what='sitting behind the pause menu')
    assert [x for x in legs(d) if x['kind'] == 'drift'] and on_anchor(e, d), (legs(d)[-2:], d['player']['pos'])
    e.clankshire('debug:close')
    print('      hinter dem Pausenmenü: geglitten und gesetzt, sit_at vorher %s ms voraus' % [round(v) for v in seen[:4]])
    no_errors(e, e.dump())


# ---- 3. a press stops the drift ------------------------------------------------------------------
def test_walk_free_drift_stop(e):
    """During the drift a walking key starts its leg in the turn of the press from where the figure is (the drift is
    cut there), drawn in the next render; Shift and E stop it where it is without walking."""
    start_free(e, 'lager', (10, 12), free_drift_after_s=1, free_drift_s=4, sit_after_s=20)
    T = tile_size(e, 'lager')
    lines = []
    for key in ('a', 'shift', 'e'):
        e.clankshire('debug:tp:10,12')
        resting(e)
        walk_off(e)
        wait_drift(e, 2.5)
        time.sleep(0.8)
        e.clankshire('key:down:' + key)
        d = e.dump()
        kd = [x for x in d['input']['presses'] if x['kind'] == 'down' and x['key'] == key and x['via'] == 'command'][-1]['t']
        drift = [x for x in legs(d) if x['kind'] == 'drift'][-1]
        assert drift['cut'] is not None and abs(drift['cut'] - kd) <= 2, (key, drift, kd)
        at = pos_at([x for x in d['player']['trace'] if x['t0'] < kd - 0.5], kd)
        if key == 'a':
            new = [x for x in legs(d) if x['t0'] >= kd - 1 and x['kind'] != 'rest'][0]
            assert new['kind'] == 'move' and new['t0'] - kd <= 1, new
            assert math.hypot(new['from'][0] - at[0], new['from'][1] - at[1]) <= 0.6, (new['from'], at)
            d = e.wait(lambda: (lambda x: x if [y for y in x['player']['trace'] if y['id'] == new['id'] and y['drawn']] else None)(e.dump()),
                       1.0, interval=0.02, what='leg drawn')
            drawn = [y for y in d['player']['trace'] if y['id'] == new['id']][0]['drawn']
            lines.append('a: Wegstück ab %r, gezeichnet nach %d ms' % ([round(v, 1) for v in new['from']], drawn - kd))
            assert drawn - kd <= REACT_MS, drawn - kd
        e.clankshire('key:up:' + key)
        d = resting(e)
        if key != 'a':
            p = d['player']['pos']
            # where it was: the next whole pixel forward along the drift's way (never back), the nearest across
            way = [drift['to'][0] - drift['from'][0], drift['to'][1] - drift['from'][1]]
            for c in (0, 1):
                if abs(way[c]) > 1e-6:
                    v = (p[c] - at[c]) * (1 if way[c] > 0 else -1)
                    assert -0.05 <= v <= 1.05, (key, p, at, way)
                else:
                    assert abs(p[c] - at[c]) <= 0.55, (key, p, at, way)
            assert rest_free(e, d), (key, d['player'])
            lines.append('%s: steht bei %r (Gleiten bei %r)' % (key, p, [round(v, 1) for v in at]))
        assert d['player']['anim'] != 'sit', d['player']
    print('      ' + '; '.join(lines))
    no_errors(e, e.dump())


def test_walk_free_drift_stop_real_key(e):
    """A real key during the drift (only with the test window active): on_key_down -> the leg from where the figure
    is, drawn within 35 ms."""
    start_free(e, 'lager', (10, 12), free_drift_after_s=1, free_drift_s=4, sit_after_s=20)
    k = Keys(e)
    res = []
    for i in range(3):
        e.clankshire('debug:tp:10,12')
        resting(e)
        walk_off(e)
        wait_drift(e, 2.5)
        time.sleep(0.5)
        t_send = k.run([(0, 'P', 'a'), (120, 'p', 'a')])
        d = resting(e)
        kd = [x for x in d['input']['presses'] if x['kind'] == 'down' and x['key'] == 'a' and x['via'] == 'key'
              and x['t'] >= t_send - 50][0]['t']
        drift = [x for x in legs(d) if x['kind'] == 'drift'][-1]
        new = [x for x in legs(d) if x['t0'] >= kd - 1 and x['kind'] == 'move'][0]
        assert drift['cut'] is not None and abs(drift['cut'] - kd) <= 2 and new['t0'] - kd <= 1, (drift, new, kd)
        at = pos_at([x for x in d['player']['trace'] if x['t0'] < kd - 0.5], kd)
        assert math.hypot(new['from'][0] - at[0], new['from'][1] - at[1]) <= 0.6, (new['from'], at)
        res.append(new['drawn'] - kd)
    print('      echte Taste im Gleiten: gezeichnet nach %s ms' % res)
    assert max(res) <= REACT_MS, res
    no_errors(e, e.dump())


# ---- 4. drift off --------------------------------------------------------------------------------
def test_walk_free_drift_off_sits_free(e):
    """free_drift_after_s 0: the figure never moves after letting go and sits after sit_after_s where it stands."""
    start_free(e, 'lager', (10, 12), free_drift_after_s=0, sit_after_s=1)
    d, t_up, at = walk_off(e)
    rest = d['player']['pos']
    assert d['player']['drift']['at'] is None and d['player']['drift']['after_s'] == 0, d['player']['drift']
    d = e.wait(lambda: (lambda x: x if x['player']['anim'] == 'sit' else None)(e.dump()), 2.5, interval=0.05,
               what='sitting at the free place')
    time.sleep(0.6)
    d = e.dump()
    assert d['player']['pos'] == rest and d['player']['anim'] == 'sit' and not d['player']['moving'], d['player']
    assert not [x for x in legs(d) if x['kind'] == 'drift'], legs(d)[-3:]
    assert not on_anchor(e, d) or rest == anchor(tile_size(e, 'lager'), d['player']['tile']), d['player']
    print('      Hingleiten aus: sitzt bei %r (Kachel %r)' % (rest, d['player']['tile']))
    no_errors(e, d)


def test_walk_free_pause_rest_toggle(e):
    """Pause menu "Ruheplatz: zur Kachel / frei": E/Enter and left/right toggle client.json free_drift_after_s
    between the default and 0, saved at once and in force at once (frei: no drift after letting go)."""
    start_free(e, 'lager', (10, 12), free_drift_after_s=1, free_drift_s=2, sit_after_s=0)
    _M.tap(e, 'escape')
    for _ in range(2):
        _M.tap(e, 's')
    p = e.dump()['panel']
    assert p['id'] == 'pause' and p['item'] == 'rest' and p['rest'] == 'tile', p
    seen = []
    for key in ('enter', 'right', 'left'):
        _M.tap(e, key)
        seen.append(e.dump()['panel']['rest'])
    assert seen == ['free', 'tile', 'free'], seen
    saved = e.wait(lambda: (lambda c: c if c and c.get('free_drift_after_s') == 0 else None)(
        e.read_json(e.state_path('client.json'))), 2, what='client.json free_drift_after_s 0')
    assert saved.get('movement') == 'free', saved
    _M.tap(e, 'escape')
    d = e.dump()
    assert d['panel'] is None and d['player']['drift']['after_s'] == 0, (d['panel'], d['player']['drift'])
    d, _, _ = walk_off(e)
    rest = d['player']['pos']
    time.sleep(1.8)
    d = e.dump()
    assert d['player']['pos'] == rest and not [x for x in legs(d) if x['kind'] == 'drift'], d['player']
    print('      Pausenmenü Ruheplatz: %s, gespeichert free_drift_after_s %r' % (' -> '.join(seen), saved['free_drift_after_s']))
    no_errors(e, d)


# ---- 5. E, doors and teleports from a free position ----------------------------------------------
def free_row(e, map_id, n, y_from=8):
    """A tile [x, y] with n free tiles to its right (and itself) and free tiles above and below: room for the test."""
    m = mp(e, map_id)
    for y in range(y_from, m['size'][1] - 2):
        for x in range(2, m['size'][0] - n - 2):
            if all(free(e, map_id, (x + i, y + j)) for i in range(-1, n + 1) for j in (-1, 0, 1)):
                return (x, y)
    raise AssertionError('no free room on %s' % map_id)


def test_walk_free_target_and_doors(e):
    """From a free position: a figure 27 px ahead (9 px beside) is E's target "front" with the HUD hint, facing
    away it is "near" (28 px <= 1.5 tiles), 60 px away nothing; E with the tent door in front walks in by the free
    rules and arrives on the spawn without fly-in; holding a key into the testfeld door from a free position the
    same; debug:tp from a free position stands on the tile's anchor."""
    start_free(e, 'lager', (10, 12), free_drift_after_s=0, sit_after_s=0)
    T = tile_size(e, 'lager')
    x, y = free_row(e, 'lager', 3)
    e.clankshire('debug:spawn:1:stand:%d,%d' % (x + 1, y))
    fa = anchor(T, (x + 1, y))
    px = [fa[0] - 27, fa[1] - 9]
    e.clankshire('debug:pos:%d,%d,lager,right' % tuple(px))
    d = resting(e)
    assert d['player']['pos'] == px and d['player']['tile'] == [px[0] // T, px[1] // T], d['player']
    tg = d['player']['target']
    assert tg and tg['kind'] == 'figure' and tg['where'] == 'front' and tg['at'] == [x + 1, y], tg
    assert d['player']['hints'] and d['player']['hints'][0]['kind'] == 'figure', d['player']['hints']
    e.clankshire('debug:pos:%d,%d,lager,left' % tuple(px))
    tg = e.dump()['player']['target']
    assert tg and tg['kind'] == 'figure' and tg['where'] == 'near', tg
    e.clankshire('debug:pos:%d,%d,lager,left' % (fa[0] - 60, fa[1]))
    d = e.dump()
    assert d['player']['target'] is None and d['player']['hints'] == [], (d['player']['target'], d['player']['hints'])
    e.clankshire('debug:spawn:0')
    # E into the tent door [22,28] from 6 px right of its line and 10 px above the anchor of the tile below.
    lager = mp(e, 'lager')
    door = [p for p in lager['portals'] if p.get('to') == TENT][0]
    sp_tent = mp(e, TENT)['spawns'][door.get('spawn') or 'default'][:2]
    below = anchor(T, (door['at'][0], door['at'][1] + 1))
    pd = [below[0] + 6, below[1] - 10]
    e.clankshire('debug:pos:%d,%d,lager,up' % tuple(pd))
    d = resting(e)
    tg = d['player']['target']
    assert tg and tg['kind'] == 'door' and tg['where'] == 'front' and tg['at'] == door['at'], tg
    t0 = d['t']
    e.clankshire('key:down:e')
    e.clankshire('key:up:e')
    d = e.wait(lambda: (lambda x: x if x['map'] == TENT and x['portal']['phase'] is None and not x['player']['moving'] else None)(e.dump()),
               4, interval=0.05, what='in the tent after E')
    auto = [x for x in legs(d) if x['t0'] >= t0 and x['auto']]
    assert auto and auto[0]['from'] == pd and auto[0]['to'][1] < pd[1], auto[:2]
    tp = [x for x in d['player']['trace'] if x['kind'] == 'jump' and x['map'] == TENT and x['t0'] >= t0]
    assert tp, d['player']['trace'][-3:]
    check_arrival(e, d, TENT, sp_tent, tp[-1]['t0'], 'E in die Tür')
    assert d['player']['pos'] == anchor(T, sp_tent), d['player']
    print('      E aus freier Stelle %r: %d Wegstück(e) %s, Ankunft auf %r' % (pd, len(auto), [x['kind'] for x in auto], sp_tent))
    # Walking into the testfeld door [16,10] from the left, 11 px above the anchor line, key held through the fade.
    start_free(e, 'testfeld', (14, 10), free_drift_after_s=0, sit_after_s=0)
    Tt = tile_size(e, 'testfeld')
    tf = mp(e, 'testfeld')
    tdoor = [p for p in tf['portals'] if p.get('kind') == 'door'][0]
    sp_haus = mp(e, tdoor['to'])['spawns'][tdoor.get('spawn') or 'default'][:2]
    ap = anchor(Tt, (tdoor['at'][0] - 1, tdoor['at'][1]))
    pw = [ap[0] - 5, ap[1] - 11]
    e.clankshire('debug:pos:%d,%d,testfeld,right' % tuple(pw))
    d0 = resting(e)
    assert d0['player']['pos'] == pw, d0['player']
    e.clankshire('key:down:d')
    d = e.wait(lambda: (lambda x: x if x['map'] == tdoor['to'] else None)(e.dump()), 4, interval=0.02, what='in the house')
    time.sleep(0.3)
    e.clankshire('key:up:d')
    d = resting(e)
    tp = [x for x in d['player']['trace'] if x['kind'] == 'jump' and x['map'] == tdoor['to'] and x['t0'] >= d0['t']]
    assert tp, d['player']['trace'][-3:]
    arrival_on_line(e, d, tdoor['to'], sp_haus, tp[-1]['t0'], 'Tür testfeld', 0)
    assert d['player']['blocked_entered'] == [], d['player']['blocked_entered']
    # E into the same side door from the upper half of the tile beside it (G2 review: the HUD showed the door, E
    # stood at the wall): the corner correction slides onto the door's line, then in.
    start_free(e, 'testfeld', (14, 10), free_drift_after_s=0, sit_after_s=0)
    pu = [ap[0] - 3, tdoor['at'][1] * Tt + 4]
    e.clankshire('debug:pos:%d,%d,testfeld,right' % tuple(pu))
    d0 = resting(e)
    tg = d0['player']['target']
    assert d0['player']['tile'] == [tdoor['at'][0] - 1, tdoor['at'][1]] and tg and tg['kind'] == 'door' and tg['where'] == 'front', (d0['player']['pos'], tg)
    assert d0['player']['hints'] and d0['player']['hints'][0]['kind'] == 'door', d0['player']['hints']
    e.clankshire('key:down:e')
    e.clankshire('key:up:e')
    d = e.wait(lambda: (lambda x: x if x['map'] == tdoor['to'] and x['portal']['phase'] is None and not x['player']['moving'] else None)(e.dump()),
               4, interval=0.05, what='in the house after E from the upper half')
    kinds = [x['kind'] for x in legs(d) if x['t0'] >= d0['t'] and x['auto']]
    assert 'nudge' in kinds and d['player']['blocked_entered'] == [], (kinds, d['player']['blocked_entered'])
    print('      E aus der oberen Hälfte neben der Seitentür %r: %s' % (pu, kinds))
    # debug:tp from a free position: the anchor of the tile, drawn there first.
    e.clankshire('debug:pos:%d,%d,testfeld,down' % tuple(pw))
    resting(e)
    e.clankshire('debug:tp:10,4')
    d = resting(e)
    assert d['player']['pos'] == anchor(Tt, (10, 4)) and d['player']['tile'] == [10, 4], d['player']
    no_errors(e, d)


# ---- 6. positions.json over a restart (last: restarts the app) ------------------------------------
def test_walk_free_position_restart(e):
    """The free position is saved ([x, y, dir, px, py]) and comes back exactly after an app restart (close() saves);
    an old file with [x, y, dir] loads onto that tile's anchor. Restarts the app: last test of this file."""
    d, _ = e.fresh('lager', client={'format': 1, 'movement': 'free', 'free_drift_after_s': 0, 'sit_after_s': 0},
                   positions={'format': 1, 'last': 'lager', 'maps': {'lager': [12, 14, 'left']}})
    T = tile_size(e, 'lager')
    assert d['player']['pos'] == anchor(T, (12, 14)) and d['player']['dir'] == 'left', d['player']
    e.clankshire('debug:tp:10,12')
    resting(e)
    d, _, _ = walk_off(e, ('d', 's'), 0.33)
    pos, tile, pdir = d['player']['pos'], d['player']['tile'], d['player']['dir']
    saved = e.wait(lambda: (lambda c: c if c and c.get('maps', {}).get('lager', [None] * 5)[3:5] == pos else None)(
        e.read_json(e.state_path('positions.json'))), 2, what='positions.json with the free position')
    assert saved['maps']['lager'] == [tile[0], tile[1], pdir, pos[0], pos[1]], saved
    e.dev('stop')
    e.start()
    d = e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.5)), 10,
               interval=0.05, what='first ready dump after the restart')
    p = d['player']
    print('      Neustart: vorher %r %s, nachher %r %s' % (pos, tile, p['pos'], p['tile']))
    assert d['map'] == 'lager' and p['pos'] == pos and p['tile'] == tile and p['dir'] == pdir, (d['map'], p)
    no_errors(e, d)
