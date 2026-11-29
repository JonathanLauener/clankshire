// camera.js (G2 rework 4): the camera follows the drawn figure on both axes in the same time. A leg's whole camera
// way is declared in the render that starts the figure's transition: per axis its own durations, and a wait at a
// map edge as two nested layers (camera layer + wait layer, ui/world.js) whose sum stands until the drawn figure
// crosses the clamp line and then moves with it, natively, without a render at the crossing. The camera's
// wake-up job may come late (debug:set:camera_wake_late; a slow frame under load) without moving the picture.
// GPUI is modelled here on its own (gpui-kit motion.rs transition_with_status: f32 device pixels, the same target
// keeps the running transition, a target equal to its start shortens it, "reversing"), not by camera.js' mirrors;
// every check also asserts that the mirrors (the dump) show what this model draws.
import { test } from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";

// ui/figure.js imports the app's "gpui-kit", which does not exist in node (nothing here draws).
registerHooks({
  resolve(spec, ctx, next) {
    if (spec === "gpui-kit") {
      return { url: "data:text/javascript," + encodeURIComponent("export const div = () => ({}); export const image = () => ({});"), shortCircuit: true };
    }
    return next(spec, ctx);
  },
});

const SRC = new URL("../../mod/clankshire/src/", import.meta.url).href;
const { createCamera } = await import(SRC + "camera.js");
const { trackMotion, motionOf, jumpPos } = await import(SRC + "ui/figure.js");
const { targetOf } = await import(SRC + "state.js");

const TILE = 32;
const ART = [470, 510.99998474121094];            // the window of the e2e runs (half width): halves not whole
const SPEED = 4.5 * TILE / 1000;                   // px per ms
const K = 2;                                       // device px per art px (N = 2, zoom 1, scale 1)
const f32 = Math.fround;

/** One left/top of one element in GPUI (motion.rs transition_with_status, linear), declared in art px. */
class Gpui {
  constructor() { this.s = null; }
  declare(art, durMs, now) {
    const target = f32(-art * K), dur = Math.max(0, durMs);
    const s = this.s;
    if (!s) { this.s = { from: target, target, start: now, rf: 1, dur }; return; }
    if (dur === 0) {
      if (s.from !== target || s.target !== target) this.s = { from: target, target, start: now, rf: 1, dur: 0 };
      return;
    }
    const k = this.k(now);
    const sampled = f32(s.from + f32(f32(s.target - s.from) * k));
    if (s.target !== target) {
      const rf = target === s.from ? Math.min(1, Math.max(0, k * s.rf + (1 - s.rf))) : 1;
      this.s = { from: sampled, target, start: now, rf, dur: dur * rf };
    }
  }
  k(now) {
    const s = this.s;
    return s.dur === 0 || now - s.start >= s.dur ? 1 : f32((now - s.start) / s.dur);
  }
  at(now) {
    const s = this.s;
    return -f32(s.from + f32(f32(s.target - s.from) * this.k(now))) / K;
  }
}

/** A world of 60 x 34 tiles (the lager's size), the player standing at pos, and a scheduler that records jobs. */
function setup(pos, art = ART) {
  const jobs = new Map();
  const world = { mapId: "m", map: { tile: TILE, size: [60, 34] }, settings: {},
    player: { mapId: "m", pos: pos.slice(), leg: null, jump: null } };
  const view = { engine: { sched: { at(k, t, fn) { jobs.set(k, { t, fn }); }, cancel(k) { jobs.delete(k); } } } };
  const cam = createCamera(view);
  const g = { c: [new Gpui(), new Gpui()], w: [new Gpui(), new Gpui()], f: [new Gpui(), new Gpui()] };
  return { world, cam, jobs, p: world.player, g, art: art.slice() };
}

/** A render as main.js, ui/world.js and ui/figure.js do it: the camera's segment (both layers per axis to GPUI),
 *  then the player's element. */
