import { test } from "node:test";
import assert from "node:assert/strict";
import {
  textOf, tableOf, fillN, linesOf, pickAck, pickTheme, areaAt, dialogBackground, closeupSlot, factorsOf, fitInteger, titleOf,
} from "../../mod/castle/src/pure/theme.js";

const pic = (w, h, ks = [1, 2, 3]) => ({ size: [w, h], files: Object.fromEntries(ks.map((k) => [String(k), `p@${k}x.png`])) });

test("texts per language: lang, else English, else the first; plain strings for every language", () => {
  assert.equal(textOf({ en: "Camp", de: "Lager" }, "de"), "Lager");
  assert.equal(textOf({ en: "Camp" }, "de"), "Camp");
  assert.equal(textOf({ de: "Lager" }, "en"), "Lager");
  assert.equal(textOf("Edda", "de"), "Edda");
  assert.equal(textOf(null, "en"), "");
  assert.deepEqual(tableOf({ en: { code: "Code", read: "reading" }, de: { read: "liest" } }, "de"), { code: "Code", read: "liest" });
  assert.deepEqual(tableOf({ code: "Code" }, "de"), { code: "Code" }, "one table for every language");
  assert.deepEqual(tableOf(null, "de"), {});
});

test("extra name: {n} filled in, a stem gets the number, default Agent n", () => {
  assert.equal(fillN("Mercenary {n}", 3), "Mercenary 3");
  assert.equal(fillN("Söldner", 2), "Söldner 2");
  assert.equal(fillN(null, 1), "Agent 1");
});

test("lines: the character's in the language, else its English ones, else the theme's (each key on its own)", () => {
  const theme = { lines: { en: { greeting: "Hello.", ack: ["On it."] }, de: { greeting: "Hallo.", ack: ["Bin dran."] } } };
  const edda = { lines: { en: { greeting: "Speak.", ack: ["Understood.", "Handled."] }, de: { ack: ["Verstanden."] } } };
  assert.deepEqual(linesOf(edda, theme, "en"), { greeting: "Speak.", ack: ["Understood.", "Handled."] });
  assert.deepEqual(linesOf(edda, theme, "de"), { greeting: "Speak.", ack: ["Verstanden."] }, "German acks, English greeting");
  assert.deepEqual(linesOf({}, theme, "de"), { greeting: "Hallo.", ack: ["Bin dran."] });
  assert.deepEqual(linesOf({ greeting: "Alt." }, {}, "de"), { greeting: "Alt.", ack: [] }, "older files: greeting");
  assert.deepEqual(linesOf({ greeting: "Na?" }, theme, "de"), { greeting: "Na?", ack: ["Bin dran."] },
    "the older greeting comes before the theme's greeting, the acks still from the theme");
  assert.equal(linesOf({ greeting: "Na?", lines: { de: { greeting: "Moin." } } }, theme, "de").greeting, "Moin.", "own lines first");
  assert.equal(pickAck({ ack: ["a", "b", "c"] }, 4), "b");
  assert.equal(pickAck({ ack: [] }, 1), null);
});

test("which theme: project, client.json, world.json default_theme, default, base, first; unknown ids are named", () => {
  const ids = ["lager", "platzhalter", "wald"];
  const base = { ids, defaultId: "lager", baseId: "platzhalter" };
  assert.deepEqual(pickTheme(base), { id: "lager", by: "default", requested: null, unknown: null });
  assert.equal(pickTheme(Object.assign({}, base, { settings: { theme: "wald" } })).by, "client");
  const proj = pickTheme(Object.assign({}, base, { project: "shared:a", projects: { "shared:a": { theme: "platzhalter" } }, settings: { theme: "wald" } }));
  assert.deepEqual([proj.id, proj.by], ["platzhalter", "project"]);
  assert.deepEqual(pickTheme(Object.assign({}, base, { legacy: "wald" })).by, "world", "older world.json default_theme");
  assert.equal(pickTheme(Object.assign({}, base, { legacy: "wald", settings: { theme: "platzhalter" } })).by, "client");
  const bad = pickTheme(Object.assign({}, base, { settings: { theme: "gibts-nicht" } }));
  assert.deepEqual([bad.id, bad.by, bad.requested, bad.unknown], ["lager", "default", "gibts-nicht", ["gibts-nicht"]]);
  assert.equal(pickTheme({ ids, baseId: "platzhalter", defaultId: "weg" }).id, "platzhalter");
  assert.equal(pickTheme({ ids: ["x"] }).by, "first");
  assert.equal(pickTheme({ ids: [] }).id, null);
});

