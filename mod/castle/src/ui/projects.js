// projects.js - the panel "projects" (package C2; Spec 04 §11, Spec 02 §9). Opened with the key "projects" (default
// P) or by a gate (portals.js -> ui.open -> systems/projects.js). The same list as the start menu
// (systems/projects.js projectRows: one row per space of the running session, key per Spec 05 §2).
//
// Views:
//   list    groups "Shared" and "Local" (realm, Spec 05 §2), per project: name, map (theme), counters working /
//           waiting / done, "here" for the current project, "new" for one nobody set up yet (default theme), "X is
//           here" for the other players in a shared project who are not away (F1, world.players of systems/presence.js).
//           Enter/E travel there (travel.js; the current project: the panel just closes), N new project, U map or
//           theme of the selected project, Esc closes. N and U are the panel actions project_new and project_change
//           (C4: pure/keys.js PANEL_KEYS, rebindable in the key menu, client.json "keys"); up/down/interact/back are
//           the actions of the key map (Spec 04 §1) and are checked first, so a key
//           bound to one of them does that action, not N or U. Travelling from a gate: the player steps out of the
//           gate first (stepBack), so the position saved for the map is in front of the gate.
//   new     Name (text field), Folder (text field; empty: the space starts in the home folder), Theme (←/→), Create:
//           travel.js create (herdr-app do space.new, entry in world.json with the theme's start map, travel there).
//           Only the arrow keys move between lines (letters go into the fields); Enter in a field goes to the next
//           line; Esc back to the list.
//   change  Theme and Map (←/→, the maps of the theme from the manifest, start map first), Save: the entry in
//           world.json (saveProject). The current project: saved at the black moment of a travel to the new map
//           (theme, map and last position at once); another project: saved, back to the list.
// Gate (args.gate): closing the panel without travelling puts the player one tile back (away from the gate, facing
// it) when it stands on the gate tile, so it never stands in the gate (Spec 02 §6).
// H (help) reaches input.js in the list and change views (it opens the help over the panel); in the form it is a
// letter of the text field. The form's fields are built again when the language changed (placeholders).
// Debug: debug:projects:type:<urlencoded text> types into the focused field (systems/projects.js calls type()).
import { div } from "gpui-kit";
import { v_flex, InputState } from "gpui-base";
import { trackInput } from "../input.js";
import { menuKey } from "./settings.js";
import { getLang, keyName } from "../strings.js";
import { textOf } from "../pure/theme.js";
import { DIRS } from "../pure/grid.js";
import { mapOf, posOf } from "../state.js";
import { besideTile, doorTiles, takenTiles } from "../teleport.js";
import { rowsOf, themeMaps, templateOf, saveProject } from "../systems/projects.js";
import { panelKeys, PANEL_KEYS } from "../pure/keys.js";

export const PANEL_W = 340;          // drawing pixels
export const VISIBLE = 12;           // rows of the list shown at once
export const NEW_ROWS = ["name", "folder", "theme", "create"];
export const CHANGE_ROWS = ["theme", "map", "save"];
const INPUT_ROWS = ["name", "folder"];
export const KEY_NEW = PANEL_KEYS.project_new[0];          // default panel keys of the list (Spec 04 §11)
export const KEY_CHANGE = PANEL_KEYS.project_change[0];

/** Who of the other players is in which project (F1): the list is built again when this changes. */
function playersSig(world) {
  return Object.values(world.players || {}).map((x) => (x ? `${x.id}|${x.project}|${x.away ? 1 : 0}|${x.name}` : "")).sort().join(";");
}

