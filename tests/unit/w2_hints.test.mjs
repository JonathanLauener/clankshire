// W2: the key hints of the notices name up to two keys per action, the terminal bar names the close key the
// settings saved (ui/notices.js hintKeys/noticeHints, ui/termbar.js closeKey/closeKeyLabel).
import { test } from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";

// The UI modules import the app's modules, which do not exist in node (nothing here draws). The herdr stub is a
// superset of the other test files' stubs: one process loads them all (tests/unit/index.js).
const STUBS = {
  herdr: [
    'export const exec = async () => ({ code: 0, stdout: "{}", stderr: "" });',
    'export const readTextFile = async () => "";',
    "export const run = () => {};",
    "export const focused = () => null;",
    'export const openOverlay = () => "ov";',
    "export const closeOverlay = () => {};",
    "export const window = () => ({ active: true });",
    'export const appHome = () => "/nonexistent";',
    "export const settings = () => ({});",
    "export const spaces = () => [];",
    "export const props = () => ({});",
    "export const nextCommand = () => new Promise(() => {});",
    "export const layout = () => null;",
    "export const terminals = () => [];",
    "export const shared = () => null;",
  ].join("\n"),
  "gpui-kit": "export const div = () => ({}); export const image = () => ({});",
  "gpui-base": "export const v_flex = () => ({}); export const h_flex = () => ({}); export const Input = () => ({}); export class InputState {}",
};
registerHooks({
  resolve(spec, ctx, next) {
    if (Object.prototype.hasOwnProperty.call(STUBS, spec)) {
      return { url: "data:text/javascript," + encodeURIComponent(STUBS[spec]), shortCircuit: true };
    }
    return next(spec, ctx);
  },
});

const SRC = new URL("../../mod/clankshire/src/", import.meta.url).href;
const { hintKeys, noticeHints, HINT_KEYS } = await import(SRC + "ui/notices.js");
const { closeKey, closeKeyLabel } = await import(SRC + "ui/termbar.js");
const { DEFAULT_KEYS, buildKeymap } = await import(SRC + "input.js");
const { default: en } = await import(SRC + "strings/en.js");
const { default: de } = await import(SRC + "strings/de.js");

const quick = { kind: "permission", quick: true };

test("hintKeys: up to two keys of the action, named and joined with /", () => {
  assert.equal(HINT_KEYS, 2);
  assert.equal(hintKeys(DEFAULT_KEYS, "answer1", en), "1/Z");
  assert.equal(hintKeys(DEFAULT_KEYS, "answer2", en), "2/U");
  assert.equal(hintKeys(DEFAULT_KEYS, "answer3", en), "3/I");
  assert.equal(hintKeys(DEFAULT_KEYS, "teleport", en), "G");
  assert.equal(hintKeys({ answer1: ["1", "z", "k"] }, "answer1", en), "1/Z", "a third key is not shown");
  assert.equal(hintKeys({ answer1: [] }, "answer1", en), null);
  assert.equal(hintKeys({}, "answer1", en), null);
  assert.equal(hintKeys(null, "answer1", en), null);
  assert.equal(hintKeys({ teleport: ["space"] }, "teleport", de), "Leertaste", "key names in the language");
});

test("noticeHints: the keys the menu saved (client.json keys over the defaults)", () => {
  const def = buildKeymap(null).keys;
  assert.deepEqual(noticeHints(quick, def, en).map((h) => `${h.keys} ${h.label}`),
    ["1/Z Yes", "2/U No", "3/I Terminal", "G Go"]);
  assert.deepEqual(noticeHints(quick, def, de).map((h) => h.keys), ["1/Z", "2/U", "3/I", "G"]);
  const changed = buildKeymap({ answer1: ["k"], answer2: ["2", "o"], teleport: [] }).keys;
  assert.deepEqual(noticeHints(quick, changed, en).map((h) => `${h.action} ${h.keys}`),
    ["answer1 K", "answer2 2/O", "answer3 3/I"], "an action without a key has no hint");
  const msg = noticeHints({ kind: "message" }, def, en);
  assert.deepEqual(msg, [{ action: "mark_read", keys: "X", label: en.notices.keys.dismiss }]);
});

test("closeKey: the first chord of close_terminal, else Ctrl+Q; an emptied list: the guard key", () => {
  assert.equal(closeKey(null), "ctrl-q");
  assert.equal(closeKey({}), "ctrl-q");
  assert.equal(closeKey({ answer1: ["1"] }), "ctrl-q");
  assert.equal(closeKey({ close_terminal: ["Ctrl-O", "ctrl-q"] }), "ctrl-o");
  assert.equal(closeKey({ close_terminal: [] }), "ctrl-shift-w");
  assert.equal(closeKey({ close_terminal: "ctrl-o" }), "ctrl-q", "not a list: the default");
});

test("closeKeyLabel: as the dialog view names keys", () => {
  assert.equal(closeKeyLabel("ctrl-q", en), "Ctrl+Q");
  assert.equal(closeKeyLabel("ctrl-q", de), "Strg+Q");
  assert.equal(closeKeyLabel("ctrl-o", en), "Ctrl+O");
  assert.equal(closeKeyLabel("ctrl-o", de), "Strg+O");
  assert.equal(closeKeyLabel("ctrl-shift-w", en), "Ctrl+Shift+W");
  assert.equal(en.dialog.closeHint(closeKeyLabel("alt-x", en)), "Alt+X closes");
});
