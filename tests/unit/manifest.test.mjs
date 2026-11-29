// pure/manifest.js assemble (T5): the split build manifest (index + one file per theme) as one object.
import { test } from "node:test";
import assert from "node:assert/strict";
import { assemble } from "../../mod/clankshire/src/pure/manifest.js";

const THEMES = {
  lager: { id: "lager", chain: ["lager", "platzhalter"], maps: { lager: { tile: 32 } }, characters: { edda: { name: "Edda" } } },
  platzhalter: { id: "platzhalter", chain: ["platzhalter"], maps: {}, characters: {} },
};
const WHOLE = { format: 1, built: "2026-11-13T00:00:00Z", scales: [2, 3], base_theme: "platzhalter",
  default_theme: "lager", fonts: [], themes: THEMES };
const INDEX = { format: 1, built: "2026-11-13T00:00:00Z", scales: [2, 3], base_theme: "platzhalter",
  default_theme: "lager", fonts: [],
  theme_files: { lager: "manifest/lager.0011aabb.json", platzhalter: "manifest/platzhalter.22ccdd33.json" } };
const FILES = {
  "manifest/lager.0011aabb.json": JSON.stringify(THEMES.lager) + "\n",
  "manifest/platzhalter.22ccdd33.json": JSON.stringify(THEMES.platzhalter) + "\n",
};
const reader = (files, log = []) => (rel) => { log.push(rel); return Promise.resolve(rel in files ? files[rel] : null); };

test("assemble: themes back in place of theme_files, same object and key order as before the split", async () => {
  const log = [];
  const m = await assemble(INDEX, reader(FILES, log));
  assert.deepEqual(m, WHOLE);
  assert.equal(JSON.stringify(m), JSON.stringify(WHOLE));            // byte-equal after a round trip
  assert.ok(!("theme_files" in m));
  assert.deepEqual(log.sort(), Object.keys(FILES).sort());           // every theme file read once
});

test("assemble: a reader that returns plain text (no promise) works too", async () => {
  const m = await assemble(INDEX, (rel) => FILES[rel]);
  assert.deepEqual(m.themes, THEMES);
});

test("assemble: a missing theme file fails with its name and the build hint", async () => {
  const files = { ...FILES };
  delete files["manifest/platzhalter.22ccdd33.json"];
  await assert.rejects(assemble(INDEX, reader(files)), (e) => {
    assert.match(e.message, /build\/manifest\/platzhalter\.22ccdd33\.json missing/);
    assert.match(e.message, /tools\/clankshire build and install/);
    return true;
  });
});

test("assemble: a broken theme file fails with its name", async () => {
  const files = { ...FILES, "manifest/lager.0011aabb.json": '{"id":"lager",' };
  await assert.rejects(assemble(INDEX, reader(files)), /build\/manifest\/lager\.0011aabb\.json is broken \(theme lager/);
});

test("assemble: an old manifest with themes (no theme_files) comes back unchanged without reading", async () => {
  const log = [];
  const m = await assemble(WHOLE, reader(FILES, log));
  assert.equal(m, WHOLE);
  assert.deepEqual(log, []);
  assert.equal(await assemble(null, reader(FILES)), null);
});

test("assemble: an index without themes gives an empty themes object", async () => {
  const m = await assemble({ format: 1, theme_files: {} }, reader({}));
  assert.deepEqual(m, { format: 1, themes: {} });
});
