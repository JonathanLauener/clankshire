// ui/figure.js figureMotion (B1 rework 1, review b1v1): what the element of a figure other than the player declares.
// An element not drawn in the previous render is new to GPUI, which takes its first value at once; GPUI is modelled
// here on its own (gpui-kit motion.rs: the first value at once, duration 0 at once, a new target transitions from the
// value drawn at that instant, the same target keeps the running transition whatever the duration).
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
const F = await import(SRC + "ui/figure.js");
const { posOf } = await import(SRC + "state.js");

/** One element's left (x) or top (y) in GPUI, by the rules above. */
class Gpui {
  constructor() { this.s = null; this.frame = null; }
  declare(v, dur, now, frame) {
    if (this.frame !== frame - 1) this.s = null;            // not drawn in the previous render: state dropped
    this.frame = frame;
    const s = this.s;
    if (!s || dur <= 0) { this.s = { from: v, target: v, start: now, dur: 0 }; return; }
    if (v === s.target) return;                                // the same target: GPUI goes on
    this.s = { from: this.at(now), target: v, start: now, dur };
  }
  at(now) {
    const s = this.s;
    const k = s.dur > 0 ? Math.max(0, Math.min(1, (now - s.start) / s.dur)) : 1;
    return s.from + (s.target - s.from) * k;
  }
}

/** A figure on a straight leg west: 13 tiles of 32 px at 3 tiles/s from t0. */
function walker(t0) {
  const from = [22 * 32 + 16, 29 * 32 + 31], to = [9 * 32 + 16, 29 * 32 + 31];
  const dur = (13 / 3) * 1000;
  return { id: "mira", pos: from.slice(), leg: { from, to, t0, dur, tile: [9, 29] }, mapId: "lager" };
}

function draw(fig, g, now, frame) {
  const mo = F.figureMotion(fig, { now, camera: { frame } }, "fig");
  g.declare(mo.to[0], mo.lin.duration, now, frame);
  return mo;
}

test("figureMotion: a figure that comes into a render mid-leg is drawn where it is, then walks the rest of the leg", () => {
  assert.equal(typeof F.figureMotion, "function", "ui/figure.js exports figureMotion");
  const T0 = 1_000_000;
  const fig = walker(T0);
  const g = new Gpui();
  // The player comes onto this map 1.5 s into the leg: render 40 is the first that draws the figure.
  const t1 = T0 + 1500;
  const mo = draw(fig, g, t1, 40);
  assert.equal(mo.fresh, true);
  assert.equal(mo.follow, true, "a walking figure asks for the next render at once");
  assert.equal(mo.lin.duration, 0);
  assert.deepEqual(mo.to, posOf(fig, t1));
  assert.ok(Math.abs(g.at(t1) - posOf(fig, t1)[0]) < 1e-9, "drawn at its logical place, not at the leg's end");
  // A second call in the same render (the tag asks too, as "tag": its own element) gives the same answer.
  assert.deepEqual(F.figureMotion(fig, { now: t1 + 3, camera: { frame: 40 } }, "fig"), mo);
  // The next render (asked for at once): the rest of the leg in the time left until its end.
  const t2 = t1 + 16;
  const m2 = draw(fig, g, t2, 41);
  assert.equal(m2.fresh, false);
  assert.equal(m2.follow, false);
  assert.deepEqual(m2.to, fig.leg.to);
  assert.ok(Math.abs(m2.lin.duration - (T0 + fig.leg.dur - t2)) < 1e-9, "the time left, not the whole duration");
  // Later renders declare the leg as before; GPUI keeps its transition: drawn on the logical place to the end, behind
  // it at most by the way of the 16 ms between the two renders (shrinking to 0 at the leg's end).
  const lag = (fig.leg.from[0] - fig.leg.to[0]) / fig.leg.dur * (t2 - t1);
  for (let k = 1; k <= 20; k++) {
    const t = t2 + k * 150;
    const m = draw(fig, g, t, 41 + k);
    assert.deepEqual(m.to, fig.leg.to);
    assert.ok(Math.abs(g.at(t) - posOf(fig, t)[0]) <= lag + 1e-9, `render ${41 + k}: drawn ${g.at(t)}, logical ${posOf(fig, t)[0]}`);
  }
  assert.ok(Math.abs(g.at(T0 + fig.leg.dur) - fig.leg.to[0]) < 1e-9, "at the leg's end on time");
});

