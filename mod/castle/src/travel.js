// travel.js - travel between projects (package C2; Spec 04 §11, Spec 02 §3, §6). Created by main.js (view.travel,
// world.travel); the system projects (systems/projects.js), the panel (ui/projects.js) and the start menu
// (ui/start.js) call it.
//
// A travel: input stops and every key of the world is used (systems/projects.js key), 150 ms fade to black (the
// travel's own plate, drawn as a hud layer by the system projects, like portals.js does for doors), then the change,
// then 150 ms back. Sound "travel" of the theme at the start (ctx.sfx). The change (enter):
//   - world.json: only when asked (start menu choice, panel U on the current project), through saveProject;
//   - world.projectKey = key; a theme for this run only (start menu map, debug:set:theme) ends (client.json "theme"
//     as saved applies again); themes.js switches to the project's theme at once (world.json projects.<key>.theme of
//     a set-up entry, else the default), so a restart (last_project, no last_theme) shows the same theme and map;
//   - the player onto the project's map (set-up entry's map, else the theme's start map): the last position there
//     (positions.json; free mode [x, y, dir, px, py] when its foot box is free), else the spawn "tor", else "default"
//     (place, also the start menu's placement);
//   - client.json last_project (the start menu's Continue and the next start: same project, same position);
//   - in the app: space.select of the project's space, so that new tabs land there (fake source: recorded as
//     "run space.select" in the fake log); the map takes the keyboard back 50 and 300 ms later (Stolperfalle: a
//     command that changes the app's focused area takes it from the map);
//   - events project.changed { from, to, auto: false, via } (when the project changes) and project.updated { key,
//     why: "travel" } (systems/agents.js builds the figures of the project at once in that event).
// project.travel from B4 (G to an agent of another project): after the change the screen stays black until the
// figures exist (the event project.updated in the same turn), then the player stands next to the agent's figure
// (teleport.js teleportPlan, as G does in the same project); no figure within WAIT_MS: travel ends without it.
// Travelling to the current project without a new map does not fade (a teleport then happens at once).
//
//   createTravel(view) -> travel
//     go(key, opts)    -> { ok, why? }  opts: { via, map, write (entry fields, written at the black moment), agent,
//                      then ("teleport"), again (also to the current project: new map or entry), force (no live space
//                      needed: a space just made with N) }. why: "busy", "no_space", "no_key"
//     enter(key, opts) the change without fade -> { from, map, by } (start menu: choice of a project)
//     place(mapId)     the player onto mapId as above -> { map, by: "pos" | "tile" | "tor" | "default" | "origin" }
//     create(o)        a new project (panel N): o = { name, folder, theme } -> Promise<{ ok, key?, error? }>:
//                      herdr-app do space.new { name, folder? }, entry { name, theme, map: theme's start map,
//                      residents: null } in world.json, then travel there. Fake source: recorded as "run space.new".
//     arrived(evt)     event project.updated (systems/projects.js): ends a waiting teleport
//     busy()           true while the screen fades or is black
//     fadeElement(r)   the black plate (always drawn, fixed id, transition in every render)
//     dump()
import { raise } from "./alerts.js";
import { div } from "gpui-kit";
import { exec } from "herdr";
import { mapOf } from "./state.js";
import { footBox, boxAt, boxFree } from "./pure/freemove.js";
import { tileAt } from "./pure/motion.js";
import { projectKey } from "./pure/ids.js";
import { teleportPlan, figureOf } from "./teleport.js";
import { saveProject, isEntry, templateOf } from "./systems/projects.js";

export const FADE_MS = 150;
export const WAIT_MS = 1500;
const JOB = "travel";
const FOCUS_MS = [50, 300];
const KEEP = 20;

