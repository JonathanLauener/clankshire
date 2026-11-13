// projects.js - projects and world.json (package C2; Spec 04 §11, Spec 01 §6, Spec 05 §2). Two parts:
//
// 1. Shared building blocks (no Herdr, no GPUI import: node tests load this file). The start menu (ui/start.js, M2),
//    the projects panel (ui/projects.js) and the travel (travel.js) use the same list and the same write:
//      themeMaps(manifest, themeId)       top-level maps a theme can show (own and inherited, interiors "a/b" left
//                                         out), its start map (map_template) first
//      templateOf(manifest, themeId)      the first of themeMaps (the theme's start map) or null
//      isEntry(e)                         a set-up entry of world.json projects: an object without "auto" (auto =
//                                         written on first sight by this system, not chosen by the user)
//      countAgents(agents, key)           { working, waiting, done } of one project (as the HUD counts, Spec 04 §2)
//      projectRows(o)                     one row per space of the running session: { key, space (id without the
//                                         machine prefix), id (as spaces() gives it), machine, realm, name, agents,
//                                         counts, theme, map, entry, auto }. o = { spaces, agents, projects (world.json
//                                         projects), client, themeIds, manifest, defaultTheme }. An entry that is not
//                                         set up (none or auto) shows the default theme and its start map.
//      reconcile(projects, spaces, client, now, def)
//                                         keeps world.json projects up to date with the session (mutates `projects`):
//                                         a space without entry gets { name, map, theme, residents: null, auto: true }
//                                         with def = { theme, map } (the default theme and its start map; Spec 04
//                                         §11 "beim ersten Sehen das Standard-Thema"); a renamed space its new name;
//                                         an entry whose space is gone gets "gone": <ms> (first missed), loses it when
//                                         the space comes back and is removed GONE_KEEP_MS (30 days) after. Without any
//                                         space (no data, or the fake scenario "empty") nothing is marked gone.
//                                         -> { changed, added: [key], renamed, gone, back, removed }
//      saveProject(store, world, key, fields)
//                                         the one write of an entry (start menu, panel U and N): fields over the old
//                                         entry, "auto" and "gone" dropped (the user set it up), residents kept; through
//                                         store.updateWorld (host/store.js), world.worldFile renewed at once.
//    An "auto" entry does not choose the theme or map (pure/theme.js pickTheme, systems/agents.js mainMapOf skip it):
//    a project nobody set up follows the default theme as before C2 (also a theme for this run: a map of the start
//    menu's list, debug:set:theme, until a travel ends it), so writing it changes nothing on screen. Its residents
//    do count (systems/agents.js residentsOf), so an edit of them takes effect like one of a set-up entry. (This rule
//    is a deviation of C2 waiting for approval: Spec 04 §11 "beim ersten Sehen das Standard-Thema".)
//
// 2. The system "projects" (registry.js SYSTEMS, after agents):
//    - logic tick: reconcile (one world.json write only when something changed, read again before writing);
//      world.json read again every RELOAD_MS (an edit from outside takes effect without a restart); world.worldFile
//      follows store.data; a change of the current project's entry: map -> travel there again (new map, last
//      position; seen during a travel: once it is over), residents (also of an "auto" entry) -> event project.updated
//      (systems/agents.js builds the figures anew); the theme follows by itself (themes.js in settle).
//    - key "projects" (Spec 04 §1, default P; client.json "keys"/key menu): opens the panel "projects".
//    - event ui.open { panel: "projects", args.gate } from a gate (portals.js): opens the panel.
//    - event project.travel { project, agent, then } (B4: G to an agent of another project): travel.js goes there
//      and then puts the player next to the agent's figure.
//    - event project.updated (after systems/agents.js built the figures): travel.js finishes a teleport after travel.
//    - layers: the travel's black plate (hud layer, always drawn, opacity 0 at rest).
//    - while the travel fades or waits black, every key of the world is used: by the system "travelGuard" below,
//      registered FIRST in SYSTEMS (registry.js), so no system before this one (T, C, G, 1/2/3 …) acts on the old map
//      or behind the black plate.
//    Debug commands: debug:projects:travel:<key>[:<map>] (travel; key "<realm>:<space>"), debug:projects:open,
//    debug:projects:type:<urlencoded text> (into the focused field of the panel's form), debug:projects:reload (read
//    world.json at the next tick).
//    Dump (systems.projects): rows, current, writes, reconcile (last result with changes), reloads, travel (travel.js
//    dump), log.
import { projectKey, stripMachine, realmOf } from "../pure/ids.js";

