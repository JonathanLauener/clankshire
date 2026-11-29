// pure/life.js (package E2, Spec 04 §16): the choice of a free figure's next activity.
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  nextIdle, decideAt, weightsFor, possibleAct, rand, ACTS, DECIDE_MIN_MS, DECIDE_MAX_MS, FIRST_MAX_MS, ROUND_STOPS,
  VISIT_MIN_MS, VISIT_MAX_MS,
} from "../../mod/clankshire/src/pure/life.js";

const ENV = { now: 1000000, phase: "day", seed: 7, free: ["bruno", "mira"], stroll: 8, stops: 12 };

/** Decisions one after another, as the system makes them (counter and memory carried on). */
function run(id, env, n, extra) {
  const fig = Object.assign({ id, k: 0, last: [], lastAt: null }, extra || {});
  const out = [];
  let now = env.now;
  for (let i = 0; i < n; i++) {
    const r = nextIdle(fig, Object.assign({}, env, { now }));
    out.push(r);
    fig.k = r.k;
    fig.last = fig.last.concat([r.act]).slice(-6);
    fig.lastAt = now;
    now = r.next;
  }
  return out;
}

test("the same start value gives the same choices", () => {
  const a = run("anselm", ENV, 30).map((r) => [r.act, r.partner, r.point, r.ms, r.next]);
  const b = run("anselm", ENV, 30).map((r) => [r.act, r.partner, r.point, r.ms, r.next]);
  assert.deepEqual(a, b);
  const c = run("anselm", Object.assign({}, ENV, { seed: 8 }), 30).map((r) => [r.act, r.partner, r.point, r.ms, r.next]);
  assert.notDeepEqual(a, c, "another start value, other choices");
  assert.equal(rand(1, "x", 2, "s"), rand(1, "x", 2, "s"));
  for (let i = 0; i < 200; i++) {
    const v = rand(i, "fig", i * 3, "salt");
    assert.ok(v >= 0 && v < 1, String(v));
  }
});

test("at night sleeping wins, by day nobody sleeps", () => {
  const ids = ["edda", "bruno", "mira", "anselm", "till", "freya", "kaja"];
  let sleep = 0, all = 0;
  for (const id of ids) {
    for (const r of run(id, Object.assign({}, ENV, { phase: "night" }), 20)) {
      all++;
      if (r.act === "sleep") sleep++;
    }
  }
  assert.ok(sleep / all > 0.75, `night: ${sleep} of ${all} decisions sleep`);
  for (const id of ids) for (const r of run(id, ENV, 20)) assert.notEqual(r.act, "sleep", id);
  const wn = weightsFor({ id: "till" }, Object.assign({}, ENV, { phase: "night" }));
  const wd = weightsFor({ id: "till" }, ENV);
  assert.ok(wn.sleep > wn.sit + wn.stroll + wn.visit + wn.home, JSON.stringify(wn));
  assert.equal(wd.sleep, 0);
});

test("no visit when no other figure is free", () => {
  for (const free of [[], ["till"], null]) {
    const env = Object.assign({}, ENV, { free });
    assert.equal(weightsFor({ id: "till" }, env).visit, 0);
    assert.equal(possibleAct("visit", { id: "till" }, env), false);
    for (const r of run("till", env, 40)) assert.notEqual(r.act, "visit");
    assert.notEqual(nextIdle({ id: "till" }, Object.assign({}, env, { force: "visit" })).act, "visit");
  }
  const visits = run("till", ENV, 60).filter((r) => r.act === "visit");
  assert.ok(visits.length > 0, "with two free figures somebody gets visited");
  for (const r of visits) assert.ok(["bruno", "mira"].includes(r.partner), r.partner);
  for (const r of visits) assert.ok(r.ms >= VISIT_MIN_MS && r.ms <= VISIT_MAX_MS, String(r.ms));
});

