"""W1 fine collision in the app (Spec 01 section 4 collision_px, Spec 02 section 6; G3 user test: "I can barely walk
around on the map because the hitboxes of some items are way too big").

The test room testfeld/kollision (platzhalter, tile 32, collision_px 8) has one stone of a single cell: drawing pixels
176..184 x 112..120, in tile (5, 3). With collision per tile it would block the whole tile (the figure would stop at
x 152 and could not pass above it); with collision cells the free figure walks up to the stone, stands right next
to it, passes above it and slides along it. Keys are command keys (clankshire.key:down/up), no window focus needed.
"""
import importlib.util
import math
import os
import time

_spec = importlib.util.spec_from_file_location(
    'e2e_walk_modes_helpers_w1', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_walk_modes.py'))
_M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_M)
resting, no_errors, legs = _M.resting, _M.no_errors, _M.legs

ROOM = 'testfeld/kollision'
STONE = (176, 112, 184, 120)
TILE_STOP = 152           # where a figure walking right on row 3 would stop with collision per tile


def cell_free(m, cx, cy):
    rows = m['collision']
    return 0 <= cy < len(rows) and 0 <= cx < len(rows[cy]) and rows[cy][cx] == '.'


def box_free(m, pos, fb):
    """The foot box against collision cells (pure/freemove.js boxFree with grid.k > 1)."""
    c = m['collision_px']
    x0, y0, x1, y1 = pos[0] - fb['hw'], pos[1] + 1 - fb['bh'], pos[0] + fb['hw'], pos[1] + 1
    for cy in range(int(math.floor((y0 + 1e-6) / c)), int(math.ceil((y1 - 1e-6) / c))):
        for cx in range(int(math.floor((x0 + 1e-6) / c)), int(math.ceil((x1 - 1e-6) / c))):
            if not cell_free(m, cx, cy):
                return False
    return True


def enter_room(e):
    e.fresh('testfeld', client={'format': 1, 'movement': 'free', 'free_drift_after_s': 0, 'sit_after_s': 0})
    e.clankshire('debug:tp:2,3,%s' % ROOM)
    d = e.wait(lambda: (lambda x: x if x['map'] == ROOM and not x['player']['moving'] and x['portal']['phase'] is None
                        else None)(e.dump()), 4, interval=0.05, what='in the test room')
    assert d['player']['movement'] == 'free', d['player']
    return d


def place(e, px, py, face='right'):
    e.clankshire('debug:pos:%d,%d,%s,%s' % (px, py, ROOM, face))
    d = resting(e)
    assert d['player']['pos'] == [px, py], d['player']['pos']
    return d


def hold(e, keys, seconds):
    for k in keys:
        e.clankshire('key:down:' + k)
    time.sleep(seconds)
    for k in keys:
        e.clankshire('key:up:' + k)
    return resting(e)


def test_w1_collision_manifest(e):
    """The bake carries collision_px: 8 for the test room (k 4: 40 x 28 cells for 10 x 7 tiles) and the tile size
    for every map without the key."""
    m = e.manifest()['maps']
    r = m[ROOM]
    assert (r['tile'], r['collision_px'], len(r['collision']), len(r['collision'][0])) == (32, 8, 28, 40), \
        (r['tile'], r['collision_px'], len(r['collision']))
    assert not cell_free(r, 22, 14) and cell_free(r, 21, 14) and cell_free(r, 22, 13), 'stone cell'
    assert m['testfeld']['collision_px'] == m['testfeld']['tile'], m['testfeld'].get('collision_px')


def test_w1_collision_walk_up_to_stone(e):
    """Walking right on the anchor line of row 3 the figure stops with its foot box flush at the stone (x 168: box
    160..176), 16 px further than collision per tile allows, and stands there on a free box."""
    enter_room(e)
    m = e.manifest()['maps'][ROOM]
    d = place(e, 80, 127)
    d = hold(e, ['d'], 1.2)
    p = d['player']
    assert p['pos'] == [STONE[0] - p['foot_box']['hw'], 127], p['pos']
    assert p['pos'][0] > TILE_STOP + 8, p['pos']
    assert box_free(m, p['pos'], p['foot_box']) and not box_free(m, [p['pos'][0] + 1, 127], p['foot_box'])
    assert p['tile'] == [5, 3] and p['blocked_entered'] == [], (p['tile'], p['blocked_entered'])
    no_errors(e, d)
    print('      steht bei x %d, Fußkasten bis %d, Stein ab %d (Kachel-Kollision: x %d)'
          % (p['pos'][0], p['pos'][0] + p['foot_box']['hw'], STONE[0], TILE_STOP))


def test_w1_collision_pass_and_slide(e):
    """Above the stone (box bottom on its top edge, y 111) the figure walks past it to the right wall; flush left of
    it, d + w slides up along it until the diagonal is free (slide, end open) and goes on to the right of it."""
    enter_room(e)
    m = e.manifest()['maps'][ROOM]
    place(e, 100, STONE[1] - 1)
    d = hold(e, ['d'], 1.6)
    p = d['player']
    assert p['pos'] == [9 * 32 - p['foot_box']['hw'], STONE[1] - 1], p['pos']
    # slide along the stone's left side
    d0 = place(e, STONE[0] - 8, 127)
    d = hold(e, ['d', 'w'], 0.6)
    p = d['player']
    mine = [x for x in legs(d) if x['t0'] >= d0['t']]
    slides = [x for x in mine if x['kind'] == 'slide' and x['end'] == 'open']
    assert slides, [(x['kind'], x['end']) for x in mine]
    s = slides[0]
    assert abs(s['to'][0] - (STONE[0] - 8)) < 0.01 and abs(s['to'][1] + 1 - STONE[1]) < 0.05, s
    assert p['pos'][0] - p['foot_box']['hw'] > STONE[0], p['pos']          # went on past the stone
    assert box_free(m, p['pos'], p['foot_box']) and p['blocked_entered'] == [], p
    no_errors(e, d)
    print('      Gleiten bis y %.2f (Steinkante %d), dann weiter bis %r' % (s['to'][1], STONE[1], p['pos']))