export const GONE_KEEP_MS = 30 * 24 * 3600 * 1000;
export const RELOAD_MS = 2000;
const KEEP_LOG = 30;

function isObj(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

function push(list, item) {
  list.push(item);
  if (list.length > KEEP_LOG) list.splice(0, list.length - KEEP_LOG);
}

// ---- shared building blocks ------------------------------------------------------------------------------------
export function themeMaps(manifest, themeId) {
  const t = manifest && manifest.themes ? manifest.themes[themeId] : null;
  const ids = t && t.maps ? Object.keys(t.maps).filter((id) => id.indexOf("/") < 0) : [];
  const tpl = t && ids.indexOf(t.map_template) >= 0 ? t.map_template : null;
  return tpl ? [tpl].concat(ids.filter((id) => id !== tpl)) : ids;
}

export function templateOf(manifest, themeId) {
  return themeMaps(manifest, themeId)[0] || null;
}

export function isEntry(e) {
  return isObj(e) && !e.auto;
}

export function countAgents(agents, key) {
  const c = { working: 0, waiting: 0, done: 0 };
  for (const ag of agents || []) {
    if (key !== undefined && ag.project !== key) continue;
    if (ag.status === "working") c.working++;
    else if (ag.status === "blocked" || ag.status === "error") c.waiting++;
    else if (ag.status === "done") c.done++;
  }
  return c;
}

export function projectRows(o) {
  const entries = isObj(o && o.projects) ? o.projects : {};
  const ids = Array.isArray(o && o.themeIds) ? o.themeIds : [];
  const def = o ? o.defaultTheme : null;
  const out = [];
  for (const sp of (o && o.spaces) || []) {
    if (!sp || sp.id == null) continue;
    const key = projectKey(sp, o.client);
    const raw = isObj(entries[key]) ? entries[key] : null;
    const entry = isEntry(raw) ? raw : null;
    const theme = entry && ids.indexOf(entry.theme) >= 0 ? entry.theme : def;
    const maps = themeMaps(o.manifest, theme);
    const map = entry && maps.indexOf(entry.map) >= 0 ? entry.map : templateOf(o.manifest, theme);
    const mine = (o.agents || []).filter((x) => x.project === key);
    out.push({
      key, space: stripMachine(sp.id), id: String(sp.id), machine: sp.machine ?? null, realm: realmOf(sp, o.client),
      name: (typeof sp.name === "string" && sp.name) || (raw && raw.name) || stripMachine(sp.id),
      agents: mine.length, counts: countAgents(mine), theme, map, entry: !!entry, auto: !!(raw && raw.auto),
    });
  }
  return out;
}

export function reconcile(projects, spaces, client, now, def) {
  const r = { changed: false, added: [], renamed: [], gone: [], back: [], removed: [] };
  if (!isObj(projects)) return r;
  const list = (spaces || []).filter((sp) => sp && sp.id != null);
  const live = new Set();
  for (const sp of list) {
    const key = projectKey(sp, client);
    live.add(key);
    const name = (typeof sp.name === "string" && sp.name) || stripMachine(sp.id);
    const e = projects[key];
    if (!isObj(e)) {
      projects[key] = { name, map: (def && def.map) || null, theme: (def && def.theme) || null, residents: null, auto: true };
      r.added.push(key);
      continue;
    }
    if (typeof sp.name === "string" && sp.name && e.name !== sp.name) {
      e.name = sp.name;
      r.renamed.push(key);
    }
    if (e.gone != null) {
      delete e.gone;
      r.back.push(key);
    }
  }
  if (list.length) {
    for (const key of Object.keys(projects)) {
      if (live.has(key)) continue;
      const e = projects[key];
      if (!isObj(e)) continue;
      if (!Number.isFinite(e.gone)) {
        e.gone = now;
        r.gone.push(key);
      } else if (now - e.gone > GONE_KEEP_MS) {
        delete projects[key];
        r.removed.push(key);
      }
    }
  }
  r.changed = !!(r.added.length || r.renamed.length || r.gone.length || r.back.length || r.removed.length);
  return r;
}

export function saveProject(store, world, key, fields) {
  const apply = (wf) => {
    if (!isObj(wf.projects)) wf.projects = {};
    const old = isObj(wf.projects[key]) ? wf.projects[key] : {};
    const next = Object.assign({}, old, fields || {});
    delete next.auto;
    delete next.gone;
    if (next.residents === undefined) next.residents = old.residents ?? null;
    wf.projects[key] = next;
    return wf;
  };
  let promise = null;
  if (store && typeof store.updateWorld === "function") {
    promise = store.updateWorld(apply);
    if (world) world.worldFile = store.data["world.json"];
  } else if (world) {
    world.worldFile = apply(JSON.parse(JSON.stringify(world.worldFile || { format: 1, projects: {} })));
  }
  if (world) world.dirty = true;
  return promise || Promise.resolve(world ? world.worldFile : null);
}

/** The default theme of a project nobody set up and its start map (Spec 01 §6: client.json "theme" as saved, else
 *  the content's default), from the start menu's own rule (ui/start.js defaultTheme). */
export function defaultsOf(world, assets) {
  const st = world && world.start;
  const theme = st && typeof st.defaultTheme === "function" ? st.defaultTheme() : world ? world.themeId : null;
  return { theme, map: assets ? templateOf(assets.manifest, theme) : null };
}

/** The panel's rows: the running session's spaces (current source; fake while debug:fake runs). */
export function rowsOf(world, assets) {
  const src = world.herdr;
  let spaces = [];
  try {
    const s = src && typeof src.snapshot === "function" ? src.snapshot(Date.now()) : null;
    spaces = s && Array.isArray(s.spaces) ? s.spaces : [];
  } catch {
    spaces = [];
  }
  const wf = world.worldFile || {};
  return projectRows({
    spaces, agents: world.agents || [], projects: wf.projects, client: world.settings,
    themeIds: assets ? assets.themeIds() : [], manifest: assets ? assets.manifest : null,
    defaultTheme: defaultsOf(world, assets).theme,
  });
}

/** What of the current project's entry matters on screen: map and theme of a set-up entry (an "auto" entry chooses
 *  neither), residents of any entry (systems/agents.js residentsOf honours them in an "auto" entry too). */
export function entrySig(world) {
  const key = world.projectKey;
  const wf = world.worldFile || {};
  const raw = key != null && isObj(wf.projects) && isObj(wf.projects[key]) ? wf.projects[key] : null;
  const e = isEntry(raw) ? raw : null;
  return { key, map: e ? e.map ?? null : null, theme: e ? e.theme ?? null : null, residents: JSON.stringify(raw ? raw.residents ?? null : null) };
}

// ---- the system ----------------------------------------------------------------------------------------------------
const projects = {
  id: "projects",

  init(ctx) {
    this.ctx = ctx;
    this.lastReload = 0;
    this.reloading = false;
    this.reloads = 0;
    this.writes = 0;
    this.lastRec = null;
    this.sig = null;
    this.log = [];
    this.error = null;
  },

  tick(world, now) {
    const store = this.ctx.store, A = this.ctx.assets;
    if (!A || !world.map) return;
    this.follow(world);
    // keep world.json up to date with the session (only a real change writes)
    const src = world.herdr;
    let spaces = null;
    try {
      const s = src && typeof src.snapshot === "function" ? src.snapshot(now) : null;
      spaces = s && Array.isArray(s.spaces) ? s.spaces : null;
    } catch (e) {
      this.error = `snapshot: ${e && e.message ? e.message : e}`;
    }
    if (spaces && store && typeof store.updateWorld === "function") {
      const def = defaultsOf(world, A);
      const client = world.settings;
      const probe = JSON.parse(JSON.stringify((world.worldFile && world.worldFile.projects) || {}));
      const r = reconcile(probe, spaces, client, now, def);
      if (r.changed) {
        this.writes++;
        this.lastRec = Object.assign({ t: now }, r);
        push(this.log, { t: now, what: "reconcile", added: r.added, gone: r.gone, back: r.back, removed: r.removed, renamed: r.renamed });
        store.updateWorld((wf) => {
          reconcile(wf.projects, spaces, client, now, def);
          return wf;
        });
        world.worldFile = store.data["world.json"];
        this.follow(world);
      }
    }
    // edits from outside
    if (store && typeof store.reloadWorld === "function" && !this.reloading && now - this.lastReload >= RELOAD_MS) {
      this.lastReload = now;
      this.reloading = true;
      store.reloadWorld().then((changed) => {
        this.reloading = false;
        if (changed) this.reloads++;
      }, () => {
        this.reloading = false;
      });
    }
  },

  /** world.worldFile follows store.data; the current project's entry changed (outside, U): map or residents. */
  follow(world) {
    const store = this.ctx.store;
    if (store && store.data["world.json"] && world.worldFile !== store.data["world.json"]) {
      world.worldFile = store.data["world.json"];
      world.dirty = true;
    }
    const sig = entrySig(world);
    const old = this.sig;
    this.sig = sig;
    if (!old || old.key !== sig.key || sig.key == null) return;     // another project: travel.js did the work
    const tr = world.travel;
    const newMap = old.map !== sig.map && sig.map;
    if (newMap && tr && tr.busy()) {
      // a travel is under way: keep the old map in the signature, so the change is seen again once it is over
      this.sig = Object.assign({}, sig, { map: old.map });
    } else if (newMap && tr) {
      push(this.log, { t: Date.now(), what: "map", key: sig.key, from: old.map, to: sig.map });
      tr.go(sig.key, { via: "entry", again: true, force: true });
      return;
    }
    if (old.residents !== sig.residents || old.theme !== sig.theme) {
      push(this.log, { t: Date.now(), what: "entry", key: sig.key });
      this.ctx.emit("project.updated", { key: sig.key, why: "entry" });
    }
  },

  onEvent(evt, world) {
    const d = evt.data || {};
    if (evt.type === "ui.open" && d.panel === "projects" && d.args && d.args.gate) {
      if (world.panel && world.panel.id === "projects") return;
      this.ctx.openPanel("projects", d.args);
    } else if (evt.type === "project.travel" && d.project != null) {
      const tr = world.travel;
      const r = tr ? tr.go(String(d.project), { via: "teleport", agent: d.agent ?? null, then: d.then || null }) : { ok: false, why: "no_travel" };
      push(this.log, { t: Date.now(), what: "project.travel", project: d.project, agent: d.agent ?? null, ok: !!r.ok, why: r.why || null });
    } else if (evt.type === "project.updated") {
      this.sig = entrySig(world);
      if (world.travel) world.travel.arrived(d);
    } else if (evt.type === "project.changed") {
      this.sig = entrySig(world);
    }
  },

  key(e, world) {
    if (e.action === "projects" && !e.held) {
      this.ctx.openPanel("projects", { via: "key" });
      return true;
    }
    return false;
  },

  layers(world, r) {
    const tr = world.travel;
    return { overWorld: [], hud: tr ? [tr.fadeElement(r)] : [] };
  },

  commands: {
    "debug:projects"(arg, world) {
      const parts = String(arg || "").split(":");
      const verb = parts[0];
      if (verb === "travel") {
        // key "<realm>:<space>" holds a colon itself: travel:local:sp2[:<map>]
        const key = parts.slice(1, 3).join(":");
        const map = parts[3] ? decodeURIComponent(parts[3]) : null;
        const r = world.travel ? world.travel.go(key, { via: "debug", map, again: !!map }) : { ok: false, why: "no_travel" };
        push(this.log, { t: Date.now(), what: "debug:travel", key, map, ok: !!r.ok, why: r.why || null });
        if (!r.ok) this.error = `debug:projects:travel ${key}: ${r.why}`;
      } else if (verb === "open") {
        this.ctx.openPanel("projects", { via: "debug" });
      } else if (verb === "type") {
        const panel = world.projectsPanel;
        const text = decodeURIComponent(parts.slice(1).join(":"));
        if (!panel || !world.panel || world.panel.id !== "projects" || !panel.type(text)) this.error = "debug:projects:type: no field";
      } else if (verb === "reload") {
        this.lastReload = 0;
      } else {
        this.error = `debug:projects: unknown ${verb}`;
      }
    },
  },

  dump(world) {
    const A = this.ctx.assets;
    const store = this.ctx.store;
    let rows = [];
    try {
      rows = rowsOf(world, A);
    } catch (e) {
      this.error = `rows: ${e && e.message ? e.message : e}`;
    }
    return {
      current: world.projectKey ?? null, rows, writes: this.writes, store_writes: store ? store.worldWrites || 0 : 0,
      reconcile: this.lastRec, reloads: this.reloads, sig: this.sig, log: this.log.slice(), error: this.error,
      travel: world.travel ? world.travel.dump() : null,
    };
  },
};

/** The first system of SYSTEMS: while a travel fades or waits black every key of the world ends here. */
export const travelGuard = {
  id: "travelGuard",
  key(e, world) {
    const tr = world.travel;
    return !!(tr && tr.busy());
  },
};

export default projects;
