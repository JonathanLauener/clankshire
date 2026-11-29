// agents.js - the system "agents" (B1): every agent gets a figure that goes to the place of its activity, wears its
// name tag and bubble and hops while the agent needs the user (Spec 03 §1–§4, Spec 02 §3, §6, §7, Spec 04 §3).
//
// Logic tick (Spec 02 §5), sync(world, now):
//   1. one snapshot from host/herdr.js (real source or the fake source of debug:fake, Spec 03 §12)
//   2. pure/model.js normalizeAgents -> world.agents (all projects; the HUD counts over all of them)
//   3. pure/assign.js assignCharacters over all projects (residents, leader, fallback and extra_name of each project's
//      theme; reserved: the clankshire.char of ended terminals per project, pure/model.js endedTerminals, Spec 03 §4 rule
//      2) -> world.cast; the clankshire.char labels of rule 2 are written once per agent and value (a process call,
//      never from render, never repeated for the same value: this.wrote)
//   4. events agent.new, agent.gone, agent.status { from, to }, agent.activity { from, to }, agent.turn { from, to }
//      (figure.arrived comes from walk.js, door steps included)
//   5. the current project (pickProject): world.projectKey when set from outside (debug:set:project, the start menu,
//      a travel of C2: travel.js), else
//      chosen here: the chosen project while it has agents, else the project of the focused space if it has agents,
//      else the first space (spaces() order) with agents; without agents anywhere the chosen project while its space
//      exists, else the focused space, else the first space; without any space no project and no figure. So the
//      residents of a space stand at home before any agent comes (Spec 03 §4, B1 rework 1). Keeping the chosen
//      project makes the choice depend on what came before (by that rule); within one project the same snapshot
//      gives the same figures on the same tiles with the same view and slot whatever came before (a figure standing
//      at a target without a face, e.g. at home, looks REST_DIR like a new one). Figures of other projects are not
//      made; their agents stay in world.agents. world.projectName: the name of the project's space (the HUD shows it
//      when world.json names no project).
//   6. world.figures: the residents of the project map (world.json projects.<key>.residents, else the map's) as
//      figures with the id of their character, standing at home (state home) while they have no agent; an agent
//      with an existing clankshire.char that is no resident and every extra agent (rule 3, "extra-<terminal id>", name
//      from the theme's extra_name in the interface language) get a figure of their own that walks in from the
//      gate spawn and goes when its agent goes. A figure whose agent goes becomes a free resident again.
//      Only the figures made here are touched (marked castFig; test figures of debug:spawn stay alone).
//   7. pure/director.js nextGoal per figure (sorted by id) with the maps of the project (main map first, then its
//      interiors) and the reservations of the other figures (targets first, then the tiles of standing figures,
//      map-qualified keys); the goal is stored unchanged in fig.goal; state, bubble, spot from it. stay: stop at the
//      next tile (ctx.stop) and show the slot; arrived: slot and face (REST_DIR without one); walking: a route
//      through ctx.walkTo, over doors when the target lies on another map of the project (BFS over door portals:
//      walk to the door, vanish, appear at the spawn of the other map, walk on; Spec 02 §6). When the world (or the
//      project, theme, source)
//      is built, figures with an agent are put straight onto their target instead of walking there; not the figure
//      of an agent that is new in this sync (agent.new after the first sync of a source): it walks there from home
//      or the gate, also when its project becomes the current one with it.
//   C1: world.goalOverride(world, fig, goal, env) (ui/dispatch.js escort: to the leader after a send-off, "follow
//   me") may return a goal that is applied instead; fig.goal keeps the director's (its memory), fig.escort names it.
//   A standing figure never ends on a tile another figure holds (its target, its waiting place, the tile it stands
//   on; Spec 02 §6): stay stops at the next tile only when that tile is free, else walks on to the nearest free tile
//   (grid.nearestFree, never a door), and a standing figure whose tile another figure takes steps aside (fig.aside).
//   A new figure and a figure out of a door walk at once: ui/figure.js figureMotion draws a new element first where
//   the figure is (B1 rework 1; the hold of 250 ms before is gone). A target without a path is tried again after
//   RETRY_MS. A standing figure plays its slot in a shared phase (since on a whole second, PHASE_MS): the frames of
//   all standing figures change together, so standing residents with an idle of several frames redraw the window
//   only as often as one of them would (Spec 02 §13).
// Event project.updated { key } of the current project (C2: travel.js after a travel, systems/projects.js when its
//   world.json entry changed: residents, map): the figures are built anew at once (residents of world.json, else the
//   map's; Spec 04 §11, "Änderungen wirken ohne Neustart"). A travel (project.updated why "travel", also to the
//   project picked here) and project.changed { auto: false } pin the current project: autoKey is cleared.
// Debug commands: debug:fake:<scenario>[:paused][:carry] (C4 carry: the fake outlives one world, host/herdr.js carried)
//   (tests/fixtures/<scenario>.json; paused: the fake clock moves only
//   with debug:step), debug:fake:off|pause|play, debug:step:<ms> (fake time on, then a sync at once),
//   debug:act:<verb>:<terminal>[:<arg>…] (an hc action through the fake source: recorded, reactions apply).
//   While a scenario loads (debug:fake reads its file asynchronously), debug:step, debug:act and debug:fake:pause|play
//   wait and run in order once it is there (Spec 02 §11: commands in order). Bad input is reported in world.errors
//   and the dump (cmd_error), never counted as a fault of the system (engine.js switches a system off after three).
// world.herdr: the source (host/herdr.js) for later actions (B3, B4): source.hc(args) records in the fake log while
//   the fake source is on. world.fakeLog: the fake log (dump field fake_log). world.cast: the last assignment
//   ({ byAgent, byAddress, write, extras }) for names of agents of every project.
// Dump (systems.agents): source, fake, loading, project, project_name, auto, counts, cast, extras, wrote, figures,
//   cmd_error, syncs, timing.
import { createHerdr, carried } from "../host/herdr.js";
import { normalizeAgents, endedTerminals } from "../pure/model.js";
import { assignCharacters } from "../pure/assign.js";
import { nextGoal } from "../pure/director.js";
import { spotKey, homeSpot } from "../pure/spots.js";
import { pickTheme } from "../pure/theme.js";
import { resolveAnim } from "../pure/anim.js";
import { projectKey, stripMachine } from "../pure/ids.js";
import { nearestFree } from "../pure/grid.js";
import { tileCenter, stopAtNextTile } from "../pure/motion.js";
import { makeFigure, addFigure, removeFigure, mapOf, mapTile, setAnim } from "../state.js";

