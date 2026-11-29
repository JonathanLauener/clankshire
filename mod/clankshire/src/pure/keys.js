// pure/keys.js - the key settings of package M1 (Spec 04 §1, §14; Spec 03 §11): keystrokes, the list of actions,
// the rules for a new key, conflicts, warnings, and the chords of keys.json (read and merged like
// tools/clankshirelib/cmd_install.py merge_keys + json.dump(indent=2, ensure_ascii=False), so that writing twice changes
// nothing and the file stays byte-equal to what `tools/clankshire install` writes).
//
//   parseKeystroke(ks)   -> { mods: ["ctrl", "alt", "shift", "super"] (in that order, only those held), key }
//   normKeystroke(ks)    -> the same keystroke spelled one way ("Ctrl-Shift-W" -> "ctrl-shift-w", "cmd-x" -> "super-x")
//   CHORDS               default chords per action: { focus, close_terminal, classic } (keys/clankshire.json)
//   GUARD, TAB           fixed keys.json entries (ctrl-shift-w/x close the terminal instead of a tab or pane; tab and
//                        shift-tab -> clankshire.tab in mod:clankshire): written always, never editable
//   TERMINAL_KEYS        keys programs in a terminal need (Claude Code and the shell): a chord on one of them warns
//   actionList(world, dialog, chords, panel = PANEL_KEYS) -> [{ id, scope: "world" | "panel" | "dialog" | "chord",
//                        defaults }] from the tables the engine has at run time (input.js DEFAULT_KEYS, PANEL_KEYS,
//                        pure/dialog.js KEYS, CHORDS): an action added to one of them shows up without a change here
//   PANEL_KEYS, panelKeys(override) -> the keys of panel actions (C4: N/U of the project list), current keys
//   currentKeys(list, override) -> { id: [keys] }: client.json "keys" over the defaults
//   keyFor(scope, keystroke) -> what a captured keystroke means in that scope: world and menus take the plain key
//                        (Shift ignored: it is the run key), dialog and chord the whole keystroke
//   checkKey(scope, ks)  -> null or a reason: "esc_dialog" (Esc never acts in the dialog view, user decision G2),
//                        "letter" (single letters, digits and signs only for the world and menus), "needs_mod"
//                        (a chord needs Ctrl, Alt or Super), "no_mods" (world keys never see Ctrl/Alt/Super: input.js
//                        leaves those to keys.json), "fixed" (a fixed keys.json entry), "fcitx" (ctrl-shift-u)
//   conflictOf(list, keys, id, ks) -> the id of another action that already has ks where both would clash, or null
//                        (world with world, dialog with dialog, chord with chord and with dialog: a keys.json chord
//                        never reaches the dialog view; panel with panel and with the world actions of PANEL_SHARED)
//   conflictsOf(list, keys, id, ks) -> every such id (a panel key can clash with a world and a panel action at once)
//   clashPairs(list, keys) -> every clash a key table holds ("a|b|key", sorted): the menu refuses a change adding one
//   assign(list, keys, id, slot, ks, swap) -> new { id: [keys] } with ks at slot of id (slot = length: added);
//                        swap: every action holding ks gets the key id had at that slot when that adds no clash of
//                        its own, else it only loses ks
//   TEXT_KEYS            keys the dialog view's text field edits with: a dialog key or chord on one of them warns
//   warnings(scope, ks, binds, hypr) -> [{ kind: "claude" | "input" | "herdr" | "hypr", action? }]
//   parseJson(text)      -> ordered JSON tree ({ t: "obj", e: [[key, node]] }, { t: "arr", a: [] }, { t: "str", v },
//                        { t: "raw", v: "<number or literal as written>" }); throws on bad JSON
//   toPlain(node), fromPlain(value)
//   serializeJson(node)  -> text as Python's json.dump(node, indent=2, ensure_ascii=False) writes it (without "\n")
//   sameJson(a, b)       -> deep equality of two plain values (object key order ignored, like Python's ==)
//   chordsOf(doc)        -> { focus, close_terminal, classic } read from a keys.json tree
//   applyChordsText(text, chords) -> keys.json text with clankshire's chord entries (clankshire.focus, clankshire.close-terminal,
//                        the classic view's layout switches) replaced; every other byte as written (foreign entries,
//                        other clankshire.* entries, formatting, numbers); a key a foreign entry holds is never written
//                        over. On a file install wrote: the bytes of Python's merge_keys + json.dump
//   applyChords(doc, chords) -> the same on a tree (serialized as Python writes it first): a new tree
//   takenKeys(doc), takenBy(taken, id, ks) -> the foreign entries in the sections a chord is written into: the menu
//                        rejects such a key
//   appBinds(doc)        -> { keystroke: [{ section, action }] } of the entries that are not clankshire's commands
//                        (sections global, terminal, layout:clankshire, mod:clankshire)
//   hyprKeys(binds)      -> [keystroke] from `hyprctl binds -j`
export const MOD_ORDER = ["ctrl", "alt", "shift", "super"];
const MOD_ALIAS = {
  ctrl: "ctrl", control: "ctrl", alt: "alt", option: "alt", shift: "shift",
  super: "super", cmd: "super", win: "super", platform: "super", meta: "super", fn: "fn",
};
const KEY_ALIAS = { esc: "escape", return: "enter", " ": "space", del: "delete", pgup: "pageup", pgdn: "pagedown" };

