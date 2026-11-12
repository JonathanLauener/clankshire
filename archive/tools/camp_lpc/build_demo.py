#!/usr/bin/env python3
"""demo.png: a 20x12 tile camp built only from PROPS and Ground, drawn y-sorted by anchor, saved at 2x.

    python3 -I build_demo.py [out.png]
"""
import os
import random
import sys

sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import px  # noqa: E402
from props import PROPS, Ground  # noqa: E402

OUT = os.path.expanduser('~/herdr-castle/drafts/v2/camp_lpc/demo.png')
W, H, T = 20, 12, 32
TENT = 'tent_pavilion_doorway_red'


def scene():
    g = Ground(W, H, seed=7)
    g.dirt_road([(10, -1), (10, 6.5)], 1)                 # gate road
    g.dirt_blob(10.1, 7.9, 2.7, 1.8)                      # fire circle
    g.dirt_road([(8, 8.4), (3.5, 8.5)], 1)                # to the command tent
    g.dirt_blob(16.6, 6.9, 2.9, 1.2)                      # forge yard
    g.dirt_road([(12.3, 7.6), (14.5, 7.2)], 1)
    g.dirt_blob(3.7, 10.7, 3.3, 1.2)                      # training ground
    g.dirt_road([(10, 9), (10, 13)], 1)                   # south exit
    items = []                                            # (name, x, y, frame) with (x, y) = anchor on the map

    def put(name, x, y, frame=0):
        items.append((name, x, y, frame))

    def put_lb(name, left, bottom, frame=0):              # by left edge and bottom edge
        p = PROPS[name]
        put(name, left + p.anchor[0], bottom - (p.img.h - 1 - p.anchor[1]), frame)

    # forest behind the wall
    for name, x, y in (('tree_oak', 34, 74), ('tree_fir', 108, 70), ('tree_oak_round', 186, 80), ('tree_pine', 252, 66),
                       ('tree_fir', 396, 72), ('tree_oak', 468, 78), ('tree_pine', 548, 64), ('tree_oak_round', 622, 80)):
        put(name, x, y)
    # palisade with a gate gap
    for left in (0, 128):
        put_lb('palisade_wall_4', left, 95)
    put_lb('palisade_wall_1', 256, 95)
    for left in (352, 480):
        put_lb('palisade_wall_4', left, 95)
    put_lb('palisade_wall_1', 608, 95)
    put('torch_standing', 282, 104, 2)
    put('torch_standing', 365, 104, 5)
    # command tent
    put(TENT, 112, 256)
    put('banner_pole_red', 230, 252)
    put('torch_standing', 58, 266, 1)
    put('torch_standing', 168, 266, 6)
    # armoury left of the gate
    put('weapon_rack_polearms', 250, 130)
    put('barrel_arrows', 284, 133)
    # stores right of the gate
    put('notice_board', 372, 140)
    put('crate_stack', 418, 140)
    put('barrel_group', 398, 186)
    put('sack_pile', 438, 192)
    put('crate_tilted', 372, 196)
    # fire circle
    put('campfire_stone_ring', 322, 254, 1)
    put('bench_long', 322, 212)
    put('stump_seat', 272, 258)
    put('stump_seat', 372, 254)
    put('log_mossy', 318, 298)
    put('cauldron_iron', 366, 290)
    put('table_long', 442, 268)
    put('stool_round', 420, 250)
    put('stool_round', 464, 290)
    # forge yard
    put('forge_dome_lit', 590, 200, 0)
    put('bellows', 537, 198)
    put('anvil_on_stump', 538, 230)
    put('quench_tub', 594, 238)
    put('workbench_tools', 506, 164)
    put('tool_rack_hammers', 484, 228)
    put('coal_pile_small', 630, 222)
    put('log_pile_small', 624, 262)
    # sleeping tent
    put('tent_ridge_canvas', 548, 383)
    put('rock_boulder', 628, 372)
    put('bush_leafy', 630, 318)
    # training ground
    put('stave_rack', 22, 312)
    put('target_tripod_arrows', 60, 344)
    put('target_straw_bale', 96, 322)
    put('arrows_in_ground', 122, 366)
    put('training_dummy_scarecrow', 164, 350)
    put('weapon_rack_wide_empty', 214, 318)
    put('bush_dark', 22, 376)
    # well and cart by the south exit
    put('well_windlass', 428, 378)
    put('bucket_wood_water', 388, 372)
    put('handcart', 262, 378)
    put('bush_dense', 26, 120)
    put('flowers_white', 24, 246)
    put('fern', 196, 106)
    put('grass_tuft_tall', 452, 104)
    put('rock_tiny', 300, 230)
    put('mushrooms_brown', 606, 300)

    # small plants on open grass: only where no pixel of the props placed above is in the way
    rnd = random.Random(11)
    PW, PH = W * T, H * T
    used = bytearray(PW * PH)
    def mark(name, x, y, grow=0):
        p = PROPS[name]
        ox, oy = x - p.anchor[0], y - p.anchor[1]
        for j in range(p.img.h):
            for i in range(p.img.w):
                if p.img.p[j * p.img.w + i][3]:
                    for yy in range(max(0, oy + j - grow), min(PH, oy + j + grow + 1)):
                        for xx in range(max(0, ox + i - grow), min(PW, ox + i + grow + 1)):
                            used[yy * PW + xx] = 1
    for name, x, y, _ in items:
        mark(name, x, y)
    deco = ['grass_tuft'] * 5 + ['grass_tuft_wide'] * 4 + ['grass_tuft_tall'] * 3 + ['flowers_white'] * 3 + ['fern', 'plant_broadleaf', 'rock_tiny', 'mushrooms_brown']
    placed = 0
    for _ in range(4000):
        if placed >= 34:
            break
        x, y = rnd.randint(6, PW - 6), rnd.randint(104, PH - 2)
        tx, ty = x // T, (y - 4) // T
        if any(g.is_dirt(tx + i, ty + j) for j in (-1, 0, 1) for i in (-1, 0, 1)):
            continue
        name = rnd.choice(deco)
        p = PROPS[name]
        x0, y0 = x - p.anchor[0] - 3, y - p.anchor[1] - 3
        x1, y1 = x0 + p.img.w + 6, y0 + p.img.h + 6
        if x0 < 0 or y0 < 0 or x1 > PW or y1 > PH:
            continue
        if any(used[yy * PW + xx] for yy in range(y0, y1) for xx in range(x0, x1)):
            continue
        put(name, x, y)
        mark(name, x, y, grow=5)
        placed += 1
    return g, items, placed


def render(night=False):
    g, items, _ = scene()
    img = g.render()
    for name, x, y, frame in sorted(items, key=lambda it: (it[2], it[1])):       # y-sort by anchor
        p = PROPS[name]
        img.blit(p.frames[frame % len(p.frames)], x - p.anchor[0], y - p.anchor[1])
    return img


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else OUT
    os.makedirs(os.path.dirname(out), exist_ok=True)
    render().scale(2).save(out)
    print(out)
