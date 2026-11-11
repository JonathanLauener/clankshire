// Walking logic outside the app (G2 rework of A4, review of a4r): player.js and input.js unchanged, driven with a
// fake clock on an open field, keys through input.keyDown/keyUp like on_key_down/on_key_up, the end of a leg as a
// job in a fake scheduler, the logic tick every 500 ms. The e2e tests in test_walk*.py measure the same rules with
// real keys; this file pins the exact decisions (which tile, which direction, which speed) for timings that real
// keys hit only by chance. Run: node --test tests/e2e/walk_logic.test.mjs (also run by test_walk_logic.py inside
// `python3 tools/e2e.py walk`).
// The A4/G2 tests run in the movement mode grid (makeSim's default here); the tests at the end cover the modes of
// the second G2 user test (free, corner, snap): mashing all four keys (every press acts at once, no queue, never a
// blocked tile, continuous but for snap's jumps), diagonals, sliding, corner correction, settling, a mode change.
import { test } from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";

// The app's modules "herdr" and "gpui-kit" do not exist in node: small stand-ins (nothing here draws or execs).
const STUBS = {
  herdr: [
    'export const exec = async () => ({ code: 0, stdout: "{}", stderr: "" });',
    'export const readTextFile = async () => "";',
    "export const run = () => {};",
    "export const focused = () => null;",
    'export const openOverlay = () => "ov";',
    "export const closeOverlay = () => {};",
    "export const window = () => ({ active: true });",
    'export const appHome = () => "/nonexistent";',
  ].join("\n"),
  "gpui-kit": "export const div = () => ({}); export const image = () => ({});",
};
registerHooks({
  resolve(spec, ctx, next) {
    if (Object.prototype.hasOwnProperty.call(STUBS, spec)) {
      return { url: "data:text/javascript," + encodeURIComponent(STUBS[spec]), shortCircuit: true };
    }
    return next(spec, ctx);
  },
});

const SRC = new URL("../../mod/castle/src/", import.meta.url).href;
const { createWorld, placePlayer, posOf } = await import(SRC + "state.js");
const { makeGrid } = await import(SRC + "pure/grid.js");
const { createInput } = await import(SRC + "input.js");
const { createPlayer, WALK_TPS, RUN_TPS } = await import(SRC + "player.js");
const { legDir, tileCenter } = await import(SRC + "pure/motion.js");
const { figureFrame, animates, trackMotion, nudgeEnd } = await import(SRC + "ui/figure.js");
const { createCamera } = await import(SRC + "camera.js");

const TILE = 16;
const AXIS = { right: [0, 1], left: [0, -1], down: [1, 1], up: [1, -1] };   // [axis, sign]
const OPP = { up: "down", down: "up", left: "right", right: "left" };
const KEYDIR = { d: "right", a: "left", s: "down", w: "up" };
const EPS = 1e-6;

/** A world of size [w, h] with a wall round the edge, the player on `start`; keys at planned times. */
function makeSim({ size = [40, 20], start = [10, 10], settings = {}, rows: given = null } = {}) {
  let NOW = 1_000_000;
  const realNow = Date.now;
  Date.now = () => NOW;
  if (given) size = [given[0].length, given.length];
  const [W, H] = size;
  const rows = given || Array.from({ length: H }, (_, y) =>
    Array.from({ length: W }, (_, x) => (x === 0 || y === 0 || x === W - 1 || y === H - 1 ? "#" : ".")).join(""));
  const world = createWorld();
  const map = { id: "m", tile: TILE, size, collision: rows, places: [] };
  map.grid = makeGrid(rows);
  world.maps.m = map;
  world.mapId = "m";
  world.map = map;
  world.settings = Object.assign({ movement: "grid" }, settings);    // the grid rules unless a test says otherwise
  const jobs = new Map();
  let seq = 0;
  const engine = {
    sched: { at(k, t, fn) { jobs.set(k, { t, fn }); }, cancel(k) { jobs.delete(k); } },
    emit() {}, key() { return false; }, panelFocus() { return null; }, openPanel() {}, closePanel() {},
    after(ms, fn) {
      const k = `after${++seq}`;
      jobs.set(k, { t: NOW + ms, fn });
      return { cancel() { jobs.delete(k); } };
    },
  };
  const errors = [];
  const view = { world, engine, portals: null, assets: null, settle() {}, error(w, e) { errors.push(`${w}: ${e}`); } };
  view.input = createInput(view);
  view.player = createPlayer(view);
  placePlayer(world, start, "down", "m");
  view.player.reset();
  const cx = { timer: { every() { return { cancel() {} }; }, after() { return { cancel() {} }; } }, spawn() {}, notify() {} };
  let tick = NOW + 500;
  const T0 = NOW;
  let shift = false;
  const presses = [];

  /** Runs every job and logic tick due by t (earliest first), then sets the clock to t. */
  function runUntil(t) {
    for (;;) {
      let best = null;
      for (const [k, j] of jobs) if (j.t <= t && (!best || j.t < best[1].t)) best = [k, j];
      if (tick <= t && (!best || tick <= best[1].t)) {
        NOW = Math.max(NOW, tick);
        tick += 500;
        view.player.tick(NOW);
        continue;
      }
      if (!best) break;
      jobs.delete(best[0]);
      NOW = Math.max(NOW, best[1].t);
      best[1].fn(NOW);
    }
    NOW = Math.max(NOW, t);
  }

  return {
    world, view, errors, T0, presses, start,
    free: (t) => map.grid.free(t[0], t[1]),
    get now() { return NOW - T0; },
    /** events [ms, kind, key, late?]: kind "P" press, "p" release (key "shift" = the modifier). late: the
     *  scheduler is that many ms behind (a job due in the last `late` ms has not run when the key comes). */
    play(events) {
      for (const [at, kind, key, late] of events.slice().sort((a, b) => a[0] - b[0])) {
        runUntil(T0 + at - (late || 0));
        NOW = T0 + at;
        if (key === "shift") {
          shift = kind === "P";
          view.input.modifiers({ modifiers: { shift } }, cx);
          continue;
        }
        const e = { key, keystroke: key, modifiers: { shift }, is_held: false };
        if (kind === "P") {
          presses.push({ t: NOW - T0, dir: KEYDIR[key] });
          view.input.keyDown(e, cx, "key");
        } else {
          view.input.keyUp(e, cx, "key");
        }
      }
    },
    settle(ms = 8000) { runUntil(NOW + ms); },
    tile() { return world.player.tile; },
    pos(t) { return posOf(world.player, T0 + t); },
    /** The legs so far, times relative to the start. */
    legs() {
      return view.player.trace.filter((x) => x.leg).map((x) => ({
        id: x.leg.id, why: x.why, t0: x.leg.t0 - T0, dur: x.leg.dur, from: x.leg.from, to: x.leg.to,
        tile: x.leg.tile, speed: x.leg.speed, dir: legDir(x.leg), glide: x.leg.glide || null,
        kind: x.leg.free ? x.leg.free.kind : x.leg.glide ? "glide" : "walk", cut: x.leg.cut == null ? null : x.leg.cut - T0,
        via: x.leg.via || null,
      }));
    },
    /** Jumps (snap) and teleports, times relative to the start. */
    jumps() {
      return view.player.trace.filter((x) => x.jump).map((x) => ({ t0: x.jump.t0 - T0, at: x.jump.at, from: x.jump.from, why: x.why }));
    },
    /** What every press did (player.presses), times relative to the start. */
    pressLog() {
      return view.player.presses.map((x) => Object.assign({}, x, { t: x.t - T0 }));
    },
    grid: map.grid,
    restore() { Date.now = realNow; },
  };
}

