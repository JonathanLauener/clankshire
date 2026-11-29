import { test } from "node:test";
import assert from "node:assert/strict";
import { makeGrid, findPath, nearestFree, runLength, tileKey, step, dirToward } from "../../mod/clankshire/src/pure/grid.js";
import { TESTFELD_ROWS, rng } from "./helpers.mjs";

// Reference: lexicographic Dijkstra over (tile, direction) minimising (steps, turns).
function reference(grid, from, to) {
  const key = (x, y, d) => (y * grid.w + x) * 5 + d;
  const best = new Map();
  const start = key(from[0], from[1], 4);
  best.set(start, [0, 0]);
  const open = [[0, 0, from[0], from[1], 4]];
  const dirs = [[0, 1], [-1, 0], [1, 0], [0, -1]];
  while (open.length) {
    open.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const [s, t, x, y, d] = open.shift();
    const cur = best.get(key(x, y, d));
    if (cur[0] !== s || cur[1] !== t) continue;
    if (x === to[0] && y === to[1]) return { steps: s, turns: t };
    for (let nd = 0; nd < 4; nd++) {
      const nx = x + dirs[nd][0], ny = y + dirs[nd][1];
      if (!grid.free(nx, ny)) continue;
      const ns = s + 1, nt = t + (d !== 4 && d !== nd ? 1 : 0);
      const k = key(nx, ny, nd);
      const b = best.get(k);
      if (!b || ns < b[0] || (ns === b[0] && nt < b[1])) {
        best.set(k, [ns, nt]);
        open.push([ns, nt, nx, ny, nd]);
      }
    }
  }
  return null;
}

function turnsOf(path) {
  let turns = 0;
  for (let i = 2; i < path.length; i++) {
    const a = [path[i - 1][0] - path[i - 2][0], path[i - 1][1] - path[i - 2][1]];
    const b = [path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]];
    if (a[0] !== b[0] || a[1] !== b[1]) turns++;
  }
  return turns;
}

function assertValidPath(grid, path, from, to) {
  assert.deepEqual(path[0], from);
  assert.deepEqual(path[path.length - 1], to);
  for (let i = 1; i < path.length; i++) {
    const d = Math.abs(path[i][0] - path[i - 1][0]) + Math.abs(path[i][1] - path[i - 1][1]);
    assert.equal(d, 1, "steps are single orthogonal moves");
    assert.ok(grid.free(path[i][0], path[i][1]), "never walks through a wall: " + path[i]);
  }
}

test("makeGrid: dimensions, free cells, outside is blocked", () => {
  const g = makeGrid(TESTFELD_ROWS);
  assert.equal(g.w, 20);
  assert.equal(g.h, 12);
  assert.equal(g.free(1, 1), true);
  assert.equal(g.free(0, 0), false);
  assert.equal(g.free(9, 1), false);
  assert.equal(g.free(-1, 5), false);
  assert.equal(g.free(20, 5), false);
  assert.equal(g.free(5, 12), false);
  const ragged = makeGrid(["...", "."]);
  assert.equal(ragged.w, 3);
  assert.equal(ragged.free(2, 1), false);
  assert.equal(makeGrid([]).free(0, 0), false);
  assert.equal(makeGrid(["x.~"]).free(0, 0), false);
});

test("findPath: start equals goal", () => {
  const g = makeGrid(TESTFELD_ROWS);
  assert.deepEqual(findPath(g, [3, 3], [3, 3]), [[3, 3]]);
});

test("findPath: no way (walled-in goal, blocked goal, outside)", () => {
  const g = makeGrid([
    "#######",
    "#..#..#",
    "#..#..#",
    "#######",
  ]);
  assert.equal(findPath(g, [1, 1], [5, 2]), null);
  assert.equal(findPath(g, [1, 1], [3, 1]), null, "goal on a wall");
  assert.equal(findPath(g, [1, 1], [9, 9]), null, "goal outside");
  assert.equal(findPath(g, [1, 1], [-1, 0]), null);
  assert.equal(findPath(g, null, [1, 1]), null);
});

