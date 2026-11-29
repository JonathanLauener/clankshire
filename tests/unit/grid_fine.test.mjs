// W1 fine collision (Spec 01 §4 collision_px, Spec 02 §6): pure/grid.js derives the tile grid from collision cells
// with the foot box rule; pure/freemove.js collides the foot box with cells.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { makeGrid, tileBoxCells, collisionK, gridOf, findPath } from "../../mod/clankshire/src/pure/grid.js";
import { tileCenter } from "../../mod/clankshire/src/pure/motion.js";
import {
  footBox, boxAt, boxFree, cast, plan, restPoint, opening, settleTarget, driftTarget, nudge, MIN_MOVE,
} from "../../mod/clankshire/src/pure/freemove.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const close = (a, b, eps = 1e-6) => Math.abs(a - b) <= eps;

function mapFiles(dir, out = []) {
  for (const n of readdirSync(dir).sort()) {
    const p = join(dir, n);
    if (statSync(p).isDirectory()) mapFiles(p, out);
    else if (n === "map.json") out.push(p);
  }
  return out;
}

/** Every character of the tile rows becomes a k x k block of cells. */
function expand(rows, k) {
  const out = [];
  for (const r of rows) {
    const line = [...r].map((c) => c.repeat(k)).join("");
    for (let i = 0; i < k; i++) out.push(line);
  }
  return out;
}

test("k = 1: the derived tile grid is the old rule (tile free <=> '.') for every map and interior in content/", () => {
  const files = mapFiles(join(ROOT, "content", "themes"));
  assert.ok(files.length >= 10, `only ${files.length} maps found`);
  let tiles = 0;
  for (const f of files) {
    const m = JSON.parse(readFileSync(f, "utf8"));
    if (!Array.isArray(m.collision) || (m.collision_px && m.collision_px !== m.tile)) continue;   // fine maps: own test
    for (const g of [makeGrid(m.collision, 1, m.tile), makeGrid(m.collision), gridOf(m)]) {
      const h = m.collision.length, w = Math.max(...m.collision.map((r) => r.length));
      assert.equal(g.w, w, f);
      assert.equal(g.h, h, f);
      for (let y = -1; y <= h; y++) {
        for (let x = -1; x <= w; x++) {
          const old = y >= 0 && y < h && x >= 0 && x < m.collision[y].length && m.collision[y][x] === ".";
          assert.equal(g.free(x, y), old, `${f} tile ${x},${y}`);
          assert.equal(g.cellFree(x, y), old, `${f} cell ${x},${y}`);
          tiles++;
        }
      }
    }
  }
  assert.ok(tiles > 1000);
});

test("tileBoxCells: the foot box on the anchor; with k = 1 always the tile itself", () => {
  for (const T of [2, 8, 16, 24, 32, 48, 64]) assert.deepEqual(tileBoxCells(1, T), [0, 0, 0, 0], `tile ${T}`);
  assert.deepEqual(tileBoxCells(4, 32), [1, 2, 1, 3]);       // x 8..24, y 15..32 in cells of 8
  assert.deepEqual(tileBoxCells(2, 32), [0, 1, 0, 1]);
  assert.deepEqual(tileBoxCells(32, 32), [8, 23, 15, 31]);   // cells of one drawing pixel
});

test("collisionK: tile / collision_px, 1 without the key or for a value that does not divide the tile", () => {
  assert.equal(collisionK({ tile: 32 }), 1);
  assert.equal(collisionK({ tile: 32, collision_px: 32 }), 1);
  assert.equal(collisionK({ tile: 32, collision_px: 8 }), 4);
  assert.equal(collisionK({ tile: 32, collision_px: 12 }), 1);
  assert.equal(collisionK({ tile: 32, collision_px: 0 }), 1);
  assert.equal(collisionK(null), 1);
});

test("the shared fixture (tests/fixtures/collision_k4.json): the same tile grid as tools/clankshirelib/collision.py", () => {
  const fx = JSON.parse(readFileSync(join(ROOT, "tests", "fixtures", "collision_k4.json"), "utf8"));
  const g = gridOf(fx);
  assert.equal(g.k, 4);
  assert.deepEqual([g.w, g.h, g.cw, g.ch], [fx.size[0], fx.size[1], fx.size[0] * 4, fx.size[1] * 4]);
  const rows = [];
  for (let y = 0; y < g.h; y++) {
    let r = "";
    for (let x = 0; x < g.w; x++) r += g.free(x, y) ? "." : "#";
    rows.push(r);
  }
  assert.deepEqual(rows, fx.tiles);
  // Path finding and the rest of the tile logic use the derived grid.
  assert.equal(findPath(g, [0, 0], [1, 0]), null);
  assert.deepEqual(findPath(g, [0, 0], [0, 2]), null);         // (0, 1) and (1, 0) are blocked: (0, 0) is shut in
  assert.deepEqual(findPath(g, [2, 0], [2, 2]), [[2, 0], [2, 1], [2, 2]]);
});

