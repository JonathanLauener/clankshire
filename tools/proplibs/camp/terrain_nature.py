"""terrain_nature: trees, bushes, rocks, stump, fallen log, tall grass, flowers, mushrooms, puddles.

Every builder returns a px.Prop. Tree canopies are much taller than their footprint (the trunk), so that they
overlap whatever stands behind them once the scene is y-sorted by anchor.
"""
import math
import sys

sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..'))
from px import Img, col, shade, mix, Prop  # noqa: E402
from terrain_util import (h2, vnoise, tone, poly, ell, rect, line, limb, Sprite, shadow_ell, shadow_poly,  # noqa: E402
                          cyl, WOOD, WOOD_GREY, CUT, BONE, RED, BLUE, STONE, LEAF, PINE, OLIVE, BARK, GOLD)

TAU = math.tau
MOSS = [col(c) for c in ('#2f4a33', '#42663a', '#5b8443', '#7aa052')]
DRY = [col(c) for c in ('#5b5a35', '#7d7a44', '#a29a58', '#c5bb74', '#dcd494')]


# ----------------------------------------------------------------------------- foliage
def leaf_blob(art, cx, cy, rx, ry, pal, base, seed, drop=True, tex=0.30):
    """One clump of leaves: bumpy outline, lit from the top-left in flat bands whose borders break up into
    little leaf clusters. With drop=True it first throws a shade onto the foliage already painted below it."""
    ph1, ph2 = h2(seed, 1) * TAU, h2(seed, 2) * TAU

    def inside(x, y, grow=0.0):
        dx, dy = (x + 0.5 - cx) / (rx + grow), (y + 0.5 - cy) / (ry + grow)
        a = math.atan2(dy, dx)
        rr = 1 + 0.10 * math.sin(5 * a + ph1) + 0.07 * math.sin(9 * a + ph2)
        d = math.hypot(dx, dy) / rr
        return d, dx, dy

    x0, x1 = int(cx - rx - 4), int(cx + rx + 6)
    y0, y1 = int(cy - ry - 4), int(cy + ry + 7)
    if drop:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                d, _, _ = inside(x - 2, y - 3, 0.5)
                if d <= 1.0 and art.get(x, y)[3]:
                    art.set(x, y, tone(pal, base - 2))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            d, dx, dy = inside(x, y)
            if d > 1.0:
                continue
            lgt = -(dx * 0.62 + dy * 0.78)                       # +1 facing the light, -1 facing away
            lgt += (h2(x // 2, (y + (x // 2) % 2) // 2, seed + 3) - 0.5) * tex * 2   # leaf clusters, 2 px grain
            k = base
            if lgt > 0.78:
                k = base + 2
            elif lgt > 0.30:
                k = base + 1
            elif lgt < -0.82:
                k = base - 2
            elif lgt < -0.38:
                k = base - 1
            art.set(x, y, tone(pal, k))


def leaf_marks(art, cx, cy, rx, ry, pal, seed, n=14):
    """Single leaves picked out inside a canopy: a light leaf with its little shadow (only on existing art)."""
    for i in range(n):
        a, d = h2(i, 1, seed) * TAU, math.sqrt(h2(i, 2, seed)) * 0.85
        x, y = int(cx + math.cos(a) * rx * d), int(cy + math.sin(a) * ry * d)
        c = art.get(x, y)
        if not c[3] or not art.get(x + 1, y + 1)[3]:
            continue
        idx = None
        for j, pc in enumerate(pal):
            if pc[:3] == c[:3]:
                idx = j
        if idx is None:
            continue
        art.set(x, y, tone(pal, idx + 1))
        art.set(x + 1, y, tone(pal, idx + 1))
        art.set(x + 1, y + 1, tone(pal, idx - 1))


def edge_light(art, pal, x0=0, y0=0, x1=None, y1=None, only=None):
    """Light the left/top rims and shade the right/bottom rims of thin shapes (branches, trunks)."""
    x1 = art.w if x1 is None else x1
    y1 = art.h if y1 is None else y1
    src = art.copy()
    base = None
    for y in range(y0, y1):
        for x in range(x0, x1):
            c = src.get(x, y)
            if not c[3]:
                continue
            if only is not None and c[:3] != only[:3]:
                continue
            k = 0
            if not src.get(x - 1, y)[3]:
                k += 1
            if not src.get(x, y - 1)[3]:
                k += 1
            if not src.get(x + 1, y)[3]:
                k -= 1
            if not src.get(x, y + 1)[3]:
                k -= 1
            if k == 0 and src.get(x - 2, y)[3] == 0:
                k = 0
            idx = 3
            for j, pc in enumerate(pal):
                if pc[:3] == c[:3]:
                    idx = j
            if k:
                art.set(x, y, tone(pal, idx + k))


def bark_trunk(art, cx, y_top, y_base, w_top, w_base, pal=BARK, seed=0, lean=0.0, roots=True):
    """Tapering trunk with bark furrows; flares into roots at the foot."""
    for y in range(y_top, y_base + 1):
        t = (y - y_top) / float(max(1, y_base - y_top))
        w = w_top + (w_base - w_top) * (t ** 2.2)
        xm = cx + lean * (1 - t)
        xa, xb = int(round(xm - w / 2.0)), int(round(xm + w / 2.0))
        for x in range(xa, xb):
            u = (x + 0.5 - xa) / float(max(1, xb - xa))
            k = 3 + cyl(u)
            g = h2(x - int(xm), (y + int(h2(x - int(xm), 1, seed) * 11)) // 6, seed)
            if g < 0.30 and 0.08 < u < 0.92:
                k -= 1                                          # bark furrow
            elif g > 0.88 and u < 0.6:
                k += 1
            art.set(x, y, tone(pal, k))
    if roots:
        for sx, ln, dy in ((-1, 6, 0), (1, 6, 0), (-1, 3, -3), (1, 4, -3)):
            for i in range(ln):
                x = int(cx + sx * (w_base / 2.0 + i - 1))
                hh = max(1, 4 - i + (1 if dy else 0))
                for j in range(hh):
                    art.set(x, y_base + dy - j, tone(pal, (4 if sx < 0 else 2) - (j == 0) - (1 if i > ln - 3 else 0)))


def tree_oak(name='tree_oak', seed=3):
    """Broad old oak. Footprint is only the trunk: the canopy overlaps what stands behind the tree."""
    sp = Sprite(124, 140, 62, 128)
    art = sp.art
    cx, B = 62, 128
    # trunk and two limbs reaching into the crown
    bark_trunk(art, cx, B - 62, B, 13, 21, BARK, seed)
    limb(art, cx - 2, B - 60, cx - 22, B - 82, 7, 4, tone(BARK, 2))
    limb(art, cx + 2, B - 60, cx + 20, B - 84, 7, 4, tone(BARK, 2))
    limb(art, cx - 6, B - 44, cx - 17, B - 53, 3.5, 2, tone(BARK, 3))     # a low side branch
    for y in range(B - 86, B - 36):                              # crown shades the upper trunk
        for x in range(cx - 26, cx + 26):
            c = art.get(x, y)
            if c[3] and y < B - 44 + abs(x - cx) * 0.3:
                art.set(x, y, shade(c, 0.74))
    # a knot hole and moss at the foot
    ell(art, cx + 2, B - 30, 2.2, 3.0, tone(BARK, 0))
    art.set(cx, B - 32, tone(BARK, 5))
    art.set(cx, B - 31, tone(BARK, 4))
    for x in range(cx - 10, cx + 4):
        if h2(x, 0, seed + 9) < 0.6:
            art.set(x, B - 1 - int(h2(x, 1, seed) * 3), tone(MOSS, 2))
            art.set(x, B - int(h2(x, 1, seed) * 2), tone(MOSS, 1))

    blobs = [  # (dx, dy from base, rx, ry, base tone)   painted back to front
        (-28, -64, 21, 15, 2), (27, -62, 22, 15, 1), (0, -58, 24, 14, 2),
        (-36, -84, 19, 17, 3), (35, -82, 19, 17, 2), (0, -82, 27, 21, 3),
        (-19, -104, 21, 15, 3), (18, -102, 21, 15, 3), (-1, -113, 18, 12, 3),
        (-14, -70, 13, 9, 3), (16, -68, 12, 8, 2), (-42, -68, 10, 8, 3),
    ]
    for i, (dx, dy, rx, ry, base) in enumerate(blobs):
        leaf_blob(art, cx + dx, B + dy, rx, ry, LEAF, base, seed * 13 + i)
    leaf_marks(art, cx - 6, B - 86, 44, 32, LEAF, seed + 40, 46)
    # a few leaves hanging loose below the crown, sky holes are not needed at this size
    for i in range(7):
        x = cx - 40 + int(h2(i, 5, seed) * 80)
        y = B - 50 + int(h2(i, 6, seed) * 5)
        if not art.get(x, y)[3] and art.get(x, y - 2)[3]:
            art.set(x, y, tone(LEAF, 2))
            art.set(x, y - 1, tone(LEAF, 3))
    shadow_ell(sp.sh, cx + 10, B - 3, 43, 12, 56)
    return sp.prop(name, footprint=(1, 1), tags=('tree', 'nature', 'canopy'))


def tree_pine(name='tree_pine', seed=5):
    """Dark spruce: five drooping tiers of boughs with toothed hems."""
    sp = Sprite(88, 140, 44, 128)
    art = sp.art
    cx, B = 44, 128
    bark_trunk(art, cx, B - 30, B, 7, 10, BARK, seed)
    for y in range(B - 30, B - 10):
        for x in range(cx - 6, cx + 6):
            c = art.get(x, y)
            if c[3]:
                art.set(x, y, shade(c, 0.70))
    tiers = [  # (top y, bottom y, half width)  drawn bottom tier first
        (B - 60, B - 15, 31), (B - 79, B - 37, 26), (B - 96, B - 57, 21), (B - 110, B - 76, 16), (B - 123, B - 94, 11),
    ]
    PER = 8

    def hem(x, yb, hw, ti):
        """Row of the lower edge at column x: the skirt bulges towards us and ends in pointed bough tips."""
        dx = (x + 0.5 - cx) / float(hw)
        ye = yb - 7.0 * (1 - math.sqrt(max(0.0, 1 - dx * dx)))
        ph = (x - cx + 400 + ti * 3) % PER
        amp = 4.0 + 1.5 * h2((x - cx + 400 + ti * 3) // PER, ti, seed)
        return ye - amp * abs(ph / (PER / 2.0) - 1.0)

    for ti, (yt, yb, hw) in enumerate(tiers):
        # the tier throws a deep shade on the one below, which also makes its bough tips stand out
        for x in range(cx - hw - 1, cx + hw + 2):
            if abs(x + 0.5 - cx) > hw:
                continue
            ye = yb - 7.0 * (1 - math.sqrt(max(0.0, 1 - ((x + 0.5 - cx) / float(hw)) ** 2)))
            for y in range(int(ye) - 6, int(ye) + 5):
                c = art.get(x, y)
                if c[3]:
                    art.set(x, y, tone(PINE, 0 if y < int(ye) + 2 else 1))
        for y in range(yt, yb + 1):
            t = (y - yt) / float(yb - yt)
            half = hw * (0.07 + 0.93 * (t ** 0.8))
            for x in range(cx - hw - 1, cx + hw + 2):
                if abs(x + 0.5 - cx) > half:
                    continue
                he = hem(x, yb, hw, ti)
                if y > he:
                    continue
                u = (x + 0.5 - cx) / max(1.0, half)
                # needles: strokes sweep down and outwards, breaking up the bands of light
                stroke = (x + y) % 4 if u < 0 else (x - y) % 4
                grain = h2(x // 2, y // 2, seed + ti)
                v = u + (0.10 if stroke == 0 else 0.0) + (grain - 0.5) * 0.20
                if v < -0.80:
                    k = 3
                elif v < -0.16:
                    k = 4
                elif v < 0.30:
                    k = 3
                elif v < 0.66:
                    k = 2
                else:
                    k = 1
                if stroke == 0 and grain < 0.55:
                    k -= 1
                elif stroke == 2 and grain > 0.80 and u < 0.2:
                    k += 1
                if y > he - 2.5:
                    k = min(k, 2) - (1 if u > 0.1 else 0)          # under-side of the bough tips
                art.set(x, y, tone(PINE, max(0, k)))
    # tip
    for j, (dx, k) in enumerate(((0, 5), (0, 4), (-1, 4), (0, 3), (1, 2))):
        art.set(cx + dx, B - 126 + (j if j < 2 else 2), tone(PINE, k))
    shadow_ell(sp.sh, cx + 8, B - 3, 30, 9, 56)
    return sp.prop(name, footprint=(1, 1), tags=('tree', 'nature', 'canopy'))


def tree_dead(name='tree_dead', seed=7):
    """Bare, weather-bleached tree with broken limbs."""
    sp = Sprite(92, 116, 44, 104)
    art = sp.art
    cx, B = 44, 104
    pal = WOOD_GREY
    mid = tone(pal, 3)
    # trunk: leaning a little, splitting in two
    bark_trunk(art, cx, B - 52, B, 10, 17, pal, seed, lean=3.0)
    limbs = [  # x0, y0, x1, y1, w0, w1
        (cx + 3, B - 50, cx - 10, B - 66, 7, 4.4), (cx - 10, B - 66, cx - 16, B - 80, 4.4, 2.6), (cx - 16, B - 80, cx - 25, B - 91, 2.6, 1.4),
        (cx - 25, B - 91, cx - 27, B - 98, 1.4, 1.0),
        (cx - 12, B - 70, cx - 4, B - 82, 2.6, 1.4), (cx - 4, B - 82, cx - 5, B - 91, 1.4, 1.0),
        (cx - 19, B - 84, cx - 30, B - 82, 2.0, 1.0), (cx - 30, B - 82, cx - 35, B - 86, 1.0, 1.0),
        (cx + 4, B - 50, cx + 15, B - 64, 6.5, 4.2), (cx + 15, B - 64, cx + 20, B - 80, 4.2, 2.6), (cx + 20, B - 80, cx + 17, B - 93, 2.6, 1.3),
        (cx + 17, B - 93, cx + 19, B - 100, 1.3, 1.0),
        (cx + 16, B - 66, cx + 29, B - 72, 3.0, 1.8), (cx + 29, B - 72, cx + 38, B - 82, 1.8, 1.0), (cx + 33, B - 76, cx + 41, B - 76, 1.0, 1.0),
        (cx + 20, B - 80, cx + 29, B - 90, 2.0, 1.0), (cx + 29, B - 90, cx + 30, B - 96, 1.0, 1.0),
        (cx + 6, B - 34, cx + 19, B - 42, 3.2, 2.2),            # broken stub low on the right
        (cx - 4, B - 40, cx - 13, B - 47, 2.4, 1.2), (cx - 13, B - 47, cx - 19, B - 47, 1.2, 1.0),
    ]
    for x0, y0, x1, y1, w0, w1 in limbs:
        limb(art, x0, y0, x1, y1, w0, w1, mid)
    edge_light(art, pal, 0, 0, art.w, B - 46, only=mid)
    # the splintered end of the stub, a hollow, cracks
    art.set(cx + 20, B - 43, tone(CUT, 3))
    art.set(cx + 20, B - 42, tone(CUT, 2))
    art.set(cx + 19, B - 44, tone(CUT, 4))
    ell(art, cx - 0.5, B - 24, 2.6, 3.6, tone(pal, 0))
    art.set(cx - 3, B - 26, tone(pal, 5))
    art.set(cx - 3, B - 25, tone(pal, 5))
    art.set(cx - 2, B - 28, tone(pal, 5))
    for y in range(B - 46, B - 30):
        if y % 3:
            art.set(cx + 4 + (y % 5 == 0), y, tone(pal, 1))
    # bleached streak where the bark has fallen away
    for y in range(B - 48, B - 8):
        x = cx - 3 + int(vnoise(0, y, 9, seed) * 3)
        if art.get(x, y)[3] and (y // 4) % 3:
            art.set(x, y, tone(pal, 5))
    shadow_ell(sp.sh, cx + 9, B - 2, 22, 7, 54)
    return sp.prop(name, footprint=(1, 1), tags=('tree', 'nature', 'dead'))


def tree_birch(name='tree_birch', seed=11):
    """Slim birch with a pale trunk and a light, airy crown."""
    sp = Sprite(84, 128, 42, 116)
    art = sp.art
    cx, B = 42, 116
    pal = [col(c) for c in ('#4a4650', '#77737a', '#a7a2a2', '#cfc9c2', '#e8e3d8', '#f6f2e8')]
    bark_trunk(art, cx, B - 70, B, 6, 9, pal, seed, lean=-2.0, roots=True)
    for i in range(9):                                           # the dark birch marks
        y = B - 6 - i * 7 - int(h2(i, 0, seed) * 3)
        x = cx - 3 + int(h2(i, 1, seed) * 4)
        for k in range(2 + int(h2(i, 2, seed) * 3)):
            if art.get(x + k, y)[3]:
                art.set(x + k, y, col('#3a3440'))
    limb(art, cx - 1, B - 58, cx - 14, B - 72, 2.4, 1.2, tone(pal, 2))
    limb(art, cx, B - 62, cx + 13, B - 76, 2.4, 1.2, tone(pal, 2))
    pl = [col(c) for c in ('#2f4a33', '#45693b', '#628a45', '#84a853', '#a6c268', '#c4d788')]
    blobs = [(-16, -66, 14, 11, 2), (15, -68, 14, 11, 1), (0, -62, 15, 10, 2), (-11, -84, 15, 13, 3), (12, -86, 15, 12, 2),
             (0, -100, 14, 11, 3), (-3, -76, 12, 9, 3)]
    for i, (dx, dy, rx, ry, base) in enumerate(blobs):
        leaf_blob(art, cx + dx, B + dy, rx, ry, pl, base, seed * 17 + i, tex=0.42)
    leaf_marks(art, cx, B - 80, 26, 26, pl, seed + 3, 24)
    shadow_ell(sp.sh, cx + 8, B - 2, 27, 8, 52)
    return sp.prop(name, footprint=(1, 1), tags=('tree', 'nature', 'canopy'))


def bush(name, kind='round', seed=1):
    """Low bushes. kind: 'round' | 'berry' | 'small' | 'wide'."""
    lay = {
        'round': (48, 42, [(-7, -9, 10, 8, 2), (8, -9, 10, 8, 2), (0, -17, 11, 8, 3), (-1, -8, 11, 7, 3)]),
        'berry': (52, 44, [(-9, -9, 10, 8, 2), (9, -10, 11, 9, 2), (0, -18, 12, 9, 3), (0, -8, 12, 7, 3)]),
        'small': (32, 30, [(-4, -6, 7, 5, 2), (4, -7, 7, 6, 3), (0, -11, 6, 4, 3)]),
        'wide': (72, 44, [(-19, -8, 10, 7, 2), (19, -8, 11, 7, 2), (-9, -14, 12, 9, 3), (9, -15, 12, 9, 2), (0, -8, 14, 7, 3)]),
    }[kind]
    W, H, blobs = lay
    sp = Sprite(W, H, W // 2, H - 8)
    art = sp.art
    cx, B = W // 2, H - 8
    pal = LEAF if kind != 'wide' else OLIVE
    # a few twigs at the foot
    for dx in (-5, 0, 4):
        if kind != 'small' or dx == 0:
            art.set(cx + dx, B, tone(BARK, 2))
            art.set(cx + dx, B - 1, tone(BARK, 3))
            art.set(cx + dx + (1 if dx > 0 else -1), B - 2, tone(BARK, 3))
    for i, (dx, dy, rx, ry, base) in enumerate(blobs):
        leaf_blob(art, cx + dx, B + dy, rx, ry, pal, base, seed * 11 + i, tex=0.36)
    rx_all = max(abs(b[0]) + b[2] for b in blobs)
    leaf_marks(art, cx, B - 11, rx_all - 3, 9, pal, seed + 5, 6 + rx_all // 3)
    if kind == 'berry':
        for i in range(11):
            a, d = h2(i, 1, seed + 20) * TAU, math.sqrt(h2(i, 2, seed + 20)) * 0.8
            x, y = int(cx + math.cos(a) * 17 * d), int(B - 12 + math.sin(a) * 9 * d)
            if art.get(x, y)[3] and art.get(x + 1, y + 1)[3] and art.get(x - 1, y)[3]:
                art.set(x, y, tone(RED, 5))
                art.set(x + 1, y, tone(RED, 4))
                art.set(x, y + 1, tone(RED, 3))
                art.set(x + 1, y + 1, tone(RED, 1))
    if kind == 'wide':
        for i in range(8):                                       # small pale blossoms
            a, d = h2(i, 1, seed + 30) * TAU, math.sqrt(h2(i, 2, seed + 30)) * 0.8
            x, y = int(cx + math.cos(a) * 26 * d), int(B - 12 + math.sin(a) * 8 * d)
            if art.get(x, y)[3] and art.get(x + 1, y + 1)[3]:
                art.set(x, y, tone(BONE, 5))
                art.set(x + 1, y, tone(BONE, 3))
                art.set(x, y + 1, tone(BONE, 2))
    shadow_ell(sp.sh, cx + 3, B - 1, rx_all + 1, 4.5, 54)
    fp = (2, 1) if kind == 'wide' else (1, 1)
    return sp.prop(name, footprint=fp, tags=('bush', 'nature'))


# ----------------------------------------------------------------------------- rocks
def _rock(sp, ox, oy, outline, facets, seed, pal=STONE, moss=0.0):
    """Faceted boulder. outline: polygon; facets: list of (polygon, tone). Later facets paint over earlier ones.
    Lit rims are added where a lighter facet meets a darker one."""
    art = sp.art
    pts = [(ox + x, oy + y) for x, y in outline]
    tmp = Img(art.w, art.h)
    poly(tmp, pts, tone(pal, 3))
    for fpts, k in facets:
        lay = Img(art.w, art.h)
        poly(lay, [(ox + x, oy + y) for x, y in fpts], tone(pal, k))
        for i, c in enumerate(lay.p):
            if c[3] and tmp.p[i][3]:
                tmp.p[i] = c
    w = art.w
    idx = {tone(pal, i)[:3]: i for i in range(len(pal))}
    src = tmp.copy()
    for y in range(art.h):
        for x in range(w):
            c = src.p[y * w + x]
            if not c[3]:
                continue
            k = idx[c[:3]]
            below, right = src.get(x, y + 1), src.get(x + 1, y)
            # a crisp light rim along the lower edge of a lit facet, a dark crease under it
            if below[3] and idx[below[:3]] < k:
                k2 = min(len(pal) - 1, k + 1)
                tmp.p[y * w + x] = tone(pal, k2)
            elif right[3] and idx[right[:3]] < k and h2(x, y, seed) < 0.7:
                tmp.p[y * w + x] = tone(pal, min(len(pal) - 1, k + 1))
            else:
                # grain: sparse pits and flecks
                hsh = h2(x, y, seed + 1)
                if hsh < 0.045:
                    tmp.p[y * w + x] = tone(pal, k - 1)
                elif hsh > 0.965:
                    tmp.p[y * w + x] = tone(pal, k + 1)
            if not src.get(x, y + 1)[3] or not src.get(x, y + 2)[3]:
                tmp.p[y * w + x] = tone(pal, max(0, idx[c[:3]] - 1))   # the foot sits in shade
    if moss > 0:
        for y in range(art.h):
            for x in range(w):
                c = src.p[y * w + x]
                if c[3] and idx[c[:3]] >= 4 and vnoise(x, y, 6, seed + 2) > 1.0 - moss:
                    up = src.get(x, y - 1)[3]
                    tmp.p[y * w + x] = tone(MOSS, 3 if (not up or h2(x, y, seed + 3) > 0.75) else 2)
                elif c[3] and idx[c[:3]] == 3 and vnoise(x, y, 6, seed + 2) > 1.08 - moss and src.get(x, y - 1)[3] and idx[src.get(x, y - 1)[:3]] >= 4:
                    tmp.p[y * w + x] = tone(MOSS, 1)
    art.blit(tmp, 0, 0)


def rock(name, kind='large', seed=1):
    """Boulders. kind: 'large' | 'medium' | 'small' | 'mossy'."""
    if kind in ('large', 'mossy'):
        sp = Sprite(60, 48, 29, 39)
        out = [(2, 27), (4, 15), (11, 6), (22, 2), (34, 4), (43, 12), (47, 25), (43, 33), (27, 35), (9, 34)]
        fac = [
            ([(4, 15), (11, 6), (22, 2), (34, 4), (43, 12), (36, 17), (25, 14), (13, 18)], 5),   # top
            ([(2, 27), (4, 15), (13, 18), (25, 14), (28, 35), (9, 34)], 3),                       # front left
            ([(25, 14), (36, 17), (43, 12), (47, 25), (43, 33), (28, 35)], 2),                    # front right
            ([(11, 6), (22, 2), (26, 8), (15, 11)], 4),                                           # dip on the top
            ([(13, 18), (20, 16), (18, 30), (10, 28)], 4),                                        # lit chip on the left face
            ([(36, 17), (43, 12), (47, 25), (41, 26)], 1),                                        # deep shade on the far right
        ]
        _rock(sp, 4, 4, out, fac, seed, moss=0.42 if kind == 'mossy' else 0.0)
        art = sp.art
        # cracks
        for (x, y), ln, dx in (((27, 19), 9, 0), ((17, 24), 6, 1), ((38, 22), 7, -1)):
            for i in range(ln):
                xx = 4 + x + (i // 3) * dx + (1 if i % 4 == 3 else 0)
                c = art.get(xx, 4 + y + i)
                if c[3]:
                    art.set(xx, 4 + y + i, tone(STONE, 0))
        # a smaller stone leaning on it
        _rock(sp, 42, 28, [(0, 8), (2, 3), (7, 0), (12, 3), (13, 9), (8, 11), (2, 11)],
              [([(2, 3), (7, 0), (12, 3), (8, 5), (4, 6)], 5), ([(0, 8), (2, 3), (4, 6), (8, 5), (8, 11), (2, 11)], 3),
               ([(8, 5), (12, 3), (13, 9), (8, 11)], 2)], seed + 5)
        for x in range(8, 50):
            if h2(x, 0, seed + 8) < 0.3:
                art.set(x, 39 + (1 if x > 44 else 0), col('#3f5f3d'))
                art.set(x, 38 + (1 if x > 44 else 0), col('#6f9453'))
                if h2(x, 1, seed + 8) < 0.5:
                    art.set(x + 1, 37 + (1 if x > 44 else 0), col('#86a95d'))
        shadow_ell(sp.sh, 36, 38, 25, 6, 58)
        return sp.prop(name, footprint=(2, 1), tags=('rock', 'nature'))
    if kind == 'medium':
        sp = Sprite(44, 36, 21, 29)
        out = [(1, 17), (3, 9), (9, 3), (18, 1), (26, 4), (30, 12), (29, 21), (20, 24), (7, 23)]
        fac = [
            ([(3, 9), (9, 3), (18, 1), (26, 4), (22, 10), (14, 9), (8, 12)], 5),
            ([(1, 17), (3, 9), (8, 12), (14, 9), (17, 24), (7, 23)], 3),
            ([(14, 9), (22, 10), (26, 4), (30, 12), (29, 21), (20, 24), (17, 24)], 2),
            ([(22, 10), (26, 4), (30, 12), (27, 15)], 1),
        ]
        _rock(sp, 5, 5, out, fac, seed)
        art = sp.art
        for i in range(6):
            c = art.get(5 + 16 + (i // 3), 5 + 12 + i)
            if c[3]:
                art.set(5 + 16 + (i // 3), 5 + 12 + i, tone(STONE, 0))
        for x in range(7, 34):
            if h2(x, 0, seed + 8) < 0.28:
                art.set(x, 29, col('#3f5f3d'))
                art.set(x, 28, col('#6f9453'))
        shadow_ell(sp.sh, 24, 28, 16, 4.5, 58)
        return sp.prop(name, footprint=(1, 1), tags=('rock', 'nature'))
    # small: a scatter of three stones
    sp = Sprite(40, 28, 19, 21)
    stones = [
        (4, 9, [(0, 7), (2, 2), (7, 0), (12, 2), (13, 8), (9, 11), (3, 11)],
         [([(2, 2), (7, 0), (12, 2), (9, 5), (4, 5)], 5), ([(0, 7), (2, 2), (4, 5), (9, 5), (9, 11), (3, 11)], 3), ([(9, 5), (12, 2), (13, 8), (9, 11)], 2)]),
        (19, 12, [(0, 5), (2, 1), (7, 0), (10, 3), (10, 7), (5, 9), (1, 8)],
         [([(2, 1), (7, 0), (10, 3), (6, 4), (3, 4)], 5), ([(0, 5), (2, 1), (3, 4), (6, 4), (5, 9), (1, 8)], 3), ([(6, 4), (10, 3), (10, 7), (5, 9)], 2)]),
        (14, 5, [(0, 4), (2, 0), (6, 0), (8, 3), (7, 6), (2, 7)],
         [([(2, 0), (6, 0), (8, 3), (4, 3)], 4), ([(0, 4), (2, 0), (4, 3), (2, 7)], 3), ([(4, 3), (8, 3), (7, 6), (2, 7)], 2)]),
    ]
    for i, (ox, oy, out, fac) in enumerate(stones):
        _rock(sp, ox, oy, out, fac, seed + i)
    shadow_ell(sp.sh, 21, 20, 14, 3.5, 56)
    return sp.prop(name, footprint=(1, 1), tags=('rock', 'nature'))


# ----------------------------------------------------------------------------- stump and log
def stump(name='stump', seed=2):
    """Sawn tree stump with growth rings; a good seat."""
    sp = Sprite(44, 40, 22, 31)
    art = sp.art
    cx, B = 22, 31
    rx, ry = 11, 4.6
    top = B - 15
    for x in range(cx - 11, cx + 12):
        dx = (x + 0.5 - cx) / rx
        s = math.sqrt(max(0.0, 1 - dx * dx))
        yb, yt = int(round(B - 4 + ry * s)), int(round(top + ry * s))
        for y in range(yt, yb + 1):
            u = (dx + 1) / 2.0
            k = 3 + cyl(u)
            g = h2(x, (y + int(h2(x, 1, seed) * 9)) // 5, seed)
            if g < 0.32 and 0.06 < u < 0.94:
                k -= 1
            if y >= yb - 1:
                k -= 1
            art.set(x, y, tone(BARK, k))
    # roots
    for sx, ln in ((-1, 5), (1, 5)):
        for i in range(ln):
            x = cx + sx * (10 + i)
            for j in range(max(1, 4 - i)):
                art.set(x, B - 1 - j, tone(BARK, (4 if sx < 0 else 2) - (j == 0)))
    for i in range(4):
        art.set(cx - 3 + i, B + 1, tone(BARK, 2 if i < 3 else 1))
        art.set(cx - 2 + i, B + 2, tone(BARK, 1))

    def rings(x, y):
        dx, dy = (x + 0.5 - cx) / rx, (y + 0.5 - top) / ry
        d = math.hypot(dx - 0.08, dy)
        if d > 0.86:
            return tone(BARK, 4 if dx < 0.2 else 2)              # bark rim
        ring = int(d * 5.2 + 0.25 * math.sin(math.atan2(dy, dx) * 3))
        k = 3 if ring % 2 else 2
        if d < 0.14:
            k = 1
        if dx > 0.35:
            k -= 1
        return tone(CUT, k)

    ell(art, cx, top, rx, ry, rings)
    for i in range(5):                                           # a drying crack
        art.set(cx + 1 + i, top - 1 + (i // 2), tone(CUT, 0))
    # axe notch and a little moss
    art.set(cx - 7, top + 2, tone(CUT, 4))
    art.set(cx - 6, top + 3, tone(CUT, 4))
    for x in range(cx + 3, cx + 10):
        if h2(x, 2, seed) < 0.7:
            art.set(x, B - 2 + (x % 2), tone(MOSS, 2))
            art.set(x, B - 3 + (x % 2), tone(MOSS, 3 if h2(x, 3, seed) < 0.4 else 2))
    # a sprout on the side
    art.set(cx - 12, B - 6, tone(LEAF, 4))
    art.set(cx - 13, B - 7, tone(LEAF, 5))
    art.set(cx - 12, B - 5, tone(LEAF, 2))
    shadow_ell(sp.sh, cx + 5, B, 14, 4.5, 58)
    return sp.prop(name, footprint=(1, 1), tags=('stump', 'nature', 'seat'))


def log_fallen(name='log_fallen', seed=4):
    """Fallen trunk lying across, sawn end towards the light; people sit on it."""
    sp = Sprite(84, 36, 42, 28)
    art = sp.art
    x0, x1, yc, r = 10, 72, 18, 7
    for x in range(x0, x1 + 1):
        wob = int(round(math.sin((x - x0) * 0.13) * 0.8))
        end = 0
        if x > x1 - 4:
            end = (x - (x1 - 4))                                 # rounded far end
        for dy in range(-r + end, r + 1 - end):
            y = yc + dy + wob
            t = (dy + r) / float(2 * r)
            k = 3
            if t < 0.10:
                k = 3
            elif t < 0.34:
                k = 5 if (x + dy) % 9 else 4
            elif t < 0.55:
                k = 4
            elif t < 0.78:
                k = 3
            else:
                k = 2
            g = h2((x + int(h2(dy, 1, seed) * 13)) // 7, dy, seed)
            if g < 0.30:
                k -= 1                                          # bark furrows run along the trunk
            if dy == r - end:
                k -= 1
            art.set(x, y, tone(BARK, k))
    # sawn end with rings, on the left
    def rings(x, y):
        dx, dy = (x + 0.5 - (x0 + 1)) / 4.6, (y + 0.5 - yc) / 7.4
        d = math.hypot(dx, dy)
        if d > 0.84:
            return tone(BARK, 4 if dy < 0 else 2)
        k = 3 if int(d * 4.5) % 2 else 2
        if d < 0.2:
            k = 1
        if dy > 0.3:
            k -= 1
        return tone(CUT, k)
    ell(art, x0 + 1, yc, 4.6, 7.4, rings)
    # branch stub, moss on top, a knot
    for j in range(5):
        for i in range(4 - (j > 3)):
            art.set(46 + i + j // 2, yc - r - 4 + j, tone(BARK, 4 if i == 0 else (3 if i < 3 else 1)))
    art.set(47, yc - r - 5, tone(CUT, 3))
    art.set(48, yc - r - 5, tone(CUT, 2))
    for x in range(24, 42):
        if vnoise(x, 0, 4, seed + 2) > 0.38:
            art.set(x, yc - r + int(round(math.sin((x - x0) * 0.13) * 0.8)), tone(MOSS, 3))
            art.set(x, yc - r + 1 + int(round(math.sin((x - x0) * 0.13) * 0.8)), tone(MOSS, 2))
            if h2(x, 5, seed) < 0.4:
                art.set(x, yc - r + 2, tone(MOSS, 1))
    ell(art, 58, yc - 1, 2.4, 1.8, tone(BARK, 0))
    art.set(56, yc - 2, tone(BARK, 5))
    # two bracket mushrooms by the foot
    for mx in (30, 36):
        art.set(mx, yc + r, tone(BONE, 4))
        art.set(mx + 1, yc + r, tone(BONE, 3))
        art.set(mx + 2, yc + r, tone(BONE, 2))
        art.set(mx + 1, yc + r + 1, tone(BONE, 1))
    shadow_poly(sp.sh, [(x0 + 4, yc + r), (x1 + 2, yc + r - 2), (x1 + 6, yc + r + 3), (x0 + 8, yc + r + 5)], 58)
    return sp.prop(name, footprint=(2, 1), tags=('log', 'nature', 'seat'))


# ----------------------------------------------------------------------------- small growth
def _blade(art, x, y, hgt, lean, pal, base_k=0, head=None, fat=0.6):
    """One grass blade from its root (x, y): two pixels wide low down (lit left edge), tapering to a point that
    bends over by `lean` px."""
    for i in range(hgt):
        t = i / float(max(1, hgt - 1))
        xx = x + int(round(lean * t * t))
        k = base_k + (0 if i == 0 else (1 if t < 0.30 else (2 if t < 0.65 else 3)))
        if t < fat:
            art.set(xx, y - i, tone(pal, k + (1 if lean <= 0 else 0)))
            art.set(xx + 1, y - i, tone(pal, k - (0 if lean <= 0 else 0) - 1))
        else:
            art.set(xx + (1 if lean > 0 else 0), y - i, tone(pal, k))
    if head is not None:
        xx = x + int(round(lean)) + (1 if lean > 0 else 0)
        for j, c in enumerate((head, head, shade(head, 0.82))):
            art.set(xx, y - hgt - 1 + j, c)
        art.set(xx + (1 if lean >= 0 else -1), y - hgt, shade(head, 0.82))


def grass_tall(name='grass_tall', dry=False, seed=1):
    """A clump of tall grass; walk-through."""
    sp = Sprite(44, 38, 22, 31)
    art = sp.art
    pal = [col(c) for c in ('#2f4d38', '#44703f', '#5f914a', '#82ae58', '#a6c870', '#c2dc8c')] if not dry else \
        [col(c) for c in ('#4f4a30', '#77703f', '#9c9350', '#bfb568', '#d9d088', '#ebe4a8')]
    head_c = col('#d8c98a') if not dry else col('#f0e6b4')
    B = 31
    # back row: darker, shorter, drawn first
    back = [(-12, 9, -5), (-7, 13, -3), (-2, 11, 1), (4, 14, 3), (9, 10, 5), (13, 8, 6)]
    for i, (dx, hgt, lean) in enumerate(back):
        _blade(art, 22 + dx, B - 3, hgt + int(h2(i, 1, seed) * 3), lean, pal, base_k=0, fat=0.5)
    # front row: the tall blades in the middle, fanning out to both sides
    front = [(-14, 8, -7), (-10, 14, -6), (-6, 19, -4), (-3, 16, -1), (1, 21, 1), (5, 17, 4), (8, 13, 6), (12, 9, 7), (-1, 9, -3), (3, 8, 3)]
    for i, (dx, hgt, lean) in enumerate(front):
        hd = head_c if i in (2, 4, 5) else None
        _blade(art, 22 + dx, B - int(h2(i, 2, seed) * 2), hgt + int(h2(i, 3, seed) * 3), lean + (h2(i, 4, seed) - 0.5) * 2, pal, base_k=1, head=hd)
    for x in range(22 - 14, 22 + 15):                            # dense dark foot
        if h2(x, 7, seed) < 0.8:
            art.set(x, B, tone(pal, 0))
            if h2(x, 8, seed) < 0.5:
                art.set(x, B - 1, tone(pal, 1))
    shadow_ell(sp.sh, 24, B, 14, 3, 40)
    return sp.prop(name, footprint=(0, 0), tags=('grass', 'nature', 'walkthrough'))


def flowers(name, kind='red', seed=1):
    """Patch of wild flowers on a low mat of leaves. kind: 'red' (poppies) | 'white' (daisies) | 'blue' (cornflowers)."""
    sp = Sprite(40, 30, 20, 24)
    art = sp.art
    pal = [col(c) for c in ('#35553a', '#4a7443', '#64914c', '#86ad5a')]
    # leaf mat
    for i in range(26):
        a, d = h2(i, 1, seed) * TAU, math.sqrt(h2(i, 2, seed))
        x, y = int(20 + math.cos(a) * 13 * d), int(21 + math.sin(a) * 4 * d)
        art.set(x, y, tone(pal, 1))
        art.set(x + 1, y, tone(pal, 2))
        art.set(x, y - 1, tone(pal, 2 if i % 2 else 3))
        art.set(x - 1, y + 1, tone(pal, 0))
    spec = {'red': (RED[4], RED[2], RED[5], col('#2a1a20')), 'white': (BONE[4], BONE[2], BONE[5], GOLD[3]),
            'blue': (BLUE[4], BLUE[2], BLUE[5], BLUE[1])}[kind]
    c1, c2, c3, cc = spec
    n = 8
    for i in range(n):
        x = 8 + int(i * 24 / (n - 1)) + int((h2(i, 3, seed) - 0.5) * 3)
        hgt = 5 + int(h2(i, 4, seed) * 8)
        y0 = 22 - int(h2(i, 5, seed) * 3)
        for j in range(hgt):
            art.set(x + (1 if (j > hgt // 2 and i % 2) else 0), y0 - j, tone(pal, 1 if j % 3 else 2))
        if hgt > 7:
            art.set(x - 1, y0 - 3, tone(pal, 3))                # a leaf on the stem
            art.set(x - 2, y0 - 4, tone(pal, 2))
        hx, hy = x + (1 if i % 2 and hgt > 3 else 0), y0 - hgt
        if kind == 'white':
            for dx, dy, c in ((0, -1, c3), (-1, 0, c3), (1, 0, c1), (0, 1, c2), (0, 0, cc)):
                art.set(hx + dx, hy + dy, c)
        elif kind == 'red':
            for dx, dy, c in ((-1, -1, c3), (0, -1, c1), (1, -1, c1), (-1, 0, c1), (0, 0, cc), (1, 0, c2), (0, 1, c2), (-1, 1, c2)):
                art.set(hx + dx, hy + dy, c)
        else:
            for dx, dy, c in ((-1, -1, c1), (1, -1, c1), (0, -1, c3), (-1, 0, c1), (0, 0, c3), (1, 0, c2), (0, 1, cc)):
                art.set(hx + dx, hy + dy, c)
    shadow_ell(sp.sh, 21, 23, 14, 2.6, 36)
    return sp.prop(name, footprint=(0, 0), tags=('flowers', 'nature', 'walkthrough'))


def mushrooms(name, kind='red', seed=1):
    """A little troop of mushrooms. kind: 'red' (white-spotted caps) | 'brown'."""
    sp = Sprite(34, 28, 16, 22)
    art = sp.art
    cap = RED if kind == 'red' else [col(c) for c in ('#4a3020', '#6f4a2c', '#96683a', '#b98a50', '#d4aa6c', '#e6c690')]
    for (x, y, r, hgt) in ((11, 21, 5, 5), (21, 22, 4, 4), (16, 23, 2.6, 2), (26, 23, 2.2, 2)):
        r = float(r)
        # stem
        sw = 3 if r > 3 else (2 if r > 2.4 else 1)
        for j in range(hgt):
            for i in range(sw):
                art.set(int(x - sw / 2.0 + 0.5) + i, y - j, tone(BONE, 4 if i == 0 else (3 if i < sw - 1 or sw == 1 else 1)))
        if r > 3:
            art.set(int(x - sw / 2.0 + 0.5), y - hgt + 1, tone(BONE, 2))    # ring under the cap
            art.set(int(x - sw / 2.0 + 0.5) + 1, y - hgt + 1, tone(BONE, 1))
        # cap: a dome, flat underside
        cy = y - hgt
        for yy in range(int(cy - r * 0.95), int(cy) + 1):
            for xx in range(int(x - r) - 1, int(x + r) + 2):
                dx, dy = (xx + 0.5 - x) / r, (yy + 0.5 - cy) / (r * 0.95)
                if dx * dx + dy * dy > 1.0 or dy > 0.12:
                    continue
                lgt = -(dx * 0.6 + dy * 0.8)
                k = 4 if lgt > 0.25 else (3 if lgt > -0.35 else 2)
                if lgt > 0.85:
                    k = 5
                art.set(xx, yy, tone(cap, k))
        for xx in range(int(x - r) + 1, int(x + r)):
            art.set(xx, int(cy) + 1, tone(BONE, 1) if abs(xx - x) > 1 else tone(BONE, 3))   # gills in shade
        if kind == 'red' and r > 2.4:
            for dx, dy in ((-2, -2), (1, -3), (2, -1)) if r > 3 else ((-1, -2), (1, -1)):
                art.set(int(x) + dx, int(cy) + dy, tone(BONE, 5))
    for x in range(6, 30):
        if h2(x, 0, seed) < 0.3:
            art.set(x, 23, col('#3f5f3d'))
            art.set(x, 22, col('#6f9453'))
    shadow_ell(sp.sh, 18, 23, 12, 2.4, 44)
    return sp.prop(name, footprint=(0, 0), tags=('mushrooms', 'nature', 'walkthrough'))


def fern(name='fern', seed=1):
    """Fern: arching fronds, each a spine with paired leaflets that get shorter towards the tip."""
    sp = Sprite(52, 36, 26, 29)
    art = sp.art
    pal = [col(c) for c in ('#254031', '#35603d', '#4c8447', '#6aa653', '#90c66a')]
    bx, by = 26.0, 28.0
    #        start angle, length, how much the frond arches over, lit?
    fronds = [(-2.95, 15, 0.9, True), (-0.20, 15, -0.9, False),          # the two low side fronds first (behind)
              (-2.45, 18, 0.75, True), (-0.70, 18, -0.75, False),
              (-1.95, 17, 0.45, True), (-1.20, 17, -0.45, False),
              (-1.57, 13, 0.05, True)]
    for ang, ln, arch, lit in fronds:
        px_, py_ = bx, by
        pts = []
        for s in range(ln):
            t = s / float(ln)
            a = ang - arch * 1.5 * t * t                       # bend away from the centre and droop
            px_ += math.cos(a)
            py_ += math.sin(a)
            pts.append((px_, py_, a, t))
        for s, (fx, fy, a, t) in enumerate(pts):
            if s >= 2 and s % 2 == 0:
                wl = 1 if t > 0.72 else (3 if 0.12 < t < 0.5 else 2)
                nx, ny = -math.sin(a), math.cos(a)
                up = ny < 0                                    # which normal points up the screen
                for sgn in (1, -1):
                    top_side = (sgn > 0) == up
                    for q in range(1, wl + 1):
                        k = (3 if lit else 2) + (1 if (top_side and q == wl) else 0) - (0 if top_side else 1)
                        art.set(int(round(fx + sgn * nx * q - math.cos(a) * q * 0.5)),
                                int(round(fy + sgn * ny * q - math.sin(a) * q * 0.5)), tone(pal, k))
        for fx, fy, a, t in pts:
            art.set(int(round(fx)), int(round(fy)), tone(pal, 1 if not lit else 2))
        fx, fy = pts[-1][0], pts[-1][1]
        art.set(int(round(fx)), int(round(fy)), tone(pal, 4 if lit else 3))
    for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, 1), (-1, 1), (1, 1)):
        art.set(26 + dx, 28 + dy, tone(pal, 0))
    shadow_ell(sp.sh, 27, 29, 14, 3, 40)
    return sp.prop(name, footprint=(0, 0), tags=('fern', 'nature', 'walkthrough'))


def puddle(name='puddle', small=False, seed=3):
    """Rain puddle with a muddy rim and a strip of reflected sky; flat on the ground, walk-through."""
    W, H = (36, 20) if small else (60, 30)
    sp = Sprite(W, H, W // 2, H // 2 + 2)
    art = sp.art
    cx, cy = W / 2.0, H / 2.0
    rx, ry = (W - 8) / 2.0, (H - 8) / 2.0
    mud_d, mud_l, wet = col('#56412f'), col('#7c6044'), col('#684f39')
    w_deep, w_mid, w_lit, w_sky = col('#3d4f66'), col('#4f647c'), col('#6a819c'), col('#a2b0ce')
    ph = h2(seed, 1) * TAU

    def dist(x, y):
        dx, dy = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
        a = math.atan2(dy, dx)
        return math.hypot(dx, dy) / (1 + 0.13 * math.sin(3 * a + ph) + 0.08 * math.sin(5 * a + ph * 2))

    for y in range(H):
        for x in range(W):
            d = dist(x, y)
            if d > 1.0:
                continue
            if d > 0.80:
                # muddy rim: dark where the bank faces away from the light, pale on the far side
                art.set(x, y, mud_d if dist(x - 1, y - 1) > 1.0 or dist(x - 2, y - 1) > 1.0 else (mud_l if dist(x + 1, y + 1) > 1.0 else wet))
            else:
                c = w_mid
                if dist(x - 2, y - 2) > 0.80:
                    c = w_deep                                  # shade of the bank
                elif d < 0.45 and (y - int(cy)) in (-2, -1) and abs(x - cx + 2) < rx * 0.42:
                    c = w_lit
                art.set(x, y, c)
    # reflected sky: a few broken streaks
    for (dx, dy, ln) in ((-0.30, -0.28, 0.34), (-0.05, -0.05, 0.22), (0.10, 0.22, 0.26)) if not small else ((-0.25, -0.2, 0.32), (0.05, 0.15, 0.2)):
        yy = int(cy + dy * ry)
        xa = int(cx + dx * rx)
        for i in range(int(ln * rx)):
            if dist(xa + i, yy) < 0.72 and i % 5 != 4:
                art.set(xa + i, yy, w_sky if i % 7 else col('#c3cee2'))
    # a floating leaf and two blades of grass on the bank
    lx, ly = int(cx + rx * 0.35), int(cy + ry * 0.05)
    art.set(lx, ly, col('#b98a50'))
    art.set(lx + 1, ly, col('#96683a'))
    art.set(lx + 1, ly + 1, w_deep)
    gx = int(cx - rx * 0.8)
    art.set(gx, int(cy + ry * 0.45), col('#3f5f3d'))
    art.set(gx, int(cy + ry * 0.45) - 1, col('#6f9453'))
    art.set(gx + 1, int(cy + ry * 0.45) - 2, col('#86a95d'))
    return sp.prop(name, footprint=(0, 0), tags=('puddle', 'water', 'ground', 'walkthrough'), outline=False)