/** Taps of the keys in `seq`, one every `period` ms, each held `press` ms. */
function taps(seq, period, press, at = 0) {
  const ev = [];
  [...seq].forEach((k, i) => ev.push([at + i * period, "P", k], [at + i * period + press, "p", k]));
  return ev;
}

/** Runs a scenario and always gives the clock back. */
function sim(opts, fn) {
  const s = makeSim(opts);
  try {
    return fn(s);
  } finally {
    s.restore();
  }
}

// ---- trajectory helpers (positions in drawing pixels, tile indices as in player.js) ---------------------------
const idx = (p, axis) => (p[axis] - (axis === 0 ? Math.floor(TILE / 2) : TILE - 1)) / TILE;

function posIn(leg, t) {
  if (leg.cut != null) t = Math.min(t, leg.cut);           // the leg ended early there (the figure stood)
  const k = leg.dur <= 0 ? 1 : Math.max(0, Math.min(1, (t - leg.t0) / leg.dur));
  return [leg.from[0] + (leg.to[0] - leg.from[0]) * k, leg.from[1] + (leg.to[1] - leg.from[1]) * k];
}

/** The leg that ran at t (started before t, not over yet), or null. */
function runningAt(L, t) {
  const before = L.filter((l) => l.t0 < t);
  const l = before[before.length - 1];
  return l && l.t0 + l.dur > t ? l : null;
}

/** When the figure, moving in dir, reaches tile index `at` along that axis after time t (null: never). */
function reachTime(L, t, dir, at) {
  const [axis, s] = AXIS[dir];
  for (let i = 0; i < L.length; i++) {
    const l = L[i];
    const end = Math.min(l.t0 + l.dur, i + 1 < L.length ? L[i + 1].t0 : Infinity);
    if (end < t || l.dir !== dir) continue;
    const a = idx(posIn(l, Math.max(t, l.t0)), axis), b = idx(posIn(l, end), axis);
    if ((a - at) * s >= -EPS) return Math.max(t, l.t0);
    if ((b - at) * s >= -EPS) return l.t0 + ((at - idx(l.from, axis)) / (idx(l.to, axis) - idx(l.from, axis))) * l.dur;
  }
  return null;
}

/** The effect of every press (Spec 02 §6 "Zuletzt gedrückte Richtung gewinnt"; G2 goal 2 "kein Druck geht so
 *  verloren, dass die Figur gar nicht reagiert"): from rest and the way back a leg in its direction starts with the
 *  press; the same way again: the figure walks on past the next anchor; a right angle: the leg is cut at the next
 *  anchor and a leg in the new direction starts there. A press is "superseded" when a newer press came before its
 *  anchor (then the newer one decides). -> [{ kind, ok, superseded, why }] */
function pressEffects(L, presses, free = () => true, start = null) {
  const step = (t, dir, n = 1) => {
    const [axis, sg] = AXIS[dir];
    const r = [t[0], t[1]];
    r[axis] += sg * n;
    return r;
  };
  return presses.map((p, i) => {
    const t2 = i + 1 < presses.length ? presses[i + 1].t : Infinity;
    // Legs of the press start at its time with why "press"; a leg end job that ran in the same moment before the
    // key started its leg before the press.
    const byPress = L.filter((l) => Math.abs(l.t0 - p.t) < EPS && l.why === "press");
    const earlier = L.filter((l) => l.t0 < p.t - EPS || (Math.abs(l.t0 - p.t) < EPS && l.why !== "press"));
    const last = earlier[earlier.length - 1];
    const before = last && last.t0 + last.dur > p.t + EPS ? last : null;
    const after = byPress.length ? byPress[byPress.length - 1] : before;
    if (!before || p.dir === OPP[before.dir]) {
      // From rest a wall in front only turns the figure.
      const at = last ? last.tile : start;
      if (!before && at && !free(step(at, p.dir))) {
        return { kind: "start", ok: !byPress.length, superseded: false, why: "walked into a wall" };
      }
      const ok = !!after && Math.abs(after.t0 - p.t) < EPS && after.dir === p.dir;
      return { kind: before ? "back" : "start", ok, superseded: false, why: ok ? "" : `no leg ${p.dir} at the press` };
    }
    const c = before.dir;
    const [axis, s] = AXIS[c];
    const i0 = idx(posIn(before, p.t), axis);
    const ahead = s > 0 ? Math.floor(i0 + EPS) + 1 : Math.ceil(i0 - EPS) - 1;     // next anchor strictly ahead
    const line = (k) => {                                                            // tile k on the walking axis
      const r = [before.tile[0], before.tile[1]];
      r[axis] = k;
      return r;
    };
    if (p.dir === c) {
      // At the end of the run (a wall one beyond the anchor ahead) there is nothing to walk on to.
      if (!free(line(ahead)) || !free(step(line(ahead), c))) return { kind: "on", ok: true, superseded: false, why: "" };
      const tA = reachTime(L, p.t, c, ahead);
      if (tA !== null && t2 <= tA + 0.5) return { kind: "on", ok: true, superseded: true, why: "" };
      if (tA === null) return { kind: "on", ok: t2 < Infinity, superseded: t2 < Infinity, why: "never reached the anchor" };
      const l = runningAt(L, tA + 0.5) || L.find((x) => Math.abs(x.t0 - tA) < 0.5);
      const ok = !!l && l.dir === c;
      return { kind: "on", ok, superseded: false, why: ok ? "" : `stopped at anchor ${ahead}` };
    }
    // A right angle: cut at the next anchor (on an anchor at the start of a leg: that one or, for the first tile
    // of a run, the one ahead), then a leg in the new direction. The decision at the anchor is made when the end
    // job runs: a newer press before that (also one that beat a late job) supersedes this one.
    const next = s > 0 ? Math.ceil(i0 - EPS) : Math.floor(i0 + EPS);
    const cut = !!after && after.dir === c && (after.tile[axis] === next || after.tile[axis] === ahead);
    const tA = after ? after.t0 + after.dur : p.t;
    const decided = L.find((l) => l.t0 >= tA - 0.5 && l.t0 <= tA + 5);              // the sim's jobs run late <= 3 ms
    if (t2 <= tA + 0.5 || (decided && Math.abs(decided.t0 - t2) < EPS && decided.why === "press")) {
      return { kind: "turn", ok: true, superseded: true, why: "" };
    }
    const turn = L.find((l) => l.t0 >= tA - 0.5 && l.t0 <= tA + 0.5 && l.dir === p.dir);
    const blocked = !!after && !free(step(after.tile, p.dir));                     // a wall there: it only turns
    const ok = cut && (!!turn || blocked);
    return { kind: "turn", ok, superseded: false, why: ok ? "" : `cut ${cut}, turn leg ${!!turn} at ${tA.toFixed(1)}` };
  });
}

