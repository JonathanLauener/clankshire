// life.js - the system "life" (E2, Spec 04 §16): residents without work have a life of their own. They sit at the fire,
// stroll, visit each other, sleep at night, the leader walks her round, and they turn to the player when he comes
// close. Work always comes first.
//
// Who: figures of systems/agents.js (castFig) whose director goal says "home" (no agent) or whose agent is idle and
// rests (intent idle). Never: test figures (debug:spawn, systems/wander.js), other players (F1, fig.remote), a figure
// in the dialog view (spoken to: its plan ends and frees its place, it stands where it is, facing the player, until
// the view closes; one that walks stops at its next free tile), a figure the escort of C1 leads (via the leader, "follow me": that override wins), an agent that
// works, waits, has an error or is done (done: only the welcome at the gate below).
//
// How: systems/agents.js asks world.goalOverride(world, fig, goal, env) after the director (C1). This system wraps the
// override that is there (ui/dispatch.js escort, asked first; a goal from it ends the figure's life plan) and returns
// a goal of its own for a figure with a plan: walking to the plan's target, then standing there with the plan's slot,
// view and bubble. No change in systems/agents.js: it walks the route (over doors), applies slot and view. The wrap is
// put on in the logic tick (the escort's init may come later; a world never shares it).
//
// Logic tick (decisions only here, Spec 02 §5; never in render):
//   - pure/life.js nextIdle per free figure when its time has come (staggered; at most every 8 to 20 s, never while
//     it walks or a visit or round runs). Targets: sit = a campfire spot (spots.js pickSpot with its chain: campfire,
//     home, spawn), sleep = a bed spot (chain bed, campfire, home), stroll = a stroll point of its map (points.stroll),
//     visit = the tile next to a standing free figure (teleport.js besideTile), round = three places or stroll points
//     of the main map, home = no plan (the director sends it home). Reserved for the choice: the tiles every figure
//     stands on or walks to, the director targets of the agents' figures, the targets of the other plans, the
//     messenger, the player, every portal tile (Spec 02 §6: two figures never end on one tile). A target that the
//     director gives another figure meanwhile (env.taken of agents.js) is chosen anew at once.
//   - visit: the guest walks next to the host (who stands still and waits); arrived, both show slot talk with bubble
//     "…" facing each other for 6 to 15 s, then stand. The guest not there within GO_MAX_MS: the visit ends. A visit
//     ends for both as soon as one of them is needed (work, dialog, escort, life off).
//   - the phase of the day: pure/daynight.js phaseAt with the theme's daynight.hours at the life clock (below), read
//     here, independent of the system daynight (E1).
//   - turning: a standing free figure (not asleep, not talking) closer than NEAR_TILES to the player looks at him (also
//     at once on player.moved).
//   - cheer: agent.status -> done: every standing free figure on that map within CHEER_RADIUS tiles of the finished
//     figure shows slot cheer for CHEER_MS, at most once per CHEER_EVERY_MS.
//   - welcome at the gate (PLAN §13): while the window is inactive (herdr window().active) the agents that finish are
//     noted; when it is active again after at least AWAY_MS, those still done (not seen) of the current project walk
//     to the gate (the main map's gate portal, else spawn "tor") and wait there, a greeting with their number stands at
//     the top for GREET_MS (strings life.welcome). Talking to one (E or the dialog view opening) ends its wait; it goes
//     to the fire (its rest place, and a sit as its next life decision).
//   - messenger from Herdr (PLAN §13): herdr updates() (every UPDATE_POLL_MS) with a downloaded update (app.ready) not
//     yet dismissed (client.json news_seen): the figure of the theme slot "messenger" (Spec 01 §5; fallback
//     fallback_character) walks in from the gate to the fire and waits (when the director sends a figure to its tile,
//     or one stands there, it steps to the nearest tile nobody holds: agents.js does not know it). E on it opens the panel "news" (ui/news.js:
//     the headlines of the release notes, "restart into the update" with a confirmation, "later"). Restart =
//     run("app.update") only after the confirmation, and never while a test stub (debug:life:update) or the fake
//     source is on (then only counted). "Later" stores the version in client.json news_seen; the figure walks back
//     to the gate and goes. Independent of the life switch (it is news, not life).
// Switch: client.json "life" (default on, settings World). Off: every plan, wait and cheer ends, the director's goals
// apply (everyone back to the home tile), no decisions.
// Life clock: the decisions, durations and the phase run on a clock of their own (virtual ms): debug:life:fast:<k>
// runs it k times as fast (tests: "3 minutes of fake time"), debug:life:time:<HH:MM>|real sets its time of day.
// Walking keeps its real speed.
// Events: life.act { fig, act, from }, life.cheer { for, figs }, life.welcome { n, figs }, life.messenger { state,
//   version }, life.update { ok, stub }.
// Debug: debug:life:fast:<k> · debug:life:time:<HH:MM>|real · debug:life:seed:<n> · debug:life:do:<fig>:<act>[:<partner>]
//   (a decision now, the act forced when possible) · debug:life:away:<minutes> (an absence that began so long ago) ·
//   debug:life:back (the window is back) · debug:life:update:<URL-encoded JSON of updates()>|off (stub of updates()).
// Dump (systems.life) and per figure fig.life = { act, until, phase } (debug.js figure field "life").
import { window as appWindow, updates as appUpdates, run as appRun } from "herdr";
import { div } from "gpui-kit";
import { v_flex } from "gpui-base";
import { nextIdle, decideAt } from "../pure/life.js";
import { phaseAt } from "../pure/daynight.js";
import { pickSpot, spotKey } from "../pure/spots.js";
import { nearestFree } from "../pure/grid.js";
import { mapOf, makeFigure, addFigure, removeFigure } from "../state.js";
import { standTile, besideTile, faceTo, figureOf } from "../teleport.js";

export const NEAR_TILES = 2;            // the player closer than this (tiles, straight line): the figure looks at him
export const CHEER_MS = 2000;
export const CHEER_EVERY_MS = 30000;    // life clock
export const CHEER_RADIUS = 8;          // tiles
export const GO_MAX_MS = 30000;         // real time (walking keeps its speed): a guest not at the host by then ends the visit
export const AWAY_MS = 10 * 60000;      // absence before the welcome at the gate
export const GREET_MS = 15000;
export const UPDATE_POLL_MS = 15000;
export const MESSENGER_ID = "herdr-messenger";
export const STROLL_SPEED = 2;
const KEEP = 40;
const HISTORY = 12;

function isTile(t) {
  return Array.isArray(t) && t.length >= 2 && Number.isInteger(t[0]) && Number.isInteger(t[1]);
}

