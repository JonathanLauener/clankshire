// Package M1: the key settings (pure/keys.js). Keystrokes, the action list read from the engine's tables at run time
// (an action added to a table shows up without a change), the rules for a new key, conflicts and swapping,
// warnings, and the keys.json merge: the same result as tools/clankshirelib/cmd_install.py (Python runs it here).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import {
  parseKeystroke, normKeystroke, CHORDS, GUARD, actionList, currentKeys, keyFor, checkKey, conflictOf, assign,
  warnings, parseJson, serializeJson, toPlain, sameJson, chordsOf, applyChords, appBinds, hyprKeys,
  applyChordsText, takenKeys, takenBy,
} from "../../mod/clankshire/src/pure/keys.js";
import { KEYS as DIALOG_KEYS } from "../../mod/clankshire/src/pure/dialog.js";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const DEFAULT_KEYS_JSON = readFileSync(ROOT + "research/herdr-app-0.1.14/keys.json", "utf8");
const CLANKSHIRE_JSON = readFileSync(ROOT + "keys/clankshire.json", "utf8");
// input.js imports "herdr", so its DEFAULT_KEYS is read from the source text here (the table as written).
const INPUT = readFileSync(ROOT + "mod/clankshire/src/input.js", "utf8");
const WORLD = Function(`return (${/export const DEFAULT_KEYS = (\{[\s\S]*?\n\});/.exec(INPUT)[1]});`)();

/** Python's merge as `tools/clankshire install` does it: base keys.json + chords file -> the text it writes. */
function pythonMerge(baseText, chordsText) {
  const code = `
import json, sys
sys.path.insert(0, ${JSON.stringify(ROOT + "tools")})
sys.path.insert(0, ${JSON.stringify(ROOT + "tools/clankshirelib")})
from cmd_install import merge_keys
base = json.loads(sys.argv[1]); chords = json.loads(sys.argv[2])
sys.stdout.write(json.dumps(merge_keys(base, chords), indent=2, ensure_ascii=False) + "\\n")
`;
  return execFileSync("python3", ["-c", code, baseText, chordsText], { encoding: "utf8" });
}

test("keystrokes are spelled one way", () => {
  assert.deepEqual(parseKeystroke("ctrl-shift-w"), { mods: ["ctrl", "shift"], key: "w" });
  assert.equal(normKeystroke("Shift-Ctrl-W"), "ctrl-shift-w");
  assert.equal(normKeystroke("cmd-x"), "super-x");
  assert.equal(normKeystroke("ctrl--"), "ctrl--");
  assert.equal(normKeystroke("-"), "-");
  assert.equal(normKeystroke("esc"), "escape");
  assert.equal(normKeystroke("shift-tab"), "shift-tab");
  assert.equal(normKeystroke("ctrl-space"), "ctrl-space");
});

test("the action list comes from the tables, an added action shows up", () => {
  const list = actionList(WORLD, DIALOG_KEYS, CHORDS);
  const ids = list.map((a) => a.id);
  for (const id of Object.keys(WORLD)) assert.ok(ids.includes(id), id);
  for (const id of Object.keys(DIALOG_KEYS)) assert.ok(ids.includes(id), id);
  assert.deepEqual(list.filter((a) => a.scope === "chord").map((a) => a.id), ["focus", "close_terminal", "classic"]);
  // Two actions a later package might add (names DEFAULT_KEYS does not have yet).
  const more = actionList(Object.assign({}, WORLD, { later_one: ["r"], later_two: ["x"] }), DIALOG_KEYS, CHORDS);
  const w = more.find((a) => a.id === "later_one");
  assert.deepEqual(w, { id: "later_one", scope: "world", defaults: ["r"] });
  assert.equal(more.length, list.length + 2);
  const keys = currentKeys(more, { up: ["I"], later_one: "y", nope: ["z"] });
  assert.deepEqual(keys.up, ["i"]);
  assert.deepEqual(keys.later_one, ["y"]);
  assert.deepEqual(keys.down, WORLD.down);
  assert.equal(keys.nope, undefined);
});

test("rules for a new key", () => {
  assert.equal(keyFor("world", "shift-q"), "q");
  assert.equal(keyFor("dialog", "shift-enter"), "shift-enter");
  assert.equal(checkKey("dialog", "escape"), "esc_dialog");
  assert.equal(checkKey("dialog", "q"), "letter");
  assert.equal(checkKey("dialog", "shift-q"), "letter");
  assert.equal(checkKey("dialog", "space"), "letter");
  assert.equal(checkKey("dialog", "ctrl-y"), null);
  assert.equal(checkKey("dialog", "f5"), null);
  assert.equal(checkKey("dialog", "tab"), null);
  assert.equal(checkKey("chord", "q"), "letter");
  assert.equal(checkKey("chord", "f5"), "needs_mod");
  assert.equal(checkKey("chord", "ctrl-w"), null);
  assert.equal(checkKey("chord", "ctrl-shift-u"), "fcitx");
  assert.equal(checkKey("chord", "ctrl-shift-w"), "fixed");
  assert.equal(checkKey("world", "ctrl-w"), "no_mods");
  assert.equal(checkKey("world", "q"), null);
  assert.equal(checkKey("world", "tab"), "fixed");
});

