// C2: the shared building blocks of mod/clankshire/src/systems/projects.js (world.json per space, the project list) and
// pickTheme's rule for entries written on first sight ("auto").
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  reconcile, projectRows, themeMaps, templateOf, isEntry, countAgents, saveProject, GONE_KEEP_MS, entrySig,
} from "../../mod/clankshire/src/systems/projects.js";
import projectsSystem from "../../mod/clankshire/src/systems/projects.js";
import { pickTheme } from "../../mod/clankshire/src/pure/theme.js";

const DEF = { theme: "lager", map: "lager2" };
const MANIFEST = {
  themes: {
    lager: { map_template: "lager2", maps: { lager: {}, lager2: {}, "lager2/schmiede": {}, testfeld: { from: "platzhalter" } } },
    platzhalter: { map_template: "testfeld", maps: { testfeld: {}, "testfeld/haus": {} } },
  },
};

test("themeMaps: top-level maps, start map first; templateOf", () => {
  assert.deepEqual(themeMaps(MANIFEST, "lager"), ["lager2", "lager", "testfeld"]);
  assert.deepEqual(themeMaps(MANIFEST, "platzhalter"), ["testfeld"]);
  assert.deepEqual(themeMaps(MANIFEST, "nope"), []);
  assert.equal(templateOf(MANIFEST, "lager"), "lager2");
  assert.equal(templateOf(null, "lager"), null);
});

test("reconcile: every space gets an auto entry with the default theme and its start map (keys per Spec 05 §2)", () => {
  const p = {};
  const r = reconcile(p, [{ id: "sp1", name: "Teichner", machine: null }, { id: "sp2", name: "Werkstatt", machine: null }], {}, 1000, DEF);
  assert.deepEqual(r.added, ["local:sp1", "local:sp2"]);
  assert.ok(r.changed);
  assert.deepEqual(p["local:sp1"], { name: "Teichner", map: "lager2", theme: "lager", residents: null, auto: true });
  // again: nothing to do
  assert.equal(reconcile(p, [{ id: "sp1", name: "Teichner" }, { id: "sp2", name: "Werkstatt" }], {}, 2000, DEF).changed, false);
});

test("reconcile: keys for shared_core self, a machine name and null, with and without machine", () => {
  const spaces = [{ id: "sp1", name: "A", machine: null }, { id: "burg/sp3", name: "B", machine: "burg" }];
  const keys = (client) => {
    const p = {};
    reconcile(p, spaces, client, 1, DEF);
    return Object.keys(p).sort();
  };
  assert.deepEqual(keys({ shared_core: "self" }), ["local:sp3", "shared:sp1"]);
  assert.deepEqual(keys({ shared_core: "burg" }), ["local:sp1", "shared:sp3"]);
  assert.deepEqual(keys({ shared_core: null }), ["local:sp1", "local:sp3"]);
  assert.deepEqual(keys({}), ["local:sp1", "local:sp3"]);
});

test("reconcile: a set-up entry is kept; a renamed space renames it", () => {
  const p = { "local:sp1": { name: "Old", map: "testfeld", theme: "platzhalter", residents: ["edda"] } };
  const r = reconcile(p, [{ id: "sp1", name: "New" }], {}, 5, DEF);
  assert.deepEqual(r.renamed, ["local:sp1"]);
  assert.deepEqual(p["local:sp1"], { name: "New", map: "testfeld", theme: "platzhalter", residents: ["edda"] });
});

test("reconcile: a gone space stays 30 days, comes back without the mark, is removed after", () => {
  const p = { "local:sp1": { name: "A", map: "lager", theme: "lager", residents: null }, "local:sp9": { name: "Z", auto: true } };
  const live = [{ id: "sp1", name: "A" }];
  let r = reconcile(p, live, {}, 1000, DEF);
  assert.deepEqual(r.gone, ["local:sp9"]);
  assert.equal(p["local:sp9"].gone, 1000);
  r = reconcile(p, live, {}, 1000 + GONE_KEEP_MS, DEF);              // exactly 30 days: still there
  assert.equal(r.changed, false);
  assert.ok(p["local:sp9"]);
  r = reconcile(p, [...live, { id: "sp9", name: "Z" }], {}, 2000, DEF);
  assert.deepEqual(r.back, ["local:sp9"]);
  assert.equal(p["local:sp9"].gone, undefined);
  reconcile(p, live, {}, 3000, DEF);
  r = reconcile(p, live, {}, 3001 + GONE_KEEP_MS, DEF);
  assert.deepEqual(r.removed, ["local:sp9"]);
  assert.equal(p["local:sp9"], undefined);
});

test("reconcile: no spaces at all (no data, fake scenario empty) marks nothing gone", () => {
  const p = { "local:sp1": { name: "A" } };
  const r = reconcile(p, [], {}, 1000, DEF);
  assert.equal(r.changed, false);
  assert.equal(p["local:sp1"].gone, undefined);
});

