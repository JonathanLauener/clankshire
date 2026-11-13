// finder.js - the panel "finder", the quick search (package C3; Spec 04 §9, Spec 02 §9). Key search (default - or /)
// in the world and in the overview map (systems/filter.js).
//
// A text field at the top centre and below it at most HITS hits over every agent of every project: name, task,
// project and place, fuzzy (systems/filter.js rankHits: pure/fuzzy.js score, the letters in order; a query with two
// neighbouring letters swapped, a typo, still finds with a lower score, fuzzyScore). An empty field lists the agents
// in the order of the tour by urgency (filterApi.urgency, with "follows you"). The search does not follow the filter:
// it finds every agent. A hit is one line (systems/filter.js oneLine: line breaks collapsed, each part cut), so eight
// hits of long tasks keep the panel and its key hints in the window.
// Two parts with the focus:
//   typing  the text field has the keyboard (opened with it: input.focus() at once and after 50 ms, Spec 02 §9):
//           letters go into the field; Enter teleports to the selected hit (another project: travel and teleport);
//           up/down (arrows) hand the keyboard to the map and select in the list; Esc closes.
//   list    the map has the keyboard: up/down (W/S, arrows) select · interact (Enter/E) teleport · terminal (T) its
//           terminal · waypoint (R) show the way · search (- or /) back into the field · back (Esc) closes.
// Every way out gives the keyboard back to the map (ctx.focusMap). Jumps go through world.filterApi (systems/filter.js
// jumpTo, wayTo, terminalOf).
// Dump (panel): query, mode, focused, hits [{ agent, name, task, project, place, score }], sel, msg.
import { div } from "gpui-kit";
import { v_flex, h_flex, InputState } from "gpui-base";
import { trackInput } from "../input.js";
import { menuKey } from "./settings.js";
import { agentName, figureOf } from "../teleport.js";
import { urgencyOrder, stateOf, rankHits, HITS, oneLine, CLIP } from "../systems/filter.js";
import { projectLabel, placeOf, stateColor } from "./overview.js";

export const PANEL_W = 360;          // drawing pixels

