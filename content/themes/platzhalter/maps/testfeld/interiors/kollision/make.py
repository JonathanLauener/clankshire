#!/usr/bin/env python3
"""Builds content/themes/platzhalter/maps/testfeld/interiors/kollision (10 x 7 tiles, flat colours): the test room of
the fine collision (W1, Spec 01 section 4 collision_px). Tile 32, collision_px 8 (4 x 4 cells per tile).

    python3 content/themes/platzhalter/maps/testfeld/interiors/kollision/make.py

One stone of a single cell (8 x 8 drawing pixels) at cell (22, 14), drawing pixels 176..184 x 112..120, in tile
(5, 3): the foot box on that tile's anchor touches it, so the tile is blocked for paths, but a figure walking free
comes up to it and passes above it (tests/e2e/test_w1_collision.py). No way in from testfeld (debug:tp), one door
back.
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

T, CPX = 32, 8
W, H = 10, 7
FLOOR, WALL, STONE = '#7d8a6a', '#3c3a40', '#2a2830'
STONE_PX = (176, 112)


def main():
    kit = MapKit(W, H, {}, T, collision_px=CPX)
    for r in ((0, 0, W, 1), (0, 0, 1, H), (W - 1, 0, 1, H), (0, H - 1, W, 1)):
        kit.block(*r)
    kit.clear(5, H - 1)
    kit.block_px(STONE_PX[0], STONE_PX[1], CPX, CPX)
    g = Img(W * T, H * T, FLOOR)
    g.rect(0, 0, W * T, T, WALL)
    g.rect(0, (H - 1) * T, W * T, T, WALL)
    g.rect(0, 0, T, H * T, WALL)
    g.rect((W - 1) * T, 0, T, H * T, WALL)
    g.rect(5 * T, (H - 1) * T, T, T, FLOOR)
    g.rect(STONE_PX[0], STONE_PX[1], CPX, CPX, STONE)
    kit.write(HERE, g, None, id='kollision', name={'en': 'Collision test', 'de': 'Kollisionstest'},
              spawns={'default': [2, 3, 'right']}, places=[],
              portals=[{'at': [5, H - 1], 'kind': 'door', 'to': 'testfeld', 'spawn': 'default'}],
              points={}, residents=[], homes={}, lights=[])


if __name__ == '__main__':
    main()
