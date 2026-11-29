// filter.js - the system "filter" (package C3; Spec 04 §8, §7, §9, §2; PLAN §13 "Rundgang nach Dringlichkeit").
//
// Keys of the world (registry.js: only without a panel): overview (M) opens the overview map (ui/overview.js), filter
// (F) the filter panel (ui/filterpanel.js), search (- or /) the quick search (ui/finder.js).
//
// The filter (Spec 04 §8): world.filter = { projects: [], states: [], activities: [], chars: [], text: "",
// keepBlocked: true } (pure/filters.js matches; an empty list is no restriction). It is saved in client.json "filter"
// at every change, three templates in client.json "filter_templates" ([filter | null] × 3). Effect:
//   - world.agentShown(address) -> false for an agent the active filter leaves out (the HUD counters, ui/hud.js; the
//     notices, systems/notices.js; the overview's list and markers); true without an active filter;
//   - every figure of the current project that is no match gets fig.dim (ui/figure.js: opacity 0.35, ui/tag.js: no
//     tag). A resident without an agent counts as a free agent of the current project (state "idle"); test figures
//     (debug:spawn) are never dimmed;
//   - the HUD shows a badge while the filter is active (filterBadge, ui/hud.js).
// "Active" means at least one restriction; keepBlocked alone restricts nothing.
// Logic tick (after systems/agents.js): the dims, the overview's snapshot (ui/overview.js refresh: in the logic tick,
// never in render) and the agent order. Agent events and project.updated apply the dims at once.
//
// Agent order (PLAN §13): urgencyOrder(agents, following) -> addresses: waiting for you (blocked, error; longest
// waiting first) -> done (oldest first) -> follows you ("Folge mir", world.escort) -> last active (the latest status
// change first); ties by address. Handed to Herdr's agent list (setAgentOrder: agent.next / agent.prev follow it, for
// every window of the core) only when it changed, never on every tick; not with the fake source (its addresses are
// not the app's). The overview's list and the quick search's empty query use the same order (filterApi.urgency, with
// "follows you"), the overview within each project.
//
// Jumps (overview and quick search): jumpTo (Enter: teleport next to the figure, another project: travel.js go with
// then "teleport"), wayTo (R: world.waypoint; another project: travel first, the waypoint is set once the figures of
// that project exist, event project.updated), terminalOf (T: the agent's terminal once the key is let go).
//
// Quick search (ui/finder.js): fuzzyScore(query, text) and rankHits(query, candidates, max) (pure helpers).
// Pure helpers of the overview and the quick search: oneLine(text, max) (a row on one line, CLIP limits), miniSize(map)
// (the mini map's pixels as the build makes them).
// Commands (tests): debug:filter:set:<json> · debug:filter:clear · debug:filter:save:<1-3> · debug:filter:load:<1-3>
//   · debug:filter:pick:<address> (the overview's selection) · debug:filter:type:<urlencoded text> (the text field of
//   the open quick search or filter panel).
// Dump (systems.filter): filter, active, badge parts, counts (the counters the HUD should show, computed here),
//   hud { counts, badge } (what ui/hud.js last drew), templates, dims (figure ids dimmed), hidden (addresses left out),
//   order { list, sets, applied, last }, jumps, pending_waypoint.
import { setAgentOrder } from "herdr";
import { matches, EMPTY_FILTER } from "../pure/filters.js";
import { score } from "../pure/fuzzy.js";
import { teleportPlan, figureOf, agentName } from "../teleport.js";

export const LIST_FIELDS = ["projects", "states", "activities", "chars"];
export const STATES = ["needs_you", "working", "done", "idle"];
export const TEMPLATES = 3;
export const WAYPOINT_WAIT_MS = 3000;
const KEEP = 20;
export const HITS = 8;               // hits of the quick search (Spec 04 §9)
export const CLIP = { name: 32, task: 40, project: 32, place: 24, activity: 20 };   // oneLine limits of a list row
const TYPO = 0.5;                    // a query found only with two neighbouring letters swapped scores half
const AGENT_EVENTS = ["agent.new", "agent.gone", "agent.status", "agent.activity", "agent.turn", "project.updated",
  "project.changed"];

