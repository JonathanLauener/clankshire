// The life of the residents outside the app (E2, Spec 04 §16): systems/agents.js and systems/life.js with the real
// engine, walk.js, state.js and the baked content (build/manifest.json; run tools/clankshire build first), driven with a
// fake clock like agents_logic.test.mjs. Covers the acceptance of plan/prompts/E2-eigenleben.md before the app tests:
// five free residents for 3 minutes of life time, night and beds, a visit that ends for work, turning to the player,
// the switch, the escort first, the welcome at the gate and the messenger (a stub: run("app.update") never runs).
// Run: node --test tests/e2e/life_logic.test.mjs (also run by test_life_logic.py inside `python3 tools/e2e.py life`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import { readFileSync } from "node:fs";

const STUBS = {
  herdr: [
    "const H = globalThis.__herdrStub || (globalThis.__herdrStub = { terminals: [], spaces: [], focused: null, calls: [], runs: [], active: true, updates: null });",
    "export const terminals = () => H.terminals;",
    "export const spaces = () => H.spaces;",
    "export const focused = () => H.focused;",
    "export const settings = () => ({ zoom: 1 });",
    "export const window = () => ({ active: H.active });",
    'export const hc = async (args) => { H.calls.push(args); return { code: 0, stdout: "", stderr: "" }; };',
    'export const exec = async () => ({ code: 0, stdout: "", stderr: "" });',
    'export const appHome = () => "/nonexistent";',
    "export const readTextFile = async () => null;",
    "export const updates = () => H.updates;",
    "export const run = (name, args) => { H.runs.push([name, args]); return null; };",
  ].join("\n"),
  "gpui-kit": "export const div = () => ({}); export const image = () => ({});",
  "gpui-base": "export const v_flex = () => ({}); export const h_flex = () => ({}); export const Input = class {};",
};
registerHooks({
  resolve(spec, ctx, next) {
    if (Object.prototype.hasOwnProperty.call(STUBS, spec)) {
      return { url: "data:text/javascript," + encodeURIComponent(STUBS[spec]), shortCircuit: true };
    }
    return next(spec, ctx);
  },
});
globalThis.__herdrStub = { terminals: [], spaces: [], focused: null, calls: [], runs: [], active: true, updates: null };
const STUB = globalThis.__herdrStub;

const SRC = new URL("../../mod/clankshire/src/", import.meta.url).href;
const ROOT = new URL("../../", import.meta.url);
const { createWorld, setMap } = await import(SRC + "state.js");
const { Engine } = await import(SRC + "engine.js");
const { walkPath, walkTo, stopWalk } = await import(SRC + "walk.js");
const { makeAssets } = await import(SRC + "host/assets.js");
const { assemble } = await import(SRC + "pure/manifest.js");
const S = (await import(SRC + "strings.js")).default;
const agentsDef = (await import(SRC + "systems/agents.js")).default;
const lifeDef = (await import(SRC + "systems/life.js")).default;
const { MESSENGER_ID } = await import(SRC + "systems/life.js");
const { tileCenter } = await import(SRC + "pure/motion.js");

const readBuilt = (rel) => { try { return readFileSync(new URL("build/" + rel, ROOT), "utf8"); } catch { return null; } };
const MANIFEST = await assemble(JSON.parse(readFileSync(new URL("build/manifest.json", ROOT), "utf8")), async (rel) => readBuilt(rel));
const fixture = (name) => JSON.parse(readFileSync(new URL(`tests/fixtures/${name}.json`, ROOT), "utf8"));
const RESIDENTS = ["anselm", "bruno", "edda", "mira", "till"];

