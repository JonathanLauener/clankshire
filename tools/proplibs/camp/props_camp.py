"""props_camp: camp life (fire, cooking, seats, tables, bedroll, laundry, signs, fences)."""
import math

from props_kit import (Cv, make, R, rnd, cyl, cyl_tone, hoop, ring, wood_h, wood_v, dots, art, rope_line, flame,
                       sparks, WOOD, WOOD_D, WOOD_L, BARK, IRON, STEEL, STONE, CANVAS, STRAW, ROPE, WATER, BRASS,
                       RED, BONE, LEATHER, BLUE, GREEN, PARCH, FIRE, COAL, ASH, Img, col, mix, CLEAR)
from props_store import _mug


# ----------------------------------------------------------------------------- stones / stump helpers
def _stone(L, cx, cy, w, h, ramp=STONE, k=0):
    """Small rounded field stone, lit top-left."""
    L.ellipse(cx, cy, w / 2, h / 2, R(ramp, 2 + k))
    L.ellipse(cx - 0.6, cy - 0.6, w / 2 - 0.7, h / 2 - 0.7, R(ramp, 3 + k))
    if w >= 5:
        L.ellipse(cx - w * 0.14, cy - h * 0.2, w * 0.24, h * 0.2, R(ramp, 4 + k))
    L.set(int(cx - w * 0.2), int(cy - h * 0.3), R(ramp, 5 if k >= 0 else 4))


def _stump(L, cx, gy, r=9.0, h=9, ry=4.0, flare=1.2, roots=True):
    """Tree stump with a ringed top; base on row gy. Returns the centre row of the top ellipse."""
    cy1 = gy - ry + 0.5
    cy0 = cy1 - h
    rx = lambda t: r + flare * t * t  # noqa: E731
    cyl(L, cx, cy0, cy1, ry, rx, BARK)
    rr = rnd(int(cx * 13 + gy))
    for _ in range(int(r * h / 7)):                              # bark furrows
        x = int(cx - r + 1 + rr.random() * (2 * r - 2))
        y = int(cy0 + 2 + rr.random() * (h - 2))
        c0 = L.get(x, y)
        if c0[3]:
            u = (x + 0.5 - cx) / r
            L.vline(x, y, rr.randint(2, 3), R(BARK, max(0, cyl_tone(u) - 1)))
    for _ in range(int(r * h / 12)):
        x = int(cx - r + 1 + rr.random() * (r))
        y = int(cy0 + 2 + rr.random() * (h - 1))
        if L.get(x, y)[3]:
            L.vline(x, y, 2, R(BARK, 5))
    if roots:
        for dx, w in ((-r - 0.5, 3), (r - 1.5, 3), (-2, 4)):
            x = int(cx + dx)
            L.rect(x, gy - 1, w, 2, R(BARK, 2))
            L.hline(x, gy - 2, w - 1, R(BARK, 3))
    # top
    L.ellipse(cx, cy0, r, ry, R(BARK, 3))
    L.ellipse(cx, cy0, r - 1.0, ry - 0.7, R(WOOD_L, 3))
    L.ellipse(cx + 0.6, cy0 + 0.5, r - 2.2, ry - 1.3, R(WOOD_L, 2))
    L.ellipse(cx + 0.3, cy0 + 0.3, r - 3.2, ry - 1.9, R(WOOD_L, 3))
    if r >= 8:
        L.ellipse(cx + 0.5, cy0 + 0.5, r - 5.2, ry - 2.6, R(WOOD_L, 2))
        L.ellipse(cx + 0.3, cy0 + 0.3, r - 6.2, max(0.6, ry - 3.2), R(WOOD_L, 3))
    L.set(int(cx), int(cy0), R(WOOD_L, 1))
    # crack and light
    L.set(int(cx + 2), int(cy0 + 1), R(WOOD_L, 1))
    L.set(int(cx + 3), int(cy0 + 1), R(WOOD_L, 1))
    L.set(int(cx + 4), int(cy0 + 2), R(WOOD_L, 1))
    for x in range(int(cx - r + 2), int(cx - 1)):
        u = (x + 0.5 - cx) / (r - 1)
        y = math.ceil(cy0 - (ry - 0.7) * math.sqrt(max(0, 1 - u * u)) - 0.5)
        L.set(x, y, R(WOOD_L, 5))
    return cy0


# ----------------------------------------------------------------------------- campfire
_FIRE_FRAMES = [
    [(0, 14, 23, -3.0), (-5, 8, 13, -1.5), (5, 8, 15, 3.0)],
    [(0, 14, 25, 1.5), (-5, 8, 15, -3.0), (5, 7, 11, 1.0)],
    [(0, 14, 22, 3.0), (-4, 8, 16, 1.5), (6, 8, 12, 3.0)],
    [(0, 14, 24, -1.0), (-6, 7, 11, -2.5), (4, 8, 16, -1.5)],
]
_FIRE_SPARKS = [
    [(-3, -31), (6, -25), (1, -36)],
    [(-6, -27), (3, -34), (8, -21)],
    [(-1, -35), (7, -29), (-7, -23)],
    [(2, -31), (-5, -35), (9, -26)],
]


def _burn_log(L, x0, y0, x1, y1, seed=0):
    """Half-charred firewood log between two points (3px thick)."""
    n = max(abs(x1 - x0), abs(y1 - y0))
    for i in range(n + 1):
        t = i / n
        x = round(x0 + (x1 - x0) * t)
        y = round(y0 + (y1 - y0) * t)
        burnt = t > 0.55
        L.set(x, y - 1, R(COAL, 3) if burnt else R(BARK, 4))
        L.set(x, y, R(COAL, 2) if burnt else R(BARK, 3))
        L.set(x, y + 1, R(COAL, 1) if burnt else R(BARK, 2))
        if burnt and (i + seed) % 3 == 0:
            L.set(x, y, R(FIRE, 1 + (i % 2)))
    L.set(x0, y0, R(WOOD_L, 3))
    L.set(x0, y0 - 1, R(WOOD_L, 4))
    L.set(x0, y0 + 1, R(WOOD_L, 2))


def campfire():
    frames = []
    for f in range(4):
        c = Cv(96, 96, 48, 74)
        gx, gy = 48, 74
        cy = gy - 8
        c.shadow(gx + 2, cy + 2.5, 19.5, 9.5, 70)
        # scorched ash bed
        A = c.layer()
        A.ellipse(gx, cy, 13.0, 6.3, R(ASH, 0))
        A.ellipse(gx - 0.5, cy - 0.5, 10.0, 4.3, R(ASH, 1))
        dots(A, [(gx - 7, cy + 1), (gx + 5, cy + 2), (gx + 8, cy - 1), (gx - 2, cy + 3), (gx + 2, cy - 3)], R(ASH, 3))
        em = [(gx - 5, cy), (gx + 3, cy + 1), (gx - 1, cy - 2), (gx + 6, cy), (gx - 8, cy - 1), (gx + 1, cy + 3),
              (gx - 3, cy + 2), (gx + 8, cy + 1)]
        for i, (ex, ey) in enumerate(em):
            A.set(ex, ey, R(FIRE, (1, 3, 2, 4)[(i + f) % 4]))
        c.add(A, outline=False)
        # ring of stones: back half first
        ang = [(-162, 6, 5), (-136, 7, 5), (-111, 6, 4), (-88, 6, 5), (-64, 6, 4), (-40, 7, 5), (-15, 6, 5),
               (12, 7, 5), (37, 6, 5), (62, 7, 5), (88, 6, 5), (114, 7, 6), (140, 6, 5), (166, 7, 5)]

        def stones(front):
            for i, (a, w, h) in enumerate(ang):
                if (a > 0) != front:
                    continue
                S = c.layer()
                sx = gx + 15.0 * math.cos(math.radians(a))
                sy = cy + 7.6 * math.sin(math.radians(a))
                _stone(S, round(sx * 2) / 2, round(sy * 2) / 2, w, h, STONE, k=-1 if i % 3 == 0 else 0)
                c.add(S)
        stones(False)
        for (a, b, s) in (((gx - 12, cy + 2), (gx + 3, cy - 6), 0), ((gx + 12, cy + 1), (gx - 3, cy - 5), 1),
                          ((gx - 1, cy + 5), (gx + 1, cy - 5), 2)):
            Lg = c.layer()
            _burn_log(Lg, a[0], a[1], b[0], b[1], s)
            c.add(Lg)
        # flame (no dark outline: it glows)
        F = c.layer()
        flame(F, gx + 0.5, cy + 1, _FIRE_FRAMES[f])
        sparks(F, [(gx + dx, gy + dy) for dx, dy in _FIRE_SPARKS[f]])
        c.add(F, outline=False)
        stones(True)
        frames.append(c.done())
    return make('campfire', frames, (48, 74), light=(0, -14, 4.5, '#ff9a2e'), tags=('fire', 'rest', 'light'))


