// Rules for mod/clankshire/src/pure/ (Spec 02 §1, §14; A2): ES modules that import only each other, no Herdr or
// GPUI, no clock, nothing QuickJS might lack, no side effects at load time.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";

const DIR = fileURLToPath(new URL("../../mod/clankshire/src/pure/", import.meta.url));
const FILES = readdirSync(DIR).filter((f) => f.endsWith(".js")).sort();
const REQUIRED = ["grid.js", "motion.js", "model.js", "assign.js", "director.js", "spots.js", "sort.js", "filters.js",
  "fuzzy.js", "notices.js", "daynight.js", "stats.js", "ids.js", "anim.js"];

function code(f) {
  // Drop comments so that the documentation may mention the forbidden names.
  return readFileSync(DIR + f, "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:"'\\])\/\/.*$/gm, "$1");
}

test("all modules of Spec 02 §14 exist with their exports", async () => {
  for (const f of REQUIRED) assert.ok(FILES.includes(f), f);
  const want = {
    "grid.js": ["makeGrid", "findPath", "nearestFree", "runLength"],
    "motion.js": ["legsFromPath", "posAt", "stopAtNextTile", "tileCenter"],
    "model.js": ["normalizeAgents"],
    "assign.js": ["assignCharacters"],
    "director.js": ["nextGoal", "ACTIVITY_DELAY_MS", "MIN_STAY_MS"],
    "spots.js": ["pickSpot"],
    "sort.js": ["byDepth"],
    "filters.js": ["matches"],
    "fuzzy.js": ["score"],
    "notices.js": ["buildNotices", "parsePrompt"],
    "daynight.js": ["phaseAt"],
    "stats.js": ["levelFor", "applyEvent"],
    "ids.js": ["splitAddress", "projectKey"],
    "anim.js": ["resolveAnim", "frameAt"],
  };
  for (const [f, names] of Object.entries(want)) {
    const m = await import("../../mod/clankshire/src/pure/" + f);
    for (const n of names) assert.ok(n in m, f + " exports " + n);
  }
});

test("imports only from pure/ (relative, same folder)", () => {
  for (const f of FILES) {
    const c = code(f);
    const specs = [...c.matchAll(/\bfrom\s*["']([^"']+)["']/g)].map((m) => m[1]);
    for (const s of specs) {
      assert.match(s, /^\.\/[a-z0-9_-]+\.js$/, f + " imports " + s);
      assert.ok(FILES.includes(s.slice(2)), f + " imports missing " + s);
    }
    assert.ok(!/\bimport\s*\(/.test(c), f + ": no dynamic import");
    assert.ok(!/\brequire\s*\(/.test(c), f + ": no require");
    assert.ok(!/from\s*["'](herdr|gpui)/.test(c), f + ": no herdr or gpui");
  }
});

test("no clock, no randomness, nothing QuickJS might lack", () => {
  const banned = [
    [/Date\.now\s*\(/, "Date.now"], [/performance\./, "performance"], [/Math\.random/, "Math.random"],
    [/new Date\s*\(\s*\)/, "new Date() without argument"], [/structuredClone/, "structuredClone"],
    [/\bprocess\./, "process"], [/\bglobalThis\b/, "globalThis"], [/\bwindow\./, "window"],
    [/\bconsole\./, "console"], [/\?\?=|\|\|=|&&=/, "logical assignment"], [/\.at\(/, "Array.prototype.at"],
    [/Object\.hasOwn\(/, "Object.hasOwn"], [/\.replaceAll\(/, "replaceAll"], [/\bsetTimeout|setInterval/, "timers"],
    [/\bawait\b/, "await"],
  ];
  for (const f of FILES) {
    const c = code(f);
    for (const [re, name] of banned) assert.ok(!re.test(c), f + " uses " + name);
  }
});

test("`grep -rE \"from ['\\\"](herdr|gpui)\"` finds nothing", () => {
  for (const f of FILES) assert.ok(!/from ['"](herdr|gpui)/.test(readFileSync(DIR + f, "utf8")), f);
});
