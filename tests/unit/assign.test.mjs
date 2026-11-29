import { test } from "node:test";
import assert from "node:assert/strict";
import { assignCharacters } from "../../mod/clankshire/src/pure/assign.js";
import { agent, rng } from "./helpers.mjs";

const RES = ["edda", "bruno", "mira", "anselm", "till"];
const KNOWN = new Set(["edda", "bruno", "mira", "anselm", "till", "platzhalter", "du"]);
const OPTS = { char: "platzhalter", leader: "edda", known: KNOWN };

function A(n, over) {
  return agent(Object.assign({ id: "t" + n, address: "t" + n, created: n * 100 }, over || {}));
}

function shuffle(list, seed) {
  const r = rng(seed);
  const a = list.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(r() * (i + 1));
    const t = a[i];
    a[i] = a[j];
    a[j] = t;
  }
  return a;
}

test("rule 1: an existing clankshire.char holds and is not written again", () => {
  const r = assignCharacters([A(1, { char: "mira" }), A(2)], RES, OPTS);
  assert.equal(r.byAgent.t1, "mira");
  assert.equal(r.byAgent.t2, "bruno", "edda is the leader, mira is taken");
  assert.deepEqual(r.write, [{ address: "t2", char: "bruno" }]);
});

test("rule 1: a labelled leader holds even without orchestrator role", () => {
  const r = assignCharacters([A(4, { char: "edda" })], RES, OPTS);
  assert.equal(r.byAgent.t4, "edda");
  assert.deepEqual(r.write, []);
});

test("rule 1: unknown character in the label counts as unlabelled", () => {
  const r = assignCharacters([A(1, { char: "gibtsnicht" })], RES, OPTS);
  assert.equal(r.byAgent.t1, "bruno");
  assert.deepEqual(r.write, [{ address: "t1", char: "bruno" }]);
  const open = assignCharacters([A(1, { char: "gibtsnicht" })], RES, { char: "platzhalter", leader: "edda" });
  assert.equal(open.byAgent.t1, "gibtsnicht", "without `known` every label counts");
});

test("rule 1: duplicate character in one project - the lower terminal number keeps it", () => {
  const r = assignCharacters([A(12, { char: "mira", created: 1 }), A(3, { char: "mira", created: 999 })], RES, OPTS);
  assert.equal(r.byAgent.t3, "mira");
  assert.equal(r.byAgent.t12, "bruno");
  assert.deepEqual(r.write, [{ address: "t12", char: "bruno" }]);
});

test("rule 1: the same character in two projects is fine", () => {
  const r = assignCharacters([A(1, { char: "mira", project: "shared:a" }), A(2, { char: "mira", project: "shared:b" })], RES, OPTS);
  assert.equal(r.byAgent.t1, "mira");
  assert.equal(r.byAgent.t2, "mira");
  assert.deepEqual(r.write, []);
});

test("rule 2: unlabelled agents by creation time get the next free resident", () => {
  const r = assignCharacters([A(5, { created: 50 }), A(2, { created: 300 }), A(9, { created: 10 })], RES, OPTS);
  assert.equal(r.byAgent.t9, "bruno");
  assert.equal(r.byAgent.t5, "mira");
  assert.equal(r.byAgent.t2, "anselm");
  assert.deepEqual(r.write.map((w) => w.address), ["t2", "t5", "t9"]);
});

test("rule 2: the leader only goes to the orchestrator", () => {
  const plain = assignCharacters([1, 2, 3, 4, 5].map((n) => A(n)), RES, OPTS);
  assert.ok(!Object.values(plain.byAgent).includes("edda"), "nobody but an orchestrator gets the leader");
  assert.equal(plain.byAgent.t5, "extra-t5");
  const orch = assignCharacters([A(1), A(2, { role: "orchestrator", created: 9999 })], RES, OPTS);
  assert.equal(orch.byAgent.t2, "edda", "orchestrator gets the leader even when created last");
  assert.equal(orch.byAgent.t1, "bruno");
  // Leader already taken by a label: the orchestrator gets the next free resident, not the leader.
  const taken = assignCharacters([A(1, { char: "edda" }), A(2, { role: "orchestrator" })], RES, OPTS);
  assert.equal(taken.byAgent.t1, "edda");
  assert.equal(taken.byAgent.t2, "bruno");
});

