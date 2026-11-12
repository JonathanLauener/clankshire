"""camp_lpc.props: a mercenary-camp prop library cut from openly licensed LPC-style tile sheets.

    import os, sys; sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools/camp_lpc'))
    from props import PROPS, Ground            # PROPS: dict[str, px.Prop]

Every prop is cut (never redrawn) from a sheet in assets/tiles/<pack>/; SOURCES[name] names the pack, and
drafts/v2/camp_lpc/CREDITS.md lists author, licence and URL per pack. A few props are assembled from several
cut pieces (tent with doorway, banner on a pole, palisade runs, cooking fire); those are marked 'composite'.
Sheets are only ever read as images.
"""
import os
import sys

sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import px  # noqa: E402
import cutlib  # noqa: E402
from grade import mute  # noqa: E402
from ground import Ground  # noqa: E402,F401  (re-exported)

DECO = 'lpc_medieval_village_decorations/decorations-medieval.png'
FENCE = 'lpc_medieval_village_decorations/fence_medieval.png'
SMITH = 'lpc_blacksmith/blacksmith-smelter.png'
CONT = 'lpc_containers/container.png'
ROCKS = 'lpc_rocks/rocks.png'
TREES = 'lpc_trees/trees-green.png'
PLANTS = 'lpc_flowers_plants_fungi_wood/plants.png'
TORCH = 'lpc_animated_torch/animated_torch.png'

TORCH_LIGHT = '#ff9a2e'

PROPS = {}
SOURCES = {}   # prop name -> pack folder (see CREDITS.md)
NOTES = {}     # prop name -> 'composite' / 'recoloured' remarks
CUTS = {}      # prop name -> [(sheet, x, y, w, h)] rectangle cuts (checked for art continuing past the border)
UNGRADED = {}  # prop name -> first frame in sheet colours (for building composites before the grade)
SEEDS = {}     # prop name -> [(sheet, x, y, w, h)] bounding boxes of flood-filled cuts (complete by construction)


# ----------------------------------------------------------------------------------------------- cutting
def _component(sheet, sx, sy, gap=1, alpha_min=1):
    """Pixels of the connected opaque region nearest to (sx, sy) -> (Img, x0, y0)."""
    W, H, P = sheet.w, sheet.h, sheet.p
    if P[sy * W + sx][3] < alpha_min:                      # walk outwards to the nearest opaque pixel
        found = None
        for r in range(1, 24):
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) != r:
                        continue
                    x, y = sx + dx, sy + dy
                    if 0 <= x < W and 0 <= y < H and P[y * W + x][3] >= alpha_min:
                        found = (x, y)
                        break
                if found:
                    break
            if found:
                break
        assert found, 'no art near seed %r' % ((sx, sy),)
        sx, sy = found
    r = gap + 1
    seen = {(sx, sy)}
    stack = [(sx, sy)]
    while stack:
        cx, cy = stack.pop()
        for dy in range(-r, r + 1):
            ny = cy + dy
            if ny < 0 or ny >= H:
                continue
            for dx in range(-r, r + 1):
                nx = cx + dx
                if 0 <= nx < W and (nx, ny) not in seen and P[ny * W + nx][3] >= alpha_min:
                    seen.add((nx, ny))
                    stack.append((nx, ny))
    x0 = min(p[0] for p in seen)
    y0 = min(p[1] for p in seen)
    x1 = max(p[0] for p in seen)
    y1 = max(p[1] for p in seen)
    out = px.Img(x1 - x0 + 1, y1 - y0 + 1)
    for (x, y) in seen:
        out.p[(y - y0) * out.w + (x - x0)] = P[y * W + x]
    return out, x0, y0


def seed(rel, x, y, gap=1, name=None):
    """Cut the single object under/near pixel (x, y): only its own connected pixels, trimmed."""
    img, x0, y0 = _component(cutlib.load(rel), x, y, gap)
    if name:
        SEEDS.setdefault(name, []).append((rel, x0, y0, img.w, img.h))
    return img


