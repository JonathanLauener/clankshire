// presence.js - the system "presence" (F1, Spec 05 §4, §5): the other players of the shared world. Herdr shares spaces,
// tabs, terminals, states and labels by itself; positions, "who talks to whom", "who answered first", world.json and
// the statistics go through the relay (relay/clankshire_relay.py) over host/net.js (main.js makes it: world.net).
//
// Connection: wanted while client.json has "shared_core", the current project is in realm "shared" (world.projectKey
// "shared:<space>", pure/ids.js) and client.json "relay" names { host (default 127.0.0.1), port, secret }; the hello
// carries client.json "name" (else the character's name), the player's character and a fixed device id "cid"
// (client.json "cid", else sha256 of /etc/machine-id and the app home, so two windows of one computer differ). A local
// project, shared_core null or no relay config: no connection, no other players (Spec 05 §6).
// Sending (only while connected; the world never waits for the relay):
//   move  one per leg of the own figure ({ from: where it is now, to, dur: the rest of the leg, dir }), seen in the
//         logic tick and in every render (layers()), so a leg goes out with the render that starts drawing it
//   at    when a leg ends (standing), after a teleport, a door, a map or project change, after the welcome and every
//         AT_MS while standing
//   talk  the agent whose dialog view or terminal is open here (address without machine prefix), null when none
// Receiving: world.players = { <id>: { id, name, char, project, map, pos, dir, talk, away, leg } }. Names and texts from
// the network are foreign content: cut to NAME_MAX, control characters removed, only shown. A player on the shown map
// of the current project is a figure "peer-<id>" in world.figures (drawn in the depth layer with its tag like every
// figure; test: true, remote: true: E does not open a dialog on it); its move becomes a leg with a native transition
// (fig.leg, ended by a job of the scheduler), at puts it there. Away players stand where they were, dimmed, with
// "away" on the tag (ui/tag.js); leave removes them. A session that ends (relay gone) empties world.players: every
// other player disappears; the next welcome brings them back (Spec 05 §4).
// "X is on it" (ui/tag.js talkersOf, ui/notices.js, the terminal bar through shared("clankshire.presence")): only for
// agents of the shared realm (a laptop's local "t3" is not the shared core's "burg/t3"); talk goes out only for them.
// Name or character changed while connected (client.json "name", a theme switch): {"t":"me",name,char} instead of a
// new login (the connection key is host, port, secret and cid only).
// Double answers (Spec 05 §5): world.actions.answerKeys is wrapped once. Before every quick answer the guard asks
// afresh (real source: hc get <t> --json and hc read; fake source: the scenario's state and turn) and decides with
// pure/presence.js guardDecision: the agent must be blocked (false: reason "answered", "already answered"; unknown:
// reason "unknown") and show the prompt this player saw (same turn and dialog hash, samePrompt; else "new_prompt").
// "Seen" is recorded when the dialog view opens and when the agent becomes blocked (or is blocked when it appears);
// a prompt that replaces another while this agent's dialog view is open on it takes no key for SEEN_SETTLE_MS
// (reason "new_prompt": a key meant for the old prompt, F0 2b; notices have their own FRESH_MS). While connected
// and the agent is in a shared project the relay decides who is first ({"t":"answer","prompt":"<turn>-<hash>"} ->
// answer.ok / answer.taken: reason "answered"); no answer within ANSWER_WAIT_MS: reason "relay_silent" (Spec 05 §5:
// the key goes out only on answer.ok). Without a session (relay gone, local project) the guard alone decides.
// Shared storage: with the welcome store.useRemote() (host/store.js) and store.applyRemote(world); "world" messages
// replace the shared projects of world.json (store.updateWorld; world.worldFile follows, systems/projects.js).
// Debug commands (tests): debug:presence:project:<key>:<json> (URL-encoded; world.json projects.<key> = json through
//   store.updateWorld), debug:presence:stats:<range> (store.stats -> dump stats), debug:presence:remember:<terminal>.
// Dump (systems.presence): connected, want, id, cid, players, figures, talk, world_v, seen, answers (guard results),
//   sent, received, stats, errors.
import { appHome, readTextFile, setShared, shared } from "herdr";
import { makeFigure, addFigure, removeFigure, setAnim, posOf, mapTile } from "../state.js";
import { tileAt } from "../pure/motion.js";
import { stripMachine } from "../pure/ids.js";
import { sha256, hex } from "../pure/hmac.js";
import { promptHash, blockedOf, turnOf, guardDecision, answerKey, samePrompt } from "../pure/presence.js";

