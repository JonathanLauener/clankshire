"""G2 rework of A4: responsive walking and sitting (user test: "If I spam my movement buttons real fast, it does not
react instantly ... I would like it to animate when I stand still for like 10 seconds like sit on the ground").

Goals (Spec 02 §6/§10, player.js):
  1. A press from rest starts the walk in the next frame: on_key_down in the mod -> the render that starts the
     transition, median <= 20 ms, max <= 35 ms (20 real presses).
  2. No queue: 10 presses per second for 2 s in one direction; after the last release the figure walks at most to
     the next tile anchor and one tile on (exactly one tile beyond the anchor ahead of the last press), never a
     queue of taps. Slower taps each walk exactly one tile (no press lost).
  3. The way back turns at once (<= 20 ms to the new transition, back to the tile it came from); a right angle at the
     next anchor, only the newest one is kept; quick zigzag taps: the effect of every press is checked (effects():
     its leg, or walking on past the next anchor, or the turn there), a press is only allowed to go without effect
     when a newer press came before its anchor (Spec 02 §6 "Zuletzt gedrückte Richtung gewinnt"); a press that lands
     at the end of a leg is never lost; Shift while tapping fast takes effect at the next anchor (review a4r).
  5. Sitting after client.json "sit_after_s" (default 10) without input; every walking key walks at once; the sit
     slot plays the frames of the content (a timer only if it has more than one).
Every leg is continuous with the one before (no jump) and the figure always ends on a tile anchor. The exact
decisions for timings real keys hit only by chance are pinned in walk_logic.test.mjs (test_walk_logic.py).

Every test runs in the movement mode grid (client.json "movement"; test_walk_modes.py covers the other modes).
Real keys (wtype) only while the test window is active (Spec 02 §12): checked before every press, otherwise the test
is skipped. Times come from the mod itself: input.presses (every key event with its time) and player.trace (the
legs with the time of the render that drew them first, leg.drawn from camera.js).
"""
import json
import math
import statistics
import subprocess
import time

WALK_TPS = 4.5
RUN_TPS = 8
EPS = 1e-6
LATE_MS = 40          # an end job runs at most this much after the end of its leg (the scheduler's timer)
SAME_MS = 2           # a press and the leg it starts (the clock may tick between logging the key and the leg)
OPP = {'up': 'down', 'down': 'up', 'left': 'right', 'right': 'left'}
AXIS = {'right': (0, 1), 'left': (0, -1), 'down': (1, 1), 'up': (1, -1)}     # axis, sign


# ---- helpers -------------------------------------------------------------------------------------
def tile_size(e, map_id):
    return e.manifest()['maps'][map_id]['tile']


