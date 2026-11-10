"""terrain_util: shared helpers for the camp terrain library.

Hash noise, palettes, shaded polygons / ellipses / tapered lines, selective outline, ground shadows and the
Sprite canvas that turns art + shadow into a px.Prop. Python standard library + tools/px.py only.
"""
import math
import sys

sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..'))
from px import Img, col, shade, mix, Prop  # noqa: E402

TILE = 32


# ----------------------------------------------------------------------------- noise
def h2(x, y, s=0):
    """Integer hash -> float in [0, 1). Same input, same output, on every machine."""
    n = (int(x) * 374761393 + int(y) * 668265263 + int(s) * 362437 + 0x9E3779B9) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    n ^= n >> 16
    n = (n * 2246822519) & 0xffffffff
    n ^= n >> 13
    return n / 4294967296.0


def vnoise(x, y, scale, s=0):
    """Smooth value noise in [0, 1) with features about `scale` px wide."""
    fx, fy = x / scale, y / scale
    ix, iy = math.floor(fx), math.floor(fy)
    tx, ty = fx - ix, fy - iy
    tx = tx * tx * (3 - 2 * tx)
    ty = ty * ty * (3 - 2 * ty)
    a, b = h2(ix, iy, s), h2(ix + 1, iy, s)
    c, d = h2(ix, iy + 1, s), h2(ix + 1, iy + 1, s)
    top = a + (b - a) * tx
    return top + ((c + (d - c) * tx) - top) * ty


# ----------------------------------------------------------------------------- palettes (dark -> light)
def ramp(*hexes):
    return [col(h) for h in hexes]


WOOD = ramp('#2e211f', '#4a352b', '#684c38', '#866547', '#a3825a', '#bf9f72')      # weathered brown timber
WOOD_GREY = ramp('#2f2828', '#493d38', '#655549', '#806e5c', '#9b8870', '#b5a388')  # old grey timber
WOOD_RED = ramp('#301d1c', '#4e2f26', '#6f4531', '#8f5d3e', '#ab7950', '#c59868')   # warmer planks
CUT = ramp('#7d5f3e', '#a58252', '#c7a570', '#dfc592', '#efdcb0')                   # freshly cut wood
ROPE = ramp('#54422c', '#806840', '#ac8f5a', '#cfb57e')
CANVAS = ramp('#5a4c40', '#7f6e57', '#a39072', '#c4b28b', '#ddcfa9', '#eee4c6')
BONE = ramp('#7f7686', '#a79ca6', '#cbc0c4', '#e3dbda', '#eee8e6', '#fbf8f3')
RED = ramp('#3a0a16', '#640b16', '#8d0509', '#a10203', '#c8161d', '#e0483b')
BLUE = ramp('#2c344d', '#42506f', '#5c6d92', '#7a8bb0', '#a2b0ce', '#c3cee2')
STONE = ramp('#35343f', '#4f4e5a', '#6c6b74', '#8a888d', '#a7a5a3', '#c4c2ba')
IRON = ramp('#1f1f28', '#343540', '#51535f', '#787b87', '#a9adb6', '#d6dade')
LEAF = ramp('#22382e', '#2f4d35', '#40663a', '#568241', '#729d4c', '#93b75f')
PINE = ramp('#1b302f', '#254339', '#315943', '#43724c', '#5b8c56', '#7ba665')
OLIVE = ramp('#2b3524', '#3f4c2e', '#586839', '#73854a', '#90a15f', '#abb97a')
BARK = ramp('#2a2022', '#40302c', '#594436', '#735a44', '#8d7255', '#a68c6c')
THATCH = ramp('#4a3a26', '#6e5732', '#917641', '#b39855', '#cfb770', '#e2d090')
GOLD = ramp('#6b4a1c', '#9a7024', '#c99a34', '#e8c458', '#f8e698')
EMBER = ramp('#3a0e0a', '#7a1c0c', '#c43c10', '#f07818', '#ff9a2e', '#ffd070', '#fff4c0')
SHADOW = (18, 18, 34)


def tone(r, i):
    """Clamped ramp lookup (index may run off either end)."""
    return r[max(0, min(len(r) - 1, int(i)))]


# ----------------------------------------------------------------------------- shapes
def _paint(img, x, y, c):
    if callable(c):
        c = c(x, y)
        if c is None:
            return
    c = col(c)
    if c[3] == 255:
        img.set(x, y, c)
    else:
        img.put(x, y, c)


