"""terrain: own-art terrain and large structures for the mercenary camp (top-down 3/4 view, 32 px tiles).

    import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
    from terrain import Ground, PROPS, draw_scene

    g = Ground(20, 12, seed=7)          # tile units everywhere
    g.dirt_blob(10, 7, 4, 2.5); g.dirt_road([(10, 0), (10, 7)], 2); g.stone_area(2, 5, 4, 2)
    img = g.render()                    # opaque px.Img, w*32 x h*32, same seed -> same ground
    draw_scene(img, [('tent_small_tan', 200, 300), ('tree_oak', 90, 280)])   # y-sorted by anchor

PROPS maps lower_snake_case names to px.Prop (anchor = ground contact point, footprint in tiles, light where
something glows, frames for the forge fire). Everything here is original art drawn by code:
terrain_ground.py (ground), terrain_structs.py (palisade, gate, tents, pavilion, tower, forge, well),
terrain_nature.py (trees, bushes, rocks, small growth), terrain_util.py (shared drawing helpers).

Run this file to rebuild the three deliverables in drafts/v2/camp_own/.
"""
import sys
import time

sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..'))
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from px import Img, col, text, Prop  # noqa: E402
from terrain_ground import Ground, sample_ground  # noqa: E402,F401
from terrain_util import CANVAS, BLUE, TILE  # noqa: E402
import terrain_structs as S  # noqa: E402
import terrain_nature as N  # noqa: E402

OUT = '/tmp/camp_own_demo/'
GRASS_BG = '#587a49'


def build_props():
    props = [
        # ----- palisade
        S.palisade_h('palisade_h', 8, seed=3),
        S.palisade_h('palisade_h_b', 8, seed=14),
        S.palisade_h('palisade_h_short', 4, seed=8),
        S.palisade_v('palisade_v', seed=5),
        S.palisade_corner('palisade_corner_nw', 'w', seed=9),
        S.palisade_corner('palisade_corner_ne', 'e', seed=10),
        S.palisade_corner('palisade_corner_sw', 'w', seed=12),
        S.palisade_corner('palisade_corner_se', 'e', seed=13),
        S.palisade_gate_open('palisade_gate_open'),
        # ----- tents
        S.tent_small('tent_small_tan', CANVAS, seed=1),
        S.tent_small('tent_small_blue', BLUE, seed=5),
        S.tent_round('tent_round_medium'),
        S.pavilion_commander('pavilion_commander'),
        # ----- buildings
        S.watchtower('watchtower'),
        S.forge_shed('forge_shed'),
        S.forge_shed('forge_shed_roof', part='roof'),
        S.forge_shed('forge_shed_furnace', part='furnace'),
        S.forge_shed('forge_shed_bellows', part='bellows'),
        S.well('well_stone'),
        # ----- trees
        N.tree_oak('tree_oak'),
        N.tree_pine('tree_pine'),
        N.tree_dead('tree_dead'),
        N.tree_birch('tree_birch'),
        # ----- bushes, rocks, wood
        N.bush('bush_round', 'round', 1),
        N.bush('bush_berry', 'berry', 2),
        N.bush('bush_small', 'small', 3),
        N.bush('bush_wide', 'wide', 4),
        N.rock('rock_large', 'large', 1),
        N.rock('rock_mossy', 'mossy', 2),
        N.rock('rock_medium', 'medium', 3),
        N.rock('rock_small', 'small', 4),
        N.stump('stump'),
        N.log_fallen('log_fallen'),
        # ----- small growth and ground decals
        N.grass_tall('grass_tall', False, 1),
        N.grass_tall('grass_tall_dry', True, 2),
        N.flowers('flowers_red', 'red', 1),
        N.flowers('flowers_white', 'white', 2),
        N.flowers('flowers_blue', 'blue', 3),
        N.mushrooms('mushrooms_red', 'red', 1),
        N.mushrooms('mushrooms_brown', 'brown', 2),
        N.fern('fern'),
        N.puddle('puddle', False, 3),
        N.puddle('puddle_small', True, 5),
    ]
    return {p.name: p for p in props}


PROPS = build_props()


def draw_scene(img, placements, props=None):
    """Draw props onto img, y-sorted by anchor. placements: (name, x, y) with x, y = map pixel of the anchor.
    Flat ground decals (tag 'ground') are drawn first."""
    props = props or PROPS
    order = sorted(placements, key=lambda q: (0 if 'ground' in props[q[0]].tags else 1, q[2], q[1]))
    for name, x, y in order:
        p = props[name]
        img.blit(p.img, int(x) - p.anchor[0], int(y) - p.anchor[1])
    return img


# ----------------------------------------------------------------------------- deliverables
def make_ground(path=OUT + 'terrain-ground.png'):
    img = sample_ground().render()
    img.scale(2).save(path)
    return path


