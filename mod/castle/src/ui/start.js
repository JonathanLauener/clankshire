// start.js - the start menu (package M2; Spec 04 §11, §14; G2: "Continue · Choose project / map · Join a friend's
// session · Settings"). Shown at the first start of the world after the app started (not when the classic chord comes back to
// the world: a module flag remembers that this app run already had its start; module code runs once per source
// version and is shared by every copy of the mod, research/herdr-app-0.1.14/AGENTS.md), unless client.json
// "start_menu" is false (switch in the settings, Display).
//
// While it is open the world does not run (Nachtrag 3): main.js draws no map (the menu covers the window), starts no
// logic timer, arms no job timer and ticks no system, so no agent figure, no notice and no timer exists until a
// choice is made; then the world starts as after an app start. Background: the title picture of the default theme,
// else a dialog background (pure/theme.js titleOf), else the theme's backdrop colour; fitted like the dialog view.
// Title: the default theme's name from the manifest, below it "Herdr Castle".
//
// Entries (keys from the key map: up/down (W/S), interact (E/Enter), back (Esc); the arrow keys always work):
//   continue  (chosen first) the last project (client.json "last_project", restored into world.projectKey at boot so
//             its theme applies before the start map is chosen), the last map and position (positions.json). After a
//             map of the list (no last project, client.json "last_theme"): that theme for this run, applied only when
//             Continue is chosen (before, the default theme stays the default: title, presets, settings), then the
//             last map and position of that theme (positions.json "last").
//   choose    the projects of the running Herdr session (every space a project, key per Spec 05 §2: agents, theme
//             and map) and below them the maps of every theme (each theme's own top-level maps). A project with an
//             entry in world.json goes there at once; one without asks for theme and map first (default: the
//             default theme and its start map). The choice writes world.json projects.<key> (name, theme, map,
//             residents kept), sets world.projectKey and puts the player where Spec 04 §11 says for travel: the last
//             position on that map (positions.json), else the spawn "tor", else "default" (no fly-in: the world was
//             not drawn). A map of the list visits that map (same placement): no fixed project (the agents system
//             picks one as before), the map's theme for this run (client setting "theme", not written) and
//             remembered as client.json "last_theme" for Continue.
//   join      shown, but locked: joining over the network comes with the multiplayer part (F0–F2)
//   settings  the settings menu (ui/settings.js, args { from: "start" }); when it closes, the start menu opens
//             again on this line (sync() in every settle)
//   classic   layout.switch main (the only call into Herdr here)
// Esc does nothing in the main list; in the project list and in the theme/map step it goes back one step.
// The default theme (title, background, preset of a project without entry) is client.json "theme" as saved (Spec 01
// §6), else the content's default: never a theme that only applies to this run (last_theme, debug:set:theme).
// While no choice is made, main.js does not switch the theme (a change in the settings opened from here takes
// effect with the choice, so no theme.changed reaches the systems) and debug:step / debug:act wait for the choice.
//
//   createStart(view) -> controller (main.js: view.start, world.start)
//     boot()        decides whether the menu shows (before the theme is picked) and restores the last project
//     afterBoot()   opens the menu, or finishes at once (no menu)
//     active()      true until a choice is made (the world does not run)
//     holdsTimers() true until a choice is made, also while the settings opened from here are open (no logic
//                   timer, no job timer)
//     hold(cmd)     debug:step / debug:act before the choice: kept, run right after it (no figure before the choice)
//     sync()        reopens the menu when another panel (the settings) closed while no choice was made
//     background(r) the full-window background element (also behind the settings opened from here)
//     dump()        dump field "start"
//   default export: the panel "start" (registry.js PANELS); startSystem: debug commands (registry.js SYSTEMS)
//     debug:start:arm   the next copy of the world (layout switch) shows the menu as after an app start
import { div, image } from "gpui-kit";
import { v_flex } from "gpui-base";
import { run } from "herdr";
import { pickTheme, dialogFit, titleOf, factorsOf, textOf } from "../pure/theme.js";
import { projectKey, stripMachine, realmOf } from "../pure/ids.js";
import { normalizeAgents } from "../pure/model.js";
import { footBox, boxAt, boxFree } from "../pure/freemove.js";
import { tileAt } from "../pure/motion.js";
import { mapOf } from "../state.js";
import { menuKey } from "./settings.js";
import { getLang } from "../strings.js";