function isObj(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

function shortError(r) {
  const raw = String((r && (r.stderr || r.error)) || "").trim();
  try {
    const o = JSON.parse(raw);
    if (o && o.error && o.error.message) return String(o.error.message);
  } catch {}
  return raw.split("\n")[0].slice(0, 200) || `exit ${r ? r.code : "?"}`;
}

export function createTravel(view) {
  const T = {
    phase: null, target: null, since: 0, travels: 0, last: null, pending: null, placed: null, selects: [], creates: [],
    error: null, log: [],
  };
  const W = () => view.world;
  const A = () => view.assets;
  const note = (list, item) => {
    list.push(item);
    if (list.length > KEEP) list.splice(0, list.length - KEEP);
  };

  T.busy = () => T.phase != null;

  /** The live space of a project key (current source), or null. */
  T.spaceOf = (key) => {
    const w = W(), src = w.herdr;
    try {
      const s = src && typeof src.snapshot === "function" ? src.snapshot(Date.now()) : null;
      const list = s && Array.isArray(s.spaces) ? s.spaces : [];
      return list.find((sp) => sp && sp.id != null && projectKey(sp, w.settings) === key) || null;
    } catch {
      return null;
    }
  };

  // ---- placement (Spec 04 §11) ---------------------------------------------------------------------------------
  T.place = (mapId) => {
    const w = W(), a = A(), store = view.store;
    const target = mapId && a.map(mapId) ? mapId : [w.theme.map_template, ...a.mapIds()].find((id) => id && a.map(id));
    if (mapId && target !== mapId) raise(w, "map_missing", mapId);   // C4: the project's map is gone: say so
    const m = mapOf(w, a, target);
    const pos = store && isObj(store.data["positions.json"]) ? store.data["positions.json"] : {};
    const saved = isObj(pos.maps) && Array.isArray(pos.maps[target]) ? pos.maps[target] : null;
    const T0 = (m && m.tile) || 1;
    let placed = null;
    if (saved && m && m.grid) {
      const px = saved.length >= 5 && Number.isFinite(saved[3]) && Number.isFinite(saved[4]) ? [saved[3], saved[4]] : null;
      if (px && view.player.mode() === "free" && boxFree(m.grid, T0, boxAt(px, footBox(T0)))) {
        view.player.teleport(tileAt(T0, px), target, saved[2] || "down", px);
        placed = { map: target, by: "pos" };
      } else if (Number.isFinite(saved[0]) && Number.isFinite(saved[1]) && m.grid.free(saved[0], saved[1])) {
        view.player.teleport([saved[0], saved[1]], target, saved[2] || "down");
        placed = { map: target, by: "tile" };
      }
    }
    if (!placed) {
      const sp = (m && m.spawns) || {};
      const by = Array.isArray(sp.tor) ? "tor" : Array.isArray(sp.default) ? "default" : "origin";
      const s = by === "tor" ? sp.tor : by === "default" ? sp.default : [0, 0, "down"];
      view.player.teleport([s[0], s[1]], target, s[2] || "down");
      placed = { map: target, by };
    }
    T.placed = placed;
    return placed;
  };

  // ---- the change ------------------------------------------------------------------------------------------------
  T.enter = (key, opts) => {
    const o = opts || {};
    const w = W(), a = A();
    const from = w.projectKey ?? null;
    if (o.write) saveProject(view.store, w, key, o.write);
    w.projectKey = key;
    // a theme for this run only (a map of the start menu's list, debug:set:theme) ends with the choice of a project:
    // the project's theme applies (a set-up entry's, else the default), the same as after a restart (last_theme is
    // dropped below, so the next start shows this project the same way)
    const saved = view.store && isObj(view.store.data["client.json"]) ? view.store.data["client.json"] : null;
    if (saved && w.settings && w.settings.theme !== saved.theme) {
      if (saved.theme === undefined) delete w.settings.theme;
      else w.settings.theme = saved.theme;
    }
    view.themes.sync();                              // the project's theme now (world.json is in place)
    const wf = w.worldFile || {};
    const entry = isObj(wf.projects) && isEntry(wf.projects[key]) ? wf.projects[key] : null;
    const mapId = o.map || (entry && entry.map) || templateOf(a.manifest, w.themeId);
    const placed = T.place(mapId);
    if (view.start && typeof view.start.saveClient === "function") view.start.saveClient({ last_project: key, last_theme: undefined });
    if (from !== key) view.engine.emit("project.changed", { from, to: key, auto: false, via: o.via || null });
    return { from, map: placed.map, by: placed.by };
  };

  /** space.select in the app (fake: recorded); the map takes the keyboard back afterwards. */
  T.select = (key) => {
    const w = W(), sp = T.spaceOf(key);
    if (!sp) {
      note(T.selects, { t: Date.now(), key, ok: false, why: "no_space" });
      return;
    }
    const spec = { id: String(sp.id) };
    const src = w.herdr;
    const done = (r) => {
      note(T.selects, { t: Date.now(), key, id: spec.id, ok: !!(r && r.ok), via: src && src.fake ? "fake" : "app",
        error: r && !r.ok ? shortError(r) : null });
      w.dirty = true;
    };
    if (src && src.fake) {
      src.hc(["run", "space.select", JSON.stringify(spec)]).then(done, (e) => done({ ok: false, error: String(e) }));
      return;
    }
    exec("herdr-app", ["do", "space.select", JSON.stringify(spec)])
      .then((r) => done({ ok: r.code === 0, code: r.code, stderr: r.stderr }), (e) => done({ ok: false, error: String(e) }));
    for (const ms of FOCUS_MS) view.engine.after(ms, () => view.input.focusMap());
  };

  // ---- travel with fade ------------------------------------------------------------------------------------------
  T.go = (key, opts) => {
    const o = opts || {};
    const w = W();
    if (key == null || key === "") return { ok: false, why: "no_key" };
    if (T.phase) return { ok: false, why: "busy" };
    const sp = T.spaceOf(key);
    if (!sp && !o.force) return { ok: false, why: "no_space" };
    if (key === w.projectKey && !o.map && !o.again && !o.write) {
      if (o.then === "teleport" && o.agent != null) T.teleport(o.agent, Date.now());
      note(T.log, { t: Date.now(), key, via: o.via || null, same: true });
      return { ok: true, same: true };
    }
    const now = Date.now();
    if (view.player) view.player.savePosition(now);
    if (view.input) view.input.clear("travel");
    T.phase = "out";
    T.since = now;
    T.target = { key, map: o.map || null, via: o.via || null, agent: o.agent ?? null, then: o.then || null, write: o.write || null };
    view.engine.ctx.sfx("travel");
    view.engine.sched.at(JOB, now + FADE_MS, (t) => T.change(t));
    w.dirty = true;
    return { ok: true };
  };

  T.change = (now) => {
    const w = W(), tg = T.target;
    let r = null;
    try {
      r = T.enter(tg.key, { map: tg.map, write: tg.write, via: tg.via });
    } catch (e) {
      T.error = `travel ${tg.key}: ${e && e.message ? e.message : e}`;
      view.engine.error("travel", e);
    }
    T.travels++;
    T.last = { t: now, key: tg.key, via: tg.via, from: r ? r.from : null, map: r ? r.map : null, by: r ? r.by : null,
      agent: tg.agent, teleport: null };
    note(T.log, Object.assign({}, T.last));
    if (r) T.select(tg.key);
    if (r && tg.then === "teleport" && tg.agent != null) {
      T.phase = "wait";
      T.pending = { agent: tg.agent, until: now + WAIT_MS };
      view.engine.sched.at(JOB, now + WAIT_MS, (t) => T.finish(t, "timeout"));
    } else {
      T.fadeIn(now);
    }
    view.engine.emit("project.updated", { key: tg.key, why: "travel" });
    w.dirty = true;
  };

  T.fadeIn = (now) => {
    T.phase = "in";
    T.since = now;
    view.engine.sched.at(JOB, now + FADE_MS, () => {
      T.phase = null;
      T.target = null;
      W().dirty = true;
    });
    W().dirty = true;
  };

  /** project.updated (after the agents system built the figures in that event): the waiting teleport. */
  T.arrived = () => {
    if (!T.pending || T.phase !== "wait") return;
    const w = W();
    if (!figureOf(w, T.pending.agent)) return;     // not yet: the next sync (or the timeout)
    T.finish(Date.now(), "figure");
  };

  T.finish = (now, how) => {
    const p = T.pending;
    T.pending = null;
    if (p) {
      const res = T.teleport(p.agent, now);
      if (T.last) T.last.teleport = Object.assign({ how }, res);
    }
    T.fadeIn(now);
  };

  T.teleport = (agent, now) => {
    const w = W();
    const plan = teleportPlan(w, A(), agent, now);
    if (!plan.ok) return { ok: false, why: plan.why };
    if (typeof w.teleport === "function") w.teleport(plan.tile, plan.map, plan.dir);
    return { ok: true, map: plan.map, tile: plan.tile, dir: plan.dir, figure: plan.fig };
  };

  // ---- a new project (N) -----------------------------------------------------------------------------------------
  T.create = async (o) => {
    const w = W(), a = A();
    const name = String((o && o.name) || "").trim();
    const folder = String((o && o.folder) || "").trim();
    const theme = o && o.theme && a.themeIds().indexOf(o.theme) >= 0 ? o.theme : w.themeId;
    const spec = { name };
    if (folder) spec.folder = folder;
    const rec = { t: Date.now(), name, folder: folder || null, theme, ok: false, key: null, error: null, via: null };
    note(T.creates, rec);
    if (!name) {
      rec.error = "no name";
      return { ok: false, error: rec.error, reason: "no_name" };
    }
    const src = w.herdr;
    if (src && src.fake) {
      rec.via = "fake";
      const r = await src.hc(["run", "space.new", JSON.stringify(spec)]);
      rec.ok = !!(r && r.ok);
      if (!rec.ok) rec.error = shortError(r);
      return { ok: rec.ok, fake: true, error: rec.error };
    }
    rec.via = "app";
    let out = null;
    try {
      const r = await exec("herdr-app", ["do", "space.new", JSON.stringify(spec)]);
      if (r.code !== 0) {
        rec.error = shortError(r);
        return { ok: false, error: rec.error };
      }
      out = JSON.parse(r.stdout);
    } catch (e) {
      rec.error = e && e.message ? e.message : String(e);
      return { ok: false, error: rec.error };
    } finally {
      for (const ms of FOCUS_MS) view.engine.after(ms, () => view.input.focusMap());
    }
    const id = out && (out.space || (out.result && out.result.space));
    if (!id) {
      rec.error = "space.new gave no space";
      return { ok: false, error: rec.error };
    }
    const key = projectKey({ id: String(id), machine: null }, w.settings);
    rec.key = key;
    rec.ok = true;
    saveProject(view.store, w, key, { name, theme, map: templateOf(a.manifest, theme), residents: null });
    const g = T.go(key, { via: "new", force: true, again: true });
    rec.travel = g.ok ? "ok" : g.why;
    w.dirty = true;                                // outside the engine: the next logic tick settles (arms the fade)
    return { ok: true, key, travel: g };
  };

  // ---- drawing ---------------------------------------------------------------------------------------------------
  T.fadeElement = () => {
    const o = T.phase === "out" || T.phase === "wait" ? 1 : 0;
    return div().id("travel-fade").absolute().left(0).top(0).size_full().bg("#000000").opacity(o)
      .transition("opacity", { duration: FADE_MS, easing: "linear" });
  };

  T.dump = () => ({
    phase: T.phase, target: T.target, travels: T.travels, last: T.last, pending: T.pending, placed: T.placed,
    selects: T.selects.slice(), creates: T.creates.slice(), error: T.error, log: T.log.slice(),
  });

  return T;
}