def rect(rel, x, y, w, h, erase=(), name=None, trim=True):
    """Cut a pixel rectangle (optionally blanking sub-rectangles given in sheet coordinates), trimmed."""
    img = cutlib.load(rel).crop(x, y, w, h)
    for (ex, ey, ew, eh) in erase:
        img.rect(ex - x, ey - y, ew, eh, px.CLEAR)
    if not trim:
        if name:
            CUTS.setdefault(name, []).append((rel, x, y, w, h))
        return img
    out, dx, dy = cutlib.trim(img)
    if name:
        CUTS.setdefault(name, []).append((rel, x + dx, y + dy, out.w, out.h))
    return out


def frames_rect(rel, rects, name=None):
    """Same-sized animation frames: cut each rect, then trim all of them to their common bounding box."""
    raw = [cutlib.load(rel).crop(*r) for r in rects]
    x0 = y0 = 10 ** 6
    x1 = y1 = -1
    for im in raw:
        b = im.bbox()
        if b:
            x0, y0, x1, y1 = min(x0, b[0]), min(y0, b[1]), max(x1, b[2]), max(y1, b[3])
    if name:
        for r in rects:
            CUTS.setdefault(name, []).append((rel, r[0] + x0, r[1] + y0, x1 - x0 + 1, y1 - y0 + 1))
    return [im.crop(x0, y0, x1 - x0 + 1, y1 - y0 + 1) for im in raw]