def anchor(T, t):
    return [t[0] * T + T // 2, t[1] * T + T - 1]


def on_anchor(e, d):
    p = d['player']
    return [round(v, 3) for v in p['pos']] == anchor(tile_size(e, p['map']), p['tile'])


def index(T, p, axis):
    """Fractional tile index of a drawing-pixel position (anchors are whole numbers), as player.js index()."""
    off = T // 2 if axis == 0 else T - 1
    return (p[axis] - off) / T


def free(e, map_id, t):
    r = e.tile_rows(e.manifest()['maps'][map_id])        # tile grid from the collision cells (W1)
    x, y = t
    return 0 <= y < len(r) and 0 <= x < len(r[y]) and r[y][x] == '.'


def resting(e, timeout=8.0):
    return e.wait(lambda: (lambda d: d if not d['player']['moving'] and not d['input']['held'] else None)(e.dump()),
                  timeout, interval=0.05, what='player at rest')


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def legdir(leg):
    dx, dy = leg['to'][0] - leg['from'][0], leg['to'][1] - leg['from'][1]
    if dx == 0 and dy == 0:
        return None
    if abs(dy) >= abs(dx):
        return 'down' if dy > 0 else 'up'
    return 'right' if dx > 0 else 'left'


def pos_at(trace, t):
    """Position at time t from the leg trace (the newest leg started at or before t)."""
    cur = None
    for leg in trace:
        if leg['t0'] <= t:
            cur = leg
    if cur is None:
        return None
    k = 1.0 if cur['dur'] <= 0 else max(0.0, min(1.0, (t - cur['t0']) / cur['dur']))
    return [cur['from'][i] + (cur['to'][i] - cur['from'][i]) * k for i in range(2)]


def leg_at(trace, t):
    """The leg running at time t (started before t and not yet over), or None."""
    cur = None
    for leg in trace:
        if leg['t0'] < t:
            cur = leg
    return cur if cur and cur['t0'] + cur['dur'] > t else None


def continuous(trace):
    """No jump: every leg starts where the figure was at that moment (the leg or teleport before it); only a
    teleport (debug:tp, a door) may jump."""
    for a, b in zip(trace, trace[1:]):
        if b['why'] == 'teleport':
            continue
        p = pos_at([a], b['t0'])
        assert abs(p[0] - b['from'][0]) < 0.6 and abs(p[1] - b['from'][1]) < 0.6, \
            'jump between leg %d and %d: %r -> %r' % (a['id'], b['id'], p, b['from'])


def presses(d, since, kind='down', key=None, via='key'):
    return [x for x in d['input']['presses'] if x['kind'] == kind and x['t'] >= since and x['via'] == via
            and (key is None or x['key'] == key)]


def reaction(d, t_key, want):
    """Time from a press to the render that first draws a leg in direction `want` started at or after the press, or
    None if no such leg came. Only for presses that change the direction (a press in the walking direction has no
    leg of its own to see: effects() checks what it did)."""
    for leg in d['player']['trace']:
        if leg['t0'] >= t_key - 1 and legdir(leg) == want and leg['drawn']:    # a leg replaced before any render
            return leg['drawn'] - t_key                                         # was never seen: the next one
    return None


def story(d, since):
    """Keys and legs since `since` (ms relative to the first key) for an assertion message."""
    ks = [x for x in d['input']['presses'] if x['t'] >= since]
    t0 = ks[0]['t'] if ks else since
    out = ['%s %s %d' % (x['kind'], x['key'], x['t'] - t0) for x in ks]
    out += ['leg %s %s %d drawn %s %s %r %d' % (x['id'], x['why'], x['t0'] - t0, x['drawn'] and x['drawn'] - t0,
                                               legdir(x), x['tile'], x['dur'])
            for x in d['player']['trace'] if x['t0'] >= t0 - 1]
    return '; '.join(out)


def stats(v):
    v = [x for x in v if x is not None]
    return 'n=%d Median %.1f ms, Max %.1f ms, Min %.1f ms' % (len(v), statistics.median(v), max(v), min(v)) if v else 'n=0'


KEYDIR = {'d': 'right', 'a': 'left', 's': 'down', 'w': 'up'}


def step(t, dirn, n=1):
    axis, s = AXIS[dirn]
    r = [t[0], t[1]]
    r[axis] += s * n
    return r


def legs_of(d):
    return [x for x in d['player']['trace'] if x['id'] is not None]


def reach_time(T, L, t, dirn, at):
    """When the figure, moving in dirn, reaches tile index `at` on that axis at or after t (None: never)."""
    axis, s = AXIS[dirn]
    for i, l in enumerate(L):
        end = min(l['t0'] + l['dur'], L[i + 1]['t0'] if i + 1 < len(L) else float('inf'))
        if end < t or legdir(l) != dirn:
            continue
        a = index(T, pos_at([l], max(t, l['t0'])), axis)
        b = index(T, pos_at([l], end), axis)
        if (a - at) * s >= -EPS:
            return max(t, l['t0'])
        if (b - at) * s >= -EPS:
            fa, fb = index(T, l['from'], axis), index(T, l['to'], axis)
            return l['t0'] + (at - fa) / (fb - fa) * l['dur']
    return None


def first_leg(L, t_from, t_to):
    ls = [l for l in L if t_from <= l['t0'] <= t_to]
    return ls[0] if ls else None


def effects(e, d, since, map_id, start_tile):
    """The effect of every real press of a walking key since `since` (Spec 02 §6 "Zuletzt gedrückte Richtung
    gewinnt"; G2 goal 2 "kein Druck geht so verloren, dass die Figur gar nicht reagiert"):
      start / back  from rest (a wall in front: it only turns) or the way back: a leg in its direction starts with
                    the press; ms = to the render that draws it;
      on            the walking direction again: the figure walks on past the next anchor ahead (ms 0: it keeps
                    walking, the effect is the tile it does not stop on);
      turn          a right angle: the leg is cut at the next anchor and a leg in the new direction starts there
                    (a wall there: it only turns); ms = to the render that draws it.
    superseded: a newer press came before the anchor this press decides (the newer one decides; allowed).
    -> [{ key, t, kind, ok, superseded, ms, why }]"""
    T = tile_size(e, map_id)
    L = legs_of(d)
    ps = [x for x in presses(d, since) if x['key'] in KEYDIR]
    out = []
    inf = float('inf')
    for i, p in enumerate(ps):
        t, D = p['t'], KEYDIR[p['key']]
        t2 = ps[i + 1]['t'] if i + 1 < len(ps) else inf
        r = {'key': p['key'], 't': t, 'kind': None, 'ok': False, 'superseded': False, 'ms': None, 'why': '',
             'same': i + 1 < len(ps) and ps[i + 1]['key'] == p['key']}
        out.append(r)
        by_press = [l for l in L if l['why'] == 'press' and t <= l['t0'] <= t + SAME_MS]
        # What ran before the press: legs and teleports (debug:tp ends a leg; dur 0, so it never runs on).
        earlier = [l for l in d['player']['trace'] if l['t0'] < t or (l['t0'] == t and l['why'] != 'press')]
        last = earlier[-1] if earlier else None
        before = last if last and last['t0'] + last['dur'] > t + EPS else None
        after = by_press[-1] if by_press else before
        drawn = [l for l in L if l['t0'] >= t and legdir(l) == D and l['drawn']]
        if before is None or D == OPP[legdir(before)]:
            r['kind'] = 'back' if before else 'start'
            at = last['tile'] if last else list(start_tile)
            if before is None and not free(e, map_id, step(at, D)):
                r['ok'], r['why'] = not by_press, 'a wall in front'
                continue
            r['ok'] = bool(by_press) and legdir(by_press[-1]) == D and bool(drawn)
            r['ms'] = drawn[0]['drawn'] - t if drawn else None
            r['why'] = '' if r['ok'] else 'no leg %s at the press' % D
            continue
        c = legdir(before)
        axis, s = AXIS[c]
        i0 = index(T, pos_at([before], t), axis)
        ahead = math.floor(i0 + EPS) + 1 if s > 0 else math.ceil(i0 - EPS) - 1      # next anchor strictly ahead

        def line(k):
            v = [before['tile'][0], before['tile'][1]]
            v[axis] = k
            return v
        if D == c:
            r['kind'], r['ms'] = 'on', 0
            if not free(e, map_id, line(ahead)) or not free(e, map_id, step(line(ahead), c)):
                r['ok'] = True                                       # the end of the run: nothing to walk on to
                continue
            tA = reach_time(T, L, t, c, ahead)
            if tA is None:
                r['ok'] = r['superseded'] = t2 < inf
                r['why'] = 'never reached the anchor %d' % ahead
                continue
            dec = leg_at(L, tA + 0.5) or first_leg(L, tA - 1.5, tA + LATE_MS)
            if t2 <= tA + 0.5 or (dec and dec['t0'] >= tA - 1.5 and t2 <= dec['t0'] + 0.5):
                r['ok'] = r['superseded'] = True
                continue
            r['ok'] = bool(dec) and legdir(dec) == c
            r['why'] = '' if r['ok'] else 'stopped at the anchor %d' % ahead
            continue
        r['kind'] = 'turn'
        nxt = math.ceil(i0 - EPS) if s > 0 else math.floor(i0 + EPS)
        cut = after is not None and legdir(after) == c and after['tile'][axis] in (nxt, ahead)
        tA = after['t0'] + after['dur'] if after else t
        dec = first_leg(L, tA - 1.5, tA + LATE_MS)
        if t2 <= tA + 0.5 or (dec and t2 <= dec['t0'] + 0.5):
            r['ok'] = r['superseded'] = True
            continue
        blocked = after is not None and not free(e, map_id, step(after['tile'], D))
        r['ok'] = cut and ((dec is not None and legdir(dec) == D) or blocked)
        r['ms'] = dec['drawn'] - t if dec and legdir(dec) == D and dec['drawn'] else None
        r['why'] = '' if r['ok'] else 'cut %s, leg at the anchor %r' % (cut, dec and (legdir(dec), dec['t0'] - tA))
    return out


def check_effects(e, d, since, map_id, start_tile, label):
    """effects() with assertions: every press acts or is superseded, the last one acts; -> the list."""
    eff = effects(e, d, since, map_id, start_tile)
    bad = [x for x in eff if not x['ok']]
    assert eff and not bad, '%s: presses without effect %r; %s' % (label, bad, story(d, since))
    assert not eff[-1]['superseded'], '%s: the last press superseded? %s' % (label, story(d, since))
    return eff


def effect_line(eff):
    """acted: carried out; same: the next press (same key) came before the anchor and decided the same; superseded:
    a newer press of another key decided that anchor."""
    acted = [x for x in eff if not x['superseded']]
    same = sum(1 for x in eff if x['superseded'] and x['same'])
    ms = [x['ms'] for x in acted if x['kind'] != 'on']
    return '%d Drücke: %d gewirkt (%s), %d gleich entschieden, %d überholt; Druck -> sichtbare Reaktion %s' % (
        len(eff), len(acted), ', '.join('%s %d' % (k, sum(1 for x in acted if x['kind'] == k))
                                        for k in ('start', 'back', 'on', 'turn') if any(x['kind'] == k for x in acted)),
        same, len(eff) - len(acted) - same, stats(ms))


class Keys:
    """Real keys through wtype at planned times; before every press the test window must be the active one (else
    every held key is let go and the test is skipped)."""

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

    def run(self, events, split=True):
        """events: [(ms after start, 'P' | 'p', key)] (key 'shift': the modifier); returns the wall-clock start in ms.
        Keys that overlap go out through ONE wtype process (its own -s pauses): a second virtual keyboard created
        while a key of the first one is held loses presses (seen here: d held, s pressed by another wtype -> the
        app got neither s down nor d up). Between such groups no key is held and the active window is checked.
        split=False sends everything through one process (exact timing between groups; keep it short)."""
        groups, cur, held = [], [], set()
        events = sorted(events, key=lambda x: x[0])
        for ev in events:
            cur.append(ev)
            if ev[1] == 'P':
                held.add(ev[2])
            else:
                held.discard(ev[2])
            if not held and split:
                groups.append(cur)
                cur = []
        if cur:
            groups.append(cur)
        t0 = time.time()
        for g in groups:
            wait = t0 + g[0][0] / 1000.0 - time.time()
            if wait > 0:
                time.sleep(wait)
            if not self.active():
                self.e.skip('test window no longer active: no real key sent')
            args, last = [], g[0][0]
            for at, kind, key in g:
                if at > last:
                    args += ['-s', str(int(round(at - last)))]
                last = at
                if key == 'shift':                         # the modifier: wtype -M / -m
                    args += ['-M' if kind == 'P' else '-m', 'shift']
                else:
                    args += ['-' + kind, key]
            subprocess.run(['wtype'] + args, env=self.e.env, check=True)
        return t0 * 1000

    def tap(self, key, ms=40):
        return self.run([(0, 'P', key), (ms, 'p', key)])


def taps(key, n, rate, press_ms):
    period = 1000.0 / rate
    ev = []
    for i in range(n):
        ev += [(i * period, 'P', key), (i * period + press_ms, 'p', key)]
    return ev


def sit_frames(e, d):
    """Frames of the player's sit slot in the manifest (Spec 01 §3: the facing direction, else down, else the first;
    a character without sit shows idle, which the player keeps still)."""
    ch = e.manifest()['characters'][d['player']['char']]
    entry = (ch.get('sprite') or {}).get('anims', {}).get('sit')
    if not entry:
        return 1
    if 'row' not in entry:
        entry = entry.get(d['player']['dir']) or entry.get('down') or next(iter(entry.values()))
    return int(entry.get('frames', 1))


def start(e, map_id, tile, client=None):
    # The movement mode grid unless the client says otherwise (G2 made free the default; these tests pin grid).
    e.fresh(map_id, client=dict({'format': 1, 'movement': 'grid'}, **(client or {})))
    e.clankshire('debug:tp:%d,%d' % tuple(tile))
    d = resting(e)
    assert d['player']['tile'] == list(tile), d['player']
    return d


# ---- goal 1 --------------------------------------------------------------------------------------
def test_walk_response_from_rest(e):
    """20 real presses from rest: on_key_down -> the render that starts the transition, median <= 20 ms, max <= 35
    ms; each tap walks exactly one tile."""
    start(e, 'testfeld', (10, 4))
    k = Keys(e)
    to_down, to_leg, to_render = [], [], []
    for i in range(20):
        key = 'd' if i % 2 == 0 else 'a'
        t_send = k.tap(key)
        d = resting(e)
        assert d['player']['tile'] == ([11, 4] if key == 'd' else [10, 4]) and on_anchor(e, d), (i, d['player'])
        dn = presses(d, t_send - 50, key=key)
        assert dn, 'no key-down of %s in the mod' % key
        kd = dn[0]['t']
        legs = [x for x in d['player']['trace'] if x['t0'] >= kd - 1 and x['why'] == 'press']
        assert legs and legs[0]['drawn'], 'no drawn leg for the press: %r' % d['player']['trace'][-2:]
        to_down.append(kd - t_send)
        to_leg.append(legs[0]['t0'] - kd)
        to_render.append(legs[0]['drawn'] - kd)
        time.sleep(0.1)
    print('      wtype -> on_key_down (mit Start von wtype): %s' % stats(to_down))
    print('      on_key_down -> Wegstück: %s' % stats(to_leg))
    print('      on_key_down -> Render mit Transition: %s' % stats(to_render))
    assert statistics.median(to_render) <= 20 and max(to_render) <= 35, to_render
    continuous(d['player']['trace'])
    no_errors(e, d)


# ---- goal 2 --------------------------------------------------------------------------------------
def test_walk_response_spam_no_queue(e):
    """10 real presses per second for 2 s (50 ms each), both ways: the figure walks on while the presses come and
    after the last release stops exactly one tile beyond the anchor ahead of the last press (at most the next anchor
    and one tile on), never a queue; no press is lost."""
    for key, at in (('d', (3, 10)), ('a', (57, 10))):
        start(e, 'lager', at)
        T = tile_size(e, 'lager')
        k = Keys(e)
        t_send = k.run(taps(key, 20, 10, 50))
        d = resting(e, 10)
        dn, up = presses(d, t_send - 50, key=key), presses(d, t_send - 50, kind='up', key=key)
        assert len(dn) == 20 and len(up) == 20, (len(dn), len(up))
        tr = d['player']['trace']
        s = 1 if key == 'd' else -1
        last_down, last_up = dn[-1]['t'], up[-1]['t']
        i_press = index(T, pos_at(tr, last_down), 0)
        ahead = (math.floor(i_press + EPS) + 1) if s > 0 else (math.ceil(i_press - EPS) - 1)   # next anchor strictly ahead
        want = ahead + s
        i_up = index(T, pos_at(tr, last_up), 0)
        last = [x for x in tr if x['t0'] <= d['t']][-1]
        after_ms = last['t0'] + last['dur'] - last_up
        tiles_after = abs(d['player']['tile'][0] - i_up)
        walked = abs(d['player']['tile'][0] - at[0])
        eff = check_effects(e, d, t_send - 50, 'lager', at, '%s 10/s' % key)
        print('      %s 10/s, 2 s: %d Kacheln gelaufen, nach dem letzten Loslassen %.2f Kacheln in %.0f ms; %s'
              % (key, walked, tiles_after, after_ms, effect_line(eff)))
        assert d['player']['tile'][0] == want and on_anchor(e, d), \
            'stopped at %r, want x %d (one beyond the anchor ahead of the last press at %.2f)' % (d['player']['tile'], want, i_press)
        assert tiles_after <= 2.0 and after_ms <= 2 * 1000 / WALK_TPS + 35, (tiles_after, after_ms)
        assert walked >= 7, 'the presses did not keep the figure walking: %d tiles' % walked
        assert eff[0]['kind'] == 'start' and eff[0]['ms'] <= 35, eff[0]
        assert all(x['kind'] == 'on' for x in eff[1:]), [x['kind'] for x in eff]
        continuous(tr)
    # Slower than the walk: every tap walks exactly one tile (no press lost, none added).
    start(e, 'lager', (3, 10))
    k = Keys(e)
    k.run(taps('d', 6, 3, 60))
    d = resting(e)
    assert d['player']['tile'] == [9, 10] and on_anchor(e, d), d['player']
    no_errors(e, d)


# ---- goal 3 --------------------------------------------------------------------------------------
def test_walk_response_reverse(e):
    """d held, let go and a tapped at once (one wtype process), ten places within a tile: the way back starts in the
    next frame (median <= 20 ms, at most one of ten above 20, none above 35) and ends on the tile the figure came
    from."""
    d0 = start(e, 'lager', (10, 10))
    T = tile_size(e, 'lager')
    k = Keys(e)
    rs = []
    for i in range(10):
        e.clankshire('debug:tp:10,10')
        resting(e)
        h = 290 + i * 13                                   # 1.3 .. 1.83 tiles: different places within the tile
        t_send = k.run([(0, 'P', 'd'), (h, 'p', 'd'), (h, 'P', 'a'), (h + 40, 'p', 'a')], split=False)
        d = resting(e)
        a = presses(d, t_send - 50, key='a')
        assert a, 'no key-down of a'
        t_a = a[0]['t']
        assert leg_at(d['player']['trace'], t_a), 'the figure stood already when a came: %r' % d['player']['trace'][-3:]
        i_a = index(T, pos_at(d['player']['trace'], t_a), 0)
        came_from = int(i_a + EPS)
        # Let go of a before getting back there: it stops on the tile it came from; still held there: it walks on
        # and stops at the next anchor after the release.
        t_up = presses(d, t_a, kind='up', key='a')[0]['t']
        i_up = index(T, pos_at(d['player']['trace'], t_up), 0)
        want = min(came_from, math.floor(i_up + EPS))
        r = reaction(d, t_a, 'left')
        rs.append(r)
        assert d['player']['tile'] == [want, 10] and on_anchor(e, d), \
            'pressed a at x %.2f, let go at %.2f: stands at %r, want %d (came from %d)' % (
                i_a, i_up, d['player']['tile'], want, came_from)
        continuous(d['player']['trace'])
    print('      Umkehr d -> a: Druck -> Render der Rückwärts-Transition %s (%r)' % (stats(rs), rs))
    assert all(r is not None for r in rs), rs
    assert statistics.median(rs) <= 20 and sum(1 for r in rs if r > 20) <= 1 and max(rs) <= 35, rs
    no_errors(e, d)


def test_walk_response_turns(e):
    """A right angle (d held, s tapped) turns at the next tile anchor and walks one tile; of two quick right-angle
    taps (s, then w) only the newest is walked; zigzag taps d s d s at 8/s each get a reaction within a tile."""
    start(e, 'lager', (10, 10))
    T = tile_size(e, 'lager')
    tile_ms = 1000 / WALK_TPS
    k = Keys(e)
    rs = []
    for i in range(6):
        e.clankshire('debug:tp:10,10')
        resting(e)
        h = 260 + i * 31
        t_send = k.run([(0, 'P', 'd'), (h, 'P', 's'), (h + 40, 'p', 's'), (h + 40, 'p', 'd')])
        d = resting(e)
        t_s = presses(d, t_send - 50, key='s')[0]['t']
        i_s = index(T, pos_at(d['player']['trace'], t_s), 0)
        ahead = int(i_s + EPS) + 1
        left_ms = (ahead - i_s) * tile_ms
        r = reaction(d, t_s, 'down')
        rs.append((r, left_ms))
        assert d['player']['tile'] == [ahead, 11] and on_anchor(e, d), (i_s, d['player'])
        assert r is not None and r <= left_ms + 35, 'turn %s ms after the press, anchor %.0f ms away' % (r, left_ms)
        continuous(d['player']['trace'])
    print('      rechter Winkel d -> s: Druck -> Render der Wende %r (ms, Weg zur Kachelmitte in ms)'
          % [(round(r), round(m)) for r, m in rs])
    # Only the newest right angle is kept (no chain): s and w within the same tile -> one tile up, never down.
    e.clankshire('debug:tp:10,10')
    resting(e)
    t_send = k.run([(0, 'P', 'd'), (300, 'P', 's'), (330, 'p', 's'), (345, 'P', 'w'), (375, 'p', 'w'), (380, 'p', 'd')])
    d = resting(e)
    t_s = presses(d, t_send - 50, key='s')[0]['t']
    i_s = index(T, pos_at(d['player']['trace'], t_s), 0)
    downs = [x for x in d['player']['trace'] if x['t0'] >= t_s and legdir(x) == 'down']
    assert not downs and d['player']['tile'] == [int(i_s + EPS) + 1, 9], (i_s, d['player']['tile'], downs)
    # Zigzag and mixed taps (8/s, faster than a tile): the effect of every press is checked; a press goes without
    # one only when a newer press came before its anchor (newest wins, no queue). A turn shows within the way to
    # the next anchor plus a frame.
    for seq in ('dsdsdsds', 'dsdwdsdw', 'ddssddss'):
        e.clankshire('debug:tp:10,10')
        resting(e)
        ev = []
        for i, key in enumerate(seq):
            ev += [(i * 125, 'P', key), (i * 125 + 60, 'p', key)]
        t_send = k.run(ev)
        d = resting(e)
        assert len(presses(d, t_send - 50)) == 8, story(d, t_send - 50)
        eff = check_effects(e, d, t_send - 50, 'lager', (10, 10), seq)
        print('      %s (8/s): %s' % (seq, effect_line(eff)))
        assert all(x['ms'] is None or x['ms'] <= tile_ms + 35 for x in eff if x['kind'] == 'turn'), eff
        assert on_anchor(e, d), d['player']
        continuous(d['player']['trace'])
    # Back and forth (d a d a at 8/s): every press turns in the next frame.
    e.clankshire('debug:tp:10,10')
    resting(e)
    ev = []
    for i, key in enumerate('dadadada'):
        ev += [(i * 125, 'P', key), (i * 125 + 60, 'p', key)]
    t_send = k.run(ev)
    d = resting(e)
    eff = check_effects(e, d, t_send - 50, 'lager', (10, 10), 'dadadada')
    print('      Hin und her d a d a (8/s): %s' % effect_line(eff))
    assert len(eff) == 8 and all(x['kind'] in ('start', 'back') and x['ms'] is not None and x['ms'] <= 35 for x in eff), \
        (eff, story(d, t_send - 50))
    assert on_anchor(e, d), d['player']
    continuous(d['player']['trace'])
    # Held d, a mistaken s, d again before the anchor: the newest press (d) wins, the s is never walked (review a4r).
    e.clankshire('debug:tp:10,10')
    resting(e)
    t_send = k.run([(0, 'P', 'd'), (300, 'p', 'd'), (320, 'P', 's'), (350, 'p', 's'), (380, 'P', 'd'), (420, 'p', 'd')],
                   split=False)
    d = resting(e)
    eff = check_effects(e, d, t_send - 50, 'lager', (10, 10), 'd s d')
    t_s = presses(d, t_send - 50, key='s')[0]['t']
    downs = [x for x in legs_of(d) if x['t0'] >= t_s and legdir(x) == 'down']
    t_d2 = presses(d, t_send - 50, key='d')[1]['t']
    i_d2 = index(T, pos_at(d['player']['trace'], t_d2), 0)
    print('      d (gehalten) s d: %s, steht auf %r' % (effect_line(eff), d['player']['tile']))
    assert not downs and d['player']['tile'] == [int(i_d2 + EPS) + 2, 10], (i_d2, d['player']['tile'], story(d, t_send - 50))
    no_errors(e, d)


def test_walk_response_press_at_leg_end(e):
    """d tapped, s tapped (pending turn), a pressed around the end of the first tile (one wtype process, ten offsets
    of 1 ms): the a press is never lost. Before the end it turns back at once; between the end by the clock and the
    end job it beats the pending s (review a4r: 8 of 20 lost); after the job walked s it turns at the next anchor."""
    start(e, 'lager', (10, 18))
    k = Keys(e)
    kinds = []
    for x in range(-4, 6):
        e.clankshire('debug:tp:10,18')
        resting(e)
        t_send = k.run([(0, 'P', 'd'), (40, 'p', 'd'), (100, 'P', 's'), (140, 'p', 's'), (222 + x, 'P', 'a'),
                        (262 + x, 'p', 'a')], split=False)
        d = resting(e)
        eff = check_effects(e, d, t_send - 50, 'lager', (10, 18), 'a at +%d' % x)
        a = [y for y in eff if y['key'] == 'a'][0]
        assert any(legdir(l) == 'left' and l['t0'] >= a['t'] for l in legs_of(d)), story(d, t_send - 50)
        kinds.append('%s %s' % (a['kind'], 'ohne s' if not any(legdir(l) == 'down' for l in legs_of(d) if l['t0'] >= t_send - 50) else 'nach s'))
        assert on_anchor(e, d), d['player']
        continuous(d['player']['trace'])
    print('      a am Ende des Wegstücks (10 Läufe): %s' % ', '.join('%s x%d' % (k_, kinds.count(k_)) for k_ in sorted(set(kinds))))
    no_errors(e, d)


def test_walk_response_shift_spam(e):
    """Shift pressed while tapping d fast (9, 10, 12 per second, real keys in one wtype process) and Shift let go
    while tapping (9/s): the new speed starts at the next tile anchor after the change (Spec 02 §6), not tiles
    later or never (review a4r: at 9/s never, at 10 and 12/s only after about 2.5 tiles)."""
    T = tile_size(e, 'lager')
    for rate, mode in ((9, 'down'), (10, 'down'), (12, 'down'), (9, 'up')):
        start(e, 'lager', (3, 10))
        k = Keys(e)
        period = 1000.0 / rate
        n = int(rate * 3)
        if mode == 'down':
            ev = taps('d', n, rate, 50) + [(round(period * 5 + 55), 'P', 'shift'), (n * period, 'p', 'shift')]
            want = RUN_TPS
        else:
            ev = [(0, 'P', 'shift')] + [(at + 30, kind, key) for at, kind, key in taps('d', n, rate, 50)]
            ev += [(round(period * 12 + 70), 'p', 'shift')]
            want = WALK_TPS
        t_send = k.run(ev)
        d = resting(e, 12)
        sh = [x for x in d['input']['presses'] if x['key'] == 'shift' and x['via'] == 'modifiers' and x['t'] >= t_send - 50]
        kind = 'down' if mode == 'down' else 'up'
        ts = [x['t'] for x in sh if x['kind'] == kind]
        assert ts, 'no Shift %s in the mod: %r' % (kind, sh)
        ts = ts[0]
        t_next = min([x['t'] for x in sh if x['t'] > ts] + [float('inf')])
        L = legs_of(d)
        cur = leg_at(d['player']['trace'], ts)
        assert cur, 'the figure stood when Shift changed: %s' % story(d, t_send - 50)
        c = legdir(cur)
        axis, s_ = AXIS[c]
        i0 = index(T, pos_at(d['player']['trace'], ts), axis)
        nxt = math.ceil(i0 - EPS) if s_ > 0 else math.floor(i0 + EPS)
        tA = reach_time(T, L, ts, c, nxt)
        assert tA is not None, 'never reached the anchor %d after Shift: %s' % (nxt, story(d, t_send - 50))
        later = [l for l in L if tA - 1.5 <= l['t0'] < t_next]
        first = later[0] if later else None
        slow = [l for l in later if l['speed'] != want]
        print('      %d/s, Umschalt %s bei x %.2f: erstes Wegstück mit %.1f Kacheln/s %s nach dem Umschalt ab x %s '
              '(nächste Kachelmitte %d nach %.0f ms)' % (
                  rate, 'gedrückt' if mode == 'down' else 'losgelassen', i0, want,
                  '%.0f ms' % (first['t0'] - ts) if first else 'nie', first and round(index(T, first['from'], 0), 2),
                  nxt, tA - ts))
        assert first and first['t0'] <= tA + LATE_MS and not slow, \
            'speed %s not from the anchor %d on: %s' % (want, nxt, story(d, t_send - 50))
        check_effects(e, d, t_send - 50, 'lager', (3, 10), '%d/s Shift %s' % (rate, mode))
        continuous(d['player']['trace'])
        assert on_anchor(e, d), d['player']
    no_errors(e, d)


# ---- goal 5 --------------------------------------------------------------------------------------
def test_walk_sit(e):
    """Standing without input for client.json "sit_after_s" the player shows the slot sit (dump: anim and slot);
    a walking key walks at once (slot walk in the same turn), another key stands it up without walking, a walking
    key held against a wall keeps it standing, 0 never sits, without the field it is 10 s. While it sits the slot
    plays the frames of the content: the animation timer runs only if sit has more than one frame (the current
    content has one: nothing redraws)."""
    d = start(e, 'testfeld', (10, 4), client={'format': 1, 'sit_after_s': 1})
    assert d['player']['sit_after_s'] == 1 and d['player']['anim'] == 'idle', d['player']
    d = e.wait(lambda: (lambda x: x if x['player']['anim'] == 'sit' else None)(e.dump()), 2.5, what='sitting')
    has_sit = (e.manifest()['characters'][d['player']['char']].get('sprite') or {}).get('anims', {}).get('sit')
    assert d['player']['slot'] == ('sit' if has_sit else 'idle') and not d['player']['moving'], d['player']   # no sit: idle (Spec 01 §3)
    frames = sit_frames(e, d)
    r0 = d['renders']
    time.sleep(0.6)
    d = e.dump()
    # N1 (user, 2026-11-12): the timer pauses only when switched off, or hidden and idle for 30 s; this world started
    # a few seconds ago, so focus and visibility do not matter here (independent of anim_clock, the code under test)
    plays = frames > 1 and d['settings'].get('animations') not in (False, 'off')
    print('      Slot sit des Spielers: %d Bild(er) laut Manifest, Animations-Zeitgeber %s, %d Zeichnungen in 0,6 s'
          % (frames, d['timers']['anim'], d['renders'] - r0))
    assert d['player']['anim'] == 'sit' and d['timers']['anim'] is plays, (frames, d['timers'], d['window_active'])
    if not plays:
        assert d['renders'] - r0 <= 2, d['renders'] - r0
    # A walking key: the leg starts in the turn of the key (no time to get up), slot walk.
    e.clankshire('key:down:d')
    d = e.dump()
    kd = presses(d, 0, key='d', via='command')[-1]['t']
    leg = d['player']['trace'][-1]
    assert d['player']['moving'] and d['player']['anim'] == 'walk' and leg['why'] == 'press' and leg['t0'] - kd <= 1, \
        (d['player']['anim'], leg, kd)
    e.clankshire('key:up:d')
    d = resting(e)
    assert d['player']['tile'] == [11, 4] and d['player']['anim'] == 'idle', d['player']
    # It sits again; E (no walk) stands it up without moving; then it sits again.
    e.wait(lambda: e.dump()['player']['anim'] == 'sit', 2.5, what='sitting again')
    e.clankshire('key:down:e')
    e.clankshire('key:up:e')
    d = e.dump()
    assert d['player']['anim'] == 'idle' and d['player']['tile'] == [11, 4] and not d['player']['moving'], d['player']
    e.wait(lambda: e.dump()['player']['anim'] == 'sit', 2.5, what='sitting after E')
    # A walking key held against the wall: no sitting while it is held.
    e.clankshire('debug:tp:1,1')
    resting(e)
    e.clankshire('key:down:w')                                 # [1,0] is a wall: the figure only turns
    time.sleep(1.6)
    d = e.dump()
    assert d['player']['anim'] == 'idle' and d['player']['dir'] == 'up' and not d['player']['moving'], d['player']
    e.clankshire('key:up:w')
    e.wait(lambda: e.dump()['player']['anim'] == 'sit', 2.5, what='sitting after letting go')
    # 0 = never.
    e.clankshire('debug:set:sit_after_s:0')
    e.clankshire('key:down:s')
    e.clankshire('key:up:s')
    resting(e)
    time.sleep(1.6)
    d = e.dump()
    assert d['player']['anim'] == 'idle' and d['player']['sit_at'] is None, d['player']
    no_errors(e, d)
    # Without the field: 10 s (Spec G2 default).
    d = start(e, 'testfeld', (10, 4))
    t_rest = time.time()
    assert d['player']['sit_after_s'] == 10, d['player']['sit_after_s']
    d = e.wait(lambda: (lambda x: x if x['player']['anim'] == 'sit' else None)(e.dump()), 12, interval=0.1,
               what='sitting after 10 s')
    took = time.time() - t_rest
    print('      sitzt nach %.1f s ohne Eingabe (Standard)' % took)
    assert 9.4 <= took <= 10.8, took
    no_errors(e, d)


def test_walk_sit_real_key(e):
    """Sitting, a real key press walks at once: on_key_down -> leg in the same turn, drawn within 35 ms."""
    start(e, 'testfeld', (10, 4), client={'format': 1, 'sit_after_s': 1})
    k = Keys(e)
    e.wait(lambda: e.dump()['player']['anim'] == 'sit', 2.5, what='sitting')
    t_send = k.tap('d')
    d = resting(e)
    kd = presses(d, t_send - 50, key='d')[0]['t']
    leg = [x for x in d['player']['trace'] if x['t0'] >= kd - 1][0]
    print('      aus dem Sitzen: on_key_down -> Wegstück %d ms, -> Render %d ms' % (leg['t0'] - kd, leg['drawn'] - kd))
    assert leg['why'] == 'press' and leg['t0'] - kd <= 1 and leg['drawn'] - kd <= 35, (leg, kd)
    assert d['player']['tile'] == [11, 4] and on_anchor(e, d), d['player']
    no_errors(e, d)