export const AT_MS = 5000;
export const ANSWER_WAIT_MS = 2000;
export const SEEN_SETTLE_MS = 1500;
export const NAME_MAX = 32;
const FIG = "peer-";
const KEEP = 20;
const CID_RE = /^[A-Za-z0-9_.-]{1,64}$/;
const ID_RE = /^[A-Za-z0-9_.:/-]{1,64}$/;
const DIRS = ["up", "down", "left", "right"];

function push(list, v) {
  list.push(v);
  if (list.length > KEEP) list.shift();
}

/** A text from the network: string, no control characters, at most n characters; else null. */
export function cleanText(v, n = NAME_MAX) {
  if (typeof v !== "string") return null;
  const t = Array.from(v.replace(/[\u0000-\u001f\u007f-\u009f]/g, "")).slice(0, n).join("").trim();
  return t || null;
}

function cleanId(v) {
  return typeof v === "string" && ID_RE.test(v) ? v : null;
}

function cleanPoint(v) {
  return Array.isArray(v) && v.length === 2 && v.every((x) => typeof x === "number" && Number.isFinite(x) && Math.abs(x) < 1e6)
    ? [v[0], v[1]] : null;
}

export default {
  id: "presence",

  init(ctx) {
    this.ctx = ctx;
    const w = ctx.world;
    w.players = {};
    this.net = w.net || null;
    this.cid = null;
    this.sentLeg = undefined;
    this.sentJump = undefined;
    this.sentWhere = null;
    this.lastAt = 0;
    this.talkSent = undefined;
    this.meSent = null;
    this.seen = {};
    this.pending = [];
    this.statsWait = [];
    this.jobs = {};
    this.worldV = null;
    this.sharedKey = null;
    this.stats = null;
    this.answers = [];
    this.errors = [];
    this.counts = { sent: 0, moves: 0, received: 0, moves_in: 0, welcomes: 0, downs: 0 };
    if (this.net) this.net.on((m) => this.receive(w, m));
    this.wrapActions(w);
    this.clearShared();
    this.findCid();
  },

  // ---- configuration ---------------------------------------------------------------------------------------------
  findCid() {
    let home = "";
    try {
      home = appHome();
    } catch {}
    readTextFile("/etc/machine-id").then((id) => id, () => "").then((id) => {
      this.cid = "c" + hex(sha256(`${String(id || "").trim()}|${home}`)).slice(0, 20);
    });
  },

  config(world) {
    const s = world.settings || {};
    if (!this.net || s.shared_core == null || s.shared_core === "") return null;
    if (typeof world.projectKey !== "string" || !world.projectKey.startsWith("shared:")) return null;
    const r = s.relay;
    if (!r || typeof r !== "object") return null;
    const port = Number(r.port);
    const host = typeof r.host === "string" && r.host ? r.host : "127.0.0.1";
    if (!Number.isInteger(port) || port < 1 || port > 65535 || typeof r.secret !== "string" || r.secret.length < 16) return null;
    const cid = typeof s.cid === "string" && CID_RE.test(s.cid) ? s.cid : this.cid;
    if (!cid) return null;
    const A = this.ctx.assets, S = this.ctx.strings;
    const char = world.player && world.player.charId ? world.player.charId : null;
    let name = cleanText(s.name);
    if (!name && A && char) name = cleanText(A.character(char, world.theme).name);
    return { host, port, secret: r.secret, hello: { name: name || S.presence.player, char, cid } };
  },

  /** Name and character changed while connected: tell the others without logging in again. */
  syncMe(world) {
    if (!this.connected() || !this.net.cfg) return;
    const h = this.net.cfg.hello || {};
    const key = JSON.stringify([h.name || null, h.char || null]);
    if (this.meSent === null) this.meSent = this.net.helloKey || key;
    if (key === this.meSent) return;
    if (this.send({ t: "me", name: h.name || null, char: h.char || null })) this.meSent = key;
  },

  connected() {
    return !!(this.net && this.net.connected);
  },

  send(obj) {
    if (!this.connected()) return false;
    const ok = this.net.send(obj);
    if (ok) this.counts.sent++;
    return ok;
  },

  // ---- own figure -> relay ---------------------------------------------------------------------------------------
  where(world) {
    return `${world.projectKey}|${world.player.mapId}`;
  },

  sendAt(world, now) {
    const p = world.player;
    if (!p.mapId || !world.projectKey) return;
    const pos = posOf(p, now);
    if (this.send({ t: "at", project: world.projectKey, map: p.mapId, pos: [round2(pos[0]), round2(pos[1])], dir: p.dir })) {
      this.lastAt = now;
      this.sentWhere = this.where(world);
    }
  },

  sendMove(world, leg, now) {
    const p = world.player;
    const left = leg.t0 + Math.max(0, leg.dur) - now;
    if (left <= 0) return this.sendAt(world, now);
    const from = posOf(p, now);
    if (this.send({ t: "move", project: world.projectKey, map: p.mapId, from: [round2(from[0]), round2(from[1])],
      to: [round2(leg.to[0]), round2(leg.to[1])], dur: Math.round(left), dir: p.dir })) {
      this.counts.moves++;
      this.lastAt = now;
      this.sentWhere = this.where(world);
    }
  },

  /** A new leg, the end of one, a jump or another map/project: what goes out (only while connected). */
  observe(world, now) {
    if (this.net && this.net.cfg && !this.config(world)) {
      this.net.configure(null);           // a local project now: nothing of it goes out, the others see "away"
    }
    if (!this.connected()) {
      this.sentLeg = undefined;
      this.sentWhere = null;
      return;
    }
    const p = world.player;
    if (!p || !p.mapId) return;
    const legId = p.leg ? p.leg.id ?? p.leg : null;
    const jumpId = p.jump ? p.jump.id : null;
    const where = this.where(world);
    if (legId === this.sentLeg && jumpId === this.sentJump && where === this.sentWhere) return;
    const fresh = where !== this.sentWhere || jumpId !== this.sentJump;
    this.sentLeg = legId;
    this.sentJump = jumpId;
    if (fresh) this.sendAt(world, now);
    if (p.leg) this.sendMove(world, p.leg, now);
    else if (!fresh) this.sendAt(world, now);
  },

  /** The agent this player talks to now: an open agent terminal, else the agent of the open dialog view. */
  currentTalk(world) {
    let addr = null;
    const o = world.overlay;
    if (o && o.terminal && o.type !== "shell") addr = o.terminal;
    else if (world.panel && world.panel.id === "dialog") {
      const d = world.dialogPanel;
      addr = d && d.s && d.s.agent ? d.s.agent : null;
      if (!addr) {
        const fig = world.figures.get(String(world.panel.args));
        addr = fig && fig.agentId ? fig.agentId : null;
      }
    }
    const ag = addr == null ? null : (world.agents || []).find((a) => a.address === addr);
    if (!ag || !sharedAgent(ag)) return null;            // a local agent is nobody else's business (Spec 05 §6)
    return stripMachine(addr);
  },

  syncTalk(world) {
    if (!this.connected()) {
      this.talkSent = undefined;
      return;
    }
    const t = this.currentTalk(world);
    if (t === this.talkSent) return;
    if (this.send({ t: "talk", agent: t })) this.talkSent = t;
  },

  // ---- relay -> world --------------------------------------------------------------------------------------------
  upsert(world, m) {
    const id = cleanId(m.id);
    if (!id) return null;
    const p = world.players[id] || (world.players[id] = { id, name: id, char: null, project: null, map: null, pos: null,
      dir: "down", talk: null, away: false, leg: null });
    if ("name" in m) p.name = cleanText(m.name) || id;
    if ("char" in m) p.char = cleanId(m.char);
    if ("project" in m) p.project = cleanId(m.project);
    if ("map" in m) p.map = cleanId(m.map);
    if ("pos" in m && cleanPoint(m.pos)) p.pos = cleanPoint(m.pos);
    if ("dir" in m && DIRS.indexOf(m.dir) >= 0) p.dir = m.dir;
    if ("talk" in m) p.talk = m.talk == null ? null : cleanId(m.talk);
    if ("away" in m) p.away = !!m.away;
    return p;
  },

  receive(world, m) {
    const now = Date.now();
    this.counts.received++;
    const store = this.ctx.store;
    let visible = false;
    switch (m.t) {
      case "welcome": {
        this.counts.welcomes++;
        world.players = {};
        for (const x of Array.isArray(m.players) ? m.players : []) this.upsert(world, x);
        this.worldV = Number.isInteger(m.world_v) ? m.world_v : null;
        if (store && store.useRemote) {
          store.useRemote(this.remoteStore(world));
          if (m.world && typeof m.world === "object") store.applyRemote(m.world, m.world_v, true);
        }
        this.meSent = this.net && this.net.helloKey ? this.net.helloKey : null;
        this.sentLeg = undefined;
        this.sentWhere = null;
        this.talkSent = undefined;
        this.observe(world, now);
        this.syncTalk(world);
        visible = true;
        break;
      }
      case "_down":
        this.counts.downs++;
        this.dropAll(world);
        visible = true;
        break;
      case "join": {
        const p = this.upsert(world, Object.assign({}, m, { away: false }));
        visible = !!p;
        break;
      }
      case "away": {
        const p = world.players[m.id];
        if (p) {
          p.away = true;
          p.talk = null;
          p.leg = null;
          visible = true;
        }
        break;
      }
      case "leave":
        if (world.players[m.id]) {
          delete world.players[m.id];
          visible = true;
        }
        break;
      case "move": {
        const p = this.upsert(world, { id: m.id, project: m.project, map: m.map, dir: m.dir });
        const from = cleanPoint(m.from), to = cleanPoint(m.to);
        const dur = Number(m.dur);
        if (!p || !from || !to || !Number.isFinite(dur) || dur < 0) break;
        this.counts.moves_in++;
        p.pos = to;
        p.away = false;
        p.leg = { from, to, t0: now, dur: Math.min(dur, 60000) };
        visible = true;
        break;
      }
      case "at": {
        const p = world.players[m.id];
        const pos = cleanPoint(m.pos);
        const same = p && pos && !p.leg && p.pos && p.pos[0] === pos[0] && p.pos[1] === pos[1] && p.dir === m.dir
          && p.project === m.project && p.map === m.map && !p.away;
        if (same) break;                                   // the 5 s heartbeat of a standing player: nothing to draw
        const q = this.upsert(world, { id: m.id, project: m.project, map: m.map, pos: m.pos, dir: m.dir });
        if (q && pos) {
          q.leg = null;
          q.away = false;
          visible = true;
        }
        break;
      }
      case "talk": {
        const p = world.players[m.id];
        if (p) {
          p.talk = m.agent == null ? null : cleanId(m.agent);
          visible = true;
        }
        break;
      }
      case "me": {
        const p = world.players[m.id] ? this.upsert(world, { id: m.id, name: m.name, char: m.char }) : null;
        visible = !!p;
        break;
      }
      case "world":
        if (Number.isInteger(m.v)) this.worldV = m.v;
        if (m.world && typeof m.world === "object" && store && store.applyRemote) store.applyRemote(m.world, m.v);
        if (m.stale) push(this.errors, { t: now, what: "world.set refused (stale)", v: m.v });
        visible = true;
        break;
      case "stats": {
        const w = this.statsWait.shift();
        if (w) w.resolve({ range: m.range, stats: m.stats && typeof m.stats === "object" ? m.stats : {}, source: "relay" });
        break;
      }
      case "answer.ok":
      case "answer.taken": {
        const i = this.pending.findIndex((x) => x.agent === m.agent && x.prompt === m.prompt);
        if (i >= 0) {
          const x = this.pending.splice(i, 1)[0];
          if (x.job) x.job.cancel();
          x.resolve({ t: m.t, id: m.id || null });
        }
        break;
      }
      default:
        break;
    }
    if (visible) {
      this.syncFigures(world, now);
      this.publish(world);
      world.dirty = true;
    }
  },

  /** The relay is gone (or the project local): no other players, local storage only, waiting answers decided. */
  dropAll(world) {
    world.players = {};
    if (this.ctx.store && this.ctx.store.useRemote) this.ctx.store.useRemote(null);
    for (const x of this.pending.splice(0)) {
      if (x.job) x.job.cancel();
      x.resolve(null);
    }
    for (const x of this.statsWait.splice(0)) x.reject(new Error("relay gone"));
    this.talkSent = undefined;
    this.meSent = null;
    this.sentLeg = undefined;
    this.sentWhere = null;
  },

  remoteStore(world) {
    return {
      setWorld: (part) => this.send({ t: "world.set", v: this.worldV == null ? 0 : this.worldV, world: part }),
      stats: (range) => new Promise((resolve, reject) => {
        if (!this.send({ t: "stats.get", range })) return reject(new Error("relay gone"));
        this.statsWait.push({ resolve, reject });
      }),
    };
  },

  // ---- figures of the other players ------------------------------------------------------------------------------
  syncFigures(world, now) {
    const players = world.players || {};
    for (const f of [...world.figures.values()]) {
      if (!f.remote) continue;
      const p = players[f.peer];
      if (!p || !this.shows(world, p)) {
        this.cancelJob(f.id);
        removeFigure(world, f.id);
      }
    }
    for (const p of Object.values(players)) {
      if (!this.shows(world, p)) continue;
      const fid = FIG + p.id;
      let fig = world.figures.get(fid);
      const T = mapTile(world, world.mapId);
      if (!fig) {
        fig = makeFigure(world, { id: fid, charId: this.charOf(world, p), name: p.name, mapId: world.mapId,
          tile: tileAt(T, p.pos), dir: p.dir || "down", test: true, speed: 4.5 });
        fig.remote = true;
        fig.peer = p.id;
        fig.pos = [p.pos[0], p.pos[1]];
        fig.legSeen = null;
        addFigure(world, fig);
      }
      fig.name = p.name;
      fig.charId = this.charOf(world, p);
      fig.away = !!p.away;
      fig.dim = !!p.away;
      if (p.leg && p.leg !== fig.legSeen) {
        fig.legSeen = p.leg;
        this.startLeg(world, fig, p, now);
      } else if (!p.leg && (fig.leg || fig.pos[0] !== p.pos[0] || fig.pos[1] !== p.pos[1] || fig.dir !== p.dir)) {
        this.cancelJob(fid);
        fig.legSeen = null;
        fig.leg = null;
        fig.pos = [p.pos[0], p.pos[1]];
        fig.tile = tileAt(T, fig.pos);
        fig.dir = p.dir || fig.dir;
        setAnim(fig, "idle", now);
      }
    }
  },

  shows(world, p) {
    return !!(p && p.pos && world.map && p.project === world.projectKey && p.map === world.mapId);
  },

  charOf(world, p) {
    const A = this.ctx.assets;
    const fb = world.theme ? world.theme.fallback_character || world.theme.player_character : null;
    if (!p.char || !A) return fb;
    const ch = A.character(p.char, world.theme);
    return ch && !ch.fallback ? p.char : fb || p.char;
  },

  startLeg(world, fig, p, now) {
    const leg = p.leg;
    const T = mapTile(world, world.mapId);
    const end = leg.t0 + leg.dur;
    this.cancelJob(fig.id);
    if (end <= now) {
      fig.leg = null;
      fig.pos = [leg.to[0], leg.to[1]];
      fig.tile = tileAt(T, fig.pos);
      fig.dir = p.dir || fig.dir;
      setAnim(fig, "idle", now);
      return;
    }
    const fl = { from: [leg.from[0], leg.from[1]], to: [leg.to[0], leg.to[1]], t0: leg.t0, dur: leg.dur, tile: tileAt(T, leg.to) };
    fig.leg = fl;
    fig.dir = p.dir || fig.dir;
    setAnim(fig, "walk", now);
    this.jobs[fig.id] = this.ctx.after(end - now, (t) => {
      delete this.jobs[fig.id];
      if (world.figures.get(fig.id) !== fig || fig.leg !== fl) return;
      fig.pos = [fl.to[0], fl.to[1]];
      fig.tile = fl.tile;
      fig.leg = null;
      if (p.leg === leg) p.leg = null;
      setAnim(fig, "idle", t);
      world.dirty = true;
    });
  },

  cancelJob(fid) {
    const j = this.jobs[fid];
    if (j) j.cancel();
    delete this.jobs[fid];
  },

  /** A value left from an earlier run (shared values persist) is emptied once; an empty one is left alone (setShared
   *  redraws every mod). */
  clearShared() {
    let v = null;
    try {
      v = shared("clankshire.presence");
    } catch {}
    const empty = !v || !v.talk || !Object.keys(v.talk).length;
    this.sharedKey = empty ? "{}" : null;
    if (!empty) this.publish(this.ctx.world, true);
  },

  /** shared("clankshire.presence") for the terminal bar (ui/termbar.js): { talk: { <terminal address as this window
   *  sees it>: [names] } }, only agents of the shared realm (the relay's ids have no machine prefix). */
  publish(world, force) {
    const talk = {};
    const byId = {};
    for (const a of world.agents || []) if (a && sharedAgent(a)) byId[stripMachine(a.address)] = a.address;
    for (const p of Object.values(world.players || {})) {
      if (!p || p.away || !p.talk || !p.name || !byId[p.talk]) continue;
      const addr = byId[p.talk];
      (talk[addr] || (talk[addr] = [])).push(p.name);
    }
    for (const k of Object.keys(talk)) talk[k].sort();
    const key = JSON.stringify(talk);
    if (!force && key === this.sharedKey) return;
    this.sharedKey = key;
    try {
      setShared("clankshire.presence", { talk });
    } catch (e) {
      push(this.errors, { t: Date.now(), what: "setShared", msg: String(e) });
    }
  },

  // ---- double answers (Spec 05 §5) -------------------------------------------------------------------------------
  wrapActions(world) {
    const A = world.actions;
    if (!A || typeof A.answerKeys !== "function" || A.answerKeys.presence) return;
    const orig = A.answerKeys;
    const wrapped = async (agent, keys) => {
      let g;
      try {
        g = await this.guard(world, agent);
      } catch (e) {
        g = { ok: true, why: "guard failed: " + (e && e.message ? e.message : e) };
      }
      push(this.answers, Object.assign({ t: Date.now(), agent: agent ? agent.address : null, keys }, g));
      if (!g.ok) {
        world.dirty = true;
        return { ok: false, error: g.reason, reason: g.reason, by: g.by || null };
      }
      return orig(agent, keys);
    };
    wrapped.presence = true;
    A.answerKeys = wrapped;
  },

  /** -> { ok, reason?, by?, how, hash, turn, relay } (see the head). */
  async guard(world, agent) {
    const addr = agent && agent.address != null ? String(agent.address) : null;
    if (!addr) return { ok: true, how: "no agent" };
    const fresh = await this.look(world, addr);
    const seen = this.seen[addr] || null;
    const info = { how: fresh.how, hash: fresh.hash, turn: fresh.turn, seen: seen ? { hash: seen.hash, turn: seen.turn } : null };
    let why = guardDecision(fresh, seen);
    if (!why && seen.until && Date.now() < seen.until) why = "new_prompt";      // replaced under the player's eyes
    if (why) {
      if (why === "new_prompt" && !seen) this.remember(world, addr, true);   // looked at now: the next press may go
      return Object.assign({ ok: false, reason: why }, info);
    }
    const cur = (world.agents || []).find((a) => a.address === addr) || agent;
    const shared = typeof cur.project === "string" ? cur.project.startsWith("shared:") : String(world.projectKey || "").startsWith("shared:");
    const key = answerKey(fresh.turn, fresh.hash);
    if (shared && key && this.connected()) {
      const r = await this.ask(stripMachine(addr), key);
      if (r && r.t === "answer.taken") {
        const by = world.players && world.players[r.id] ? world.players[r.id].name : r.id;
        return Object.assign({ ok: false, reason: "answered", by, relay: "taken" }, info);
      }
      if (r && r.t === "timeout") return Object.assign({ ok: false, reason: "relay_silent", relay: "timeout" }, info);
      return Object.assign({ ok: true, relay: r ? "ok" : "gone" }, info);
    }
    return Object.assign({ ok: true, relay: null }, info);
  },

  /** A fresh look at the agent: { blocked: true | false | null, hash, turn, how }. */
  async look(world, addr) {
    const src = world.herdr;
    const a = (world.agents || []).find((x) => x.address === addr);
    const known = a && Number.isFinite(a.turn) ? a.turn : null;
    if (!src || src.fake) {
      return { blocked: a ? a.status === "blocked" : null, hash: `fake-${known == null ? 0 : known}`, turn: known, how: "fake" };
    }
    const [g, rd] = await Promise.all([src.hc(["get", addr, "--json"]), src.hc(["read", addr, "--lines", "30"])]);
    const turn = g && g.ok ? turnOf(g.stdout) : null;
    return { blocked: g && g.ok ? blockedOf(g.stdout) : null, hash: rd && rd.ok ? promptHash(rd.stdout) : "none",
      turn: turn == null ? known : turn, how: "hc" };
  },

  /** The prompt as this player sees it now. force: the player looks at it (the dialog view opened, the guard
   *  looked); else the agent became blocked: when this agent's dialog view is open on another prompt seen before, the
   *  new record takes no key for SEEN_SETTLE_MS (F0 2b, a late key meant for the old prompt). */
  remember(world, addr, force) {
    if (addr == null) return;
    const a = String(addr);
    const old = this.seen[a];
    const settle = !force && !!(old && old.blocked && this.dialogOn(world, a));
    this.look(world, a).then((r) => {
      const now = Date.now();
      const rec = { hash: r.hash, turn: r.turn, blocked: r.blocked === true, t: now, how: r.how };
      if (settle && !samePrompt(old, r)) rec.until = now + SEEN_SETTLE_MS;
      this.seen[a] = rec;
    }, () => {});
  },

  /** Whether the dialog view of this agent is open here. */
  dialogOn(world, addr) {
    if (!world.panel || world.panel.id !== "dialog") return false;
    const d = world.dialogPanel;
    if (d && d.s && d.s.agent) return d.s.agent === addr;
    const fig = world.figures.get(String(world.panel.args));
    return !!(fig && fig.agentId === addr);
  },

  /** The relay's decision: { t: "answer.ok" | "answer.taken", id } , { t: "timeout" } after ANSWER_WAIT_MS, null when
   *  it could not be asked or the session ended meanwhile (then the guard alone decides). */
  ask(agent, prompt) {
    return new Promise((resolve) => {
      const x = { agent, prompt, resolve, job: null };
      if (!this.send({ t: "answer", agent, prompt })) return resolve(null);
      x.job = this.ctx.after(ANSWER_WAIT_MS, () => {
        const i = this.pending.indexOf(x);
        if (i >= 0) this.pending.splice(i, 1);
        resolve({ t: "timeout" });
      });
      this.pending.push(x);
    });
  },

  // ---- system interface ------------------------------------------------------------------------------------------
  tick(world, now) {
    if (this.net) this.net.configure(this.config(world));
    if (!this.connected() && Object.keys(world.players || {}).length) this.dropAll(world);
    this.observe(world, now);
    this.syncTalk(world);
    this.syncMe(world);
    if (this.connected() && !world.player.leg && now - this.lastAt >= AT_MS) this.sendAt(world, now);
    const before = world.figures.size;
    this.syncFigures(world, now);
    if (world.figures.size !== before) world.dirty = true;
    this.publish(world);
  },

  onEvent(evt, world) {
    const t = evt.type, d = evt.data || {};
    if (t === "ui.open" || t === "ui.close") {
      if (t === "ui.open" && d.panel === "dialog") {
        const fig = world.figures.get(String(d.args));
        if (fig && fig.agentId) this.remember(world, fig.agentId, true);
      }
      this.syncTalk(world);
    } else if ((t === "agent.status" && d.to === "blocked") || (t === "agent.new" && d.status === "blocked")) {
      this.remember(world, d.agent, false);
    } else if (t === "player.map" || t === "project.changed" || t === "theme.changed" || (t === "player.moved" && d.teleport)) {
      if (this.net) this.net.configure(this.config(world));
      this.syncMe(world);
      this.observe(world, Date.now());
      this.syncFigures(world, Date.now());
    }
  },

  layers(world, r) {
    this.observe(world, r.now);                // a leg goes out with the render that starts drawing it
    return null;
  },

  commands: {
    "debug:presence:project"(arg, world) {
      const i = arg.indexOf(":");
      const key = decodeURIComponent(arg.slice(0, i));
      const val = JSON.parse(decodeURIComponent(arg.slice(i + 1)));
      const store = this.ctx.store;
      store.updateWorld((wf) => {
        if (val == null) delete wf.projects[key];
        else wf.projects[key] = JSON.parse(JSON.stringify(val));
        return wf;
      }).catch((e) => push(this.errors, { t: Date.now(), what: "save", msg: String(e) }));
      world.worldFile = store.data["world.json"];
      world.dirty = true;
    },
    "debug:presence:stats"(arg, world) {
      this.stats = { pending: true, range: arg || "all" };
      this.ctx.store.stats(arg || "all").then((r) => {
        this.stats = r;
        world.dirty = true;
      }, (e) => {
        this.stats = { error: String(e && e.message ? e.message : e) };
      });
    },
    "debug:presence:remember"(arg, world) {
      this.remember(world, arg, true);
    },
  },

  dump(world) {
    const net = this.net ? this.net.dump() : null;
    return {
      connected: this.connected(), want: !!(net && net.want), id: net ? net.id : null, cid: this.cid,
      players: world.players || {},
      figures: [...world.figures.values()].filter((f) => f.remote).map((f) => ({ id: f.id, peer: f.peer, map: f.mapId,
        pos: f.pos, tile: f.tile, leg: f.leg ? { from: f.leg.from, to: f.leg.to, dur: f.leg.dur } : null, away: !!f.away })),
      talk: this.talkSent === undefined ? null : this.talkSent, world_v: this.worldV, seen: this.seen,
      answers: this.answers.slice(), counts: Object.assign({}, this.counts), stats: this.stats, errors: this.errors.slice(),
      remote_store: !!(this.ctx.store && this.ctx.store.remote),
    };
  },
};

/** Whether an agent lives in the shared realm (its project key "shared:<space>", pure/ids.js). */
function sharedAgent(a) {
  return typeof a.project === "string" && a.project.startsWith("shared:");
}

function round2(v) {
  return Math.round(v * 100) / 100;
}