// K1 (2026-11-12): classic is Ctrl+Esc (right outer thumb + left thumb, nothing in the terminal needs it); Ctrl+G
// was Claude Code's "open the prompt in the editor" and reached it from the global section.
export const CHORDS = { focus: ["ctrl-space"], close_terminal: ["ctrl-q"], classic: ["ctrl-escape"] };
// C4: keys of a panel's own actions (scope "panel"; the project list, Spec 04 §11: N new project, U map or theme).
// They act only inside their panel, so they clash with each other and with the world actions panels use first
// (PANEL_SHARED), never with the other world keys (N is also "next notice" in the world, U also "answer 2").
export const PANEL_KEYS = { project_new: ["n"], project_change: ["u"] };
export const PANEL_SHARED = ["up", "down", "left", "right", "interact", "back", "help"];
export const GUARD = ["ctrl-shift-w", "ctrl-shift-x"];
export const TAB = ["tab", "shift-tab"];
// Programs in a terminal need these: Claude Code (code.claude.com/docs/en/interactive-mode, keyboard shortcuts, read
// 2026-11-12: general controls, text editing, multiline input, the Ctrl+X prefix) and the shell's readline (the
// emacs keys; research/herdr-app-0.1.14 AGENTS.md "Plain ctrl+letters go to the program unless bound"). A chord on
// one of them (global and layout:clankshire reach a terminal: keys.json takes the key before the program) warns.
// Not in the list, so free for chords: ctrl-space, ctrl-q, ctrl-escape (K1).
export const TERMINAL_KEYS = ["escape", "ctrl-[", "shift-tab", "shift-enter", "ctrl-enter", "ctrl-j",
  "ctrl-a", "ctrl-b", "ctrl-c", "ctrl-d", "ctrl-e", "ctrl-f", "ctrl-g", "ctrl-h", "ctrl-k", "ctrl-l", "ctrl-n",
  "ctrl-o", "ctrl-p", "ctrl-r", "ctrl-s", "ctrl-t", "ctrl-u", "ctrl-v", "ctrl-w", "ctrl-x", "ctrl-y", "ctrl-z",
  "ctrl-_", "ctrl-shift--", "alt-b", "alt-d", "alt-f", "alt-m", "alt-o", "alt-p", "alt-t", "alt-v", "alt-y"];
