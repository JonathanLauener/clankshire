// W1 review fixes (fine collision, k > 1, and the dialog's text sizes):
// - settleRoute never ends on a blocked tile or goes through a blocked cell (a one-tile corridor with a crate);
//   player.settleTo walks its pieces; sync() records no blocked tile when the foot box is free.
// - nudge decides a gap at cell level: a thin fence in a tile's outer cells is no gap; a gap in a fence inside the
//   figure's own tile row still corrects the corner.
// - ui/dialog.js textSizes: ui.dialog sizes in logical pixels, a missing one falls back to ui.font_px x N.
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
    "export const settings = () => ({});",
    "export const spaces = () => [];",
  ].join("\n"),
  "gpui-kit": "export const div = () => ({}); export const image = () => ({});",
  "gpui-base": "export const v_flex = () => ({}); export const h_flex = () => ({}); export const Input = () => ({}); export class InputState {}",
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
const { makeGrid } = await import(SRC + "pure/grid.js");
const { tileCenter } = await import(SRC + "pure/motion.js");
const { footBox, boxAt, boxFree, cast, unit, plan, nudge, settleRoute, settleTarget } = await import(SRC + "pure/freemove.js");
const { createWorld, placePlayer } = await import(SRC + "state.js");
const { createInput } = await import(SRC + "input.js");
const { createPlayer } = await import(SRC + "player.js");
const { dialogStyle, textSizes } = await import(SRC + "ui/dialog.js");

const T = 32, K = 4, fb = footBox(T);
const close = (a, b, eps = 1e-6) => Math.abs(a - b) <= eps;

/** A grid of w x h cells (k = 4, tile 32); free(x, y) says which cells are free. */
function cells(w, h, free) {
  const rows = [];
  for (let y = 0; y < h; y++) {
    let r = "";
    for (let x = 0; x < w; x++) r += free(x, y) ? "." : "#";
    rows.push(r);
  }
  return { rows, grid: makeGrid(rows, K, T) };
}

function reaches(g, p, q) {
  const d = Math.hypot(q[0] - p[0], q[1] - p[1]);
  return d <= 1e-6 || cast(g, T, fb, p, unit([q[0] - p[0], q[1] - p[1]]), d).dist >= d - 1e-6;
}

// A corridor one tile high (cell rows 4-7) with a 16 x 8 px crate at cells (5, 7) and (6, 7): tile (1, 1) blocked.
const corridor = () => cells(24, 12, (x, y) => y >= 4 && y <= 7 && x >= 1 && x < 23 && !(y === 7 && (x === 5 || x === 6)));

test("settleRoute: the corridor with a crate gives a free tile and a way of straight pieces around the crate", () => {
  const { grid: g } = corridor();
  const p = [48, 50];
  assert.equal(g.free(1, 1), false);
  assert.ok(boxFree(g, T, boxAt(p, fb)));
  const r = settleRoute(g, T, fb, p);
  assert.ok(r, "a way exists");
  assert.ok(g.free(r.tile[0], r.tile[1]), JSON.stringify(r));
  assert.ok(r.path.length >= 1, "not straight: the crate is in the way");
  const pts = [p, ...r.path, tileCenter(T, r.tile)];
  for (let i = 1; i < pts.length; i++) assert.ok(reaches(g, pts[i - 1], pts[i]), `piece ${i} ${JSON.stringify(pts)}`);
  assert.deepEqual(settleTarget(g, T, fb, p), r.tile);
});

