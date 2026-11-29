// C3 (systems/filter.js): the filter's form and activity, the tour by urgency (PLAN §13), the quick search's ranking
// with typos (Spec 04 §9), and the system's dims and agent order on a small world.
import { test } from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";

// systems/filter.js imports setAgentOrder from the app's "herdr", which does not exist in node: a recording stand-in.
globalThis.__agentOrders = [];
registerHooks({
  resolve(spec, ctx, next) {
    if (spec === "herdr") {
      const src = "export function setAgentOrder(l) { globalThis.__agentOrders.push(l.slice()); return null; }";
      return { url: "data:text/javascript," + encodeURIComponent(src), shortCircuit: true };
    }
    return next(spec, ctx);
  },
});

const SRC = new URL("../../mod/clankshire/src/", import.meta.url).href;
const F = await import(SRC + "systems/filter.js");

test("normFilter: unique strings, a text, keepBlocked on unless false; isActive needs a restriction", () => {
  assert.deepEqual(F.normFilter(null), { projects: [], states: [], activities: [], chars: [], text: "", keepBlocked: true });
  assert.deepEqual(F.normFilter({ projects: ["a", "a", 3, "", "b"], text: 5, keepBlocked: 0 }),
    { projects: ["a", "b"], states: [], activities: [], chars: [], text: "", keepBlocked: true });
  assert.equal(F.normFilter({ keepBlocked: false }).keepBlocked, false);
  assert.equal(F.isActive(F.normFilter({})), false, "empty lists mean everything");
  assert.equal(F.isActive({ keepBlocked: false, projects: [], text: "  " }), false, "keepBlocked alone restricts nothing");
  assert.equal(F.isActive({ projects: ["local:sp1"] }), true);
  assert.equal(F.isActive({ text: "mira" }), true);
  assert.deepEqual(F.filterParts({ projects: ["a", "b"], text: " x " }), { projects: 2, states: 0, activities: 0, chars: 0, text: "x" });
});

test("urgencyOrder: waiting -> done -> follows you -> last active; stable ties by address", () => {
  const ag = (address, status, statusMs) => ({ address, status, statusMs });
  const list = [
    ag("t1", "working", 500), ag("t2", "done", 300), ag("t3", "blocked", 200), ag("t4", "idle", 900),
    ag("t5", "error", 100), ag("t6", "working", 800), ag("t7", "done", 100), ag("t8", "working", 100),
  ];
  const following = (a) => a === "t8";
  assert.deepEqual(F.urgencyOrder(list, following), ["t5", "t3", "t7", "t2", "t8", "t4", "t6", "t1"]);
  assert.deepEqual(F.urgencyOrder(list.slice().reverse(), following), F.urgencyOrder(list, following), "order of input");
  assert.deepEqual(F.urgencyOrder([ag("b", "working", 5), ag("a", "working", 5)], null), ["a", "b"]);
});

test("fuzzyScore and rankHits: part of name, task, project; one swapped pair of letters still finds; at most 8", () => {
  assert.ok(F.fuzzyScore("wetter", "Wetterdienst") > 0);
  assert.ok(F.fuzzyScore("Wettredienst", "Wetterdienst") > 0, "neighbouring letters swapped");
  assert.ok(F.fuzzyScore("Wettredienst", "Wetterdienst") < F.fuzzyScore("Wetterdienst", "Wetterdienst"));
  assert.equal(F.fuzzyScore("xyz", "Wetterdienst"), 0);
  const cands = [
    { agent: "t1", fields: ["Mira", "Sortierbot", "Teichner"], order: 1 },
    { agent: "t2", fields: ["Bruno", "Wetterdienst", "Teichner"], order: 0 },
    { agent: "t4", fields: ["Kaja", "Hafen", "Werkstatt"], order: 2 },
  ];
  assert.deepEqual(F.rankHits("wetter", cands).map((h) => h.agent), ["t2"]);
  assert.deepEqual(F.rankHits("werk", cands).map((h) => h.agent), ["t4"]);
  assert.deepEqual(F.rankHits("Miar", cands).map((h) => h.agent), ["t1"], "typo in the name");
  assert.deepEqual(F.rankHits("", cands).map((h) => h.agent), ["t2", "t1", "t4"], "empty: tour order");
  const many = Array.from({ length: 20 }, (_, i) => ({ agent: "a" + i, fields: ["Agent " + i], order: i }));
  assert.equal(F.rankHits("agent", many).length, F.HITS);
  assert.equal(F.HITS, 8);
});

