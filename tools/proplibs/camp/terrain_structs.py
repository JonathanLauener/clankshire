"""terrain_structs: the large built structures of the camp (palisade, gate, tents, pavilion, tower, forge, well).

Every builder returns a px.Prop (see the Prop contract in drafts/v2/BRIEF.md): anchor at the ground contact
point, footprint in tiles, light where something glows. All designs are original.
"""
import math
import sys

sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..'))
from px import Img, col, shade, mix, Prop  # noqa: E402
from terrain_util import (h2, vnoise, tone, poly, ell, rect, line, limb, Sprite, shadow_ell, shadow_poly,  # noqa: E402
                          SHADOW, cyl, log_v, rope_h, rope_line, peg, shingles,
                          WOOD, WOOD_GREY, WOOD_RED, CUT, ROPE, CANVAS, BONE, RED, BLUE, STONE, IRON, LEAF, OLIVE,
                          THATCH, GOLD, EMBER, BARK)

INK = col('#1a1620')
DARK_IN = col('#241c26')        # inside of a tent / under a roof
DARK_IN2 = col('#33262c')


# ----------------------------------------------------------------------------- timber helpers
def beam_h(img, x, y, w, h, pal=WOOD, seed=0, base=3, ends=True):
    """Horizontal squared timber: lit top edge, dark underside, long grain."""
    for yy in range(h):
        for xx in range(w):
            k = base
            if yy == 0:
                k += 1
            elif yy == h - 1:
                k -= 2
            elif yy == h - 2 and h > 4:
                k -= 1
            g = h2((x + xx + int(h2(yy, 5, seed) * 17)) // (6 + int(h2(yy, 2, seed) * 6)), y + yy, seed)
            if g < 0.2 and 0 < yy < h - 1:
                k -= 1
            elif g > 0.9 and 0 < yy < h - 1:
                k += 1
            if ends and (xx == 0 or xx == w - 1):
                k -= 1
            img.set(x + xx, y + yy, tone(pal, k))


def post_v(img, x, y0, y1, w, pal=WOOD, seed=0, base=3):
    """Upright squared timber: lit left edge, dark right edge, long grain."""
    for yy in range(y0, y1 + 1):
        for xx in range(w):
            k = base
            if xx == 0:
                k += 1
            elif xx == w - 1:
                k -= 2
            elif xx == w - 2 and w > 4:
                k -= 1
            g = h2(x + xx, (yy + int(h2(xx, 5, seed) * 17)) // (6 + int(h2(xx, 2, seed) * 6)), seed)
            if g < 0.2 and 0 < xx < w - 1:
                k -= 1
            elif g > 0.9 and 0 < xx < w - 2:
                k += 1
            if yy >= y1 - 1:
                k -= 1
            img.set(x + xx, yy, tone(pal, k))


def planks_v(img, x, y, w, h, pal=WOOD, seed=0, base=3, pw=6, clip=None):
    """A face of upright planks with joints, grain and the odd nail."""
    for yy in range(h):
        for xx in range(w):
            if clip and not clip(x + xx, y + yy):
                continue
            n = xx // pw
            r = xx % pw
            k = base + (1 if h2(n, 0, seed) > 0.7 else (-1 if h2(n, 0, seed) < 0.2 else 0))
            if r == pw - 1:
                k = base - 2
            elif r == 0:
                k += 1
            g = h2(x + xx, (yy + int(h2(xx, 5, seed) * 13)) // (5 + int(h2(xx, 2, seed) * 6)), seed + 1)
            if g < 0.16 and 0 < r < pw - 1:
                k -= 1
            img.set(x + xx, y + yy, tone(pal, k))


def iron_band(img, x, y, w, h=2, rivets=True):
    for xx in range(w):
        img.set(x + xx, y, tone(IRON, 3 if xx < w * 0.45 else 2))
        for k in range(1, h):
            img.set(x + xx, y + k, tone(IRON, 1 if xx < w * 0.8 else 0))
    if rivets and w >= 6:
        img.set(x + 1, y, tone(IRON, 5))
        img.set(x + w - 2, y, tone(IRON, 4))


def grass_foot(img, x0, x1, y, seed=0, dens=0.22):
    """A few grass blades growing against the foot of a wall or post."""
    gl, gm, gd = col('#86a95d'), col('#6f9453'), col('#3f5f3d')
    x = x0
    while x <= x1:
        if h2(x, y, seed) < dens:
            img.set(x, y, gd)
            img.set(x, y - 1, gm)
            img.set(x + 1, y, gm)
            if h2(x, y, seed + 1) < 0.5:
                img.set(x + 1, y - 2, gl)
                img.set(x - 1, y - 1, gl)
            else:
                img.set(x, y - 2, gl)
            x += 3
        x += 1


def strip_shadow(sh, x0, x1, y, depth=4, a=60):
    """Shadow strip in front of a wall; no rim at the ends so that neighbouring segments tile without a seam."""
    for d in range(depth + 1):
        aa = a if d < depth - 1 else (a * 2 // 3 if d == depth - 1 else a // 3)
        for x in range(x0, x1 + 1):
            if aa > sh.get(x, y + d)[3]:
                sh.set(x, y + d, SHADOW + (aa,))


# ----------------------------------------------------------------------------- palisade
LOG_W = 8


def _log_pal(i, seed):
    return WOOD if h2(i, 1, seed) < 0.62 else WOOD_GREY


def _palisade_logs(sp, x0, base, n, seed, hmin=48):
    tops = []
    for i in range(n):
        hv = int(h2(i, 0, seed) * 5)
        top = base - hmin - hv
        log_v(sp.art, x0 + i * LOG_W, top, base, LOG_W, _log_pal(i, seed), seed=seed * 31 + i, base=3, tip='point')
        tops.append(top)
    return tops


def _lash(sp, x0, x1, y):
    """Rope lashing across the logs with its shadow underneath."""
    rope_h(sp.art, x0, x1, y, thick=2)
    for x in range(x0, x1 + 1):
        c = sp.art.get(x, y + 2)
        if c[3]:
            sp.art.set(x, y + 2, shade(c, 0.72))
    # the rope dives between the logs
    for x in range(x0, x1 + 1):
        if (x - x0) % LOG_W == LOG_W - 1:
            sp.art.set(x, y, tone(ROPE, 0))
            sp.art.set(x, y + 1, tone(ROPE, 0))


def palisade_h(name='palisade_h', n=8, seed=3):
    """Horizontal run of sharpened stakes, n logs (8 px each) wide."""
    W = n * LOG_W
    sp = Sprite(W + 8, 84, 4 + W // 2, 74)
    base = 74
    _palisade_logs(sp, 4, base, n, seed)
    _lash(sp, 4, 4 + W - 1, base - 38)
    _lash(sp, 4, 4 + W - 1, base - 13)
    grass_foot(sp.art, 5, 4 + W - 3, base, seed)
    strip_shadow(sp.sh, 4, 4 + W - 1, base + 1)
    return sp.prop(name, footprint=(max(1, W // 32), 1), tags=('wall', 'palisade'))


def palisade_v(name='palisade_v', seed=5):
    """One tile of a wall that runs up/down the screen: four stakes behind each other."""
    w = 10
    sp = Sprite(w + 16, 110, 4 + w // 2, 100)
    base = 100
    for i in range(4):
        yb = base - (3 - i) * 8
        hv = int(h2(i, 0, seed) * 4)
        top = yb - 48 - hv
        log_v(sp.art, 4, top, yb, w, _log_pal(i, seed), seed=seed * 17 + i, base=3, tip='point')
        # each stake throws a little shade on the one behind it
        for xx in range(w):
            for k in (1, 2):
                c = sp.art.get(4 + xx, top - w - k)
                if c[3]:
                    sp.art.set(4 + xx, top - w - k, shade(c, 0.8))
        for yy in (yb - 38, yb - 13):
            rope_h(sp.art, 4, 4 + w - 1, yy, thick=2)
    grass_foot(sp.art, 5, 4 + w - 2, base, seed, 0.3)
    shadow_poly(sp.sh, [(4 + w, base - 26), (4 + w + 6, base - 23), (4 + w + 6, base + 4), (4, base + 4), (4, base)], 60)
    return sp.prop(name, footprint=(1, 1), tags=('wall', 'palisade'))


def _corner_post(sp, x, base, seed, w=16, hgt=62):
    top = base - hgt
    log_v(sp.art, x, top, base, w, WOOD, seed=seed, base=3)
    # flat sawn top seen from above: pale end grain with rings
    cxm = x + w / 2.0
    ell(sp.art, cxm, top, w / 2.0, 3.2, tone(CUT, 3))
    ell(sp.art, cxm - 0.5, top - 0.3, w / 2.0 - 2.2, 2.0, tone(CUT, 2))
    ell(sp.art, cxm - 1, top - 0.5, w / 2.0 - 4.5, 1.0, tone(CUT, 4))
    for xx in range(w):
        t = (xx + 0.5) / w
        if 0.08 < t < 0.92:
            sp.art.set(x + xx, top + 3 + (0 if 0.25 < t < 0.75 else -1), tone(WOOD, 1))
    sp.art.set(int(cxm) - 3, top - 2, tone(CUT, 4))
    sp.art.set(int(cxm) + 2, top + 1, tone(CUT, 0))
    # iron hoops
    for yy in (top + 9, base - 16):
        for xx in range(w):
            t = (xx + 0.5) / w
            k = 2 + cyl(t)
            sp.art.set(x + xx, yy, tone(IRON, k + 1))
            sp.art.set(x + xx, yy + 1, tone(IRON, k))
            sp.art.set(x + xx, yy + 2, tone(IRON, k - 1))
            c = sp.art.get(x + xx, yy + 3)
            sp.art.set(x + xx, yy + 3, shade(c, 0.75))
        sp.art.set(x + 4, yy + 1, tone(IRON, 5))
        sp.art.set(x + w - 5, yy + 1, tone(IRON, 3))


def palisade_corner(name, side, seed=9):
    """Thick corner post with one stake of the horizontal run. side 'w': the run continues to the right,
    'e': to the left. The up/down run (palisade_v) is centred on the same tile."""
    sp = Sprite(48, 92, 4 + 16, 82)
    base = 82
    if side == 'w':
        log_v(sp.art, 4 + 24, base - 50, base, LOG_W, _log_pal(1, seed), seed=seed + 3, base=3, tip='point')
        _lash(sp, 4 + 22, 4 + 31, base - 38)
        _lash(sp, 4 + 22, 4 + 31, base - 13)
    else:
        log_v(sp.art, 4, base - 51, base, LOG_W, _log_pal(1, seed), seed=seed + 4, base=3, tip='point')
        _lash(sp, 4, 4 + 9, base - 38)
        _lash(sp, 4, 4 + 9, base - 13)
    _corner_post(sp, 4 + 8, base, seed)
    grass_foot(sp.art, 4 + (9 if side == 'w' else 1), 4 + (30 if side == 'w' else 22), base, seed, 0.25)
    if side == 'w':
        strip_shadow(sp.sh, 4 + 8, 4 + 31, base + 1)
    else:
        strip_shadow(sp.sh, 4, 4 + 24, base + 1)
        shadow_poly(sp.sh, [(4 + 24, base - 3), (4 + 29, base), (4 + 29, base + 4), (4 + 24, base + 4)], 60)
    return sp.prop(name, footprint=(1, 1), tags=('wall', 'palisade', 'corner'))


def _chevron_banner(img, x, y, w, h, pal=RED, mark=BONE):
    """Small hanging cloth with a plain chevron mark (the camp's own sign) and a swallow tail."""
    for yy in range(h):
        for xx in range(w):
            # swallow tail cut
            cut = yy - (h - 5)
            if cut > 0 and abs(xx - (w - 1) / 2.0) < cut * (w / 10.0):
                continue
            k = 3
            if xx <= 1:
                k = 4
            elif xx >= w - 2:
                k = 2
            elif xx in (w // 3, w - w // 3):
                k = 2 if xx > w // 2 else 4            # soft vertical folds
            if yy == 0:
                k += 1
            img.set(x + xx, y + yy, tone(pal, k))
    # chevron: two strokes meeting at the top centre
    cxm = (w - 1) / 2.0
    for xx in range(2, w - 2):
        d = abs(xx - cxm)
        for t in range(2):
            yy = y + 4 + int(d) + t * 1
            if yy < y + h - 6:
                img.set(x + xx, yy, tone(mark, 4 if xx < cxm else 3))
        yy2 = y + 9 + int(d)
        if yy2 < y + h - 6 and h > 18:
            img.set(x + xx, yy2, tone(mark, 4 if xx < cxm else 3))
            img.set(x + xx, yy2 + 1, tone(mark, 4 if xx < cxm else 3))


def palisade_gate_open(name='palisade_gate_open', seed=11):
    """Open gate, four tiles wide: stakes, two squared gate posts, a lintel with the camp banner and two door
    leaves swung open towards the viewer. The middle two tiles are the passage."""
    W = 128
    sp = Sprite(W + 16, 150, 8 + W // 2, 118)
    ox, base = 8, 118
    art = sp.art
    # outer stakes (two each side) so the gate joins a palisade run
    for i in range(2):
        log_v(art, ox + i * 8, base - 49 - int(h2(i, 0, seed) * 4), base, 8, _log_pal(i, seed), seed=seed + i, base=3, tip='point')
        log_v(art, ox + 112 + i * 8, base - 49 - int(h2(i, 4, seed) * 4), base, 8, _log_pal(i + 3, seed), seed=seed + 5 + i, base=3, tip='point')
    _lash(sp, ox, ox + 15, base - 38)
    _lash(sp, ox, ox + 15, base - 13)
    _lash(sp, ox + 112, ox + 127, base - 38)
    _lash(sp, ox + 112, ox + 127, base - 13)

    # door leaves, swung open towards us (drawn before the posts: the hinges sit behind the post edge)
    def leaf(hx, ex, lit):
        # hinge edge at x=hx (base .. base-58), free edge at x=ex, 20 px further down the screen
        top_h, drop = 58, 20
        n = abs(ex - hx)
        sgn = 1 if ex > hx else -1
        for i in range(n + 1):
            x = hx + sgn * i
            yb = base + round(drop * i / n)
            for yy in range(yb - top_h, yb + 1):
                r = i % 5
                k = (4 if lit else 2) + (1 if h2(i // 5, 3, seed) > 0.6 else 0)
                if r == 4:
                    k -= 2
                elif r == 0:
                    k += 0
                g = h2(x, (yy + i * 3) // 7, seed + 7)
                if g < 0.18:
                    k -= 1
                if yy == yb - top_h:
                    k += 1
                if yy >= yb - 1:
                    k -= 1
                art.set(x, yy, tone(WOOD_RED, k))
            # iron straps follow the slant
            for band in (12, 44):
                yy = yb - band
                art.set(x, yy, tone(IRON, 3 if lit else 2))
                art.set(x, yy + 1, tone(IRON, 1))
                if i % 6 == 2:
                    art.set(x, yy, tone(IRON, 5))
        # free edge: the thickness of the door
        xe = ex + sgn
        for yy in range(base + drop - top_h, base + drop + 1):
            art.set(xe, yy, tone(WOOD_RED, 5 if lit else 3))
            art.set(xe + sgn, yy, tone(WOOD_RED, 3 if lit else 1))
        # ring handle
        hxp = hx + sgn * (n - 5)
        hy = base + round(drop * (n - 5) / n) - 28
        for dx, dy in ((0, 0), (1, 0), (-1, 1), (2, 1), (-1, 2), (2, 2), (0, 3), (1, 3)):
            art.set(hxp + dx, hy + dy, tone(IRON, 4 if dy < 2 else 2))

    leaf(ox + 16, ox + 2, lit=False)
    leaf(ox + 111, ox + 125, lit=True)

    # gate posts: heavy squared timbers
    for px_ in (ox + 16, ox + 98):
        post_v(art, px_, base - 88, base, 14, WOOD, seed=seed + px_, base=3)
        # top face seen from above
        for xx in range(14):
            art.set(px_ + xx, base - 89, tone(CUT, 2 if xx < 12 else 1))
            art.set(px_ + xx, base - 90, tone(CUT, 3 if xx < 12 else 1))
            if 0 < xx < 13:
                art.set(px_ + xx, base - 91, tone(CUT, 3))
        iron_band(art, px_, base - 70, 14, 3)
        iron_band(art, px_, base - 22, 14, 3)
        # stone footing
        for xx in range(-1, 15):
            art.set(px_ + xx, base, tone(STONE, 1))
            art.set(px_ + xx, base - 1, tone(STONE, 3 if xx < 9 else 2))
            art.set(px_ + xx, base - 2, tone(STONE, 4 if xx < 9 else 3))
        art.set(px_ + 6, base - 1, tone(STONE, 1))

    # knee braces under the lintel
    for sx, d in ((ox + 30, 1), (ox + 97, -1)):
        for i in range(13):
            x = sx + d * i
            y = base - 62 - i
            for t in range(4):
                art.set(x, y + t, tone(WOOD, (4 if d == 1 else 3) - (t >= 2) - (t == 3)))

    # lintel: top face (seen from above) and front face
    lx, lw = ox + 10, 108
    beam_h(art, lx, base - 84, lw, 9, WOOD, seed=seed + 20, base=3)
    for xx in range(lw):
        art.set(lx + xx, base - 85, tone(CUT, 1 if (xx % 9) else 0))
        art.set(lx + xx, base - 86, tone(WOOD, 5 if (xx + 3) % 11 else 4))
        if 1 <= xx < lw - 1:
            art.set(lx + xx, base - 87, tone(WOOD, 4 if (xx + 5) % 7 else 5))
    # end grain on the lintel ends
    for yy in range(base - 83, base - 77):
        art.set(lx, yy, tone(CUT, 2))
        art.set(lx + 1, yy, tone(CUT, 3 if yy % 2 else 2))
        art.set(lx + lw - 1, yy, tone(CUT, 0))
        art.set(lx + lw - 2, yy, tone(CUT, 1))
    # iron brackets where the lintel sits on the posts
    for px_ in (ox + 16, ox + 98):
        for yy in range(base - 84, base - 75):
            art.set(px_ + 2, yy, tone(IRON, 3))
            art.set(px_ + 3, yy, tone(IRON, 1))
            art.set(px_ + 10, yy, tone(IRON, 3))
            art.set(px_ + 11, yy, tone(IRON, 1))
        art.set(px_ + 2, base - 80, tone(IRON, 5))
        art.set(px_ + 10, base - 80, tone(IRON, 5))

    # the camp banner hangs from the lintel on two loops
    bx = ox + 64 - 9
    for xx in (bx + 2, bx + 15):
        art.set(xx, base - 75, tone(ROPE, 1))
    for xx in range(bx - 1, bx + 19):
        art.set(xx, base - 74, tone(WOOD, 1 if xx % 5 else 2))
    _chevron_banner(art, bx, base - 73, 18, 26)

    grass_foot(art, ox + 1, ox + 13, base, seed, 0.3)
    grass_foot(art, ox + 114, ox + 126, base, seed + 1, 0.3)
    # shadows: stakes, posts and the two leaves
    strip_shadow(sp.sh, ox, ox + 30, base + 1)
    strip_shadow(sp.sh, ox + 98, ox + 127, base + 1)
    shadow_poly(sp.sh, [(ox + 30, base - 2), (ox + 38, base + 2), (ox + 38, base + 5), (ox + 30, base + 5)], 60)
    shadow_poly(sp.sh, [(ox + 16, base + 1), (ox + 22, base + 4), (ox + 9, base + 25), (ox + 2, base + 21)], 60)
    shadow_poly(sp.sh, [(ox + 112, base + 2), (ox + 126, base + 21), (ox + 133, base + 24), (ox + 118, base + 4)], 60)
    return sp.prop(name, footprint=(4, 1), tags=('wall', 'palisade', 'gate', 'open', 'passage:middle_2_tiles'))


# ----------------------------------------------------------------------------- tents
def _between(p, a, b):
    """Signed side of point p relative to the line a->b (positive = left of travel direction in screen space)."""
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def tent_small(name, pal, trim=None, seed=1, patch=True):
    """Two-person ridge tent, entrance towards the viewer. pal: cloth ramp (6 tones); trim: ramp for hem and
    door flaps (defaults to pal)."""
    trim = trim or pal
    sp = Sprite(96, 92, 48, 80)
    art = sp.art
    B, xc = 80, 48
    x0, x1 = 16, 80
    hgt, dep = 39, 29
    apex_f, apex_b = (xc, B - hgt), (xc, B - hgt - dep)

    # ----- roof planes.  u: 0 at the ridge .. 1 at the ground edge ; v: 0 front .. 1 back
    def plane(x, y, side):
        u = (xc - x) / float(xc - x0) if side < 0 else (x - xc) / float(x1 - xc)
        v = ((B - hgt * (1 - u)) - y) / float(dep)
        k = 4 if side < 0 else 1
        if u < 0.10:
            k += 1                                  # light catches the ridge
        elif u > 0.62 and side > 0:
            k -= 0
        # the cloth is pegged at three points and sags between them: a soft valley and a lit crest per bay
        for sv in (0.30, 0.64):
            d = v - sv
            if u > 0.22:
                if -0.03 <= d < 0.03:
                    k -= 1
                elif 0.03 <= d < 0.09 and side < 0:
                    k += 1
        # front hem of the roof: a lighter stitched edge that reads against the gable
        if v < 0.07:
            k = 5 if side < 0 else 3
        if v > 0.95:
            k -= 1
        if u > 0.93:
            k = 3 if side < 0 else 0                # ground hem
        return tone(pal, max(0, k))

    poly(art, [(x0, B), apex_f, apex_b, (x0, B - dep)], lambda x, y: plane(x, y, -1))
    poly(art, [(x1, B), apex_f, apex_b, (x1, B - dep)], lambda x, y: plane(x, y, 1))

    # ----- front gable: a face towards us, set back under the roof edge
    def front(x, y):
        u = abs(x - xc) / float(x1 - xc)            # 0 centre .. 1 corner
        t = (B - y) / float(hgt)                    # 0 ground .. 1 apex
        edge = (1 - t) - u                          # 0 on the slanted edge
        k = 3 if x < xc else 2
        if edge < 0.10:
            k -= 1                                  # shade under the roof edge
        if x < xc and u > 0.55 and edge >= 0.10:
            k = 3
        # two long folds hanging from the ridge pole
        for fx in (-17, 15):
            if x - xc == fx + int((1 - t) * (4 if fx < 0 else -4)) and t < 0.5:
                k -= 1
        if y >= B - 1:
            k = 1 if x < xc else 0
        return tone(pal, max(0, k))

    poly(art, [(x0 + 1, B + 1), (x1 - 1, B + 1), (xc, B - hgt + 1)], front)

    # ----- entrance: dark inside, flaps folded back
    door_h, door_w = 31, 12
    for yy in range(B - door_h, B + 1):
        t = (yy - (B - door_h)) / float(door_h)
        half = int(round(1 + door_w * t))
        for xx in range(xc - half, xc + half + 1):
            c = DARK_IN if yy < B - 7 else DARK_IN2
            art.set(xx, yy, c)
    # bedroll and a blanket glimpsed inside
    for xx in range(xc - 8, xc + 5):
        art.set(xx, B - 3, tone(BLUE, 1))
        art.set(xx, B - 4, tone(BLUE, 2 if xx % 4 else 1))
    for xx in range(xc - 7, xc + 3):
        art.set(xx, B - 5, tone(BLUE, 2))
    for xx in range(xc + 4, xc + 9):
        art.set(xx, B - 3, tone(CANVAS, 2))
        art.set(xx, B - 4, tone(CANVAS, 3))
    art.set(xc + 9, B - 3, tone(CANVAS, 1))
    for xx in range(xc - 11, xc + 12):
        art.set(xx, B - 1, DARK_IN2)
        art.set(xx, B - 2, shade(DARK_IN2, 1.25))
    # flaps: triangles of cloth rolled outwards from the slit
    for yy in range(B - door_h, B + 1):
        t = (yy - (B - door_h)) / float(door_h)
        half = int(round(1 + door_w * t))
        fw = int(round(1 + 5 * math.sin(t * math.pi * 0.9)))
        for i in range(fw):
            kl = 5 if i == 0 else (4 if i < fw - 1 else 2)
            kr = 3 if i == 0 else (2 if i < fw - 1 else 1)
            art.set(xc - half - 1 - i, yy, tone(trim, kl))
            art.set(xc + half + 1 + i, yy, tone(trim, kr))
    # ties holding the flaps
    for sx in (-1, 1):
        tx = xc + sx * 11
        art.set(tx, B - 14, tone(ROPE, 3))
        art.set(tx + sx, B - 13, tone(ROPE, 1))
        art.set(tx + sx, B - 12, tone(ROPE, 2))

    # ----- ridge pole and seam along the ridge
    for yy in range(apex_b[1], apex_f[1] + 1):
        art.set(xc, yy, tone(pal, 5 if yy % 7 else 3))
        art.set(xc + 1, yy, tone(pal, 2))
    for dx, dy, k in ((0, -2, 4), (-1, -1, 4), (0, -1, 3), (1, -1, 1), (-1, 0, 3), (0, 0, 1), (1, 0, 0), (0, 1, 1)):
        art.set(xc + dx, apex_f[1] + dy + 1, tone(WOOD, k))
    art.set(xc, apex_b[1] - 1, tone(WOOD, 4))
    art.set(xc, apex_b[1] - 2, tone(WOOD, 3))
    art.set(xc + 1, apex_b[1] - 1, tone(WOOD, 1))

    # ----- a stitched patch on the lit roof side
    if patch:
        px0, py0 = 23, B - 40
        pp = CANVAS if pal is not CANVAS else WOOD_GREY
        for j in range(7):
            for i in range(7):
                yy = py0 + j - int(round(i * hgt / float(xc - x0)))
                if art.get(px0 + i, yy)[3] == 0:
                    continue
                k = 4
                if i == 6 or j == 6:
                    k = 3
                if (i in (0, 6) or j in (0, 6)) and (i + j) % 2 == 0:
                    k = 1                           # stitches
                art.set(px0 + i, yy, tone(pp, k))

    # ----- guy ropes and pegs at the corners
    for (rx, ry, gx, gy) in ((x0, B - dep + 2, x0 - 8, B - dep + 7), (x0 + 1, B - 3, x0 - 8, B + 3),
                             (x1, B - dep + 2, x1 + 8, B - dep + 7), (x1 - 1, B - 3, x1 + 8, B + 3)):
        rope_line(sp.over, rx, ry, gx, gy)
        peg(art, gx, gy + 1)
    # peg loops along the side hems
    for yy in range(B - dep + 6, B - 2, 6):
        art.set(x0, yy, tone(ROPE, 1))
        art.set(x1, yy, tone(ROPE, 0))
    grass_foot(art, x0 + 3, xc - 15, B + 1, seed, 0.2)
    grass_foot(art, xc + 16, x1 - 3, B + 1, seed + 3, 0.2)

    shadow_poly(sp.sh, [(x0 + 8, B - dep + 5), (x1 + 9, B - dep + 5), (x1 + 9, B + 5), (x0 + 8, B + 5)], 62)
    return sp.prop(name, footprint=(2, 2), tags=('tent', 'sleep'))


def tent_round(name='tent_round_medium', wall=CANVAS, stripe=BLUE, seed=4):
    """Medium round tent: cloth drum, cone roof in two colours, scalloped valance, pennant."""
    sp = Sprite(124, 116, 62, 100)
    art = sp.art
    cx, B = 62, 100
    rx, ry = 40, 8                # drum radius on screen and the flattening of its ground ellipse
    Bc = B - ry                   # y of the drum's ground centre
    wall_h = 25
    ex, ey = 46, 9                # eave ellipse radii
    Ec = Bc - wall_h              # eave centre y
    apex = (cx, Ec - 50)

    def front_y(dx, r_x, r_y, yc):
        return yc + r_y * math.sqrt(max(0.0, 1 - (dx / float(r_x)) ** 2))

    # ----- drum wall
    for x in range(cx - rx, cx + rx + 1):
        dx = x + 0.5 - cx
        yb = int(round(front_y(dx, rx, ry, Bc)))
        yt = int(round(front_y(dx, rx, ry, Bc - wall_h)))
        u = dx / rx
        a = math.asin(max(-1, min(1, u)))                     # angle round the drum
        fold = math.sin(a * 13.0)
        for y in range(yt, yb + 1):
            k = 4
            if u < -0.86:
                k = 3
            elif u < -0.2:
                k = 5 if u > -0.7 else 4
            elif u < 0.35:
                k = 4
            elif u < 0.72:
                k = 3
            else:
                k = 2
            if fold > 0.82:
                k -= 1
            elif fold < -0.9:
                k += 1
            if y - yt < 5:
                k -= 1 + (y - yt < 2)                          # shade under the valance
            if y >= yb - 1:
                k = min(k, 2) - (y == yb)
            art.set(x, y, tone(wall, k))

    # ----- door
    dw, dh = 9, 22
    for y in range(B - dh, B + 1):
        t = (y - (B - dh)) / 6.0
        half = dw if t >= 1 else int(round(dw * math.sqrt(max(0.0, 1 - (1 - t) ** 2))))
        for x in range(cx - half, cx + half + 1):
            art.set(x, y, DARK_IN if y < B - 6 else DARK_IN2)
    # a warm rug edge inside the door
    for x in range(cx - 8, cx + 9):
        art.set(x, B - 1, tone(RED, 1 if x % 3 else 2))
        art.set(x, B - 2, tone(RED, 0))
    # the door cloth, pulled to the left and tied
    for y in range(B - dh + 1, B + 1):
        t = (y - (B - dh)) / float(dh)
        wdt = int(round(3 + 4 * math.sin(t * math.pi)))
        for i in range(wdt):
            art.set(cx - dw - 1 + i, y, tone(wall, 5 if i < 1 else (4 if i < wdt - 1 else 2)))
    art.set(cx - dw + 2, B - 11, tone(ROPE, 1))
    art.set(cx - dw + 3, B - 11, tone(ROPE, 3))
    # door frame stitching
    for y in range(B - dh + 4, B - 1, 3):
        art.set(cx + dw + 1, y, tone(wall, 2))

    # ----- cone roof
    n_pan = 9

    def roof(x, y):
        # half width of the cone at this row: straight sides down to the eave centre line, then the ellipse front
        if y <= Ec:
            hw = ex * (y - apex[1]) / float(Ec - apex[1])
            hw *= 1.0 - 0.10 * math.sin(math.pi * (y - apex[1]) / float(Ec - apex[1]))   # cloth sags inwards
        else:
            hw = ex * math.sqrt(max(0.0, 1 - ((y - Ec) / float(ey)) ** 2))
        if hw < 0.5:
            hw = 0.5
        u = (x + 0.5 - cx) / hw
        if abs(u) > 1.0:
            return None
        a = math.asin(max(-1.0, min(1.0, u)))
        pan = int(math.floor((a + math.pi / 2) / (math.pi / n_pan)))
        frac = ((a + math.pi / 2) / (math.pi / n_pan)) % 1.0
        ramp_ = stripe if pan % 2 else wall
        k = 4 if ramp_ is wall else 3
        if u < -0.78:
            k -= 1
        elif u < -0.15:
            k += 1
        elif u < 0.38:
            k += 0
        elif u < 0.74:
            k -= 1
        else:
            k -= 2
        if frac > 0.86:
            k -= 1                                              # seam shadow
        elif frac < 0.12:
            k += 1 if u < 0.3 else 0
        if y - apex[1] < 6:
            k += 1
        return tone(ramp_, k)

    for y in range(apex[1], Ec + ey + 1):
        for x in range(cx - ex - 1, cx + ex + 2):
            c = roof(x, y)
            if c is not None:
                art.set(x, y, c)

    # ----- valance: scallops hanging from the eave
    for x in range(cx - ex, cx + ex + 1):
        dx = x + 0.5 - cx
        ye = int(round(front_y(dx, ex, ey, Ec)))
        u = dx / ex
        a = math.asin(max(-1.0, min(1.0, u)))
        s = (a + math.pi / 2) / (math.pi / (n_pan * 2))
        sc = int(math.floor(s))
        fr = s % 1.0
        drop = 2 + int(round(3 * math.sin(fr * math.pi)))
        ramp_ = wall if sc % 2 else stripe
        for j in range(drop):
            k = (4 if ramp_ is wall else 3) + (1 if u < -0.15 else (0 if u < 0.4 else -1)) - (j == drop - 1)
            art.set(x, ye + 1 + j, tone(ramp_, k))
        art.set(x, ye, tone(GOLD, 3 if u < 0.2 else 1))        # braid along the eave

    # ----- finial and pennant
    for yy in range(apex[1] - 9, apex[1] + 1):
        art.set(cx, yy, tone(WOOD, 4))
        art.set(cx + 1, yy, tone(WOOD, 1))
    ell(art, cx + 1, apex[1] - 10.5, 2.2, 2.2, tone(GOLD, 2))
    art.set(cx, apex[1] - 12, tone(GOLD, 4))
    art.set(cx, apex[1] - 11, tone(GOLD, 3))
    for i in range(11):
        hh = max(1, 5 - i // 2)
        wob = int(round(math.sin(i * 0.9) * 1.2))
        for j in range(hh):
            art.set(cx + 2 + i, apex[1] - 8 + j + wob + (i // 5), tone(stripe, 4 if j == 0 else (3 if i % 5 else 2)))

    # ----- guy ropes
    for sx in (-1, 1):
        x_e = cx + sx * (ex - 2)
        rope_line(sp.over, x_e, Ec + 3, cx + sx * (ex + 9), B - 4)
        peg(art, cx + sx * (ex + 9), B - 3)
        x_e2 = cx + sx * 30
        rope_line(sp.over, x_e2, int(front_y(30, ex, ey, Ec)) + 4, cx + sx * 38, B + 6)
        peg(art, cx + sx * 38, B + 7)
    grass_foot(art, cx - 34, cx - 13, B - 1, seed, 0.16)
    grass_foot(art, cx + 14, cx + 32, B - 1, seed + 2, 0.16)
    shadow_ell(sp.sh, cx + 8, Bc + 4, rx + 3, ry + 3, 62)
    return sp.prop(name, footprint=(3, 2), tags=('tent', 'store'))


# ----------------------------------------------------------------------------- commander's pavilion
def _scallops(art, x0, x1, y, pals, tones_, phase=0, width=8, drop=4, dark_last=True):
    """Dagged cloth edge: half-round tongues hanging below row y, alternating between the given ramps."""
    for x in range(x0, x1 + 1):
        i = (x - x0 + phase) // width
        fr = ((x - x0 + phase) % width + 0.5) / width
        d = 1 + int(round((drop - 1) * math.sin(fr * math.pi)))
        r = pals[i % len(pals)]
        k = tones_[i % len(pals)]
        for j in range(d):
            kk = k - (1 if (j == d - 1 and dark_last) else 0)
            art.set(x, y + j, tone(r, kk))


def pavilion_commander(name='pavilion_commander', seed=2):
    """The commander's pavilion: blood-red hipped roof with bone pinstripes and the camp's chevron, bone walls
    with red bands, dagged valance, an awning on two poles over the entrance, a rug and two lanterns.
    About 5 x 4 tiles; anchor on the awning pole line."""
    sp = Sprite(204, 180, 102, 163)
    art = sp.art
    cx = 102
    BW = 140                       # foot of the front wall
    PB = 162                       # foot of the awning poles
    wl, wr = 22, 182               # wall from wl to wr-1 (160 px = 5 tiles)
    WT = BW - 46                   # top of the wall = eave
    RY = 34                        # ridge row
    rl, rr = 64, 140               # ridge from rl to rr (the two poles)
    el, er = wl - 6, wr + 5        # eave ends
    SD, SI = 28, 13                # the side eaves run this far up the screen and this far inwards

    def roof_pat(u, n=10, clear=0.13):
        """u across the roof plane 0..1 -> (ramp, is_pinstripe, seam). Bone pinstripes sit in the middle of each
        of the n panels; the two nearest the centre are left out so the mark has a plain field."""
        s = u * n
        f = s % 1.0
        pin = 0.36 < f < 0.64 and abs(u - 0.5) > clear and (n < 8 or 0.1 < u < 0.9)
        return (BONE if pin else RED), pin, (f < 0.07 or f > 0.95)

    def wall_pat(xx):              # 16 px unit: 10 bone, 6 red
        return RED if (xx % 16) >= 10 else BONE

    # ----- wall
    for x in range(wl, wr):
        ramp_ = wall_pat(x - wl + 13)
        r = (x - wl + 13) % 16
        for y in range(WT, BW + 1):
            if ramp_ is BONE:
                k = 3
                if r == 0:
                    k = 4
                elif r in (4, 5):
                    k = 4 if (y // 11 + x // 16) % 3 else 3      # soft fold catching light
                elif r == 9:
                    k = 2
            else:
                k = 3
                if r == 10:
                    k = 4
                elif r == 15:
                    k = 2
            if x > wr - 12:
                k -= 1
            if y >= BW - 1:
                k -= 1 + (y == BW)
            art.set(x, y, tone(ramp_, k))

    # ----- entrance with tied-back drapes
    dl, dr = cx - 17, cx + 17
    for y in range(WT + 6, BW + 1):
        for x in range(dl, dr + 1):
            art.set(x, y, DARK_IN if y < BW - 9 else DARK_IN2)
    for x in range(dl, dr + 1):
        art.set(x, BW, tone(RED, 0))
        art.set(x, BW - 1, tone(RED, 1) if x % 4 else tone(GOLD, 1))
    # ----- roof
    def xl_at(y):
        t = (y - RY) / float(WT - RY)
        return rl - (rl - el) * (t ** 1.15)

    def xr_at(y):
        t = (y - RY) / float(WT - RY)
        return rr + (er - rr) * (t ** 1.15)

    def ridge_sag(x):
        return 3.0 * math.sin(math.pi * max(0.0, min(1.0, (x - rl) / float(rr - rl))))

    a0 = math.atan2(WT - SD - RY, rl - (el + SI))
    a1 = math.atan2(WT - RY, rl - el)
    for y in range(RY - 1, WT + 1):
        for x in range(el, er + 1):
            xl, xr = xl_at(max(RY, y)), xr_at(max(RY, y))
            t = (y - RY) / float(WT - RY)
            if xl <= x + 0.5 <= xr:
                if y < RY + ridge_sag(x) - 0.5:
                    continue
                u = (x + 0.5 - xl) / (xr - xl)
                ramp_, pin, seam = roof_pat(u)
                k = 3
                if t < 0.06:
                    k = 4                                      # light along the ridge
                elif t < 0.13 and rl + 6 < x < rr - 6:
                    k = 2                                      # the sagging ridge shades the cloth below it
                if x + 0.5 - xl < 3.2:
                    k = 4 if not pin else 4                    # hip ridges: trimmed in bone
                    ramp_ = BONE
                elif xr - (x + 0.5) < 3.2:
                    ramp_ = BONE
                    k = 2
                elif u > 0.9:
                    k -= 1
                elif u < 0.1 and not pin:
                    k += 1
                if seam and ramp_ is RED:
                    k -= 1
                art.set(x, y, tone(ramp_, k))
            else:
                left = x + 0.5 < xl
                px_ = rl if left else rr
                dxp = (px_ - x) if left else (x - px_)
                if dxp <= 0 or y < RY:
                    continue
                a = math.atan2(y - RY, dxp)
                if a < a0 or a > a1 + 0.05:
                    continue
                if y >= WT - SD:                               # side eave, slanted inwards towards the back
                    xs = SI * (WT - y) / float(SD)
                    if (left and x < el + xs) or (not left and x > er - xs):
                        continue
                s = (a - a0) / (a1 - a0)
                if left:
                    k = 4 if s > 0.25 else 5
                else:
                    k = 1 if s < 0.7 else 2
                art.set(x, y, tone(RED, k))
    # the camp's chevron, painted on the plain field between the poles
    for d in range(-12, 13):
        for y0 in (RY + 15, RY + 25):
            yy = int(y0 + abs(d) * 0.8)
            for th in range(4):
                if art.get(cx + d, yy + th)[3]:
                    art.set(cx + d, yy + th, tone(BONE, 4 if d < 0 else 3))
        yy = int(RY + 25 + abs(d) * 0.8) + 4
        if art.get(cx + d, yy)[3]:
            art.set(cx + d, yy, tone(RED, 1))                  # thin shade under the paint
    # ridge braid
    for x in range(rl, rr + 1):
        sg = int(round(ridge_sag(x)))
        art.set(x, RY + sg, tone(GOLD, 3 if x % 4 else 4))
        art.set(x, RY + sg + 1, tone(RED, 1))

    # ----- valance along the eave and up the side eaves
    for x in range(el, er + 1):
        art.set(x, WT, tone(GOLD, 3 if x < cx + 30 else 2))
        art.set(x, WT + 1, tone(RED, 2 if x % 8 else 1))
        art.set(x, WT + 2, tone(RED, 1))
    _scallops(art, el, er, WT + 3, (BONE, RED), (3, 3), phase=2, width=8, drop=5)
    for y in range(WT - SD, WT):
        xs = int(round(SI * (WT - y) / float(SD)))
        art.set(el + xs, y, tone(GOLD, 3))
        art.set(er - xs, y, tone(GOLD, 1))
        if (y // 3) % 2:
            art.set(el + xs, y + 1, tone(BONE, 3))
            art.set(er - xs, y + 1, tone(BONE, 1))
    # the valance shades the top of the wall
    for x in range(wl, wr):
        fr = ((x - el + 2) % 8 + 0.5) / 8
        d = 1 + int(round(4 * math.sin(fr * math.pi)))
        for y in range(WT + 3 + d, WT + 3 + d + 5):
            c = art.get(x, y)
            if c[3]:
                art.set(x, y, shade(c, 0.70 if y < WT + 3 + d + 2 else 0.85))

    # ----- awning
    al, ar = cx - 36, cx + 36          # where it leaves the eave
    fl, fr_ = cx - 44, cx + 44         # front corners (on the poles)
    AY = PB - 54                       # row of the awning's front edge
    for y in range(WT - 1, AY + 1):
        t = (y - (WT - 1)) / float(AY - WT + 1)
        xa, xb = al + (fl - al) * t, ar + (fr_ - ar) * t
        for x in range(int(round(xa)), int(round(xb)) + 1):
            u = (x + 0.5 - xa) / (xb - xa + 0.001)
            ramp_, pin, seam = roof_pat(u, 5, 0.0)
            k = 4
            if t < 0.14:
                k = 2                                          # tucked under the roof valance
            elif t < 0.30:
                k = 3
            if u > 0.88:
                k -= 1
            if seam and not pin:
                k -= 1
            art.set(x, y, tone(ramp_, k))
    for x in range(fl, fr_ + 1):
        art.set(x, AY + 1, tone(GOLD, 3 if x % 5 else 4))
        art.set(x, AY + 2, tone(RED, 2))
    _scallops(art, fl, fr_, AY + 3, (RED, BONE), (3, 3), phase=0, width=8, drop=5)
    # wall and doorway under the awning lie in its shade
    for x in range(fl + 2, fr_ + 5):
        f = ((x - fl) % 8 + 0.5) / 8
        d = 1 + int(round(4 * math.sin(f * math.pi)))
        for y in range(AY + 3, BW + 1):
            if x <= fr_ and y < AY + 3 + d:
                continue
            c = art.get(x, y)
            if c[3] and wl <= x < wr:
                art.set(x, y, shade(c, 0.66 if y < AY + 3 + d + 3 else 0.80))

    # ----- drapes, drawn after the shade pass so they keep their colour
    top_d = WT + 6
    span = float(BW - top_d)
    for y in range(AY + 8, BW + 1):
        t = (y - top_d) / span
        # each drape: wide at the top, gathered at the tie, falling a little wider below
        if t < 0.62:
            wd = 14 - int(round(9 * math.sin(t / 0.62 * math.pi / 2)))
        else:
            wd = 5 + int(round(3 * (t - 0.62) / 0.38))
        for i in range(wd):
            kl = 4 if i in (1, 2) else (3 if i < wd - 1 else 2)
            kr = 3 if i in (1, 2) else (2 if i < wd - 1 else 1)
            if i == 0:
                kl, kr = 3, 2
            if t > 0.62 and i == wd // 2:
                kl, kr = kl - 1, kr - 1                        # fold in the hanging part
            art.set(dl + i, y, tone(RED, kl))
            art.set(dr - i, y, tone(RED, kr))
    ty = top_d + int(span * 0.62)
    for i in range(6):
        art.set(dl + i, ty, tone(GOLD, 3 if i < 4 else 2))
        art.set(dr - i, ty, tone(GOLD, 2 if i < 4 else 1))
        art.set(dl + i, ty + 1, tone(GOLD, 1))
        art.set(dr - i, ty + 1, tone(GOLD, 0))
    for d in (2, 3, 4):
        art.set(dl + 2, ty + d, tone(GOLD, 3 if d < 4 else 2))
        art.set(dr - 2, ty + d, tone(GOLD, 2 if d < 4 else 1))

    # ----- rug in front of the door
    rug = [(cx - 24, BW + 2), (cx + 24, BW + 2), (cx + 27, PB - 3), (cx - 27, PB - 3)]
    mid = BW + 2 + (PB - 5 - BW) // 2

    def rugc(x, y):
        t = (y - (BW + 2)) / float(PB - 5 - BW)
        hw = 24 + 3 * t
        u = (x + 0.5 - cx) / hw
        if abs(u) > 0.91 or t < 0.11 or t > 0.87:
            return tone(GOLD, 1 if (x + y) % 3 else 2)
        if abs(u) > 0.82 or t < 0.22 or t > 0.76:
            return tone(RED, 0)
        dx = (x - cx + 6) % 12 - 6
        dy = y - mid
        m = abs(dx) + abs(dy) * 1.5
        if m < 4:
            return tone(BONE, 2 if m < 2 else 1)
        return tone(RED, 2 if t > 0.3 else 1)

    poly(art, rug, rugc)
    for x in range(cx - 27, cx + 28, 2):                       # fringe
        art.set(x, PB - 2, tone(GOLD, 2))

    # ----- awning poles, lanterns, ropes
    for px_ in (fl + 1, fr_ - 2):
        for y in range(AY - 3, PB + 1):
            art.set(px_, y, tone(WOOD, 5 if y % 9 else 4))
            art.set(px_ + 1, y, tone(WOOD, 3))
            art.set(px_ + 2, y, tone(WOOD, 1))
        ell(art, px_ + 1.5, AY - 5, 2.4, 2.4, tone(GOLD, 2))
        art.set(px_, AY - 6, tone(GOLD, 4))
        art.set(px_ + 1, AY - 7, tone(GOLD, 3))
        for xx in range(-1, 4):
            art.set(px_ + xx, PB, tone(STONE, 1))
            art.set(px_ + xx, PB - 1, tone(STONE, 3))
    lights = []
    for lx in (fl + 8, fr_ - 10):
        ly = AY + 9
        art.set(lx + 1, ly - 2, tone(IRON, 2))
        art.set(lx + 1, ly - 1, tone(IRON, 3))
        for xx in range(3):
            art.set(lx + xx, ly, tone(IRON, 3 if xx < 2 else 1))
            art.set(lx + xx, ly + 5, tone(IRON, 2 if xx < 2 else 0))
        for yy in range(1, 5):
            art.set(lx, ly + yy, tone(EMBER, 5 if yy < 3 else 4))
            art.set(lx + 1, ly + yy, tone(EMBER, 6 if yy in (2, 3) else 5))
            art.set(lx + 2, ly + yy, tone(EMBER, 4 if yy < 3 else 3))
        art.set(lx - 1, ly + 2, tone(IRON, 1))
        art.set(lx + 3, ly + 2, tone(IRON, 0))
        lights.append((lx + 1, ly + 3))
    for (ax_, ay_, gx, gy) in ((fl + 1, AY - 1, fl - 16, PB + 3), (fr_ - 1, AY - 1, fr_ + 16, PB + 3),
                               (el + 1, WT + 3, el - 7, BW + 2), (er - 1, WT + 3, er + 7, BW + 2)):
        rope_line(sp.over, ax_, ay_, gx, gy)
        peg(art, gx, gy + 1)

    # ----- ridge poles, finials, pennants
    for px_ in (rl, rr):
        for y in range(RY - 13, RY + 1):
            art.set(px_, y, tone(WOOD, 4))
            art.set(px_ + 1, y, tone(WOOD, 1))
        ell(art, px_ + 1, RY - 15, 2.5, 2.5, tone(GOLD, 2))
        art.set(px_, RY - 17, tone(GOLD, 4))
        art.set(px_ - 1, RY - 16, tone(GOLD, 4))
        art.set(px_, RY - 16, tone(GOLD, 3))
        art.set(px_ + 2, RY - 14, tone(GOLD, 0))
        ln = 14
        for i in range(ln):
            wob = (0, 0, 1, 1, 1, 0, 0, -1, -1, 0, 0, 1, 1, 1)[i]
            for j in range(7):
                if i >= ln - 4 and abs(j - 3) <= (i - (ln - 5)) - 1:
                    continue                                   # swallow tail
                k = 4 if j <= 1 else (3 if j < 5 else 2)
                if i in (4, 5, 10):
                    k -= 1                                     # the cloth ripples
                art.set(px_ + 2 + i, RY - 13 + j + wob, tone(RED, k))
        art.set(px_ + 2, RY - 12, tone(GOLD, 3))

    grass_foot(art, wl + 2, cx - 48, BW + 1, seed, 0.2)
    grass_foot(art, cx + 48, wr - 3, BW + 1, seed + 1, 0.2)
    shadow_poly(sp.sh, [(wr - 1, BW - 30), (wr + 9, BW - 22), (wr + 9, BW + 6), (wl + 5, BW + 6), (wl + 5, BW), (wr - 1, BW)], 62)
    shadow_poly(sp.sh, [(fl + 3, BW), (fr_ + 5, BW), (fr_ + 9, PB + 4), (fl + 9, PB + 4)], 46)
    return sp.prop(name, footprint=(5, 4), light=(0, lights[0][1] - sp.ay, 3.5, '#ff9a2e'),
                   tags=('tent', 'pavilion', 'command', 'awning'))


# ----------------------------------------------------------------------------- lookout tower
def _thatch(x, y, seed, lit=0):
    """Thatch tone at a pixel: layers of straw, each ending in a ragged, shaded fringe."""
    row_h = 7
    jag = int(vnoise(x, 0, 4, seed) * 3.99)
    r = (y + jag) // row_h
    ry = (y + jag) % row_h
    k = 3 + lit
    if ry == 0:
        k -= 2                                  # shade under the layer above
    elif ry == 1:
        k -= 1
    elif ry >= row_h - 2:
        k += 1                                  # sun-bleached straw ends
    s = h2(x, r, seed + 1)
    if s < 0.16 and ry > 1:
        k -= 1                                  # single dark straws
    elif s > 0.88 and 1 < ry < row_h - 2:
        k += 1
    return tone(THATCH, k)


def _shield(art, x, y):
    """Small heater shield, red with the bone chevron and an iron rim (11 x 13)."""
    rows = [11, 11, 11, 11, 11, 11, 11, 11, 9, 9, 7, 5, 3]
    for j, wdt in enumerate(rows):
        off = (11 - wdt) // 2
        for i in range(wdt):
            xx = off + i
            edge = i == 0 or i == wdt - 1 or j == 0 or (j + 1 < len(rows) and (xx < (11 - rows[j + 1]) // 2 or xx >= 11 - (11 - rows[j + 1]) // 2)) or j == len(rows) - 1
            if edge:
                c = tone(IRON, 4 if (xx < 5 and j < 9) else 2)
            else:
                c = tone(RED, 4 if xx < 5 else 3)
            art.set(x + xx, y + j, c)
    for xx in range(2, 9):
        d = abs(xx - 5)
        for th in range(2):
            art.set(x + xx, y + 3 + d + th, tone(BONE, 4 if xx < 5 else 3))
    art.set(x + 2, y + 2, tone(RED, 5))


def watchtower(name='watchtower', seed=6):
    """Lookout: four timber legs with braces and a ladder, a planked platform with parapet, shield and a hanging
    lantern, thatched roof with a pennant."""
    sp = Sprite(108, 204, 54, 186)
    art = sp.art
    cx, B = 54, 186
    PL = B - 106                   # underside of the platform
    lx0, lx1 = cx - 30, cx + 25    # front legs (6 wide)
    DARK = WOOD_GREY

    # ----- back legs and the big cross brace behind (all in shade)
    for bx in (cx - 25, cx + 21):
        post_v(art, bx, PL, B - 20, 5, DARK, seed=seed + bx, base=1)
    limb(art, cx - 22, B - 26, cx + 22, PL + 14, 3, 3, tone(DARK, 1))
    limb(art, cx + 22, B - 26, cx - 22, PL + 14, 3, 3, tone(DARK, 1))
    for i in range(-22, 23):                                   # lit upper edge of the back braces
        t = (i + 22) / 44.0
        y1 = B - 26 + (PL + 14 - (B - 26)) * t
        art.set(cx + i, int(round(y1)) - 1, tone(DARK, 2))
    beam_h(art, cx - 24, B - 62, 49, 4, DARK, seed=seed + 1, base=1, ends=False)

    # ----- front legs, ties, knee braces
    for fx in (lx0, lx1):
        post_v(art, fx, PL, B, 6, WOOD, seed=seed + fx, base=3)
        for xx in range(-1, 7):                                # stone footing
            art.set(fx + xx, B, tone(STONE, 1))
            art.set(fx + xx, B - 1, tone(STONE, 3 if xx < 4 else 2))
            art.set(fx + xx, B - 2, tone(STONE, 4 if xx < 4 else 2))
    beam_h(art, lx0, B - 44, lx1 + 6 - lx0, 5, WOOD, seed=seed + 2, base=3)
    beam_h(art, lx0, PL + 30, lx1 + 6 - lx0, 4, WOOD, seed=seed + 3, base=3)
    for sx, d in ((lx0 + 6, 1), (lx1 - 1, -1)):
        for i in range(14):
            x = sx + d * i
            for th in range(4):
                art.set(x, PL + 15 - i + th, tone(WOOD, (4 if d == 1 else 3) - (th >= 2) - (th == 3)))
    # iron straps where ties meet the legs
    for fx in (lx0, lx1):
        iron_band(art, fx, B - 43, 6, 3)
        iron_band(art, fx, PL + 31, 6, 2)

    # ----- ladder (pale, so it stands out against the dark braces)
    rl_, rr_ = cx - 7, cx + 6
    for y in range(PL + 2, B):
        art.set(rl_, y, tone(CUT, 2))
        art.set(rl_ + 1, y, tone(CUT, 0))
        art.set(rr_, y, tone(CUT, 2))
        art.set(rr_ + 1, y, tone(CUT, 0))
    for y in range(B - 5, PL + 2, -7):
        for x in range(rl_ + 2, rr_):
            art.set(x, y, tone(CUT, 3))
            art.set(x, y + 1, tone(CUT, 0))
    art.set(rl_, B, tone(WOOD, 0))
    art.set(rr_, B, tone(WOOD, 0))

    # ----- platform: joist ends, edge beam, parapet
    px0, pw = cx - 38, 76
    for x in range(px0 + 5, px0 + pw - 4, 11):
        rect(art, x, PL + 1, 4, 3, tone(WOOD, 1))
        art.set(x, PL + 1, tone(CUT, 1))
        art.set(x + 1, PL + 1, tone(CUT, 1))
        art.set(x, PL + 2, tone(CUT, 0))
    beam_h(art, px0, PL - 4, pw, 5, WOOD, seed=seed + 4, base=3)
    PT = PL - 23                   # top of the parapet
    planks_v(art, px0, PT + 2, pw, PL - 4 - PT - 2, WOOD_RED, seed=seed + 5, base=3, pw=7)
    for x in range(px0, px0 + pw):
        c = art.get(x, PL - 5)
        art.set(x, PL - 5, shade(c, 0.78))
    beam_h(art, px0 - 1, PT, pw + 2, 3, WOOD, seed=seed + 6, base=4)
    # nails
    for x in range(px0 + 3, px0 + pw, 7):
        art.set(x, PT + 5, tone(IRON, 1))
        art.set(x, PL - 8, tone(IRON, 1))
    _shield(art, cx - 5, PT + 5)

    # ----- the open lookout under the roof: dark inside, back rail, corner posts, lantern
    IT = PT - 22                   # eave row
    for y in range(IT, PT):
        for x in range(px0 + 1, px0 + pw - 1):
            k = 0
            if y > PT - 10:
                k = 1 if (x - px0) % 7 else 0                  # the back parapet, seen over the front one
            if y == PT - 10:
                k = 2
            art.set(x, y, tone(DARK, k))
    for fx in (px0 + 1, px0 + pw - 5):
        post_v(art, fx, IT, PT - 1, 4, WOOD, seed=seed + 7 + fx, base=3)
    for fx in (px0 + 12, px0 + pw - 15):                       # back posts
        post_v(art, fx, IT, PT - 10, 3, DARK, seed=seed + 8, base=2)
    lxn, lyn = cx + 9, IT + 5
    art.set(lxn + 1, lyn - 2, tone(IRON, 3))
    art.set(lxn + 1, lyn - 1, tone(IRON, 3))
    for xx in range(-1, 4):
        art.set(lxn + xx, lyn, tone(IRON, 4 if xx < 2 else 2))
        art.set(lxn + xx, lyn + 6, tone(IRON, 3 if xx < 2 else 1))
    for yy in range(1, 6):
        art.set(lxn - 1, lyn + yy, tone(IRON, 2))
        art.set(lxn, lyn + yy, tone(EMBER, 5 if yy < 4 else 4))
        art.set(lxn + 1, lyn + yy, tone(EMBER, 6 if yy in (2, 3, 4) else 5))
        art.set(lxn + 2, lyn + yy, tone(EMBER, 4 if yy < 4 else 3))
        art.set(lxn + 3, lyn + yy, tone(IRON, 1))
    # warm light on the dark timber round the lantern
    for y in range(IT, PT):
        for x in range(px0 + 5, px0 + pw - 5):
            d = math.hypot(x - lxn - 1, (y - lyn - 3) * 1.3)
            c = art.get(x, y)
            if c[:3] in (tone(DARK, 0)[:3], tone(DARK, 1)[:3], tone(DARK, 2)[:3]) and d < 15:
                art.set(x, y, mix(c, tone(EMBER, 3), 0.42 if d < 6 else (0.26 if d < 10 else 0.12)))

    # ----- thatched roof
    E = IT                          # eave row
    A = (cx, E - 34)                # apex
    e0, e1 = px0 - 6, px0 + pw + 5
    side = 9                        # the side faces show as slivers this tall at the eave ends
    for y in range(A[1], E + 3):
        for x in range(e0, e1 + 1):
            # front face
            t = (y - A[1]) / float(E - A[1])
            hw = (e1 - e0) / 2.0 * t
            in_front = t <= 1.0 and abs(x + 0.5 - cx) <= hw
            if in_front:
                art.set(x, y, _thatch(x, y, seed, 0 if x < cx + 12 else -1))
                continue
            # side slivers
            if x < cx:
                yt = A[1] + (E - side - A[1]) * (cx - x) / float(cx - e0)
                if yt <= y <= E and t <= 1.0:
                    art.set(x, y, _thatch(x * 3, y * 2, seed + 4, 1))
            else:
                yt = A[1] + (E - side - A[1]) * (x - cx) / float(e1 - cx)
                if yt <= y <= E and t <= 1.0:
                    art.set(x, y, _thatch(x * 3, y * 2, seed + 5, -2))
            # ragged fringe hanging below the eave
            if y > E and h2(x, 1, seed + 6) < (0.75 if y == E + 1 else 0.35):
                art.set(x, y, tone(THATCH, 1 if x < cx + 12 else 0))
    # ridge cap, pole, pennant
    rect(art, cx - 3, A[1] - 1, 6, 4, tone(WOOD, 3))
    for x in range(cx - 3, cx + 3):
        art.set(x, A[1] - 1, tone(WOOD, 5))
        art.set(x, A[1] + 2, tone(WOOD, 1))
    for y in range(A[1] - 15, A[1] - 1):
        art.set(cx - 1, y, tone(WOOD, 4))
        art.set(cx, y, tone(WOOD, 1))
    for i in range(13):
        wob = (0, 0, 1, 1, 1, 0, 0, -1, -1, 0, 0, 1, 1)[i]
        for j in range(6):
            if i >= 9 and abs(j - 2.5) <= (i - 9) * 0.8:
                continue
            k = 4 if j <= 1 else (3 if j < 4 else 2)
            if i in (4, 9):
                k -= 1
            art.set(cx + 1 + i, A[1] - 14 + j + wob, tone(RED, k))
    # the eave shades the lookout
    for x in range(px0 + 1, px0 + pw - 1):
        for y in (E + 1, E + 2, E + 3):
            c = art.get(x, y)
            if c[3] and c[:3] not in (tone(THATCH, 1)[:3], tone(THATCH, 0)[:3]):
                art.set(x, y, shade(c, 0.7))

    grass_foot(art, lx0 - 1, lx0 + 6, B + 1, seed, 0.4)
    grass_foot(art, lx1 - 1, lx1 + 6, B + 1, seed + 1, 0.4)
    shadow_ell(sp.sh, cx + 9, B - 8, 40, 13, 58)
    return sp.prop(name, footprint=(2, 1), light=(lxn + 1 - sp.ax, lyn + 3 - sp.ay, 3.0, '#ff9a2e'),
                   tags=('tower', 'lookout'))


# ----------------------------------------------------------------------------- forge shed
LEATHER = [col(c) for c in ('#2e1d1b', '#48291f', '#673c29', '#885336', '#a56e48')]


def _stone_blocks(art, x, y, w, h, seed, base=3, bh=7, bw=10, clip=None, lit_left=2, dark_right=3):
    """A face of coursed stone blocks with mortar joints."""
    for yy in range(h):
        r = yy // bh
        ry = yy % bh
        off = (r % 2) * (bw // 2) + int(h2(r, 0, seed) * 3)
        for xx in range(w):
            if clip and not clip(x + xx, y + yy):
                continue
            n = (xx + off) // bw
            rx = (xx + off) % bw
            k = base + (1 if h2(n, r, seed) > 0.72 else (-1 if h2(n, r, seed) < 0.22 else 0))
            if ry == bh - 1 or rx == bw - 1:
                k = base - 2                                   # mortar joint
            elif ry == 0 or rx == 0:
                k += 1
            elif h2(x + xx, y + yy, seed + 3) < 0.06:
                k -= 1
            if xx < lit_left:
                k += 1
            if xx >= w - dark_right:
                k -= 1
            art.set(x + xx, y + yy, tone(STONE, k))


def _coals(art, cx, cy, rx, ry, seed, phase=0):
    """Bed of coals: dark lumps at the rim, glowing heart."""
    for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
            d = ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2
            if d > 1.0:
                continue
            hsh = h2(x, y, seed + phase * 7)
            hs0 = h2(x, y, seed)
            if d > 0.78:
                k = 0 if hs0 < 0.6 else 1
            elif d > 0.45:
                k = 2 if hsh < 0.4 else (3 if hsh < 0.8 else 1)
            elif d > 0.16:
                k = 4 if hsh < 0.55 else (3 if hsh < 0.85 else 5)
            else:
                k = 5 if hsh < 0.5 else 6
            art.set(x, y, tone(EMBER, k))


def _forge(sp, cx, B, seed, roof=True, furnace=True, bellows=True, floor=True, phase=0):
    art = sp.art
    x0, x1 = cx - 64, cx + 63          # the shed covers 4 tiles
    EV = B - 64                        # front eave row
    FX = cx - 42                       # furnace centre x
    FB = B - 20                        # furnace foot

    if floor:
        shadow_poly(sp.sh, [(x0 + 3, EV + 4), (x1 + 5, EV + 4), (x1 + 8, B + 5), (x0 + 6, B + 5)], 44)

    if roof:
        # what shows of the back of the shed below the eave: back posts and a rail
        for bx in (x0 + 6, x1 - 10):
            post_v(art, bx, EV + 1, EV + 9, 5, WOOD_GREY, seed=seed + bx, base=1)
        beam_h(art, x0 + 11, EV + 2, x1 - x0 - 21, 3, WOOD_GREY, seed=seed + 1, base=1, ends=False)

    if furnace:
        fw = 42
        fx0 = FX - fw // 2
        # hood and back of the hearth (disappears up behind the roof)
        _stone_blocks(art, fx0 + 3, EV - 2, fw - 6, FB - 38 - (EV - 2), seed + 2, base=2, bh=6, bw=9)
        # hearth table, top face (seen from above)
        top_y, top_h = FB - 38, 12
        for yy in range(top_h):
            for xx in range(fw):
                k = 4 + (1 if h2((xx + yy) // 7, yy // 6, seed + 3) > 0.7 else 0)
                if yy == 0:
                    k = 3
                if xx == 0:
                    k = 5
                if xx >= fw - 2:
                    k = 3
                if yy == top_h - 1:
                    k = 5                                      # lit front lip
                art.set(fx0 + xx, top_y + yy, tone(STONE, k))
        # slab joints on the top face
        for xx in (fw // 3, 2 * fw // 3):
            for yy in range(1, top_h - 1):
                art.set(fx0 + xx - yy // 5, top_y + yy, tone(STONE, 2))
        _coals(art, FX, top_y + 5.5, 14, 4.6, seed + 4, phase)
        # front face with the ash arch
        _stone_blocks(art, fx0, FB - 26, fw, 27, seed + 5, base=3, bh=7, bw=11)
        aw, ah = 8, 15
        for yy in range(ah):
            t = yy / float(ah - 1)
            half = aw if t > 0.45 else int(round(aw * math.sqrt(max(0.0, 1 - ((0.45 - t) / 0.45) ** 2))))
            for xx in range(FX - half, FX + half):
                art.set(xx, FB - ah + yy + 1, tone(EMBER, 0) if yy > 3 else col('#1c1216'))
            # arch stones
            art.set(FX - half - 1, FB - ah + yy + 1, tone(STONE, 4))
            art.set(FX + half, FB - ah + yy + 1, tone(STONE, 1))
        for xx in range(FX - 5, FX + 5):
            art.set(xx, FB - ah, tone(STONE, 4))
        # embers and ash in the arch
        for xx in range(FX - 6, FX + 6):
            hs = h2(xx, phase, seed + 6)
            art.set(xx, FB, tone(EMBER, 1 if hs < 0.4 else 0))
            art.set(xx, FB - 1, tone(EMBER, 3 if hs < 0.3 else (2 if hs < 0.7 else 4)))
            if abs(xx - FX) < 4:
                art.set(xx, FB - 2, tone(EMBER, 2 if hs < 0.5 else 3))
        for xx in range(FX - 2, FX + 2):
            art.set(xx, FB - 3, tone(EMBER, 1))
        # soot above the arch, warm light on the stone round the coals
        for yy in range(FB - 25, FB - ah - 1):
            for xx in range(FX - 7, FX + 7):
                if h2(xx, yy, seed + 7) < 0.5 - abs(xx - FX) * 0.05:
                    c = art.get(xx, yy)
                    art.set(xx, yy, shade(c, 0.78))
        for yy in range(EV - 2, top_y + top_h):
            for xx in range(fx0, fx0 + fw):
                c = art.get(xx, yy)
                if not c[3] or c[0] > c[2] + 60:
                    continue
                d = math.hypot((xx - FX) / 1.6, yy - (top_y + 5))
                if d < 14:
                    art.set(xx, yy, mix(c, tone(EMBER, 3), 0.50 if d < 8 else (0.32 if d < 11 else 0.16)))
        # an iron poker lying across the hearth
        for i in range(13):
            art.set(fx0 + fw - 4 - i, top_y + 9 - i // 4, tone(IRON, 3 if i < 10 else 2))
        art.set(fx0 + fw - 3, top_y + 9, tone(WOOD, 4))
        art.set(fx0 + fw - 2, top_y + 9, tone(WOOD, 3))
        art.set(fx0 + fw - 17, top_y + 6, tone(EMBER, 4))
        shadow_poly(sp.sh, [(fx0 + fw, FB - 10), (fx0 + fw + 6, FB - 6), (fx0 + fw + 6, FB + 4), (fx0 + 4, FB + 4), (fx0 + 4, FB)], 54)

    if bellows:
        bx, by = cx - 16, B - 22       # left end of the bellows frame / its foot
        # frame: two trestle legs and a rail
        for lx in (bx + 8, bx + 27):
            post_v(art, lx, by - 13, by, 3, WOOD, seed=seed + lx, base=3)
        beam_h(art, bx + 5, by - 15, 29, 3, WOOD, seed=seed + 8, base=3)
        # lower board (flat), upper board (raised at the back), leather wedge between them
        for xx in range(31):
            x = bx + 3 + xx
            lift = int(round(xx * 0.42))                       # upper board rises to the right
            y_low = by - 18
            y_up = y_low - 3 - lift
            for yy in range(y_up + 2, y_low):
                fold = (xx + (yy - y_up)) % 4
                k = 2 + (1 if fold == 0 else (-1 if fold == 2 else 0))
                if yy - y_up < 4:
                    k -= 1
                art.set(x, yy, tone(LEATHER, k))
            for t in range(3):
                art.set(x, y_low + t, tone(WOOD_RED, 4 - t - (t == 2)))
                art.set(x, y_up + t - 1, tone(WOOD_RED, 5 - t - (t == 2)))
            if xx % 5 == 2:                                    # brass studs
                art.set(x, y_low, tone(GOLD, 3))
                art.set(x, y_up, tone(GOLD, 4))
        # nozzle into the furnace
        for xx in range(11):
            x = bx + 2 - xx
            art.set(x, by - 18, tone(IRON, 4 if xx < 8 else 3))
            art.set(x, by - 17, tone(IRON, 2))
            art.set(x, by - 16, tone(IRON, 1))
        art.set(bx + 2, by - 19, tone(IRON, 3))
        art.set(bx + 3, by - 19, tone(IRON, 3))
        # lever handle and the chain that works it
        limb(art, bx + 32, by - 32, bx + 41, by - 37, 2.4, 2.0, tone(WOOD, 4))
        for i in range(10):
            art.set(bx + 33 + i, by - 31 - (i * 5) // 9, tone(WOOD, 1))
        for yy in range(EV + 1, by - 37):
            art.set(bx + 41, yy, tone(IRON, 3 if yy % 2 else 1))
        shadow_poly(sp.sh, [(bx + 8, by), (bx + 34, by), (bx + 40, by + 4), (bx + 12, by + 4)], 50)

    if roof:
        # ----- front posts with stone feet and knee braces
        for fx in (x0, x1 - 5):
            post_v(art, fx, EV, B, 6, WOOD, seed=seed + fx + 20, base=3)
            for xx in range(-1, 7):
                art.set(fx + xx, B, tone(STONE, 1))
                art.set(fx + xx, B - 1, tone(STONE, 3 if xx < 4 else 2))
                art.set(fx + xx, B - 2, tone(STONE, 4 if xx < 4 else 2))
                art.set(fx + xx, B - 3, tone(STONE, 4 if xx < 4 else 3))
        for sx, d in ((x0 + 6, 1), (x1 - 6, -1)):
            for i in range(13):
                x = sx + d * i
                for th in range(4):
                    art.set(x, EV + 15 - i + th, tone(WOOD, (4 if d == 1 else 3) - (th >= 2) - (th == 3)))
        # ----- tools hanging from the eave beam
        tx = cx + 22
        for yy in range(EV + 3, EV + 13):                      # tongs
            art.set(tx, yy, tone(IRON, 3))
            art.set(tx + 2 + (1 if yy > EV + 8 else 0), yy, tone(IRON, 2))
        art.set(tx + 1, EV + 6, tone(IRON, 4))
        art.set(tx + 1, EV + 13, tone(IRON, 2))
        hx = cx + 33                                           # horseshoe
        for dx, dy in ((0, 0), (1, -1), (2, -1), (3, -1), (4, 0), (0, 1), (4, 1), (0, 2), (4, 2), (0, 3), (4, 3), (1, 4), (3, 4)):
            art.set(hx + dx, EV + 5 + dy, tone(IRON, 4 if dx < 2 else 2))
        mx = cx + 45                                           # hammer
        for yy in range(EV + 3, EV + 12):
            art.set(mx, yy, tone(WOOD, 4))
        rect(art, mx - 2, EV + 11, 5, 3, tone(IRON, 2))
        art.set(mx - 2, EV + 11, tone(IRON, 4))
        art.set(mx - 1, EV + 11, tone(IRON, 4))
        art.set(mx + 2, EV + 13, tone(IRON, 0))
        # ----- eave beam
        beam_h(art, x0 - 3, EV - 3, x1 - x0 + 7, 6, WOOD, seed=seed + 9, base=3)
        for fx in (x0, x1 - 5):
            iron_band(art, fx, EV - 2, 6, 3)

        # ----- roof: front plane (towards us) and the narrow back plane beyond the ridge
        RG = EV - 47                   # ridge row
        BK = RG - 11                   # far eave
        rx0, rx1 = x0 - 6, x1 + 6
        f_sh = shingles(art, rx0, RG + 2, rx1 - rx0 + 1, EV - 4 - RG, WOOD_GREY, seed=seed + 10, row_h=6, tile_w=8, lit=0)
        b_sh = shingles(art, rx0, BK, rx1 - rx0 + 1, 10, WOOD_GREY, seed=seed + 11, row_h=4, tile_w=8, lit=1)
        for y in range(RG + 2, EV - 2):
            for x in range(rx0, rx1 + 1):
                c = f_sh(x, y)
                # a damp darker patch, a few newer pale shingles, moss tufts along the courses at the shady end
                if vnoise(x, y, 18, seed + 13) > 0.68:
                    c = shade(c, 0.86)
                if y < RG + 8:
                    c = shade(c, 1.10)                         # the top course catches the light
                if x > cx + 14 and y > EV - 26:
                    m = vnoise(x, y, 6, seed + 12)
                    if m > 0.60 and (y - RG - 2) % 6 in (0, 1, 5):
                        c = tone(LEAF, 3 if (m > 0.72 and (y - RG - 2) % 6 == 5) else (2 if (y - RG - 2) % 6 != 1 else 1))
                if x == rx0:
                    c = tone(WOOD, 4)
                elif x == rx1:
                    c = tone(WOOD, 0)
                art.set(x, y, c)
        for y in range(BK, RG - 1):
            for x in range(rx0 + 2, rx1 - 1):
                art.set(x, y, b_sh(x, y))
        # ragged lower edge of the shingles over the eave beam
        for x in range(rx0, rx1 + 1):
            if ((x - rx0) // 8) % 2 == 0 or h2(x // 8, 0, seed) < 0.3:
                art.set(x, EV - 2, tone(WOOD_GREY, 2 if (x - rx0) % 8 != 7 else 0))
            c = art.get(x, EV - 1)
            if c[3]:
                art.set(x, EV - 1, shade(c, 0.7))              # shadow of the roof edge on the beam
        # ridge cap
        for x in range(rx0 + 1, rx1):
            art.set(x, RG - 1, tone(WOOD, 5 if x % 13 else 4))
            art.set(x, RG, tone(WOOD, 4 if x % 13 else 2))
            art.set(x, RG + 1, tone(WOOD, 3 if x % 13 else 2))
            art.set(x, RG + 2, tone(WOOD, 1))

        # ----- chimney rising through the roof
        cw = 18
        cx0 = FX - cw // 2
        CT = B - 160                   # top of the chimney
        base_y = RG + 18               # where it leaves the roof (front)
        # its shadow on the roof first
        for y in range(RG - 2, base_y + 12):
            for x in range(cx0 + cw, cx0 + cw + 14):
                if (x - (cx0 + cw)) < (y - (RG - 8)) * 0.9 and (x - (cx0 + cw)) > (y - base_y - 2) * 0.9:
                    c = art.get(x, y)
                    if c[3]:
                        art.set(x, y, shade(c, 0.72))
        _stone_blocks(art, cx0, CT + 4, cw, base_y - CT - 4, seed + 14, base=3, bh=6, bw=9, lit_left=3, dark_right=4)
        # flashing: a lead apron where stone meets shingles
        for x in range(cx0 - 1, cx0 + cw + 1):
            art.set(x, base_y, tone(IRON, 3 if x < cx0 + 11 else 2))
            art.set(x, base_y + 1, tone(IRON, 1))
        # cap and soot-black mouth, seen from above
        for x in range(cx0 - 2, cx0 + cw + 2):
            art.set(x, CT + 4, tone(STONE, 2))
            art.set(x, CT + 3, tone(STONE, 4 if x < cx0 + 12 else 3))
            art.set(x, CT + 2, tone(STONE, 5 if x < cx0 + 12 else 3))
        for x in range(cx0 - 1, cx0 + cw + 1):
            art.set(x, CT + 1, tone(STONE, 4))
            art.set(x, CT, tone(STONE, 3))
        ell(art, FX, CT + 1.2, 6, 1.9, col('#17121a'))
        for x in range(FX - 4, FX + 4):
            if h2(x, phase, seed + 15) < 0.4:
                art.set(x, CT + 1, tone(EMBER, 1))
        for yy in range(CT + 5, CT + 14):                      # soot streaks
            for x in range(cx0 + 2, cx0 + cw - 2):
                if h2(x, yy // 3, seed + 16) < 0.5 - (yy - CT - 5) * 0.05:
                    c = art.get(x, yy)
                    art.set(x, yy, shade(c, 0.74))
        # smoke: three drifting puffs (not outlined)
        for i, (sx, sy, r) in enumerate(((FX + 2, CT - 5, 4.2), (FX + 7, CT - 13, 5.0), (FX + 5, CT - 22, 3.4))):
            dx = (phase * 2) % 5 - 2 if phase else 0
            ell(sp.over, sx + dx, sy - phase, r, r * 0.8, (196, 192, 200, 120 - i * 26))
            ell(sp.over, sx + dx - 1, sy - phase - 1, r * 0.55, r * 0.45, (226, 222, 226, 130 - i * 28))


def forge_shed(name='forge_shed', seed=8, part='all'):
    """Open forge: shingled roof on posts with tools hanging from the eave, a stone hearth with glowing coals,
    chimney through the roof, big bellows. part: 'all' | 'roof' | 'furnace' | 'bellows' (the three parts are
    also offered as separate props so that a smith can stand between them and still be sorted correctly)."""
    frames = []
    first = None
    for ph in range(3):
        sp = Sprite(176, 200, 88, 180)
        _forge(sp, 88, 180, seed, roof=part in ('all', 'roof'), furnace=part in ('all', 'furnace'),
               bellows=part in ('all', 'bellows'), floor=part in ('all', 'roof'), phase=ph)
        if ph == 0:
            first = sp
        else:
            frames.append(sp.flatten())
    sp = first
    FX, FB = 88 - 42, 180 - 20
    light = (FX - 88, (FB - 33) - 180, 4.0, '#ff9a2e')
    if part == 'all':
        return sp.prop(name, footprint=(4, 3), light=light, tags=('forge', 'work:forge', 'building'), frames=frames)
    if part == 'roof':
        return sp.prop(name, footprint=(0, 0), tags=('forge', 'roof', 'overhead', 'posts_at_corners'), frames=frames)
    if part == 'furnace':
        sp.ax, sp.ay = FX, FB
        return sp.prop(name, footprint=(2, 1), light=(0, -33, 4.0, '#ff9a2e'), tags=('forge', 'work:forge', 'fire'), frames=frames)
    sp.ax, sp.ay = 88 - 16 + 18, 180 - 22
    return sp.prop(name, footprint=(1, 1), tags=('forge', 'bellows'))


# ----------------------------------------------------------------------------- well
def well(name='well_stone', seed=7):
    """Round stone well with a windlass, bucket and a small shingled roof."""
    sp = Sprite(76, 100, 38, 86)
    art = sp.art
    cx, B = 38, 86
    rx, ry = 19, 7
    Bc = B - ry                    # centre of the ground ellipse
    wh = 15                        # wall height
    Tc = Bc - wh                   # centre of the rim ellipse

    # ----- drum of stones
    for x in range(cx - rx, cx + rx + 1):
        dx = x + 0.5 - cx
        s = math.sqrt(max(0.0, 1 - (dx / rx) ** 2))
        yb, yt = int(round(Bc + ry * s)), int(round(Tc + ry * s))
        u = dx / rx
        a = math.asin(max(-1, min(1, u)))
        for y in range(yt, yb + 1):
            r = (y - yt) // 5
            ang = a + (r % 2) * 0.19
            n = math.floor(ang / 0.38)
            fr = (ang / 0.38) % 1.0
            k = 3 + (1 if h2(n, r, seed) > 0.7 else (-1 if h2(n, r, seed) < 0.25 else 0))
            k += cyl((u + 1) / 2.0) if abs(u) < 0.98 else -1
            if (y - yt) % 5 == 4 or fr > 0.88:
                k -= 2
            elif (y - yt) % 5 == 0:
                k += 1
            if y >= yb - 1:
                k -= 1
            art.set(x, y, tone(STONE, k))
    # ----- rim (top face) and the dark shaft with a glint of water
    def rim(x, y):
        d_in = ((x + 0.5 - cx) / (rx - 5.0)) ** 2 + ((y + 0.5 - Tc) / (ry - 2.6)) ** 2
        if d_in <= 1.0:
            if y > Tc + 1 and abs(x - cx) < 6:
                return col('#3c5068') if (x + y) % 5 else col('#8fa3bf')
            return col('#161420') if y < Tc + 1 else col('#263447')
        a = math.atan2((y + 0.5 - Tc) / ry, (x + 0.5 - cx) / rx)
        seg = int((a + math.pi) / (math.pi / 7))
        fr = ((a + math.pi) / (math.pi / 7)) % 1.0
        k = 4 + (1 if h2(seg, 3, seed) > 0.6 else 0)
        if fr > 0.9:
            k = 2
        if x > cx + 8:
            k -= 1
        if d_in < 1.35 and y < Tc:
            k -= 1                                              # inner lip in shade
        return tone(STONE, k)

    ell(art, cx, Tc, rx, ry, rim)
    # moss on the shady side of the drum
    for x in range(cx + 6, cx + rx - 1):
        for y in range(B - 8, B):
            if art.get(x, y)[3] and vnoise(x, y, 5, seed + 2) > 0.62:
                art.set(x, y, tone(LEAF, 2 if h2(x, y, seed) < 0.6 else 3))

    # ----- posts, windlass, rope, bucket
    WY = Tc - 30                   # windlass row
    for px_ in (cx - rx - 1, cx + rx - 3):
        post_v(art, px_, WY - 10, Tc + 3, 4, WOOD, seed=seed + px_, base=3)
    for x in range(cx - rx + 3, cx + rx - 3):
        art.set(x, WY - 1, tone(WOOD, 5 if x % 6 else 4))
        art.set(x, WY, tone(WOOD, 3))
        art.set(x, WY + 1, tone(WOOD, 2))
        art.set(x, WY + 2, tone(WOOD, 0))
    for x in range(cx - 5, cx + 5):                             # rope coiled on the windlass
        for j in range(4):
            art.set(x, WY - 1 + j, tone(ROPE, (3 if j == 0 else (2 if j < 3 else 0)) - (1 if x % 2 else 0)))
    # crank
    kx = cx + rx + 1
    for i in range(4):
        art.set(kx + i, WY, tone(IRON, 3))
        art.set(kx + i, WY + 1, tone(IRON, 1))
    for i in range(6):
        art.set(kx + 3, WY + i, tone(IRON, 3))
        art.set(kx + 4, WY + i, tone(IRON, 1))
    art.set(kx + 5, WY + 5, tone(WOOD, 4))
    art.set(kx + 6, WY + 5, tone(WOOD, 3))
    art.set(kx + 5, WY + 6, tone(WOOD, 1))
    # rope down to the bucket
    for y in range(WY + 3, Tc - 12):
        art.set(cx + 1, y, tone(ROPE, 2 if y % 3 else 0))
    bx, by = cx - 3, Tc - 12
    for j in range(9):
        wdt = 9 if j < 7 else 8
        for i in range(wdt):
            k = 3 + cyl((i + 0.5) / wdt)
            if j in (1, 6):
                art.set(bx + i + (j >= 7), by + j, tone(IRON, 2 + (1 if i < 4 else 0)))
            else:
                if i % 3 == 2:
                    k -= 1
                art.set(bx + i + (j >= 7), by + j, tone(WOOD_RED, k))
    for i in range(1, 8):
        art.set(bx + i, by, tone(WOOD_RED, 1))                  # dark mouth of the bucket
    art.set(bx, by - 1, tone(IRON, 3))
    art.set(bx + 8, by - 1, tone(IRON, 2))
    art.set(bx + 1, by - 2, tone(IRON, 3))
    art.set(bx + 7, by - 2, tone(IRON, 2))
    for i in range(2, 7):
        art.set(bx + i, by - 3, tone(IRON, 3 if i < 5 else 2))

    # ----- little roof
    EV, RG = WY - 9, WY - 25
    r0, r1 = cx - rx - 7, cx + rx + 6
    f_sh = shingles(art, r0, RG + 1, r1 - r0 + 1, EV - RG, WOOD_RED, seed=seed + 3, row_h=5, tile_w=7, lit=0)
    b_sh = shingles(art, r0, RG - 5, r1 - r0 + 1, 5, WOOD_RED, seed=seed + 4, row_h=3, tile_w=7, lit=1)
    for y in range(RG + 1, EV + 1):
        ins = int(round((EV - y) * 0.12))
        for x in range(r0 + ins, r1 - ins + 1):
            c = f_sh(x, y)
            if x == r0 + ins:
                c = tone(WOOD, 5)
            elif x == r1 - ins:
                c = tone(WOOD, 0)
            art.set(x, y, c)
    for y in range(RG - 5, RG):
        ins = int(round((EV - RG) * 0.12)) + (RG - y) // 2
        for x in range(r0 + ins, r1 - ins + 1):
            art.set(x, y, b_sh(x, y))
    for x in range(r0 + 2, r1 - 1):
        art.set(x, RG - 1, tone(WOOD, 5 if x % 9 else 3))
        art.set(x, RG, tone(WOOD, 3 if x % 9 else 2))
        art.set(x, RG + 1, tone(WOOD, 1))
    for x in range(r0, r1 + 1):
        c = art.get(x, EV)
        art.set(x, EV, shade(c, 0.75))
    # the roof shades the top of the posts
    for px_ in (cx - rx - 1, cx + rx - 3):
        for y in range(EV + 1, EV + 4):
            for xx in range(4):
                c = art.get(px_ + xx, y)
                if c[3]:
                    art.set(px_ + xx, y, shade(c, 0.72))

    grass_foot(art, cx - 16, cx + 14, B + 1, seed, 0.3)
    shadow_ell(sp.sh, cx + 6, Bc + 3, rx + 3, ry + 2, 60)
    return sp.prop(name, footprint=(2, 1), tags=('well', 'water'))
