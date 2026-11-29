"""G2 rework 4: the camera never goes back at a stop because figure and camera follow the same drawn way with the
same time on both axes.

The case of the suite (test_walk_modes.py::test_walk_mash_reaction, free, burst 0): the camera was drawn 1.26 px
past the rest point on the minor axis. Cause: the camera stood at the map edge while the figure was within half a
view of it and was started by a wake-up job when the drawn figure crossed the clamp line (camera.js). That render
comes late under load (a timer, then the next frame); meanwhile the figure went on and the camera stood, so it
trailed the figure by lateness x speed until the end of its segment. After a turn the trail lay against the new
way, and a stop shortly after put the camera at rest behind where it was drawn. Since then (camera.js) a leg's
whole camera way is declared in the render that starts the figure's leg, a wait as two nested layers whose sum
stands until the crossing; the wake-up only updates the dump and may come late.

The test starts in the bottom edge zone of the lager (the camera clamped on y), walks up across the clamp line,
turns back and lets go shortly after (debug:set:camera_wake_late: the wake-up comes 40 ms late, a slow frame;
also without it). In every render (dump player.drawn: what GPUI draws, ui/figure.js and camera.js mirrors) the
camera stands where the drawn figure puts it (clamp(figure - view/2), at most half a pixel off for the whole
pixels at the ends of its ways), and the stop draws neither figure nor camera back (check_stop of
test_walk_modes.py).
"""
import importlib.util
import math
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('e2e_walk_modes_helpers', os.path.join(HERE, 'test_walk_modes.py'))
W = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(W)

SPEED = W.WALK_TPS          # tiles per second
LOCKSTEP_PX = 0.55          # whole pixels at the ends of a camera way: at most half a pixel, plus the nudges


def axis_limits(e, d, map_id):
    """Per axis: ('fixed', value) for a map smaller than the view, else ('clamp', hi) with hi = floor(map - view)."""
    m = W.mp(e, map_id)
    out = []
    for i in range(2):
        mv, vv = m['size'][i] * m['tile'], d['view_art'][i]
        out.append(('fixed', math.floor((mv - vv) / 2 + 0.5)) if mv <= vv else ('clamp', math.floor(mv - vv)))
    return out


def ideal_camera(lim, view, fig):
    """Where the camera stands for a figure drawn at fig (Spec 02 §6, not rounded: the way between whole ends)."""
    out = []
    for i in range(2):
        kind, v = lim[i]
        out.append(v if kind == 'fixed' else min(v, max(0.0, fig[i] - view[i] / 2)))
    return out


def lockstep(e, d, map_id, t0, label):
    """Every render since t0: the camera drawn where the drawn figure puts it. -> max deviation in px"""
    lim = axis_limits(e, d, map_id)
    worst = (0.0, None)
    for x in d['player']['drawn']:
        if x['t'] < t0 or x['map'] != map_id or not x['cam']:
            continue
        want = ideal_camera(lim, d['view_art'], (x['x'], x['y']))
        dev = max(abs(x['cam'][i] - want[i]) for i in range(2))
        if dev > worst[0]:
            worst = (dev, (round(x['t'] - t0), x['x'], x['y'], x['cam'], [round(v, 2) for v in want]))
    assert worst[0] <= LOCKSTEP_PX, '%s: camera %.2f px off the drawn figure (ms since the press, figure x, y, ' \
        'camera drawn, camera wanted: %r)' % (label, worst[0], worst[1])
    return worst[0]


def zone_start(e, d, map_id, col):
    """A free tile in column col below the bottom clamp line, 2.5 to 4 tiles from it, and the line (figure y)."""
    m = W.mp(e, map_id)
    T = m['tile']
    kind, hi = axis_limits(e, d, map_id)[1]
    assert kind == 'clamp', 'map %s not taller than the view %r' % (map_id, d['view_art'])
    line = hi + d['view_art'][1] / 2
    for row in range(m['size'][1] - 1, 0, -1):
        y = W.anchor(T, (col, row))[1]
        if 2.5 * T <= y - line <= 4 * T and all(W.free(e, map_id, (col, r)) for r in range(row - 4, row + 1)):
            return (col, row), line
    raise AssertionError('no start tile below the clamp line %.1f in column %d' % (line, col))


