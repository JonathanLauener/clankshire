// dispatch.js - the command menu (Spec 04 §10, package C1): send a character of the project off with a task, and the
// escort of the figures (to the leader first, "follow me").
//
// Pieces (registry.js):
//   panel (default export, id "dispatch")   the command menu, key O (input.js action "commands") or from the dialog
//                                           view ("Give a task": figure chosen; "Commands"). Two tabs:
//     Orders  rows: tab · character (free residents of the project, reserved ones last as in clankshire dispatch --char
//             next; first row "next free") · project (the spaces,
//             default the current one) · task name (short, for the tag; default the task's first line) · task (the
//             text, the agent's first message) · mode (normal, plan, allow edits) · folder (default the project
//             folder) · "Send off". W/S or arrows choose a row, A/D or left/right change a choice (and the tab on the
//             tab row), E/Enter writes a text row (a text field: Enter saves, Esc cancels) or sends off; Esc closes.
//             Send off: actions.startAgent (Spec 03 §9; host/actions.js), the panel closes, the figure walks to the
//             leader, stays there VIA_WAIT_MS and then goes to work (the escort below). A failed start: a notice
//             with the error text (top right, systems/notices.js shows world.notices), the escort ends.
//     Troop   every figure of the project with its state (free, working, waiting, done, starting; the leader
//             marked), its task; W/S choose, E/Enter teleport next to it (like G, teleport.js), T its terminal.
//   escortSystem (named export, id "dispatch")
//     key O opens the panel. The escort changes where the director sends a figure, never its agent: systems/agents.js
//     asks world.goalOverride(world, fig, goal, env) after pure/director.js and shows the returned goal instead
//     (null: the director's goal). Two kinds:
//       via     after a send-off: a short intermediate goal next to the leader figure (theme.leader; teleport.js
//               besideTile, never the player's tile); arrived (next to her or on that tile, standing), the figure
//               waits VIA_WAIT_MS facing her, then the director takes over (event dispatch.via { fig, phase: "start" |
//               "briefed" | "done" | "cancel" }). Gives up after VIA_MAX_MS or when the project changes.
//       follow  "Follow me" in the dialog view's action menu: the figure walks to a free tile FOLLOW_RING tiles
//               from the player and stands there while it is within FOLLOW_NEAR, over the maps and interiors of the
//               project (the agents system routes over doors); its agent works on, its bubble stays. "Stop
//               following" gives it back to the director. Several figures at once (world.escort). Kept with the
//               project key: a project change ends it (the next project's figures reuse the resident ids).
//     world.escort = { follow(id, on), following(id), via(id), cancelVia(id), talk(id), talking(id) } for the dialog
//     view. While the menu is open the tick reads the reserved residents (world.castReserved, RESERVED_MS).
//   dialogMenu(dlg, world, item, fig, agent, e) the dialog's menu items of this package: order, commands, talk
//                                           (the leader's terminal; started first through actions.startAgent
//                                           leader, then opened once her agent shows; a second talk while that start
//                                           is pending starts nothing), follow, unfollow.
// Debug: debug:dispatch:set:<URL-encoded JSON of form fields> · debug:dispatch:go · debug:dispatch:tab:<orders|troop> ·
//   debug:dispatch:follow:<figure> · debug:dispatch:unfollow:<figure> · debug:dispatch:edit:<row> (the text field) ·
//   debug:dispatch:fail:<text> (the next send-off counts as failed with that text: the fake source never fails).
// Dump: panel { tab, row, rows, form, choices, free, char, space, editing, msg }; systems.dispatch { follow, via,
//   escort (figure -> "escort" walking | "stand"), last_start, events, talk }.
import { div } from "gpui-kit";
import { h_flex, v_flex, Input, InputState } from "gpui-base";
import { spaces as appSpaces, focused as appFocused } from "herdr";
import { trackInput } from "../input.js";
import { projectKey, stripMachine } from "../pure/ids.js";
import { spotKey } from "../pure/spots.js";
import { mapOf } from "../state.js";
import { besideTile, takenTiles, standTile, faceTo, doorTiles } from "../teleport.js";
import { taskName, MODES } from "../host/actions.js";
import { pickTheme, textOf } from "../pure/theme.js";
import { endedTerminals } from "../pure/model.js";
import { menuKey } from "./settings.js";
import { keyName, getLang } from "../strings.js";

export const PANEL_W = 320;          // drawing pixels
export const VIA_WAIT_MS = 1000;     // the figure stays this long at the leader (Spec 04 §10)
export const VIA_MAX_MS = 45000;     // an escort to the leader gives up after this
export const FOLLOW_NEAR = 3;        // a follower within this many tiles (Chebyshev) of the player stands
export const FOLLOW_RING = 2;        // it walks to a free tile this far from the player
export const RESERVED_MS = 500;
const BESIDE_MAX = 3;                // teleport.js besideTile: its fallback searches this far from the leader      // the reserved residents (ended shells with a clankshire.char) are read this often
const ROWS = ["tab", "char", "space", "title", "task", "mode", "folder", "go"];
const TEXT_ROWS = ["title", "task", "folder"];
const MODE_LIST = Object.keys(MODES);
const TABS = ["orders", "troop"];
const RAW = { enter: "interact", escape: "back", up: "up", down: "down", left: "left", right: "right" };
const KEEP = 30;

