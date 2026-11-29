// pure/freemove.js: free movement against the tile grid (G2 rework, movement mode "free").
import { test } from "node:test";
import assert from "node:assert/strict";
import { makeGrid } from "../../mod/clankshire/src/pure/grid.js";
import { tileCenter } from "../../mod/clankshire/src/pure/motion.js";
import {
  footBox, boxAt, boxFree, unit, nearestTile, cast, footCross, opening, nudge, settleTarget, plan, MIN_MOVE,
  footTile, restPoint, restCandidates, driftTarget,
} from "../../mod/clankshire/src/pure/freemove.js";

const T = 16;
const ROWS = [
  "##########", // 0
  "#........#", // 1
  "#........#", // 2
  "#...#....#", // 3
  "#........#", // 4
  "#........#", // 5
  "###.######", // 6  a one-tile gap at x 3
  "#........#", // 7
  "##########", // 8
];
const grid = makeGrid(ROWS);
const fb = footBox(T);
const at = (t) => tileCenter(T, t);
const close = (a, b, eps = 1e-6) => Math.abs(a - b) <= eps;

/** Every point of the straight way from p along d for dist keeps the box free (sampled). */
function wayFree(p, d, dist) {
  for (let i = 0; i <= 64; i++) {
    const s = (dist * i) / 64;
    if (!boxFree(grid, T, boxAt([p[0] + d[0] * s, p[1] + d[1] * s], fb))) return false;
  }
  return true;
}

test("the foot box comes from the tile size; on an anchor it lies inside its tile", () => {
  assert.deepEqual(footBox(16), { hw: 4, bh: 9 });
  assert.deepEqual(footBox(32), { hw: 8, bh: 17 });
  const b = boxAt(at([2, 2]), fb);
  assert.deepEqual(b, [36, 39, 44, 48]);           // x 36..44 inside 32..48, y 39..48 inside 32..48
  assert.ok(boxFree(grid, T, b));
  assert.ok(!boxFree(grid, T, boxAt(at([0, 2]), fb)));
});

test("cast: straight to the wall, touching is allowed, diagonal stops at the first axis", () => {
  const p = at([2, 2]);
  const r = cast(grid, T, fb, p, [1, 0]);
  // The box's right edge (p.x + 4) may go up to x 144 (the wall column 9 starts there).
  assert.ok(close(r.dist, 144 - (p[0] + 4)) && r.hitX && !r.hitY, JSON.stringify(r));
  const up = cast(grid, T, fb, p, [0, -1]);
  assert.ok(close(up.dist, p[1] + 1 - 9 - 16) && up.hitY, JSON.stringify(up));   // box top down to y 16
  const dg = cast(grid, T, fb, p, unit([1, -1]));
  assert.ok(dg.hitY && !dg.hitX && wayFree(p, unit([1, -1]), dg.dist), JSON.stringify(dg));
  // The block at [4,3] stops a walk along row 3 from the left.
  const r3 = cast(grid, T, fb, at([1, 3]), [1, 0]);
  assert.ok(close(r3.dist, 64 - (at([1, 3])[0] + 4)) && r3.hitX, JSON.stringify(r3));
  assert.equal(cast(grid, T, fb, at([1, 1]), [-1, 0]).dist, at([1, 1])[0] - 4 - 16);
});

test("footCross: the first portal tile the foot point enters, never the tile it starts on", () => {
  const isPortal = (t) => t[0] === 3 && t[1] === 6;
  const r = footCross(T, at([3, 5]), [0, 1], 100, isPortal);
  assert.ok(r && close(r.dist, 96 - at([3, 5])[1]) && r.tile[0] === 3 && r.tile[1] === 6, JSON.stringify(r));
  assert.equal(footCross(T, at([3, 6]), [0, 1], 100, isPortal), null);          // starts on it
  assert.equal(footCross(T, at([3, 5]), [0, 1], 0.5, isPortal), null);          // too short
  const left = footCross(T, at([5, 6]), [-1, 0], 100, isPortal);
  assert.ok(left && close(left.dist, at([5, 6])[0] - 64), JSON.stringify(left));   // leaves x 64 to the left
});