function makeSim({ settings = {} } = {}) {
  let NOW = 2_000_000_000_000;
  Date.now = () => NOW;
  STUB.spaces = [];
  STUB.terminals = [];
  STUB.runs = [];
  STUB.active = true;
  STUB.updates = null;
  const A = makeAssets(MANIFEST);
  A.useTheme("lager");
  const world = createWorld();
  world.settings = Object.assign({}, settings);
  world.worldFile = { projects: { "local:sp1": { map: "lager" } } };
  world.theme = A.theme();
  world.themeId = world.theme.id;
  world.manifest = A.view();
  world.maps = {};
  setMap(world, A, "lager");
  world.player.mapId = "lager";
  world.player.tile = [1, 1];
  const eng = new Engine(world, { assets: A, store: null, strings: S, units: null, walk: walkPath, walkTo, stop: stopWalk });
  const agents = eng.addSystem(agentsDef).def;
  const life = eng.addSystem(lifeDef).def;
  let tick = NOW + 500;
  function runUntil(t) {
    for (;;) {
      let best = null;
      for (const [k, j] of eng.sched.jobs) if (j.time <= t && (!best || j.time < best[1].time)) best = [k, j];
      if (tick <= t && (!best || tick <= best[1].time)) {
        NOW = Math.max(NOW, tick);
        tick += 500;
        world.now = NOW;
        eng.tick(NOW);
        eng.flush();
        continue;
      }
      if (!best) break;
      eng.sched.jobs.delete(best[0]);
      NOW = Math.max(NOW, best[1].time);
      best[1].fn(NOW);
      eng.flush();
    }
    NOW = Math.max(NOW, t);
  }
  const sim = {
    world, eng, agents, life, A,
    get now() { return NOW; },
    advance(ms) { runUntil(NOW + ms); },
    load(name) {
      agents.useSource(world, { scenario: fixture(name), name, paused: true });
      eng.flush();
    },
    cmd(c) {
      assert.ok(eng.command(c), c);
      eng.flush();
    },
    fig(id) { return world.figures.get(id); },
    figs() { return [...world.figures.values()].filter((f) => f.castFig).sort((a, b) => (a.id < b.id ? -1 : 1)); },
    until(cond, ms = 30000) {
      const end = NOW + ms;
      while (NOW < end) {
        if (cond()) return true;
        runUntil(NOW + 100);
      }
      return !!cond();
    },
    errors() { return world.errors.slice(); },
  };
  return sim;
}

function tileRows(world, id) {
  return world.maps[id] || null;
}

/** Standing figures: no two on one tile, none on a blocked tile. */
function checkTiles(sim) {
  const seen = new Map();
  for (const f of sim.world.figures.values()) {
    if (f.leg) continue;
    const m = tileRows(sim.world, f.mapId);
    assert.ok(m.grid.free(f.tile[0], f.tile[1]), `${f.id} stands on a blocked tile ${f.mapId} ${f.tile}`);
    const k = f.mapId + ":" + f.tile.join(",");
    assert.ok(!seen.has(k), `${f.id} and ${seen.get(k)} on ${k}`);
    seen.set(k, f.id);
  }
}

function residentsLoaded(sim) {
  sim.load("residents");
  sim.advance(1000);
  assert.deepEqual(sim.figs().map((f) => f.id), RESIDENTS);
}

test("five free residents, 3 minutes of life time: at least two activities each, no shared or blocked tile", () => {
  const sim = makeSim();
  residentsLoaded(sim);
  sim.cmd("debug:life:time:12:00");
  sim.cmd("debug:life:fast:6");
  const end = sim.now + 30000;                         // 3 minutes of life time at 6 x
  while (sim.now < end) {
    sim.advance(250);
    checkTiles(sim);
  }
  const d = sim.life.dump(sim.world);
  for (const id of RESIDENTS) {
    const h = d.history[id] || [];
    assert.ok(new Set(h).size >= 2, `${id}: ${h.join(",")}`);
  }
  assert.ok(d.hooked);
  assert.deepEqual(sim.errors(), []);
});

test("at 23:30 at least three sleep at bed places within 2 minutes of life time", () => {
  const sim = makeSim();
  residentsLoaded(sim);
  sim.cmd("debug:life:time:23:30");
  sim.cmd("debug:life:fast:6");
  const beds = new Set();
  for (const id of sim.A.mapIds()) {
    const m = sim.A.map(id);
    for (const p of m.places || []) if (p.kind === "bed") for (const s of p.spots) beds.add(id + ":" + s.at.join(","));
  }
  const sleeping = () => sim.figs().filter((f) => !f.leg && f.anim === "sleep" && f.bubble === "z"
    && beds.has(f.mapId + ":" + f.tile.join(",")));
  assert.ok(sim.until(() => sleeping().length >= 3, 20000), `sleeping: ${sleeping().map((f) => f.id)}`);
  checkTiles(sim);
  assert.equal(sim.life.dump(sim.world).phase, "night");
});