def poly(img, pts, c):
    """Fill a polygon (even-odd, pixel centres). c is a colour or a shader fn(x, y) -> colour | None."""
    ys = [p[1] for p in pts]
    n = len(pts)
    for y in range(int(math.floor(min(ys))), int(math.ceil(max(ys))) + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            xa, ya = pts[i]
            xb, yb = pts[(i + 1) % n]
            if (ya <= yc < yb) or (yb <= yc < ya):
                xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            for x in range(int(math.ceil(xs[i] - 0.5)), int(math.floor(xs[i + 1] - 0.5)) + 1):
                _paint(img, x, y, c)
    return img


def ell(img, cx, cy, rx, ry, c):
    """Filled ellipse with a colour or shader."""
    for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
            if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                _paint(img, x, y, c)
    return img


def rect(img, x, y, w, h, c):
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            _paint(img, xx, yy, c)
    return img


def line(img, x0, y0, x1, y1, c):
    """1 px line that also accepts shader colours."""
    x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    while True:
        _paint(img, x0, y0, c)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy
    return img


def limb(img, x0, y0, x1, y1, w0, w1, c):
    """Tapered thick stroke (branches, poles drawn at an angle)."""
    steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
    for i in range(steps + 1):
        t = i / steps
        x, y, w = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w0 + (w1 - w0) * t
        r = w / 2.0
        for yy in range(int(math.floor(y - r)), int(math.ceil(y + r)) + 1):
            for xx in range(int(math.floor(x - r)), int(math.ceil(x + r)) + 1):
                if (xx + 0.5 - x) ** 2 + (yy + 0.5 - y) ** 2 <= r * r + 0.3:
                    _paint(img, xx, yy, c)
    return img


def opaque(img, x, y):
    return img.get(x, y)[3] > 200


# ----------------------------------------------------------------------------- outline and shadow
def outline_sel(img, light=0.58, dark=0.36, ink='#1a1620', ink_amt=0.30):
    """Selective outer outline: every empty pixel that touches the art gets a darker shade of the colour it
    touches. Edges facing the light (top, left) get the lighter outline, bottom and right the darker one."""
    ink = col(ink)
    o = img.copy()
    w, h, p = img.w, img.h, img.p
    for y in range(h):
        for x in range(w):
            if p[y * w + x][3] != 0:
                continue
            src, f = None, None
            # the neighbour below / right of us is art -> we sit on a top / left edge (lit)
            for dx, dy, ff in ((0, -1, dark), (-1, 0, dark), (0, 1, light), (1, 0, light)):
                xx, yy = x + dx, y + dy
                if 0 <= xx < w and 0 <= yy < h and p[yy * w + xx][3] > 200:
                    if f is None or ff < f:
                        src, f = p[yy * w + xx], ff
            if src is not None:
                c = shade(src, f)
                o.p[y * w + x] = mix(c, ink, ink_amt)[:3] + (255,)
    return o


def shadow_ell(sh, cx, cy, rx, ry, a=62):
    """Soft ground shadow: a core ellipse and a fainter rim."""
    for y in range(int(cy - ry) - 3, int(cy + ry) + 4):
        for x in range(int(cx - rx) - 3, int(cx + rx) + 4):
            d = ((x + 0.5 - cx) / (rx + 1.6)) ** 2 + ((y + 0.5 - cy) / (ry + 1.2)) ** 2
            if d > 1.0:
                continue
            d2 = ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2
            aa = a if d2 <= 0.72 else (a * 2 // 3 if d2 <= 1.0 else a // 3)
            cur = sh.get(x, y)[3]
            if aa > cur:
                sh.set(x, y, SHADOW + (aa,))
    return sh


def shadow_poly(sh, pts, a=62):
    """Ground shadow polygon with a 1 px fainter rim."""
    tmp = Img(sh.w, sh.h)
    poly(tmp, pts, (0, 0, 0, 255))
    w, h = sh.w, sh.h
    for y in range(h):
        for x in range(w):
            if tmp.p[y * w + x][3]:
                aa = a
            elif any(tmp.get(x + dx, y + dy)[3] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                aa = a // 2
            else:
                continue
            if aa > sh.p[y * w + x][3]:
                sh.p[y * w + x] = SHADOW + (aa,)
    return sh


class Sprite:
    """Working canvas for one prop: `art` (gets the selective outline), `sh` (ground shadow, drawn under the art),
    `over` (drawn last without outline: glow, sparks) and the anchor in canvas pixels."""

    def __init__(self, w, h, ax, ay):
        self.art, self.sh, self.over = Img(w, h), Img(w, h), Img(w, h)
        self.w, self.h, self.ax, self.ay = w, h, ax, ay

    def flatten(self, outline=True):
        art = outline_sel(self.art) if outline else self.art
        out = Img(self.w, self.h)
        out.blit(self.sh, 0, 0)
        out.blit(art, 0, 0)
        out.blit(self.over, 0, 0)
        return out

    def prop(self, name, footprint=(1, 1), light=None, tags=(), outline=True, frames=None):
        out = self.flatten(outline)
        bb = out.bbox()
        x0, y0, x1, y1 = bb
        img = out.crop(x0, y0, x1 - x0 + 1, y1 - y0 + 1)
        fr = None
        if frames:
            fr = [img] + [f.crop(x0, y0, x1 - x0 + 1, y1 - y0 + 1) for f in frames]
        return Prop(name, img, anchor=(self.ax - x0, self.ay - y0), footprint=footprint, frames=fr, light=light, tags=tags)


# ----------------------------------------------------------------------------- material helpers
def cyl(t):
    """Tone offset across a vertical cylinder lit from the top-left; t = 0 (left) .. 1 (right). Returns -2..+2."""
    if t < 0.10:
        return 0
    if t < 0.30:
        return 2
    if t < 0.50:
        return 1
    if t < 0.72:
        return 0
    if t < 0.90:
        return -1
    return -2


def log_v(img, x, y0, y1, w, pal, seed=0, base=3, tip=None):
    """Upright log from y0 (top) to y1 (bottom, inclusive), w px wide, with grain, knots and a damp foot.
    tip: None (flat) or 'point' (sharpened stake, drawn above y0 over `w` rows)."""
    for yy in range(y0, y1 + 1):
        for xx in range(w):
            t = (xx + 0.5) / w
            k = base + cyl(t)
            # long grain streaks
            g = h2(x + xx, (yy + int(h2(x + xx, 7, seed) * 23)) // (5 + int(h2(x + xx, 3, seed) * 7)), seed)
            if g < 0.17 and 0 < xx < w - 1:
                k -= 1
            elif g > 0.90 and 0 < xx < w - 2:
                k += 1
            if yy > y1 - 3:
                k -= 1                      # damp foot
            if yy == y1:
                k -= 1
            img.set(x + xx, yy, tone(pal, k))
    # a knot or two
    n = int(h2(x, y0, seed + 5) * 2.4)
    for i in range(n):
        ky = y0 + 8 + int(h2(x, i, seed + 9) * max(1, (y1 - y0 - 18)))
        kx = x + 2 + int(h2(x, i, seed + 11) * max(1, w - 5))
        img.set(kx, ky, tone(pal, base - 3))
        img.set(kx + 1, ky, tone(pal, base - 2))
        img.set(kx, ky - 1, tone(pal, base + 1))
        img.set(kx + 1, ky + 1, tone(pal, base - 2))
    if tip == 'point':
        # sharpened tip: two facets of pale cut wood, lit one left, shaded one right
        rows = w
        for r in range(rows):
            half = max(1, int(round((r + 1) * (w / 2.0) / rows)))
            yy = y0 - rows + r
            cxm = x + w // 2
            for xx in range(cxm - half, cxm + half):
                left = xx < cxm
                k = 3 if left else 1
                if left and xx == cxm - half:
                    k = 4
                if not left and xx == cxm + half - 1:
                    k = 0
                if r < 2:
                    k = min(4, k + 1)
                img.set(xx, yy, tone(CUT, k))
        # bark collar under the cut
        for xx in range(w):
            img.set(x + xx, y0, tone(pal, base + cyl((xx + 0.5) / w) - 1))


def rope_h(img, x0, x1, y, sag=0, thick=2, pal=ROPE):
    """Horizontal twisted rope from x0 to x1 (sagging by `sag` px in the middle)."""
    n = max(1, x1 - x0)
    for x in range(x0, x1 + 1):
        t = (x - x0) / n
        yy = y + int(round(sag * 4 * t * (1 - t)))
        for k in range(thick):
            twist = (x + k) % 3
            c = tone(pal, 3 if (twist == 0 and k == 0) else (2 if k == 0 else (0 if twist == 1 else 1)))
            img.set(x, yy + k, c)


def rope_line(img, x0, y0, x1, y1, pal=ROPE):
    """Thin guy rope: 1 px line with an alternating twist."""
    cnt = [0]

    def sh(x, y):
        cnt[0] += 1
        return tone(pal, 2 if cnt[0] % 3 else 0)
    line(img, x0, y0, x1, y1, sh)


def peg(img, x, y):
    """Small wooden tent peg with its foot at (x, y)."""
    img.set(x, y, tone(WOOD, 1))
    img.set(x, y - 1, tone(WOOD, 3))
    img.set(x, y - 2, tone(WOOD, 4))
    img.set(x + 1, y - 1, tone(WOOD, 1))


def shingles(img, x, y, w, h, pal, seed=0, row_h=5, tile_w=6, lit=0):
    """Shader for courses of wooden shingles starting at (x, y): each course lies in the shadow of the one above
    it and ends in a lighter, slightly ragged butt edge."""
    def sh(px_, py_):
        yy = py_ - y
        r = yy // row_h
        ry = yy % row_h
        off = (r % 2) * (tile_w // 2) + int(h2(r, 1, seed) * 3)
        n = (px_ - x + off) // tile_w
        rx = (px_ - x + off) % tile_w
        v = h2(n, r, seed)
        k = 2 + lit + (1 if v > 0.78 else (-1 if v < 0.2 else 0))
        if ry == 0:
            # the butt of the course above: ragged, so some shingles of this course start a pixel lower
            off2 = ((r - 1) % 2) * (tile_w // 2) + int(h2(r - 1, 1, seed) * 3)
            n2 = (px_ - x + off2) // tile_w
            k = (1 + lit) if h2(n2, r - 1, seed + 7) < 0.65 else k - 1
            k = min(k, 1 + lit)
        elif ry == 1:
            k -= 1                                # soft shade under the course above
        elif ry == row_h - 1:
            k += 1                                # lit butt edge
        if rx == tile_w - 1 and ry >= 2:
            k -= 1                                # joint between two shingles
        elif h2(px_, r, seed + 3) < 0.10 and ry > 1:
            k -= 1                                # grain
        return tone(pal, k)
    return sh