test("opening: a slide along a wall ends where the wall ends", () => {
  // Under the wall row 6, sliding right along y 7 the box can go up only at the gap x 3 (from the left).
  const p = [1 * T + 2 + 4, 7 * T + 15];               // box x 6..14, touching the wall row 6 from below? no: row 7
  const q = [p[0], 7 * T + 8];                          // box top 7*16+9-9 = 112 = touching row 6
  assert.ok(boxFree(grid, T, boxAt(q, fb)));
  const s = opening(grid, T, fb, q, [1, 0], [0, -1], 200);
  // The whole box must be under column 3 (x 48..64): left edge q.x - 4 + s >= 48.
  assert.ok(s >= 48 - (q[0] - 4) && s <= 48 - (q[0] - 4) + 0.02, String(s));
  assert.equal(opening(grid, T, fb, q, [1, 0], [0, -1], 10), Infinity);
});

test("nudge: walking up into the edge of a gap slides onto its line; a wall gives 0", () => {
  // Under the gap [3,6]: anchor x 56; standing at x 51 the box (47..55) hits column 2 of row 6.
  const p = [51, 7 * T + 15];
  assert.ok(cast(grid, T, fb, p, [0, -1]).dist < 16);
  const q = [51, 7 * T + 8];                            // touching row 6
  assert.ok(cast(grid, T, fb, q, [0, -1]).dist <= MIN_MOVE);
  assert.equal(nudge(grid, T, fb, q, [0, -1]), 56 - 51);
  assert.equal(nudge(grid, T, fb, [36, 7 * T + 8], [0, -1]), 0);   // under column 2: wall
});

test("settleTarget: the nearest free anchor reachable in a straight line", () => {
  assert.deepEqual(settleTarget(grid, T, fb, [at([2, 2])[0] + 3, at([2, 2])[1] - 2]), [2, 2]);
  assert.deepEqual(settleTarget(grid, T, fb, [at([2, 2])[0] + 9, at([2, 2])[1]]), [3, 2]);
  // Near the top of row 2 the anchor of row 1 is nearer.
  assert.deepEqual(settleTarget(grid, T, fb, [at([2, 2])[0], 2 * T + 3]), [2, 1]);
  for (let i = 0; i < 200; i++) {
    const p = [20 + ((i * 37) % 110), 20 + ((i * 53) % 90)];
    if (!boxFree(grid, T, boxAt(p, fb))) continue;
    const t = settleTarget(grid, T, fb, p);
    assert.ok(grid.free(t[0], t[1]), `${p} -> ${t}`);
    const c = at(t), d = Math.hypot(c[0] - p[0], c[1] - p[1]);
    assert.ok(d < T, `${p} -> ${t}: ${d}`);
    if (d > 0) assert.ok(wayFree(p, unit([c[0] - p[0], c[1] - p[1]]), d), `${p} -> ${t}: way blocked`);
  }
});

test("footTile: the tile under the foot point", () => {
  assert.deepEqual(footTile(T, at([2, 2])), [2, 2]);
  assert.deepEqual(footTile(T, [2 * T + 0.2, 3 * T]), [2, 3]);
  assert.deepEqual(footTile(T, [2 * T - 0.01, 3 * T - 0.01]), [1, 2]);
});