test("a figure in a visit gets work: it goes at once and the visit ends", () => {
  const sim = makeSim();
  residentsLoaded(sim);
  sim.cmd("debug:life:time:12:00");
  sim.cmd("debug:life:do:bruno:visit:till");
  const plans = () => sim.life.plans;
  assert.equal(plans().get("bruno").act, "visit");
  assert.equal(plans().get("till").role, "host");
  assert.ok(sim.until(() => plans().get("bruno") && plans().get("bruno").phase === "talk", 30000), "talking");
  sim.advance(600);                                    // the next sync shows it
  assert.equal(sim.fig("bruno").anim, "talk");
  assert.equal(sim.fig("till").bubble, "…");
  sim.cmd("debug:step:10000");                         // t1 and t2 come: bruno gets t1 (assignment order)
  const t0 = sim.now;
  assert.ok(sim.until(() => sim.fig("bruno").agentId && sim.fig("bruno").leg, 3000), "bruno walks to work");
  assert.ok(sim.now - t0 <= 3000);
  assert.equal(plans().get("bruno"), undefined);
  assert.equal(plans().get("till"), undefined, "the visit ended for till as well");
  assert.notEqual(sim.fig("till").bubble, "…");
});

test("the player steps next to a sitting figure: it looks at him", () => {
  const sim = makeSim();
  residentsLoaded(sim);
  sim.cmd("debug:life:time:12:00");
  sim.cmd("debug:life:do:anselm:sit");
  const p = sim.life.plans.get("anselm");
  assert.equal(p.act, "sit");
  assert.ok(sim.until(() => !sim.fig("anselm").leg && sim.fig("anselm").tile.join() === p.target.at.join(), 30000));
  const a = sim.fig("anselm");
  const m = sim.world.maps.lager;
  const nb = [[0, 1], [1, 0], [-1, 0], [0, -1]].map(([dx, dy]) => [a.tile[0] + dx, a.tile[1] + dy])
    .find((t) => m.grid.free(t[0], t[1]) && ![...sim.world.figures.values()].some((f) => f.tile.join() === t.join()));
  sim.world.player.tile = nb;
  const want = nb[0] < a.tile[0] ? "left" : nb[0] > a.tile[0] ? "right" : nb[1] < a.tile[1] ? "up" : "down";
  sim.eng.emit("player.moved", { tile: nb, map: "lager" });
  sim.eng.flush();
  assert.equal(a.dir, want, "at once on player.moved");
  sim.advance(1500);
  assert.equal(a.dir, want, "and the next syncs keep it");
  assert.equal(a.anim, p.target.anim);
});

test("switch off: everyone back at the home tile; the escort goes first", () => {
  const sim = makeSim();
  residentsLoaded(sim);
  sim.cmd("debug:life:time:12:00");
  sim.cmd("debug:life:fast:6");
  sim.advance(8000);
  assert.ok(sim.life.plans.size > 0);
  // an escort (C1) installed after life: it is asked first and ends the figure's plan
  const prev = sim.world.goalOverride;
  sim.world.goalOverride = (w, fig, goal) => (fig.id === "mira" ? Object.assign({}, goal, { face: "up", target: null, state: "home", stay: false }) : null);
  sim.advance(1500);
  assert.notEqual(sim.world.goalOverride, prev, "life wrapped the new override");
  assert.equal(sim.life.plans.get("mira"), undefined);
  sim.world.settings.life = false;
  sim.eng.emit("settings.changed", { key: "life", value: false });
  sim.eng.flush();
  assert.equal(sim.life.plans.size, 0);
  const homes = sim.world.maps.lager.homes;
  const home = () => sim.figs().every((f) => f.id === "mira" || (!f.leg && f.tile.join() === homes[f.id].join() && f.state === "home"));
  assert.ok(sim.until(home, 30000), sim.figs().map((f) => `${f.id} ${f.tile}`).join(" "));
});

