// player.js, free movement (review of G2 rework 4): a stop rests forward along the way the figure is DRAWN moving
// (Spec 02 §6: forward the next whole pixel, across the nearest), also when a leg ends at a wall with the key held
// and when the stop's job decides because no render came before the leg's end. After a turn the figure catches up
// across the new leg (GPUI starts the transition from where it is drawn): the leg's own way (legVec) put it up to
// 0.34 px back across (bfail-3, -4, -5 of the review). When the figure stands, the last render draws it at rest.
// Driven like the app: keys through input.js, jobs in a fake scheduler with a fake clock, renders (player.frame,
// camera.js, ui/figure.js trackMotion of the player) at given times; the checks follow check_stop of
// tests/e2e/test_walk_modes.py on what each render drew.
import { test } from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";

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

const SRC = new URL("../../mod/clankshire/src/", import.meta.url).href;
const { createWorld, placePlayer, targetOf } = await import(SRC + "state.js");
const { makeGrid } = await import(SRC + "pure/grid.js");
const { createInput } = await import(SRC + "input.js");
const { createPlayer } = await import(SRC + "player.js");
const { trackMotion, motionOf, jumpPos } = await import(SRC + "ui/figure.js");
const { createCamera } = await import(SRC + "camera.js");

const TILE = 16;
const ART = [301.4, 211.4];
const r2 = (v) => Math.round(v * 100) / 100;

/** A walled field of 40 x 20 tiles in free mode, the player at the anchor of `start`; renders and keys at times. */
function makeSim(start) {
  let NOW = 1_000_000;
  const realNow = Date.now;
  Date.now = () => NOW;
  const [W, H] = [40, 20];
  const rows = Array.from({ length: H }, (_, y) =>
    Array.from({ length: W }, (_, x) => (x === 0 || y === 0 || x === W - 1 || y === H - 1 ? "#" : ".")).join(""));
  const world = createWorld();
  const map = { id: "m", tile: TILE, size: [W, H], collision: rows, places: [] };
  map.grid = makeGrid(rows);
  world.maps.m = map;
  world.mapId = "m";
  world.map = map;
  world.settings = { movement: "free", free_drift_after_s: 0, sit_after_s: 0 };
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
  const view = { world, engine, portals: null, assets: null, settle() {}, error(w, e) { throw new Error(`${w}: ${e}`); } };
  view.input = createInput(view);
  view.player = createPlayer(view);
  view.cameraCtl = createCamera(view);
  placePlayer(world, start, "down", "m");
  view.player.reset();
  const cx = { timer: { every() { return { cancel() {} }; }, after() { return { cancel() {} }; } }, spawn() {}, notify() {} };
  const T0 = NOW;
  let tick = NOW + 500;
  const runUntil = (t) => {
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
  };
  const p = world.player;
  const drawn = [];
  /** A render as main.js does it: the stop decided from the drawn figure, the camera, the player's element. */
  const render = (t) => {
    runUntil(T0 + t);
    world.dirty = false;
    view.player.frame(NOW, ART);
    const seg = view.cameraCtl.frame(world, ART, NOW);
    const jumpNow = !!(p.jump && p.jump.frame != null && p.jump.frame === seg.frame);
    p.mirror = p.mirror || { ch: [null, null], frame: null };
    const decl = jumpNow ? `jump${p.jump.id}` : p.leg ? `leg${p.leg.id}` : "rest";
    const to = trackMotion(p.mirror, jumpNow ? jumpPos(p, NOW) : targetOf(p), jumpNow ? 0 : motionOf(p).duration, NOW, seg.frame, !!p.leg && !jumpNow, decl);
    // as the dump shows them (ui/figure.js p.drawnLog: drawing pixels rounded to 0.01)
    drawn.push({ t, x: r2(p.mirror.value[0]), y: r2(p.mirror.value[1]), to: to.map(r2), leg: p.leg ? p.leg.id : null });
  };
  /** Keys [ms, "P"|"p", key] at their times; at every vsync (every `every` ms from `phase`) a render when the world
   *  asks for one (world.dirty: a key, a job, the camera's wake-up) or the walk animation's frame is due (125 ms). */
  let lastRender = -Infinity;
  const play = (events, phase, every, until) => {
    const ev = events.slice().sort((a, b) => a[0] - b[0]);
    let i = 0;
    for (let v = phase; v <= until; v += every) {
      if (v < NOW - T0) continue;
      while (i < ev.length && ev[i][0] <= v) {
        runUntil(T0 + ev[i][0]);
        const [, kind, key] = ev[i++];
        const e = { key, keystroke: key, modifiers: { shift: false }, is_held: false };
        if (kind === "P") view.input.keyDown(e, cx, "key");
        else view.input.keyUp(e, cx, "key");
      }
      runUntil(T0 + v);
      if (world.dirty || (p.leg && !p.leg.still && v - lastRender >= 125)) {
        render(v);
        lastRender = v;
      }
    }
    runUntil(T0 + until);
  };
  return { world, p, drawn, play, T0, restore: () => { Date.now = realNow; }, get now() { return NOW - T0; } };
}

/** check_stop of test_walk_modes.py for the key-up at tUp: never drawn back along the way drawn in the render
 *  before it; at most 2 px forward, across at most 0.5 px; at rest on whole pixels; the last render draws it there. */
