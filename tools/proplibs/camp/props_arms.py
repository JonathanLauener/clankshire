"""props_arms: weapons and the training ground (racks, spears, armour, shields, dummy, target, arrows)."""
import math

from props_kit import (Cv, make, R, rnd, cyl, cyl_tone, hoop, ring, wood_h, wood_v, dots, art, rope_line,
                       WOOD, WOOD_D, WOOD_L, BARK, IRON, STEEL, STONE, CANVAS, STRAW, ROPE, WATER, BRASS,
                       RED, BONE, LEATHER, BLUE, GREEN, PARCH, FIRE, COAL, Img, col, mix, CLEAR)
from props_store import _bucket_part


# ----------------------------------------------------------------------------- weapon parts
def _spear(L, x, y_tip, y_butt, head=0, ramp=WOOD_L):
    """Upright spear, 2px shaft; (x, y_tip) is the point of the head."""
    L.vline(x, y_tip + 7, y_butt - y_tip - 6, R(ramp, 3))
    L.vline(x + 1, y_tip + 7, y_butt - y_tip - 6, R(ramp, 1))
    for yy in range(y_tip + 12, y_butt, 9):
        L.set(x, yy, R(ramp, 4))
    if head == 0:                                                # leaf blade
        rows = [(0, 1), (0, 2), (-1, 3), (-1, 4), (-1, 4), (-1, 4), (0, 2)]
    else:                                                        # long narrow blade with lugs
        rows = [(0, 1), (0, 2), (0, 2), (0, 2), (-1, 4), (-2, 6), (0, 2)]
    for i, (dx, w) in enumerate(rows):
        for k in range(w):
            L.set(x + dx + k, y_tip + i, R(STEEL, 5 if k == 0 else 4 if k < w / 2 else 2))
    L.set(x, y_tip + 7, R(BRASS, 3)); L.set(x + 1, y_tip + 7, R(BRASS, 1))     # collar
    L.set(x, y_tip + 8, R(BRASS, 2)); L.set(x + 1, y_tip + 8, R(BRASS, 1))


def _sword(L, x, y_top, blade=17, grip=LEATHER, guard=BRASS, gw=9, style=0):
    """Sword standing point-down: (x, y_top) is the top-left of the 3px wide grip column."""
    L.rect(x, y_top, 3, 2, R(guard, 3))                          # pommel
    L.set(x, y_top, R(guard, 4)); L.set(x + 2, y_top + 1, R(guard, 1))
    for i in range(5):                                           # grip with wrap
        L.set(x, y_top + 2 + i, R(grip, 4 if i % 2 == 0 else 3))
        L.set(x + 1, y_top + 2 + i, R(grip, 3 if i % 2 == 0 else 2))
        L.set(x + 2, y_top + 2 + i, R(grip, 2 if i % 2 == 0 else 1))
    gy_ = y_top + 7
    gx_ = x + 1 - gw // 2
    L.rect(gx_, gy_, gw, 2, R(guard, 3))
    L.hline(gx_, gy_, gw, R(guard, 4))
    L.set(gx_ + gw - 1, gy_ + 1, R(guard, 1))
    if style == 1:                                               # drooping quillons
        L.set(gx_, gy_, CLEAR); L.set(gx_ + gw - 1, gy_, CLEAR)
        L.set(gx_, gy_ + 2, R(guard, 2)); L.set(gx_ + gw - 1, gy_ + 2, R(guard, 1))
    by = gy_ + 2
    for i in range(blade):
        if i < blade - 2:
            L.set(x, by + i, R(STEEL, 5))
            L.set(x + 1, by + i, R(STEEL, 3))
            L.set(x + 2, by + i, R(STEEL, 2))
        elif i == blade - 2:
            L.set(x, by + i, R(STEEL, 4)); L.set(x + 1, by + i, R(STEEL, 2))
        else:
            L.set(x + 1, by + i, R(STEEL, 3))
    L.set(x + 1, by + 3, R(STEEL, 5)); L.set(x + 1, by + 9, R(STEEL, 4))