test("the leader walks her round past three distinct places, nobody else does", () => {
  const rounds = run("edda", ENV, 40, { leader: true }).filter((r) => r.act === "round");
  assert.ok(rounds.length >= 3, `rounds of the leader: ${rounds.length}`);
  for (const r of rounds) {
    assert.equal(r.stops.length, ROUND_STOPS);
    assert.equal(new Set(r.stops).size, ROUND_STOPS);
    for (const s of r.stops) assert.ok(Number.isInteger(s) && s >= 0 && s < ENV.stops, String(s));
  }
  for (const id of ["bruno", "mira", "till"]) for (const r of run(id, ENV, 40)) assert.notEqual(r.act, "round", id);
  // fewer than three candidates: no round
  for (const r of run("edda", Object.assign({}, ENV, { stops: 2 }), 40, { leader: true })) assert.notEqual(r.act, "round");
});

test("decisions keep their minimum distance and are staggered", () => {
  for (const id of ["edda", "bruno", "mira", "anselm", "till"]) {
    for (const phase of ["dawn", "day", "dusk", "night"]) {
      for (const r of run(id, Object.assign({}, ENV, { phase }), 25, { leader: id === "edda" })) {
        assert.ok(r.next >= 0, "next");
      }
      let now = ENV.now;
      for (const r of run(id, Object.assign({}, ENV, { phase }), 25)) {
        const gap = r.next - now;
        assert.ok(gap >= DECIDE_MIN_MS, `${id} ${phase}: ${gap} ms`);
        if (r.act === "visit" || r.act === "stroll" || r.act === "round") assert.ok(gap <= DECIDE_MAX_MS, `${gap}`);
        now = r.next;
      }
    }
  }
  // never sooner than DECIDE_MIN_MS after the last decision, whatever the caller asks
  assert.equal(decideAt({ id: "x", lastAt: 5000 }, { now: 6000 }), 5000 + DECIDE_MIN_MS);
  assert.equal(decideAt({ id: "x", lastAt: 5000 }, { now: 99999 }), 99999);
  // the first decisions of five figures fall within FIRST_MAX_MS and not all on one time
  const firsts = ["edda", "bruno", "mira", "anselm", "till"].map((id) => decideAt({ id, lastAt: null }, { now: 0, seed: 1 }));
  for (const t of firsts) assert.ok(t >= 0 && t <= FIRST_MAX_MS, String(t));
  assert.ok(new Set(firsts).size >= 4, JSON.stringify(firsts));
});

test("variety: never the same act three times in a row (sleep at night excepted)", () => {
  for (const id of ["edda", "bruno", "mira", "anselm", "till", "jun", "kofi"]) {
    const acts = run(id, ENV, 40, { leader: id === "edda" }).map((r) => r.act);
    for (let i = 2; i < acts.length; i++) assert.ok(!(acts[i] === acts[i - 1] && acts[i] === acts[i - 2]), `${id}: ${acts.join(",")}`);
    assert.ok(new Set(acts.slice(0, 3)).size >= 2, `${id}: ${acts.slice(0, 3)}`);
    for (const a of acts) assert.ok(ACTS.includes(a), a);
  }
});

test("forced acts and impossible ones", () => {
  assert.equal(nextIdle({ id: "a" }, Object.assign({}, ENV, { force: "sit" })).act, "sit");
  assert.equal(nextIdle({ id: "a" }, Object.assign({}, ENV, { force: "sleep" })).act, "sleep");
  assert.notEqual(nextIdle({ id: "a" }, Object.assign({}, ENV, { force: "round" })).act, "round", "not the leader");
  assert.equal(nextIdle({ id: "a", leader: true }, Object.assign({}, ENV, { force: "round" })).act, "round");
  assert.notEqual(nextIdle({ id: "a" }, Object.assign({}, ENV, { stroll: 0, force: "stroll" })).act, "stroll");
  // nothing possible at all (no weights): home
  const w = weightsFor({ id: "a" }, { phase: "night", free: [], stroll: 0, stops: 0, seed: 1 });
  assert.ok(w.sleep > 0);
  assert.equal(nextIdle({ id: "a", k: 0, last: [] }, { now: 0, phase: "unknown-phase", seed: 1 }).act === "sleep", false);
});
