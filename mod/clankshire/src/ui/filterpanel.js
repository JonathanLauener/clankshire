// filterpanel.js - the panel "filter" (package C3; Spec 04 §8, Spec 02 §9). Key filter (default F) in the world
// (systems/filter.js) and in the overview map (then Esc and F come back to the overview).
//
// Lines: Projects (several), State (needs me = blocked or error, working, done, free), Activity, Character (several
// each), Text, "Show blocked always" (default on), Save as template (slot 1–3). Every change takes effect at once
// (world.filterApi.set: dims, notices, counters, overview; saved in client.json "filter").
// Keys: up/down (W/S, arrows) a line · left/right (A/D, arrows) the option within a list line, the switch, the
// template slot · interact (E/Enter) switches the option on or off, writes the text (text field: Enter keeps, Esc
// cancels), flips the switch, saves the template · 1, 2, 3 load a template (fixed keys of this panel, Spec 04 §8), as
// do Z, U, I (the actions answer1-3, K1) · 0 or X (mark_read) clears the filter · back (Esc) or filter (F) closes (or
// goes back to the overview). H opens the help, but not over the text field (a letter there).
// The options: the projects of the session (systems/projects.js rowsOf), the four states, the eight activities
// (pure/model.js ACTIVITIES, named by the theme's activity words), the characters of the assignment over all projects
// (world.cast) and of the current figures; a value of the filter that is no option now stays listed.
// Dump (panel): row, rows, cursor, options { field: [{ id, label, on }] }, filter, templates, editing, field, msg, from.
import { div } from "gpui-kit";
import { v_flex, h_flex, InputState } from "gpui-base";
import { trackInput, buildKeymap } from "../input.js";
import { menuKey } from "./settings.js";
import { keyName } from "../strings.js";
import { ACTIVITIES } from "../pure/model.js";
import { rowsOf } from "../systems/projects.js";
import { STATES, TEMPLATES, LIST_FIELDS, normFilter } from "../systems/filter.js";

export const PANEL_W = 420;          // drawing pixels
export const ROWS = ["projects", "states", "activities", "chars", "text", "keepBlocked", "template"];
const LOAD_KEYS = ["1", "2", "3"];  // fixed keys of this panel (Spec 04 §8) ...
const CLEAR_KEY = "0";
// ... and, because digits lie on layer 1 of the user's keyboard (Spec 04 §1 K1: every action has a key without a
// layer change), the actions whose keys are 1/Z, 2/U, 3/I and X in the world (input.js DEFAULT_KEYS: the answers and
// "mark read"; rebound in the key menu, they follow). Inside this panel nothing else uses those keys.
const LOAD_ACTIONS = ["answer1", "answer2", "answer3"];
const CLEAR_ACTION = "mark_read";