test("rule 3: more agents than residents - extra figures with numbered names, no label", () => {
  const agents = [];
  for (let n = 1; n <= 12; n++) agents.push(A(n));
  agents.push(A(13, { role: "orchestrator" }));
  const r = assignCharacters(agents, RES, OPTS);
  assert.equal(r.byAgent.t13, "edda");
  assert.deepEqual([1, 2, 3, 4].map((n) => r.byAgent["t" + n]), ["bruno", "mira", "anselm", "till"]);
  for (let n = 5; n <= 12; n++) {
    assert.equal(r.byAgent["t" + n], "extra-t" + n);
    assert.deepEqual(r.extras["t" + n], { id: "extra-t" + n, char: "platzhalter", name: "Agent " + (n - 4), n: n - 4, agent: "t" + n });
  }
  assert.equal(r.write.length, 5, "labels only for residents");
  assert.ok(r.write.every((w) => !w.char.startsWith("extra-")));
  const chars = Object.values(r.byAgent);
  assert.equal(new Set(chars).size, chars.length, "no figure twice in a project");
});

test("deterministic: same result for any input order", () => {
  const agents = [
    A(1, { char: "mira" }), A(2, { char: "mira" }), A(3, { created: 5 }), A(4, { role: "orchestrator" }),
    A(5, { created: 5 }), A(6, { project: "shared:b" }), A(7, { project: "shared:b", char: "till" }),
    A(8), A(9), A(10), A(11, { project: "local:x", char: "nope" }),
  ];
  const ref = assignCharacters(agents, RES, OPTS);
  for (let s = 1; s <= 25; s++) {
    const r = assignCharacters(shuffle(agents, s), RES, OPTS);
    assert.deepEqual(r, ref);
    assert.deepEqual(JSON.stringify(r), JSON.stringify(ref), "even the key order");
  }
  // Equal creation time: terminal number decides.
  assert.equal(ref.byAgent.t3, "bruno");
});

test("residents per project and leader per project", () => {
  const agents = [A(1, { project: "p1" }), A(2, { project: "p2" }), A(3, { project: "p2", role: "orchestrator" })];
  const r = assignCharacters(agents, { p1: ["x1", "x2"], p2: ["y1"] }, { char: "pz", leader: { p2: "boss" } });
  assert.equal(r.byAgent.t1, "x1");
  assert.equal(r.byAgent.t2, "y1");
  assert.equal(r.byAgent.t3, "boss");
  const f = assignCharacters(agents, (p) => (p === "p1" ? ["z"] : []), "pz");
  assert.equal(f.byAgent.t1, "z");
  assert.equal(f.byAgent.t2, "extra-t2");
  assert.equal(f.extras.t2.char, "pz");
});

test("ids on two machines do not collide in byAddress; empty input", () => {
  const r = assignCharacters([A(7, { project: "local:a" }), A(7, { address: "burg/t7", project: "shared:b" })], ["mira"], OPTS);
  assert.equal(r.byAddress.t7, "mira");
  assert.equal(r.byAddress["burg/t7"], "mira");
  assert.deepEqual(assignCharacters([], RES, OPTS), { byAgent: {}, byAddress: {}, write: [], extras: {} });
  assert.deepEqual(assignCharacters(null, null, null), { byAgent: {}, byAddress: {}, write: [], extras: {} });
});

test("rule 4: after writing the labels, rule 1 gives the same result and nothing is written again", () => {
  const agents = [A(3), A(1, { char: "mira" }), A(2, { role: "orchestrator" }), A(4, { char: "mira" }), A(5), A(6), A(7)];
  const first = assignCharacters(agents, RES, OPTS);
  assert.ok(first.write.length > 0);
  const labelled = agents.map((a) => {
    const w = first.write.find((x) => x.address === a.address);
    return w ? Object.assign({}, a, { char: w.char }) : a;
  });
  const second = assignCharacters(labelled, RES, OPTS);
  assert.deepEqual(second.byAgent, first.byAgent);
  assert.deepEqual(second.write, []);
  assert.deepEqual(second.extras, first.extras);
});