export const RETRY_MS = 5000;
export const PHASE_MS = 1000;     // standing figures start their slot on a whole second (frames of 1000/fps ms align)
export const REST_DIR = "down";   // view of a new figure, and of a figure standing at a target without a face (home)

function isTile(t) {
  return Array.isArray(t) && t.length >= 2 && Number.isInteger(t[0]) && Number.isInteger(t[1]);
}

function sameTile(a, b) {
  return isTile(a) && isTile(b) && a[0] === b[0] && a[1] === b[1];
}

export function countAgents(agents) {
  const c = { working: 0, waiting: 0, done: 0 };
  for (const ag of agents || []) {
    if (ag.status === "working") c.working++;
    else if (ag.status === "blocked" || ag.status === "error") c.waiting++;
    else if (ag.status === "done") c.done++;
  }
  return c;
}

// The slot a walking figure shows once it arrives (as director.js arriveAnim): set as fig.restAnim, so walk.js shows
// it at the arrival before the next director call.
function arrivalAnim(goal) {
  const t = goal && goal.target;
  if (!t) return "idle";
  if (t.anim) return t.anim;
  if (t.intent === "home") return "idle";
  if (t.intent === "idle") return "sit";
  return typeof t.kind === "string" && t.kind !== "home" && t.kind !== "spawn" ? "work." + t.kind : "work";
}

function targetKey(t, fig) {
  return spotKey(t.at, t.map != null ? t.map : fig.mapId);
}