function checkStop(s, tUp, label) {
  const final = s.p.pos;
  const before = s.drawn.filter((x) => x.t < tUp - 0.5), after = s.drawn.filter((x) => x.t >= tUp - 0.5);
  assert.ok(!s.p.leg, `${label}: still walking`);
  assert.ok(final.every((v) => Number.isInteger(v)), `${label}: at rest on ${final}`);
  const prev = before.at(-1);
  if (!after.length) {
    assert.ok(Math.abs(prev.x - final[0]) < 0.01 && Math.abs(prev.y - final[1]) < 0.01,
      `${label}: stood before the key-up, drawn at ${prev.x}, ${prev.y} in the last render, rests at ${final}`);
    return;
  }
  const first = after[0];
  const way = [prev.to[0] - prev.x, prev.to[1] - prev.y];
  for (let c = 0; c < 2; c++) {
    const f0 = c ? first.y : first.x;
    if (Math.abs(way[c]) > 1e-3) {
      const sg = Math.sign(way[c]);
      const fwd = (final[c] - f0) * sg;
      assert.ok(fwd >= -0.01 && fwd <= 2.01, `${label}: axis ${c} drawn at ${f0} after the key-up, rests at ${final[c]}`);
      for (const x of after) assert.ok(((c ? x.y : x.x) - final[c]) * sg <= 0.01, `${label}: axis ${c} drawn past the rest point`);
    } else {
      assert.ok(Math.abs(final[c] - f0) <= 0.51, `${label}: across axis ${c} drawn at ${f0}, rests at ${final[c]}`);
    }
  }
  const last = s.drawn.at(-1);
  assert.ok(Math.abs(last.x - final[0]) < 0.01 && Math.abs(last.y - final[1]) < 0.01, `${label}: last render ${last.x}, ${last.y}`);
}

/** Every render after `from` (no key turned the figure): neither drawn nor sent back against the way the render
 *  before drew it moving (its value, and the target it declares). */
function neverBack(s, from, label) {
  const R = s.drawn.filter((x) => x.t >= from);
  for (let i = 1; i < R.length; i++) {
    const a = R[i - 1], b = R[i];
    for (let c = 0; c < 2; c++) {
      const w = (c ? a.to[1] - a.y : a.to[0] - a.x);
      if (Math.abs(w) <= 1e-3) continue;
      const v0 = c ? a.y : a.x, v1 = c ? b.y : b.x, t1 = b.to[c];
      assert.ok((v1 - v0) * Math.sign(w) >= -0.01, `${label}: axis ${c} drawn back from ${v0} to ${v1} at ${b.t.toFixed(1)}`);
      assert.ok((t1 - v1) * Math.sign(w) >= -0.01, `${label}: axis ${c} sent back from ${v1} to ${t1} at ${b.t.toFixed(1)}`);
    }
  }
}

test("free, a turn then into the wall with the key held: it stands forward along the way it is drawn, the last render draws it there", () => {
  // bfail-3/-4: w + d, d let go: the new leg goes straight up from the logical place, the drawn figure catches up
  // to the right across it; at the wall (w still held) it stood on the nearest pixel, up to 0.34 px back left.
  let n = 0;
  for (let k = 0; k < 24; k++) {
    const s = makeSim([10, 4]);
    try {
      const dUp = 140 + k * 3.7;
      const ev = [[30, "P", "w"], [30, "P", "d"], [dUp, "p", "d"], [1600, "p", "w"]];
      s.play(ev, 3 + (k % 5) * 2.9, 1000 / 60, 2400);
      const label = `d up at ${dUp.toFixed(1)}`;
      neverBack(s, dUp, label);
      checkStop(s, 1600, label);
      const wall = s.drawn.find((x) => x.leg == null && x.t > dUp && x.t < 1600);
      assert.ok(wall && s.p.pos[1] < 4 * 16, `${label}: stood at the wall before the key-up (${s.p.pos})`);
      n++;
    } finally {
      s.restore();
    }
  }
  assert.equal(n, 24);
});

test("free, the stop's job decides at the leg's end (no render came): forward along the way the last render drew", () => {
  // bfail-5: let go a few ms before a leg ends at the wall, no render in between: the job decided from the leg's own
  // way (straight up) and put the figure back across onto the nearest pixel (98.88 -> 99 while drawn moving left).
  let n = 0, decided = 0;
  for (let k = 0; k < 24; k++) {
    const s = makeSim([10, 4]);
    try {
      const aUp = 140 + k * 3.7;
      const phase = 2 + (k % 4) * 3, every = 1000 / 60;
      // w + a, a let go: up from the logical place, the drawn figure catches up to the left
      s.play([[30, "P", "w"], [30, "P", "a"], [aUp, "p", "a"]], phase, every, 280);
      const leg = s.p.leg;
      assert.ok(leg && leg.free && leg.free.end === "wall", `still walking up: ${JSON.stringify(leg)}`);
      // w let go after the last vsync before the leg's end: the job comes before the render
      const tEnd = leg.t0 + leg.dur - s.T0;
      const vBefore = phase + Math.floor((tEnd - phase) / every) * every;
      const tUp = Math.max(vBefore + 1, tEnd - 6);
      if (!(tUp < tEnd - 0.1)) continue;
      s.play([[tUp, "p", "w"]], phase, every, 2400);
      const label = `a up at ${aUp.toFixed(1)}, w up at ${tUp.toFixed(1)}`;
      const stop = s.drawn.find((x) => x.t >= tUp);
      if (stop && stop.leg !== leg.id) decided++;
      neverBack(s, tUp, label);
      checkStop(s, tUp, label);
      n++;
    } finally {
      s.restore();
    }
  }
  assert.ok(n >= 16 && decided >= 16, `${n} runs, ${decided} decided by the job`);
});