// The text field of the dialog view (gpui-base Input) edits with these: a dialog key or a chord on one of them takes
// it from the field. Editing keys of a text field on Linux ("secondary" = Ctrl); gpui-component's source is not in
// research/src, so the list is the usual one, not read from its key table (K1). Enter, Shift+Enter, Up and Down are
// the dialog view's own on purpose (send, new line, options) and not listed.
export const TEXT_KEYS = ["left", "right", "home", "end", "backspace", "delete", "shift-left", "shift-right",
  "shift-home", "shift-end", "ctrl-left", "ctrl-right", "ctrl-backspace", "ctrl-delete", "ctrl-home", "ctrl-end",
  "ctrl-a", "ctrl-e", "ctrl-c", "ctrl-x", "ctrl-v", "ctrl-z", "ctrl-shift-z", "ctrl-y"];
const CLANKSHIRE_SECTIONS = ["global", "layout:clankshire", "mod:clankshire"];
const BIND_SECTIONS = ["global", "terminal", "layout:clankshire", "mod:clankshire"];
const SWITCH_TO = { global: "clankshire", "layout:clankshire": "main" };

export function parseKeystroke(ks) {
  let s = String(ks == null ? "" : ks).trim().toLowerCase();
  const held = {};
  for (;;) {
    const i = s.indexOf("-");
    if (i <= 0 || i === s.length - 1) break;
    const m = MOD_ALIAS[s.slice(0, i)];
    if (!m) break;
    held[m] = true;
    s = s.slice(i + 1);
  }
  const key = KEY_ALIAS[s] || s;
  const mods = MOD_ORDER.filter((m) => held[m]);
  if (held.fn) mods.unshift("fn");
  return { mods, key };
}

export function normKeystroke(ks) {
  const p = parseKeystroke(ks);
  if (!p.key) return "";
  return p.mods.concat([p.key]).join("-");
}

function chordMods(p) {
  return p.mods.some((m) => m === "ctrl" || m === "alt" || m === "super");
}

function printable(key) {
  return key.length === 1 || key === "space";
}

/** The actions of the key list in the order of the tables: world (and menus), dialog view, chords. */
export function actionList(world, dialog, chords, panel) {
  const out = [];
  const add = (table, scope) => {
    for (const id of Object.keys(table || {})) {
      const d = table[id];
      out.push({ id, scope, defaults: (Array.isArray(d) ? d : [d]).filter((k) => typeof k === "string").map(normKeystroke) });
    }
  };
  add(world, "world");
  add(panel || PANEL_KEYS, "panel");
  add(dialog, "dialog");
  add(chords || CHORDS, "chord");
  return out;
}

export function currentKeys(list, override) {
  const out = {};
  for (const a of list) {
    const o = override && typeof override === "object" ? override[a.id] : undefined;
    if (o === undefined || o === null) out[a.id] = a.defaults.slice();
    else out[a.id] = (Array.isArray(o) ? o : [o]).filter((k) => typeof k === "string" && k).map(normKeystroke).filter(Boolean);
  }
  return out;
}

export function keyFor(scope, keystroke) {
  const p = parseKeystroke(keystroke);
  if (!p.key) return "";
  if (scope === "world" || scope === "panel") return chordMods(p) ? normKeystroke(keystroke) : p.key;
  return normKeystroke(keystroke);
}

export function checkKey(scope, ks) {
  const p = parseKeystroke(ks);
  const k = normKeystroke(ks);
  if (!p.key) return "empty";
  if (GUARD.indexOf(k) >= 0 || TAB.indexOf(k) >= 0) return scope === "dialog" && k === "tab" ? null : "fixed";
  if (scope === "dialog") {
    if (p.key === "escape") return "esc_dialog";
    if (!chordMods(p) && printable(p.key)) return "letter";
    return null;
  }
  if (scope === "chord") {
    if (k === "ctrl-shift-u") return "fcitx";
    if (!chordMods(p)) return printable(p.key) ? "letter" : "needs_mod";
    return null;
  }
  if (chordMods(p)) return "no_mods";
  return null;
}

function clash(a, b) {
  if (a === b) return true;
  return (a === "chord" && b === "dialog") || (a === "dialog" && b === "chord");
}

/** Whether two actions would fight over one key: by scope, and a panel action only with the world actions a panel
 *  uses (PANEL_SHARED). */