def _axe(L, x, y_top, ln=24):
    """Bearded axe standing head-up: (x, y_top) top of the 2px haft."""
    L.rect(x, y_top, 2, ln, R(WOOD, 3))
    L.vline(x, y_top, ln, R(WOOD, 4))
    L.vline(x + 1, y_top + 1, ln - 1, R(WOOD, 2))
    rows = ['..34444',
            '.345444',
            '3455444',
            '3454443',
            '2344433',
            '.234433',
            '..23432',
            '...2332',
            '....232']
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch != '.':
                L.set(x - 7 + i, y_top + 1 + j, R(STEEL, int(ch)))
    for j in range(2, 7):                                        # bright cutting edge
        L.set(x - 7 + (0 if j in (3, 4) else 1 if j in (2, 5) else 2), y_top + 1 + j, R(STEEL, 5))
    L.rect(x, y_top + 2, 2, 4, R(IRON, 2))
    L.vline(x, y_top + 2, 4, R(IRON, 3))


# ----------------------------------------------------------------------------- weapon rack
def weapon_rack():
    c = Cv(104, 104, 52, 88)
    gx, gy = 52, 88
    w = 46
    x0 = gx - w // 2
    c.shadow(gx + 4, gy, 26, 3.5, 80)
    for px_ in (x0, x0 + w - 3):
        P = c.layer()
        wood_v(P, px_, gy - 31, 3, 32, WOOD_D, 3, px_)
        P.rect(px_ - 3, gy - 1, 9, 2, R(WOOD_D, 3))
        P.hline(px_ - 3, gy - 1, 9, R(WOOD_D, 4))
        c.add(P)
    Rl = c.layer()
    wood_h(Rl, x0 - 1, gy - 28, w + 2, 3, WOOD, 4, 3)
    wood_h(Rl, x0 - 1, gy - 9, w + 2, 4, WOOD, 3, 7)
    Rl.hline(x0 - 1, gy - 9, w + 2, R(WOOD, 5))
    for nx in range(x0 + 6, x0 + w - 4, 8):                      # notches in the top rail
        Rl.set(nx, gy - 28, R(WOOD, 1)); Rl.set(nx + 1, gy - 28, R(WOOD, 1))
    c.add(Rl)
    items = [
        lambda L: _spear(L, x0 + 6, gy - 50, gy - 1, 0),
        lambda L: _sword(L, x0 + 12, gy - 36, 20, LEATHER, BRASS, 9, 0),
        lambda L: _axe(L, x0 + 25, gy - 38, 30),
        lambda L: _sword(L, x0 + 30, gy - 34, 18, RED, STEEL, 9, 1),
        lambda L: _spear(L, x0 + 39, gy - 47, gy - 1, 1, WOOD),
    ]
    for it in items:
        L = c.layer()
        it(L)
        c.add(L)
    # the low rail in front holds the butts
    Fr = c.layer()
    wood_h(Fr, x0 + 3, gy - 4, w - 6, 3, WOOD, 3, 9)
    c.add(Fr)
    return make('weapon_rack', c.done(), (gx, gy), footprint=(2, 1), tags=('arms', 'work:train'))