test("conflicts and swapping", () => {
  const list = actionList(WORLD, DIALOG_KEYS, CHORDS);
  const keys = currentKeys(list, {});
  assert.equal(conflictOf(list, keys, "interact", "w"), "up");
  assert.equal(conflictOf(list, keys, "dialog_send", "up"), "dialog_up");
  assert.equal(conflictOf(list, keys, "dialog_send", "w"), null);        // world and dialog never meet
  assert.equal(conflictOf(list, keys, "close_terminal", "ctrl-t"), "dialog_terminal");   // a chord eats it
  const sw = assign(list, keys, "interact", 0, "w", true);
  assert.deepEqual(sw.interact, ["w", "enter"]);
  assert.deepEqual(sw.up, ["e", "up"]);
  const take = assign(list, keys, "interact", 2, "w", true);              // added: the other one loses it
  assert.deepEqual(take.interact, ["e", "enter", "w"]);
  assert.deepEqual(take.up, ["up"]);
  const plain = assign(list, keys, "close_terminal", 0, "ctrl-w", false);
  assert.deepEqual(plain.close_terminal, ["ctrl-w"]);
  assert.deepEqual(keys.close_terminal, ["ctrl-q"], "assign does not change its input");
});

test("warnings: terminal keys for chords, Herdr's and Hyprland's bindings", () => {
  const doc = parseJson(DEFAULT_KEYS_JSON);
  const binds = appBinds(doc);
  assert.deepEqual(warnings("chord", "ctrl-w", binds, []).map((w) => w.kind), ["claude"]);
  assert.deepEqual(warnings("chord", "ctrl-r", binds, []).map((w) => w.kind), ["claude"]);
  const h = warnings("world", "f2", binds, []);
  assert.equal(h[0].kind, "herdr");
  assert.equal(h[0].action, "tab.rename");
  assert.deepEqual(warnings("chord", "super-q", binds, ["super-q"]).map((w) => w.kind), ["hypr"]);
  assert.deepEqual(hyprKeys([{ modmask: 64, key: "Q" }, { modmask: 5, key: "Return" }, { modmask: 0, key: "code:24" },
    { modmask: 64, key: "mouse:272" }]), ["super-q", "ctrl-shift-enter"]);
});

test("JSON with key order: written like Python's json.dump(indent=2, ensure_ascii=False)", () => {
  const text = '{"b": {"1": "x", "a": [1, 2.50, {}], "ü": "\\u001b[A\\"\\\\"}, "a": [], "c": {}}';
  const doc = parseJson(text);
  assert.deepEqual(Object.keys(toPlain(doc)), ["b", "a", "c"]);
  assert.equal(doc.e[0][1].e[0][0], "1", "integer-like keys keep their place");
  const code = 'import json,sys; sys.stdout.write(json.dumps(json.loads(sys.argv[1]), indent=2, ensure_ascii=False))';
  const py = execFileSync("python3", ["-c", code, '{"b": {"1": "x", "a": [1, 2.5, {}], "ü": "\\u001b[A\\"\\\\"}, "a": [], "c": {}}'],
    { encoding: "utf8" });
  assert.equal(serializeJson(parseJson(py)), py);
  assert.throws(() => parseJson('{"a": }'));
  assert.ok(sameJson({ a: 1, b: [1] }, { b: [1], a: 1 }));
  assert.ok(!sameJson({ a: 1 }, { a: 1, b: 2 }));
});

test("keys.json: the default chords merge exactly like tools/clankshire install, twice changes nothing", () => {
  const want = pythonMerge(DEFAULT_KEYS_JSON, CLANKSHIRE_JSON);
  const once = serializeJson(applyChords(parseJson(DEFAULT_KEYS_JSON), CHORDS)) + "\n";
  assert.equal(once, want);
  const twice = serializeJson(applyChords(parseJson(once), CHORDS)) + "\n";
  assert.equal(twice, once);
  assert.deepEqual(chordsOf(parseJson(once)), CHORDS);
});

