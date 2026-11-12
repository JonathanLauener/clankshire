"""cutlib: helpers for cutting props out of downloaded tile sheets (read-only on the sheets).

Sheets are loaded with px.Img.load (pure Python, slow for megapixel sheets), so every decoded sheet is
kept as a raw RGBA dump in tools/camp_lpc/.cache/ and re-read from there while the PNG is unchanged.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools'))
import px  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TILES = os.path.expanduser('~/herdr-castle/assets/tiles')
CACHE = os.path.join(HERE, '.cache')
_mem = {}


# opaque marker colours that a sheet uses for "empty cell"; cleared to transparent on load
KEYS = {'lpc_medieval_village_decorations/decorations-medieval.png': [(129, 161, 0, 255)]}


def load(rel):
    """Load assets/tiles/<rel> (cached in memory and as a raw dump on disk)."""
    if rel in _mem:
        return _mem[rel]
    img = _load(rel)
    for k in KEYS.get(rel, ()):
        img.p = [px.CLEAR if c == k else c for c in img.p]
    _mem[rel] = img
    return img


def _load(rel):
    path = os.path.join(TILES, rel)
    st = os.stat(path)
    raw = os.path.join(CACHE, rel.replace('/', '__') + '.rgba')
    img = None
    if os.path.exists(raw):
        with open(raw, 'rb') as f:
            head = f.read(24)
            w, h, size, mtime = struct.unpack('>IIQd', head)
            if size == st.st_size and mtime == st.st_mtime:
                data = f.read()
                if len(data) == w * h * 4:
                    img = px.Img(w, h)
                    img.p = list(zip(data[0::4], data[1::4], data[2::4], data[3::4]))
    if img is None:
        img = px.Img.load(path)
        os.makedirs(CACHE, exist_ok=True)
        buf = bytearray()
        for c in img.p:
            buf += bytes(c)
        with open(raw, 'wb') as f:
            f.write(struct.pack('>IIQd', img.w, img.h, st.st_size, st.st_mtime) + bytes(buf))
    return img


def trim(img, pad=0, alpha_min=1):
    """Crop to the bounding box of pixels with alpha >= alpha_min. Returns (img, dx, dy) with the offset removed."""
    xs, ys = [], []
    w = img.w
    for i, c in enumerate(img.p):
        if c[3] >= alpha_min:
            xs.append(i % w)
            ys.append(i // w)
    if not xs:
        return img, 0, 0
    x0, y0, x1, y1 = max(0, min(xs) - pad), max(0, min(ys) - pad), min(img.w - 1, max(xs) + pad), min(img.h - 1, max(ys) + pad)
    return img.crop(x0, y0, x1 - x0 + 1, y1 - y0 + 1), x0, y0


def leaks(sheet, x, y, w, h):
    """How many opaque pixels on the border of rect (x, y, w, h) continue into an opaque pixel just outside.

    0 means the cut does not slice through art. (Touching neighbours also count, so look at the picture.)
    """
    n = 0
    for xx in range(x, x + w):
        if sheet.get(xx, y)[3] > 40 and sheet.get(xx, y - 1)[3] > 40:
            n += 1
        if sheet.get(xx, y + h - 1)[3] > 40 and sheet.get(xx, y + h)[3] > 40:
            n += 1
    for yy in range(y, y + h):
        if sheet.get(x, yy)[3] > 40 and sheet.get(x - 1, yy)[3] > 40:
            n += 1
        if sheet.get(x + w - 1, yy)[3] > 40 and sheet.get(x + w, yy)[3] > 40:
            n += 1
    return n


def components(sheet, x, y, w, h, gap=1, alpha_min=1, min_px=6):
    """Connected opaque regions whose pixels start inside rect; a region may grow outside of the rect.

    gap = how many transparent pixels may separate parts of the same object. Returns [(x0, y0, x1, y1, npx)].
    """
    seen = set()
    out = []
    W, H, P = sheet.w, sheet.h, sheet.p
    r = gap + 1
    for sy in range(y, min(H, y + h)):
        for sx in range(x, min(W, x + w)):
            if (sx, sy) in seen or P[sy * W + sx][3] < alpha_min:
                continue
            stack = [(sx, sy)]
            seen.add((sx, sy))
            x0 = x1 = sx
            y0 = y1 = sy
            n = 0
            while stack:
                cx, cy = stack.pop()
                n += 1
                if cx < x0: x0 = cx
                if cx > x1: x1 = cx
                if cy < y0: y0 = cy
                if cy > y1: y1 = cy
                for dy in range(-r, r + 1):
                    ny = cy + dy
                    if ny < 0 or ny >= H:
                        continue
                    for dx in range(-r, r + 1):
                        nx = cx + dx
                        if nx < 0 or nx >= W or (nx, ny) in seen:
                            continue
                        if P[ny * W + nx][3] >= alpha_min:
                            seen.add((nx, ny))
                            stack.append((nx, ny))
            if n >= min_px:
                out.append((x0, y0, x1, y1, n))
    out.sort(key=lambda b: (b[1] // 16, b[0]))
    return out


def checker(w, h, a=(104, 96, 120, 255), b=(86, 80, 100, 255), n=8):
    im = px.Img(w, h)
    im.p = [a if (x // n + y // n) % 2 else b for y in range(h) for x in range(w)]
    return im


def box(img, x0, y0, x1, y1, c):
    img.rect(x0, y0, x1 - x0 + 1, 1, c)
    img.rect(x0, y1, x1 - x0 + 1, 1, c)
    img.rect(x0, y0, 1, y1 - y0 + 1, c)
    img.rect(x1, y0, 1, y1 - y0 + 1, c)


if __name__ == '__main__':
    # python3 -I cutlib.py <rel sheet> x y w h scale out.png [gap]   -> numbered component boxes
    rel, x, y, w, h, s, out = sys.argv[1], *map(int, sys.argv[2:7]), sys.argv[7]
    gap = int(sys.argv[8]) if len(sys.argv) > 8 else 1
    sh = load(rel)
    comps = components(sh, x, y, w, h, gap)
    vx0, vy0, vx1, vy1 = x, y, x + w - 1, y + h - 1
    vw, vh = vx1 - vx0 + 1, vy1 - vy0 + 1
    bg = checker(vw, vh)
    bg.blit(sh.crop(vx0, vy0, vw, vh), 0, 0)
    big = bg.scale(s)
    for i, (x0, y0, x1, y1, n) in enumerate(comps):
        box(big, (x0 - vx0) * s - 1, (y0 - vy0) * s - 1, (x1 - vx0 + 1) * s, (y1 - vy0 + 1) * s, '#ffe14d')
        px.text(big, (x0 - vx0) * s + 1, (y0 - vy0) * s + 1, str(i), '#000000')
        px.text(big, (x0 - vx0) * s, (y0 - vy0) * s, str(i), '#ffffff')
        print('%2d  x=%d y=%d w=%d h=%d  (px %d)' % (i, x0, y0, x1 - x0 + 1, y1 - y0 + 1, n))
    big.save(out)
    print(out, big.w, big.h)