function render(s, t, art) {
  if (art) s.art = art.slice();
  const p = s.p;
  const seg = s.cam.frame(s.world, s.art, t);
  for (let i = 0; i < 2; i++) {
    s.g.c[i].declare(seg.cam[i], seg.camDur[i], t);
    s.g.w[i].declare(seg.wait[i], seg.waitDur[i], t);
  }
  const jumpNow = !!(p.jump && p.jump.frame != null && p.jump.frame === seg.frame);
  p.mirror = p.mirror || { ch: [null, null], frame: null };
  const decl = jumpNow ? `jump${p.jump.id}` : p.leg ? `leg${p.leg.id}` : "rest";
  const dur = jumpNow ? 0 : motionOf(p).duration;
  const tg = trackMotion(p.mirror, jumpNow ? jumpPos(p, t) : targetOf(p), dur, t, seg.frame, !!p.leg && !jumpNow, decl);
  for (let i = 0; i < 2; i++) s.g.f[i].declare(tg[i], dur, t);
  return seg;
}

/** Where GPUI draws figure and camera at t from the last render's declarations (no render at t); the camera's
 *  mirrors (dump) must show the same. */
function drawnAt(s, t) {
  const cam = [0, 1].map((i) => s.g.c[i].at(t) + s.g.w[i].at(t));
  const mirror = s.cam.layersAt(t, s.cam.frames);
  assert.ok(mirror && Math.abs(mirror[0] - cam[0]) < 1e-3 && Math.abs(mirror[1] - cam[1]) < 1e-3,
    `mirror ${mirror} against GPUI ${cam} at ${t}`);
  return { fig: [s.g.f[0].at(t), s.g.f[1].at(t)], cam };
}

/** The camera for a figure drawn at fig, not rounded (Spec 02 §6): clamp(fig - view / 2) to [0, floor(map - view)]. */
function ideal(fig, art = ART) {
  return [0, 1].map((i) => Math.min(Math.floor(60 * TILE * (i ? 34 / 60 : 1) - art[i]), Math.max(0, fig[i] - art[i] / 2)));
}

function leg(s, id, to, t0, from = s.p.pos, extra = {}) {
  const dist = Math.hypot(to[0] - from[0], to[1] - from[1]);
  s.p.pos = from.slice();
  s.p.leg = Object.assign({ id, from: from.slice(), to: to.slice(), t0, dur: dist / SPEED }, extra);
  return s.p.leg;
}

const posAt = (l, t) => [0, 1].map((i) => l.from[i] + (l.to[i] - l.from[i]) * Math.max(0, Math.min(1, (t - l.t0) / l.dur)));

/** Samples figure and camera every ms from a to b: the largest distance of the camera from ideal(figure). */
function worst(s, a, b, step = 1) {
  let w = 0;
  for (let t = a; t <= b; t += step) {
    const d = drawnAt(s, t);
    const want = ideal(d.fig, s.art);
    w = Math.max(w, Math.abs(d.cam[0] - want[0]), Math.abs(d.cam[1] - want[1]));
  }
  return w;
}

/** Renders as the app makes them: the camera's wake-up job and frames every `every` ms, from the render at `from`
 *  until t (not at t). Between renders GPUI draws the last declarations: s.dev collects the largest distance of the
 *  camera from ideal(figure) from s.devFrom on (and the mirrors are checked against GPUI). -> the last render's time */
function until(s, from, t, every = 125) {
  let last = from;
  const check = (a, b) => {
    for (let x = Math.max(a, s.devFrom ?? Infinity); x < b; x += 0.5) {
      const d = drawnAt(s, x), want = ideal(d.fig, s.art);
      s.dev = Math.max(s.dev || 0, Math.abs(d.cam[0] - want[0]), Math.abs(d.cam[1] - want[1]));
      if (s.edge) s.beyond = Math.max(s.beyond || 0, d.cam[1] - s.edge(x));
    }
  };
  for (;;) {
    const j = s.jobs.get("camera");
    const tn = Math.min(j ? j.t : Infinity, last + every);
    if (tn >= t) break;
    check(last, tn);
    if (j && j.t === tn) s.jobs.delete("camera");
    render(s, tn);
    last = tn;
  }
  check(last, t);
  return last;
}