function sameTile(a, b) {
  return isTile(a) && isTile(b) && a[0] === b[0] && a[1] === b[1];
}

function push(list, x, keep) {
  list.push(x);
  if (list.length > (keep || KEEP)) list.splice(0, list.length - (keep || KEEP));
}

function agentOf(world, fig) {
  if (!fig || !fig.agentId) return null;
  return (world.agents || []).find((a) => a.address === fig.agentId || a.id === fig.agentId) || null;
}

function dialogWith(world, id) {
  const p = world.panel;
  return !!(p && p.id === "dialog" && p.args != null && String(p.args) === String(id));
}

function hhmm(ms) {
  const d = new Date(ms);
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

const life = {
  id: "life",

  init(ctx) {
    this.ctx = ctx;
    const now = Date.now();
    this.plans = new Map();        // fig id -> plan { act, target, until, partner, role, phase, deadline, ms, stops, stopIdx }
    this.mem = new Map();          // fig id -> { k, last, lastAt, next, force }
    this.history = new Map();      // fig id -> [act] (newest last)
    this.clk = { real0: now, virt0: now, factor: 1, fixed: false };
    this.seed = 1;
    this.decisions = 0;
    this.cheers = new Map();       // fig id -> until (real ms)
    this.cheerAt = -Infinity;      // life clock of the last cheer
    this.cheerCount = 0;
    this.away = null;              // { since, done: Set(address) }
    this.forcedAway = false;
    this.gate = new Map();         // fig id -> { address, target }
    this.greet = null;             // { n, until }
    this.messenger = null;         // { version, state: "come" | "wait" | "leave" | "gone", at, map, home }
    this.messengerError = null;
    this.update = null;
    this.updateStub = null;
    this.updateApplied = 0;
    this.lastPoll = -Infinity;
    this.dismissed = null;
    this.hook = null;
    this.log = [];
    this.lastError = null;
    this.player = null;            // last tile reported by player.moved
    this.held = new Set();         // fig ids standing still for the dialog view (their life ended when spoken to)
    ctx.world.life = {
      news: () => this.newsInfo(ctx.world),
      apply: () => this.applyUpdate(ctx.world),
      dismiss: () => this.dismissNews(ctx.world),
    };
    this.ensureHook(ctx.world);
  },

  // ---- clock ----------------------------------------------------------------------------------------------------
  virt(now) {
    return this.clk.virt0 + (now - this.clk.real0) * this.clk.factor;
  },

  rebase(now) {
    this.clk.virt0 = this.virt(now);
    this.clk.real0 = now;
  },

  phase(world, now) {
    const dn = world.theme && world.theme.daynight;
    return phaseAt(this.virt(now), dn && dn.hours ? dn.hours : null).phase;
  },

  on(world) {
    return !(world.settings && world.settings.life === false);
  },

  note(world, what, data) {
    push(this.log, Object.assign({ t: Date.now(), what }, data || {}));
  },

  fault(world, e, where) {
    this.lastError = e && e.message ? e.message : String(e);
    world.errors.push({ t: Date.now(), where: "system life." + (where || "override"), msg: this.lastError });
    world.dirty = true;
  },

  // ---- the hook into systems/agents.js (C1 world.goalOverride) ---------------------------------------------------
  ensureHook(world) {
    if (this.hook && world.goalOverride === this.hook) return;
    const prev = typeof world.goalOverride === "function" ? world.goalOverride : null;
    const self = this;
    const hook = (w, fig, goal, env) => {
      const g = prev ? prev(w, fig, goal, env) : null;
      if (g) {                                     // the escort (via the leader, follow me) goes first
        if (self.plans.has(fig.id)) self.release(w, fig.id, "escort");
        return g;
      }
      try {
        return self.override(w, fig, goal, env || {});
      } catch (e) {
        self.fault(w, e);
        return null;
      }
    };
    this.hook = hook;
    world.goalOverride = hook;
  },

  /** "home" (no agent, at home), "rest" (idle agent at rest) or null: whether the figure may live its own life now. */
  freeKind(world, fig, goal, agent, inDialog) {
    if (!fig || !fig.castFig || fig.test || fig.remote) return null;
    if (!inDialog && dialogWith(world, fig.id)) return null;
    if (!inDialog && (fig.escort === "escort" || (fig.escort === "stand" && !this.held.has(fig.id)))) return null;
    if (world.escort && typeof world.escort.following === "function" && world.escort.following(fig.id)) return null;
    if (!agent) return goal && goal.intent === "home" ? "home" : null;
    if (agent.status === "idle" && goal && goal.intent === "idle") return "rest";
    return null;
  },

  override(world, fig, goal, env) {
    const now = typeof env.now === "number" ? env.now : Date.now();
    const agent = agentOf(world, fig);
    const g = this.gate.get(fig.id);
    if (g) {
      if (agent && agent.status === "done" && !dialogWith(world, fig.id) && this.on(world)) {
        return this.goalFor(world, fig, goal, g.target, env, "done", true);
      }
      this.gate.delete(fig.id);
      if (fig.life && fig.life.act === "gate") fig.life = null;
    }
    if (!this.on(world)) return null;
    if (dialogWith(world, fig.id) && this.freeKind(world, fig, goal, agent, true)) {
      // spoken to: its own life ends and its place is free, but it stays where it is while the dialog lasts (not
      // walking off home in the middle of the talk), facing the player
      if (this.plans.has(fig.id)) this.release(world, fig.id, "dialog");
      this.held.add(fig.id);
      // still walking (its plan's walk, or the director's walk home): stay = stop at the next free tile
      // (systems/agents.js apply, stepping aside from a held tile); standing: stand and face the player
      const walking = !!fig.leg;
      const face = walking ? fig.dir || null : this.playerFace(world, fig) || fig.dir || null;
      return Object.assign({}, goal, { state: agent ? "rest" : "home", stay: walking, at: null, map: null, kind: null,
        place: null, spot: null, face, anim: "idle", bubble: goal.bubble, target: null });
    }
    if (this.held.has(fig.id)) this.held.delete(fig.id);
    const kind = this.freeKind(world, fig, goal, agent);
    if (!kind) {
      if (this.plans.has(fig.id)) this.release(world, fig.id, "busy");
      this.cheers.delete(fig.id);
      return null;
    }
    const state = kind === "home" ? "home" : "rest";
    const plan = this.plans.get(fig.id);
    let shown = null;
    if (plan && plan.target) shown = this.goalFor(world, fig, goal, plan.target, env, state, false, plan);   // null: released
    const base = shown || goal;
    const c = this.cheers.get(fig.id);
    if (c != null) {
      if (now < c && base.state !== "walking" && !base.stay && !fig.leg) return Object.assign({}, base, { anim: "cheer" });
      if (now >= c) this.cheers.delete(fig.id);
    }
    if (shown) return shown;
    // no plan (or "home"): standing at the director's place, it looks at a player who comes close
    const face = !fig.leg && base.state !== "walking" && !base.stay ? this.playerFace(world, fig) : null;
    return face ? Object.assign({}, goal, { face }) : null;
  },

  /** The goal for a target { at, map, anim, face, bubble }: walking there, then standing with its slot. */
  goalFor(world, fig, goal, t, env, state, keepBubble, plan) {
    const key = spotKey(t.at, t.map);
    const holder = env.taken && typeof env.taken.get === "function" ? env.taken.get(key) : undefined;
    if (holder !== undefined && holder !== null && holder !== fig.id && plan) {
      // the director gave this tile to another figure meanwhile: choose anew
      const nt = this.retarget(world, fig, plan, env.taken);
      if (!nt) {
        this.release(world, fig.id, "conflict");
        return null;
      }
      t = nt;
    }
    const arrived = !fig.leg && !fig.hop && fig.mapId === t.map && sameTile(fig.tile, t.at);
    const target = { at: [t.at[0], t.at[1]], map: t.map, intent: "life", anim: t.anim || "idle", place: t.place ?? null,
      spot: t.spot ?? null };
    const common = { stay: false, at: [t.at[0], t.at[1]], map: t.map, kind: null, place: t.place ?? null,
      spot: t.spot ?? null, target };
    if (arrived) {
      const talking = plan && plan.act === "visit" && plan.phase === "talk";
      const face = (t.anim !== "sleep" && !talking ? this.playerFace(world, fig) : null) || t.face || null;
      return Object.assign({}, goal, common, { state, anim: t.anim || "idle", face,
        bubble: keepBubble ? goal.bubble : t.bubble ?? null, speed: goal.speed || 3 });
    }
    const speed = plan && plan.act === "stroll" ? STROLL_SPEED : goal.speed || 3;
    return Object.assign({}, goal, common, { state: "walking", anim: "walk", face: t.face || null,
      bubble: keepBubble ? goal.bubble : null, speed });
  },

  playerFace(world, fig) {
    const pl = world.player;
    if (!pl || !isTile(fig.tile) || pl.mapId !== fig.mapId) return null;
    const pt = this.player && this.player.map === pl.mapId ? this.player.tile : pl.tile;
    if (!isTile(pt)) return null;
    const d = Math.hypot(pt[0] - fig.tile[0], pt[1] - fig.tile[1]);
    if (!(d > 0 && d < NEAR_TILES)) return null;
    return faceTo(fig.tile, pt);
  },

  // ---- maps and reservations -------------------------------------------------------------------------------------
  projectMaps(world) {
    const A = this.ctx.assets;
    if (!A || !A.manifest || !world.themeId) return [];
    const raw = (A.manifest.themes && A.manifest.themes[world.themeId]) || {};
    const maps = raw.maps || {};
    const wf = world.worldFile || {};
    const key = world.projectKey;
    const p = key != null && wf.projects ? wf.projects[key] : null;
    let main = null;
    if (p && !p.auto && p.map && maps[p.map]) main = p.map;
    else if (raw.map_template && maps[raw.map_template]) main = raw.map_template;
    else main = Object.keys(maps)[0] || null;
    if (!main) return [];
    const ids = [main].concat(A.mapIds().filter((id) => id.indexOf(main + "/") === 0).sort());
    return ids.map((id) => mapOf(world, A, id)).filter(Boolean);
  },

  /** Set of map-qualified keys no new target of `fig` may take. */
  takenFor(world, fig, maps, extra) {
    const out = new Set();
    const add = (at, map) => { if (isTile(at) && map != null) out.add(spotKey(at, map)); };
    for (const f of world.figures.values()) {
      if (f === fig) continue;
      if (isTile(f.tile) && !f.leg) add(f.tile, f.mapId);
      try {
        add(standTile(world, f), f.mapId);
      } catch {}
      const t = f.goal && f.goal.target;
      if (f.castFig && t && isTile(t.at)) add(t.at, t.map != null ? t.map : f.mapId);
    }
    for (const [id, p] of this.plans) if (id !== (fig && fig.id) && p.target) add(p.target.at, p.target.map);
    for (const [id, g] of this.gate) if (id !== (fig && fig.id)) add(g.target.at, g.target.map);
    if (this.messenger && this.messenger.at) add(this.messenger.at, this.messenger.map);
    const pl = world.player;
    if (pl && isTile(pl.tile)) add(pl.tile, pl.mapId);
    for (const m of maps) for (const p of m.portals || []) if (p && isTile(p.at)) add(p.at, m.id);
    if (extra && typeof extra.forEach === "function") {
      extra.forEach((v, k) => { if (v !== (fig && fig.id)) out.add(k); });
    }
    return out;
  },

  view(set, mapId) {
    return { has: (k) => set.has(mapId + ":" + k) };
  },

  /** The keys of one map out of a set of map-qualified keys, as a Set of plain "x,y" (teleport.js besideTile copies
   *  it with new Set(...), so it must be iterable, not a has() view). */
  keysOn(set, mapId) {
    const pre = mapId + ":";
    const out = new Set();
    for (const k of set) if (k.indexOf(pre) === 0) out.add(k.slice(pre.length));
    return out;
  },

  strollPoints(maps, fig) {
    const own = maps.find((m) => m.id === fig.mapId);
    for (const m of [own, maps[0]]) {
      const pts = m && m.points && Array.isArray(m.points.stroll) ? m.points.stroll.filter(isTile) : [];
      if (pts.length) return pts.map((p) => ({ at: [p[0], p[1]], map: m.id }));
    }
    return [];
  },

  roundCands(maps) {
    const main = maps[0];
    if (!main) return [];
    const out = [];
    for (const p of main.places || []) {
      const s = p && Array.isArray(p.spots) ? p.spots.find((x) => x && isTile(x.at)) : null;
      const at = isTile(p && p.sign) ? p.sign : s ? s.at : null;
      if (at) out.push({ at: [at[0], at[1]], map: main.id });
    }
    for (const pt of (main.points && main.points.stroll) || []) if (isTile(pt)) out.push({ at: [pt[0], pt[1]], map: main.id });
    return out;
  },

  freeNear(maps, mapId, at, taken, r) {
    const m = maps.find((x) => x.id === mapId);
    if (!m || !m.grid) return null;
    return nearestFree(m.grid, at, this.view(taken, mapId), r || 6);
  },

  // ---- plans ------------------------------------------------------------------------------------------------------
  memOf(id) {
    let m = this.mem.get(id);
    if (!m) {
      m = { k: 0, last: [], lastAt: null, next: null, force: null, partner: null };
      this.mem.set(id, m);
    }
    return m;
  },

  setPlan(world, fig, plan, v) {
    const old = this.plans.get(fig.id);
    this.plans.set(fig.id, plan);
    fig.life = { act: plan.act, until: Math.round(plan.until != null ? plan.until : v), phase: plan.phase || null };
    const h = this.history.get(fig.id) || [];
    push(h, plan.act, HISTORY);
    this.history.set(fig.id, h);
    this.ctx.emit("life.act", { fig: fig.id, act: plan.act, from: old ? old.act : null });
    world.dirty = true;
  },

  release(world, id, why) {
    const p = this.plans.get(id);
    if (!p) return;
    this.plans.delete(id);
    const fig = world.figures.get(id);
    if (fig) fig.life = null;
    this.note(world, "release", { fig: id, act: p.act, why });
    if (p.act === "visit" && p.partner && p.phase !== "done") {   // after the talk each goes its own way
      const q = this.plans.get(p.partner);
      if (q && q.act === "visit" && q.partner === id) this.release(world, p.partner, "partner");
    }
    world.dirty = true;
  },

  clearAll(world, why) {
    for (const id of [...this.plans.keys()]) this.release(world, id, why);
    for (const id of this.gate.keys()) {
      const f = world.figures.get(id);
      if (f && f.life && f.life.act === "gate") f.life = null;
    }
    this.gate.clear();
    this.cheers.clear();
    this.greet = null;
    world.dirty = true;
  },

  /** A new target for the plan's act (the old one was taken): null when there is none. */
  retarget(world, fig, plan, extra) {
    const maps = this.projectMaps(world);
    if (!maps.length || plan.act === "visit") return null;
    const taken = this.takenFor(world, fig, maps, extra);
    const t = this.targetFor(world, fig, plan.act, maps, taken, plan);
    if (!t) return null;
    plan.target = t;
    return t;
  },

  targetFor(world, fig, act, maps, taken, plan) {
    if (act === "sit" || act === "sleep") {
      const s = pickSpot(maps, act === "sit" ? "campfire" : "bed", { has: (k) => taken.has(k) }, fig);
      if (!s || !isTile(s.at)) return null;
      const map = s.map != null ? s.map : maps[0].id;
      if (taken.has(spotKey(s.at, map))) return null;
      return { at: s.at, map, anim: act === "sit" ? s.anim || "sit" : "sleep", face: s.face || null,
        bubble: act === "sleep" ? "z" : null, place: s.place, spot: s.spot, kind: s.kind };
    }
    if (act === "stroll") {
      const pts = this.strollPoints(maps, fig);
      const p = pts.length ? pts[(plan && plan.point != null ? plan.point : 0) % pts.length] : null;
      const at = p ? this.freeNear(maps, p.map, p.at, taken, 6) : null;
      if (!at) return null;
      const dirs = ["down", "left", "right", "up"];
      return { at, map: p.map, anim: "idle", face: dirs[(at[0] + at[1]) % 4], bubble: null };
    }
    if (act === "round") {
      const s = plan && plan.stops ? plan.stops[plan.stopIdx || 0] : null;
      const at = s ? this.freeNear(maps, s.map, s.at, taken, 6) : null;
      if (!at) return null;
      return { at, map: s.map, anim: "idle", face: sameTile(at, s.at) ? null : faceTo(at, s.at), bubble: null };
    }
    return null;
  },

  /** One decision of a free figure (pure/life.js nextIdle) and its plan. */
  decide(world, fig, maps, v, phase, free) {
    const m = this.memOf(fig.id);
    const leader = world.theme && world.theme.leader;
    const cands = this.roundCands(maps);
    const forcePartner = m.partner;
    const r = nextIdle({ id: fig.id, k: m.k, last: m.last, lastAt: m.lastAt, leader: !!leader && fig.id === leader },
      { now: v, phase, seed: this.seed, free: forcePartner ? [forcePartner] : free.map((f) => f.id),
        stroll: this.strollPoints(maps, fig).length, stops: cands.length, force: m.force });
    m.k = r.k;
    push(m.last, r.act, 6);
    m.lastAt = v;
    m.next = r.next;
    m.force = null;
    m.partner = null;
    this.decisions++;
    this.start(world, fig, r, maps, v, cands);
  },

  start(world, fig, r, maps, v, cands) {
    const old = this.plans.get(fig.id);
    if (old && old.act === "visit") this.release(world, fig.id, "next");
    const taken = this.takenFor(world, fig, maps);
    const m = this.memOf(fig.id);
    if (r.act === "visit") {
      const host = world.figures.get(r.partner);
      const hostAt = host ? standTile(world, host) : null;
      const map = host ? maps.find((x) => x.id === host.mapId) : null;
      const from = fig.mapId === (host && host.mapId) ? fig.tile : null;
      const at = map && isTile(hostAt) ? besideTile(map, hostAt, from, this.keysOn(taken, map.id)) : null;
      if (host && at) {
        const hm = this.memOf(host.id);
        this.setPlan(world, fig, { act: "visit", role: "guest", partner: host.id, phase: "go", deadline: Date.now() + GO_MAX_MS,
          ms: r.ms, until: v + GO_MAX_MS, target: { at, map: map.id, anim: "idle", face: faceTo(at, hostAt), bubble: null } }, v);
        this.setPlan(world, host, { act: "visit", role: "host", partner: fig.id, phase: "wait", until: v + GO_MAX_MS,
          target: { at: hostAt, map: map.id, anim: "idle", face: faceTo(hostAt, at), bubble: null } }, v);
        hm.next = Math.max(hm.next || 0, v);
        return;
      }
      r = Object.assign({}, r, { act: "home" });
    }
    if (r.act === "round") {
      const stops = (r.stops || []).map((i) => cands[i]).filter(Boolean);
      const plan = { act: "round", stops, stopIdx: 0, stopUntil: null, ms: r.ms, until: m.next };
      const t = stops.length ? this.targetFor(world, fig, "round", maps, taken, plan) : null;
      if (t) {
        plan.target = t;
        this.setPlan(world, fig, plan, v);
        return;
      }
      r = Object.assign({}, r, { act: "home" });
    }
    if (r.act === "sit" || r.act === "sleep" || r.act === "stroll") {
      const plan = { act: r.act, point: r.point, until: m.next };
      const t = this.targetFor(world, fig, r.act, maps, taken, plan);
      if (t) {
        plan.target = t;
        this.setPlan(world, fig, plan, v);
        return;
      }
    }
    this.setPlan(world, fig, { act: "home", target: null, until: m.next }, v);   // the director: home
  },

  // ---- logic tick -------------------------------------------------------------------------------------------------
  tick(world, now) {
    this.ensureHook(world);
    this.messengerTick(world, now);
    this.awayTick(world, now);
    if (this.greet && now >= this.greet.until) {
      this.greet = null;
      world.dirty = true;
    }
    if (!this.on(world)) {
      if (this.plans.size || this.gate.size || this.cheers.size || this.greet) this.clearAll(world, "off");
      return;
    }
    const maps = this.projectMaps(world);
    if (!maps.length) return;
    const v = this.virt(now);
    const phase = this.phase(world, now);
    const figs = [...world.figures.values()].filter((f) => f.castFig).sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
    const free = [];
    for (const fig of figs) {
      const kind = this.gate.has(fig.id) ? null : this.freeKind(world, fig, fig.goal, agentOf(world, fig));
      if (kind) free.push(fig);
      else if (this.plans.has(fig.id)) this.release(world, fig.id, this.gate.has(fig.id) ? "gate" : "busy");
    }
    const freeIds = new Set(free.map((f) => f.id));
    for (const id of [...this.plans.keys()]) if (!freeIds.has(id)) this.release(world, id, "gone");
    for (const fig of free) this.progress(world, fig, v);
    for (const fig of free) {
      const m = this.memOf(fig.id);
      if (m.next == null) m.next = decideAt({ id: fig.id, lastAt: m.lastAt }, { now: v, seed: this.seed });
      const p = this.plans.get(fig.id);
      if (fig.leg || fig.hop) continue;
      if (p && (p.act === "visit" && p.phase !== "done" || p.act === "round" && p.stopIdx < p.stops.length)) continue;
      if (v < m.next || (m.lastAt != null && v < m.lastAt + 8000)) continue;
      const avail = free.filter((o) => o !== fig && !o.leg && o.mapId === fig.mapId && this.visitable(o));
      try {
        this.decide(world, fig, maps, v, phase, avail);
      } catch (e) {
        // one failed decision: recorded, the figure stays without a plan until its next turn; never counted against the
        // system (three engine errors would switch it off while the hook still shows the last plans)
        if (this.plans.has(fig.id)) this.release(world, fig.id, "error");
        this.fault(world, e, "decide");
      }
    }
    // turning to the player at once (the next sync keeps it through the override)
    for (const fig of free) this.turn(world, fig);
  },

  visitable(fig) {
    const p = this.plans.get(fig.id);
    if (this.cheers.has(fig.id)) return false;
    if (!p) return true;
    if (p.act === "sleep" || p.act === "visit" || p.act === "round") return false;
    return !p.target || sameTile(fig.tile, p.target.at);
  },

  /** Visits and rounds move on; a target that cannot be reached ends the plan. */
  progress(world, fig, v) {
    const p = this.plans.get(fig.id);
    if (!p) return;
    if (p.target && fig.walkFail && fig.walkFail.key === spotKey(p.target.at, p.target.map)) {
      this.release(world, fig.id, "no_way");
      return;
    }
    const arrived = p.target && !fig.leg && !fig.hop && fig.mapId === p.target.map && sameTile(fig.tile, p.target.at);
    if (p.act === "visit" && p.role === "guest") {
      const q = this.plans.get(p.partner);
      const host = world.figures.get(p.partner);
      if (!q || !host || q.partner !== fig.id) return this.release(world, fig.id, "host_gone");
      if (p.phase === "go") {
        if (Date.now() > p.deadline) return this.release(world, fig.id, "too_far");
        if (arrived) {
          const hostAt = standTile(world, host);
          p.phase = q.phase = "talk";
          p.until = q.until = v + p.ms;
          p.target = Object.assign({}, p.target, { anim: "talk", bubble: "…", face: faceTo(fig.tile, hostAt) });
          q.target = Object.assign({}, q.target, { at: hostAt, anim: "talk", bubble: "…", face: faceTo(hostAt, fig.tile) });
          fig.life = { act: "visit", until: Math.round(p.until), phase: "talk" };
          host.life = { act: "visit", until: Math.round(q.until), phase: "talk" };
          this.note(world, "talk", { fig: fig.id, with: host.id });
          world.dirty = true;
        }
      } else if (p.phase === "talk" && v >= p.until) {
        for (const [f, x] of [[fig, p], [host, q]]) {
          x.phase = "done";
          x.target = Object.assign({}, x.target, { at: standTile(world, f), map: f.mapId, anim: "idle", bubble: null });
          const m = this.memOf(f.id);
          m.next = Math.max(m.next || 0, (m.lastAt || 0) + 8000);
          x.until = m.next;
          f.life = { act: "visit", until: Math.round(x.until), phase: "done" };
        }
        world.dirty = true;
      }
    } else if (p.act === "visit" && p.role === "host") {
      const q = this.plans.get(p.partner);
      if (!q || q.partner !== fig.id) this.release(world, fig.id, "guest_gone");
    } else if (p.act === "round" && arrived && p.stopIdx < p.stops.length) {
      if (p.stopUntil == null) p.stopUntil = v + p.ms;
      else if (v >= p.stopUntil) {
        p.stopIdx++;
        p.stopUntil = null;
        const maps = this.projectMaps(world);
        const t = p.stopIdx < p.stops.length ? this.targetFor(world, fig, "round", maps, this.takenFor(world, fig, maps), p) : null;
        if (t) p.target = t;
        else p.stopIdx = p.stops.length;
        fig.life = { act: "round", until: Math.round(p.until), phase: `stop ${Math.min(p.stopIdx + 1, p.stops.length)}` };
        world.dirty = true;
      }
    }
  },

  turn(world, fig) {
    if (fig.leg || fig.hop) return;
    const p = this.plans.get(fig.id);
    if (p && p.target && (p.target.anim === "sleep" || (p.act === "visit" && p.phase === "talk"))) return;
    if (p && p.target && !sameTile(fig.tile, p.target.at)) return;
    const face = this.playerFace(world, fig);
    if (face && fig.dir !== face) {
      fig.dir = face;
      world.dirty = true;
    }
  },

  // ---- cheer ------------------------------------------------------------------------------------------------------
  cheer(world, address, now) {
    if (!this.on(world)) return;
    const v = this.virt(now);
    if (v - this.cheerAt < CHEER_EVERY_MS) return;
    const done = figureOf(world, address);
    if (!done || !isTile(done.tile)) return;
    const figs = [];
    for (const f of world.figures.values()) {
      if (f === done || !f.castFig || f.leg || f.mapId !== done.mapId || !isTile(f.tile)) continue;
      if (!this.freeKind(world, f, f.goal, agentOf(world, f))) continue;
      const p = this.plans.get(f.id);
      if (p && p.target && p.target.anim === "sleep" && sameTile(f.tile, p.target.at)) continue;
      if (Math.hypot(f.tile[0] - done.tile[0], f.tile[1] - done.tile[1]) > CHEER_RADIUS) continue;
      figs.push(f.id);
    }
    if (!figs.length) return;
    this.cheerAt = v;
    this.cheerCount++;
    for (const id of figs) this.cheers.set(id, now + CHEER_MS);
    this.note(world, "cheer", { for: done.id, figs });
    this.ctx.emit("life.cheer", { for: done.id, figs });
  },

  // ---- welcome at the gate ----------------------------------------------------------------------------------------
  windowActive() {
    if (this.forcedAway) return false;
    try {
      const w = appWindow();
      return w && typeof w.active === "boolean" ? w.active : true;
    } catch {
      return true;
    }
  },

  awayTick(world, now) {
    const act = this.windowActive();
    if (!act && !this.away) this.away = { since: now, done: new Set() };
    else if (act && this.away) this.back(world, now);
  },

  back(world, now) {
    const a = this.away;
    this.away = null;
    this.forcedAway = false;
    if (!a || now - a.since < AWAY_MS || !this.on(world)) return;
    const maps = this.projectMaps(world);
    if (!maps.length) return;
    const figs = [];
    for (const addr of a.done) {
      const ag = (world.agents || []).find((x) => x.address === addr);
      if (!ag || ag.status !== "done" || ag.project !== world.projectKey) continue;
      const f = figureOf(world, addr);
      if (f && f.castFig) figs.push(f);
    }
    if (!figs.length) return;
    figs.sort((x, y) => (x.id < y.id ? -1 : 1));
    const main = maps[0];
    const gate = (main.portals || []).find((p) => p && p.kind === "gate" && isTile(p.at));
    const tor = main.spawns && (main.spawns.tor || main.spawns.default);
    const anchor = gate ? gate.at : isTile(tor) ? [tor[0], tor[1]] : null;
    if (!anchor) return;
    const face = tor && typeof tor[2] === "string" ? tor[2] : "down";
    for (const f of figs) {
      this.release(world, f.id, "gate");
      const taken = this.takenFor(world, f, maps);
      const at = this.freeNear(maps, main.id, anchor, taken, 8);
      if (!at) continue;
      this.gate.set(f.id, { address: f.agentId, target: { at, map: main.id, anim: "idle", face, bubble: null } });
      f.life = { act: "gate", until: null, phase: null };
    }
    if (!this.gate.size) return;
    this.greet = { n: this.gate.size, until: now + GREET_MS };
    this.note(world, "welcome", { n: this.gate.size, figs: [...this.gate.keys()] });
    this.ctx.emit("life.welcome", { n: this.gate.size, figs: [...this.gate.keys()] });
    world.dirty = true;
  },

  spokenTo(world, id) {
    if (!this.gate.has(id)) return;
    this.gate.delete(id);
    const f = world.figures.get(id);
    if (f) f.life = null;
    this.memOf(id).force = "sit";                 // to the fire: its next life decision
    this.note(world, "gate_end", { fig: id });
    world.dirty = true;
  },

  // ---- messenger from Herdr ---------------------------------------------------------------------------------------
  readUpdates() {
    if (this.updateStub) return this.updateStub;
    try {
      return appUpdates() || null;
    } catch {
      return null;
    }
  },

  dismissedVersion(world) {
    return this.dismissed || (world.settings && world.settings.news_seen) || null;
  },

  messengerTick(world, now) {
    if (now - this.lastPoll >= UPDATE_POLL_MS) {
      this.lastPoll = now;
      this.update = this.readUpdates();
    }
    const u = this.update;
    const ready = u && u.app && typeof u.app.ready === "string" && u.app.ready ? u.app.ready : null;
    const fig = world.figures.get(MESSENGER_ID);
    const ms = this.messenger;
    if (fig && ms && ms.project !== world.projectKey) {
      this.removeMessenger(world);
      return;
    }
    if (!ready || ready === this.dismissedVersion(world)) {
      if (fig && ms && ms.state !== "leave") this.sendAway(world);
      return;
    }
    if (!fig && (!ms || ms.state !== "gone" || ms.version !== ready)) this.spawnMessenger(world, ready);
    else if (fig && ms && (ms.state === "come" || ms.state === "wait")) this.messengerAside(world, fig, ms);
  },

  /** systems/agents.js does not know the messenger (its reservations cover its own figures): when the director sends a
   *  figure to the messenger's tile (a waiting place at the fire) or one stands there, the messenger steps to the
   *  nearest tile nobody holds (Spec 02 §6: two figures never end on one tile). */
  messengerAside(world, fig, ms) {
    if (!isTile(ms.at)) return;
    let held = false;
    for (const f of world.figures.values()) {
      if (f === fig) continue;
      const t = f.goal && f.goal.target;
      if (t && isTile(t.at) && (t.map != null ? t.map : f.mapId) === ms.map && sameTile(t.at, ms.at)) held = true;
      else if (f.mapId === ms.map && isTile(f.tile) && !f.leg && sameTile(f.tile, ms.at)) held = true;
      if (held) break;
    }
    if (!held) return;
    const maps = this.projectMaps(world);
    const main = maps.find((m) => m.id === ms.map);
    if (!main) return;
    const old = ms.at;
    ms.at = null;                                  // takenFor must not keep the old tile for the messenger
    const taken = this.takenFor(world, fig, maps);
    taken.add(spotKey(old, ms.map));
    for (const p of main.places || []) for (const s of (p && p.spots) || []) if (s && isTile(s.at)) taken.add(spotKey(s.at, main.id));
    for (const h of Object.values(main.homes || {})) if (isTile(h)) taken.add(spotKey(h, main.id));
    const at = this.freeNear(maps, main.id, old, taken, 8);
    if (!at) {
      ms.at = old;
      return;
    }
    ms.at = at;
    ms.state = "come";
    this.note(world, "messenger_aside", { from: old, to: at });
    if (!this.ctx.walkTo(fig, at, 3) || sameTile(fig.tile, at)) ms.state = "wait";
    world.dirty = true;
  },

  spawnMessenger(world, version) {
    const A = this.ctx.assets;
    const maps = this.projectMaps(world);
    if (!A || !maps.length || !world.theme) return;
    const main = maps[0];
    const charId = world.theme.messenger || world.theme.fallback_character || null;
    if (!charId || A.charIds().indexOf(charId) < 0) {
      this.messengerError = `character ${charId} missing`;
      return;
    }
    this.messengerError = null;
    const taken = this.takenFor(world, null, maps);
    // never on a spot or a home tile: those belong to the residents and the work
    for (const p of main.places || []) for (const s of (p && p.spots) || []) if (s && isTile(s.at)) taken.add(spotKey(s.at, main.id));
    for (const h of Object.values(main.homes || {})) if (isTile(h)) taken.add(spotKey(h, main.id));
    const sp = (main.spawns && (main.spawns.tor || main.spawns.default)) || [0, 0];
    const home = this.freeNear(maps, main.id, [sp[0], sp[1]], taken, 10);
    if (!home) return;
    taken.add(spotKey(home, main.id));
    const fire = (main.places || []).find((p) => p && p.kind === "campfire");
    const fs = fire && Array.isArray(fire.spots) ? fire.spots.find((s) => s && isTile(s.at)) : null;
    const def = main.spawns && main.spawns.default;
    const anchor = fs ? fs.at : isTile(fire && fire.sign) ? fire.sign : isTile(def) ? [def[0], def[1]] : home;
    const at = this.freeNear(maps, main.id, anchor, taken, 6) || home;
    const fig = makeFigure(world, { id: MESSENGER_ID, charId, mapId: main.id, tile: home, dir: sp[2] || "down", speed: 3 });
    fig.messenger = true;
    fig.name = this.ctx.strings.life.messengerName;
    fig.walkAnim = "walk";
    fig.restAnim = "idle";
    addFigure(world, fig);
    this.messenger = { version, state: "come", at, map: main.id, home, project: world.projectKey, anchor };
    if (!this.ctx.walkTo(fig, at, 3)) this.messenger.state = "wait";
    this.note(world, "messenger", { state: this.messenger.state, version });
    this.ctx.emit("life.messenger", { state: this.messenger.state, version });
  },

  sendAway(world) {
    const fig = world.figures.get(MESSENGER_ID);
    const ms = this.messenger;
    if (!fig || !ms) return;
    ms.state = "leave";
    ms.at = null;
    this.ctx.emit("life.messenger", { state: "leave", version: ms.version });
    if (!this.ctx.walkTo(fig, ms.home, 3) || sameTile(fig.tile, ms.home)) this.removeMessenger(world);
  },

  removeMessenger(world) {
    removeFigure(world, MESSENGER_ID);
    if (this.messenger) {
      this.messenger.state = "gone";
      this.messenger.at = null;
      this.ctx.emit("life.messenger", { state: "gone", version: this.messenger.version });
    }
    if (world.panel && world.panel.id === "news") this.ctx.closePanel();
    world.dirty = true;
  },

  newsInfo(world) {
    const u = this.update || {};
    const version = (u.app && u.app.ready) || (this.messenger && this.messenger.version) || null;
    const notes = Array.isArray(u.notes) ? u.notes : [];
    const mine = notes.filter((n) => n && n.version === version);
    const heads = [];
    for (const n of mine.length ? mine : notes) {
      for (const it of (n && n.items) || []) if (it && typeof it.headline === "string" && it.headline) heads.push(it.headline);
    }
    return { version, headlines: heads.slice(0, 8), applied: this.updateApplied };
  },

  applyUpdate(world) {
    let r;
    if (this.updateStub || (world.herdr && world.herdr.fake)) {
      this.updateApplied++;
      r = { ok: true, ran: false, stub: true };
    } else {
      try {
        appRun("app.update");
        r = { ok: true, ran: true, stub: false };
      } catch (e) {
        r = { ok: false, ran: false, stub: false, error: String(e && e.message ? e.message : e) };
      }
    }
    this.note(world, "update", r);
    this.ctx.emit("life.update", { ok: r.ok, stub: r.stub });
    return r;
  },

  dismissNews(world) {
    const v = this.newsInfo(world).version;
    if (!v) return;
    this.dismissed = v;
    world.settings.news_seen = v;
    const store = this.ctx.store;
    if (store) {
      const base = Object.assign({}, (store.data && store.data["client.json"]) || {}, { news_seen: v });
      store.data["client.json"] = base;
      store.save("client.json", base).catch((e) => {
        world.errors.push({ t: Date.now(), where: "client.json", msg: String(e && e.message ? e.message : e) });
      });
    }
    this.sendAway(world);
  },

  // ---- events -----------------------------------------------------------------------------------------------------
  onEvent(evt, world) {
    const now = Date.now();
    const d = evt.data || {};
    if (evt.type === "agent.status") {
      if (d.to === "done") {
        if (this.away) this.away.done.add(d.agent);
        this.cheer(world, d.agent, now);
      }
    } else if (evt.type === "player.interact") {
      const t = d.target;
      if (!t || t.kind !== "figure") return;
      if (String(t.id) === MESSENGER_ID) {
        if (!world.panel) this.ctx.openPanel("news");
        return;
      }
      this.spokenTo(world, String(t.id));
    } else if (evt.type === "ui.open" && d.panel === "dialog" && d.args != null) {
      this.spokenTo(world, String(d.args));
    } else if (evt.type === "player.moved") {
      this.player = { tile: d.tile, map: d.map };
      if (!this.on(world)) return;
      for (const f of world.figures.values()) {
        if (f.castFig && !this.gate.has(f.id) && this.freeKind(world, f, f.goal, agentOf(world, f))) this.turn(world, f);
      }
    } else if (evt.type === "figure.arrived" && d.id === MESSENGER_ID) {
      const ms = this.messenger;
      const fig = world.figures.get(MESSENGER_ID);
      if (!ms || !fig) return;
      if (ms.state === "leave") this.removeMessenger(world);
      else if (ms.state === "come") {
        ms.state = "wait";
        if (ms.anchor && !sameTile(fig.tile, ms.anchor)) fig.dir = faceTo(fig.tile, ms.anchor);
        this.ctx.emit("life.messenger", { state: "wait", version: ms.version });
        world.dirty = true;
      }
    } else if (evt.type === "project.changed" || evt.type === "theme.changed" ||
               (evt.type === "project.updated" && d.key === world.projectKey)) {
      this.clearAll(world, evt.type);
      this.mem.clear();
      if (world.figures.get(MESSENGER_ID)) this.removeMessenger(world);
      this.messenger = null;
    } else if (evt.type === "settings.changed") {
      if (d.key === "life" && d.value === false) this.clearAll(world, "off");
      else if (d.key === "lang") {
        const fig = world.figures.get(MESSENGER_ID);
        if (fig) {
          fig.name = this.ctx.strings.life.messengerName;
          world.dirty = true;
        }
      }
    }
  },

  // ---- drawing: the greeting at the top ---------------------------------------------------------------------------
  layers(world, r) {
    const g = this.greet;
    if (!g || r.now >= g.until || world.panel) return null;
    const s = r.skin, a = r.u.a, S = r.strings;
    const el = div().id("life-welcome").absolute().left(0).right(0).top(a(s.fontPx * 6)).flex().justify_center()
      .child(s.plate(v_flex().max_w(a(360)).child(div().text_color(s.colors.ok).child(S.life.welcome(g.n)))));
    return { overWorld: [], hud: [el] };
  },

  // ---- debug commands ---------------------------------------------------------------------------------------------
  commands: {
    "debug:life"(arg, world) {
      const parts = String(arg || "").split(":");
      const verb = parts[0];
      const now = Date.now();
      if (verb === "fast") {
        const k = Number(parts[1]);
        if (!(k > 0 && k <= 100)) throw new Error(`debug:life:fast needs 0 < k <= 100: ${parts[1]}`);
        this.rebase(now);
        this.clk.factor = k;
      } else if (verb === "time") {
        if (parts[1] === "real") {
          this.clk = { real0: now, virt0: now, factor: this.clk.factor, fixed: false };
        } else {
          const h = Number(parts[1]), mi = Number(parts[2]);
          if (!Number.isInteger(h) || !Number.isInteger(mi) || h < 0 || h > 23 || mi < 0 || mi > 59) {
            throw new Error(`debug:life:time needs HH:MM or real: ${parts.slice(1).join(":")}`);
          }
          const d = new Date(now);
          d.setHours(h, mi, 0, 0);
          const shift = d.getTime() - this.virt(now);
          this.clk = { real0: now, virt0: d.getTime(), factor: this.clk.factor, fixed: true };
          for (const m of this.mem.values()) {          // pending decisions move with the clock
            if (m.next != null) m.next += shift;
            if (m.lastAt != null) m.lastAt += shift;
          }
          for (const p of this.plans.values()) for (const k of ["until", "stopUntil"]) if (p[k] != null) p[k] += shift;
          this.cheerAt += shift;
        }
      } else if (verb === "seed") {
        const n = Number(parts[1]);
        if (!Number.isFinite(n)) throw new Error(`debug:life:seed needs a number: ${parts[1]}`);
        this.seed = n;
        this.mem.clear();
      } else if (verb === "do") {
        const fig = world.figures.get(decodeURIComponent(parts[1] || ""));
        if (!fig) throw new Error(`debug:life:do: unknown figure ${parts[1]}`);
        const act = parts[2];
        const maps = this.projectMaps(world);
        if (!this.freeKind(world, fig, fig.goal, agentOf(world, fig))) throw new Error(`debug:life:do: ${fig.id} is not free`);
        const m = this.memOf(fig.id);
        m.force = act || null;
        m.partner = act === "visit" && parts[3] ? decodeURIComponent(parts[3]) : null;
        m.lastAt = null;
        if (this.plans.has(fig.id)) this.release(world, fig.id, "debug");
        if (m.partner && this.plans.has(m.partner)) this.release(world, m.partner, "debug");
        this.decide(world, fig, maps, this.virt(now), this.phase(world, now), []);
      } else if (verb === "away") {
        const min = Number(parts[1]);
        if (!(min >= 0)) throw new Error(`debug:life:away needs minutes: ${parts[1]}`);
        this.forcedAway = true;
        this.away = { since: now - min * 60000, done: this.away ? this.away.done : new Set() };
      } else if (verb === "back") {
        this.back(world, now);
      } else if (verb === "update") {
        const raw = decodeURIComponent(parts.slice(1).join(":"));
        this.updateStub = raw === "off" || raw === "" ? null : JSON.parse(raw);
        this.lastPoll = -Infinity;
        this.messengerTick(world, now);
      } else {
        throw new Error(`debug:life: unknown ${verb}`);
      }
      world.dirty = true;
    },
  },

  dump(world) {
    const now = Date.now();
    const v = this.virt(now);
    const figures = {};
    for (const [id, p] of this.plans) {
      figures[id] = { act: p.act, phase: p.phase || null, until: p.until != null ? Math.round(p.until) : null,
        partner: p.partner || null, role: p.role || null, at: p.target ? p.target.at : null,
        map: p.target ? p.target.map : null, anim: p.target ? p.target.anim : null, kind: p.target ? p.target.kind || null : null,
        stop: p.act === "round" ? p.stopIdx : null };
    }
    const mem = {};
    for (const [id, m] of this.mem) mem[id] = { k: m.k, next: m.next != null ? Math.round(m.next) : null, last: m.last.slice() };
    const ms = this.messenger;
    return {
      on: this.on(world), hooked: world.goalOverride === this.hook, clock: Math.round(v), time: hhmm(v),
      factor: this.clk.factor, fixed: this.clk.fixed, phase: this.phase(world, now), seed: this.seed,
      decisions: this.decisions, figures, mem, history: Object.fromEntries([...this.history].map(([k, h]) => [k, h.slice()])),
      cheers: { count: this.cheerCount, at: Number.isFinite(this.cheerAt) ? Math.round(this.cheerAt) : null,
        now: [...this.cheers.keys()] },
      away: this.away ? { since: this.away.since, done: [...this.away.done] } : null, forced_away: this.forcedAway,
      gate: Object.fromEntries([...this.gate].map(([k, g]) => [k, g.target.at])),
      greet: this.greet ? { n: this.greet.n, text: this.ctx.strings.life.welcome(this.greet.n), until: this.greet.until } : null,
      messenger: ms ? { version: ms.version, state: ms.state, at: ms.at, home: ms.home } : null,
      messenger_error: this.messengerError,
      update: { ready: this.update && this.update.app ? this.update.app.ready || null : null, stub: !!this.updateStub,
        applied: this.updateApplied, dismissed: this.dismissedVersion(world) },
      log: this.log.slice(-20), last_error: this.lastError,
    };
  },
};

export default life;
