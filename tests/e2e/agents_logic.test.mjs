// Agents as figures outside the app (B1): host/fake.js, host/herdr.js and systems/agents.js with the real engine,
// walk.js, state.js and the baked content (build/manifest.json; run tools/clankshire build first), driven with a fake
// clock. Covers the fake source (timeline, set paths, add/remove, actions, reactions, clock) and the fixtures of
// tests/fixtures/ end to end: assignment and labels, places per activity, inertia, blocked/error/done, the crowd with
// the leader and the extra figures, two projects, doors into interiors, the real source and the rule "beendet".
// Run: node --test tests/e2e/agents_logic.test.mjs (also run by test_agents_logic.py inside `python3 tools/e2e.py agents`).
import { test } from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import { readFileSync } from "node:fs";

// The app's modules do not exist in node: stand-ins. "herdr" reads its live data from globalThis.__herdrStub.
const STUBS = {
  herdr: [
    "const H = globalThis.__herdrStub || (globalThis.__herdrStub = { terminals: [], spaces: [], focused: null, calls: [], code: 0 });",
    "export const terminals = () => H.terminals;",
    "export const spaces = () => H.spaces;",
    "export const focused = () => H.focused;",
    "export const settings = () => ({ zoom: 1 });",
    "export const window = () => ({ active: true });",
    'export const hc = async (args) => { H.calls.push(args); return { code: H.code, stdout: "", stderr: H.code ? "boom" : "" }; };',
    'export const exec = async () => ({ code: 0, stdout: "", stderr: "" });',
    'export const appHome = () => "/nonexistent";',
    "export const readTextFile = async () => null;",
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
globalThis.__herdrStub = { terminals: [], spaces: [], focused: null, calls: [], code: 0 };
const STUB = globalThis.__herdrStub;

const SRC = new URL("../../mod/clankshire/src/", import.meta.url).href;
const ROOT = new URL("../../", import.meta.url);
const { makeFake } = await import(SRC + "host/fake.js");
const { createHerdr } = await import(SRC + "host/herdr.js");
const { createWorld, setMap, posOf } = await import(SRC + "state.js");
const { Engine } = await import(SRC + "engine.js");
const { walkPath, walkTo, stopWalk } = await import(SRC + "walk.js");
const { makeAssets } = await import(SRC + "host/assets.js");
const { resolveAnim } = await import(SRC + "pure/anim.js");
const S = (await import(SRC + "strings.js")).default;
const { setLang } = await import(SRC + "strings.js");
const { tagLines } = await import(SRC + "ui/tag.js");
const agentsDef = (await import(SRC + "systems/agents.js")).default;
const { countAgents } = await import(SRC + "systems/agents.js");
const { projectName } = await import(SRC + "ui/hud.js");

const { assemble } = await import(SRC + "pure/manifest.js");
const readBuilt = (rel) => { try { return readFileSync(new URL("build/" + rel, ROOT), "utf8"); } catch { return null; } };
const MANIFEST = await assemble(JSON.parse(readFileSync(new URL("build/manifest.json", ROOT), "utf8")),
  async (rel) => readBuilt(rel));
const fixture = (name) => JSON.parse(readFileSync(new URL(`tests/fixtures/${name}.json`, ROOT), "utf8"));
const ACTS = ["code", "read", "plan", "test", "research", "shell", "delegate", "rest"];

// ---- the fake source alone ------------------------------------------------------------------------
const SC = () => ({
  spaces: [{ id: "sp1", name: "Teichner" }],
  terminals: [{ address: "t1", labels: { "herdr.space": "sp1", "clankshire.task": "Sortierbot" }, status: "working",
    report: { state: "working", msg: "…" } }],
  timeline: [
    { at: 9000, terminal: "t1", set: { status: "blocked", report: { state: "blocked", kind: "permission", msg: "approve Bash: npm test" } } },
    { at: 2000, terminal: "t1", set: { "labels.clankshire.act": "code", "foreground.name": "claude" } },
    { at: 2000, terminal: "t1", set: { "labels.clankshire.act": "read" } },
    { at: 12000, add: { address: "t2", labels: { "herdr.space": "sp1" }, status: "idle" } },
    { at: 15000, terminal: "t1", remove: true },
  ],
  react: [
    { on: "keys:enter", terminal: "t1", set: { status: "working" } },
    { on: "interrupt", after: 1000, set: { status: "idle" } },
  ],
});

test("fake: real form, timeline in time and file order, set paths, add and remove", () => {
  const f = makeFake(SC(), { name: "x", wall: 1_000_000, paused: true });
  let s = f.snapshot(1_000_000);
  const t1 = s.terminals[0];
  assert.equal(t1.state, "live");
  assert.equal(t1.foreground.name, "claude");
  assert.equal(t1.program.key, "claude");
  assert.equal(t1.turn, 0);
  assert.equal(t1.created_ms, 1_000_000 - 60000, "missing created_ms: 60 s before the start");
  assert.equal(s.spaces[0].named, true);
  assert.deepEqual(s.spaces[0].tabs, []);
  f.step(2000);
  s = f.snapshot(1_000_000);
  assert.equal(s.terminals[0].labels["clankshire.act"], "read", "equal times keep the file order");
  assert.equal(s.terminals[0].status, "working");
  f.step(7000);
  s = f.snapshot(1_000_000);
  assert.equal(s.terminals[0].status, "blocked");
  assert.equal(s.terminals[0].report.kind, "permission");
  f.step(3000);
  s = f.snapshot(1_000_500);
  assert.deepEqual(s.terminals.map((t) => t.address), ["t1", "t2"]);
  assert.equal(s.terminals[1].created_ms, 1_000_500, "an added terminal is created when it is added");
  f.step(3000);
  s = f.snapshot(1_000_500);
  assert.deepEqual(s.terminals.map((t) => t.address), ["t2"]);
  assert.equal(f.info(1_000_500).done, 5);
  // A snapshot is a copy.
  s.terminals[0].status = "error";
  assert.equal(f.snapshot(1_000_500).terminals[0].status, "idle");
});

test("fake: clock plays in real time, step adds, pause holds", () => {
  const f = makeFake(SC(), { wall: 1000 });
  assert.equal(f.time(1000), 0);
  assert.equal(f.time(3500), 2500);
  f.step(1000);
  assert.equal(f.time(3500), 3500);
  f.pause(3500);
  assert.equal(f.time(99999), 3500);
  f.step(500);
  assert.equal(f.time(99999), 4000);
  f.play(10000);
  assert.equal(f.time(10250), 4250);
  assert.throws(() => f.step(-1));
});

test("fake: actions are recorded, labels and kill act like the core, send to blocked is refused, reactions", () => {
  const f = makeFake(SC(), { wall: 0, paused: true });
  f.snapshot(0);
  let r = f.act(["label", "t1", "clankshire.char=mira", "clankshire.task="], 0);
  assert.equal(r.code, 0);
  let t = f.snapshot(0).terminals[0];
  assert.equal(t.labels["clankshire.char"], "mira");
  assert.equal(t.labels["clankshire.task"], undefined, "an empty value removes the label");
  assert.deepEqual(f.log[0], { t: 0, at: 0, verb: "label", terminal: "t1", args: ["clankshire.char=mira", "clankshire.task="],
    key: "label:clankshire.char=mira clankshire.task=" });
  f.step(9000);
  f.snapshot(0);
  r = f.act(["send", "t1", "hallo"], 0);
  assert.equal(r.code, 9, "hc send refuses a blocked terminal");
  assert.equal(f.act(["send", "t1", "--force", "x"], 0).code, 0);
  r = f.act(["keys", "t1", "enter"], 0);
  assert.equal(r.code, 0);
  assert.equal(f.snapshot(0).terminals[0].status, "working", "react keys:enter");
  f.act(["interrupt", "t1"], 0);
  assert.equal(f.snapshot(0).terminals[0].status, "working", "after: not yet");
  f.step(1000);
  assert.equal(f.snapshot(0).terminals[0].status, "idle", "after 1000 fake ms");
  assert.equal(f.act(["keys", "t9", "enter"], 0).code, 1, "unknown terminal");
  f.act(["kill", "t1"], 0);
  assert.deepEqual(f.snapshot(0).terminals.map((x) => x.address), []);
  assert.deepEqual(f.log.map((e) => e.key), ["label:clankshire.char=mira clankshire.task=", "send:hallo", "send:--force x",
    "keys:enter", "interrupt", "keys:enter", "kill"]);
});

test("fake: malformed scenarios are refused with a reason", () => {
  assert.throws(() => makeFake({}, { name: "a" }), /terminals/);
  assert.throws(() => makeFake({ terminals: [{ labels: {} }] }, { name: "a" }), /address/);
  assert.throws(() => makeFake({ terminals: [], timeline: [{ at: 1, set: {} }] }, { name: "a" }), /terminal missing/);
  assert.throws(() => makeFake({ terminals: [], timeline: [{ terminal: "t1", set: {} }] }, { name: "a" }), /at must/);
  assert.throws(() => makeFake({ terminals: [], react: [{ set: {} }] }, { name: "a" }), /on must/);
});

test("every fixture loads and keeps the real form of terminals()", () => {
  const real = JSON.parse(readFileSync(new URL("spike/s3/dumps/working.json", ROOT), "utf8")).terminals[1];
  for (const name of ["basic", "blocked", "done", "crowd", "two-projects"]) {
    const f = makeFake(fixture(name), { name, wall: 0, paused: true });
    const s = f.snapshot(0);
    assert.ok(s.terminals.length >= 2, name);
    for (const t of s.terminals) {
      for (const k of Object.keys(real)) assert.ok(k in t, `${name} ${t.address}: field ${k}`);
      assert.ok(t.labels["herdr.space"], name);
    }
    f.step(1e9);
    f.snapshot(0);
    assert.equal(f.info(0).done, f.info(0).total, name);
  }
});

test("herdr.js: real snapshot, hc through the app; with the fake source hc is recorded, not run", async () => {
  STUB.terminals = [{ address: "t1" }];
  STUB.spaces = [{ id: "sp1" }];
  STUB.calls = [];
  const H = createHerdr();
  let s = H.snapshot(0);
  assert.deepEqual(s.terminals, [{ address: "t1" }]);
  assert.equal(s.fake, null);
  assert.deepEqual(s.settings, { zoom: 1 });
  const r = await H.label("t1", { "clankshire.char": "mira" });
  assert.equal(r.ok, true);
  assert.deepEqual(STUB.calls, [["label", "t1", "clankshire.char=mira"]]);
  H.useFake(SC(), "sc", { paused: true });
  s = H.snapshot(Date.now());
  assert.equal(s.fake, "sc");
  assert.equal(s.terminals[0].labels["clankshire.task"], "Sortierbot");
  assert.deepEqual(s.settings, { zoom: 1 }, "settings come from the app also with the fake source");
  await H.hc(["keys", "t1", "enter"]);
  assert.equal(STUB.calls.length, 1, "not run");
  assert.equal(H.fake.log[0].key, "keys:enter");
  H.useReal();
  assert.equal(H.snapshot(0).fake, null);
  STUB.terminals = [];
  STUB.spaces = [];
});

// ---- the system in a simulated world ---------------------------------------------------------------
// N1: lager2 is the theme's map_template (Karte neuer Projekte); these tests pin every project of their spaces to the
// map lager through world.json (Spec 01 §6 projects.<key>.map), whose residents and places they know.
const LAGER_KEYS = ["sp1", "sp2", "spA", "spB", "spC", "spX"].map((id) => `local:${id}`);
function lagerWorld(extra = {}) {
  const projects = {};
  for (const k of LAGER_KEYS) projects[k] = Object.assign({ map: "lager" }, extra[k] || {});
  return { projects };
}

function makeSim({ theme = "lager", map = "lager", settings = {}, worldFile = lagerWorld() } = {}) {
  let NOW = 2_000_000_000_000;
  Date.now = () => NOW;
  const A = makeAssets(MANIFEST);
  A.useTheme(theme);
  const world = createWorld();
  world.settings = Object.assign({}, settings);
  world.worldFile = worldFile;
  world.theme = A.theme();
  world.themeId = world.theme.id;
  world.manifest = A.view();
  world.maps = {};
  setMap(world, A, map);
  const eng = new Engine(world, { assets: A, store: null, strings: S, units: null, walk: walkPath, walkTo, stop: stopWalk });
  const sys = eng.addSystem(agentsDef).def;
  let tick = NOW + 500;
  const T0 = NOW;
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
    world, eng, sys, A, T0,
    get now() { return NOW; },
    advance(ms) { runUntil(NOW + ms); },
    load(name, paused = false) {
      sys.useSource(world, { scenario: fixture(name), name, paused });
      eng.flush();
      sim.loadedAt = NOW;
    },
    step(ms) {
      eng.command(`debug:step:${ms}`);
      eng.flush();
    },
    figs() { return [...world.figures.values()].sort((a, b) => (a.id < b.id ? -1 : 1)); },
    fig(id) { return world.figures.get(id); },
    figOf(addr) { return [...world.figures.values()].find((f) => f.agentId === addr) || null; },
    agent(addr) { return world.agents.find((a) => a.address === addr); },
    labelWrites() { return (world.fakeLog || []).filter((e) => e.verb === "label" && e.args.some((a) => a.startsWith("clankshire.char="))); },
    events(type) { return eng.events.filter((e) => e.type === type).map((e) => e.data); },
    kindOf(mapId, placeId) {
      const m = world.maps[mapId] || A.map(mapId);
      const p = (m.places || []).find((x) => x.id === placeId);
      return p ? p.kind : null;
    },
    /** Runs until cond() holds (checked every 100 ms), at most ms; returns whether it held. */
    until(cond, ms = 30000) {
      const end = NOW + ms;
      while (NOW < end) {
        if (cond()) return true;
        runUntil(NOW + 100);
      }
      return !!cond();
    },
  };
  return sim;
}

function settled(sim, fig) {
  return fig && !fig.leg && !fig.hop && fig.state !== "walking" && fig.goal && fig.goal.target
    && fig.tile[0] === fig.goal.target.at[0] && fig.tile[1] === fig.goal.target.at[1]
    && fig.mapId === (fig.goal.target.map ?? fig.mapId);
}

test("no space at all: no project and no figure", () => {
  const sim = makeSim();
  sim.advance(2000);
  assert.equal(sim.world.projectKey, null);
  assert.equal(sim.world.figures.size, 0);
  assert.deepEqual(sim.world.agents, []);
});

// ---- B1 rework 1 ------------------------------------------------------------------------------------
const RESIDENTS = ["anselm", "bruno", "edda", "mira", "till"];

// Per resident: id, agent, state, walking, map, tile, home tile, view, slot (the whole visible state of a standing figure).
function atHome(sim) {
  const homes = sim.world.maps.lager.homes;
  return sim.figs().filter((f) => f.castFig).map((f) => [f.id, f.agentId, f.state, !!f.leg, f.mapId, f.tile.join(","),
    (homes[f.id] || []).join(","), f.dir, f.anim]);
}

test("a space without agents: the five residents stand at home (Spec 03 §4), before any agent came", () => {
  STUB.spaces = [{ id: "spA", name: "Teich", machine: null, tabs: [] }];
  STUB.terminals = [{ address: "t1", state: "live", labels: { "herdr.space": "spA" }, status: null, turn: 0, foreground: { name: "bash" } }];
  const sim = makeSim();
  sim.advance(1000);
  assert.equal(sim.world.projectKey, "local:spA", "the only space");
  assert.equal(sim.sys.dump(sim.world).auto, true);
  assert.deepEqual(sim.figs().map((f) => f.id), RESIDENTS);
  for (const row of atHome(sim)) {
    assert.deepEqual(row.slice(1, 5), [null, "home", false, "lager"], row.join(" "));
    assert.equal(row[5], row[6], `${row[0]} at home`);
  }
  const fresh = atHome(sim);
  // The same snapshot after agents came and went gives the same world (places, view and slot).
  STUB.terminals.push({ address: "t2", state: "live", labels: { "herdr.space": "spA", "clankshire.act": "code" }, status: "working",
    turn: 0, created_ms: Date.now(), foreground: { name: "claude" }, report: { state: "working" } });
  sim.advance(1000);
  assert.equal(sim.fig("bruno").agentId, "t2");
  STUB.terminals.pop();
  assert.ok(sim.until(() => atHome(sim).every((r) => !r[3] && r[2] === "home" && r[5] === r[6]), 30000), "all back home");
  assert.deepEqual(sim.figs().map((f) => f.id), RESIDENTS);
  sim.advance(1000);
  assert.deepEqual(atHome(sim), fresh, "the same world as before the agent came, the view included");
  STUB.spaces = [];
  sim.advance(600);
  assert.equal(sim.world.projectKey, null, "no space: no project");
  assert.equal(sim.world.figures.size, 0, "and no figure");
  STUB.terminals = [];
});

test("the project without agents anywhere: the chosen one while its space exists, else the focused space, else the first", () => {
  const spA = { id: "spA", name: "Teich", machine: null, tabs: [] }, spB = { id: "spB", name: "Zweit", machine: null, tabs: [] };
  const spC = { id: "spC", name: "Dritt", machine: null, tabs: [] };
  STUB.terminals = [];
  STUB.spaces = [spA, spB];
  STUB.focused = { space: "spB" };
  const sim = makeSim();
  sim.advance(1000);
  assert.equal(sim.world.projectKey, "local:spB", "no agents: the focused space");
  STUB.focused = { space: "spA" };
  sim.advance(1000);
  assert.equal(sim.world.projectKey, "local:spB", "the chosen one stays while its space exists");
  STUB.spaces = [spA, spC];
  sim.advance(1000);
  assert.equal(sim.world.projectKey, "local:spA", "its space went: the focused space");
  STUB.focused = null;
  STUB.spaces = [spC, spB];
  sim.advance(1000);
  assert.equal(sim.world.projectKey, "local:spC", "nothing focused: the first space");
  assert.deepEqual(sim.figs().map((f) => f.id), RESIDENTS, "its residents at home");
  STUB.spaces = [];
  STUB.focused = null;
  sim.advance(600);
});

test("the project choice keeps the chosen project, so it depends on what came before (point 1 of B1 rework 1)", () => {
  // "The chosen one while its space exists" (and "the chosen one while it has agents") keep a project another world
  // with the same snapshot would not choose: the choice depends on what came before, by the rule. What does not depend
  // on it is the world of one project (the residents' test above and the crowd below).
  const spA = { id: "spA", name: "Teich", machine: null, tabs: [] }, spB = { id: "spB", name: "Zweit", machine: null, tabs: [] };
  STUB.terminals = [];
  STUB.spaces = [spA, spB];
  STUB.focused = { space: "spB" };
  const kept = makeSim();
  kept.advance(1000);
  STUB.focused = null;
  kept.advance(1000);
  assert.equal(kept.world.projectKey, "local:spB", "spaces [spA, spB], no focus: the chosen spB stays");
  const fresh = makeSim();
  fresh.advance(1000);
  assert.equal(fresh.world.projectKey, "local:spA", "the same snapshot in a fresh world: the first space");
  STUB.spaces = [];
  fresh.advance(600);
});

test("after a crowd left (leader in her tent, extra figures), the residents stand as in a fresh world, the view included", () => {
  const spA = { id: "spA", name: "Teich", machine: null, tabs: [] };
  STUB.spaces = [spA];
  STUB.focused = null;
  STUB.terminals = [];
  const still = (sim) => sim.figs().every((f) => !f.leg && !f.hop && f.state !== "walking");
  const fresh = makeSim();
  fresh.advance(1000);
  const want = atHome(fresh);
  assert.deepEqual(want.map((r) => r[0]), RESIDENTS);
  const sim = makeSim();
  sim.advance(1000);
  let c = 0;
  const ag = (address, act, role) => ({ address, state: "live",
    labels: Object.assign({ "herdr.space": "spA", "clankshire.act": act }, role ? { "clankshire.role": role } : {}),
    status: "working", turn: 0, created_ms: Date.now() + (c++), foreground: { name: "claude" }, report: { state: "working" } });
  STUB.terminals = [ag("t1", "delegate", "orchestrator"), ag("t2", "delegate"), ag("t3", "code"), ag("t4", "read"),
    ag("t5", "plan"), ag("t6", "test"), ag("t7", "research"), ag("t8", "shell")];
  sim.advance(1000);
  assert.ok(sim.until(() => still(sim), 90000), "the crowd arrives");
  assert.equal(sim.figs().length, 8, "five residents and three extra figures");
  STUB.terminals = [];
  sim.advance(1000);
  assert.ok(sim.until(() => still(sim) && sim.figs().length === 5, 90000), "all residents back home, the extras gone");
  sim.advance(1000);
  assert.deepEqual(atHome(sim), want);
  STUB.spaces = [];
  sim.advance(600);
});

test("a new agent in another space: its project becomes the current one and its resident walks from home", () => {
  STUB.spaces = [{ id: "spA", name: "Teich", machine: null, tabs: [] }, { id: "spB", name: "Zweit", machine: null, tabs: [] }];
  STUB.terminals = [];
  STUB.focused = null;
  const sim = makeSim();
  sim.advance(1000);
  assert.equal(sim.world.projectKey, "local:spA", "no agents: the first space, its residents at home");
  assert.equal(sim.world.figures.size, 5);
  STUB.terminals = [{ address: "t3", state: "live", labels: { "herdr.space": "spB", "clankshire.act": "read" }, status: "working",
    turn: 0, created_ms: Date.now(), foreground: { name: "claude" }, report: { state: "working" } }];
  sim.advance(500);
  assert.equal(sim.world.projectKey, "local:spB", "the project with the agent");
  const f = sim.fig("bruno");
  assert.equal(f.agentId, "t3");
  assert.deepEqual(f.tile, sim.world.maps.lager.homes.bruno, "starts at home, not put onto the place");
  assert.equal(f.state, "walking");
  assert.ok(f.leg, "walks at once");
  assert.ok(sim.until(() => settled(sim, f), 20000), "arrives");
  STUB.terminals = [];
  STUB.spaces = [];
  sim.advance(600);
});

test("a figure out of a door walks on at once, a new extra figure walks in from the gate at once (no hold)", () => {
  const sim = makeSim();
  const sc = fixture("crowd");               // plus a thirteenth agent at 60 s (an extra figure from the gate)
  sc.timeline.push({ at: 60000, add: { address: "t20", labels: { "herdr.space": "sp1", "clankshire.act": "code" },
    status: "working", report: { state: "working", msg: "x" } } });
  sim.sys.useSource(sim.world, { scenario: sc, name: "crowd+" });
  sim.eng.flush();
  sim.advance(1000);
  sim.advance(9000);                         // t12, the orchestrator, comes at 10 s: edda walks to the command tent
  const edda = sim.fig("edda");
  assert.equal(edda.agentId, "t12");
  let jumped = null;
  assert.ok(sim.until(() => {
    if (edda.mapId === "lager/zelt_kommando") jumped = jumped || sim.now;
    return jumped != null;
  }, 40000), "edda steps through the door");
  // In the same turn as the door step she walks on from the spawn of the tent (the old hold waited 250 ms).
  const sp = sim.world.maps["lager/zelt_kommando"] || sim.A.map("lager/zelt_kommando");
  assert.ok(edda.leg || settled(sim, edda), "walks on at once: " + JSON.stringify({ tile: edda.tile, leg: edda.leg, hop: edda.hop }));
  if (edda.leg) assert.deepEqual(edda.leg.from, posOf(Object.assign({}, edda, { leg: null }), sim.now), "from the spawn");
  assert.ok(sp.spawns, "tent with spawns");
  // A new agent beyond the residents: its extra figure appears at the gate and walks in the same sync.
  assert.ok(sim.until(() => sim.fig("extra-t20"), 70000), "t20 comes");
  const x = sim.fig("extra-t20");
  assert.ok(x, "extra figure for t20");
  assert.ok(x.leg, "walks at once from the gate");
});

test("an ended terminal keeps its clankshire.char reserved: a new agent gets another resident, claude again gets it back", async () => {
  STUB.calls = [];
  STUB.spaces = [{ id: "spX", name: "Echt", machine: null, tabs: [] }];
  const term = (address, patch) => Object.assign({
    address, state: "live", labels: { "herdr.space": "spX", "herdr.seen": "0", "clankshire.act": "code" },
    status: "working", turn: 0, created_ms: Date.now() - 100000, foreground: { name: "claude" }, program: { key: "claude" },
    report: { state: "working" },
  }, patch);
  const labels = (char, act = "code") => ({ "herdr.space": "spX", "herdr.seen": "0", "clankshire.char": char, "clankshire.act": act });
  const ended = (address, char) => term(address, { status: null, turn: 1, report: null, foreground: { name: "bash" },
    program: { key: "shell" }, labels: labels(char, "rest") });
  const sim = makeSim();
  // t1 back at its shell with bruno, t2 working as mira.
  STUB.terminals = [ended("t1", "bruno"), term("t2", { labels: labels("mira") })];
  sim.advance(1000);
  assert.deepEqual(sim.world.agents.map((a) => a.address), ["t2"]);
  // A new agent t5: not bruno (reserved for t1), the next free resident.
  STUB.terminals.push(term("t5", { created_ms: Date.now() }));
  sim.advance(1000);
  await new Promise((r) => setImmediate(r));
  assert.equal(sim.world.cast.byAddress.t5, "anselm");
  assert.deepEqual(STUB.calls, [["label", "t5", "clankshire.char=anselm"]]);
  STUB.terminals[2] = term("t5", { created_ms: STUB.terminals[2].created_ms, labels: labels("anselm") });
  // t1 starts claude again: bruno by rule 1, nothing is written.
  STUB.terminals[0] = term("t1", { labels: labels("bruno") });
  sim.advance(1000);
  await new Promise((r) => setImmediate(r));
  assert.deepEqual(sim.world.cast.byAddress, { t1: "bruno", t2: "mira", t5: "anselm" });
  assert.equal(sim.fig("bruno").agentId, "t1");
  assert.equal(STUB.calls.length, 1, "no label rewritten");
  STUB.terminals = [];
  STUB.spaces = [];
  sim.advance(600);
});

test("standing residents play their idle of several frames in one phase (few redraws, Spec 02 §13)", () => {
  STUB.spaces = [{ id: "spA", name: "Teich", machine: null, tabs: [] }];
  STUB.terminals = [];
  const sim = makeSim();
  sim.advance(1000);
  // Residents that came home at different times (an agent came and went for two of them).
  const live = (address) => ({ address, state: "live", labels: { "herdr.space": "spA", "clankshire.act": "code" }, status: "working",
    turn: 0, created_ms: Date.now(), foreground: { name: "claude" }, report: { state: "working" } });
  STUB.terminals = [live("t1")];
  sim.advance(700);
  STUB.terminals = [live("t1"), live("t2")];
  sim.advance(1300);
  STUB.terminals = [live("t1"), live("t2"), live("t3")];   // t3 -> anselm (placeholder sprite: idle of several frames)
  sim.advance(1700);
  STUB.terminals = [];
  assert.ok(sim.until(() => sim.figs().every((f) => !f.leg && f.state === "home"), 40000), "all at home");
  sim.advance(1000);
  // Only a looping slot of several frames needs the shared phase (agents.js alignPhase); a one-frame idle is never redrawn.
  const assets = makeAssets(MANIFEST);
  assets.useTheme("lager");
  const multi = sim.figs().filter((f) => {
    const ch = assets.character(f.charId, assets.theme());
    const an = ch && ch.sprite ? resolveAnim(ch.sprite, f.anim || "idle", f.dir || "down") : null;
    return an && an.frames > 1 && an.loop !== false;
  });
  assert.ok(multi.some((f) => f.charId === "anselm"), "a resident with an idle of several frames came home: " + sim.figs().map((f) => f.charId).join(" "));
  const phases = new Set(multi.map((f) => ((f.since % 500) + 500) % 500));
  assert.deepEqual([...phases], [0], "every standing figure starts its idle on the shared phase: " + multi.map((f) => f.charId + "@" + f.since).join(" "));
});

test("basic: assignment written once per agent, places of the right kind with the right slot for every activity", () => {
  const sim = makeSim();
  sim.load("basic");
  sim.advance(600);
  const w = sim.world;
  assert.equal(w.projectKey, "local:sp1");
  assert.deepEqual(w.agents.map((a) => a.address + ":" + a.status), ["t1:working", "t2:working", "t3:working"]);
  // Leader edda is kept for an orchestrator; the others in creation order.
  assert.deepEqual(w.cast.byAddress, { t1: "bruno", t2: "mira", t3: "anselm" });
  assert.deepEqual(sim.figs().map((f) => `${f.id}:${f.agentId}:${f.state}`).filter((s) => s.startsWith("edda") || s.startsWith("till")),
    ["edda:null:home", "till:null:home"]);
  assert.equal(sim.events("agent.new").length, 3);
  sim.advance(5000);
  const writes = sim.labelWrites();
  assert.deepEqual(writes.map((e) => e.terminal + "=" + e.args[0]).sort(),
    ["t1=clankshire.char=bruno", "t2=clankshire.char=mira", "t3=clankshire.char=anselm"], "exactly once per agent");
  assert.equal(sim.agent("t1").char, "bruno", "the fake applied the label: rule 1 holds now");
  const words = w.theme.activity_words;
  const places = w.theme.activity_places;
  const tasks = { t1: "Sortierbot", t2: "Wetterdienst", t3: "Kartenleser" };
  const latest = [];
  for (let k = 0; k < 8; k++) {
    // The tag shows the new activity at once.
    sim.advance(sim.loadedAt + k * 20000 + 600 - sim.now);
    for (const [i, addr] of ["t1", "t2", "t3"].entries()) {
      const act = ACTS[(k + 3 * i) % 8];
      const fig = sim.figOf(addr);
      assert.deepEqual(tagLines(fig, w, S, sim.A), [sim.A.character(fig.charId).name, `${tasks[addr]}: ${words[act]}`], `phase ${k} ${addr}`);
    }
    sim.advance(sim.loadedAt + k * 20000 + 19500 - sim.now);
    latest.push(Math.max(...["t1", "t2", "t3"].map((a) => sim.figOf(a).goal.arrivedAt - sim.loadedAt - k * 20000)));
    const seen = new Set();
    for (const [i, addr] of ["t1", "t2", "t3"].entries()) {
      const act = ACTS[(k + 3 * i) % 8];
      const fig = sim.figOf(addr);
      assert.ok(settled(sim, fig), `phase ${k}: ${addr} (${act}) arrived: ${JSON.stringify({ tile: fig.tile, state: fig.state, goal: fig.goal && fig.goal.target })}`);
      assert.equal(sim.kindOf(fig.mapId, fig.goal.place), places[act], `phase ${k} ${addr} ${act}: place kind`);
      assert.equal(fig.state, "working");
      assert.equal(fig.anim, "work." + places[act], `phase ${k} ${addr}: slot`);
      const spot = `${fig.mapId}:${fig.goal.place}:${fig.goal.spot}`;
      assert.ok(fig.goal.spot != null && !seen.has(spot), `phase ${k}: spot ${spot} once`);
      seen.add(spot);
      const sp = sim.world.maps[fig.mapId].places.find((p) => p.id === fig.goal.place).spots[fig.goal.spot];
      assert.equal(fig.dir, sp.face, `phase ${k} ${addr}: face of the spot`);
    }
  }
  assert.ok(latest.slice(1).every((ms) => ms > 2500), "nobody leaves before the activity lasted 2.5 s: " + latest);
  // 160-165 s: t1 switches every second; the tag follows at once, the figure stays.
  sim.advance(sim.loadedAt + 160000 - sim.now);
  const f1 = sim.figOf("t1");
  const at = f1.tile.slice();
  let moved = false;
  let shown = [];
  for (let s = 0; s < 120; s++) {
    sim.advance(100);
    if (f1.leg) moved = true;
    shown.push(tagLines(f1, w, S, sim.A)[1]);
  }
  assert.equal(moved, false, "changes every second must not make the figure walk");
  assert.deepEqual(f1.tile, at);
  assert.ok(shown.includes("Sortierbot: Code") && shown.includes("Sortierbot: Break"), shown.join("|"));
  assert.equal(sim.labelWrites().length, 3, "still one write per agent");
  // 180 s: t2 killed; 190 s: t3 back at its shell (rule "beendet"): free residents again, they walk home.
  sim.advance(sim.loadedAt + 200000 - sim.now);
  assert.deepEqual(w.agents.map((a) => a.address), ["t1"]);
  assert.deepEqual(sim.events("agent.gone").map((e) => e.agent + ":" + e.char), ["t2:mira", "t3:anselm"]);
  assert.ok(sim.until(() => ["mira", "anselm"].every((id) => sim.fig(id).agentId === null && settled(sim, sim.fig(id))), 30000));
  for (const id of ["mira", "anselm"]) {
    const f = sim.fig(id);
    assert.equal(f.state, "home");
    assert.deepEqual(f.tile, sim.world.maps.lager.homes[id], `${id} at home`);
    assert.deepEqual(tagLines(f, w, S, sim.A), [sim.A.character(id).name, null], "no line 2 without agent");
  }
});

test("blocked: stops at once on the way, needs_you with the bubble of its kind; walks on after the answer", () => {
  const sim = makeSim();
  sim.load("blocked", true);
  sim.advance(600);
  sim.step(10000);
  assert.ok(sim.until(() => ["t1", "t2", "t3", "t4"].every((a) => sim.figOf(a).leg), 12000), "all four walk");
  sim.advance(500);
  const before = Object.fromEntries(["t1", "t2", "t3", "t4"].map((a) => [a, sim.figOf(a).goal.target.at.join(",")]));
  sim.step(10000);
  const want = { t1: ["needs_you", "need", "!"], t2: ["needs_you", "wonder", "?"], t3: ["needs_you", "need", "!"], t4: ["error", "idle", "×"] };
  for (const a of Object.keys(want)) {
    const f = sim.figOf(a);
    assert.deepEqual([f.state, f.bubble], [want[a][0], want[a][2]], a);
  }
  sim.advance(400);                 // one tile at 4.5 tiles/s takes 222 ms
  for (const a of Object.keys(want)) {
    const f = sim.figOf(a);
    assert.equal(f.leg, null, `${a} stands`);
    assert.equal(f.anim, want[a][1], `${a} slot`);
    assert.notEqual(f.tile.join(","), before[a], `${a} stopped on the way`);
  }
  sim.advance(5000);
  assert.ok(Object.keys(want).every((a) => !sim.figOf(a).leg), "they keep standing");
  sim.step(20000);
  assert.ok(sim.until(() => ["t1", "t2", "t3", "t4"].every((a) => settled(sim, sim.figOf(a))), 30000), "walk on and arrive");
  for (const a of Object.keys(want)) {
    const f = sim.figOf(a);
    assert.equal(f.goal.target.at.join(","), before[a], `${a}: same target as before`);
    assert.equal(f.state, "working");
    assert.equal(f.bubble, null);
  }
  // Reactions for later packages: debug:act sends an action through the source (recorded, react with after).
  sim.step(-0 + 1);
  sim.load("blocked", true);
  sim.advance(600);
  sim.step(20000);
  assert.equal(sim.agent("t1").status, "blocked");
  sim.eng.command("debug:act:keys:t1:enter");
  assert.equal(sim.world.fakeLog.filter((e) => e.verb === "keys").map((e) => e.key).join(), "keys:enter");
  assert.equal(sim.agent("t1").status, "blocked", "the reaction comes 500 fake ms later");
  sim.step(500);
  assert.equal(sim.agent("t1").status, "working");
  sim.eng.command("debug:fake:play");
  assert.equal(sim.sys.src.fake.paused, false);
  assert.equal(sim.world.errors.length, 0, JSON.stringify(sim.world.errors));
});

test("done: cheer with ✓, then the rest place; seen: idle without bubble", () => {
  const sim = makeSim();
  sim.load("done", true);
  sim.advance(1000);
  const f = sim.figOf("t1");
  assert.equal(sim.kindOf(f.mapId, f.goal.place), "forge");
  sim.step(20000);
  assert.deepEqual([f.state, f.anim, f.bubble, !!f.leg], ["done", "cheer", "✓", false]);
  sim.advance(2500);
  assert.deepEqual([f.state, f.anim, !!f.leg], ["done", "cheer", false], "3 s cheer");
  assert.ok(sim.until(() => f.leg, 1500), "then walks");
  assert.equal(f.bubble, "✓");
  assert.ok(sim.until(() => settled(sim, f), 20000));
  assert.deepEqual([f.state, f.anim, f.bubble, sim.kindOf(f.mapId, f.goal.place)], ["done", "sit", "✓", "campfire"]);
  assert.deepEqual(tagLines(f, sim.world, S, sim.A)[1], S.tagDone);
  sim.step(20000);
  assert.deepEqual([f.state, f.anim, f.bubble, !!f.leg], ["rest", "sit", null, false]);
  assert.deepEqual(sim.events("agent.status").map((e) => `${e.agent}:${e.from}>${e.to}`), ["t1:working>done", "t1:done>idle"]);
});

test("crowd: leader only for the orchestrator, extra figures with the theme's extra_name, no spot twice, door", () => {
  const sim = makeSim();
  sim.load("crowd");
  sim.advance(1000);
  const w = sim.world;
  assert.equal(w.agents.length, 11);
  assert.deepEqual(["t1", "t2", "t3", "t4"].map((a) => w.cast.byAddress[a]), ["bruno", "mira", "anselm", "till"]);
  assert.equal(sim.fig("edda").agentId, null, "edda waits for an orchestrator");
  const extras = sim.figs().filter((f) => f.id.startsWith("extra-"));
  assert.deepEqual(extras.map((f) => f.id), ["extra-t10", "extra-t11", "extra-t5", "extra-t6", "extra-t7", "extra-t8", "extra-t9"]);
  assert.deepEqual(["t5", "t6", "t7", "t8", "t9", "t10", "t11"].map((a) => tagLines(sim.figOf(a), w, S, sim.A)[0]),
    ["Mercenary 1", "Mercenary 2", "Mercenary 3", "Mercenary 4", "Mercenary 5", "Mercenary 6", "Mercenary 7"]);
  assert.ok(extras.every((f) => f.charId === "platzhalter"));
  sim.advance(10000);                       // t12, the orchestrator, comes at 10 s
  assert.equal(w.agents.length, 12);
  assert.equal(w.cast.byAddress.t12, "edda");
  assert.equal(sim.fig("edda").agentId, "t12");
  sim.advance(3000);
  assert.deepEqual(sim.labelWrites().map((e) => e.terminal).sort(), ["t1", "t12", "t2", "t3", "t4"], "one write each");
  // The command places of lager are taken (t1, t2): edda walks through the door into the command tent.
  assert.ok(sim.until(() => settled(sim, sim.fig("edda")), 40000), "edda arrives");
  const edda = sim.fig("edda");
  assert.equal(edda.mapId, "lager/zelt_kommando");
  assert.equal(sim.kindOf(edda.mapId, edda.goal.place), "command");
  sim.advance(20000);
  const spots = sim.figs().filter((f) => f.agentId && f.goal && f.goal.spot != null).map((f) => `${f.mapId}:${f.goal.place}:${f.goal.spot}`);
  assert.equal(new Set(spots).size, spots.length, "no spot twice: " + spots.join(" "));
  assert.equal(sim.figs().length, 12);
  assert.ok(sim.figs().every((f) => settled(sim, f)), "everyone at a place");
  setLang("de");
  sim.eng.emit("settings.changed", { key: "lang", value: "de" });
  sim.eng.flush();
  assert.equal(tagLines(sim.figOf("t5"), w, S, sim.A)[0], "Söldner 1");
  setLang("en");
  assert.equal(sim.labelWrites().length, 5);
});

test("two-projects: only figures of the current project, counters over both", () => {
  const sim = makeSim();
  sim.load("two-projects");
  sim.advance(1000);
  const w = sim.world;
  assert.equal(w.projectKey, "local:sp1", "first space with agents");
  assert.equal(w.agents.length, 6);
  assert.deepEqual(countAgents(w.agents), { working: 3, waiting: 2, done: 1 });
  const mine = () => sim.figs().filter((f) => f.agentId).map((f) => f.agentId).sort();
  assert.deepEqual(mine(), ["t1", "t2", "t3"]);
  assert.equal(w.agents.find((a) => a.address === "t3").task, "Archiv", "named tab as task");
  assert.deepEqual(sim.labelWrites().map((e) => e.terminal).sort(), ["t1", "t2", "t3", "t4", "t5", "t6"]);
  w.projectKey = "local:sp2";
  sim.advance(600);
  assert.deepEqual(mine(), ["t4", "t5", "t6"]);
  assert.equal(sim.sys.dump(w).auto, false);
  assert.deepEqual(sim.sys.dump(w).counts, { working: 3, waiting: 2, done: 1 });
  // Back to the real source: no agents, no project, no figures.
  sim.eng.command("debug:fake:off");
  sim.eng.flush();
  sim.advance(600);
  assert.equal(w.fakeLog, null);
  assert.deepEqual(w.agents, []);
});

test("real source: labels written once through hc, exited agent gone, its figure a free resident", async () => {
  STUB.calls = [];
  STUB.spaces = [{ id: "spX", name: "Echt", machine: null, tabs: [] }];
  const term = (patch) => Object.assign({
    address: "t5", state: "live", labels: { "herdr.space": "spX", "herdr.seen": "0", "clankshire.act": "code" },
    status: "working", turn: 0, created_ms: Date.now() - 100000, foreground: { name: "claude" }, program: { key: "claude" },
    report: { state: "working" },
  }, patch);
  const sim = makeSim();
  STUB.terminals = [term({})];
  for (let i = 0; i < 6; i++) sim.advance(500);
  await new Promise((r) => setImmediate(r));
  assert.deepEqual(STUB.calls, [["label", "t5", "clankshire.char=bruno"]], "one write, though the label shows up late");
  STUB.terminals = [term({ labels: { "herdr.space": "spX", "clankshire.char": "bruno", "clankshire.act": "code" } })];
  sim.advance(1000);
  assert.equal(STUB.calls.length, 1);
  assert.equal(sim.fig("bruno").agentId, "t5");
  // Claude ends in a tab.new terminal: back at the shell, labels stay.
  STUB.terminals = [term({ status: null, turn: 1, report: null, foreground: { name: "bash" }, program: { key: "shell" },
    labels: { "herdr.space": "spX", "clankshire.char": "bruno", "clankshire.act": "rest" } })];
  sim.advance(600);
  assert.deepEqual(sim.world.agents, []);
  assert.equal(sim.fig("bruno").agentId, null);
  assert.equal(sim.fig("bruno").state === "walking" || sim.fig("bruno").state === "home", true);
  // claude again in that shell: the same figure.
  STUB.terminals = [term({ status: "working", labels: { "herdr.space": "spX", "clankshire.char": "bruno", "clankshire.act": "read" } })];
  sim.advance(600);
  assert.equal(sim.fig("bruno").agentId, "t5");
  assert.equal(STUB.calls.length, 1, "no new write: the label holds");
  STUB.terminals = [];
  STUB.spaces = [];
  sim.advance(600);
});

test("a failed label write is recorded once and not repeated", async () => {
  STUB.calls = [];
  STUB.code = 1;
  STUB.spaces = [{ id: "spX", name: "Echt", machine: null, tabs: [] }];
  STUB.terminals = [{ address: "t5", state: "live", labels: { "herdr.space": "spX" }, status: "working", turn: 0,
    created_ms: 0, foreground: { name: "claude" } }];
  const sim = makeSim();
  sim.advance(2000);
  await new Promise((r) => setImmediate(r));
  assert.equal(STUB.calls.length, 1);
  assert.equal(sim.world.errors.length, 1);
  assert.match(sim.world.errors[0].msg, /clankshire.char=bruno on t5/);
  STUB.code = 0;
  STUB.terminals = [];
  STUB.spaces = [];
});

// ---- review findings (B1 rework) ---------------------------------------------------------------------
const AGENT = (address, space, act, extra) => Object.assign({
  address, labels: { "herdr.space": space, "clankshire.task": "Task " + address, "clankshire.act": act }, status: "working",
  turn: 0, report: { state: "working", msg: "x" },
}, extra || {});
const BLOCK = { status: "blocked", report: { state: "blocked", kind: "permission", msg: "approve Bash: ls" } };

test("a second block while walking stops the figure again (stopping is cleared by every goal that walks)", () => {
  const sim = makeSim();
  const sc = fixture("blocked");
  sc.terminals = sc.terminals.slice(0, 1);
  sc.timeline = [
    { at: 10000, terminal: "t1", set: { "labels.clankshire.act": "shell" } },
    { at: 20000, terminal: "t1", set: Object.assign({ turn: 1 }, BLOCK) },
    { at: 20100, terminal: "t1", set: { status: "working", report: { state: "working" } } },
    { at: 30000, terminal: "t1", set: BLOCK },
  ];
  sim.sys.useSource(sim.world, { scenario: sc, name: "x", paused: true });
  sim.eng.flush();
  sim.advance(600);
  sim.step(10000);
  const f = sim.figOf("t1");
  assert.ok(sim.until(() => f.leg, 12000), "walks");
  sim.advance(300);
  sim.step(10000);                     // blocked
  assert.equal(f.state, "needs_you");
  sim.step(100);                       // answered inside the stop leg: a second sync before the figure stands
  assert.equal(f.state, "walking");
  sim.advance(1000);
  assert.ok(f.leg, "walks on");
  sim.step(9900);                      // blocked again while walking
  assert.equal(f.state, "needs_you");
  sim.advance(400);
  assert.equal(f.leg, null, "stands within a tile");
  const at = f.tile.slice();
  sim.advance(3000);
  assert.deepEqual([f.tile, f.leg, f.anim], [at, null, "need"], "and keeps standing");
});

test("a figure that stops never ends on a tile another figure holds (Spec 02 §6), it walks on to a free one", () => {
  const sim = makeSim();
  const sc = {
    spaces: [{ id: "sp1", name: "Teichner", machine: null, tabs: [] }],
    terminals: [1, 2, 3].map((i) => AGENT("t" + i, "sp1", "code", { created_ms: -60000 + i * 1000 })),
    timeline: [],
    react: [{ on: "interrupt", set: BLOCK }],
  };
  sim.sys.useSource(sim.world, { scenario: sc, name: "stack", paused: true });
  sim.eng.flush();
  sim.advance(10000);
  const figs = ["t1", "t2", "t3"].map((a) => sim.figOf(a));
  assert.ok(figs.every((f) => settled(sim, f) && sim.kindOf(f.mapId, f.goal.place) === "forge"), "three at the forge");
  const mover = figs.find((f) => f.tile[0] === 9 && f.tile[1] === 10);
  assert.ok(mover, "one stands at (9,10): " + figs.map((f) => f.tile.join(",")).join(" "));
  const others = figs.filter((f) => f !== mover);
  sim.eng.command(`debug:act:label:${mover.agentId}:clankshire.act=research`);   // to the lookout, along row 10
  const held = () => others.some((o) => o.tile[0] === sim.sys.nextStop(sim.world, mover, sim.now)[0]
    && o.tile[1] === sim.sys.nextStop(sim.world, mover, sim.now)[1]);
  assert.ok(sim.until(() => mover.leg && held(), 15000), "the way passes a forge spot");
  sim.eng.command(`debug:act:interrupt:${mover.agentId}`);                   // reaction: blocked at once
  sim.eng.flush();
  assert.equal(mover.state, "needs_you");
  sim.advance(2000);
  assert.equal(mover.leg, null, "stands");
  assert.equal(mover.anim, "need");
  assert.ok(others.every((o) => o.tile.join() !== mover.tile.join()), `not on ${mover.tile} of another figure`);
  const standing = sim.figs().filter((f) => !f.leg).map((f) => f.mapId + ":" + f.tile.join());
  assert.equal(new Set(standing).size, standing.length, "no tile twice: " + standing.join(" "));
  sim.advance(5000);
  assert.equal(mover.leg, null, "keeps standing");
  assert.equal(sim.world.errors.length, 0, JSON.stringify(sim.world.errors));
});

test("bad debug commands are reported, never switch the system off; commands wait for a scenario that loads", async () => {
  const sim = makeSim();
  for (let i = 0; i < 4; i++) sim.step(1000);                // no scenario running
  sim.eng.command("debug:act:keys");
  sim.eng.command("debug:fake");
  const s = sim.eng.systems.find((x) => x.id === "agents");
  assert.deepEqual([s.on, s.errors], [true, 0]);
  assert.equal(sim.world.errors.length, 6);
  assert.match(sim.sys.dump(sim.world).cmd_error, /debug:fake: needs <scenario>/);
  // debug:fake reads its file asynchronously: what comes right after it runs once the scenario is there, in order.
  sim.sys.src.loadScenario = async (name) => fixture(name);
  sim.world.errors = [];
  sim.eng.command("debug:fake:blocked:paused");
  sim.eng.command("debug:step:20000");
  sim.eng.command("debug:act:keys:t1:enter");
  sim.eng.command("debug:step:abc");
  assert.deepEqual(sim.sys.dump(sim.world).waiting, ["debug:step:20000", "debug:act:keys:t1:enter", "debug:step:abc"]);
  await new Promise((r) => setImmediate(r));
  sim.eng.flush();
  assert.equal(sim.sys.src.fake.info(sim.now).t, 20000, "the step ran after the load");
  assert.deepEqual(sim.world.fakeLog.filter((e) => e.verb === "keys").map((e) => e.at), [20000], "then the action");
  assert.equal(sim.world.errors.length, 1, "then the bad step: " + JSON.stringify(sim.world.errors));
  sim.step(500);
  assert.equal(sim.agent("t1").status, "working", "the reaction of the action came");
  assert.equal(s.on, true);
});

test("the chosen project changes when it has no agents left and another one has; the HUD shows the space name", () => {
  STUB.spaces = [{ id: "spA", name: "Teich", machine: null, tabs: [] }, { id: "spB", name: "Zweit", machine: null, tabs: [] }];
  const shell = { address: "t1", state: "live", labels: { "herdr.space": "spA" }, status: null, turn: 0, foreground: { name: "bash" } };
  const live = (address, space) => ({ address, state: "live", labels: { "herdr.space": space, "clankshire.act": "code" },
    status: "working", turn: 0, created_ms: Date.now(), foreground: { name: "claude" }, report: { state: "working" } });
  STUB.terminals = [shell, live("t4", "spB")];
  const sim = makeSim();
  sim.advance(1000);
  assert.equal(sim.world.projectKey, "local:spB", "the only space with agents");
  assert.equal(sim.sys.dump(sim.world).auto, true);
  assert.equal(projectName(sim.world, S), "Zweit", "the space name, not the key");
  STUB.terminals = [live("t1", "spA"), live("t4", "spB")];
  sim.advance(1000);
  assert.equal(sim.world.projectKey, "local:spB", "keeps while it has agents");
  STUB.terminals = [live("t1", "spA")];
  sim.advance(1000);
  assert.equal(sim.world.projectKey, "local:spA", "t4 gone: the project with agents");
  assert.equal(projectName(sim.world, S), "Teich");
  assert.ok(sim.figOf("t1"), "t1 has a figure");
  STUB.terminals = [];
  sim.advance(1000);
  assert.equal(sim.world.projectKey, "local:spA", "no agents anywhere: the project stays while its space exists");
  sim.world.worldFile = lagerWorld({ "local:spA": { name: "Mein Teich" } });
  assert.equal(projectName(sim.world, S), "Mein Teich", "world.json names it");
  STUB.spaces = [];
  sim.advance(1000);
  assert.equal(sim.world.projectKey, null);
  assert.equal(projectName(sim.world, S), S.noProject);
});

test("the first agent of a world without agents: its resident walks from home, it is not put onto the place", () => {
  STUB.spaces = [{ id: "spX", name: "Echt", machine: null, tabs: [] }];
  STUB.terminals = [];
  const sim = makeSim();
  sim.advance(1500);
  assert.equal(sim.world.figures.size, 5, "the residents stand at home before");
  STUB.terminals = [{ address: "t5", state: "live", labels: { "herdr.space": "spX", "clankshire.act": "read" }, status: "working",
    turn: 0, created_ms: Date.now(), foreground: { name: "claude" }, report: { state: "working" } }];
  sim.advance(500);
  const f = sim.fig("bruno");
  assert.equal(f.agentId, "t5");
  assert.deepEqual(f.tile, sim.world.maps.lager.homes.bruno, "starts at home");
  assert.equal(f.state, "walking");
  assert.ok(f.leg, "walks at once");
  assert.ok(sim.until(() => settled(sim, f), 20000), "arrives");
  assert.equal(sim.kindOf(f.mapId, f.goal.place), "table");
  STUB.terminals = [];
  STUB.spaces = [];
  sim.advance(600);
});