test("out of the edge zone: the camera stands until the drawn figure crosses the clamp line, then moves with it (no render needed)", () => {
  const s = setup([368, 927]);                     // 94.5 px below the bottom clamp line (832.5)
  render(s, 0);                                    // first render: the camera jumps to 577
  render(s, 50);
  const l = leg(s, 1, [368, 336], 100);            // up, out of the zone and on
  const seg = render(s, 103);                      // the leg's first render (3 ms lag)
  assert.equal(seg.phase, "wait");
  assert.equal(seg.y, 577);                        // the dump shows where it stands
  const cross = 103 + (927 - (577 + ART[1] / 2)) / SPEED;
  assert.ok(Math.abs(seg.wake - cross) < 1e-6, `wake ${seg.wake}, crossing ${cross}`);
  // No other render: GPUI draws both layers from the transitions declared at 103.
  const d0 = drawnAt(s, cross - 100), d1 = drawnAt(s, cross + 200);
  assert.ok(Math.abs(d0.cam[1] - 577) < 1e-3, `stands: ${d0.cam}`);
  assert.ok(Math.abs(d1.cam[1] - (577 - 200 * SPEED)) < 0.5, `moves with the figure: ${d1.cam}, figure ${d1.fig}`);
  // Within half a pixel of the drawn figure all the way (the end is the whole pixel 81 for 80.5).
  assert.ok(worst(s, 103, 103 + l.dur + 50) <= 0.5 + 1e-3);
});

test("the camera's wake-up 40 ms late (a slow frame): the camera was already moving, nothing trails the figure", () => {
  for (const late of [0, 40, 120]) {
    const s = setup([368, 927]);
    s.world.settings.camera_wake_late = late;
    render(s, 0);
    render(s, 50);
    const l = leg(s, 1, [368, 336], 100);
    const seg = render(s, 103);
    const wake = seg.wake;
    // Renders of the walk animation before the wake-up comes (they re-declare the same segment).
    for (let t = 150; t < wake + late; t += 125) render(s, t);
    const woke = render(s, wake + late + 1);
    assert.equal(woke.phase, "move", `late ${late}`);
    const d = drawnAt(s, wake + late + 1);
    assert.ok(Math.abs(d.cam[1] - ideal(d.fig)[1]) <= 0.5, `late ${late}: drawn ${d.cam}, wanted ${ideal(d.fig)}`);
    // From then on the wait layer goes back to 0 in the same time as the camera layer: the sum stays on the way.
    assert.ok(worst(s, wake + late + 1, 103 + l.dur + 50) <= 0.5 + 1e-3, `late ${late}`);
    s.p.pos = l.to.slice();
    s.p.leg = null;
    const restSeg = render(s, 103 + l.dur + 100);
    assert.deepEqual(restSeg.drawn, [restSeg.x, restSeg.y]);
    assert.ok(Number.isInteger(restSeg.x) && Number.isInteger(restSeg.y), `at rest ${restSeg.x}, ${restSeg.y}`);
    assert.ok(Math.abs(s.cam.mirrorW.value[1]) < 1e-9, `wait layer at rest ${s.cam.mirrorW.value}`);
  }
});

test("a turn inside the zone and a stop after the crossing: the camera never lies behind the drawn figure's way", () => {
  // The case of the suite: up across the clamp line, back down shortly after, stop; with the wake-up late.
  const s = setup([368, 927]);
  s.world.settings.camera_wake_late = 40;
  render(s, 0);
  render(s, 50);
  const up = leg(s, 1, [368, 336], 100);
  render(s, 103);
  const cross = 103 + (927 - (577 + ART[1] / 2)) / SPEED;
  render(s, cross + 30);                           // a render before the late wake-up
  const tTurn = cross + 160;
  const down = leg(s, 2, [368, 1023], tTurn, [368, 927 - (tTurn - 100) * SPEED]);
  render(s, tTurn + 8);
  const d = drawnAt(s, tTurn + 120);
  const want = ideal(d.fig);
  assert.ok(Math.abs(d.cam[1] - want[1]) <= 0.5, `after the turn: camera ${d.cam}, figure ${d.fig}`);
  assert.ok(worst(s, tTurn + 8, tTurn + 300) <= 0.5 + 1e-3);
  assert.ok(down.dur > 0 && up.dur > 0);
});