# ----------------------------------------------------------------------------- spear bundle
def _lean_spear(L, x0, y0, x1, y1, ramp=WOOD_L, head=True):
    """Leaning spear from the butt (x0, y0) to the head base (x1, y1), 2px shaft; the head continues the line."""
    n = max(abs(x1 - x0), abs(y1 - y0))
    for i in range(n + 1):
        t = i / n
        x, y = round(x0 + (x1 - x0) * t), round(y0 + (y1 - y0) * t)
        L.set(x, y, R(ramp, 4 if i % 9 == 4 else 3))
        L.set(x + 1, y, R(ramp, 1))
    if head:
        dx = (x1 - x0) / n
        L.set(x1, y1, R(BRASS, 3)); L.set(x1 + 1, y1, R(BRASS, 1))
        for i, w in enumerate((4, 4, 4, 3, 2, 2, 1)):
            cx = round(x1 + dx * (i + 1))
            for k in range(w):
                L.set(cx - w // 2 + k + (1 if w % 2 == 0 else 0), y1 - 1 - i,
                      R(STEEL, 5 if k == 0 else 2 if w > 1 and k == w - 1 else 4))


def spear_bundle():
    c = Cv(72, 104, 36, 88)
    gx, gy = 36, 88
    c.shadow(gx + 3, gy - 2, 14, 5, 80)
    cross = (gx, gy - 29)
    spears = [((gx + 1, gy - 8), (gx - 1, gy - 46), WOOD),       # back
              ((gx - 11, gy - 1), (gx + 7, gy - 45), WOOD_L),
              ((gx + 10, gy - 1), (gx - 8, gy - 44), WOOD_L),
              ]
    for i, (a, b, ramp) in enumerate(spears):
        L = c.layer()
        _lean_spear(L, a[0], a[1], b[0], b[1], ramp)
        c.add(L)
    # rope lashing where they cross
    Rp = c.layer()
    for i in range(5):
        Rp.hline(cross[0] - 3, cross[1] - 2 + i, 8, R(ROPE, 3 if i % 2 == 0 else 1))
    Rp.vline(cross[0] - 3, cross[1] - 2, 5, R(ROPE, 4))
    Rp.vline(cross[0] + 4, cross[1] - 2, 5, R(ROPE, 1))
    Rp.set(cross[0] + 5, cross[1] + 3, R(ROPE, 3)); Rp.set(cross[0] + 6, cross[1] + 4, R(ROPE, 3))
    Rp.set(cross[0] + 6, cross[1] + 5, R(ROPE, 2)); Rp.set(cross[0] + 7, cross[1] + 6, R(ROPE, 1))
    c.add(Rp)
    # red pennon under one head
    Pn = c.layer()
    px_, py_ = gx + 8, gy - 43
    Pn.rect(px_ + 1, py_, 7, 5, R(RED, 3))
    Pn.hline(px_ + 1, py_, 7, R(RED, 4))
    Pn.hline(px_ + 1, py_ + 4, 6, R(RED, 2))
    Pn.set(px_ + 7, py_ + 2, CLEAR); Pn.set(px_ + 6, py_ + 2, R(RED, 2))
    Pn.vline(px_ + 3, py_ + 1, 3, R(RED, 2)); Pn.vline(px_ + 4, py_ + 1, 3, R(RED, 4))
    c.add(Pn)
    # a round shield propped against the stack
    return make('spear_bundle', c.done(), (gx, gy), footprint=(1, 1), tags=('arms',))


# ----------------------------------------------------------------------------- armour stand
_HELM = [
    '...3444443...',
    '..455554433..',
    '.45555444332.',
    '.45544444332.',
    '3454444433322',
    '3111111111112',
    '3441144433322',
    '.44314433322.',
    '.34314433322.',
    '..3413332221..',
]
_CUIRASS = [
    '..5544.....4433..',
    '.555444...444332.',
    '4555444434443332.',
    '45554444444433322',
    '45544444544433322',
    '.4544445544433322',
    '.4544445444333221',
    '.3444445444333221',
    '..34444544333221.',
    '..34444544333221.',
    '..3344444333322..',
    '.111111111111111.',
    '.3444344434443332',
    '34443444344433322',
    '33332333233322221',
]


