"""props_kit: palette ramps and drawing helpers for the camp props (stdlib + px only).

Conventions used by every props_*.py file in this folder:
  * A prop is drawn on a roomy canvas (`Cv`) around a ground point (gx, gy): gy is the lowest row that
    still touches the ground, gx the centre of the base. That point becomes the Prop anchor.
  * The art is built from layers. Every layer is stamped with a *selective outline*: a ring in a darker
    shade of the layer's own edge colour, lighter on the top/left (lit) side, darker on the bottom/right.
    Layers stamped later overlap earlier ones, so their ring also separates the parts from each other.
  * Light comes from the top-left; the soft ground shadow falls to the bottom-right.
  * Ramps go from darkest (index 0) to highlight (last index); index 3 is the usual mid tone.
"""
import math
import random
import sys

sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..'))
from px import Img, col, shade, mix, from_ascii, text, Prop, CLEAR  # noqa: E402,F401

# ----------------------------------------------------------------------------- palette
WOOD = ['#2c1d19', '#4b3126', '#6a4631', '#885e3c', '#a67949', '#c49a63']      # warm brown timber
WOOD_D = ['#231916', '#3a2922', '#533b2d', '#6b4e3a', '#846349', '#9f7c5b']    # old, weathered timber
WOOD_L = ['#5c4129', '#8c6741', '#b28c5a', '#cfaa74', '#e2c48e', '#f1dcae']    # fresh-cut pale wood
BARK = ['#221916', '#392b24', '#524034', '#6b5645', '#857059', '#9d8a70']
IRON = ['#15151d', '#282933', '#3e404c', '#595c6a', '#7c808c', '#a6aab3']      # black iron
STEEL = ['#262833', '#474b59', '#6c7282', '#949baa', '#bdc4cf', '#e8ecf1']     # polished steel
STONE = ['#34353e', '#4f525d', '#6d717d', '#8d919b', '#aeb2b9', '#cdd0d4']
RED = ['#3d0609', '#63080c', '#870509', '#a10203', '#c8161d', '#e0473e']       # blood red cloth
CANVAS = ['#4e4031', '#78644b', '#9d8564', '#bea57f', '#d8c39c', '#ecdcbc']    # sackcloth / linen
PARCH = ['#70573a', '#9d7d53', '#c09d6e', '#d9b98a', '#ead2a8', '#f6e7c8']
STRAW = ['#5a4720', '#84692d', '#aa8a40', '#c6a758', '#dac27a', '#ebdba2']
ROPE = ['#4b3a22', '#775e37', '#a38450', '#c7a970', '#e0c892', '#efdcb0']
LEATHER = ['#2a1811', '#47291b', '#653d27', '#845436', '#a36e48', '#bf8a60']
COAL = ['#0f0f14', '#1b1b23', '#2b2b37', '#404257', '#5d6078', '#8185a0']
WATER = ['#1d3147', '#2b4a66', '#3e6988', '#5d8dac', '#92bbd1', '#d3e8f0']
BRASS = ['#4f3711', '#84601d', '#b6882b', '#dcb244', '#f3d877', '#fff0b0']
BONE = ['#6e6763', '#958e89', '#bdb6b1', '#dcd5d1', '#eee8e6', '#ffffff']
BLUE = ['#252c42', '#3b4868', '#5a6b91', '#7f90b4', '#a2b0ce', '#c8d2e6']      # moonlight blue-grey cloth
GREEN = ['#1d2f22', '#2d4a32', '#416648', '#5a835c', '#7ba077', '#a0bf97']
FIRE = ['#7d1b0b', '#c2330f', '#ec651b', '#ff9a2e', '#ffc94e', '#fff2ae']
ASH = ['#201c1f', '#353035', '#4d474c', '#69636a', '#8a858b']

SHADOW = (18, 14, 28)
OUT_TINT = col('#1a1620')


def R(ramp, i):
    """Ramp colour by index, clamped."""
    return col(ramp[0 if i < 0 else len(ramp) - 1 if i >= len(ramp) else int(i)])


def rnd(seed):
    return random.Random(seed)