test("restPoint: the nearest whole drawing pixel with a free box, at most half a pixel per axis, never into a door", () => {
  // Third G2 user test: the figure stands where it was let go, crisp (whole pixels), no snapping onto the tile.
  const p = [at([2, 2])[0] + 3.3, at([2, 2])[1] - 5.6];
  assert.deepEqual(restPoint(grid, T, fb, p, null), [43, 41]);           // 43.3, 41.4
  assert.deepEqual(restPoint(grid, T, fb, at([2, 2]), null), at([2, 2]));      // whole already: unchanged
  // Flush against the left wall (box edge on x 16) a hair inside: the flush point, never into the wall.
  assert.deepEqual(restPoint(grid, T, fb, [20.3, 40.2], null), [20, 40]);
  assert.deepEqual(restPoint(grid, T, fb, [20.0000001, 40], null), [20, 40]);
  // 0.4 px above the gap [3,6] (a door here) the rounding would put the foot point into it: rounds up instead.
  const door = (t) => t[0] === 3 && t[1] === 6;
  assert.deepEqual(restPoint(grid, T, fb, [56, 95.6], door), [56, 95]);
  assert.deepEqual(restPoint(grid, T, fb, [56, 95.6], null), [56, 96]);
  // Random free points: the result is whole, its box free, at most half a pixel per axis away (no doors here).
  for (let i = 0; i < 400; i++) {
    const q = [17 + ((i * 37.37) % 125), 17 + ((i * 53.53) % 110)];
    if (!boxFree(grid, T, boxAt(q, fb))) continue;
    const r = restPoint(grid, T, fb, q, null);
    assert.ok(Number.isInteger(r[0]) && Number.isInteger(r[1]), `${q} -> ${r}`);
    assert.ok(boxFree(grid, T, boxAt(r, fb)), `${q} -> ${r}: box blocked`);
    assert.ok(Math.abs(r[0] - q[0]) <= 0.5 + 1e-9 && Math.abs(r[1] - q[1]) <= 0.5 + 1e-9, `${q} -> ${r}`);
  }
});

test("restPoint with a direction: never back against the way, at most one pixel forward; accept adds one more", () => {
  // G2 review: a stop decided from where the figure is drawn must not draw it backwards (it was pulled back up to
  // 4.5 px): forward along the way it went (ceil for +, floor for -), the nearest pixel on an axis without motion.
  assert.deepEqual(restPoint(grid, T, fb, [43.2, 41.7], null, [1, 0]), [44, 42]);
  assert.deepEqual(restPoint(grid, T, fb, [43.8, 41.3], null, [-1, 0]), [43, 41]);
  assert.deepEqual(restPoint(grid, T, fb, [43.2, 41.2], null, unit([1, 1])), [44, 42]);
  assert.deepEqual(restPoint(grid, T, fb, [43.8, 41.8], null, unit([-1, -1])), [43, 41]);
  assert.deepEqual(restPoint(grid, T, fb, [43, 41.0000004], null, [0, 1]), [43, 41]);   // a hair off: that pixel
  // Flush against the left wall walking left is allowed; forward into a door (the gap [3,6] here): the other side.
  assert.deepEqual(restPoint(grid, T, fb, [20.3, 40], null, [-1, 0]), [20, 40]);
  const door = (t) => t[0] === 3 && t[1] === 6;
  assert.deepEqual(restPoint(grid, T, fb, [56, 95.2], door, [0, 1]), [56, 95]);
  assert.deepEqual(restPoint(grid, T, fb, [56, 95.2], null, [0, 1]), [56, 96]);
  // accept: tried first, on the candidates with one more pixel forward (before the side behind).
  assert.deepEqual(restPoint(grid, T, fb, [43.2, 41], null, [1, 0], (q) => q[0] >= 45), [45, 41]);
  assert.deepEqual(restPoint(grid, T, fb, [43.2, 41], null, [1, 0], () => false), [44, 41]);   // nothing: as without
  assert.deepEqual(restCandidates([43.2, 41.6], [1, 0], true), [[44, 42], [44, 41], [45, 42], [43, 42], [45, 41], [43, 41]]);
  // accept never takes a point behind on a moving axis (only forward ones are tried with it).
  assert.deepEqual(restPoint(grid, T, fb, [43.2, 41.6], null, [1, 0], (q) => q[0] !== 44 && q[0] !== 45), [44, 42]);
  // Random free points and ways: whole, box free, never behind, at most 1 px forward, 0.5 px across.
  for (let i = 0; i < 400; i++) {
    const q = [17 + ((i * 37.37) % 125), 17 + ((i * 53.53) % 110)];
    const d = unit([[1, 0, -1][i % 3], [1, 0, -1][Math.floor(i / 3) % 3]]);
    if (!boxFree(grid, T, boxAt(q, fb)) || (!d[0] && !d[1])) continue;
    const r = restPoint(grid, T, fb, q, null, d);
    if (!boxFree(grid, T, boxAt([Math.ceil(q[0]), Math.ceil(q[1])], fb)) || !boxFree(grid, T, boxAt([Math.floor(q[0]), Math.floor(q[1])], fb))) continue;
    for (let c = 0; c < 2; c++) {
      const v = (r[c] - q[c]) * Math.sign(d[c]);
      if (d[c]) assert.ok(v >= -1e-9 && v <= 1 + 1e-9, `${q} way ${d} -> ${r}`);
      else assert.ok(Math.abs(r[c] - q[c]) <= 0.5 + 1e-9, `${q} way ${d} -> ${r}`);
    }
  }
});

