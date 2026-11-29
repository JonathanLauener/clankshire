import { test } from "node:test";
import assert from "node:assert/strict";
import {
  nextGoal, ACTIVITY_DELAY_MS, MIN_STAY_MS, CHEER_MS, SPEED_WALK, SPEED_TASK,
} from "../../mod/clankshire/src/pure/director.js";
import { spotKey } from "../../mod/clankshire/src/pure/spots.js";
import { testfeld, zelt, THEME, agent } from "./helpers.mjs";

function fig(over) {
  return Object.assign({ id: "mira", charId: "mira", mapId: "testfeld", tile: [9, 5], leg: null, path: [], goal: null }, over || {});
}

function env(now, over) {
  return Object.assign({ now, map: testfeld(), theme: THEME, taken: new Set() }, over || {});
}

// Logic tick every 500 ms. Figures arrive instantly (walking time is not what is tested here).
function simulate(f, agentAt, from, to, over) {
  const log = [];
  for (let t = from; t <= to; t += 500) {
    const a = typeof agentAt === "function" ? agentAt(t) : agentAt;
    const g = nextGoal(f, a, env(t, over));
    f.goal = g;
    log.push({ t, g });
    if (!g.stay && g.at) {
      f.tile = g.at.slice();
      if (g.map) f.mapId = g.map;
    }
  }
  return log;
}

function targets(log) {
  const out = [];
  for (const { t, g } of log) {
    if (g.stay) continue;
    const k = g.map + ":" + g.at;
    if (!out.length || out[out.length - 1].k !== k) out.push({ t, k, place: g.place });
  }
  return out;
}

test("constants", () => {
  assert.equal(ACTIVITY_DELAY_MS, 2500);
  assert.equal(MIN_STAY_MS, 6000);
  assert.equal(CHEER_MS, 3000);
  assert.equal(SPEED_WALK, 3);
  assert.equal(SPEED_TASK, 4.5);
});

test("table: blocked permission / auth / unknown -> needs_you, need, '!' at once", () => {
  for (const kind of ["permission", "auth", null]) {
    const g = nextGoal(fig(), agent({ status: "blocked", kind }), env(1000));
    assert.equal(g.stay, true, String(kind));
    assert.equal(g.at, null);
    assert.equal(g.state, "needs_you");
    assert.equal(g.anim, "need");
    assert.equal(g.bubble, "!");
  }
});

test("table: blocked question -> wonder, '?'", () => {
  const g = nextGoal(fig(), agent({ status: "blocked", kind: "question" }), env(1000));
  assert.deepEqual([g.stay, g.state, g.anim, g.bubble], [true, "needs_you", "wonder", "?"]);
});

test("table: error -> stand still, error, '×'", () => {
  const g = nextGoal(fig(), agent({ status: "error" }), env(1000));
  assert.deepEqual([g.stay, g.state, g.anim, g.bubble], [true, "error", "idle", "×"]);
});

test("table: done -> 3 s cheer, then to the rest place, '✓' until seen", () => {
  const f = fig();
  const done = agent({ status: "done", statusMs: 10000 });
  const cheer = nextGoal(f, done, env(12000));
  assert.deepEqual([cheer.stay, cheer.state, cheer.anim, cheer.bubble], [true, "done", "cheer", "✓"]);
  f.goal = cheer;
  const go = nextGoal(f, done, env(13000));
  assert.equal(go.stay, false);
  assert.equal(go.state, "walking");
  assert.equal(go.anim, "walk");
  assert.equal(go.bubble, "✓");
  assert.equal(go.place, "feuer");
  assert.equal(go.speed, SPEED_WALK);
  f.goal = go;
  f.tile = go.at;
  const there = nextGoal(f, done, env(13500));
  assert.deepEqual([there.state, there.anim, there.bubble, there.face], ["done", "sit", "✓", "up"]);
  f.goal = there;
  const seen = nextGoal(f, agent({ status: "idle", statusMs: 14000 }), env(14000));
  assert.deepEqual([seen.state, seen.anim, seen.bubble], ["rest", "sit", null]);
  assert.deepEqual(seen.at, there.at, "seen: stays at the fire");
  // statusMs missing: the cheer starts at the first sight.
  const g1 = nextGoal(fig(), agent({ status: "done", statusMs: null }), env(50000));
  assert.equal(g1.anim, "cheer");
  const f2 = fig({ goal: g1 });
  assert.equal(nextGoal(f2, agent({ status: "done", statusMs: null }), env(52500)).anim, "cheer");
  assert.equal(nextGoal(f2, agent({ status: "done", statusMs: null }), env(53000)).stay, false);
});

