// Package K1: the default keys suit the user's split keyboard (Vial, OS layout German QWERTZ; plan/prompts/K1-tasten.md)
// and collide with nothing. Ctrl is the right outer thumb, Shift the right inner one, Space and Esc are left thumbs;
// there are no F-keys and no PgUp/PgDn on any layer. Checked for every default of the world and its menus
// (input.js DEFAULT_KEYS), the dialog view (pure/dialog.js KEYS) and the chords (pure/keys.js CHORDS, keys/clankshire.json):
//   - no default collides with the collision list: Claude Code and the shell in a terminal (TERMINAL_KEYS, for
//     chords: global and layout:clankshire take the key before the program), the dialog view's text field (TEXT_KEYS),
//     Herdr's default keys.json, the user's Hyprland bindings without Super, fcitx5 (ctrl-shift-u), and no two
//     defaults clash with each other;
//   - Ctrl only with keys of the left hand, never Ctrl+Shift with a key of the right hand;
//   - no F-key, no PgUp/PgDn; every action has a key on the base layer (no digit, no arrow, no Shift+key as its only
//     key);
//   - the warnings of the settings menu (pure/keys.js warnings) say nothing for any default.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import {
  CHORDS, TERMINAL_KEYS, TEXT_KEYS, actionList, currentKeys, conflictOf, checkKey, warnings, parseJson, appBinds,
  parseKeystroke, normKeystroke, chordsOf,
} from "../../mod/clankshire/src/pure/keys.js";
import { KEYS as DIALOG_KEYS } from "../../mod/clankshire/src/pure/dialog.js";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const HERDR_KEYS = parseJson(readFileSync(ROOT + "research/herdr-app-0.1.14/keys.json", "utf8"));   // 0.1.15: the same
const CLANKSHIRE_JSON = JSON.parse(readFileSync(ROOT + "keys/clankshire.json", "utf8"));
const INPUT = readFileSync(ROOT + "mod/clankshire/src/input.js", "utf8");
const WORLD = Function(`return (${/export const DEFAULT_KEYS = (\{[\s\S]*?\n\});/.exec(INPUT)[1]});`)();

// The user's Hyprland bindings without Super (`hyprctl binds -j`, 2026-11-12; modmask 0/1/8/9/12/13), as
// pure/keys.js hyprKeys spells them. Super+anything never reaches Herdr either; no default uses Super.
const HYPR = ["f9", "print", "alt-print", "alt-tab", "alt-shift-tab", "ctrl-alt-tab", "ctrl-alt-shift-tab",
  "ctrl-alt-delete"];

// Alt is the left Alt (base layer, left inner key of the home row, index finger); the right one is AltGr.
// Characters of the QWERTZ layout per hand (base layer; layer 1 digits 1-5 left, 6-0 right; layer 2 arrows on the
// right hand's H J K L).
const LEFT = new Set(["tab", "q", "w", "e", "r", "t", "a", "s", "d", "f", "g", "y", "x", "c", "v", "b", "escape", "space",
  "1", "2", "3", "4", "5"]);
const RIGHT = new Set(["z", "u", "i", "o", "p", "backspace", "delete", "h", "j", "k", "l", "ö", "ä", "n", "m", ",", ".",
  "-", "ü", "enter", "6", "7", "8", "9", "0", "left", "down", "up", "right", "/"]);
