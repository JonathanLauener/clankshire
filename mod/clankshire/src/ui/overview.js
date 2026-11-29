// overview.js - the panel "overview" (package C3; Spec 04 §7, Spec 02 §9): a full-window overview map. Key overview
// (default M) in the world (systems/filter.js), M again or Esc closes.
//
// Left: the mini map of the shown map (build: map.mini { file, scale }, one image of miniSize pixels) in a whole
// factor k of device pixels (never a fraction: it would blur; a window too small even for k = 1 clips it, the list
// stays in the window), with the names of the places (at their sign), the doors and gates
// (small squares) and the markers, plain fills and borders (sharp at any size):
//   - the player: an arrow in the accent colour, pointing where it looks;
//   - every figure of the current project (test figures aside): a dot in its character's tag_color with a border in
//     the colour of its state (needs you: warn, working: accent, done: ok, free: dim), blinking in the logic tick
//     while its agent needs the user; a figure in an interior stands at the door of the shown map on the way there
//     (teleport.js doorToward) with a house sign;
//   - other players (F1): their figures on the shown map (systems/presence.js draws only those of the same project
//     and map; fig.remote), a dot with a name plate, dimmed with "away" while they are away.
// Right: every agent of every project, grouped by project (the current one first), within a project in the order of
// the tour by urgency (filterApi.urgency, with "follows you"); a row on one line: state sign, name, task, activity, place
// (systems/filter.js oneLine: line breaks collapsed, each part cut, CLIP; one line per row keeps the list's window
// around the selection right, listElement). The selected
// agent's marker gets a ring. The active filter (systems/filter.js) leaves out rows and markers that do not match.
// Keys: up/down (W/S, arrows) select · interact (Enter/E) teleport (another project: travel and teleport) · waypoint
// (R) show the way · terminal (T) its terminal · filter (F) the filter panel (Esc there comes back here) · search (-)
// the quick search · overview (M) or back (Esc) close. H opens the help over it.
// Refresh: rows and markers are a snapshot taken in the logic tick (systems/filter.js tick calls refresh) and on
// input; render only draws it. A new snapshot redraws only when it differs, so the open overview redraws at most at
// the logic tick's pace (Spec 02 §13), apart from input. covers(): main.js leaves the world out of the tree while the
// overview is open (its loops would redraw the window under the opaque panel) and redraws only when the overview asks
// (world.coverDirty: a new snapshot, a key, the opening), not for every change of the hidden world.
// Dump (panel): rows (kind, agent, name, project, state, text), row/sel, markers (id, kind, agent, char, map, tile,
// state, needs, inside, dir), mini { file, scale, div, k, size (the image's pixels, miniSize), box (the clipped
// box in device pixels), list_w, dev }, refreshes, blink, msg.
import { div, image } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { menuKey } from "./settings.js";
import { tileAt } from "../pure/motion.js";
import { mapOf, posOf } from "../state.js";
import { doorToward, agentName } from "../teleport.js";
import { urgencyOrder, stateOf, oneLine, CLIP, miniSize } from "../systems/filter.js";
import { filterBadge } from "./hud.js";

export const LIST_MAX = 60;          // width of the list at most, in multiples of font_px
const ARROW = { up: "▲", down: "▼", left: "◀", right: "▶" };

