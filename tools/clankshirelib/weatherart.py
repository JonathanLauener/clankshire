#!/usr/bin/env python3
"""weatherart: plain weather pictures for a theme (package E1, Spec 01 section 5 "weather.layers").

Style neutral on purpose: thin strokes (rain), single dots (snow), loose dots of low opacity (fog); no shading, no
texture, no style decision beyond that. A theme replaces any of them by a file of its own with the same layout.

    python3 tools/clankshirelib/weatherart.py [--out content/themes/lager/weather] [--cell 128] [--seed 1]

Layout of every picture: a horizontal strip of `frames` cells of cell x cell drawing pixels. Every cell tiles
seamlessly (everything drawn wraps at the cell's edges).
  rain.png  4 frames  short vertical strokes that move down by cell/4 per frame (frame 4 would be frame 0 again)
  snow.png  4 frames  dots that move down by cell/4 per frame, with a small sideways sway
  fog.png   2 frames  two surfaces of loose dots, drawn on top of each other and drifting (theme: "drift")
Same arguments give byte-identical files (random.Random with a fixed seed).

    rain(cell, seed) / snow(cell, seed) / fog(cell, seed) -> px.Img (the strip)
    write_all(out_dir, cell, seed) -> [paths]
"""
import argparse
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from px import Img  # noqa: E402

ROOT = os.path.dirname(TOOLS)
DEFAULT_OUT = os.path.join(ROOT, 'content', 'themes', 'lager', 'weather')
CELL = 128
FRAMES = {'rain': 4, 'snow': 4, 'fog': 2}
RAIN = (200, 214, 230, 150)       # light grey-blue stroke
SNOW = (245, 248, 255, 220)       # near white dot
FOG = (228, 232, 238)             # light grey; alpha per dot


def _put(im, fx, x, y, c, cell):
    """One pixel of frame fx at (x, y) of its cell, wrapped at the cell's edges."""
    im.p[(y % cell) * im.w + fx * cell + (x % cell)] = c


def rain(cell=CELL, seed=1):
    n = FRAMES['rain']
    im = Img(cell * n, cell)
    rnd = random.Random('rain:%d' % seed)
    step = cell // n
    drops = [(rnd.randrange(cell), rnd.randrange(cell), rnd.choice((4, 5, 6))) for _ in range(cell * cell // 512)]
    for f in range(n):
        for x0, y0, ln in drops:
            for k in range(ln):
                _put(im, f, x0, y0 + f * step + k, RAIN, cell)
    return im


def snow(cell=CELL, seed=1):
    n = FRAMES['snow']
    im = Img(cell * n, cell)
    rnd = random.Random('snow:%d' % seed)
    step = cell // n
    flakes = [(rnd.randrange(cell), rnd.randrange(cell), rnd.random() < 0.3, rnd.randrange(n))
              for _ in range(cell * cell // 340)]
    sway = [0, 1, 0, -1]
    for f in range(n):
        for x0, y0, big, ph in flakes:
            x, y = x0 + sway[(f + ph) % 4], y0 + f * step
            _put(im, f, x, y, SNOW, cell)
            if big:
                _put(im, f, x + 1, y, SNOW, cell)
                _put(im, f, x, y + 1, SNOW, cell)
                _put(im, f, x + 1, y + 1, SNOW, cell)
    return im


def fog(cell=CELL, seed=1):
    """Loose dots, denser inside a few wrapped soft patches; low alpha. Each frame is one surface."""
    n = FRAMES['fog']
    im = Img(cell * n, cell)
    for f in range(n):
        rnd = random.Random('fog:%d:%d' % (seed, f))
        patches = [(rnd.uniform(0, cell), rnd.uniform(0, cell), rnd.uniform(cell * 0.18, cell * 0.35)) for _ in range(5)]
        for y in range(cell):
            for x in range(cell):
                d = 0.0
                for cx, cy, r in patches:
                    dx = min(abs(x - cx), cell - abs(x - cx))
                    dy = min(abs(y - cy), cell - abs(y - cy))
                    d = max(d, 1.0 - math.hypot(dx, dy) / r)
                if d <= 0:
                    continue
                if rnd.random() < 0.55 * d:
                    a = 40 + int(50 * d)
                    _put(im, f, x, y, FOG + (a,), cell)
    return im


def write_all(out_dir=DEFAULT_OUT, cell=CELL, seed=1):
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for name, fn in (('rain', rain), ('snow', snow), ('fog', fog)):
        p = os.path.join(out_dir, name + '.png')
        fn(cell, seed).save(p)
        paths.append(p)
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser(description='Schlichte Wetter-Bilder (Regen, Schnee, Nebel) für ein Theme schreiben.')
    ap.add_argument('--out', default=DEFAULT_OUT, help='Zielordner (Standard: content/themes/lager/weather)')
    ap.add_argument('--cell', type=int, default=CELL, help='Kantenlänge einer Kachel in Zeichenpixeln (durch 4 teilbar)')
    ap.add_argument('--seed', type=int, default=1)
    a = ap.parse_args(argv)
    if a.cell <= 0 or a.cell % 4:
        ap.error('--cell muss eine positive, durch 4 teilbare Zahl sein')
    for p in write_all(a.out, a.cell, a.seed):
        print(p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