test("each axis its own duration: a diagonal into a corner needs no cut, the camera follows without a wake-up", () => {
  const s = setup([1500, 700]);
  render(s, 0);
  render(s, 50);
  const l = leg(s, 1, [1900, 1060], 100);          // down-right: x and y reach their clamp lines at different times
  const seg = render(s, 101);
  assert.equal(seg.phase, "move");
  assert.equal(seg.wake, null, "no cut, no wake-up");
  assert.ok(seg.camDur[0] !== seg.camDur[1], `per axis: ${seg.camDur}`);
  assert.ok(worst(s, 101, 101 + l.dur + 50) <= 0.5 + 1e-3);
  const end = drawnAt(s, 101 + l.dur + 50).cam;
  assert.deepEqual(end, [1920 - 470, 577], "the far clamp lines are whole: floor(map - view)");
});

test("the far clamp line is floor(map - view) while moving too: never past the place the camera rests at", () => {
  const s = setup([368, 700]);
  render(s, 0);
  render(s, 50);
  const l = leg(s, 1, [368, 1023], 100);           // down into the bottom zone
  render(s, 101);
  let top = 0;
  for (let t = 101; t <= 101 + l.dur + 20; t += 1) top = Math.max(top, drawnAt(s, t).cam[1]);
  assert.equal(top, 577, `the camera went to ${top}`);
});

test("a target GPUI would shorten (back onto the running transition's start) is moved by a thousandth; at rest the whole value comes with duration 0", () => {
  const s = setup([800, 800], [320, 240]);
  s.world.map.size = [100, 100];
  render(s, 0);
  s.p.leg = { id: 1, from: [800, 800], to: [900, 800], t0: 5, dur: 1000 };
  render(s, 10);
  s.p.pos = [849, 800];                            // back onto the start: 640 is the camera layer's own start
  s.p.leg = { id: 2, from: [849, 800], to: [800, 800], t0: 495, dur: 490 };
  const back = render(s, 505);
  assert.ok(Math.abs(back.cam[0] - 640.002) < 1e-9 && back.wait[0] === 0, `${back.cam}, ${back.wait}`);
  assert.ok(Math.abs(back.x - 640.002) < 1e-9, String(back.x));
  s.p.pos = [800, 800];
  s.p.leg = null;
  const rest = render(s, 986);                     // the camera still has 9 ms to go there: kept, then whole
  assert.equal(rest.wake, 996);
  const whole = render(s, 996);
  assert.equal(whole.x, 640);
  assert.deepEqual(whole.drawn, [640, 680], "drawn whole in the render that gives way");
  assert.deepEqual([whole.camDur[0], whole.waitDur[0]], [0, 0]);
  assert.deepEqual([whole.cam[0], whole.wait[0]], [640, 0]);
  assert.equal(whole.wake, null);
  assert.ok(worst(s, 505, 1100) <= 0.5 + 1e-3);
});

// ---- review of G2 rework 4 -----------------------------------------------------------------------------------

test("a stop or a turn back into the zone while the camera waits: GPUI keeps the sum where it stands (no reversing of one layer)", () => {
  // Review: the rest plan declared 577 and 0, the starts of both running layers; GPUI shortened each by its own
  // progress and threw the camera up to 47 px past the map edge and back within a few ms (any frame rate > 60 Hz).
  for (const [tStop, turn] of [[160, false], [300, false], [500, false], [300, true], [700, true]]) {
    const s = setup([368, 927]);
    render(s, 0);
    render(s, 50);
    leg(s, 1, [368, 336], 100);
    assert.equal(render(s, 103).phase, "wait");
    for (let t = 228; t < tStop; t += 125) render(s, t);
    const fig = drawnAt(s, tStop).fig;
    if (turn) leg(s, 2, [368, 1023], tStop - 7, posAt(s.p.leg, tStop - 7));
    else leg(s, 2, [368, Math.floor(fig[1])], tStop, fig, { still: true });   // the stop: forward onto the pixel
    render(s, tStop);
    for (let t = tStop; t <= tStop + 40; t += 0.25) {
      const c = drawnAt(s, t).cam[1];
      assert.ok(Math.abs(c - 577) < 0.01, `${turn ? "turn" : "stop"} at ${tStop}: GPUI camera ${c} at +${t - tStop} ms`);
    }
  }
});

