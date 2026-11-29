// model.js endedTerminals (B1 rework 1): the terminals the rule "beendet" takes out keep their clankshire.char reserved
// (Spec 03 §2, §4 rule 2). Built on the real dump spike/s3/dumps/exited-to-shell.json.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import * as M from "../../mod/clankshire/src/pure/model.js";

const d = JSON.parse(readFileSync(new URL("../../spike/s3/dumps/exited-to-shell.json", import.meta.url), "utf8"));

function withChar(patch, char = "bruno") {
  return d.terminals.map((t) => (t.address !== d.subject ? t
    : Object.assign({}, t, { labels: Object.assign({}, t.labels, { "clankshire.char": char }) }, patch || {})));
}

test("endedTerminals: a terminal back at its shell with clankshire.char is listed with its project and character", () => {
  assert.equal(typeof M.endedTerminals, "function", "model.js exports endedTerminals");
  const out = M.endedTerminals({ terminals: withChar(), spaces: d.spaces, client: null, now: d.captured_ms });
  const sp = d.terminals.find((t) => t.address === d.subject).labels["herdr.space"];
  assert.deepEqual(out, [{ address: d.subject, project: "local:" + sp, char: "bruno" }]);
  assert.deepEqual(M.normalizeAgents({ terminals: withChar(), spaces: d.spaces, client: null, now: d.captured_ms }), [],
    "and it is no agent");
});

test("endedTerminals: agents, young terminals, terminals without clankshire.char or space, dead ones are not listed", () => {
  const run = (terminals) => M.endedTerminals({ terminals, spaces: d.spaces, client: null, now: d.captured_ms });
  assert.deepEqual(run(d.terminals), [], "without clankshire.char: a plain shell");
  assert.deepEqual(run(withChar({ turn: 0, created_ms: d.captured_ms - 5000 })), [], "young: still an agent (rule beendet)");
  assert.deepEqual(run(withChar({ foreground: { name: "claude" } })), [], "claude again in the shell: an agent");
  assert.deepEqual(run(withChar({ status: "working" })), [], "with a status: an agent");
  assert.deepEqual(run(withChar({ state: "exited" })), [], "not running");
  const noSpace = withChar().map((t) => (t.address !== d.subject ? t
    : Object.assign({}, t, { labels: Object.assign({}, t.labels, { "herdr.space": "" }) })));
  assert.deepEqual(run(noSpace), [], "without herdr.space");
  assert.deepEqual(M.endedTerminals(null), []);
});