# ----------------------------------------------------------------------------- outline / canvas
def outline_sel(im, dark=0.40, lite=0.56, tint=0.30):
    """New image with a 1px selective outline: darker shade of the neighbouring colours, lighter where the
    edge faces the light (top/left)."""
    bb = im.bbox()
    o = im.copy()
    if not bb:
        return o
    x0, y0, x1, y1 = bb
    w, h, p = im.w, im.h, im.p
    for y in range(max(0, y0 - 1), min(h, y1 + 2)):
        for x in range(max(0, x0 - 1), min(w, x1 + 2)):
            if p[y * w + x][3] > 127:
                continue
            r = g = b = n = 0
            lit = shadow = False
            for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                xx, yy = x + dx, y + dy
                if 0 <= xx < w and 0 <= yy < h:
                    c = p[yy * w + xx]
                    if c[3] > 127:
                        r += c[0]; g += c[1]; b += c[2]; n += 1
                        if dx == 1 or dy == 1:
                            lit = True
                        else:
                            shadow = True
            if not n:
                continue
            f = dark if shadow else lite
            c = (r * f / n, g * f / n, b * f / n)
            o.p[y * w + x] = (round(c[0] + (OUT_TINT[0] - c[0]) * tint), round(c[1] + (OUT_TINT[1] - c[1]) * tint),
                              round(c[2] + (OUT_TINT[2] - c[2]) * tint), 255)
    return o


class Cv:
    """Working canvas for one prop frame: shadow layer + outlined body layers + raw overlay."""

    def __init__(self, w=112, h=112, gx=None, gy=None):
        self.w, self.h = w, h
        self.gx = w // 2 if gx is None else gx
        self.gy = h - 14 if gy is None else gy
        self.body = Img(w, h)
        self.sh = [0] * (w * h)

    def layer(self):
        return Img(self.w, self.h)

    def add(self, layer, outline=True, **kw):
        """Stamp a layer on the body (with selective outline unless outline=False)."""
        self.body.blit(outline_sel(layer, **kw) if outline else layer, 0, 0)
        return self

    def shadow(self, cx, cy, rx, ry, a=92):
        """Soft elliptical ground shadow (two alpha steps), centre in canvas px."""
        for yy in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for xx in range(int(cx - rx) - 1, int(cx + rx) + 2):
                if 0 <= xx < self.w and 0 <= yy < self.h:
                    d = ((xx + 0.5 - cx) / rx) ** 2 + ((yy + 0.5 - cy) / ry) ** 2
                    if d <= 1.0:
                        v = a if d <= 0.5 else a * 0.5
                        i = yy * self.w + xx
                        if v > self.sh[i]:
                            self.sh[i] = v
        return self

    def shadow_rect(self, x, y, w, h, a=92):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if 0 <= xx < self.w and 0 <= yy < self.h:
                    edge = xx in (x, x + w - 1) or yy in (y, y + h - 1)
                    v = a * 0.5 if edge else a
                    i = yy * self.w + xx
                    if v > self.sh[i]:
                        self.sh[i] = v
        return self

    def base_shadow(self, w, depth=4, dx=3, dy=0, a=92):
        """Standard shadow for an object whose base is w px wide: an ellipse pushed to the bottom-right."""
        return self.shadow(self.gx + dx, self.gy - depth / 2 + 1.5 + dy, w / 2 + 2, depth / 2 + 2, a)

    def done(self):
        out = Img(self.w, self.h)
        out.p = [(SHADOW[0], SHADOW[1], SHADOW[2], round(v)) if v else CLEAR for v in self.sh]
        out.blit(self.body, 0, 0)
        return out


def make(name, frames, anchor, footprint=(1, 1), light=None, tags=()):
    """Crop the frame canvases to their common bounding box and build the Prop."""
    if isinstance(frames, Img):
        frames = [frames]
    bbs = [f.bbox() for f in frames]
    x0 = min(b[0] for b in bbs); y0 = min(b[1] for b in bbs)
    x1 = max(b[2] for b in bbs); y1 = max(b[3] for b in bbs)
    imgs = [f.crop(x0, y0, x1 - x0 + 1, y1 - y0 + 1) for f in frames]
    return Prop(name, imgs[0], (anchor[0] - x0, anchor[1] - y0), footprint=footprint,
                frames=imgs if len(imgs) > 1 else None, light=light, tags=tags)