function clashes(me, a) {
  if (me.scope === "panel" && a.scope === "world") return PANEL_SHARED.indexOf(a.id) >= 0;
  if (me.scope === "world" && a.scope === "panel") return PANEL_SHARED.indexOf(me.id) >= 0;
  return clash(me.scope, a.scope);
}

/** The current keys of the panel actions (client.json "keys" over PANEL_KEYS): { project_new: [..], … }. */
export function panelKeys(override) {
  return currentKeys(actionList({}, {}, {}, PANEL_KEYS).filter((a) => a.scope === "panel"), override);
}

/** Every other action that already has ks where it would clash with id (a panel key can clash with a world and a
 *  panel action at once). */
export function conflictsOf(list, keys, id, ks) {
  const me = list.find((a) => a.id === id);
  if (!me) return [];
  const out = [];
  for (const a of list) {
    if (a.id === id || !clashes(me, a)) continue;
    if ((keys[a.id] || []).indexOf(ks) >= 0) out.push(a.id);
  }
  return out;
}

export function conflictOf(list, keys, id, ks) {
  return conflictsOf(list, keys, id, ks)[0] || null;
}

/** Every clash a key table holds, as "a|b|key" (a before b in list order), sorted: the menu refuses a change that
 *  adds one. */
export function clashPairs(list, keys) {
  const order = list.map((a) => a.id);
  const out = [];
  for (const a of list) {
    for (const ks of keys[a.id] || []) {
      for (const b of conflictsOf(list, keys, a.id, ks)) {
        const pair = order.indexOf(a.id) < order.indexOf(b) ? `${a.id}|${b}|${ks}` : `${b}|${a.id}|${ks}`;
        if (out.indexOf(pair) < 0) out.push(pair);
      }
    }
  }
  return out.sort();
}

export function assign(list, keys, id, slot, ks, swap) {
  const out = {};
  for (const k of Object.keys(keys)) out[k] = keys[k].slice();
  const mine = out[id] || [];
  const old = slot < mine.length ? mine[slot] : null;
  if (swap) {
    // every action that holds ks gives it up; each gets the key id had at that slot when that adds no clash of its own
    for (const other of conflictsOf(list, out, id, ks)) {
      const scope = list.find((a) => a.id === other).scope;
      const l = out[other];
      const i = l.indexOf(ks);
      const free = old && old !== ks && !checkKey(scope, old) && l.indexOf(old) < 0
        && conflictsOf(list, out, other, old).every((x) => x === id);
      if (free) l[i] = old;
      else l.splice(i, 1);
    }
  }
  const without = mine.filter((k, i) => k !== ks || i === slot);
  const at = Math.min(slot, without.length);
  if (at < without.length && without[at] !== ks) without[at] = ks;
  else if (at >= without.length) without.push(ks);
  // ks somewhere else in the same list was dropped above; keep each key once
  out[id] = without.filter((k, i) => without.indexOf(k) === i);
  return out;
}

export function warnings(scope, ks, binds, hypr) {
  const out = [];
  if (scope === "chord" && TERMINAL_KEYS.indexOf(ks) >= 0) out.push({ kind: "claude" });
  if ((scope === "chord" || scope === "dialog") && TEXT_KEYS.indexOf(ks) >= 0) out.push({ kind: "input" });
  const b = binds && binds[ks];
  if (b && b.length) out.push({ kind: "herdr", action: b[0].action, section: b[0].section });
  if (hypr && hypr.indexOf(ks) >= 0) out.push({ kind: "hypr" });
  return out;
}

