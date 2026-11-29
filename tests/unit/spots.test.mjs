import { test } from "node:test";
import assert from "node:assert/strict";
import { pickSpot, homeSpot, spotKey } from "../../mod/clankshire/src/pure/spots.js";
import { makeGrid } from "../../mod/clankshire/src/pure/grid.js";
import { testfeld, zelt } from "./helpers.mjs";

function spotTiles(map) {
  const s = new Set();
  for (const p of map.places) for (const sp of p.spots) s.add(sp.at[0] + "," + sp.at[1]);
  return s;
}

test("free spot of the kind, nearest to the figure", () => {
  const map = testfeld();
  const r = pickSpot(map, "forge", new Set(), [5, 3]);
  assert.deepEqual(r, { place: "schmiede", spot: 1, at: [4, 2], face: "up", map: "testfeld", kind: "forge", anim: null });
  const r2 = pickSpot(map, "forge", new Set(), [1, 3]);
  assert.deepEqual(r2.at, [2, 2]);
  assert.equal(pickSpot(map, "forge", new Set(), null).spot, 0, "without position: declaration order");
  const taken = pickSpot(map, "forge", new Set(["4,2"]), [5, 3]);
  assert.deepEqual(taken.at, [2, 2]);
  assert.equal(pickSpot(map, "supply", new Set(), [5, 5]).anim, "work.kisten", "spot.anim is passed on");
});

test("full place: waiting place next to it, never on a spot tile", () => {
  const map = testfeld();
  const taken = new Set(["2,2", "4,2"]);
  const r = pickSpot(map, "forge", taken, [6, 6]);
  assert.equal(r.place, "schmiede");
  assert.equal(r.spot, null);
  assert.equal(r.kind, "forge");
  const k = r.at[0] + "," + r.at[1];
  assert.ok(!taken.has(k));
  assert.ok(!spotTiles(map).has(k));
  assert.ok(makeGrid(map.collision).free(r.at[0], r.at[1]));
  assert.equal(Math.abs(r.at[0] - 4) + Math.abs(r.at[1] - 2), 1, "right next to the nearest spot");
  assert.ok(["up", "down", "left", "right"].includes(r.face));
  // Also the waiting places of others are respected.
  const r2 = pickSpot(map, "forge", new Set(["2,2", "4,2", k]), [6, 6]);
  assert.notDeepEqual(r2.at, r.at);
});

test("missing kind: campfire, then home, then spawns.default", () => {
  const map = testfeld();
  const a = pickSpot(map, "anvil", new Set(), [9, 5]);
  assert.equal(a.kind, "campfire");
  assert.equal(a.place, "feuer");
  const u = pickSpot(map, undefined, new Set(), [9, 5]);
  assert.equal(u.kind, "campfire");
  const noFire = testfeld();
  noFire.places = noFire.places.filter((p) => p.kind !== "campfire");
  const h = pickSpot(noFire, "anvil", new Set(), { tile: [9, 5], charId: "edda" });
  assert.deepEqual(h, { place: null, spot: null, at: [3, 6], face: null, map: "testfeld", kind: "home", anim: null });
  const s = pickSpot(noFire, "anvil", new Set(), { tile: [9, 5], charId: "mira" });
  assert.deepEqual(s, { place: null, spot: null, at: [9, 5], face: "down", map: "testfeld", kind: "spawn", anim: null });
  const s2 = pickSpot(noFire, "anvil", new Set(["9,5"]), { tile: [1, 1], charId: "mira" });
  assert.equal(Math.abs(s2.at[0] - 9) + Math.abs(s2.at[1] - 5), 1, "reserved spawn: free tile next to it");
  const bare = pickSpot({ collision: ["..."] }, "forge", new Set(), [1, 0]);
  assert.deepEqual(bare.at, [1, 0], "nothing at all: stay where you are");
});

test("home: homeSpot and a reserved home", () => {
  const map = testfeld();
  assert.deepEqual(homeSpot(map, new Set(), { charId: "edda" }).at, [3, 6]);
  assert.equal(homeSpot(map, new Set(), { charId: "mira" }), null);
  const moved = homeSpot(map, new Set(["3,6"]), { charId: "edda" });
  assert.equal(Math.abs(moved.at[0] - 3) + Math.abs(moved.at[1] - 6), 1);
  assert.deepEqual(homeSpot(map, new Set(), { home: [5, 5] }).at, [5, 5]);
});

test("several maps: interiors, qualified keys", () => {
  const maps = [testfeld(), zelt()];
  const r = pickSpot(maps, "command", new Set(), { tile: [9, 5], mapId: "testfeld" });
  assert.deepEqual(r, { place: "kommando", spot: 0, at: [2, 2], face: "up", map: "testfeld/zelt", kind: "command", anim: null });
  // "2,2" reserved on the main map does not block the interior spot when keys are qualified.
  const q = pickSpot(maps, "command", new Set(["testfeld:2,2"]), { tile: [9, 5], mapId: "testfeld" });
  assert.equal(q.spot, 0);
  const full = pickSpot(maps, "command", new Set([spotKey([2, 2], "testfeld/zelt")]), { tile: [9, 5], mapId: "testfeld" });
  assert.equal(full.map, "testfeld/zelt");
  assert.equal(full.spot, null, "full interior place: waiting place inside");
  // The figure's own map is searched first.
  const both = [zelt(), testfeld()];
  both[0].places.push({ id: "f2", kind: "forge", spots: [{ at: [3, 2], face: "up" }] });
  assert.equal(pickSpot(both, "forge", new Set(), { tile: [9, 5], mapId: "testfeld" }).map, "testfeld");
  assert.equal(pickSpot(both, "forge", new Set(), { tile: [2, 3], mapId: "testfeld/zelt" }).map, "testfeld/zelt");
  assert.equal(spotKey([1, 2]), "1,2");
  assert.equal(spotKey([1, 2], "lager"), "lager:1,2");
});
