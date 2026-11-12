"""core: colour ramps, light-aware shapes and the tone canvas of the parametric chibi renderer.

A *shape* is a dict {(x, y): s}: the pixels it covers plus a light value s for each pixel
(s = surface normal . light direction, about -1..1, light from the top-left).
A *ramp* is four tones of one material: highlight, base, shadow, deep.
The *canvas* stores (ramp, tone) per pixel, so later parts can still darken what lies under them,
and a mirrored canvas ('right' = mirrored 'left') keeps the light on the top-left.
"""
import colorsys
import math
import os
import sys

sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools'))
from px import Img, col, mix  # noqa: E402

W, H = 32, 48
GROUND = 47.0                    # bottom edge of the sole row (row 46); row 47 is outline
OUTLINE = col('#1a1620')
LX, LY, LZ = -0.50, -0.65, 0.57  # unit vector towards the light: top-left and a little towards the viewer


def clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def lerp(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- colour ramps
def _hsv(c):
    r, g, b, _ = col(c)
    return colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)


def _rgb(h, s, v):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, clamp(s), clamp(v))
    return (round(r * 255), round(g * 255), round(b * 255), 255)


def _hue_to(h, target, amt):
    d = ((target - h + 0.5) % 1.0) - 0.5
    return h + max(-amt, min(amt, d))


class Ramp:
    """Four tones (0 highlight, 1 base, 2 shadow, 3 deep) and the light thresholds that pick them."""
    __slots__ = ('c', 'hi', 'sh')

    def __init__(self, colors, hi=0.6, sh=-0.3):
        self.c = tuple(col(x) for x in colors)
        self.hi, self.sh = hi, sh

    def __getitem__(self, i):
        return self.c[max(0, min(len(self.c) - 1, i))]


def ramp(base, kind='cloth'):
    """Build a hue-shifted 4-tone ramp from one base colour (shadows cooler, lights warmer)."""
    h, s, v = _hsv(base)
    if s < 0.10:                                   # greys: cool shadows, warm lights
        h_sh, h_hi, s_sh, s_hi = 0.68, 0.11, max(s, 0.10) + 0.05, s * 0.6
    else:
        s_sh, s_hi = s * 1.12 + 0.03, s * 0.80
        if h < 0.18 or h > 0.93:                   # red..yellow: shadows go redder
            h_sh, h_hi = _hue_to(h, 0.95, 0.045), _hue_to(h, 0.14, 0.03)
        elif h < 0.46:                             # greens: shadows go teal
            h_sh, h_hi = _hue_to(h, 0.56, 0.05), _hue_to(h, 0.16, 0.04)
        elif h < 0.74:                             # blues: shadows go violet
            h_sh, h_hi = _hue_to(h, 0.74, 0.04), _hue_to(h, 0.50, 0.03)
        else:                                      # purples
            h_sh, h_hi = _hue_to(h, 0.70, 0.03), _hue_to(h, 0.95, 0.03)
    lift = 0.10 if v < 0.35 else 0.03              # very dark materials still need a visible light tone
    if kind == 'skin':
        return Ramp([_rgb(h + 0.012, s * 0.80, v * 1.04 + 0.02), col(base),
                     _rgb(h - 0.022, min(1, s * 1.36 + 0.03), v * 0.865),
                     _rgb(h - 0.045, min(1, s * 1.60 + 0.06), v * 0.69)], hi=1.5, sh=-0.12)
    if kind == 'metal':
        return Ramp([_rgb(h_hi, s * 0.35, min(1, v * 1.32 + 0.10)), col(base),
                     _rgb(h_sh, s * 1.35 + 0.06, v * 0.70),
                     _rgb(h_sh, s * 1.55 + 0.10, v * 0.46)], hi=0.90, sh=0.22)
    if kind == 'hair':
        return Ramp([_rgb(h_hi, s_hi * 0.95, v * 1.30 + lift + 0.04), col(base),
                     _rgb(h_sh, s_sh, v * 0.74),
                     _rgb(h_sh, s_sh * 1.05, v * 0.52)], hi=2.0, sh=0.06)
    return Ramp([_rgb(h_hi, s_hi, v * 1.15 + lift), col(base),
                 _rgb(h_sh, s_sh, v * 0.77),
                 _rgb(h_sh, s_sh * 1.08, v * 0.56)], hi=0.965, sh=0.10)


def flat(c):
    """A one-colour 'ramp' for details that must not be shaded (eye white, glints)."""
    c = col(c)
    return Ramp([c, c, c, c])


# ---------------------------------------------------------------- shapes (true screen coordinates)
def lit(nx, ny):
    """Light value of a surface whose normal has the screen components (nx, ny), |n| <= 1."""
    n2 = nx * nx + ny * ny
    if n2 > 1.0:
        k = n2 ** 0.5
        nx, ny, n2 = nx / k, ny / k, 1.0
    return nx * LX + ny * LY + (1.0 - n2) ** 0.5 * LZ


FLAT = LZ          # light value of a surface that faces the viewer