test("dialog background for a tile: area, map, theme (own or inherited), theme colour", () => {
  const theme = { id: "lager", from: { "dialog.bg": "platzhalter" }, dialog: { bg: pic(320, 180) }, ui: { colors: { backdrop: "#112233" } } };
  const map = { from: "lager", dialog_bg: pic(320, 180), areas: [{ id: "feuer", rect: [28, 11, 7, 5], dialog_bg: pic(320, 180) }] };
  assert.equal(areaAt(map.areas, [28, 11]).id, "feuer");
  assert.equal(areaAt(map.areas, [35, 11]), null, "the rect ends before x + w");
  assert.deepEqual(dialogBackground(map, [31, 13], theme).source, "area");
  assert.equal(dialogBackground(map, [31, 13], theme).area, "feuer");
  const out = dialogBackground(map, [45, 19], theme);
  assert.deepEqual([out.kind, out.source, out.from], ["image", "map", "lager"]);
  const tent = dialogBackground({ from: "lager", dialog_bg: null, areas: [] }, [3, 3], theme);
  assert.deepEqual([tent.source, tent.from], ["theme", "platzhalter"]);
  const none = dialogBackground({ from: "x" }, [0, 0], { id: "k", ui: { colors: { backdrop: "#112233" } }, dialog: { bg: null } });
  assert.deepEqual([none.kind, none.color, none.source], ["color", "#112233", "color"]);
  assert.equal(dialogBackground(null, null, null).color, "#000000");
});

test("close-up slot: the slot, else dialog.idle", () => {
  const cu = { anims: { "dialog.idle": {}, "dialog.talk": {} } };
  assert.equal(closeupSlot(cu, "dialog.talk"), "dialog.talk");
  assert.equal(closeupSlot(cu, "dialog.think"), "dialog.idle");
  assert.equal(closeupSlot({ anims: {} }, "dialog.idle"), null);
});

test("whole-factor fit: the largest factor that fits, centred; too big: the smallest, centred crop", () => {
  assert.deepEqual(factorsOf(pic(1, 1, [3, 1, 2, 10])), [1, 2, 3, 10]);
  assert.deepEqual(fitInteger([320, 180], [1895, 1022], [1, 2, 3, 4, 5, 6, 7, 8]), { k: 5, w: 1600, h: 900, x: 147, y: 61 });
  assert.deepEqual(fitInteger([512, 672], [1895, 1022], [1, 2, 3]), { k: 1, w: 512, h: 672, x: 691, y: 175 });
  assert.deepEqual(fitInteger([512, 672], [400, 600], [1, 2, 3]), { k: 1, w: 512, h: 672, x: -56, y: -36 });
  assert.equal(fitInteger([10, 10], [100, 100], []).k, 1);
});

test("title picture: title, else the dialog background, else the start map's, else the colour", () => {
  const t = { id: "k", from: { title: "k", "dialog.bg": "base" }, title: pic(64, 36), dialog: { bg: pic(32, 18) }, map_template: "m" };
  assert.equal(titleOf(t, {}).source, "title");
  assert.deepEqual([titleOf(Object.assign({}, t, { title: null }), {}).source, titleOf(Object.assign({}, t, { title: null }), {}).from], ["dialog", "base"]);
  const maps = { m: { from: "k", dialog_bg: pic(32, 18) } };
  assert.equal(titleOf({ id: "k", dialog: {}, map_template: "m" }, maps).source, "map");
  assert.equal(titleOf({ id: "k", ui: { colors: { backdrop: "#010203" } } }, {}).color, "#010203");
});

test("title picture: the nearest theme's picture wins (own start map before an inherited dialog background)", () => {
  const maps = { m: { from: "k", dialog_bg: pic(32, 18) }, t: { from: "base", dialog_bg: pic(32, 18) } };
  const k = { id: "k", chain: ["k", "base"], from: { "dialog.bg": "base" }, dialog: { bg: pic(16, 9) }, map_template: "m" };
  assert.deepEqual([titleOf(k, maps).source, titleOf(k, maps).from], ["map", "k"]);
  assert.deepEqual([titleOf(Object.assign({}, k, { map_template: "t" }), maps).source, titleOf(Object.assign({}, k, { map_template: "t" }), maps).from],
    ["dialog", "base"], "both inherited from the same theme: dialog background before the map");
  const own = Object.assign({}, k, { from: { "dialog.bg": "k" } });
  assert.equal(titleOf(own, maps).source, "dialog", "own dialog background before the own start map");
  const inh = Object.assign({}, k, { title: pic(64, 36), from: { title: "base", "dialog.bg": "base" } });
  assert.equal(titleOf(inh, maps).source, "map", "an inherited title loses against the own start map");
});