test("k = 4 with tile-aligned content behaves exactly like k = 1: random plans, rest points, settle and drift", () => {
  const ROWS = [
    "##########",
    "#........#",
    "#...#....#",
    "#........#",
    "###.######",
    "#.....#..#",
    "#........#",
    "##########",
  ];
  const T = 32, fb = footBox(T);
  const g1 = makeGrid(ROWS, 1, T), g4 = makeGrid(expand(ROWS, 4), 4, T);
  for (let y = 0; y < g1.h; y++) for (let x = 0; x < g1.w; x++) assert.equal(g4.free(x, y), g1.free(x, y), `${x},${y}`);
  let a = 777;
  const rnd = () => ((a = (a * 1103515245 + 12345) % 2147483648) / 2147483648);
  const vecs = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];
  const isPortal = (t) => t[0] === 3 && t[1] === 4;
  let p = tileCenter(T, [2, 1]), legs = 0;
  for (let i = 0; i < 2500; i++) {
    const v = vecs[Math.floor(rnd() * vecs.length)];
    const opts = { prefer: rnd() < 0.5 ? 0 : 1, isPortal };
    const r1 = plan(g1, T, fb, p, v, opts), r4 = plan(g4, T, fb, p, v, opts);
    assert.deepEqual(r4, r1, `step ${i} from ${p} along ${v}`);
    const dir = rnd() < 0.5 ? null : v;
    assert.deepEqual(restPoint(g4, T, fb, p, isPortal, dir), restPoint(g1, T, fb, p, isPortal, dir), `rest ${i}`);
    assert.deepEqual(settleTarget(g4, T, fb, p), settleTarget(g1, T, fb, p), `settle ${i}`);
    assert.deepEqual(driftTarget(g4, T, fb, p, isPortal), driftTarget(g1, T, fb, p, isPortal), `drift ${i}`);
    if (r1) {
      const s = rnd();
      p = [p[0] + (r1.to[0] - p[0]) * s, p[1] + (r1.to[1] - p[1]) * s];
      legs++;
    }
    if (rnd() < 0.05) p = tileCenter(T, [1 + Math.floor(rnd() * 8), 1 + Math.floor(rnd() * 3)]);
    if (!boxFree(g1, T, boxAt(p, fb))) p = tileCenter(T, [2, 1]);
  }
  assert.ok(legs > 1500, `${legs} legs`);
});

// A room of 8 x 6 tiles (tile 32, collision_px 8) with one stone of one cell (8 x 8 drawing pixels) at drawing
// pixels 176..184 x 112..120, in tile (5, 3).
const T = 32, K = 4, C = T / K, fb = footBox(T);
function room() {
  const tiles = ["##########", "#........#", "#........#", "#........#", "#........#", "#........#", "##########"];
  const rows = expand(tiles, K).map((r) => [...r]);
  rows[14][22] = "#";
  return makeGrid(rows.map((r) => r.join("")), K, T);
}
const STONE = [176, 112, 184, 120];

test("k = 4: the stone blocks its tile for paths, but the free figure walks up to it and stands right next to it", () => {
  const g = room();
  assert.equal(g.free(5, 3), false);
  assert.equal(g.free(4, 3), true);
  assert.equal(g.free(5, 2), true);
  assert.equal(g.cellFree(22, 14), false);
  assert.equal(g.cellFree(21, 14), true);
  // Walking right on the anchor line of row 3: the box (x p-8 .. p+8) stops flush at the stone's left side 176,
  // 16 px further than the tile collision would let it (left side of tile 5 at 160).
  const p = tileCenter(T, [2, 3]);
  const m = plan(g, T, fb, p, [1, 0]);
  assert.equal(m.kind, "move");
  assert.equal(m.end, "wall");
  assert.ok(close(m.to[0] + fb.hw, STONE[0]) && close(m.to[1], p[1]), JSON.stringify(m));
  assert.deepEqual(restPoint(g, T, fb, m.to, null, [1, 0]), [168, p[1]]);
  assert.ok(boxFree(g, T, boxAt([168, p[1]], fb)));
  assert.ok(!boxFree(g, T, boxAt([168.5, p[1]], fb)));
  // From there straight on: blocked, no nudge (the stone is no gap).
  assert.equal(plan(g, T, fb, [168, p[1]], [1, 0]), null);
  // The tile collision (k = 1) would have stopped at 152.
  const g1 = makeGrid(["##########", "#........#", "#........#", "#....#...#", "#........#", "#........#", "##########"], 1, T);
  assert.ok(close(plan(g1, T, fb, p, [1, 0]).to[0], 152));
});

