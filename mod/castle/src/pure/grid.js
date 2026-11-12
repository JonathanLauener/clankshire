// grid.js - walkability grid and path finding in TILE coordinates (Spec 02 §6, §14).
//
//   makeGrid(rows, k = 1, tile = 2 * k)         -> { w, h, free(x, y), k, cw, ch, cellFree(cx, cy), ... }
//       rows: collision lines from map.json, "." = walkable, any other character = blocked. One character is one
//       collision CELL; k = cells per tile side (map.json collision_px: k = tile / collision_px, Spec 01 §4; 1 =
//       one cell per tile). Outside the rows is blocked; rows may differ in length (missing cells are blocked).
//       cw x ch: the cell grid (widest row x number of rows), cellFree(cx, cy) a cell. w x h = ceil(cw / k) x
//       ceil(ch / k): the TILE grid used by path finding, spots, the grid modes and the figures. Rule (W1): a tile
//       is free when the foot box (freemove.footBox(tile)) of a figure on that tile's anchor (motion.tileCenter,
//       bottom centre) overlaps no blocked cell by more than a hair (tileBoxCells). With k = 1 the box lies inside
//       its tile, so a tile is free exactly when its character is "." (tests/unit/grid_fine.test.mjs checks this
//       over every map in content/). tile: the tile size in drawing pixels (state.js passes the map's).
//   tileBoxCells(k, tile)                       -> [cx0, cx1, cy0, cy1] the cells (relative to the tile's first
//       cell, inclusive) the foot box on the tile's anchor overlaps by more than a hair
//   collisionK(map)                             -> k of a map (manifest or map.json): tile / collision_px, 1 without
//       collision_px or for a value that does not divide the tile (validate reports that)
//   gridOf(map)                                 -> makeGrid(map.collision, collisionK(map), map.tile)
//   findPath(grid, from, to)                    -> [[x,y], ...] including start and goal, or null.
//       A*, four directions. Always a shortest path; among shortest paths the one with the fewest turns
//       (fewer straight pieces = fewer transitions). Deterministic. The start may be blocked (a figure can
//       always walk off the tile it stands on); a blocked or outside goal gives null. from == to -> [from].
//   nearestFree(grid, at, taken, maxRadius = 6) -> [x,y] or null
//       Nearest walkable tile not in `taken` (anything with has("x,y"), e.g. a Set), by walking distance
//       (breadth-first, walls are respected, other figures never block). `at` itself counts if free and not
//       taken. Returns null if nothing is found within maxRadius steps.
//   runLength(grid, from, dir, max = 99)         -> number of free tiles in direction dir (not counting from)
//
// Helpers: DIRS, DIR_NAMES, tileKey([x,y]) -> "x,y", step([x,y], dir), dirToward(a, b).
// Pure: no imports outside pure/, no side effects.
import { footBox, EPS } from "./freemove.js";

export const DIR_NAMES = ["down", "left", "right", "up"];
export const DIRS = { down: [0, 1], left: [-1, 0], right: [1, 0], up: [0, -1] };
const DX = [0, -1, 1, 0];
const DY = [1, 0, 0, -1];

export function tileKey(at) {
  return at[0] + "," + at[1];
}

export function step(at, dir) {
  const d = DIRS[dir];
  return d ? [at[0] + d[0], at[1] + d[1]] : [at[0], at[1]];
}

// Direction from tile a toward tile b along the dominant axis (vertical wins a tie), null if equal.
export function dirToward(a, b) {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  if (dx === 0 && dy === 0) return null;
  if (Math.abs(dy) >= Math.abs(dx)) return dy > 0 ? "down" : "up";
  return dx > 0 ? "right" : "left";
}

function isTile(t) {
  return Array.isArray(t) && t.length >= 2 && Number.isInteger(t[0]) && Number.isInteger(t[1]);
}

export function tileBoxCells(k, tile) {
  const c = tile / k, fb = footBox(tile);
  const ax = Math.floor(tile / 2), ay = tile - 1;           // the anchor inside its tile (motion.tileCenter)
  const x0 = ax - fb.hw, x1 = ax + fb.hw, y0 = ay + 1 - fb.bh, y1 = ay + 1;
  return [Math.floor((x0 + EPS) / c), Math.ceil((x1 - EPS) / c) - 1, Math.floor((y0 + EPS) / c), Math.ceil((y1 - EPS) / c) - 1];
}

export function collisionK(map) {
  const t = map && map.tile, cp = map && map.collision_px;
  if (!Number.isInteger(t) || t < 1 || !Number.isInteger(cp) || cp < 1 || t % cp) return 1;
  return t / cp;
}

export function gridOf(map) {
  return makeGrid((map && map.collision) || [], collisionK(map), map && map.tile > 0 ? map.tile : undefined);
}

export function makeGrid(rows, k = 1, tile = 2 * k) {
  if (!Number.isInteger(k) || k < 1) k = 1;
  const list = Array.isArray(rows) ? rows : [];
  const ch = list.length;
  let cw = 0;
  for (let y = 0; y < ch; y++) {
    const r = list[y];
    const len = r == null ? 0 : r.length || 0;
    if (len > cw) cw = len;
  }
  const fine = new Uint8Array(cw * ch);
  for (let y = 0; y < ch; y++) {
    const r = list[y];
    if (r == null) continue;
    for (let x = 0; x < r.length; x++) {
      const c = r[x];
      if (c === "." || c === true) fine[y * cw + x] = 1;
    }
  }
  const cellFree = (cx, cy) => cx >= 0 && cy >= 0 && cx < cw && cy < ch && fine[cy * cw + cx] === 1;
  // The tile grid: the foot box on each tile's anchor against the cells.
  const w = Math.ceil(cw / k), h = Math.ceil(ch / k);
  const [bx0, bx1, by0, by1] = tileBoxCells(k, tile);
  const cells = new Uint8Array(w * h);
  for (let ty = 0; ty < h; ty++) {
    for (let tx = 0; tx < w; tx++) {
      let ok = 1;
      for (let cy = ty * k + by0; ok && cy <= ty * k + by1; cy++) {
        for (let cx = tx * k + bx0; cx <= tx * k + bx1; cx++) if (!cellFree(cx, cy)) { ok = 0; break; }
      }
      cells[ty * w + tx] = ok;
    }
  }
  const free = (x, y) => x >= 0 && y >= 0 && x < w && y < h && cells[y * w + x] === 1;
  return { w, h, cells, free, k, cw, ch, fine, cellFree };
}