def ell(cx, cy, rx, ry, p=2.0):
    """Filled (super)ellipse; p > 2 makes it boxier. Light value from the ellipsoid normal."""
    out = {}
    for y in range(int(math.floor(cy - ry)), int(math.ceil(cy + ry))):
        dy = (y + 0.5 - cy) / ry
        for x in range(int(math.floor(cx - rx)), int(math.ceil(cx + rx))):
            dx = (x + 0.5 - cx) / rx
            if abs(dx) ** p + abs(dy) ** p <= 1.0:
                out[(x, y)] = lit(dx, dy)
    return out


def cap(x0, y0, r0, x1, y1, r1):
    """Tapered limb: a capsule from (x0, y0) radius r0 to (x1, y1) radius r1."""
    out = {}
    vx, vy = x1 - x0, y1 - y0
    L2 = vx * vx + vy * vy or 1e-9
    rm = max(r0, r1)
    for y in range(int(math.floor(min(y0, y1) - rm)), int(math.ceil(max(y0, y1) + rm))):
        for x in range(int(math.floor(min(x0, x1) - rm)), int(math.ceil(max(x0, x1) + rm))):
            px_, py_ = x + 0.5 - x0, y + 0.5 - y0
            t = clamp((px_ * vx + py_ * vy) / L2)
            r = r0 + (r1 - r0) * t
            dx, dy = px_ - vx * t, py_ - vy * t
            if dx * dx + dy * dy <= r * r:
                rr = max(r, 0.6)
                out[(x, y)] = lit(dx / rr, dy / rr)
    return out


def tube(x0, y0, w0, x1, y1, w1, rt=0.0, rb=0.0, flat_=0.55):
    """Body section: from centre (x0, y0) half-width w0 down to (x1, y1) half-width w1, rounded corners.

    The light value is flat in the middle and falls off towards the left/right edges (a soft box)."""
    out = {}
    if y1 <= y0:
        return out
    for y in range(int(math.floor(y0)), int(math.ceil(y1))):
        yc = y + 0.5
        if yc < y0 or yc > y1:
            continue
        t = (yc - y0) / (y1 - y0)
        cx, hw = lerp(x0, x1, t), lerp(w0, w1, t)
        if rt > 0 and yc - y0 < rt:
            k = 1 - (yc - y0) / rt
            hw -= rt * (1 - math.sqrt(max(0.0, 1 - k * k)))
        if rb > 0 and y1 - yc < rb:
            k = 1 - (y1 - yc) / rb
            hw -= rb * (1 - math.sqrt(max(0.0, 1 - k * k)))
        if hw <= 0:
            continue
        for x in range(int(math.floor(cx - hw)), int(math.ceil(cx + hw))):
            dx = (x + 0.5 - cx) / hw
            if abs(dx) <= 1.0:
                nx = 0.0 if abs(dx) < flat_ else math.copysign((abs(dx) - flat_) / (1 - flat_), dx)
                ny = (2 * t - 1) ** 3 * 0.5
                out[(x, y)] = lit(nx, ny)
    return out


def poly(pts, s=FLAT):
    """Filled polygon (even-odd rule at pixel centres) with a constant light value."""
    out = {}
    ys = [p[1] for p in pts]
    xs = [p[0] for p in pts]
    n = len(pts)
    for y in range(int(math.floor(min(ys))), int(math.ceil(max(ys)))):
        yc = y + 0.5
        cross = []
        for i in range(n):
            (xa, ya), (xb, yb) = pts[i], pts[(i + 1) % n]
            if (ya <= yc < yb) or (yb <= yc < ya):
                cross.append(xa + (yc - ya) / (yb - ya) * (xb - xa))
        cross.sort()
        for i in range(0, len(cross) - 1, 2):
            for x in range(int(math.floor(min(xs))), int(math.ceil(max(xs)))):
                if cross[i] <= x + 0.5 < cross[i + 1]:
                    out[(x, y)] = s
    return out


def union(*shapes):
    """Union; where shapes overlap the first one keeps its light value."""
    out = {}
    for sh in reversed(shapes):
        out.update(sh)
    return out


def sub(a, *bs):
    return {k: v for k, v in a.items() if not any(k in b for b in bs)}


def inter(a, b):
    return {k: v for k, v in a.items() if k in b}


def shift(a, dx, dy):
    return {(x + dx, y + dy): v for (x, y), v in a.items()}


def relight(a, s):
    return {k: s for k in a}


def grow(a, s=0.0):
    """The shape plus a one-pixel ring around it (ring light value s)."""
    out = dict(a)
    for (x, y) in a:
        for k in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if k not in out:
                out[k] = s
    return out