# ----------------------------------------------------------------------------- cooking tripod
def cooking_tripod_pot():
    c = Cv(88, 104, 44, 86)
    gx, gy = 44, 86
    ax, ay = gx, gy - 42                                         # where the poles cross
    c.shadow(gx + 3, gy - 4, 18, 6.5, 80)
    # back leg
    Bk = c.layer()
    Bk.line(ax, ay, gx + 3, gy - 12, R(WOOD_D, 2))
    Bk.line(ax + 1, ay, gx + 4, gy - 12, R(WOOD_D, 3))
    c.add(Bk)
    # ember bed with stones and two logs
    E = c.layer()
    E.ellipse(gx, gy - 4, 8.5, 3.5, R(ASH, 0))
    E.ellipse(gx, gy - 4.5, 6, 2.2, R(ASH, 1))
    dots(E, [(gx - 3, gy - 5), (gx + 2, gy - 4), (gx, gy - 6), (gx + 4, gy - 5)], R(FIRE, 2))
    dots(E, [(gx - 1, gy - 5), (gx + 3, gy - 6)], R(FIRE, 4))
    dots(E, [(gx - 5, gy - 4), (gx + 5, gy - 3)], R(FIRE, 1))
    c.add(E, outline=False)
    for sx, sy, w, h in ((gx - 9, gy - 4, 5, 4), (gx + 9, gy - 4, 5, 4), (gx - 5, gy - 1, 5, 4), (gx + 4, gy - 1, 6, 4)):
        S = c.layer()
        _stone(S, sx, sy, w, h)
        c.add(S)
    Fl = c.layer()
    flame(Fl, gx, gy - 4, [(0, 6, 7, 1), (-3, 4, 4, -1)])
    c.add(Fl, outline=False)
    # pot hanging on a chain
    P = c.layer()
    pcx, py0, py1 = gx, gy - 23.0, gy - 14.5
    rx = lambda t: 7.0 + 1.4 * math.sin(math.pi * min(1.0, t * 1.1)) - 2.6 * t * t  # noqa: E731
    cyl(P, pcx, py0, py1, 2.8, rx, IRON)
    P.ellipse(pcx, py0, 7.2, 2.9, R(IRON, 4))
    P.ellipse(pcx, py0 + 0.4, 5.8, 2.0, col('#3a2416'))
    P.ellipse(pcx, py0 + 0.6, 5.4, 1.6, col('#8e5a2c'))
    dots(P, [(pcx - 3, int(py0)), (pcx + 2, int(py0) + 1)], col('#c08a45'))
    dots(P, [(pcx, int(py0))], R(GREEN, 4))
    dots(P, [(pcx + 3, int(py0))], R(BONE, 4))
    for x in range(int(pcx - 7), int(pcx - 1)):
        u = (x + 0.5 - pcx) / 7.2
        P.set(x, math.ceil(py0 - 2.9 * math.sqrt(max(0, 1 - u * u)) - 0.5), R(IRON, 5))
    P.set(int(pcx - 5), int(py0 + 4), R(IRON, 5))
    P.set(int(pcx - 5), int(py0 + 5), R(IRON, 5))
    c.add(P)
    H = c.layer()                                                # bail and chain
    H.line(gx - 7, int(py0), gx, int(py0) - 8, R(IRON, 3))
    H.line(gx + 6, int(py0), gx, int(py0) - 8, R(IRON, 2))
    for i, y in enumerate(range(ay + 4, int(py0) - 8)):
        H.set(gx, y, R(IRON, 4 if i % 2 == 0 else 2))
    c.add(H, outline=False)
    # front legs
    for sgn, tone in ((-1, 4), (1, 3)):
        Lg = c.layer()
        fx = gx + sgn * 17
        Lg.line(ax - sgn * 2, ay - 5, fx, gy, R(WOOD_D, tone))
        Lg.line(ax - sgn * 2 + 1, ay - 5, fx + 1, gy, R(WOOD_D, tone - 1))
        c.add(Lg)
    # lashing
    Rp = c.layer()
    Rp.rect(ax - 2, ay - 2, 6, 4, R(ROPE, 2))
    Rp.hline(ax - 2, ay - 2, 6, R(ROPE, 3))
    Rp.hline(ax - 2, ay, 6, R(ROPE, 1))
    Rp.set(ax - 2, ay - 1, R(ROPE, 4))
    c.add(Rp)
    St = c.layer()                                               # steam
    for x, y, a in ((gx - 2, int(py0) - 4, 120), (gx - 3, int(py0) - 6, 90), (gx - 2, int(py0) - 8, 60),
                    (gx + 3, int(py0) - 5, 110), (gx + 4, int(py0) - 7, 80), (gx + 3, int(py0) - 9, 50)):
        St.set(x, y, (238, 232, 230, a))
    c.add(St, outline=False)
    return make('cooking_tripod_pot', c.done(), (gx, gy), light=(0, -4, 1.5, '#ff9a2e'), tags=('fire', 'work:cook'))


# ----------------------------------------------------------------------------- seats
def log_bench_h():
    c = Cv(96, 56, 48, 42)
    gx, gy = 48, 42
    w = 46
    x = gx - w // 2
    c.shadow(gx + 3, gy - 1, 25, 4, 85)
    Lg = c.layer()                                               # two stub legs
    for lx in (x + 6, x + w - 12):
        Lg.rect(lx, gy - 3, 6, 4, R(BARK, 2))
        Lg.vline(lx, gy - 3, 4, R(BARK, 3))
        Lg.vline(lx + 5, gy - 3, 4, R(BARK, 1))
        Lg.hline(lx + 1, gy, 4, R(BARK, 1))
    c.add(Lg)
    S = c.layer()
    r = rnd(21)
    # bark front (rounded underside)
    for i, t in enumerate((4, 3, 3, 2, 1)):
        inset = (0, 0, 0, 1, 3)[i]
        S.hline(x + inset, gy - 8 + i, w - 2 * inset, R(BARK, t))
    for _ in range(24):
        bx_, by_ = x + r.randint(4, w - 3), gy - 8 + r.randint(0, 3)
        S.vline(bx_, by_, 2, R(BARK, r.choice((1, 1, 5))))
    S.set(x + 16, gy - 6, R(BARK, 0)); S.set(x + 17, gy - 6, R(BARK, 0)); S.set(x + 16, gy - 7, R(BARK, 5))  # knot
    # flat cut top
    for i in range(5):
        inset = (2, 1, 0, 0, 0)[i]
        S.hline(x + inset, gy - 13 + i, w - 2 * inset, R(WOOD_L, 3))
    S.hline(x + 2, gy - 13, w - 4, R(WOOD_L, 5))
    S.hline(x + 1, gy - 12, w - 2, R(WOOD_L, 4))
    S.hline(x, gy - 9, w, R(WOOD_L, 2))
    for gx_, gy_, ln in ((x + 5, gy - 11, 9), (x + 17, gy - 12, 12), (x + 26, gy - 10, 10), (x + 8, gy - 10, 6),
                         (x + 35, gy - 11, 8), (x + 32, gy - 12, 5)):
        S.hline(gx_, gy_, ln, R(WOOD_L, 2))
    for gx_, gy_, ln in ((x + 12, gy - 11, 4), (x + 22, gy - 10, 5), (x + 38, gy - 10, 4)):
        S.hline(gx_, gy_, ln, R(WOOD_L, 5))
    # left end: the half-round end grain shows a little
    for i, (yy, t) in enumerate(((gy - 8, 3), (gy - 7, 2), (gy - 6, 3), (gy - 5, 2))):
        S.hline(x, yy, 3 - (1 if i == 3 else 0), R(WOOD_L, t))
    S.set(x + 1, gy - 7, R(WOOD_L, 1))
    S.vline(x + 3, gy - 8, 4, R(BARK, 1))
    S.vline(x + w - 1, gy - 12, 4, R(WOOD_L, 1))
    c.add(S)
    return make('log_bench_h', c.done(), (gx, gy), footprint=(2, 1), tags=('seat',))


