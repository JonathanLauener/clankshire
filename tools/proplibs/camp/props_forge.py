"""props_forge: the smith's corner (anvil, tool rack, quench trough, coal, grindstone, bellows)."""
import math

from props_kit import (Cv, make, R, rnd, cyl, cyl_tone, hoop, ring, wood_h, wood_v, dots, art, rope_line, flame,
                       WOOD, WOOD_D, WOOD_L, BARK, IRON, STEEL, STONE, CANVAS, STRAW, ROPE, WATER, BRASS,
                       RED, BONE, LEATHER, BLUE, GREEN, PARCH, FIRE, COAL, ASH, Img, col, mix, CLEAR)
from props_camp import _stump


# ----------------------------------------------------------------------------- anvil
_ANVIL = [
    '......45555555555555555554',
    '..445555444444444444444443',
    '334444443333333333333333332',
    '.22333333333333333333333221',
    '...2222333333333333332221..',
    '.......22443333333322......',
    '........2443333332211......',
    '........2443333332211......',
    '.......224433333332211.....',
    '.....22344333333333322211..',
    '.....12222222222222221111..',
]


def _hammer(L, x, y, flip=False):
    """Smith's hammer lying flat: head at (x, y), handle running to the right (or left)."""
    d = -1 if flip else 1
    L.rect(x - 1, y - 2, 4, 5, R(IRON, 3))
    L.hline(x - 1, y - 2, 4, R(IRON, 5))
    L.vline(x - 1, y - 2, 5, R(IRON, 4))
    L.vline(x + 2, y - 1, 4, R(IRON, 2))
    L.hline(x - 1, y + 2, 4, R(IRON, 1))
    for i in range(1, 11):
        L.set(x + (2 + i) * d + (0 if d > 0 else 1), y, R(WOOD_L, 3))
        L.set(x + (2 + i) * d + (0 if d > 0 else 1), y + 1, R(WOOD_L, 2))
    L.set(x + 12 * d + (0 if d > 0 else 1), y, R(WOOD_L, 4))


def anvil_stump():
    c = Cv(80, 80, 40, 62)
    gx, gy = 40, 62
    c.base_shadow(25, 8, dx=4)
    S = c.layer()
    top = _stump(S, gx, gy, 11.5, 7, 4.2, flare=1.0)
    c.add(S)
    A = c.layer()
    an = art(_ANVIL, IRON)
    ax, ay = gx - 13, int(top) - 9
    A.blit(an, ax, ay)
    # bright nicks on the face edge, hardy hole, worn horn
    A.set(ax + 9, ay, R(IRON, 5)); A.set(ax + 21, ay + 1, R(IRON, 1)); A.set(ax + 22, ay + 1, R(IRON, 1))
    A.set(ax + 2, ay + 2, R(IRON, 5)); A.set(ax + 3, ay + 2, R(IRON, 5))
    c.add(A)
    # glowing bar being worked on the face
    Hb = c.layer()
    Hb.hline(ax + 8, ay - 1, 8, R(FIRE, 2))
    Hb.hline(ax + 8, ay - 1, 5, R(FIRE, 4))
    Hb.hline(ax + 8, ay - 1, 2, R(FIRE, 5))
    Hb.hline(ax + 16, ay - 1, 4, R(IRON, 3))
    Hb.hline(ax + 8, ay, 8, R(FIRE, 1))
    Hb.hline(ax + 16, ay, 4, R(IRON, 2))
    c.add(Hb, outline=False)
    # sledge leaning against the stump
    H = c.layer()
    hx, hy = gx + 13, gy
    H.line(hx + 1, hy - 4, hx - 3, hy - 17, R(WOOD_L, 3))
    H.line(hx + 2, hy - 4, hx - 2, hy - 17, R(WOOD_L, 2))
    H.set(hx - 3, hy - 18, R(WOOD_L, 4)); H.set(hx - 2, hy - 18, R(WOOD_L, 3))
    H.rect(hx - 1, hy - 4, 7, 5, R(IRON, 3))
    H.hline(hx - 1, hy - 4, 7, R(IRON, 5))
    H.vline(hx - 1, hy - 4, 5, R(IRON, 4))
    H.vline(hx + 5, hy - 3, 4, R(IRON, 2))
    H.hline(hx, hy, 6, R(IRON, 1))
    c.add(H)
    return make('anvil_stump', c.done(), (gx, gy), light=(-1, -22, 0.8, '#ff9a2e'), tags=('work:forge', 'forge'))