const ON_LAYER = new Set(["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "left", "right", "up", "down", "/"]);

const list = actionList(WORLD, DIALOG_KEYS, CHORDS);
const keys = currentKeys(list, {});
const all = list.flatMap((a) => keys[a.id].map((ks) => ({ id: a.id, scope: a.scope, ks })));
const binds = appBinds(HERDR_KEYS);

test("keys/clankshire.json holds exactly the default chords", () => {
  const sections = { global: {}, "layout:clankshire": CLANKSHIRE_JSON["layout:clankshire"] };
  assert.deepEqual(chordsOf(parseJson(JSON.stringify(sections))), CHORDS);
  assert.deepEqual(Object.keys(CLANKSHIRE_JSON.global), CHORDS.classic);
});

test("no default collides with the collision list", () => {
  for (const { id, scope, ks } of all) {
    const what = `${id} ${ks}`;
    if (scope === "chord") assert.ok(!TERMINAL_KEYS.includes(ks), `${what}: a terminal program needs it`);
    if (scope !== "world") assert.ok(!TEXT_KEYS.includes(ks), `${what}: the dialog's text field needs it`);
    assert.equal(binds[ks], undefined, `${what}: Herdr binds it (${JSON.stringify(binds[ks])})`);
    assert.ok(!HYPR.includes(ks), `${what}: Hyprland binds it`);
    assert.notEqual(ks, "ctrl-shift-u", `${what}: fcitx5`);
    assert.equal(checkKey(scope, ks), null, `${what}: the settings menu would reject it`);
    assert.equal(conflictOf(list, keys, id, ks), null, `${what}: another default has it`);
  }
  // the old defaults that did collide are gone
  assert.ok(TERMINAL_KEYS.includes("ctrl-g"), "Ctrl+G is Claude Code's prompt editor");
  assert.ok(!all.some((x) => x.scope === "chord" && x.ks === "ctrl-g"));
});

test("the settings menu warns about no default", () => {
  for (const { id, scope, ks } of all) {
    assert.deepEqual(warnings(scope, ks, binds, HYPR), [], `${id} ${ks}`);
  }
  // and still warns where it should (the warnings stay visible, user 2026-11-12)
  assert.deepEqual(warnings("chord", "ctrl-g", binds, HYPR).map((w) => w.kind), ["claude"]);
  assert.deepEqual(warnings("dialog", "ctrl-a", binds, HYPR).map((w) => w.kind), ["input"]);
  assert.deepEqual(warnings("chord", "ctrl-a", binds, HYPR).map((w) => w.kind), ["claude", "input"]);
  assert.deepEqual(warnings("world", "f9", binds, HYPR).map((w) => w.kind), ["hypr"]);
});

test("Ctrl only with the left hand, Alt only with the right hand, never Ctrl+Shift with the right hand", () => {
  for (const { id, ks } of all) {
    const p = parseKeystroke(ks);
    if (p.mods.includes("ctrl")) assert.ok(LEFT.has(p.key), `${id} ${ks}: Ctrl (right thumb) with a key of the right hand`);
    if (p.mods.includes("ctrl") && p.mods.includes("shift")) assert.ok(!RIGHT.has(p.key), `${id} ${ks}: Ctrl+Shift+right hand`);
    if (p.mods.includes("alt")) {
      assert.ok(RIGHT.has(p.key) && !ON_LAYER.has(p.key), `${id} ${ks}: the left Alt with a base-layer key of the right hand`);
      assert.deepEqual(p.mods, ["alt"], `${id} ${ks}: Alt alone`);
    }
    assert.ok(!p.mods.includes("super"), `${id} ${ks}: Super is Hyprland's`);
  }
});

test("every action has a key that needs no two keys under the same thumb", () => {
  // right thumb row (inner -> outer): Shift, Enter, Ctrl. Shift+Enter is one thumb on two keys (K1 review).
  const RIGHT_THUMB = new Set(["shift", "enter", "ctrl"]);
  const oneThumbTwice = (ks) => {
    const p = parseKeystroke(ks);
    return [...p.mods, p.key].filter((k) => RIGHT_THUMB.has(k)).length > 1;
  };
  assert.ok(oneThumbTwice("shift-enter") && oneThumbTwice("ctrl-shift-w") && !oneThumbTwice("alt-enter"));
  for (const a of list) {
    assert.ok(keys[a.id].some((ks) => !oneThumbTwice(ks)), `${a.id}: ${keys[a.id].join(", ")}`);
  }
});

test("no F-key, no PgUp/PgDn; every action has a key on the base layer", () => {
  for (const { id, ks } of all) {
    const k = parseKeystroke(ks).key;
    assert.ok(!/^f\d+$/.test(k), `${id} ${ks}: no F-keys on this keyboard`);
    assert.ok(!["pageup", "pagedown", "home", "end", "insert"].includes(k), `${id} ${ks}: not on this keyboard`);
  }
  for (const a of list) {
    const base = keys[a.id].filter((ks) => !ON_LAYER.has(parseKeystroke(ks).key));
    assert.ok(base.length, `${a.id}: only keys on another layer (${keys[a.id].join(", ")})`);
    for (const ks of keys[a.id]) assert.equal(normKeystroke(ks), ks, `${a.id}: ${ks} spelled as the settings write it`);
  }
});

test("what stays: WASD, E/Enter, Esc, Ctrl+Space, Ctrl+Q; quick answers keep 1/2/3 with a base-layer key each", () => {
  assert.deepEqual([keys.up[0], keys.left[0], keys.down[0], keys.right[0]], ["w", "a", "s", "d"]);
  assert.deepEqual(keys.interact, ["e", "enter"]);
  assert.deepEqual(keys.back, ["escape"]);
  assert.deepEqual(keys.focus, ["ctrl-space"]);
  assert.deepEqual(keys.close_terminal, ["ctrl-q"]);
  for (const [a, n] of [["answer1", "1"], ["answer2", "2"], ["answer3", "3"]]) {
    assert.equal(keys[a][0], n, `${a}: the same number as Claude Code's prompt, shown first`);
    const second = keys[a].slice(1);
    assert.ok(second.length && second.every((k) => !ON_LAYER.has(k)), `${a}: a second key without a layer`);
    // away from H J K L: the layer's arrows lie there, a slip off the layer key must never answer "Yes"
    assert.ok(second.every((k) => !["h", "j", "k", "l"].includes(k)), `${a}: ${second}`);
  }
  assert.ok(!Object.values(DIALOG_KEYS).flat().includes("escape"), "Esc never acts in the dialog view (B3)");
});
