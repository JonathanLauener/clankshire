"""collision: the collision grid of a map as the engine reads it (Spec 01 section 4, Spec 02 section 6; W1).

`collision` has one character per collision cell ("." walkable, anything else blocked). `collision_px` (drawing
pixels per cell, divides `tile`, default `tile`) gives k = tile / collision_px cells per tile side. The tile grid
(path finding, spawns, spots, portals, the grid modes) comes from the cells with the same rule as
mod/clankshire/src/pure/grid.js makeGrid: a tile is free when the foot box (pure/freemove.js footBox) of a figure on the
tile's anchor (bottom centre, motion.tileCenter) overlaps no blocked cell by more than EPS. With k = 1 that is the
tile's own character. tests/tools/test_collision.py and tests/unit/grid_fine.test.mjs check both with the same
fixture (tests/fixtures/collision_k4.json).
"""
import math

EPS = 1e-6


def foot_box(tile):
    """(hw, bh): half width and height of the foot box (pure/freemove.js footBox)."""
    return max(1, tile // 4), tile // 2 + 1


def tile_box_cells(k, tile):
    """(cx0, cx1, cy0, cy1): the cells (relative to the tile's first cell, inclusive) that the foot box on the tile's
    anchor overlaps by more than EPS (pure/grid.js tileBoxCells)."""
    c = tile / k
    hw, bh = foot_box(tile)
    ax, ay = tile // 2, tile - 1
    x0, x1, y0, y1 = ax - hw, ax + hw, ay + 1 - bh, ay + 1
    return (math.floor((x0 + EPS) / c), math.ceil((x1 - EPS) / c) - 1,
            math.floor((y0 + EPS) / c), math.ceil((y1 - EPS) / c) - 1)


def cells_per_tile(tile, collision_px):
    """k for a map, or None when collision_px is not a whole number >= 1 that divides tile. None for collision_px
    means the key is missing: k = 1."""
    if collision_px is None:
        return 1
    if not (isinstance(collision_px, int) and not isinstance(collision_px, bool) and collision_px >= 1):
        return None
    if not (isinstance(tile, int) and not isinstance(tile, bool) and tile > 0) or tile % collision_px:
        return None
    return tile // collision_px


def tile_rows(cells, k=1, tile=None):
    """The tile grid of the cell rows `cells` as rows of "." (free) and "#" (blocked). Rows may differ in length
    (missing cells are blocked, like outside); the grid is ceil(widest / k) x ceil(rows / k) tiles. tile: the tile
    size in drawing pixels (default 2 * k)."""
    tile = tile or 2 * k
    ch = len(cells)
    cw = max((len(r) for r in cells), default=0)

    def free(cx, cy):
        return 0 <= cy < ch and 0 <= cx < len(cells[cy]) and cells[cy][cx] == '.'

    bx0, bx1, by0, by1 = tile_box_cells(k, tile)
    out = []
    for ty in range((ch + k - 1) // k):
        row = []
        for tx in range((cw + k - 1) // k):
            ok = all(free(tx * k + cx, ty * k + cy) for cy in range(by0, by1 + 1) for cx in range(bx0, bx1 + 1))
            row.append('.' if ok else '#')
        out.append(''.join(row))
    return out


def thin_walls(cells, k, tile=None):
    """Pairs ((x, y), (x2, y2)) of neighbouring tiles that are both free while blocked cells lie between their
    anchors in the way of the foot box (a thin wall or fence near the tile border, which the anchor rule does not
    see): figures on the tile grid would walk through it, the free player would not. Never any with k = 1."""
    tile = tile or 2 * k
    rows = tile_rows(cells, k, tile)
    ch = len(cells)

    def free(cx, cy):
        return 0 <= cy < ch and 0 <= cx < len(cells[cy]) and cells[cy][cx] == '.'

    def tfree(x, y):
        return 0 <= y < len(rows) and 0 <= x < len(rows[y]) and rows[y][x] == '.'

    bx0, bx1, by0, by1 = tile_box_cells(k, tile)
    out = []
    for ty in range(len(rows)):
        for tx in range(len(rows[ty])):
            if not tfree(tx, ty):
                continue
            if tfree(tx + 1, ty) and not all(free(cx, ty * k + cy) for cy in range(by0, by1 + 1)
                                              for cx in range(tx * k + bx0, (tx + 1) * k + bx1 + 1)):
                out.append(((tx, ty), (tx + 1, ty)))
            if tfree(tx, ty + 1) and not all(free(tx * k + cx, cy) for cx in range(bx0, bx1 + 1)
                                              for cy in range(ty * k + by0, (ty + 1) * k + by1 + 1)):
                out.append(((tx, ty), (tx, ty + 1)))
    return out
