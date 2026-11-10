"""props_store: storage and supplies (barrels, crates, sacks, hay, cart, chests, firewood, keg, bucket)."""
import math

from props_kit import (Cv, make, R, rnd, cyl, cyl_tone, hoop, ring, wood_h, wood_v, dots, art, rope_line,
                       WOOD, WOOD_D, WOOD_L, BARK, IRON, STEEL, CANVAS, STRAW, ROPE, WATER, BRASS, RED, BONE,
                       LEATHER, BLUE, Img, col, mix, CLEAR)


# ----------------------------------------------------------------------------- barrels
def _barrel_part(L, cx, gy, h=17, r0=8.0, bulge=1.4, ry=3.5, ramp=WOOD, lid=True, water=False):
    """Upright barrel with its base on row gy. Returns the centre row of the top ellipse."""
    cy1 = gy - ry + 0.5
    cy0 = cy1 - h
    rx = lambda t: r0 + bulge * math.sin(math.pi * t)  # noqa: E731
    cyl(L, cx, cy0, cy1, ry, rx, ramp, staves=(-0.62, -0.2, 0.22, 0.6))
    # lit top edge of the staves just under the rim
    for k, t in enumerate((0.2, 0.8)):
        hoop(L, cx, cy0 + h * t, rx(t) + 0.1, ry, 2, IRON, shift=1)
    # a few dents / grain flecks
    L.set(int(cx - r0 * 0.4), int(cy0 + h * 0.5 + 2), R(ramp, 5))
    L.set(int(cx - r0 * 0.4), int(cy0 + h * 0.5 + 3), R(ramp, 5))
    L.set(int(cx + r0 * 0.45), int(cy0 + h * 0.55 + 3), R(ramp, 1))
    # top
    L.ellipse(cx, cy0, r0, ry, R(ramp, 4))
    if lid:
        L.ellipse(cx, cy0 + 0.5, r0 - 1.5, ry - 1.0, R(ramp, 2))
        L.ellipse(cx + 0.5, cy0 + 1.0, r0 - 2.5, ry - 1.5, R(ramp, 3))
        for dx in (-3, 2):
            L.vline(int(cx + dx), int(cy0 - 1), 3, R(ramp, 2))
        L.set(int(cx + 4), int(cy0 + 1), R(ramp, 1))            # bung
    else:
        L.ellipse(cx, cy0 + 0.5, r0 - 1.5, ry - 1.0, R(ramp, 0))
        if water:
            L.ellipse(cx, cy0 + 1.0, r0 - 2.0, ry - 1.5, R(WATER, 2))
            L.hline(int(cx - 4), int(cy0 + 1), 3, R(WATER, 4))
            L.hline(int(cx + 1), int(cy0 + 2), 3, R(WATER, 3))
            L.set(int(cx - 2), int(cy0), R(WATER, 5))
    # rim highlight on the lit side
    for x in range(int(cx - r0), int(cx - 1)):
        u = (x + 0.5 - cx) / r0
        y = math.ceil(cy0 - ry * math.sqrt(max(0, 1 - u * u)) - 0.5)
        L.set(x, y, R(ramp, 5))
    return cy0


def barrel():
    c = Cv(64, 64, 32, 50)
    c.base_shadow(19, 7, dx=4)
    L = c.layer()
    _barrel_part(L, 32, 50)
    c.add(L)
    return make('barrel', c.done(), (32, 50), tags=('storage',))


def barrel_water():
    c = Cv(64, 64, 32, 50)
    c.base_shadow(19, 7, dx=4)
    L = c.layer()
    cy0 = _barrel_part(L, 32, 50, lid=False, water=True)
    c.add(L)
    # ladle hooked over the rim
    D = c.layer()
    D.line(37, int(cy0) - 1, 41, int(cy0) - 7, R(WOOD, 4))
    D.set(42, int(cy0) - 8, R(WOOD, 5))
    c.add(D)
    return make('barrel_water', c.done(), (32, 50), tags=('storage', 'water'))


def barrel_lying():
    c = Cv(72, 64, 36, 50)
    gx, gy = 36, 50
    c.shadow(gx + 3, gy - 1, 17, 4.5)
    L = c.layer()
    # horizontal cylinder: axis along x, the left head faces us a little
    cy = gy - 9.0
    x0, x1 = gx - 9.0, gx + 10.0
    rxc = 4.0
    for x in range(int(x0 - rxc) - 1, int(x1 + rxc) + 2):
        t = min(1.0, max(0.0, (x + 0.5 - x0) / (x1 - x0)))
        ry = 7.0 + 1.5 * math.sin(math.pi * t)
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            v = (y + 0.5 - cy) / ry
            if abs(v) > 1:
                continue
            if x + 0.5 < x0:
                continue
            if x + 0.5 > x1 and ((x + 0.5 - x1) / rxc) ** 2 + ((y + 0.5 - cy) / 7.0) ** 2 > 1:
                continue
            k = cyl_tone(v)
            if any(abs((y + 0.5 - cy) - s * ry) < 0.5 for s in (-0.62, -0.2, 0.25, 0.66)):
                k -= 1
            L.set(x, y, R(WOOD, k))
    # hoops: ")" arcs
    for hx, ryh in ((x0 + 3.5, 7.7), (x1 - 3.5, 7.7)):
        for y in range(int(cy - ryh) - 1, int(cy + ryh) + 2):
            v = (y + 0.5 - cy) / ryh
            if abs(v) > 1:
                continue
            xb = math.floor(hx + rxc * math.sqrt(1 - v * v) - 0.5)
            L.set(xb, y, R(IRON, cyl_tone(v) + 1))
            L.set(xb - 1, y, R(IRON, cyl_tone(v) + 0))
    # left head: rim, recessed boards
    L.ellipse(x0, cy, rxc, 7.0, R(WOOD, 4))
    L.ellipse(x0 + 0.2, cy, rxc - 1.2, 5.8, R(WOOD, 2))
    L.ellipse(x0 + 0.6, cy + 0.3, rxc - 1.8, 5.0, R(WOOD, 3))
    L.vline(int(x0), int(cy - 4), 9, R(WOOD, 2))
    L.vline(int(x0 + 1), int(cy - 3), 3, R(WOOD, 4))
    for y in range(int(cy - 6), int(cy)):
        v = (y + 0.5 - cy) / 7.0
        L.set(math.ceil(x0 - rxc * math.sqrt(max(0, 1 - v * v)) - 0.5), y, R(WOOD, 5))
    L.set(int(x0 + 1), int(cy + 2), R(WOOD, 1))                 # bung
    c.add(L)
    # chocks
    W = c.layer()
    for wx in (gx - 9, gx + 7):
        W.rect(wx, gy - 1, 5, 2, R(WOOD_D, 3))
        W.hline(wx + 1, gy - 2, 3, R(WOOD_D, 4))
    c.add(W)
    return make('barrel_lying', c.done(), (gx, gy), tags=('storage',))


