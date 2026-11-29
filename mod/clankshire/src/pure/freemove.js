// freemove.js - free movement against the collision grid (G2 rework: movement mode "free", player.js).
// Third G2 user test: "I do not want tile based movement only tile based collision": walking and resting are free,
// only the collision is per cell (restPoint: where a figure let go stands; driftTarget: the optional slow drift).
//
// The figure is a point (its anchor, Spec 02 §3: bottom centre of a tile when it stands on one) with a small foot
// box. Positions are drawing pixels; the grid comes from map collision (pure/grid.js makeGrid). The box collides
// with collision CELLS (W1, fine collision: a cell is tile / grid.k drawing pixels, map.json collision_px; with
// k = 1 a cell is a tile, the behaviour before W1). A cell is blocked for the box when the box overlaps it by more
// than EPS (touching is allowed), so a figure can stand flush against a wall or a small thing and slide along it.
// The parts about tiles stay on the tile grid (grid.free: the foot box rule of grid.js): the nearest anchor, the
// foot tile, portals, settleTarget, driftTarget and the anchor lines of nudge. Below, "tile" in boxFree, cast and
// opening means a cell.
//
//   footBox(tile)                          -> { hw, bh }  half width and height of the foot box, from the tile size
//       (width tile/2, height a little over tile/2: with k = 1 the tile of the nearest anchor and the tile under the
//       foot point are then always free, see the head of player.js; with k > 1 not always, a small thing in a tile
//       blocks the tile but not every place in it)
//   boxAt(p, fb)                           -> [x0, y0, x1, y1]  the box around anchor p: x p-hw .. p+hw,
//                                             y p+1-bh .. p+1 (the feet stand on the last pixel row of a tile)
//   boxFree(grid, tile, box)               -> no blocked cell overlapped by more than EPS
//   cellSize(grid, tile)                   -> { c, k, free }  cell size in drawing pixels, cells per tile, cellFree
//   unit(v)                                -> v / |v| (or [0, 0])
//   nearestTile(tile, p)                   -> [x, y] tile of the nearest anchor (round of the tile index)
//   cast(grid, tile, fb, p, d, max)        -> { dist, hitX, hitY }  how far the box can move from p along the
//       unit vector d before it would overlap a blocked tile (max at most); hitX/hitY: the axis that stops it
//       (both at a corner). A box that overlaps a blocked tile already gives dist 0.
//   footCross(tile, p, d, max, isPortal)   -> { dist, tile } | null  the first tile the foot point p enters along d
//       (within max) for which isPortal(tile) is true; the tile under p at the start never counts (a spawn on a
//       door only triggers when entered again). The foot point is "in" floor(p / tile).
//   opening(grid, tile, fb, p, slide, side, max) -> distance along the unit axis vector `slide` (at most max) after
//       which the box can move towards the unit axis vector `side` again (a slide along a wall ends where the wall
//       does), or Infinity
//   nudge(grid, tile, fb, p, d)            -> offset along the axis across d: moving along the axis vector d is
//       blocked, but the tile ahead of the nearest anchor line, or of the line of the foot tile, is free (a door, a
//       gap): slide onto that line first (corner correction, the figure does not hang on the edge of a gap); 0 if
//       that does not help. The two lines differ in the upper half of a tile (the anchor sits at its bottom): a
//       figure resting there faces the tile beside its foot tile (E's "door in front", G2 review), so that line
//       counts too. The box spans at most two lines across, so at most one of them is free ahead. With k > 1 the
//       gap is decided at cell level (review of W1): a line counts when the box slides onto it freely and from there
//       gets through the whole cell strip that stops it now (a thin fence in a tile's outer cells, a gap inside the
//       own tile row); grid.free is not asked.
//   settleRoute(grid, tile, fb, p)         -> { tile, path } | null  the way onto a free anchor (a change to a grid
//       mode): the free tile of the nine round the nearest anchor whose anchor is nearest to p and that the box
//       reaches in a straight line (path []; with k = 1 the tile of the nearest anchor always does); with k > 1
//       maybe none (a small thing between): then a way of straight pieces p -> path[0] -> ... -> anchor, found by a
//       breadth-first search over a lattice of points within SETTLE_RADIUS tiles (latticeRoute); null if there is no
//       such way (the figure stays). Never a blocked tile, never through a blocked cell (review of W1).
//   settleTarget(grid, tile, fb, p)        -> [x, y] | null  the tile of settleRoute
//   footTile(tile, p)                      -> [x, y] the tile under the foot point: floor(p / tile) (motion.tileAt;
//       doors and gates trigger there, the dump's player.tile in free mode)
//   restCandidates(p, dir, further)        -> whole-pixel points round p in the order they are tried: per axis
//       forward along dir first (ceil for +, floor for -; an axis without motion: the nearer side first), then the
//       other side; further: also the next pixel forward on a moving axis (before the side behind). Fewer second
//       choices first, then the nearer point. A value within 1e-6 of a whole pixel counts as that pixel.
//   restPoint(grid, tile, fb, p, isPortal, dir, accept) -> [x, y] where a figure let go at p stands (G2, third user
//       test: no snapping onto a tile): the first of restCandidates(p, dir) whose box is free. dir (the way the
//       figure went, optional): never back against it, so a stop never draws the figure backwards (G2 review: at
//       most one pixel forward instead of the nearest pixel); without dir the nearest whole pixel. accept(q)
//       (optional): an extra condition tried first on the points of restCandidates(p, dir, true) that are not
//       behind p (player.js: the camera at rest must not go back either). A point whose foot tile is another tile
//       than p's and a portal is skipped (rounding never enters a door); p itself if no such point fits (only when
//       p's box is not free)
//   driftTarget(grid, tile, fb, p, isPortal) -> [x, y] | null  the tile a resting figure slowly drifts onto: like
//       settleTarget, but never a portal tile and never a way on which the foot point enters one; null if none of
//       the nine tiles round the nearest anchor qualifies (the figure stays where it is)
//   plan(grid, tile, fb, p, vec, opts)     -> { kind, to, dir, end, portal, dist } | null  where the figure goes for
//       the key vector vec ([-1|0|1, -1|0|1], diagonal allowed), until the next event:
//         kind "move"  along unit(vec); end "wall" (contact), or "portal" (the foot point entered a portal tile)
//         kind "slide" vec is diagonal and blocked: along the free component; end "open" (the diagonal is free
//                      again), "wall" or "portal"
//         kind "nudge" vec is straight and blocked: across onto the anchor line of a free gap; end "aligned"
//       null: blocked (the figure only turns). opts: { isPortal(tile), prefer: 0 | 1 (axis tried first for a
//       slide: the axis of the newest key) }. `dir` is the unit vector of the leg.
// Pure: imports only pure/, no side effects, no clock.
import { tileCenter } from "./motion.js";