test("settleRoute: random fine maps (k 2..16) never give a blocked tile or a piece through a blocked cell (seeded)", () => {
  let a = 99;
  const rnd = () => ((a = (a * 1103515245 + 12345) % 2147483648) / 2147483648);
  let tot = 0, ways = 0;
  for (const k of [2, 4, 8, 16]) {
    for (let m = 0; m < 6; m++) {
      const tw = 10, th = 8, cw = tw * k, ch = th * k, dens = 0.01 + rnd() * 0.04;
      const rows = [];
      for (let y = 0; y < ch; y++) {
        let r = "";
        for (let x = 0; x < cw; x++) r += x < k || y < k || x >= cw - k || y >= ch - k || rnd() < dens ? "#" : ".";
        rows.push(r);
      }
      const g = makeGrid(rows, k, T);
      for (let i = 0; i < 250; i++) {
        const p = [T + rnd() * (tw - 2) * T, T + rnd() * (th - 2) * T];
        if (!boxFree(g, T, boxAt(p, fb))) continue;
        tot++;
        const r = settleRoute(g, T, fb, p);
        if (!r) continue;                          // an enclosed pocket: the figure stays
        assert.ok(g.free(r.tile[0], r.tile[1]), `k ${k} ${p} -> ${r.tile}`);
        const pts = [p, ...r.path, tileCenter(T, r.tile)];
        if (r.path.length) ways++;
        for (let j = 1; j < pts.length; j++) assert.ok(reaches(g, pts[j - 1], pts[j]), `k ${k} ${JSON.stringify(pts)}`);
      }
    }
  }
  assert.ok(tot > 2500 && ways > 50, `${tot} positions, ${ways} ways of several pieces`);
});

test("nudge (k = 4): a thin fence in the outer cell row of a free tile is no gap", () => {
  // the only blocked cells: row 8, x 4-7 (an 8 px fence across the top of tile (1, 2)); tiles (1, 1), (1, 2) free
  const { grid: g } = cells(16, 16, (x, y) => !(y === 8 && x >= 4 && x <= 7));
  assert.ok(g.free(1, 1) && g.free(1, 2));
  assert.equal(nudge(g, T, fb, [58, 63], [0, 1]), 0);
  const pl = plan(g, T, fb, [58, 63], [0, 1]);
  assert.ok(!pl || pl.kind !== "nudge" || plan(g, T, fb, pl.to, [0, 1]), JSON.stringify(pl));
});

test("nudge (k = 4): a gap in a fence inside the figure's own tile row still corrects the corner", () => {
  // a room of 7 x 5 tiles; a fence on cell row 8 (the top cell row of tile row 2) with a gap at cells 12..15
  const { grid: g } = cells(28, 20, (x, y) => x >= 4 && x < 24 && y >= 4 && y < 16 && !(y === 8 && !(x >= 12 && x <= 15)));
  const up = plan(g, T, fb, [100, 127], [0, -1]);
  assert.equal(up.kind, "move");
  assert.ok(close(up.to[1], 88), JSON.stringify(up));
  const nd = plan(g, T, fb, up.to, [0, -1]);
  assert.equal(nd && nd.kind, "nudge", JSON.stringify(nd));
  assert.ok(close(nd.to[0], 112), JSON.stringify(nd));
  const on = plan(g, T, fb, nd.to, [0, -1]);
  assert.equal(on.kind, "move");
  assert.ok(on.to[1] < 72, "through the gap: " + JSON.stringify(on));
});

/** The player on a k = 4 map in free mode, standing at the free position `pos`; jobs on a fake clock. */
function sim(rows, pos) {
  let NOW = 2_000_000;
  const realNow = Date.now;
  Date.now = () => NOW;
  const world = createWorld();
  const H = rows.length / K, W = rows[0].length / K;
  const map = { id: "m", tile: T, size: [W, H], collision_px: T / K, collision: rows, places: [] };
  map.grid = makeGrid(rows, K, T);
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
  const p = world.player;
  placePlayer(world, [Math.floor(pos[0] / T), Math.floor(pos[1] / T)], "down", "m");
  p.pos = [pos[0], pos[1]];
  view.player.reset();
  const run = (ms) => {
    const end = NOW + ms;
    for (let g = 0; g < 1000; g++) {
      let best = null;
      for (const [k, j] of jobs) if (j.t <= end && (!best || j.t < best[1].t)) best = [k, j];
      if (!best) break;
      jobs.delete(best[0]);
      NOW = Math.max(NOW, best[1].t);
      best[1].fn(NOW);
    }
    NOW = end;
    view.player.tick(NOW);
  };
  return { world, view, p, run, restore: () => { Date.now = realNow; } };
}

