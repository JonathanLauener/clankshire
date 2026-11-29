import { test } from "node:test";
import assert from "node:assert/strict";
import { levelFor, applyEvent, xpForLevel, EMPTY_STATS, levelsOf, levelUps } from "../../mod/clankshire/src/pure/stats.js";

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

test("E3 levelsOf: the levels of a stats.json, odd entries left out", () => {
  assert.deepEqual(levelsOf(null), {});
  assert.deepEqual(levelsOf({}), {});
  assert.deepEqual(levelsOf({ levels: { mira: { level: 4, xp: 812, into: 12, need: 318 }, bad: { level: "x" }, nil: null } }),
    { mira: { level: 4, xp: 812, into: 12, need: 318 } });
  // the Python side writes the same numbers as levelFor (tests/tools/test_stats.py compares them)
  const l = levelFor(812);
  assert.deepEqual(levelsOf({ levels: { mira: Object.assign({ xp: 812 }, l) } }).mira, { level: 4, xp: 812, into: 12, need: 318 });
});

test("E3 levelUps: only rises, a new character counts from level 0", () => {
  const before = { mira: { level: 3 }, bruno: { level: 2 } };
  assert.deepEqual(levelUps(before, { mira: { level: 4 }, bruno: { level: 2 }, ada: { level: 1 }, zed: { level: 0 } }),
    [{ char: "ada", from: 0, to: 1 }, { char: "mira", from: 3, to: 4 }]);
  assert.deepEqual(levelUps(before, { mira: { level: 2 } }), [], "a fall (cut log) is no level-up");
  assert.deepEqual(levelUps(before, { mira: { level: 6 } }), [{ char: "mira", from: 3, to: 6 }], "a jump is one level-up");
  assert.deepEqual(levelUps(null, {}), []);
});

test("followLevels: silent at the start and on another source, an empty result changes nothing", async () => {
  const { followLevels } = await import("../../mod/clankshire/src/pure/stats.js");
  const local = (b, f) => ({ updated: 1, levels: { bruno: { level: b, xp: 0 }, freya: { level: f, xp: 0 } } });
  let s = followLevels(null, {}, "local");                        // no stats.json yet
  assert.deepEqual([s.adopted, s.levels, s.ups], [false, {}, []]);
  s = followLevels(s, local(3, 2), "local");                      // the first statistics: silently
  assert.deepEqual([s.adopted, s.source, s.ups, s.levels.bruno.level], [true, "local", [], 3]);
  s = followLevels(s, {}, "relay");                               // a relay without statistics: nothing changes
  assert.deepEqual([s.source, s.levels.bruno.level, s.ups], ["local", 3, []]);
  s = followLevels(s, local(3, 2), "local");                      // back: no level-up after the fact
  assert.deepEqual(s.ups, []);
  s = followLevels(s, { updated: 2, levels: { bruno: { level: 5 } } }, "relay");   // another source: silently
  assert.deepEqual([s.source, s.ups, s.levels.bruno.level], ["relay", [], 5]);
  s = followLevels(s, local(3, 2), "local");                      // and back to the local one: silently
  assert.deepEqual([s.source, s.ups], ["local", []]);
  s = followLevels(s, { updated: 3, levels: { bruno: { level: 4 }, freya: { level: 2 } } }, "local");
  assert.deepEqual(s.ups, [{ char: "bruno", from: 3, to: 4 }]);
  s = followLevels(s, null, "local");                             // a failed read
  assert.deepEqual([s.levels.bruno.level, s.ups], [4, []]);
});

test("tagLevel: the level beside the name, only where it belongs", async () => {
  const { tagLevel } = await import("../../mod/clankshire/src/pure/stats.js");
  const world = { settings: { levels: true }, levels: { mira: { level: 4 }, bruno: { level: 0 } } };
  assert.equal(tagLevel({ charId: "mira" }, world), 4);
  assert.equal(tagLevel({ charId: "bruno" }, world), null, "level 0 shows nothing");
  assert.equal(tagLevel({ charId: "freya" }, world), null, "no level");
  assert.equal(tagLevel({ charId: "mira" }, { ...world, settings: { levels: false } }), null, "show levels off");
  assert.equal(tagLevel({ charId: "mira" }, { ...world, settings: {} }), 4, "on by default");
  assert.equal(tagLevel({ charId: "mira" }, { settings: {}, levels: null }), null, "no statistics yet");
  for (const k of ["remote", "test", "isPlayer"]) assert.equal(tagLevel({ charId: "mira", [k]: true }, world), null, k);
  assert.equal(tagLevel({}, world), null, "no character");
  assert.equal(tagLevel(null, world), null);
});