test("nudge: from the upper half of a tile beside a side door, onto the door's line (the foot tile's line)", () => {
  // G2 review: E's target "door in front" is the tile beside the foot tile; in the upper half of that tile the
  // nearest anchor is the row above (a wall here), so the corner correction must also try the foot tile's row.
  const g = makeGrid([
    "##########",
    "#......#.#",
    "#........#",   // a door at [7,2] in the wall column 7
    "#......#.#",
    "##########",
  ]);
  const anchor2 = at([6, 2]);
  for (let off = 0; off < T; off++) {
    const p = [7 * T - fb.hw, 2 * T + off];                      // flush against the wall column, foot row 2
    if (!boxFree(g, T, boxAt(p, fb))) continue;
    const n = nudge(g, T, fb, p, [1, 0]);
    assert.equal(n, anchor2[1] - p[1], `foot y ${p[1]}: nudge ${n}`);
    const pl = plan(g, T, fb, p, [1, 0]);
    const overRow1 = p[1] + 1 - fb.bh < 2 * T;                    // the box still reaches into row 1 (blocked ahead)
    assert.ok(overRow1 ? pl.kind === "nudge" : pl.kind === "move", `foot y ${p[1]}: ${pl && pl.kind}`);
  }
  // Row 1 (nearest and foot row both 1, a wall ahead and the row below not under the foot): 0 as before.
  assert.equal(nudge(g, T, fb, [7 * T - fb.hw, T + 8], [1, 0]), 0);
});

test("driftTarget: like settleTarget, but never onto or through a door; null when nothing qualifies", () => {
  // Free of doors it is settleTarget.
  for (const q of [[at([2, 2])[0] + 3, at([2, 2])[1] - 2], [at([2, 2])[0] + 9, at([2, 2])[1]], [at([2, 2])[0], 2 * T + 3]]) {
    assert.deepEqual(driftTarget(grid, T, fb, q, null), settleTarget(grid, T, fb, q));
  }
  // Just below the gap [3,6] (a door), in the upper part of [3,7]: the nearest anchor is the door's; the drift
  // goes to [3,7].
  const door = (t) => t[0] === 3 && t[1] === 6;
  const q = [56, 7 * T + 2];
  assert.ok(boxFree(grid, T, boxAt(q, fb)));
  assert.deepEqual(settleTarget(grid, T, fb, q), [3, 6]);
  assert.deepEqual(driftTarget(grid, T, fb, q, door), [3, 7]);
  // Above the door, in [3,5] near its bottom: the way to [3,6]'s neighbours below crosses the door; stays above.
  const q2 = [56, 5 * T + 15];
  assert.deepEqual(driftTarget(grid, T, fb, q2, door), [3, 5]);
  // Every tile round it a door: nothing to drift onto.
  assert.equal(driftTarget(grid, T, fb, [at([2, 2])[0] + 3, at([2, 2])[1] - 2], () => true), null);
});

