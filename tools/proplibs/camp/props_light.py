"""props_light: light sources and cloth in the wind (torch, brazier, lantern, banner, pennants)."""
import math

from props_kit import (Cv, make, R, rnd, cyl, cyl_tone, hoop, ring, wood_h, wood_v, dots, art, rope_line, flame,
                       sparks, WOOD, WOOD_D, WOOD_L, BARK, IRON, STEEL, STONE, CANVAS, STRAW, ROPE, WATER, BRASS,
                       RED, BONE, LEATHER, BLUE, GREEN, PARCH, FIRE, COAL, ASH, Img, col, mix, CLEAR)
from props_camp import _stone


# ----------------------------------------------------------------------------- torch on a pole
_TORCH_FRAMES = [
    [(0, 9, 14, -2.0), (2, 5, 8, 1.5)],
    [(0, 9, 16, 1.0), (-2, 5, 9, -1.5)],
    [(0, 9, 13, 2.5), (2, 5, 10, 2.0)],
    [(0, 9, 15, -1.0), (-2, 5, 7, -2.0)],
]
_TORCH_SPARKS = [[(-2, -19), (3, -15)], [(2, -21), (-4, -14)], [(4, -18), (0, -22)], [(-3, -20), (3, -13)]]


def torch_pole():
    frames = []
    for f in range(4):
        c = Cv(64, 104, 32, 88)
        gx, gy = 32, 88
        c.base_shadow(7, 5, dx=3)
        P = c.layer()
        wood_v(P, gx - 2, gy - 36, 3, 37, WOOD_D, 3, 5)
        for by in (gy - 31, gy - 11):                            # iron bands
            P.hline(gx - 2, by, 3, R(IRON, 3))
            P.set(gx - 2, by, R(IRON, 5))
            P.hline(gx - 2, by + 1, 3, R(IRON, 2))
        c.add(P)
        for sx, sy, w, h in ((gx - 5, gy - 1, 5, 4), (gx + 3, gy - 0.5, 5, 3)):
            S = c.layer()
            _stone(S, sx, sy, w, h)
            c.add(S)
        # iron cresset
        Cr = c.layer()
        Cr.blit(art(['3.3.3.3.2',
                     '345443322',
                     '3.4.3.3.2',
                     '3.4.3.3.2',
                     '.3443322.',
                     '..33322..',
                     '...332...'], IRON), gx - 5, gy - 43)
        c.add(Cr)
        Hd = c.layer()                                           # pitch-soaked head inside the basket
        dots(Hd, [(gx - 4 + i, gy - 41 + j) for i in (1, 3, 5) for j in (0, 1)], R(LEATHER, 1))
        dots(Hd, [(gx - 3, gy - 41), (gx + 1, gy - 40)], R(FIRE, 2))
        dots(Hd, [(gx - 1, gy - 41)], R(FIRE, 4))
        c.add(Hd, outline=False)
        F = c.layer()
        flame(F, gx - 0.5, gy - 43, _TORCH_FRAMES[f])
        sparks(F, [(gx + dx, gy - 43 + dy) for dx, dy in _TORCH_SPARKS[f]])
        c.add(F, outline=False)
        Fr = c.layer()                                           # front bars of the basket over the flame foot
        dots(Fr, [(gx - 5, gy - 43), (gx - 3, gy - 43), (gx - 1, gy - 43), (gx + 1, gy - 43), (gx + 3, gy - 43)], R(IRON, 2))
        c.add(Fr, outline=False)
        frames.append(c.done())
    return make('torch_pole', frames, (32, 88), light=(0, -46, 3.5, '#ff9a2e'), tags=('light', 'fire'))