export const EPS = 1e-6;
export const MIN_MOVE = 0.005;       // drawing pixels: a shorter way counts as blocked (no endless tiny legs)
export const PORTAL_EPS = 0.001;     // a leg that enters a portal tile ends this far inside it
const AFTER = 0.01;                  // opening(): look this far past a boundary (the box has left the tile)
const GUARD = 4096;

export function footBox(tile) {
  return { hw: Math.max(1, Math.floor(tile / 4)), bh: Math.floor(tile / 2) + 1 };
}

export function boxAt(p, fb) {
  return [p[0] - fb.hw, p[1] + 1 - fb.bh, p[0] + fb.hw, p[1] + 1];
}

/** Cell indices overlapped by more than EPS on one axis: [first, last] (last < first: none). */
function span(a0, a1, tile) {
  return [Math.floor((a0 + EPS) / tile), Math.ceil((a1 - EPS) / tile) - 1];
}

export function cellSize(grid, tile) {
  const k = grid && Number.isInteger(grid.k) && grid.k > 1 && typeof grid.cellFree === "function" ? grid.k : 1;
  return { c: tile / k, k, free: k > 1 ? grid.cellFree : (x, y) => grid.free(x, y) };
}

export function boxFree(grid, tile, b) {
  const { c, free } = cellSize(grid, tile);
  const [c0, c1] = span(b[0], b[2], c), [r0, r1] = span(b[1], b[3], c);
  for (let y = r0; y <= r1; y++) for (let x = c0; x <= c1; x++) if (!free(x, y)) return false;
  return true;
}

export function unit(v) {
  const l = Math.hypot(v[0], v[1]);
  return l > 0 ? [v[0] / l, v[1] / l] : [0, 0];
}

export function nearestTile(tile, p) {
  return [Math.round((p[0] - Math.floor(tile / 2)) / tile), Math.round((p[1] - (tile - 1)) / tile)];
}

function sgn(v) {
  return v > 0 ? 1 : v < 0 ? -1 : 0;
}