# ----------------------------------------------------------------------------- crates
def _crate_part(L, x, gy, w=20, hf=14, ht=7, ramp=WOOD, style='diag', seed=1):
    """Crate with its front bottom-left corner at (x, gy)."""
    yt = gy - hf - ht + 1          # top row of the top face
    yf = gy - hf + 1               # top row of the front face
    r = rnd(seed)
    # --- top face: lid boards running into the depth inside a frame
    L.rect(x, yt, w, ht, R(ramp, 4))
    n = max(3, w // 5)
    for i in range(1, n):
        L.vline(x + round(i * w / n), yt + 1, ht - 2, R(ramp, 3))
    for _ in range(max(2, w // 6)):
        L.set(x + r.randint(2, w - 3), yt + r.randint(2, ht - 3), R(ramp, 3))
    L.hline(x, yt, w, R(ramp, 5))
    L.vline(x, yt, ht, R(ramp, 5))
    L.vline(x + w - 1, yt + 1, ht - 1, R(ramp, 3))
    L.hline(x + 1, yt + ht - 1, w - 2, R(ramp, 5))                # front edge of the lid catches light
    L.set(x + 1, yt + 1, R(IRON, 2)); L.set(x + w - 2, yt + 1, R(IRON, 2))
    # --- front face: recessed slats inside a frame
    L.rect(x, yf, w, hf, R(ramp, 2))
    ns = max(3, (w - 6) // 4)
    for i in range(1, ns):
        L.vline(x + 3 + round(i * (w - 6) / ns), yf + 3, hf - 6, R(ramp, 1))
    for _ in range(3):
        gx = x + r.randint(4, w - 5)
        L.vline(gx, yf + r.randint(4, hf - 7), 2, R(ramp, 3))
    L.hline(x + 3, yf + 3, w - 6, R(ramp, 1))                    # shadow under the top rail
    L.vline(x + 3, yf + 3, hf - 6, R(ramp, 1))
    if style == 'diag':
        for i in range(w - 6):
            yy = gy - 3 - round(i * (hf - 7) / (w - 7))
            L.set(x + 3 + i, yy, R(ramp, 4))
            L.set(x + 3 + i, yy + 1, R(ramp, 3))
            if yy + 2 <= gy - 3:
                L.set(x + 3 + i, yy + 2, R(ramp, 1))
    elif style == 'cross':
        for i in range(w - 6):
            t = i / (w - 7)
            ya = gy - 3 - round(t * (hf - 7))
            yb = yf + 3 + round(t * (hf - 7))
            L.set(x + 3 + i, yb, R(ramp, 3))
            L.set(x + 3 + i, ya, R(ramp, 4))
    elif style == 'band':                                        # painted red marking band
        L.rect(x + 3, yf + hf // 2 - 1, w - 6, 3, R(RED, 2))
        L.hline(x + 3, yf + hf // 2 - 1, w - 6, R(RED, 3))
        for i in range(1, ns):
            L.set(x + 3 + round(i * (w - 6) / ns), yf + hf // 2, R(RED, 1))
    # frame
    wood_h(L, x, yf, w, 3, ramp, 3, seed, end=False)
    wood_h(L, x, gy - 2, w, 3, ramp, 3, seed + 1, end=False)
    L.hline(x, gy, w, R(ramp, 1))
    for sx in (x, x + w - 3):
        L.rect(sx, yf, 3, hf, R(ramp, 3))
        L.vline(sx, yf, hf, R(ramp, 4))
        L.vline(sx + 2, yf + 1, hf - 1, R(ramp, 2))
    L.hline(x, yf, w, R(ramp, 4))
    L.vline(x + w - 1, yf, hf, R(ramp, 1))
    # nails
    for nx, ny in ((x + 1, yf + 1), (x + w - 2, yf + 1), (x + 1, gy - 1), (x + w - 2, gy - 1)):
        L.set(nx, ny, R(IRON, 2))
    return yt


def crate():
    c = Cv(64, 64, 32, 50)
    c.shadow(32 + 4, 49, 12, 4)
    c.shadow_rect(24, 47, 20, 5)
    L = c.layer()
    _crate_part(L, 22, 50, 20, 14, 7, WOOD, 'diag', 3)
    c.add(L)
    return make('crate', c.done(), (32, 50), tags=('storage',))


def crate_stack():
    c = Cv(96, 96, 48, 80)
    gx, gy = 48, 80
    c.shadow(gx + 4, gy - 2, 23, 6)
    A = c.layer()
    _crate_part(A, gx - 20, gy - 3, 22, 15, 8, WOOD, 'cross', 5)
    c.add(A)
    B = c.layer()
    _crate_part(B, gx + 1, gy, 19, 13, 7, WOOD_D, 'diag', 9)
    c.add(B)
    C = c.layer()
    yt = _crate_part(C, gx - 16, gy - 18, 18, 12, 7, WOOD_L, 'band', 12)
    c.add(C)
    # a small sack and a coil of rope on top
    D = c.layer()
    _sack(D, gx - 10, yt + 1.5, 5.5, 3.5)
    _weave(D, CANVAS)
    c.add(D)
    E = c.layer()
    ex, ey = gx + 9, gy - 15
    E.ellipse(ex + 0.5, ey + 0.5, 4.5, 2.5, R(ROPE, 2))
    E.ellipse(ex + 0.5, ey + 0.5, 2.0, 0.9, R(ROPE, 0))
    for i, (dx, dy) in enumerate(((-3, 0), (-2, -1), (0, -2), (2, -2), (4, -1), (4, 1), (2, 2), (0, 2), (-2, 2))):
        E.set(ex + dx, ey + dy, R(ROPE, 4 if i % 2 == 0 and dy <= 0 else 3 if dy <= 0 else 1))
    E.set(ex + 5, ey + 2, R(ROPE, 2)); E.set(ex + 6, ey + 3, R(ROPE, 3)); E.set(ex + 6, ey + 4, R(ROPE, 1))
    c.add(E)
    return make('crate_stack', c.done(), (gx, gy), footprint=(2, 1), tags=('storage',))


# ----------------------------------------------------------------------------- sacks
def _sack(L, cx, cy, rx, ry, ramp=CANVAS, seam=True):
    """A bulging lying sack as a shaded blob."""
    L.ellipse(cx, cy, rx, ry, R(ramp, 1))
    L.ellipse(cx - 0.6, cy - 0.7, rx - 0.6, ry - 0.7, R(ramp, 2))
    L.ellipse(cx - 1.0, cy - 1.0, rx - 1.6, ry - 1.4, R(ramp, 3))
    L.ellipse(cx - rx * 0.3, cy - ry * 0.34, rx * 0.5, ry * 0.4, R(ramp, 4))
    L.set(int(cx - rx * 0.5), int(cy - ry * 0.5), R(ramp, 5))
    L.set(int(cx - rx * 0.5) + 1, int(cy - ry * 0.5), R(ramp, 5))
    if seam:
        for i in range(int(-rx * 0.6), int(rx * 0.75), 2):
            L.set(int(cx + i), int(cy + ry * 0.3), R(ramp, 1))


def _sack_up(L, cx, gy, w=12, h=14, ramp=CANVAS):
    """Standing tied sack with its base on row gy."""
    cy = gy - h * 0.40
    L.ellipse(cx, cy, w / 2, h * 0.42, R(ramp, 1))
    L.ellipse(cx - 0.6, cy - 0.6, w / 2 - 0.7, h * 0.42 - 0.7, R(ramp, 2))
    L.ellipse(cx - 1.0, cy - 0.8, w / 2 - 1.7, h * 0.42 - 1.5, R(ramp, 3))
    L.ellipse(cx - w * 0.18, cy - h * 0.12, w * 0.2, h * 0.2, R(ramp, 4))
    L.rect(int(cx - w / 2 + 2), gy - 2, w - 4, 3, R(ramp, 2))
    L.hline(int(cx - w / 2 + 3), gy, w - 6, R(ramp, 1))
    # tied neck with flared ears
    ny = int(gy - h * 0.80)
    L.rect(int(cx - 2), ny, 4, 2, R(ramp, 3))
    L.rect(int(cx - 3), ny - 3, 7, 3, R(ramp, 3))
    L.hline(int(cx - 3), ny - 3, 7, R(ramp, 5))
    L.set(int(cx - 3), ny - 3, CLEAR); L.set(int(cx + 3), ny - 3, CLEAR)
    L.set(int(cx), ny - 3, R(ramp, 2)); L.set(int(cx), ny - 2, R(ramp, 1))
    L.set(int(cx + 3), ny - 1, R(ramp, 1)); L.set(int(cx + 2), ny - 2, R(ramp, 2))
    L.hline(int(cx - 2), ny, 4, R(ROPE, 1))
    L.set(int(cx - 2), ny, R(ROPE, 3))
    L.set(int(cx - 3), ny + 1, R(ROPE, 2)); L.set(int(cx - 3), ny + 2, R(ROPE, 1))        # loose end of the tie
    # folds fanning out below the tie
    L.vline(int(cx - 2), ny + 2, 3, R(ramp, 2))
    L.vline(int(cx + 1), ny + 2, 4, R(ramp, 2))
    L.set(int(cx + 3), ny + 4, R(ramp, 1))
    L.set(int(cx - 1), ny + 2, R(ramp, 4))


def sack_pile():
    c = Cv(80, 80, 40, 64)
    gx, gy = 40, 64
    c.shadow(gx + 3, gy - 1, 19, 5)
    A = c.layer()
    _sack(A, gx - 4, gy - 5, 9.5, 5.5)
    _weave(A, CANVAS)
    c.add(A)
    B = c.layer()
    _sack(B, gx + 8, gy - 4.5, 8.5, 5.0, CANVAS)
    _weave(B, CANVAS)
    B.rect(gx + 9, gy - 7, 4, 3, R(BLUE, 2))                     # sewn-on patch
    B.hline(gx + 9, gy - 7, 4, R(BLUE, 3))
    B.set(gx + 8, gy - 6, R(CANVAS, 1)); B.set(gx + 13, gy - 6, R(CANVAS, 1)); B.set(gx + 10, gy - 4, R(CANVAS, 1))
    c.add(B)
    C = c.layer()
    _sack(C, gx + 3, gy - 12, 9.0, 5.0)
    _weave(C, CANVAS)
    # tied end sticking out to the right
    C.rect(gx + 11, gy - 14, 2, 3, R(CANVAS, 3))
    C.vline(gx + 11, gy - 14, 3, R(ROPE, 1))
    C.rect(gx + 13, gy - 15, 2, 5, R(CANVAS, 3))
    C.set(gx + 13, gy - 15, R(CANVAS, 5)); C.set(gx + 14, gy - 15, R(CANVAS, 4))
    C.set(gx + 14, gy - 11, R(CANVAS, 1)); C.set(gx + 13, gy - 13, R(CANVAS, 2))
    c.add(C)
    D = c.layer()
    _sack_up(D, gx - 12, gy, 13, 17)
    _weave(D, CANVAS)
    c.add(D)
    G = c.layer()                                                # spilled grain
    dots(G, [(gx + 17, gy + 1), (gx + 19, gy), (gx + 16, gy + 2), (gx + 20, gy + 2), (gx + 18, gy + 2)], R(STRAW, 4))
    dots(G, [(gx + 18, gy + 1), (gx + 21, gy + 1)], R(STRAW, 2))
    c.add(G, outline=False)
    return make('sack_pile', c.done(), (gx, gy), footprint=(1, 1), tags=('storage',))


# ----------------------------------------------------------------------------- hay
def hay_bale():
    c = Cv(80, 64, 40, 50)
    gx, gy = 40, 50
    c.shadow(gx + 4, gy - 1, 17, 4.5)
    L = c.layer()
    w, ht, hf = 27, 8, 12
    x = gx - w // 2
    yt, yf = gy - hf - ht + 1, gy - hf + 1
    r = rnd(4)
    cords = (x + 6, x + 19)
    # top face: pale, strands running left-right
    L.rect(x, yt, w, ht, R(STRAW, 4))
    for _ in range(30):
        sx, sy = x + r.randint(0, w - 4), yt + r.randint(1, ht - 1)
        L.hline(sx, sy, r.randint(2, 5), R(STRAW, r.choice((3, 5, 5, 5))))
    L.hline(x, yt, w, R(STRAW, 5))
    L.hline(x + 1, yt + ht - 1, w - 2, R(STRAW, 5))              # front edge catches the light
    # front face: pressed flakes
    L.rect(x, yf, w, hf, R(STRAW, 3))
    for j in range(hf):
        for i in range(w):
            v = r.random()
            if j % 3 == 2 and v < 0.7:
                L.set(x + i, yf + j, R(STRAW, 1 if v < 0.25 else 2))
            elif v < 0.16:
                L.set(x + i, yf + j, R(STRAW, 4))
            elif v < 0.30:
                L.set(x + i, yf + j, R(STRAW, 2))
    L.hline(x, gy, w, R(STRAW, 1))
    L.hline(x, gy - 1, w, R(STRAW, 2))
    L.vline(x + w - 1, yf, hf, R(STRAW, 1))
    L.vline(x + w - 2, yf, hf, R(STRAW, 2))
    L.vline(x, yf, hf, R(STRAW, 4))
    # binding cords biting into the bale
    for bx in cords:
        L.vline(bx, yt, ht + hf, R(ROPE, 0))
        L.vline(bx + 1, yt + 1, ht - 1, R(STRAW, 3))
        L.vline(bx - 1, yt + 1, ht - 1, R(STRAW, 5))
        L.vline(bx + 1, yf, hf, R(STRAW, 1))
        L.vline(bx - 1, yf, hf - 1, R(STRAW, 4))
        L.set(bx, yt, CLEAR)
        L.set(bx, gy, CLEAR)
        L.set(bx, yt + 1, R(ROPE, 2)); L.set(bx, yf, R(ROPE, 2))
    for cx_, cy_ in ((x, yt), (x + w - 1, yt), (x, gy), (x + w - 1, gy)):
        L.set(cx_, cy_, CLEAR)
    c.add(L)
    S = c.layer()                                                # loose straws
    dots(S, [(x - 1, yf + 3), (x - 2, yf + 4), (x + w, yt + 2), (x + w + 1, yt + 1), (x + 10, yt - 1), (x + 11, yt - 2),
             (x + 22, yt - 1), (x + 3, yt - 1)], R(STRAW, 4))
    dots(S, [(x - 3, gy + 1), (x - 2, gy + 1), (x + 4, gy + 2), (x + 5, gy + 2), (x + 6, gy + 1), (x + w + 2, gy),
             (x + w + 3, gy - 1), (x + 15, gy + 2), (x + 16, gy + 2), (x + 23, gy + 1)], R(STRAW, 3))
    c.add(S, outline=False)
    return make('hay_bale', c.done(), (gx, gy), tags=('storage',))


# ----------------------------------------------------------------------------- bucket
def _bucket_part(L, cx, gy, water=True, h=8, r0=5.5, r1=4.5, ramp=WOOD):
    ry = 2.5
    cy1 = gy - ry + 0.5
    cy0 = cy1 - h
    rx = lambda t: r0 + (r1 - r0) * t  # noqa: E731
    cyl(L, cx, cy0, cy1, ry, rx, ramp, staves=(-0.5, 0.0, 0.5))
    hoop(L, cx, cy0 + 2, rx(0.25), ry, 1, IRON, shift=1)
    hoop(L, cx, cy0 + 6, rx(0.75), ry, 1, IRON, shift=1)
    L.ellipse(cx, cy0, r0, ry, R(ramp, 4))
    L.ellipse(cx, cy0 + 0.5, r0 - 1.2, ry - 0.8, R(ramp, 0))
    if water:
        L.ellipse(cx, cy0 + 0.8, r0 - 1.6, ry - 1.2, R(WATER, 2))
        L.hline(int(cx - 2), int(cy0 + 0.5), 2, R(WATER, 4))
    L.set(int(cx - r0 + 1), int(cy0 - 1), R(ramp, 5))
    L.set(int(cx - r0 + 2), int(cy0 - 2), R(ramp, 5))
    return cy0


def bucket():
    c = Cv(48, 48, 24, 36)
    c.base_shadow(11, 5, dx=3)
    L = c.layer()
    cy0 = _bucket_part(L, 24, 36)
    c.add(L)
    H = c.layer()                                                # bail handle
    pts = [(18, int(cy0) - 1), (18, int(cy0) - 3), (19, int(cy0) - 5), (20, int(cy0) - 6), (21, int(cy0) - 7),
           (22, int(cy0) - 7), (23, int(cy0) - 7), (24, int(cy0) - 7), (25, int(cy0) - 7), (26, int(cy0) - 7),
           (27, int(cy0) - 6), (28, int(cy0) - 5), (29, int(cy0) - 3), (29, int(cy0) - 1), (18, int(cy0) - 2),
           (29, int(cy0) - 2), (19, int(cy0) - 4), (28, int(cy0) - 4)]
    dots(H, pts, R(IRON, 3))
    dots(H, [(21, int(cy0) - 7), (22, int(cy0) - 7), (19, int(cy0) - 5)], R(IRON, 5))
    c.add(H, outline=False)
    return make('bucket', c.done(), (24, 36), tags=('water',))


# ----------------------------------------------------------------------------- chests
def _chest_front(L, x, gy, w=24, hf=10):
    yf = gy - hf + 1
    L.rect(x, yf, w, hf, R(WOOD, 2))
    for yy in (yf + 3, yf + 6):
        L.hline(x, yy, w, R(WOOD, 1))
    L.hline(x, yf, w, R(WOOD, 3))
    L.hline(x, gy, w, R(WOOD, 1))
    r = rnd(8)
    for _ in range(5):
        L.hline(x + r.randint(1, w - 5), yf + r.choice((1, 2, 4, 5, 7, 8)), r.randint(2, 4), R(WOOD, 3))
    for bx in (x + 3, x + w - 6):                                # iron straps
        L.rect(bx, yf, 3, hf, R(IRON, 3))
        L.vline(bx, yf, hf, R(IRON, 4))
        L.vline(bx + 2, yf, hf, R(IRON, 2))
        L.set(bx + 1, yf + 2, R(IRON, 5))
        L.set(bx + 1, gy - 2, R(IRON, 1))
    L.vline(x, yf, hf, R(IRON, 3))
    L.vline(x + w - 1, yf, hf, R(IRON, 1))
    L.hline(x, gy, w, R(IRON, 1))
    # lock plate
    lx = x + w // 2 - 2
    L.rect(lx, yf, 4, 5, R(BRASS, 2))
    L.vline(lx, yf, 5, R(BRASS, 3))
    L.set(lx, yf, R(BRASS, 4))
    L.vline(lx + 3, yf + 1, 4, R(BRASS, 1))
    L.rect(lx + 1, yf + 2, 2, 2, R(IRON, 0))
    return yf


def chest_closed():
    c = Cv(64, 64, 32, 50)
    gx, gy = 32, 50
    w = 24
    x = gx - w // 2
    c.shadow(gx + 4, gy - 1, 15, 4.5)
    L = c.layer()
    yf = _chest_front(L, x, gy, w, 10)
    # lid: rounded top seen from above-front; bands from the back (top of the image) to the front lip
    tones = [2, 3, 4, 5, 4, 4, 3, 3, 2]
    yl = yf - len(tones)
    for i, t in enumerate(tones):
        L.hline(x, yl + i, w, R(WOOD, t))
    for yy in (yl + 2, yl + 5):
        for xx in range(x, x + w):
            if (xx + yy) % 5 != 0:
                L.set(xx, yy, R(WOOD, tones[yy - yl] - 1))
    L.hline(x, yf - 1, w, R(WOOD, 1))                            # seam between lid and box
    L.set(x, yl, (0, 0, 0, 0)); L.set(x + w - 1, yl, (0, 0, 0, 0))
    for bx in (x + 3, x + w - 6):
        for i, t in enumerate(tones):
            L.rect(bx, yl + i, 3, 1, R(IRON, t))
            L.set(bx + 2, yl + i, R(IRON, t - 1))
        L.set(bx, yl + 3, R(IRON, 5))
        L.set(bx + 1, yl + 3, R(IRON, 5))
    for i, t in enumerate(tones):
        L.set(x, yl + i, R(IRON, min(4, t)))
        L.set(x + w - 1, yl + i, R(IRON, max(1, t - 2)))
    L.set(x, yl, (0, 0, 0, 0)); L.set(x + w - 1, yl, (0, 0, 0, 0))
    # hasp over the seam
    lx = x + w // 2 - 2
    L.rect(lx + 1, yf - 3, 2, 3, R(BRASS, 2))
    L.set(lx + 1, yf - 3, R(BRASS, 4))
    c.add(L)
    return make('chest_closed', c.done(), (gx, gy), tags=('storage',))


def chest_open():
    c = Cv(64, 72, 32, 58)
    gx, gy = 32, 58
    w = 24
    x = gx - w // 2
    c.shadow(gx + 4, gy - 1, 15, 4.5)
    # lid standing open behind the box (we look at its inside)
    Lid = c.layer()
    ly1 = gy - 16                       # bottom row of the lid
    lh = 12
    ly0 = ly1 - lh + 1
    Lid.rect(x, ly0, w, lh, R(WOOD_D, 2))
    Lid.rect(x + 1, ly0 + 2, w - 2, lh - 3, R(WOOD_D, 1))
    for yy in (ly0 + 5, ly0 + 8):
        Lid.hline(x + 1, yy, w - 2, R(WOOD_D, 0))
    Lid.hline(x + 1, ly0, w - 2, R(WOOD, 4))                     # top edge catches light
    Lid.hline(x + 1, ly0 + 1, w - 2, R(WOOD, 3))
    Lid.set(x, ly0, (0, 0, 0, 0)); Lid.set(x + w - 1, ly0, (0, 0, 0, 0))
    for bx in (x + 3, x + w - 6):
        Lid.rect(bx, ly0, 3, lh, R(IRON, 2))
        Lid.vline(bx, ly0, lh, R(IRON, 3))
        Lid.set(bx, ly0, R(IRON, 5)); Lid.set(bx + 1, ly0, R(IRON, 4))
    Lid.vline(x, ly0 + 1, lh - 1, R(IRON, 3))
    Lid.vline(x + w - 1, ly0 + 1, lh - 1, R(IRON, 1))
    c.add(Lid)
    L = c.layer()
    yf = _chest_front(L, x, gy, w, 10)
    # open top: rim and the hoard inside
    yo = yf - 6
    L.rect(x, yo, w, 6, R(WOOD, 4))
    L.hline(x, yo, w, R(WOOD, 3))
    L.rect(x + 2, yo + 1, w - 4, 4, R(WOOD_D, 0))
    L.vline(x, yo, 6, R(IRON, 3)); L.vline(x + w - 1, yo, 6, R(IRON, 1))
    # coins
    L.rect(x + 3, yo + 2, w - 6, 3, R(BRASS, 2))
    L.hline(x + 5, yo + 1, 6, R(BRASS, 2))
    L.hline(x + 13, yo + 1, 5, R(BRASS, 1))
    dots(L, [(x + 4, yo + 2), (x + 7, yo + 1), (x + 9, yo + 3), (x + 12, yo + 2), (x + 15, yo + 3), (x + 18, yo + 2),
             (x + 6, yo + 4), (x + 16, yo + 1)], R(BRASS, 4))
    dots(L, [(x + 5, yo + 3), (x + 10, yo + 4), (x + 14, yo + 4), (x + 19, yo + 4), (x + 11, yo + 1)], R(BRASS, 1))
    dots(L, [(x + 8, yo + 2), (x + 17, yo + 2)], R(BRASS, 5))
    # a red pouch and a blue gem on the heap
    L.rect(x + 13, yo + 1, 3, 2, R(RED, 3)); L.set(x + 13, yo + 1, R(RED, 5))
    L.set(x + 5, yo + 2, R(WATER, 4)); L.set(x + 6, yo + 2, R(WATER, 2))
    c.add(L)
    return make('chest_open', c.done(), (gx, gy), tags=('storage',))


# ----------------------------------------------------------------------------- firewood
def _log_end(L, cx, cy, r, split=False):
    L.ellipse(cx, cy, r, r, R(BARK, 2))
    L.ellipse(cx, cy, r - 0.9, r - 0.9, R(WOOD_L, 3))
    if r >= 3:
        L.ellipse(cx + 0.4, cy + 0.4, r - 1.7, r - 1.7, R(WOOD_L, 2))
        L.ellipse(cx, cy, r - 2.3, r - 2.3, R(WOOD_L, 3))
    L.set(int(cx), int(cy), R(WOOD_L, 1))
    L.set(int(cx - r * 0.5), int(cy - r * 0.55), R(WOOD_L, 5))
    L.set(int(cx - r * 0.5) + 1, int(cy - r * 0.55), R(WOOD_L, 4))
    if split:
        for k in range(int(r)):
            L.set(int(cx) + k, int(cy) - k, R(WOOD_L, 1))


def firewood_pile():
    c = Cv(96, 72, 48, 58)
    gx, gy = 48, 58
    c.shadow(gx + 4, gy - 1, 21, 5)
    # stakes behind
    for sx in (gx - 19, gx + 17):
        S = c.layer()
        wood_v(S, sx, gy - 24, 3, 22, WOOD_D, 3, sx)
        S.set(sx, gy - 24, CLEAR); S.set(sx + 2, gy - 24, CLEAR)
        c.add(S)
    logs = [  # (dx, dy of the centre above gy, radius, split)
        (-13, 3, 3.5, 0), (-6, 3, 3.5, 1), (1, 3, 3.5, 0), (8, 3, 3.0, 0), (14, 3, 3.5, 1),
        (-10, 9, 3.5, 0), (-3, 9, 3.0, 0), (4, 9, 3.5, 1), (11, 9, 3.5, 0),
        (-12, 15, 3.0, 1), (-6, 15, 3.5, 0), (1, 15, 3.5, 0), (8, 15, 3.0, 0),
        (-3, 21, 3.5, 0), (4, 21, 3.0, 1),
    ]
    # bark tops of the logs that have nothing lying on them
    tops = [(-12, 15, 3.0), (8, 15, 3.0), (-3, 21, 3.5), (4, 21, 3.0), (14, 3, 3.5), (11, 9, 3.5), (-6, 15, 3.5), (1, 15, 3.5)]
    for dx, dy, r in tops:
        T = c.layer()
        w = int(r * 2)
        _log_top(T, gx + dx - w // 2 + (1 if w % 2 else 0), gy - dy - int(r) - 5, w, 6, 0 if dy > 12 else -1)
        c.add(T)
    for dx, dy, r, sp in sorted(logs, key=lambda q: -q[1]):
        P = c.layer()
        _log_end(P, gx + dx + 0.5, gy - dy + 0.5 + (3.5 - r), r, bool(sp))
        c.add(P)
    Sf = c.layer()                                               # front stakes
    for sx in (gx - 20, gx + 18):
        wood_v(Sf, sx, gy - 13, 3, 14, WOOD_D, 3, sx + 1)
        Sf.set(sx, gy - 13, CLEAR); Sf.set(sx + 2, gy - 13, CLEAR)
    c.add(Sf)
    C = c.layer()                                                # chips on the ground
    dots(C, [(gx - 24, gy + 1), (gx - 23, gy + 1), (gx + 23, gy), (gx + 24, gy), (gx + 5, gy + 2), (gx + 6, gy + 2),
             (gx - 8, gy + 2)], R(WOOD_L, 3))
    c.add(C, outline=False)
    return make('firewood_pile', c.done(), (gx, gy), footprint=(1, 1), tags=('storage', 'wood'))


# ----------------------------------------------------------------------------- keg with mugs
def _mug(L, x, gy, foam=True):
    """Wooden tankard, 5 wide + handle, base on row gy."""
    L.rect(x, gy - 5, 5, 6, R(WOOD, 3))
    L.vline(x, gy - 5, 6, R(WOOD, 4))
    L.vline(x + 4, gy - 5, 6, R(WOOD, 2))
    L.vline(x + 2, gy - 4, 4, R(WOOD, 2))
    L.hline(x, gy - 4, 5, R(IRON, 3)); L.set(x, gy - 4, R(IRON, 5))
    L.hline(x, gy - 1, 5, R(IRON, 3)); L.set(x, gy - 1, R(IRON, 5))
    L.hline(x, gy, 5, R(WOOD, 1))
    L.set(x + 5, gy - 4, R(WOOD, 3)); L.set(x + 6, gy - 3, R(WOOD, 3)); L.set(x + 6, gy - 2, R(WOOD, 2))
    L.set(x + 5, gy - 1, R(WOOD, 2))
    if foam:
        L.hline(x, gy - 6, 5, R(BONE, 4))
        L.hline(x + 1, gy - 7, 3, R(BONE, 5))
        L.set(x + 4, gy - 6, R(BONE, 2))
        L.set(x, gy - 5, R(BONE, 4))
    else:
        L.hline(x, gy - 6, 5, R(WOOD, 4))
        L.hline(x + 1, gy - 6, 3, R(WOOD, 0))


def keg_mugs():
    c = Cv(96, 80, 48, 64)
    gx, gy = 48, 64
    c.shadow(gx + 4, gy - 1, 21, 5)
    c.shadow_rect(gx - 16, gy - 4, 33, 6, 70)
    # low trestle bench
    Bn = c.layer()
    bw = 36
    bx = gx - bw // 2
    for lx in (bx + 2, bx + bw - 5):
        wood_v(Bn, lx, gy - 6, 3, 7, WOOD_D, 3, lx, cap=False)
    wood_h(Bn, bx, gy - 15, bw, 6, WOOD, 4, 3)
    Bn.hline(bx, gy - 15, bw, R(WOOD, 5))
    Bn.vline(bx + 12, gy - 14, 5, R(WOOD, 3))
    Bn.vline(bx + 25, gy - 14, 5, R(WOOD, 3))
    wood_h(Bn, bx, gy - 9, bw, 3, WOOD, 2, 4)
    c.add(Bn)
    K = c.layer()
    kx, ky = gx - 8.0, gy - 20.0
    _keg_front(K, kx, ky, 8.0, 5, True)
    c.add(K)
    Ch = c.layer()                                               # chocks under the keg
    for wx in (int(kx - 9), int(kx + 5)):
        Ch.rect(wx, gy - 14, 4, 2, R(WOOD_D, 3))
        Ch.hline(wx, gy - 15, 4, R(WOOD_D, 5))
    c.add(Ch)
    M = c.layer()
    _mug(M, gx + 3, gy - 12)
    c.add(M)
    M2 = c.layer()
    _mug(M2, gx + 10, gy - 10)
    c.add(M2)
    P = c.layer()                                                # drip puddle under the tap
    P.hline(int(kx) - 2, gy - 10, 3, R(WOOD, 1))
    c.add(P, outline=False)
    return make('keg_mugs', c.done(), (gx, gy), footprint=(1, 1), tags=('storage', 'drink'))


# ----------------------------------------------------------------------------- handcart
def _wheel(L, cx, cy, r=8.0):
    for y in range(int(cy - r) - 1, int(cy + r) + 2):
        for x in range(int(cx - r) - 1, int(cx + r) + 2):
            dx, dy = x + 0.5 - cx, y + 0.5 - cy
            d = math.hypot(dx, dy)
            if d > r:
                continue
            if d > r - 1.0:
                L.set(x, y, R(IRON, 4 if (dx + dy) < -r * 0.5 else 3 if (dx + dy) < r * 0.6 else 2))
            elif d > r - 2.6:
                L.set(x, y, R(WOOD_D, 4 if (dx + dy) < -r * 0.4 else 3 if (dx + dy) < r * 0.5 else 2))
    for a in range(8):                                           # spokes
        ang = a * math.pi / 4 + math.pi / 8
        for k in range(2, int(r - 2)):
            x = int(math.floor(cx + math.cos(ang) * k))
            y = int(math.floor(cy + math.sin(ang) * k))
            L.set(x, y, R(WOOD, 4 if math.sin(ang) + math.cos(ang) < 0 else 3))
    L.ellipse(cx, cy, 2.0, 2.0, R(WOOD, 4))
    L.set(int(cx), int(cy), R(IRON, 1))
    L.set(int(cx - 1), int(cy - 1), R(WOOD, 5))


def handcart():
    c = Cv(112, 80, 52, 64)
    gx, gy = 52, 64
    c.shadow(gx + 2, gy - 1, 24, 5)
    c.shadow(gx + 22, gy, 10, 2.5, 60)
    bx, bw = gx - 22, 36
    # far handle shaft + far side
    F = c.layer()
    wood_h(F, bx + bw - 2, gy - 22, 22, 2, WOOD_D, 3, 1)
    c.add(F)
    Bx = c.layer()
    # inside of the far panel
    Bx.rect(bx, gy - 27, bw, 5, R(WOOD_D, 2))
    Bx.hline(bx, gy - 27, bw, R(WOOD, 4))
    Bx.hline(bx, gy - 26, bw, R(WOOD_D, 3))
    for vx in range(bx + 6, bx + bw, 7):
        Bx.vline(vx, gy - 26, 4, R(WOOD_D, 1))
    # floor shadow / load base
    Bx.rect(bx, gy - 22, bw, 4, R(WOOD_D, 1))
    c.add(Bx)
    # load: straw and two sacks
    Ld = c.layer()
    r = rnd(11)
    Ld.ellipse(bx + 12, gy - 22, 11, 5, R(STRAW, 3))
    Ld.ellipse(bx + 10, gy - 24, 8, 3.5, R(STRAW, 4))
    for _ in range(16):
        sx, sy = bx + 3 + r.randint(0, 18), gy - 27 + r.randint(0, 6)
        if Ld.get(sx, sy)[3]:
            Ld.hline(sx, sy, 2, R(STRAW, r.choice((2, 5, 5))))
    c.add(Ld)
    Sk = c.layer()
    _sack(Sk, bx + 27, gy - 23, 7.5, 4.5)
    c.add(Sk)
    # near side panel: three boards
    P = c.layer()
    for i in range(3):
        wood_h(P, bx, gy - 19 + i * 3, bw, 3, WOOD, 3 if i < 2 else 2, 20 + i)
    P.hline(bx, gy - 19, bw, R(WOOD, 5))
    for vx in (bx + 3, bx + bw - 6):
        P.rect(vx, gy - 20, 3, 11, R(WOOD_D, 3))
        P.vline(vx, gy - 20, 11, R(WOOD_D, 4))
        P.vline(vx + 2, gy - 20, 11, R(WOOD_D, 2))
        P.set(vx + 1, gy - 18, R(IRON, 2)); P.set(vx + 1, gy - 12, R(IRON, 2))
    P.hline(bx, gy - 10, bw, R(WOOD_D, 1))
    c.add(P)
    # near shaft with grip
    Sh = c.layer()
    wood_h(Sh, bx + bw - 3, gy - 14, 24, 3, WOOD, 3, 2)
    Sh.rect(bx + bw + 17, gy - 14, 4, 3, R(LEATHER, 2))
    Sh.hline(bx + bw + 17, gy - 14, 4, R(LEATHER, 4))
    c.add(Sh)
    # prop leg
    Lg = c.layer()
    wood_v(Lg, bx + bw + 6, gy - 11, 2, 12, WOOD_D, 3, 5)
    c.add(Lg)
    # wheel
    Wh = c.layer()
    _wheel(Wh, gx - 8, gy - 7.5, 8.0)
    c.add(Wh)
    return make('handcart', c.done(), (gx, gy), footprint=(2, 1), tags=('storage', 'cart'))


def _weave(L, ramp):
    """Sackcloth texture: sparse darker weave dots on the mid tone."""
    mid, lo, hi = R(ramp, 3), R(ramp, 2), R(ramp, 4)
    for y in range(L.h):
        for x in range(L.w):
            c0 = L.get(x, y)
            if c0 == mid and (x + 2 * y) % 5 == 0:
                L.set(x, y, lo)
            elif c0 == hi and (2 * x + y) % 7 == 0:
                L.set(x, y, mid)


def _log_top(L, x, y, w=7, d=6, k=0):
    """Top of a round log running into the depth: w wide, d rows, lit on the left."""
    tones = {5: (4, 4, 3, 2, 1), 6: (4, 4, 3, 3, 2, 1), 7: (4, 5, 4, 3, 3, 2, 1), 8: (4, 5, 4, 3, 3, 2, 2, 1)}[w]
    for i, t in enumerate(tones):
        top = y + (1 if i in (0, w - 1) else 0)
        L.vline(x + i, top, d - (top - y), R(BARK, t + k))
    L.set(x + 2, y + 2, R(BARK, 2)); L.set(x + 2, y + 3, R(BARK, 2))
    L.set(x + w - 3, y + 1, R(BARK, 1)); L.set(x + w - 3, y + 2, R(BARK, 1))
    L.set(x + 1, y + 4, R(BARK, 5))


def _keg_front(K, kx, ky, r=8.0, dep=5, tap=True):
    """Barrel lying with its head towards us: centre of the head (kx, ky), `dep` rows of body above it."""
    for i in range(dep, 0, -1):
        K.ellipse(kx, ky - i, r + (0.6 if i in (2, 3) else 0.2), r, R(WOOD, 3))
    for xx in range(int(kx - r) - 1, int(kx + r) + 1):           # staves and hoops on the body top
        u = (xx + 0.5 - kx) / (r + 0.4)
        if abs(u) > 1:
            continue
        yt = math.ceil(ky - dep - r * math.sqrt(max(0, 1 - u * u)) - 0.5)
        for j in range(dep + 1):
            t = 5 if u < -0.25 else 4 if u < 0.45 else 3
            if j == 0:
                K.set(xx, yt + j, R(IRON, 3 if u < 0.3 else 2))  # far hoop
            elif j == 3:
                K.set(xx, yt + j, R(IRON, 5 if u < -0.25 else 4 if u < 0.45 else 3))
            else:
                K.set(xx, yt + j, R(WOOD, t - (1 if int(xx - kx) % 3 == 0 else 0)))
    for yy in range(int(ky - r) - 1, int(ky + r) + 1):           # the head: iron hoop, recessed boards
        for xx in range(int(kx - r) - 1, int(kx + r) + 1):
            dx, dy = xx + 0.5 - kx, yy + 0.5 - ky
            d = math.hypot(dx, dy)
            if d > r:
                continue
            s = dx + dy
            if d > r - 1.3:
                K.set(xx, yy, R(IRON, 5 if s < -r * 0.7 else 4 if s < 0 else 3 if s < r * 0.7 else 2))
            elif d > r - 2.3:
                K.set(xx, yy, R(WOOD, 4 if s < 0 else 2))        # chime (rim of the staves)
            else:
                k = 3 if s < -2 else 2
                if int(xx - kx) % 3 == 0:
                    k -= 1
                K.set(xx, yy, R(WOOD, k))
    if tap:
        K.rect(int(kx) - 1, int(ky) + 2, 2, 4, R(WOOD_L, 2))
        K.vline(int(kx) - 1, int(ky) + 2, 4, R(WOOD_L, 4))
        K.hline(int(kx) - 2, int(ky) + 3, 4, R(WOOD_L, 3))
        K.set(int(kx) - 2, int(ky) + 3, R(WOOD_L, 5))
        K.set(int(kx) - 1, int(ky) + 6, R(BRASS, 3)); K.set(int(kx), int(ky) + 6, R(BRASS, 1))
    K.set(int(kx) - 3, int(ky) - 3, R(WOOD, 4)); K.set(int(kx) - 2, int(ky) - 4, R(WOOD, 4))


def barrel_stack():
    """Three barrels lying in a pyramid, heads towards us."""
    c = Cv(96, 88, 48, 72)
    gx, gy = 48, 72
    c.shadow(gx + 4, gy - 1, 22, 5)
    for kx, ky, d in ((gx - 8.5, gy - 8.0, 5), (gx + 8.5, gy - 8.0, 5)):
        K = c.layer()
        _keg_front(K, kx, ky, 8.0, d, False)
        c.add(K)
    K = c.layer()
    _keg_front(K, gx + 0.0, gy - 21.0, 8.0, 5, False)
    K.rect(gx - 4, gy - 23, 4, 3, R(RED, 3))                     # painted mark on the top barrel
    K.hline(gx - 4, gy - 23, 4, R(RED, 4))
    c.add(K)
    W = c.layer()                                                # chocks
    for wx, fl in ((gx - 20, 0), (gx + 15, 1)):
        W.rect(wx, gy - 2, 5, 3, R(WOOD_D, 3))
        W.hline(wx + (1 if not fl else 0), gy - 3, 4, R(WOOD_D, 4))
        W.hline(wx, gy, 5, R(WOOD_D, 1))
    c.add(W)
    return make('barrel_stack', c.done(), (gx, gy), footprint=(1, 1), tags=('storage',))


def weapon_crate():
    """Open crate of blades packed in straw, its lid leaning against the side."""
    c = Cv(88, 80, 44, 64)
    gx, gy = 44, 64
    c.shadow(gx + 5, gy - 1, 19, 4.5)
    Ld = c.layer()                                               # lid leaning on the right
    for i in range(14):
        xx = gx + 12 + i // 3
        Ld.hline(xx, gy - 13 + i, 6, R(WOOD, 3))
        Ld.set(xx, gy - 13 + i, R(WOOD, 5))
        Ld.set(xx + 1, gy - 13 + i, R(WOOD, 4))
        Ld.set(xx + 5, gy - 13 + i, R(WOOD, 1))
        if i % 4 == 3:
            Ld.hline(xx + 1, gy - 13 + i, 4, R(WOOD, 2))
    c.add(Ld)
    L = c.layer()
    w = 24
    x = gx - 14
    yt = _crate_part(L, x, gy, w, 11, 8, WOOD, 'band', 21)
    L.rect(x + 2, yt + 1, w - 4, 6, R(WOOD_D, 0))                # open: dark inside
    L.hline(x + 2, yt + 1, w - 4, R(WOOD, 2))                    # inner back wall
    r = rnd(31)
    for _ in range(26):                                          # straw packing
        sx, sy = x + 2 + r.randint(0, w - 7), yt + 3 + r.randint(0, 3)
        L.hline(sx, sy, r.randint(2, 3), R(STRAW, r.choice((2, 3, 4, 4))))
    c.add(L)
    # hilts sticking out of the straw
    for hx, ln, grip, guard in ((x + 5, 9, LEATHER, BRASS), (x + 11, 11, RED, STEEL), (x + 17, 8, LEATHER, STEEL)):
        H = c.layer()
        top = yt + 4 - ln
        H.rect(hx, top, 3, 2, R(guard, 3)); H.set(hx, top, R(guard, 5))
        for i in range(4):
            H.set(hx, top + 2 + i, R(grip, 4 if i % 2 == 0 else 3))
            H.set(hx + 1, top + 2 + i, R(grip, 3 if i % 2 == 0 else 2))
            H.set(hx + 2, top + 2 + i, R(grip, 1))
        H.rect(hx - 2, top + 6, 7, 2, R(guard, 3))
        H.hline(hx - 2, top + 6, 7, R(guard, 4 if guard is BRASS else 5))
        H.set(hx + 4, top + 7, R(guard, 1))
        for i in range(ln - 7):
            H.set(hx, top + 8 + i, R(STEEL, 5)); H.set(hx + 1, top + 8 + i, R(STEEL, 3)); H.set(hx + 2, top + 8 + i, R(STEEL, 2))
        c.add(H)
    St = c.layer()                                               # straw spilling over the rim
    dots(St, [(x + 3, yt + 7), (x + 4, yt + 8), (x + 9, yt + 7), (x + 15, yt + 8), (x + 20, yt + 7), (x - 1, gy + 1),
              (x, gy + 1), (x + 8, gy + 2), (x + 9, gy + 2)], R(STRAW, 4))
    c.add(St, outline=False)
    return make('weapon_crate', c.done(), (gx, gy), footprint=(1, 1), tags=('storage', 'arms'))


def build():
    return [barrel(), barrel_water(), barrel_lying(), barrel_stack(), crate(), crate_stack(), weapon_crate(),
            sack_pile(), hay_bale(), bucket(), chest_closed(), chest_open(), firewood_pile(), keg_mugs(), handcart()]
