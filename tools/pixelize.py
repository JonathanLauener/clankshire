#!/usr/bin/env python3
"""pixelize: turn a large generated image ("pseudo pixels", soft edges, solid background) into clean pixel art.

Only the Python standard library plus tools/px.py. Steps, in this order:
  crop -> downsample (dominant colour per block) -> background to transparent -> palette -> align cells -> outline
With --fit the background is removed first (at full size), then the motif is cropped, downsampled and placed.

    python3 tools/pixelize.py raw.png out.png --size 128x128              # whole image to 128x128 drawing pixels
    python3 tools/pixelize.py raw.png out.png --block 8 --colors 24       # 8x8 source pixels -> 1 pixel, 24 colours
    python3 tools/pixelize.py raw.png sheet.png --size 128x192 --cell 32x48 --anchor 16,46 --palette pal.png
    python3 tools/pixelize.py raw.png out.png --size 32x48 --preview 8    # also writes out.preview.png (8x)
    python3 tools/pixelize.py raw.png idle.png --fit 32x48 --anchor 16,46 --fig-h 44 --palette pal.png
        # one figure on a plain background: key it out at full size, crop to it, scale it to 44 px height,
        # stand it on the anchor of a 32x48 cell

Prints size, colour count, semi-transparent pixels and, with --cell, the opaque rows of every cell
(head top and feet must match in all frames). Output is always 8-bit RGBA, non-interlaced, alpha 0 or 255.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from px import Img, col  # noqa: E402


def parse_wh(s):
    w, h = s.lower().split('x')
    return int(w), int(h)


def parse_xy(s):
    x, y = s.split(',')
    return int(x), int(y)


def dist2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


def downsample(im, ow, oh, inset=0.2):
    """Dominant colour per block. Colours are bucketed (4 bit per channel) for the vote, the winner is the
    mean of the real colours in that bucket. inset ignores the block border (anti-aliased seams)."""
    bw, bh = im.w / ow, im.h / oh
    out = Img(ow, oh)
    for oy in range(oh):
        y0, y1 = oy * bh, (oy + 1) * bh
        ya, yb = int(y0 + (y1 - y0) * inset), max(int(y0 + (y1 - y0) * inset) + 1, int(y1 - (y1 - y0) * inset))
        for ox in range(ow):
            x0, x1 = ox * bw, (ox + 1) * bw
            xa, xb = int(x0 + (x1 - x0) * inset), max(int(x0 + (x1 - x0) * inset) + 1, int(x1 - (x1 - x0) * inset))
            votes = {}
            for y in range(ya, min(yb, im.h)):
                row = y * im.w
                for x in range(xa, min(xb, im.w)):
                    c = im.p[row + x]
                    key = (c[0] >> 4, c[1] >> 4, c[2] >> 4, 1 if c[3] >= 128 else 0)
                    v = votes.get(key)
                    if v is None:
                        votes[key] = [1, c[0], c[1], c[2]]
                    else:
                        v[0] += 1
                        v[1] += c[0]
                        v[2] += c[1]
                        v[3] += c[2]
            if not votes:
                continue
            key, (n, r, g, b) = max(votes.items(), key=lambda kv: kv[1][0])
            out.p[oy * ow + ox] = (round(r / n), round(g / n), round(b / n), 255 * key[3])
    return out


def border_colour(im):
    """Most common opaque colour on the image border (the generator's plain background)."""
    counts = {}
    for x in range(im.w):
        for y in (0, im.h - 1):
            c = im.p[y * im.w + x]
            if c[3]:
                counts[c[:3]] = counts.get(c[:3], 0) + 1
    for y in range(im.h):
        for x in (0, im.w - 1):
            c = im.p[y * im.w + x]
            if c[3]:
                counts[c[:3]] = counts.get(c[:3], 0) + 1
    return max(counts, key=counts.get) if counts else None


def key_out(im, key, tol, flood=True):
    """Make pixels near the key colour transparent. flood=True: only those connected to the border
    (keeps white eyes inside a figure on a white background)."""
    t2 = tol * tol
    near = [c[3] and dist2(c, key) <= t2 for c in im.p]
    o = im.copy()
    if not flood:
        for i, n in enumerate(near):
            if n:
                o.p[i] = (0, 0, 0, 0)
        return o
    w, h = im.w, im.h
    seen = bytearray(w * h)
    stack = [i for i in range(w * h) if (i % w in (0, w - 1) or i // w in (0, h - 1))
             and (near[i] or not im.p[i][3])]
    while stack:
        i = stack.pop()
        if seen[i]:
            continue
        seen[i] = 1
        o.p[i] = (0, 0, 0, 0)
        x, y = i % w, i // w
        for j in ((i - 1) if x else -1, (i + 1) if x < w - 1 else -1, (i - w) if y else -1, (i + w) if y < h - 1 else -1):
            if j >= 0 and not seen[j] and (near[j] or not im.p[j][3]):
                stack.append(j)
    return o


def median_cut(colours, n):
    """colours: list of (r, g, b) with repeats -> up to n representative colours."""
    boxes = [colours]
    while len(boxes) < n:
        boxes.sort(key=lambda b: max(max(c[k] for c in b) - min(c[k] for c in b) for k in range(3)) if b else -1)
        box = boxes.pop()
        if len(box) < 2:
            boxes.append(box)
            break
        k = max(range(3), key=lambda k: max(c[k] for c in box) - min(c[k] for c in box))
        box.sort(key=lambda c: c[k])
        mid = len(box) // 2
        boxes += [box[:mid], box[mid:]]
    return [tuple(round(sum(c[k] for c in b) / len(b)) for k in range(3)) for b in boxes if b]


def remap(im, palette):
    cache = {}
    o = im.copy()
    for i, c in enumerate(im.p):
        if not c[3]:
            continue
        rgb = c[:3]
        best = cache.get(rgb)
        if best is None:
            best = cache[rgb] = min(palette, key=lambda p: dist2(p, rgb))
        o.p[i] = (best[0], best[1], best[2], 255)
    return o


def load_palette(path):
    im = Img.load(path)
    seen = []
    for c in im.p:
        if c[3] and c[:3] not in seen:
            seen.append(c[:3])
    return seen


def align_cells(im, cw, ch, ax, ay):
    """Shift each cell's content so its feet (centre of the lowest 3 opaque rows) sit on the anchor pixel."""
    o = Img(im.w, im.h)
    for cy in range(im.h // ch):
        for cx in range(im.w // cw):
            cell = im.crop(cx * cw, cy * ch, cw, ch)
            bb = cell.bbox()
            if not bb:
                continue
            xs = [x for y in range(max(bb[1], bb[3] - 2), bb[3] + 1) for x in range(cw) if cell.p[y * cw + x][3]]
            dx = ax - round(sum(xs) / len(xs))
            dy = ay - bb[3]
            for y in range(ch):
                for x in range(cw):
                    c = cell.p[y * cw + x]
                    if c[3] and 0 <= x + dx < cw and 0 <= y + dy < ch:
                        o.p[(cy * ch + y + dy) * im.w + cx * cw + x + dx] = c
    return o


def fit(im, cw, ch, ax, ay, fig_h, inset, key, tol, flood):
    """Single motif: key out at full size, crop to the opaque box, downsample to fig_h rows, stand it on the anchor."""
    if key != 'none':
        k = border_colour(im) if key == 'auto' else col(key)[:3]
        if k is not None:
            im = key_out(im, k, tol, flood)
    bb = im.bbox()
    if not bb:
        sys.exit('nothing left after removing the background (try a smaller --tol)')
    bw, bh = bb[2] - bb[0] + 1, bb[3] - bb[1] + 1
    oh = min(fig_h, ch)
    ow = max(1, min(cw, round(bw * oh / bh)))
    small = downsample(im.crop(bb[0], bb[1], bw, bh), ow, oh, inset)
    cell = Img(cw, ch)
    cell.blit(small, 0, 0)
    return align_cells(cell, cw, ch, ax, ay)


def report(im, cell=None):
    semi = sum(1 for c in im.p if 0 < c[3] < 255)
    cols = {c[:3] for c in im.p if c[3] == 255}
    lines = ['%dx%d, %d colours, %d semi-transparent pixels' % (im.w, im.h, len(cols), semi)]
    if cell:
        cw, ch = cell
        for r in range(im.h // ch):
            row = []
            for c in range(im.w // cw):
                bb = im.crop(c * cw, r * ch, cw, ch).bbox()
                row.append('-' if not bb else 'y%d-%d' % (bb[1], bb[3]))
            lines.append('row %2d: %s' % (r, ' '.join(row)))
    return '\n'.join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('src')
    ap.add_argument('out')
    ap.add_argument('--crop', help='x,y,w,h in source pixels, applied first')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--size', type=parse_wh, help='target size WxH in drawing pixels')
    g.add_argument('--block', type=int, help='source pixels per drawing pixel (square)')
    g.add_argument('--fit', type=parse_wh, help='one motif into one cell WxH (needs --anchor; see --fig-h)')
    ap.add_argument('--fig-h', type=int, help='with --fit: motif height in drawing pixels (default cell height - 4)')
    ap.add_argument('--inset', type=float, default=0.2, help='ignored border of each block (0..0.45, default 0.2)')
    ap.add_argument('--key', default='auto', help="background colour to remove: auto (border colour), #rrggbb or none")
    ap.add_argument('--tol', type=int, default=48, help='colour distance for --key (default 48)')
    ap.add_argument('--key-global', action='store_true', help='remove the key colour everywhere, not only from the border')
    p = ap.add_mutually_exclusive_group()
    p.add_argument('--colors', type=int, help='reduce to N colours (median cut)')
    p.add_argument('--palette', help='PNG whose opaque pixels are the palette; every pixel snaps to the nearest')
    ap.add_argument('--cell', type=parse_wh, help='cell size WxH of a sprite sheet (report per cell, --anchor)')
    ap.add_argument('--anchor', type=parse_xy, help='with --cell or --fit: move every frame so its feet sit on X,Y')
    ap.add_argument('--outline', help='add a 1px outline in this colour around opaque areas')
    ap.add_argument('--preview', type=int, help='also write <out>.preview.png scaled by N')
    a = ap.parse_args(argv)

    im = Img.load(a.src)
    if a.crop:
        x, y, w, h = (int(v) for v in a.crop.split(','))
        im = im.crop(x, y, w, h)
    if a.fit:
        if not a.anchor:
            ap.error('--fit needs --anchor')
        im = fit(im, a.fit[0], a.fit[1], a.anchor[0], a.anchor[1], a.fig_h or a.fit[1] - 4, a.inset,
                 a.key, a.tol, not a.key_global)
        a.cell, a.key, a.anchor = a.fit, 'none', None
    elif a.size:
        im = downsample(im, a.size[0], a.size[1], a.inset)
    elif a.block:
        im = downsample(im, im.w // a.block, im.h // a.block, a.inset)
    if a.key != 'none':
        key = border_colour(im) if a.key == 'auto' else col(a.key)[:3]
        if key is not None:
            im = key_out(im, key, a.tol, flood=not a.key_global)
    if a.colors:
        opaque = [c[:3] for c in im.p if c[3]]
        if opaque:
            im = remap(im, median_cut(opaque, a.colors))
    elif a.palette:
        im = remap(im, load_palette(a.palette))
    if a.anchor:
        if not a.cell:
            ap.error('--anchor needs --cell')
        im = align_cells(im, a.cell[0], a.cell[1], a.anchor[0], a.anchor[1])
    if a.outline:
        im = im.outline(a.outline)
    im.p = [(c[0], c[1], c[2], 255) if c[3] >= 128 else (0, 0, 0, 0) for c in im.p]
    im.save(a.out)
    if a.preview:
        root, ext = os.path.splitext(a.out)
        im.scale(a.preview).save(root + '.preview' + (ext or '.png'))
    print(report(im, a.cell))


if __name__ == '__main__':
    main()