def make_sheet(path=OUT + 'terrain-sheet.png', scale=3, max_w=560):
    """Every prop at 3x on a grass colour, labelled, with a small mark at the anchor."""
    items = sorted(PROPS.values(), key=lambda p: (-p.img.h, p.name))
    gap, lab = 8, 9
    x = y = gap
    row_h = 0
    pos = []
    for p in items:
        w = max(p.img.w, len(p.name) * 4 * 2 // scale + 2)
        if x + w + gap > max_w and x > gap:
            x, y, row_h = gap, y + row_h + lab + gap, 0
        pos.append((x, y, w))
        x += w + gap
        row_h = max(row_h, p.img.h)
    H = y + row_h + lab + gap
    out = Img(max_w, H, GRASS_BG)
    rows = {}
    for (px_, py_, w), p in zip(pos, items):
        rows.setdefault(py_, []).append(p.img.h)
    for (px_, py_, w), p in zip(pos, items):
        rh = max(rows[py_])
        out.blit(p.img, px_ + (w - p.img.w) // 2, py_ + rh - p.img.h)
    out = out.scale(scale)
    for (px_, py_, w), p in zip(pos, items):
        rh = max(rows[py_])
        tx = px_ * scale
        ty = (py_ + rh + 3) * scale
        text(out, tx + 1, ty + 1, p.name, '#1f2a1c', 2)
        text(out, tx, ty, p.name, '#f4f1e4', 2)
        fp = '%dx%d' % p.footprint
        text(out, tx, ty + 12, fp + (' light' if p.light else '') + (' anim' if len(p.frames) > 1 else ''), '#bcd09a', 1)
    out.save(path)
    return path


def demo_ground(seed=11):
    g = Ground(20, 12, seed)
    g.dirt_road([(10, 1.2), (10, 4.0), (9.6, 6.4)], 2.3)                     # in through the gate
    g.dirt_blob(9.4, 6.6, 3.3, 2.1)                                          # the yard round the well
    g.dirt_road([(8.6, 6.4), (6.2, 6.9), (3.4, 7.0)], 1.5)                   # to the forge
    g.dirt_road([(10.6, 6.9), (13.0, 8.6), (15.9, 9.9), (15.9, 12)], 1.5)    # to the pavilion
    g.dirt_road([(9.2, 7.4), (8.3, 9.6), (6.0, 10.4), (5.4, 12)], 1.1)       # down between the tents
    g.stone_area(1.35, 4.55, 4.3, 2.45)                                      # forge floor
    return g


def demo_placements():
    P = []
    T = TILE
    # ----- palisade along the top with the gate in the middle, corners and side walls
    wall_y = 68
    P.append(('palisade_corner_nw', 16, wall_y))
    for i, x in enumerate((32, 96, 160, 224)):
        P.append(('palisade_h' if i % 2 == 0 else 'palisade_h_b', x + 32, wall_y))
    P.append(('palisade_gate_open', 256 + 64, wall_y))
    for i, x in enumerate((384, 448, 512)):
        P.append(('palisade_h_b' if i % 2 == 0 else 'palisade_h', x + 32, wall_y))
    P.append(('palisade_h_short', 576 + 16, wall_y))
    P.append(('palisade_corner_ne', 608 + 16, wall_y))
    for r in range(3, 13):
        P.append(('palisade_v', 16, r * T + 4))
        P.append(('palisade_v', 624, r * T + 4))
    # ----- buildings
    P.append(('forge_shed', 112, 222))
    P.append(('watchtower', 444, 190))
    P.append(('well_stone', 300, 218))
    P.append(('pavilion_commander', 506, 376))
    P.append(('tent_small_tan', 84, 318))
    P.append(('tent_small_blue', 132, 372))
    P.append(('tent_round_medium', 280, 372))
    # ----- trees
    P.append(('tree_oak', 236, 164))
    P.append(('tree_pine', 584, 214))
    P.append(('tree_birch', 388, 318))
    P.append(('tree_dead', 548, 150))
    P.append(('tree_pine', 44, 392))
    # ----- seats round the yard, rocks, bushes
    P.append(('log_fallen', 330, 266))
    P.append(('stump', 262, 246))
    P.append(('rock_large', 392, 132))
    P.append(('rock_medium', 204, 300))
    P.append(('rock_small', 352, 344))
    P.append(('rock_mossy', 590, 252))
    P.append(('bush_round', 262, 96))
    P.append(('bush_berry', 520, 104))
    P.append(('bush_wide', 196, 250))
    P.append(('bush_small', 380, 100))
    P.append(('bush_round', 596, 300))
    P.append(('bush_small', 46, 262))
    # ----- small growth
    P.append(('grass_tall', 408, 148))
    P.append(('grass_tall', 216, 322))
    P.append(('grass_tall_dry', 604, 124))
    P.append(('grass_tall', 40, 300))
    P.append(('grass_tall_dry', 372, 376))
    P.append(('flowers_red', 420, 286))
    P.append(('flowers_white', 190, 342))
    P.append(('flowers_blue', 350, 304))
    P.append(('flowers_white', 566, 118))
    P.append(('mushrooms_red', 252, 176))
    P.append(('mushrooms_brown', 600, 226))
    P.append(('fern', 210, 176))
    P.append(('fern', 404, 330))
    P.append(('puddle', 318, 132))
    P.append(('puddle_small', 222, 226))
    return P


def make_demo(path=OUT + 'terrain-demo.png'):
    img = demo_ground().render()
    draw_scene(img, demo_placements())
    img.scale(2).save(path)
    return path


def main():
    t = time.time()
    print(len(PROPS), 'props')
    for name, p in PROPS.items():
        print('  %-22s %3dx%-3d anchor=%s footprint=%s%s%s' % (name, p.img.w, p.img.h, p.anchor, p.footprint,
              ' light=%s' % (p.light,) if p.light else '', ' frames=%d' % len(p.frames) if len(p.frames) > 1 else ''))
    print(make_ground())
    print(make_sheet())
    print(make_demo())
    print('done in %.1f s' % (time.time() - t))


if __name__ == '__main__':
    main()