# ---------------------------------------------------------------- canvas
class Canvas:
    """Tone canvas. All geometry helpers take *unmirrored* coordinates and mirror them when the
    canvas is mirrored, so one set of part code draws both 'left' and 'right' with correct light."""

    def __init__(self, mirror=False):
        self.m = mirror
        self.p = {}

    # geometry -------------------------------------------------------------
    def X(self, x):
        return W - x if self.m else x

    def PX(self, x):
        return W - 1 - x if self.m else x

    def ell(self, cx, cy, rx, ry, p=2.0):
        return ell(self.X(cx), cy, rx, ry, p)

    def cap(self, x0, y0, r0, x1, y1, r1):
        return cap(self.X(x0), y0, r0, self.X(x1), y1, r1)

    def tube(self, x0, y0, w0, x1, y1, w1, rt=0.0, rb=0.0, flat_=0.55):
        return tube(self.X(x0), y0, w0, self.X(x1), y1, w1, rt, rb, flat_)

    def poly(self, pts, s=FLAT):
        return poly([(self.X(x), y) for x, y in pts], s)

    def pts(self, coords, s=FLAT):
        """Shape from explicit pixels [(x, y), ...]."""
        return {(self.PX(x), y): s for x, y in coords}

    def span(self, y, x0, x1, s=FLAT):
        """Shape: one pixel row from x0 to x1 inclusive."""
        return {(self.PX(x), y): s for x in range(min(x0, x1), max(x0, x1) + 1)}

    def box(self, x0, y0, x1, y1, s=FLAT):
        """Shape: pixel rectangle, corners inclusive."""
        return {(self.PX(x), y): s for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)}

    def where(self, shape, fn):
        """Keep the pixels for which fn(unmirrored_x, y) is true."""
        return {k: v for k, v in shape.items() if fn(self.PX(k[0]), k[1])}

    # painting -------------------------------------------------------------
    def paint(self, shape, rmp, edge=1, tone=None, shift_=0, clip=None, rim=False, keep=None, line=False):
        """Paint a shape with a ramp. The tone comes from the light value; `edge` darkens the
        bottom/right silhouette pixels of the shape (1 = one step, 2 = straight to deep);
        `rim` lights its top/left silhouette pixels; `tone` forces one tone; `clip` restricts to a
        mask; `keep` leaves pixels that currently show one of those ramps untouched."""
        p = self.p
        if line:
            # a dark line where this part meets parts painted earlier: on its own right/bottom
            # edge pixels, and on the neighbour's pixels along its left edge
            own, other = [], []
            for (x, y) in shape:
                if ((x + 1, y) not in shape and (x + 1, y) in p) or ((x, y + 1) not in shape and (x, y + 1) in p):
                    own.append((x, y))
                if (x - 1, y) not in shape and (x - 1, y) in p:
                    other.append((x - 1, y))
        for k, s in shape.items():
            x, y = k
            if x < 0 or y < 0 or x >= W or y >= H:
                continue
            if clip is not None and k not in clip:
                continue
            if keep is not None and k in p and p[k][0] in keep:
                continue
            if tone is not None:
                t = tone
            else:
                t = 0 if s >= rmp.hi else 1 if s >= rmp.sh else 2
                if edge and ((x + 1, y) not in shape or (x, y + 1) not in shape):
                    t = 3 if edge == 2 else max(t, 2)
                elif rim and t == 1 and ((x - 1, y) not in shape or (x, y - 1) not in shape):
                    t = 0
                t = max(0, min(3, t + shift_))
            p[k] = (rmp, t)
        if line:
            for k in own:
                if k in p and p[k][0] is rmp:
                    p[k] = (rmp, 3)
            for k in other:
                r, t = p[k]
                p[k] = (r, min(3, max(t + 1, 2)))

    def dot(self, x, y, rmp, tone=1):
        """Set one pixel (unmirrored coordinates)."""
        x = self.PX(x)
        if 0 <= x < W and 0 <= y < H:
            self.p[(x, y)] = (rmp, tone)

    def dots(self, coords, rmp, tone=1):
        for x, y in coords:
            self.dot(x, y, rmp, tone)

    def darken(self, shape, n=1, only=None, cap_=3):
        """Shift already painted pixels under `shape` n tones darker (cast shadows)."""
        p = self.p
        for k in shape:
            if k in p:
                r, t = p[k]
                if only is None or r in only:
                    p[k] = (r, max(0, min(cap_, t + n)))

    def has(self, x, y):
        return (self.PX(x), y) in self.p

    def ramp_at(self, x, y):
        v = self.p.get((self.PX(x), y))
        return v[0] if v else None

    def merge(self, other, shear=0.0, pivot=0.0, dx=0, dy=0):
        """Paint another canvas over this one, optionally shifted and row-sheared (head tilt)."""
        for (x, y), v in other.p.items():
            sx = round((pivot - y) * shear) if shear else 0
            if self.m:
                sx = -sx
            k = (x + dx + sx, y + dy)
            if 0 <= k[0] < W and 0 <= k[1] < H:
                self.p[k] = v

    def mask(self):
        return set(self.p)

    def to_img(self, outline=True):
        im = Img(W, H)
        for (x, y), (r, t) in self.p.items():
            im.p[y * W + x] = r[t]
        return im.outline(OUTLINE) if outline else im