# ----------------------------------------------------------------------------- materials
def wood_h(im, x, y, w, h, ramp=WOOD, base=3, seed=1, top=True, bot=True, end=True, grain=1.0):
    """Horizontal board: lit top row, dark bottom row, sparse grain dashes."""
    r = rnd(seed * 7919 + x * 31 + y)
    im.rect(x, y, w, h, R(ramp, base))
    if h >= 3 and w >= 4:
        n = max(1, int(w * (h - 2) * grain / 14))
        for _ in range(n):
            gy = y + r.randint(1, h - 2)
            gx = x + r.randint(0, max(0, w - 3))
            ln = min(r.randint(2, 6), x + w - gx)
            im.hline(gx, gy, ln, R(ramp, base - 1) if r.random() < 0.6 else R(ramp, base + 1))
    if top and h >= 2:
        im.hline(x, y, w, R(ramp, base + 1))
    if bot and h >= 3:
        im.hline(x, y + h - 1, w, R(ramp, base - 1))
    if end and w >= 3:
        im.vline(x + w - 1, y, h, R(ramp, base - 1))


def wood_v(im, x, y, w, h, ramp=WOOD, base=3, seed=1, left=True, right=True, grain=1.0, cap=True):
    """Vertical board or post: lit left column, dark right column, sparse grain dashes."""
    r = rnd(seed * 104729 + x * 17 + y)
    im.rect(x, y, w, h, R(ramp, base))
    if w >= 3 and h >= 4:
        n = max(1, int((w - 2) * h * grain / 14))
        for _ in range(n):
            gx = x + r.randint(1, w - 2)
            gy = y + r.randint(0, max(0, h - 3))
            ln = min(r.randint(2, 6), y + h - gy)
            im.vline(gx, gy, ln, R(ramp, base - 1) if r.random() < 0.6 else R(ramp, base + 1))
    if left and w >= 2:
        im.vline(x, y, h, R(ramp, base + 1))
    if right and w >= 3:
        im.vline(x + w - 1, y, h, R(ramp, base - 1))
    if cap and h >= 3:
        im.hline(x, y, w, R(ramp, base + 2))


def cyl_tone(u):
    """Tone offset across a vertical cylinder, u = -1 (left edge) .. 1 (right edge), light from the left."""
    if u < -0.82:
        return 2
    if u < -0.58:
        return 3
    if u < -0.18:
        return 4
    if u < 0.32:
        return 3
    if u < 0.72:
        return 2
    return 1


def cyl(im, cx, cy0, cy1, ry, rx, ramp, tone=cyl_tone, staves=(), shift=0):
    """Vertical cylinder in 3/4 view: side wall from the ellipse centre row cy0 (top) to cy1 (bottom); the
    bottom follows the front arc of the base ellipse. rx may be a function t -> radius (t 0 top .. 1 bottom)."""
    rxf = rx if callable(rx) else (lambda t: rx)
    hh = max(1e-6, cy1 - cy0)
    rb = rxf(1.0)
    for y in range(int(cy0), int(cy1 + ry) + 2):
        t = min(1.0, max(0.0, (y + 0.5 - cy0) / hh))
        r = rxf(t)
        for x in range(int(cx - r) - 1, int(cx + r) + 2):
            dx = x + 0.5 - cx
            if abs(dx) > r:
                continue
            if y + 0.5 > cy1:
                ub = dx / rb
                if ub * ub + ((y + 0.5 - cy1) / ry) ** 2 > 1.0:
                    continue
            u = dx / r
            k = tone(u) + shift
            for s in staves:
                if abs(dx - s * r) < 0.5:
                    k -= 1
            im.set(x, y, R(ramp, k))


def hoop(im, cx, cy, rx, ry, th, ramp, tone=cyl_tone, shift=0):
    """Band around a cylinder: the front arc of the ellipse (cx, cy, rx, ry), th px thick."""
    for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
        u = (x + 0.5 - cx) / rx
        if abs(u) > 1:
            continue
        yb = math.floor(cy + ry * math.sqrt(1 - u * u) - 0.5)
        for k in range(th):
            c = R(ramp, tone(u) + shift + (1 if k == th - 1 and th > 1 else 0) - (1 if k == 0 and th > 2 else 0))
            im.set(x, yb - k, c)


