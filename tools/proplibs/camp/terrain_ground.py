"""terrain_ground: the ground painter (grass, dirt clearings, dirt roads, paved slabs).

    g = Ground(20, 12, seed=7)
    g.dirt_blob(10, 7, 4, 2.5)
    g.dirt_road([(10, 0), (10, 7)], 2)
    g.stone_area(13, 8, 4, 3)
    img = g.render()            # 640 x 384, opaque; the same seed always gives the same ground

All units of the public API are tiles (32 px). Colours are neutral daylight; the compositor grades for night.
"""
import math
import random
import sys

sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..'))
from px import Img, col  # noqa: E402
from terrain_util import h2, vnoise, TILE  # noqa: E402

# ----------------------------------------------------------------------------- colours
G_BASE = col('#587a49')
G_LIGHT = col('#61844d')
G_DARK = col('#507145')
G_TUFT_D = col('#3f5f3d')      # tuft root / shade
G_TUFT_M = col('#6f9453')      # blade
G_TUFT_L = col('#86a95d')      # blade tip in the light
G_TUFT_H = col('#a0bf6c')
G_FRINGE = col('#456640')      # grass lip above a dirt edge
CLOVER_D = col('#3f6a4c')
CLOVER_M = col('#55865a')
CLOVER_L = col('#74a56b')
FL_WHITE, FL_WHITE_S = col('#eee8e6'), col('#c2bccb')
FL_YELLOW, FL_YELLOW_S = col('#edc955'), col('#b98c2c')
FL_BLUE, FL_BLUE_S = col('#a2b0ce'), col('#6a7aa6')
FL_RED, FL_RED_S = col('#c8161d'), col('#7d0f1a')

D_BASE = col('#8b6e4d')
D_LIGHT = col('#9a7d59')
D_PALE = col('#a88c66')
D_DARK = col('#7f6447')
D_EDGE = col('#684f39')
D_DEEP = col('#56412f')
D_RIM = col('#a48862')         # lit lip on the far side of a dirt patch
PEB_L, PEB_M, PEB_D = col('#b9a480'), col('#8f8478'), col('#5a4838')
ST_GREY = [col('#5e5c66'), col('#77757c'), col('#908d90'), col('#a8a5a3'), col('#bfbcb4')]

S_GAP = col('#4b4239')
S_TONES = [col('#7b7779'), col('#87837f'), col('#928d86'), col('#9d978c')]
S_HI = col('#aaa598')
S_HI2 = col('#bab5a6')
S_LO = col('#66626a')
S_CRACK = col('#56525c')
S_MOSS = col('#5f8250')
S_MOSS_D = col('#476944')

GRASS, EDGE, DIRT, SLAB, GAP = 0, 1, 2, 3, 4

# small stamps: one character per pixel
TUFTS = [
    ["..h..",
     "l.l.l",
     ".lml.",
     "..d.."],
    ["l..h.",
     ".l.l.",
     ".mld.",
     "..d.."],
    [".h.l",
     "l.l.",
     ".md."],
    ["l.l",
     ".m.",
     ".d."],
    ["..h...",
     ".l.l.l",
     "l.ml.l",
     ".lmdl.",
     "..dd.."],
    [".l...h.",
     "l.l.l.l",
     ".lmlml.",
     "..d.d.."],
]
TALL = [
    ["..h....",
     "..l..h.",
     "l.l.l..",
     "l.ml.l.",
     ".lmml..",
     ".dmd...",
     "..d...."],
    [".h...l.",
     ".l.h.l.",
     "l.l.l..",
     ".lmld..",
     "..md...",
     "..d...."],
]
CLOVER = [".c.",
          "cCc",
          ".cd"]
STONES = [
    [".hl.",
     "hlmd",
     ".md."],
    ["hl.",
     "lmd",
     ".d."],
    [".hhl.",
     "hllmd",
     "lmmdd",
     ".dd.."],
    ["hl",
     "md"],
]


