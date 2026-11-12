#!/usr/bin/env python3
"""map_sketch: draw the layout sketch of a planned map from its layout.json (step 2 of map-planning.md).

    python3 tools/map_sketch.py drafts/maps/<mid>/layout.json      -> layout.png next to it (20 px per tile, grid,
                                                                     labels) and layout_small.png (4 px per tile)
layout.json (tiles; see drafts/maps/lager2/layout.json):
  {"size": [64, 36], "clearings": [{"id", "name", "rect": [x, y, w, h]}],      # organic (super-ellipse) clearings
   "stream": [[x, y], ...], "paths_main": [[[x, y], ...]], "paths": [[[x, y], ...]],   # curves through the points
   "fords": [[x, y]], "bridge": [x, y, w, h], "gate": [x, y],
   "secrets": [{"id", "name", "desc", "branch": [[x, y], ...], "at": [x, y]}], "marks": {"label": [x, y]}}
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from px import Img, col  # noqa: E402

FONT = '/usr/share/fonts/noto/NotoSans-Bold.ttf'


def catmull(pts, steps=24):
    p = [pts[0]] + pts + [pts[-1]]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for s in range(steps):
            t = s / steps
            out.append(tuple(0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t ** 3) for k in (0, 1)))
    return out + [tuple(pts[-1])]


def main():
    path = sys.argv[1]
    L = json.load(open(path))
    W, H = L['size']
    K = 4
    im = Img(W * K, H * K, '#2f4a2c')

    def put(x, y, c):
        if 0 <= x < W * K and 0 <= y < H * K:
            im.p[y * W * K + x] = col(c)

    def blob(rect, c, n=4):
        x, y, w, h = rect
        cx, cy, rx, ry = (x + w / 2) * K, (y + h / 2) * K, w * K / 2, h * K / 2
        for yy in range(int(y * K), int((y + h) * K)):
            for xx in range(int(x * K), int((x + w) * K)):
                if abs((xx + .5 - cx) / rx) ** n + abs((yy + .5 - cy) / ry) ** n <= 1:
                    put(xx, yy, c)

    def stroke(pts, c, wid):
        r = wid * K / 2
        for x, y in catmull(pts):
            cx, cy = (x + .5) * K, (y + .5) * K
            for yy in range(int(cy - r), int(cy + r) + 1):
                for xx in range(int(cx - r), int(cx + r) + 1):
                    if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                        put(xx, yy, c)

    for c in L.get('clearings', []):
        blob(c['rect'], '#7c8a4a')
    for s in L.get('secrets', []):
        x, y = s['at']
        blob([x - 1.5, y - 1.3, 3, 2.6], '#6d7f45', 2)
    if L.get('stream'):
        stroke(L['stream'], '#3b6f8f', 2)
    for line in L.get('paths_main', []):
        stroke(line, '#a08458', 2.6)
    for line in L.get('paths', []):
        stroke(line, '#8c7650', 1.1)
    for s in L.get('secrets', []):
        stroke(s['branch'], '#8c7650', 0.9)
    for fx, fy in L.get('fords', []):
        im.rect(fx * K - K, fy * K, 3 * K, K, '#9a8a6a')
    if L.get('bridge'):
        x, y, w, h = L['bridge']
        im.rect(x * K, y * K, w * K, h * K, '#9a6a3a')
    d = os.path.dirname(os.path.abspath(path))
    small = os.path.join(d, 'layout_small.png')
    im.save(small)
    Z = 20
    args = ['magick', small, '-scale', '%d%%' % (Z * 100 // K), '-stroke', '#00000030', '-strokewidth', '1']
    for gx in range(0, W * Z, Z):
        args += ['-draw', 'line %d,0 %d,%d' % (gx, gx, H * Z)]
    for gy in range(0, H * Z, Z):
        args += ['-draw', 'line 0,%d %d,%d' % (gy, W * Z, gy)]
    args += ['-stroke', 'none', '-fill', 'white', '-font', FONT, '-pointsize', '16']
    for c in L.get('clearings', []):
        x, y, w, h = c['rect']
        args += ['-annotate', '+%d+%d' % (x * Z + w * Z // 2 - 50, y * Z + 24), c['name']]
    args += ['-pointsize', '13']
    for i, s in enumerate(L.get('secrets', []), 1):
        x, y = s['at']
        ax = x * Z + 20 if x < W - 8 else x * Z - 120
        args += ['-fill', '#ffe08a', '-draw', 'circle %d,%d %d,%d' % (x * Z + 10, y * Z + 10, x * Z + 17, y * Z + 10),
                 '-annotate', '+%d+%d' % (ax, y * Z + 15), '%d %s' % (i, s['name'])]
    args += ['-fill', '#ffffffcc']
    for name, (mx, my) in L.get('marks', {}).items():
        args += ['-annotate', '+%d+%d' % (mx * Z + 4, my * Z + 14), '· ' + name]
    subprocess.run(args + ['PNG24:' + os.path.join(d, 'layout.png')], check=True)
    print(os.path.join(d, 'layout.png'))


if __name__ == '__main__':
    main()
