import { test } from "node:test";
import assert from "node:assert/strict";
import { tileCenter, tileAt, legsFromPath, posAt, stopAtNextTile, legDir } from "../../mod/clankshire/src/pure/motion.js";

const T = 32;

test("tileCenter: bottom centre of the tile in drawing pixels, tileAt is the inverse", () => {
  assert.deepEqual(tileCenter(32, [0, 0]), [16, 31]);
  assert.deepEqual(tileCenter(32, [3, 2]), [112, 95]);
  assert.deepEqual(tileCenter(16, [1, 1]), [24, 31]);
  assert.deepEqual(tileCenter(15, [1, 0]), [22, 14]);
  for (const t of [[0, 0], [5, 7], [59, 33]]) assert.deepEqual(tileAt(32, tileCenter(32, t)), t);
});

test("legsFromPath: straight pieces are merged, durations from speed", () => {
  const path = [[1, 1], [2, 1], [3, 1], [3, 2], [3, 3], [3, 4], [2, 4]];
  const legs = legsFromPath(path, 4, T);
  assert.equal(legs.length, 3);
  assert.deepEqual(legs[0], { from: tileCenter(T, [1, 1]), to: tileCenter(T, [3, 1]), dur: 500, tile: [3, 1] });
  assert.deepEqual(legs[1], { from: tileCenter(T, [3, 1]), to: tileCenter(T, [3, 4]), dur: 750, tile: [3, 4] });
  assert.deepEqual(legs[2], { from: tileCenter(T, [3, 4]), to: tileCenter(T, [2, 4]), dur: 250, tile: [2, 4] });
  assert.deepEqual(legsFromPath([[1, 1]], 3, T), []);
  assert.deepEqual(legsFromPath([], 3, T), []);
  assert.deepEqual(legsFromPath(null, 3, T), []);
  assert.deepEqual(legsFromPath([[1, 1], [2, 1]], 0, T), []);
  // Repeated tiles do not split a straight piece.
  assert.equal(legsFromPath([[0, 0], [1, 0], [1, 0], [2, 0]], 3, T).length, 1);
  // 4.5 tiles per second.
  assert.ok(Math.abs(legsFromPath([[0, 0], [9, 0]], 4.5, T)[0].dur - 2000) < 1e-9);
});

test("posAt: start, middle and end of a leg", () => {
  const leg = { from: [16, 31], to: [144, 31], t0: 1000, dur: 1000 };
  assert.deepEqual(posAt(leg, 1000), { x: 16, y: 31, done: false });
  assert.deepEqual(posAt(leg, 500), { x: 16, y: 31, done: false }, "before the start");
  assert.deepEqual(posAt(leg, 1500), { x: 80, y: 31, done: false });
  assert.deepEqual(posAt(leg, 1250), { x: 48, y: 31, done: false });
  assert.deepEqual(posAt(leg, 2000), { x: 144, y: 31, done: true });
  assert.deepEqual(posAt(leg, 9000), { x: 144, y: 31, done: true });
  const up = { from: [16, 159], to: [16, 31], t0: 0, dur: 400 };
  assert.deepEqual(posAt(up, 100), { x: 16, y: 127, done: false });
  assert.deepEqual(posAt({ from: [1, 1], to: [5, 1], t0: 0, dur: 0 }, 0), { x: 5, y: 1, done: true });
});

function legBetween(a, b, t0, tilesPerSec) {
  const l = legsFromPath(
    a[0] === b[0]
      ? Array.from({ length: Math.abs(b[1] - a[1]) + 1 }, (_, i) => [a[0], a[1] + i * Math.sign(b[1] - a[1])])
      : Array.from({ length: Math.abs(b[0] - a[0]) + 1 }, (_, i) => [a[0] + i * Math.sign(b[0] - a[0]), a[1]]),
    tilesPerSec, T)[0];
  return Object.assign({ t0 }, l);
}

test("stopAtNextTile: next tile boundary in all four directions", () => {
  // 4 tiles per second: 250 ms per tile. Released after 1.3 tiles -> stop at tile 2 from the start.
  const cases = [
    ["right", [2, 5], [9, 5], [4, 5]],
    ["left", [9, 5], [2, 5], [7, 5]],
    ["down", [5, 2], [5, 9], [5, 4]],
    ["up", [5, 9], [5, 2], [5, 7]],
  ];
  for (const [dir, a, b, stop] of cases) {
    const leg = legBetween(a, b, 10000, 4);
    assert.equal(legDir(leg), dir);
    const r = stopAtNextTile(leg, 10000 + 325, T);
    assert.deepEqual(r.to, tileCenter(T, stop), dir);
    assert.deepEqual(r.tile, stop, dir);
    assert.ok(Math.abs(r.dur - 175) < 1e-6, dir + " dur " + r.dur);
  }
});

test("stopAtNextTile: exactly on a tile, before the start, near the end, finished", () => {
  const leg = legBetween([2, 5], [9, 5], 0, 4);
  const exact = stopAtNextTile(leg, 500, T);
  assert.deepEqual(exact.to, tileCenter(T, [4, 5]));
  assert.ok(Math.abs(exact.dur) < 1e-6);
  const before = stopAtNextTile(leg, -100, T);
  assert.deepEqual(before.to, tileCenter(T, [2, 5]));
  assert.equal(before.dur, 0);
  const late = stopAtNextTile(leg, 1700, T);
  assert.deepEqual(late.to, tileCenter(T, [9, 5]));
  assert.ok(Math.abs(late.dur - 50) < 1e-6);
  const done = stopAtNextTile(leg, 5000, T);
  assert.deepEqual(done, { to: tileCenter(T, [9, 5]), dur: 0, tile: [9, 5] });
  // Just after a boundary (float noise must not skip a tile).
  const noise = stopAtNextTile(leg, 500 + 1e-9, T);
  assert.deepEqual(noise.to, tileCenter(T, [4, 5]));
});

test("legDir", () => {
  assert.equal(legDir(null), null);
  assert.equal(legDir({ from: [0, 0], to: [0, 0] }), null);
  assert.equal(legDir({ from: [0, 0], to: [0, -5] }), "up");
});