function isObj(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

const panel = {
  id: "finder",

  init(ctx) {
    this.ctx = ctx;
    this.s = null;
    this.inp = null;
    this.field = null;
    this.lang = null;
    ctx.world.finderPanel = this;
  },

  ensureInput() {
    const S = this.ctx.strings;
    if (this.inp && this.lang === S.finder.placeholder) return;
    this.lang = S.finder.placeholder;
    this.inp = InputState.new({ placeholder: S.finder.placeholder });
    this.field = trackInput(this.inp);
    this.inp.on("change", (e, cx) => {
      const s = this.s;
      if (!s) return;
      this.search(this.ctx.world);
      this.ctx.world.dirty = true;
      this.ctx.settle(cx);
    });
  },

  open(world, args) {
    const a = isObj(args) ? args : {};
    this.ensureInput();
    try {
      this.inp.set_value("");
    } catch {}
    this.s = { mode: "typing", query: "", hits: [], sel: 0, msg: null, from: a.from || null, keys: 0 };
    this.search(world);
    this.focusField();
  },

  close() {
    this.s = null;
    this.ctx.focusMap();
  },

  focusTarget() {
    return this.s && this.s.mode === "typing" ? this.field : null;
  },

  focusField() {
    const s = this.s;
    try {
      this.inp.focus();
    } catch {}
    this.ctx.after(50, () => {
      if (this.s === s && s.mode === "typing") try { this.inp.focus(); } catch {}
    });
  },

  query() {
    try {
      return String(this.inp.value() || "");
    } catch {
      return this.s ? this.s.query : "";
    }
  },

  candidates(world) {
    const A = this.ctx.assets;
    const all = world.agents || [];
    const api = world.filterApi;
    const order = api && api.urgency ? api.urgency(all) : urgencyOrder(all, null);
    const rank = new Map(order.map((addr, i) => [addr, i]));
    return all.map((ag) => {
      const fig = ag.project === world.projectKey ? figureOf(world, ag.address) : null;
      const name = agentName(world, A, ag.address);
      const project = projectLabel(world, ag.project, all);
      const place = placeOf(world, A, fig);
      // the search reads the whole texts (fields), the hit shows them on one line, cut (oneLine)
      return { agent: String(ag.address), name: oneLine(name, CLIP.name), task: oneLine(ag.task, CLIP.task),
        project: oneLine(project, CLIP.project), place: oneLine(place, CLIP.place), state: stateOf(ag),
        fields: [name, ag.task, project, ag.spaceName, place], order: rank.get(String(ag.address)) ?? 0 };
    });
  },

  search(world) {
    const s = this.s;
    if (!s) return;
    const keep = s.hits[s.sel] ? s.hits[s.sel].agent : null;
    s.query = this.query();
    s.hits = rankHits(s.query, this.candidates(world), HITS);
    const i = keep ? s.hits.findIndex((h) => h.agent === keep) : -1;
    s.sel = s.mode === "list" && i >= 0 ? i : 0;
  },

  /** debug:filter:type:<text> (tests): the text into the field, as if typed. */
  type(world, text) {
    const s = this.s;
    if (!s) return false;
    try {
      this.inp.set_value(String(text));
    } catch {
      return false;
    }
    s.mode = "typing";
    this.search(world);
    this.focusField();
    return true;
  },

  toList(world) {
    const s = this.s;
    s.mode = "list";
    this.ctx.focusMap();
  },

  toTyping(world) {
    const s = this.s;
    s.mode = "typing";
    this.focusField();
  },

  act(world, what, e) {
    const s = this.s;
    const hit = s.hits[s.sel];
    const api = world.filterApi;
    if (!hit || !api) {
      s.msg = { key: "nobody" };
      return true;
    }
    let r;
    if (what === "teleport") r = api.jumpTo(hit.agent, "finder");
    else if (what === "waypoint") r = api.wayTo(hit.agent, "finder");
    else r = api.terminalOf(hit.agent, e);
    if (r && !r.ok && this.s === s) s.msg = { key: r.why || "failed", name: hit.name };
    return true;
  },

  key(e, world) {
    const s = this.s;
    if (!s) return false;
    const arrow = e.key === "up" || e.key === "down" ? e.key : null;
    const dir = arrow || (s.mode === "list" && (e.action === "up" || e.action === "down") ? e.action : null);
    if (e.held && !dir) return true;
    s.keys++;
    world.dirty = true;
    if (dir) {
      if (s.mode === "typing") this.toList(world);
      const n = s.hits.length;
      if (n) s.sel = (s.sel + (dir === "up" ? n - 1 : 1)) % n;
      s.msg = null;
      return true;
    }
    if (s.mode === "typing") {
      if (e.key === "escape") {
        this.ctx.closePanel();
        return true;
      }
      if (e.key === "enter") {
        this.search(world);
        return this.act(world, "teleport", e);
      }
      return true;                                              // letters belong to the field
    }
    if (e.action === "back") return false;                      // Esc: the engine closes the panel
    if (e.action === "help") return false;
    if (e.action === "search") {
      this.toTyping(world);
      return true;
    }
    if (e.action === "interact") return this.act(world, "teleport", e);
    if (e.action === "terminal") return this.act(world, "terminal", e);
    if (e.action === "waypoint") return this.act(world, "waypoint", e);
    return true;
  },

  // ---- drawing ---------------------------------------------------------------------------------------------------
  msgText(S) {
    const m = this.s && this.s.msg;
    if (!m) return null;
    const M = S.overview.msgs;
    const f = M[m.key] || M.failed;
    return typeof f === "function" ? f(m.name || "") : f;
  },

  render(world, r) {
    const s = this.s;
    if (!s) return null;
    const sk = r.skin, c = sk.colors, a = (n) => r.u.a(n), S = r.strings, F = S.finder;
    const w = sk.panelWidth(r.viewArt, PANEL_W);
    this.width = w;
    const rows = s.hits.map((h, i) => {
      const on = i === s.sel;
      return h_flex().gap(a(sk.fontPx / 2)).px(a(sk.fontPx / 4))
        .bg(on && s.mode === "list" ? sk.alpha(c.accent, 0.3) : on ? sk.alpha(c.accent, 0.15) : sk.alpha(c.panel, 0))
        .child(div().flex_none().w(a(sk.fontPx)).text_color(stateColor(c, h.state)).child(S.overview.signs[h.state] || ""))
        .child(div().flex_1().whitespace_nowrap().overflow_hidden().text_color(on ? c.text : c.dim)
          .child([h.name, h.task, h.project, h.place].filter((x) => x).join(" · ")));
    });
    const msg = this.msgText(S);
    const hints = s.mode === "typing" ? [
      sk.keyHint(S.keyNames.enter, F.keys.teleport),
      sk.keyHint(S.keyNames.updown, F.keys.list),
      sk.keyHint(S.keyNames.escape, S.keyClose),
    ] : [
      sk.keyHint(menuKey(world, S, "updown"), S.keySelect),
      sk.keyHint(menuKey(world, S, "interact"), F.keys.teleport),
      sk.keyHint(menuKey(world, S, "terminal"), F.keys.terminal),
      sk.keyHint(menuKey(world, S, "waypoint"), F.keys.way),
      sk.keyHint(menuKey(world, S, "search"), F.keys.type),
      sk.keyHint(menuKey(world, S, "back"), S.keyClose),
    ];
    const box = sk.panel([
      sk.input(this.inp),
      v_flex().id("finder-hits").gap(a(sk.fontPx / 8)).children(rows.length ? rows : [sk.text(F.none, { dim: true })]),
      msg ? sk.text(msg, { color: c.warn, wrap: true }) : null,
      sk.keyHints(hints),
    ], { id: "panel-finder", w });
    return div().id("panel-finder-box").absolute().left(0).top(0).size_full().flex().flex_col().items_center()
      .pt(a(sk.fontPx * 3)).child(box);
  },

  dump(world) {
    const s = this.s;
    if (!s) return { kind: "finder", open: false };
    return {
      kind: "finder", open: true, mode: s.mode, query: s.query, sel: s.sel, keys: s.keys, msg: s.msg, from: s.from,
      focused: this.field ? this.field.is_focused() : null, width: this.width ?? null,
      hits: s.hits.map((h) => ({ agent: h.agent, name: h.name, task: h.task, project: h.project, place: h.place,
        state: h.state, score: h.score })),
    };
  },
};

export default panel;