/** No jump: every leg starts where the figure was; every leg ends on an anchor. */
function assertContinuous(L) {
  for (let i = 1; i < L.length; i++) {
    const p = posIn(L[i - 1], L[i].t0);
    assert.ok(Math.abs(p[0] - L[i].from[0]) < 1e-6 && Math.abs(p[1] - L[i].from[1]) < 1e-6,
      `jump between leg ${L[i - 1].id} and ${L[i].id}: ${p} -> ${L[i].from}`);
  }
  for (const l of L) assert.deepEqual(l.to, tileCenter(TILE, l.tile), `leg ${l.id} does not end on an anchor`);
}

function assertEffects(s, label) {
  const L = s.legs(), presses = s.presses;
  const eff = pressEffects(L, presses, s.free, s.start);
  eff.forEach((x, i) => assert.ok(x.ok, `${label}: press ${i} (${presses[i].dir} at ${presses[i].t} ms, ${x.kind}): ${x.why}\n` +
    L.map((l) => `  leg ${l.id} ${l.why} ${l.t0.toFixed(1)} ${l.dir} -> ${l.tile} ${l.speed}`).join("\n")));
  assert.ok(!eff[eff.length - 1].superseded, `${label}: the last press is never superseded`);
  return eff;
}

/** A small seeded random generator (mulberry32). */
function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ---- finding 1: the newest press wins over a remembered right angle --------------------------------------------
test("a press in the walking direction replaces a pending right angle (d held, s tapped, d tapped)", () => {
  sim({}, (s) => {
    s.play([[0, "P", "d"], [300, "p", "d"], [320, "P", "s"], [350, "p", "s"], [380, "P", "d"], [420, "p", "d"]]);
    s.settle();
    const L = s.legs();
    assert.deepEqual(s.tile(), [13, 10]);                  // on to one tile beyond the anchor ahead of the last d
    assert.ok(!L.some((l) => l.dir === "down"), "the older s was walked");
    assert.equal(s.view.player.pending, null);
    assertEffects(s, "d s d");
    assertContinuous(L);
  });
  // Control: without the last d the s is walked at the next anchor.
  sim({}, (s) => {
    s.play([[0, "P", "d"], [300, "p", "d"], [320, "P", "s"], [350, "p", "s"]]);
    s.settle();
    assert.deepEqual(s.tile(), [12, 11]);
  });
});

test("d s d at 12/s ends to the right, d s at 12/s turns down", () => {
  sim({}, (s) => {
    s.play(taps("dsd", 83, 40));
    s.settle();
    assert.deepEqual(s.tile(), [12, 10]);
    assert.ok(!s.legs().some((l) => l.dir === "down"));
    assertEffects(s, "dsd 12/s");
  });
  sim({}, (s) => {
    s.play(taps("ds", 83, 40));
    s.settle();
    assert.deepEqual(s.tile(), [11, 11]);
  });
});

test("zigzag and mixed taps: every press acts at its anchor unless a newer press came first", () => {
  const seqs = ["dsdsdsds", "dadadada", "dsdwdsdw", "dsasdsas", "ddssddss", "dwdwdwdw"];
  const counts = [];
  for (const seq of seqs) {
    for (const rate of [4, 6, 8, 10, 12]) {
      for (const press of [40, 60]) {
        sim({}, (s) => {
          s.play(taps(seq, 1000 / rate, press));
          s.settle();
          const L = s.legs();
          const eff = assertEffects(s, `${seq} ${rate}/s ${press} ms`);
          assertContinuous(L);
          assert.ok(!s.world.player.leg && s.view.player.pending === null);
          counts.push(eff.filter((x) => x.superseded).length);
        });
      }
    }
  }
  // Taps slower than a tile are never superseded.
  sim({}, (s) => {
    s.play(taps("dsdsdsds", 300, 60));
    s.settle();
    const eff = assertEffects(s, "dsdsdsds 3.3/s");
    assert.equal(eff.filter((x) => x.superseded).length, 0);
    assert.deepEqual(s.tile(), [14, 14]);                  // a staircase: four tiles right, four down
  });
  assert.ok(counts.length === seqs.length * 10);
});

// ---- finding 4: a press between the end of a leg by the clock and its end job ----------------------------------
test("a press that lands after the leg end but before its end job beats a pending right angle", () => {
  // d 0-40 walks to [11,10] (222.2 ms); s tapped meanwhile is pending; a comes 0.5..2.5 ms after the leg end while
  // the scheduler is 3 ms behind (the end job has not run yet).
  for (const x of [0.5, 0.8, 1.0, 1.8, 2.5]) {
    sim({}, (s) => {
      const tEnd = 1000 / WALK_TPS;
      s.play([[0, "P", "d"], [40, "p", "d"], [100, "P", "s"], [140, "p", "s"], [tEnd + x, "P", "a", 3],
        [tEnd + x + 40, "p", "a"]]);
      s.settle();
      const L = s.legs();
      assert.ok(L.some((l) => l.dir === "left" && Math.abs(l.t0 - (tEnd + x)) < EPS), `x=${x}: no leg left at the press`);
      assert.ok(!L.some((l) => l.dir === "down"), `x=${x}: the older s was walked`);
      assert.deepEqual(s.tile(), [10, 10], `x=${x}`);
      assertEffects(s, `race x=${x}`);
      assertContinuous(L);
    });
  }
  // Just before the end (no race): the way back at once, the same result.
  sim({}, (s) => {
    s.play([[0, "P", "d"], [40, "p", "d"], [100, "P", "s"], [140, "p", "s"], [221, "P", "a"], [261, "p", "a"]]);
    s.settle();
    assert.deepEqual(s.tile(), [10, 10]);
    assert.ok(!s.legs().some((l) => l.dir === "down"));
  });
});

// ---- finding 3: Shift while tapping takes effect at the next anchor --------------------------------------------
/** Checks that a change of Shift at `ts` takes effect at the next anchor: the leg running after ts ends there at
 *  the latest, and every leg after that (until `until`) has the new speed. -> { anchor, tA, first } */