export const ITEMS = ["continue", "choose", "join", "settings", "classic"];
export const LOCKED = ["join"];
export const PANEL_W = 300;          // drawing pixels
export const VISIBLE = 10;           // rows of the project list shown at once
const SETUP = ["theme", "map", "go"];
const MAX_REOPEN = 5;                // the menu failed this often in a row: the world starts (never stuck)
const HELD = ["step", "act"];        // debug commands of the agents system that wait for the choice

// Once per app run (module scope on purpose, see the head of this file).
const RUN = { decided: false, armed: false };

function isObj(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

function clone(v) {
  return v == null ? v : JSON.parse(JSON.stringify(v));
}

function step(list, value, dir) {
  if (!list.length) return value;
  const i = list.indexOf(value);
  return list[((i < 0 ? 0 : i + dir) % list.length + list.length) % list.length];
}

export function createStart(view) {
  const C = {
    pending: false, reason: null, chosen: null, restored: null, dropped: null, armedBoot: false,
    lastSel: "continue", reopens: 0, opens: 0, error: null, runTheme: null, held: [], placed: null,
  };

  const A = () => view.assets;
  const W = () => view.world;
  const raw = (id) => (A() && A().manifest.themes ? A().manifest.themes[id] : null) || null;

  // ---- deciding at boot ------------------------------------------------------------------------------------------
  C.boot = () => {
    const w = W(), st = w.settings || {};
    const want = st.start_menu !== false;
    const first = !RUN.decided || RUN.armed;
    C.armedBoot = RUN.armed;
    RUN.decided = true;
    RUN.armed = false;
    C.pending = want && first;
    C.reason = !want ? "off" : first ? (C.armedBoot ? "armed" : "start") : "again";
    // "Start: letztes Projekt" (Spec 04 §14): the project of the last choice, so that its theme applies at once
    const lp = st.last_project;
    if (typeof lp === "string" && lp && w.projectKey == null) {
      w.projectKey = lp;
      C.restored = lp;
    } else if (lp == null && typeof st.last_theme === "string" && st.last_theme) {
      C.runTheme = st.last_theme;                // a map chosen in the list: its theme, applied by Continue
    }
    if (!C.pending && C.runTheme) {              // no menu: Continue at once (before the theme is picked)
      w.settings.theme = C.runTheme;
      C.runTheme = null;
    }
  };

  C.afterBoot = () => {
    if (C.pending) C.open({ sel: "continue" });
    else C.finish("auto");
  };

  C.active = () => C.pending;
  C.holdsTimers = () => C.pending;

  /** debug:step / debug:act while no choice is made: kept for the choice (they would make figures and notices). */
  C.hold = (cmd) => {
    if (!C.pending) return false;
    const parts = String(cmd).split(":");
    if (parts[0] !== "debug" || HELD.indexOf(parts[1]) < 0) return false;
    C.held.push(String(cmd));
    return true;
  };

  C.open = (args) => {
    const eng = view.engine;
    if (!eng) return false;
    C.opens++;
    const ok = eng.openPanel("start", args || null);
    if (!ok) C.reopens++;
    return ok;
  };

  /** Every settle: the settings (or anything else) closed the menu before a choice: open it again. */
  C.sync = () => {
    const w = W();
    if (!C.pending || !view.engine || !w.map || w.panel) return;
    if (C.reopens >= MAX_REOPEN) {
      C.error = `start menu failed ${C.reopens} times: the world starts`;
      C.finish("failed");
      return;
    }
    if (!C.open({ sel: C.lastSel })) return;
    C.reopens = 0;
  };

  /** The menu ends: the world runs from here (main.js starts the logic timer in the same settle). */
  C.finish = (how, info) => {
    const w = W();
    C.pending = false;
    C.chosen = Object.assign({ how, t: Date.now() }, info || {});
    if (w.panel && w.panel.id === "start" && view.engine) view.engine.closePanel();
    C.checkProject();
    const held = C.held.splice(0);
    for (const cmd of held) {                    // debug:step / debug:act sent before the choice
      try {
        if (view.engine && !view.engine.command(cmd)) C.error = `held command ${cmd}: unknown`;
      } catch (e) {
        view.error(`start.held ${cmd}`, e);
      }
    }
    const now = Date.now();
    if (view.player && w.map) {
      view.player.planSit(now);                  // sitting counts from now, not from the boot behind the menu
      view.player.hint(now);
    }
    w.dirty = true;
  };

  /** A restored last project whose space is gone (the session has spaces, none of them is it): no fixed project. */
  C.checkProject = () => {
    const w = W();
    if (C.restored == null || w.projectKey !== C.restored) return;
    const snap = C.snapshot();
    if (!snap || !snap.spaces.length) return;
    if (snap.spaces.some((sp) => sp && projectKey(sp, w.settings) === C.restored)) return;
    C.dropped = C.restored;
    w.projectKey = null;
    C.restored = null;
  };

  // ---- what the lists show ---------------------------------------------------------------------------------------
  C.snapshot = () => {
    const src = W().herdr;
    if (!src || typeof src.snapshot !== "function") return null;
    try {
      const s = src.snapshot(Date.now());
      return { terminals: Array.isArray(s.terminals) ? s.terminals : [], spaces: Array.isArray(s.spaces) ? s.spaces : [], fake: s.fake || null };
    } catch (e) {
      C.error = `snapshot: ${e && e.message ? e.message : e}`;
      return null;
    }
  };

  /** The default theme (Spec 01 §6: client.json "theme" as saved, then the content's default): what a project without
   *  an entry gets, and the title. A theme for this run only (last_theme, debug:set:theme) is not the default. */
  C.defaultTheme = () => {
    const w = W(), a = A(), store = view.store;
    if (!a) return null;
    const wf = w.worldFile || {};
    const saved = store && isObj(store.data["client.json"]) ? store.data["client.json"] : {};
    return pickTheme({
      ids: a.themeIds(), project: null, projects: wf.projects, settings: { theme: saved.theme },
      legacy: wf.default_theme, defaultId: a.manifest.default_theme, baseId: a.manifest.base_theme,
    }).id;
  };

  C.themeName = (id) => textOf(raw(id) && raw(id).name, getLang() || "en") || id || "";
  C.mapName = (themeId, mapId) => {
    const t = raw(themeId);
    const m = t && t.maps ? t.maps[mapId] : null;
    return textOf(m && m.name, getLang() || "en") || mapId || "";
  };
  /** Top-level maps a theme can show (own and inherited; interiors "a/b" left out), start map first. */
  C.mapsOf = (themeId) => {
    const t = raw(themeId);
    const ids = t && t.maps ? Object.keys(t.maps).filter((id) => id.indexOf("/") < 0) : [];
    const tpl = t && ids.indexOf(t.map_template) >= 0 ? t.map_template : null;
    return tpl ? [tpl].concat(ids.filter((id) => id !== tpl)) : ids;
  };
  C.templateOf = (themeId) => C.mapsOf(themeId)[0] || null;

  /** The projects of the running session: one per space, with agents, theme and map (world.json or the default). */
  C.projects = () => {
    const w = W(), a = A();
    const snap = C.snapshot();
    if (!snap || !a) return [];
    let agents = [];
    try {
      agents = normalizeAgents({ terminals: snap.terminals, spaces: snap.spaces, client: w.settings, now: Date.now(), prev: null });
    } catch (e) {
      C.error = `agents: ${e && e.message ? e.message : e}`;
    }
    const entries = isObj(w.worldFile && w.worldFile.projects) ? w.worldFile.projects : {};
    const ids = a.themeIds();
    const def = C.defaultTheme();
    const out = [];
    for (const sp of snap.spaces) {
      if (!sp || sp.id == null) continue;
      const key = projectKey(sp, w.settings);
      const entry = isObj(entries[key]) ? entries[key] : null;
      const theme = entry && ids.indexOf(entry.theme) >= 0 ? entry.theme : def;
      const maps = C.mapsOf(theme);
      const map = entry && maps.indexOf(entry.map) >= 0 ? entry.map : C.templateOf(theme);
      out.push({
        key, space: stripMachine(sp.id), machine: sp.machine ?? null, realm: realmOf(sp, w.settings),
        name: (typeof sp.name === "string" && sp.name) || (entry && entry.name) || stripMachine(sp.id),
        agents: agents.filter((x) => x.project === key).length, theme, map, entry: !!entry,
      });
    }
    return out;
  };

  /** The maps of every theme: each theme's own top-level maps (an inherited one is listed under its own theme). */
  C.freeMaps = () => {
    const a = A();
    if (!a) return [];
    const out = [];
    for (const tid of a.themeIds()) {
      const t = raw(tid);
      for (const mid of C.mapsOf(tid)) {
        const m = t.maps[mid];
        if ((m && m.from ? m.from : tid) !== tid) continue;
        out.push({ theme: tid, map: mid });
      }
    }
    return out;
  };

  // ---- choices ---------------------------------------------------------------------------------------------------
  C.saveClient = (patch) => {
    const w = W(), store = view.store;
    const base = Object.assign({}, (store && store.data["client.json"]) || {});
    for (const k of Object.keys(patch)) {
      if (patch[k] === undefined) delete base[k];
      else base[k] = patch[k];
      if (patch[k] === undefined) delete w.settings[k];
      else w.settings[k] = patch[k];
    }
    if (!store) return;
    store.data["client.json"] = base;
    store.save("client.json", base).catch((e) => view.error("client.json", e));
  };

  /** The player onto mapId as Spec 04 §11 says for travel (theme already in force): the last position there
   *  (positions.json; [x, y, dir] or, saved in free mode, [x, y, dir, px, py] as player.js placeSaved), else the
   *  spawn "tor", else "default". Unknown map: the theme's start map. */
  C.place = (mapId) => {
    const w = W(), a = A(), store = view.store;
    const target = mapId && a.map(mapId) ? mapId : [w.theme.map_template, ...a.mapIds()].find((id) => id && a.map(id));
    const m = mapOf(w, a, target);
    const pos = store && isObj(store.data["positions.json"]) ? store.data["positions.json"] : {};
    const saved = isObj(pos.maps) && Array.isArray(pos.maps[target]) ? pos.maps[target] : null;
    const T = (m && m.tile) || 1;
    if (saved && m && m.grid) {
      const px = saved.length >= 5 && Number.isFinite(saved[3]) && Number.isFinite(saved[4]) ? [saved[3], saved[4]] : null;
      if (px && view.player.mode() === "free" && boxFree(m.grid, T, boxAt(px, footBox(T)))) {
        view.player.teleport(tileAt(T, px), target, saved[2] || "down", px);
        C.placed = { map: target, by: "pos" };
        return target;
      }
      if (Number.isFinite(saved[0]) && Number.isFinite(saved[1]) && m.grid.free(saved[0], saved[1])) {
        view.player.teleport([saved[0], saved[1]], target, saved[2] || "down");
        C.placed = { map: target, by: "tile" };
        return target;
      }
    }
    const sp = (m && m.spawns) || {};
    const by = Array.isArray(sp.tor) ? "tor" : Array.isArray(sp.default) ? "default" : "origin";
    const s = by === "tor" ? sp.tor : by === "default" ? sp.default : [0, 0, "down"];
    view.player.teleport([s[0], s[1]], target, s[2] || "down");
    C.placed = { map: target, by };
    return target;
  };

  /** Where Continue goes: the world as booted, or (after a map of the list) the theme of that run with its last map
   *  (positions.json "last" when that theme has it, else its start map). */
  C.continueTarget = () => {
    const w = W(), a = A(), store = view.store;
    const rt = C.runTheme && a && a.themeIds().indexOf(C.runTheme) >= 0 ? C.runTheme : null;
    if (!rt) return { theme: w.themeId || null, map: w.mapId || null, run: false };
    const pos = store && isObj(store.data["positions.json"]) ? store.data["positions.json"] : {};
    const maps = C.mapsOf(rt);
    const map = typeof pos.last === "string" && maps.indexOf(pos.last) >= 0 ? pos.last : C.templateOf(rt);
    return { theme: rt, map, run: true };
  };

  C.continue = () => {
    const w = W(), t = C.continueTarget();
    if (t.run) {
      w.settings.theme = t.theme;                // for this run (not written to client.json "theme")
      view.themes.sync();
      if (w.mapId !== t.map) C.place(t.map);
    }
    C.runTheme = null;
    C.finish("continue", t.run ? { theme: w.themeId, map: w.mapId } : null);
  };

  C.chooseProject = (p, themeId, mapId) => {
    const w = W(), store = view.store;
    const wf = clone(w.worldFile || (store && store.data["world.json"]) || { format: 1, projects: {} });
    if (!isObj(wf.projects)) wf.projects = {};
    const old = isObj(wf.projects[p.key]) ? wf.projects[p.key] : {};
    wf.projects[p.key] = Object.assign({}, old, { name: p.name, map: mapId, theme: themeId, residents: old.residents ?? null });
    if (store) {
      store.save("world.json", wf).catch((e) => view.error("world.json", e));
      w.worldFile = store.data["world.json"];   // store.save puts the object in place before it writes
    } else {
      w.worldFile = wf;
    }
    const from = w.projectKey ?? null;
    w.projectKey = p.key;
    C.restored = null;
    C.runTheme = null;
    view.themes.sync();                          // the project's theme now (themes.js; world.json is in place)
    const map = C.place(mapId);
    C.saveClient({ last_project: p.key, last_theme: undefined });
    view.engine.emit("project.changed", { from, to: p.key, auto: false, via: "start" });
    C.finish("project", { key: p.key, theme: w.themeId, map, created: !old.map });
  };

  C.chooseMap = (themeId, mapId) => {
    const w = W();
    const from = w.projectKey ?? null;
    w.projectKey = null;                         // no fixed project: the agents system picks one as before
    C.restored = null;
    C.runTheme = null;
    w.settings.theme = themeId;                  // for this run (not written to client.json "theme")
    view.themes.sync();
    const map = C.place(mapId);
    C.saveClient({ last_project: null, last_theme: themeId });
    if (from != null) view.engine.emit("project.changed", { from, to: null, auto: false, via: "start" });
    C.finish("map", { theme: w.themeId, map });
  };

  C.classic = () => {
    C.finish("classic");
    try {
      run("layout.switch", { name: "main" });
    } catch (e) {
      view.error("start.classic", e);
    }
  };

  // ---- background ------------------------------------------------------------------------------------------------
  /** The picture (or colour) of the default theme's title (pure/theme.js titleOf), paths ready for image(). */
  C.title = () => {
    const a = A();
    const id = C.defaultTheme();
    const t = raw(id);
    const r = titleOf(t ? Object.assign({ id }, t) : null, t ? t.maps : null);
    if (r.kind !== "image") return Object.assign({ theme: id }, r);
    const files = {};
    for (const k of Object.keys(r.pic.files)) files[k] = a.file(r.pic.files[k]);
    return Object.assign({ theme: id }, r, { pic: { size: r.pic.size, files, factors: factorsOf(r.pic) } });
  };

  C.fit = (r) => {
    const N = r.N;
    const box = [Math.round(r.viewArt[0] * N), Math.round(r.viewArt[1] * N)];
    const t = C.title();
    if (t.kind !== "image") return { t, box, fit: null, file: null };
    const fit = dialogFit({ bg: t.pic.size, box, bgFactors: t.pic.factors });
    return { t, box, fit, file: t.pic.files[String(fit.k)] || null };
  };

  C.background = (r) => {
    const dp = (n) => r.u.dp(n);
    const f = C.fit(r);
    C.lastFit = f;
    let el = div().id("start-bg").absolute().left(0).top(0).size_full().overflow_hidden();
    if (f.file && f.fit.bg) {
      el = el.bg((r.theme && r.theme.ui && r.theme.ui.colors && r.theme.ui.colors.backdrop) || "#000000")
        .child(image(f.file).absolute().left(dp(f.fit.bg.x)).top(dp(f.fit.bg.y)).w(dp(f.fit.bg.w)).h(dp(f.fit.bg.h)));
    } else {
      el = el.bg(f.t.color || "#000000");
    }
    return el;
  };

  C.dump = () => {
    const w = W();
    const f = C.lastFit || null;
    return {
      open: C.pending && !!w.panel && w.panel.id === "start", active: C.pending, reason: C.reason, armed: C.armedBoot,
      chosen: C.chosen, restored: C.restored, dropped: C.dropped, opens: C.opens, error: C.error,
      run_theme: C.runTheme, default_theme: C.defaultTheme(), held: C.held.slice(), placed: C.placed,
      run_decided: RUN.decided, run_armed: RUN.armed,
      timers: { logic: !!view.logicTask, anim: !!view.animTask, jobs_armed: !!(view.engine && view.engine.sched.task) },
      background: f ? {
        theme: f.t.theme, source: f.t.source, from: f.t.from || null, color: f.t.color || null, file: f.file,
        k: f.fit ? f.fit.k : null, rect: f.fit ? f.fit.bg : null, box: f.box,
      } : null,
    };
  };

  return C;
}

// ---- the panel -------------------------------------------------------------------------------------------------
function ctl(world) {
  return world.start || null;
}

/** Rows of the project list: heads (not selectable), projects, maps. */
function chooseRows(c, S) {
  const T = S.start;
  const rows = [{ kind: "head", id: "head:projects", text: T.projectsHead }];
  const ps = c.projects();
  if (!ps.length) rows.push({ kind: "head", id: "head:none", text: T.noProjects, dim: true });
  for (const p of ps) {
    rows.push({ kind: "project", id: `project:${p.key}`, p,
      text: T.projectRow(p.name, T.agents(p.agents), c.themeName(p.theme), c.mapName(p.theme, p.map), !p.entry) });
  }
  rows.push({ kind: "head", id: "head:maps", text: T.mapsHead });
  for (const m of c.freeMaps()) {
    rows.push({ kind: "map", id: `map:${m.theme}:${m.map}`, m, text: T.mapRow(c.mapName(m.theme, m.map), c.themeName(m.theme)) });
  }
  return rows;
}

function selectable(rows) {
  const out = [];
  rows.forEach((r, i) => {
    if (r.kind !== "head") out.push(i);
  });
  return out;
}

const panel = {
  id: "start",
  init(ctx) {
    this.ctx = ctx;
    this.s = null;
  },

  open(world, args) {
    const a = isObj(args) ? args : {};
    const sel = ITEMS.indexOf(a.sel);
    this.s = { view: "main", sel: sel >= 0 ? sel : 0, msg: null, rows: null, row: null, setup: null, keys: 0 };
  },

  close() {
    this.s = null;
  },

  // ---- keys ----
  dirOf(e) {
    if (e.action === "up" || e.key === "up") return "up";
    if (e.action === "down" || e.key === "down") return "down";
    if (e.action === "left" || e.key === "left") return "left";
    if (e.action === "right" || e.key === "right") return "right";
    return null;
  },

  key(e, world) {
    const s = this.s, c = ctl(world);
    if (!s || !c) return true;
    s.keys++;
    const dir = this.dirOf(e);
    const ok = e.action === "interact" && !e.held;
    const back = e.action === "back" && !e.held;
    if (s.view === "main") this.keyMain(world, c, dir, ok);
    else if (s.view === "choose") this.keyChoose(world, c, dir, ok, back);
    else if (s.view === "setup") this.keySetup(world, c, dir, ok, back);
    world.dirty = true;
    return true;                                   // every key: nothing behind the menu reacts (help, pause, walk)
  },

  keyMain(world, c, dir, ok) {
    const s = this.s;
    if (dir === "up" || dir === "down") {
      s.sel = (s.sel + (dir === "up" ? ITEMS.length - 1 : 1)) % ITEMS.length;
      s.msg = null;
      return;
    }
    if (!ok) return;
    const item = ITEMS[s.sel];
    c.lastSel = item;
    if (item === "continue") c.continue();
    else if (item === "choose") this.toChoose(world, c, null);
    else if (item === "join") s.msg = "joinLocked";
    else if (item === "settings") this.ctx.openPanel("settings", { from: "start" });
    else if (item === "classic") c.classic();
  },

  toChoose(world, c, keepId) {
    const s = this.s;
    s.view = "choose";
    s.msg = null;
    s.rows = chooseRows(c, this.ctx.strings);
    const sel = selectable(s.rows);
    const i = keepId ? s.rows.findIndex((r) => r.id === keepId) : -1;
    s.row = i >= 0 && s.rows[i].kind !== "head" ? i : sel.length ? sel[0] : null;
  },

  keyChoose(world, c, dir, ok, back) {
    const s = this.s;
    const keep = s.row != null && s.rows[s.row] ? s.rows[s.row].id : null;
    s.rows = chooseRows(c, this.ctx.strings);        // the session may have changed: fresh list, same row kept
    let i = keep ? s.rows.findIndex((r) => r.id === keep) : -1;
    const sel = selectable(s.rows);
    if (i < 0 || s.rows[i].kind === "head") i = sel.length ? sel[0] : null;
    s.row = i;
    if (back) {
      s.view = "main";
      s.sel = ITEMS.indexOf("choose");
      return;
    }
    if ((dir === "up" || dir === "down") && sel.length) {
      const k = sel.indexOf(s.row);
      s.row = sel[(k + (dir === "up" ? sel.length - 1 : 1)) % sel.length];
      return;
    }
    if (!ok || s.row == null) return;
    const row = s.rows[s.row];
    if (row.kind === "project") {
      if (row.p.entry) c.chooseProject(row.p, row.p.theme, row.p.map);
      else {
        const theme = row.p.theme;
        s.setup = { p: row.p, theme, map: c.templateOf(theme), row: SETUP.length - 1 };
        s.view = "setup";
      }
    } else if (row.kind === "map") {
      c.chooseMap(row.m.theme, row.m.map);
    }
  },

  keySetup(world, c, dir, ok, back) {
    const s = this.s, u = s.setup;
    if (back) {
      this.toChoose(world, c, `project:${u.p.key}`);
      return;
    }
    if (dir === "up" || dir === "down") {
      u.row = (u.row + (dir === "up" ? SETUP.length - 1 : 1)) % SETUP.length;
      return;
    }
    const which = SETUP[u.row];
    const change = dir === "left" || dir === "right" ? (dir === "left" ? -1 : 1) : ok && which !== "go" ? 1 : 0;
    if (change && which === "theme") {
      const ids = this.ctx.assets ? this.ctx.assets.themeIds() : [];
      u.theme = step(ids, u.theme, change);
      if (c.mapsOf(u.theme).indexOf(u.map) < 0) u.map = c.templateOf(u.theme);
    } else if (change && which === "map") {
      u.map = step(c.mapsOf(u.theme), u.map, change);
    } else if (ok && which === "go") {
      c.chooseProject(u.p, u.theme, u.map);
    }
  },

  // ---- texts ----
  texts(world, S) {
    const s = this.s, c = ctl(world), T = S.start;
    const labels = ITEMS.map((id) => (LOCKED.includes(id) ? T.lockedItem(T.items[id]) : T.items[id]));
    const item = ITEMS[s.sel];
    let hint = "";
    if (s.msg === "joinLocked" || item === "join") hint = T.joinLocked;
    else if (item === "continue" && c) {
      const w = world;
      const entry = w.projectKey != null && w.worldFile && isObj(w.worldFile.projects) ? w.worldFile.projects[w.projectKey] : null;
      const pname = entry && entry.name ? entry.name : w.projectKey != null ? stripMachine(String(w.projectKey).split(":").pop()) : null;
      const t = c.continueTarget();
      hint = T.continueHint(t.run ? c.mapName(t.theme, t.map) : w.map ? w.map.name : "", pname);
    } else hint = T.hints[item] || "";
    return { labels, hint, item };
  },

  /** The hint shown under the list of the current view (render and dump). */
  hintOf(world, S) {
    const s = this.s, T = S.start;
    if (s.view === "choose") {
      const cur = s.row != null && s.rows ? s.rows[s.row] : null;
      return !cur ? T.noChoice : cur.kind === "map" ? T.mapHint : cur.p.entry ? T.projectHint : T.newProjectHint;
    }
    if (s.view === "setup") return T.setupHint;
    return this.texts(world, S).hint;
  },

  // ---- drawing ----
  render(world, r) {
    const s = this.s, c = ctl(world);
    if (!s || !c) return null;
    const sk = r.skin, S = r.strings, T = S.start;
    const a = (n) => r.u.a(n);
    const font = (el, f) => (f ? el.font_family(f) : el);
    const w = sk.panelWidth(r.viewArt, PANEL_W);
    this.width = w;
    const title = c.themeName(c.defaultTheme());
    const head = v_flex().items_center().gap(a(sk.fontPx / 4)).mb(a(sk.fontPx))
      .child(font(div().id("start-title").text_size(a(sk.fontPx * 4)).text_color(sk.colors.text), sk.titleFont).child(String(title)))
      .child(font(div().id("start-subtitle").text_size(a(sk.fontPx * 2)).text_color(sk.colors.dim), sk.titleFont).child(S.title));
    let box;
    if (s.view === "main") {
      const t = this.texts(world, S);
      box = sk.panel([
        sk.list(t.labels, s.sel, {
          id: "start-list",
          render: (label, i) => (LOCKED.includes(ITEMS[i]) ? div().text_color(sk.colors.dim).child(label) : label),
        }),
        sk.text(t.hint, { dim: true, wrap: true }),
        sk.keyHints([
          sk.keyHint(menuKey(world, S, "updown"), S.keySelect),
          sk.keyHint(menuKey(world, S, "interact"), S.keyConfirm),
        ]),
      ], { id: "panel-start", w });
    } else if (s.view === "choose") {
      const rows = s.rows || [];
      const first = Math.max(0, Math.min((s.row ?? 0) - Math.floor(VISIBLE / 2), rows.length - VISIBLE));
      const shown = rows.slice(first, first + VISIBLE);
      const hint = this.hintOf(world, S);
      box = sk.panel([
        v_flex().id("start-rows").gap(a(sk.fontPx / 8)).children(shown.map((row, k) => {
          const i = first + k;
          if (row.kind === "head") {
            return div().pt(a(i ? sk.fontPx / 4 : 0)).text_color(row.dim ? sk.colors.dim : sk.colors.accent).child(row.text);
          }
          const sel = i === s.row;
          return div().px(a(sk.fontPx / 4)).bg(sel ? sk.alpha(sk.colors.accent, 0.3) : sk.alpha(sk.colors.panel, 0))
            .text_color(sel ? sk.colors.text : sk.colors.dim).whitespace_normal().child(row.text);
        })),
        sk.text(hint, { dim: true, wrap: true }),
        sk.keyHints([
          sk.keyHint(menuKey(world, S, "updown"), S.keySelect),
          sk.keyHint(menuKey(world, S, "interact"), S.keyConfirm),
          sk.keyHint(menuKey(world, S, "back"), S.keyBack),
        ]),
      ], { id: "panel-start", title: T.chooseTitle, w });
    } else {
      const u = s.setup;
      const labels = [T.setupRows.theme(c.themeName(u.theme)), T.setupRows.map(c.mapName(u.theme, u.map)), T.setupRows.go];
      box = sk.panel([
        sk.list(labels, u.row, { id: "start-setup" }),
        sk.text(this.hintOf(world, S), { dim: true, wrap: true }),
        sk.keyHints([
          sk.keyHint(menuKey(world, S, "updown"), S.keySelect),
          sk.keyHint(S.start.leftRight, S.keyChange),
          sk.keyHint(menuKey(world, S, "interact"), S.keyConfirm),
          sk.keyHint(menuKey(world, S, "back"), S.keyBack),
        ]),
      ], { id: "panel-start", title: T.setupTitle(u.p.name), w });
    }
    return div().id("panel-start-box").absolute().left(0).top(0).size_full().flex().flex_col().items_center()
      .justify_center().child(head).child(box);
  },

  dump(world) {
    const s = this.s, c = ctl(world), S = this.ctx.strings;
    if (!s || !c) return { kind: "start" };
    const t = this.texts(world, S);
    const out = {
      kind: "start", view: s.view, items: ITEMS.slice(), labels: t.labels, sel: s.sel, item: t.item, locked: LOCKED.slice(),
      hint: this.hintOf(world, S), msg: s.msg, keys: s.keys, title: c.themeName(c.defaultTheme()), subtitle: S.title,
      width: this.width ?? null, projects: c.projects(), maps: c.freeMaps(),
    };
    if (s.view === "choose" && s.rows) {
      out.rows = s.rows.map((r) => ({ kind: r.kind, id: r.id, text: r.text }));
      out.row = s.row;
      out.row_id = s.row != null && s.rows[s.row] ? s.rows[s.row].id : null;
    }
    if (s.view === "setup" && s.setup) {
      out.setup = { key: s.setup.p.key, name: s.setup.p.name, theme: s.setup.theme, map: s.setup.map, row: SETUP[s.setup.row],
        themes: this.ctx.assets ? this.ctx.assets.themeIds() : [], maps: c.mapsOf(s.setup.theme) };
    }
    return out;
  },
};

export default panel;

/** Debug commands of the start menu (registry.js SYSTEMS; no tick, no layers). */
export const startSystem = {
  id: "start",
  commands: {
    // the next copy of the world (e.g. layout main -> castle) shows the start menu as after an app start
    "debug:start:arm"() {
      RUN.armed = true;
    },
  },
  dump(world) {
    return { run_decided: RUN.decided, run_armed: RUN.armed, active: !!(world.start && world.start.active()) };
  },
};