test("nearestTile and the free invariant: wherever the box is free, its nearest tile and foot tile are free", () => {
  for (let x = 0; x < 160; x += 0.75) {
    for (let y = 0; y < 144; y += 0.75) {
      if (!boxFree(grid, T, boxAt([x, y], fb))) continue;
      const n = nearestTile(T, [x, y]);
      assert.ok(grid.free(n[0], n[1]), `nearest of ${x},${y}`);
      assert.ok(grid.free(Math.floor(x / T), Math.floor(y / T)), `foot of ${x},${y}`);
    }
  }
});

test("plan: move, slide along a wall and on through the opening, nudge into a gap, null when stuck", () => {
  const p = at([2, 2]);
  const m = plan(grid, T, fb, p, [1, 1]);
  assert.equal(m.kind, "move");
  assert.ok(close(Math.hypot(m.dir[0], m.dir[1]), 1));
  // Up-right from under the wall row 0: blocked up, slides right to the wall.
  const top = [at([2, 1])[0], 1 * T + 8];               // box top at 16: touching row 0
  const s = plan(grid, T, fb, top, [1, -1], { prefer: 0 });
  assert.equal(s.kind, "slide");
  assert.deepEqual(s.dir, [1, 0]);
  assert.equal(s.end, "wall");
  // Up-right under the wall row 6 (below it): slides right until the gap, then the diagonal is free.
  const low = [1 * T + 6, 7 * T + 8];
  const sl = plan(grid, T, fb, low, [1, -1], { prefer: 0 });
  assert.equal(sl.kind, "slide");
  assert.equal(sl.end, "open");
  const next = plan(grid, T, fb, sl.to, [1, -1]);
  assert.equal(next.kind, "move");
  assert.ok(next.dist > 1);
  // Straight up at the edge of the gap: nudge onto its line.
  const nd = plan(grid, T, fb, [51, 7 * T + 8], [0, -1]);
  assert.equal(nd.kind, "nudge");
  assert.ok(close(nd.to[0], 56) && close(nd.to[1], 7 * T + 8), JSON.stringify(nd));
  assert.equal(plan(grid, T, fb, nd.to, [0, -1]).kind, "move");
  // Into the corner: nothing.
  assert.equal(plan(grid, T, fb, [1 * T + 4, 1 * T + 8], [-1, -1]), null);
  assert.equal(plan(grid, T, fb, p, [0, 0]), null);
  // A portal on the way ends the leg just inside it.
  const pt = plan(grid, T, fb, at([3, 5]), [0, 1], { isPortal: (t) => t[0] === 3 && t[1] === 6 });
  assert.equal(pt.end, "portal");
  assert.deepEqual(pt.portal, [3, 6]);
  assert.equal(Math.floor(pt.to[1] / T), 6);
});

test("a box less than MIN_MOVE short of a wall slides along it like a flush one (G2 review: 0.01 px slides)", () => {
  const y = at([2, 4])[1];
  for (const gap of [0, 0.0005, 0.002, 0.003, 0.0035]) {         // a diagonal of at most MIN_MOVE to the wall
    // Left wall (column 0 ends at x 16), w + a: the slide goes up along the wall to the top, never 0.01 px.
    const l = [16 + fb.hw + gap, y];
    assert.ok(boxFree(grid, T, boxAt(l, fb)));
    assert.equal(opening(grid, T, fb, l, [0, -1], [-1, 0], 200), Infinity, `left gap ${gap}`);
    const pl = plan(grid, T, fb, l, [-1, -1], { prefer: 0 });
    assert.ok(pl && pl.kind === "slide" && pl.end === "wall" && pl.dir[1] === -1, `left gap ${gap}: ${JSON.stringify(pl)}`);
    assert.ok(close(pl.to[1], 16 + fb.bh - 1), `left gap ${gap}: ${pl.to}`);   // up to the top wall
    // Right wall (column 9 begins at x 144), d + s: down along the wall to the wall row 6.
    const r = [144 - fb.hw - gap, y];
    const pr = plan(grid, T, fb, r, [1, 1], { prefer: 1 });
    assert.ok(pr && pr.kind === "slide" && pr.end === "wall" && pr.dir[1] === 1 && pr.dist > 1, `right gap ${gap}: ${JSON.stringify(pr)}`);
    // Above the wall row 6 (begins at y 96), right of the gap at x 3, s + a: slides left until the gap opens.
    const g = [at([6, 5])[0], 96 - 1 - gap];
    const pg = plan(grid, T, fb, g, [-1, 1], { prefer: 0 });
    assert.ok(pg && pg.kind === "slide" && pg.end === "open" && pg.dir[0] === -1, `gap ${gap}: ${JSON.stringify(pg)}`);
    assert.ok(pg.to[0] - fb.hw <= 64 + 0.02 && pg.to[0] + fb.hw >= 48, `gap ${gap}: slide ends at ${pg.to}`);
    const down = plan(grid, T, fb, pg.to, [-1, 1], { prefer: 0 });
    assert.ok(down && down.dist > 1, `gap ${gap}: no way through the gap after the slide ${JSON.stringify(down)}`);
  }
});