test("figureMotion: drawn in every render: as before (leg.to with the leg's duration); standing: no next render", () => {
  const T0 = 2_000_000;
  const fig = walker(T0);
  fig.drawState = { fig: { frame: 9, freshFrame: 3, out: null } };     // drawn in render 9, new long ago
  const mo = F.figureMotion(fig, { now: T0 + 5, camera: { frame: 10 } }, "fig");
  assert.deepEqual(mo.to, fig.leg.to);
  assert.equal(mo.lin.duration, fig.leg.dur);
  assert.equal(mo.fresh, false);
  const still = { id: "edda", pos: [100, 200], leg: null, mapId: "lager" };
  const s1 = F.figureMotion(still, { now: T0, camera: { frame: 10 } }, "fig");
  assert.deepEqual([s1.to, s1.lin.duration, s1.fresh, s1.follow], [[100, 200], 0, true, false], "new, standing");
  const s2 = F.figureMotion(still, { now: T0 + 20, camera: { frame: 11 } }, "fig");
  assert.deepEqual([s2.to, s2.lin.duration, s2.fresh], [[100, 200], F.STAND_MS, false]);
  // Not drawn for a while (the player was on another map): new again.
  const s3 = F.figureMotion(still, { now: T0 + 900, camera: { frame: 30 } }, "fig");
  assert.equal(s3.fresh, true);
  // Without a render number: as before.
  const s4 = F.figureMotion(walker(T0), { now: T0 + 5 }, "fig");
  assert.deepEqual([s4.to, s4.lin.duration, s4.fresh], [walker(T0).leg.to, walker(T0).leg.dur, false]);
});

test("figureMotion: a figure out of a door onto the shown map walks in from the spawn; the tag follows its own element", () => {
  const T0 = 3_000_000;
  const fig = { id: "bruno", pos: [22 * 32 + 16, 29 * 32 + 31], leg: null, mapId: "lager" };
  fig.drawState = { fig: { frame: 5, freshFrame: 1, out: null }, tag: { frame: 5, freshFrame: 1, out: null } };  // inside before
  const g = new Gpui();
  fig.leg = { from: fig.pos.slice(), to: [30 * 32 + 16, 29 * 32 + 31], t0: T0, dur: 8000 / 3, tile: [30, 29] };
  const m1 = draw(fig, g, T0 + 4, 50);
  assert.deepEqual([m1.fresh, m1.follow, m1.lin.duration], [true, true, 0]);
  assert.ok(Math.abs(g.at(T0 + 4) - posOf(fig, T0 + 4)[0]) < 1e-9, "at the spawn (where it is), not at the leg's end");
  const tag = F.figureMotion(fig, { now: T0 + 4, camera: { frame: 50 } }, "tag");
  assert.deepEqual([tag.to, tag.lin.duration, tag.follow], [posOf(fig, T0 + 4), 0, true]);
  const m2 = draw(fig, g, T0 + 20, 51);
  assert.ok(Math.abs(m2.lin.duration - (fig.leg.dur - 20)) < 1e-9);
  assert.ok(Math.abs(g.at(T0 + 1000) - posOf(fig, T0 + 1000)[0]) < 1.6, "behind by at most the way of 16 ms");
  // The dump's log of the element: the new element and the rest of the leg.
  const log = fig.declLog;
  assert.deepEqual(log.map((x) => [x.frame, x.fresh, x.dur]), [[50, true, 0], [51, false, Math.round(fig.leg.dur - 20)]]);
});
