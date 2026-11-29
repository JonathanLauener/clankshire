// F1 review fixes: the answer guard (Spec 05 §5, plan/facts/F0.md 2b) and the shared storage of world.json.
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  promptRegion, promptHash, blockedOf, turnOf, samePrompt, answerKey, guardDecision, canon, sharedPart, mergeShared,
  reconcileShared, changedShared,
} from "../../mod/clankshire/src/pure/presence.js";

const BOX = "─".repeat(40);
const screen = (footer, cmd = "touch f0l-answer-50.txt") => [
  "● Creating empty file", "", BOX, " Bash command", ` ${cmd}`, " Do you want to proceed?", " ❯ 1. Yes", "   2. No",
  "", " Esc to cancel · Tab to amend", footer,
].join("\n");

test("promptRegion: from the last box line to 'Esc to cancel'; a blinking footer below stays outside", () => {
  const a = screen("  ✻ thinking", "npm test");
  const b = screen("  · thinking", "npm test");
  assert.ok(promptRegion(a).startsWith(BOX));
  assert.ok(promptRegion(a).endsWith("Esc to cancel · Tab to amend"));
  assert.equal(promptHash(a), promptHash(b));
  assert.match(promptHash(a), /^[0-9a-f]{16}$/);
  assert.notEqual(promptHash(a), promptHash(screen("", "rm x")));
});

test("promptRegion: the blinking dot above the box does not change the hash (F0 2b)", () => {
  const a = screen("").replace("● Creating", "  Creating");
  assert.equal(promptHash(a), promptHash(screen("")));
});

test("promptRegion: Codex writes 'esc to cancel'; no dialog -> none", () => {
  assert.notEqual(promptHash(`${BOX}\n Run ls?\n esc to cancel`), "none");
  assert.equal(promptHash("just output\n$ "), "none");
  assert.equal(promptRegion(null), null);
});

test("blockedOf/turnOf: hc get --json (status as the report object, plan/facts/V1.md)", () => {
  const g = JSON.stringify({ address: "t7", status: { kind: "permission", msg: "approve Bash: touch x", state: "blocked" },
    turn: 3, cols: 120, rows: 35 });
  assert.equal(blockedOf(g), true);
  assert.equal(turnOf(g), 3);
  assert.equal(blockedOf(JSON.stringify({ status: { state: "working" } })), false);
  assert.equal(blockedOf(JSON.stringify({ status: "blocked" })), true);
  assert.equal(blockedOf(JSON.stringify({ terminal: { status: { state: "done" }, turn: 9 } })), false);
  assert.equal(turnOf(JSON.stringify({ terminal: { turn: 9 } })), 9);
  assert.equal(blockedOf("not json"), null);
  assert.equal(blockedOf(JSON.stringify({ other: 1 })), null);
  assert.equal(blockedOf(""), null);
  assert.equal(turnOf(JSON.stringify({ turn: "3" })), null);
});

test("samePrompt: turn and hash; 'none' counts only with equal known turns; no record is not the same", () => {
  assert.equal(samePrompt({ hash: "aa", turn: 4 }, { hash: "aa", turn: 4 }), true);
  assert.equal(samePrompt({ hash: "aa", turn: 4 }, { hash: "bb", turn: 4 }), false);
  assert.equal(samePrompt({ hash: "aa", turn: 4 }, { hash: "aa", turn: 6 }), false, "identical prompt asked again");
  assert.equal(samePrompt({ hash: "aa", turn: null }, { hash: "aa", turn: 6 }), true);
  assert.equal(samePrompt({ hash: "none", turn: 4 }, { hash: "aa", turn: 4 }), true, "read before the box was drawn");
  assert.equal(samePrompt({ hash: "none", turn: null }, { hash: "aa", turn: 4 }), false);
  assert.equal(samePrompt({ hash: "none", turn: null }, { hash: "none", turn: null }), false);
  assert.equal(samePrompt(null, { hash: "aa", turn: 4 }), false);
});

test("guardDecision: only blocked and the seen prompt let the key out (Spec 05 §5)", () => {
  const seen = { hash: "aa", turn: 4 };
  assert.equal(guardDecision({ blocked: true, hash: "aa", turn: 4 }, seen), null);
  assert.equal(guardDecision({ blocked: false, hash: "aa", turn: 4 }, seen), "answered");
  assert.equal(guardDecision({ blocked: null, hash: "aa", turn: 4 }, seen), "unknown");
  assert.equal(guardDecision({ blocked: true, hash: "bb", turn: 5 }, seen), "new_prompt");
  assert.equal(guardDecision({ blocked: true, hash: "aa", turn: 4 }, null), "new_prompt");
});