def armor_stand():
    c = Cv(72, 104, 36, 88)
    gx, gy = 36, 88
    o = 5                                                        # everything above the feet sits this much lower
    c.base_shadow(18, 6, dx=4)
    St = c.layer()
    wood_v(St, gx - 1, gy - 36 + o, 3, 36 - o, WOOD_D, 3, 2)
    wood_h(St, gx - 9, gy - 2, 18, 3, WOOD_D, 3, 3)              # crossed feet
    St.rect(gx - 2, gy - 5, 5, 3, R(WOOD_D, 2))
    St.hline(gx - 2, gy - 5, 5, R(WOOD_D, 4))
    c.add(St)
    Bar = c.layer()
    wood_h(Bar, gx - 10, gy - 31 + o, 20, 2, WOOD_D, 3, 5)
    c.add(Bar)
    # red arming cloth hanging under the plate
    Cl = c.layer()
    tones = (3, 4, 4, 3, 2, 3, 4, 3, 2, 3, 3, 2)
    for i, t in enumerate(tones):
        hh = 8 + (1 if i % 4 in (1, 2) else 0)
        for j in range(hh):
            Cl.set(gx - 6 + i, gy - 19 + o + j, R(RED, t - (1 if j >= hh - 1 else 0)))
        Cl.set(gx - 6 + i, gy - 19 + o + hh - 3, R(BONE, 3 if t >= 3 else 2))
    c.add(Cl)
    Cu = c.layer()
    Cu.blit(art(_CUIRASS, STEEL), gx - 8, gy - 33 + o)
    dots(Cu, [(gx - 5, gy - 21 + o), (gx - 1, gy - 21 + o), (gx + 3, gy - 21 + o)], R(BRASS, 3))     # belt studs
    c.add(Cu)
    for sx, fl in ((gx - 12, False), (gx + 6, True)):            # pauldrons
        P = c.layer()
        spr = art(['.4554.', '455443', '454433', '343332', '.3322.'], STEEL)
        P.blit(spr, sx, gy - 35 + o, flip=fl)
        c.add(P)
    H = c.layer()
    H.blit(art(_HELM, STEEL), gx - 6, gy - 46 + o)
    c.add(H)
    Pl = c.layer()                                               # small red crest
    Pl.rect(gx - 1, gy - 49 + o, 3, 3, R(RED, 3))
    Pl.set(gx - 1, gy - 49 + o, R(RED, 5)); Pl.set(gx + 1, gy - 47 + o, R(RED, 2))
    Pl.set(gx + 2, gy - 48 + o, R(RED, 3)); Pl.set(gx + 3, gy - 47 + o, R(RED, 2))
    c.add(Pl)
    return make('armor_stand', c.done(), (gx, gy), footprint=(1, 1), tags=('arms',))


# ----------------------------------------------------------------------------- shields
def _round_shield(L, cx, cy, r=9.0):
    for y in range(int(cy - r) - 1, int(cy + r) + 2):
        for x in range(int(cx - r) - 1, int(cx + r) + 2):
            dx, dy = x + 0.5 - cx, y + 0.5 - cy
            d = math.hypot(dx, dy)
            if d > r:
                continue
            if d > r - 1.6:                                      # iron rim
                L.set(x, y, R(IRON, 5 if (dx + dy) < -r * 0.6 else 4 if (dx + dy) < 0 else 3 if (dx + dy) < r * 0.7 else 2))
                continue
            field = BLUE if (dx < 0) == (dy < 0) else BONE       # quartered paint
            k = 3
            if (dx + dy) < -r * 0.45:
                k = 4
            elif (dx + dy) > r * 0.55:
                k = 2
            if int(x) % 4 == 0:                                  # plank seams
                k -= 1
            L.set(x, y, R(field, k if field is BLUE else k))
    for a in range(0, 360, 45):                                  # rivets
        L.set(int(cx + math.cos(math.radians(a + 22)) * (r - 1.0)), int(cy + math.sin(math.radians(a + 22)) * (r - 1.0)),
              R(STEEL, 5))
    L.ellipse(cx, cy, 2.6, 2.6, R(IRON, 3))                      # boss
    L.ellipse(cx - 0.3, cy - 0.3, 1.6, 1.6, R(IRON, 4))
    L.set(int(cx - 1), int(cy - 1), R(STEEL, 5))
    L.set(int(cx + 1), int(cy + 1), R(IRON, 1))