function speedSwitch(s, ts, speed, until = Infinity) {
  const L = s.legs();
  const cur = runningAt(L, ts);
  if (!cur) return { anchor: null, tA: ts, first: L.find((l) => l.t0 >= ts) || null };
  const [axis, sg] = AXIS[cur.dir];
  const i0 = idx(posIn(cur, ts), axis);
  const ahead = sg > 0 ? Math.ceil(i0 - EPS) : Math.floor(i0 + EPS);
  const tA = reachTime(L, ts, cur.dir, ahead);
  assert.ok(tA !== null, `the figure never reached the anchor ${ahead} after the Shift change at ${ts}`);
  const later = L.filter((l) => l.t0 >= tA - EPS && l.t0 < until);
  for (const l of later) {
    assert.equal(l.speed, speed, `leg ${l.id} at ${l.t0.toFixed(1)} ms (anchor ${ahead} at ${tA.toFixed(1)}) has speed ${l.speed}`);
  }
  return { anchor: ahead, tA, first: later[0] || null };
}

test("Shift pressed while tapping fast: 8 tiles/s from the next anchor on (9, 10, 12 taps/s)", () => {
  for (const rate of [9, 10, 12]) {
    for (let v = 0; v < 6; v++) {
      sim({ size: [80, 20], start: [3, 10] }, (s) => {
        const period = 1000 / rate, n = Math.round(rate * 3);
        const ts = Math.round(period * 5 + 55 + v * 13);
        s.play(taps("d".repeat(n), period, 50).concat([[ts, "P", "shift"], [n * period, "p", "shift"]]));
        s.settle();
        const r = speedSwitch(s, ts, RUN_TPS, n * period);
        assert.ok(r.first && Math.abs(r.first.t0 - r.tA) < 1, `${rate}/s v${v}: no fast leg at the anchor ${r.anchor}`);
        assertEffects(s, `${rate}/s with Shift`);
        assertContinuous(s.legs());
      });
    }
  }
});

test("Shift let go while tapping fast: 4.5 tiles/s from the next anchor on", () => {
  for (const rate of [9, 10]) {
    for (let v = 0; v < 6; v++) {
      sim({ size: [80, 20], start: [3, 10] }, (s) => {
        const period = 1000 / rate, n = Math.round(rate * 3);
        const tu = Math.round(period * 12 + 40 + v * 17);
        s.play([[0, "P", "shift"]].concat(taps("d".repeat(n), period, 50), [[tu, "p", "shift"]]));
        s.settle();
        assert.ok(s.legs().filter((l) => l.t0 < tu).every((l) => l.speed === RUN_TPS));
        const r = speedSwitch(s, tu, WALK_TPS);
        assert.ok(r.first && Math.abs(r.first.t0 - r.tA) < 1, `${rate}/s v${v}: no slow leg at the anchor ${r.anchor}`);
        assertContinuous(s.legs());
      });
    }
  }
});

test("Shift with human jitter (95-125 ms apart, 40-70 ms pressed), 40 seeds", () => {
  for (let seed = 1; seed <= 40; seed++) {
    sim({ size: [80, 20], start: [3, 10] }, (s) => {
      const r = rng(seed);
      const ev = [];
      let t = 0;
      for (let i = 0; i < 26; i++) {
        const press = 40 + r() * 30;
        ev.push([Math.round(t), "P", "d"], [Math.round(t + press), "p", "d"]);
        t += 95 + r() * 30;
      }
      const ts = Math.round(500 + r() * 400);
      ev.push([ts, "P", "shift"], [Math.round(t), "p", "shift"]);
      s.play(ev);
      s.settle();
      const res = speedSwitch(s, ts, RUN_TPS, Math.round(t));
      assert.ok(res.first, `seed ${seed}: no fast leg after Shift`);
      assertEffects(s, `jitter seed ${seed}`);
      assertContinuous(s.legs());
    });
  }
});

test("a speed change never loses a press: tapped, then Shift before the anchor walks on to min at 8", () => {
  sim({}, (s) => {
    // d held to x 11.35 (stop at 12), d again (min 13), let go, Shift at x about 11.7: cut at 12, on to 13 at 8.
    s.play([[0, "P", "d"], [300, "p", "d"], [330, "P", "d"], [370, "p", "d"], [380, "P", "shift"]]);
    s.settle();
    const L = s.legs();
    assert.deepEqual(s.tile(), [13, 10]);
    const last = L[L.length - 1];
    assert.equal(last.speed, RUN_TPS);
    assert.deepEqual(last.tile, [13, 10]);
    assert.deepEqual(L[L.length - 2].tile, [12, 10]);
    assertContinuous(L);
  });
  // Shift and the key in the same moment (the leg began this instant): the new speed at once, no empty leg.
  sim({}, (s) => {
    s.play([[0, "P", "d"], [0, "P", "shift"], [300, "p", "d"]]);
    s.settle();
    const L = s.legs();
    assert.ok(L.every((l) => l.dur > 0), "an empty leg");
    // The leg of d (4.5) is replaced in the same moment, before any render could draw it.
    const lasting = L.filter((l, i) => i + 1 === L.length || L[i + 1].t0 > l.t0);
    assert.ok(lasting.every((l) => l.speed === RUN_TPS), L.map((l) => `${l.t0}:${l.speed}`).join(","));
    assertContinuous(L);
  });
});

// ---- no queue (G2 goal 2) and random play ---------------------------------------------------------------------
test("spamming one key stops one tile beyond the anchor ahead of the last press", () => {
  for (const [rate, press] of [[10, 50], [10, 30], [10, 80], [20, 25]]) {
    sim({ size: [80, 20], start: [3, 10] }, (s) => {
      const period = 1000 / rate, n = rate * 2;
      s.play(taps("d".repeat(n), period, press));
      const lastPress = s.presses[s.presses.length - 1].t;
      s.settle();
      const L = s.legs();
      const i0 = idx(posIn(runningAt(L, lastPress), lastPress), 0);
      assert.deepEqual(s.tile(), [Math.floor(i0 + EPS) + 2, 10], `${rate}/s ${press} ms`);
      const eff = assertEffects(s, `spam ${rate}/s`);
      assert.ok(eff.every((x) => !x.superseded || x.kind === "on"));
      assertContinuous(L);
    });
  }
});

