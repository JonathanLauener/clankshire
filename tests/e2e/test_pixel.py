"""A3 pixel probe (the only image check, Spec 02 §12): the player and one standing figure on testfeld, the
screenshot against a reference composed with tools/px.py from the baked files (ground chunks, sprite sheets):
zero differing pixels in the map area, at N = 2 and at N = 3 (forced with debug:set:n:3; on this monitor the
automatic choice is 2, at N = 3 the map is larger than the window and the camera clamps).
HUD and tags are switched off for the probe (debug:set:hide:hud,tags: text is drawn with subpixel smoothing,
plan/facts/S1.md Q11), animations are off (frame 0, debug:set:animations:false). Nothing of the app may lie
over the window: e2e uses no launch that shows the app's "Updated" pill (tools/e2e.py "launch state"; at N = 3
it covered the bottom right corner of the map).
The reference does not trust the mod: the files come from the repository's build/ (not from the copy installed
in the instance), sprite positions follow from the tiles of the setup (anchor point = tileCenter, Spec 02 §3,
§14), and the camera is checked against Spec 02 §6 (map smaller than the view: centred; else clamped to the
player) from the map size and the window size before it is used."""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from px import Img  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, 'tools', 'clankshirelib'))
from manifest import load_built  # noqa: E402  (index and theme files as one object, T5)

PLAYER = (7, 5)
FIGURE = (12, 5)
BUILD = os.path.join(ROOT, 'build')


def repo_manifest(theme=None):
    """build/manifest.json as the theme `theme` sees it (maps and characters of that theme, own and inherited; T1)."""
    m = load_built(BUILD)
    t = m['themes'][theme or m['default_theme']]
    return dict(m, maps=t['maps'], characters=t['characters'])


