import { test } from "node:test";
import assert from "node:assert/strict";
import { levelFor, applyEvent, xpForLevel, EMPTY_STATS } from "../../mod/castle/src/pure/stats.js";

test("level formula: level n needs round(100 * n^1.5) points", () => {
  assert.deepEqual([1, 2, 3, 4, 5, 10].map(xpForLevel), [100, 283, 520, 800, 1118, 3162]);
  assert.deepEqual(levelFor(0), { level: 0, into: 0, need: 100 });
  assert.deepEqual(levelFor(99), { level: 0, into: 99, need: 100 });
  assert.deepEqual(levelFor(100), { level: 1, into: 0, need: 183 });
  assert.deepEqual(levelFor(282), { level: 1, into: 182, need: 183 });
  assert.deepEqual(levelFor(283), { level: 2, into: 0, need: 237 });
  assert.deepEqual(levelFor(800), { level: 4, into: 0, need: 318 });
  assert.deepEqual(levelFor(-5), { level: 0, into: 0, need: 100 });
  assert.deepEqual(levelFor(NaN), { level: 0, into: 0, need: 100 });
  for (let x = 0; x < 20000; x += 37) {
    const l = levelFor(x);
    assert.ok(xpForLevel(l.level) <= x && x < xpForLevel(l.level + 1), "level of " + x);
    assert.equal(l.into + xpForLevel(l.level), x);
  }
  const big = levelFor(1e9);
  assert.ok(xpForLevel(big.level) <= 1e9 && 1e9 < xpForLevel(big.level + 1));
});

test("a round: tool changes, stop, work time", () => {
  let s = applyEvent(null, { event: "prompt", ts: 0, act: "plan" });
  s = applyEvent(s, { event: "tool", ts: 1000, tool: "Read", act: "read" });
  s = applyEvent(s, { event: "tool", ts: 2000, tool: "Read", act: "read" });
  s = applyEvent(s, { event: "tool", ts: 3000, tool: "Edit", act: "code" });
  s = applyEvent(s, { event: "tool", ts: 4000, tool: "Read", act: "read" });
  assert.equal(s.xp, 3, "three tool changes");
  assert.equal(s.tools, 3);
  s = applyEvent(s, { event: "stop", ts: 60000, act: "rest" });
  assert.equal(s.xp, 13);
  assert.equal(s.rounds, 1);
  assert.equal(s.workMs, 60000);
  assert.equal(s.round, null);
  assert.equal(s.level, 0);
});

test("at most 20 tool points per round", () => {
  let s = applyEvent(EMPTY_STATS, { type: "prompt", ts: 0 });
  for (let i = 0; i < 30; i++) s = applyEvent(s, { type: "tool", ts: i, tool: i % 2 ? "Read" : "Bash" });
  assert.equal(s.xp, 20);
  assert.equal(s.tools, 30);
  s = applyEvent(s, { type: "stop", ts: 100 });
  s = applyEvent(s, { type: "prompt", ts: 200 });
  s = applyEvent(s, { type: "tool", ts: 201, tool: "Read" });
  assert.equal(s.xp, 31, "a new round counts again");
});

test("5 points per full 10 minutes of work, over all rounds", () => {
  let s = applyEvent(null, { type: "prompt", ts: 0 });
  s = applyEvent(s, { type: "stop", ts: 6 * 60000 });
  assert.equal(s.xp, 10);
  s = applyEvent(s, { type: "prompt", ts: 7 * 60000 });
  s = applyEvent(s, { type: "stop", ts: 12 * 60000 });
  assert.equal(s.workMs, 11 * 60000);
  assert.equal(s.xp, 25, "two rounds + one full 10 minutes");
  s = applyEvent(s, { type: "work", ms: 9 * 60000 });
  assert.equal(s.xp, 30);
  s = applyEvent(s, { type: "wait", ms: 5000 });
  assert.equal(s.waitMs, 5000);
  assert.equal(s.xp, 30);
});

test("level-up is visible in stats.level; input is never changed; unknown events", () => {
  let s = EMPTY_STATS;
  for (let i = 0; i < 10; i++) {
    s = applyEvent(s, { type: "prompt", ts: i * 10 });
    s = applyEvent(s, { type: "stop", ts: i * 10 + 1 });
  }
  assert.equal(s.xp, 100);
  assert.equal(s.level, 1);
  const before = JSON.stringify(s);
  const next = applyEvent(s, { type: "tool", ts: 1, tool: "Bash" });
  assert.equal(JSON.stringify(s), before, "pure");
  assert.notEqual(next, s);
  assert.deepEqual(EMPTY_STATS.round, null);
  assert.equal(EMPTY_STATS.xp, 0);
  const same = applyEvent(s, { type: "session_end", ts: 5 });
  assert.deepEqual(same, s);
  assert.notEqual(same, s);
  assert.deepEqual(applyEvent(s, null), s);
  // A stop without prompt counts the round but adds no work time.
  const lone = applyEvent(null, { type: "stop", ts: 999 });
  assert.equal(lone.rounds, 1);
  assert.equal(lone.workMs, 0);
});