test("random keys and Shift (60 seeds): every press acts or is superseded, no jump, rest on an anchor", () => {
  const keys = ["d", "a", "s", "w"];
  for (let seed = 1; seed <= 60; seed++) {
    sim({ size: [60, 40], start: [30, 20] }, (s) => {
      const r = rng(seed * 7919);
      const ev = [];
      let t = 0, shift = false;
      for (let i = 0; i < 30; i++) {
        const k = keys[Math.floor(r() * 4)];
        const hold = r() < 0.2 ? 200 + r() * 400 : 30 + r() * 60;
        ev.push([Math.round(t), "P", k], [Math.round(t + hold), "p", k]);
        if (r() < 0.15) {
          shift = !shift;
          ev.push([Math.round(t + hold / 2), shift ? "P" : "p", "shift"]);
        }
        t += hold + 20 + r() * 150;
      }
      if (shift) ev.push([Math.round(t), "p", "shift"]);
      s.play(ev);
      const lastUp = s.now;
      const at = s.pos(lastUp);
      s.settle();
      const L = s.legs();
      assertEffects(s, `seed ${seed}`);
      assertContinuous(L);
      const p = s.world.player;
      assert.ok(!p.leg && s.view.player.pending === null, `seed ${seed}: still walking`);
      assert.deepEqual(p.pos, tileCenter(TILE, p.tile), `seed ${seed}: not on an anchor`);
      const gone = Math.abs(idx(p.pos, 0) - idx(at, 0)) + Math.abs(idx(p.pos, 1) - idx(at, 1));
      assert.ok(gone <= 2 + EPS, `seed ${seed}: ${gone.toFixed(2)} tiles after the last release (a queue)`);
      assert.deepEqual(s.errors, []);
    });
  }
});

// ---- finding 2: the sitting player plays the frames of its sit slot ------------------------------------------
test("the sitting player plays its sit frames from the content; the standing player's idle stays still", () => {
  const sprite = { anims: {
    idle: { down: { row: 0, frames: 2, fps: 2 } },
    sit: { down: { row: 20, frames: 4, fps: 4, loop: true } },
  } };
  const player = { isPlayer: true, leg: null, anim: "sit", dir: "down", since: 0 };
  const agent = { isPlayer: false, leg: null, anim: "sit", dir: "down", since: 0 };
  const cols = (fig, sp) => [0, 300, 600, 900].map((t) => figureFrame(fig, sp, t, true).col);
  assert.deepEqual(cols(player, sprite), [0, 1, 2, 3]);
  assert.deepEqual(cols(player, sprite), cols(agent, sprite));
  assert.equal(animates(player, figureFrame(player, sprite, 0, true).anim), true);
  assert.deepEqual(cols(player, sprite).map(() => figureFrame(player, sprite, 300, false).col), [0, 0, 0, 0]);  // animations off
  const standing = Object.assign({}, player, { anim: "idle" });
  assert.deepEqual(cols(standing, sprite), [0, 0, 0, 0]);
  assert.equal(animates(standing, figureFrame(standing, sprite, 0, true).anim), false);
  // A character without sit falls back to idle (Spec 01 §3): still, like the standing player.
  const noSit = { anims: { idle: sprite.anims.idle } };
  assert.equal(figureFrame(player, noSit, 0, true).anim.slot, "idle");
  assert.deepEqual(cols(player, noSit), [0, 0, 0, 0]);
  // One frame (the current content): nothing animates, no timer.
  const one = { anims: { idle: sprite.anims.idle, sit: { down: { row: 20, frames: 1, fps: 1 } } } };
  assert.equal(animates(player, figureFrame(player, one, 0, true).anim), false);
});

// ---- G2 review: rest positions are whole drawing pixels after a reversal ------------------------------------
test("a reversing target moved by trackMotion gives way to the whole value at rest once its transition is over", () => {
  const m = { ch: [null, null], frame: null };
  trackMotion(m, [0, 0], 16, 0, 1, false);
  trackMotion(m, [100, 0], 1000, 10, 2, true);                       // a leg: 0 -> 100
  const rev = trackMotion(m, [0, 0], 500, 500, 3, true);             // back onto its own start while it runs
  assert.ok(Math.abs(rev[0] - 0.002) < 1e-9, String(rev));
  assert.deepEqual(trackMotion(m, [0, 0], 500, 600, 4, true), rev);   // the same leg again: unchanged
  const early = trackMotion(m, [0, 0], 16, 700, 5, false);           // at rest, the moved transition still runs
  assert.deepEqual(early, rev);
  assert.equal(nudgeEnd(m), 1000);
  assert.deepEqual(trackMotion(m, [0, 0], 16, 1001, 6, false), [0, 0]);
  assert.equal(nudgeEnd(m), null);
});

test("the camera at rest wakes once when a moved target is reached and then stands on whole pixels", () => {
  const jobs = new Map();
  const world = { mapId: "m", map: { tile: 16, size: [100, 100] }, settings: {},
    player: { mapId: "m", pos: [800, 800], leg: null, jump: null } };
  const view = { engine: { sched: { at(k, t, fn) { jobs.set(k, { t, fn }); }, cancel(k) { jobs.delete(k); } } } };
  const cam = createCamera(view);
  const art = [320, 240];
  const p = world.player;
  assert.equal(cam.frame(world, art, 0).x, 640);
  p.leg = { id: 1, from: [800, 800], to: [900, 800], t0: 5, dur: 1000 };           // 100 px/s to the right
  assert.equal(cam.frame(world, art, 10).x, 740);
  p.leg = { id: 2, from: [849, 800], to: [800, 800], t0: 495, dur: 490 };          // back to the start
  const back = cam.frame(world, art, 505);
  assert.ok(Math.abs(back.x - 640.002) < 1e-9, `reversing target not moved: ${back.x}`);
  p.pos = [800, 800];                                                               // the leg's end job (by the clock)
  p.leg = null;
  const rest = cam.frame(world, art, 986);                                          // the camera still goes on
  assert.ok(Math.abs(rest.x - 640.002) < 1e-9, String(rest.x));
  assert.equal(rest.wake, 996);
  assert.equal(jobs.get("camera").t, 996);
  const whole = cam.frame(world, art, 996);
  assert.equal(whole.x, 640);
  assert.equal(whole.y, 680);
  assert.equal(whole.wake, null);
  assert.ok(!jobs.has("camera"));
  assert.equal(cam.frame(world, art, 1200).x, 640);
});

test("positions.json: saves run one after another, in order (a door saves twice within 150 ms)", async () => {
  const s = makeSim();
  try {
    const calls = [], done = [];
    s.view.store = { data: {}, dir: () => "/nonexistent",
      save(name, obj) { calls.push({ name, obj }); return new Promise((res) => done.push(res)); } };
    const p = s.world.player, pl = s.view.player;
    p.tile = [10, 11];                                    // the door's tile: saved at the fade's start
    const a = pl.savePosition(Date.now());
    p.tile = [11, 10];                                    // the new map's spawn, 150 ms later: another save
    const b = pl.savePosition(Date.now());
    assert.equal(calls.length, 1, "the second save started while the first was in flight");
    done[0]();
    await a;
    await new Promise((r) => setImmediate(r));
    assert.equal(calls.length, 2);
    assert.deepEqual(calls[1].obj.maps.m.slice(0, 2), [11, 10]);
    done[1]();
    await b;
    await new Promise((r) => setImmediate(r));
    assert.equal(pl.saving, null);
    assert.deepEqual(s.errors, []);
  } finally {
    s.restore();
  }
});