def _heater_shield(L, x, y, w=15, h=19):
    """Blood-red heater shield with a plain bone chevron; top-left corner at (x, y)."""
    for j in range(h):
        t = j / (h - 1)
        inset = 0 if t < 0.45 else round(((t - 0.45) / 0.55) ** 1.7 * (w / 2 - 0.5))
        for i in range(inset, w - inset):
            u = i / (w - 1)
            k = 4 if u < 0.2 else 3 if u < 0.7 else 2
            if j == 0:
                k += 1
            L.set(x + i, y + j, R(RED, k))
        L.set(x + inset, y + j, R(STEEL, 4))                     # steel edge
        L.set(x + w - 1 - inset, y + j, R(STEEL, 2))
    L.hline(x, y, w, R(STEEL, 5))
    mid = w // 2
    for i in range(1, w - 1):                                    # chevron
        yy = y + 5 + abs(i - mid)
        for k in range(3):
            c0 = L.get(x + i, yy + k)
            if c0[3] and c0 not in (R(STEEL, 4), R(STEEL, 2)):
                L.set(x + i, yy + k, R(BONE, 4 if i <= mid else 3) if k < 2 else R(BONE, 2))
    for sx, sy in ((x + 2, y + 2), (x + w - 3, y + 2)):
        L.set(sx, sy, R(BRASS, 3))


def shields_leaning():
    c = Cv(80, 72, 40, 56)
    gx, gy = 40, 56
    c.shadow(gx + 4, gy - 1, 17, 4.5)
    # a short rail they lean on
    P = c.layer()
    wood_v(P, gx - 14, gy - 12, 3, 13, WOOD_D, 3, 1)
    wood_v(P, gx + 12, gy - 12, 3, 13, WOOD_D, 3, 2)
    wood_h(P, gx - 15, gy - 14, 31, 3, WOOD, 3, 3)
    c.add(P)
    A = c.layer()
    _round_shield(A, gx - 5.5, gy - 9.5, 9.5)
    c.add(A)
    B = c.layer()
    _heater_shield(B, gx + 1, gy - 20, 15, 21)
    c.add(B)
    return make('shields_leaning', c.done(), (gx, gy), footprint=(1, 1), tags=('arms',))