def tile_center(tile, t):
    """Anchor point of a tile in drawing pixels: bottom centre, the last pixel row inside the tile
    (Spec 02 §14 tileCenter; the anchor of a sprite is its ground contact, Spec 01 §3)."""
    return [t[0] * tile + tile // 2, t[1] * tile + tile - 1]


def anim_cell(sprite, slot, d):
    a = sprite['anims'].get(slot) or sprite['anims']['idle']
    e = a.get(d) or a.get('down') or next(iter(a.values()))
    return e['row'], e.get('col', 0)


def expected_camera(m, map_id, view_art, player_px):
    """Spec 02 §6 per axis, in drawing pixels, before rounding: a map smaller than the view stands in the middle,
    a larger one follows the player and is clamped to the map edges."""
    mp = m['maps'][map_id]
    out = []
    for i in range(2):
        mv, vv = mp['size'][i] * mp['tile'], view_art[i]
        out.append((mv - vv) / 2 if mv <= vv else max(0.0, min(mv - vv, player_px[i] - vv / 2)))
    return out


def shown_figures(dump):
    """Figures on the shown map. Only the test figure may be there: no resident of the instance's space (agents
    system, Spec 03 §4; they live on the project's map lager) may stand in the comparison."""
    fig = [f for f in dump['figures'] if f['map'] == dump['map']]
    assert len(fig) == 1 and fig[0].get('test'), 'only the test figure on %s: %r' % (dump['map'], fig)
    return fig


def setup(m, dump):
    """What the setup puts where: (char, tile, dir) of the figure and the player, independent of the dump's
    positions. The figure is test-1 (spawned facing down), the player keeps the spawn direction of the map."""
    mp = m['maps'][dump['map']]
    spawn_dir = (mp.get('spawns', {}).get('default') or [0, 0, 'down'])[2]
    fig = shown_figures(dump)
    return [
        {'id': 'fig-' + fig[0]['id'], 'char': fig[0]['char'], 'tile': FIGURE, 'dir': 'down'},
        {'id': 'fig-player', 'char': dump['player']['char'], 'tile': PLAYER, 'dir': spawn_dir},
    ]


def reference(m, dump, N):
    """Map at N in device pixels with the sprites of the setup on top (depth order), from build/."""
    mp = m['maps'][dump['map']]
    tile = mp['tile']
    W, H = mp['size'][0] * tile * N, mp['size'][1] * tile * N
    ref = Img(W, H)
    for c in mp['chunks'][str(N)]['ground']:
        ref.blit(Img.load(os.path.join(BUILD, c['file'])), c['x'] * N, c['y'] * N)
    items = setup(m, dump)
    for it in items:
        it['px'] = tile_center(tile, it['tile'])
    items.sort(key=lambda it: (it['px'][1], it['id']))
    sheets = {}
    boxes = []
    for it in items:
        sp = (m['characters'].get(it['char']) or {}).get('sprite') or \
            m['characters'][m['themes'][dump['theme']]['fallback_character']]['sprite']
        f = sp['sheets'][str(N)]
        if f not in sheets:
            sheets[f] = Img.load(os.path.join(BUILD, f))
        cw, ch = sp['cell']
        ax, ay = sp['anchor']
        row, col = anim_cell(sp, 'idle', it['dir'])
        cell = sheets[f].crop(col * cw * N, row * ch * N, cw * N, ch * N)
        x, y = (it['px'][0] - ax) * N, (it['px'][1] - ay) * N
        ref.blit(cell, x, y)
        boxes.append((it['id'], x, y, cw * N, ch * N))
    return ref, boxes, items


def compare(e, dump, shot_path, m=None):
    m = m or repo_manifest(dump.get('theme'))
    N = dump['n']
    tile = m['maps'][dump['map']]['tile']
    ref, boxes, items = reference(m, dump, N)
    shot = Img.load(shot_path)
    # The window in device pixels (content height rounded: 1021.99997 is 1022 rows); the screenshot agrees.
    vw, vh = round(dump['view_dev'][0]), round(dump['view_dev'][1])
    assert vw == shot.w and shot.h - 1 <= vh <= shot.h, 'view %r vs screenshot %dx%d' % (dump['view_dev'], shot.w, shot.h)
    # The mod must report what the setup made (tile anchors), then the camera must follow Spec 02 §6.
    pl = tile_center(tile, PLAYER)
    assert [round(v, 2) for v in dump['player']['pos']] == pl, 'player at %r, tile anchor %r' % (dump['player']['pos'], pl)
    fig = shown_figures(dump)[0]
    fp = tile_center(tile, FIGURE)
    assert fig['pos'] == fp, 'figure at %r, tile anchor %r' % (fig['pos'], fp)
    want = expected_camera(m, dump['map'], [d / N for d in dump['view_dev']], pl)
    cam = dump['camera']
    for i in range(2):
        assert cam[i] == int(cam[i]) and abs(cam[i] - want[i]) <= 0.5, \
            'camera %r, Spec 02 §6 wants %r (to half a drawing pixel)' % (cam, [round(w, 2) for w in want])
    cx, cy = int(cam[0]) * N, int(cam[1]) * N    # map pixel (mx, my) is at screen (mx - cx, my - cy)
    sx0, sy0 = max(0, -cx), max(0, -cy)
    sx1, sy1 = min(vw, shot.w, ref.w - cx), min(vh, shot.h, ref.h - cy)
    assert sx1 > sx0 and sy1 > sy0, 'map not on screen'
    bad = 0
    first = None
    for sy in range(sy0, sy1):
        srow = shot.p[sy * shot.w + sx0: sy * shot.w + sx1]
        my = sy + cy
        rrow = ref.p[my * ref.w + sx0 + cx: my * ref.w + sx1 + cx]
        if [c[:3] for c in srow] != [c[:3] for c in rrow]:
            for i, (a, b) in enumerate(zip(srow, rrow)):
                if a[:3] != b[:3]:
                    bad += 1
                    if first is None:
                        first = (sx0 + i, sy, a[:3], b[:3])
    # every sprite must lie inside the compared area
    for name, x, y, w, h in boxes:
        assert sx0 <= x - cx and x - cx + w <= sx1 and sy0 <= y - cy and y - cy + h <= sy1, \
            '%s outside the compared area' % name
    return {'N': N, 'area': [sx0, sy0, sx1, sy1], 'pixels': (sx1 - sx0) * (sy1 - sy0), 'diff': bad, 'first': first,
            'camera': cam, 'camera_spec': [round(w, 2) for w in want], 'sprites': len(boxes)}


def set_zoom(e, z):
    """The app's zoom lives in settings.json of the instance (read live; S1 Q3)."""
    p = os.path.join(e.home, 'settings.json')
    with open(p) as f:
        s = json.load(f)
    s['zoom'] = z
    with open(p + '.e2e', 'w') as f:
        json.dump(s, f, indent=2)
    os.replace(p + '.e2e', p)


def probe(e, n, zoom=1.0):
    e.clankshire('debug:set:n:%s' % n)
    d = e.wait(lambda: (lambda x: x if x['n'] == n and abs(x['zoom'] - zoom) < 1e-6 else None)(e.dump()), 3,
               what='N = %d, zoom %s' % (n, zoom))
    time.sleep(0.8)                      # images of the new step load, the transition (16 ms) is over
    d = e.dump()
    shots = os.path.join(e.dev_dir, 'shots')       # inside the instance folder (.dev/<INST>/)
    os.makedirs(shots, exist_ok=True)
    path = e.shot(os.path.join(shots, 'pixel_n%d_z%s.png' % (n, zoom)))
    r = compare(e, d, path)
    r['zoom'] = d['zoom']
    print('      Pixelprobe', r)
    assert r['diff'] == 0, 'N=%d zoom %s: %d differing pixels, first %r' % (n, zoom, r['diff'], r['first'])


def test_pixel_probe(e):
    d, _ = e.fresh('testfeld')
    e.clankshire('debug:set:animations:false')
    e.clankshire('debug:set:hide:hud,tags')
    e.clankshire('debug:tp:%d,%d' % PLAYER)
    e.clankshire('debug:spawn:1:stand:%d,%d' % FIGURE)
    d = e.dump()
    tests = [f for f in d['figures'] if f.get('test')]
    assert len(tests) == 1 and tests[0]['tile'] == list(FIGURE), d['figures']
    shown_figures(d)
    assert d['player']['tile'] == list(PLAYER)
    probe(e, 2)
    probe(e, 3)
    try:
        set_zoom(e, 1.2)                 # the zoom must not change the size of a drawing pixel
        probe(e, 2, 1.2)
    finally:
        set_zoom(e, 1.0)
    d = e.wait(lambda: (lambda x: x if x['zoom'] == 1 else None)(e.dump()), 3, what='zoom back to 1')
    assert d['errors'] == [], d['errors']