function isObj(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

function push(list, item) {
  list.push(item);
  if (list.length > KEEP) list.splice(0, list.length - KEEP);
}

/** A clean filter from anything (client.json, a test command): lists of unique strings, a text, keepBlocked. */
export function normFilter(f) {
  const src = isObj(f) ? f : {};
  const out = {};
  for (const k of LIST_FIELDS) {
    const l = Array.isArray(src[k]) ? src[k] : [];
    out[k] = l.filter((v, i) => typeof v === "string" && v !== "" && l.indexOf(v) === i);
  }
  out.text = typeof src.text === "string" ? src.text : "";
  out.keepBlocked = src.keepBlocked !== false;
  return out;
}

/** At least one restriction (an empty list, an empty text and keepBlocked alone restrict nothing). */
export function isActive(f) {
  if (!f) return false;
  return LIST_FIELDS.some((k) => Array.isArray(f[k]) && f[k].length > 0) || (typeof f.text === "string" && f.text.trim() !== "");
}

/** What the HUD badge names: counts per list field and the text. */
export function filterParts(f) {
  const n = normFilter(f);
  return { projects: n.projects.length, states: n.states.length, activities: n.activities.length, chars: n.chars.length,
    text: n.text.trim() };
}

export function sameFilter(a, b) {
  return JSON.stringify(normFilter(a)) === JSON.stringify(normFilter(b));
}

/** A text agents wrote (a task, a name) on one line for a list row: whitespace and line breaks collapsed to single
 *  spaces, cut to `max` characters with "…" (the overview's rows, the quick search's hits). */
export function oneLine(text, max) {
  if (text == null) return "";
  const t = String(text).replace(/\s+/g, " ").trim();
  const chars = Array.from(t);
  const n = Math.max(2, Math.floor(Number(max) || 0));
  return chars.length <= n ? t : chars.slice(0, n - 1).join("").trimEnd() + "…";
}

/** The mini map's pixel size as the build makes it (tools/clankshirelib/bake.py minimap: a box reduction by the whole
 *  divisor q = 1 / mini.scale, floor(side / q)): { div: q, w, h }, or zeros without a mini map. Rounding the scaled
 *  size instead can be one pixel off (2048 / 5 = 409.6: the image has 409) and would stretch the image. */
export function miniSize(map) {
  const mini = map && map.mini;
  if (!mini || !(mini.scale > 0) || !Array.isArray(map.size)) return { div: 0, w: 0, h: 0 };
  const q = Math.max(1, Math.round(1 / mini.scale));
  const T = map.tile || 1;
  return { div: q, w: Math.max(1, Math.floor(map.size[0] * T / q)), h: Math.max(1, Math.floor(map.size[1] * T / q)) };
}

/** Rank of an agent in the tour by urgency: 0 waiting, 1 done, 2 follows you, 3 the rest. */
export function urgencyRank(ag, following) {
  const s = ag && ag.status;
  if (s === "blocked" || s === "error") return 0;
  if (s === "done") return 1;
  if (following && following(ag.address)) return 2;
  return 3;
}

/** The addresses in the order of the tour (PLAN §13); pure. following(address) -> true while its figure follows. */
export function urgencyOrder(agents, following) {
  const list = (agents || []).filter((a) => a && a.address != null).map((a) => ({ a, r: urgencyRank(a, following) }));
  const ms = (a) => (Number.isFinite(a.statusMs) ? a.statusMs : 0);
  list.sort((x, y) => {
    if (x.r !== y.r) return x.r - y.r;
    const d = x.r === 3 ? ms(y.a) - ms(x.a) : ms(x.a) - ms(y.a);
    if (d) return d;
    return String(x.a.address) < String(y.a.address) ? -1 : String(x.a.address) > String(y.a.address) ? 1 : 0;
  });
  return list.map((x) => String(x.a.address));
}

/** The agent with the fields matches() reads when the caller adds them: name (the name the user knows) and charId. */
export function enrich(world, assets, ag) {
  const cast = world.cast || {};
  const charId = (cast.byAddress && cast.byAddress[ag.address]) || ag.char || null;
  let name = null;
  try {
    name = agentName(world, assets, ag.address);
  } catch {}
  return Object.assign({}, ag, { name, charId });
}

/** The pseudo agent of a resident without an agent: a free agent of the current project. */
export function residentAgent(world, assets, fig) {
  let name = fig.name || null;
  if (!name && assets) {
    try {
      name = assets.character(fig.charId, world.theme).name || null;
    } catch {}
  }
  return { address: null, project: world.projectKey, status: "idle", char: fig.charId, charId: fig.charId, name,
    activity: null, task: null };
}

/** The fields of an agent matches() reads (pure/filters.js), as one key: a change re-evaluates it (isShown). */
export function agentSig(ag) {
  return [ag.status, ag.project, ag.activity, ag.task, ag.char, ag.spaceName, ag.tabName, ag.id, ag.msg].join("\u0001");
}

export function agentOf(world, address) {
  if (address == null) return null;
  return (world.agents || []).find((a) => a.address === address || a.id === address) || null;
}

/** The state of an agent as the filter and the overview name it (pure/filters.js stateOf, but "idle" for anything
 *  else, e.g. an agent that is starting). */
export function stateOf(ag) {
  const s = ag && ag.status;
  if (s === "blocked" || s === "error") return "needs_you";
  if (s === "working" || s === "done" || s === "idle") return s;
  return "idle";
}

/** score(query, text), or with one pair of neighbouring letters of the query swapped (a typo) at TYPO of it. */
export function fuzzyScore(query, text) {
  const q = String(query ?? "");
  const t = String(text ?? "");
  const direct = score(q, t);
  if (direct > 0 || q.trim().length < 2) return direct;
  let best = 0;
  for (let i = 0; i + 1 < q.length; i++) {
    if (q[i] === q[i + 1]) continue;
    const v = q.slice(0, i) + q[i + 1] + q[i] + q.slice(i + 2);
    const sc = score(v, t);
    if (sc > best) best = sc;
  }
  return best > 0 ? Math.max(1, Math.round(best * TYPO)) : 0;
}

/** Hits for a query over candidates [{ agent, fields: [texts], order }]: the best field counts; at most `max`. */
export function rankHits(query, cands, max = HITS) {
  const q = String(query ?? "").trim();
  const out = [];
  for (const c of cands) {
    let best = 0;
    for (const f of c.fields) {
      if (!f) continue;
      const sc = q ? fuzzyScore(q, f) : 1;
      if (sc > best) best = sc;
    }
    if (best > 0) out.push(Object.assign({}, c, { score: best }));
  }
  out.sort((x, y) => y.score - x.score || x.order - y.order);
  return out.slice(0, max);
}

const filter = {
  id: "filter",

  init(ctx) {
    this.ctx = ctx;
    const world = ctx.world;
    const set = world.settings || {};
    world.filter = normFilter(set.filter);
    const tpl = Array.isArray(set.filter_templates) ? set.filter_templates : [];
    this.templates = [];
    for (let i = 0; i < TEMPLATES; i++) this.templates.push(isObj(tpl[i]) ? normFilter(tpl[i]) : null);
    this.shown = new Map();         // address -> { sig, ok } (the last evaluation, agentSig)
    this.dims = [];
    this.orderKey = null;
    this.order = { list: [], sets: 0, applied: null, last: null };
    this.jumps = [];
    this.pendingWay = null;         // { agent, until }: R on an agent of another project, set once its figure exists
    this.ticks = 0;
    world.agentShown = (address) => this.isShown(world, address);
    world.filterApi = {
      get: () => normFilter(world.filter),
      active: () => isActive(world.filter),
      set: (f, why) => this.setFilter(world, f, why),
      clear: () => this.setFilter(world, EMPTY_FILTER, "clear"),
      templates: () => this.templates.map((t) => (t ? normFilter(t) : null)),
      save: (slot) => this.saveTemplate(world, slot),
      drop: (slot) => this.dropTemplate(world, slot),            // C4: the settings clear a template
      load: (slot) => this.loadTemplate(world, slot),
      figureShown: (fig) => this.figureShown(world, fig),
      agentShown: (address) => this.isShown(world, address),
      order: () => this.order.list.slice(),
      urgency: (agents) => urgencyOrder(agents || world.agents, this.following(world)),   // the tour's order now
      jumpTo: (address, via) => this.jumpTo(world, address, via),
      wayTo: (address, via) => this.wayTo(world, address, via),
      terminalOf: (address, e) => this.terminalOf(world, address, e),
    };
  },

  // ---- the filter ------------------------------------------------------------------------------------------------
  saveClient(world, patch) {
    const store = this.ctx.store;
    const base = Object.assign({}, (store && store.data && store.data["client.json"]) || {});
    for (const k of Object.keys(patch)) {
      base[k] = patch[k];
      if (world.settings) world.settings[k] = patch[k];
    }
    if (!store) return;
    store.data["client.json"] = base;
    store.save("client.json", base).catch((e) => {
      world.errors.push({ t: Date.now(), where: "filter client.json", msg: e && e.message ? e.message : String(e) });
    });
  },

  setFilter(world, f, why) {
    const next = normFilter(f);
    const changed = !sameFilter(next, world.filter);
    world.filter = next;
    if (changed) {
      this.saveClient(world, { filter: next });
      this.apply(world, Date.now());
      this.ctx.emit("filter.changed", { why: why || null, active: isActive(next) });
      world.dirty = true;
    }
    return changed;
  },

  saveTemplate(world, slot) {
    const i = Number(slot) - 1;
    if (!(i >= 0 && i < TEMPLATES)) return false;
    this.templates[i] = normFilter(world.filter);
    this.saveClient(world, { filter_templates: this.templates.map((t) => (t ? normFilter(t) : null)) });
    world.dirty = true;
    return true;
  },

  dropTemplate(world, slot) {
    const i = Number(slot) - 1;
    if (!(i >= 0 && i < TEMPLATES) || !this.templates[i]) return false;
    this.templates[i] = null;
    this.saveClient(world, { filter_templates: this.templates.map((t) => (t ? normFilter(t) : null)) });
    world.dirty = true;
    return true;
  },

  loadTemplate(world, slot) {
    const i = Number(slot) - 1;
    if (!(i >= 0 && i < TEMPLATES) || !this.templates[i]) return false;
    this.setFilter(world, this.templates[i], `template ${i + 1}`);
    return true;
  },

  evaluate(world, ag) {
    if (!isActive(world.filter)) return true;
    return matches(enrich(world, this.ctx.assets, ag), world.filter);
  },

  /** Whether the active filter shows the agent. Cached per address with the agent's fields matches() reads: a system
   *  that runs before this one in the same turn (systems/notices.js on agent.status) gets the answer for the agent's
   *  new state, not the last tick's. */
  isShown(world, address) {
    if (!isActive(world.filter)) return true;
    const ag = agentOf(world, address);
    if (!ag) return true;
    const sig = agentSig(ag);
    const hit = this.shown.get(address);
    if (hit && hit.sig === sig) return hit.ok;
    const ok = this.evaluate(world, ag);
    this.shown.set(address, { sig, ok });
    return ok;
  },

  figureShown(world, fig) {
    if (!fig || fig.test || !isActive(world.filter)) return true;
    if (fig.agentId) {
      const ag = agentOf(world, fig.agentId);
      if (ag) return this.isShown(world, ag.address);
    }
    return matches(residentAgent(world, this.ctx.assets, fig), world.filter);
  },

  /** The evaluation of every agent and the dims of the figures (changes redraw). */
  apply(world, now) {
    this.shown = new Map();
    const active = isActive(world.filter);
    if (active) for (const ag of world.agents || []) this.shown.set(ag.address, { sig: agentSig(ag), ok: this.evaluate(world, ag) });
    const dims = [];
    for (const fig of world.figures.values()) {
      if (fig.test) continue;                       // test figures (debug:spawn, debug:fig:<id>:dim) stay as they are
      const dim = active && !this.figureShown(world, fig);
      if (dim) dims.push(fig.id);
      if (!!fig.dim !== dim) {
        fig.dim = dim;
        world.dirty = true;
      }
    }
    this.dims = dims.sort();
  },

  // ---- the agent order (PLAN §13) --------------------------------------------------------------------------------
  following(world) {
    const esc = world.escort;
    return (address) => {
      if (!esc || typeof esc.following !== "function") return false;
      const fig = figureOf(world, address);
      return !!(fig && esc.following(fig.id));
    };
  },

  syncOrder(world, now) {
    const list = urgencyOrder(world.agents, this.following(world));
    const key = list.join("\n");
    if (key === this.orderKey) return;
    this.orderKey = key;
    const src = world.herdr;
    const fake = !!(src && src.fake);
    this.order.list = list;
    this.order.last = now;
    if (fake) {
      this.order.applied = "fake";
      return;
    }
    try {
      setAgentOrder(list);
      this.order.sets++;
      this.order.applied = "app";
    } catch (e) {
      this.order.applied = "error: " + (e && e.message ? e.message : String(e));
    }
  },

  // ---- jumps (overview, quick search) ----------------------------------------------------------------------------
  /** Enter: next to the agent's figure; another project: travel there and stand next to it. -> { ok, why? } */
  jumpTo(world, address, via) {
    const now = Date.now();
    const ag = agentOf(world, address);
    const note = (r) => {
      push(this.jumps, Object.assign({ t: now, what: "teleport", agent: address, via: via || null }, r));
      return r;
    };
    if (!ag) return note({ ok: false, why: "no_agent" });
    const tr = world.travel;
    if (world.projectKey != null && ag.project != null && ag.project !== world.projectKey) {
      if (!tr) return note({ ok: false, why: "no_travel" });
      const r = tr.go(ag.project, { via: via || "overview", agent: ag.address, then: "teleport" });
      if (r.ok) this.ctx.closePanel();
      return note({ ok: !!r.ok, why: r.ok ? null : r.why, travel: ag.project });
    }
    const plan = teleportPlan(world, this.ctx.assets, ag.address, now);
    if (!plan.ok) return note({ ok: false, why: plan.why });
    this.ctx.closePanel();
    if (typeof world.teleport === "function") world.teleport(plan.tile, plan.map, plan.dir);
    if (world.waypoint && world.waypoint.agent === ag.address) world.waypoint = null;
    world.dirty = true;
    return note({ ok: true, map: plan.map, tile: plan.tile, figure: plan.fig });
  },

  /** R: the waypoint to the agent's figure (the user walks); another project: travel first. -> { ok, why? } */
  wayTo(world, address, via) {
    const now = Date.now();
    const ag = agentOf(world, address);
    const note = (r) => {
      push(this.jumps, Object.assign({ t: now, what: "waypoint", agent: address, via: via || null }, r));
      return r;
    };
    if (!ag) return note({ ok: false, why: "no_agent" });
    if (world.projectKey != null && ag.project != null && ag.project !== world.projectKey) {
      const tr = world.travel;
      if (!tr) return note({ ok: false, why: "no_travel" });
      const r = tr.go(ag.project, { via: via || "overview" });
      if (!r.ok) return note({ ok: false, why: r.why });
      this.pendingWay = { agent: ag.address, until: now + WAYPOINT_WAIT_MS + 1000 };
      this.ctx.closePanel();
      return note({ ok: true, travel: ag.project });
    }
    if (!figureOf(world, ag.address)) return note({ ok: false, why: "no_figure" });
    world.waypoint = { agent: ag.address, since: now };
    this.ctx.closePanel();
    world.dirty = true;
    return note({ ok: true });
  },

  /** T: the agent's terminal over the map, once the key is let go (terminal.js afterRelease). */
  terminalOf(world, address, e) {
    const ag = agentOf(world, address);
    if (!ag) return { ok: false, why: "no_agent" };
    this.ctx.closePanel();
    const go = () => {
      if (world.overlay || world.panel) return;
      if (world.actions) world.actions.openTerminal(ag, "world");
      world.dirty = true;
    };
    const t = world.terminal;
    if (t && t.afterRelease && e) t.afterRelease(e.key, e.via, go);
    else go();
    push(this.jumps, { t: Date.now(), what: "terminal", agent: ag.address, ok: true });
    return { ok: true };
  },

  // ---- system interface ------------------------------------------------------------------------------------------
  key(e, world) {
    if (e.held) return false;
    const which = e.action === "overview" ? "overview" : e.action === "filter" ? "filter" : e.action === "search" ? "finder" : null;
    if (!which) return false;
    this.ctx.openPanel(which, { from: "world" });
    return true;
  },

  tick(world, now) {
    this.ticks++;
    this.apply(world, now);
    this.syncOrder(world, now);
    if (this.pendingWay && now > this.pendingWay.until) this.pendingWay = null;
    const ov = world.overviewPanel;
    if (world.panel && world.panel.id === "overview" && ov && typeof ov.refresh === "function") ov.refresh(world, now, "tick");
  },

  onEvent(evt, world) {
    if (AGENT_EVENTS.indexOf(evt.type) < 0) return;
    this.apply(world, Date.now());
    const pw = this.pendingWay;
    if (pw && evt.type === "project.updated" && figureOf(world, pw.agent)) {
      this.pendingWay = null;
      world.waypoint = { agent: pw.agent, since: Date.now() };
      push(this.jumps, { t: Date.now(), what: "waypoint-set", agent: pw.agent, ok: true });
      world.dirty = true;
    }
  },

  commands: {
    "debug:filter"(arg, world) {
      const s = String(arg || "");
      const i = s.indexOf(":");
      const verb = i < 0 ? s : s.slice(0, i);
      const rest = i < 0 ? "" : s.slice(i + 1);
      if (verb === "set") this.setFilter(world, JSON.parse(decodeURIComponent(rest)), "debug");
      else if (verb === "clear") this.setFilter(world, EMPTY_FILTER, "debug");
      else if (verb === "save") {
        if (!this.saveTemplate(world, rest)) throw new Error(`no template slot ${rest}`);
      } else if (verb === "load") {
        if (!this.loadTemplate(world, rest)) throw new Error(`template ${rest} is empty`);
      } else if (verb === "pick") {
        const ov = world.overviewPanel;
        if (!ov || !world.panel || world.panel.id !== "overview") throw new Error("overview not open");
        ov.pick(world, rest);
      } else if (verb === "type") {
        const id = world.panel ? world.panel.id : null;
        const p = id === "finder" ? world.finderPanel : id === "filter" ? world.filterPanel : null;
        if (!p || !p.type(world, decodeURIComponent(rest))) throw new Error("no text field to type into");
      } else throw new Error(`debug:filter needs set, clear, save, load, pick or type: ${s}`);
      world.dirty = true;
    },
  },

  dump(world) {
    const f = normFilter(world.filter);
    const hidden = [];
    if (isActive(f)) for (const ag of world.agents || []) if (!this.isShown(world, ag.address)) hidden.push(ag.address);
    const c = { working: 0, waiting: 0, done: 0 };            // what the HUD counters show (ui/hud.js counts)
    for (const ag of world.agents || []) {
      if (!this.isShown(world, ag.address)) continue;
      if (ag.status === "working") c.working++;
      else if (ag.status === "blocked" || ag.status === "error") c.waiting++;
      else if (ag.status === "done") c.done++;
    }
    return {
      filter: f, active: isActive(f), parts: filterParts(f), counts: c,
      templates: this.templates.map((t) => (t ? normFilter(t) : null)),
      dims: this.dims.slice(), hidden: hidden.sort(),
      order: { list: this.order.list.slice(), sets: this.order.sets, applied: this.order.applied, last: this.order.last },
      jumps: this.jumps.slice(), pending_waypoint: this.pendingWay, ticks: this.ticks,
      hud: world.hudDrawn ? { counts: Object.assign({}, world.hudDrawn.counts), badge: world.hudDrawn.badge } : null,
    };
  },
};

export default filter;
