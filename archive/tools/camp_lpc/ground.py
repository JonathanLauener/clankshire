"""camp_lpc.ground: grass + dirt ground from the "[LPC] Terrains" sheet (terrain-v7.png), autotiled.

    g = Ground(20, 12, seed=3)
    g.dirt_blob(10, 7, 3.2, 2.2)                 # centre and radii in tiles
    g.dirt_road([(10, 0), (10, 5)], 1)           # polyline in tiles, width in tiles
    g.tall_grass_blob(3, 2, 1.5, 1.2)            # optional extra: a patch of taller, lighter grass
    img = g.render()                             # px.Img, 32 px per tile

How it works: every cell is grass or dirt. Dirt fill tiles go down first, then the grass set is drawn on top:
its edge tiles are transparent where the dirt shows, so grass blades overlap the dirt (the usual LPC look).
The sheet gives each terrain as a 3x7 block: 2 loose patches, 4 inner corners, a 3x3 ring of outer corners and
edges, 3 fills and 2 diagonal joins. A cell picks the whole tile when its neighbourhood matches one of those;
odd neighbourhoods (thin necks, crossings) are assembled from 16 px quarters of the same tiles.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import px  # noqa: E402
import cutlib  # noqa: E402
from grade import mute  # noqa: E402

TERRAIN = 'lpc_terrains/terrain-v7.png'
T = 32
# top-left tile of each 3x7 terrain block in terrain-v7.png
BLOCKS = {
    'dirt_light': (0, 0), 'dirt_brown': (3, 0), 'dirt_dark': (6, 0),
    'grass_green': (0, 7), 'grass_lush': (3, 7), 'grass_dark': (6, 7),
}

_tiles = {}


def _tile(c, r):
    k = (c, r)
    if k not in _tiles:
        _tiles[k] = cutlib.load(TERRAIN).crop(c * T, r * T, T, T)
    return _tiles[k]


class Ground:
    def __init__(self, w_tiles, h_tiles, seed=1, grass='grass_green', dirt='dirt_brown', details=True, tall_grass='grass_lush'):
        self.w, self.h, self.seed = w_tiles, h_tiles, seed
        self.grass, self.dirt, self.details, self.tall = BLOCKS[grass], BLOCKS[dirt], details, BLOCKS[tall_grass]
        self.m = [[False] * w_tiles for _ in range(h_tiles)]        # True = patch of tall grass
        self.d = [[False] * w_tiles for _ in range(h_tiles)]        # True = dirt

    # ----- painting (tile units, floats allowed) -----
    def dirt_blob(self, cx, cy, rx, ry):
        """Elliptic dirt patch: centre (cx, cy), radii (rx, ry), all in tiles."""
        for y in range(self.h):
            for x in range(self.w):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                    self.d[y][x] = True
        return self

    def tall_grass_blob(self, cx, cy, rx, ry):
        """Optional extra: an elliptic patch of taller, lighter grass (drawn only where it is clear of dirt)."""
        for y in range(self.h):
            for x in range(self.w):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                    self.m[y][x] = True
        return self

    def dirt_road(self, points, width=1):
        """Dirt path along a polyline of (x, y) tile coordinates, about `width` tiles wide."""
        reach = width / 2 + 0.21            # +0.21 keeps diagonal runs connected edge to edge
        for y in range(self.h):
            for x in range(self.w):
                px_, py_ = x + 0.5, y + 0.5
                for (ax, ay), (bx, by) in zip(points, points[1:]):
                    vx, vy = bx - ax, by - ay
                    L = vx * vx + vy * vy
                    t = 0.0 if L == 0 else max(0.0, min(1.0, ((px_ - ax) * vx + (py_ - ay) * vy) / L))
                    if math.hypot(px_ - (ax + vx * t), py_ - (ay + vy * t)) <= reach:
                        self.d[y][x] = True
                        break
        return self

    def is_dirt(self, x, y):
        """Dirt at tile (x, y)? Outside the map counts as whatever the nearest edge cell is."""
        return self.d[max(0, min(self.h - 1, y))][max(0, min(self.w - 1, x))]

    def _clean(self):
        """Grass needs to be at least 2 cells thick for the tile set; thinner slivers become dirt."""
        changed = True
        while changed:
            changed = False
            for y in range(self.h):
                for x in range(self.w):
                    if self.d[y][x]:
                        continue
                    n, s = self.is_dirt(x, y - 1), self.is_dirt(x, y + 1)
                    w, e = self.is_dirt(x - 1, y), self.is_dirt(x + 1, y)
                    if (n and s) or (w and e):
                        self.d[y][x] = True
                        changed = True

    # ----- rendering -----
    def _auto(self, out, inside, block, fills, rnd):
        """Draw one terrain block over `out` for every cell where inside(x, y) holds, with its transitions."""
        bx, by = block
        edge = {'n': (bx + 1, by + 2), 's': (bx + 1, by + 4), 'w': (bx, by + 3), 'e': (bx + 2, by + 3)}
        corner = {'nw': (bx, by + 2), 'ne': (bx + 2, by + 2), 'sw': (bx, by + 4), 'se': (bx + 2, by + 4)}
        inner = {'se': (bx + 1, by), 'sw': (bx + 2, by), 'ne': (bx + 1, by + 1), 'nw': (bx + 2, by + 1)}   # where the bite is
        for y in range(self.h):
            for x in range(self.w):
                if not inside(x, y):
                    continue
                ox, oy = x * T, y * T
                N, S, W, E = inside(x, y - 1), inside(x, y + 1), inside(x - 1, y), inside(x + 1, y)
                NW, NE, SW, SE = inside(x - 1, y - 1), inside(x + 1, y - 1), inside(x - 1, y + 1), inside(x + 1, y + 1)
                fill = rnd.choice(fills)
                miss = [k for k, v in (('n', N), ('s', S), ('w', W), ('e', E)) if not v]
                bites = [k for k, v in (('nw', NW), ('ne', NE), ('sw', SW), ('se', SE)) if not v]
                whole = None
                if not miss:
                    if not bites:
                        whole = fill
                    elif len(bites) == 1:
                        whole = inner[bites[0]]
                elif len(miss) == 1:
                    m = miss[0]
                    if all({'n': (SW, SE), 's': (NW, NE), 'w': (NE, SE), 'e': (NW, SW)}[m]):
                        whole = edge[m]
                elif len(miss) == 2 and ''.join(miss) in corner:
                    m = ''.join(miss)
                    if {'nw': SE, 'ne': SW, 'sw': NE, 'se': NW}[m]:
                        whole = corner[m]
                if whole:
                    out.blit(_tile(*whole), ox, oy)
                    continue
                for q, (qx, qy, a, b, diag) in {                       # odd neighbourhood: build it from quarters
                    'nw': (0, 0, N, W, NW), 'ne': (16, 0, N, E, NE), 'sw': (0, 16, S, W, SW), 'se': (16, 16, S, E, SE),
                }.items():
                    if a and b:
                        src = fill if diag else inner[q]
                    elif a:
                        src = edge[q[1]]
                    elif b:
                        src = edge[q[0]]
                    else:
                        src = corner[q]
                    out.blit(_tile(*src).crop(qx, qy, 16, 16), ox + qx, oy + qy)

    def _meadow(self):
        """Tall-grass cells as drawn: only in open grass (one cell away from any dirt) and at least 2 cells thick."""
        g = lambda x, y: not self.is_dirt(x, y)      # noqa: E731
        m = [[self.m[y][x] and all(g(x + i, y + j) for j in (-1, 0, 1) for i in (-1, 0, 1)) for x in range(self.w)] for y in range(self.h)]
        at = lambda x, y: m[max(0, min(self.h - 1, y))][max(0, min(self.w - 1, x))]      # noqa: E731
        changed = True
        while changed:
            changed = False
            for y in range(self.h):
                for x in range(self.w):
                    if m[y][x] and ((not at(x, y - 1) and not at(x, y + 1)) or (not at(x - 1, y) and not at(x + 1, y))):
                        m[y][x] = False
                        changed = True
        return at

    def render(self):
        self._clean()
        rnd = random.Random(self.seed)
        out = px.Img(self.w * T, self.h * T)
        gx, gy = self.grass
        dx, dy = self.dirt
        g = lambda x, y: not self.is_dirt(x, y)      # noqa: E731  grass?
        grass_fill = [(gx + 1, gy + 3)] * 4 + [(gx, gy + 5), (gx + 1, gy + 5), (gx + 2, gy + 5)] * 2 + [(gx + 2, gy + 6)] * 2
        grass_fill = [t for t in grass_fill if _tile(*t).bbox()]          # some blocks lack the extra fill
        dirt_fill = [(dx + 1, dy + 3)] * 4 + [(dx + 2, dy + 5)] * 4 + [(dx + 1, dy + 5)]      # (dx, dy+5) is a dark blot: left out
        for y in range(self.h):                                           # dirt under every cell that shows any
            for x in range(self.w):
                if not all(g(x + i, y + j) for j in (-1, 0, 1) for i in (-1, 0, 1)):
                    out.blit(_tile(*rnd.choice(dirt_fill)), x * T, y * T)
        self._auto(out, g, self.grass, grass_fill, rnd)                   # grass with blades over the dirt edge
        if any(any(r) for r in self.m):                                   # optional patches of taller, lighter grass
            mb = self.tall
            self._auto(out, self._meadow(), mb, [(mb[0] + 1, mb[1] + 3)] * 3 + [(mb[0] + i, mb[1] + 5) for i in range(3)], rnd)
        if self.details:
            self._scatter(out, rnd)
        return mute(out)

    def _scatter(self, out, rnd):
        """Loose grass tufts (the block's own patch tile) on open dirt, so big dirt areas are not bare."""
        gx, gy = self.grass
        for y in range(self.h):
            for x in range(self.w):
                around = [self.is_dirt(x + i, y + j) for j in (-1, 0, 1) for i in (-1, 0, 1)]
                if all(around) and rnd.random() < 0.3:
                    out.blit(_tile(gx, gy + 1), x * T + rnd.randint(-6, 6), y * T + rnd.randint(-6, 6))


if __name__ == '__main__':
    g = Ground(14, 9, seed=2)
    g.dirt_blob(5, 4.5, 3.2, 2.2)
    g.dirt_road([(5, 4), (12, 1.5), (14, 1.5)], 1)
    g.dirt_road([(8, 9), (8, 5)], 1)
    g.dirt_blob(11.5, 6.5, 0.6, 0.6)
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/ground_test.png'
    g.render().scale(2).save(out)
    print(out)