function switchTo(s, mode) {
  s.world.settings.movement = mode;
  s.view.player.settingsChanged("movement");
  s.run(3000);
}

/** Every leg of the trace keeps the foot box off blocked cells. */
function legsFree(s, g) {
  for (const x of s.view.player.dump().trace) {
    if (x.from == null || x.to == null) continue;
    for (let j = 0; j <= 32; j++) {
      const q = [x.from[0] + ((x.to[0] - x.from[0]) * j) / 32, x.from[1] + ((x.to[1] - x.from[1]) * j) / 32];
      assert.ok(boxFree(g, T, boxAt(q, fb)), `leg ${JSON.stringify(x)} at ${q}`);
    }
  }
}

for (const mode of ["grid", "corner", "snap"]) {
  test(`player (k = 4): free -> ${mode} in the corridor settles on a free anchor around the crate, nothing blocked entered`, () => {
    const { rows, grid: g } = corridor();
    const s = sim(rows, [48, 50]);
    try {
      switchTo(s, mode);
      const d = s.view.player.dump();
      assert.equal(s.p.leg, null, "settled");
      const t = s.p.tile;
      assert.ok(g.free(t[0], t[1]), `on a free tile ${t}`);
      assert.deepEqual(s.p.pos, tileCenter(T, t));
      assert.deepEqual(d.blocked_entered, []);
      assert.ok(d.trace.filter((x) => x.kind === "settle").length >= 2, "several pieces: " + JSON.stringify(d.trace));
      legsFree(s, g);
    } finally {
      s.restore();
    }
  });
}

test("player (k = 4): free -> grid where the nearest anchor is blocked but the box is free records nothing blocked", () => {
  // an open field with a crate at cells (5, 7) and (6, 7): tile (1, 1) blocked; at (32, 70) the box is free, the
  // foot tile (1, 2), the nearest anchor's tile (1, 1)
  const { rows, grid: g } = cells(16, 16, (x, y) => x >= 1 && y >= 1 && x < 15 && y < 15 && !(y === 7 && (x === 5 || x === 6)));
  assert.equal(g.free(1, 1), false);
  const s = sim(rows, [32, 70]);
  try {
    switchTo(s, "grid");
    assert.deepEqual(s.view.player.dump().blocked_entered, []);
    assert.equal(s.p.leg, null);
    assert.ok(g.free(s.p.tile[0], s.p.tile[1]), String(s.p.tile));
    legsFree(s, g);
  } finally {
    s.restore();
  }
});

test("dialog text sizes: ui.dialog values are logical pixels (x scale x zoom); without them ui.font_px x N", () => {
  const skin = { fontPx: 8, font: null, borderPx: 1, colors: {} };
  // platzhalter: no ui.dialog -> like the rest of the interface, font_px x N, whatever the display scale
  const none = dialogStyle({ ui: { font_px: 8 } }, skin);
  for (const N of [2, 3]) {
    assert.deepEqual(textSizes(none, N, 1.25), { ts: 8 * N, titleS: 8 * N, hintS: 8 * N });
  }
  // lager: 14 / 11 / 10 logical pixels -> 17.5 / 13.75 / 12.5 device pixels at scale 1.25, with N 2 and 3
  const lager = dialogStyle({ ui: { dialog: { text_px: 14, title_px: 11, hint_px: 10 } } }, skin);
  for (const N of [2, 3]) assert.deepEqual(textSizes(lager, N, 1.25), { ts: 17.5, titleS: 13.75, hintS: 12.5 });
  // only some keys: the missing ones fall back on their own
  const some = dialogStyle({ ui: { dialog: { text_px: 14 } } }, skin);
  assert.deepEqual(textSizes(some, 3, 1.25), { ts: 17.5, titleS: 24, hintS: 24 });
});