test("welcome at the gate after 10 minutes away; talking sends the figure to the fire", () => {
  const sim = makeSim();
  sim.load("done");
  sim.advance(1000);
  sim.cmd("debug:life:away:11");
  sim.cmd("debug:step:20000");                         // t1 finishes while the user is away
  sim.advance(4000);
  const f = [...sim.world.figures.values()].find((x) => x.agentId === "t1");
  assert.ok(f);
  sim.cmd("debug:life:back");
  const d = sim.life.dump(sim.world);
  assert.deepEqual(Object.keys(d.gate), [f.id]);
  assert.equal(d.greet.n, 1);
  assert.match(d.greet.text, /1|One/);
  const at = d.gate[f.id];
  assert.ok(sim.until(() => !f.leg && f.tile.join() === at.join(), 30000), "at the gate");
  assert.equal(f.bubble, "✓");
  sim.eng.emit("player.interact", { target: { kind: "figure", id: f.id } });
  sim.eng.flush();
  assert.deepEqual(Object.keys(sim.life.dump(sim.world).gate), []);
  assert.ok(sim.until(() => f.leg, 2000), "it leaves the gate");
});

test("messenger: comes with a ready update, apply only counts with the stub, later sends it away", () => {
  const sim = makeSim({ settings: { life: false } });
  residentsLoaded(sim);
  // the theme slot "messenger" is read (lager inherits "platzhalter", the same as fallback_character): another figure
  assert.equal(sim.A.theme().messenger, "platzhalter", "the slot reaches the assembled manifest theme entry");
  sim.world.theme = Object.assign({}, sim.world.theme, { messenger: "mira" });
  const u = { app: { version: "0.1.15", ready: "9.9.9", updates: true },
    notes: [{ version: "9.9.9", items: [{ headline: "Faster terminals" }, { headline: "A new theme" }] }] };
  sim.cmd("debug:life:update:" + encodeURIComponent(JSON.stringify(u)));
  const m = sim.fig(MESSENGER_ID);
  assert.ok(m, "the messenger is there");
  assert.equal(m.charId, "mira");
  assert.equal(m.name, S.life.messengerName);
  assert.ok(sim.until(() => sim.life.messenger.state === "wait", 30000));
  checkTiles(sim);
  const info = sim.world.life.news();
  assert.deepEqual(info, { version: "9.9.9", headlines: ["Faster terminals", "A new theme"], applied: 0 });
  const r = sim.world.life.apply();
  assert.equal(r.stub, true);
  assert.deepEqual(STUB.runs, [], "run(app.update) never runs in a test");
  assert.equal(sim.world.life.news().applied, 1);
  sim.world.life.dismiss();
  assert.equal(sim.world.settings.news_seen, "9.9.9");
  assert.ok(sim.until(() => !sim.fig(MESSENGER_ID), 30000), "it went");
  sim.advance(20000);
  assert.ok(!sim.fig(MESSENGER_ID), "a dismissed version does not come again");
  assert.deepEqual(sim.errors(), []);
});

