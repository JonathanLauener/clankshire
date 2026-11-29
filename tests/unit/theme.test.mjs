import { test } from "node:test";
import assert from "node:assert/strict";
import {
  textOf, tableOf, fillN, linesOf, pickAck, pickTheme, areaAt, dialogBackground, closeupSlot, factorsOf, fitInteger, titleOf,
  dialogFit, DIALOG_OVERFLOW,
} from "../../mod/clankshire/src/pure/theme.js";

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

test("one factor for the dialog view (#39): the background decides, the close-up follows, top aligned and cut", () => {
  const ks = [1, 2, 3, 4];
  const o = { bg: [960, 540], closeup: [512, 672], bgFactors: ks, closeupFactors: [1, 2, 3] };
  for (const box of [[1895, 1023], [1920, 1080]]) {
    const f = dialogFit(Object.assign({ box }, o));
    assert.equal(f.k, 2, `box ${box}`);
    assert.equal(f.by, "background");
    assert.deepEqual([f.bg.w, f.bg.h], [1920, 1080]);
    assert.deepEqual([f.bg.x, f.bg.y], [Math.floor((box[0] - 1920) / 2), Math.floor((box[1] - 1080) / 2)], "centred");
    assert.equal(f.bg.crop, box[0] < 1920, "cut when it sticks out");
    assert.deepEqual([f.closeup.w, f.closeup.h, f.closeup.y], [1024, 1344, 0], "close-up 1024 x 1344, top aligned");
    assert.deepEqual([f.closeup.clip_h, f.closeup.crop, f.closeup.baked, f.closeup.k, f.mismatch], [box[1], true, true, 2, false],
      "cut at the bottom");
  }
  const narrow = dialogFit(Object.assign({ box: [950, 1023] }, o));
  assert.deepEqual([narrow.k, narrow.bg.w, narrow.closeup.w, narrow.closeup.h], [1, 960, 512, 672]);
  assert.equal(narrow.bg.x, -5, "5 px cut on either side");
  const top = dialogFit(Object.assign({ box: [1895, 1023], top: 12 }, o));
  assert.deepEqual([top.closeup.y, top.closeup.clip_h], [12, 1011], "a margin above the head");
});

test("one factor: within 12.5 % per axis it may stick out, beyond not; without picture the close-up decides", () => {
  assert.equal(DIALOG_OVERFLOW, 0.125);
  // 320 x 180 at 1895 x 1023: k = 6 gives 1920 x 1080 (1.3 % and 5.6 % too big), k = 7 gives 2240 (18 %)
  assert.equal(dialogFit({ bg: [320, 180], closeup: [96, 128], box: [1895, 1023], bgFactors: [1, 2, 3, 4, 5, 6, 7, 8],
    closeupFactors: [1, 2, 3, 4, 5, 6, 7, 8] }).k, 6);
  // exactly 12.5 % still counts, a pixel more does not
  assert.equal(dialogFit({ bg: [900, 100], box: [800, 800], bgFactors: [1, 2] }).k, 1);
  assert.equal(dialogFit({ bg: [901, 100], box: [800, 800], bgFactors: [1, 2] }).k, 1, "too big even at 1: the smallest, cut");
  assert.equal(dialogFit({ bg: [901, 100], box: [800, 800], bgFactors: [1, 2] }).bg.crop, true);
  // the background alone decides; a close-up without a file for that k is reported, not a smaller k for the view
  // the build writes a 512 x 672 close-up at 1 .. 4 (T3, formats.closeup_factors: it covers 2160 at 4)
  const f4 = dialogFit({ bg: [960, 540], closeup: [512, 672], box: [3790, 2100], bgFactors: [1, 2, 3, 4], closeupFactors: [1, 2, 3, 4] });
  assert.deepEqual([f4.k, f4.bg.w, f4.bg.h], [4, 3840, 2160], "4K: the background fills at 4");
  assert.deepEqual([f4.closeup.k, f4.closeup.baked, f4.mismatch, f4.closeup.w], [4, true, false, 2048], "4K: the close-up at 4 too");
  const f = dialogFit({ bg: [960, 540], closeup: [512, 672], box: [3790, 2100], bgFactors: [1, 2, 3, 4], closeupFactors: [1, 2, 3] });
  assert.deepEqual([f.closeup.k, f.closeup.baked, f.mismatch, f.closeup.w], [3, false, true, 1536], "close-up at its largest, flagged");
  const lager = dialogFit({ bg: [320, 180], closeup: [512, 672], box: [1894, 1022], bgFactors: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
    closeupFactors: [1, 2, 3, 4] });
  assert.deepEqual([lager.k, lager.closeup.k, lager.mismatch], [6, 4, true], "a small background at 1080p: k = 6");
  const both = dialogFit({ bg: [960, 540], closeup: [512, 672], box: [1894, 1022], bgFactors: [1, 2, 3, 4], closeupFactors: [1, 2, 3] });
  assert.deepEqual([both.k, both.closeup.k, both.closeup.baked, both.mismatch], [2, 2, true, false]);
  const above = dialogFit({ bg: [960, 540], closeup: [512, 672], box: [1894, 1022], bgFactors: [1, 2, 3, 4], closeupFactors: [3, 4] });
  assert.deepEqual([above.k, above.closeup.k, above.mismatch], [2, 3, true], "nothing below k: the smallest it has");
  // without a background picture: the close-up fits whole (fitInteger), not even 1: centred crop at 1
  const nobg = dialogFit({ bg: null, closeup: [512, 672], box: [1895, 1023], closeupFactors: [1, 2, 3] });
  assert.deepEqual([nobg.k, nobg.by, nobg.bg, nobg.closeup.w], [1, "closeup", null, 512]);
  const small = dialogFit({ bg: null, closeup: [96, 128], box: [1895, 1023], closeupFactors: [1, 2, 4, 8, 16] });
  assert.deepEqual([small.k, small.closeup.h], [4, 512]);
  const none = dialogFit({ bg: null, closeup: null, box: [100, 100] });
  assert.deepEqual([none.k, none.by, none.closeup], [1, "none", null]);
});