def ring(im, cx, cy, rx, ry, c_rim, c_in, t=1.5, ty=1.0):
    """Ellipse with a rim: outer ellipse in c_rim, inner ellipse (smaller by t, ty) in c_in."""
    im.ellipse(cx, cy, rx, ry, c_rim)
    if rx - t > 0.5 and ry - ty > 0.5:
        im.ellipse(cx, cy, rx - t, ry - ty, c_in)


def dots(im, pts, c):
    for x, y in pts:
        im.set(x, y, c)


def rope_line(im, x0, y0, x1, y1, ramp=ROPE, a=3, b=1):
    """1px rope: alternating light/dark pixels along a line."""
    tmp = Img(im.w, im.h)
    tmp.line(x0, y0, x1, y1, '#fff')
    n = 0
    xs = range(x0, x1 + 1) if x0 <= x1 else range(x0, x1 - 1, -1)
    if abs(x1 - x0) >= abs(y1 - y0):
        for x in xs:
            for y in range(min(y0, y1), max(y0, y1) + 1):
                if tmp.get(x, y)[3]:
                    im.set(x, y, R(ramp, a if n % 2 == 0 else b))
                    n += 1
    else:
        ys = range(y0, y1 + 1) if y0 <= y1 else range(y0, y1 - 1, -1)
        for y in ys:
            for x in range(min(x0, x1), max(x0, x1) + 1):
                if tmp.get(x, y)[3]:
                    im.set(x, y, R(ramp, a if n % 2 == 0 else b))
                    n += 1


def art(rows, *ramps, extra=None):
    """ASCII art with ramp shorthands: digits 0-5 index the first ramp, a-f the second, g-l the third,
    m-r the fourth, s-x the fifth. `extra` adds single characters -> colours. '.' and ' ' are clear."""
    pal = {}
    keys = ['012345', 'abcdef', 'ghijkl', 'mnopqr', 'stuvwx']
    for ramp, ks in zip(ramps, keys):
        for i, ch in enumerate(ks):
            pal[ch] = R(ramp, i)
    if extra:
        pal.update({k: col(v) for k, v in extra.items()})
    return from_ascii(rows, pal)


def stamp(im, sprite, x, y, flip=False):
    im.blit(sprite, x, y, flip=flip)
    return im


# ----------------------------------------------------------------------------- fire
_PROFILE = [(0.0, 0.62), (0.12, 0.92), (0.26, 1.0), (0.45, 0.82), (0.65, 0.52), (0.85, 0.24), (1.0, 0.0)]


def _prof(t):
    for (t0, v0), (t1, v1) in zip(_PROFILE, _PROFILE[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return 0.0


def _tongue(mask, w, cx, by, width, height, sway):
    for i in range(int(height) + 1):
        t = i / max(1.0, height)
        hw = width / 2 * _prof(t)
        c = cx + sway * t * t
        y = by - i
        for x in range(int(math.floor(c - hw)), int(math.ceil(c + hw))):
            if abs(x + 0.5 - c) <= hw + 0.05:
                mask.add((x, y))


def flame(im, cx, by, tongues, cols=None):
    """Layered flame. tongues: list of (dx, width, height, sway); drawn bottom-anchored at row `by`.
    Four nested layers (red-orange rim, orange, yellow, pale core)."""
    cols = cols or [R(FIRE, 1), R(FIRE, 2), R(FIRE, 3), R(FIRE, 4), R(FIRE, 5)]
    layers = [(1.0, 1.0), (0.80, 0.74), (0.56, 0.50), (0.32, 0.27)]
    masks = []
    for ws, hs in layers:
        m = set()
        for dx, width, height, sway in tongues:
            if width * ws >= 1.6 and height * hs >= 1.5:
                _tongue(m, im.w, cx + dx * (0.6 + 0.4 * ws), by, width * ws, height * hs, sway * hs)
        masks.append(m)
    outer = masks[0]
    for (x, y) in outer:
        edge = any((x + dx, y + dy) not in outer for dx, dy in ((1, 0), (-1, 0), (0, -1)))
        im.set(x, y, cols[0] if edge else cols[1])
    for m, c in zip(masks[1:], cols[2:]):
        for (x, y) in m:
            if (x, y) in outer:
                im.set(x, y, c)


def sparks(im, pts, c=None):
    for i, (x, y) in enumerate(pts):
        im.set(x, y, c or R(FIRE, 3 + (i % 2)))