test("cheer: the free figures in sight cheer once when a figure finishes, at most once per 30 s", () => {
  const sim = makeSim();
  sim.load("done");
  sim.cmd("debug:life:time:12:00");
  sim.advance(8000);
  const f = [...sim.world.figures.values()].find((x) => x.agentId === "t1");
  assert.ok(sim.until(() => !f.leg, 20000), "t1 at work");
  // a free resident stands next to it (a plan of its own keeps it there)
  const r = sim.figs().find((x) => !x.agentId && x !== f);
  const m = sim.world.maps[f.mapId];
  const taken = new Set([...sim.world.figures.values()].map((x) => x.tile.join()));
  const nb = [[0, 1], [1, 0], [-1, 0], [0, -1], [1, 1], [-1, 1], [1, -1], [-1, -1], [0, 2], [2, 0]]
    .map(([dx, dy]) => [f.tile[0] + dx, f.tile[1] + dy]).find((t) => m.grid.free(t[0], t[1]) && !taken.has(t.join()));
  assert.ok(nb);
  sim.eng.sched.cancel("leg:" + r.id);
  Object.assign(r, { mapId: f.mapId, tile: nb, pos: tileCenter(m.tile, nb), leg: null, legs: [], path: [], after: null, route: null });
  sim.life.plans.set(r.id, { act: "home", until: 0, target: { at: nb, map: f.mapId, anim: "idle", face: null, bubble: null } });
  sim.advance(600);
  sim.cmd("debug:step:20000");                         // t1 finishes
  const near = sim.figs().filter((x) => x !== f && !x.leg && x.mapId === f.mapId && !x.agentId
    && Math.hypot(x.tile[0] - f.tile[0], x.tile[1] - f.tile[1]) <= 8).map((x) => x.id);
  const cheers = sim.eng.events.filter((e) => e.type === "life.cheer").map((e) => e.data);
  assert.ok(near.includes(r.id), `near: ${near}`);
  {
    assert.equal(cheers.length, 1, `near: ${near}`);
    for (const id of cheers[0].figs) assert.ok(near.includes(id) || sim.fig(id), id);
    sim.advance(600);
    assert.ok(cheers[0].figs.some((id) => sim.fig(id).anim === "cheer"), "the slot shows");
    sim.advance(2500);
    assert.ok(cheers[0].figs.every((id) => sim.fig(id).anim !== "cheer"), "for 2 s");
  }
  // a second figure done within 30 s: no second cheer
  sim.eng.emit("agent.status", { agent: "t1", from: "working", to: "done" });
  sim.eng.flush();
  assert.equal(sim.eng.events.filter((e) => e.type === "life.cheer").length, cheers.length);
});

test("spoken to (dialog view): its life ends, it stays where it is while the dialog lasts", () => {
  const sim = makeSim();
  residentsLoaded(sim);
  sim.cmd("debug:life:time:12:00");
  sim.cmd("debug:life:do:anselm:sit");
  const p = sim.life.plans.get("anselm");
  assert.ok(sim.until(() => !sim.fig("anselm").leg && sim.fig("anselm").tile.join() === p.target.at.join(), 30000));
  const at = sim.fig("anselm").tile.join();
  sim.world.panel = { id: "dialog", args: "anselm" };
  sim.advance(3000);
  assert.equal(sim.life.plans.get("anselm"), undefined, "its life plan ended");
  assert.equal(sim.fig("anselm").tile.join(), at, "it stays");
  assert.ok(!sim.fig("anselm").leg);
  sim.world.panel = null;
  sim.advance(1500);
  assert.ok(sim.fig("anselm").leg || sim.life.plans.get("anselm"), "free again afterwards");
});

const N4 = [[0, 1], [1, 0], [-1, 0], [0, -1]];

test("a visit to a host boxed in on all four sides: no fault, the guest's tile is free and not taken", () => {
  const sim = makeSim();
  residentsLoaded(sim);
  sim.cmd("debug:life:time:12:00");
  assert.ok(sim.until(() => sim.figs().every((f) => !f.leg), 5000));
  const host = sim.fig("till");
  const m = sim.world.maps[host.mapId];
  const doors = new Set((m.portals || []).map((p) => p.at.join()));
  const open = N4.map(([dx, dy]) => [host.tile[0] + dx, host.tile[1] + dy])
    .filter((t) => m.grid.free(t[0], t[1]) && !doors.has(t.join()));
  // fill every open neighbour: three figures and the player
  const fill = ["anselm", "edda", "mira"].map((id) => sim.fig(id));
  assert.ok(open.length <= fill.length + 1, `till has ${open.length} open neighbours`);
  open.forEach((t, i) => {
    if (i < fill.length) fill[i].tile = [t[0], t[1]];
    else sim.world.player.tile = [t[0], t[1]];
  });
  sim.cmd("debug:life:do:bruno:visit:till");
  assert.deepEqual(sim.errors(), []);
  assert.equal(sim.life.lastError, null);
  const p = sim.life.plans.get("bruno");
  assert.ok(p && p.act === "visit" && p.target, `bruno's plan: ${JSON.stringify(p)}`);
  const at = p.target.at.join();
  assert.ok(!open.some((t) => t.join() === at) && at !== host.tile.join(), `the guest's tile ${at} is free`);
  assert.ok(m.grid.free(p.target.at[0], p.target.at[1]));
});