# ----------------------------------------------------------------------------- training dummy
def training_dummy():
    c = Cv(80, 104, 40, 88)
    gx, gy = 40, 88
    c.base_shadow(18, 6, dx=4)
    Bs = c.layer()
    wood_h(Bs, gx - 10, gy - 2, 20, 3, WOOD_D, 3, 3)
    Bs.rect(gx - 2, gy - 5, 5, 3, R(WOOD_D, 2))
    Bs.hline(gx - 2, gy - 5, 5, R(WOOD_D, 4))
    wood_v(Bs, gx - 1, gy - 17, 3, 15, WOOD_D, 3, 2, cap=False)
    for d in (-1, 1):                                            # braces
        for i in range(5):
            Bs.set(gx + d * (2 + i), gy - 8 + i, R(WOOD_D, 3 if d < 0 else 2))
    c.add(Bs)
    # arm pole
    Ar = c.layer()
    wood_h(Ar, gx - 15, gy - 28, 30, 2, WOOD_D, 3, 4)
    c.add(Ar)
    # straw tufts at the wrists
    for d in (-1, 1):
        Tf = c.layer()
        bx = gx + d * 12 - (2 if d < 0 else 0)
        Tf.rect(bx, gy - 30, 3, 6, R(STRAW, 3))
        dots(Tf, [(bx, gy - 31), (bx + 2, gy - 31), (bx + 1, gy - 24), (bx - 1 if d < 0 else bx + 3, gy - 29),
                  (bx - 1 if d < 0 else bx + 3, gy - 26)], R(STRAW, 4))
        Tf.vline(bx + 1, gy - 29, 4, R(STRAW, 2))
        Tf.vline(bx + (2 if d < 0 else 0), gy - 30, 6, R(ROPE, 1))
        c.add(Tf)
    # sack sleeves
    for d in (-1, 1):
        Sl = c.layer()
        sx = gx - 12 if d < 0 else gx + 5
        Sl.rect(sx, gy - 30, 7, 5, R(CANVAS, 3))
        Sl.hline(sx, gy - 30, 7, R(CANVAS, 4))
        Sl.hline(sx, gy - 26, 7, R(CANVAS, 2))
        Sl.vline(sx + 3, gy - 29, 3, R(CANVAS, 2))
        c.add(Sl)
    # straw skirt under the torso
    Sk = c.layer()
    r = rnd(9)
    for i in range(14):
        ln = 3 + r.randint(0, 3)
        Sk.vline(gx - 7 + i, gy - 17, ln, R(STRAW, r.choice((2, 3, 3, 4))))
    c.add(Sk)
    # torso sack
    T = c.layer()
    tx, ty, tw, th = gx - 8, gy - 32, 16, 16
    T.rect(tx, ty + 1, tw, th - 2, R(CANVAS, 3))
    T.rect(tx + 1, ty, tw - 2, th, R(CANVAS, 3))
    T.vline(tx, ty + 1, th - 2, R(CANVAS, 4))
    T.vline(tx + 1, ty + 1, th - 3, R(CANVAS, 4))
    T.hline(tx + 1, ty, tw - 2, R(CANVAS, 5))
    T.vline(tx + tw - 1, ty + 1, th - 2, R(CANVAS, 1))
    T.vline(tx + tw - 2, ty + 2, th - 3, R(CANVAS, 2))
    T.vline(tx + tw - 3, ty + 4, th - 6, R(CANVAS, 2))
    T.hline(tx + 1, ty + th - 1, tw - 2, R(CANVAS, 1))
    # painted target on the chest
    for (i, j) in ((6, 4), (7, 3), (8, 3), (9, 4), (10, 5), (10, 6), (9, 7), (8, 8), (7, 8), (6, 7), (5, 6), (5, 5)):
        T.set(tx + i, ty + j, R(RED, 3))
    T.set(tx + 7, ty + 5, R(RED, 4)); T.set(tx + 8, ty + 5, R(RED, 3)); T.set(tx + 7, ty + 6, R(RED, 3)); T.set(tx + 8, ty + 6, R(RED, 2))
    # rope belt and slashes with straw poking out
    T.hline(tx, ty + 11, tw, R(ROPE, 1))
    T.hline(tx, ty + 12, tw, R(ROPE, 3))
    T.set(tx + 4, ty + 13, R(ROPE, 3)); T.set(tx + 4, ty + 14, R(ROPE, 2))
    for (i, j) in ((2, 3), (3, 4), (4, 5)):
        T.set(tx + i, ty + j, R(CANVAS, 0))
    T.set(tx + 3, ty + 3, R(STRAW, 4)); T.set(tx + 4, ty + 4, R(STRAW, 4))
    for (i, j) in ((12, 7), (13, 8), (13, 9)):
        T.set(tx + i, ty + j, R(CANVAS, 0))
    T.set(tx + 12, ty + 8, R(STRAW, 4))
    for i in range(3, tw - 3, 3):                                # seam stitches
        T.set(tx + i, ty + 1, R(CANVAS, 1))
    c.add(T)
    # neck straw
    Nk = c.layer()
    for i in range(8):
        Nk.vline(gx - 4 + i, gy - 34 - (i % 2), 3 + (i % 2), R(STRAW, 4 if i % 3 else 2))
    c.add(Nk)
    # head sack with an old iron cap
    Hd = c.layer()
    Hd.ellipse(gx, gy - 38.5, 5.0, 4.6, R(CANVAS, 2))
    Hd.ellipse(gx - 0.6, gy - 39.0, 4.2, 3.8, R(CANVAS, 3))
    Hd.ellipse(gx - 1.5, gy - 39.5, 2.2, 1.8, R(CANVAS, 4))
    dots(Hd, [(gx - 3, gy - 38), (gx - 2, gy - 37), (gx - 2, gy - 39), (gx - 3, gy - 37)], R(LEATHER, 1))   # stitched X eye
    Hd.set(gx - 3, gy - 38, R(CANVAS, 3)); Hd.set(gx - 3, gy - 39, R(LEATHER, 1)); Hd.set(gx - 1, gy - 39, R(LEATHER, 1))
    Hd.set(gx - 3, gy - 37, R(LEATHER, 1)); Hd.set(gx - 1, gy - 37, R(LEATHER, 1)); Hd.set(gx - 2, gy - 38, R(LEATHER, 1))
    Hd.set(gx - 2, gy - 37, R(CANVAS, 3)); Hd.set(gx - 2, gy - 39, R(CANVAS, 3))
    Hd.set(gx + 1, gy - 39, R(LEATHER, 1)); Hd.set(gx + 3, gy - 39, R(LEATHER, 1)); Hd.set(gx + 2, gy - 38, R(LEATHER, 1))
    Hd.set(gx + 1, gy - 37, R(LEATHER, 1)); Hd.set(gx + 3, gy - 37, R(LEATHER, 1))
    Hd.hline(gx - 2, gy - 35, 5, R(LEATHER, 1))                  # stitched mouth
    Hd.set(gx - 1, gy - 35, R(CANVAS, 3)); Hd.set(gx + 1, gy - 35, R(CANVAS, 3))
    c.add(Hd)
    Cp = c.layer()
    Cp.blit(art(['..34443..', '.3455443.', '345544432', '344444332', '2333332221'], IRON), gx - 5, gy - 46)
    Cp.hline(gx - 6, gy - 41, 13, R(IRON, 3))
    Cp.hline(gx - 6, gy - 41, 5, R(IRON, 4))
    Cp.set(gx + 3, gy - 44, R(IRON, 1))                          # dent
    c.add(Cp)
    return make('training_dummy', c.done(), (gx, gy), footprint=(1, 1), tags=('work:train', 'training'))