function fakeWorld() {
  const figs = new Map();
  const fig = (id, agentId, charId, mapId) => ({ id, agentId, charId, mapId, tile: [1, 1], pos: [0, 0], dim: false });
  figs.set("mira", fig("mira", "t1", "mira", "m"));
  figs.set("bruno", fig("bruno", "t2", "bruno", "m"));
  figs.set("kaja", fig("kaja", null, "kaja", "m"));
  return {
    settings: {}, figures: figs, projectKey: "local:sp1", errors: [], dirty: false,
    cast: { byAddress: { t1: "mira", t2: "bruno", t4: "selma" } },
    agents: [
      { address: "t1", id: "t1", project: "local:sp1", status: "working", activity: "code", task: "Sortierbot", statusMs: 10 },
      { address: "t2", id: "t2", project: "local:sp1", status: "blocked", task: "Wetterdienst", statusMs: 20 },
      { address: "t4", id: "t4", project: "local:sp2", status: "working", activity: "test", task: "Hafen", statusMs: 30 },
    ],
    herdr: { fake: false },
  };
}

function system(world) {
  const sys = Object.create(F.default);
  const store = { data: { "client.json": { format: 1 } }, saved: [], save(name, obj) { this.saved.push([name, obj]); return Promise.resolve(); } };
  const ctx = { world, store, assets: null, emit() {}, closePanel() {}, openPanel() {} };
  sys.init(ctx);
  return { sys, store };
}

test("the system: dims of non-matches, keepBlocked, a free resident counts as idle, client.json, templates", () => {
  const w = fakeWorld();
  const { sys, store } = system(w);
  sys.apply(w, 0);
  assert.deepEqual([...w.figures.values()].map((f) => f.dim), [false, false, false], "no filter: nobody dimmed");
  w.filterApi.set({ projects: ["local:sp2"] }, "test");
  assert.equal(w.figures.get("mira").dim, true);
  assert.equal(w.figures.get("bruno").dim, false, "blocked stays while keepBlocked is on");
  assert.equal(w.figures.get("kaja").dim, true, "a free resident of sp1");
  assert.equal(w.agentShown("t1"), false);
  assert.equal(w.agentShown("t2"), true);
  assert.equal(w.agentShown("t4"), true);
  w.filterApi.set({ projects: ["local:sp2"], keepBlocked: false }, "test");
  assert.equal(w.figures.get("bruno").dim, true, "keepBlocked off: the blocked agent of sp1 goes");
  assert.equal(w.agentShown("t2"), false);
  assert.deepEqual(store.data["client.json"].filter.projects, ["local:sp2"]);
  assert.equal(w.settings.filter.keepBlocked, false);
  w.filterApi.set({ states: ["idle"] }, "test");
  assert.equal(w.figures.get("kaja").dim, false, "state free: the resident without an agent");
  assert.equal(w.figures.get("mira").dim, true);
  w.filterApi.set({ activities: ["code"] }, "test");
  assert.deepEqual(sys.dims, ["kaja"], "activity code: Mira shown, Bruno blocked stays");
  w.filterApi.set({ chars: ["bruno"], keepBlocked: false }, "test");
  assert.deepEqual(sys.dims, ["kaja", "mira"]);
  w.filterApi.set({ text: "sortier" }, "test");
  assert.deepEqual(sys.dims, ["kaja"], "text: the task");
  assert.equal(w.filterApi.save(2), true);
  w.filterApi.clear();
  assert.equal(w.filterApi.active(), false);
  assert.deepEqual(sys.dims, []);
  assert.equal(w.filterApi.load(1), false, "slot 1 is empty");
  assert.equal(w.filterApi.load(2), true);
  assert.equal(w.filter.text, "sortier");
  assert.equal(store.data["client.json"].filter_templates[1].text, "sortier");
  const again = system(Object.assign(fakeWorld(), { settings: { filter: w.filter, filter_templates: store.data["client.json"].filter_templates } }));
  assert.equal(again.sys.templates[1].text, "sortier", "templates come back from client.json");
  assert.equal(again.sys.ctx.world.filter.text, "sortier", "the active filter comes back too");
});

