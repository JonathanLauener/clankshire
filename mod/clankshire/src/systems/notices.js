// notices.js - the system "notices" (B4): the "needs you" notices at the top right, the quick answers, the teleport and
// the waypoint (Spec 04 §4, §2, §1; Spec 03 §6, §7, §10). The user works with many agents at once: a notice is never
// lost, never shown twice, and a key never answers the wrong agent.
//
// Logic tick (Spec 03 §1: notices and sounds never come from render) and every agent.* event (a debug:step or a fresh
// snapshot is answered at once), rebuild(world, now):
//   1. answers on their way: the agent is no longer blocked -> done with it (after "No" markSeen at once, Spec 03 §7,
//      and its "done" is held back until the label lands: no cheering, no "done" notice); still blocked FAIL_MS after
//      the keys -> state "failed" ("did not work", only the terminal is offered for that prompt); a new prompt of the
//      same agent (another prompt kind or detail, or another notice) drops the old answer. A label change (task,
//      char, project) is no new prompt: the answer stays pending and no second one goes out.
//   2. pure/notices.js buildNotices from world.agents (all projects; never from app toasts, Spec 03 §9) -> world.notices,
//      each with state "open" | "sent" | "failed" (dump), plus the messages (notice:<text>, failed actions; 8 s).
//   3. events notice.new { id, agent, kind } and notice.resolved { id, agent, kind }, always in pairs; a notice that
//      comes back with the same content within FLAP_MS (an agent swinging between blocked and working) is the same
//      notice again: no second notice.new, no second sound, no second toast (it is counted in the dump as a flap), so
//      its notice.resolved waits until it has been gone FLAP_MS. A notice that went because the user answered it is
//      resolved at once and never a flap: the same prompt again afterwards is a new confirmation. A new kind in place
//      (a confirmation that became "done") is notice.resolved of the old and notice.new of the new kind.
//   4. one sound per rebuild for what is new (the most urgent kind, ctx.sfx notify.*), a reminder every REMIND_MS
//      while confirmations wait unanswered or after an answer that did not work (client.json notice_reminder: false
//      switches it off); an app toast (ctx.notify) only
//      while the window is inactive and only for agents the app does not report itself (children with `parent`,
//      Spec 04 §4: in 0.1.14 notify is an app toast at the bottom right, not a system notification).
//   5. shared("clankshire.notices") = { waiting, total } when it changed (the terminal bar shows "2 waiting", Spec 03 §8);
//      waiting = notices of agents that are not "done".
//   6. the waypoint ends on arrival (the player's tile next to or on the figure's tile on the same map).
// Keys (registry.js: only without a panel and with the map focused; input.js sends no key repeats with is_held, the
// app's repeats as up+down pairs are caught by world.terminal.isRepeat), all for the top notice (pure noticeView):
//   1 / 2  Yes (enter) / No (esc) through world.actions.answerKeys to exactly the agent of the top notice at the time
//          of the key, only when pure answerBlock allows it (Spec 03 §7 prompt, not a repeat, no answer on its way, the
//          notice's content at least FRESH_MS old, the top notice unchanged for TOP_MS, and not part of a series of
//          1/2 presses less than SERIES_MS apart that began before the top notice changed). Never "Yes, always", never
//          send.
//   3      the agent's terminal over the map, once the key is let go (terminal.afterRelease: its repeats would land in
//          the program)
//   N      the next notice becomes the top one (also hidden "done" notices and messages)
//   G      teleport next to the figure (teleport.js teleportPlan), over maps and interiors of the project; an agent of
//          another project: event project.travel { project, agent } (C2 travels) and a message until then
//   R      the waypoint to the figure (question, login, error, a confirmation without quick answer); R again ends it
//   X      "done": markSeen (read without opening the terminal); a message: away
//   Esc is never used here: in the world it belongs to the pause menu (Spec 04 §1).
// Drawing (layers): the notice column top right (ui/notices.js) and the waypoint's ring and edge arrow
// (ui/waypoint.js; its line under the HUD comes from ui/hud.js), only in the world: not over the terminal and not in
// the dialog view (there only sound and toast; the list is complete again in the world).
// Teleport: through world.teleport(tile, map, dir) when main.js offers it, else through the command
// clankshire.debug:pos:<px>,<py>,<map>,<dir> to this mod (player.js placeAt: the anchor of a free tile, facing the figure).
// Commands: notice:<text> (Spec 02 §10; text percent-encoded or plain): a message for 8 s.
// Texts of our own are never stored translated (Spec 04 §18): an answer's error and our messages keep a key with its
// values ({ key: "stillBlocked" }, { key: "travel", name, project }), ui/notices.js noticeText translates when drawing.
// Dump (systems.notices): list (agent, kind, title, prompt_title, detail, line, options, state, keys), shown, more, top,
//   pick, top_since, answers, keys (what every key did), sounds, toasts, teleports, waypoint, shared, events, flaps.
import { window as appWindow, setShared, run } from "herdr";
import {
  buildNotices, noticeView, nextPick, answerBlock, soundKey, parsePrompt, NOTICE_ORDER, MESSAGE_MS, FAIL_MS, REMIND_MS,
  SERIES_MS,
} from "../pure/notices.js";
import { teleportPlan, figureOf, standTile, agentName } from "../teleport.js";
import { tileOf } from "../state.js";
import { noticesElement, noticeTitle, noticeLine, noticeKeys, noticeText } from "../ui/notices.js";
import { waypointLayers, waypointTarget } from "../ui/waypoint.js";