test("cast never lets the box into a blocked corner tile, whatever the gap between the two crossings (G2 review)", () => {
  // A single stone at (3, 3) on an open field, tile 32; the box comes from (2, 2) diagonally. The crossings of the
  // x and y boundary at 96 are 0.5e-6 .. 2e-6 px apart (around EPS and EPS / |d|).
  const big = [];
  for (let y = 0; y < 7; y++) {
    let r = "";
    for (let x = 0; x < 7; x++) r += x === 0 || y === 0 || x === 6 || y === 6 || (x === 3 && y === 3) ? "#" : ".";
    big.push(r);
  }
  const g7 = makeGrid(big), T7 = 32, fb7 = footBox(T7), d = [Math.SQRT1_2, Math.SQRT1_2];
  for (const gap of [0.5e-6, 0.6e-6, 0.75e-6, 0.8e-6, 0.9e-6, 0.95e-6, 1.2e-6, 2e-6]) {
    for (const xFirst of [true, false]) {
      const dx = xFirst ? 5 : 5 + gap, dy = xFirst ? 5 + gap : 5;
      const p = [96 - fb7.hw - dx, 96 - 1 - dy];
      assert.ok(boxFree(g7, T7, boxAt(p, fb7)));
      const r = cast(g7, T7, fb7, p, d, 40);
      assert.ok(r.dist < 7.1 && (r.hitX || r.hitY), `gap ${gap} ${xFirst}: ${JSON.stringify(r)}`);
      assert.ok(boxFree(g7, T7, boxAt([p[0] + d[0] * r.dist, p[1] + d[1] * r.dist], fb7)), `gap ${gap} ${xFirst}`);
      const pl = plan(g7, T7, fb7, p, [1, 1]);
      assert.ok(pl && boxFree(g7, T7, boxAt(pl.to, fb7)) && pl.dist < 7.1, `gap ${gap} ${xFirst}: ${JSON.stringify(pl)}`);
    }
  }
});

test("plan never enters a blocked tile: random keys from random places (seeded)", () => {
  let a = 12345;
  const rnd = () => ((a = (a * 1103515245 + 12345) % 2147483648) / 2147483648);
  let p = at([2, 2]);
  const vecs = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];
  let moved = 0;
  for (let i = 0; i < 3000; i++) {
    const v = vecs[Math.floor(rnd() * vecs.length)];
    const pl = plan(grid, T, fb, p, v, { prefer: rnd() < 0.5 ? 0 : 1 });
    if (!pl) continue;
    const len = Math.hypot(pl.to[0] - p[0], pl.to[1] - p[1]);
    assert.ok(wayFree(p, pl.dir, len), `step ${i}: ${p} ${v} -> ${pl.to}`);
    // Sometimes stop half way (a key let go).
    const k = rnd() < 0.3 ? rnd() : 1;
    p = [p[0] + (pl.to[0] - p[0]) * k, p[1] + (pl.to[1] - p[1]) * k];
    moved += len * k;
    assert.ok(boxFree(grid, T, boxAt(p, fb)));
  }
  assert.ok(moved > 1000, String(moved));
});