def log_bench_v():
    c = Cv(56, 96, 28, 82)
    gx, gy = 28, 82
    w, ln = 14, 34
    x = gx - w // 2
    c.shadow(gx + 4, gy - 17, 9.5, 20, 80)
    Lg = c.layer()                                               # stub legs (near pair)
    for lx in (x + 1, x + w - 5):
        Lg.rect(lx, gy - 3, 4, 4, R(BARK, 2))
        Lg.vline(lx, gy - 3, 4, R(BARK, 3))
        Lg.vline(lx + 3, gy - 3, 4, R(BARK, 1))
    c.add(Lg)
    S = c.layer()
    yt = gy - 9 - ln                                             # far end of the top face
    # bark shoulders bulging out left and right of the flat cut
    S.rect(x, yt + 1, w, ln, R(BARK, 3))
    S.vline(x, yt + 1, ln, R(BARK, 4))
    S.vline(x + 1, yt + 1, ln, R(BARK, 3))
    S.vline(x + w - 2, yt + 1, ln, R(BARK, 2))
    S.vline(x + w - 1, yt + 1, ln, R(BARK, 1))
    for yy in range(yt + 3, yt + ln, 5):
        S.set(x, yy, R(BARK, 2)); S.set(x + w - 2, yy + 2, R(BARK, 1)); S.set(x + 1, yy + 3, R(BARK, 5))
    # flat cut top
    S.rect(x + 2, yt, w - 4, ln, R(WOOD_L, 3))
    S.vline(x + 2, yt, ln, R(WOOD_L, 5))
    S.vline(x + 3, yt, ln, R(WOOD_L, 4))
    S.vline(x + w - 3, yt, ln, R(WOOD_L, 2))
    for gx_, gy_, l_ in ((x + 5, yt + 3, 9), (x + 8, yt + 8, 12), (x + 6, yt + 19, 10), (x + 9, yt + 23, 8),
                         (x + 4, yt + 14, 6), (x + 9, yt + 1, 5), (x + 7, yt + 28, 5)):
        S.vline(gx_, gy_, l_, R(WOOD_L, 2))
    for gx_, gy_, l_ in ((x + 6, yt + 5, 4), (x + 5, yt + 26, 6), (x + 9, yt + 14, 5)):
        S.vline(gx_, gy_, l_, R(WOOD_L, 4))
    S.hline(x + 3, yt, w - 6, R(WOOD_L, 4))
    S.set(x + 2, yt, CLEAR); S.set(x + w - 3, yt, CLEAR)
    S.set(x, yt + 1, CLEAR); S.set(x + w - 1, yt + 1, CLEAR)
    S.set(x + 7, yt + 16, R(WOOD_L, 1)); S.set(x + 7, yt + 17, R(WOOD_L, 1)); S.set(x + 6, yt + 16, R(WOOD_L, 4))   # knot
    # near end: half-round end grain with rings and bark below
    ey = gy - 9
    insets = (0, 0, 1, 1, 2, 4)
    for i, inset in enumerate(insets):
        S.hline(x + inset, ey + i, w - 2 * inset, R(BARK, 2 if i < 4 else 1))
    for i, inset in enumerate((2, 2, 3, 4, 5)):
        S.hline(x + inset, ey + i, w - 2 * inset, R(WOOD_L, 3))
    S.hline(x + 2, ey, w - 4, R(WOOD_L, 2))                      # edge of the cut
    for i, inset in enumerate((4, 5, 6)):
        S.hline(x + inset, ey + 2 + i, w - 2 * inset, R(WOOD_L, 2 if i != 1 else 3))
    S.set(x + 3, ey + 1, R(WOOD_L, 5)); S.set(x + 4, ey + 1, R(WOOD_L, 4))
    S.set(x + 7, ey + 2, R(WOOD_L, 1))
    c.add(S)
    return make('log_bench_v', c.done(), (gx, gy), footprint=(1, 2), tags=('seat',))