function isTile(t) {
  return Array.isArray(t) && t.length >= 2 && Number.isInteger(t[0]) && Number.isInteger(t[1]);
}

function cheb(a, b) {
  return Math.max(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1]));
}

function push(list, x) {
  list.push(x);
  if (list.length > KEEP) list.splice(0, list.length - KEEP);
}

// ---- the project: spaces, theme, residents (as systems/agents.js sees them) ----------------------------------------
/** The spaces (the fake source's while it is on). */
function spaceList(world) {
  const fake = world.herdr ? world.herdr.fake : null;
  let list = [];
  try {
    list = fake ? fake.snapshot(Date.now()).spaces : appSpaces();
  } catch {
    list = [];
  }
  return Array.isArray(list) ? list.filter((sp) => sp && sp.id != null) : [];
}

/** The space of the current project, else the focused one, else the first (ui/dialog.js spaceFor). */
function currentSpace(world, list) {
  if (!list.length) return null;
  const byKey = world.projectKey != null ? list.find((sp) => projectKey(sp, world.settings) === world.projectKey) : null;
  if (byKey) return byKey;
  let f = null;
  try {
    f = world.herdr && world.herdr.fake ? null : appFocused();
  } catch {}
  const byFocus = f && f.space != null ? list.find((sp) => stripMachine(sp.id) === stripMachine(f.space)) : null;
  return byFocus || list[0];
}

/** The theme of a project as systems/agents.js projectTheme picks it (pure/theme.js pickTheme: project theme, client
 *  theme, world default, manifest default, base). */
function themeOf(world, A, key) {
  if (key === world.projectKey || key == null) return world.themeId;
  const wf = world.worldFile || {};
  const m = A.manifest || {};
  const ids = typeof A.themeIds === "function" ? A.themeIds() : Object.keys(m.themes || {});
  const p = pickTheme({ ids, project: key, projects: wf.projects, settings: world.settings, legacy: wf.default_theme,
    defaultId: m.default_theme, baseId: m.base_theme });
  return p.id || world.themeId;
}

/** The reserved residents per project: the clankshire.char of live terminals whose claude ended (pure/model.js
 *  endedTerminals, Spec 03 §4 rule 2), as systems/agents.js assign reads them. Read in the logic tick (escortSystem)
 *  while the menu is open, at most every RESERVED_MS: { project: [chars] }. */
function readReserved(world, now) {
  const out = {};
  const src = world.herdr;
  if (!src || typeof src.snapshot !== "function") return out;
  let snap = null;
  try {
    snap = src.snapshot(now);
  } catch {
    return out;
  }
  for (const x of endedTerminals({ terminals: snap.terminals, spaces: snap.spaces, client: world.settings, now })) {
    (out[x.project] || (out[x.project] = [])).push(x.char);
  }
  return out;
}

/** The free residents of a project (no agent wears them, the leader left out): [ids], in resident order with the
 *  reserved ones (world.castReserved) last, the order of tools/clankshire dispatch --char next (cmd_dispatch.free_residents). */
export function freeResidents(world, A, key) {
  const tid = themeOf(world, A, key);
  const raw = (A.manifest && A.manifest.themes && A.manifest.themes[tid]) || {};
  const maps = raw.maps || {};
  const p = world.worldFile && world.worldFile.projects ? world.worldFile.projects[key] : null;
  let res;
  if (p && Array.isArray(p.residents)) res = p.residents;
  else {
    const main = p && p.map && maps[p.map] ? p.map : raw.map_template && maps[raw.map_template] ? raw.map_template : Object.keys(maps)[0];
    res = main && maps[main] && Array.isArray(maps[main].residents) ? maps[main].residents : [];
  }
  const held = new Set();
  const by = (world.cast && world.cast.byAddress) || {};
  for (const a of world.agents || []) if (a.project === key && by[a.address]) held.add(by[a.address]);
  const chars = raw.characters || {};
  const free = res.filter((r) => typeof r === "string" && r !== raw.leader && !held.has(r) && chars[r]);
  const rs = world.castReserved && Array.isArray(world.castReserved[key]) ? new Set(world.castReserved[key]) : null;
  return rs ? free.filter((r) => !rs.has(r)).concat(free.filter((r) => rs.has(r))) : free;
}

/** The display name of a character in the theme of project `key` (the current project when key is null). */
function charName(world, A, id, key) {
  if (!id) return "";
  const tid = themeOf(world, A, key == null ? world.projectKey : key);
  const raw = (A.manifest && A.manifest.themes && A.manifest.themes[tid]) || {};
  const c = raw.characters ? raw.characters[id] : null;
  const n = c ? textOf(c.name, getLang()) : null;
  if (n) return n;
  const cur = A.character(id, world.theme);
  return (cur && cur.name) || id;
}

function personaOf(world, A, key, id) {
  const tid = themeOf(world, A, key);
  const raw = (A.manifest && A.manifest.themes && A.manifest.themes[tid]) || {};
  const c = raw.characters ? raw.characters[id] : null;
  return c ? c.persona || null : null;
}