function isObj(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

/** The colour of a state from the theme's ui colours. */
export function stateColor(colors, state) {
  if (state === "needs_you") return colors.warn;
  if (state === "working") return colors.accent;
  if (state === "done") return colors.ok;
  return colors.dim;
}

/** The project's name: world.json, else the space name an agent carries, else the key. */
export function projectLabel(world, key, agents) {
  const wf = world.worldFile || {};
  const e = key != null && isObj(wf.projects) && isObj(wf.projects[key]) ? wf.projects[key] : null;
  if (e && e.name) return e.name;
  const ag = (agents || []).find((a) => a.project === key && a.spaceName);
  return (ag && ag.spaceName) || (key == null ? "" : String(key));
}

/** The place of a figure: its target's place (a name of the theme), else the name of an interior it is in. */
export function placeOf(world, assets, fig) {
  if (!fig) return "";
  const t = fig.goal && fig.goal.target;
  const mapId = (t && t.map) || fig.mapId;
  if (t && t.place) {
    const m = mapOf(world, assets, mapId);
    const p = m && (m.places || []).find((x) => x.id === t.place);
    if (p) return p.name || p.id;
  }
  if (fig.mapId && fig.mapId !== world.mapId) {
    const m = mapOf(world, assets, fig.mapId);
    return (m && m.name) || fig.mapId;
  }
  return "";
}

/** The figure of an agent in the current project (any map), or null. */
function figOfAgent(world, ag) {
  for (const f of world.figures.values()) if (f.agentId && (f.agentId === ag.address || f.agentId === ag.id)) return f;
  return null;
}

function tileNow(world, fig, now) {
  if (!fig.leg) return [fig.tile[0], fig.tile[1]];
  const m = mapOf(world, null, fig.mapId);
  return tileAt((m && m.tile) || 1, posOf(fig, now));
}

const panel = {
  id: "overview",

  init(ctx) {
    this.ctx = ctx;
    this.s = null;
    ctx.world.overviewPanel = this;
  },

  open(world, args) {
    const a = isObj(args) ? args : {};
    this.s = { sel: a.agent || null, rows: [], markers: [], places: [], doors: [], blink: false, sig: "",
      refreshes: 0, ticks: 0, keys: 0, msg: null, from: a.from || null };
    this.refresh(world, Date.now(), "open");
    world.coverDirty = true;
  },

  close() {
    this.s = null;
  },

  /** main.js: the opaque panel covers the world (the world stays out of the tree). */
  covers() {
    return !!this.s;
  },

  // ---- snapshot (logic tick and input) ---------------------------------------------------------------------------
  shown(world, address) {
    return typeof world.agentShown === "function" ? world.agentShown(address) : true;
  },

  figShown(world, fig) {
    const api = world.filterApi;
    return api ? api.figureShown(fig) : true;
  },

  buildRows(world) {
    const A = this.ctx.assets;
    const all = world.agents || [];
    const words = (world.theme && world.theme.activity_words) || {};
    const api = world.filterApi;
    const order = api && api.urgency ? api.urgency(all) : urgencyOrder(all, null);
    const rank = new Map(order.map((addr, i) => [addr, i]));
    const keys = [];
    for (const ag of all) if (keys.indexOf(ag.project) < 0) keys.push(ag.project);
    const here = world.projectKey;
    keys.sort((x, y) => {
      if (x === here) return -1;
      if (y === here) return 1;
      const nx = projectLabel(world, x, all).toLowerCase(), ny = projectLabel(world, y, all).toLowerCase();
      return nx < ny ? -1 : nx > ny ? 1 : 0;
    });
    const rows = [];
    for (const key of keys) {
      const mine = all.filter((ag) => ag.project === key && this.shown(world, ag.address))
        .sort((x, y) => rank.get(String(x.address)) - rank.get(String(y.address)));
      if (!mine.length) continue;
      rows.push({ kind: "head", id: `head:${key}`, project: key, name: oneLine(projectLabel(world, key, all), CLIP.project),
        here: key === here });
      for (const ag of mine) {
        const fig = key === here ? figOfAgent(world, ag) : null;
        rows.push({
          kind: "agent", id: `agent:${ag.address}`, agent: String(ag.address), project: key,
          name: oneLine(agentName(world, A, ag.address), CLIP.name), state: stateOf(ag), status: ag.status,
          task: oneLine(ag.task, CLIP.task),
          activity: ag.status === "working" && ag.activity ? oneLine(words[ag.activity] || ag.activity, CLIP.activity) : "",
          place: oneLine(placeOf(world, A, fig), CLIP.place), figure: fig ? fig.id : null,
        });
      }
    }
    return rows;
  },

  buildMarkers(world, now) {
    const A = this.ctx.assets;
    const out = [];
    const pl = world.player;
    if (pl && pl.mapId === world.mapId) {
      out.push({ id: "player", kind: "player", agent: null, char: pl.charId, map: pl.mapId, tile: tileNow(world, pl, now),
        dir: pl.dir || "down", state: null, needs: false, inside: null });
    }
    const doors = {};
    for (const fig of world.figures.values()) {
      if (fig.remote) {                            // another player (F1): on this map only (presence draws no other)
        if (fig.mapId === world.mapId) {
          out.push({ id: `mate:${fig.peer}`, kind: "mate", name: fig.name || "", agent: null, char: fig.charId || null,
            map: fig.mapId, tile: tileNow(world, fig, now), state: null, needs: false, inside: null, away: !!fig.away });
        }
        continue;
      }
      if (fig.test || !this.figShown(world, fig)) continue;
      const ag = fig.agentId ? (world.agents || []).find((a) => a.address === fig.agentId || a.id === fig.agentId) : null;
      const state = ag ? stateOf(ag) : "idle";
      const m = { id: fig.id, kind: "figure", agent: ag ? String(ag.address) : null, char: fig.charId, map: fig.mapId,
        state, needs: state === "needs_you", inside: null, slot: 0, tile: null };
      if (fig.mapId === world.mapId) {
        m.tile = tileNow(world, fig, now);
      } else {
        const door = doorToward(world, A, world.mapId, fig.mapId);
        if (!door) continue;                       // a map not reachable from here: no marker
        m.tile = [door.at[0], door.at[1]];
        m.inside = fig.mapId;
        const k = door.at[0] + "," + door.at[1];
        m.slot = doors[k] = (doors[k] ?? -1) + 1;
      }
      out.push(m);
    }
    out.sort((x, y) => (x.kind === "player" ? 1 : 0) - (y.kind === "player" ? 1 : 0));   // the player on top
    return out;
  },

  refresh(world, now, why) {
    const s = this.s;
    if (!s) return;
    s.refreshes++;
    s.rows = this.buildRows(world);
    s.markers = this.buildMarkers(world, now);
    const agents = s.rows.filter((r) => r.kind === "agent");
    if (!agents.some((r) => r.agent === s.sel)) {
      const first = agents.find((r) => r.project === world.projectKey) || agents[0];
      s.sel = first ? first.agent : null;
    }
    if (why === "tick") {
      s.ticks++;
      s.blink = s.markers.some((m) => m.needs) ? !s.blink : false;
    }
    const sig = JSON.stringify([
      s.rows.map((r) => [r.id, r.name, r.state, r.task, r.activity, r.place]),
      s.markers.map((m) => [m.id, m.tile, m.state, m.inside, m.dir || null, m.away || false, m.name || null]), s.blink, world.mapId,
    ]);
    if (sig !== s.sig) {
      s.sig = sig;
      world.dirty = true;
      world.coverDirty = true;
    }
  },

  selRow() {
    const s = this.s;
    return s ? s.rows.find((r) => r.kind === "agent" && r.agent === s.sel) || null : null;
  },

  pick(world, address) {
    const s = this.s;
    if (!s.rows.some((r) => r.kind === "agent" && r.agent === address)) throw new Error(`no row for ${address}`);
    s.sel = address;
    world.dirty = true;
    world.coverDirty = true;
  },

  // ---- keys ------------------------------------------------------------------------------------------------------
  key(e, world) {
    const s = this.s;
    if (!s) return false;
    const dir = e.key === "up" || e.key === "down" ? e.key : e.action === "up" || e.action === "down" ? e.action : null;
    if (e.held && !dir) return true;
    s.keys++;
    world.dirty = true;
    world.coverDirty = true;
    if (e.action === "back") return false;                      // Esc: the engine closes the panel
    if (e.action === "help") return false;                      // H: the help over the panel (input.js)
    const api = world.filterApi;
    if (dir) {
      this.refresh(world, Date.now(), "key");
      const list = s.rows.filter((r) => r.kind === "agent");
      if (list.length) {
        const i = list.findIndex((r) => r.agent === s.sel);
        const k = i < 0 ? 0 : (i + (dir === "up" ? list.length - 1 : 1)) % list.length;
        s.sel = list[k].agent;
      }
      s.msg = null;
      return true;
    }
    if (e.action === "overview") {
      this.ctx.closePanel();
      return true;
    }
    if (e.action === "filter") {
      this.ctx.openPanel("filter", { from: "overview", agent: s.sel });
      return true;
    }
    if (e.action === "search") {
      this.ctx.openPanel("finder", { from: "overview" });
      return true;
    }
    const row = this.selRow();
    if (e.action === "interact" || e.action === "waypoint" || e.action === "terminal") {
      if (!row || !api) {
        s.msg = { key: "nobody" };
        return true;
      }
      let r;
      if (e.action === "interact") r = api.jumpTo(row.agent, "overview");
      else if (e.action === "waypoint") r = api.wayTo(row.agent, "overview");
      else r = api.terminalOf(row.agent, e);
      if (r && !r.ok && this.s === s) s.msg = { key: r.why || "failed", name: row.name };
      return true;
    }
    return true;                                                // nothing else reaches the world behind the panel
  },

  // ---- drawing ---------------------------------------------------------------------------------------------------
  /** Sizes in device pixels: the whole factor k of the mini map and the list's width. */
  layout(world, r) {
    const sk = r.skin, N = r.N || 1;
    const [vw, vh] = r.viewArt || [0, 0];
    const devW = vw * N, devH = vh * N, fp = sk.fontPx * N;
    const listW = Math.min(Math.floor(devW * 0.42), LIST_MAX * fp);
    const availW = devW - listW - 3 * fp;
    const availH = devH - 8 * fp;
    const map = world.map;
    const mini = map && map.mini;
    const { div: q, w: imgW, h: imgH } = miniSize(map);
    const sc = q ? 1 / q : 0;
    const k = imgW && imgH ? Math.max(1, Math.floor(Math.min(availW / imgW, availH / imgH))) : 1;
    // Even at k = 1 the mini map may not fit beside the list (a narrow or low window): its box is clipped to what is
    // left, so the list, the message and the key hints always stay in the window.
    const boxW = imgW ? Math.max(1, Math.min(imgW * k, Math.floor(availW))) : 0;
    const boxH = imgH ? Math.max(1, Math.min(imgH * k, Math.floor(availH))) : 0;
    return { N, devW, devH, fp, listW, availH, sc, q, imgW, imgH, k, boxW, boxH,
      file: mini ? r.assets.file(mini.file) : null };
  },

  miniElement(world, r, L) {
    const s = this.s, sk = r.skin, c = sk.colors, dp = (n) => r.u.dp(n);
    const T = world.map.tile || 1;
    const unit = T * L.k / L.q;                                 // one tile in device pixels
    const at = (t) => [(t[0] + 0.5) * unit, (t[1] + 0.5) * unit];
    const W = L.imgW * L.k, H = L.imgH * L.k;
    // clipped box (layout): the content shifts so that the selected agent's marker, else the player, stays in view
    let ox = 0, oy = 0;
    if (W > L.boxW || H > L.boxH) {
      const focus = s.markers.find((m) => m.agent && m.agent === s.sel) || s.markers.find((m) => m.kind === "player");
      if (focus) {
        const [fx, fy] = at(focus.tile);
        ox = Math.max(0, Math.min(W - L.boxW, Math.round(fx - L.boxW / 2)));
        oy = Math.max(0, Math.min(H - L.boxH, Math.round(fy - L.boxH / 2)));
      }
    }
    const kids = [];
    if (L.file) kids.push(image(L.file).id("overview-mini-img").absolute().left(0).top(0).w(dp(W)).h(dp(H)));
    // doors and gates
    const sq = Math.max(4, Math.round(unit * 0.5));
    (world.map.portals || []).forEach((p, i) => {
      if (!p || !Array.isArray(p.at)) return;
      const [x, y] = at(p.at);
      kids.push(div().id(`overview-door-${i}`).absolute().left(dp(x - sq / 2)).top(dp(y - sq / 2)).w(dp(sq)).h(dp(sq))
        .border(dp(Math.max(1, Math.round(sq / 5)))).border_color(p.kind === "gate" ? c.accent : c.panel_border)
        .bg(sk.alpha(c.panel, 0.6)));
    });
    // place names (at the sign, else the first spot)
    (world.map.places || []).forEach((p, i) => {
      const t = Array.isArray(p.sign) ? p.sign : p.spots && p.spots[0] && p.spots[0].at;
      if (!Array.isArray(t)) return;
      const [x, y] = at(t);
      kids.push(div().id(`overview-place-${i}`).absolute().left(dp(x)).top(dp(y - unit / 2))
        .child(sk.plate(div().text_color(c.text).child(String(p.name || p.id)), { alpha: 0.6 })));
    });
    // markers
    const sel = s.sel;
    const dot = Math.max(6, Math.min(28, Math.round(unit * 0.7)));
    const bw = Math.max(2, Math.round(dot / 5));
    for (const m of s.markers) {
      let [x, y] = at(m.tile);
      if (m.kind === "player") {
        const sz = Math.max(dot + 4, 10);
        kids.push(div().id("overview-player").absolute().left(dp(x - sz / 2)).top(dp(y - sz / 2)).w(dp(sz)).h(dp(sz))
          .flex().items_center().justify_center().text_size(dp(sz)).text_color(c.accent).child(ARROW[m.dir] || ARROW.down));
        continue;
      }
      if (m.inside) x += m.slot * dot * 0.7;
      const ch = m.char ? r.assets.character(m.char, world.theme) : null;
      const fill = m.kind === "mate" ? c.text : (ch && ch.tag_color) || c.accent;
      const ring = m.kind === "mate" ? c.panel_border : stateColor(c, m.state);
      let el = div().id(`overview-m-${m.id}`).absolute().left(dp(x - dot / 2)).top(dp(y - dot / 2)).w(dp(dot)).h(dp(dot))
        .rounded_full().bg(fill).border(dp(bw)).border_color(ring);
      if ((m.needs && s.blink) || m.away) el = el.opacity(m.away ? 0.45 : 0.3);
      kids.push(el);
      if (m.agent && m.agent === sel) {
        const rs = dot + 4 * bw;
        kids.push(div().id("overview-sel").absolute().left(dp(x - rs / 2)).top(dp(y - rs / 2)).w(dp(rs)).h(dp(rs))
          .rounded_full().border(dp(bw)).border_color(c.text));
      }
      if (m.inside) {
        kids.push(div().id(`overview-in-${m.id}`).absolute().left(dp(x - dot / 2)).top(dp(y - dot / 2 - dot))
          .text_size(dp(dot)).text_color(c.text).child("⌂"));
      }
      if (m.kind === "mate" && m.name) {
        kids.push(div().id(`overview-mate-${m.id}`).absolute().left(dp(x + dot)).top(dp(y - dot / 2))
          .child(sk.plate(div().text_color(m.away ? c.dim : c.text)
            .child(m.away ? `${m.name} (${r.strings.presence.away})` : m.name), { alpha: 0.6 })));
      }
    }
    const inner = div().id("overview-mini-in").absolute().left(dp(-ox)).top(dp(-oy)).w(dp(W)).h(dp(H)).children(kids);
    return div().id("overview-mini").relative().flex_none().w(dp(L.boxW)).h(dp(L.boxH)).overflow_hidden()
      .border(dp(1)).border_color(c.panel_border).child(inner);
  },

  rowText(row) {
    return [row.name, row.task, row.activity, row.place].filter((x) => x).join(" · ");
  },

  listElement(world, r, L) {
    const s = this.s, sk = r.skin, c = sk.colors, a = r.u.a, S = r.strings, O = S.overview;
    const lineDev = L.fp * 1.6;
    const visible = Math.max(5, Math.floor(L.availH / lineDev));
    const rows = s.rows;
    const si = rows.findIndex((x) => x.kind === "agent" && x.agent === s.sel);
    const first = Math.max(0, Math.min((si < 0 ? 0 : si) - Math.floor(visible / 2), rows.length - visible));
    const shown = rows.slice(first, first + visible);
    const kids = shown.map((row) => {
      if (row.kind === "head") {
        return div().pt(a(sk.fontPx / 4)).whitespace_nowrap().overflow_hidden().text_color(c.accent)
          .child(row.here ? O.here(row.name) : row.name);
      }
      const on = row.agent === s.sel;
      return h_flex().gap(a(sk.fontPx / 2)).px(a(sk.fontPx / 4)).bg(on ? sk.alpha(c.accent, 0.3) : sk.alpha(c.panel, 0))
        .child(div().flex_none().w(a(sk.fontPx)).text_color(stateColor(c, row.state)).child(O.signs[row.state] || ""))
        .child(div().flex_1().whitespace_nowrap().overflow_hidden().text_color(on ? c.text : c.dim).child(this.rowText(row)));
    });
    if (!rows.length) kids.push(sk.text(world.filterApi && world.filterApi.active() ? O.noneFiltered : O.none, { dim: true }));
    return v_flex().id("overview-list").flex_none().w(r.u.dp(L.listW)).gap(a(sk.fontPx / 8)).overflow_hidden().children(kids);
  },

  msgText(S) {
    const m = this.s && this.s.msg;
    if (!m) return null;
    const M = S.overview.msgs;
    const f = M[m.key] || M.failed;
    return typeof f === "function" ? f(m.name || "") : f;
  },

  render(world, r) {
    const s = this.s;
    if (!s || !world.map) return null;
    const sk = r.skin, c = sk.colors, a = r.u.a, S = r.strings, O = S.overview;
    const L = this.layout(world, r);
    this.lastLayout = { k: L.k, size: [L.imgW, L.imgH], scale: L.sc, div: L.q, box: [L.boxW, L.boxH], list_w: L.listW,
      dev: [L.devW, L.devH] };
    const badge = filterBadge(world, S);
    const head = h_flex().gap(a(sk.fontPx)).items_center()
      .child(sk.title(O.title))
      .child(sk.text(world.map.name || world.mapId, { dim: true }))
      .children(badge ? [sk.chip(badge, { color: c.warn })] : []);
    const msg = this.msgText(S);
    const hints = sk.keyHints([
      sk.keyHint(menuKey(world, S, "updown"), S.keySelect),
      sk.keyHint(menuKey(world, S, "interact"), O.keys.teleport),
      sk.keyHint(menuKey(world, S, "waypoint"), O.keys.way),
      sk.keyHint(menuKey(world, S, "terminal"), O.keys.terminal),
      sk.keyHint(menuKey(world, S, "filter"), O.keys.filter),
      sk.keyHint(menuKey(world, S, "back"), S.keyClose),
    ]);
    const body = h_flex().gap(r.u.dp(L.fp)).items_start()
      .child(L.sc ? this.miniElement(world, r, L) : sk.text(O.noMini, { dim: true }))
      .child(this.listElement(world, r, L));
    let box = v_flex().id("panel-overview").absolute().left(0).top(0).size_full().bg(c.panel).p(a(sk.fontPx))
      .gap(a(sk.fontPx / 2)).text_color(c.text).text_size(a(sk.fontPx));
    if (sk.font) box = box.font_family(sk.font);
    return box.child(head).child(body).children(msg ? [sk.text(msg, { color: c.warn, wrap: true })] : []).child(hints);
  },

  dump(world) {
    const s = this.s;
    if (!s) return { kind: "overview", open: false };
    return {
      kind: "overview", open: true, sel: s.sel, refreshes: s.refreshes, ticks: s.ticks, blink: s.blink, keys: s.keys,
      msg: s.msg, from: s.from,
      rows: s.rows.map((x) => (x.kind === "head" ? { kind: "head", project: x.project, name: x.name, here: x.here }
        : { kind: "agent", agent: x.agent, project: x.project, name: x.name, state: x.state, status: x.status,
          task: x.task, activity: x.activity, place: x.place, figure: x.figure, text: this.rowText(x) })),
      markers: s.markers.map((m) => ({ id: m.id, kind: m.kind, agent: m.agent, char: m.char, map: m.map, tile: m.tile,
        state: m.state, needs: m.needs, inside: m.inside, dir: m.dir || null, selected: !!(m.agent && m.agent === s.sel),
        name: m.name ?? null, away: m.away ?? null })),
      mini: Object.assign({ file: world.map && world.map.mini ? world.map.mini.file : null }, this.lastLayout || {}),
    };
  },
};

export default panel;