test("projectRows: names, realm, counts, set-up entry vs auto entry", () => {
  const rows = projectRows({
    spaces: [{ id: "sp1", name: "Teichner", machine: null }, { id: "burg/sp3", name: "", machine: "burg" }],
    agents: [{ project: "shared:sp1", status: "working" }, { project: "shared:sp1", status: "blocked" },
      { project: "shared:sp1", status: "done" }, { project: "local:sp3", status: "error" }],
    projects: { "shared:sp1": { name: "X", theme: "platzhalter", map: "testfeld" }, "local:sp3": { name: "Burg", theme: "platzhalter", map: "testfeld", auto: true } },
    client: { shared_core: "self" }, themeIds: ["lager", "platzhalter"], manifest: MANIFEST, defaultTheme: "lager",
  });
  assert.deepEqual(rows.map((r) => [r.key, r.name, r.realm, r.entry, r.auto, r.theme, r.map, r.agents]), [
    ["shared:sp1", "Teichner", "shared", true, false, "platzhalter", "testfeld", 3],
    ["local:sp3", "Burg", "local", false, true, "lager", "lager2", 1],
  ]);
  assert.deepEqual(rows[0].counts, { working: 1, waiting: 1, done: 1 });
  assert.deepEqual(rows[1].counts, { working: 0, waiting: 1, done: 0 });
  assert.equal(rows[1].id, "burg/sp3");
  assert.equal(rows[1].space, "sp3");
});

test("isEntry, countAgents", () => {
  assert.equal(isEntry({ theme: "lager" }), true);
  assert.equal(isEntry({ theme: "lager", auto: true }), false);
  assert.equal(isEntry(null), false);
  assert.deepEqual(countAgents([{ project: "a", status: "working" }, { project: "b", status: "working" }], "a"), { working: 1, waiting: 0, done: 0 });
});

test("saveProject: fields over the old entry, auto and gone dropped, residents kept; through store.updateWorld", () => {
  const calls = [];
  const store = { data: { "world.json": { format: 1, projects: { "local:sp1": { name: "A", auto: true, gone: 5, residents: ["edda"] } } } } };
  store.updateWorld = (fn) => {
    calls.push(fn);
    const copy = JSON.parse(JSON.stringify(store.data["world.json"]));
    store.data["world.json"] = fn(copy) || copy;
    return Promise.resolve(store.data["world.json"]);
  };
  const world = { worldFile: store.data["world.json"] };
  saveProject(store, world, "local:sp1", { name: "A", theme: "lager", map: "lager" });
  assert.equal(calls.length, 1);
  assert.equal(world.worldFile, store.data["world.json"]);
  assert.deepEqual(world.worldFile.projects["local:sp1"], { name: "A", residents: ["edda"], theme: "lager", map: "lager" });
  saveProject(store, world, "local:sp2", { name: "B", theme: "lager", map: "lager2" });
  assert.deepEqual(world.worldFile.projects["local:sp2"], { name: "B", theme: "lager", map: "lager2", residents: null });
  // the patch is repeatable: run on another copy (what is on disk) it gives the same entry
  const disk = { format: 1, projects: { other: { name: "O" } } };
  calls[1](disk);
  assert.deepEqual(disk.projects, { other: { name: "O" }, "local:sp2": { name: "B", theme: "lager", map: "lager2", residents: null } });
});

test("pickTheme: an auto entry does not choose the theme (the setting or default applies)", () => {
  const base = { ids: ["lager", "platzhalter"], project: "local:sp1", settings: { theme: "platzhalter" }, defaultId: "lager" };
  assert.equal(pickTheme({ ...base, projects: { "local:sp1": { theme: "lager", auto: true } } }).by, "client");
  const p = pickTheme({ ...base, projects: { "local:sp1": { theme: "lager" } } });
  assert.deepEqual([p.id, p.by], ["lager", "project"]);
});

// ---- the current project's entry (fix stage: residents of auto entries, a map change seen during a travel) ------
function followRig(worldFile) {
  const events = [], goes = [];
  const travel = { phase: null, busy() { return this.phase != null; }, go(key, o) { goes.push([key, o]); return { ok: true }; } };
  const store = { data: { "world.json": worldFile } };
  const sys = Object.create(projectsSystem);
  sys.init({ store, emit: (type, data) => events.push([type, data]) });
  const world = { projectKey: "local:sp1", worldFile, travel };
  sys.follow(world);
  return { sys, world, store, travel, events, goes };
}

test("entrySig: residents of an auto entry count, its map and theme do not", () => {
  const w = { projectKey: "local:sp1", worldFile: { projects: { "local:sp1": { map: "lager2", theme: "lager", residents: ["x"], auto: true } } } };
  assert.deepEqual(entrySig(w), { key: "local:sp1", map: null, theme: null, residents: JSON.stringify(["x"]) });
  w.worldFile.projects["local:sp1"].auto = undefined;
  assert.equal(entrySig(w).map, "lager2");
});

test("follow: an outside edit of an auto entry's residents sends project.updated", () => {
  const r = followRig({ projects: { "local:sp1": { name: "A", map: "lager2", theme: "lager", residents: null, auto: true } } });
  r.store.data["world.json"] = { projects: { "local:sp1": { name: "A", map: "lager2", theme: "lager", residents: ["edda"], auto: true } } };
  r.sys.follow(r.world);
  assert.deepEqual(r.events, [["project.updated", { key: "local:sp1", why: "entry" }]]);
  assert.equal(r.goes.length, 0);
});

test("follow: a map change seen during a travel is not lost: it travels once the travel is over", () => {
  const r = followRig({ projects: { "local:sp1": { name: "A", map: "lager2", theme: "lager", residents: null } } });
  r.travel.phase = "in";
  r.store.data["world.json"] = { projects: { "local:sp1": { name: "A", map: "lager", theme: "lager", residents: null } } };
  r.sys.follow(r.world);
  assert.equal(r.goes.length, 0);
  r.travel.phase = null;
  r.sys.follow(r.world);
  assert.equal(r.goes.length, 1);
  assert.equal(r.goes[0][0], "local:sp1");
  r.sys.follow(r.world);
  assert.equal(r.goes.length, 1, "once");
});
