// Engine, walking and world state outside the app (A3): the parts of mod/clankshire/src/ that import neither herdr nor
// gpui (engine.js, walk.js, state.js). Run: node --test tests/e2e/engine.test.mjs (also run by test_engine.py
// inside `python3 tools/e2e.py`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { Engine, MAX_ERRORS } from "../../mod/clankshire/src/engine.js";
import { createWorld, makeFigure, addFigure, setMap, tileOf } from "../../mod/clankshire/src/state.js";
import { walkPath, walkTo, stopWalk } from "../../mod/clankshire/src/walk.js";

const OPEN = [".....", ".....", ".....", ".....", "....."];
const WALL = ["..#..", "..#..", "..#..", "..#..", "....."];   // the way from (0,2) to (4,2) goes round below

function world() {
  const w = createWorld();
  w.manifest = {
    maps: {
      field: { tile: 32, size: [5, 5], collision: OPEN },
      inner: { tile: 16, size: [5, 5], collision: WALL },
    },
  };
  setMap(w, null, "field");
  return w;
}

function engine(w, extra = {}) {
  const calls = { focusMap: 0, settle: 0, onPanel: [] };
  const eng = new Engine(w, Object.assign({
    walk: walkPath, walkTo, stop: stopWalk,
    onPanel: (what, id) => calls.onPanel.push(`${what}:${id}`),
    focusMap: () => calls.focusMap++,
    settle: () => calls.settle++,
  }, extra));
  return { eng, calls };
}

const types = (eng) => eng.events.map((e) => e.type);

test("ctx reaches the engine: panels, jobs, focus, settle", () => {
  const w = world();
  const { eng, calls } = engine(w);
  const keys = ["openPanel", "closePanel", "after", "focusMap", "settle", "emit", "sfx", "walkTo", "redraw"];
  for (const k of keys) assert.equal(typeof eng.ctx[k], "function", k);
  // A system opens a panel on an event (B3: the dialog box on player.interact).
  eng.addSystem({
    id: "opener",
    onEvent(evt) {
      if (evt.type === "player.interact") this.ctx.openPanel("box", evt.data);
    },
    init(ctx) { this.ctx = ctx; },
  });
  let got = null;
  eng.addPanel({
    id: "box",
    init(ctx) { this.ctx = ctx; },
    open(world, args) { got = args; this.ctx.emit("ui.open", { dispatch: true }); },
    key(e) {
      if (e.key === "enter") { this.ctx.closePanel(); this.ctx.focusMap(); return true; }
      return false;
    },
  });
  eng.emit("player.interact", { figure: "mira" });
  eng.flush();
  assert.equal(w.panel.id, "box");
  assert.deepEqual(got, { figure: "mira" });
  assert.deepEqual(types(eng), ["player.interact", "ui.open", "ui.open"]);
  assert.equal(eng.key({ key: "enter" }), true);
  eng.flush();
  assert.equal(w.panel, null);
  assert.equal(w.mode, "walk");
  assert.equal(calls.focusMap, 1);
  assert.deepEqual(calls.onPanel, ["open:box", "close:box"]);
  eng.ctx.settle({});
  assert.equal(calls.settle, 1);
});

test("ctx.after runs once through the scheduler and can be cancelled", () => {
  const w = world();
  const { eng } = engine(w);
  const ran = [];
  eng.ctx.after(0, () => ran.push("a"));
  const b = eng.ctx.after(0, () => ran.push("b"));
  b.cancel();
  eng.ctx.after(0, () => { throw new Error("job fails"); });
  const errs = [];
  eng.sched.runDue(Date.now() + 5, (k, e) => errs.push(`${k}: ${e.message}`));
  assert.deepEqual(ran, ["a"]);
  assert.equal(errs.length, 1);
  assert.match(errs[0], /^after:\d+: job fails$/);
  assert.equal(eng.sched.jobs.size, 0);
});

test("keys: the open panel first, else the systems in order until one uses the key", () => {
  const w = world();
  const { eng } = engine(w);
  const seen = [];
  eng.addSystem({ id: "a", key(e) { seen.push(`a:${e.action}`); return e.action === "notice.next"; } });
  eng.addSystem({ id: "b", key(e) { seen.push(`b:${e.action}`); return e.action === "notice.goto"; } });
  assert.equal(eng.key({ key: "n", action: "notice.next" }), true);
  assert.equal(eng.key({ key: "g", action: "notice.goto" }), true);
  assert.equal(eng.key({ key: "q", action: null }), false);
  assert.deepEqual(seen, ["a:notice.next", "a:notice.goto", "b:notice.goto", "a:null", "b:null"]);
  eng.addPanel({ id: "p", key(e) { seen.push(`p:${e.key}`); return e.key !== "escape"; } });
  eng.openPanel("p");
  seen.length = 0;
  assert.equal(eng.key({ key: "n", action: "notice.next" }), true);
  assert.deepEqual(seen, ["p:n"]);
  assert.equal(eng.key({ key: "escape", action: null }), false);  // raw Esc without the back action: stays open
  assert.notEqual(w.panel, null);
  assert.equal(eng.key({ key: "escape", action: "back" }), true);  // not used by the panel: the back action closes it
  assert.equal(w.panel, null);
});