test("sitting after sit_after_s without input; a walking key walks at once", () => {
  sim({ settings: { sit_after_s: 2 } }, (s) => {
    s.settle(1900);
    assert.equal(s.world.player.anim, "idle");
    s.settle(700);
    assert.equal(s.world.player.anim, "sit");
    s.play([[s.now + 1, "P", "d"]]);
    assert.equal(s.world.player.anim, "walk");
    assert.ok(s.world.player.leg && Math.abs(s.world.player.leg.t0 - Date.now()) < EPS);
    s.play([[s.now + 40, "p", "d"]]);
    s.settle(1000);
    assert.equal(s.world.player.anim, "idle");
    assert.deepEqual(s.tile(), [11, 10]);
  });
});

// ---- movement modes free, corner, snap (G2, second user test) -------------------------------------------------
const { footBox, boxAt, boxFree } = await import(SRC + "pure/freemove.js");
const MODES = ["free", "corner", "snap", "grid"];

/** Random overlapping presses of all four keys: one press every `period` ms (jittered), each held 60-260 ms. */
function mash(r, n, period) {
  const keys = ["d", "a", "s", "w"];
  const ev = [];
  const until = { d: -1, a: -1, s: -1, w: -1 };
  let t = 0;
  for (let i = 0; i < n; i++) {
    let k = keys[Math.floor(r() * 4)];
    for (let j = 0; j < 4 && until[k] > t; j++) k = keys[(keys.indexOf(k) + 1) % 4];   // a held key is not pressed again
    if (until[k] > t) { t += period; continue; }
    const hold = 60 + r() * 200;
    ev.push([Math.round(t), "P", k], [Math.round(t + hold), "p", k]);
    until[k] = t + hold + 1;
    t += period * (0.6 + r() * 0.8);
  }
  return ev;
}

/** Every leg starts where the figure was (a snap jump of at most half a tile and teleports aside). */
function assertSmooth(s, label) {
  const L = s.legs(), J = s.jumps();
  for (let i = 1; i < L.length; i++) {
    const p = posIn(L[i - 1], L[i].t0);
    if (Math.abs(p[0] - L[i].from[0]) < 1e-6 && Math.abs(p[1] - L[i].from[1]) < 1e-6) continue;
    const j = J.find((x) => Math.abs(x.t0 - L[i].t0) < EPS && x.at[0] === L[i].from[0] && x.at[1] === L[i].from[1]);
    assert.ok(j, `${label}: jump between leg ${L[i - 1].id} and ${L[i].id}: ${p} -> ${L[i].from}`);
    assert.ok(Math.abs(j.from[0] - j.at[0]) + Math.abs(j.from[1] - j.at[1]) <= TILE / 2 + EPS, `${label}: jump longer than half a tile`);
  }
}

/** The foot box (free) or the point (grid modes) never meets a blocked tile on any leg (sampled every pixel). */
function assertNeverBlocked(s, mode, label) {
  const fb = footBox(TILE);
  for (const l of s.legs()) {
    const len = Math.hypot(l.to[0] - l.from[0], l.to[1] - l.from[1]);
    const n = Math.max(1, Math.ceil(len));
    for (let i = 0; i <= n; i++) {
      const p = [l.from[0] + ((l.to[0] - l.from[0]) * i) / n, l.from[1] + ((l.to[1] - l.from[1]) * i) / n];
      if (mode === "free") assert.ok(boxFree(s.grid, TILE, boxAt(p, fb)), `${label}: box on a blocked tile at ${p} (leg ${l.id})`);
      const t = [Math.round(idx(p, 0)), Math.round(idx(p, 1))];
      assert.ok(s.grid.free(t[0], t[1]), `${label}: nearest tile ${t} blocked (leg ${l.id})`);
    }
  }
}

test("mashing all four keys (15/s, overlapping, 30 seeds) in every mode: every press acts at once, no queue", () => {
  for (const mode of MODES) {
    const counts = {};
    for (let seed = 1; seed <= 30; seed++) {
      sim({ size: [60, 40], start: [30, 20], settings: { movement: mode } }, (s) => {
        const ev = mash(rng(seed * 104729), 30, 1000 / 15);
        s.play(ev);
        const lastUp = Math.max(...ev.filter((e) => e[1] === "p").map((e) => e[0]));
        const at = s.pos(lastUp);
        s.settle();
        const L = s.legs(), P = s.pressLog();
        assert.equal(P.length, ev.filter((e) => e[1] === "P").length, `${mode} seed ${seed}: presses logged`);
        for (const p of P) {
          counts[p.result] = (counts[p.result] || 0) + 1;
          if (p.result === "leg") {
            const l = L.find((x) => x.id === p.leg);
            assert.ok(l && Math.abs(l.t0 - p.t) < EPS, `${mode} seed ${seed}: leg of the press at ${p.t}`);
          } else if (p.result === "jump") {
            assert.equal(mode, "snap");
          } else if (p.result === "pending") {
            assert.equal(mode, "grid", `${mode} seed ${seed}: a pending turn at ${p.t} in the open`);
          } else if (p.result === "same") {
            // Only the glide's own direction again (corner) or the walking direction (grid modes) does nothing new.
            assert.notEqual(mode, "free", `${mode} seed ${seed}: press at ${p.t} without effect`);
          } else {
            assert.fail(`${mode} seed ${seed}: press at ${p.t} ${p.dir}: ${p.result}`);
          }
        }
        const pl = s.world.player;
        assert.ok(!pl.leg, `${mode} seed ${seed}: still walking`);
        assert.deepEqual(pl.pos, tileCenter(TILE, pl.tile), `${mode} seed ${seed}: not on an anchor`);
        const gone = Math.hypot(idx(pl.pos, 0) - idx(at, 0), idx(pl.pos, 1) - idx(at, 1));
        assert.ok(gone <= 2.25 + EPS, `${mode} seed ${seed}: ${gone.toFixed(2)} tiles after the last release (a queue)`);
        assertSmooth(s, `${mode} seed ${seed}`);
        assertNeverBlocked(s, mode, `${mode} seed ${seed}`);
        assert.deepEqual(s.errors, []);
      });
    }
    assert.ok(counts.leg > 0, `${mode}: ${JSON.stringify(counts)}`);
  }
});