test("table: working with activity -> place of activity_places[T], free spot, work.<kind>, face", () => {
  const f = fig({ tile: [5, 3] });
  const a = agent({ status: "working", activity: "code" });
  const g = nextGoal(f, a, env(0));
  assert.deepEqual([g.state, g.anim, g.place, g.spot, g.kind, g.face, g.speed], ["walking", "walk", "schmiede", 1, "forge", "up", SPEED_TASK]);
  assert.deepEqual(g.at, [4, 2]);
  f.goal = g;
  f.tile = [4, 2];
  const w = nextGoal(f, a, env(500));
  assert.deepEqual([w.state, w.anim, w.face], ["working", "work.forge", "up"]);
  const s = simulate(fig(), agent({ status: "working", activity: "shell" }), 0, 500);
  assert.equal(s[1].g.anim, "work.kisten", "spot.anim wins over work.<kind>");
  for (const [act, kind] of [["read", "table"], ["test", "training"], ["research", "lookout"], ["rest", "campfire"]]) {
    const r = simulate(fig(), agent({ status: "working", activity: act }), 0, 500);
    assert.equal(r[1].g.kind, kind, act);
    assert.equal(r[1].g.state, "working");
    assert.equal(r[1].g.anim, act === "rest" ? "work.campfire" : "work." + kind);
  }
});

test("table: working without activity -> plan", () => {
  const r = simulate(fig(), agent({ status: "working", activity: null }), 0, 500);
  assert.equal(r[0].g.intent, "plan");
  assert.equal(r[1].g.kind, "table");
  assert.equal(r[1].g.anim, "work.table");
});

test("table: idle -> rest place", () => {
  const r = simulate(fig(), agent({ status: "idle" }), 0, 500);
  assert.equal(r[0].g.place, "feuer");
  assert.equal(r[0].g.speed, SPEED_WALK);
  assert.deepEqual([r[1].g.state, r[1].g.anim, r[1].g.bubble], ["rest", "sit", null]);
});

test("table: no agent -> home tile, state home", () => {
  const e = simulate(fig({ id: "edda", charId: "edda" }), null, 0, 500);
  assert.deepEqual(e[0].g.at, [3, 6]);
  assert.deepEqual([e[1].g.state, e[1].g.anim, e[1].g.kind], ["home", "idle", "home"]);
  const m = simulate(fig(), null, 0, 500);
  assert.equal(m[1].g.place, "feuer", "no home: a campfire spot");
  assert.equal(m[1].g.state, "home");
});

test("activity changing every second never moves the figure", () => {
  const acts = ["code", "read", "test", "research", "code", "shell", "read", "delegate"];
  const a = (t) => agent({ status: "working", activity: t < 1000 ? "code" : acts[Math.floor(t / 1000) % acts.length] });
  const log = simulate(fig(), a, 0, 30000);
  const tg = targets(log);
  assert.equal(tg.length, 1, "only the first target: " + JSON.stringify(tg));
  assert.equal(tg[0].place, "schmiede");
});

test("two activities alternating every second never move the figure", () => {
  const a = (t) => agent({ status: "working", activity: Math.floor(t / 1000) % 2 ? "test" : "code" });
  assert.equal(targets(simulate(fig(), a, 0, 30000)).length, 1);
});

test("a new activity counts after 2.5 s", () => {
  const a = (t) => agent({ status: "working", activity: t < 10000 ? "code" : "read" });
  const log = simulate(fig(), a, 0, 15000);
  const tg = targets(log);
  assert.equal(tg.length, 2);
  assert.equal(tg[1].place, "tisch");
  assert.equal(tg[1].t, 12500, "10 s + 2.5 s");
  assert.equal(log.find((x) => x.t === 12000).g.place, "schmiede");
});

test("an arrived figure stays 6 s before it leaves", () => {
  // Arrives at the forge at 0 (seen at 500), new activity from 1000, accepted at 3500, but held until 6500.
  const a = (t) => agent({ status: "working", activity: t < 1000 ? "code" : "read" });
  const log = simulate(fig(), a, 0, 9000);
  const tg = targets(log);
  assert.equal(tg.length, 2);
  assert.equal(tg[1].t, 6500);
  const held = log.find((x) => x.t === 5000).g;
  assert.equal(held.intent, "read", "the activity is accepted ...");
  assert.equal(held.place, "schmiede", "... but the figure stays");
  assert.equal(held.anim, "work.forge");
  assert.equal(held.state, "working");
  // While still walking (not arrived) the 6 s do not apply.
  const f = fig({ tile: [9, 5] });
  f.goal = nextGoal(f, agent({ status: "working", activity: "code" }), env(0));
  f.leg = { from: [0, 0], to: [1, 0], t0: 0, dur: 9999 };
  let g;
  for (let t = 500; t <= 3000; t += 500) {
    g = nextGoal(f, agent({ status: "working", activity: "read" }), env(t));
    f.goal = g;
  }
  assert.equal(g.place, "tisch");
  assert.equal(g.state, "walking");
});