test("answerKey: one key per prompt occurrence, never a bare 'none'; fits the relay's HASH_RE", () => {
  assert.equal(answerKey(4, "0123abcd"), "4-0123abcd");
  assert.notEqual(answerKey(4, "0123abcd"), answerKey(6, "0123abcd"));
  assert.equal(answerKey(4, "none"), "4-none");
  assert.equal(answerKey(null, "0123abcd"), "x-0123abcd");
  assert.equal(answerKey(null, "none"), null);
  assert.equal(answerKey(undefined, ""), null);
  for (const k of [answerKey(4, "fake-4"), answerKey(12, "0123abcd")]) assert.match(k, /^[A-Za-z0-9_-]{1,128}$/);
});

test("canon: key order does not matter", () => {
  assert.equal(canon({ b: 1, a: [1, { d: 2, c: 3 }] }), canon({ a: [1, { c: 3, d: 2 }], b: 1 }));
  assert.notEqual(canon({ a: 1 }), canon({ a: 2 }));
});

test("sharedPart/mergeShared: only shared projects travel; local ones and other fields stay", () => {
  const local = { format: 1, default_theme: "lager", projects: { "shared:sp1": { map: "a" }, "local:x": { map: "b" } } };
  assert.deepEqual(sharedPart(local), { format: 1, projects: { "shared:sp1": { map: "a" } } });
  const m = mergeShared(local, { projects: { "shared:sp2": { map: "c" }, "local:y": { map: "evil" } } });
  assert.deepEqual(m.projects, { "local:x": { map: "b" }, "shared:sp2": { map: "c" } });
  assert.equal(m.default_theme, "lager");
});

test("reconcileShared: a shared entry saved without a session survives the welcome and is pushed", () => {
  // start menu on a fresh relay: shared:sp3 chosen before the connection existed
  const local = { format: 1, projects: { "shared:sp3": { theme: "buero", map: "buero" }, "local:x": {} } };
  const r = reconcileShared(local, { format: 1, projects: {} }, new Set(["shared:sp3"]), true);
  assert.deepEqual(r.world.projects, { "local:x": {}, "shared:sp3": { theme: "buero", map: "buero" } });
  assert.deepEqual(r.push, { format: 1, projects: { "shared:sp3": { theme: "buero", map: "buero" } } });
  // not dirty but unknown to the relay (a fresh relay, an app restart): kept and pushed as well
  const r2 = reconcileShared(local, { projects: {} }, new Set(), true);
  assert.ok(r2.world.projects["shared:sp3"]);
  assert.ok(r2.push);
});

test("reconcileShared: after the welcome a missing clean entry is another player's deletion, not pushed back", () => {
  const local = { projects: { "shared:sp9": { map: "x" }, "local:a": {} } };
  const r = reconcileShared(local, { projects: {} }, new Set(), false);
  assert.deepEqual(r.world.projects, { "local:a": {} });
  assert.equal(r.push, null);
});

test("reconcileShared: the relay wins for clean entries, local edits win while dirty; equal -> no push", () => {
  const local = { projects: { "shared:sp1": { map: "old" }, "shared:sp2": { map: "mine" } } };
  const remote = { projects: { "shared:sp1": { map: "theirs" }, "shared:sp2": { map: "relay" } } };
  const r = reconcileShared(local, remote, new Set(["shared:sp2"]));
  assert.deepEqual(r.world.projects, { "shared:sp1": { map: "theirs" }, "shared:sp2": { map: "mine" } });
  assert.deepEqual(r.push.projects, { "shared:sp1": { map: "theirs" }, "shared:sp2": { map: "mine" } });
  const same = reconcileShared(remote, remote, new Set());
  assert.equal(same.push, null);
  // a shared entry deleted here while offline stays deleted
  const del = reconcileShared({ projects: {} }, { projects: { "shared:sp1": { map: "x" } } }, new Set(["shared:sp1"]));
  assert.deepEqual(del.world.projects, {});
  assert.deepEqual(del.push.projects, {});
});

test("changedShared: the shared keys whose value changed", () => {
  const a = { projects: { "shared:sp1": { map: "a", theme: "t" }, "local:x": { map: 1 } } };
  const b = { projects: { "shared:sp1": { theme: "t", map: "a" }, "shared:sp2": {}, "local:x": { map: 2 } } };
  assert.deepEqual(changedShared(a, b), ["shared:sp2"]);
  assert.deepEqual(changedShared(b, { projects: {} }), ["shared:sp1", "shared:sp2"]);
});