/** A message notice at the top right (systems/notices.js keeps messages of world.notices until `until`). */
function message(world, text) {
  const now = Date.now();
  const n = { id: `msg-dispatch-${now}-${Math.floor(Math.random() * 1e6)}`, agent: null, address: null, kind: "message",
    detail: String(text), text: null, options: [], prompt: null, quick: false, since: now, created: now, updated: now,
    rev: 0, until: now + 8000, state: "open" };
  world.notices = (world.notices || []).concat([n]);
  world.dirty = true;
}

function agentOfFig(world, fig) {
  if (!fig || !fig.agentId) return null;
  return (world.agents || []).find((a) => a.address === fig.agentId || a.id === fig.agentId) || null;
}

function stateOf(agent) {
  if (!agent) return "free";
  if (agent.starting) return "starting";
  if (agent.status === "working") return "working";
  if (agent.status === "blocked" || agent.status === "error") return "waiting";
  if (agent.status === "done" || agent.status === "idle") return "done";
  return "starting";
}

// ---- the panel ----------------------------------------------------------------------------------------------------
const panel = {
  id: "dispatch",

  init(ctx) {
    this.ctx = ctx;
    this.s = null;
    this.inp = null;
    this.field = null;
    ctx.world.dispatchPanel = this;
  },

  open(world, args) {
    const a = typeof args === "string" ? { char: args } : args && typeof args === "object" ? args : {};
    const list = spaceList(world);
    const sp = currentSpace(world, list);
    world.castReserved = readReserved(world, Date.now());
    this.s = {
      tab: TABS.indexOf(a.tab) >= 0 ? a.tab : "orders", row: a.char ? ROWS.indexOf("task") : 1, troopSel: 0,
      form: { char: a.char || "next", space: sp ? String(sp.id) : null, title: "", task: "", mode: "normal", folder: "" },
      editing: null, msg: null, lastEnter: 0, lastSubmit: 0, from: a.from || null,
    };
  },

  close() {
    if (this.s && this.s.editing) this.s.editing = null;
    this.s = null;
  },

  focusTarget() {
    return this.s && this.s.editing ? this.field : null;
  },

  // ---- what the form offers now ---------------------------------------------------------------------------------
  choices(world) {
    const A = this.ctx.assets;
    const s = this.s;
    const spaces = spaceList(world);
    let sp = spaces.find((x) => String(x.id) === s.form.space) || null;
    if (!sp) sp = currentSpace(world, spaces);
    const key = sp ? projectKey(sp, world.settings) : null;
    const free = key != null ? freeResidents(world, A, key) : [];
    const chars = ["next"].concat(free);
    return { spaces, sp, key, free, chars };
  },

  /** The character the form would send off now: "next" resolved, or the chosen one when it is still free. */
  pick(world, c) {
    const s = this.s;
    if (s.form.char === "next") return c.free[0] || null;
    return c.free.indexOf(s.form.char) >= 0 ? s.form.char : null;
  },

  // ---- keys -------------------------------------------------------------------------------------------------------
  key(e, world) {
    const s = this.s;
    if (!s) return false;
    if (s.editing) return this.editKey(e, world);
    const act = ["up", "down", "left", "right", "interact", "back", "terminal"].indexOf(e.action) >= 0 ? e.action : RAW[e.key] || e.action;
    if (act === "back") return false;                  // the engine closes the panel
    if (e.held && act !== "up" && act !== "down") return true;
    if (act === "commands") {                          // O again: closed (like H for the help)
      this.ctx.closePanel();
      return true;
    }
    if (e.key === "enter" && Date.now() - (s.lastSubmit || 0) < 300) {   // the Enter that saved a text field
      s.lastSubmit = 0;
      return true;
    }
    if (s.tab === "troop") return this.troopKey(world, act);
    const n = ROWS.length;
    const row = ROWS[s.row];
    if (act === "up") s.row = (s.row + n - 1) % n;
    else if (act === "down") s.row = (s.row + 1) % n;
    else if (act === "left" || act === "right") this.change(world, row, act === "left" ? -1 : 1);
    else if (act === "interact") {
      if (row === "go") this.go(world);
      else if (TEXT_ROWS.indexOf(row) >= 0) this.startEdit(world, row);
      else this.change(world, row, 1);
    }
    if (act !== "interact" || row !== "go") s.msg = null;
    return true;
  },

  change(world, row, dir) {
    const s = this.s;
    const c = this.choices(world);
    const step = (list, v) => {
      if (!list.length) return v;
      const i = list.indexOf(v);
      return list[((i < 0 ? 0 : i + dir) + list.length) % list.length];
    };
    if (row === "tab") s.tab = step(TABS, s.tab);
    else if (row === "char") s.form.char = step(c.chars, s.form.char);
    else if (row === "space") {
      s.form.space = step(c.spaces.map((x) => String(x.id)), s.form.space);
      if (s.form.char !== "next" && this.choices(world).free.indexOf(s.form.char) < 0) s.form.char = "next";
    } else if (row === "mode") s.form.mode = step(MODE_LIST, s.form.mode);
  },

  troopKey(world, act) {
    const s = this.s;
    const figs = this.troop(world);
    if (act === "left" || act === "right") {
      s.tab = "orders";
      s.row = 0;
      return true;
    }
    if (!figs.length) return true;
    if (act === "up") s.troopSel = (s.troopSel + figs.length - 1) % figs.length;
    else if (act === "down") s.troopSel = (s.troopSel + 1) % figs.length;
    else if (act === "interact") this.teleportTo(world, figs[Math.min(s.troopSel, figs.length - 1)].fig);
    else if (act === "terminal") {
      const f = figs[Math.min(s.troopSel, figs.length - 1)];
      if (f.agent) {
        this.ctx.closePanel();
        world.actions.openTerminal(f.agent, "world");
      }
    }
    return true;
  },

  // ---- text fields --------------------------------------------------------------------------------------------------
  ensureInput() {
    if (this.inp) return;
    this.inp = InputState.new({});
    this.field = trackInput(this.inp);
    this.inp.on("submit", (e, cx) => {
      if (!this.s || !this.s.editing || Date.now() - this.s.lastEnter < 300) return;
      this.commitEdit(this.ctx.world);
      this.s.lastSubmit = Date.now();
      this.ctx.settle(cx);
    });
  },

  startEdit(world, row) {
    this.ensureInput();
    const s = this.s;
    s.editing = row;
    try {
      this.inp.set_value(s.form[row] || "");
      this.inp.focus();
    } catch {}
    this.ctx.after(50, () => {
      if (this.s === s && s.editing) try { this.inp.focus(); } catch {}
    });
  },

  commitEdit(world) {
    const s = this.s;
    if (!s || !s.editing) return;
    let v = "";
    try {
      v = String(this.inp.value() || "");
    } catch {}
    s.form[s.editing] = s.editing === "task" ? v : v.replace(/\s+/g, " ").trim();
    s.editing = null;
    s.lastEnter = Date.now();
    this.ctx.focusMap();
  },

  editKey(e, world) {
    const s = this.s;
    if (e.held) return true;
    if (e.key === "enter") {
      if (Date.now() - s.lastEnter > 300) this.commitEdit(world);
    } else if (e.key === "escape") {
      s.editing = null;
      this.ctx.focusMap();
    }
    return true;                                       // letters belong to the field
  },

  // ---- send off --------------------------------------------------------------------------------------------------
  go(world) {
    const s = this.s;
    const A = this.ctx.assets;
    const D = this.ctx.strings.dispatch;
    const c = this.choices(world);
    if (!c.sp) {
      s.msg = D.noSpace;
      return;
    }
    const task = String(s.form.task || "").trim() ? s.form.task : "";
    if (!task) {
      s.msg = D.noTask;
      return;
    }
    const char = this.pick(world, c);
    if (!char) {
      s.msg = D.noFree;
      return;
    }
    const title = s.form.title ? taskName(s.form.title) : taskName(task);
    const name = charName(world, A, char, c.key);
    const opts = {
      char, name, prompt: task, task: title, persona: personaOf(world, A, c.key, char), space: String(c.sp.id),
      folder: s.form.folder || c.sp.folder || null, mode: s.form.mode,
    };
    const esc = world.escort;
    const here = c.key === world.projectKey;
    this.ctx.closePanel();
    if (esc && here) esc.via(char);
    if (esc) esc.started({ char, name, space: opts.space, project: c.key, title, task, mode: opts.mode, folder: opts.folder });
    const fail = esc ? esc.takeFail() : null;           // debug:dispatch:fail: the next start fails (tests)
    Promise.resolve(world.actions.startAgent(opts)).then((res) => {
      const r = fail ? { ok: false, error: fail, reason: null } : res;
      if (esc) esc.result(char, r);
      if (r && r.ok) return;
      if (esc) esc.cancelVia(char);
      const S = this.ctx.strings;
      const own = r && r.reason && S.dialog.errors ? S.dialog.errors[r.reason] : null;
      message(world, D.startFailed(name, own || (r && r.error) || "?"));
    });
  },

  // ---- troop -----------------------------------------------------------------------------------------------------
  troop(world) {
    const A = this.ctx.assets;
    const leader = world.theme ? world.theme.leader : null;
    const out = [];
    for (const fig of world.figures.values()) {
      if (!fig.castFig) continue;
      const agent = agentOfFig(world, fig);
      out.push({ fig, agent, name: fig.name || charName(world, A, fig.charId), state: stateOf(agent),
        leader: fig.charId === leader, task: agent ? agent.task || null : null });
    }
    out.sort((a, b) => (b.leader - a.leader) || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
    return out;
  },

  teleportTo(world, fig) {
    const A = this.ctx.assets;
    const map = mapOf(world, A, fig.mapId);
    if (!map || !world.teleport) return;
    const at = standTile(world, fig);
    const pl = world.player;
    const tile = besideTile(map, at, pl.mapId === fig.mapId ? pl.tile : null, takenTiles(world, fig.mapId, fig));
    if (!tile) return;
    this.ctx.closePanel();
    world.teleport(tile, fig.mapId, faceTo(tile, at));
  },

  // ---- drawing ---------------------------------------------------------------------------------------------------
  labels(world, S) {
    const s = this.s;
    const D = S.dispatch;
    const A = this.ctx.assets;
    const c = this.choices(world);
    const val = (row) => {
      const f = s.form;
      if (row === "char") return f.char === "next" ? D.next(c.free[0] ? charName(world, A, c.free[0], c.key) : null) : charName(world, A, f.char, c.key);
      if (row === "space") return c.sp ? c.sp.name || String(c.sp.id) : D.noSpace;
      if (row === "mode") return D.modes[f.mode] || f.mode;
      if (row === "folder") return f.folder || D.folderDefault(c.sp ? c.sp.folder || null : null);
      if (row === "title") return f.title || (f.task ? taskName(f.task) : D.empty);
      if (row === "task") return f.task ? f.task.replace(/\n/g, " ⏎ ") : D.empty;
      return "";
    };
    return { c, val };
  },

  render(world, r) {
    const s = this.s;
    if (!s) return null;
    const sk = r.skin, S = r.strings, D = S.dispatch, a = r.u.a;
    const w = sk.panelWidth(r.viewArt, PANEL_W);
    const tabs = h_flex().gap(a(sk.fontPx)).children(TABS.map((t) => {
      const on = s.tab === t;
      const focus = s.tab === "orders" ? s.row === 0 : false;
      return div().px(a(sk.fontPx / 4)).border(a(1)).border_color(on ? sk.colors.accent : sk.colors.panel_border)
        .bg(on ? sk.alpha(sk.colors.accent, focus ? 0.4 : 0.2) : sk.alpha(sk.colors.panel, 0))
        .text_color(on ? sk.colors.text : sk.colors.dim).child(D.tabs[t]);
    }));
    const kids = [tabs];
    if (s.tab === "orders") {
      const { val } = this.labels(world, S);
      const rows = ROWS.slice(1).map((row) => {
        const sel = ROWS[s.row] === row;
        if (row === "go") return sk.button(D.go, { id: "dispatch-go", selected: sel });
        let value;
        if (s.editing === row) value = sk.input(this.inp).flex_1();
        else value = div().flex_1().text_color(sel ? sk.colors.text : sk.colors.dim).child(String(val(row)));
        return h_flex().gap(a(sk.fontPx / 2)).px(a(sk.fontPx / 4)).bg(sel ? sk.alpha(sk.colors.accent, 0.3) : sk.alpha(sk.colors.panel, 0))
          .child(div().w(a(sk.fontPx * 9)).text_color(sk.colors.dim).child(D.rows[row])).child(value);
      });
      kids.push(v_flex().id("dispatch-rows").gap(a(sk.fontPx / 8)).children(rows));
      if (s.msg) kids.push(sk.text(s.msg, { color: sk.colors.warn, wrap: true }));
      kids.push(sk.keyHints(s.editing ? [sk.text(D.editHint, { dim: true })] : [
        sk.keyHint(menuKey(world, S, "updown"), S.keySelect),
        sk.keyHint(S.start.leftRight, D.keys.change),
        sk.keyHint(menuKey(world, S, "interact"), ROWS[s.row] === "go" ? D.keys.go : D.keys.edit),
        sk.keyHint(menuKey(world, S, "back"), S.keyBack),
      ]));
    } else {
      const figs = this.troop(world);
      if (!figs.length) kids.push(sk.text(D.troopEmpty, { dim: true }));
      else {
        const sel = Math.min(s.troopSel, figs.length - 1);
        kids.push(sk.list(figs.map((f) => D.troopRow(f.name, f.leader && f.state === "free" ? D.states.leader : D.states[f.state], f.task)), sel, { id: "dispatch-troop" }));
      }
      kids.push(sk.keyHints([
        sk.keyHint(menuKey(world, S, "updown"), S.keySelect),
        sk.keyHint(menuKey(world, S, "interact"), D.keys.teleport),
        sk.keyHint(keyName((world.keys && world.keys.terminal && world.keys.terminal[0]) || "t", S), D.keys.terminal),
        sk.keyHint(menuKey(world, S, "back"), S.keyBack),
      ]));
    }
    const box = sk.panel(kids, { id: "panel-dispatch", title: D.title, w });
    return div().id("panel-dispatch-box").absolute().left(0).top(0).size_full().flex().items_center().justify_center().child(box);
  },

  dump(world) {
    const s = this.s;
    if (!s) return { open: false };
    const S = this.ctx.strings;
    const { c, val } = this.labels(world, S);
    const troop = this.troop(world).map((f) => ({ fig: f.fig.id, name: f.name, state: f.state, leader: f.leader, task: f.task,
      agent: f.agent ? f.agent.address : null }));
    return {
      open: true, tab: s.tab, row: ROWS[s.row], rows: ROWS.slice(), form: Object.assign({}, s.form), editing: s.editing,
      field: s.editing && this.inp ? this.inp.value() : null, msg: s.msg,
      choices: { char: c.chars.slice(), space: c.spaces.map((x) => String(x.id)), mode: MODE_LIST.slice() },
      free: c.free.slice(), char: this.pick(world, c), space: c.sp ? String(c.sp.id) : null, project: c.key,
      labels: Object.fromEntries(ROWS.slice(1, -1).map((row) => [row, String(val(row))])),
      troop, troop_sel: s.troopSel,
    };
  },
};

export default panel;

// ---- the escort: via the leader, follow me ---------------------------------------------------------------------------
export const escortSystem = {
  id: "dispatch",

  init(ctx) {
    this.ctx = ctx;
    this.follows = new Map();     // fig id -> project key (figures of another project share resident ids)
    this.vias = new Map();        // fig id -> { leader, since, phase: "go" | "wait", at, target, project }
    this.reservedAt = 0;
    this.targets = new Map();     // fig id -> { at, map } of a follower
    this.events = [];
    this.lastStart = null;
    this.talk = null;             // { fig, since } the dialog waits for the leader's agent to open her terminal
    this.failNext = null;         // debug:dispatch:fail:<text>: the next send-off counts as failed with that text
    const world = ctx.world;
    world.goalOverride = (w, fig, goal, env) => this.override(w, fig, goal, env);
    world.escort = {
      follow: (id, on) => this.setFollow(world, id, on),
      following: (id) => this.follows.get(id) === world.projectKey,
      via: (id) => this.startVia(world, id),
      cancelVia: (id) => this.endVia(world, id, "cancel"),
      started: (info) => {
        this.lastStart = Object.assign({ t: Date.now(), ok: null, error: null, terminal: null }, info);
      },
      result: (char, r) => {
        if (this.lastStart && this.lastStart.char === char) {
          this.lastStart.ok = !!(r && r.ok);
          this.lastStart.error = r && !r.ok ? r.error || r.reason || "?" : null;
          this.lastStart.terminal = r && r.terminal ? r.terminal : null;
        }
      },
      talk: (figId) => {
        this.talk = { fig: figId, since: Date.now(), project: world.projectKey };
      },
      talking: (figId) => !!(this.talk && this.talk.fig === figId && this.talk.project === world.projectKey),
      takeFail: () => {
        const f = this.failNext;
        this.failNext = null;
        return f || null;
      },
    };
  },

  note(world, type, data) {
    push(this.events, Object.assign({ t: Date.now(), type }, data));
    this.ctx.emit(type, data);
  },

  key(e, world) {
    if (e.action !== "commands") return false;
    if (!e.held) this.ctx.openPanel("dispatch");
    return true;
  },

  setFollow(world, id, on) {
    const fig = world.figures.get(id);
    if (on && fig) this.follows.set(id, world.projectKey);
    else this.follows.delete(id);
    this.targets.delete(id);
    this.note(world, "dispatch.follow", { fig: id, on: !!(on && fig) });
    world.dirty = true;
    return this.follows.has(id);
  },

  startVia(world, id) {
    const leader = world.theme ? world.theme.leader : null;
    const fig = world.figures.get(id);
    if (!fig || !leader || id === leader || !world.figures.get(leader)) return false;
    this.vias.set(id, { leader, since: Date.now(), phase: "go", at: null, target: null, project: world.projectKey });
    this.note(world, "dispatch.via", { fig: id, phase: "start", leader });
    return true;
  },

  endVia(world, id, why) {
    if (!this.vias.has(id)) return;
    this.vias.delete(id);
    this.note(world, "dispatch.via", { fig: id, phase: why });
  },

  tick(world, now) {
    // entries of another project end: its figures are rebuilt with the same resident ids (Spec 04 §10: following
    // stays within the maps and interiors of the project)
    for (const [id, key] of [...this.follows]) {
      if (!world.figures.get(id) || key !== world.projectKey) {
        this.follows.delete(id);
        this.targets.delete(id);
      }
    }
    for (const [id, v] of [...this.vias]) {
      if (!world.figures.get(id) || v.project !== world.projectKey || now - v.since > VIA_MAX_MS) this.endVia(world, id, "cancel");
    }
    if (world.panel && world.panel.id === "dispatch" && now - this.reservedAt >= RESERVED_MS) {
      this.reservedAt = now;
      world.castReserved = readReserved(world, now);
    }
    // "talk to her": her terminal once her agent is there (the dialog stays open meanwhile)
    const t = this.talk;
    if (t && t.project !== world.projectKey) this.talk = null;
    else if (t) {
      const fig = world.figures.get(t.fig);
      const agent = agentOfFig(world, fig);
      if (agent && !agent.starting) {
        this.talk = null;
        if (world.panel && world.panel.id === "dialog" && !world.overlay) world.actions.openTerminal(agent, "dialog");
      } else if (now - t.since > VIA_MAX_MS) this.talk = null;
    }
  },

  // ---- goals ------------------------------------------------------------------------------------------------------
  override(world, fig, goal, env) {
    const now = env && env.now != null ? env.now : Date.now();
    const v = this.vias.get(fig.id);
    if (v && v.project === world.projectKey) {
      const g = this.viaGoal(world, fig, goal, env, v, now);
      if (g) return g;
    }
    if (this.follows.has(fig.id) && this.follows.get(fig.id) === world.projectKey) return this.followGoal(world, fig, goal, env);
    return null;
  },

  walkGoal(goal, at, map) {
    return Object.assign({}, goal, {
      state: "walking", stay: false, at: [at[0], at[1]], map, kind: null, place: null, spot: null, face: null,
      speed: goal.speed || 3, target: { at: [at[0], at[1]], map, intent: "escort", anim: "idle" },
    });
  },

  standGoal(fig, goal, face) {
    const st = !goal.state || goal.state === "walking" ? (fig.agentId ? "working" : "home") : goal.state;
    const keep = ["needs_you", "error", "done"].indexOf(goal.state) >= 0;
    return Object.assign({}, goal, { state: st, stay: false, at: null, map: null, place: null, spot: null, face,
      anim: keep ? goal.anim : "idle", target: null });
  },

  taken(world, mapId, fig, extra) {
    const t = takenTiles(world, mapId, fig);
    if (extra) t.add(extra[0] + "," + extra[1]);
    return t;
  },

  viaGoal(world, fig, goal, env, v, now) {
    const leader = world.figures.get(v.leader);
    if (!leader || leader === fig) {
      this.endVia(world, fig.id, "cancel");
      return null;
    }
    const lt = standTile(world, leader);
    if (v.phase === "wait") {
      if (now - v.at >= VIA_WAIT_MS) {
        this.endVia(world, fig.id, "done");
        return null;
      }
      return this.standGoal(fig, goal, faceTo(fig.tile, lt));
    }
    // briefed: standing next to her, or on the tile chosen for that (besideTile falls back to a free tile up to 3
    // tiles away when all four beside her are taken)
    const onTarget = v.target && v.map === leader.mapId && cheb(v.target, lt) <= BESIDE_MAX && isTile(fig.tile)
      && fig.tile[0] === v.target[0] && fig.tile[1] === v.target[1];
    const beside = cheb(fig.tile, lt) <= 1 && !(fig.tile[0] === lt[0] && fig.tile[1] === lt[1]);
    if (fig.mapId === leader.mapId && !fig.leg && (beside || onTarget)) {
      v.phase = "wait";
      v.at = now;
      this.note(world, "dispatch.via", { fig: fig.id, phase: "briefed", leader: v.leader });
      return this.standGoal(fig, goal, faceTo(fig.tile, lt));
    }
    const map = mapOf(world, this.ctx.assets, leader.mapId);
    if (!map) return null;
    const pl = world.player;
    const ptile = pl && (pl.mapId || world.mapId) === leader.mapId && isTile(pl.tile) ? pl.tile : null;
    const onPlayer = v.target && ptile && v.target[0] === ptile[0] && v.target[1] === ptile[1];
    if (!(v.target && v.map === leader.mapId && cheb(v.target, lt) <= BESIDE_MAX && map.grid.free(v.target[0], v.target[1]) && !onPlayer)) {
      const from = fig.mapId === leader.mapId ? fig.tile : null;
      v.target = besideTile(map, lt, from, this.taken(world, leader.mapId, fig, ptile));
      v.map = leader.mapId;
    }
    if (!v.target) {
      this.endVia(world, fig.id, "cancel");
      return null;
    }
    return this.walkGoal(goal, v.target, leader.mapId);
  },

  followGoal(world, fig, goal, env) {
    const pl = world.player;
    const pmap = pl.mapId || world.mapId;
    const pt = pl.tile;
    const maps = env && Array.isArray(env.map) ? env.map : [];
    if (!isTile(pt) || !maps.some((m) => m && m.id === pmap)) return null;    // not on a map of this project
    const onPlayer = isTile(fig.tile) && fig.tile[0] === pt[0] && fig.tile[1] === pt[1];
    if (fig.mapId === pmap && !fig.leg && isTile(fig.tile) && !onPlayer && cheb(fig.tile, pt) <= FOLLOW_NEAR) {
      this.targets.delete(fig.id);
      return this.standGoal(fig, goal, faceTo(fig.tile, pt));
    }
    const map = mapOf(world, this.ctx.assets, pmap);
    if (!map || !map.grid) return null;
    let t = this.targets.get(fig.id);
    const others = this.taken(world, pmap, fig, pt);
    const okT = (x) => x && x.map === pmap && cheb(x.at, pt) <= FOLLOW_RING && cheb(x.at, pt) >= 1 && map.grid.free(x.at[0], x.at[1]);
    if (!okT(t)) {
      const at = this.nearPlayer(map, pt, fig.mapId === pmap ? fig.tile : pt, others, env);
      t = at ? { at, map: pmap } : null;
      if (t) this.targets.set(fig.id, t);
      else this.targets.delete(fig.id);
    }
    if (!t) return this.standGoal(fig, goal, fig.dir || null);
    return this.walkGoal(goal, t.at, pmap);
  },

  /** A free tile FOLLOW_RING (then 1, then 3) tiles from the player, not a door, not another figure's tile or target
   *  (env.taken, map-qualified keys), the one nearest to `from`. */
  nearPlayer(map, pt, from, others, env) {
    const doors = doorTiles(map);
    const res = env && env.taken && typeof env.taken.get === "function" ? env.taken : null;
    for (const r of [FOLLOW_RING, 1, FOLLOW_RING + 1]) {
      const cands = [];
      for (let dy = -r; dy <= r; dy++) {
        for (let dx = -r; dx <= r; dx++) {
          if (Math.max(Math.abs(dx), Math.abs(dy)) !== r) continue;
          const x = pt[0] + dx, y = pt[1] + dy, k = x + "," + y;
          if (!map.grid.free(x, y) || doors.has(k) || others.has(k)) continue;
          if (res && res.has(spotKey([x, y], map.id))) continue;
          cands.push([x, y]);
        }
      }
      if (cands.length) {
        const d = (t) => Math.abs(t[0] - from[0]) + Math.abs(t[1] - from[1]);
        cands.sort((a, b) => d(a) - d(b) || a[1] - b[1] || a[0] - b[0]);
        return cands[0];
      }
    }
    return null;
  },

  commands: {
    "debug:dispatch"(arg, world) {
      const i = String(arg).indexOf(":");
      const verb = i < 0 ? String(arg) : String(arg).slice(0, i);
      const rest = i < 0 ? "" : decodeURIComponent(String(arg).slice(i + 1));
      const p = world.panel && world.panel.id === "dispatch" ? world.dispatchPanel : null;
      if (verb === "fail") {
        this.failNext = rest || "test failure";
        return;
      }
      if (verb === "follow" || verb === "unfollow") {
        if (!world.figures.get(rest)) throw new Error(`debug:dispatch:${verb}: no figure ${rest}`);
        this.setFollow(world, rest, verb === "follow");
        return;
      }
      if (!p || !p.s) throw new Error(`debug:dispatch:${verb}: the command menu is not open`);
      if (verb === "set") {
        const o = JSON.parse(rest);
        for (const k of Object.keys(o)) if (k in p.s.form) p.s.form[k] = o[k] == null ? "" : String(o[k]);
      } else if (verb === "go") p.go(world);
      else if (verb === "tab") {
        if (TABS.indexOf(rest) < 0) throw new Error(`debug:dispatch:tab needs orders or troop: ${rest}`);
        p.s.tab = rest;
      } else if (verb === "edit") {
        if (TEXT_ROWS.indexOf(rest) < 0) throw new Error(`debug:dispatch:edit needs title, task or folder: ${rest}`);
        p.s.row = ROWS.indexOf(rest);
        p.startEdit(world, rest);
      } else throw new Error(`debug:dispatch needs set, go, tab, edit, follow or unfollow: ${arg}`);
      world.dirty = true;
    },
  },

  dump(world) {
    return {
      follow: [...this.follows.keys()].sort(),
      follow_targets: Object.fromEntries([...this.targets].map(([k, v]) => [k, v])),
      via: [...this.vias].map(([fig, v]) => ({ fig, leader: v.leader, phase: v.phase, target: v.target, since: v.since })),
      escort: Object.fromEntries([...world.figures.values()].filter((f) => f.escort).map((f) => [f.id, f.escort])),
      last_start: this.lastStart, talk: this.talk, events: this.events.slice(-12),
    };
  },
};

// ---- the dialog view's items of this package ------------------------------------------------------------------------
/** A menu item of the dialog view (ui/dialog.js choose): true when handled here. */
export function dialogMenu(dlg, world, item, fig, agent, e) {
  if (["order", "commands", "talk", "follow", "unfollow"].indexOf(item) < 0) return false;
  const s = dlg.s;
  s.menu = false;
  const S = dlg.ctx.strings;
  const name = dlg.nameOf(world, fig);
  if (item === "order") {
    dlg.ctx.openPanel("dispatch", { char: fig ? fig.charId : null, from: "dialog" });
  } else if (item === "commands") {
    dlg.ctx.openPanel("dispatch", { from: "dialog" });
  } else if (item === "follow" || item === "unfollow") {
    if (world.escort && fig) world.escort.follow(fig.id, item === "follow");
    s.ack = { text: item === "follow" ? S.dispatch.following(name) : S.dispatch.unfollowed(name), until: Date.now() + 2500 };
    s.talkUntil = Date.now() + 2500;
  } else if (item === "talk") {
    if (agent) {
      dlg.openTerminal(world, e);
      return true;
    }
    if (world.escort && fig && world.escort.talking(fig.id)) {   // her start is under way: no second one
      s.ack = { text: S.dispatch.leaderStarting(name), until: Date.now() + 2500 };
      world.dirty = true;
      return true;
    }
    const A = dlg.ctx.assets;
    const sp = dlg.spaceFor(world);
    const key = sp ? projectKey(sp, world.settings) : null;
    if (world.escort && fig) world.escort.talk(fig.id);
    s.ack = { text: S.dispatch.leaderStarting(name), until: Date.now() + 2500 };
    // the tag of the leader: her role from the theme in the interface language (as tools/clankshire leader start)
    const c = A.character(fig.charId, world.theme) || {};
    const role = c.role && typeof c.role === "object" ? c.role[getLang()] || c.role.en : c.role;
    dlg.track(world, world.actions.startAgent({
      char: fig.charId, name, persona: personaOf(world, A, key, fig.charId), space: sp ? sp.id : null,
      folder: sp ? sp.folder || null : null, leader: true, task: typeof role === "string" && role ? role : name,
    }));
  }
  world.dirty = true;
  return true;
}