export function cast(grid, T, fb, p, d, max = Infinity) {
  const dx = d[0], dy = d[1];
  const b = boxAt(p, fb);
  if (!boxFree(grid, T, b)) return { dist: 0, hitX: dx !== 0, hitY: dy !== 0 };
  const { c: tile, free } = cellSize(grid, T);           // from here on a "tile" is a cell
  if (!dx && !dy) return { dist: 0, hitX: false, hitY: false };
  // Next boundary per axis that the leading edge reaches (index of the grid line).
  let kx = dx > 0 ? Math.ceil(b[2] / tile - EPS) : dx < 0 ? Math.floor(b[0] / tile + EPS) : 0;
  let ky = dy > 0 ? Math.ceil(b[3] / tile - EPS) : dy < 0 ? Math.floor(b[1] / tile + EPS) : 0;
  for (let g = 0; g < GUARD; g++) {
    const sx = dx > 0 ? (kx * tile - b[2]) / dx : dx < 0 ? (kx * tile - b[0]) / dx : Infinity;
    const sy = dy > 0 ? (ky * tile - b[3]) / dy : dy < 0 ? (ky * tile - b[1]) / dy : Infinity;
    const s = Math.max(0, Math.min(sx, sy));
    if (s >= max) return { dist: max, hitX: false, hitY: false };
    const crossX = sx <= s + EPS, crossY = sy <= s + EPS;
    const nx = dx > 0 ? kx : kx - 1;            // the column (row) the box enters at this boundary
    const ny = dy > 0 ? ky : ky - 1;
    let [c0, c1] = span(b[0] + dx * s, b[2] + dx * s, tile);
    let [r0, r1] = span(b[1] + dy * s, b[3] + dy * s, tile);
    // Every column (row) the leading edge has entered counts, even when it overlaps it by less than EPS: else a
    // diagonal whose two crossings lie between EPS and EPS/|d| apart never tests the corner tile (review: the box
    // slipped into a blocked corner).
    if (dx > 0) c1 = Math.max(c1, kx - 1); else if (dx < 0) c0 = Math.min(c0, kx);
    if (dy > 0) r1 = Math.max(r1, ky - 1); else if (dy < 0) r0 = Math.min(r0, ky);
    if (crossY) { r0 = Math.min(r0, ny); r1 = Math.max(r1, ny); }    // entered at the same moment: the corner tile
    if (crossX) { c0 = Math.min(c0, nx); c1 = Math.max(c1, nx); }
    let hitX = false, hitY = false;
    if (crossX) for (let y = r0; y <= r1 && !hitX; y++) if (!free(nx, y)) hitX = true;
    if (crossY) for (let x = c0; x <= c1 && !hitY; x++) if (!free(x, ny)) hitY = true;
    if (hitX || hitY) return { dist: s, hitX, hitY };
    if (crossX) kx += sgn(dx);
    if (crossY) ky += sgn(dy);
  }
  return { dist: 0, hitX: dx !== 0, hitY: dy !== 0 };
}

export function footCross(tile, p, d, max, isPortal) {
  const dx = d[0], dy = d[1];
  if (!isPortal || (!dx && !dy)) return null;
  let cx = Math.floor(p[0] / tile), cy = Math.floor(p[1] / tile);
  // Moving towards +: the next tile begins at (c + 1) * tile; towards -: the foot leaves c below c * tile.
  let bx = dx > 0 ? (cx + 1) * tile : cx * tile;
  let by = dy > 0 ? (cy + 1) * tile : cy * tile;
  for (let g = 0; g < GUARD; g++) {
    const sx = dx > 0 ? (bx - p[0]) / dx : dx < 0 ? (bx - p[0]) / dx : Infinity;
    const sy = dy > 0 ? (by - p[1]) / dy : dy < 0 ? (by - p[1]) / dy : Infinity;
    const s = Math.max(0, Math.min(sx, sy));
    if (s > max) return null;
    if (sx <= s + EPS) { cx += sgn(dx); bx += sgn(dx) * tile; }
    if (sy <= s + EPS) { cy += sgn(dy); by += sgn(dy) * tile; }
    if (isPortal([cx, cy])) return { dist: s, tile: [cx, cy] };
  }
  return null;
}