// ---- JSON with key order (keys.json) ------------------------------------------------------------------------
export function parseJson(text) {
  const s = String(text);
  let i = 0;
  const ws = () => {
    while (i < s.length && (s[i] === " " || s[i] === "\n" || s[i] === "\r" || s[i] === "\t")) i++;
  };
  const fail = (what) => {
    throw new Error(`JSON: ${what} at ${i}`);
  };
  const str = () => {
    const start = i;
    i++;
    while (i < s.length && s[i] !== '"') i += s[i] === "\\" ? 2 : 1;
    if (i >= s.length) fail("unterminated string");
    i++;
    return JSON.parse(s.slice(start, i));
  };
  const value = () => {
    ws();
    const at0 = i;
    const n = node();
    n.s = at0;                                        // where the value's text starts and ends (applyChordsText)
    n.end = i;
    return n;
  };
  const node = () => {
    const c = s[i];
    if (c === "{") {
      i++;
      const e = [];
      let dup = false;
      ws();
      if (s[i] === "}") {
        i++;
        return { t: "obj", e };
      }
      for (;;) {
        ws();
        if (s[i] !== '"') fail("expected a key");
        const ks = i;
        const k = str();
        const m = { ks, ke: i };
        ws();
        if (s[i] !== ":") fail("expected :");
        i++;
        const v = value();
        const at = e.findIndex((x) => x[0] === k);
        if (at >= 0) {                                // a repeated key: the last one wins in place (like Python)
          e[at][1] = v;
          dup = true;
        } else e.push([k, v, m]);
        ws();
        if (s[i] === ",") {
          i++;
          continue;
        }
        if (s[i] === "}") {
          i++;
          return dup ? { t: "obj", e, dup } : { t: "obj", e };
        }
        fail("expected , or }");
      }
    }
    if (c === "[") {
      i++;
      const a = [];
      ws();
      if (s[i] === "]") {
        i++;
        return { t: "arr", a };
      }
      for (;;) {
        a.push(value());
        ws();
        if (s[i] === ",") {
          i++;
          continue;
        }
        if (s[i] === "]") {
          i++;
          return { t: "arr", a };
        }
        fail("expected , or ]");
      }
    }
    if (c === '"') return { t: "str", v: str() };
    const m = /^(-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?|true|false|null)/.exec(s.slice(i));
    if (!m) fail("unexpected character");
    i += m[0].length;
    return { t: "raw", v: m[0] };
  };
  const root = value();
  ws();
  if (i !== s.length) fail("trailing text");
  return root;
}

export function toPlain(n) {
  if (!n) return null;
  if (n.t === "obj") {
    const o = {};
    for (const [k, v] of n.e) o[k] = toPlain(v);
    return o;
  }
  if (n.t === "arr") return n.a.map(toPlain);
  if (n.t === "str") return n.v;
  return JSON.parse(n.v);
}

export function fromPlain(v) {
  if (Array.isArray(v)) return { t: "arr", a: v.map(fromPlain) };
  if (v !== null && typeof v === "object") return { t: "obj", e: Object.keys(v).map((k) => [k, fromPlain(v[k])]) };
  if (typeof v === "string") return { t: "str", v };
  return { t: "raw", v: JSON.stringify(v) };
}

export function serializeJson(n, level) {
  const lv = level || 0;
  const pad = (k) => "\n" + "  ".repeat(k);
  if (n.t === "obj") {
    if (!n.e.length) return "{}";
    return "{" + n.e.map(([k, v]) => pad(lv + 1) + JSON.stringify(k) + ": " + serializeJson(v, lv + 1)).join(",") + pad(lv) + "}";
  }
  if (n.t === "arr") {
    if (!n.a.length) return "[]";
    return "[" + n.a.map((v) => pad(lv + 1) + serializeJson(v, lv + 1)).join(",") + pad(lv) + "]";
  }
  if (n.t === "str") return JSON.stringify(n.v);
  return n.v;
}

export function sameJson(a, b) {
  if (a === b) return true;
  if (Array.isArray(a) || Array.isArray(b)) {
    if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) if (!sameJson(a[i], b[i])) return false;
    return true;
  }
  if (a && b && typeof a === "object" && typeof b === "object") {
    const ka = Object.keys(a), kb = Object.keys(b);
    if (ka.length !== kb.length) return false;
    for (const k of ka) if (!Object.prototype.hasOwnProperty.call(b, k) || !sameJson(a[k], b[k])) return false;
    return true;
  }
  return false;
}