# ----------------------------------------------------------------------------- brazier
_BRAZ_FRAMES = [
    [(0, 11, 13, -2.0), (-4, 6, 8, -1.0), (4, 6, 9, 2.0)],
    [(0, 11, 15, 1.0), (-4, 6, 9, -2.0), (4, 5, 7, 1.0)],
    [(0, 11, 12, 2.0), (-3, 6, 10, 1.0), (5, 6, 8, 2.0)],
    [(0, 11, 14, -1.0), (-5, 5, 7, -2.0), (3, 6, 10, -1.0)],
]
_BRAZ_SPARKS = [[(-3, -18), (4, -14)], [(3, -20), (-5, -13)], [(5, -17), (-1, -21)], [(-4, -19), (2, -15)]]


def brazier():
    frames = []
    for f in range(4):
        c = Cv(64, 88, 32, 72)
        gx, gy = 32, 72
        c.base_shadow(17, 6, dx=3)
        Lg = c.layer()                                           # three wrought legs
        Lg.vline(gx, gy - 13, 11, R(IRON, 2))
        for d in (-1, 1):
            for i in range(14):
                x = gx + d * (5 + (i * 3) // 13)
                Lg.set(x, gy - 13 + i, R(IRON, 4 if d < 0 else 3))
                Lg.set(x + 1, gy - 13 + i, R(IRON, 3 if d < 0 else 2))
            Lg.set(gx + d * 9 + (0 if d > 0 else 1), gy, R(IRON, 3))
        Lg.hline(gx - 6, gy - 6, 13, R(IRON, 3))                 # ring stay
        Lg.hline(gx - 6, gy - 5, 13, R(IRON, 1))
        c.add(Lg)
        B = c.layer()
        cy0, cy1 = gy - 20.0, gy - 14.0
        rx = lambda t: 9.5 - 4.5 * t ** 1.6  # noqa: E731
        cyl(B, gx, cy0, cy1, 2.6, rx, IRON)
        for sx in (gx - 5, gx - 1, gx + 3):                      # glowing vents
            B.vline(sx, int(cy0) + 3, 3, R(FIRE, 1 + (sx + f) % 2))
            B.set(sx, int(cy0) + 4, R(FIRE, 3))
        B.ellipse(gx, cy0, 9.5, 3.2, R(IRON, 4))
        B.ellipse(gx, cy0 + 0.3, 8.0, 2.3, R(COAL, 1))
        for i, (ex, ey) in enumerate(((-5, 0), (-2, 1), (1, 0), (4, 1), (6, 0), (-6, 1), (2, -1), (-3, -1))):
            B.set(gx + ex, int(cy0) + ey, R(FIRE, (1, 3, 2, 4, 2)[(i + f) % 5]))
        for x in range(gx - 9, gx - 1):
            u = (x + 0.5 - gx) / 9.5
            B.set(x, math.ceil(cy0 - 3.2 * math.sqrt(max(0, 1 - u * u)) - 0.5), R(IRON, 5))
        c.add(B)
        F = c.layer()
        flame(F, gx + 0.5, int(cy0) + 1, _BRAZ_FRAMES[f])
        sparks(F, [(gx + dx, int(cy0) + dy) for dx, dy in _BRAZ_SPARKS[f]])
        c.add(F, outline=False)
        Rm = c.layer()                                           # front lip of the bowl over the flame foot
        for x in range(gx - 9, gx + 10):
            u = (x + 0.5 - gx) / 9.5
            if abs(u) <= 1:
                yb = math.floor(cy0 + 3.2 * math.sqrt(1 - u * u) - 0.5)
                Rm.set(x, yb, R(IRON, cyl_tone(u) + 1))
        c.add(Rm, outline=False)
        frames.append(c.done())
    return make('brazier', frames, (32, 72), light=(0, -24, 3.0, '#ff9a2e'), tags=('light', 'fire'))


# ----------------------------------------------------------------------------- lantern on a post
def lantern_post():
    c = Cv(72, 104, 30, 88)
    gx, gy = 30, 88
    c.base_shadow(7, 5, dx=3)
    c.shadow(gx + 13, gy, 5, 2, 50)
    P = c.layer()
    wood_v(P, gx - 2, gy - 42, 4, 43, WOOD_D, 3, 8)
    P.set(gx - 2, gy - 42, CLEAR); P.set(gx + 1, gy - 42, CLEAR)
    c.add(P)
    for sx, sy, w, h in ((gx - 5, gy - 1, 5, 4), (gx + 4, gy - 0.5, 5, 3)):
        S = c.layer()
        _stone(S, sx, sy, w, h)
        c.add(S)
    A = c.layer()                                                # arm and brace
    wood_h(A, gx - 4, gy - 39, 19, 3, WOOD_D, 3, 4)
    for i in range(8):
        A.set(gx + 2 + i, gy - 29 - i, R(WOOD_D, 3))
        A.set(gx + 2 + i, gy - 28 - i, R(WOOD_D, 2))
    c.add(A)
    lx = gx + 11                                                 # lantern centre column
    Ch = c.layer()
    for i, y in enumerate(range(gy - 36, gy - 32)):
        Ch.set(lx, y, R(IRON, 4 if i % 2 == 0 else 2))
    c.add(Ch, outline=False)
    L = c.layer()
    ly = gy - 32
    L.blit(art(['...343...',
                '..34443..',
                '.3444332.',
                '344443322',
                '3.......2',
                '3.......2',
                '3.......2',
                '3.......2',
                '3.......2',
                '3.......2',
                '334443322',
                '.3333222.'], IRON), lx - 4, ly)
    # warm glass
    L.rect(lx - 3, ly + 4, 7, 6, R(FIRE, 3))
    L.rect(lx - 2, ly + 5, 5, 4, R(FIRE, 4))
    L.rect(lx - 1, ly + 5, 3, 3, R(FIRE, 5))
    L.set(lx, ly + 8, R(BONE, 4)); L.set(lx, ly + 9, R(BONE, 3))
    L.vline(lx - 1, ly + 4, 6, R(FIRE, 4)) if False else None
    L.vline(lx, ly + 4, 1, R(IRON, 2))
    for yy in range(ly + 4, ly + 10):                            # centre bar of the cage
        if yy not in (ly + 5, ly + 6, ly + 7):
            pass
    L.vline(lx + 2, ly + 4, 6, R(IRON, 3))
    L.vline(lx - 2, ly + 4, 6, R(IRON, 4))
    c.add(L)
    return make('lantern_post', c.done(), (gx, gy), light=(11, -25, 2.5, '#ffc94e'), tags=('light',))


# ----------------------------------------------------------------------------- banner
_TOWER = [
    '##.###.##',
    '##.###.##',
    '#########',
    '.#######.',
    '.#######.',
    '.#######.',
    '.###.###.',
    '.##...##.',
    '.##...##.',
    '.##...##.',
    '#########',
]


def banner_pole():
    frames = []
    fw, fh = 30, 23
    for f in range(3):
        c = Cv(88, 120, 26, 104)
        gx, gy = 26, 104
        c.base_shadow(7, 5, dx=3)
        P = c.layer()
        wood_v(P, gx - 2, gy - 64, 3, 65, WOOD_D, 3, 6)
        for by in (gy - 58, gy - 38, gy - 14):
            P.hline(gx - 2, by, 3, R(IRON, 3))
            P.set(gx - 2, by, R(IRON, 5))
        c.add(P)
        for sx, sy, w, h in ((gx - 5, gy - 1, 5, 4), (gx + 3, gy - 0.5, 6, 4), (gx - 1, gy + 1, 4, 3)):
            S = c.layer()
            _stone(S, sx, sy, w, h)
            c.add(S)
        Fn = c.layer()                                           # steel finial
        Fn.blit(art(['.5.', '.53', '453', '453', '.4.', 'dcb'], STEEL, BRASS), gx - 2, gy - 70)
        c.add(Fn)
        # the cloth: the hoist stays still, the fly end waves
        Fl = c.layer()
        x0, y0 = gx + 2, gy - 62
        ph = f / 3.0
        for i in range(fw):
            amp = 0.55 + 2.4 * (i / (fw - 1)) ** 2.2
            a = 2 * math.pi * (i / 19.0 - ph)
            dy = round(amp * math.sin(a))
            slope = math.cos(a)                                  # which way this fold faces
            k = 3 + (1 if slope < -0.4 else 0) - (1 if slope > 0.5 else 0)
            if i < 2:
                k = 3
            notch = max(0, i - (fw - 9)) * 1.3                   # swallowtail
            for j in range(fh):
                if notch and abs(j - (fh - 1) / 2) < notch:
                    continue
                kk = k
                if j == 0:
                    kk += 1
                if j >= fh - 2:
                    kk -= 1
                Fl.set(x0 + i, y0 + j + dy, R(RED, kk))
            if not notch:                                        # bone stripes along the top and bottom
                Fl.set(x0 + i, y0 + 2 + dy, R(BONE, 3 if k >= 3 else 2))
                Fl.set(x0 + i, y0 + fh - 3 + dy, R(BONE, 2 if k >= 3 else 1))
            mi = i - 6                                           # plain tower mark
            if 0 <= mi < 9:
                for mj, row in enumerate(_TOWER):
                    if row[mi] == '#':
                        Fl.set(x0 + i, y0 + 6 + mj + dy, R(BONE, 4 if k >= 3 else 3))
        c.add(Fl)
        Ty = c.layer()                                           # ties to the pole
        for ty in (gy - 61, gy - 41):
            Ty.hline(gx, ty, 3, R(ROPE, 3))
            Ty.set(gx + 1, ty + 1, R(ROPE, 1))
        c.add(Ty, outline=False)
        frames.append(c.done())
    return make('banner_pole', frames, (26, 104), tags=('flag', 'banner'))


# ----------------------------------------------------------------------------- pennant line
def pennant_line():
    c = Cv(136, 88, 68, 72)
    gx, gy = 68, 72
    xl, xr = gx - 30, gx + 30
    top = gy - 33
    c.shadow(xl + 3, gy, 5, 2.5, 80)
    c.shadow(xr + 3, gy, 5, 2.5, 80)
    for px_ in (xl, xr):
        P = c.layer()
        wood_v(P, px_ - 1, top, 3, 34, WOOD_D, 3, px_)
        P.rect(px_ - 1, top - 2, 3, 2, R(BRASS, 2))
        P.set(px_ - 1, top - 2, R(BRASS, 4))
        P.set(px_, top - 3, R(BRASS, 3))
        c.add(P)
        S = c.layer()
        _stone(S, px_ + 3, gy - 0.5, 5, 3)
        c.add(S)

    def ry(x):
        t = (x - xl) / (xr - xl)
        return top + 2 + round(6 * 4 * t * (1 - t))
    Rl = c.layer()
    for x in range(xl + 1, xr):
        Rl.set(x, ry(x), R(ROPE, 3 if x % 3 else 1))
    c.add(Rl, outline=False)
    ramps = [RED, BONE, BLUE, RED, BONE, BLUE, RED]
    for n, ramp in enumerate(ramps):
        Pn = c.layer()
        px_ = xl + 4 + n * 8
        sway = (0, 1, 0, -1, 0, 1, 0)[n]
        for j in range(9):
            w = 7 - (j * 7) // 9
            off = (7 - w) // 2 + (sway if j > 4 else 0)
            for i in range(w):
                k = 4 if i < w / 2 - 0.5 else 3 if i < w - 1 else 2
                if j == 0:
                    k = min(5, k + 1)
                Pn.set(px_ + off + i, ry(px_ + 3) + 1 + j, R(ramp, k))
        c.add(Pn)
    return make('pennant_line', c.done(), (gx, gy), footprint=(2, 1), tags=('flag',))


def build():
    return [torch_pole(), brazier(), lantern_post(), banner_pole(), pennant_line()]