test("blocked interrupts at once, also while walking; afterwards the way continues", () => {
  const f = fig();
  f.goal = nextGoal(f, agent({ status: "working", activity: "code" }), env(0));
  const target = f.goal.at;
  f.leg = { from: [0, 0], to: [10, 0], t0: 0, dur: 5000 };
  const b = nextGoal(f, agent({ status: "blocked", kind: "permission" }), env(500));
  assert.equal(b.stay, true);
  assert.equal(b.state, "needs_you");
  f.goal = b;
  f.leg = null;
  f.tile = [7, 4];
  const back = nextGoal(f, agent({ status: "working", activity: "code" }), env(20000));
  assert.equal(back.stay, false);
  assert.deepEqual(back.at, target, "same spot again, without delay");
  assert.equal(back.state, "walking");
  // error and done interrupt at once as well.
  assert.equal(nextGoal(f, agent({ status: "error" }), env(20500)).stay, true);
  assert.equal(nextGoal(f, agent({ status: "done", statusMs: 20500 }), env(20500)).anim, "cheer");
});

test("full place leads to the waiting place", () => {
  const taken = new Set(["2,2", "4,2"]);
  const r = simulate(fig(), agent({ status: "working", activity: "code" }), 0, 500, { taken });
  const g = r[1].g;
  assert.equal(g.place, "schmiede");
  assert.equal(g.spot, null);
  assert.ok(!taken.has(spotKey(g.at)));
  assert.notDeepEqual(g.at, [2, 2]);
  assert.notDeepEqual(g.at, [4, 2]);
  assert.equal(g.state, "working");
  assert.equal(g.anim, "work.forge");
});

test("waiting figure moves to a spot that becomes free (after the 6 s)", () => {
  let taken = new Set(["2,2", "4,2"]);
  const f = fig();
  const a = agent({ status: "working", activity: "code" });
  const log = [];
  for (let t = 0; t <= 12000; t += 500) {
    if (t === 2000) taken = new Set(["2,2"]);
    const g = nextGoal(f, a, env(t, { taken }));
    f.goal = g;
    log.push({ t, g });
    f.tile = g.at.slice();
  }
  const tg = targets(log);
  assert.equal(tg.length, 2);
  assert.equal(tg[1].t, 6500, "waits the 6 s at the waiting place");
  assert.equal(log[log.length - 1].g.spot, 1);
});

test("missing place kind uses the fallback chain", () => {
  const theme = Object.assign({}, THEME, { activity_places: Object.assign({}, THEME.activity_places, { code: "anvil" }) });
  const r = simulate(fig(), agent({ status: "working", activity: "code" }), 0, 500, { theme });
  assert.equal(r[1].g.kind, "campfire");
  assert.equal(r[1].g.anim, "work.campfire");
  const noFire = testfeld();
  noFire.places = noFire.places.filter((p) => p.kind !== "campfire");
  const h = simulate(fig({ id: "edda", charId: "edda" }), agent({ status: "working", activity: "code" }), 0, 500, { theme, map: noFire });
  assert.deepEqual(h[1].g.at, [3, 6]);
  assert.equal(h[1].g.anim, "work");
  const s = simulate(fig({ tile: [1, 1] }), agent({ status: "working", activity: "code" }), 0, 500, { theme, map: noFire });
  assert.deepEqual(s[1].g.at, [9, 5]);
  assert.equal(s[1].g.kind, "spawn");
  // delegate on a single map without a command place: campfire.
  assert.equal(simulate(fig(), agent({ status: "working", activity: "delegate" }), 0, 0)[0].g.kind, "campfire");
});

test("target in an interior when the project's maps are given", () => {
  const r = simulate(fig(), agent({ status: "working", activity: "delegate" }), 0, 500, { map: [testfeld(), zelt()] });
  assert.equal(r[0].g.map, "testfeld/zelt");
  assert.deepEqual(r[0].g.at, [2, 2]);
  assert.equal(r[1].g.state, "working");
  assert.equal(r[1].g.anim, "work.command");
});

test("taken as Map with owners: own reservation is free, a conflict moves at once", () => {
  const f = fig({ tile: [5, 3] });
  const a = agent({ status: "working", activity: "code" });
  let taken = new Map();
  const g0 = nextGoal(f, a, env(0, { taken }));
  f.goal = g0;
  f.tile = g0.at;
  taken = new Map([[spotKey(g0.at), "mira"]]);
  const g1 = nextGoal(f, a, env(500, { taken }));
  assert.deepEqual(g1.at, g0.at, "own key is not taken");
  f.goal = g1;
  taken = new Map([[spotKey(g0.at), "bruno"]]);
  const g2 = nextGoal(f, a, env(1000, { taken }));
  assert.notDeepEqual(g2.at, g0.at, "someone else holds the tile: leave at once despite the 6 s");
  assert.equal(g2.place, "schmiede");
});

