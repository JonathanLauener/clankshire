"""props: small props and furniture of the own-art mercenary camp (top-down 3/4 view, 32 px tiles).

    import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
    from props import PROPS            # dict[str, px.Prop]
    p = PROPS['campfire']              # p.img, p.frames, p.anchor, p.footprint, p.light, p.tags

Every prop follows the Prop contract of drafts/v2/BRIEF.md:
  anchor     ground contact point (centre of the base, lowest row that touches the ground); y-sort by it
  footprint  blocked tiles (w, h); (0, 0) = walk-through (bedroll)
  frames     looping animation where something burns or waves (campfire 4, torch_pole 4, brazier 4, banner_pole 3)
  light      (dx, dy, radius_tiles, '#colour') relative to the anchor where something glows
  tags       'seat', 'table', 'work:forge', 'work:read', 'work:plan', 'work:train', 'work:cook', 'light', ...

The art is drawn in neutral daylight (night grading is the compositor's job); the soft ground shadow at the
bottom-right is part of the image. Fences: `fence_h` = post at the anchor + rails one tile to the right,
`fence_v` = post at the anchor + rails one tile up the screen, `fence_post` closes a run.

Run this file to rebuild drafts/v2/camp_own/props-sheet.png and props-demo.png.
"""
import math
import os
import sys

sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from px import Img, text, col, mix  # noqa: E402
import props_store  # noqa: E402
import props_camp  # noqa: E402
import props_forge  # noqa: E402
import props_arms  # noqa: E402
import props_light  # noqa: E402

OUT_DIR = '/tmp/camp_own_demo'

PROPS = {}
for _mod in (props_camp, props_store, props_forge, props_arms, props_light):
    for _p in _mod.build():
        assert _p.name not in PROPS, _p.name
        PROPS[_p.name] = _p

GROUPS = [
    ('FIRE AND LIGHT', ['campfire', 'torch_pole', 'brazier', 'lantern_post', 'cooking_tripod_pot']),
    ('SEATS AND TABLES', ['log_bench_h', 'log_bench_v', 'stool', 'stump_seat', 'chair', 'table_small', 'map_table']),
    ('STORAGE AND SUPPLIES', ['crate', 'crate_stack', 'barrel', 'barrel_lying', 'barrel_water', 'bucket', 'sack_pile',
                              'hay_bale', 'firewood_pile', 'chest_closed', 'chest_open', 'keg_mugs', 'handcart']),
    ('FORGE', ['anvil_stump', 'smith_tool_rack', 'quench_trough', 'coal_pile_shovel', 'grindstone', 'bellows']),
    ('ARMS AND TRAINING', ['weapon_rack', 'spear_bundle', 'armor_stand', 'shields_leaning', 'training_dummy',
                           'archery_target', 'arrow_bucket']),
    ('FLAGS', ['banner_pole', 'pennant_line']),
    ('CAMP LIFE', ['bedroll', 'laundry_line', 'signpost_blank', 'notice_board']),
    ('FENCES', ['fence_h', 'fence_v', 'fence_post']),
]

GRASS = col('#587a4d')
GRASS_D = col('#4c6c45')
GRASS_L = col('#688a57')
DIRT = col('#8b7355')
DIRT_D = col('#77614a')
DIRT_L = col('#9c8464')


def figure_ghost(alpha=70):
    """Size marker for a 24x42 figure. Only a flat silhouette to judge proportions, not a character."""
    im = Img(26, 44)
    c = (24, 20, 34, alpha)
    im.ellipse(13, 12, 11, 11, c)
    im.rect(6, 22, 14, 14, c)
    im.rect(4, 24, 2, 9, c)
    im.rect(20, 24, 2, 9, c)
    im.rect(8, 36, 4, 7, c)
    im.rect(14, 36, 4, 7, c)
    return im