test("free: two keys walk diagonally at the normal speed; letting go settles on the nearest free anchor", () => {
  sim({ settings: { movement: "free" } }, (s) => {
    s.play([[0, "P", "d"], [0, "P", "s"], [300, "p", "s"], [300, "p", "d"]]);
    const L = s.legs();
    const diag = L.find((l) => l.from[0] !== l.to[0] && l.from[1] !== l.to[1]);
    assert.ok(diag, "no diagonal leg");
    const v = Math.hypot(diag.to[0] - diag.from[0], diag.to[1] - diag.from[1]) / diag.dur * 1000;
    assert.ok(Math.abs(v - WALK_TPS * TILE) < 1e-6, `speed ${v}`);
    const at = s.pos(300);
    s.settle();
    const p = s.world.player;
    assert.deepEqual(p.pos, tileCenter(TILE, p.tile));
    const want = [Math.round(idx(at, 0)), Math.round(idx(at, 1))];
    assert.deepEqual(p.tile, want, `released at ${idx(at, 0).toFixed(2)},${idx(at, 1).toFixed(2)}`);
    const last = s.legs().at(-1);
    assert.equal(last.kind, "settle");
    assert.ok(last.dur <= 1000 / WALK_TPS * 0.75, `settle ${last.dur} ms`);
  });
  // Shift: 8 tiles/s; Shift pressed while walking re-times the way at once (a waypoint, the target changes).
  sim({ settings: { movement: "free" } }, (s) => {
    s.play([[0, "P", "d"], [100, "P", "shift"], [400, "p", "d"], [400, "p", "shift"]]);
    const L = s.legs();
    const fast = L.find((l) => l.t0 >= 100 - EPS && l.speed === RUN_TPS);
    assert.ok(fast && Math.abs(fast.t0 - 100) < EPS, L.map((l) => `${l.t0}:${l.speed}:${l.kind}`).join(" "));
    s.settle();
    assert.deepEqual(s.world.player.pos, tileCenter(TILE, s.world.player.tile));
  });
  // A short tap: a few pixels and back onto the same anchor.
  sim({ settings: { movement: "free" } }, (s) => {
    s.play([[0, "P", "d"], [50, "p", "d"]]);
    s.settle();
    assert.deepEqual(s.tile(), [10, 10]);
  });
});

test("free: sliding along a wall, through a gap, corner correction; the box never meets a blocked tile", () => {
  const rows = [
    "####################",
    "#..................#",
    "#..................#",
    "#######.############",   // a gap at x 7
    "#..................#",
    "#..................#",
    "####################",
  ];
  // Up-right under the wall: slides right along it until the gap, then goes up through it.
  sim({ rows, start: [2, 4], settings: { movement: "free" } }, (s) => {
    s.play([[0, "P", "w"], [0, "P", "d"], [2500, "p", "w"], [2500, "p", "d"]]);
    s.settle();
    const L = s.legs();
    assert.ok(L.some((l) => l.kind === "slide"), L.map((l) => l.kind).join(","));
    assert.ok(s.tile()[1] <= 2, `did not get through the gap: ${s.tile()}`);
    assertNeverBlocked(s, "free", "slide");
    assertSmooth(s, "slide");
  });
  // Straight up a little off the gap's line: corner correction slides onto it and walks through.
  sim({ rows, start: [7, 5], settings: { movement: "free" } }, (s) => {
    // About 5.8 px to the right of the gap's line (more than the box's slack of tile/4), w before the settle.
    s.play([[0, "P", "d"], [80, "p", "d"]]);
    s.play([[81, "P", "w"], [900, "p", "w"]]);
    s.settle();
    const L = s.legs();
    assert.ok(L.some((l) => l.kind === "nudge"), L.map((l) => l.kind).join(","));
    assert.ok(s.tile()[1] <= 2 && s.tile()[0] === 7, `did not get through the gap: ${s.tile()}`);
    assertNeverBlocked(s, "free", "nudge");
  });
  // Random play with walls (seeded): never a blocked tile, rests on an anchor.
  for (let seed = 1; seed <= 25; seed++) {
    sim({ rows, start: [9, 4], settings: { movement: "free" } }, (s) => {
      const r = rng(seed * 31337);
      s.play(mash(r, 40, 120));
      s.settle();
      assertNeverBlocked(s, "free", `walls seed ${seed}`);
      assertSmooth(s, `walls seed ${seed}`);
      const p = s.world.player;
      assert.deepEqual(p.pos, tileCenter(TILE, p.tile), `seed ${seed}`);
      assert.deepEqual(s.errors, []);
    });
  }
});

test("free: a figure less than MIN_MOVE off a wall slides along it with a diagonal held (G2 review: 0.01 px slides)", () => {
  const rows = ["##########", "#........#", "#........#", "#........#", "#........#", "#........#", "##########"];
  const fb = footBox(TILE);
  // The state set directly: the box 0.003 px right of the left wall, w + a held for a second.
  for (const gap of [0.0005, 0.002, 0.003]) {
    sim({ rows, start: [3, 3], settings: { movement: "free" } }, (s) => {
      const p = s.world.player;
      p.pos = [TILE + fb.hw + gap, tileCenter(TILE, [3, 3])[1]];
      p.tile = s.view.player.nearest(p.pos);
      s.play([[0, "P", "w"], [0, "P", "a"]]);
      s.settle(1000);
      const at = s.pos(1000);
      assert.ok(Math.abs(at[1] - (TILE + fb.bh - 1)) < 1e-6, `gap ${gap}: stands at ${at} with w + a held`);
      const tiny = s.legs().filter((l) => Math.hypot(l.to[0] - l.from[0], l.to[1] - l.from[1]) < 0.5);
      assert.ok(tiny.length <= 1, `gap ${gap}: ${tiny.length} tiny legs`);
      s.play([[1000, "p", "w"], [1000, "p", "a"]]);
      s.settle();
      assert.deepEqual(p.pos, tileCenter(TILE, p.tile));
    });
  }
  // Keys only, whole milliseconds: d + w from an anchor, w let go, s pressed in the last whole ms before the right
  // wall; with d + s held the figure always goes on down along the wall.
  let zone = 0;
  for (let hold = 20; hold <= 300; hold++) {
    sim({ rows, start: [2, 3], settings: { movement: "free" } }, (s) => {
      const p = s.world.player;
      s.play([[0, "P", "d"], [0, "P", "w"], [hold, "p", "w"]]);
      const leg = p.leg;
      if (!leg || !leg.free || leg.free.dir[1] !== 0) return;
      const press = Math.floor(leg.t0 + leg.dur - s.T0);
      if (press <= hold) return;
      const gap = 9 * TILE - fb.hw - s.pos(press)[0];
      if (gap > 1e-6 && gap < 0.005) zone++;
      const y0 = s.pos(press)[1];
      s.play([[press, "P", "s"]]);
      s.settle(600);
      assert.ok(s.pos(press + 600)[1] - y0 > 5 || s.pos(press + 600)[1] >= 5 * TILE + TILE - 1 - 1e-6,
        `hold ${hold}: stands at ${s.pos(press + 600)} with d + s held (gap ${gap})`);
    });
  }
  assert.ok(zone >= 5, `only ${zone} presses landed less than MIN_MOVE before the wall`);   // the scan reaches the case
});