export function opening(grid, T, fb, p, slide, side, max) {
  const a = slide[0] ? 0 : 1, sa = sgn(slide[a]);      // the axis of the slide
  const b = 1 - a, sb = sgn(side[b]);                  // the side the figure wants to go to
  if (!sa || !sb) return Infinity;
  const { c: tile, free: cellFree } = cellSize(grid, T);   // a "tile" here is a cell
  const box = boxAt(p, fb);
  const free = (s) => {
    const q = box.slice();
    q[a] += sa * s;
    q[a + 2] += sa * s;
    // The strip just beyond the box towards the side. An edge less than MIN_MOVE short of a boundary counts as
    // flush (plan() takes such a way as blocked): the strip is the row or column beyond that boundary, not the one
    // the edge is in (review: a figure 0.003 px off a wall went on in 0.01 px slides and stood still).
    const edge = sb > 0 ? q[b + 2] : q[b];
    const k = sb > 0 ? Math.floor((edge + MIN_MOVE) / tile) : Math.ceil((edge - MIN_MOVE) / tile) - 1;
    const [i0, i1] = span(q[a], q[a + 2], tile);
    for (let i = i0; i <= i1; i++) {
      const t = a === 0 ? [i, k] : [k, i];
      if (!cellFree(t[0], t[1])) return false;
    }
    return true;
  };
  if (free(AFTER)) return Math.min(AFTER, max);
  // The strip only gets free where the trailing edge leaves a cell.
  const trail = sa > 0 ? box[a] : box[a + 2];
  let m = sa > 0 ? Math.floor(trail / tile + EPS) + 1 : Math.ceil(trail / tile - EPS) - 1;
  for (let g = 0; g < GUARD; g++) {
    const s = Math.abs(m * tile - trail) + AFTER;
    if (s > max) return Infinity;
    if (free(s)) return s;
    m += sa;
  }
  return Infinity;
}

export function nudge(grid, tile, fb, p, d) {
  const a = d[0] ? 0 : 1, s = sgn(d[a]), b = 1 - a;
  if (!s || d[b]) return 0;
  const cs = cellSize(grid, tile);
  const n = nearestTile(tile, p), f = footTile(tile, p);
  const lines = n[b] === f[b] ? [n[b]] : [n[b], f[b]];
  if (cs.k > 1) return nudgeFine(grid, tile, fb, p, d, a, b, n, lines, cs.c);
  const box = boxAt(p, fb);
  const k = s > 0 ? Math.ceil(box[a + 2] / tile - EPS) : Math.floor(box[a] / tile + EPS) - 1;   // the tile ahead
  for (const line of lines) {
    const own = b === 1 ? [n[0], line] : [line, n[1]];
    const ahead = a === 0 ? [k, line] : [line, k];
    if (!grid.free(ahead[0], ahead[1]) || !grid.free(own[0], own[1])) continue;
    const off = tileCenter(tile, own)[b] - p[b];
    if (Math.abs(off) <= MIN_MOVE) continue;
    const dir = b === 0 ? [sgn(off), 0] : [0, sgn(off)];
    if (cast(grid, tile, fb, p, dir, Math.abs(off)).dist >= Math.abs(off) - EPS) return off;
  }
  return 0;
}

/** nudge with fine collision (k > 1): whether there is a gap is decided at cell level, not from grid.free (whose foot
 *  box rule does not see a thin wall in a tile's outer cells, and whose "tile ahead" may be the own tile; review of
 *  W1). An anchor line counts when the box can slide onto it and, from there, the box gets through the whole cell
 *  strip that stops it now (a forward cast of one cell). */
function nudgeFine(grid, tile, fb, p, d, a, b, n, lines, c) {
  for (const line of lines) {
    const own = b === 1 ? [n[0], line] : [line, n[1]];
    const off = tileCenter(tile, own)[b] - p[b];
    if (Math.abs(off) <= MIN_MOVE) continue;
    const dir = b === 0 ? [sgn(off), 0] : [0, sgn(off)];
    if (cast(grid, tile, fb, p, dir, Math.abs(off)).dist < Math.abs(off) - EPS) continue;
    const q = [p[0], p[1]];
    q[b] += off;
    if (cast(grid, tile, fb, q, d, c).dist >= c - EPS) return off;
  }
  return 0;
}

const AROUND = [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, 1], [1, -1], [-1, -1]];

/** Whether the box gets from p to q in a straight line. */
function reaches(grid, tile, fb, p, q) {
  const dist = Math.hypot(q[0] - p[0], q[1] - p[1]);
  if (dist <= EPS) return true;
  return cast(grid, tile, fb, p, unit([q[0] - p[0], q[1] - p[1]]), dist).dist >= dist - EPS;
}

