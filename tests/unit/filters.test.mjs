import { test } from "node:test";
import assert from "node:assert/strict";
import { matches, stateOf, EMPTY_FILTER, fold } from "../../mod/clankshire/src/pure/filters.js";
import { score } from "../../mod/clankshire/src/pure/fuzzy.js";
import { agent } from "./helpers.mjs";

const A = {
  working: agent({ id: "t1", address: "t1", status: "working", activity: "code", project: "shared:sp1", char: "mira", task: "Sortierbot", spaceName: "Teichwerk" }),
  blocked: agent({ id: "t2", address: "t2", status: "blocked", kind: "permission", project: "shared:sp2", char: "bruno", task: "Hafen" }),
  error: agent({ id: "t3", address: "t3", status: "error", project: "shared:sp2", char: "till" }),
  done: agent({ id: "t4", address: "t4", status: "done", project: "local:sp9", char: "edda", task: "Grüße" }),
  idle: agent({ id: "t5", address: "t5", status: "idle", project: "shared:sp1", char: null, task: "Wartung" }),
};

test("empty filter matches everything", () => {
  for (const a of Object.values(A)) {
    assert.equal(matches(a, EMPTY_FILTER), true);
    assert.equal(matches(a, null), true);
    assert.equal(matches(a, {}), true);
  }
  assert.equal(matches(null, EMPTY_FILTER), false);
});

test("projects, states, activities, chars", () => {
  const f = (o) => Object.assign({}, EMPTY_FILTER, { keepBlocked: false }, o);
  const pick = (filter) => Object.keys(A).filter((k) => matches(A[k], filter));
  assert.deepEqual(pick(f({ projects: ["shared:sp1"] })), ["working", "idle"]);
  assert.deepEqual(pick(f({ states: ["needs_you"] })), ["blocked", "error"]);
  assert.deepEqual(pick(f({ states: ["working", "idle"] })), ["working", "idle"]);
  assert.deepEqual(pick(f({ states: ["done"] })), ["done"]);
  assert.deepEqual(pick(f({ states: ["blocked"] })), ["blocked"], "raw status works too");
  assert.deepEqual(pick(f({ activities: ["code"] })), ["working"]);
  assert.deepEqual(pick(f({ activities: ["read"] })), []);
  assert.deepEqual(pick(f({ chars: ["mira", "edda"] })), ["working", "done"]);
  assert.deepEqual(pick(f({ projects: ["shared:sp1"], states: ["idle"] })), ["idle"], "all fields must match");
  assert.equal(matches(agent({ char: null, charId: "extra-t9" }), f({ chars: ["extra-t9"] })), true);
});

test("text: case and accent insensitive over several fields", () => {
  const f = (text) => Object.assign({}, EMPTY_FILTER, { keepBlocked: false, text });
  const pick = (filter) => Object.keys(A).filter((k) => matches(A[k], filter));
  assert.deepEqual(pick(f("sortier")), ["working"]);
  assert.deepEqual(pick(f("TEICHW")), ["working"], "space name");
  assert.deepEqual(pick(f("grusse")), ["done"], "ü folds to u, ß to ss");
  assert.deepEqual(pick(f("sp2")), ["blocked", "error"], "project key");
  assert.deepEqual(pick(f("   ")), Object.keys(A), "blank text is no restriction");
  assert.equal(matches(agent({ name: "Söldner 3" }), f("söldner")), true, "name added by the caller");
});

test("keepBlocked (default on) always shows blocked and error agents", () => {
  const strict = { projects: ["local:sp9"], states: ["done"], activities: [], chars: [], text: "" };
  assert.equal(matches(A.blocked, strict), true, "default keepBlocked = true");
  assert.equal(matches(A.error, strict), true);
  assert.equal(matches(A.working, strict), false);
  assert.equal(matches(A.blocked, Object.assign({}, strict, { keepBlocked: false })), false);
  assert.equal(matches(A.done, strict), true);
});

test("stateOf and fold", () => {
  assert.equal(stateOf(A.blocked), "needs_you");
  assert.equal(stateOf(A.error), "needs_you");
  assert.equal(stateOf(A.idle), "idle");
  assert.equal(stateOf(null), null);
  assert.equal(fold("Größe Ärger"), "grosse arger");
});

test("fuzzy score: no match is 0, subsequences match", () => {
  assert.equal(score("xyz", "Mira"), 0);
  assert.equal(score("arim", "Mira"), 0, "order matters");
  assert.ok(score("mra", "Mira") > 0);
  assert.ok(score("MIRA", "mira") > 0, "case insensitive");
  assert.ok(score("sold", "Söldner 1") > 0, "accents fold");
  assert.equal(score("", "anything"), 1, "empty query matches all");
  assert.equal(score("abc", ""), 0);
  assert.equal(score("abcdef", "abc"), 0);
});

test("fuzzy score: ranking", () => {
  const exact = score("mira", "Mira");
  const prefix = score("mira", "Mirabelle");
  const word = score("mira", "Anna Mira");
  const middle = score("mira", "Admiral");
  const scattered = score("mira", "Maximilian Ritter Anwalt");
  assert.ok(exact > prefix, "exact > prefix");
  assert.ok(prefix > word, "prefix > word start");
  assert.ok(word > middle, "word start > middle");
  assert.ok(middle > scattered, "consecutive > scattered");
  assert.ok(score("sb", "Sortierbot") < score("sb", "Sortier Bot"), "word starts count");
  assert.ok(score("tb", "Teichner Bau") > score("tb", "Teichnerbau"));
  assert.equal(score("mira", "Mira"), score("mira", "Mira"), "deterministic");
});