test("k = 4: a box whose bottom touches the stone's top passes above it; one pixel lower it stops", () => {
  const g = room();
  const y = STONE[1] - 1;                                      // box y y-16 .. y+1 = 95 .. 112: touching
  const m = plan(g, T, fb, [100, y], [1, 0]);
  assert.equal(m.kind, "move");
  assert.ok(close(m.to[0], 9 * T - fb.hw), JSON.stringify(m)); // on to the right wall (x 288)
  const low = plan(g, T, fb, [100, y + 1], [1, 0]);
  assert.ok(close(low.to[0], STONE[0] - fb.hw), JSON.stringify(low));
  // Moving left along the stone's top from the right: the same.
  assert.ok(close(plan(g, T, fb, [250, y], [-1, 0]).to[0], T + fb.hw));
});

test("k = 4: sliding along the stone ends at its edge like a slide along a wall at a tile edge", () => {
  const g = room();
  // Flush left of the stone, d + w: blocked to the right, slides up until the box clears the stone's top (y 112),
  // then the diagonal is free.
  const p = [STONE[0] - fb.hw, 127];
  const s = plan(g, T, fb, p, [1, -1], { prefer: 1 });
  assert.equal(s.kind, "slide");
  assert.deepEqual(s.dir, [0, -1]);
  assert.equal(s.end, "open");
  assert.ok(s.to[1] + 1 <= STONE[1] + 0.02 && s.to[1] + 1 >= STONE[1] - 0.02, JSON.stringify(s));   // box bottom at the stone's top
  const on = plan(g, T, fb, s.to, [1, -1]);
  assert.equal(on.kind, "move");
  assert.ok(on.dist > 1);
  // opening() directly: along the left side of the stone the strip to the right gets free at the cell edge 112.
  const op = opening(g, T, fb, p, [0, -1], [1, 0], 100);
  assert.ok(close(op, 127 + 1 - STONE[1] + 0.01, 1e-6), String(op));
  // d + s from the same place: slides down until the box top (y - 16) clears the stone's bottom (120).
  const d = plan(g, T, fb, p, [1, 1], { prefer: 1 });
  assert.equal(d.kind, "slide");
  assert.equal(d.end, "open");
  assert.ok(close(d.to[1] + 1 - fb.bh, STONE[3], 0.02), JSON.stringify(d));
  // Straight at the stone's corner from above-left diagonally: cast stops at the corner, never inside the stone.
  const q = [STONE[0] - fb.hw - 5, STONE[1] - 1 - 5];
  const r = cast(g, T, fb, q, [Math.SQRT1_2, Math.SQRT1_2], 40);
  assert.ok(r.dist > 0 && r.dist < 40);
  assert.ok(boxFree(g, T, boxAt([q[0] + r.dist * Math.SQRT1_2, q[1] + r.dist * Math.SQRT1_2], fb)));
});

test("k = 4: nudge stays on tiles: walking into the stone from beside the anchor line never nudges onto it", () => {
  const g = room();
  // Off the anchor line by 3 px, still hitting the stone: no corner correction (the stone is no gap).
  const p = [STONE[0] - fb.hw, 124];
  assert.equal(nudge(g, T, fb, p, [1, 0]), 0);
  assert.equal(plan(g, T, fb, p, [1, 0]), null);
  // The tile-level corner correction still works: a door gap in a wall of cells.
  const tiles = ["#######", "#.....#", "###.###", "#.....#", "#######"];
  const gg = makeGrid(expand(tiles, K), K, T);
  const nd = plan(gg, T, fb, [3 * T + 16 - 10, 3 * T + 16], [0, -1]);   // box x 94..110: the wall left of the gap
  assert.equal(nd.kind, "nudge");
  assert.ok(close(nd.to[0], 3 * T + 16), JSON.stringify(nd));
});

test("k = 4: random walks never put the foot box onto a blocked cell (seeded)", () => {
  const g = room();
  let a = 4242;
  const rnd = () => ((a = (a * 1103515245 + 12345) % 2147483648) / 2147483648);
  const vecs = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];
  let p = tileCenter(T, [2, 2]), moved = 0;
  for (let i = 0; i < 3000; i++) {
    const pl = plan(g, T, fb, p, vecs[Math.floor(rnd() * 8)], { prefer: rnd() < 0.5 ? 0 : 1 });
    if (!pl) continue;
    for (let j = 0; j <= 16; j++) {
      const s = (pl.dist * j) / 16;
      assert.ok(boxFree(g, T, boxAt([p[0] + pl.dir[0] * s, p[1] + pl.dir[1] * s], fb)), `step ${i}`);
    }
    p = pl.to;
    assert.ok(pl.dist > MIN_MOVE);
    moved++;
  }
  assert.ok(moved > 1000);
});