export function settleRoute(grid, tile, fb, p) {
  const n = nearestTile(tile, p);
  // 1. the nearest free anchor of the nine round the nearest one that the box reaches in a straight line
  let best = null;
  for (const [ox, oy] of AROUND) {
    const t = [n[0] + ox, n[1] + oy];
    if (!grid.free(t[0], t[1])) continue;
    const c = tileCenter(tile, t);
    const dist = Math.hypot(c[0] - p[0], c[1] - p[1]);
    if (best && dist >= best.dist - EPS) continue;
    if (!reaches(grid, tile, fb, p, c)) continue;
    best = { t, dist };
  }
  if (best) return { tile: best.t, path: [] };
  // 2. (only with k > 1) none: a way of straight pieces over a lattice of points round p (review of W1)
  return latticeRoute(grid, tile, fb, p, SETTLE_RADIUS);
}

const SETTLE_RADIUS = 6;           // tiles: how far settleRoute's lattice search looks

/** Breadth-first search over lattice points (step g: half a cell when that keeps every anchor on the lattice, else
 *  one drawing pixel; x = i·g, y + 1 = j·g like an anchor) within `radius` tiles of p: from p onto one of the four
 *  lattice points round it, then four ways between neighbours, every piece a straight way the box can go (cast);
 *  the goal is the anchor of a free tile. -> { tile, path } (path: the points between p and the anchor, a straight
 *  run merged into one piece) or null. */
function latticeRoute(grid, tile, fb, p, radius) {
  const { c } = cellSize(grid, tile);
  const half = Math.floor(tile / 2);
  let g = c % 2 === 0 ? c / 2 : c;
  if (!Number.isInteger(g) || g < 1 || half % g || tile % g) g = 1;
  const R = radius * tile;
  const i0 = Math.ceil((p[0] - R) / g), i1 = Math.floor((p[0] + R) / g);
  const j0 = Math.ceil((p[1] + 1 - R) / g), j1 = Math.floor((p[1] + 1 + R) / g);
  const W = i1 - i0 + 1, H = j1 - j0 + 1;
  if (W < 1 || H < 1) return null;
  const at = (n) => [(i0 + (n % W)) * g, (j0 + Math.floor(n / W)) * g - 1];
  const goal = (q) => {
    if ((q[0] - half) % tile || (q[1] + 1) % tile) return null;
    const t = [(q[0] - half) / tile, (q[1] + 1) / tile - 1];
    return grid.free(t[0], t[1]) ? t : null;
  };
  const parent = new Int32Array(W * H).fill(-2);           // -2 unseen, -1 reached from p
  const queue = [];
  for (const i of [Math.floor(p[0] / g), Math.ceil(p[0] / g)]) {
    for (const j of [Math.floor((p[1] + 1) / g), Math.ceil((p[1] + 1) / g)]) {
      if (i < i0 || i > i1 || j < j0 || j > j1) continue;
      const n = (j - j0) * W + (i - i0);
      if (parent[n] !== -2 || !reaches(grid, tile, fb, p, at(n))) continue;
      parent[n] = -1;
      queue.push(n);
    }
  }
  for (let h = 0; h < queue.length; h++) {
    const n = queue[h], q = at(n);
    const t = goal(q);
    if (t) {
      const pts = [];
      for (let m = parent[n]; m >= 0; m = parent[m]) pts.unshift(at(m));
      const pc = [p, ...pts, q];
      const path = [];
      for (let k = 1; k < pc.length - 1; k++) {
        const u = pc[k - 1], v = pc[k], w = pc[k + 1];
        const cross = (v[0] - u[0]) * (w[1] - v[1]) - (v[1] - u[1]) * (w[0] - v[0]);
        if (Math.abs(cross) > EPS) path.push(v);        // on one line with its neighbours: one piece
      }
      return { tile: t, path };
    }
    const x = n % W, y = Math.floor(n / W);
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nx = x + dx, ny = y + dy;
      if (nx < 0 || ny < 0 || nx >= W || ny >= H) continue;
      const m = ny * W + nx;
      if (parent[m] !== -2 || !reaches(grid, tile, fb, q, at(m))) continue;
      parent[m] = n;
      queue.push(m);
    }
  }
  return null;
}

export function settleTarget(grid, tile, fb, p) {
  const r = settleRoute(grid, tile, fb, p);
  return r ? r.tile : null;
}

export function footTile(tile, p) {
  return [Math.floor(p[0] / tile), Math.floor(p[1] / tile)];
}