function isObj(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

function step(list, value, dir) {
  if (!list.length) return value;
  const i = list.indexOf(value);
  return list[((i < 0 ? 0 : i + dir) % list.length + list.length) % list.length];
}

const panel = {
  id: "projects",

  init(ctx) {
    this.ctx = ctx;
    this.s = null;
    this.inputs = null;
    ctx.world.projectsPanel = this;
  },

  // ---- helpers ---------------------------------------------------------------------------------------------------
  manifest() {
    return this.ctx.assets ? this.ctx.assets.manifest : null;
  },
  themeName(id) {
    const m = this.manifest();
    const t = m && m.themes ? m.themes[id] : null;
    return textOf(t && t.name, getLang() || "en") || id || "";
  },
  mapName(themeId, mapId) {
    const m = this.manifest();
    const t = m && m.themes ? m.themes[themeId] : null;
    const mp = t && t.maps ? t.maps[mapId] : null;
    return textOf(mp && mp.name, getLang() || "en") || mapId || "";
  },

  /** Rows of the list: heads (not selectable) and projects, shared first. */
  build(world) {
    const P = this.ctx.strings.projects;
    const list = rowsOf(world, this.ctx.assets);
    const rows = [];
    for (const realm of ["shared", "local"]) {
      rows.push({ kind: "head", id: `head:${realm}`, text: P[realm] });
      const mine = list.filter((p) => p.realm === realm);
      if (!mine.length) rows.push({ kind: "head", id: `none:${realm}`, text: P.none, dim: true });
      for (const p of mine) {
        const here = p.key === world.projectKey;
        // other players in this project (F1, Spec 05 §5; names already cleaned by systems/presence.js)
        const others = realm === "shared" ? Object.values(world.players || {})
          .filter((x) => x && x.project === p.key && !x.away).map((x) => x.name).filter(Boolean) : [];
        const text = P.row(p.name, this.mapName(p.theme, p.map), this.themeName(p.theme), p.counts, here, !p.entry);
        rows.push({ kind: "project", id: `project:${p.key}`, p, here, others,
          text: others.length ? `${text} · ${this.ctx.strings.presence.here(others.join(", "))}` : text });
      }
    }
    return rows;
  },

  selectable(rows) {
    const out = [];
    rows.forEach((r, i) => {
      if (r.kind === "project") out.push(i);
    });
    return out;
  },

  refresh(world) {
    const s = this.s;
    s.playersSig = playersSig(world);
    const keep = s.row != null && s.rows && s.rows[s.row] ? s.rows[s.row].id : null;
    s.rows = this.build(world);
    let i = keep ? s.rows.findIndex((r) => r.id === keep) : -1;
    const sel = this.selectable(s.rows);
    if (i < 0 || s.rows[i].kind !== "project") {
      const here = s.rows.findIndex((r) => r.kind === "project" && r.here);
      i = here >= 0 ? here : sel.length ? sel[0] : null;
    }
    s.row = i;
  },

  current() {
    const s = this.s;
    return s && s.row != null && s.rows && s.rows[s.row] && s.rows[s.row].kind === "project" ? s.rows[s.row] : null;
  },

  /** The form's text fields, built again when the language changed since (their placeholders are texts). */
  ensureInputs() {
    const P = this.ctx.strings.projects;
    const lang = getLang() || "en";
    if (this.inputs && this.inputsLang === lang) return;
    this.inputsLang = lang;
    const mk = (placeholder) => {
      const st = InputState.new({ placeholder });
      st.on("change", (e, cx) => {
        if (!this.s) return;
        this.ctx.world.dirty = true;
        this.ctx.settle(cx);
      });
      return { st, field: trackInput(st) };
    };
    this.inputs = { name: mk(P.namePlaceholder), folder: mk(P.folderPlaceholder) };
  },

  /** The text field of the current line of the form, or null. */
  field() {
    const s = this.s;
    if (!s || s.view !== "new" || !this.inputs) return null;
    const row = NEW_ROWS[s.form.row];
    return INPUT_ROWS.indexOf(row) >= 0 ? this.inputs[row] : null;
  },

  focusNow() {
    const f = this.field();
    try {
      if (f) f.st.focus();
      else this.ctx.focusMap();
    } catch {}
  },

  focus() {
    this.focusNow();
    const s = this.s;
    this.ctx.after(50, () => {
      if (this.s === s) this.focusNow();
    });
  },

  // ---- open and close --------------------------------------------------------------------------------------------
  open(world, args) {
    const a = isObj(args) ? args : {};
    this.s = { view: "list", rows: null, row: null, msg: null, gate: Array.isArray(a.gate) ? a.gate.slice() : null,
      how: a.how || a.via || null, map: a.map || world.mapId, traveled: false, keys: 0, form: null, change: null, stepped: null };
    this.refresh(world);
  },

  close(world) {
    const s = this.s;
    this.s = null;
    if (s && s.view === "new") this.ctx.focusMap();       // the field goes away: the keyboard back to the map
    if (!s || !s.gate || s.traveled) return;
    this.stepBack(world, s);
  },

  /** Gate: the player stands on the gate tile -> one tile back, facing the gate. */
  stepBack(world, s) {
    const p = world.player;
    if (!p || p.mapId !== s.map || !Array.isArray(p.tile) || p.tile[0] !== s.gate[0] || p.tile[1] !== s.gate[1]) return;
    const m = mapOf(world, this.ctx.assets, p.mapId);
    if (!m || !m.grid) return;
    const face = DIRS[p.dir] ? p.dir : "up";
    const d = DIRS[face];
    const back = [s.gate[0] - d[0], s.gate[1] - d[1]];
    const doors = doorTiles(m);
    let tile = m.grid.free(back[0], back[1]) && !doors.has(back[0] + "," + back[1]) ? back : null;
    if (!tile) tile = besideTile(m, s.gate, null, takenTiles(world, p.mapId, null));
    if (!tile || typeof world.teleport !== "function") return;
    const dir = face;                                      // facing the gate, as it walked in
    world.teleport(tile, p.mapId, dir);
    this.lastStep = { from: s.gate.slice(), to: tile.slice(), dir, at: posOf(p, Date.now()) };
  },

  focusTarget() {
    const f = this.field();
    return f ? f.field : null;
  },

  // ---- keys ------------------------------------------------------------------------------------------------------
  dirOf(e, arrowsOnly) {
    if (e.key === "up" || e.key === "down" || e.key === "left" || e.key === "right") return e.key;
    if (arrowsOnly) return null;
    if (e.action === "up" || e.action === "down" || e.action === "left" || e.action === "right") return e.action;
    return null;
  },

  key(e, world) {
    const s = this.s;
    if (!s) return false;
    if (e.held) return true;
    s.keys++;
    world.dirty = true;
    if (s.view === "list") return this.keyList(e, world);
    if (s.view === "new") return this.keyNew(e, world);
    if (s.view === "change") return this.keyChange(e, world);
    return true;
  },

  keyList(e, world) {
    const s = this.s;
    const dir = this.dirOf(e, false);
    this.refresh(world);                                  // the session may have changed: fresh list, same row
    if (e.action === "back") return false;                // Esc: the engine closes the panel
    if (dir === "up" || dir === "down") {
      const sel = this.selectable(s.rows);
      if (sel.length) {
        const k = sel.indexOf(s.row);
        s.row = sel[(k + (dir === "up" ? sel.length - 1 : 1)) % sel.length];
      }
      s.msg = null;
      return true;
    }
    if (e.action === "help") return false;                // H: the help over the panel (input.js, Spec 04 §1)
    const cur = this.current();
    // the actions of the key map first, so a key bound to one of them (e.g. interact on U) never opens a panel view
    if (e.action === "interact") {
      if (!cur) return true;
      if (cur.here) {
        this.ctx.closePanel();
        return true;
      }
      // through a gate: the player first steps out of it, so the position saved for this map is not in the gate
      if (s.gate) this.stepBack(world, s);
      const tr = world.travel;
      const r = tr ? tr.go(cur.p.key, { via: s.gate ? "gate" : "panel" }) : { ok: false, why: "no_travel" };
      if (r.ok) {
        s.traveled = true;
        this.ctx.closePanel();
      } else {
        s.msg = { key: r.why === "no_space" ? "noSpace" : "busy" };
      }
      return true;
    }
    const k = String(e.key || "").toLowerCase();
    const pk = panelKeys(world.settings && world.settings.keys);      // C4: N/U as the key menu maps them
    if (pk.project_new.indexOf(k) >= 0) {
      this.toNew(world);
      return true;
    }
    if (pk.project_change.indexOf(k) >= 0) {
      if (cur) this.toChange(world, cur.p);
      return true;
    }
    return true;                                          // nothing else reaches the world behind the panel
  },

  toNew(world) {
    const s = this.s;
    this.ensureInputs();
    try {
      this.inputs.name.st.set_value("");
      this.inputs.folder.st.set_value("");
    } catch {}
    s.view = "new";
    s.msg = null;
    s.form = { row: 0, theme: world.themeId, busy: false };
    this.focus();
  },

  toList(world, msg) {
    const s = this.s;
    s.view = "list";
    s.msg = msg || null;
    this.refresh(world);
    this.ctx.focusMap();
  },

  keyNew(e, world) {
    const s = this.s, f = s.form;
    const row = NEW_ROWS[f.row];
    const inField = INPUT_ROWS.indexOf(row) >= 0;
    if (e.action === "back" || e.key === "escape") {
      this.toList(world);
      return true;
    }
    const dir = this.dirOf(e, inField);
    if (dir === "up" || dir === "down") {
      f.row = (f.row + (dir === "up" ? NEW_ROWS.length - 1 : 1)) % NEW_ROWS.length;
      this.focus();
      return true;
    }
    const enter = e.key === "enter" || (!inField && e.action === "interact");
    if (inField) {
      if (enter) {
        f.row = (f.row + 1) % NEW_ROWS.length;
        this.focus();
      }
      return true;                                        // letters belong to the field
    }
    if (row === "theme" && (dir === "left" || dir === "right" || enter)) {
      const ids = this.ctx.assets ? this.ctx.assets.themeIds() : [];
      f.theme = step(ids, f.theme, dir === "left" ? -1 : 1);
      return true;
    }
    if (row === "create" && enter && !f.busy) this.create(world);
    return true;
  },

  create(world) {
    const s = this.s, f = s.form;
    const name = this.inputs.name.st.value();
    const folder = this.inputs.folder.st.value();
    if (!String(name || "").trim()) {
      s.msg = { key: "noName" };
      f.row = 0;
      this.focus();
      return;
    }
    const tr = world.travel;
    if (!tr) return;
    f.busy = true;
    s.msg = { key: "creating" };
    const mine = s;
    tr.create({ name, folder, theme: f.theme }).then((r) => {
      if (this.s !== mine) return;
      f.busy = false;
      if (r.ok && r.fake) this.toList(world, { key: "fake" });
      else if (r.ok) {
        mine.traveled = true;
        this.ctx.closePanel();
      } else {
        s.msg = { key: "failed", error: r.error || "?" };
      }
      world.dirty = true;
    }, (e) => {
      if (this.s !== mine) return;
      f.busy = false;
      s.msg = { key: "failed", error: e && e.message ? e.message : String(e) };
      world.dirty = true;
    });
  },

  toChange(world, p) {
    const s = this.s;
    s.view = "change";
    s.msg = null;
    s.change = { key: p.key, name: p.name, theme: p.theme, map: p.map, row: CHANGE_ROWS.length - 1 };
  },

  keyChange(e, world) {
    const s = this.s, c = s.change;
    if (e.action === "back") {
      this.toList(world);
      return true;
    }
    if (e.action === "help") return false;                // H: the help over the panel (input.js, Spec 04 §1)
    const dir = this.dirOf(e, false);
    if (dir === "up" || dir === "down") {
      c.row = (c.row + (dir === "up" ? CHANGE_ROWS.length - 1 : 1)) % CHANGE_ROWS.length;
      return true;
    }
    const which = CHANGE_ROWS[c.row];
    const ok = e.action === "interact";
    const change = dir === "left" ? -1 : dir === "right" ? 1 : ok && which !== "save" ? 1 : 0;
    const m = this.manifest();
    if (change && which === "theme") {
      const ids = this.ctx.assets ? this.ctx.assets.themeIds() : [];
      c.theme = step(ids, c.theme, change);
      if (themeMaps(m, c.theme).indexOf(c.map) < 0) c.map = templateOf(m, c.theme);
    } else if (change && which === "map") {
      c.map = step(themeMaps(m, c.theme), c.map, change);
    } else if (ok && which === "save") {
      this.save(world);
    }
    return true;
  },

  save(world) {
    const s = this.s, c = s.change;
    const fields = { name: c.name, theme: c.theme, map: c.map };
    if (c.key === world.projectKey && world.travel) {
      const r = world.travel.go(c.key, { via: "change", write: fields, again: true, force: true });
      if (r.ok) {
        s.traveled = true;
        this.ctx.closePanel();
        return;
      }
      s.msg = { key: "busy" };
      return;
    }
    saveProject(this.ctx.store, world, c.key, fields);
    this.toList(world, { key: "saved" });
  },

  /** debug:projects:type:<text>: the text into the focused field (tests; real typing goes there natively). */
  type(text) {
    const f = this.field();
    if (!f) return false;
    try {
      f.st.set_value(String(text));
    } catch {
      return false;
    }
    this.ctx.world.dirty = true;
    return true;
  },

  // ---- texts -----------------------------------------------------------------------------------------------------
  msgText(P) {
    const m = this.s && this.s.msg;
    if (!m) return null;
    if (m.key === "failed") return P.msgs.failed(m.error);
    return P.msgs[m.key] || null;
  },

  hintOf(world, S) {
    const s = this.s, P = S.projects;
    const msg = this.msgText(P);
    if (msg) return msg;
    if (s.view === "new") return P.newHint;
    if (s.view === "change") return P.changeHint;
    const cur = this.current();
    if (!cur) return P.noProjects;
    return cur.here ? P.hintHere : P.hintTravel(cur.p.name);
  },

  // ---- drawing ---------------------------------------------------------------------------------------------------
  render(world, r) {
    const s = this.s;
    if (!s) return null;
    const sk = r.skin, S = r.strings, P = S.projects;
    const a = (n) => r.u.a(n);
    const w = sk.panelWidth(r.viewArt, PANEL_W);
    this.width = w;
    let box;
    if (s.view === "list") {
      if (!s.rows || s.playersSig !== playersSig(world)) this.refresh(world);   // a player came, left or moved (F1)
      const rows = s.rows || [];
      const first = Math.max(0, Math.min((s.row ?? 0) - Math.floor(VISIBLE / 2), rows.length - VISIBLE));
      const shown = rows.slice(first, first + VISIBLE);
      box = sk.panel([
        v_flex().id("projects-rows").gap(a(sk.fontPx / 8)).children(shown.map((row, k) => {
          const i = first + k;
          if (row.kind === "head") {
            return div().pt(a(i ? sk.fontPx / 4 : 0)).text_color(row.dim ? sk.colors.dim : sk.colors.accent).child(row.text);
          }
          const sel = i === s.row;
          return div().px(a(sk.fontPx / 4)).bg(sel ? sk.alpha(sk.colors.accent, 0.3) : sk.alpha(sk.colors.panel, 0))
            .text_color(sel ? sk.colors.text : sk.colors.dim).whitespace_normal().child(row.text);
        })),
        sk.text(this.hintOf(world, S), { dim: true, wrap: true }),
        sk.keyHints([
          sk.keyHint(menuKey(world, S, "updown"), S.keySelect),
          sk.keyHint(menuKey(world, S, "interact"), P.keyTravel),
          sk.keyHint(keyName(panelKeys(world.settings && world.settings.keys).project_new[0] || KEY_NEW, S), P.keyNew),
          sk.keyHint(keyName(panelKeys(world.settings && world.settings.keys).project_change[0] || KEY_CHANGE, S), P.keyChange),
          sk.keyHint(menuKey(world, S, "back"), S.keyClose),
        ]),
      ], { id: "panel-projects", title: P.title, w });
    } else if (s.view === "new") {
      const f = s.form;
      const line = (i, label, child) => {
        const sel = i === f.row;
        return v_flex().px(a(sk.fontPx / 4)).gap(a(sk.fontPx / 8))
          .bg(sel ? sk.alpha(sk.colors.accent, 0.3) : sk.alpha(sk.colors.panel, 0))
          .text_color(sel ? sk.colors.text : sk.colors.dim).child(div().child(label)).children(child ? [child] : []);
      };
      box = sk.panel([
        line(0, P.newRows.name, sk.input(this.inputs.name.st)),
        line(1, P.newRows.folder, sk.input(this.inputs.folder.st)),
        line(2, P.newRows.theme(this.themeName(f.theme)), null),
        line(3, f.busy ? P.msgs.creating : P.newRows.create, null),
        sk.text(this.hintOf(world, S), { dim: true, wrap: true }),
        sk.keyHints([
          sk.keyHint(S.keyNames.updown, S.keySelect),
          sk.keyHint(S.start.leftRight, S.keyChange),
          sk.keyHint(S.keyNames.enter, S.keyConfirm),
          sk.keyHint(menuKey(world, S, "back"), S.keyBack),
        ]),
      ], { id: "panel-projects", title: P.newTitle, w });
    } else {
      const c = s.change;
      const labels = [P.changeRows.theme(this.themeName(c.theme)), P.changeRows.map(this.mapName(c.theme, c.map)), P.changeRows.save];
      box = sk.panel([
        sk.list(labels, c.row, { id: "projects-change" }),
        sk.text(this.hintOf(world, S), { dim: true, wrap: true }),
        sk.keyHints([
          sk.keyHint(menuKey(world, S, "updown"), S.keySelect),
          sk.keyHint(S.start.leftRight, S.keyChange),
          sk.keyHint(menuKey(world, S, "interact"), S.keyConfirm),
          sk.keyHint(menuKey(world, S, "back"), S.keyBack),
        ]),
      ], { id: "panel-projects", title: P.changeTitle(c.name), w });
    }
    return div().id("panel-projects-box").absolute().left(0).top(0).size_full().flex().flex_col().items_center()
      .justify_center().child(box);
  },

  dump(world) {
    const s = this.s, S = this.ctx.strings;
    if (!s) return { kind: "projects", open: false, last_step: this.lastStep || null };
    const out = {
      kind: "projects", open: true, view: s.view, gate: s.gate, how: s.how, keys: s.keys, msg: s.msg,
      hint: this.hintOf(world, S), width: this.width ?? null, last_step: this.lastStep || null,
    };
    if (s.view === "list" && s.rows) {
      out.rows = s.rows.map((r) => ({ kind: r.kind, id: r.id, text: r.text, key: r.p ? r.p.key : null, others: r.others || [] }));
      out.row = s.row;
      out.row_id = s.row != null && s.rows[s.row] ? s.rows[s.row].id : null;
    }
    if (s.view === "new" && s.form) {
      out.form = { row: NEW_ROWS[s.form.row], theme: s.form.theme, busy: s.form.busy,
        name: this.inputs ? this.inputs.name.st.value() : null, folder: this.inputs ? this.inputs.folder.st.value() : null,
        focused: this.field() ? this.field().field.is_focused() : null };
    }
    if (s.view === "change" && s.change) {
      const c = s.change;
      out.change = { key: c.key, name: c.name, theme: c.theme, map: c.map, row: CHANGE_ROWS[c.row],
        themes: this.ctx.assets ? this.ctx.assets.themeIds() : [], maps: themeMaps(this.manifest(), c.theme) };
    }
    return out;
  },
};

export default panel;