test("the agent order goes to setAgentOrder only when it changes, never with the fake source", () => {
  const w = fakeWorld();
  const { sys } = system(w);
  globalThis.__agentOrders.length = 0;
  sys.syncOrder(w, 1);
  sys.syncOrder(w, 2);
  assert.deepEqual(globalThis.__agentOrders, [["t2", "t4", "t1"]]);
  w.agents[0].status = "done";
  sys.syncOrder(w, 3);
  assert.deepEqual(globalThis.__agentOrders[1], ["t2", "t1", "t4"]);
  const f = fakeWorld();
  f.herdr = { fake: true };
  const s2 = system(f).sys;
  s2.syncOrder(f, 1);
  assert.equal(globalThis.__agentOrders.length, 2);
  assert.equal(s2.order.applied, "fake");
  assert.deepEqual(s2.order.list, ["t2", "t4", "t1"]);
});

test("agentShown follows a status change before the next tick (systems/notices.js asks first in the same turn)", () => {
  const w = fakeWorld();
  const { sys } = system(w);
  w.filterApi.set({ states: ["working"], keepBlocked: false }, "test");
  assert.equal(w.agentShown("t1"), true);
  w.agents[0].status = "done";                          // no apply() in between
  assert.equal(w.agentShown("t1"), false, "the cached answer of the working agent is not reused");
  w.agents[0].status = "working";
  assert.equal(w.agentShown("t1"), true);
  assert.deepEqual(sys.dump(w).hidden, ["t2"]);
});

test("filterApi.urgency: the tour's order with 'follows you' (the overview's list, the quick search)", () => {
  const w = fakeWorld();
  system(w);
  w.agents.push({ address: "t5", id: "t5", project: "local:sp1", status: "working", statusMs: 5 });
  assert.deepEqual(w.filterApi.urgency(), ["t2", "t4", "t1", "t5"], "nobody follows: last active first");
  w.figures.set("selma", { id: "selma", agentId: "t5", charId: "selma", mapId: "m", tile: [1, 1] });
  w.escort = { following: (id) => id === "selma" };
  assert.deepEqual(w.filterApi.urgency(), ["t2", "t5", "t4", "t1"], "t5 follows the player: before the rest");
  assert.deepEqual(w.filterApi.urgency(w.agents.slice(0, 1)), ["t1"]);
});

test("oneLine: line breaks and runs of spaces collapsed, cut with an ellipsis", () => {
  assert.equal(F.oneLine("Fix the\n  build\tnow", 40), "Fix the build now");
  assert.equal(F.oneLine(null, 10), "");
  const long = "x".repeat(300);
  assert.equal(Array.from(F.oneLine(long, F.CLIP.task)).length, F.CLIP.task);
  assert.ok(F.oneLine(long, 10).endsWith("…"));
  assert.equal(F.oneLine("abc", 3), "abc");
  assert.ok(!F.oneLine("line one\nline two\nline three " + long, 40).includes("\n"));
});

test("miniSize: the build's own arithmetic (bake.py minimap: whole divisor, floor), never one pixel off", () => {
  // lager2: 64 x 36 tiles of 32 px, scale 0.2 -> divisor 5, 2048 // 5 = 409 (rounding 409.6 would give 410)
  assert.deepEqual(F.miniSize({ size: [64, 36], tile: 32, mini: { file: "x", scale: 0.2 } }), { div: 5, w: 409, h: 230 });
  assert.deepEqual(F.miniSize({ size: [60, 34], tile: 32, mini: { file: "x", scale: 0.25 } }), { div: 4, w: 480, h: 272 });
  assert.deepEqual(F.miniSize({ size: [10, 10], tile: 16, mini: { file: "x", scale: 1 } }), { div: 1, w: 160, h: 160 });
  assert.deepEqual(F.miniSize({ size: [10, 10], tile: 16 }), { div: 0, w: 0, h: 0 });
});