def solid_anchor(img, alpha_min=200):
    """Ground contact point: bottom centre of the solid pixels (soft drop shadows are ignored)."""
    xs = [i % img.w for i, c in enumerate(img.p) if c[3] >= alpha_min]
    ys = [i // img.w for i, c in enumerate(img.p) if c[3] >= alpha_min]
    if not xs:
        return (img.w // 2, img.h - 1)
    return ((min(xs) + max(xs)) // 2, max(ys))


def add(name, img, pack, footprint=(1, 1), tags=(), anchor=None, frames=None, light=None, note=None):
    assert name not in PROPS, name
    UNGRADED[name] = frames[0] if frames else img
    if frames:
        frames = [mute(f.copy()) for f in frames]
        img = frames[0]
    else:
        img = mute(img.copy())
    if anchor is None:
        anchor = solid_anchor(img)
    PROPS[name] = px.Prop(name, img, anchor=anchor, footprint=footprint, frames=frames, light=light, tags=tags)
    SOURCES[name] = pack
    if note:
        NOTES[name] = note
    return PROPS[name]


def _pack(rel):
    return rel.split('/')[0]


def S(name, rel, x, y, footprint=(1, 1), tags=(), gap=1, **kw):
    """Shorthand: one seeded cut -> one prop."""
    return add(name, seed(rel, x, y, gap, name=name), _pack(rel), footprint, tags, **kw)


def R(name, rel, x, y, w, h, footprint=(1, 1), tags=(), erase=(), **kw):
    """Shorthand: one rectangle cut -> one prop."""
    return add(name, rect(rel, x, y, w, h, erase, name=name), _pack(rel), footprint, tags, **kw)


def stack(layers, w, h):
    """Composite [(img, x, y), ...] bottom to top on a transparent w x h canvas, then trim."""
    out = px.Img(w, h)
    for im, x, y in layers:
        out.blit(im, x, y)
    return cutlib.trim(out)[0]


# ----------------------------------------------------------------------------------------------- tents
def _tents():
    open_pav = seed(DECO, 100, 1650, name='tent_pavilion_open')
    add('tent_pavilion_open', open_pav, _pack(DECO), (6, 3), ('tent', 'shelter', 'big'))
    add('tent_pavilion_closed', seed(DECO, 320, 1650, name='tent_pavilion_closed'), _pack(DECO), (4, 3), ('tent', 'big'))
    add('tent_ridge_canvas', seed(DECO, 448, 1800, name='tent_ridge_canvas'), _pack(DECO), (3, 3), ('tent', 'sleep'))
    # pavilion with a dark doorway: the sheet's separate front-wall piece sits behind the open front
    door = rect(DECO, 0, 1824, 96, 60, name='tent_pavilion_doorway', trim=False)
    w, h = open_pav.w, open_pav.h
    lay = px.Img(w, h)
    lay.blit(door, 54, h - 60)
    lay.blit(open_pav, 0, 0)
    add('tent_pavilion_doorway', lay, _pack(DECO), (6, 3), ('tent', 'command', 'big'), note='composite: open pavilion + front wall piece')
    # the same tent with the canvas ramp swapped for a blood-red ramp (the art has 12 colours; pegs and doorway stay)
    red = lay.recolor({
        (217, 208, 182): (196, 58, 54), (212, 196, 172): (178, 40, 44), (199, 180, 157): (158, 28, 38), (184, 155, 142): (134, 22, 36),
        (146, 132, 121): (108, 18, 32), (105, 111, 101): (88, 28, 36), (88, 95, 86): (70, 22, 30), (94, 83, 84): (72, 24, 32),
        (70, 65, 63): (52, 18, 24),
    })
    add('tent_pavilion_doorway_red', red, _pack(DECO), (6, 3), ('tent', 'command', 'big'),
        note='composite + recoloured: canvas palette swapped to red')


# ----------------------------------------------------------------------------------------------- fire and light
def _fire():
    fr = frames_rect(DECO, [(256 + 32 * i, 1504, 32, 64) for i in range(5)], name='campfire')
    add('campfire', None, _pack(DECO), (1, 1), ('fire', 'light', 'gather'), frames=fr, anchor=(fr[0].w // 2, fr[0].h - 4),
        light=(0, -8, 5.0, TORCH_LIGHT))
    # the same fire inside a ring of loose stones (stones from the rocks sheet, half behind and half in front)
    stones = [seed(ROCKS, x, y, name='campfire_stone_ring') for (x, y) in ((14, 391), (169, 394), (198, 390), (47, 403), (76, 403))]
    ring = [(-17, -3, 0), (-12, -9, 1), (-3, -12, 2), (7, -11, 3), (15, -6, 4), (17, 1, 0), (10, 6, 1), (0, 8, 2), (-10, 6, 3)]
    rfr = []
    for f in fr:
        w, h = f.w + 16, f.h + 8
        lay = px.Img(w, h)
        cx, cy = w // 2, h - 12
        for dx, dy, k in ring:
            if dy < 0:
                lay.blit(stones[k], cx + dx - stones[k].w // 2, cy + dy - stones[k].h + 3)
        lay.blit(f, cx - f.w // 2, cy + 4 - f.h + 1)
        for dx, dy, k in ring:
            if dy >= 0:
                lay.blit(stones[k], cx + dx - stones[k].w // 2, cy + dy - stones[k].h + 3)
        rfr.append(lay)
    add('campfire_stone_ring', None, _pack(DECO), (1, 1), ('fire', 'light', 'gather'), frames=rfr, anchor=(rfr[0].w // 2, rfr[0].h - 9),
        light=(0, -8, 5.0, TORCH_LIGHT), note='composite: campfire + loose stones from the rocks sheet')
    SOURCES['campfire_stone_ring'] = _pack(DECO) + ' + ' + _pack(ROCKS)
    R('campfire_unlit', DECO, 320, 1570, 32, 30, (1, 1), ('fire',))
    R('cauldron_iron', DECO, 352, 1568, 32, 32, (1, 1), ('cook', 'container'))
    R('cooking_tripod', DECO, 416, 1504, 32, 64, (1, 1), ('cook',))
    R('firepit_stone_tripod', DECO, 448, 1504, 32, 64, (1, 1), ('fire', 'cook'))
    R('firepit_stone_wood_tripod', DECO, 480, 1504, 32, 64, (1, 1), ('fire', 'cook'))
    # cooking fire: the tripod stands over the fire and the cauldron hangs in it
    tri, pot = UNGRADED['cooking_tripod'], UNGRADED['cauldron_iron']
    cfr = []
    for f in fr:
        lay = px.Img(34, 70)
        lay.blit(f, 1, 70 - f.h - 2)
        lay.blit(pot, 17 - pot.w // 2, 70 - 22 - pot.h)
        lay.blit(tri, 17 - tri.w // 2 + 1, 70 - tri.h)
        cfr.append(lay)
    add('campfire_cooking', None, _pack(DECO), (1, 1), ('fire', 'light', 'cook'), frames=cfr, anchor=(17, 66),
        light=(0, -8, 4.0, TORCH_LIGHT), note='composite: campfire + cauldron + tripod')
    tfr = frames_rect(TORCH, [(32 * i, 0, 32, 64) for i in range(9)], name='torch_standing')
    add('torch_standing', None, _pack(TORCH), (0, 0), ('light', 'torch'), frames=tfr, light=(0, -40, 3.0, TORCH_LIGHT))
    wfr = frames_rect(DECO, [(416 + 32 * i, 160, 32, 32) for i in range(3)], name='torch_wall')
    add('torch_wall', None, _pack(DECO), (0, 0), ('light', 'torch', 'wall-mounted'), frames=wfr, light=(0, -14, 2.5, TORCH_LIGHT))
    R('torch_wall_unlit', DECO, 384, 160, 32, 32, (0, 0), ('torch', 'wall-mounted'))


# ----------------------------------------------------------------------------------------------- weapons and training
def _weapons():
    R('weapon_rack_small_empty', DECO, 0, 1504, 32, 32, (1, 1), ('weapon', 'rack'))
    S('weapon_rack_polearms', DECO, 60, 1520, (2, 1), ('weapon', 'rack'))
    S('weapon_rack_wide_empty', DECO, 30, 1555, (2, 1), ('weapon', 'rack'))
    R('stave_rack', DECO, 64, 1546, 32, 56, (1, 1), ('weapon', 'rack'))
    R('target_straw_bale', DECO, 96, 1520, 32, 48, (1, 1), ('training', 'target'))
    S('target_tripod_arrows', DECO, 158, 1535, (1, 1), ('training', 'target'))
    S('target_round', DECO, 176, 1584, (1, 1), ('training', 'target'))
    S('bows_stacked', DECO, 220, 1520, (2, 1), ('weapon',), gap=2)
    S('crossbow', DECO, 206, 1552, (0, 0), ('weapon', 'item'))
    S('arrows_in_ground', DECO, 16, 1586, (0, 0), ('weapon', 'training'), gap=3)
    S('arrow_bundle', DECO, 48, 1585, (0, 0), ('weapon', 'item'), gap=2)
    S('barrel_arrows', DECO, 112, 1588, (1, 1), ('weapon', 'container'))
    R('axes_throwing', DECO, 130, 1570, 30, 30, (0, 0), ('weapon', 'item'))
    R('training_dummy_scarecrow', DECO, 320, 128, 32, 64, (1, 1), ('training', 'dummy'))


# ----------------------------------------------------------------------------------------------- work corner
def _work():
    S('anvil', DECO, 464, 752, (1, 1), ('work:forge', 'anvil'))
    S('anvil_on_stump', DECO, 431, 752, (1, 1), ('work:forge', 'anvil'))
    S('anvil_long', DECO, 482, 784, (2, 1), ('work:forge', 'anvil'))
    S('chopping_block_axe', DECO, 460, 722, (1, 1), ('work:wood',))
    S('stump_seat', DECO, 497, 755, (1, 1), ('seat',))
    S('log_pile_small', DECO, 369, 673, (1, 1), ('wood',))
    S('log_pile_medium', DECO, 417, 657, (1, 1), ('wood',))
    S('log_pile_large', DECO, 481, 674, (2, 1), ('wood',))
    S('logs_standing', DECO, 432, 720, (1, 1), ('wood',))
    S('log_single', DECO, 432, 687, (0, 0), ('wood', 'item'))
    R('shed_open_wood', DECO, 288, 640, 64, 128, (2, 2), ('shelter', 'work'))
    # the sheet stores the hay-filled shed as a lower half only; it takes the roof half of the open shed
    add('shed_hay', stack([(rect(DECO, 288, 640, 64, 64, trim=False), 0, 0), (rect(DECO, 352, 704, 64, 64, trim=False), 0, 64)], 64, 128),
        _pack(DECO), (2, 2), ('shelter', 'store'), note='composite: roof half of the open shed + hay-filled lower half')
    S('sledgehammer', DECO, 366, 615, (0, 0), ('tool', 'item'))
    S('shovel', DECO, 207, 612, (0, 0), ('tool', 'item'))
    S('pitchfork', DECO, 301, 610, (0, 0), ('tool', 'item'))
    S('smith_hammers_tongs', DECO, 368, 528, (0, 0), ('tool', 'item', 'work:forge'), gap=2)
    # blacksmith pack
    fr = frames_rect(SMITH, [(64 * i, 0, 64, 128) for i in (1, 2, 3)], name='forge_dome_lit')
    add('forge_dome_lit', None, _pack(SMITH), (2, 1), ('work:forge', 'fire', 'light'), frames=fr, light=(0, -22, 3.5, '#ff7a2e'))
    R('forge_dome_cold', SMITH, 0, 0, 64, 128, (2, 1), ('work:forge',))
    R('coal_pile_large', SMITH, 256, 192, 128, 64, (3, 1), ('work:forge', 'coal'))
    R('coal_pile_medium', SMITH, 512, 192, 128, 64, (2, 1), ('work:forge', 'coal'))
    R('coal_pile_small', SMITH, 640, 192, 128, 64, (1, 1), ('work:forge', 'coal'))
    fr = frames_rect(SMITH, [(448 + 32 * i, 352, 32, 48) for i in range(3)], name='grindstone')
    add('grindstone', None, _pack(SMITH), (1, 1), ('work:forge', 'tool'), frames=fr)
    S('anvil_dark', SMITH, 270, 435, (1, 1), ('work:forge', 'anvil'))
    S('anvil_dark_wide', SMITH, 360, 432, (1, 1), ('work:forge', 'anvil'))
    R('quench_tub', SMITH, 448, 416, 32, 48, (1, 1), ('work:forge', 'water'))
    R('quench_trough', SMITH, 512, 416, 64, 32, (2, 1), ('work:forge', 'water'))
    R('workbench_empty', SMITH, 256, 480, 64, 64, (2, 1), ('work', 'table'))
    R('workbench_tools', SMITH, 320, 480, 64, 64, (2, 1), ('work:forge', 'table'))
    R('tool_rack_tongs', SMITH, 384, 480, 64, 64, (2, 1), ('work:forge', 'rack'))
    R('tool_rack_swords', SMITH, 448, 480, 64, 64, (2, 1), ('work:forge', 'rack'))
    R('tool_rack_horseshoes', SMITH, 512, 480, 64, 64, (2, 1), ('work:forge', 'rack'))
    R('tool_rack_hammers', SMITH, 576, 480, 64, 64, (2, 1), ('work:forge', 'rack'))
    R('workbench_vise', SMITH, 256, 608, 64, 64, (2, 1), ('work:forge', 'table'))
    S('bellows', SMITH, 110, 592, (1, 1), ('work:forge', 'tool'), gap=2)


# ----------------------------------------------------------------------------------------------- furniture and camp life
def _camp():
    S('table_planks', DECO, 176, 1040, (2, 1), ('table',))
    S('bench_long', DECO, 224, 1104, (2, 1), ('seat',))
    S('bench_short', DECO, 176, 1104, (1, 1), ('seat',))
    S('bench_backrest_side', DECO, 143, 1150, (1, 2), ('seat',))
    R('stool_round', DECO, 128, 960, 32, 32, (1, 1), ('seat',))
    R('table_long', DECO, 257, 1089, 62, 33, (2, 1), ('table',))
    R('notice_board', DECO, 224, 160, 32, 32, (1, 1), ('sign', 'board'))
    R('sign_board_blank', DECO, 192, 160, 32, 32, (1, 1), ('sign',))
    R('signpost_arrow', DECO, 192, 128, 32, 32, (1, 1), ('sign',))
    R('signpost_board', DECO, 224, 128, 32, 32, (1, 1), ('sign',))
    R('hide_drying_rack', DECO, 352, 128, 32, 32, (1, 1), ('camp', 'deco'))
    R('well_windlass', DECO, 448, 416, 64, 96, (2, 2), ('water', 'big'))
    S('outhouse', DECO, 384, 400, (2, 1), ('building',))
    R('bucket_iron_bound', DECO, 64, 480, 32, 32, (0, 0), ('container', 'item'))
    R('bucket_iron_bound_water', DECO, 96, 480, 32, 32, (0, 0), ('container', 'item', 'water'))
    S('handcart', DECO, 237, 545, (2, 2), ('cart',))
    R('cart_open', DECO, 224, 640, 64, 62, (2, 1), ('cart',))
    S('hay_cart', DECO, 176, 770, (2, 1), ('cart', 'hay'))
    S('hay_bale_round', DECO, 30, 690, (2, 2), ('hay',))
    S('hay_pile', DECO, 95, 670, (1, 1), ('hay',))
    R('trough_hay', DECO, 420, 528, 88, 50, (3, 1), ('animal', 'hay'))
    R('trough_water', DECO, 420, 578, 88, 32, (3, 1), ('animal', 'water'))
    R('wagon_covered_brown', DECO, 192, 1280, 128, 104, (4, 2), ('cart', 'big'))
    base = rect(DECO, 192, 1312, 128, 72, trim=False)
    for k, colour in ((1, 'red'), (2, 'green')):                      # the sheet has the cover in four colours
        cover = rect(DECO, 192, 1184 + 32 * k, 128, 32, trim=False)
        add('wagon_covered_' + colour, stack([(base, 0, 32), (cover, 0, 0)], 128, 104), _pack(DECO), (4, 2), ('cart', 'big'),
            note='composite: wagon base + cover piece of another colour')
    R('wagon_stall_open', DECO, 192, 1408, 128, 96, (4, 2), ('cart', 'big'))


# ----------------------------------------------------------------------------------------------- containers
def _containers():
    S('barrel', CONT, 16, 24, (1, 1), ('container',))
    S('barrel_open', CONT, 272, 20, (1, 1), ('container',))
    S('barrel_group', CONT, 96, 35, (2, 1), ('container',))
    S('barrel_lying', CONT, 144, 40, (1, 1), ('container',))
    S('barrels_lying_stack', CONT, 224, 30, (2, 1), ('container',))
    R('barrel_hooped', CONT, 0, 64, 32, 64, (1, 1), ('container',))
    R('barrel_grain_open', CONT, 32, 64, 32, 64, (1, 1), ('container', 'food'))
    S('barrel_hooped_group', CONT, 96, 100, (2, 1), ('container',))
    S('keg_pile', CONT, 400, 90, (1, 1), ('container',))
    R('vat_large_open', CONT, 448, 0, 64, 64, (2, 1), ('container', 'big'))
    R('vat_large_closed', CONT, 448, 64, 64, 64, (2, 1), ('container', 'big'))
    S('tub_wooden', CONT, 32, 160, (2, 1), ('container',))
    S('bucket_wood', CONT, 80, 160, (0, 0), ('container', 'item'))
    S('bucket_wood_water', CONT, 112, 160, (0, 0), ('container', 'item', 'water'))
    R('chest_banded_large', CONT, 0, 416, 64, 64, (2, 1), ('container', 'chest'))
    R('crate', CONT, 96, 480, 32, 64, (1, 1), ('container',))
    R('crate_braced', CONT, 128, 480, 32, 64, (1, 1), ('container',))
    R('crate_stack', CONT, 0, 544, 64, 64, (2, 1), ('container',))
    R('crate_slatted', CONT, 64, 544, 32, 64, (1, 1), ('container',))
    R('crate_open', CONT, 96, 544, 32, 64, (1, 1), ('container',))
    R('crate_long', CONT, 128, 544, 64, 32, (2, 1), ('container',))
    R('crate_large', CONT, 384, 544, 64, 64, (2, 1), ('container',))
    R('crate_small_pile', CONT, 224, 544, 32, 32, (1, 1), ('container',))
    R('crate_pile_slatted', CONT, 288, 556, 64, 52, (2, 1), ('container',))
    R('crate_tilted', CONT, 192, 696, 32, 40, (1, 1), ('container',))
    R('crate_tilted_open', CONT, 96, 704, 32, 32, (1, 1), ('container',))
    R('crate_tilted_stack', CONT, 320, 672, 64, 64, (2, 1), ('container',))
    R('crate_tilted_stack_light', CONT, 384, 672, 64, 64, (2, 1), ('container',))
    R('sack_grain', CONT, 32, 832, 32, 32, (1, 1), ('container', 'sack'))
    R('sack_pile', CONT, 96, 800, 64, 64, (2, 1), ('container', 'sack'))
    R('sack_open', CONT, 160, 800, 32, 32, (1, 1), ('container', 'sack'))
    R('sack_standing', CONT, 160, 832, 32, 32, (1, 1), ('container', 'sack'))
    R('sacks_stacked', CONT, 192, 800, 32, 64, (1, 1), ('container', 'sack'))
    R('sack_tied_brown', CONT, 256, 832, 32, 32, (0, 0), ('container', 'sack', 'item'))
    R('sack_tied_light', CONT, 320, 832, 32, 32, (0, 0), ('container', 'sack', 'item'))
    R('pouches', CONT, 416, 864, 32, 32, (0, 0), ('container', 'item'))
    R('basket_wicker', CONT, 0, 736, 32, 32, (1, 1), ('container',))
    R('basket_round', CONT, 160, 736, 32, 32, (1, 1), ('container',))
    R('bale_roped', CONT, 256, 800, 32, 32, (1, 1), ('container', 'store'))
    R('crates_canvas_covered', CONT, 448, 736, 64, 64, (2, 1), ('container', 'store'))
    R('crate_canvas_long', CONT, 352, 768, 64, 32, (2, 1), ('container', 'store'))


# ----------------------------------------------------------------------------------------------- nature
def _nature():
    S('tree_oak', TREES, 590, 150, (1, 1), ('tree',), gap=2)
    S('tree_oak_round', TREES, 368, 150, (1, 1), ('tree',), gap=2)
    S('tree_fir', TREES, 95, 430, (1, 1), ('tree', 'conifer'), gap=2)
    S('tree_pine', TREES, 30, 430, (1, 1), ('tree', 'conifer'), gap=2)
    S('tree_small', TREES, 158, 30, (1, 1), ('tree',), gap=2)
    S('bush_leafy', PLANTS, 222, 736, (1, 1), ('bush',))
    S('bush_dense', PLANTS, 285, 733, (1, 1), ('bush',))
    S('bush_dark', PLANTS, 222, 800, (1, 1), ('bush',))
    S('bush_small', PLANTS, 432, 855, (0, 0), ('bush',))
    S('stump_tree', PLANTS, 60, 830, (1, 1), ('wood', 'seat'))
    S('stump_small', PLANTS, 47, 786, (0, 0), ('wood',))
    S('log_mossy', PLANTS, 157, 887, (2, 1), ('wood', 'seat'))
    S('log_hollow_large', PLANTS, 50, 905, (3, 2), ('wood', 'big'), gap=0)
    S('branch_fallen', PLANTS, 159, 912, (0, 0), ('wood', 'item'))
    S('mushrooms_brown', PLANTS, 48, 718, (0, 0), ('plant',))
    S('rock_boulder', ROCKS, 30, 290, (2, 1), ('rock',))
    S('rock_slab', ROCKS, 93, 292, (2, 1), ('rock',))
    S('rock_tall', ROCKS, 144, 288, (1, 1), ('rock',))
    S('rock_small', ROCKS, 209, 277, (0, 0), ('rock',))
    S('rock_flat_mossy', ROCKS, 225, 307, (1, 1), ('rock',))
    S('rock_cluster', ROCKS, 31, 355, (2, 1), ('rock',))
    S('rock_round', ROCKS, 337, 400, (1, 1), ('rock',))
    S('rock_mossy_large', ROCKS, 415, 415, (1, 1), ('rock',))
    S('rock_tiny', ROCKS, 109, 403, (0, 0), ('rock', 'deco'))
    S('stepping_stones', ROCKS, 127, 432, (0, 0), ('rock', 'deco', 'path'), gap=3)
    S('grass_tuft', PLANTS, 17, 340, (0, 0), ('plant', 'deco'))
    S('grass_tuft_wide', PLANTS, 78, 338, (0, 0), ('plant', 'deco'))
    S('grass_tuft_tall', PLANTS, 79, 368, (0, 0), ('plant', 'deco'))
    S('grass_tall_clump', PLANTS, 112, 450, (0, 0), ('plant', 'deco'))
    S('fern', PLANTS, 367, 305, (0, 0), ('plant', 'deco'))
    S('fern_bright', PLANTS, 336, 431, (0, 0), ('plant', 'deco'))
    S('plant_broadleaf', PLANTS, 336, 338, (0, 0), ('plant', 'deco'))
    S('flowers_white', PLANTS, 267, 345, (0, 0), ('plant', 'deco'), gap=2)


# ----------------------------------------------------------------------------------------------- fences
def palisade_run(n, light=False):
    """Horizontal palisade of n tiles: n x (post + stakes) and a closing post. 54 px tall."""
    x0 = 0 if light else 256
    unit = [rect(FENCE, x0 + 32 * k, 458, 32, 54, trim=False) for k in (0, 1)]
    post = rect(FENCE, x0 + 64, 458, 7, 54, trim=False)
    out = px.Img(32 * n + 7, 54)
    for k in range(n):
        out.blit(unit[k % 2], 32 * k, 0)
    out.blit(post, 32 * n, 0)
    return out


def palisade_side(n):
    """Palisade running away from the viewer (a 7 px column of log tops), n tiles long, post at the front end."""
    top = rect(FENCE, 352, 395, 7, 21, trim=False)        # rear post top
    mid = rect(FENCE, 352, 416, 7, 32, trim=False)        # repeating chain of log tops
    end = rect(FENCE, 352, 448, 7, 64, trim=False)        # last links + front post
    out = px.Img(7, 21 + 32 * (n - 1) + 64)
    out.blit(top, 0, 0)
    for k in range(n - 1):
        out.blit(mid, 0, 21 + 32 * k)
    out.blit(end, 0, 21 + 32 * (n - 1))
    return out


def _fences():
    R('fence_rail', FENCE, 0, 0, 96, 32, (3, 1), ('fence', 'wall'))
    R('fence_rustic', FENCE, 96, 192, 96, 32, (3, 1), ('fence', 'wall'))
    R('fence_picket', FENCE, 0, 192, 96, 32, (3, 1), ('fence', 'wall'))
    R('wall_stone_low', FENCE, 192, 192, 96, 32, (3, 1), ('wall',))
    R('fence_stakes', FENCE, 288, 190, 64, 34, (2, 1), ('fence', 'wall', 'defence'))
    R('palisade_segment', FENCE, 384, 400, 32, 80, (1, 1), ('palisade', 'wall'))
    fp = _pack(FENCE)
    for n in (1, 2, 4):
        add('palisade_wall_%d' % n, palisade_run(n), fp, (n, 1), ('palisade', 'wall'), note='composite: tiled run of the palisade tiles')
    CUTS['palisade_wall_1'] = [(FENCE, 256, 458, 71, 54)]
    add('palisade_post', rect(FENCE, 320, 458, 7, 54, trim=False), fp, (0, 0), ('palisade', 'wall'))
    for n in (2, 4):
        add('palisade_side_%d' % n, palisade_side(n), fp, (0, n), ('palisade', 'wall'), note='composite: tiled run of the palisade tiles')
    CUTS['palisade_side_2'] = [(FENCE, 352, 395, 7, 117)]
    add('stockade_open_2', palisade_run(2, light=True), fp, (2, 1), ('palisade', 'wall'), note='composite: tiled run of the stockade tiles')
    CUTS['stockade_open_2'] = [(FENCE, 0, 458, 71, 54)]


# ----------------------------------------------------------------------------------------------- banners
def _chevrons(img, cx2, apexes, colour, reach=7, thick=3):
    """Paint plain upward chevrons into a cloth, keeping the folds: an original mark (rank stripes)."""
    for apex in apexes:
        for x in range(img.w):
            d = abs(2 * x + 1 - cx2) // 2
            if d > reach:
                continue
            for t in range(thick):
                y = apex + d + t
                c = img.get(x, y)
                if c[3]:
                    img.set(x, y, px.mix(c, colour, 0.8))


def _banners():
    dp = _pack(DECO)
    cloth = {}
    for i, colour in enumerate(('white', 'blue', 'green', 'red', 'tan')):
        cloth[colour] = rect(DECO, 32 * i, 1216, 32, 76, name='banner_wall_' + colour)
        add('banner_wall_' + colour, cloth[colour], dp, (0, 0), ('banner', 'wall-mounted'))
    pole = seed(DECO, 368, 240, name='banner_pole_red')               # 8 x 79 round-topped pole
    for colour, mark in (('red', '#eee8e6'), ('tan', '#a10203'), ('blue', None)):
        b = cloth[colour].copy()
        if mark:
            _chevrons(b, b.w, (24, 32), mark)
        h = 112
        lay = px.Img(32, h)
        lay.blit(pole, 12, h - pole.h)            # lower half of the staff
        lay.blit(pole, 12, 0)                     # upper half with the round top
        lay.blit(b, 0, 5)
        add('banner_pole_' + colour, lay, dp, (0, 0), ('banner', 'standard'), anchor=(16, h - 1),
            note='composite: wall banner + pole' + ('; chevron mark painted on (original mark)' if mark else ''))


for _f in (_tents, _fire, _weapons, _work, _camp, _containers, _nature, _fences, _banners):
    _f()
