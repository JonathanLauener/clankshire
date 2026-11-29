// N1 (G2 rework): the player's first frame after a door whose exit lies right under the interior's spawn. A G2 review
// found, with a key held down into such a door in movement mode free, the first frame after the map change 1 px
// under the spawn's anchor (8 of 10 tries). The situation is built here with the test maps of
// tests/fixtures/n1-door-down.json: player.js, input.js, portals.js and camera.js unchanged, a fake clock, the leg
// end and the fades as jobs, and a render (camera and the player's element as main.js and ui/figure.js draw them)
// some milliseconds after the map change, like the app's next frame. Run: node --test tests/e2e/n1_logic.test.mjs
// (also run by test_n1.py inside `python3 tools/e2e.py n1`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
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
const { tileCenter } = await import(SRC + "pure/motion.js");
const { createInput } = await import(SRC + "input.js");
const { createPlayer } = await import(SRC + "player.js");
const { createPortals, FADE_MS } = await import(SRC + "portals.js");
const { createCamera } = await import(SRC + "camera.js");
const { trackMotion, motionOf, jumpPos } = await import(SRC + "ui/figure.js");

const FIX = JSON.parse(readFileSync(new URL("../fixtures/n1-door-down.json", import.meta.url), "utf8"));
const ART = [301.4, 211.4];

/** The two test maps, the player on the outer map's default spawn, the real portals and camera. */
function makeSim(settings) {
  let NOW = 3_000_000;
  const realNow = Date.now;
  Date.now = () => NOW;
  const world = createWorld();
  for (const [id, m] of Object.entries(FIX.maps)) {
    world.maps[id] = Object.assign({ id, places: [] }, JSON.parse(JSON.stringify(m)));
    world.maps[id].grid = makeGrid(m.collision);
  }
  world.mapId = "aussen";
  world.map = world.maps.aussen;
  world.settings = Object.assign({ movement: "free", free_drift_after_s: 0, sit_after_s: 0 }, settings);
  const jobs = new Map();
  let seq = 0;
  const engine = {
    sched: { at(k, t, fn) { jobs.set(k, { t, fn }); }, cancel(k) { jobs.delete(k); } },
    emit() {}, key() { return false; }, panelFocus() { return null; }, openPanel() {}, closePanel() {},
    error(where, e) { throw new Error(`${where}: ${e}`); },
    after(ms, fn) {
      const k = `after${++seq}`;
      jobs.set(k, { t: NOW + ms, fn });
      return { cancel() { jobs.delete(k); } };
    },
  };
  const view = { world, engine, assets: null, settle() {}, error(w, e) { throw new Error(`${w}: ${e}`); } };
  view.portals = createPortals(view);
  view.input = createInput(view);
  view.player = createPlayer(view);
  const cam = createCamera(view);
  view.cameraCtl = cam;
  const sp = world.maps.aussen.spawns.default;
  placePlayer(world, [sp[0], sp[1]], sp[2], "aussen");
  view.player.reset();
  const cx = { timer: { every() { return { cancel() {} }; }, after() { return { cancel() {} }; } }, spawn() {}, notify() {} };
  let tick = NOW + 500;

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

  /** A render as main.js draws it: player.frame, the camera's segment, the player's element. */
  function render() {
    const p = world.player;
    view.player.frame(NOW, ART);
    const seg = cam.frame(world, ART, NOW);
    const jumpNow = !!(p.jump && p.jump.frame != null && p.jump.frame === seg.frame);
    p.mirror = p.mirror || { ch: [null, null], frame: null };
    trackMotion(p.mirror, jumpNow ? jumpPos(p, NOW) : targetOf(p), jumpNow ? 0 : motionOf(p).duration, NOW, seg.frame,
      !!p.leg && !jumpNow, jumpNow ? `jump${p.jump.id}` : p.leg ? `leg${p.leg.id}` : "rest");
    return { t: NOW, map: world.mapId, fig: p.mirror.value.slice(), jump: jumpNow };
  }

  return {
    world, view,
    get now() { return NOW; },
    runUntil,
    key(kind, key, run) {
      const e = { key, keystroke: key, modifiers: { shift: !!run }, is_held: false };
      if (kind === "P") view.input.keyDown(e, cx, "key");
      else view.input.keyUp(e, cx, "key");
    },
    shift(on) { view.input.modifiers({ modifiers: { shift: on } }, cx); },
    render,
    teleports() { return view.player.trace.filter((x) => x.jump && x.why === "teleport").map((x) => x.jump); },
    restore() { Date.now = realNow; },
  };
}

