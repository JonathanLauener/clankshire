// node --test spike/s1/tests/   (pure helpers of the example mod renderlab)
import { test } from "node:test";
import assert from "node:assert/strict";
import { makeUnits, chooseN, legPos, chunks, cameraFor } from "../mods/renderlab/src/pure/units.js";

test("dp and a give whole device pixels at zoom 1, scale 1.25", () => {
  const u = makeUnits(1, 1.25, 2);
  assert.equal(u.dp(40) * 1.25, 40);
  assert.equal(u.a(32) * 1.25, 64);
  assert.equal(u.aLoop(3), 6 / 1.25);
});

test("chooseN keeps at least 24 tiles across", () => {
  assert.equal(chooseN(1895, [2, 3]), 2);
  assert.equal(chooseN(2400, [2, 3]), 3);
  assert.equal(chooseN(1000, [2, 3]), 2);
});

test("legPos is linear and clamped", () => {
  const leg = { from: [0, 0], to: [100, 0], t0: 1000, dur: 1000 };
  assert.deepEqual(legPos(leg, 1500), [50, 0]);
  assert.deepEqual(legPos(leg, 3000), [100, 0]);
});

test("chunks cover the map in at most 1024 device px", () => {
  const c = chunks(1280, 768, 2);
  assert.equal(c.length, 6);
  assert.equal(c.reduce((s, k) => s + k.w * k.h, 0), 2560 * 1536);
});

test("camera centres and clamps", () => {
  assert.deepEqual(cameraFor([640, 384], 947, 511, 1280, 768), [167, 129]);
  assert.deepEqual(cameraFor([10, 10], 947, 511, 1280, 768), [0, 0]);
});