const agents = {
  id: "agents",

  init(ctx) {
    this.ctx = ctx;
    this.src = createHerdr();
    ctx.world.herdr = this.src;
    ctx.world.fakeLog = this.src.fake ? this.src.fake.log : null;    // C4: a carried fake (host/herdr.js carried)
    ctx.world.cast = { byAgent: {}, byAddress: {}, write: [], extras: {} };
    this.prev = null;             // Agent[] of the last sync (same source)
    this.byAddr = {};
    this.castBy = {};             // address -> figure character of the last sync (agent.gone)
    this.project = undefined;     // project the figures are built for
    this.autoKey = null;          // world.projectKey chosen here (not from outside)
    this.rebuild = true;
    this.building = false;
    this.wrote = new Map();       // address -> clankshire.char written by this world
    this.labelFails = 0;
    this.figIds = new Set();
    this.sig = "";
    this.syncs = 0;
    this.lastMs = 0;
    this.maxMs = 0;
    this.loading = null;
    this.loadSeq = 0;
    this.loadError = null;
    this.pending = [];            // [command, arg] waiting for the scenario being loaded
    this.cmdError = null;
  },

  tick(world, now) {
    this.sync(world, now);
  },

  // ---- one sync ------------------------------------------------------------------------------
  sync(world, now) {
    const A = this.ctx.assets;
    if (!A || !world.map || !world.theme) return;
    const t0 = Date.now();
    const snap = this.src.snapshot(now);
    const agentsNow = normalizeAgents({ terminals: snap.terminals, spaces: snap.spaces, client: world.settings, now, prev: this.prev });
    const asg = this.assign(world, agentsNow, snap, now);
    const prev = this.prev;
    this.prev = agentsNow;
    world.agents = agentsNow;
    this.byAddr = {};
    for (const a of agentsNow) this.byAddr[a.address] = a;
    world.cast = asg;
    this.events(prev, agentsNow, asg);
    this.castBy = Object.assign({}, asg.byAddress);
    const sig = JSON.stringify(agentsNow);
    if (sig !== this.sig) {
      this.sig = sig;
      world.dirty = true;
    }
    this.writeLabels(asg.write, agentsNow);
    const project = this.pickProject(world, agentsNow, snap);
    this.nameProject(world, project, agentsNow, snap);
    this.figures(world, agentsNow, asg, project, now);
    this.direct(world, now);
    this.syncs++;
    this.lastMs = Date.now() - t0;
    if (this.lastMs > this.maxMs) this.maxMs = this.lastMs;
  },

  // ---- assignment over all projects (Spec 03 §4) ------------------------------------------------
  projectTheme(world, key) {
    const A = this.ctx.assets;
    if (key === world.projectKey || key == null) return world.themeId;
    const wf = world.worldFile || {};
    const p = pickTheme({
      ids: A.themeIds(), project: key, projects: wf.projects, settings: world.settings,
      legacy: wf.default_theme, defaultId: A.manifest.default_theme, baseId: A.manifest.base_theme,
    });
    return p.id || world.themeId;
  },

  mainMapOf(world, key, themeId) {
    const A = this.ctx.assets;
    const raw = (A.manifest.themes && A.manifest.themes[themeId]) || {};
    const maps = raw.maps || {};
    const wf = world.worldFile || {};
    const p = key != null && wf.projects ? wf.projects[key] : null;
    if (p && !p.auto && p.map && maps[p.map]) return p.map;     // C2: an "auto" entry (first sight) does not choose
    if (raw.map_template && maps[raw.map_template]) return raw.map_template;
    return Object.keys(maps)[0] || null;
  },

  residentsOf(world, key, themeId) {
    const A = this.ctx.assets;
    const wf = world.worldFile || {};
    const p = key != null && wf.projects ? wf.projects[key] : null;
    if (p && Array.isArray(p.residents)) return p.residents.filter((r) => typeof r === "string");
    const raw = (A.manifest.themes && A.manifest.themes[themeId]) || {};
    const main = this.mainMapOf(world, key, themeId);
    const m = main && raw.maps ? raw.maps[main] : null;
    return m && Array.isArray(m.residents) ? m.residents.slice() : [];
  },

  assign(world, list, snap, now) {
    const A = this.ctx.assets;
    const reserved = {};
    for (const x of endedTerminals({ terminals: snap.terminals, spaces: snap.spaces, client: world.settings, now })) {
      (reserved[x.project] || (reserved[x.project] = [])).push(x.char);
    }
    const themes = A.manifest.themes || {};
    const cache = {};
    const themeOf = (key) => {
      if (!(key in cache)) cache[key] = this.projectTheme(world, key);
      return cache[key];
    };
    const known = (id) => {
      for (const key of Object.keys(cache)) {
        const t = themes[cache[key]];
        if (t && t.characters && Object.prototype.hasOwnProperty.call(t.characters, id)) return true;
      }
      const cur = themes[world.themeId];
      return !!(cur && cur.characters && Object.prototype.hasOwnProperty.call(cur.characters, id));
    };
    for (const a of list) themeOf(a.project);
    return assignCharacters(list, (key) => this.residentsOf(world, key, themeOf(key)), {
      char: world.theme.fallback_character || null,
      leader: (key) => (themes[themeOf(key)] || {}).leader || null,
      known,
      extraName: (n) => A.extraName(n),
      reserved,
    });
  },

  writeLabels(write, list) {
    const live = new Set(list.map((a) => a.address));
    for (const k of [...this.wrote.keys()]) if (!live.has(k)) this.wrote.delete(k);
    for (const w of write) {
      if (this.wrote.get(w.address) === w.char) continue;
      this.wrote.set(w.address, w.char);
      this.src.label(w.address, { "clankshire.char": w.char }).then((r) => {
        if (r && r.ok) return;
        this.labelFails++;
        if (!this.byAddr[w.address]) return;          // the terminal went meanwhile: nothing to report
        const world = this.ctx.world;
        world.errors.push({ t: Date.now(), where: "system agents.label", msg: `clankshire.char=${w.char} on ${w.address}: ${r ? r.error : "?"}` });
        world.dirty = true;
      });
    }
  },

  // ---- events (Spec 02 §8) ------------------------------------------------------------------------
  events(prev, list, asg) {
    const emit = this.ctx.emit;
    const initial = prev == null;
    this.newAgents = new Set();     // agents new in this sync (not the first sync of a source): they walk (figures)
    const before = new Map();
    for (const a of prev || []) before.set(a.address, a);
    const now = new Set();
    for (const a of list) {
      now.add(a.address);
      const b = before.get(a.address);
      if (!b) {
        if (!initial) this.newAgents.add(a.address);
        emit("agent.new", { agent: a.address, project: a.project, char: asg.byAddress[a.address] || null, status: a.status, initial });
        continue;
      }
      if (b.status !== a.status) emit("agent.status", { agent: a.address, from: b.status, to: a.status, kind: a.kind });
      if (b.activity !== a.activity) emit("agent.activity", { agent: a.address, from: b.activity, to: a.activity });
      if (b.turn !== a.turn) emit("agent.turn", { agent: a.address, from: b.turn, to: a.turn });
    }
    for (const b of prev || []) {
      if (now.has(b.address)) continue;
      emit("agent.gone", { agent: b.address, project: b.project, char: this.castBy[b.address] || b.char || null });
    }
  },

  // ---- the current project ------------------------------------------------------------------------
  pickProject(world, list, snap) {
    const client = world.settings;
    const spaces = Array.isArray(snap.spaces) ? snap.spaces : [];
    const keys = spaces.map((sp) => projectKey(sp, client));
    const cur = world.projectKey;
    if (cur != null && cur !== this.autoKey) {
      this.autoKey = null;
      return cur;
    }
    const withAgents = new Set(list.map((a) => a.project));
    const f = snap.focused;
    let focusedKey = null;
    if (f && f.space != null) {
      const sp = spaces.find((s) => s && stripMachine(s.id) === stripMachine(f.space));
      focusedKey = sp ? projectKey(sp, client) : null;
    }
    // The chosen project keeps while it has agents; once it has none, another project with agents takes over.
    let pick = cur != null && withAgents.has(cur) ? cur : null;
    if (!pick && focusedKey && withAgents.has(focusedKey)) pick = focusedKey;
    if (!pick) pick = keys.find((k) => withAgents.has(k)) || null;
    if (!pick && list.length) pick = list[0].project;        // agents of a space spaces() does not list (yet)
    // No agents anywhere: the chosen project while its space exists, else the focused space, else the first one.
    if (!pick && cur != null && keys.indexOf(cur) >= 0) pick = cur;
    if (!pick && focusedKey) pick = focusedKey;
    if (!pick && keys.length) pick = keys[0];
    this.autoKey = pick;
    if (pick !== cur) {
      world.projectKey = pick;
      world.dirty = true;
      this.ctx.emit("project.changed", { from: cur, to: pick, auto: true });
    }
    return pick;
  },

  /** world.projectName: the name of the current project's space (spaces(), else an agent's spaceName) or null. */
  nameProject(world, project, list, snap) {
    let name = null;
    if (project != null) {
      const sp = (Array.isArray(snap.spaces) ? snap.spaces : []).find((s) => s && projectKey(s, world.settings) === project);
      if (sp && typeof sp.name === "string" && sp.name) name = sp.name;
      if (!name) {
        const a = list.find((x) => x.project === project && x.spaceName);
        name = a ? a.spaceName : null;
      }
    }
    if ((world.projectName ?? null) !== name) {
      world.projectName = name;
      world.dirty = true;
    }
  },

  projectMaps(world) {
    const A = this.ctx.assets;
    const main = this.mainMapOf(world, this.project, world.themeId);
    if (!main) return [];
    const ids = [main].concat(A.mapIds().filter((id) => id.indexOf(main + "/") === 0).sort());
    return ids.map((id) => mapOf(world, A, id)).filter(Boolean);
  },

  // ---- figures --------------------------------------------------------------------------------
  mine(world) {
    const out = [];
    for (const id of [...this.figIds].sort()) {
      const f = world.figures.get(id);
      if (f && f.castFig) out.push(f);
      else this.figIds.delete(id);
    }
    return out;
  },

  clearFigures(world) {
    for (const id of this.figIds) {
      const f = world.figures.get(id);
      if (f && f.castFig) removeFigure(world, id);
    }
    this.figIds.clear();
  },

  makeOne(world, id, charId, at, mapId, now, resident) {
    const fig = makeFigure(world, { id, charId, mapId, tile: at, dir: REST_DIR, speed: 3 });
    fig.castFig = true;
    fig.resident = !!resident;
    fig.walkAnim = "walk";
    fig.route = null;
    fig.hop = null;
    addFigure(world, fig);
    this.figIds.add(id);
    return fig;
  },

  freeView(taken, mapId) {
    return { has: (k) => taken.has(mapId + ":" + k) };
  },

  spawnTile(world, maps, taken, which) {
    const main = maps[0];
    const sp = (main.spawns && (main.spawns[which] || main.spawns.default)) || [0, 0];
    const at = nearestFree(main.grid, [sp[0], sp[1]], this.freeView(taken, main.id), 10) || [sp[0], sp[1]];
    return { at, map: main.id };
  },

  figures(world, list, asg, project, now) {
    const A = this.ctx.assets;
    if (project !== this.project || this.rebuild) {
      // Built (figures put straight onto their places): a new world, source or theme, or a switch between projects
      // (also from no project); the figure of an agent new in this sync walks all the same (directOne).
      this.building = true;
      this.clearFigures(world);
      this.project = project;
      this.rebuild = false;
      if (project != null) {
        const maps = this.projectMaps(world);
        const taken = this.reservations(world);
        if (maps.length) {
          for (const r of this.residentsOf(world, project, world.themeId)) {
            if (world.figures.has(r) || A.charIds().indexOf(r) < 0) continue;
            const home = homeSpot(maps, this.othersOnly(taken), { charId: r, mapId: maps[0].id });
            const pos = home && isTile(home.at) ? { at: home.at, map: home.map || maps[0].id } : this.spawnTile(world, maps, taken, "default");
            this.makeOne(world, r, r, pos.at, pos.map, now, true);
            taken.set(spotKey(pos.at, pos.map), r);
          }
        }
      }
    }
    if (project == null) return;
    const want = new Map();
    for (const a of list) {
      if (a.project !== project) continue;
      const ex = asg.extras[a.address];
      const charId = asg.byAddress[a.address];
      if (charId == null) continue;
      want.set(ex ? ex.id : charId, { agent: a, charId: ex ? ex.char || world.theme.fallback_character : charId, extra: ex || null });
    }
    for (const fig of this.mine(world)) {
      if (want.has(fig.id)) continue;
      if (fig.resident) {
        if (fig.agentId != null) {
          fig.agentId = null;
          fig.extraN = null;
          world.dirty = true;
        }
      } else {
        removeFigure(world, fig.id);
        this.figIds.delete(fig.id);
      }
    }
    let maps = null, taken = null;
    for (const [id, w] of want) {
      let fig = world.figures.get(id);
      if (fig && !fig.castFig) continue;               // a figure of another system with this id
      if (!fig) {
        if (!maps) {
          maps = this.projectMaps(world);
          taken = this.reservations(world);
        }
        if (!maps.length) break;
        const pos = this.spawnTile(world, maps, taken, "tor");
        fig = this.makeOne(world, id, w.charId, pos.at, pos.map, now, false);
        taken.set(spotKey(pos.at, pos.map), id);
      }
      if (fig.agentId !== w.agent.address) {
        fig.agentId = w.agent.address;
        world.dirty = true;
      }
      fig.extraN = w.extra ? w.extra.n : null;
      const name = w.extra ? A.extraName(w.extra.n) : null;
      if (fig.name !== name) {
        fig.name = name;
        world.dirty = true;
      }
    }
  },

  refreshNames(world) {
    const A = this.ctx.assets;
    for (const fig of this.mine(world)) {
      if (fig.extraN == null) continue;
      const name = A.extraName(fig.extraN);
      if (fig.name !== name) {
        fig.name = name;
        world.dirty = true;
      }
    }
  },

  // ---- reservations and director --------------------------------------------------------------
  reservations(world) {
    const taken = new Map();
    const figs = this.mine(world);
    for (const f of figs) {
      const t = f.goal && f.goal.target;
      if (t && isTile(t.at)) taken.set(targetKey(t, f), f.id);
    }
    for (const f of figs) {
      if (f.aside && f.leg) {
        const k = spotKey(f.aside, f.mapId);
        if (!taken.has(k)) taken.set(k, f.id);
      }
      if (f.leg || !isTile(f.tile)) continue;
      const k = spotKey(f.tile, f.mapId);
      if (!taken.has(k)) taken.set(k, f.id);
    }
    return taken;
  },

  /** Whether another figure holds `tile` on the figure's map (its target, waiting place or the tile it stands on). */
  heldByOther(taken, fig, tile) {
    const o = taken.get(spotKey(tile, fig.mapId));
    return o !== undefined && o !== null && o !== fig.id;
  },

  /** The free tile nearest to `tile` on the figure's map that no other figure holds and that is no door, or null. */
  asideTile(world, fig, taken, tile) {
    const m = mapOf(world, this.ctx.assets, fig.mapId);
    if (!m || !m.grid) return null;
    const doors = new Set();
    for (const p of m.portals || []) if (p && isTile(p.at)) doors.add(p.at[0] + "," + p.at[1]);
    const prefix = fig.mapId != null && fig.mapId !== "" ? fig.mapId + ":" : "";
    return nearestFree(m.grid, tile, {
      has: (k) => {
        if (doors.has(k)) return true;
        const o = taken.get(prefix + k);
        return o !== undefined && o !== null && o !== fig.id;
      },
    }, 12);
  },

  /** Walks the figure to the free tile nearest to `tile` when another figure holds `tile` (Spec 02 §6: never end on
   *  one tile). true = it walks there (fig.aside, reserved in taken). */
  stepAside(world, fig, taken, tile, speed) {
    if (!isTile(tile) || !this.heldByOther(taken, fig, tile)) return false;
    const free = this.asideTile(world, fig, taken, tile);
    if (!free || sameTile(free, tile) || !this.ctx.walkTo(fig, free, speed)) return false;
    fig.aside = free;
    taken.set(spotKey(free, fig.mapId), fig.id);
    return true;
  },

  /** The tile a walking figure would stop on now (motion.stopAtNextTile, as walk.js stopWalk). */
  nextStop(world, fig, now) {
    const m = mapOf(world, this.ctx.assets, fig.mapId);
    return stopAtNextTile(fig.leg, now, (m && m.tile) || 1).tile;
  },

  othersOnly(taken) {
    return { has: (k) => taken.has(k) };
  },

  direct(world, now) {
    if (this.project == null) {
      this.building = false;
      return;
    }
    const maps = this.projectMaps(world);
    if (!maps.length) {
      this.building = false;
      return;
    }
    const taken = this.reservations(world);
    for (const fig of this.mine(world)) this.directOne(world, fig, maps, taken, now);
    this.building = false;
  },

  redirect(world, fig, now) {
    if (world.figures.get(fig.id) !== fig || !this.figIds.has(fig.id) || this.project == null) return;
    const maps = this.projectMaps(world);
    if (!maps.length) return;
    this.directOne(world, fig, maps, this.reservations(world), now);
  },

  directOne(world, fig, maps, taken, now) {
    const agent = fig.agentId ? this.byAddr[fig.agentId] || null : null;
    const env = { now, map: maps, theme: world.theme, taken };
    const old = fig.goal;
    let goal = nextGoal(fig, agent, env);
    if (this.building && !goal.stay && goal.state === "walking" && isTile(goal.at) && !(agent && this.newAgents && this.newAgents.has(agent.address))) {
      // The world is being built: the figure is already at its place (not the figure of a new agent: it walks).
      this.place(world, fig, goal.at, goal.map != null ? goal.map : fig.mapId);
      fig.goal = goal;
      goal = nextGoal(fig, agent, env);
    }
    fig.goal = goal;
    const ot = old && old.target;
    if (ot && isTile(ot.at)) {
      const k = targetKey(ot, fig);
      if (taken.get(k) === fig.id) taken.delete(k);
    }
    if (goal.target && isTile(goal.target.at)) taken.set(targetKey(goal.target, fig), fig.id);
    // C1 (ui/dispatch.js escort): a goal shown instead of the director's (to the leader after a send-off, "follow
    // me"); fig.goal keeps the director's, so its memory stays right for the next call
    const shown = typeof world.goalOverride === "function" ? world.goalOverride(world, fig, goal, env) || goal : goal;
    fig.escort = shown !== goal ? (shown.target ? shown.target.intent || "escort" : "stand") : null;
    if (shown !== goal && shown.target && isTile(shown.target.at)) taken.set(targetKey(shown.target, fig), fig.id);
    this.apply(world, fig, shown, now, taken);
  },

  // stay: stop once at the next free tile (fig.stopping until the figure stands; a later goal that is no stay clears
  // it, so every new stay stops again), a standing figure on a tile another figure holds steps aside.
  apply(world, fig, goal, now, taken) {
    const before = `${fig.state}|${fig.bubble}|${fig.anim}|${fig.dir}|${fig.spot}`;
    fig.state = goal.state;
    fig.bubble = goal.bubble;
    fig.spot = goal.spot;
    if (!fig.leg || !goal.stay) fig.stopping = false;
    if (!goal.stay || !fig.leg) fig.aside = null;
    const held = taken || new Map();
    if (goal.stay) {
      fig.route = null;
      fig.hop = null;
      fig.restAnim = goal.anim;
      const speed = goal.speed || fig.speed;
      if (fig.leg) {
        if (!fig.stopping) {
          fig.stopping = true;
          if (!this.stepAside(world, fig, held, this.nextStop(world, fig, now), speed)) this.ctx.stop(fig);
        }
      } else if (!this.stepAside(world, fig, held, fig.tile, speed)) {
        setAnim(fig, goal.anim, now);
      } else {
        fig.stopping = true;
      }
    } else if (goal.state !== "walking") {
      fig.route = null;
      fig.hop = null;
      fig.restAnim = goal.anim;
      if (!fig.leg) {
        setAnim(fig, goal.anim, now);
        fig.dir = goal.face || REST_DIR;     // not the last step's direction: the same as a figure put there (built)
      }
    } else {
      fig.restAnim = arrivalAnim(goal);
      this.route(world, fig, goal, now);
    }
    if (!fig.leg) this.alignPhase(world, fig);
    if (`${fig.state}|${fig.bubble}|${fig.anim}|${fig.dir}|${fig.spot}` !== before) world.dirty = true;
  },

  /** A standing figure plays a looping slot of several frames in the shared phase: since on a whole second (see the
   *  head). A slot that plays once (loop false, e.g. a cheer) keeps its start. */
  alignPhase(world, fig) {
    if (typeof fig.since !== "number" || fig.since % PHASE_MS === 0) return;
    const ch = this.ctx.assets.character(fig.charId, world.theme);
    const an = ch && ch.sprite ? resolveAnim(ch.sprite, fig.anim || "idle", fig.dir || "down") : null;
    if (!an || !(an.frames > 1) || an.loop === false) return;
    fig.since = Math.floor(fig.since / PHASE_MS) * PHASE_MS;
  },

  // ---- walking over maps ------------------------------------------------------------------------
  route(world, fig, goal, now) {
    const map = goal.map != null ? goal.map : fig.mapId;
    const key = spotKey(goal.at, map);
    const same = fig.route && fig.route.key === key;
    if (same && (fig.leg || fig.hop)) return;
    if (fig.walkFail && fig.walkFail.key === key && now < fig.walkFail.until) return;
    this.startRoute(world, fig, { key, at: [goal.at[0], goal.at[1]], map, speed: goal.speed }, now);
  },

  startRoute(world, fig, r, now) {
    fig.route = r;
    fig.hop = null;
    let ok = false;
    if (r.map === fig.mapId) {
      ok = this.ctx.walkTo(fig, r.at, r.speed);
    } else {
      const door = this.doorToward(world, fig.mapId, r.map);
      if (door) {
        fig.hop = door;
        ok = this.ctx.walkTo(fig, door.at, r.speed);
      }
    }
    if (!ok) {
      fig.walkFail = { key: r.key, until: now + RETRY_MS };
      fig.route = null;
      fig.hop = null;
    }
  },

  /** First door on the way from map `from` to map `to` (breadth-first over door portals). */
  doorToward(world, from, to) {
    const A = this.ctx.assets;
    const prev = {};
    prev[from] = null;
    const queue = [from];
    while (queue.length) {
      const id = queue.shift();
      if (id === to) break;
      const m = mapOf(world, A, id);
      for (const p of (m && m.portals) || []) {
        if (!p || p.kind !== "door" || !p.to || !isTile(p.at) || Object.prototype.hasOwnProperty.call(prev, p.to)) continue;
        if (!mapOf(world, A, p.to)) continue;
        prev[p.to] = { from: id, portal: p };
        queue.push(p.to);
      }
    }
    if (!Object.prototype.hasOwnProperty.call(prev, to) || to === from) return null;
    let cur = to;
    while (prev[cur].from !== from) cur = prev[cur].from;
    const step = prev[cur];
    const tm = mapOf(world, A, cur);
    const sp = (tm.spawns && (tm.spawns[step.portal.spawn] || tm.spawns.default)) || null;
    const spawn = sp ? [sp[0], sp[1]] : nearestFree(tm.grid, [0, 0], null, 99);
    return { from, at: [step.portal.at[0], step.portal.at[1]], to: cur, spawn, dir: sp && sp[2] ? sp[2] : null };
  },

  place(world, fig, at, mapId) {
    fig.mapId = mapId;
    fig.tile = [at[0], at[1]];
    fig.pos = tileCenter(mapTile(world, mapId), fig.tile);
    fig.leg = null;
    fig.legs = [];
    fig.path = [];
    fig.after = null;
    fig.aside = null;
    fig.stopping = false;
    world.dirty = true;
  },

  /** The figure reached the door of its hop: it vanishes there, appears at the spawn of the other map and walks on
   *  at once (on the shown map its new element starts there: ui/figure.js figureMotion). */
  jump(world, fig, now) {
    const hop = fig.hop;
    fig.hop = null;
    if (!hop.spawn) return;
    this.place(world, fig, hop.spawn, hop.to);
    if (hop.dir) fig.dir = hop.dir;
    this.redirect(world, fig, now);
  },

  onEvent(evt, world) {
    const now = Date.now();
    if (evt.type === "figure.arrived") {
      const fig = world.figures.get(evt.data && evt.data.id);
      if (!fig || !fig.castFig || !this.figIds.has(fig.id)) return;
      if (fig.hop && fig.mapId === fig.hop.from && sameTile(fig.tile, fig.hop.at)) {
        this.jump(world, fig, now);
        return;
      }
      this.redirect(world, fig, now);
    } else if (evt.type === "theme.changed") {
      this.rebuild = true;
      this.sync(world, now);
    } else if (evt.type === "project.changed" && evt.data && evt.data.auto === false) {
      this.autoKey = null;                // C2: a choice of the user (travel, start menu) is pinned, never picked over
    } else if (evt.type === "project.updated" && evt.data && evt.data.key === world.projectKey) {
      // C2: a travel (also to the project picked here: the user chose it now, so it is pinned) or an edited entry
      // (map, residents): the figures anew, now
      if (evt.data.why === "travel") this.autoKey = null;
      this.rebuild = true;
      this.sync(world, now);
    } else if (evt.type === "settings.changed" && evt.data) {
      if (evt.data.key === "project") this.sync(world, now);
      else if (evt.data.key === "lang") this.refreshNames(world);
    }
  },

  // ---- sources ----------------------------------------------------------------------------------
  useSource(world, spec) {
    if (spec) this.src.useFake(spec.scenario, spec.name, { paused: !!spec.paused });
    else this.src.useReal();
    world.fakeLog = this.src.fake ? this.src.fake.log : null;
    for (const b of this.prev || []) {
      this.ctx.emit("agent.gone", { agent: b.address, project: b.project, char: this.castBy[b.address] || b.char || null, source: true });
    }
    this.prev = null;
    this.castBy = {};
    this.wrote.clear();
    this.rebuild = true;
    if (this.autoKey != null && world.projectKey === this.autoKey) world.projectKey = null;
    this.autoKey = null;
    world.dirty = true;
  },

  // ---- debug commands -----------------------------------------------------------------------------
  /** Bad input to a debug command: reported (world.errors, dump cmd_error), not counted as a fault of the system. */
  cmdFail(world, name, msg) {
    this.cmdError = `${name}: ${msg}`;
    world.errors.push({ t: Date.now(), where: `system agents.${name}`, msg });
    world.dirty = true;
  },

  /** true = the command waits for the scenario being loaded (it runs in order once it is there). */
  waits(name, arg) {
    if (!this.loading) return false;
    this.pending.push([name, arg]);
    return true;
  },

  /** Runs the commands that waited for the scenario (from the promise of debug:fake, outside the engine). */
  replay(world) {
    const list = this.pending;
    this.pending = [];
    for (const [name, arg] of list) {
      try {
        this.commands[name].call(this, arg, world);
      } catch (e) {
        this.cmdFail(world, name, e && e.message ? e.message : String(e));
      }
    }
  },

  commands: {
    "debug:fake"(arg, world) {
      const parts = String(arg || "").split(":");
      const name = parts[0];
      const now = Date.now();
      if (!name) return this.cmdFail(world, "debug:fake", "needs <scenario>[:paused], off, pause or play");
      if (name === "off") {
        carried.fake = null;
        this.loadSeq++;
        this.loading = null;
        this.pending = [];
        this.useSource(world, null);
        this.sync(world, now);
        return;
      }
      if (name === "pause" || name === "play") {
        if (this.waits("debug:fake", arg)) return;
        if (!this.src.fake) return this.cmdFail(world, "debug:fake", `${name} needs a running scenario`);
        this.src.fake[name](now);
        return;
      }
      const seq = ++this.loadSeq;
      this.loading = name;
      this.loadError = null;
      this.pending = [];
      const paused = parts.slice(1).includes("paused");
      const carry = parts.slice(1).includes("carry");     // C4: the fake outlives this world once (host/herdr.js)
      this.src.loadScenario(decodeURIComponent(name)).then((scenario) => {
        if (seq !== this.loadSeq) return;
        this.loading = null;
        this.useSource(world, { scenario, name, paused });   // the next logic tick builds the world from it
        carried.fake = carry ? this.src.fake : null;
        this.replay(world);
      }).catch((e) => {
        if (seq !== this.loadSeq) return;
        this.loading = null;
        const dropped = this.pending.length;
        this.pending = [];
        this.loadError = (e && e.message ? e.message : String(e)) + (dropped ? ` (${dropped} waiting commands dropped)` : "");
        world.errors.push({ t: Date.now(), where: "system agents.debug:fake", msg: this.loadError });
        world.dirty = true;
      });
    },
    "debug:step"(arg, world) {
      if (this.waits("debug:step", arg)) return;
      if (!this.src.fake) return this.cmdFail(world, "debug:step", "needs the fake source (debug:fake:<scenario>)");
      const ms = Number(arg);
      if (arg === "" || !Number.isFinite(ms) || ms < 0) return this.cmdFail(world, "debug:step", `needs ms >= 0: ${arg}`);
      this.src.fake.step(ms);
      this.sync(world, Date.now());
    },
    // An action through the source as the later packages send it (B3, B4), only while the fake source is on:
    // debug:act:keys:t1:enter -> hc keys t1 enter, recorded in the fake log, reactions of the scenario apply.
    "debug:act"(arg, world) {
      if (this.waits("debug:act", arg)) return;
      if (!this.src.fake) return this.cmdFail(world, "debug:act", "needs the fake source (debug:fake:<scenario>)");
      const args = String(arg || "").split(":").map((a) => decodeURIComponent(a));
      if (args.length < 2 || !args[0]) return this.cmdFail(world, "debug:act", `needs <verb>:<terminal>[:<arg>…]: ${arg}`);
      this.src.hc(args);
      this.sync(world, Date.now());
    },
  },

  dump(world) {
    const A = this.ctx.assets;
    const fake = this.src.fake;
    const extras = {};
    const cast = world.cast || { byAddress: {}, extras: {} };
    for (const k of Object.keys(cast.extras || {})) {
      const ex = cast.extras[k];
      extras[k] = { id: ex.id, n: ex.n, name: A ? A.extraName(ex.n) : ex.name };
    }
    return {
      source: fake ? "fake" : "real",
      fake: fake ? fake.info(Date.now()) : null,
      loading: this.loading, load_error: this.loadError, pending_build: !!this.rebuild,
      project: this.project === undefined ? null : this.project, project_name: world.projectName ?? null,
      auto: this.autoKey != null && this.autoKey === world.projectKey,
      counts: countAgents(world.agents),
      cast: Object.assign({}, cast.byAddress), extras,
      wrote: Object.fromEntries(this.wrote), label_fails: this.labelFails,
      figures: [...this.figIds].sort(), cmd_error: this.cmdError, waiting: this.pending.map((c) => c.join(":")),
      syncs: this.syncs, last_ms: this.lastMs, max_ms: this.maxMs, hc_calls: this.src.calls,
    };
  },
};

export default agents;

// Exported for tests (tests/e2e/agents_logic.test.mjs).
export { arrivalAnim };