test("rule 3: the name of the extra figures comes from the theme (extra_name per language, Spec 01 §5)", () => {
  const agents = [1, 2, 3, 4, 5, 6, 7].map((n) => A(n));
  const de = assignCharacters(agents, RES, Object.assign({}, OPTS, { extraName: "Söldner {n}" }));
  assert.deepEqual(["t5", "t6", "t7"].map((t) => de.extras[t].name), ["Söldner 1", "Söldner 2", "Söldner 3"]);
  const en = assignCharacters(agents, RES, Object.assign({}, OPTS, { extraName: "Mercenary {n} of the camp" }));
  assert.equal(en.extras.t6.name, "Mercenary 2 of the camp");
  const stem = assignCharacters(agents, RES, Object.assign({}, OPTS, { extraName: "Gast" }));
  assert.equal(stem.extras.t5.name, "Gast 1", "a stem without {n} gets the number appended");
  const fn = assignCharacters(agents, RES, Object.assign({}, OPTS, { extraName: (n) => "#" + n }));
  assert.equal(fn.extras.t7.name, "#3");
  assert.equal(assignCharacters(agents, RES, "platzhalter").extras.t6.name, "Agent 1", "default without options");
});

// ---- B1 rework 1: clankshire.char of ended terminals is reserved (Spec 03 §4 rule 2) ------------------------------
// The flow of the review: t1 and t2 were agents (t1 bruno, t2 mira); t1 went back to its shell (ended, clankshire.char
// bruno stays at the terminal). A new agent t5 does not get bruno; t1 starts claude again and gets bruno back by rule
// 1; no label is written again. Only when no other resident is free does the reserved one go out.
test("rule 2: the clankshire.char of an ended terminal is reserved: a new agent gets another resident", () => {
  const opts = Object.assign({}, OPTS, { reserved: { "shared:sp1": ["bruno"] } });
  let r = assignCharacters([A(2, { char: "mira" }), A(5)], RES, opts);
  assert.equal(r.byAgent.t5, "anselm", "bruno is reserved for the ended t1, mira is taken: anselm");
  assert.deepEqual(r.write, [{ address: "t5", char: "anselm" }]);
  // t1 starts claude again in its shell: an agent with clankshire.char bruno again (rule 1), nothing is written.
  r = assignCharacters([A(1, { char: "bruno" }), A(2, { char: "mira" }), A(5, { char: "anselm" })], RES, OPTS);
  assert.deepEqual(r.byAddress, { t1: "bruno", t2: "mira", t5: "anselm" });
  assert.deepEqual(r.write, [], "no label is rewritten");
  // Reserved as a list for every project, or as a function: the same.
  assert.equal(assignCharacters([A(2, { char: "mira" }), A(5)], RES, Object.assign({}, OPTS, { reserved: ["bruno"] })).byAgent.t5, "anselm");
  assert.equal(assignCharacters([A(2, { char: "mira" }), A(5)], RES, Object.assign({}, OPTS, { reserved: () => ["bruno"] })).byAgent.t5, "anselm");
  // Another project's reservation does not count here.
  assert.equal(assignCharacters([A(5)], RES, Object.assign({}, OPTS, { reserved: { "shared:sp2": ["bruno"] } })).byAgent.t5, "bruno");
});