test("findPath: dead end is entered and left", () => {
  const g = makeGrid([
    "#########",
    "#.......#",
    "#.#####.#",
    "#.#...#.#",
    "#.#.#.#.#",
    "#...#...#",
    "#########",
  ]);
  const into = findPath(g, [1, 1], [3, 3]);
  assert.ok(into);
  assertValidPath(g, into, [1, 1], [3, 3]);
  assert.equal(into.length - 1, reference(g, [1, 1], [3, 3]).steps);
  const out = findPath(g, [5, 4], [7, 1]);
  assert.ok(out);
  assertValidPath(g, out, [5, 4], [7, 1]);
  assert.equal(out.length - 1, reference(g, [5, 4], [7, 1]).steps);
});

test("findPath: a blocked start can still walk off", () => {
  const g = makeGrid(["....", ".#..", "...."]);
  const p = findPath(g, [1, 1], [3, 1]);
  assert.ok(p);
  assert.deepEqual(p[0], [1, 1]);
  assert.equal(p.length, 3);
});

test("findPath: shortest path with fewest turns on the testfeld grid", () => {
  const g = makeGrid(TESTFELD_ROWS);
  const cases = [
    [[1, 1], [18, 10]], [[2, 2], [14, 2]], [[8, 9], [16, 5]], [[2, 9], [17, 1]],
    [[9, 8], [9, 2] ], [[10, 9], [1, 1]], [[18, 1], [1, 10]], [[6, 8], [12, 9]],
  ];
  for (const [from, to] of cases) {
    if (!g.free(to[0], to[1])) continue;
    const p = findPath(g, from, to);
    const ref = reference(g, from, to);
    assert.ok(p, "path " + from + " -> " + to);
    assertValidPath(g, p, from, to);
    assert.equal(p.length - 1, ref.steps, "shortest " + from + " -> " + to);
    assert.equal(turnsOf(p), ref.turns, "fewest turns " + from + " -> " + to);
  }
  // Across the upper wall: from the left upper area to the right one through the gap at y = 4.
  const p = findPath(g, [8, 1], [10, 1]);
  assert.equal(p.length - 1, 8);
});

test("findPath: open field goes straight with one turn", () => {
  const g = makeGrid(Array.from({ length: 10 }, () => ".".repeat(10)));
  const p = findPath(g, [0, 0], [9, 9]);
  assert.equal(p.length, 19);
  assert.equal(turnsOf(p), 1);
});

test("findPath: random grids against the reference (length and turns), deterministic", () => {
  const r = rng(42);
  for (let n = 0; n < 60; n++) {
    const w = 6 + Math.floor(r() * 10), h = 5 + Math.floor(r() * 8);
    const rows = [];
    for (let y = 0; y < h; y++) {
      let s = "";
      for (let x = 0; x < w; x++) s += r() < 0.28 ? "#" : ".";
      rows.push(s);
    }
    const g = makeGrid(rows);
    const free = [];
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (g.free(x, y)) free.push([x, y]);
    if (free.length < 2) continue;
    for (let k = 0; k < 4; k++) {
      const a = free[Math.floor(r() * free.length)], b = free[Math.floor(r() * free.length)];
      const p = findPath(g, a, b);
      const ref = reference(g, a, b);
      if (!ref) {
        assert.equal(p, null);
        continue;
      }
      assertValidPath(g, p, a, b);
      assert.equal(p.length - 1, ref.steps);
      assert.equal(turnsOf(p), ref.turns);
      assert.deepEqual(findPath(g, a, b), p, "same input, same path");
    }
  }
});

