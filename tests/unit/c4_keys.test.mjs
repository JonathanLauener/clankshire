// Package C4: N/U of the project list are panel actions in the key menu (pure/keys.js PANEL_KEYS, scope "panel"):
// they clash with each other and with the world actions a panel uses first, never with the other world keys; and the
// alerts (alerts.js) are raised once per cause, cleared by code and named in both languages.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { PANEL_KEYS, PANEL_SHARED, actionList, currentKeys, conflictOf, conflictsOf, clashPairs, checkKey, keyFor, panelKeys,
  assign }
  from "../../mod/clankshire/src/pure/keys.js";
import { KEYS as DIALOG_KEYS } from "../../mod/clankshire/src/pure/dialog.js";
import { raise, clear, banner, alertText, CODES, BANNER_MS } from "../../mod/clankshire/src/alerts.js";
import en from "../../mod/clankshire/src/strings/en.js";
import de from "../../mod/clankshire/src/strings/de.js";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const INPUT = readFileSync(ROOT + "mod/clankshire/src/input.js", "utf8");
const WORLD = Function(`return (${/export const DEFAULT_KEYS = (\{[\s\S]*?\n\});/.exec(INPUT)[1]});`)();
const list = actionList(WORLD, DIALOG_KEYS);
const keys = currentKeys(list, {});

test("the project list's keys are in the key list as panel actions", () => {
  assert.deepEqual(PANEL_KEYS, { project_new: ["n"], project_change: ["u"] });
  const p = list.filter((a) => a.scope === "panel").map((a) => [a.id, a.defaults]);
  assert.deepEqual(p, [["project_new", ["n"]], ["project_change", ["u"]]]);
  assert.equal(conflictOf(list, keys, "project_new", "n"), null, "N is also next_notice in the world: no clash");
  assert.equal(conflictOf(list, keys, "project_change", "u"), null, "U is also answer 2 in the world: no clash");
});

test("a panel key clashes with the other panel key and the menu actions only", () => {
  assert.equal(conflictOf(list, keys, "project_new", "u"), "project_change");
  for (const id of PANEL_SHARED) {
    const k = keys[id][0];
    assert.equal(conflictOf(list, keys, "project_new", k), id, `${id} (${k})`);
  }
  assert.equal(conflictOf(list, keys, "project_new", "m"), null, "overview is a world key a panel never sees");
  const moved = Object.assign({}, keys, { project_new: ["j"] });
  assert.equal(conflictOf(list, moved, "interact", "j"), "project_new", "the other way round as well");
  assert.equal(conflictOf(list, moved, "overview", "j"), null, "a world key a panel never sees");
  assert.equal(conflictOf(list, keys, "overview", "n"), "next_notice", "world with world as before");
});

test("rules and swap for a panel key", () => {
  assert.equal(checkKey("panel", "j"), null);
  assert.equal(checkKey("panel", "ctrl-j"), "no_mods");
  assert.equal(checkKey("panel", "tab"), "fixed");
  assert.equal(keyFor("panel", "shift-j"), "j");
  const out = assign(list, keys, "project_new", 0, "u", true);
  assert.deepEqual([out.project_new, out.project_change], [["u"], ["n"]]);
  assert.deepEqual(panelKeys({ project_new: ["j"] }), { project_new: ["j"], project_change: ["u"] });
  assert.deepEqual(panelKeys(null), { project_new: ["n"], project_change: ["u"] });
});

test("a swap across the panel/world line never leaves a clash behind", () => {
  assert.deepEqual(clashPairs(list, keys), [], "the defaults hold no clash");
  // New project <- W: W is "up"; up would get N back, but N is next_notice in the world: up only loses W
  const a = assign(list, keys, "project_new", 0, "w", true);
  assert.deepEqual([a.project_new, a.up, a.next_notice], [["w"], keys.up.filter((k) => k !== "w"), ["n"]]);
  assert.deepEqual(clashPairs(list, a), []);
  // up <- U: U is answer2 (world) and project_change (panel) at once; both give it up and both get W
  assert.deepEqual(conflictsOf(list, keys, "up", "u"), ["answer2", "project_change"]);
  const b = assign(list, keys, "up", 0, "u", true);
  assert.equal(b.up[0], "u");
  assert.ok(b.answer2.indexOf("u") < 0 && b.answer2.indexOf("w") >= 0, String(b.answer2));
  assert.deepEqual(b.project_change, ["w"]);
  assert.deepEqual(clashPairs(list, b), []);
  // without swap a clash shows up in clashPairs (the menu refuses that table)
  const c = Object.assign({}, keys, { project_change: ["w"] });
  assert.deepEqual(clashPairs(list, c), ["up|project_change|w"]);
});

test("alerts: once per cause, cleared by code, banner for a while, texts in both languages", () => {
  const w = {};
  assert.equal(raise(w, "map_missing", "x"), true);
  assert.equal(raise(w, "map_missing", "x"), false);
  assert.equal(raise(w, "map_missing", "y"), true);
  raise(w, "hc_missing");
  assert.equal(w.alerts.length, 3);
  assert.equal(banner(w, Date.now()).code, "hc_missing");
  assert.equal(banner(w, Date.now() + BANNER_MS + 1), null);
  clear(w, "map_missing");
  assert.deepEqual(w.alerts.map((a) => a.code), ["hc_missing"]);
  for (const code of CODES) {
    for (const S of [en, de]) {
      const t = alertText({ code, arg: "ARG" }, S);
      assert.ok(typeof t === "string" && t.length > 10 && !t.startsWith(code), `${code}: ${t}`);
    }
  }
});
