#!/usr/bin/env python3
"""Builds content/themes/platzhalter/maps/testfeld (20 x 12 tiles, flat colours, no props): a small fixed map for
tests and the start map of the base theme.

    python3 content/themes/platzhalter/maps/testfeld/make.py

One place of every kind, one gate, one door into the interior testfeld/haus.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE
while not os.path.isfile(os.path.join(ROOT, 'tools', 'px.py')):        # the repository root above content/
    ROOT = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'clankshirelib'))
from px import Img  # noqa: E402
from mapkit import MapKit  # noqa: E402

T = 32
GRASS, WALL, PATH = '#587a49', '#3c3a40', '#9c8464'
PAD = {'forge': '#c8561d', 'table': '#8b6a3c', 'training': '#a23a3a', 'lookout': '#4f6fa8',
       'supply': '#7a6a2c', 'command': '#6a3f90', 'campfire': '#d99a2c', 'bed': '#3f7a6a'}
NAMES = {'forge': {'en': 'Forge', 'de': 'Schmiede'}, 'table': {'en': 'Table', 'de': 'Tisch'},
         'training': {'en': 'Training', 'de': 'Übung'}, 'lookout': {'en': 'Lookout', 'de': 'Ausguck'},
         'supply': {'en': 'Supplies', 'de': 'Vorrat'}, 'command': {'en': 'Command', 'de': 'Kommando'},
         'campfire': {'en': 'Fire', 'de': 'Feuer'}, 'bed': {'en': 'Bed', 'de': 'Bett'}}


def tiles(im, x, y, w, h, colour):
    im.rect(x * T, y * T, w * T, h * T, colour)


def frame(w, h, floor):
    im = Img(w * T, h * T, floor)
    tiles(im, 0, 0, w, 1, WALL)
    tiles(im, 0, h - 1, w, 1, WALL)
    tiles(im, 0, 0, 1, h, WALL)
    tiles(im, w - 1, 0, 1, h, WALL)
    return im


def main():
    kit = MapKit(20, 12, {}, T)
    kit.block(0, 0, 20, 1)
    kit.block(0, 11, 20, 1)
    kit.block(0, 0, 1, 12)
    kit.block(19, 0, 1, 12)
    g = frame(20, 12, GRASS)
    tiles(g, 1, 5, 18, 1, PATH)
    tiles(g, 10, 3, 1, 5, PATH)
    places = []
    row_a = ['forge', 'table', 'training', 'lookout']
    row_b = ['supply', 'command', 'campfire', 'bed']
    for i, kind in enumerate(row_a):
        x = 3 + 3 * i
        tiles(g, x, 2, 1, 1, PAD[kind])
        kit.block(x, 1, 1, 1)
        tiles(g, x, 1, 1, 1, WALL)
        places.append({'id': kind, 'kind': kind, 'name': NAMES[kind], 'sign': [x, 3], 'spots': [{'at': [x, 2], 'face': 'up'}]})
    for i, kind in enumerate(row_b):
        x = 3 + 3 * i
        tiles(g, x, 8, 1, 1, PAD[kind])
        kit.block(x, 9, 1, 1)
        tiles(g, x, 9, 1, 1, WALL)
        places.append({'id': kind, 'kind': kind, 'name': NAMES[kind], 'sign': [x, 7], 'spots': [{'at': [x, 8], 'face': 'up'}]})
    kit.block(14, 6, 2, 2)
    tiles(g, 14, 6, 2, 2, WALL)
    kit.block(16, 8, 2, 2)                        # the house (door below it)
    tiles(g, 16, 8, 2, 2, '#6a4f35')
    portals = [{'at': [1, 5], 'kind': 'gate'}, {'at': [16, 10], 'kind': 'door', 'to': 'testfeld/haus', 'spawn': 'tuer'}]
    spawns = {'default': [10, 4, 'down'], 'tor': [2, 5, 'right'], 'haus_aus': [16, 10, 'down']}
    kit.write(HERE, g, None, id='testfeld', name={'en': 'Test field', 'de': 'Testfeld'}, spawns=spawns, places=places, portals=portals,
              points={'stroll': [[5, 5], [14, 5]]}, residents=[], homes={}, lights=[])
    # interior
    folder = os.path.join(HERE, 'interiors', 'haus')
    os.makedirs(folder, exist_ok=True)
    ik = MapKit(8, 6, {}, T)
    for r in ((0, 0, 8, 1), (0, 0, 1, 6), (7, 0, 1, 6), (0, 5, 8, 1)):
        ik.block(*r)
    ik.clear(4, 5)
    ig = frame(8, 6, '#9c7a54')
    tiles(ig, 4, 5, 1, 1, '#9c7a54')
    tiles(ig, 3, 2, 1, 1, PAD['table'])
    ik.write(folder, ig, None, id='haus', name={'en': 'House', 'de': 'Haus'}, spawns={'default': [4, 4, 'up'], 'tuer': [4, 4, 'up']},
             places=[{'id': 'haustisch', 'kind': 'table', 'name': {'en': 'House table', 'de': 'Haustisch'}, 'sign': [3, 3], 'spots': [{'at': [3, 2], 'face': 'up'}]}],
             portals=[{'at': [4, 5], 'kind': 'door', 'to': 'testfeld', 'spawn': 'haus_aus'}], points={}, residents=[], homes={}, lights=[])


if __name__ == '__main__':
    main()