// The flow of the review as the rework prescribes it: t1 and t2 both ended with clankshire.char bruno (two orphan labels),
// t3 works as anselm. A new agent t5 does not get bruno; t2 starts claude again and gets bruno back; no label is
// rewritten. Spec 03 §4 rule 2: when t1 starts as well afterwards, rule 1 holds as written (the lower number keeps
// bruno, t2 becomes unlabelled and gets the next free resident).
test("rule 2: two ended terminals with bruno, a new agent t5 does not get it, t2 starts again and gets it back", () => {
  const P = "shared:sp1";
  let r = assignCharacters([A(3, { char: "anselm" }), A(5)], RES, Object.assign({}, OPTS, { reserved: { [P]: ["bruno", "bruno"] } }));
  assert.notEqual(r.byAgent.t5, "bruno", "bruno is reserved for the ended t1 and t2");
  assert.deepEqual(r.byAddress, { t3: "anselm", t5: "mira" });
  assert.deepEqual(r.write, [{ address: "t5", char: "mira" }], "only the new agent gets a label");
  // t2 starts claude again (an agent with clankshire.char bruno), t1 is still ended with bruno.
  r = assignCharacters([A(2, { char: "bruno" }), A(3, { char: "anselm" }), A(5, { char: "mira" })], RES,
    Object.assign({}, OPTS, { reserved: { [P]: ["bruno"] } }));
  assert.deepEqual(r.byAddress, { t2: "bruno", t3: "anselm", t5: "mira" }, "t2 gets bruno back");
  assert.deepEqual(r.write, [], "no label is rewritten");
  assert.deepEqual(r.extras, {});
  // Another new agent t6 meanwhile: bruno is held by t2, the reservation of t1 changes nothing: till.
  r = assignCharacters([A(2, { char: "bruno" }), A(3, { char: "anselm" }), A(5, { char: "mira" }), A(6)], RES,
    Object.assign({}, OPTS, { reserved: { [P]: ["bruno"] } }));
  assert.equal(r.byAgent.t6, "till");
  assert.deepEqual(r.write, [{ address: "t6", char: "till" }]);
  // Then t1 starts again as well: rule 1 as written (Spec 03 §4) - t1 keeps bruno, t2 gets the next free resident.
  r = assignCharacters([A(1, { char: "bruno" }), A(2, { char: "bruno" }), A(3, { char: "anselm" }), A(5, { char: "mira" })],
    RES, OPTS);
  assert.deepEqual(r.byAddress, { t1: "bruno", t2: "till", t3: "anselm", t5: "mira" });
  assert.deepEqual(r.write, [{ address: "t2", char: "till" }]);
});

test("rule 2: a reserved resident goes out only when no other resident is free; then rule 1 as written", () => {
  const opts = Object.assign({}, OPTS, { reserved: { "shared:sp1": ["bruno"] } });
  // t2 mira; t5 and t6 get anselm and till; the last one (t7) finds only the reserved bruno free (edda is the leader).
  let r = assignCharacters([A(2, { char: "mira" }), A(5), A(6), A(7)], RES, opts);
  assert.deepEqual([r.byAgent.t5, r.byAgent.t6, r.byAgent.t7], ["anselm", "till", "bruno"], "the reserved one last");
  assert.deepEqual(r.write, [{ address: "t5", char: "anselm" }, { address: "t6", char: "till" }, { address: "t7", char: "bruno" }]);
  // t1 comes back with bruno: the lower terminal number keeps it (rule 1), t7 is treated as unlabelled -> extra.
  r = assignCharacters([A(1, { char: "bruno" }), A(2, { char: "mira" }), A(5, { char: "anselm" }), A(6, { char: "till" }),
    A(7, { char: "bruno" })], RES, OPTS);
  assert.equal(r.byAgent.t1, "bruno");
  assert.equal(r.byAgent.t7, "extra-t7");
  assert.deepEqual(r.write, [], "no label is rewritten (the extra figure gets none)");
});

test("rule 2: a reserved leader: the orchestrator takes another free resident first, the leader only as the last one", () => {
  const opts = Object.assign({}, OPTS, { reserved: { "shared:sp1": ["edda"] } });
  let r = assignCharacters([A(3, { role: "orchestrator" })], RES, opts);
  assert.equal(r.byAgent.t3, "bruno", "edda is reserved for the ended orchestrator");
  r = assignCharacters([A(1, { char: "bruno" }), A(2, { char: "mira" }), A(4, { char: "anselm" }), A(5, { char: "till" }),
    A(3, { role: "orchestrator" })], RES, opts);
  assert.equal(r.byAgent.t3, "edda", "no other resident free: the reserved leader");
  // Deterministic: any input order gives the same result.
  const list = [A(2, { char: "mira" }), A(5), A(6), A(7, { role: "orchestrator" }), A(8)];
  const want = assignCharacters(list, RES, opts);
  for (let s = 1; s <= 5; s++) assert.deepEqual(assignCharacters(shuffle(list, s), RES, opts), want);
});