test("corner: a right angle glides diagonally onto the next line and walks on; a tap is never undone", () => {
  sim({ settings: { movement: "corner" } }, (s) => {
    // d held to x about 10.9, s tapped: glide to [11, 11] (the nearest column), then on to the right (d held).
    s.play([[0, "P", "d"], [200, "P", "s"], [240, "p", "s"], [900, "p", "d"]]);
    s.settle();
    const L = s.legs();
    const g = L.find((l) => l.kind === "glide");
    assert.ok(g && Math.abs(g.t0 - 200) < EPS, L.map((l) => `${l.t0}:${l.kind}`).join(" "));
    assert.deepEqual(g.tile, [11, 11]);
    assert.ok(g.from[0] !== g.to[0] && g.from[1] !== g.to[1], "not diagonal");
    const after = L.filter((l) => l.t0 > g.t0);
    assert.ok(after.length && after[0].dir === "right", "does not walk on to the right");
    assert.equal(s.tile()[1], 11);
    assertContinuous(L);
  });
  // A press of the way back during a glide turns back at once onto the old line.
  sim({ settings: { movement: "corner" } }, (s) => {
    s.play([[0, "P", "d"], [150, "P", "s"], [190, "p", "s"], [200, "P", "w"], [240, "p", "w"], [260, "p", "d"]]);
    s.settle();
    const L = s.legs();
    const back = L.find((l) => Math.abs(l.t0 - 200) < EPS);
    assert.ok(back && back.kind === "glide" && back.glide === "up", L.map((l) => `${l.t0}:${l.kind}:${l.glide}`).join(" "));
    assert.equal(s.tile()[1], 10);
    assertContinuous(L);
  });
});

test("snap: a right angle jumps onto the nearest anchor (at most half a tile) and walks the new way", () => {
  sim({ settings: { movement: "snap" } }, (s) => {
    s.play([[0, "P", "d"], [290, "P", "s"], [330, "p", "s"], [340, "p", "d"]]);   // at x about 11.3
    const J = s.jumps().filter((j) => j.why === "jump");
    assert.equal(J.length, 1);
    assert.deepEqual(J[0].at, tileCenter(TILE, [11, 10]));
    assert.ok(Math.abs(J[0].t0 - 290) < EPS);
    s.settle();
    assert.deepEqual(s.tile(), [11, 11]);
    assertSmooth(s, "snap");
  });
});

test("corner and snap: Shift changes the speed at once (half way to the same target, or a new target)", () => {
  /** Every Shift change while walking starts a leg at the new speed in that moment (unless the target is within
   *  2 px); the way stays continuous and ends on an anchor. */
  const check = (s, label) => {
    const L = s.legs();
    const changes = s.shifts;
    for (const c of changes) {
      const want = c.down ? RUN_TPS : WALK_TPS;
      const run = runningAt(L, c.t);
      if (!run) continue;                                   // standing: the next leg has it
      const now = L.filter((l) => Math.abs(l.t0 - c.t) < EPS);
      // The leg's own target (a leg cut half way for an earlier change goes on to it) less than a frame away: the
      // next leg has the new speed.
      const aim = run.via ? run.via.to : run.to, at = posIn(run, c.t);
      if (run.speed === want || (Math.hypot(aim[0] - at[0], aim[1] - at[1]) / (run.speed * TILE)) * 1000 < 16) continue;
      assert.ok(now.length && now.at(-1).speed === want, `${label}: Shift ${c.down ? "down" : "up"} at ${c.t}: ` +
        L.map((l) => `${l.t0.toFixed(1)}:${l.kind}:${l.speed}`).join(" "));
    }
    assertSmooth(s, label);
    assertNeverBlocked(s, s.view.player.mode(), label);
    const p = s.world.player;
    assert.ok(!p.leg, `${label}: still walking`);
    assert.deepEqual(p.pos, tileCenter(TILE, p.tile), `${label}: not on an anchor`);
    assert.deepEqual(s.errors, []);
  };
  for (const mode of ["corner", "snap"]) {
    // d held, Shift four times for 280 ms (the reviewer's run), a tap of s in between (corner: a glide).
    sim({ size: [60, 30], start: [5, 10], settings: { movement: mode } }, (s) => {
      s.shifts = [];
      const ev = [[0, "P", "d"]];
      for (let i = 0, t = 250; i < 4; i++, t += 560) {
        ev.push([t, "P", "shift"], [t + 280, "p", "shift"]);
        s.shifts.push({ t, down: true }, { t: t + 280, down: false });
      }
      ev.push([1100, "P", "s"], [1130, "p", "s"], [1140, "P", "shift"], [1300, "p", "shift"], [2600, "p", "d"]);
      s.shifts.push({ t: 1140, down: true }, { t: 1300, down: false });
      s.play(ev);
      s.settle();
      check(s, `${mode} shift`);
      const L = s.legs();
      assert.ok(L.some((l) => l.kind === "walk" && l.speed === RUN_TPS), `${mode}: never ran`);
      if (mode === "corner") {
        const g = L.find((l) => l.kind === "glide" && Math.abs(l.t0 - 1100) < EPS);
        assert.ok(g, `corner: no glide at 1100: ${L.map((l) => `${l.t0}:${l.kind}`).join(" ")}`);
        const fast = L.find((l) => Math.abs(l.t0 - 1140) < EPS);
        assert.ok(fast && fast.glide && fast.speed === RUN_TPS, "corner: Shift during the glide");
      }
    });
    // Random mashing with Shift (20 seeds): every Shift change acts at once.
    for (let seed = 1; seed <= 20; seed++) {
      sim({ size: [60, 40], start: [30, 20], settings: { movement: mode } }, (s) => {
        const r = rng(seed * 7919);
        const ev = mash(r, 24, 1000 / 12);
        s.shifts = [];
        let t = 30 + r() * 100, down = false;
        const lastUp = Math.max(...ev.filter((e) => e[1] === "p").map((e) => e[0]));
        while (t < lastUp - 20) {
          down = !down;
          ev.push([Math.round(t), down ? "P" : "p", "shift"]);
          s.shifts.push({ t: Math.round(t), down });
          t += 90 + r() * 250;
        }
        if (down) ev.push([lastUp + 1, "p", "shift"]);
        s.play(ev);
        s.settle();
        check(s, `${mode} seed ${seed}`);
      });
    }
  }
});

test("switching the mode while walking settles on the grid first", () => {
  sim({ settings: { movement: "free" } }, (s) => {
    s.play([[0, "P", "d"], [0, "P", "s"]]);
    s.play([[130, "P", "a"]]);
    s.world.settings.movement = "grid";
    s.view.player.settingsChanged("movement");
    s.play([[140, "p", "d"], [140, "p", "s"], [140, "p", "a"]]);
    s.settle();
    const p = s.world.player;
    assert.deepEqual(p.pos, tileCenter(TILE, p.tile));
    assert.equal(s.view.player.mode(), "grid");
    s.play([[s.now + 10, "P", "d"], [s.now + 50, "p", "d"]]);
    s.settle();
    assert.deepEqual(p.pos, tileCenter(TILE, p.tile));
    assertSmooth(s, "switch");
  });
});