test("keys.json: a changed chord replaces only clankshire's entries, a reset gives the file back byte for byte", () => {
  const installed = pythonMerge(DEFAULT_KEYS_JSON, CLANKSHIRE_JSON);
  // a foreign entry in a clankshire section and a foreign section stay
  const base = JSON.parse(installed);
  base["layout:clankshire"]["f9"] = "app.help";
  base["mod:other"] = { "ctrl-y": "other.go" };
  const start = pythonMerge(JSON.stringify(base), "{}");
  const changed = serializeJson(applyChords(parseJson(start), { close_terminal: ["ctrl-w"], focus: ["ctrl-space"], classic: ["ctrl-escape"] })) + "\n";
  const c = JSON.parse(changed);
  assert.equal(c["layout:clankshire"]["ctrl-w"], "clankshire.close-terminal");
  assert.equal(c["layout:clankshire"]["ctrl-q"], undefined);
  for (const g of GUARD) assert.equal(c["layout:clankshire"][g], "clankshire.close-terminal");
  assert.equal(c["layout:clankshire"]["f9"], "app.help");
  assert.deepEqual(c["mod:other"], { "ctrl-y": "other.go" });
  assert.deepEqual(c.global, base.global);
  assert.deepEqual(c.terminal, base.terminal);
  assert.deepEqual(chordsOf(parseJson(changed)).close_terminal, ["ctrl-w"]);
  // Python's merge of the new chords onto the changed file changes nothing either (same rule)
  const back = serializeJson(applyChords(parseJson(changed), CHORDS)) + "\n";
  const b = JSON.parse(back);
  assert.equal(b["layout:clankshire"]["ctrl-q"], "clankshire.close-terminal");
  assert.equal(b["layout:clankshire"]["ctrl-w"], undefined);
  // the moved chord kept its place: moving it back gives the file back byte for byte
  assert.equal(back, start);
  assert.deepEqual(Object.keys(c["layout:clankshire"]).slice(0, 3), ["ctrl-space", "ctrl-w", "ctrl-shift-w"],
    "ctrl-w stands where ctrl-q stood");
  // the classic view moved: both layout switches move with it
  const moved = toPlain(applyChords(parseJson(start), { classic: ["ctrl-b"] }));
  assert.deepEqual(moved.global["ctrl-b"], { command: "layout.switch", args: { name: "clankshire" } });
  assert.equal(moved.global["ctrl-escape"], undefined);
  assert.deepEqual(moved["layout:clankshire"]["ctrl-b"], { command: "layout.switch", args: { name: "main" } });
  assert.equal(moved["layout:clankshire"]["ctrl-escape"], undefined);
  assert.equal(moved.global["ctrl-shift-t"], "tab.new");
});

test("keys.json text: on a file install wrote, the same bytes as Python's merge; twice changes nothing", () => {
  const bare = pythonMerge(DEFAULT_KEYS_JSON, "{}");
  const installed = pythonMerge(DEFAULT_KEYS_JSON, CLANKSHIRE_JSON);
  assert.equal(applyChordsText(bare, CHORDS), installed);
  assert.equal(applyChordsText(installed, CHORDS), installed);
  const moved = applyChordsText(installed, { close_terminal: ["ctrl-w"], focus: ["ctrl-space"], classic: ["ctrl-b"] });
  const b = JSON.parse(installed);
  b["layout:clankshire"] = Object.fromEntries(Object.entries(b["layout:clankshire"]).map(([k, v]) => [k === "ctrl-q" ? "ctrl-w" : k === "ctrl-escape" ? "ctrl-b" : k, v]));
  b.global = Object.fromEntries(Object.entries(b.global).map(([k, v]) => [k === "ctrl-escape" ? "ctrl-b" : k, v]));
  assert.equal(moved, pythonMerge(JSON.stringify(b), "{}"), "a moved chord: as json.dump writes the moved tree");
  assert.equal(applyChordsText(moved, CHORDS), installed, "moved back: the file byte for byte");
});

