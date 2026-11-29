"""bake: turn source pictures into runtime pictures (integer upscale, tiles, night version, glow, minimap).

All coordinates handed in and out are drawing pixels; only the files themselves are enlarged.
Large layers are never enlarged as a whole: a tile is cut out first and then enlarged (memory and speed).
"""
import hashlib
import itertools
import struct
import zlib

import px
from px import Img

CHUNK_DEVICE = 1024        # maximum tile edge in device pixels (plan/facts/S1.md Q8)
MINI_MAX = 480             # longer side of the minimap in drawing pixels
GLOW_STEPS = 24            # alpha levels of a glow image


def digest(data):
    return hashlib.sha256(data).hexdigest()[:8]


def rgba(img):
    """px.Img -> bytes (RGBA, row after row)."""
    return bytes(itertools.chain.from_iterable(img.p))


def from_rgba(w, h, raw):
    im = Img(w, h)
    im.p = [tuple(raw[i:i + 4]) for i in range(0, len(raw), 4)]
    return im


def _png(w, h, rows):
    raw = b''.join(rows)

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def png_scaled(raw, w, h, n, box=None):
    """PNG bytes of the box (x, y, bw, bh) of an RGBA buffer (w x h), enlarged n times with nearest sampling."""
    x0, y0, bw, bh = box if box else (0, 0, w, h)
    rows = []
    for y in range(y0, y0 + bh):
        src = raw[(y * w + x0) * 4:(y * w + x0 + bw) * 4]
        if n == 1:
            line = bytes(src)
        else:
            line = bytearray(len(src) * n)
            for b in range(4):
                for r in range(n):
                    line[b + 4 * r::4 * n] = src[b::4]
            line = bytes(line)
        rows.extend([b'\x00' + line] * n)
    return _png(bw * n, bh * n, rows)


def png_of(img, n=1):
    return png_scaled(rgba(img), img.w, img.h, n)


def is_empty(raw, w, box):
    x0, y0, bw, bh = box
    for y in range(y0, y0 + bh):
        if any(raw[(y * w + x0) * 4 + 3:(y * w + x0 + bw) * 4:4]):
            return False
    return True


def chunk_size(n):
    """Tile edge in drawing pixels for scale n."""
    return max(1, CHUNK_DEVICE // n)


def chunk_boxes(w, h, n):
    s = chunk_size(n)
    return [(x, y, min(s, w - x), min(s, h - y)) for y in range(0, h, s) for x in range(0, w, s)]


# ----------------------------------------------------------------------------- figures
def canonical_sheet(sprite):
    """One sheet for a resolved sprite: a row per present (slot, direction), columns = frames.
    Returns (Img, anims, cols, rows) with anims = {slot: {dir: {row, frames, fps, loop[, durations]}}}."""
    order = sprite.rows()
    cols = max([len(sprite.anims[s][d]['cells']) for s, d in order] or [1])
    cw, ch = sprite.cell
    sheet = Img(cw * cols, ch * max(1, len(order)))
    anims = {}
    for row, (slot, d) in enumerate(order):
        a = sprite.anims[slot][d]
        n = len(a['cells'])
        for i in range(n):
            sheet.blit(sprite.frame(slot, d, i), i * cw, row * ch)
        e = {'row': row, 'frames': n, 'fps': a['fps'], 'loop': a['loop']}
        if a.get('durations'):
            e['durations'] = a['durations']
        anims.setdefault(slot, {})[d] = e
    return sheet, anims, cols, max(1, len(order))


def head_top(sprite):
    """Topmost opaque row of the first idle picture (direction down if present)."""
    dirs = sprite.anims.get('idle') or {}
    if not dirs:
        return 0
    d = 'down' if 'down' in dirs else next(iter(dirs))
    bb = sprite.frame('idle', d, 0).bbox()
    return bb[1] if bb else 0


def default_portrait(sprite):
    dirs = sprite.anims.get('idle') or {}
    d = 'down' if 'down' in dirs else next(iter(dirs))
    return sprite.frame('idle', d, 0)


# ----------------------------------------------------------------------------- night, light, minimap
def hex_rgb(c):
    return px.col(c)[:3]


def night_version(day, tint, lights):
    """Day picture multiplied with the theme's night colour (never plain black), brightened at the light sources.
    lights: [(cx, cy, radius_px, colour)] in picture pixels."""
    t = hex_rgb(tint)
    out = day.multiply((t[0], t[1], t[2], 255))
    for cx, cy, rad, colour in lights:
        lc = hex_rgb(colour)
        x0, x1 = max(0, int(cx - rad)), min(day.w, int(cx + rad) + 1)
        y0, y1 = max(0, int(cy - rad)), min(day.h, int(cy + rad) + 1)
        for y in range(y0, y1):
            dy = y + 0.5 - cy
            for x in range(x0, x1):
                dx = x + 0.5 - cx
                d2 = (dx * dx + dy * dy) / (rad * rad)
                if d2 >= 1.0:
                    continue
                i = y * day.w + x
                dp = day.p[i]
                if dp[3] == 0:
                    continue
                f = (1.0 - d2 ** 0.5) ** 2
                op = out.p[i]
                lit = [dp[k] * 0.8 + lc[k] * 0.2 for k in range(3)]
                out.p[i] = (round(op[0] + (lit[0] - op[0]) * f), round(op[1] + (lit[1] - op[1]) * f),
                            round(op[2] + (lit[2] - op[2]) * f), op[3])
    return out


def glow_image(radius_px):
    """Soft round light picture: white, alpha falls off towards the edge (quantised to GLOW_STEPS levels)."""
    r = int(round(radius_px))
    size = 2 * r
    im = Img(size, size)
    for y in range(size):
        for x in range(size):
            d = (((x + 0.5 - r) ** 2 + (y + 0.5 - r) ** 2) ** 0.5) / r
            if d < 1.0:
                a = (1.0 - d) ** 2
                q = round(a * GLOW_STEPS) * 255 // GLOW_STEPS
                if q:
                    im.p[y * size + x] = (255, 255, 255, q)
    return im


def minimap(img, max_side=MINI_MAX):
    """Box-averaged reduction by an integer factor so that the longer side is at most max_side. -> (Img, scale)."""
    k = max(1, -(-max(img.w, img.h) // max_side))
    w, h = img.w // k, img.h // k
    out = Img(w, h)
    p, W = img.p, img.w
    area = k * k
    for y in range(h):
        for x in range(w):
            r = g = b = a = 0
            for yy in range(y * k, y * k + k):
                base = yy * W + x * k
                for c in p[base:base + k]:
                    r += c[0]
                    g += c[1]
                    b += c[2]
                    a += c[3]
            out.p[y * w + x] = (r // area, g // area, b // area, a // area)
    return out, 1.0 / k