export const FLAP_MS = 5000;          // a notice back with the same content this soon is the same notice
export const SUPPRESS_MS = 10000;     // after "No": the agent's "done" is held back until markSeen lands
const KEEP = 40;
const AGENT_EVENTS = ["agent.new", "agent.gone", "agent.status", "agent.turn"];
const WAYPOINT_KINDS = ["question", "auth", "error", "permission"];

function push(list, item) {
  list.push(item);
  if (list.length > KEEP) list.splice(0, list.length - KEEP);
}

function contentKey(n) {
  return JSON.stringify([n.kind, n.prompt, n.detail, n.options]);
}

function decode(text) {
  try {
    return decodeURIComponent(text);
  } catch {
    return text;
  }
}

const notices = {
  id: "notices",

  init(ctx) {
    this.ctx = ctx;
    ctx.world.notices = [];
    ctx.world.waypoint = null;
    this.view = noticeView([], { now: Date.now() });
    this.pick = null;
    this.topKey = null;
    this.topSince = 0;
    this.answers = {};          // address -> { at, no, key, created, rev, prompt, detail, failed, error }
    this.suppress = {};         // address -> { turn, until }
    this.recent = {};           // address -> { key, gone, flaps, id, address, kind } of a notice that went (flaps)
    this.seriesStart = null;    // the first press of the current series of 1/2 presses (answerBlock "series")
    this.lastPress = null;
    this.msgSeq = 0;
    this.remindAt = null;
    this.sharedKey = null;
    this.sigView = "";
    this.log = { keys: [], sounds: [], toasts: [], teleports: [], waypoints: [] };
    this.counts = { new: 0, resolved: 0, flaps: 0, builds: 0 };
    this.wpDist = null;
    this.wpDrawn = null;
  },

  // ---- building -----------------------------------------------------------------------------------------------
  agentOf(world, address) {
    return (world.agents || []).find((a) => a.address === address) || null;
  },

  rebuild(world, now) {
    this.counts.builds++;
    // 1. answers on their way
    const answered = {};
    for (const addr of Object.keys(this.answers)) {
      const a = this.answers[addr];
      const ag = this.agentOf(world, addr);
      if (!ag || ag.status !== "blocked") {
        if (a.no && ag) {
          this.track(world, world.actions.markSeen(ag), ag.address);
          this.suppress[addr] = { turn: ag.turn, until: now + SUPPRESS_MS };
        }
        answered[addr] = true;                          // its notice goes now: resolved, never a flap
        delete this.answers[addr];
        continue;
      }
      const p = parsePrompt(ag);
      const old = (world.notices || []).find((n) => n.id === addr);
      if (p.kind !== a.prompt || p.detail !== a.detail || (old && old.created !== a.created)) {
        delete this.answers[addr];                      // another prompt now: the answer was for the old one
        continue;
      }
      if (!a.failed && now - a.at >= FAIL_MS) {
        a.failed = true;
        a.error = { key: "stillBlocked" };
      }
    }
    // 2. the list
    for (const addr of Object.keys(this.suppress)) if (this.suppress[addr].until <= now) delete this.suppress[addr];
    const agents = (world.agents || []).filter((ag) => {
      const s = this.suppress[ag.address];
      return !(s && ag.status === "done" && ag.turn === s.turn);
    });
    const prev = world.notices || [];
    const list = buildNotices(agents, prev, now);
    for (const n of list) {
      if (n.agent == null) {
        n.state = "open";
        continue;
      }
      const a = this.answers[n.id];
      n.state = a ? (a.failed ? "failed" : "sent") : "open";
      n.error = a && a.failed ? a.error : null;
    }
    // 3. events, 4. sounds and toasts
    const prevBy = {};
    for (const n of prev) prevBy[n.id] = n;
    const nowBy = {};
    for (const n of list) nowBy[n.id] = n;
    const fresh = [];
    for (const n of list) {
      if (n.agent == null) continue;
      const old = prevBy[n.id];
      if (!old) {
        const r = this.recent[n.id];
        if (r) {
          delete this.recent[n.id];
          if (r.key === contentKey(n) && now - r.gone < FLAP_MS) {
            n.flaps = (r.flaps || 0) + 1;
            this.counts.flaps++;
            continue;
          }
          this.resolved(r);                             // something else now: the old notice is resolved first
        }
        this.announced(n);
        fresh.push(n);
      } else if (old.kind !== n.kind) {
        this.resolved(old);                             // the same agent, a new kind of need: a new notice
        this.announced(n);
        fresh.push(n);
      }
    }
    for (const old of prev) {
      if (old.agent == null || nowBy[old.id]) continue;
      if (answered[old.id]) this.resolved(old);
      else this.recent[old.id] = { key: contentKey(old), gone: now, flaps: old.flaps || 0, id: old.id,
        address: old.address, kind: old.kind };
    }
    for (const id of Object.keys(this.recent)) {
      if (now - this.recent[id].gone < FLAP_MS) continue;
      this.resolved(this.recent[id]);
      delete this.recent[id];
    }
    world.notices = list;
    // C3: sound, toast and reminder only for notices the filter shows (visible): a notice the user can neither see nor
    // reach with N or 1/2/3 makes no noise. The events above and share() (the termbar's "2 waiting") stay unfiltered.
    const seen = this.visible(world);
    const loud = fresh.filter((n) => seen.indexOf(n) >= 0);
    if (loud.length) this.announce(world, loud, now);
    this.remind(world, seen, now);
    this.refresh(world, now);
    this.share(list);
    this.checkWaypoint(world, now);
  },

  announced(n) {
    this.counts.new++;
    this.ctx.emit("notice.new", { id: n.id, agent: n.address, kind: n.kind });
  },

  resolved(n) {
    this.counts.resolved++;
    this.ctx.emit("notice.resolved", { id: n.id, agent: n.address, kind: n.kind });
  },

  announce(world, fresh, now) {
    const sorted = fresh.slice().sort((a, b) => NOTICE_ORDER.indexOf(a.kind) - NOTICE_ORDER.indexOf(b.kind));
    const key = soundKey(sorted[0].kind);
    if (key) this.sound(key, now, "new");
    this.remindAt = null;
    let active = true;
    try {
      active = appWindow()?.active !== false;
    } catch {}
    if (active) return;
    const S = this.ctx.strings;
    for (const n of fresh) {
      const ag = this.agentOf(world, n.address);
      if (!ag || ag.parent == null) continue;           // the app reports agents of the top level itself
      const name = agentName(world, this.ctx.assets, n.address);
      const t = { title: noticeTitle(n, name, S), body: [ag.spaceName || n.project, n.task].filter(Boolean).join(" / "),
        level: n.kind === "done" ? "info" : "warning" };
      try {
        this.ctx.notify(t);
      } catch {}
      push(this.log.toasts, { t: now, agent: n.address, title: t.title });
    }
  },

  sound(key, now, why) {
    try {
      this.ctx.sfx(key);
    } catch {}
    push(this.log.sounds, { t: now, key, why });
  },

  /** A reminder sound every REMIND_MS while a confirmation waits unanswered (client.json notice_reminder). */
  remind(world, list, now) {
    const open = list.some((n) => n.agent != null && n.kind === "permission" && n.state !== "sent");
    if (!open || world.settings.notice_reminder === false) {
      this.remindAt = null;
      return;
    }
    if (this.remindAt == null) this.remindAt = now + REMIND_MS;
    else if (now >= this.remindAt) {
      this.sound("notify.permission", now, "reminder");
      this.remindAt = now + REMIND_MS;
    }
  },

  share(list) {
    const waiting = list.filter((n) => n.agent != null && n.kind !== "done").length;
    const total = list.filter((n) => n.agent != null).length;
    const key = waiting + "/" + total;
    if (key === this.sharedKey) return;
    this.sharedKey = key;
    try {
      setShared("clankshire.notices", { waiting, total });
    } catch {}
  },

  /** C3: the notices the filter shows (world.agentShown, systems/filter.js; messages always): the view, the keys and
   *  N see only these, so a key never answers an agent the filter hides. */
  visible(world) {
    const list = world.notices || [];
    const shown = world.agentShown;
    return typeof shown === "function" ? list.filter((n) => n.agent == null || shown(n.address)) : list;
  },

  /** The view (pure noticeView) and the time the top notice last changed (TOP_MS). Redraws when the view changed. */
  refresh(world, now) {
    const list = this.visible(world);
    if (this.pick != null && !list.some((n) => n.id === this.pick)) this.pick = null;
    this.view = noticeView(list, { pick: this.pick, now });
    const top = this.view.top;
    const key = top ? `${top.id}@${top.created}` : null;
    if (key !== this.topKey) {
      this.topKey = key;
      this.topSince = now;
    }
    const sig = JSON.stringify([this.view.shown.map((n) => [n.id, n.rev, n.state, n.kind]), this.view.more,
      world.waypoint ? world.waypoint.agent : null]);
    if (sig !== this.sigView) {
      this.sigView = sig;
      world.dirty = true;
    }
  },

  /** A message for MESSAGE_MS: `text` is a text from outside (notice:<text>, shown as it is) or one of our own texts
   *  as { key, ...values } (translated when drawn, ui/notices.js noticeText). */
  message(world, text, now) {
    const own = text && typeof text === "object";
    const n = { id: `msg-${++this.msgSeq}`, agent: null, address: null, kind: "message", detail: own ? null : String(text),
      text: own ? text : null, options: [], prompt: null, quick: false, since: now, created: now, updated: now, rev: 0,
      until: now + MESSAGE_MS, state: "open" };
    world.notices = (world.notices || []).concat([n]);
    this.refresh(world, now);
    world.dirty = true;
    return n;
  },

  /** The result of an action: a failure becomes a message (Spec 03 §6). */
  track(world, promise, address) {
    Promise.resolve(promise).then((r) => {
      if (r && !r.ok) {
        const why = { key: "failed", reason: r.reason || null, error: r.error || null };
        const a = address != null ? this.answers[address] : null;
        if (a) {
          a.failed = true;
          a.error = why;
        }
        this.message(world, why, Date.now());
      }
    });
  },

  // ---- system interface ------------------------------------------------------------------------------------------
  tick(world, now) {
    this.rebuild(world, now);
  },

  onEvent(evt, world) {
    if (AGENT_EVENTS.indexOf(evt.type) >= 0) this.rebuild(world, Date.now());
    else if (evt.type === "player.moved" || evt.type === "player.map") this.checkWaypoint(world, Date.now());
    else if (evt.type === "filter.changed") this.refresh(world, Date.now());      // C3: the filter's notices at once
  },

  key(e, world) {
    const act = e.action;
    const ours = ["answer1", "answer2", "answer3", "next_notice", "teleport", "waypoint", "mark_read"];
    if (ours.indexOf(act) < 0) return false;
    const now = Date.now();
    if (act === "answer1" || act === "answer2") {     // every press counts for the series, also held and repeated ones
      if (this.lastPress == null || now - this.lastPress >= SERIES_MS) this.seriesStart = now;
      this.lastPress = now;
    }
    if (e.held) return false;
    this.refresh(world, now);
    const top = this.view.top;
    const note = (what) => push(this.log.keys, { t: now, key: e.key, action: act, via: e.via || null,
      top: top ? top.id : null, what });
    if (act === "waypoint" && world.waypoint) {
      this.endWaypoint(world, "key", now);
      note("waypoint-off");
      return true;
    }
    if (act === "next_notice") {
      const list = this.visible(world);
      if (!list.length) {
        note("empty");
        return false;
      }
      this.pick = top ? nextPick(list, top.id) : list[0].id;
      this.refresh(world, now);
      note("next");
      return true;
    }
    if (!top) {
      note("no_notice");
      return false;
    }
    const offered = noticeKeys(top).indexOf(act) >= 0;
    if (act === "answer1" || act === "answer2") return this.answer(world, top, act === "answer2", e, now, note);
    if (!offered) {
      note("not_offered");
      return true;
    }
    if (act === "answer3") {
      const t = world.terminal;
      if (t && e.via === "key" && t.isRepeat(e.key)) {
        note("repeat");
        return true;
      }
      const addr = top.address;
      const go = () => {
        if (world.overlay || world.panel) return;
        const ag = this.agentOf(world, addr);
        if (!ag) return;
        this.track(world, world.actions.openTerminal(ag, "world"), null);
        world.dirty = true;
      };
      if (t && t.afterRelease) t.afterRelease(e.key, e.via, go);
      else go();
      note("terminal");
      return true;
    }
    if (act === "teleport") {
      note(this.teleport(world, top, now));
      return true;
    }
    if (act === "waypoint") {
      note(this.startWaypoint(world, top, now));
      return true;
    }
    if (act === "mark_read") {
      if (top.agent == null) {
        world.notices = (world.notices || []).filter((n) => n.id !== top.id);
        this.refresh(world, now);
        note("dismissed");
        return true;
      }
      const ag = this.agentOf(world, top.address);
      if (ag) this.track(world, world.actions.markSeen(ag), null);
      note("seen");
      return true;
    }
    return false;
  },

  answer(world, top, no, e, now, note) {
    const ag = top.address != null ? this.agentOf(world, top.address) : null;
    const a = top.address != null ? this.answers[top.address] : null;
    const t = world.terminal;
    const repeat = !!(e.via === "key" && t && t.isRepeat && t.isRepeat(e.key));
    const why = answerBlock({ notice: top, agent: ag, now, topSince: this.topSince, seriesStart: this.seriesStart,
      pending: !!(a && !a.failed), failed: !!(a && a.failed), repeat });
    if (why) {
      note("blocked:" + why);
      return true;
    }
    this.answers[top.address] = { at: now, no, key: no ? "esc" : "enter", created: top.created, rev: top.rev,
      prompt: top.prompt, detail: top.detail, failed: false, error: null };
    top.state = "sent";
    this.track(world, world.actions.answerKeys(ag, [no ? "esc" : "enter"]), top.address);
    this.refresh(world, now);
    world.dirty = true;
    note(no ? "sent:no" : "sent:yes");
    return true;
  },

  // ---- teleport (G) ----------------------------------------------------------------------------------------------
  teleport(world, top, now) {
    const A = this.ctx.assets;
    const name = agentName(world, A, top.address);
    const plan = teleportPlan(world, A, top.address, now);
    if (!plan.ok) {
      if (plan.why === "other_project") {
        this.ctx.emit("project.travel", { project: plan.project, agent: top.address, then: "teleport" });
        const ag = this.agentOf(world, top.address);
        this.message(world, { key: "travel", name, project: (ag && ag.spaceName) || plan.project }, now);
      } else {
        this.message(world, { key: plan.why === "no_tile" ? "noTile" : "noFigure", name }, now);
      }
      push(this.log.teleports, { t: now, agent: top.address, ok: false, why: plan.why });
      return "teleport:" + plan.why;
    }
    let via = "hook";
    if (typeof world.teleport === "function") world.teleport(plan.tile, plan.map, plan.dir);
    else {
      via = "command";
      run(`clankshire.debug:pos:${plan.pos[0]},${plan.pos[1]},${plan.map},${plan.dir}`);
    }
    push(this.log.teleports, { t: now, agent: top.address, ok: true, map: plan.map, tile: plan.tile, dir: plan.dir,
      figure: plan.fig, at: plan.at, via });
    if (world.waypoint && world.waypoint.agent === top.address) this.endWaypoint(world, "teleport", now);
    return "teleport";
  },

  // ---- waypoint (R) ----------------------------------------------------------------------------------------------
  startWaypoint(world, top, now) {
    const A = this.ctx.assets;
    if (top.agent == null || WAYPOINT_KINDS.indexOf(top.kind) < 0) return "not_offered";
    const name = agentName(world, A, top.address);
    if (!figureOf(world, top.address)) {
      const ag = this.agentOf(world, top.address);
      const other = ag && world.projectKey != null && ag.project !== world.projectKey;
      this.message(world, other ? { key: "travel", name, project: ag.spaceName || ag.project } : { key: "noFigure", name },
        now);
      return "waypoint:no_figure";
    }
    world.waypoint = { agent: top.address, since: now };
    push(this.log.waypoints, { t: now, agent: top.address, what: "on" });
    this.refresh(world, now);
    world.dirty = true;
    return "waypoint-on";
  },

  endWaypoint(world, why, now) {
    if (!world.waypoint) return;
    push(this.log.waypoints, { t: now, agent: world.waypoint.agent, what: "off", why });
    world.waypoint = null;
    this.refresh(world, now);
    world.dirty = true;
  },

  /** Arrival: the player stands on a tile next to (or on) the figure's tile, on its map. A figure that is gone ends
   *  the waypoint as well. */
  checkWaypoint(world, now) {
    const wp = world.waypoint;
    if (!wp) return;
    const fig = figureOf(world, wp.agent);
    if (!fig) {
      this.endWaypoint(world, "gone", now);
      return;
    }
    const pl = world.player;
    if (pl.mapId !== fig.mapId) {
      if (this.wpDist !== "map:" + pl.mapId) {
        this.wpDist = "map:" + pl.mapId;
        world.dirty = true;
      }
      return;
    }
    let pt;
    try {
      pt = tileOf(world, pl, now);
    } catch {
      return;
    }
    const near = (t) => Math.max(Math.abs(t[0] - pt[0]), Math.abs(t[1] - pt[1])) <= 1;
    if (near(fig.tile) || near(standTile(world, fig))) {
      this.endWaypoint(world, "arrived", now);
      return;
    }
    const d = Math.max(Math.abs(fig.tile[0] - pt[0]), Math.abs(fig.tile[1] - pt[1]));
    if (d !== this.wpDist) {
      this.wpDist = d;
      world.dirty = true;                               // the distance in the HUD line and at the edge
    }
  },

  // ---- drawing -----------------------------------------------------------------------------------------------------
  layers(world, r) {
    if (world.overlay || world.mode === "terminal" || (world.panel && world.panel.id === "dialog")) return null;
    const out = { overWorld: [], hud: [] };
    const el = noticesElement(world, r, this.view, this.answers);
    if (el) out.hud.push(el);
    const wp = waypointLayers(world, r);
    out.overWorld.push(...wp.overWorld);
    out.hud.push(...wp.hud);
    this.wpDrawn = world.waypoint ? { t: r.now, ring: wp.overWorld.length > 0, edge: wp.edge || null } : null;
    return out;
  },

  commands: {
    notice(arg, world) {
      const text = decode(String(arg || "")).trim();
      if (!text) throw new Error("notice needs a text");
      this.message(world, text, Date.now());
    },
  },

  dump(world) {
    const S = this.ctx.strings, A = this.ctx.assets;
    const v = this.view;
    const list = (world.notices || []).map((n) => {
      const name = n.address != null ? agentName(world, A, n.address) : null;
      return {
        id: n.id, agent: n.address, kind: n.kind, title: noticeTitle(n, name, S),
        prompt_title: n.prompt ? S.noticeTitles[n.prompt] || null : null,
        detail: n.text ? noticeText(n.text, S) : n.detail, line: noticeLine(n, S), text: n.text || null,
        options: n.options, state: n.state || "open", error: n.error ? noticeText(n.error, S) : null,
        error_key: n.error ? n.error.key : null, quick: !!n.quick,
        keys: noticeKeys(n), created: n.created, updated: n.updated, rev: n.rev, flaps: n.flaps || 0,
        until: n.until ?? null,
      };
    });
    let target = null;
    if (world.waypoint) {
      try {
        target = waypointTarget(world, A, Date.now());
      } catch {}
    }
    return {
      list, shown: v.shown.map((n) => n.id), more: v.more, top: v.top ? v.top.id : null, pick: this.pick,
      top_since: this.topSince, answers: JSON.parse(JSON.stringify(this.answers)),
      keys: this.log.keys.slice(), sounds: this.log.sounds.slice(), toasts: this.log.toasts.slice(),
      teleports: this.log.teleports.slice(), waypoints: this.log.waypoints.slice(),
      waypoint: world.waypoint ? Object.assign({}, world.waypoint, { target: target ? {
        via: target.via, map: target.map, tile: target.tile, dist: target.dist, name: target.name } : null,
        drawn: this.wpDrawn || null }) : null,
      shared: this.sharedKey, events: Object.assign({}, this.counts), remind_at: this.remindAt,
      series_start: this.seriesStart, flapping: Object.keys(this.recent),
    };
  },
};

export default notices;