# ----------------------------------------------------------------------------- sheet
def render_sheet(scale=3, max_w=640):
    """Every prop at `scale` on grass, grouped and labelled; animated props show all frames."""
    lab = 2                              # label font scale in final pixels
    cw = lambda s: (len(s) * 4 * lab + scale - 1) // scale  # noqa: E731  label width in art px
    pad = 7
    rows = []                            # (kind, payload, height)
    for title, names in GROUPS:
        rows.append(('title', title, 12))
        line, x, hmax = [], 30 + pad, 0
        for n in names:
            p = PROPS[n]
            fw = sum(f.w for f in p.frames) + 3 * (len(p.frames) - 1)
            w = max(fw, cw(n)) + pad
            if line and x + w > max_w:
                rows.append(('line', line, hmax + 13))
                line, x, hmax = [], 30 + pad, 0
            line.append((p, x, w))
            x += w
            hmax = max(hmax, p.img.h, 44)
        if line:
            rows.append(('line', line, hmax + 13))
    H = sum(r[2] for r in rows) + 18
    art = Img(max_w, H, GRASS)
    # quiet grass texture so the sheet is not a flat colour
    import random
    r = random.Random(3)
    for _ in range(max_w * H // 60):
        x, y = r.randrange(max_w), r.randrange(H)
        art.set(x, y, GRASS_D if r.random() < 0.6 else GRASS_L)
    labels = []
    y = 16
    gh = figure_ghost()
    first_line = False
    for kind, payload, h in rows:
        if kind == 'title':
            art.rect(0, y + 1, max_w, 9, mix(GRASS, '#1a1620', 0.45))
            labels.append((6, y + 3, payload, '#eee8e6', 2))
            first_line = True
        else:
            base = y + h - 11
            if first_line:
                art.blit(gh, 5, base - gh.h + 1)
                first_line = False
            for p, x, w in payload:
                fx = x
                for f in p.frames:
                    art.blit(f, fx, base - f.h + 1 + (f.h - 1 - p.anchor[1]) - (p.img.h - 1 - p.anchor[1]))
                    fx += f.w + 3
                labels.append((x, base + 4, p.name + (' x%d' % len(p.frames) if len(p.frames) > 1 else ''), '#e9e4d8', lab))
        y += h
    big = art.scale(scale)
    text(big, 6 * scale, 4 * scale, 'CAMP PROPS  -  %d PROPS AT %dX  -  SHADED SILHOUETTE = FIGURE SIZE 24X42' % (len(PROPS), scale),
         '#eee8e6', 3)
    for x, yy, s, c, sc in labels:
        text(big, x * scale, yy * scale, s, c, sc)
    return big


# ----------------------------------------------------------------------------- demo
def _noise(seed, w, h, cell=9):
    """Smooth value noise in 0..1 (bilinear over a coarse random grid)."""
    import random
    r = random.Random(seed)
    gw, gh = w // cell + 3, h // cell + 3
    grid = [[r.random() for _ in range(gw)] for _ in range(gh)]

    def at(x, y):
        fx, fy = x / cell, y / cell
        ix, iy = int(fx), int(fy)
        tx, ty = fx - ix, fy - iy
        a = grid[iy][ix] * (1 - tx) + grid[iy][ix + 1] * tx
        b = grid[iy + 1][ix] * (1 - tx) + grid[iy + 1][ix + 1] * tx
        return a * (1 - ty) + b * ty
    return at


def ground(w, h, patches, seed=5):
    """Plain grass with trodden dirt patches (ellipses: cx, cy, rx, ry). Deliberately simple: the real
    terrain comes from the terrain library."""
    import random
    r = random.Random(seed)
    g = Img(w, h, GRASS)
    big = _noise(seed + 1, w, h, 24)
    for y in range(h):                                            # broad lighter / darker drifts
        for x in range(w):
            v = big(x, y)
            if v > 0.62 and (x + y) % 2 == 0:
                g.set(x, y, GRASS_L)
            elif v < 0.36 and (x + y) % 2 == 0:
                g.set(x, y, GRASS_D)
    for _ in range(w * h // 55):
        x, y = r.randrange(w), r.randrange(h)
        c = GRASS_D if r.random() < 0.55 else GRASS_L
        g.set(x, y, c)
        if r.random() < 0.35:
            g.set(x, y - 1, c)
    nz = _noise(seed + 2, w, h, 9)
    dirt = set()
    for (cx, cy, rx, ry) in patches:
        for yy in range(max(0, int(cy - ry) - 6), min(h, int(cy + ry) + 7)):
            for xx in range(max(0, int(cx - rx) - 6), min(w, int(cx + rx) + 7)):
                d = math.sqrt(((xx + 0.5 - cx) / rx) ** 2 + ((yy + 0.5 - cy) / ry) ** 2)
                if d + (nz(xx, yy) - 0.5) * 0.34 <= 1.0:
                    dirt.add((xx, yy))
    for (xx, yy) in dirt:
        edge = sum((xx + dx, yy + dy) not in dirt for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2)))
        g.set(xx, yy, DIRT_D if edge else DIRT)
    for (xx, yy) in dirt:                                         # shaded rim where the turf drops to bare earth
        if (xx, yy - 1) not in dirt:
            g.set(xx, yy - 1, mix(GRASS_D, '#2e3d2a', 0.4))
    for _ in range(w * h // 60):                                  # speckle, pebbles, trodden marks
        x, y = r.randrange(w), r.randrange(h)
        if (x, y) in dirt and (x + 1, y) in dirt:
            if r.random() < 0.55:
                g.set(x, y, DIRT_D)
                if r.random() < 0.4:
                    g.set(x + 1, y, DIRT_D)
            else:
                g.set(x, y, DIRT_L)
                if r.random() < 0.3:
                    g.set(x + 1, y, DIRT_L)
    for _ in range(w * h // 700):                                 # grass tufts, also creeping onto the dirt edge
        x, y = r.randrange(w), r.randrange(h)
        if (x, y) in dirt and all((x + dx, y + dy) in dirt for dx, dy in ((6, 0), (-6, 0), (0, 6), (0, -6))):
            continue
        for dx, dy, c in ((0, 0, GRASS_D), (-1, -1, GRASS_L), (1, -1, GRASS_L), (0, -2, GRASS_L), (-2, 0, GRASS_D), (2, 0, GRASS_D)):
            g.set(x + dx, y + dy, c)
    return g


def place(items):
    """items: (name, x, y[, frame]) with x, y = map position of the anchor. Returns them y-sorted."""
    out = []
    for it in items:
        name, x, y = it[0], it[1], it[2]
        frame = it[3] if len(it) > 3 else 0
        out.append((y, x, name, frame))
    return sorted(out)


def render_demo(scale=2):
    T = 32
    W, H = 30 * T, 12 * T
    centres = [(5.0, 6.4), (15.0, 6.5), (25.0, 6.4)]
    patches = [(cx * T, (cy + 0.5) * T, 4.1 * T, 3.9 * T) for cx, cy in centres]
    g = ground(W, H, patches)
    V = [
        # ---- 1: forge corner (tile offsets from the vignette centre)
        [('fence_h', -3.9, -3.5), ('fence_h', -2.9, -3.5), ('fence_h', -1.9, -3.5), ('fence_h', -0.9, -3.5),
         ('fence_h', 0.1, -3.5), ('fence_h', 1.1, -3.5), ('fence_h', 2.1, -3.5), ('fence_post', 3.1, -3.5),
         ('fence_v', -3.9, -2.5), ('fence_v', -3.9, -1.5), ('fence_v', -3.9, -0.5),
         ('barrel', -3.0, -2.5), ('smith_tool_rack', -1.5, -2.5), ('coal_pile_shovel', 0.4, -2.3),
         ('brazier', 1.75, -2.2, 1), ('bellows', 2.9, -1.8), ('firewood_pile', 3.3, -0.3),
         ('grindstone', -2.5, -0.3), ('anvil_stump', -0.2, 0.0), ('quench_trough', 1.6, 0.4),
         ('barrel_water', 2.9, 1.1), ('bucket', 0.9, 1.3), ('stool', -1.5, 1.1),
         ('crate_stack', -2.6, 2.3), ('barrel', -1.45, 2.6), ('torch_pole', -3.7, 1.5, 2),
         ('sack_pile', 2.3, 2.7), ('crate', 3.4, 2.2), ('hay_bale', 0.3, 3.3), ('lantern_post', 3.9, -2.4)],
        # ---- 2: campfire circle
        [('campfire', 0.0, 0.45, 0), ('log_bench_h', 0.0, -1.2), ('log_bench_h', 0.05, 2.3),
         ('log_bench_v', -1.9, 1.35), ('log_bench_v', 1.9, 1.35),
         ('stump_seat', -1.75, -0.9), ('stool', 1.7, -0.9),
         ('banner_pole', -0.2, -3.0, 1), ('keg_mugs', -2.7, -2.4), ('barrel', -3.5, -1.7), ('barrel_lying', -1.5, -2.9),
         ('cooking_tripod_pot', 2.6, -2.0), ('bucket', 1.6, -2.4), ('firewood_pile', 3.5, -0.6),
         ('sack_pile', 3.3, 0.9), ('spear_bundle', -3.3, 0.4), ('lantern_post', 3.1, 2.4),
         ('bedroll', -3.0, 2.4), ('bedroll', -2.7, 3.4), ('handcart', 1.6, 3.6), ('hay_bale', -0.5, 3.5),
         ('crate', 3.6, 3.3), ('torch_pole', -3.9, -3.2, 0)],
        # ---- 3: map-table corner
        [('pennant_line', 0.0, -3.4), ('notice_board', -2.6, -2.3), ('chest_open', 2.2, -2.5), ('chest_closed', 3.1, -2.0),
         ('lantern_post', -1.25, -1.3), ('chair', 0.2, -1.0), ('map_table', 0.2, 0.2),
         ('stool', -1.35, 0.7), ('stool', 1.75, 0.6), ('armor_stand', -3.1, -0.4), ('weapon_rack', 3.0, 0.3),
         ('crate_stack', 3.2, -0.9), ('shields_leaning', 2.9, 1.7), ('barrel', 3.9, 1.3),
         ('table_small', -2.4, 2.1), ('chair', -2.4, 1.15), ('signpost_blank', -3.8, 2.9),
         ('training_dummy', 0.4, 3.2), ('archery_target', 1.8, 3.5), ('arrow_bucket', 2.75, 3.3),
         ('spear_bundle', -3.9, 1.0), ('brazier', 1.3, -2.6, 2), ('laundry_line', -1.6, 4.3)],
    ]
    items = []
    for (cx, cy), vs in zip(centres, V):
        for it in vs:
            items.append((it[0], (cx + it[1]) * T, (cy + it[2]) * T) + tuple(it[3:]))
    for y, x, name, frame in place(items):
        p = PROPS[name]
        f = p.frames[frame % len(p.frames)]
        g.blit(f, round(x) - p.anchor[0], round(y) - p.anchor[1])
    big = g.scale(scale)
    for (cx, cy), s in zip(centres, ('FORGE CORNER', 'CAMPFIRE CIRCLE', 'MAP TABLE CORNER')):
        text(big, int((cx - 4.6) * T) * scale, 7 * scale, s, '#eee8e6', 2)
    text(big, 8 * scale, (H - 7) * scale, 'PROPS-DEMO  -  2X (REAL ON-SCREEN SIZE)  -  DAYLIGHT COLOURS, NO NIGHT GRADING  -  Y-SORTED BY ANCHOR',
         '#dfe6d2', 2)
    return big


if __name__ == '__main__':
    os.makedirs(OUT_DIR, exist_ok=True)
    render_sheet().save(os.path.join(OUT_DIR, 'props-sheet.png'))
    render_demo().save(os.path.join(OUT_DIR, 'props-demo.png'))
    print(len(PROPS), 'props')
    for n, p in PROPS.items():
        print(' ', p, 'frames=%d' % len(p.frames), 'light=%s' % (p.light,), p.tags)