test("Set-based taken containing the own target does not make the figure wander", () => {
  const f = fig();
  const a = agent({ status: "working", activity: "code" });
  const log = [];
  for (let t = 0; t <= 5000; t += 500) {
    const taken = f.goal && f.goal.target ? new Set([spotKey(f.goal.target.at)]) : new Set();
    const g = nextGoal(f, a, env(t, { taken }));
    f.goal = g;
    f.tile = g.at;
    log.push({ t, g });
  }
  assert.equal(targets(log).length, 1);
});

test("several figures share a place without double booking", () => {
  const figs = ["a", "b", "c"].map((id, i) => fig({ id, charId: id, tile: [6 + i, 6] }));
  const a = agent({ status: "working", activity: "code" });
  for (let t = 0; t <= 1000; t += 500) {
    for (const f of figs) {
      const taken = new Map();
      for (const o of figs) if (o !== f && o.goal && o.goal.at) taken.set(spotKey(o.goal.at), o.id);
      f.goal = nextGoal(f, a, env(t, { taken }));
      f.tile = f.goal.at;
    }
  }
  const tiles = figs.map((f) => spotKey(f.goal.at));
  assert.equal(new Set(tiles).size, 3);
  assert.equal(figs.filter((f) => f.goal.spot != null).length, 2, "two spots, the third waits");
});

test("env overrides the inertia constants", () => {
  const a = (t) => agent({ status: "working", activity: t < 1000 ? "code" : "read" });
  const tg = targets(simulate(fig(), a, 0, 2000, { activityDelay: 0, minStay: 0 }));
  assert.equal(tg.length, 2);
  assert.equal(tg[1].t, 1000);
  const slow = targets(simulate(fig(), a, 0, 9000, { activityDelay: 5000 }));
  assert.equal(slow[1].t, 6500, "accepted at 6 s, then held until 6.5 s");
  const cheer = nextGoal(fig(), agent({ status: "done", statusMs: 0 }), env(1000, { cheerMs: 500 }));
  assert.equal(cheer.stay, false);
  const speed = nextGoal(fig(), agent({ status: "working", activity: "code" }), env(0, { speedTask: 9 }));
  assert.equal(speed.speed, 9);
});

test("a change of the agent acts at once (new agent, agent gone)", () => {
  const f = fig({ id: "edda", charId: "edda" });
  const log = simulate(f, (t) => {
    if (t < 2000) return agent({ address: "t1", status: "working", activity: "code" });
    if (t < 4000) return agent({ address: "t2", status: "working", activity: "read" });
    if (t < 6000) return null;
    return agent({ address: "t3", status: "idle" });
  }, 0, 7000);
  const tg = targets(log);
  assert.deepEqual(tg.map((x) => [x.t, x.place]), [[0, "schmiede"], [2000, "tisch"], [4000, null], [6000, "feuer"]]);
  assert.equal(tg[2].k, "testfeld:3,6", "home of edda");
  assert.equal(log.find((x) => x.t === 6500).g.state, "rest");
});

test("the same agent going away and back is not affected by the inertia of another agent", () => {
  const f = fig();
  const a = agent({ address: "t1", status: "working", activity: "code" });
  f.goal = nextGoal(f, a, env(0));
  assert.equal(f.goal.agent, "t1");
  assert.equal(f.goal.intent, "code");
  const none = nextGoal(f, null, env(500));
  assert.equal(none.agent, null);
  assert.equal(none.intent, "home");
});

test("activity rest while working: work slot at the rest place; idle there: sit", () => {
  const f = fig();
  const log = simulate(f, (t) => agent({ status: t < 3000 ? "working" : "idle", activity: t < 3000 ? "rest" : null }), 0, 8000);
  assert.equal(log.find((x) => x.t === 1000).g.anim, "work.campfire");
  assert.equal(log.find((x) => x.t === 1000).g.state, "working");
  assert.equal(log.find((x) => x.t === 5500).g.anim, "sit", "idle accepted after 2.5 s, same place");
  assert.equal(log.find((x) => x.t === 5500).g.state, "rest");
  assert.equal(targets(log).length, 1);
  // done at the same place: state done, not working.
  const d = nextGoal(f, agent({ status: "done", statusMs: 0 }), env(9000));
  assert.equal(d.state, "done");
  assert.equal(d.anim, "sit");
});

test("same input, same goal", () => {
  const f1 = fig(), f2 = fig();
  const a = agent({ status: "working", activity: "test" });
  assert.deepEqual(nextGoal(f1, a, env(0)), nextGoal(f2, a, env(0)));
});
