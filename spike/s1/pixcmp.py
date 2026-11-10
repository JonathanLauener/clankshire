#!/usr/bin/env python3
"""Pixel comparison for the S1 spike: screenshot (device pixels) against a nearest-neighbour reference.

Images are read as raw RGB through ImageMagick (alpha is flattened onto --bg first). Python stdlib only.

    pixcmp.py at    <shot.png> <ref.png> <x> <y> [--bg #rrggbb]     ref placed at (x, y): differing pixels
    pixcmp.py find  <shot.png> <ref.png> [--bg ..] [--box x0,y0,x1,y1] [--min-w N]
                    where the ref appears in the shot (exact row match first, then the best offset)
    pixcmp.py sub   <shot.png> <big.png> <x> <y> <w> <h>            find shot region (x,y,w,h) inside big.png
    pixcmp.py bbox  <shot.png> <#rrggbb>                             bounding box of one exact colour
    pixcmp.py colours <shot.png> <x> <y> <w> <h>                     distinct colours in a region
Every command prints one JSON object.
"""
import json
import subprocess
import sys


class Raw:
    __slots__ = ('w', 'h', 'b')

    def __init__(self, w, h, b):
        self.w, self.h, self.b = w, h, b

    def row(self, y, x=0, w=None):
        w = self.w - x if w is None else w
        o = (y * self.w + x) * 3
        return self.b[o:o + w * 3]

    def px(self, x, y):
        o = (y * self.w + x) * 3
        return self.b[o:o + 3]

    def crop(self, x, y, w, h):
        return Raw(w, h, b''.join(self.row(y + j, x, w) for j in range(h)))


_cache = {}


def load(path, bg='#000000'):
    key = (path, bg)
    if key in _cache:
        return _cache[key]
    ident = subprocess.run(['magick', 'identify', '-format', '%w %h', path + '[0]'], capture_output=True, text=True, check=True).stdout.split()
    w, h = int(ident[0]), int(ident[1])
    b = subprocess.run(['magick', path + '[0]', '-background', bg, '-alpha', 'remove', '-alpha', 'off', '-depth', '8', 'rgb:-'],
                       capture_output=True, check=True).stdout
    assert len(b) == w * h * 3, (path, len(b), w, h)
    r = Raw(w, h, b)
    _cache[key] = r
    return r


def diff_at(shot, ref, x, y, limit=None):
    """Differing pixels when ref's top-left sits at (x, y) in shot. Parts outside the shot count as different."""
    bad = 0
    for j in range(ref.h):
        sy = y + j
        rr = ref.row(j)
        if sy < 0 or sy >= shot.h:
            bad += ref.w
            continue
        x0, x1 = max(0, x), min(shot.w, x + ref.w)
        bad += (x0 - x) + (x + ref.w - x1)
        if x1 <= x0:
            continue
        sr = shot.row(sy, x0, x1 - x0)
        rs = rr[(x0 - x) * 3:(x1 - x) * 3]
        if sr != rs:
            for i in range(0, len(sr), 3):
                if sr[i:i + 3] != rs[i:i + 3]:
                    bad += 1
        if limit is not None and bad > limit:
            return bad
    return bad


def find(shot, ref, box=None):
    """Best placement of ref inside shot. Exact candidates come from bytes.find of ref's most varied row."""
    x0, y0, x1, y1 = box or (0, 0, shot.w, shot.h)
    # most varied row of the ref as the probe
    best_j, best_n = 0, -1
    for j in range(ref.h):
        n = len(set(ref.row(j)[i:i + 3] for i in range(0, ref.w * 3, 3)))
        if n > best_n:
            best_j, best_n = j, n
    probe = ref.row(best_j)
    cands = []
    for sy in range(max(y0, 0) + best_j, min(y1, shot.h)):
        line = shot.row(sy)
        start = max(0, x0) * 3
        while True:
            k = line.find(probe, start)
            if k < 0 or k // 3 > x1:
                break
            if k % 3 == 0:
                cands.append((k // 3, sy - best_j))
            start = k + 1
    best = None
    for (cx, cy) in cands:
        d = diff_at(shot, ref, cx, cy, limit=best[2] if best else None)
        if best is None or d < best[2]:
            best = (cx, cy, d)
            if d == 0:
                break
    return {'x': best[0], 'y': best[1], 'diff': best[2], 'total': ref.w * ref.h, 'candidates': len(cands)} if best else \
        {'x': None, 'y': None, 'diff': None, 'total': ref.w * ref.h, 'candidates': 0}


def find_near(shot, ref, x, y, r=4):
    """Best offset within +-r of (x, y) (for placements that are only known approximately)."""
    best = None
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            d = diff_at(shot, ref, x + dx, y + dy, limit=best[2] if best else None)
            if best is None or d < best[2]:
                best = (x + dx, y + dy, d)
    return {'x': best[0], 'y': best[1], 'diff': best[2], 'total': ref.w * ref.h}


def bbox(img, colour):
    c = bytes(int(colour.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4))
    xs0, ys = [], []
    xmax = -1
    for y in range(img.h):
        line = img.row(y)
        k = line.find(c)
        while k >= 0 and k % 3:
            k = line.find(c, k + 1)
        if k < 0:
            continue
        ys.append(y)
        xs0.append(k // 3)
        k2 = line.rfind(c)
        while k2 >= 0 and k2 % 3:
            k2 = line.rfind(c, 0, k2)
        xmax = max(xmax, k2 // 3)
    if not ys:
        return None
    return {'x': min(xs0), 'y': ys[0], 'w': xmax - min(xs0) + 1, 'h': ys[-1] - ys[0] + 1}


def colours(img, x, y, w, h):
    s = set()
    for j in range(h):
        r = img.row(y + j, x, w)
        for i in range(0, len(r), 3):
            s.add(r[i:i + 3])
    return s


def main(argv):
    args = list(argv)
    opts = {}
    for k in ('--bg', '--box'):
        if k in args:
            i = args.index(k)
            opts[k] = args[i + 1]
            del args[i:i + 2]
    bg = opts.get('--bg', '#000000')
    cmd = args[0]
    if cmd == 'at':
        s, r = load(args[1]), load(args[2], bg)
        d = diff_at(s, r, int(args[3]), int(args[4]))
        out = {'diff': d, 'total': r.w * r.h}
    elif cmd == 'find':
        s, r = load(args[1]), load(args[2], bg)
        box = tuple(int(v) for v in opts['--box'].split(',')) if '--box' in opts else None
        out = find(s, r, box)
    elif cmd == 'sub':
        s, big = load(args[1]), load(args[2], bg)
        x, y, w, h = (int(v) for v in args[3:7])
        out = find(big, s.crop(x, y, w, h))
    elif cmd == 'bbox':
        out = bbox(load(args[1]), args[2])
    elif cmd == 'colours':
        x, y, w, h = (int(v) for v in args[2:6])
        out = {'n': len(colours(load(args[1]), x, y, w, h))}
    else:
        raise SystemExit(__doc__)
    print(json.dumps(out))


if __name__ == '__main__':
    main(sys.argv[1:])