def test_walk_camera_turn_after_clamp_line(e):
    """Up across the bottom clamp line, back down, let go: the camera follows the drawn figure in every render and
    the stop draws neither back; with the camera's wake-up on time and 40 ms late (a slow frame)."""
    map_id = 'lager'
    d = W.start(e, map_id, (11, 20), 'free')
    T = W.tile_size(e, map_id)
    tile, line = zone_start(e, d, map_id, 11)
    out = []
    try:
        for late in (0, 40, 40, 0, 40, 40):
            e.clankshire('debug:set:camera_wake_late:%d' % late)
            e.clankshire('debug:tp:%d,%d' % tile)
            W.resting(e)
            d0 = W.whole_camera(e)
            y0 = d0['player']['pos'][1]
            t_press = d0['t']
            e.clankshire('key:down:w')
            time.sleep((y0 - line) / (SPEED * T) + 0.22)     # across the line by about 1 tile
            e.clankshire('key:down:s')                           # the newer of two opposite keys: back down
            time.sleep(0.12)
            e.clankshire('key:up:w')                             # s still held: on down, then the stop (way down)
            e.clankshire('key:up:s')
            W.resting(e)
            d = W.whole_camera(e)
            label = 'late %d ms' % late
            ups = [x['t'] for x in d['input']['presses'] if x['kind'] == 'up' and x['via'] == 'command' and x['t'] >= t_press]
            assert len(ups) == 2, (label, ups)
            crossed = [x for x in d['player']['drawn'] if x['t'] >= t_press and x['y'] < line]
            assert crossed, '%s: the figure never went above the clamp line %.1f' % (label, line)
            _, fwd, back_f, back_c = W.check_stop(d, max(ups), label)
            dev = lockstep(e, d, map_id, t_press, label)
            assert W.rest_free(e, d), (label, d['player'])
            out.append('%s: Abstand Kamera/Figur höchstens %.2f px, Halt %.2f px vor, zurück %.2f/%.2f px' % (
                label, dev, fwd, back_f, back_c))
    finally:
        e.clankshire('debug:set:camera_wake_late:0')
    print('      ' + '; '.join(out))
    W.no_errors(e, e.dump())


def test_walk_camera_back_into_zone(e):
    """Review of G2 rework 4 (.dev/g2r4v1/layer_race.py): out of the bottom edge zone of the lager with w held, s
    pressed `delta` px after the crossing (back down while the wait layer still runs), s let go `gap` ms later (w
    still held: up again), w let go 140 ms after that; real keys in one wtype process. The wait layer used to keep
    its running transition to 0 while the camera layer took a new one: the camera jumped up to 21 px ahead of the
    figure and went back at the stop (8 of 36 runs). In every render the camera stands where the drawn figure puts
    it (lockstep), and the stop draws neither back (check_stop)."""
    map_id = 'lager'
    d = W.start(e, map_id, (11, 20), 'free')
    T = W.tile_size(e, map_id)
    tile, line = zone_start(e, d, map_id, 11)
    keys = W.Keys(e)
    px_ms = SPEED * T / 1000.0
    out = []
    for delta, gap in ((10, 59), (10, 47), (6, 23), (6, 35), (10, 29), (6, 11), (10, 17), (6, 53)):
        e.clankshire('debug:tp:%d,%d' % tile)
        W.resting(e)
        d0 = W.whole_camera(e)
        t1 = (d0['player']['pos'][1] - line) / px_ms + delta / px_ms + 8
        t_send = keys.run([(0, 'P', 'w'), (round(t1), 'P', 's'), (round(t1 + gap), 'p', 's'), (round(t1 + gap + 140), 'p', 'w')])
        W.resting(e, 10)
        d = W.whole_camera(e)
        label = 'delta %d gap %d' % (delta, gap)
        ups = [x['t'] for x in d['input']['presses'] if x['kind'] == 'up' and x['via'] == 'key' and x['t'] >= t_send - 50]
        assert len(ups) == 2, (label, ups)
        _, fwd, back_f, back_c = W.check_stop(d, max(ups), label)
        dev = lockstep(e, d, map_id, t_send - 50, label)
        assert W.rest_free(e, d), (label, d['player'])
        out.append('%s: %.2f px, zurück %.2f/%.2f' % (label, dev, back_f, back_c))
    print('      ' + '; '.join(out))
    W.no_errors(e, e.dump())