# ----------------------------------------------------------------------------- tool rack
def _tongs(L, x, y, ln=15):
    """Hanging smith's tongs: jaws at the top (hooked over the rail), reins hanging down."""
    for i in range(ln):
        L.set(x - (1 if i > 4 else 0) - (1 if i > 10 else 0), y + 3 + i, R(IRON, 4))
        L.set(x + 1 + (1 if i > 4 else 0) + (1 if i > 10 else 0), y + 3 + i, R(IRON, 2))
    L.set(x, y + 3, R(IRON, 5)); L.set(x + 1, y + 3, R(IRON, 3))     # rivet
    L.set(x, y + 4, R(IRON, 1))
    dots(L, [(x - 1, y + 2), (x - 1, y + 1), (x, y)], R(IRON, 4))
    dots(L, [(x + 2, y + 2), (x + 2, y + 1), (x + 1, y)], R(IRON, 2))


def _hang_hammer(L, x, y, hw=7, hh=4, ln=14, ramp=WOOD_L):
    """Hammer hanging head-up: head centred on x, top row y."""
    L.rect(x - hw // 2, y, hw, hh, R(IRON, 3))
    L.hline(x - hw // 2, y, hw, R(IRON, 5))
    L.vline(x - hw // 2, y, hh, R(IRON, 4))
    L.vline(x + hw // 2, y + 1, hh - 1, R(IRON, 1))
    L.hline(x - hw // 2 + 1, y + hh - 1, hw - 1, R(IRON, 2))
    L.rect(x, y + hh, 2, ln, R(ramp, 3))
    L.vline(x, y + hh, ln, R(ramp, 4))
    L.vline(x + 1, y + hh + 1, ln - 1, R(ramp, 2))
    L.set(x, y + hh + ln - 1, R(ramp, 1)); L.set(x + 1, y + hh + ln - 1, R(ramp, 1))


def smith_tool_rack():
    c = Cv(96, 96, 48, 80)
    gx, gy = 48, 80
    c.shadow(gx + 4, gy, 21, 3, 80)
    xl, xr = gx - 18, gx + 16
    # back board between the posts (slatted) so the tools read against something
    Bd = c.layer()
    for i in range(3):
        wood_h(Bd, xl + 2, gy - 36 + i * 8, xr - xl, 7, WOOD_D, 2, 40 + i, end=False)
        Bd.hline(xl + 2, gy - 36 + i * 8 + 7, xr - xl, R(WOOD_D, 0))
    c.add(Bd)
    for px_ in (xl, xr):
        P = c.layer()
        wood_v(P, px_, gy - 39, 3, 40, WOOD, 3, px_)
        P.rect(px_ - 2, gy - 1, 7, 2, R(WOOD_D, 3))              # foot
        P.hline(px_ - 2, gy - 1, 7, R(WOOD_D, 4))
        c.add(P)
    Rl = c.layer()                                               # top rail with pegs
    wood_h(Rl, xl - 1, gy - 38, xr - xl + 5, 3, WOOD, 4, 5)
    c.add(Rl)
    Sh = c.layer()                                               # shelf
    wood_h(Sh, xl - 1, gy - 13, xr - xl + 5, 3, WOOD, 4, 8)
    Sh.hline(xl - 1, gy - 10, xr - xl + 5, R(WOOD_D, 1))
    c.add(Sh)
    T = c.layer(); _tongs(T, xl + 6, gy - 37, 15); c.add(T)
    T = c.layer(); _hang_hammer(T, xl + 14, gy - 34, 7, 4, 13); c.add(T)
    T = c.layer(); _hang_hammer(T, xl + 23, gy - 35, 9, 6, 15, WOOD); c.add(T)
    # file with a wooden grip
    T = c.layer()
    T.vline(xr - 4, gy - 34, 4, R(WOOD_L, 3)); T.vline(xr - 3, gy - 34, 4, R(WOOD_L, 2))
    T.vline(xr - 4, gy - 30, 11, R(STEEL, 4)); T.vline(xr - 3, gy - 30, 11, R(STEEL, 2))
    for yy in range(gy - 29, gy - 20, 2):
        T.set(xr - 4, yy, R(STEEL, 5))
    c.add(T)
    # horseshoes hanging from a peg on the post
    T = c.layer()
    hx, hy = xl + 29, gy - 33
    dots(T, [(hx, hy), (hx + 1, hy), (hx + 2, hy), (hx - 1, hy + 1), (hx + 3, hy + 1), (hx - 1, hy + 2),
             (hx + 3, hy + 2), (hx - 1, hy + 3), (hx + 3, hy + 3), (hx - 1, hy + 4), (hx + 3, hy + 4)], R(IRON, 4))
    dots(T, [(hx + 3, hy + 2), (hx + 3, hy + 3), (hx + 3, hy + 4)], R(IRON, 2))
    T.set(hx, hy, R(IRON, 5))
    c.add(T)
    # on the shelf: nails box, ingots
    T = c.layer()
    T.rect(xl + 4, gy - 17, 7, 4, R(WOOD_L, 2))
    T.hline(xl + 4, gy - 17, 7, R(WOOD_L, 4))
    T.hline(xl + 5, gy - 17, 5, R(IRON, 1))
    dots(T, [(xl + 6, gy - 17), (xl + 8, gy - 17)], R(STEEL, 4))
    c.add(T)
    for i, (ix, iy) in enumerate(((xl + 15, gy - 15), (xl + 21, gy - 15), (xl + 18, gy - 18))):
        T = c.layer()
        T.rect(ix, iy, 5, 2, R(STEEL, 3))
        T.hline(ix, iy, 5, R(STEEL, 5))
        T.set(ix + 4, iy + 1, R(STEEL, 1))
        c.add(T)
    # leather apron hanging from the right post
    Ap = c.layer()
    ax_ = xr - 6
    Ap.rect(ax_, gy - 12, 9, 10, R(LEATHER, 3))
    Ap.vline(ax_, gy - 12, 10, R(LEATHER, 4))
    Ap.vline(ax_ + 8, gy - 12, 10, R(LEATHER, 2))
    Ap.vline(ax_ + 3, gy - 10, 7, R(LEATHER, 2))
    Ap.vline(ax_ + 4, gy - 10, 6, R(LEATHER, 4))
    Ap.hline(ax_, gy - 3, 9, R(LEATHER, 1))
    Ap.rect(ax_ + 2, gy - 15, 5, 3, R(LEATHER, 3))
    Ap.hline(ax_ + 2, gy - 15, 5, R(LEATHER, 5))
    Ap.set(ax_, gy - 3, CLEAR)
    c.add(Ap)
    return make('smith_tool_rack', c.done(), (gx, gy), footprint=(1, 1), tags=('work:forge', 'forge'))


# ----------------------------------------------------------------------------- quench trough
def quench_trough():
    c = Cv(80, 72, 40, 56)
    gx, gy = 40, 56
    w, d, hf = 32, 9, 9
    x = gx - w // 2
    yf = gy - hf + 1 - 1
    yt = yf - d
    c.shadow(gx + 4, gy - 1, 19, 4.5)
    Ft = c.layer()
    for fx in (x + 2, x + w - 7):
        Ft.rect(fx, gy - 1, 5, 2, R(WOOD_D, 2))
        Ft.hline(fx, gy - 1, 5, R(WOOD_D, 3))
    c.add(Ft)
    L = c.layer()
    # rim and water
    L.rect(x, yt, w, d, R(WOOD, 4))
    L.hline(x, yt, w, R(WOOD, 5))
    L.vline(x, yt, d, R(WOOD, 5))
    L.vline(x + w - 1, yt, d, R(WOOD, 3))
    L.rect(x + 2, yt + 2, w - 4, d - 3, R(WATER, 1))
    L.hline(x + 2, yt + 2, w - 4, R(WATER, 0))                   # shadow of the rim on the water
    L.vline(x + 2, yt + 2, d - 3, R(WATER, 0))
    L.hline(x + 6, yt + 4, 6, R(WATER, 3))
    L.hline(x + 16, yt + 5, 5, R(WATER, 2))
    L.hline(x + 9, yt + 6, 4, R(WATER, 2))
    L.hline(x + 22, yt + 3, 3, R(WATER, 3))
    L.set(x + 7, yt + 4, R(WATER, 5)); L.set(x + 23, yt + 3, R(WATER, 4))
    # front planks
    for i in range(3):
        wood_h(L, x, yf + i * 3, w, 3, WOOD, 3 if i < 2 else 2, 60 + i, end=False)
    L.hline(x, yf, w, R(WOOD, 4))
    L.vline(x + w - 1, yf, hf, R(WOOD, 1))
    L.hline(x, yf + hf - 1, w, R(WOOD, 1))
    for bx in (x + 4, x + w - 7):                                # iron straps
        L.rect(bx, yt, 3, d + hf, R(IRON, 3))
        L.vline(bx, yt, d + hf, R(IRON, 4))
        L.vline(bx + 2, yt, d + hf, R(IRON, 2))
        L.rect(bx, yt + 2, 3, d - 3, R(WATER, 1))
        L.hline(bx, yt + 2, 3, R(WATER, 0))
        L.set(bx + 1, yt, R(IRON, 5)); L.set(bx + 1, yf + 1, R(IRON, 5)); L.set(bx + 1, yf + hf - 2, R(IRON, 1))
    c.add(L)
    # blade blank cooling in the water
    Bl = c.layer()
    Bl.line(x + 15, yt + 5, x + 24, yt - 4, R(STEEL, 4))
    Bl.line(x + 16, yt + 5, x + 25, yt - 4, R(STEEL, 2))
    Bl.set(x + 25, yt - 5, R(LEATHER, 2)); Bl.set(x + 26, yt - 5, R(LEATHER, 2)); Bl.set(x + 26, yt - 6, R(LEATHER, 3))
    Bl.set(x + 15, yt + 5, R(WATER, 4)); Bl.set(x + 14, yt + 5, R(WATER, 4)); Bl.set(x + 17, yt + 5, R(WATER, 4))
    c.add(Bl)
    St = c.layer()                                               # steam
    for sx, sy, a in ((x + 13, yt + 1, 110), (x + 12, yt - 1, 90), (x + 13, yt - 3, 60), (x + 19, yt, 100),
                      (x + 20, yt - 2, 70), (x + 19, yt - 4, 45)):
        St.set(sx, sy, (238, 232, 230, a))
    c.add(St, outline=False)
    return make('quench_trough', c.done(), (gx, gy), footprint=(1, 1), tags=('work:forge', 'forge', 'water'))


# ----------------------------------------------------------------------------- coal pile
def coal_pile_shovel():
    c = Cv(88, 80, 44, 62)
    gx, gy = 44, 62
    c.shadow(gx + 4, gy - 1, 18, 5)
    L = c.layer()
    blobs = [(gx, gy - 4, 14.5, 5.0), (gx - 1, gy - 8, 11.0, 5.0), (gx + 1, gy - 11.5, 7.0, 4.0), (gx - 1, gy - 14, 3.5, 2.2)]
    for b in blobs:
        L.ellipse(b[0], b[1], b[2], b[3], R(COAL, 0))
    r = rnd(77)
    mask = {(x, y) for y in range(gy - 18, gy + 2) for x in range(gx - 16, gx + 17) if L.get(x, y)[3]}
    row = 0
    for y in range(gy - 17, gy + 1, 3):                          # cobbled lumps, lit facet top-left
        row += 1
        for x in range(gx - 16 + (row % 2) * 2, gx + 16, 4):
            xx, yy = x + r.randint(-1, 1), y + r.randint(0, 1)
            w = r.choice((2, 3, 3))
            lit = (xx - gx) * 0.55 + (yy - (gy - 9)) < 0
            hi, mid, lo = (4, 3, 2) if lit else (3, 2, 1)
            cells = [(0, 0, hi), (1, 0, mid), (0, 1, mid), (1, 1, lo)] + ([(2, 0, mid), (2, 1, lo)] if w == 3 else [])
            for dx, dy, k in cells:
                if (xx + dx, yy + dy) in mask:
                    L.set(xx + dx, yy + dy, R(COAL, k))
            if lit and r.random() < 0.3 and (xx, yy) in mask:
                L.set(xx, yy, R(COAL, 5))
    c.add(L)
    Lo = c.layer()                                               # loose lumps
    for lx, ly in ((gx - 18, gy), (gx + 16, gy + 1), (gx + 10, gy + 2), (gx - 9, gy + 2)):
        Lo.rect(lx, ly - 1, 3, 2, R(COAL, 1))
        Lo.set(lx, ly - 1, R(COAL, 4))
        Lo.set(lx + 1, ly - 1, R(COAL, 3))
    c.add(Lo)
    # shovel stuck into the pile
    S = c.layer()
    S.line(gx + 3, gy - 12, gx + 12, gy - 30, R(WOOD, 4))
    S.line(gx + 4, gy - 12, gx + 13, gy - 30, R(WOOD, 2))
    S.hline(gx + 10, gy - 31, 6, R(WOOD, 4))                     # T-grip
    S.hline(gx + 10, gy - 30, 6, R(WOOD, 2))
    c.add(S)
    Bl = c.layer()
    Bl.rect(gx, gy - 14, 8, 6, R(IRON, 4))
    Bl.hline(gx, gy - 14, 8, R(STEEL, 4))
    Bl.vline(gx, gy - 14, 6, R(STEEL, 3))
    Bl.vline(gx + 7, gy - 13, 5, R(IRON, 2))
    Bl.vline(gx + 4, gy - 13, 4, R(IRON, 3))
    Bl.set(gx + 3, gy - 15, R(IRON, 4)); Bl.set(gx + 4, gy - 15, R(IRON, 3))
    c.add(Bl)
    Cv_ = c.layer()                                              # coal covering the blade's lower edge
    for lx, ly in ((gx - 1, gy - 9), (gx + 2, gy - 10), (gx + 6, gy - 9)):
        Cv_.rect(lx, ly, 3, 2, R(COAL, 2))
        Cv_.set(lx, ly, R(COAL, 4))
        Cv_.set(lx + 2, ly + 1, R(COAL, 1))
    c.add(Cv_)
    return make('coal_pile_shovel', c.done(), (gx, gy), footprint=(1, 1), tags=('work:forge', 'forge'))


# ----------------------------------------------------------------------------- grindstone
def grindstone():
    c = Cv(88, 88, 44, 70)
    gx, gy = 44, 70
    c.shadow(gx + 4, gy - 1, 19, 5)
    # far frame leg
    Bk = c.layer()
    wood_v(Bk, gx - 12, gy - 16, 3, 13, WOOD_D, 2, 3, cap=False)
    wood_v(Bk, gx + 10, gy - 16, 3, 13, WOOD_D, 2, 4, cap=False)
    c.add(Bk)
    # water box under the wheel
    Tr = c.layer()
    Tr.rect(gx - 11, gy - 12, 22, 3, R(WATER, 1))
    Tr.hline(gx - 8, gy - 11, 5, R(WATER, 3))
    Tr.hline(gx + 2, gy - 11, 4, R(WATER, 2))
    c.add(Tr, outline=False)
    # the wheel: rim thickness on top, round face towards us
    W = c.layer()
    cx, cy, r = gx + 0.0, gy - 19.0, 10.0
    W.ellipse(cx, cy - 3, r, r, R(STONE, 4))
    for xx in range(int(cx - r), int(cx + r)):                   # rim: lit top, ticks across the tread
        u = (xx + 0.5 - cx) / r
        yt = math.ceil(cy - 3 - r * math.sqrt(max(0, 1 - u * u)) - 0.5)
        W.set(xx, yt, R(STONE, 5))
        if int(xx) % 3 == 0:
            W.set(xx, yt + 1, R(STONE, 3))
            W.set(xx, yt + 2, R(STONE, 3))
    W.ellipse(cx, cy, r, r, R(STONE, 2))
    for yy in range(int(cy - r), int(cy + r) + 1):
        for xx in range(int(cx - r), int(cx + r) + 1):
            dx, dy = xx + 0.5 - cx, yy + 0.5 - cy
            d = math.hypot(dx, dy)
            if d <= r - 1.0:
                k = 3
                if (dx + dy) < -r * 0.55:
                    k = 4
                elif (dx + dy) > r * 0.7:
                    k = 2
                if 5.0 < d < 6.0 and (dx + dy) < 0:
                    k += 1                                       # worn groove catching light
                if 5.0 < d < 6.0 and (dx + dy) >= 0:
                    k -= 1
                W.set(xx, yy, R(STONE, k))
    rr = rnd(5)
    for _ in range(14):                                          # grit
        a, d = rr.random() * 6.283, rr.random() * (r - 2)
        W.set(int(cx + math.cos(a) * d), int(cy + math.sin(a) * d), R(STONE, rr.choice((2, 5))))
    # axle hub and crank
    W.ellipse(cx, cy, 2.2, 2.2, R(IRON, 3))
    W.set(int(cx - 1), int(cy - 1), R(IRON, 5))
    W.set(int(cx), int(cy), R(IRON, 1))
    c.add(W)
    # near frame: beam and legs
    Fr = c.layer()
    wood_h(Fr, gx - 14, gy - 13, 28, 4, WOOD, 3, 12)
    Fr.hline(gx - 14, gy - 13, 28, R(WOOD, 5))
    for lx, d in ((gx - 13, -1), (gx + 10, 1)):
        for i in range(10):
            xx = lx + (d * i) // 4
            Fr.rect(xx, gy - 9 + i, 3, 1, R(WOOD, 3))
            Fr.set(xx, gy - 9 + i, R(WOOD, 4))
            Fr.set(xx + 2, gy - 9 + i, R(WOOD, 2))
    Fr.rect(gx - 11, gy - 4, 22, 2, R(WOOD_D, 3))               # stretcher
    Fr.hline(gx - 11, gy - 4, 22, R(WOOD_D, 4))
    c.add(Fr)
    Cr = c.layer()                                               # crank handle
    Cr.hline(int(cx) + 2, int(cy), 12, R(IRON, 4))
    Cr.hline(int(cx) + 2, int(cy) + 1, 12, R(IRON, 2))
    Cr.vline(int(cx) + 13, int(cy), 6, R(IRON, 3))
    Cr.rect(int(cx) + 12, int(cy) + 5, 6, 2, R(WOOD_L, 3))
    Cr.hline(int(cx) + 12, int(cy) + 5, 6, R(WOOD_L, 4))
    c.add(Cr)
    return make('grindstone', c.done(), (gx, gy), footprint=(1, 1), tags=('work:forge', 'work:sharpen', 'forge'))


# ----------------------------------------------------------------------------- bellows
def bellows():
    """Smith's bellows on a low trestle, seen from the side, nozzle pointing left (towards a furnace)."""
    c = Cv(88, 72, 44, 56)
    gx, gy = 44, 56
    c.shadow(gx + 4, gy - 1, 19, 4.5)
    Lg = c.layer()                                               # trestle
    for lx in (gx - 10, gx + 8):
        wood_v(Lg, lx, gy - 9, 3, 10, WOOD_D, 3, lx, cap=False)
    Lg.rect(gx - 7, gy - 5, 15, 2, R(WOOD_D, 2))
    Lg.hline(gx - 7, gy - 5, 15, R(WOOD_D, 3))
    c.add(Lg)
    x0, x1 = gx - 12, gx + 12                                    # hinge (nozzle end) .. open end
    yb = gy - 11                                                 # top row of the lower board
    Lt = c.layer()                                               # leather lung, pleated
    for x in range(x0 + 1, x1):
        t = (x - x0) / (x1 - x0)
        top = yb - round(2 + t * 13)
        fold = (x - x0) % 4
        for y in range(top, yb + 1):
            v = (y - top) / max(1, yb - top)
            k = 3 if v < 0.55 else 2
            if fold == 0:
                k -= 1
            elif fold == 1:
                k += 1
            Lt.set(x, y, R(LEATHER, k))
    c.add(Lt)
    Bt = c.layer()                                               # lower board
    wood_h(Bt, x0 - 1, yb, x1 - x0 + 4, 3, WOOD, 3, 4)
    c.add(Bt)
    Tp = c.layer()                                               # upper board, tilted up to the right
    for x in range(x0, x1 + 3):
        t = (x - x0) / (x1 - x0)
        y = yb - round(3 + t * 13)
        Tp.set(x, y - 1, R(WOOD, 5))
        Tp.set(x, y, R(WOOD, 4))
        Tp.set(x, y + 1, R(WOOD, 2))
    for sx in (x0 + 5, x0 + 12, x0 + 19):                        # brass tacks holding the leather
        t = (sx - x0) / (x1 - x0)
        Tp.set(sx, yb - round(3 + t * 13) + 1, R(BRASS, 3))
    c.add(Tp)
    N = c.layer()                                                # iron nozzle
    N.rect(x0 - 9, yb - 1, 9, 3, R(IRON, 3))
    N.hline(x0 - 9, yb - 1, 9, R(IRON, 5))
    N.hline(x0 - 9, yb + 1, 9, R(IRON, 2))
    N.set(x0 - 9, yb, R(IRON, 0))
    N.vline(x0 - 1, yb - 2, 5, R(IRON, 4))
    N.set(x0 - 1, yb - 2, R(IRON, 5))
    c.add(N)
    H = c.layer()                                                # the two handles
    wood_h(H, x1 + 2, yb, 8, 2, WOOD_L, 3, 4)
    for i in range(8):
        H.set(x1 + 3 + i, yb - 17 - i // 3, R(WOOD_L, 4))
        H.set(x1 + 3 + i, yb - 16 - i // 3, R(WOOD_L, 2))
    c.add(H)
    return make('bellows', c.done(), (gx, gy), footprint=(1, 1), tags=('work:forge', 'forge'))


def build():
    return [anvil_stump(), smith_tool_rack(), quench_trough(), coal_pile_shovel(), grindstone(), bellows()]