function inside(grid, x, y) {
  return x >= 0 && y >= 0 && x < grid.w && y < grid.h;
}

export function findPath(grid, from, to) {
  if (!grid || !isTile(from) || !isTile(to)) return null;
  const w = grid.w, h = grid.h;
  const fx = from[0], fy = from[1], tx = to[0], ty = to[1];
  if (!inside(grid, fx, fy) || !inside(grid, tx, ty)) return null;
  if (fx === tx && fy === ty) return [[fx, fy]];
  if (!grid.free(tx, ty)) return null;

  const n = w * h;
  const S = n * 5;          // state = tile * 5 + direction of arrival (0..3), 4 = start
  const K = n + 1;          // cost of one step; larger than any possible number of turns
  const g = new Float64Array(S).fill(Infinity);
  const parent = new Int32Array(S).fill(-1);
  const closed = new Uint8Array(S);

  // Binary heap ordered by f, then by remaining distance (goes deep first on ties).
  const hs = [], hf = [], hh = [];
  function push(s, f, hm) {
    let i = hs.length;
    hs.push(s); hf.push(f); hh.push(hm);
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (hf[p] < f || (hf[p] === f && hh[p] <= hm)) break;
      hs[i] = hs[p]; hf[i] = hf[p]; hh[i] = hh[p];
      i = p;
    }
    hs[i] = s; hf[i] = f; hh[i] = hm;
  }
  function pop() {
    const top = hs[0];
    const ls = hs.pop(), lf = hf.pop(), lh = hh.pop();
    const len = hs.length;
    if (len > 0) {
      let i = 0;
      for (;;) {
        const l = 2 * i + 1;
        if (l >= len) break;
        const r = l + 1;
        let c = l;
        if (r < len && (hf[r] < hf[l] || (hf[r] === hf[l] && hh[r] < hh[l]))) c = r;
        if (lf < hf[c] || (lf === hf[c] && lh <= hh[c])) break;
        hs[i] = hs[c]; hf[i] = hf[c]; hh[i] = hh[c];
        i = c;
      }
      hs[i] = ls; hf[i] = lf; hh[i] = lh;
    }
    return top;
  }

  const start = (fy * w + fx) * 5 + 4;
  const h0 = Math.abs(fx - tx) + Math.abs(fy - ty);
  g[start] = 0;
  push(start, K * h0, h0);

  while (hs.length > 0) {
    const s = pop();
    if (closed[s]) continue;
    closed[s] = 1;
    const tile = (s / 5) | 0;
    const d = s - tile * 5;
    const x = tile % w, y = (tile / w) | 0;
    if (x === tx && y === ty) {
      const path = [];
      for (let c = s; c >= 0; c = parent[c]) {
        const t = (c / 5) | 0;
        path.push([t % w, (t / w) | 0]);
      }
      path.reverse();
      return path;
    }
    const gs = g[s];
    for (let nd = 0; nd < 4; nd++) {
      const nx = x + DX[nd], ny = y + DY[nd];
      if (!grid.free(nx, ny)) continue;
      const ns = (ny * w + nx) * 5 + nd;
      if (closed[ns]) continue;
      const cost = gs + K + (d !== 4 && d !== nd ? 1 : 0);
      if (cost < g[ns]) {
        g[ns] = cost;
        parent[ns] = s;
        const hm = Math.abs(nx - tx) + Math.abs(ny - ty);
        push(ns, cost + K * hm, hm);
      }
    }
  }
  return null;
}

export function nearestFree(grid, at, taken, maxRadius = 6) {
  if (!grid || !isTile(at)) return null;
  const ax = at[0], ay = at[1];
  if (!inside(grid, ax, ay)) return null;
  const has = taken && typeof taken.has === "function" ? (k) => taken.has(k) : () => false;
  if (grid.free(ax, ay) && !has(ax + "," + ay)) return [ax, ay];
  const w = grid.w;
  const seen = new Uint8Array(w * grid.h);
  seen[ay * w + ax] = 1;
  const qx = [ax], qy = [ay], qd = [0];
  for (let head = 0; head < qx.length; head++) {
    const x = qx[head], y = qy[head], dist = qd[head];
    if (dist >= maxRadius) continue;
    for (let nd = 0; nd < 4; nd++) {
      const nx = x + DX[nd], ny = y + DY[nd];
      if (!grid.free(nx, ny)) continue;
      const i = ny * w + nx;
      if (seen[i]) continue;
      seen[i] = 1;
      if (!has(nx + "," + ny)) return [nx, ny];
      qx.push(nx); qy.push(ny); qd.push(dist + 1);
    }
  }
  return null;
}

export function runLength(grid, from, dir, max = 99) {
  const d = DIRS[dir];
  if (!grid || !d || !isTile(from)) return 0;
  let n = 0, x = from[0], y = from[1];
  while (n < max) {
    x += d[0];
    y += d[1];
    if (!grid.free(x, y)) break;
    n++;
  }
  return n;
}