test("the window gets taller while the camera waits at the bottom edge: at the new clamp line within STAND_MS, never beyond it", () => {
  // Review: the wait froze the sum at the old clamp line (577) for 1.4 s, 89 px beyond the new one (488).
  const s = setup([368, 927]);
  render(s, 0);
  render(s, 50);
  const l = leg(s, 1, [368, 336], 100);
  render(s, 103);
  const art2 = [470, 600];
  const seg = render(s, 200, art2);
  assert.equal(seg.y, 488, "the dump: it stands on the new clamp line");
  assert.ok(drawnAt(s, 200 + 16).cam[1] <= 488 + 1e-3, "there within STAND_MS");
  s.edge = () => 488;                              // from then on never beyond the new map edge ...
  s.devFrom = 220;                                 // ... and with the figure again
  until(s, 200, 103 + l.dur + 100);
  assert.ok(s.beyond <= 1e-3, `beyond the map edge by ${s.beyond}`);
  assert.ok(s.dev <= 0.5 + 1e-3, `camera ${s.dev} px off the drawn figure`);
});

test("back into the zone and out again while the wait layer still runs: both layers of an axis start afresh together", () => {
  // Review (layer_race.py, race_model.mjs): the wait layer kept a transition to 0 ending 14 ms later (same target)
  // while the camera layer took a new one of 3.4 s: the camera jumped 21 px ahead of the figure and went back at
  // the stop.
  const line = 577 + ART[1] / 2;
  for (const delta of [6, 10]) {
    for (let gap = 5; gap <= 70; gap += 3) {
      const s = setup([368, 991]);
      render(s, 0);
      render(s, 40);
      let l = leg(s, 1, [368, 100], 100);
      render(s, 105);
      s.devFrom = 105;
      const t1 = 105 + (991 - line) / SPEED + delta / SPEED;
      until(s, 105, t1);
      l = leg(s, 2, [368, 1023], t1 - 5, posAt(l, t1 - 5));
      render(s, t1);
      const t2 = t1 + gap;
      until(s, t1, t2);
      leg(s, 3, [368, 100], t2 - 5, posAt(l, t2 - 5));
      render(s, t2);
      until(s, t2, t2 + 400);
      assert.ok(s.dev <= 0.5 + 1e-3, `delta ${delta} gap ${gap}: camera ${s.dev.toFixed(2)} px off the drawn figure`);
    }
  }
});

test("a new long leg towards the clamp line the running camera transition already goes to: it takes the leg's timing", () => {
  // Review: both layers kept a transition to the clamp line that ended 16 ms later (EARLY_SLACK) while the new leg
  // (along the edge, a few px across) reached the line only 1.7 s later: the camera stood up to 1.6 px ahead.
  for (const left of [16, 10, 30]) {
    const s = setup([368, 760]);
    render(s, 0);
    render(s, 50);
    const l1 = leg(s, 1, [368, 900], 100);         // down into the zone: the camera moves to 577 until the crossing
    const seg1 = render(s, 101);
    const t2 = 101 + seg1.camDur[1] - left;        // `left` ms before the camera gets there
    const at = posAt(l1, t2 - 1);
    const l2 = leg(s, 2, [at[0] + 274, at[1] + 2.5], t2 - 1, at);   // along the edge, crossing the line at the end
    render(s, t2);
    const w = worst(s, t2, t2 + l2.dur + 50);
    assert.ok(w <= 0.5 + 1e-3, `${left} ms left: camera ${w.toFixed(2)} px off the drawn figure`);
  }
});

test("a new leg whose target on one axis the figure's running transition reaches in a few ms: the camera arrives with the figure", () => {
  // Review fuzz (fuzz.mjs, seed 3): ui/figure.js keeps a transition of the same target that is about to end (GPUI
  // goes on with it); the camera planned the catch-up across over the whole new leg and stood 0.64 px off the figure.
  for (const left of [2, 6, 12]) {
    const s = setup([986.42, 489.19]);
    render(s, 0);
    render(s, 50);
    const l1 = leg(s, 1, [953.19, 522.43], 100);   // down-left
    render(s, 108);                                // 8 ms lag: GPUI's transition ends 8 ms after the leg
    const t2 = 108 + l1.dur - left;
    const l2 = leg(s, 2, [730.27, 522.43], t2 - 1, posAt(l1, t2 - 1));   // left, the same y: kept on y
    render(s, t2);
    s.devFrom = t2;
    until(s, t2, t2 + l2.dur + 50);
    assert.ok(s.dev <= 0.5 + 1e-3, `${left} ms left: camera ${s.dev.toFixed(2)} px off the drawn figure`);
  }
});