export function restCandidates(p, dir, further) {
  const opts = [0, 1].map((c) => {
    const v = p[c];
    const lo = Math.floor(v + 1e-6), hi = Math.ceil(v - 1e-6);
    const s = dir && Math.abs(dir[c]) > 1e-6 ? sgn(dir[c]) : 0;
    if (!s) return lo === hi ? [lo] : v - lo <= hi - v ? [lo, hi] : [hi, lo];
    const fwd = s > 0 ? hi : lo, back = s > 0 ? lo : hi;
    const out = [fwd];
    if (further) out.push(fwd + s);
    if (back !== fwd) out.push(back);
    return out;
  });
  const cands = [];
  opts[0].forEach((x, i) => opts[1].forEach((y, j) => cands.push({ q: [x, y], rank: i + j, d: Math.hypot(x - p[0], y - p[1]) })));
  cands.sort((u, w) => u.rank - w.rank || u.d - w.d);
  return cands.map((c) => c.q);
}

export function restPoint(grid, tile, fb, p, isPortal, dir = null, accept = null) {
  const own = footTile(tile, p);
  const fits = (q) => {
    if (!boxFree(grid, tile, boxAt(q, fb))) return false;
    const t = footTile(tile, q);
    return !((t[0] !== own[0] || t[1] !== own[1]) && isPortal && isPortal(t));
  };
  const ahead = (q) => [0, 1].every((c) => !dir || Math.abs(dir[c]) <= 1e-6 || (q[c] - p[c]) * sgn(dir[c]) >= -1e-6);
  if (accept) for (const q of restCandidates(p, dir, true)) if (ahead(q) && fits(q) && accept(q)) return q;
  for (const q of restCandidates(p, dir, false)) if (fits(q)) return q;
  return [p[0], p[1]];
}

export function driftTarget(grid, tile, fb, p, isPortal) {
  const n = nearestTile(tile, p);
  let best = null;
  for (const [ox, oy] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, 1], [1, -1], [-1, -1]]) {
    const t = [n[0] + ox, n[1] + oy];
    if (!grid.free(t[0], t[1]) || (isPortal && isPortal(t))) continue;
    const c = tileCenter(tile, t);
    const dist = Math.hypot(c[0] - p[0], c[1] - p[1]);
    if (best && dist >= best.dist - EPS) continue;
    if (dist > EPS) {
      const d = unit([c[0] - p[0], c[1] - p[1]]);
      if (cast(grid, tile, fb, p, d, dist).dist < dist - EPS) continue;
      if (isPortal && footCross(tile, p, d, dist, isPortal)) continue;
    }
    best = { t, dist };
  }
  return best ? best.t : null;
}

function leg(tile, p, d, dist, kind, end, isPortal) {
  let s = dist;
  let portal = null;
  const pc = footCross(tile, p, d, dist, isPortal);
  if (pc && pc.dist + PORTAL_EPS <= dist + EPS) {
    s = Math.min(dist, pc.dist + PORTAL_EPS);
    end = "portal";
    portal = pc.tile;
  }
  return { kind, to: [p[0] + d[0] * s, p[1] + d[1] * s], dir: d, end, portal, dist: s };
}

export function plan(grid, tile, fb, p, vec, opts = {}) {
  const isPortal = opts.isPortal || null;
  if (!vec || (!vec[0] && !vec[1])) return null;
  const d = unit(vec);
  const r = cast(grid, tile, fb, p, d);
  if (r.dist > MIN_MOVE) return leg(tile, p, d, r.dist, "move", "wall", isPortal);
  if (vec[0] && vec[1]) {
    // Blocked diagonally: slide along the free component (the axis of the newest key first) until the diagonal
    // is free again or the slide meets a wall.
    for (const a of opts.prefer === 1 ? [1, 0] : [0, 1]) {
      const dd = a === 0 ? [sgn(vec[0]), 0] : [0, sgn(vec[1])];
      const rr = cast(grid, tile, fb, p, dd);
      if (rr.dist <= MIN_MOVE) continue;
      const side = a === 0 ? [0, sgn(vec[1])] : [sgn(vec[0]), 0];
      const op = opening(grid, tile, fb, p, dd, side, rr.dist);
      const open = op < rr.dist - MIN_MOVE;
      return leg(tile, p, dd, open ? op : rr.dist, "slide", open ? "open" : "wall", isPortal);
    }
    return null;
  }
  const off = nudge(grid, tile, fb, p, d);
  if (off) {
    const dd = d[0] ? [0, sgn(off)] : [sgn(off), 0];
    return leg(tile, p, dd, Math.abs(off), "nudge", "aligned", isPortal);
  }
  return null;
}