# ----------------------------------------------------------------------------- archery target
def archery_target():
    c = Cv(80, 96, 40, 80)
    gx, gy = 40, 80
    c.shadow(gx + 4, gy - 2, 15, 5, 80)
    Bk = c.layer()                                               # back leg
    Bk.line(gx + 1, gy - 30, gx + 5, gy - 9, R(WOOD_D, 2))
    Bk.line(gx + 2, gy - 30, gx + 6, gy - 9, R(WOOD_D, 1))
    c.add(Bk)
    for d in (-1, 1):                                            # front legs
        Lg = c.layer()
        Lg.line(gx + d * 3, gy - 34, gx + d * 12, gy, R(WOOD_D, 4 if d < 0 else 3))
        Lg.line(gx + d * 3 + 1, gy - 34, gx + d * 12 + 1, gy, R(WOOD_D, 3 if d < 0 else 2))
        c.add(Lg)
    Cb = c.layer()                                               # cross bar the butt rests on
    wood_h(Cb, gx - 10, gy - 10, 21, 2, WOOD_D, 3, 2)
    c.add(Cb)
    # straw butt: thickness to the right/bottom, painted face
    T = c.layer()
    cx, cy, r = gx + 0.0, gy - 22.0, 11.5
    T.ellipse(cx + 2, cy + 1, r, r, R(STRAW, 2))
    for a in range(-60, 100, 12):                                # coil lines on the rim
        T.set(int(cx + 2 + math.cos(math.radians(a)) * (r - 0.6)), int(cy + 1 + math.sin(math.radians(a)) * (r - 0.6)), R(STRAW, 1))
    for y in range(int(cy - r) - 1, int(cy + r) + 2):
        for x in range(int(cx - r) - 1, int(cx + r) + 2):
            dx, dy = x + 0.5 - cx, y + 0.5 - cy
            d = math.hypot(dx, dy)
            if d > r:
                continue
            lit = (dx + dy) < -3
            dark = (dx + dy) > r * 0.75
            if d > r - 1.2:
                ramp, k = STRAW, 4
            elif d > 8.0:
                ramp, k = BONE, 4
            elif d > 5.5:
                ramp, k = BLUE, 3
            elif d > 2.6:
                ramp, k = RED, 3
            else:
                ramp, k = BRASS, 3
            k += (1 if lit and ramp is not BONE else 0) - (1 if dark else 0) - (1 if ramp is BONE and not lit and (dx + dy) > 4 else 0)
            T.set(x, y, R(ramp, k))
    c.add(T)
    # arrows
    for (ax, ay, bx, by, fr) in ((gx - 3, gy - 25, gx - 9, gy - 33, RED), (gx + 4, gy - 19, gx + 11, gy - 27, BONE)):
        A = c.layer()
        A.line(ax, ay, bx, by, R(WOOD_L, 3))
        d = 1 if bx > ax else -1
        for i in range(3):
            A.set(bx - d * i + d, by - 1 + i - 1, R(fr, 4))
            A.set(bx - d * i, by + i - 2 - 1, R(fr, 3))
            A.set(bx - d * i + d * 2, by + i - 1, R(fr, 2))
        c.add(A)
    return make('archery_target', c.done(), (gx, gy), footprint=(1, 1), tags=('work:train', 'training'))