/** Whether a keys.json entry is one of clankshire's chords (M1 owns it: it may move or go): clankshire.focus and
 *  clankshire.close-terminal in layout:clankshire, and the layout switches of the classic view (global -> clankshire,
 *  layout:clankshire -> main). Every other entry, other clankshire.* commands included (a user's own binding, a later entry
 *  of keys/clankshire.json), is never removed or overwritten. */
function ownEntry(section, node) {
  if (!node || !SWITCH_TO[section]) return false;
  if (node.t === "str") return section === "layout:clankshire" && (node.v === "clankshire.focus" || node.v === "clankshire.close-terminal");
  if (node.t !== "obj") return false;
  const v = toPlain(node);
  return v.command === "layout.switch" && !!v.args && v.args.name === SWITCH_TO[section];
}

/** Whether an entry runs one of clankshire's commands (not Herdr's: never a warning "Herdr binds …"). */
function clankshireCommand(section, node) {
  return ownEntry(section, node) || (CLANKSHIRE_SECTIONS.indexOf(section) >= 0 && !!node && node.t === "str" && node.v.indexOf("clankshire.") === 0);
}

function section(doc, name) {
  const e = doc && doc.t === "obj" ? doc.e.find((x) => x[0] === name) : null;
  return e && e[1].t === "obj" ? e[1] : null;
}

export function chordsOf(doc) {
  const out = { focus: [], close_terminal: [], classic: [] };
  const sec = section(doc, "layout:clankshire");
  if (!sec) return out;
  for (const [k, v] of sec.e) {
    if (!ownEntry("layout:clankshire", v)) continue;
    const ks = normKeystroke(k);
    if (v.t === "str" && v.v === "clankshire.focus") out.focus.push(ks);
    else if (v.t === "str" && v.v === "clankshire.close-terminal") {
      if (GUARD.indexOf(ks) < 0) out.close_terminal.push(ks);
    } else if (v.t === "obj") out.classic.push(ks);
  }
  return out;
}

function switchTo(name) {
  return fromPlain({ command: "layout.switch", args: { name } });
}

/** The clankshire entries keys.json must hold for these chords, section by section in the order of keys/clankshire.json. */
export function clankshireEntries(chords) {
  const c = Object.assign({}, CHORDS, chords || {});
  const list = (v) => (Array.isArray(v) ? v : []).map(normKeystroke).filter(Boolean);
  return {
    global: list(c.classic).map((k) => [k, switchTo("clankshire")]),
    "layout:clankshire": list(c.focus).map((k) => [k, { t: "str", v: "clankshire.focus" }])
      .concat(list(c.close_terminal).map((k) => [k, { t: "str", v: "clankshire.close-terminal" }]))
      .concat(GUARD.map((k) => [k, { t: "str", v: "clankshire.close-terminal" }]))
      .concat(list(c.classic).map((k) => [k, switchTo("main")])),
    "mod:clankshire": TAB.map((k) => [k, { t: "str", v: "clankshire.tab" }]),
  };
}

/** The sections the chord of an action is written into (a foreign entry there blocks the key: takenBy). */
export function chordSections(id) {
  return id === "classic" ? ["global", "layout:clankshire"] : ["layout:clankshire"];
}

/** { section: { keystroke: action } } of the entries in global, layout:clankshire and mod:clankshire that are not clankshire's
 *  chords: applyChords never writes over them, so the menu rejects such a key for a chord. */
export function takenKeys(doc) {
  const out = {};
  for (const name of CLANKSHIRE_SECTIONS) {
    const sec = section(doc, name);
    out[name] = {};
    if (!sec) continue;
    for (const [k, v] of sec.e) {
      if (ownEntry(name, v)) continue;
      out[name][normKeystroke(k)] = v.t === "str" ? v.v : v.t === "obj" ? String(toPlain(v).command || "") : "";
    }
  }
  return out;
}

/** The foreign action that holds ks where the chord of id would be written, or null. */
export function takenBy(taken, id, ks) {
  for (const name of chordSections(id)) {
    const t = taken && taken[name];
    if (t && Object.prototype.hasOwnProperty.call(t, ks)) return t[ks];
  }
  return null;
}