test("keys.json text: every byte outside clankshire's chord entries stays (format, numbers, foreign lines)", () => {
  const text = '{"global": {"ctrl-shift-t": "tab.new", "ctrl-escape": {"command": "layout.switch", "args": {"name": "clankshire"}}},\n' +
    ' "layout:clankshire": {"ctrl-space": "clankshire.focus", "ctrl-q": "clankshire.close-terminal", "ctrl-shift-w": "clankshire.close-terminal", ' +
    '"ctrl-shift-x": "clankshire.close-terminal", "ctrl-escape": {"command": "layout.switch", "args": {"name": "main"}}},\n' +
    ' "mod:clankshire": {"tab": "clankshire.tab", "shift-tab": "clankshire.tab"},\n "x": {"n": 1.50, "e": 1E3}}\n';
  assert.equal(applyChordsText(text, CHORDS), text, "nothing to change: the text as it was");
  const w = applyChordsText(text, { close_terminal: ["ctrl-w"] });
  assert.equal(w, text.replace('"ctrl-q": "clankshire.close-terminal"', '"ctrl-w": "clankshire.close-terminal"'));
  assert.equal(applyChordsText(w, { close_terminal: ["ctrl-w"] }), w);
  assert.equal(applyChordsText(w, CHORDS), text);
  // removed and added chords: only those entries change
  const two = applyChordsText(text, { close_terminal: [], focus: ["ctrl-space", "alt-f"] });
  assert.ok(two.startsWith('{"global": {"ctrl-shift-t": "tab.new", "ctrl-escape": {"command": "layout.switch", "args": {"name": "clankshire"}}},\n'));
  assert.ok(two.endsWith(' "mod:clankshire": {"tab": "clankshire.tab", "shift-tab": "clankshire.tab"},\n "x": {"n": 1.50, "e": 1E3}}\n'));
  assert.deepEqual(chordsOf(parseJson(two)), { focus: ["ctrl-space", "alt-f"], close_terminal: [], classic: ["ctrl-escape"] });
  assert.equal(applyChordsText(two, CHORDS), text.replace('"ctrl-q": "clankshire.close-terminal", ', "")
    .replace('"ctrl-escape": {"command": "layout.switch", "args": {"name": "main"}}}', '"ctrl-escape": {"command": "layout.switch", "args": {"name": "main"}}, "ctrl-q": "clankshire.close-terminal"}'));
  // the first entry of a section removed, a section emptied
  const noClassic = applyChordsText(text, { classic: [] });
  assert.ok(noClassic.startsWith('{"global": {"ctrl-shift-t": "tab.new"},\n'));
  const lone = applyChordsText('{\n  "global": {\n    "ctrl-escape": {"command": "layout.switch", "args": {"name": "clankshire"}}\n  }\n}\n', { classic: [] });
  assert.ok(lone.startsWith('{\n  "global": {},\n  "layout:clankshire": {\n    "ctrl-space": "clankshire.focus",'), lone);
});

test("keys.json text: other clankshire.* entries (user, later keys/clankshire.json) are never removed", () => {
  const b = JSON.parse(pythonMerge(DEFAULT_KEYS_JSON, CLANKSHIRE_JSON));
  b.global.f8 = "clankshire.focus";
  b["mod:clankshire"].f7 = "clankshire.tab";
  b["layout:clankshire"].f6 = "clankshire.overview";
  const start = pythonMerge(JSON.stringify(b), "{}");
  const out = applyChordsText(start, { close_terminal: ["ctrl-w"], classic: ["ctrl-b"] });
  const o = JSON.parse(out);
  assert.equal(o.global.f8, "clankshire.focus");
  assert.equal(o["mod:clankshire"].f7, "clankshire.tab");
  assert.equal(o["layout:clankshire"].f6, "clankshire.overview");
  assert.equal(applyChordsText(out, CHORDS), start);
  assert.equal(appBinds(parseJson(start)).f8, undefined, "clankshire's own commands are no Herdr warning");
});

test("keys.json text: a key held by a foreign entry is never written over nor removed", () => {
  const b = JSON.parse(pythonMerge(DEFAULT_KEYS_JSON, CLANKSHIRE_JSON));
  b["layout:clankshire"]["ctrl-w"] = "app.user";
  const start = pythonMerge(JSON.stringify(b), "{}");
  const doc = parseJson(start);
  const taken = takenKeys(doc);
  assert.equal(takenBy(taken, "close_terminal", "ctrl-w"), "app.user");
  assert.equal(takenBy(taken, "classic", "ctrl-shift-t"), "tab.new");
  assert.equal(takenBy(taken, "focus", "ctrl-shift-t"), null, "focus is not written into global");
  assert.equal(takenBy(taken, "close_terminal", "ctrl-q"), null, "clankshire's own chord is no foreign entry");
  const set = applyChordsText(start, { close_terminal: ["ctrl-w"], classic: ["ctrl-shift-t"] });
  const o = JSON.parse(set);
  assert.equal(o["layout:clankshire"]["ctrl-w"], "app.user");
  assert.equal(o.global["ctrl-shift-t"], "tab.new");
  assert.deepEqual(chordsOf(parseJson(set)).close_terminal, []);
  // reset: the foreign entries still there (ctrl-q comes back at the end of its section: the menu rejects such a key
  // before it gets here, takenBy)
  assert.ok(sameJson(JSON.parse(applyChordsText(set, CHORDS)), JSON.parse(start)));
  const g = applyChordsText(start, { classic: ["ctrl-shift-t"] });
  assert.equal(JSON.parse(g).global["ctrl-shift-t"], "tab.new");
  assert.equal(applyChordsText(g, CHORDS), start, "classic blocked and reset: byte for byte");
});