# ----------------------------------------------------------------------------- arrows in a bucket
def arrow_bucket():
    c = Cv(48, 72, 24, 58)
    gx, gy = 24, 58
    c.base_shadow(11, 5, dx=3)
    L = c.layer()
    cy0 = _bucket_part(L, gx, gy, water=False, h=10, r0=5.5, r1=4.8)
    c.add(L)
    A = c.layer()
    top = int(cy0)
    arrows = [(-3, 13, RED, -1), (-1, 16, BONE, 0), (1, 14, BLUE, 0), (3, 15, RED, 1), (0, 11, BONE, 0), (-2, 10, BLUE, -1)]
    for i, (dx, ln, fr, lean) in enumerate(arrows):
        for k in range(ln):
            x = gx + dx + (lean if k > ln * 0.5 else 0)
            A.set(x, top - k, R(WOOD_L, 3 if i % 2 else 2))
        x = gx + dx + lean
        for k in range(4):                                       # fletching
            A.set(x - 1, top - ln + 1 + k, R(fr, 4))
            A.set(x + 1, top - ln + 1 + k, R(fr, 2))
        A.set(x, top - ln, R(fr, 3))
    c.add(A)
    Rm = c.layer()                                               # front rim over the shafts
    for xx in range(gx - 5, gx + 6):
        u = (xx + 0.5 - gx) / 5.5
        if abs(u) <= 1:
            yb = math.floor(cy0 + 2.5 * math.sqrt(1 - u * u) - 0.5)
            Rm.set(xx, yb, R(WOOD, 5 if u < -0.2 else 4))
    c.add(Rm, outline=False)
    return make('arrow_bucket', c.done(), (gx, gy), footprint=(1, 1), tags=('arms', 'work:train'))


def build():
    return [weapon_rack(), spear_bundle(), armor_stand(), shields_leaning(), training_dummy(), archery_target(),
            arrow_bucket()]