class Ground:
    def __init__(self, w_tiles, h_tiles, seed=1):
        self.wt, self.ht, self.seed = w_tiles, h_tiles, seed
        self.w, self.h = w_tiles * TILE, h_tiles * TILE
        self._blobs, self._roads, self._stones = [], [], []

    # ----- public API (tile units) -----
    def dirt_blob(self, cx, cy, rx, ry):
        """Organic dirt clearing: centre and radii in tiles."""
        self._blobs.append((cx * TILE, cy * TILE, rx * TILE, ry * TILE))
        return self

    def dirt_road(self, points, width):
        """Trodden road along a polyline of tile coordinates, `width` tiles wide."""
        pts = [(x * TILE, y * TILE) for x, y in points]
        for _ in range(3):                                  # Chaikin corner cutting: no hard bends
            if len(pts) < 3:
                break
            sm = [pts[0]]
            for k in range(len(pts) - 1):
                (xa, ya), (xb, yb) = pts[k], pts[k + 1]
                sm.append((xa * 0.75 + xb * 0.25, ya * 0.75 + yb * 0.25))
                sm.append((xa * 0.25 + xb * 0.75, ya * 0.25 + yb * 0.75))
            sm.append(pts[-1])
            pts = sm
        self._roads.append((pts, width * TILE))
        return self

    def stone_area(self, x, y, w, h):
        """Paved slabs covering the tile rectangle."""
        self._stones.append((int(x * TILE), int(y * TILE), int(w * TILE), int(h * TILE)))
        return self

    # ----- rendering -----
    def render(self):
        w, h, seed = self.w, self.h, self.seed
        rng = random.Random(seed * 7919 + 17)
        S = self._dirt_field()
        slab = self._slabs(rng)
        kind = [GRASS] * (w * h)
        out = Img(w, h, G_BASE)
        p = out.p

        def sget(x, y):
            return S[min(h - 1, max(0, y)) * w + min(w - 1, max(0, x))]

        for y in range(h):
            for x in range(w):
                i = y * w + x
                sl = slab['id'][i]
                if sl >= 0:
                    kind[i] = SLAB
                    continue
                if sl == -2:
                    kind[i] = GAP
                    p[i] = S_GAP
                    continue
                s = S[i]
                if s > -4.0:
                    # which way does the dirt get deeper? grass on the top-left casts a lip shadow onto the dirt
                    g = sget(x + 2, y + 2) - sget(x - 2, y - 2)
                    shaded = g > 0.4
                    ew = 3.4 if shaded else 1.4
                    if s > ew:
                        kind[i] = DIRT
                        p[i] = self._dirt_colour(x, y, s)
                        if not shaded and s <= ew + 1.2 and g < -0.4:
                            p[i] = D_RIM
                    elif s > 0:
                        kind[i] = EDGE
                        p[i] = D_DEEP if (shaded and s <= 1.4) else D_EDGE
                    else:
                        kind[i] = GRASS
                        p[i] = G_FRINGE if s > -1.5 else self._grass_colour(x, y)
                else:
                    p[i] = self._grass_colour(x, y)

        self._paint_slabs(out, slab, kind, rng)
        self._dirt_details(out, kind, S, rng)
        self._grass_details(out, kind, S, rng)
        return out

    # ----- fields -----
    def _dirt_field(self):
        """Per pixel: roughly how many px inside the dirt we are (negative = outside), with a wobbly edge."""
        w, h, seed = self.w, self.h, self.seed
        S = [-99.0] * (w * h)
        for cx, cy, rx, ry in self._blobs:
            m = min(rx, ry)
            for y in range(max(0, int(cy - ry - 12)), min(h, int(cy + ry + 13))):
                for x in range(max(0, int(cx - rx - 12)), min(w, int(cx + rx + 13))):
                    d = math.hypot((x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry)
                    s = (1.0 - d) * m
                    if s > S[y * w + x]:
                        S[y * w + x] = s
        for pts, width in self._roads:
            r = width / 2.0
            for k in range(len(pts) - 1):
                (xa, ya), (xb, yb) = pts[k], pts[k + 1]
                dx, dy = xb - xa, yb - ya
                L2 = dx * dx + dy * dy or 1.0
                for y in range(max(0, int(min(ya, yb) - r - 12)), min(h, int(max(ya, yb) + r + 13))):
                    for x in range(max(0, int(min(xa, xb) - r - 12)), min(w, int(max(xa, xb) + r + 13))):
                        t = ((x + 0.5 - xa) * dx + (y + 0.5 - ya) * dy) / L2
                        t = 0.0 if t < 0 else (1.0 if t > 1 else t)
                        d = math.hypot(x + 0.5 - xa - dx * t, y + 0.5 - ya - dy * t)
                        s = r - d
                        if s > S[y * w + x]:
                            S[y * w + x] = s
        for i, s in enumerate(S):
            if s > -14.0:
                x, y = i % w, i // w
                S[i] = s + (vnoise(x, y, 24, seed + 1) - 0.5) * 11.0 + (vnoise(x, y, 8, seed + 2) - 0.5) * 4.0
        return S

    def _grass_colour(self, x, y):
        seed = self.seed
        v = vnoise(x, y, 44, seed + 5) * 0.62 + vnoise(x, y, 15, seed + 6) * 0.38
        # blades make the borders of the big soft patches a little toothed instead of blobby
        v += ((x * 3 + y * 5) % 4 - 1.5) * 0.006
        if v > 0.585:
            return G_LIGHT
        if v < 0.40:
            return G_DARK
        return G_BASE

    def _dirt_colour(self, x, y, s):
        seed = self.seed
        v = vnoise(x, y, 34, seed + 3) * 0.65 + vnoise(x, y, 11, seed + 4) * 0.35
        if s > 15 and v > 0.50:
            return D_PALE if (v > 0.68 and s > 22) else D_LIGHT   # worn pale in the middle of a road
        if v > 0.66:
            return D_LIGHT
        if v < 0.31:
            return D_DARK
        return D_BASE

    # ----- paving -----
    def _slabs(self, rng):
        """Random-ashlar flagstones on an 8 px grid: big and small slabs interlock, the rim is ragged."""
        w, h = self.w, self.h
        ids = [-1] * (w * h)
        rects = []
        CELL = 8
        big = [(3, 3), (4, 2), (2, 3), (3, 2), (2, 2), (4, 3), (3, 2), (2, 2), (2, 3)]
        small = [(2, 1), (1, 2), (1, 1)]
        for ax, ay, aw, ah in self._stones:
            cols, rows = max(1, aw // CELL), max(1, ah // CELL)
            occ = [[False] * cols for _ in range(rows)]
            area_rects = []
            for r in range(rows):
                for c in range(cols):
                    if occ[r][c]:
                        continue
                    opts = big[:]
                    rng.shuffle(opts)
                    for cw_, ch_ in opts + small:
                        if c + cw_ <= cols and r + ch_ <= rows and not any(occ[r + j][c + i] for j in range(ch_) for i in range(cw_)):
                            for j in range(ch_):
                                for i in range(cw_):
                                    occ[r + j][c + i] = True
                            area_rects.append([ax + c * CELL, ay + r * CELL, cw_ * CELL, ch_ * CELL, c, r, cw_, ch_])
                            break
            for x0, y0, sw, sh, c, r, cw_, ch_ in area_rects:
                on_l, on_t, on_r, on_b = c == 0, r == 0, c + cw_ == cols, r + ch_ == rows
                corner = (on_l or on_r) and (on_t or on_b)
                edge = on_l or on_t or on_r or on_b
                q = rng.random()
                if (corner and q < 0.6) or (edge and q < 0.14):
                    continue                              # missing stone: the ground shows through
                if edge:                                  # ragged rim: border stones are a bit shorter or longer
                    d = rng.choice((-3, -2, -1, 0, 0, 1, 2))
                    if on_l:
                        x0, sw = x0 - d, sw + d
                    if on_r:
                        sw += d
                    d = rng.choice((-3, -2, -1, 0, 0, 1, 2))
                    if on_t:
                        y0, sh = y0 - d, sh + d
                    if on_b:
                        sh += d
                rects.append((x0, y0, sw, sh))
        for n, (x0, y0, sw, sh) in enumerate(rects):
            for y in range(max(0, y0 - 1), min(h, y0 + sh)):
                for x in range(max(0, x0 - 1), min(w, x0 + sw)):
                    inner = x0 <= x < x0 + sw - 1 and y0 <= y < y0 + sh - 1
                    if inner:
                        ids[y * w + x] = n
                    elif ids[y * w + x] == -1:
                        ids[y * w + x] = -2               # earth joint around the stone
            for cx_, cy_ in ((x0, y0), (x0 + sw - 2, y0), (x0, y0 + sh - 2), (x0 + sw - 2, y0 + sh - 2)):
                if 0 <= cx_ < w and 0 <= cy_ < h and rng.random() < 0.85:
                    ids[cy_ * w + cx_] = -2               # knocked-off corner
        return {'id': ids, 'rects': rects}

    def _paint_slabs(self, out, slab, kind, rng):
        w, h, p, ids = self.w, self.h, out.p, slab['id']
        nt = len(S_TONES)
        for n, (x0, y0, sw, sh) in enumerate(slab['rects']):
            ti = int(h2(x0, y0, self.seed + 21) * nt)
            t = S_TONES[ti]
            worn = h2(x0, y0, self.seed + 22)
            for y in range(max(0, y0), min(h, y0 + sh - 1)):
                for x in range(max(0, x0), min(w, x0 + sw - 1)):
                    i = y * w + x
                    if ids[i] != n:
                        continue
                    kind[i] = SLAB
                    c = t
                    top = y == 0 or ids[i - w] != n
                    left = x == 0 or ids[i - 1] != n
                    bot = y == h - 1 or ids[i + w] != n
                    right = x == w - 1 or ids[i + 1] != n
                    if top or left:
                        c = S_HI2 if (top and left) else S_HI
                    if bot or right:
                        c = S_LO
                    if (top and right) or (left and bot):
                        c = t
                    if c is t:
                        # worn, slightly dished middle and a darker damp side on some stones
                        v = vnoise(x, y, 9, self.seed + 23)
                        if worn > 0.5 and v > 0.62 and 2 <= x - x0 < sw - 4 and 2 <= y - y0 < sh - 4:
                            c = S_TONES[min(nt - 1, ti + 1)]
                        elif worn < 0.3 and v < 0.3:
                            c = S_TONES[max(0, ti - 1)]
                    p[i] = c
            # cracks and pits
            if rng.random() < 0.34 and sw > 14 and sh > 12:
                cx_, cy_ = x0 + rng.randint(3, sw - 6), y0 + (0 if rng.random() < 0.5 else sh - 2)
                dy = 1 if cy_ == y0 else -1
                for k in range(rng.randint(4, 9)):
                    if 0 <= cx_ < w and 0 <= cy_ < h and ids[cy_ * w + cx_] == n:
                        p[cy_ * w + cx_] = S_CRACK
                        if cx_ + 1 < w and ids[cy_ * w + cx_ + 1] == n and k % 2:
                            p[cy_ * w + cx_ + 1] = S_HI
                    cy_ += dy
                    cx_ += rng.choice((-1, 0, 0, 1))
            for k in range(rng.randint(0, 2)):
                cx_, cy_ = x0 + rng.randint(3, max(3, sw - 6)), y0 + rng.randint(3, max(3, sh - 6))
                if 0 <= cx_ < w - 1 and 0 <= cy_ < h - 1 and ids[cy_ * w + cx_] == n and ids[(cy_ + 1) * w + cx_ + 1] == n:
                    p[cy_ * w + cx_] = S_CRACK
                    p[(cy_ + 1) * w + cx_ + 1] = S_HI
        # joints: earth, with moss creeping in from the rim; grass lip around the outside
        for y in range(h):
            for x in range(w):
                i = y * w + x
                if ids[i] != -2:
                    continue
                kind[i] = GAP
                rim = any(0 <= x + dx < w and 0 <= y + dy < h and ids[(y + dy) * w + x + dx] == -1
                          for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                under = S_GAP
                if rim:
                    lit = (x + 1 < w and ids[i + 1] >= 0) or (y + 1 < h and ids[i + w] >= 0)
                    under = G_FRINGE if lit else G_TUFT_D
                else:
                    m = vnoise(x, y, 20, self.seed + 24)
                    if m > 0.60 and h2(x, y, self.seed + 25) < 0.8:
                        under = S_MOSS if h2(x, y, self.seed + 26) < 0.45 else S_MOSS_D
                p[i] = under
        # grass creeping over the rim stones
        pal = {'h': G_TUFT_L, 'l': G_TUFT_M, 'm': G_BASE, 'd': G_TUFT_D}
        for x0, y0, sw, sh in slab['rects']:
            for k in range(2):
                if rng.random() < 0.5:
                    continue
                side = rng.randrange(4)
                if side == 0:
                    x, y = x0 + rng.randint(0, sw - 4), y0 - 3
                elif side == 1:
                    x, y = x0 + rng.randint(0, sw - 4), y0 + sh - 3
                elif side == 2:
                    x, y = x0 - 3, y0 + rng.randint(0, sh - 3)
                else:
                    x, y = x0 + sw - 3, y0 + rng.randint(0, sh - 3)
                # only where that side really borders open ground
                probe = {0: (x + 2, y - 1), 1: (x + 2, y + 5), 2: (x - 1, y + 2), 3: (x + 6, y + 2)}[side]
                if 0 <= probe[0] < w and 0 <= probe[1] < h and ids[probe[1] * w + probe[0]] == -1 and kind[probe[1] * w + probe[0]] == GRASS:
                    self._stamp(out, x, y, rng.choice(TUFTS[:4]), pal)

    # ----- stamps -----
    def _stamp(self, out, x, y, rows, pal, kind=None, only=None):
        w, h = self.w, self.h
        for dy, r in enumerate(rows):
            for dx, ch in enumerate(r):
                if ch == '.':
                    continue
                xx, yy = x + dx, y + dy
                if 0 <= xx < w and 0 <= yy < h:
                    if only is not None and kind[yy * w + xx] not in only:
                        continue
                    out.p[yy * w + xx] = pal[ch]

    def _is(self, kind, x, y, kinds):
        return 0 <= x < self.w and 0 <= y < self.h and kind[y * self.w + x] in kinds

    def _dirt_details(self, out, kind, S, rng):
        w, h, p = self.w, self.h, out.p
        area = sum(1 for k in kind if k == DIRT)
        if not area:
            return
        # cart ruts along the wider roads: two soft broken tracks that follow the bends
        for pts, width in self._roads:
            if width < 1.6 * TILE:
                continue
            off = width * 0.20
            for sgn in (-1, 1):
                dist_along = 0.0
                for k in range(len(pts) - 1):
                    (xa, ya), (xb, yb) = pts[k], pts[k + 1]
                    L = math.hypot(xb - xa, yb - ya) or 1.0
                    nx, ny = -(yb - ya) / L, (xb - xa) / L
                    steps = int(L * 1.5) + 1
                    for st in range(steps + 1):
                        t = st / steps
                        d = dist_along + L * t
                        if vnoise(d, 9 * sgn, 34, self.seed + 32) < 0.40:
                            continue
                        wob = (vnoise(d, 3 + sgn, 40, self.seed + 31) - 0.5) * 4
                        x = int(xa + (xb - xa) * t + nx * (off * sgn + wob))
                        y = int(ya + (yb - ya) * t + ny * (off * sgn + wob))
                        if self._is(kind, x, y, (DIRT,)) and S[y * w + x] > 7:
                            p[y * w + x] = D_DARK if (int(d) // 5) % 3 else D_EDGE
                            if self._is(kind, x + 1, y + 1, (DIRT,)) and p[(y + 1) * w + x + 1] not in (D_EDGE, D_DARK):
                                p[(y + 1) * w + x + 1] = D_PALE
                    dist_along += L
        # footprints: a few short trails that follow the roads
        for pts, width in self._roads:
            for trail in range(max(1, int(self._road_len(pts) / 110))):
                k = rng.randrange(len(pts) - 1)
                (xa, ya), (xb, yb) = pts[k], pts[k + 1]
                L = math.hypot(xb - xa, yb - ya) or 1.0
                ux, uy = (xb - xa) / L, (yb - ya) / L
                if rng.random() < 0.5:
                    ux, uy = -ux, -uy
                nx, ny = -uy, ux
                t0 = rng.random()
                side = rng.uniform(-0.3, 0.3) * width
                bx, by = xa + (xb - xa) * t0 + nx * side, ya + (yb - ya) * t0 + ny * side
                for stp in range(rng.randint(5, 9)):
                    fx = int(bx + ux * stp * 8 + nx * (2.5 if stp % 2 else -2.5))
                    fy = int(by + uy * stp * 8 + ny * (2.5 if stp % 2 else -2.5))
                    self._footprint(out, kind, S, fx, fy, abs(ux) > abs(uy))
        # pebbles and small stones
        for n in range(area // 260):
            x, y = rng.randrange(w), rng.randrange(h)
            if not self._is(kind, x, y, (DIRT,)) or not self._is(kind, x + 2, y + 2, (DIRT,)):
                continue
            r = rng.random()
            if r < 0.45:
                p[y * w + x] = PEB_L
                p[(y + 1) * w + x + 1] = PEB_D
            elif r < 0.75:
                p[y * w + x] = PEB_L
                p[y * w + x + 1] = PEB_M
                p[(y + 1) * w + x] = PEB_M
                p[(y + 1) * w + x + 1] = PEB_D
                if self._is(kind, x + 2, y + 2, (DIRT,)):
                    p[(y + 2) * w + x + 1] = D_EDGE
            elif r < 0.9:
                pal = {'h': ST_GREY[4], 'l': ST_GREY[3], 'm': ST_GREY[2], 'd': ST_GREY[0]}
                st = rng.choice(STONES)
                self._stamp(out, x, y, st, pal, kind, (DIRT,))
                for dx in range(1, len(st[0])):
                    if self._is(kind, x + dx, y + len(st), (DIRT,)):
                        p[(y + len(st)) * w + x + dx] = D_EDGE
            else:
                # a short dry crack
                for k in range(rng.randint(3, 6)):
                    if self._is(kind, x + k, y, (DIRT,)):
                        p[(y + (k // 3)) * w + x + k] = D_DARK if k % 4 else D_EDGE
        # grass creeping in over the edge
        for n in range(area // 110):
            x, y = rng.randrange(w), rng.randrange(h)
            if self._is(kind, x, y, (EDGE,)) and vnoise(x, y, 30, self.seed + 41) > 0.42:
                t = rng.choice(TUFTS[:4])
                pal = {'h': G_TUFT_L, 'l': G_TUFT_M, 'm': G_BASE, 'd': G_TUFT_D}
                self._stamp(out, x - 2, y - 3, t, pal)

    def _road_len(self, pts):
        return sum(math.hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]) for k in range(len(pts) - 1))

    def _footprint(self, out, kind, S, x, y, horizontal):
        w, p = self.w, out.p
        cells = ((0, 0), (1, 0), (0, 1), (1, 1), (0, 3)) if not horizontal else ((0, 0), (0, 1), (1, 0), (1, 1), (3, 0))
        if not all(self._is(kind, x + dx, y + dy, (DIRT,)) and S[(y + dy) * w + x + dx] > 5 for dx, dy in cells):
            return
        for dx, dy in cells:
            p[(y + dy) * w + x + dx] = D_DARK if p[(y + dy) * w + x + dx] != D_DARK else D_EDGE

    def _grass_details(self, out, kind, S, rng):
        w, h, p, seed = self.w, self.h, out.p, self.seed
        tiles = self.wt * self.ht

        def clear(x, y, r=3):
            return all(self._is(kind, x + dx, y + dy, (GRASS,)) and S[min(h - 1, max(0, y + dy)) * w + min(w - 1, max(0, x + dx))] < -2.5
                       for dx, dy in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r)))

        tuft_pal = {'h': G_TUFT_H, 'l': G_TUFT_L, 'm': G_TUFT_M, 'd': G_TUFT_D}
        tuft_pal_dim = {'h': G_TUFT_L, 'l': G_TUFT_M, 'm': G_LIGHT, 'd': G_TUFT_D}

        # 1. sparse single blades: only two pixels each, keeps the base calm but not dead flat
        for n in range(tiles * 5):
            x, y = rng.randrange(w), rng.randrange(1, h)
            if clear(x, y, 1):
                if rng.random() < 0.55:
                    p[y * w + x] = G_TUFT_D
                    p[(y - 1) * w + x] = G_TUFT_M
                else:
                    p[y * w + x] = G_TUFT_M
                    if x + 1 < w:
                        p[(y - 1) * w + x + 1] = G_TUFT_M

        # 2. clusters of tufts
        for n in range(int(tiles * 0.62)):
            cx_, cy_ = rng.randrange(w), rng.randrange(h)
            if vnoise(cx_, cy_, 60, seed + 51) < 0.36:
                continue                                    # keep some meadow empty
            cnt = rng.randint(3, 8)
            rad = rng.randint(7, 15)
            dim = rng.random() < 0.3
            for k in range(cnt):
                a, d = rng.uniform(0, math.tau), rng.uniform(0, rad)
                x, y = int(cx_ + math.cos(a) * d * 1.4), int(cy_ + math.sin(a) * d * 0.8)
                if not clear(x + 2, y + 2, 4):
                    continue
                t = rng.choice(TUFTS)
                self._stamp(out, x, y, t, tuft_pal_dim if dim else tuft_pal, kind, (GRASS,))

        # 3. a few patches of taller grass
        for n in range(int(tiles * 0.07)):
            cx_, cy_ = rng.randrange(w), rng.randrange(h)
            for k in range(rng.randint(3, 6)):
                x, y = cx_ + rng.randint(-9, 9), cy_ + rng.randint(-5, 5)
                if clear(x + 3, y + 4, 5):
                    self._stamp(out, x, y, rng.choice(TALL), tuft_pal, kind, (GRASS,))

        # 4. clover patches: a darker cool mat with little trefoils on it
        for n in range(int(tiles * 0.085)):
            cx_, cy_ = rng.randrange(w), rng.randrange(h)
            rx, ry = rng.randint(7, 12), rng.randint(4, 7)
            if not (clear(cx_, cy_, rx) and clear(cx_, cy_, ry)):
                continue
            for y in range(cy_ - ry, cy_ + ry + 1):
                for x in range(cx_ - rx, cx_ + rx + 1):
                    d = ((x - cx_) / rx) ** 2 + ((y - cy_) / ry) ** 2 + (h2(x, y, seed + 61) - 0.5) * 0.5
                    if d < 1.0 and self._is(kind, x, y, (GRASS,)):
                        p[y * w + x] = CLOVER_D
            pal = {'c': CLOVER_M, 'C': CLOVER_L, 'd': G_TUFT_D}
            for k in range(rx * ry // 5):
                a, d = rng.uniform(0, math.tau), rng.uniform(0, 0.8)
                x, y = int(cx_ + math.cos(a) * d * rx) - 1, int(cy_ + math.sin(a) * d * ry) - 1
                self._stamp(out, x, y, CLOVER, pal, kind, (GRASS,))
            if rng.random() < 0.6:
                # white clover heads
                for k in range(rng.randint(1, 3)):
                    x, y = cx_ + rng.randint(-rx + 2, rx - 2), cy_ + rng.randint(-ry + 1, ry - 2)
                    if self._is(kind, x, y, (GRASS,)) and self._is(kind, x, y + 1, (GRASS,)):
                        p[y * w + x] = FL_WHITE
                        p[(y + 1) * w + x] = FL_WHITE_S

        # 5. flowers in small groups
        kinds = ((FL_WHITE, FL_WHITE_S, FL_YELLOW), (FL_YELLOW, FL_YELLOW_S, None), (FL_BLUE, FL_BLUE_S, FL_WHITE),
                 (FL_RED, FL_RED_S, None))
        for n in range(int(tiles * 0.075)):
            cx_, cy_ = rng.randrange(w), rng.randrange(h)
            c1, c2, cc = kinds[int(rng.random() ** 1.6 * len(kinds))]
            for k in range(rng.randint(2, 5)):
                x, y = cx_ + rng.randint(-8, 8), cy_ + rng.randint(-5, 5)
                if not clear(x + 1, y + 2, 3):
                    continue
                if cc is not None:
                    # daisy: cross of petals round a centre, stem below
                    for dx, dy in ((1, 0), (0, 1), (2, 1), (1, 2)):
                        p[(y + dy) * w + x + dx] = c1 if (dx, dy) != (1, 2) else c2
                    p[(y + 1) * w + x + 1] = cc
                    p[(y + 3) * w + x + 1] = G_TUFT_D
                else:
                    p[y * w + x] = c1
                    p[y * w + x + 1] = c1
                    p[(y + 1) * w + x] = c1
                    p[(y + 1) * w + x + 1] = c2
                    p[(y + 2) * w + x + 1] = G_TUFT_D
                    p[(y + 2) * w + x] = G_TUFT_M

        # 6. small stones lying in the grass, with a little shade to the bottom-right
        pal = {'h': ST_GREY[4], 'l': ST_GREY[3], 'm': ST_GREY[2], 'd': ST_GREY[0]}
        for n in range(int(tiles * 0.11)):
            x, y = rng.randrange(w), rng.randrange(h)
            st = rng.choice(STONES)
            if not clear(x + 2, y + 1, 4):
                continue
            self._stamp(out, x, y, st, pal, kind, (GRASS,))
            for dx in range(1, len(st[0]) + 1):
                if self._is(kind, x + dx, y + len(st), (GRASS,)):
                    p[(y + len(st)) * w + x + dx] = G_TUFT_D
            if rng.random() < 0.5 and self._is(kind, x - 1, y + len(st) - 1, (GRASS,)):
                p[(y + len(st) - 1) * w + x - 1] = G_TUFT_M


def sample_ground(seed=7):
    """The 20x12 sample used for terrain-ground.png."""
    g = Ground(20, 12, seed)
    g.dirt_blob(8.5, 6.2, 4.2, 2.6)
    g.dirt_road([(8.5, 0), (8.6, 3.0), (8.5, 6)], 2.2)
    g.dirt_road([(8.5, 6.2), (3.5, 8.2), (0, 8.6)], 1.3)
    g.dirt_road([(9, 6.4), (13.5, 5.0), (17, 5.2), (20, 4.4)], 1.7)
    g.dirt_road([(9.5, 7), (12, 10), (12.4, 12)], 1.0)
    g.stone_area(14, 7.5, 4.5, 3)
    g.dirt_blob(3, 3, 1.6, 1.1)
    return g


if __name__ == '__main__':
    import time
    t = time.time()
    img = sample_ground().render()
    out = '/tmp/camp_own_demo/terrain-ground.png'
    img.scale(2).save(out)
    print('ground', img.w, img.h, round(time.time() - t, 2), 's ->', out)