function compactJson(n) {
  if (n.t === "obj") return "{" + n.e.map(([k, v]) => JSON.stringify(k) + ": " + compactJson(v)).join(", ") + "}";
  if (n.t === "arr") return "[" + n.a.map(compactJson).join(", ") + "]";
  return serializeJson(n);
}

/** keys.json text with clankshire's entries for these chords. Only clankshire's chord entries are touched: a chord no longer
 *  wanted is cut out with its separator, a moved one gets the new key in its place (moving it back gives the text
 *  back), a missing one is appended to its section (or the section to the file); every other byte stays as written
 *  (formatting, number spelling, foreign entries). A key held by a foreign entry in that section is never written
 *  over (that chord is left out). On a file `tools/clankshire install` wrote this gives the bytes Python's merge_keys +
 *  json.dump(indent=2) would; writing twice changes nothing. */
export function applyChordsText(text, chords) {
  const src = String(text);
  const doc = parseJson(src);
  if (doc.t !== "obj") throw new Error("keys.json: not an object");
  if (CLANKSHIRE_SECTIONS.some((n) => (section(doc, n) || {}).dup) || doc.dup) {
    return applyChordsText(serializeJson(doc) + (/\n$/.test(src) ? "\n" : ""), chords);    // repeated keys: as Python reads it
  }
  const want = clankshireEntries(chords);
  const edits = [];
  const multi = (n) => src.slice(n.s, n.end).indexOf("\n") >= 0;
  /** The text between two entries of an object (after the comma), or after "{" for a lone entry. */
  const sepOf = (n) => {
    if (n.e.length >= 2) {
      const t = src.slice(n.e[0][1].end, n.e[1][2].ks);
      return t.slice(t.indexOf(",") + 1);
    }
    const t = src.slice(n.s + 1, n.e[0][2].ks);
    return t || " ";
  };
  const rootMulti = !doc.e.length || multi(doc);
  const addSections = [];
  for (const name of CLANKSHIRE_SECTIONS) {
    const entries = want[name];
    const re = doc.e.find((x) => x[0] === name);
    if (re && re[1].t !== "obj") continue;              // not an object of entries: not clankshire's to fix
    const sec = re ? re[1] : null;
    if (!sec) {
      if (entries.length) addSections.push([name, { t: "obj", e: entries }]);
      continue;
    }
    const style = (v, level) => (multi(sec) ? serializeJson(v, level) : compactJson(v));
    const keep = entries.map((x) => x[0]);
    const has = sec.e.map((x) => normKeystroke(x[0]));
    const missing = entries.filter((x) => has.indexOf(x[0]) < 0);
    const items = sec.e.map(([k, v, m]) => {
      if (!ownEntry(name, v) || keep.indexOf(normKeystroke(k)) >= 0) return { k: normKeystroke(k), v, m, live: true };
      const same = JSON.stringify(toPlain(v));
      const i = missing.findIndex((x) => JSON.stringify(toPlain(x[1])) === same);
      if (i < 0) return { m, v, live: false };
      const nw = missing.splice(i, 1)[0];
      edits.push({ s: m.ks, e: m.ke, t: JSON.stringify(nw[0]) });
      return { k: nw[0], v, m, live: true };
    });
    const add = [];
    for (const [k, v] of entries) {
      const it = items.find((x) => x.live && x.k === k);
      if (!it) add.push([k, v]);
      else if (ownEntry(name, it.v) && JSON.stringify(toPlain(it.v)) !== JSON.stringify(toPlain(v))) {
        edits.push({ s: it.v.s, e: it.v.end, t: style(v, 2) });
      }                                                 // a foreign entry on that key stays: the chord is left out
    }
    const live = items.filter((x) => x.live);
    if (!live.length) {
      if (add.length) edits.push({ s: sec.s, e: sec.end, t: rootMulti ? serializeJson({ t: "obj", e: add }, 1) : compactJson({ t: "obj", e: add }) });
      else if (items.length) edits.push({ s: sec.s + 1, e: sec.end - 1, t: "" });
      continue;
    }
    // runs of removed entries: from the end of the entry before to the end of the last one, or (at the start) from
    // the first key to the key of the next entry that stays
    for (let i = 0; i < items.length;) {
      if (items[i].live) {
        i++;
        continue;
      }
      let j = i;
      while (j + 1 < items.length && !items[j + 1].live) j++;
      if (i > 0) edits.push({ s: items[i - 1].v.end, e: items[j].v.end, t: "" });
      else edits.push({ s: items[0].m.ks, e: items[j + 1].m.ks, t: "" });
      i = j + 1;
    }
    if (add.length) {
      const sep = sepOf(sec);
      const last = live[live.length - 1];
      edits.push({ s: last.v.end, e: last.v.end, t: add.map(([k, v]) => "," + sep + JSON.stringify(k) + ": " + style(v, 2)).join("") });
    }
  }
  if (addSections.length) {
    if (!doc.e.length) return serializeJson({ t: "obj", e: addSections }) + (/\n$/.test(src) ? "\n" : "");
    const sep = sepOf(doc);
    const end = doc.e[doc.e.length - 1][1].end;
    edits.push({ s: end, e: end, t: addSections.map(([k, v]) => "," + sep + JSON.stringify(k) + ": " + (rootMulti ? serializeJson(v, 1) : compactJson(v))).join("") });
  }
  edits.sort((x, y) => y.s - x.s || (y.e - y.s) - (x.e - x.s));
  let out = src;
  for (const ed of edits) out = out.slice(0, ed.s) + ed.t + out.slice(ed.e);
  return out;
}