def stool():
    c = Cv(48, 48, 24, 36)
    gx, gy = 24, 36
    c.base_shadow(13, 5, dx=3)
    Lg = c.layer()
    Lg.vline(gx - 1, gy - 7, 6, R(WOOD_D, 2))
    Lg.vline(gx, gy - 7, 6, R(WOOD_D, 1))
    c.add(Lg)
    for d in (-1, 1):
        Lg = c.layer()
        for i in range(8):
            x = gx + d * (4 + (i + 2) // 4) - (1 if d < 0 else 0)
            Lg.set(x, gy - 7 + i, R(WOOD_D, 4 if d < 0 else 3))
            Lg.set(x + 1, gy - 7 + i, R(WOOD_D, 3 if d < 0 else 2))
        c.add(Lg)
    S = c.layer()
    cy0 = gy - 11.0
    cyl(S, gx, cy0, cy0 + 2, 3.5, 7.0, WOOD)
    S.ellipse(gx, cy0, 7.0, 3.5, R(WOOD, 4))
    S.ellipse(gx - 0.5, cy0 - 0.3, 5.6, 2.5, R(WOOD, 5))
    S.ellipse(gx + 0.5, cy0 + 0.4, 4.2, 1.8, R(WOOD, 4))
    S.ellipse(gx, cy0, 2.2, 0.9, R(WOOD, 5))
    S.set(gx, int(cy0), R(WOOD, 3))
    S.set(gx + 3, int(cy0) + 1, R(WOOD, 3)); S.set(gx + 4, int(cy0) + 1, R(WOOD, 3))
    c.add(S)
    return make('stool', c.done(), (gx, gy), footprint=(1, 1), tags=('seat',))


def stump_seat():
    c = Cv(64, 64, 32, 48)
    gx, gy = 32, 48
    c.base_shadow(21, 7, dx=4)
    L = c.layer()
    _stump(L, gx, gy, 9.0, 8)
    c.add(L)
    M = c.layer()                                                # moss and a mushroom at the foot
    dots(M, [(gx - 9, gy - 3), (gx - 8, gy - 4), (gx - 10, gy - 2), (gx - 8, gy - 2)], R(GREEN, 3))
    dots(M, [(gx - 9, gy - 4), (gx - 10, gy - 3)], R(GREEN, 4))
    c.add(M, outline=False)
    return make('stump_seat', c.done(), (gx, gy), tags=('seat',))


def chair():
    c = Cv(48, 64, 24, 50)
    gx, gy = 24, 50
    c.base_shadow(14, 6, dx=3)
    Bk = c.layer()                                               # backrest
    for px_ in (gx - 7, gx + 5):
        wood_v(Bk, px_, gy - 27, 2, 17, WOOD_D, 3, px_)
    Bk.set(gx - 7, gy - 27, R(WOOD_D, 5))
    for ry_ in (gy - 25, gy - 19):
        wood_h(Bk, gx - 5, ry_, 10, 3, WOOD, 3, ry_, end=False)
    c.add(Bk)
    Lg = c.layer()
    for lx in (gx - 7, gx + 5):
        wood_v(Lg, lx, gy - 7, 2, 8, WOOD_D, 3, lx, cap=False)
    Lg.hline(gx - 5, gy - 3, 10, R(WOOD_D, 2))                   # stretcher
    c.add(Lg)
    S = c.layer()
    wood_h(S, gx - 7, gy - 14, 14, 5, WOOD, 4, 2)
    S.hline(gx - 7, gy - 14, 14, R(WOOD, 5))
    S.vline(gx - 2, gy - 13, 4, R(WOOD, 3))
    S.vline(gx + 2, gy - 13, 4, R(WOOD, 3))
    S.hline(gx - 7, gy - 9, 14, R(WOOD, 3))
    S.hline(gx - 7, gy - 8, 14, R(WOOD, 2))
    c.add(S)
    return make('chair', c.done(), (gx, gy), tags=('seat',))


# ----------------------------------------------------------------------------- tables
def _table(c, gx, gy, w, depth, hf=10, seed=1, ramp=WOOD):
    """Plank table: returns (x0, y_top_first_row, y_top_last_row). Front legs stand on row gy."""
    x0 = gx - w // 2
    yb = gy - hf - 4            # last row of the top face
    yt = yb - depth + 1
    c.shadow_rect(x0 + 3, gy - 8, w - 1, 10, 100)
    c.shadow(gx + 5, gy, w / 2 + 1, 4, 80)
    Lg = c.layer()
    for lx in (x0 + 1, x0 + w - 5):
        wood_v(Lg, lx, gy - hf + 1, 4, hf, ramp, 3, lx, cap=False)
        Lg.hline(lx, gy, 4, R(ramp, 1))
    Lg.rect(x0 + 5, gy - 5, w - 10, 2, R(WOOD_D, 2))             # stretcher further back
    Lg.hline(x0 + 5, gy - 5, w - 10, R(WOOD_D, 3))
    c.add(Lg)
    T = c.layer()
    n = max(2, depth // 5)
    for i in range(n):
        y0 = yt + round(i * depth / n)
        y1 = yt + round((i + 1) * depth / n)
        wood_h(T, x0, y0, w, y1 - y0, ramp, 4, seed + i, end=False, grain=0.8)
    T.hline(x0, yt, w, R(ramp, 5))
    # breadboard ends
    for ex in (x0, x0 + w - 3):
        T.rect(ex, yt, 3, depth, R(ramp, 4))
        T.vline(ex + 2 if ex == x0 else ex, yt + 1, depth - 1, R(ramp, 3))
    T.vline(x0, yt, depth, R(ramp, 5))
    T.vline(x0 + w - 1, yt, depth, R(ramp, 3))
    # edge of the top and apron
    T.hline(x0, yb + 1, w, R(ramp, 3))
    T.hline(x0, yb + 2, w, R(ramp, 2))
    T.rect(x0 + 2, yb + 3, w - 4, 2, R(WOOD_D, 2))
    T.hline(x0 + 2, yb + 3, w - 4, R(WOOD_D, 1))
    T.hline(x0 + 2, yb + 4, w - 4, R(WOOD_D, 3))
    c.add(T)
    return x0, yt, yb


def _candle(L, x, yb, lit=True, h=5):
    """Candle on a small brass dish; yb = row the dish stands on."""
    L.hline(x - 2, yb, 6, R(BRASS, 2))
    L.hline(x - 1, yb - 1, 4, R(BRASS, 3))
    L.set(x - 2, yb, R(BRASS, 4))
    L.rect(x, yb - 1 - h, 2, h, R(BONE, 4))
    L.vline(x + 1, yb - 1 - h, h, R(BONE, 2))
    L.set(x, yb - 2, R(BONE, 5))
    L.set(x - 1, yb - h + 1, R(BONE, 4))                         # wax drip
    L.set(x, yb - 2 - h, R(IRON, 0))                             # wick


def _candle_flame(L, x, yb, h=5):
    y = yb - 2 - h
    L.set(x, y - 1, R(FIRE, 5))
    L.set(x, y - 2, R(FIRE, 4))
    L.set(x + 1, y - 1, R(FIRE, 3))
    L.set(x, y - 3, R(FIRE, 3))
    L.set(x - 1, y - 1, R(FIRE, 3))
    L.set(x, y, R(FIRE, 4))


def _book(L, x, y, w, d, ramp, th=2):
    """Closed book lying flat: cover w x d with its top-left at (x, y), page block th rows in front."""
    L.rect(x, y, w, d, R(ramp, 3))
    L.hline(x, y, w, R(ramp, 4))
    L.vline(x, y, d, R(ramp, 2))                                 # spine
    L.vline(x + 1, y, d, R(ramp, 4))
    L.set(x + w - 2, y + 1, R(BRASS, 3))                         # corner fitting
    L.set(x + w - 2, y + d - 1, R(BRASS, 2))
    L.rect(x, y + d, w, th, R(BONE, 3))
    L.hline(x, y + d + th - 1, w, R(ramp, 1))
    L.vline(x, y + d, th, R(ramp, 2))
    L.set(x + w - 1, y + d, R(BONE, 2))


def map_table():
    c = Cv(120, 104, 60, 86)
    gx, gy = 60, 86
    w, depth = 60, 20
    x0, yt, yb = _table(c, gx, gy, w, depth, 10, 5)
    # --- the map
    M = c.layer()
    mx, my, mw, mh = x0 + 12, yt + 2, 32, 15
    M.rect(mx, my, mw, mh, R(PARCH, 4))
    sea = mix(R(PARCH, 4), R(WATER, 4), 0.55)
    sea_d = mix(R(PARCH, 3), R(WATER, 3), 0.55)
    coast = [10, 10, 9, 8, 8, 9, 10, 11, 11, 10, 9, 8, 8, 9, 9]   # x of the shore per row
    for j, cx_ in enumerate(coast):
        M.hline(mx + 2, my + j, cx_ - 2, sea)
        M.set(mx + cx_, my + j, R(LEATHER, 2))
        if j % 3 == 1:
            M.hline(mx + 3 + (j % 2), my + j, 3, sea_d)           # waves
    M.rect(mx, my + mh - 2, mw, 2, R(PARCH, 3))
    M.hline(mx + 2, my + mh - 2, 7, sea_d); M.hline(mx + 2, my + mh - 1, 7, sea_d)
    M.vline(mx + mw - 1, my, mh, R(PARCH, 3))
    M.vline(mx + mw - 2, my + 1, mh - 2, R(PARCH, 5))            # curl on the right edge
    M.vline(mx, my, mh, R(PARCH, 5))
    M.vline(mx + 1, my, mh, R(PARCH, 2))                         # rolled left edge
    M.hline(mx + 2, my, mw - 3, R(PARCH, 5))
    for px_, py_ in ((mx + mw - 1, my), (mx + mw - 1, my + mh - 1), (mx + 17, my + mh - 1), (mx + 18, my + mh - 1),
                     (mx + 24, my)):
        M.set(px_, py_, CLEAR)
    ink, ink2 = R(LEATHER, 2), R(LEATHER, 4)
    river = [(27, 1), (26, 2), (26, 3), (25, 4), (24, 5), (23, 6), (22, 6), (21, 7), (20, 8), (19, 9), (19, 10),
             (18, 11), (17, 12)]
    dots(M, [(mx + a, my + b) for a, b in river], R(WATER, 3))
    for ax_, ay_ in ((14, 3), (17, 4), (12, 5)):                 # mountains
        dots(M, [(mx + ax_, my + ay_), (mx + ax_ + 1, my + ay_ - 1), (mx + ax_ + 2, my + ay_)], ink)
        M.set(mx + ax_ + 1, my + ay_, ink2)
    dots(M, [(mx + 25, my + 9), (mx + 26, my + 10), (mx + 27, my + 9), (mx + 24, my + 10), (mx + 28, my + 10),
             (mx + 26, my + 8), (mx + 27, my + 11)], R(GREEN, 3))    # wood
    route = [(13, 9), (15, 10), (17, 10), (21, 10), (23, 9), (25, 7)]
    dots(M, [(mx + a, my + b) for a, b in route], R(RED, 3))
    dots(M, [(mx + 27, my + 4), (mx + 29, my + 4), (mx + 28, my + 5), (mx + 27, my + 6), (mx + 29, my + 6)], R(RED, 4))  # X
    dots(M, [(mx + 4, my + 3), (mx + 5, my + 2), (mx + 6, my + 3), (mx + 5, my + 4), (mx + 5, my + 3)], ink)      # compass
    dots(M, [(mx + 12, my + 12), (mx + 13, my + 12), (mx + 14, my + 12), (mx + 12, my + 11), (mx + 14, my + 11)], ink2)  # town
    c.add(M)
    # markers standing on the map (no outline: tiny pieces with their own shadow pixel)
    Pw = c.layer()
    for (px_, py_, ramp) in ((mx + 14, my + 8, RED), (mx + 19, my + 6, RED), (mx + 22, my + 11, BLUE), (mx + 16, my + 3, BLUE)):
        Pw.set(px_, py_ - 3, R(ramp, 4))
        Pw.set(px_, py_ - 2, R(ramp, 3)); Pw.set(px_ + 1, py_ - 2, R(ramp, 1))
        Pw.set(px_ - 1, py_ - 1, R(ramp, 4)); Pw.set(px_, py_ - 1, R(ramp, 3)); Pw.set(px_ + 1, py_ - 1, R(ramp, 1))
        Pw.set(px_ - 1, py_, R(ramp, 1)); Pw.set(px_, py_, R(ramp, 0)); Pw.set(px_ + 1, py_, R(ramp, 0))
        Pw.set(px_ + 2, py_, R(PARCH, 1)); Pw.set(px_ + 2, py_ - 1, R(PARCH, 2))
    c.add(Pw, outline=False)
    # --- books on the right
    B = c.layer()
    _book(B, x0 + 46, yt + 6, 11, 6, RED, 2)
    c.add(B)
    B = c.layer()
    _book(B, x0 + 47, yt + 3, 9, 5, BLUE, 2)
    B.hline(x0 + 50, yt + 5, 4, R(BRASS, 3))                     # gilt title bar
    c.add(B)
    # rolled scroll in front of the books
    S = c.layer()
    S.rect(x0 + 45, yb - 3, 12, 3, R(PARCH, 4))
    S.hline(x0 + 45, yb - 3, 12, R(PARCH, 5))
    S.hline(x0 + 45, yb - 1, 12, R(PARCH, 2))
    S.vline(x0 + 45, yb - 3, 3, R(PARCH, 2))
    S.set(x0 + 45, yb - 2, R(PARCH, 0))
    S.vline(x0 + 51, yb - 3, 3, R(RED, 3))
    c.add(S)
    # --- left: open book, inkwell with quill, candle
    O = c.layer()
    ox, oy = x0 + 2, yt + 11
    O.rect(ox, oy, 9, 6, R(BONE, 4))
    O.hline(ox, oy + 5, 9, R(LEATHER, 2))
    O.vline(ox + 4, oy, 6, R(BONE, 2))
    O.hline(ox, oy, 9, R(BONE, 5))
    for ly in (oy + 1, oy + 3):
        O.hline(ox + 1, ly, 3, R(BONE, 1))
        O.hline(ox + 6, ly, 2, R(BONE, 1))
    O.set(ox + 6, oy + 1, R(RED, 3))
    c.add(O)
    K = c.layer()
    kx, ky = x0 + 8, yt + 7
    K.rect(kx, ky - 2, 3, 3, R(IRON, 2))
    K.set(kx, ky - 2, R(IRON, 4))
    K.hline(kx, ky - 3, 3, R(IRON, 4))
    K.set(kx + 1, ky - 3, R(IRON, 0))
    c.add(K)
    Q = c.layer()                                                # quill
    Q.line(kx + 1, ky - 4, kx + 3, ky - 10, R(BONE, 4))
    Q.set(kx + 3, ky - 11, R(BONE, 5)); Q.set(kx + 4, ky - 10, R(BONE, 2)); Q.set(kx + 4, ky - 11, R(BONE, 3))
    Q.set(kx + 4, ky - 9, R(BONE, 2))
    c.add(Q)
    Cn = c.layer()
    _candle(Cn, x0 + 3, yt + 6, h=6)
    c.add(Cn)
    Fl = c.layer()
    _candle_flame(Fl, x0 + 3, yt + 6, h=6)
    c.add(Fl, outline=False)
    return make('map_table', c.done(), (gx, gy), footprint=(2, 1),
                light=(x0 + 3 - gx, yt - 4 - gy, 1.5, '#ffc94e'), tags=('table', 'work:read', 'work:plan'))


def table_small():
    c = Cv(80, 80, 40, 64)
    gx, gy = 40, 64
    w, depth = 30, 13
    x0, yt, yb = _table(c, gx, gy, w, depth, 10, 9)
    # bowl of stew
    B = c.layer()
    bx, by = x0 + 8, yt + 6
    B.ellipse(bx + 0.0, by + 1.5, 4.0, 2.2, R(WOOD_D, 3))
    B.ellipse(bx + 0.0, by + 0.5, 4.0, 2.0, R(WOOD_D, 5))
    B.ellipse(bx + 0.0, by + 0.7, 3.0, 1.2, col('#8e5a2c'))
    B.set(int(bx - 1), int(by), col('#c08a45'))
    B.set(int(bx + 1), int(by + 1), R(GREEN, 4))
    c.add(B)
    # bread and knife
    Br = c.layer()
    Br.ellipse(x0 + 17.5, yt + 8.5, 3.5, 2.5, col('#b07a3c'))
    Br.ellipse(x0 + 17.0, yt + 8.0, 2.8, 1.8, col('#d09a54'))
    Br.set(x0 + 16, yt + 7, col('#e8be7c'))
    Br.set(x0 + 18, yt + 8, col('#8a5a2a')); Br.set(x0 + 16, yt + 9, col('#8a5a2a'))
    c.add(Br)
    Kn = c.layer()
    Kn.hline(x0 + 13, yt + 11, 4, R(STEEL, 4))
    Kn.hline(x0 + 17, yt + 11, 3, R(LEATHER, 2))
    c.add(Kn, outline=False)
    M = c.layer()
    _mug(M, x0 + 22, yt + 7, foam=False)
    c.add(M)
    return make('table_small', c.done(), (gx, gy), footprint=(1, 1), tags=('table',))


# ----------------------------------------------------------------------------- bedroll
def bedroll():
    c = Cv(96, 64, 48, 48)
    gx, gy = 48, 48
    w, h = 42, 17
    x, y = gx - w // 2, gy - h + 1
    c.shadow_rect(x + 2, y + 3, w + 1, h, 70)
    # hide underlay with a ragged edge
    U = c.layer()
    U.rect(x, y + 1, w, h - 2, R(LEATHER, 3))
    U.rect(x + 1, y, w - 2, h, R(LEATHER, 3))
    U.hline(x + 1, y, w - 2, R(LEATHER, 4))
    U.hline(x + 1, y + h - 1, w - 2, R(LEATHER, 1))
    U.vline(x + w - 1, y + 1, h - 2, R(LEATHER, 1))
    for i in range(3, w - 2, 5):
        U.set(x + i, y, CLEAR)
        U.set(x + i + 2, y + h - 1, CLEAR)
    c.add(U)
    # wool blanket
    B = c.layer()
    bx, bw = x + 11, w - 13
    B.rect(bx, y + 2, bw, h - 4, R(BLUE, 3))
    B.hline(bx, y + 2, bw, R(BLUE, 4))
    B.hline(bx, y + h - 3, bw, R(BLUE, 1))
    B.vline(bx + bw - 1, y + 2, h - 4, R(BLUE, 2))
    for sx in (bx + bw - 5, bx + bw - 8):                        # woven stripes at the foot end
        B.vline(sx, y + 2, h - 4, R(RED, 2))
    B.vline(bx + bw - 5, y + 2, 1, R(RED, 4)); B.vline(bx + bw - 8, y + 2, 1, R(RED, 4))
    for (fx, fy, ln) in ((bx + 6, y + 4, 5), (bx + 14, y + 7, 6), (bx + 9, y + 10, 4), (bx + 19, y + 4, 4)):
        for i in range(ln):                                      # soft diagonal folds
            B.set(fx + i, fy + i // 2, R(BLUE, 2))
            B.set(fx + i, fy + i // 2 - 1, R(BLUE, 4))
    # folded-back corner showing the lining
    for i in range(7):
        B.hline(bx, y + 2 + i, 7 - i, R(CANVAS, 4))
        B.set(bx + 7 - i, y + 2 + i, R(BLUE, 1))
    B.hline(bx, y + 2, 7, R(CANVAS, 5))
    dots(B, [(bx + 1, y + 4), (bx + 3, y + 5), (bx + 1, y + 7)], R(CANVAS, 3))
    c.add(B)
    # pillow roll at the head end
    P = c.layer()
    P.rect(x + 2, y + 3, 7, h - 6, R(CANVAS, 3))
    P.vline(x + 2, y + 3, h - 6, R(CANVAS, 4))
    P.vline(x + 3, y + 4, h - 8, R(CANVAS, 5))
    P.vline(x + 8, y + 3, h - 6, R(CANVAS, 2))
    P.hline(x + 3, y + h - 4, 5, R(CANVAS, 2))
    P.set(x + 2, y + 3, CLEAR); P.set(x + 8, y + 3, CLEAR); P.set(x + 2, y + h - 4, CLEAR); P.set(x + 8, y + h - 4, CLEAR)
    P.hline(x + 3, y + 5, 5, R(ROPE, 1)); P.hline(x + 3, y + h - 6, 5, R(ROPE, 1))
    c.add(P)
    return make('bedroll', c.done(), (gx, gy), footprint=(0, 0), tags=('sleep', 'rest'))


# ----------------------------------------------------------------------------- laundry line
def _cloth(L, x, y, tones, h, ramp, hem=None, wave=None):
    """Hanging cloth: one tone index per column (folds), column heights follow `wave` (extra px per column)."""
    w = len(tones)
    for i, t in enumerate(tones):
        hh = h + (wave[i % len(wave)] if wave else 0)
        for j in range(hh):
            k = t + (1 if j == 0 else 0) - (1 if j >= hh - 1 else 0)
            L.set(x + i, y + j, R(ramp, k))
        if hem is not None and hh > 4:
            L.set(x + i, y + hh - 3, R(hem, 3 if t >= 3 else 2))


def laundry_line():
    c = Cv(128, 96, 64, 80)
    gx, gy = 64, 80
    xl, xr = gx - 31, gx + 31
    top = gy - 38
    c.shadow(xl + 3, gy, 5, 2.5, 80)
    c.shadow(xr + 3, gy, 5, 2.5, 80)
    c.shadow(gx + 4, gy - 1, 26, 3, 45)
    for px_ in (xl, xr):
        P = c.layer()
        wood_v(P, px_ - 1, top, 3, 39, WOOD_D, 3, px_)
        P.set(px_ - 1, top, CLEAR); P.set(px_ + 1, top, CLEAR)
        c.add(P)
        St = c.layer()
        _stone(St, px_ + 2.5, gy - 0.5, 5, 3)
        c.add(St)

    def ry(x):
        t = (x - xl) / (xr - xl)
        return top + 3 + round(4 * 4 * t * (1 - t) * 0.75)
    Rl = c.layer()                                               # the line
    for x in range(xl + 1, xr):
        Rl.set(x, ry(x), R(ROPE, 4 if x % 3 else 2))
        Rl.set(x, ry(x) + 1, R(ROPE, 0))
    c.add(Rl, outline=False)
    # --- tunic
    T = c.layer()
    tx = xl + 5; ty = ry(tx + 6)
    _cloth(T, tx + 2, ty, (4, 4, 3, 2, 3, 4, 3, 2, 2), 15, CANVAS, wave=(0, 0, 1, 1, 0, 0, 1, 1, 0))
    T.rect(tx, ty, 13, 4, R(CANVAS, 3))                          # sleeves
    T.hline(tx, ty, 13, R(CANVAS, 5))
    T.hline(tx, ty + 3, 2, R(CANVAS, 1)); T.hline(tx + 11, ty + 3, 2, R(CANVAS, 1))
    T.vline(tx + 12, ty, 4, R(CANVAS, 2)); T.vline(tx, ty + 1, 3, R(CANVAS, 4))
    dots(T, [(tx + 6, ty), (tx + 6, ty + 1), (tx + 5, ty), (tx + 7, ty), (tx + 6, ty + 2)], R(CANVAS, 1))   # neck slit
    T.hline(tx + 2, ty + 9, 9, R(LEATHER, 3))                    # belt mark
    T.set(tx + 5, ty + 9, R(LEATHER, 2)); T.set(tx + 9, ty + 9, R(LEATHER, 2))
    c.add(T)
    # --- red cloak draped over the line
    Rd = c.layer()
    rx_ = xl + 21; ry_ = ry(rx_ + 6) - 1
    _cloth(Rd, rx_, ry_, (4, 5, 4, 3, 2, 3, 4, 4, 3, 2, 2, 3, 2, 1), 18, RED, hem=BONE,
           wave=(0, 1, 1, 0, 0, 1, 2, 1, 0, 0, 1, 1, 0, 0))
    Rd.hline(rx_, ry_ + 1, 14, R(RED, 4))
    Rd.set(rx_ + 4, ry_ + 1, R(RED, 2)); Rd.set(rx_ + 9, ry_ + 1, R(RED, 2)); Rd.set(rx_ + 10, ry_ + 1, R(RED, 2))
    c.add(Rd)
    # --- linen shirt
    S = c.layer()
    sx = xl + 39; sy = ry(sx + 5)
    _cloth(S, sx + 2, sy, (4, 4, 3, 2, 3, 4, 3, 2), 12, BONE, wave=(0, 1, 1, 0, 0, 1, 1, 0))
    S.rect(sx, sy, 12, 3, R(BONE, 3))
    S.hline(sx, sy, 12, R(BONE, 5))
    S.hline(sx, sy + 2, 2, R(BONE, 1)); S.hline(sx + 10, sy + 2, 2, R(BONE, 1))
    S.vline(sx + 11, sy, 3, R(BONE, 2))
    dots(S, [(sx + 5, sy), (sx + 6, sy), (sx + 5, sy + 1), (sx + 6, sy + 1), (sx + 5, sy + 2)], R(BONE, 1))
    c.add(S)
    # --- trousers
    Tr = c.layer()
    px_ = xl + 53; py_ = ry(px_ + 3)
    _cloth(Tr, px_, py_, (4, 3, 3, 2, 3, 3, 2, 2), 6, BLUE)
    _cloth(Tr, px_, py_ + 5, (4, 3, 2), 11, BLUE)
    _cloth(Tr, px_ + 5, py_ + 5, (3, 3, 2), 10, BLUE)
    Tr.hline(px_, py_, 8, R(LEATHER, 3))
    Tr.set(px_, py_, R(LEATHER, 4))
    Tr.set(px_ + 3, py_ + 5, R(BLUE, 0)); Tr.set(px_ + 4, py_ + 5, R(BLUE, 0)); Tr.set(px_ + 4, py_ + 4, R(BLUE, 1))
    Tr.rect(px_ + 5, py_ + 10, 3, 2, R(CANVAS, 3))               # knee patch
    c.add(Tr)
    # pegs
    Pg = c.layer()
    for x in (tx + 1, tx + 11, sx + 1, sx + 10, px_ + 1, px_ + 6):
        Pg.vline(x, ry(x) - 1, 3, R(WOOD_L, 4))
        Pg.set(x, ry(x) + 1, R(WOOD_L, 2))
    c.add(Pg, outline=False)
    return make('laundry_line', c.done(), (gx, gy), footprint=(2, 1), tags=('camp',))


# ----------------------------------------------------------------------------- signs
def _arrow_board(L, x, y, w, h, right=True, ramp=WOOD, seed=1):
    wood_h(L, x, y, w, h, ramp, 4, seed, end=False)
    L.hline(x, y + h // 2, w, R(ramp, 3))
    L.hline(x, y, w, R(ramp, 5))
    L.hline(x, y + h - 1, w, R(ramp, 2))
    tip = h // 2
    for i in range(tip):                                         # pointed end
        for k in range(tip - i):
            xx = (x + w - 1 - k) if right else (x + k)
            L.set(xx, y + i, CLEAR)
            L.set(xx, y + h - 1 - i, CLEAR)
    bx_ = x if right else x + w - 1                               # notched tail
    L.set(bx_, y + h // 2, CLEAR)
    L.set(bx_, y + h // 2 - 1, CLEAR) if h % 2 == 0 else None
    nx = x + (3 if right else w - 4)
    L.set(nx, y + 1, R(IRON, 1)); L.set(nx, y + h - 2, R(IRON, 1))


def signpost_blank():
    c = Cv(72, 88, 36, 72)
    gx, gy = 36, 72
    c.base_shadow(8, 5, dx=3)
    c.shadow(gx + 8, gy + 1, 9, 2, 50)
    P = c.layer()
    wood_v(P, gx - 2, gy - 38, 4, 39, WOOD_D, 3, 4)
    P.set(gx - 2, gy - 38, CLEAR); P.set(gx + 1, gy - 38, CLEAR)
    c.add(P)
    St = c.layer()
    _stone_a = _stone
    _stone_a(St, gx - 4, gy - 1, 5, 4)
    c.add(St)
    St = c.layer()
    _stone_a(St, gx + 4, gy - 0.5, 5, 3)
    c.add(St)
    A = c.layer()
    _arrow_board(A, gx - 8, gy - 35, 24, 8, True, WOOD, 3)
    c.add(A)
    B = c.layer()
    _arrow_board(B, gx - 15, gy - 24, 22, 8, False, WOOD_L, 7)
    c.add(B)
    return make('signpost_blank', c.done(), (gx, gy), tags=('sign',))


def notice_board():
    c = Cv(96, 96, 48, 80)
    gx, gy = 48, 80
    c.shadow(gx + 4, gy, 21, 3, 80)
    for px_ in (gx - 18, gx + 15):
        P = c.layer()
        wood_v(P, px_, gy - 34, 3, 35, WOOD_D, 3, px_)
        c.add(P)
    Bd = c.layer()
    bx, by, bw, bh = gx - 20, gy - 35, 40, 22
    for i in range(4):
        y0 = by + round(i * bh / 4); y1 = by + round((i + 1) * bh / 4)
        wood_h(Bd, bx, y0, bw, y1 - y0, WOOD, 2, 30 + i, end=False)
    for ex in (bx, bx + bw - 2):
        Bd.rect(ex, by, 2, bh, R(WOOD, 3))
    Bd.vline(bx, by, bh, R(WOOD, 4))
    Bd.vline(bx + bw - 1, by, bh, R(WOOD, 1))
    Bd.hline(bx, by + bh - 1, bw, R(WOOD, 1))
    c.add(Bd)
    # little roof board
    Rf = c.layer()
    Rf.rect(bx - 2, by - 4, bw + 4, 4, R(WOOD_D, 3))
    Rf.hline(bx - 2, by - 4, bw + 4, R(WOOD_D, 5))
    Rf.hline(bx - 2, by - 3, bw + 4, R(WOOD_D, 4))
    Rf.hline(bx - 2, by - 1, bw + 4, R(WOOD_D, 1))
    for vx in range(bx + 4, bx + bw, 7):
        Rf.vline(vx, by - 3, 2, R(WOOD_D, 2))
    c.add(Rf)
    # notes
    def note(x, y, w, h, ramp, lines=True, seal=False, cut=True):
        N = c.layer()
        N.rect(x, y, w, h, R(ramp, 4))
        N.hline(x, y, w, R(ramp, 5))
        N.vline(x + w - 1, y, h, R(ramp, 3))
        N.hline(x, y + h - 1, w, R(ramp, 3))
        if cut:
            N.set(x + w - 1, y + h - 1, CLEAR)
            N.set(x + w - 2, y + h - 1, R(ramp, 2))
        if lines:
            for i, ly in enumerate(range(y + 2, y + h - 2, 2)):
                N.hline(x + 1, ly, w - 2 - (i % 2) - (2 if i == (h - 4) // 2 - 1 else 0), R(ramp, 1))
        if seal:
            N.rect(x + w - 4, y + h - 4, 2, 2, R(RED, 3))
            N.set(x + w - 4, y + h - 4, R(RED, 5))
        N.set(x + w // 2, y, R(IRON, 1))                         # nail
        c.add(N)
        Sh = c.layer()                                           # the note's shadow on the board
        Sh.hline(x + 1, y + h, w, (20, 12, 10, 90))
        Sh.vline(x + w, y + 1, h, (20, 12, 10, 90))
        return Sh
    shs = [note(bx + 3, by + 3, 10, 13, PARCH, seal=True),
           note(bx + 15, by + 2, 8, 8, BONE),
           note(bx + 25, by + 4, 11, 9, PARCH),
           note(bx + 15, by + 12, 7, 7, CANVAS, lines=False)]
    # a sketch on the lower scrap: a simple tower outline
    Sk = c.layer()
    dots(Sk, [(bx + 17, by + 17), (bx + 17, by + 16), (bx + 17, by + 15), (bx + 19, by + 15), (bx + 19, by + 16),
              (bx + 19, by + 17), (bx + 18, by + 14), (bx + 17, by + 14), (bx + 19, by + 14)], R(LEATHER, 2))
    c.add(Sk, outline=False)
    # dagger pinning the right note
    D = c.layer()
    D.vline(bx + 33, by + 1, 3, R(LEATHER, 2))
    D.hline(bx + 32, by + 4, 3, R(BRASS, 2))
    D.vline(bx + 33, by + 5, 3, R(STEEL, 4))
    c.add(D)
    return make('notice_board', c.done(), (gx, gy), footprint=(1, 1), tags=('sign', 'work:read'))


# ----------------------------------------------------------------------------- fences
def _fence_post(L, x, gy, h=17, seed=1):
    wood_v(L, x - 2, gy - h + 1, 5, h, WOOD_D, 3, seed)
    L.set(x - 2, gy - h + 1, CLEAR); L.set(x + 2, gy - h + 1, CLEAR)
    L.hline(x - 1, gy - h + 1, 3, R(WOOD_D, 5))
    L.hline(x - 2, gy, 5, R(WOOD_D, 1))
    L.set(x, gy - h + 6, R(WOOD_D, 1))                           # knot
    L.set(x, gy - h + 7, R(WOOD_D, 1))


def fence_post():
    c = Cv(32, 48, 16, 36)
    c.base_shadow(6, 4, dx=2)
    L = c.layer()
    _fence_post(L, 16, 36, 17, 3)
    c.add(L)
    return make('fence_post', c.done(), (16, 36), tags=('fence',))


def fence_h():
    """Post at the anchor, two rails running one tile (32px) to the right, up to the next post."""
    c = Cv(64, 48, 16, 36)
    gx, gy = 16, 36
    c.base_shadow(6, 4, dx=2)
    c.shadow(gx + 18, gy, 15, 1.8, 55)
    Rl = c.layer()
    wood_h(Rl, gx + 2, gy - 13, 27, 3, WOOD, 3, 4, end=False)
    wood_h(Rl, gx + 2, gy - 7, 27, 3, WOOD, 3, 9, end=False)
    Rl.set(gx + 12, gy - 12, R(WOOD, 1)); Rl.set(gx + 21, gy - 6, R(WOOD, 1))
    c.add(Rl)
    L = c.layer()
    _fence_post(L, gx, gy, 17, 3)
    L.set(gx, gy - 12, R(IRON, 2)); L.set(gx, gy - 6, R(IRON, 2))     # nails
    c.add(L)
    return make('fence_h', c.done(), (gx, gy), tags=('fence',))


def fence_v():
    """Post at the anchor, rails running one tile (32px) up the screen (away from the viewer)."""
    c = Cv(32, 80, 16, 68)
    gx, gy = 16, 68
    c.base_shadow(6, 4, dx=2)
    for yy in range(gy - 30, gy - 1):
        c.shadow(gx + 6.5, yy, 2, 1, 55)
    Rl = c.layer()
    # lower rail: only its near end shows under the upper one
    Rl.rect(gx + 3, gy - 8, 2, 4, R(WOOD, 2))
    Rl.vline(gx + 3, gy - 8, 4, R(WOOD, 3))
    c.add(Rl)
    Ru = c.layer()
    y0, y1 = gy - 13 - 32 + 2, gy - 11
    for y in range(y0, y1 + 1):
        Ru.set(gx + 3, y, R(WOOD, 5 if (y // 3) % 4 else 4))
        Ru.set(gx + 4, y, R(WOOD, 3 if (y // 5) % 3 else 2))
    c.add(Ru)
    L = c.layer()
    _fence_post(L, gx, gy, 17, 3)
    c.add(L)
    return make('fence_v', c.done(), (gx, gy), tags=('fence',))


def chopping_block_axe():
    """Chopping block with an axe driven into it and split billets lying around."""
    c = Cv(80, 88, 38, 70)
    gx, gy = 38, 70
    c.base_shadow(21, 7, dx=4)
    c.shadow(gx + 17, gy, 8, 2.5, 70)
    L = c.layer()
    top = _stump(L, gx, gy, 9.0, 8, 4.0)
    for (i, j) in ((-4, 0), (-3, 1), (2, -1), (3, -2), (5, 0)):   # axe scars
        L.set(gx + i, int(top) + j, R(WOOD_L, 1))
    c.add(L)
    # split billets on the ground
    for (bx, by, w, fl) in ((gx + 13, gy, 9, 0), (gx + 16, gy - 4, 8, 1), (gx - 19, gy + 1, 8, 0)):
        Bl = c.layer()
        Bl.rect(bx, by - 2, w, 3, R(WOOD_L, 3))
        Bl.hline(bx, by - 2, w, R(WOOD_L, 5 if not fl else 4))
        Bl.hline(bx, by, w, R(BARK, 2))
        Bl.set(bx + w - 1, by - 1, R(WOOD_L, 1)); Bl.set(bx + 2, by - 1, R(WOOD_L, 2)); Bl.set(bx + 3, by - 1, R(WOOD_L, 2))
        Bl.set(bx, by - 2, R(BARK, 3))
        c.add(Bl)
    # axe: head bites into the block, haft up to the right
    Hf = c.layer()
    Hf.line(gx + 1, int(top) - 3, gx + 13, int(top) - 17, R(WOOD, 4))
    Hf.line(gx + 2, int(top) - 3, gx + 14, int(top) - 17, R(WOOD, 2))
    Hf.set(gx + 14, int(top) - 18, R(WOOD, 4)); Hf.set(gx + 15, int(top) - 18, R(WOOD, 2))
    c.add(Hf)
    Hd = c.layer()
    spr = art(['..3443.',
               '.34544.',
               '345444.',
               '3454433',
               '2344332',
               '.23432.',
               '..232..'], STEEL)
    Hd.blit(spr, gx - 4, int(top) - 7)
    Hd.set(gx - 3, int(top) - 2, R(STEEL, 5)); Hd.set(gx - 4, int(top) - 4, R(STEEL, 5)); Hd.set(gx - 4, int(top) - 3, R(STEEL, 5))
    c.add(Hd)
    Ch = c.layer()                                               # chips
    dots(Ch, [(gx - 12, gy + 2), (gx - 11, gy + 2), (gx + 7, gy + 3), (gx + 8, gy + 3), (gx - 5, gy + 3), (gx + 23, gy + 2)],
         R(WOOD_L, 4))
    c.add(Ch, outline=False)
    return make('chopping_block_axe', c.done(), (gx, gy), footprint=(1, 1), tags=('wood', 'work:chop'))


def bedroll_rolled():
    """Two rolled-up bedrolls strapped for the march."""
    c = Cv(64, 56, 32, 42)
    gx, gy = 32, 42
    c.shadow(gx + 3, gy - 1, 14, 3.5)

    def roll(L, x, yb, w, ramp, lin):
        """Roll lying left-right: bottom row yb, 8 rows tall, spiral end on the left."""
        tones = (4, 5, 4, 3, 3, 2, 2, 1)
        for j, t in enumerate(tones):
            inset = (2, 1, 0, 0, 0, 0, 1, 2)[j]
            L.hline(x + inset, yb - 7 + j, w - inset - (1 if j in (0, 7) else 0), R(ramp, t))
        for sx in (x + w // 3 + 1, x + 2 * w // 3 + 1):          # leather straps
            for j in range(8):
                L.set(sx, yb - 7 + j, R(LEATHER, 4 if j < 2 else 3 if j < 5 else 1))
            L.set(sx, yb - 5, R(BRASS, 3))
        for fx in (x + w // 2, x + w - 4):                       # creases
            L.vline(fx, yb - 5, 3, R(ramp, 2))
        L.ellipse(x + 2.5, yb - 3.5, 2.6, 4.0, R(lin, 3))        # rolled end with a spiral
        L.ellipse(x + 2.5, yb - 3.5, 1.6, 2.8, R(ramp, 2))
        L.set(x + 2, yb - 4, R(lin, 4)); L.set(x + 2, yb - 3, R(lin, 2)); L.set(x + 1, yb - 5, R(lin, 5))
    A = c.layer()
    roll(A, gx - 12, gy, 24, BLUE, CANVAS)
    c.add(A)
    B = c.layer()
    roll(B, gx - 9, gy - 7, 21, RED, CANVAS)
    c.add(B)
    return make('bedroll_rolled', c.done(), (gx, gy), footprint=(1, 1), tags=('sleep', 'storage'))


def lectern_book():
    """Standing lectern with an open ledger: a place to read."""
    c = Cv(64, 88, 32, 72)
    gx, gy = 32, 72
    c.base_shadow(15, 6, dx=3)
    P = c.layer()
    wood_h(P, gx - 7, gy - 2, 14, 3, WOOD_D, 3, 3)               # foot
    P.rect(gx - 2, gy - 5, 5, 3, R(WOOD_D, 2)); P.hline(gx - 2, gy - 5, 5, R(WOOD_D, 4))
    wood_v(P, gx - 1, gy - 22, 3, 18, WOOD_D, 3, 2, cap=False)
    c.add(P)
    D = c.layer()                                                # slanted desk, tilted towards us
    wood_h(D, gx - 9, gy - 22, 18, 3, WOOD, 2, 5)                # underside / front lip
    D.hline(gx - 9, gy - 22, 18, R(WOOD, 4))
    for i in range(10):
        D.hline(gx - 8, gy - 32 + i, 16, R(WOOD, 4 if i < 9 else 3))
    D.hline(gx - 8, gy - 32, 16, R(WOOD, 5))
    D.vline(gx - 8, gy - 32, 10, R(WOOD, 5)); D.vline(gx + 7, gy - 32, 10, R(WOOD, 3))
    c.add(D)
    B = c.layer()                                                # open book
    bx, by = gx - 6, gy - 31
    B.rect(bx, by, 12, 8, R(BONE, 4))
    B.hline(bx, by, 12, R(BONE, 5))
    B.vline(bx + 5, by, 8, R(BONE, 2)); B.vline(bx + 6, by, 8, R(BONE, 3))
    B.hline(bx, by + 7, 12, R(LEATHER, 2))
    B.vline(bx, by, 8, R(BONE, 3)); B.vline(bx + 11, by, 8, R(BONE, 2))
    for ly in (by + 2, by + 4):
        B.hline(bx + 1, ly, 3, R(BONE, 1)); B.hline(bx + 8, ly, 3, R(BONE, 1))
    B.hline(bx + 1, by + 6, 2, R(BONE, 1))
    B.set(bx + 8, by + 1, R(RED, 3)); B.set(bx + 9, by + 1, R(RED, 3))          # illuminated initial
    B.vline(bx + 6, by + 6, 4, R(RED, 3))                          # ribbon hanging over the lip
    c.add(B)
    return make('lectern_book', c.done(), (gx, gy), footprint=(1, 1), tags=('work:read',))


def washtub():
    """Wash tub with soapy water, a washboard and a cloth over the rim."""
    c = Cv(72, 72, 36, 54)
    gx, gy = 36, 54
    c.base_shadow(23, 7, dx=4)
    L = c.layer()
    ry = 4.0
    cy1 = gy - ry + 0.5
    cy0 = cy1 - 7
    rx = lambda t: 11.0 - 1.0 * t  # noqa: E731
    cyl(L, gx, cy0, cy1, ry, rx, WOOD, staves=(-0.7, -0.35, 0.0, 0.35, 0.7))
    hoop(L, gx, cy0 + 2, rx(0.28), ry, 1, IRON, shift=1)
    hoop(L, gx, cy0 + 6, rx(0.85), ry, 1, IRON, shift=1)
    L.ellipse(gx, cy0, 11.0, ry, R(WOOD, 4))
    L.ellipse(gx, cy0 + 0.5, 9.6, ry - 1.0, R(WOOD, 0))
    L.ellipse(gx, cy0 + 1.0, 9.0, ry - 1.5, R(WATER, 3))
    for (i, j) in ((-6, 0), (-3, 1), (0, 0), (3, 2), (6, 1), (-1, 2), (4, 0), (-5, 2)):     # suds
        L.set(gx + i, int(cy0) + j, R(BONE, 4 if (i + j) % 2 == 0 else 5))
    for x in range(gx - 11, gx - 1):
        u = (x + 0.5 - gx) / 11.0
        L.set(x, math.ceil(cy0 - ry * math.sqrt(max(0, 1 - u * u)) - 0.5), R(WOOD, 5))
    c.add(L)
    Wb = c.layer()                                               # washboard leaning in the tub
    wx, wy = gx + 1, int(cy0) - 9
    Wb.rect(wx, wy, 8, 11, R(WOOD_L, 3))
    Wb.vline(wx, wy, 11, R(WOOD_L, 4)); Wb.vline(wx + 7, wy, 11, R(WOOD_L, 2)); Wb.hline(wx, wy, 8, R(WOOD_L, 5))
    for j in range(3, 10):
        Wb.hline(wx + 1, wy + j, 6, R(STEEL, 4 if j % 2 else 2))
    c.add(Wb)
    Cl = c.layer()                                               # wet cloth over the rim
    cx_, cy_ = gx - 10, int(cy0) - 1
    for i, t in enumerate((4, 3, 2, 3, 4, 3)):
        hh = 7 + (i % 2)
        for j in range(hh):
            Cl.set(cx_ + i, cy_ + j, R(RED, t - (1 if j >= hh - 1 else 0) + (1 if j == 0 else 0)))
    c.add(Cl)
    return make('washtub', c.done(), (gx, gy), footprint=(1, 1), tags=('water', 'camp'))


def build():
    return [campfire(), cooking_tripod_pot(), log_bench_h(), log_bench_v(), stool(), stump_seat(), chair(),
            map_table(), table_small(), lectern_book(), bedroll(), bedroll_rolled(), laundry_line(), washtub(),
            chopping_block_axe(), signpost_blank(), notice_board(), fence_h(), fence_v(), fence_post()]