test("a panel whose open() throws: false, no panel, no ui.open and no ui.close", () => {
  const w = world();
  const { eng, calls } = engine(w);
  eng.addPanel({ id: "bad", open() { throw new Error("boom"); } });
  assert.equal(eng.openPanel("bad"), false);
  eng.flush();
  assert.equal(w.panel, null);
  assert.equal(w.mode, "walk");
  assert.deepEqual(types(eng), []);
  assert.deepEqual(calls.onPanel, []);
  assert.ok(w.errors.some((e) => e.where === "panel bad.open" && e.msg === "boom"), JSON.stringify(w.errors));
  assert.equal(eng.openPanel("nope"), false);
  // Opening another panel closes the open one: ui.close of the first, then ui.open of the second.
  eng.addPanel({ id: "one" });
  eng.addPanel({ id: "two" });
  assert.equal(eng.openPanel("one"), true);
  assert.equal(eng.openPanel("two"), true);
  eng.flush();
  assert.deepEqual(types(eng), ["ui.open", "ui.close", "ui.open"]);
  assert.equal(w.mode, "two");
});

test("errors of commands count like every other call: last_error, switched off, logged", () => {
  const w = world();
  const { eng } = engine(w);
  eng.addSystem({ id: "c", commands: { "debug:x": () => { throw new Error("cmd fails"); } } });
  for (let i = 0; i < MAX_ERRORS; i++) assert.equal(eng.command("debug:x"), true);
  const d = eng.dumpSystems().c;
  assert.equal(d.on, false);
  assert.equal(d.errors, MAX_ERRORS);
  assert.equal(d.last_error, "command debug:x: cmd fails");
  assert.ok(w.errors.some((e) => e.where === "system c" && /switched off after 3 errors/.test(e.msg)));
  assert.equal(eng.command("debug:x"), false);      // switched off: no longer reached
});

test("state of a system or panel belongs to its world, not to the shared module object", () => {
  const def = {
    id: "counter",
    init() { this.n = 0; },
    tick() { this.n++; },
    dump() { return { n: this.n }; },
  };
  const panel = { id: "pp", init(ctx) { this.ctx = ctx; } };
  const a = engine(world()).eng, b = engine(world()).eng;
  a.addSystem(def);
  a.addPanel(panel);
  a.tick(0);
  a.tick(0);
  b.addSystem(def);
  b.addPanel(panel);
  b.tick(0);
  assert.equal(a.dumpSystems().counter.n, 2);
  assert.equal(b.dumpSystems().counter.n, 1);
  assert.equal(def.n, undefined);
  assert.equal(panel.ctx, undefined);
  assert.equal(a.panels.get("pp").ctx, a.ctx);
  assert.equal(b.panels.get("pp").ctx, b.ctx);
});

test("the open panel's text field is the focus target", () => {
  const w = world();
  const { eng } = engine(w);
  const field = { focus() {} };
  eng.addPanel({ id: "t", focusTarget() { return field; } });
  assert.equal(eng.panelFocus(), null);
  eng.openPanel("t");
  assert.equal(eng.panelFocus(), field);
});

test("a figure on a map that was never shown walks on the grid and tiles of its own map", () => {
  const w = world();
  const { eng } = engine(w);
  assert.equal(w.mapId, "field");
  const f = addFigure(w, makeFigure(w, { id: "a", charId: "x", mapId: "inner", tile: [0, 2] }));
  assert.deepEqual(f.pos, [8, 47]);                  // tileCenter with the 16 px tiles of "inner"
  assert.equal(walkTo(eng, f, [4, 2], 3), true);
  const tiles = f.path.map((t) => t.join(","));
  assert.ok(!tiles.some((t) => t.startsWith("2,") && t !== "2,4"), "path through the wall: " + tiles.join(" "));
  assert.deepEqual(f.path[f.path.length - 1], [4, 2]);
  assert.deepEqual(tileOf(w, f, Date.now()), [0, 2]);
});

test("unknown maps are errors, never the grid of the shown map", () => {
  const w = world();
  const { eng } = engine(w);
  assert.throws(() => makeFigure(w, { id: "z", charId: "x", mapId: "nowhere", tile: [0, 0] }), /unknown map nowhere/);
  const f = addFigure(w, makeFigure(w, { id: "y", charId: "x", tile: [0, 0] }));
  f.mapId = "nowhere";
  assert.equal(walkTo(eng, f, [3, 0], 3), false);
  assert.ok(w.errors.some((e) => e.where === "walk" && /unknown map nowhere/.test(e.msg)));
});

test("walkTo onto the own tile arrives at once: rest slot and figure.arrived", () => {
  const w = world();
  const { eng } = engine(w);
  const f = addFigure(w, makeFigure(w, { id: "a", charId: "x", tile: [2, 2] }));
  f.restAnim = "work.forge";
  assert.equal(walkTo(eng, f, [2, 2], 3), true);
  eng.flush();
  assert.equal(f.anim, "work.forge");
  assert.deepEqual(types(eng), ["figure.arrived"]);
  assert.deepEqual(eng.events[0].data, { id: "a", map: "field", tile: [2, 2] });
  assert.equal(eng.sched.jobs.size, 0);
  assert.equal(walkPath(eng, f, [[2, 2]], 3), true);
  eng.flush();
  assert.deepEqual(types(eng), ["figure.arrived", "figure.arrived"]);
});

test("a walk ends with figure.arrived on the goal tile", () => {
  const w = world();
  const { eng } = engine(w);
  const f = addFigure(w, makeFigure(w, { id: "a", charId: "x", tile: [0, 0] }));
  f.restAnim = "sit";
  assert.equal(walkTo(eng, f, [3, 0], 3), true);
  assert.equal(f.anim, "walk");
  eng.sched.runDue(Date.now() + 60000);
  eng.flush();
  assert.deepEqual(f.tile, [3, 0]);
  assert.equal(f.anim, "sit");
  assert.deepEqual(types(eng), ["figure.arrived"]);
});