/** applyChordsText on a tree (written as Python writes it first): a new tree. */
export function applyChords(doc, chords) {
  return parseJson(applyChordsText(serializeJson(doc && doc.t === "obj" ? doc : { t: "obj", e: [] }), chords));
}

export function appBinds(doc) {
  const out = {};
  for (const name of BIND_SECTIONS) {
    const sec = section(doc, name);
    if (!sec) continue;
    for (const [k, v] of sec.e) {
      if (clankshireCommand(name, v)) continue;
      const ks = normKeystroke(k);
      const action = v.t === "str" ? v.v : v.t === "obj" ? String(toPlain(v).command || "") : "";
      (out[ks] = out[ks] || []).push({ section: name, action });
    }
  }
  return out;
}

const HYPR_MODS = [[4, "ctrl"], [8, "alt"], [1, "shift"], [64, "super"]];
const HYPR_KEYS = {
  return: "enter", escape: "escape", space: "space", tab: "tab", backspace: "backspace", delete: "delete",
  prior: "pageup", next: "pagedown", page_up: "pageup", page_down: "pagedown", left: "left", right: "right",
  up: "up", down: "down", home: "home", end: "end", insert: "insert", print: "print",
};

export function hyprKeys(binds) {
  const out = [];
  for (const b of Array.isArray(binds) ? binds : []) {
    if (!b || typeof b.key !== "string" || !b.key || b.mouse) continue;
    const raw = b.key.toLowerCase();
    if (raw.indexOf(":") >= 0) continue;               // code:24, mouse:272
    const key = HYPR_KEYS[raw] || raw;
    const m = Number(b.modmask) || 0;
    const ks = HYPR_MODS.filter(([bit]) => (m & bit) !== 0).map((x) => x[1]).concat([key]).join("-");
    const n = normKeystroke(ks);
    if (n && out.indexOf(n) < 0) out.push(n);
  }
  return out;
}

/** A keystroke as the user reads it: modifiers from modNames ({ ctrl: "Ctrl", … }), the key from nameOf(key)
 *  ("ctrl-shift-w" -> "Ctrl+Shift+W", "escape" -> nameOf("escape")). */
export function keystrokeLabel(ks, modNames, nameOf) {
  const p = parseKeystroke(ks);
  if (!p.key) return "";
  const key = nameOf ? nameOf(p.key) : p.key;
  const k = key && key.length === 1 ? key.toUpperCase() : key;
  return p.mods.map((m) => (modNames && modNames[m]) || m).concat([k]).join("+");
}
