// chronicle.js - the panel "chronicle" (package E3, Spec 04 §13). Opened with the action "chronicle" (default K,
// systems/stats.js). Two tabs and three periods:
//   troop     one entry per character with points in the period: name, level and the bar to the next level (the
//             level from all time), points, finished rounds, work time and the time it waited for the user.
//   projects  one entry per project: name (world.json, else the space's name the statistics kept, else the key),
//             points, rounds, work time, waiting time and how many characters worked there.
//   periods   today, 7 days, all time (stats.json ranges, tools/clankshirelib/statslib.py).
// Keys (the key map's actions, Spec 04 §1): left/right switch the tab, interact (E/Enter) the period, up/down scroll,
// back (Esc) closes (the engine), the chronicle key again closes. Opening asks systems/stats.js for a fresh update
// (world.statsApi.refresh); the entries come from world.stats (read through host/store.js stats(), F1).
// Names are looked up when drawn (Spec 04 §18): characters from the theme (assets.character), else the figure's name.
// A failed update (world.stats.error, systems/stats.js) is named in a line of its own.
// Dump (panel): tab, range, top, state ("ok" | "empty" | "none" | "loading"), source, error, rows [{ id, name, level,
//   xp, rounds, work_ms, wait_ms, into, need, chars }], lines (the entries as text, as drawn).
import { div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { menuKey } from "./settings.js";

export const TABS = ["troop", "projects"];
export const RANGES = ["today", "7d", "all"];
export const VISIBLE = 6;            // entries shown at once (two lines each)
export const PANEL_W = 340;          // drawing pixels

function step(list, v, dir) {
  const i = list.indexOf(v);
  return list[((i < 0 ? 0 : i + dir) % list.length + list.length) % list.length];
}

export function duration(ms, S) {
  const m = Math.floor((Number(ms) || 0) / 60000);
  return S.stats.duration(Math.floor(m / 60), m % 60);
}

/** The entries of a tab and period: [{ id, name, level, xp, rounds, work_ms, wait_ms, into, need, chars }]. */
export function chronicleRows(world, assets, tab, range) {
  const d = world.stats && world.stats.data ? world.stats.data : null;
  const part = d && d.ranges && d.ranges[range] ? d.ranges[range] : null;
  if (!part) return [];
  const levels = world.levels || {};
  const out = [];
  if (tab === "troop") {
    for (const [c, r] of Object.entries(part.chars || {})) {
      const fig = world.figures ? world.figures.get(c) : null;
      const ch = assets ? assets.character(c, world.theme) : null;
      const lv = levels[c] || { level: 0, into: 0, need: 100 };
      out.push({ id: c, name: (fig && fig.name) || (ch && ch.name) || c, level: lv.level, into: lv.into, need: lv.need,
        xp: r.xp || 0, rounds: r.rounds || 0, work_ms: r.work_ms || 0, wait_ms: r.wait_ms || 0, chars: null });
    }
  } else {
    const names = (d.names && d.names.projects) || {};
    const wf = world.worldFile && world.worldFile.projects ? world.worldFile.projects : {};
    for (const [p, r] of Object.entries(part.projects || {})) {
      const ag = (world.agents || []).find((x) => x.project === p);
      const name = (wf[p] && wf[p].name) || (ag && ag.spaceName) || names[p] || p;
      out.push({ id: p, name, level: null, into: null, need: null, xp: r.xp || 0, rounds: r.rounds || 0,
        work_ms: r.work_ms || 0, wait_ms: r.wait_ms || 0, chars: Array.isArray(r.chars) ? r.chars.length : 0 });
    }
  }
  return out.sort((a, b) => b.xp - a.xp || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
}

/** One entry as two lines of text: [head, detail]. */
export function rowText(row, S) {
  const T = S.stats, C = T.cols;
  const head = row.level != null ? `${row.name}  ${T.tagLevel(row.level)}` : row.name;
  const parts = [`${C.points} ${row.xp}`, `${C.rounds} ${row.rounds}`, `${C.work} ${duration(row.work_ms, S)}`,
    `${C.wait} ${duration(row.wait_ms, S)}`];
  if (row.chars != null) parts.push(`${C.chars} ${row.chars}`);
  return [head, parts.join(" · ")];
}

export default {
  id: "chronicle",

  init(ctx) {
    this.ctx = ctx;
    this.s = null;
  },

  open(world, args) {
    // args: { tab, range }, or a text "troop:all" (debug:open:chronicle:<tab>:<range>, either part alone too)
    const a = args && typeof args === "object" ? Object.assign({}, args) : {};
    if (typeof args === "string") {
      for (const p of args.split(":")) {
        if (TABS.includes(p)) a.tab = p;
        if (RANGES.includes(p)) a.range = p;
      }
    }
    this.s = { tab: TABS.includes(a.tab) ? a.tab : "troop", range: RANGES.includes(a.range) ? a.range : "today", top: 0 };
    if (world.statsApi) world.statsApi.refresh();
  },

  close() {
    this.s = null;
  },

  state(world) {
    if (!world.stats) return "loading";
    const d = world.stats.data;
    if (!d || typeof d.updated !== "number") return "none";
    return chronicleRows(world, this.ctx.assets, this.s.tab, this.s.range).length ? "ok" : "empty";
  },

  key(e, world) {
    if (e.action === "back") return false;
    if (e.held && e.action !== "up" && e.action !== "down") return true;
    const s = this.s;
    if (!s) return false;
    if (e.action === "chronicle") this.ctx.closePanel();
    else if (e.action === "left" || e.action === "right") {
      s.tab = step(TABS, s.tab, e.action === "left" ? -1 : 1);
      s.top = 0;
    } else if (e.action === "interact") {
      s.range = step(RANGES, s.range, 1);
      s.top = 0;
    } else if (e.action === "up" || e.action === "down") {
      const n = chronicleRows(world, this.ctx.assets, s.tab, s.range).length;
      s.top = Math.max(0, Math.min(n - VISIBLE, s.top + (e.action === "up" ? -1 : 1)));
    }
    world.dirty = true;
    return true;
  },

  render(world, r) {
    const s = this.s, sk = r.skin, S = r.strings, T = S.stats, a = r.u.a;
    if (!s || !T) return null;
    const tabs = h_flex().gap(a(sk.fontPx)).children(TABS.map((t) => sk.text(T.tabs[t], t === s.tab ? { color: sk.colors.accent } : { dim: true })));
    const ranges = h_flex().gap(a(sk.fontPx)).children(RANGES.map((x) => sk.text(T.ranges[x], x === s.range ? { color: sk.colors.accent } : { dim: true })));
    const kids = [tabs, ranges];
    const st = this.state(world);
    const all = chronicleRows(world, r.assets, s.tab, s.range);
    const top = Math.max(0, Math.min(s.top, all.length - VISIBLE));
    if (st === "loading") kids.push(sk.text(T.loading, { dim: true }));
    else if (st === "none") kids.push(sk.text(T.noData, { dim: true, wrap: true }));
    else if (st === "empty") kids.push(sk.text(T.empty, { dim: true, wrap: true }));
    // a failed update (systems/stats.js): the numbers below are older than they look
    if (world.stats && world.stats.error) kids.push(sk.text(T.error(world.stats.error), { color: sk.colors.warn, wrap: true }));
    const w = sk.panelWidth(r.viewArt, PANEL_W);
    for (const row of all.slice(top, top + VISIBLE)) {
      const [head, detail] = rowText(row, S);
      let first = h_flex().gap(a(sk.fontPx)).child(sk.text(head));
      if (row.level != null) first = first.child(sk.bar(row.need > 0 ? row.into / row.need : 0, { w: sk.fontPx * 8 }));
      kids.push(v_flex().child(first).child(sk.text(detail, { dim: true, wrap: true })));
    }
    if (all.length > VISIBLE) kids.push(sk.text(`${top + 1}–${Math.min(all.length, top + VISIBLE)} / ${all.length}`, { dim: true }));
    if (world.stats && world.stats.source === "relay") kids.push(sk.text(T.remote, { dim: true }));
    kids.push(sk.keyHints([
      sk.keyHint(S.settings.keyNames.leftright, T.keys.tab),
      sk.keyHint(menuKey(world, S, "interact"), T.keys.range),
      sk.keyHint(menuKey(world, S, "updown"), T.keys.scroll),
      sk.keyHint(menuKey(world, S, "back"), S.keyClose),
    ]));
    const box = sk.panel(kids, { id: "panel-chronicle", title: T.title, w });
    return div().id("panel-chronicle-box").absolute().left(0).top(0).size_full().flex().items_center().justify_center().child(box);
  },

  dump(world) {
    const s = this.s;
    if (!s) return { open: false };
    const S = this.ctx.strings;
    const rows = chronicleRows(world, this.ctx.assets, s.tab, s.range);
    return { open: true, tab: s.tab, range: s.range, top: s.top, state: this.state(world),
      source: world.stats ? world.stats.source : null, error: world.stats ? world.stats.error || null : null, rows,
      lines: S.stats ? rows.map((x) => rowText(x, S).join(" | ")) : [] };
  },
};
