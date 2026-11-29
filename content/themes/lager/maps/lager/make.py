#!/usr/bin/env python3
"""Builds content/themes/lager/maps/lager (60 x 34 tiles) and its two interiors from the prop library "camp".

    python3 content/themes/lager/maps/lager/make.py

Writes map.json, ground.png, front.png, props/*.png and interiors/<id>/*. Collision comes from the footprints of
the placed props. Everything is drawn by code from own art (see tools/proplibs/camp). Names are given in English
and German; the dialog backgrounds (dialog_bg.png, dialog_feuer.png, interiors/zelt_kommando/dialog_bg.png) come
from content/themes/lager/placeholders.py.
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE
while not os.path.isfile(os.path.join(ROOT, 'tools', 'px.py')):        # the repository root above content/
    ROOT = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'clankshirelib'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'proplibs', 'camp'))
import lib  # noqa: E402
from px import Img  # noqa: E402
from mapkit import MapKit  # noqa: E402

W, H = 60, 34
T = lib.TILE


def place(kind, pid, name, sign, spots):
    return {'id': pid, 'kind': kind, 'name': name, 'sign': sign,
            'spots': [{'at': list(at), 'face': face} for at, face in spots]}


def main():
    kit = MapKit(W, H, lib.PROPS, T)
    front = Img(W * T, H * T)

    # ----- border of the map: rows and columns outside the palisade are closed
    kit.block(0, 0, W, 2)
    kit.block(0, H - 1, W, 1)
    kit.block(W - 1, 0, 1, H)

    # ----- palisade with a gate in the middle of the north side
    top, bottom, left, right = 2, 32, 0, 58
    for y, corners in ((top, ('palisade_corner_nw', 'palisade_corner_ne')), (bottom, ('palisade_corner_sw', 'palisade_corner_se'))):
        kit.put(corners[0], left, y)
        kit.put(corners[1], right, y)
        for i, tx in enumerate(range(2, 27, 2)):
            kit.put('palisade_h' if i % 2 == 0 else 'palisade_h_b', tx, y)
        for i, tx in enumerate(range(34, 57, 2)):
            kit.put('palisade_h_b' if i % 2 == 0 else 'palisade_h', tx, y)
        for tx in ((27, 32, 57) if y == top else (57,)):
            kit.put('palisade_h_short', tx, y)
    for i, tx in enumerate((28, 30, 32)):          # south side: no gate
        kit.put('palisade_h' if i % 2 == 0 else 'palisade_h_b', tx, bottom)
    for y in range(top + 1, bottom):
        kit.put('palisade_v', left, y)
        kit.put('palisade_v', right, y)
    kit.put('palisade_gate_open', 30, top)
    kit.clear(29, top, 2, 1)                      # the passage in the gate

    # ----- forest behind the north wall, drawn over the figures (front layer)
    trees = ['tree_pine', 'tree_oak', 'tree_birch', 'tree_pine', 'tree_dead']
    for i, tx in enumerate(range(2, 58, 3)):
        if 26 <= tx <= 33:
            continue
        kit.blit_front(front, trees[i % len(trees)], tx, 1)

    # ----- the eight kinds of places
    places = []
    # forge
    kit.put('forge_shed', 10, 9)
    kit.put('anvil_stump', 14, 9)
    kit.put('grindstone', 16, 9)
    kit.put('coal_pile_shovel', 6, 9)
    kit.put('smith_tool_rack', 19, 8)
    places.append(place('forge', 'schmiede', {'en': 'Forge', 'de': 'Schmiede'}, [10, 11], [((9, 10), 'up'), ((11, 10), 'up'), ((14, 10), 'up')]))
    # table
    kit.put('map_table', 24, 9)
    kit.put('lectern_book', 21, 9)
    kit.put('notice_board', 28, 9)
    kit.put('stool', 22, 12)
    kit.put('chair', 26, 12)
    places.append(place('table', 'lesetisch', {'en': 'Reading table', 'de': 'Lesetisch'}, [24, 11], [((23, 10), 'up'), ((24, 10), 'up')]))
    # training
    for tx in (36, 39, 42):
        kit.put('training_dummy', tx, 9)
    kit.put('archery_target', 45, 9)
    kit.put('weapon_rack', 48, 9)
    kit.put('arrow_bucket', 44, 11)
    places.append(place('training', 'uebungsplatz', {'en': 'Training ground', 'de': 'Übungsplatz'}, [40, 12],
                        [((36, 10), 'up'), ((39, 10), 'up'), ((42, 10), 'up'), ((45, 10), 'up')]))
    # lookout
    kit.put('watchtower', 53, 8)
    kit.put('spear_bundle', 49, 5)
    places.append(place('lookout', 'ausguck', {'en': 'Lookout', 'de': 'Ausguck'}, [52, 10], [((52, 9), 'up'), ((53, 9), 'up')]))
    # supply
    kit.put('crate_stack', 6, 22)
    kit.put('barrel', 8, 22)
    kit.put('barrel_stack', 10, 22)
    kit.put('sack_pile', 12, 22)
    kit.put('handcart', 15, 22)
    kit.put('firewood_pile', 18, 22)
    places.append(place('supply', 'vorratslager', {'en': 'Supplies', 'de': 'Vorratslager'}, [9, 24], [((6, 23), 'up'), ((9, 23), 'up'), ((12, 23), 'up')]))
    # command pavilion
    kit.put('pavilion_commander', 31, 21)
    kit.put('banner_pole', 27, 20)
    kit.put('banner_pole', 36, 20)
    places.append(place('command', 'kommandozelt', {'en': 'Command pavilion', 'de': 'Kommandozelt'}, [31, 23], [((30, 22), 'up'), ((32, 22), 'up')]))
    # campfire
    kit.put('campfire', 31, 13)
    kit.put('stump_seat', 28, 13)
    kit.put('stump_seat', 34, 13)
    kit.put('log_bench_h', 31, 16)
    kit.put('cooking_tripod_pot', 36, 14)
    places.append(place('campfire', 'lagerfeuer', {'en': 'Campfire', 'de': 'Lagerfeuer'}, [31, 11],
                        [((30, 13), 'right'), ((32, 13), 'left'), ((31, 12), 'down'), ((31, 14), 'up')]))
    # beds (bedrolls can be walked over)
    beds = [(44, 24), (47, 24), (50, 24)]
    for tx, ty in beds:
        kit.put('bedroll', tx, ty)
    places.append(place('bed', 'schlafplatz', {'en': 'Sleeping place', 'de': 'Schlafplatz'}, [47, 26], [(b, 'down') for b in beds]))

    # ----- the two tents with a way in
    kit.put('tent_small_tan', 22, 27)
    kit.put('tent_small_blue', 40, 27)
    kit.put('well_stone', 20, 16)
    kit.put('torch_pole', 28, 4)
    kit.put('torch_pole', 32, 4)
    kit.put('brazier', 46, 16)
    kit.put('lantern_post', 25, 19)
    kit.put('laundry_line', 52, 18)
    kit.put('washtub', 55, 20)

    # ----- scatter along the edges only (never inside the walking area)
    rng = random.Random(41)
    names = ['bush_round', 'bush_small', 'rock_small', 'rock_medium', 'bush_berry', 'barrel_water', 'hay_bale', 'crate']
    zones = [(1, 4, 2, 24), (55, 4, 2, 24), (3, 30, 52, 1)]
    taken = set()
    for zx, zy, zw, zh in zones:
        for _ in range(14):
            x, y = zx + rng.randrange(zw), zy + rng.randrange(zh)
            if (x, y) in taken or kit.blocked[y][x]:
                continue
            if any((x + dx, y + dy) in taken for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                continue
            taken.add((x, y))
            kit.put(rng.choice(names), x, y)
    for x, y in ((3, 14), (4, 17), (56, 14), (55, 12), (5, 26), (54, 28), (20, 30), (12, 28)):
        if not kit.blocked[y][x]:
            kit.put(rng.choice(['flowers_red', 'flowers_white', 'flowers_blue', 'grass_tall', 'fern', 'mushrooms_red']), x, y)

    # ----- ground: grass with dirt roads between the places
    g = lib.Ground(W, H, seed=5)
    g.dirt_blob(31, 15, 7, 4.2)
    g.dirt_road([(30, 2), (30, 6), (31, 11)], 2.8)
    g.dirt_road([(25, 14), (18, 12), (10.5, 11.2)], 2.0)           # forge
    g.stone_area(7, 10, 9, 2)                                      # forge floor
    g.dirt_road([(26, 12), (24, 11.4), (24, 11)], 1.8)             # table
    g.dirt_road([(36, 14), (40, 12), (40, 11)], 2.0)               # training
    g.dirt_road([(37, 12), (46, 11), (52, 10.4)], 1.6)             # lookout
    g.dirt_road([(26, 17), (18, 22), (9, 24)], 2.0)                # supply
    g.dirt_road([(31, 17), (31, 23.5)], 2.2)                       # pavilion
    g.dirt_road([(33, 20), (40, 24), (47, 26)], 1.8)               # beds
    g.dirt_road([(28, 23), (22, 28.2)], 1.4)                       # tents
    g.dirt_road([(36, 23), (40, 28.2)], 1.4)
    ground = g.render()

    # ----- doors, spawns, points
    portals = [
        {'at': [29, 2], 'kind': 'gate'},
        {'at': [30, 2], 'kind': 'gate'},
        {'at': [22, 28], 'kind': 'door', 'to': 'lager/zelt_kommando', 'spawn': 'tuer'},
        {'at': [40, 28], 'kind': 'door', 'to': 'lager/zelt_schlaf', 'spawn': 'tuer'},
    ]
    spawns = {'default': [33, 15, 'down'], 'tor': [30, 4, 'down'],
              'zelt_kommando': [22, 29, 'down'], 'zelt_schlaf': [40, 29, 'down']}
    points = {'stroll': [[25, 15], [38, 16], [20, 19], [45, 19], [15, 16], [31, 26], [30, 8], [44, 13]]}
    homes = {'edda': [33, 23], 'bruno': [12, 11], 'mira': [51, 10], 'anselm': [26, 11], 'till': [34, 16]}
    # dialog view (Spec 04 section 5): the camp outside, and the area around the fire with its own background
    areas = [{'id': 'feuer', 'name': {'en': 'At the fire', 'de': 'Am Feuer'}, 'rect': [28, 11, 7, 5],
              'dialog_bg': 'dialog_feuer.png'}]
    data = kit.write(HERE, ground, front, id='lager', name={'en': 'Mercenary camp', 'de': 'Söldnerlager'}, spawns=spawns,
                     places=places, portals=portals, points=points, residents=['edda', 'bruno', 'mira', 'anselm', 'till'],
                     homes=homes, lights=[], dialog_bg='dialog_bg.png', areas=areas)
    print('lager:', len(data['props']), 'props')

    interiors()


# ----------------------------------------------------------------------------- interiors
def room_ground(w, h, floor, plank, wall, wall_dark):
    im = Img(w * T, h * T, wall)
    im.rect(0, 0, w * T, T, wall_dark)
    for y in range(1, h):
        for x in range(1, w - 1):
            base = floor if (x + y) % 2 == 0 else plank
            im.rect(x * T, y * T, T, T, base)
            im.hline(x * T, y * T + T // 2, T, plank if base == floor else floor)
            im.vline(x * T, y * T, T, wall_dark if x == 1 else base)
    im.rect(0, (h - 1) * T, w * T, T, wall)
    im.rect(6 * T, (h - 1) * T, T, T, floor)           # the doorway
    return im


def interiors():
    for iid, spec in INTERIORS.items():
        folder = os.path.join(HERE, 'interiors', iid)
        os.makedirs(folder, exist_ok=True)
        kit = MapKit(12, 8, lib.PROPS, T)
        kit.block(0, 0, 12, 1)
        kit.block(0, 1, 1, 7)
        kit.block(11, 1, 1, 7)
        kit.block(0, 7, 12, 1)
        kit.clear(6, 7)
        for name, tx, ty in spec['props']:
            kit.put(name, tx, ty)
        ground = room_ground(12, 8, spec['floor'], spec['plank'], spec['wall'], spec['wall_dark'])
        places = [place(spec['kind'], spec['place_id'], spec['place_name'], spec['sign'], [(s, 'up') for s in spec['spots']])]
        portals = [{'at': [6, 7], 'kind': 'door', 'to': 'lager', 'spawn': 'zelt_' + iid.split('_')[1]}]
        extra = {'dialog_bg': spec['dialog_bg']} if spec.get('dialog_bg') else {}
        kit.write(folder, ground, None, id=iid, name=spec['name'], spawns={'default': [6, 6, 'up'], 'tuer': [6, 6, 'up']},
                  places=places, portals=portals, points={'stroll': [[4, 5], [8, 5]]}, residents=[], homes={}, lights=[],
                  **extra)
        print(iid, 'ok')


INTERIORS = {
    'zelt_kommando': {
        'name': {'en': 'Command tent', 'de': 'Kommandozelt'}, 'dialog_bg': 'dialog_bg.png', 'floor': '#9c7a54', 'plank': '#8f6e4a', 'wall': '#6a4f35', 'wall_dark': '#4a3624',
        'kind': 'command', 'place_id': 'kommandotisch',
        'place_name': {'en': 'Command table', 'de': 'Kommandotisch'}, 'sign': [6, 4],
        'spots': [(5, 4), (6, 4)],
        'props': [('map_table', 6, 3), ('lectern_book', 9, 3), ('chest_closed', 2, 3), ('weapon_rack', 3, 6), ('lantern_post', 10, 6)],
    },
    'zelt_schlaf': {
        'name': {'en': 'Sleeping tent', 'de': 'Schlafzelt'}, 'floor': '#a08060', 'plank': '#947550', 'wall': '#5f4a6a', 'wall_dark': '#3f3050',
        'kind': 'bed', 'place_id': 'schlafecke',
        'place_name': {'en': 'Sleeping corner', 'de': 'Schlafecke'}, 'sign': [6, 5],
        'spots': [(3, 3), (6, 3), (9, 3)],
        'props': [('bedroll', 3, 3), ('bedroll', 6, 3), ('bedroll', 9, 3), ('chest_closed', 2, 6), ('lantern_post', 10, 6)],
    },
}

if __name__ == '__main__':
    main()