test("findPath: 60 x 34 in under 5 ms", () => {
  const open = Array.from({ length: 34 }, (_, y) =>
    Array.from({ length: 60 }, (_, x) => (x === 0 || y === 0 || x === 59 || y === 33 ? "#" : ".")).join(""));
  // Comb: long walls with alternating gaps force a long winding way.
  const comb = Array.from({ length: 34 }, (_, y) =>
    Array.from({ length: 60 }, (_, x) => {
      if (x === 0 || y === 0 || x === 59 || y === 33) return "#";
      if (x % 4 === 2) return (x % 8 === 2 ? y === 32 : y === 1) ? "." : "#";
      return ".";
    }).join(""));
  const scattered = (() => {
    const r = rng(7);
    return Array.from({ length: 34 }, (_, y) =>
      Array.from({ length: 60 }, (_, x) => (x <= 1 && y <= 1) || (x >= 58 && y >= 32) ? "." : r() < 0.25 ? "#" : ".").join(""));
  })();
  const cases = [[makeGrid(open), [1, 1], [58, 32]], [makeGrid(comb), [1, 1], [58, 32]], [makeGrid(scattered), [0, 0], [59, 33]]];
  for (const [g, a, b] of cases) for (let i = 0; i < 5; i++) findPath(g, a, b); // warm-up
  for (const [g, a, b] of cases) {
    assert.ok(findPath(g, a, b) || reference(g, a, b) === null);
    const runs = 20;
    const t0 = performance.now();
    for (let i = 0; i < runs; i++) findPath(g, a, b);
    const ms = (performance.now() - t0) / runs;
    assert.ok(ms < 5, "findPath took " + ms.toFixed(3) + " ms");
  }
  const combPath = findPath(makeGrid(comb), [1, 1], [58, 32]);
  assert.ok(combPath.length > 200, "comb forces a long way");
});

test("nearestFree: own tile, neighbours, taken, walls, radius", () => {
  const g = makeGrid(TESTFELD_ROWS);
  assert.deepEqual(nearestFree(g, [5, 5], new Set()), [5, 5]);
  const near = nearestFree(g, [5, 5], new Set(["5,5"]));
  assert.equal(Math.abs(near[0] - 5) + Math.abs(near[1] - 5), 1);
  const ring = new Set(["5,5", "5,6", "4,5", "6,5", "5,4"]);
  const two = nearestFree(g, [5, 5], ring);
  assert.equal(Math.abs(two[0] - 5) + Math.abs(two[1] - 5), 2);
  assert.ok(!ring.has(tileKey(two)));
  // Walls are respected: next to the wall at x = 9, the tile behind it is not "near".
  const behind = nearestFree(makeGrid(["..#.."]), [1, 0], new Set(["1,0", "0,0"]));
  assert.equal(behind, null, "the only free tiles are behind the wall");
  // Radius.
  const corridor = makeGrid(["........"]);
  const taken = new Set(["0,0", "1,0", "2,0", "3,0"]);
  assert.equal(nearestFree(corridor, [0, 0], taken, 3), null);
  assert.deepEqual(nearestFree(corridor, [0, 0], taken, 4), [4, 0]);
  // Blocked start: search starts there anyway.
  assert.ok(nearestFree(g, [9, 2], new Set()));
  assert.equal(nearestFree(g, [99, 99], new Set()), null);
  assert.deepEqual(nearestFree(g, [5, 5], null), [5, 5]);
});

test("runLength: free tiles in each direction", () => {
  const g = makeGrid(TESTFELD_ROWS);
  assert.equal(runLength(g, [1, 5], "right"), 17);
  assert.equal(runLength(g, [1, 5], "left"), 0);
  assert.equal(runLength(g, [1, 5], "up"), 4);
  assert.equal(runLength(g, [1, 5], "down"), 5);
  assert.equal(runLength(g, [1, 5], "right", 3), 3);
  assert.equal(runLength(g, [1, 5], "sideways"), 0);
});

test("helpers: step, dirToward, tileKey", () => {
  assert.deepEqual(step([2, 2], "up"), [2, 1]);
  assert.deepEqual(step([2, 2], "left"), [1, 2]);
  assert.equal(dirToward([0, 0], [3, 1]), "right");
  assert.equal(dirToward([0, 0], [1, -3]), "up");
  assert.equal(dirToward([0, 0], [2, 2]), "down");
  assert.equal(dirToward([1, 1], [1, 1]), null);
  assert.equal(tileKey([3, 4]), "3,4");
});
