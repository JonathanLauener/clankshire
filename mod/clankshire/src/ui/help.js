// help.js - the help panel (Spec 04 §14; A4, completed in package C4). Three pages, left/right (the key map's
// actions) switch, up/down scroll a long page:
//   keys   the key list from the current key map (input.js keeps it in world.keys, client.json "keys" overrides it),
//          the project list's own keys (pure/keys.js panelKeys, C4) and the chords of keys.json (world.chords: classic
//          view, emergency focus, close terminal); a line names the dialog view's own help key.
//   signs  what the signs of the world mean (bubbles, waypoint, filter badge, counters, error sign; strings helpLegend).
//   about  versions (app and core from herdr updates(), the mod's, the build's date: main.js versions(), read when the
//          panel opens), the problems in words (world.alerts, alerts.js) and the last errors (world.errors), and the
//          emergency line (focus chord, tools/clankshire doctor).
// H opens it (everywhere but over a text field; the help key as mapped), H again or Esc closes it.
import { div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { keyName } from "../strings.js";
import { panelKeys, keystrokeLabel } from "../pure/keys.js";
import { KEYS as DIALOG_KEYS } from "../pure/dialog.js";
import { alertText } from "../alerts.js";
import { menuKey } from "./settings.js";

// Order of the list; actions without a text in the strings table "actions" (strings.js) are left out.
const ORDER = ["walk", "run", "interact", "terminal", "teleport", "answer", "next_notice", "waypoint", "mark_read",
  "overview", "filter",
  "search", "commands", "projects", "project_new", "project_change", "chronicle", "shell", "help", "back",
  "classic", "focus", "close_terminal"];
const GROUPS = { walk: ["up", "left", "down", "right"], answer: ["answer1", "answer2", "answer3"] };
const PANEL = ["project_new", "project_change"];
const CHORD = ["classic", "focus", "close_terminal"];
export const PAGES = ["keys", "signs", "about"];
export const VISIBLE = 14;          // rows of a page shown at once
const SHOW_ERRORS = 5;

function chordLabel(ks, S) {
  const T = S.settings || {};
  return keystrokeLabel(ks, T.mods || {}, (k) => (T.keyNames && T.keyNames[k]) || keyName(k, S));
}

/** [[label, "W A S D or ↑ ← ↓ →"], …] from world.keys. Not " / " between the keys: "/" is a key (search). */
export function keyRows(world, S) {
  const keys = world.keys || {};
  const panel = panelKeys(world.settings ? world.settings.keys : null);
  const chords = world.chords || {};
  const or = (S && S.helpKeysOr) || " / ";
  const rows = [];
  for (const id of ORDER) {
    const label = S.actions && S.actions[id];
    if (!label) continue;
    let text;
    if (GROUPS[id]) {
      const lists = GROUPS[id].map((a) => keys[a] || []);
      const n = Math.max(0, ...lists.map((l) => l.length));
      const alts = [];
      for (let i = 0; i < n; i++) {
        const one = lists.map((l) => (l[i] ? keyName(l[i], S) : null)).filter(Boolean);
        if (one.length) alts.push(one.join(" "));
      }
      text = alts.join(or);
    } else if (PANEL.includes(id)) {
      text = (panel[id] || []).map((k) => keyName(k, S)).join(or);
    } else if (CHORD.includes(id)) {
      text = (chords[id] || []).map((k) => chordLabel(k, S)).join(or);
    } else {
      text = (keys[id] || []).map((k) => keyName(k, S)).join(or);
    }
    if (text) rows.push([label, text]);
  }
  return rows;
}

/** The dialog view's help key as the user reads it (client.json "keys" dialog_help over pure/dialog.js KEYS). */
function dialogHelpKey(world, S) {
  const ov = world.settings && world.settings.keys ? world.settings.keys.dialog_help : null;
  const l = Array.isArray(ov) ? ov : [].concat(DIALOG_KEYS.dialog_help || []);
  return l.length ? chordLabel(l[0], S) : "–";
}

/** The lines of the about page: [[label, value, kind]]; kind "head", "warn", "dim" or null. */
function aboutRows(world, S, versions) {
  const v = versions || {};
  const R = S.helpVersionRows || {};
  const unknown = S.helpUnknown || "?";
  const rows = [[S.helpVersions, "", "head"]];
  for (const k of ["app", "core", "mod", "build"]) rows.push([R[k] || k, v[k] || unknown, null]);
  rows.push([S.helpProblems, "", "head"]);
  const alerts = world.alerts || [];
  if (!alerts.length) rows.push([S.helpNoProblems, "", "dim"]);
  for (const a of alerts) rows.push([alertText(a, S, world), "", "warn"]);
  const errs = world.errors || [];
  rows.push([errs.length ? S.errorsCount(errs.length) : S.helpNoErrors, "", errs.length ? "head" : "dim"]);
  for (const e of errs.slice(-SHOW_ERRORS)) rows.push([`${e.where}: ${e.msg}`, "", "dim"]);
  const focus = (world.chords && world.chords.focus && world.chords.focus[0]) || "ctrl-space";
  rows.push([S.helpEmergency(chordLabel(focus, S)), "", "dim"]);
  return rows;
}

export default {
  id: "help",
  init(ctx) {
    this.ctx = ctx;
    this.page = 0;
    this.top = 0;
    this.versions = null;
  },
  open(world, args) {
    const want = typeof args === "string" ? PAGES.indexOf(args) : -1;
    this.page = want >= 0 ? want : 0;
    this.top = 0;
    this.versions = typeof world.versionsOf === "function" ? world.versionsOf() : null;
  },
  key(e, world) {
    if (e.action === "back") return false;    // the engine closes the panel
    if (e.held && e.action !== "up" && e.action !== "down") return true;
    if (e.action === "help") this.ctx.closePanel();   // the help key again: closed
    else if (e.action === "left" || e.action === "right") {
      this.page = (this.page + (e.action === "left" ? PAGES.length - 1 : 1)) % PAGES.length;
      this.top = 0;
      world.dirty = true;
    } else if (e.action === "up" || e.action === "down") {
      const n = this.lines(world, this.ctx.strings).length;
      this.top = Math.max(0, Math.min(n - VISIBLE, this.top + (e.action === "up" ? -1 : 1)));
      world.dirty = true;
    }
    return true;
  },
  /** The rows of the current page: [[left, right, kind]]. */
  lines(world, S) {
    const page = PAGES[this.page] || "keys";
    if (page === "keys") return keyRows(world, S).map(([l, k]) => [l, k, null]).concat([[S.helpDialogKeys(dialogHelpKey(world, S)), "", "dim"]]);
    if (page === "signs") return (S.helpLegend || []).map(([sym, text]) => [sym, text, "sign"]);
    return aboutRows(world, S, this.versions);
  },
  render(world, r) {
    const s = r.skin, S = r.strings, a = r.u.a;
    const page = PAGES[this.page] || "keys";
    const all = this.lines(world, S);
    const top = Math.max(0, Math.min(this.top, all.length - VISIBLE));
    const rows = all.slice(top, top + VISIBLE);
    const tabs = h_flex().gap(a(s.fontPx)).children(PAGES.map((p) => s.text((S.helpPages && S.helpPages[p]) || p,
      p === page ? { color: s.colors.accent } : { dim: true })));
    let body;
    if (page === "about") {
      body = v_flex().children(rows.map(([l, v, kind]) => (v
        ? h_flex().gap(a(s.fontPx)).child(s.text(l, { dim: true })).child(s.text(v))
        : s.text(l, kind === "warn" ? { color: s.colors.warn, wrap: true } : kind === "head" ? {} : { dim: true, wrap: true }))));
    } else {
      const wide = rows.filter(([, k]) => k);
      body = v_flex()
        .child(h_flex().gap(a(s.fontPx))
          .child(v_flex().children(wide.map(([l]) => s.text(l, page === "signs" ? {} : { dim: true }))))
          .child(v_flex().children(wide.map(([, k]) => s.text(k, page === "signs" ? { dim: true } : {})))))
        .children(rows.filter(([, k]) => !k).map(([l]) => s.text(l, { dim: true, wrap: true })));
    }
    const more = all.length > VISIBLE ? s.text(`${top + 1}–${Math.min(all.length, top + VISIBLE)} / ${all.length}`, { dim: true }) : null;
    const kids = [tabs, body];
    if (more) kids.push(more);
    kids.push(s.keyHints([
      s.keyHint(S.settings.keyNames.leftright, S.keySelect),
      s.keyHint(menuKey(world, S, "back"), S.keyClose),
    ]));
    const box = s.panel(kids, { id: "panel-help", title: S.helpTitle, w: s.panelWidth(r.viewArt, 360) });
    return div().id("panel-help-box").absolute().left(0).top(0).size_full().flex().items_center().justify_center().child(box);
  },
  dump(world) {
    const S = this.ctx.strings, rows = keyRows(world, S);
    return { rows: rows.length, title: S.helpTitle, labels: rows.map(([l]) => l), keys: rows.map(([, k]) => k),
      page: PAGES[this.page], pages: PAGES.slice(), top: this.top, lines: this.lines(world, S).map(([l, v]) => (v ? `${l} ${v}` : l)),
      versions: this.versions, alerts: (world.alerts || []).map((x) => alertText(x, S, world)), errors: (world.errors || []).length };
  },
};
