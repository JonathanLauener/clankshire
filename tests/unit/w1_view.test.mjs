// W1 part B: the theme decides how close the walking view comes (theme.json view.min_tiles, Spec 01 §5, Spec 02 §2).
// chooseN takes the largest built N that still shows min_tiles tiles across the window; client.json "n" wins.
import { test } from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";

// host/units.js imports the app's "herdr", which does not exist in node (chooseN itself is pure).
registerHooks({
  resolve(spec, ctx, next) {
    if (spec === "herdr") {
      return { url: "data:text/javascript," + encodeURIComponent("export const exec = () => {}; export const settings = () => ({}); export const appHome = () => '';"), shortCircuit: true };
    }
    return next(spec, ctx);
  },
});

const SRC = new URL("../../mod/clankshire/src/", import.meta.url).href;
const { chooseN, MIN_TILES } = await import(SRC + "host/units.js");
const { minTilesOf, MIN_TILES_FLOOR } = await import(SRC + "pure/theme.js");

test("minTilesOf: theme view.min_tiles, whole number >= 8, else 24", () => {
  assert.equal(MIN_TILES, 24);
  assert.equal(MIN_TILES_FLOOR, 8);
  assert.equal(minTilesOf({ view: { min_tiles: 20 } }), 20);
  assert.equal(minTilesOf({ view: { min_tiles: 8 } }), 8);
  for (const bad of [7, 0, -3, 20.5, "20", null, true]) assert.equal(minTilesOf({ view: { min_tiles: bad } }), 24, String(bad));
  assert.equal(minTilesOf({ view: null }), 24);
  assert.equal(minTilesOf({}), 24);
  assert.equal(minTilesOf(null), 24);
});

test("chooseN with min_tiles: the largest N that still fits that many tiles", () => {
  const S = [2, 3];
  // 1920 device px, 32 px tiles: N 2 = 30 tiles, N 3 = 20 tiles
  assert.equal(chooseN(1920, S, 32, 24), 2);
  assert.equal(chooseN(1920, S, 32, 20), 3);
  assert.equal(chooseN(1920, S, 32, minTilesOf({ view: { min_tiles: 20 } })), 3);
  assert.equal(chooseN(1920, S, 32, minTilesOf({})), 2);           // without the key: 24, as before
  // the user's window (1895 device px): 19.7 tiles at N 3
  assert.equal(chooseN(1895, S, 32, 20), 2);
  assert.equal(chooseN(1895, S, 32, 19), 3);
  // too narrow for any N: the smallest built
  assert.equal(chooseN(940, S, 32, 19), 2);
  assert.equal(chooseN(940, [3, 2], 32, 24), 2);
  // missing or broken minTiles: the default 24
  assert.equal(chooseN(1920, S, 32), 2);
  assert.equal(chooseN(1920, S, 32, undefined), 2);
  assert.equal(chooseN(1920, S, 32, 0), 2);
});

test("chooseN: the override (client.json n, settings menu) stays first", () => {
  assert.equal(chooseN(1920, [2, 3], 32, 20, 2), 2);
  assert.equal(chooseN(940, [2, 3], 32, 24, 3), 3);
  assert.equal(chooseN(1920, [2, 3], 32, 20, 4), 3);              // no files for 4: the theme's choice
  assert.equal(chooseN(1920, [2, 3], 32, 20, "auto"), 3);
  assert.equal(chooseN(1920, [], 32, 20, 3), 1);
});