function isObj(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

const panel = {
  id: "filter",

  init(ctx) {
    this.ctx = ctx;
    this.s = null;
    this.inp = null;
    this.field = null;
    ctx.world.filterPanel = this;
  },

  open(world, args) {
    const a = isObj(args) ? args : {};
    this.s = { row: 0, cur: { projects: 0, states: 0, activities: 0, chars: 0 }, slot: 0, editing: false, msg: null,
      from: a.from || null, agent: a.agent || null, keys: 0, lastEnter: 0 };
  },

  close() {
    const s = this.s;
    this.s = null;
    if (s && s.editing) this.ctx.focusMap();
  },

  focusTarget() {
    return this.s && this.s.editing ? this.field : null;
  },

  api(world) {
    return world.filterApi || null;
  },

  filter(world) {
    const api = this.api(world);
    return api ? api.get() : normFilter(world.filter);
  },

  // ---- options ---------------------------------------------------------------------------------------------------
  options(world, field) {
    const S = this.ctx.strings, A = this.ctx.assets;
    const f = this.filter(world);
    const out = [];
    const add = (id, label) => {
      if (id == null || out.some((o) => o.id === id)) return;
      out.push({ id: String(id), label: String(label ?? id) });
    };
    if (field === "projects") {
      let rows = [];
      try {
        rows = rowsOf(world, A);
      } catch {}
      for (const p of rows) add(p.key, p.name);
      for (const ag of world.agents || []) add(ag.project, ag.spaceName || ag.project);
    } else if (field === "states") {
      for (const st of STATES) add(st, S.filter.states[st]);
    } else if (field === "activities") {
      const words = (world.theme && world.theme.activity_words) || {};
      for (const act of ACTIVITIES) add(act, words[act] || act);
    } else if (field === "chars") {
      const name = (id) => {
        try {
          return (A && A.character(id, world.theme).name) || id;
        } catch {
          return id;
        }
      };
      const cast = world.cast || {};
      const ids = [];
      for (const ag of world.agents || []) {
        const c = (cast.byAddress && cast.byAddress[ag.address]) || ag.char;
        if (c && ids.indexOf(c) < 0) ids.push(c);
      }
      for (const fig of world.figures.values()) if (!fig.test && fig.charId && ids.indexOf(fig.charId) < 0) ids.push(fig.charId);
      ids.sort();
      for (const id of ids) add(id, name(id));
    }
    for (const v of f[field] || []) add(v, v);                // a value of the filter that is no option now
    return out.map((o) => Object.assign(o, { on: (f[field] || []).indexOf(o.id) >= 0 }));
  },

  set(world, patch, why) {
    const api = this.api(world);
    if (!api) return;
    api.set(Object.assign(this.filter(world), patch), why);
  },

  toggle(world, field) {
    const s = this.s;
    const opts = this.options(world, field);
    if (!opts.length) return;
    const i = Math.min(s.cur[field], opts.length - 1);
    const o = opts[i];
    const list = this.filter(world)[field].slice();
    const k = list.indexOf(o.id);
    if (k >= 0) list.splice(k, 1);
    else list.push(o.id);
    this.set(world, { [field]: list }, "panel");
  },

  // ---- text field ------------------------------------------------------------------------------------------------
  ensureInput() {
    if (this.inp) return;
    this.inp = InputState.new({});
    this.field = trackInput(this.inp);
  },

  startEdit(world) {
    const s = this.s;
    this.ensureInput();
    s.editing = true;
    try {
      this.inp.set_value(this.filter(world).text || "");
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
    s.editing = false;
    s.lastEnter = Date.now();
    this.set(world, { text: v.replace(/\s+/g, " ").trim() }, "panel");
    this.ctx.focusMap();
  },

  /** debug:filter:type:<text> (tests): the text into the filter's text line, kept at once. */
  type(world, text) {
    const s = this.s;
    if (!s) return false;
    s.row = ROWS.indexOf("text");
    if (!s.editing) this.startEdit(world);
    try {
      this.inp.set_value(String(text));
    } catch {
      return false;
    }
    this.commitEdit(world);
    return true;
  },

  // ---- keys ------------------------------------------------------------------------------------------------------
  back(world) {
    const s = this.s;
    if (s && s.from === "overview") this.ctx.openPanel("overview", { agent: s.agent });
    else this.ctx.closePanel();
  },

  key(e, world) {
    const s = this.s;
    if (!s) return false;
    if (s.editing) {
      if (e.held) return true;
      if (e.key === "enter") this.commitEdit(world);
      else if (e.key === "escape") {
        s.editing = false;
        this.ctx.focusMap();
      }
      return true;                                              // letters belong to the field
    }
    const dir = ["up", "down", "left", "right"].indexOf(e.key) >= 0 ? e.key
      : ["up", "down", "left", "right"].indexOf(e.action) >= 0 ? e.action : null;
    if (e.held && dir !== "up" && dir !== "down") return true;
    s.keys++;
    world.dirty = true;
    const api = this.api(world);
    const k = String(e.key || "");
    if (k === "enter" && Date.now() - s.lastEnter < 300) return true;   // the Enter that kept the text
    const slot = LOAD_KEYS.indexOf(k) >= 0 ? Number(k) : LOAD_ACTIONS.indexOf(e.action) + 1;
    if (slot > 0) {
      const ok = api ? api.load(slot) : false;
      s.msg = { key: ok ? "loaded" : "empty", n: slot };
      return true;
    }
    if (k === CLEAR_KEY || e.action === CLEAR_ACTION) {
      if (api) api.clear();
      s.msg = { key: "cleared" };
      return true;
    }
    if (e.action === "back" || e.action === "filter") {
      this.back(world);
      return true;
    }
    if (e.action === "help") return false;
    const row = ROWS[s.row];
    if (dir === "up" || dir === "down") {
      s.row = (s.row + (dir === "up" ? ROWS.length - 1 : 1)) % ROWS.length;
      s.msg = null;
      return true;
    }
    const step = dir === "left" ? -1 : dir === "right" ? 1 : 0;
    const ok = e.action === "interact";
    if (LIST_FIELDS.indexOf(row) >= 0) {
      const n = this.options(world, row).length;
      if (step && n) s.cur[row] = ((s.cur[row] + step) % n + n) % n;
      else if (ok) this.toggle(world, row);
    } else if (row === "text") {
      if (ok) this.startEdit(world);
    } else if (row === "keepBlocked") {
      if (ok || step) this.set(world, { keepBlocked: !this.filter(world).keepBlocked }, "panel");
    } else if (row === "template") {
      if (step) s.slot = ((s.slot + step) % TEMPLATES + TEMPLATES) % TEMPLATES;
      else if (ok && api) {
        api.save(s.slot + 1);
        s.msg = { key: "saved", n: s.slot + 1 };
      }
    }
    return true;
  },

  // ---- drawing ---------------------------------------------------------------------------------------------------
  /** The fixed key and the first other key of the action as the key menu has it ("1/Z"). */
  keysOf(world, S, fixed, action) {
    const keys = buildKeymap(world && world.settings ? world.settings.keys : null).keys[action] || [];
    const other = keys.find((x) => x !== fixed);
    return [fixed, other].filter(Boolean).map((x) => keyName(x, S)).join("/");
  },

  /** "1–3 or Z/U/I": the fixed digits and the letters the answers have in the key menu (none: the digits alone). */
  loadKeys(world, S) {
    const digits = `${keyName(LOAD_KEYS[0], S)}–${keyName(LOAD_KEYS[LOAD_KEYS.length - 1], S)}`;
    const km = buildKeymap(world && world.settings ? world.settings.keys : null).keys;
    const other = LOAD_ACTIONS.map((a, i) => (km[a] || []).find((x) => x !== LOAD_KEYS[i]));
    return other.every(Boolean) ? S.filter.or(digits, other.map((x) => keyName(x, S)).join("/")) : digits;
  },

  /** "0 or X": the fixed key and the key of mark_read. */
  clearKeys(world, S) {
    const km = buildKeymap(world && world.settings ? world.settings.keys : null).keys;
    const other = (km[CLEAR_ACTION] || []).find((x) => x !== CLEAR_KEY);
    return other ? S.filter.or(keyName(CLEAR_KEY, S), keyName(other, S)) : keyName(CLEAR_KEY, S);
  },

  msgText(F) {
    const m = this.s && this.s.msg;
    if (!m) return null;
    const t = F.msgs[m.key];
    return typeof t === "function" ? t(m.n) : t || null;
  },

  render(world, r) {
    const s = this.s;
    if (!s) return null;
    const sk = r.skin, c = sk.colors, a = (n) => r.u.a(n), S = r.strings, F = S.filter;
    const w = sk.panelWidth(r.viewArt, PANEL_W);
    this.width = w;
    const f = this.filter(world);
    const api = this.api(world);
    const tpl = api ? api.templates() : [];
    const line = (i, label, value) => {
      const sel = i === s.row;
      return v_flex().px(a(sk.fontPx / 4)).gap(a(sk.fontPx / 8))
        .bg(sel ? sk.alpha(c.accent, 0.3) : sk.alpha(c.panel, 0))
        .child(div().text_color(sel ? c.text : c.dim).child(label)).child(value);
    };
    const chips = (field, i) => {
      const opts = this.options(world, field);
      const sel = i === s.row;
      if (!opts.length) return div().text_color(c.dim).child(F.noOptions);
      return h_flex().flex_wrap().gap(a(sk.fontPx / 2)).children(opts.map((o, k) => {
        const cur = sel && k === Math.min(s.cur[field], opts.length - 1);
        return div().px(a(sk.fontPx / 4)).border(a(1)).border_color(cur ? c.accent : sk.alpha(c.panel, 0))
          .bg(o.on ? sk.alpha(c.accent, 0.35) : sk.alpha(c.panel, 0)).text_color(o.on ? c.text : c.dim)
          .child(`${o.on ? "■" : "□"} ${o.label}`);
      }));
    };
    const lines = [];
    ROWS.forEach((row, i) => {
      if (LIST_FIELDS.indexOf(row) >= 0) lines.push(line(i, F.rows[row], chips(row, i)));
      else if (row === "text") {
        const v = s.editing ? sk.input(this.inp) : div().text_color(f.text ? c.text : c.dim).child(f.text || F.textEmpty);
        lines.push(line(i, F.rows.text, v));
      } else if (row === "keepBlocked") {
        lines.push(line(i, F.rows.keepBlocked, div().child(f.keepBlocked ? F.on : F.off)));
      } else if (row === "template") {
        const slots = [];
        for (let k = 0; k < TEMPLATES; k++) {
          const cur = i === s.row && k === s.slot;
          slots.push(div().px(a(sk.fontPx / 4)).border(a(1)).border_color(cur ? c.accent : sk.alpha(c.panel, 0))
            .child(F.slot(k + 1, !!tpl[k])));
        }
        lines.push(line(i, F.rows.template, h_flex().gap(a(sk.fontPx / 2)).children(slots)));
      }
    });
    const msg = this.msgText(F);
    const box = sk.panel([
      ...lines,
      sk.text(msg || (api && api.active() ? F.activeHint : F.hint)(this.loadKeys(world, S), this.clearKeys(world, S)),
        { dim: !msg, color: msg ? c.warn : null, wrap: true }),
      sk.keyHints(s.editing ? [sk.text(F.editHint, { dim: true })] : [
        sk.keyHint(menuKey(world, S, "updown"), S.keySelect),
        sk.keyHint(S.start.leftRight, F.keys.option),
        sk.keyHint(menuKey(world, S, "interact"), F.keys.toggle),
        sk.keyHint(LOAD_KEYS.map((x, i) => this.keysOf(world, S, x, LOAD_ACTIONS[i])).join(" "), F.keys.load),
        sk.keyHint(this.keysOf(world, S, CLEAR_KEY, CLEAR_ACTION), F.keys.clear),
        sk.keyHint(menuKey(world, S, "back"), s.from === "overview" ? S.keyBack : S.keyClose),
      ]),
    ], { id: "panel-filter", title: F.title, w });
    return div().id("panel-filter-box").absolute().left(0).top(0).size_full().flex().flex_col().items_center()
      .justify_center().child(box);
  },

  dump(world) {
    const s = this.s;
    if (!s) return { kind: "filter", open: false };
    const options = {};
    for (const fld of LIST_FIELDS) options[fld] = this.options(world, fld);
    const api = this.api(world);
    let field = null;
    try {
      field = s.editing && this.inp ? this.inp.value() : null;
    } catch {}
    return {
      kind: "filter", open: true, row: ROWS[s.row], rows: ROWS.slice(), cursor: Object.assign({}, s.cur), slot: s.slot + 1,
      options, filter: this.filter(world), templates: api ? api.templates() : [], editing: s.editing, field,
      focused: s.editing && this.field ? this.field.is_focused() : null, msg: s.msg, from: s.from, width: this.width ?? null,
    };
  },
};

export default panel;