test("a free figure walking when the dialog view opens stops at its next tile and stays there", () => {
  const sim = makeSim();
  residentsLoaded(sim);
  sim.cmd("debug:life:time:12:00");
  const homes = sim.world.maps.lager.homes;
  const a = sim.fig("anselm");
  sim.cmd("debug:life:do:anselm:stroll");
  assert.equal(sim.life.plans.get("anselm").act, "stroll");
  assert.ok(sim.until(() => a.leg && a.tile.join() !== homes.anselm.join(), 10000), "anselm walks off");
  sim.world.panel = { id: "dialog", args: "anselm" };
  assert.ok(sim.until(() => !a.leg, 3000), "anselm stops");
  const at = a.tile.join();
  assert.notEqual(at, homes.anselm.join(), "not walked home");
  assert.equal(sim.life.plans.get("anselm"), undefined, "its plan ended");
  sim.advance(6000);
  assert.equal(a.tile.join(), at, "it stays where it is during the talk");
  assert.ok(!a.leg);
  checkTiles(sim);
  assert.deepEqual(sim.errors(), []);
});

test("the gate wait ends with life off: the figure's life field is cleared", () => {
  const sim = makeSim();
  sim.load("done");
  sim.advance(1000);
  sim.cmd("debug:life:away:11");
  sim.cmd("debug:step:20000");
  sim.advance(4000);
  sim.cmd("debug:life:back");
  const f = [...sim.world.figures.values()].find((x) => x.agentId === "t1");
  assert.deepEqual(f.life, { act: "gate", until: null, phase: null });
  sim.world.settings.life = false;
  sim.eng.emit("settings.changed", { key: "life", value: false });
  sim.eng.flush();
  sim.advance(1000);
  assert.deepEqual(Object.keys(sim.life.dump(sim.world).gate), []);
  assert.equal(f.life, null);
});

test("leader: only the resident with the leader's id, never a figure carrying the same character", () => {
  const sim = makeSim();
  residentsLoaded(sim);
  sim.cmd("debug:life:time:12:00");
  const a = sim.fig("anselm");
  a.charId = "platzhalter";                            // like an extra figure: fallback_character = the leader
  a.extraN = 1;
  sim.world.theme = Object.assign({}, sim.world.theme, { leader: "platzhalter" });
  sim.cmd("debug:life:do:anselm:round");
  assert.notEqual(sim.life.plans.get("anselm").act, "round", "an extra with the leader's character does no round");
  sim.world.theme = Object.assign({}, sim.world.theme, { leader: "bruno" });
  sim.cmd("debug:life:do:bruno:round");
  assert.equal(sim.life.plans.get("bruno").act, "round", "the leader does");
});

test("the messenger steps aside when the director sends a figure to its tile", () => {
  const sim = makeSim({ settings: { life: false } });
  residentsLoaded(sim);
  const u = { app: { version: "0.1.15", ready: "9.9.9", updates: true }, notes: [] };
  sim.cmd("debug:life:update:" + encodeURIComponent(JSON.stringify(u)));
  assert.ok(sim.until(() => sim.life.messenger.state === "wait", 30000));
  const ms = sim.life.messenger;
  const old = ms.at.slice();
  const f = sim.fig("mira");
  // the director's waiting place for mira is the messenger's tile (agents.js does not know the messenger)
  f.goal = Object.assign({}, f.goal, { target: { at: old.slice(), map: ms.map, intent: "idle" } });
  sim.life.messengerTick(sim.world, sim.now);
  assert.notEqual(ms.at.join(), old.join(), "a new tile for the messenger");
  const m = sim.world.maps[ms.map];
  assert.ok(m.grid.free(ms.at[0], ms.at[1]));
  assert.ok(sim.until(() => ms.state === "wait", 30000), "it walks there");
  assert.equal(sim.fig(MESSENGER_ID).tile.join(), ms.at.join());
  assert.deepEqual(sim.errors(), []);
});