/** Holds s from the outer map's spawn into the door; renders every 1000/60 ms from `phase`, and in the frame after
 *  each map change only `late` ms after it (the app's next frame). -> the first frame drawn on the interior */
function tryOnce(phase, late, run) {
  const s = makeSim({});
  try {
    s.render();
    if (run) s.shift(true);
    s.key("P", "s", run);
    const T0 = s.now;
    let next = T0 + phase;
    const first = [];
    // small steps, so that the map change is seen at its own time; frames every 1000/60 ms until then
    for (let t = T0; t < T0 + 5000 && !first.length; t += 0.25) {
      s.runUntil(t);
      const tp = s.teleports().find((j) => j.map === "aussen/haus");
      if (tp) {                                  // the app's next frame comes `late` ms after the map change
        s.runUntil(Math.max(s.now, tp.t0 + late));
        first.push({ r: s.render(), tp });
        break;
      }
      if (t >= next) {
        s.render();
        next += 1000 / 60;
      }
    }
    assert.ok(first.length, "never reached the interior");
    return first[0];
  } finally {
    s.restore();
  }
}

test("fixture: the door is entered only walking down, the interior's exit lies right under its spawn", () => {
  const out = FIX.maps.aussen, inn = FIX.maps["aussen/haus"];
  const door = out.portals[0].at;
  assert.equal(out.collision[door[1] - 1][door[0]], ".");
  assert.equal(out.collision[door[1]][door[0] - 1] + out.collision[door[1]][door[0] + 1] + out.collision[door[1] + 1][door[0]], "###");
  const sp = inn.spawns[out.portals[0].spawn], exit = inn.portals[0].at;
  assert.deepEqual([exit[0], exit[1]], [sp[0], sp[1] + 1]);
});

test("a door entered walking down: the first frame on the interior stands on the spawn's anchor (key held, walk and run)", () => {
  const T = FIX.maps["aussen/haus"].tile;
  const sp = FIX.maps["aussen/haus"].spawns.tuer;
  const anchor = tileCenter(T, [sp[0], sp[1]]);
  const bad = [];
  let n = 0;
  for (const run of [false, true]) {
    for (let k = 0; k < 10; k++) {
      for (const late of [1, 4, 8, 12, 16, 24, 33]) {
        const f = tryOnce(1 + k * 1.6, late, run);
        n++;
        assert.equal(f.r.map, "aussen/haus");
        assert.ok(f.r.jump, "the first frame on the interior is the jump frame");
        const dx = f.r.fig[0] - anchor[0], dy = f.r.fig[1] - anchor[1];
        if (Math.abs(dx) > 1e-6 || Math.abs(dy) > 1e-6) bad.push(`${run ? "run" : "walk"} phase ${k} late ${late} ms: ${dx},${dy}`);
      }
    }
  }
  assert.deepEqual(bad, [], `${bad.length} of ${n} first frames off the spawn's anchor`);
});

test("the leg out of the spawn still ends and leads out through the exit (held key, nothing kept waiting)", () => {
  const s = makeSim({});
  try {
    s.render();
    s.key("P", "s");
    const T0 = s.now;
    for (let t = T0; t < T0 + 4000; t += 1000 / 60) {
      s.runUntil(t);
      s.render();
    }
    const maps = s.teleports().map((j) => j.map);
    assert.deepEqual(maps.slice(0, 2), ["aussen/haus", "aussen"], `teleports ${maps.join(",")}`);
    assert.ok(FADE_MS > 0);
  } finally {
    s.restore();
  }
});
