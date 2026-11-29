// settings.js - the settings (Spec 04 §14, package M1). Opened from the pause menu ("Einstellungen", args
// { from: "pause" }), later also from the start menu (M2). The menu lies in the world, never over a terminal, so Esc
// is allowed here: W/S or the arrows choose, Enter opens or changes, A/D or left/right change a value, Esc goes back
// (from the sections to the pause menu when it came from there, else closed). Every change takes effect at once and
// is saved in client.json (through host/store.js, like the pause menu); the chords also in keys.json
// (host/keysfile.js: only clankshire's entries, written like tools/clankshire install).
//
// Sections:
//   Keys      every action of the engine's tables at run time (input.js DEFAULT_KEYS: world and menus;
//             pure/dialog.js KEYS: dialog view; pure/keys.js CHORDS: chords of keys.json); an action added there shows
//             up without a change here. A row has its keys as slots, then "+" (add) and "↺" (reset the action);
//             left/right choose the slot, Enter waits for the new key or combination (world.panel.capture: input.js
//             hands chords to the panel then), Del/Backspace removes the slot's key. Rules (pure/keys.js checkKey):
//             Esc never for the dialog view (user decision G2), single letters only for the world and menus, a chord
//             needs Ctrl/Alt/Super, world keys never have them. A key another action has (where both would clash) is
//             offered for a swap (Enter swaps, Esc cancels). Warnings: keys programs in the terminal need (chords),
//             entries of keys.json that are not clankshire's (read when the menu opens) and Hyprland's bindings
//             (`hyprctl binds -j` when the menu opens). A chord on a key keys.json already binds to something else
//             in the section it goes into is rejected (applyChordsText never writes over it). The menu's own ways
//             (interact, back, up, down) always keep a key: removing or swapping away the last one is rejected, and
//             in this menu Enter, Esc and the arrows always act as interact, back and the directions when they mean
//             no menu action (so "reset" stays reachable whatever client.json says). First row: reset every key.
//             World, menu and dialog keys: client.json "keys" (only actions that differ from their defaults); chords
//             also there as a copy (input.js world.chords) and in keys.json.
//   Language  English / Deutsch (client.json "lang"; strings.js, at once with the next settle).
//   Movement  movement mode (free, corner, snap, grid), rest spot (anywhere / nearest tile: free_drift_after_s 0 or
//             the seconds), drift after / drift time (free_drift_after_s, free_drift_s), sit down after (sit_after_s,
//             0 = never).
//   Display   zoom (n: "auto", 2, 3), animations On / Pause when hidden (default) / Off (client.json "animations":
//             "on", "hidden", false; pure/animclock.js, N1), default theme (client.json "theme": the themes of the
//             build), own character (client.json "char": the characters of the current theme, default the theme's
//             player_character), player name (client.json "name", a text field).
//   World     (C4, Spec 04 §14) day/night on/off (client.json "daynight", default on), weather real / random / off
//             ("weather", default random) with its place (text field, "weather_place"), life on/off ("life", default
//             on), show levels on/off ("levels", default on: the level beside the name in the tag and the level-up
//             notice, systems/stats.js, E3), the three filter templates (client.json "filter_templates" of
//             systems/filter.js): Enter on a set one clears it, on an empty one saves the active filter there.
//             Day/night and weather act at once (E1: systems/daynight.js, systems/weather.js,
//             settings.changed); life acts at once (E2, systems/life.js).
//   Sound     sounds on/off and volume, music on/off and volume (client.json sounds_on, sounds_volume, music_on,
//             music_volume; systems/audio.js, E4), reminder sound (notice_reminder, B4), music pause over an open
//             terminal (music_terminal_pause, default on), footstep sounds (sound_steps, default off).
// Width: at most PANEL_W drawing pixels and never wider than the window (skin.panelWidth); long lines wrap.
// Key hints name the current keys of the actions (menuKey, also used by the pause menu), not fixed ones.
import { div } from "gpui-kit";
import { h_flex, v_flex, Input, InputState } from "gpui-base";
import { DEFAULT_KEYS, buildKeymap, trackInput } from "../input.js";
import { KEYS as DIALOG_KEYS } from "../pure/dialog.js";
import {
  CHORDS, GUARD, actionList, currentKeys, keyFor, checkKey, conflictsOf, clashPairs, assign, warnings, normKeystroke,
  parseKeystroke, keystrokeLabel, sameJson, takenBy,
} from "../pure/keys.js";
import { readKeys, writeChords, hyprBinds } from "../host/keysfile.js";
import { MODES, DEFAULT_MODE, DRIFT_AFTER_S, DRIFT_S, SIT_AFTER_S } from "../player.js";
import { keyName } from "../strings.js";
import { ANIM_MODES, animMode, animValue } from "../pure/animclock.js";

export const PANEL_W = 300;            // drawing pixels
export const VISIBLE = 10;             // rows of a section shown at once
export const SECTIONS = ["keys", "language", "movement", "display", "world", "sound"];
export const WEATHER = ["real", "random", "off"];     // C4: client.json "weather" (Spec 04 §14, §15)
const TEXT_MAX = { name: 40, weather_place: 60 };     // text rows and their longest value
// C4: switches of systems that may not exist yet (Spec 04 §15, §16): saved now, settings.changed tells the system
// once it is registered (registry.js); the line below the section names those still missing (world.systemIds).
const LATER = {};                                     // E1 and E2: every World key acts at once
const N_CHOICES = ["auto", 2, 3];
const VOLUMES = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100];
const DRIFT_STEPS = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 30, 45, 60];
const SIT_STEPS = [0, 3, 5, 10, 15, 20, 30, 45, 60, 90, 120];
const REMOVE_KEYS = ["delete", "backspace"];
// The menus' own ways: never left without a key (else the menus could not be left or used, nor the keys reset).
export const REQUIRED = ["interact", "back", "up", "down"];
const MENU_ACTIONS = ["up", "down", "left", "right", "interact", "back"];
// In this menu these raw keys always work as these actions when they mean no menu action (the way back to "reset").
const RAW_MENU = { escape: "back", enter: "interact", up: "up", down: "down", left: "left", right: "right" };

/** The name of the current key of a menu action for a hint (client.json "keys" over the defaults, as input.js maps
 *  them): Enter, Esc and the arrows first when they are among the keys, else the first key; "updown" names up and
 *  down together. */
export function menuKey(world, S, id) {
  const keys = buildKeymap(world && world.settings ? world.settings.keys : null).keys;
  const pick = (a, pref) => {
    const l = Array.isArray(keys[a]) ? keys[a] : DEFAULT_KEYS[a] || [];
    return l.indexOf(pref) >= 0 ? pref : l[0] || null;
  };
  if (id === "updown") {
    const u = pick("up", "up"), d = pick("down", "down");
    if (u === "up" && d === "down") return S.keyNames.updown;
    return [u, d].filter(Boolean).map((k) => keyName(k, S)).join("/");
  }
  const k = pick(id, id === "interact" ? "enter" : id === "back" ? "escape" : id);
  return k ? keyName(k, S) : "–";
}

function seconds(world, key, def) {
  const v = world.settings ? world.settings[key] : undefined;
  if (v === undefined || v === null || v === "") return def;
  const n = Number(v);
  return Number.isFinite(n) ? Math.max(0, n) : def;
}

/** The next value of a list in direction dir (wraps); a value not in the list starts from the nearest. */
function step(list, cur, dir) {
  let i = list.findIndex((v) => v === cur);
  if (i < 0) {
    const n = Number(cur);
    i = Number.isFinite(n) ? list.reduce((b, v, j) => (Math.abs(v - n) < Math.abs(list[b] - n) ? j : b), 0) : 0;
  }
  return list[(i + dir + list.length) % list.length];
}

const panel = {
  id: "settings",

  init(ctx) {
    this.ctx = ctx;
    this.s = null;
    this.inp = null;
    this.field = null;
    this.list = null;
  },

  // ---- open and close ------------------------------------------------------------------------------------------
  open(world, args) {
    const a = args && typeof args === "object" ? args : {};
    const from = a.from || (typeof args === "string" && args ? args : null);
    this.list = actionList(DEFAULT_KEYS, DIALOG_KEYS, CHORDS);
    this.s = {
      from, view: SECTIONS.indexOf(a.section) >= 0 ? a.section : "sections", sel: { sections: 0 }, slot: 0,
      capture: null, pending: null, msg: null, editing: false, lastEnter: 0, changes: 0,
      file: { state: "loading", error: null, path: null, chords: null, binds: {}, taken: {}, writes: 0, last: null },
      hypr: { state: "loading", keys: [], error: null },
    };
    if (this.s.view !== "sections") this.s.sel.sections = SECTIONS.indexOf(this.s.view);
    world.panel.capture = false;
    this.load(world);
  },

  close(world) {
    if (this.s && this.s.editing) this.ctx.focusMap();
    this.s = null;
    if (world.panel) world.panel.capture = false;
  },

  /** keys.json and Hyprland's bindings, read when the menu opens (asynchronous; the logic tick redraws). */
  load(world) {
    const s = this.s;
    readKeys().then((r) => {
      if (this.s !== s) return;
      s.file.path = r.path;
      if (!r.ok) {
        s.file.state = "error";
        s.file.error = r.error;
      } else {
        s.file.state = "ok";
        s.file.chords = r.chords;
        s.file.binds = r.binds;
        s.file.taken = r.taken || {};
        this.mirrorChords(world, r.chords);
      }
      world.dirty = true;
    }, (e) => {
      if (this.s !== s) return;
      s.file.state = "error";
      s.file.error = String(e && e.message ? e.message : e);
      world.dirty = true;
    });
    hyprBinds().then((r) => {
      if (this.s !== s) return;
      s.hypr = { state: r.ok ? "ok" : "error", keys: r.keys, error: r.error };
      world.dirty = true;
    });
  },

  // ---- client.json -------------------------------------------------------------------------------------------
  /** Client settings into world.settings and client.json at once (undefined removes a key), settings.changed for
   *  the systems; like the pause menu (store.data is the saved file, world.settings may hold debug values). */
  setClient(world, patch) {
    const store = this.ctx.store;
    const base = Object.assign({}, (store && store.data["client.json"]) || {});
    for (const k of Object.keys(patch)) {
      if (patch[k] === undefined) {
        delete base[k];
        delete world.settings[k];
      } else {
        base[k] = patch[k];
        world.settings[k] = patch[k];
      }
    }
    if (this.s) this.s.changes++;
    if (store) {
      store.data["client.json"] = base;
      store.save("client.json", base).catch((e) => {
        world.errors.push({ t: Date.now(), where: "client.json", msg: String(e && e.message ? e.message : e) });
      });
    }
    for (const k of Object.keys(patch)) this.ctx.emit("settings.changed", { key: k, value: patch[k] === undefined ? null : patch[k] });
    world.dirty = true;
  },

  // ---- keys --------------------------------------------------------------------------------------------------
  /** Current keys of every action: client.json "keys" over the defaults; the chords from keys.json when read. */
  keys(world) {
    const ov = Object.assign({}, (world.settings && world.settings.keys) || {});
    if (this.s && this.s.file.chords) Object.assign(ov, this.s.file.chords);
    return currentKeys(this.list, ov);
  },

  /** client.json "keys" from a full table: only what differs from the defaults (chords as a copy of keys.json). */
  overrides(keys) {
    const out = {};
    for (const a of this.list) if (!sameJson(keys[a.id], a.defaults)) out[a.id] = keys[a.id].slice();
    return out;
  },

  /** keys.json says other chords than the copy in client.json (edited by hand, or never copied): copy them. */
  mirrorChords(world, chords) {
    const own = (world.settings && world.settings.keys) || {};
    const before = currentKeys(this.list, own);
    const after = currentKeys(this.list, Object.assign({}, own, chords));
    if (sameJson(this.overrides(before), this.overrides(after))) return;
    this.saveKeys(world, after, false);
  },

  /** Saves a full key table: client.json "keys", and keys.json when a chord changed (writeChords). */
  saveKeys(world, keys, chordsChanged) {
    const ov = this.overrides(keys);
    this.setClient(world, { keys: Object.keys(ov).length ? ov : undefined });
    if (!chordsChanged) return;
    const s = this.s;
    const chords = {};
    for (const id of Object.keys(CHORDS)) chords[id] = keys[id].slice();
    if (s.file.state === "error") {
      s.file.last = "missing";
      return;
    }
    s.file.chords = chords;
    s.file.last = "writing";
    writeChords(chords).then((r) => {
      if (this.s === s) {
        s.file.last = r.result;
        s.file.error = r.error;
        if (r.result === "written") s.file.writes++;
        if (r.taken) s.file.taken = r.taken;
        if (r.chords) {
          s.file.chords = r.chords;
          // a chord a foreign entry holds was left out (keys.json changed while the menu was open): say so and
          // keep client.json's copy to what keys.json says
          if (!sameJson(r.chords, chords)) {
            s.file.last = "blocked";
            this.mirrorChords(world, r.chords);
          }
        }
      }
      if (r.result === "written") world.keysFileWrites = (world.keysFileWrites || 0) + 1;   // input.js binds Tab again
      world.dirty = true;
    }, (e) => {
      if (this.s === s) {
        s.file.last = "error";
        s.file.error = String(e && e.message ? e.message : e);
      }
      world.dirty = true;
    });
  },

  action(id) {
    return this.list.find((a) => a.id === id) || null;
  },

  label(id) {
    const T = this.ctx.strings.settings;
    return (T.actions && T.actions[id]) || id;
  },

  keyText(ks) {
    const S = this.ctx.strings, T = S.settings;
    return keystrokeLabel(ks, T.mods, (k) => (T.keyNames && T.keyNames[k]) || keyName(k, S));
  },

  say(kind, code, text) {
    this.s.msg = { kind, code, text };
  },

  /** Warnings for a key of an action: [{ kind, text }]. */
  warnsOf(scope, ks) {
    const T = this.ctx.strings.settings;
    const s = this.s;
    return warnings(scope, ks, s.file.binds, s.hypr.keys).map((w) => ({
      kind: w.kind,
      text: w.kind === "herdr" ? T.warn.herdr(this.keyText(ks), w.action) : T.warn[w.kind](this.keyText(ks)),
    }));
  },

  /** The keys section's rows: reset all, then every action. */
  keyRows(world) {
    const keys = this.keys(world);
    return [{ id: "reset_all", kind: "reset_all" }].concat(this.list.map((a) => ({
      id: a.id, kind: "action", scope: a.scope, keys: keys[a.id] || [], defaults: a.defaults,
    })));
  },

  startCapture(world, id, slot) {
    this.s.capture = { id, slot };
    this.s.pending = null;
    world.panel.capture = true;
    const T = this.ctx.strings.settings;
    this.say("info", "capture", () => T.capture(this.label(id)));
  },

  endCapture(world) {
    this.s.capture = null;
    world.panel.capture = false;
  },

  /** The first menu action (REQUIRED) a key table leaves without a key, or null. */
  lockout(keys) {
    for (const id of REQUIRED) if (this.action(id) && !(keys[id] || []).length) return id;
    return null;
  },

  /** Rejects a key table that leaves a menu action without a key, or that adds a clash `before` did not have (two
   *  actions on one key where both act; message); true when it is fine. */
  allowed(keys, before) {
    const T = this.ctx.strings.settings;
    const id = this.lockout(keys);
    if (id) {
      this.say("error", "required", () => T.errors.required(this.label(id)));
      return false;
    }
    const had = before ? clashPairs(this.list, before) : [];
    const added = clashPairs(this.list, keys).filter((p) => had.indexOf(p) < 0);
    if (!added.length) return true;
    const [a, b, ks] = added[0].split("|");
    this.say("error", "duplicate", () => T.errors.duplicate(this.keyText(ks), this.label(a), this.label(b)));
    return false;
  },

  captureKey(e, world) {
    const s = this.s, T = this.ctx.strings.settings;
    if (e.held) return true;
    const { id, slot } = s.capture;
    const a = this.action(id);
    const p = parseKeystroke(e.keystroke || e.key);
    this.endCapture(world);
    if (p.key === "escape" && !p.mods.length) {
      if (a.scope === "dialog") this.say("error", "esc_dialog", () => T.errors.esc_dialog);
      else this.say("info", "cancelled", () => T.cancelled);
      return true;
    }
    const ks = keyFor(a.scope, e.keystroke || e.key);
    const why = checkKey(a.scope, ks);
    if (why) {
      const name = this.keyText(ks);
      this.say("error", why, () => (typeof T.errors[why] === "function" ? T.errors[why](name) : T.errors[why] || why));
      return true;
    }
    const foreign = a.scope === "chord" ? takenBy(s.file.taken, id, ks) : null;
    if (foreign) {
      const name = this.keyText(ks);
      this.say("error", "taken", () => T.errors.taken(name, foreign));
      return true;
    }
    const keys = this.keys(world);
    const others = conflictsOf(this.list, keys, id, ks);
    if (others.length) {
      s.pending = { id, slot, ks, other: others[0], others };
      this.say("warn", "conflict", () => T.conflict(this.keyText(ks), others.map((o) => this.label(o))));
      return true;
    }
    this.apply(world, id, slot, ks, false);
    return true;
  },

  pendingKey(e, world) {
    const s = this.s, T = this.ctx.strings.settings;
    if (e.held) return true;
    const p = s.pending;
    s.pending = null;
    if (e.action === "interact" || e.key === "enter") {
      if (this.apply(world, p.id, p.slot, p.ks, true)) this.say("info", "swapped", () => T.swapped(this.keyText(p.ks), p.others.map((o) => this.label(o))));
    } else {
      this.say("info", "cancelled", () => T.cancelled);
    }
    return true;
  },

  apply(world, id, slot, ks, swap) {
    const T = this.ctx.strings.settings;
    const before = this.keys(world);
    const keys = assign(this.list, before, id, slot, ks, swap);
    if (!this.allowed(keys, before)) return false;
    const chordsChanged = Object.keys(CHORDS).some((c) => !sameJson(before[c], keys[c]));
    this.saveKeys(world, keys, chordsChanged);
    const a = this.action(id);
    const warns = this.warnsOf(a.scope, ks);
    const list = keys[id].map((k) => this.keyText(k)).join(" / ");
    this.say(warns.length ? "warn" : "info", warns.length ? "warn" : "set",
      () => [T.set(this.label(id), keys[id].map((k) => this.keyText(k)).join(" / "))].concat(this.warnsOf(a.scope, ks).map((w) => w.text)).join(" "));
    this.s.msg.chord = chordsChanged;
    this.s.lastSet = { id, ks, keys: keys[id].slice(), swap: !!swap, warn: warns.map((w) => w.kind), text: list };
    return true;
  },

  removeKey(world, row) {
    const T = this.ctx.strings.settings;
    const keys = this.keys(world);
    const before = this.keys(world);
    const l = keys[row.id];
    if (this.s.slot >= l.length) return;
    const k = l[this.s.slot];
    keys[row.id] = l.filter((_, i) => i !== this.s.slot);
    if (!this.allowed(keys, before)) return;
    this.saveKeys(world, keys, row.scope === "chord");
    this.say("info", "removed", () => T.removed(this.keyText(k), this.label(row.id)));
    this.s.msg.chord = row.scope === "chord";
  },

  resetAction(world, row) {
    const T = this.ctx.strings.settings;
    const before = this.keys(world);
    const keys = this.keys(world);
    keys[row.id] = row.defaults.slice();
    // a default key another action holds now: that one gives it up (the defaults never clash with each other)
    for (const k of row.defaults) {
      for (const other of conflictsOf(this.list, keys, row.id, k)) keys[other] = keys[other].filter((x) => x !== k);
    }
    if (!this.allowed(keys, before)) return;
    const chordsChanged = Object.keys(CHORDS).some((c) => !sameJson(keys[c], before[c]));
    this.saveKeys(world, keys, chordsChanged || row.scope === "chord");
    this.say("info", "reset", () => T.resetOne(this.label(row.id)));
    this.s.msg.chord = chordsChanged || row.scope === "chord";
  },

  resetAll(world) {
    const T = this.ctx.strings.settings;
    const keys = currentKeys(this.list, {});
    this.saveKeys(world, keys, true);
    this.say("info", "reset_all", () => T.resetAll);
    this.s.msg.chord = true;
  },

  // ---- other sections ----------------------------------------------------------------------------------------
  /** Rows of a section other than keys: { id, kind: "choice" | "text", value, text() }. */
  rows(world, view) {
    const S = this.ctx.strings, T = S.settings, A = this.ctx.assets;
    const st = world.settings || {};
    const onOff = (v) => (v ? T.on : T.off);
    if (view === "language") {
      const lang = st.lang === "de" ? "de" : "en";
      return [{ id: "lang", kind: "choice", value: lang, text: () => T.langNames[lang] }];
    }
    if (view === "movement") {
      const mode = MODES.includes(st.movement) ? st.movement : DEFAULT_MODE;
      const after = seconds(world, "free_drift_after_s", DRIFT_AFTER_S);
      const dur = seconds(world, "free_drift_s", DRIFT_S);
      const sit = seconds(world, "sit_after_s", SIT_AFTER_S);
      return [
        { id: "movement", kind: "choice", value: mode, text: () => S.movementNames[mode] || mode },
        { id: "rest", kind: "choice", value: after > 0 ? "tile" : "free", text: () => S.restNames[after > 0 ? "tile" : "free"] },
        { id: "drift_after", kind: "choice", value: after, text: () => (after > 0 ? T.seconds(after) : T.never) },
        { id: "drift_s", kind: "choice", value: dur, text: () => T.seconds(dur) },
        { id: "sit_after", kind: "choice", value: sit, text: () => (sit > 0 ? T.seconds(sit) : T.never) },
      ];
    }
    if (view === "display") {
      const n = st.n === 2 || st.n === 3 ? st.n : "auto";
      const anim = animMode(st);
      const themes = A ? A.themeIds() : [];
      // The saved default theme (Spec 01 §6: client.json "theme", else the content's), not the theme of this run
      // (world.settings.theme may hold debug:set:theme or a free map chosen in the start menu, M2).
      const saved = (this.ctx.store && this.ctx.store.data["client.json"]) || {};
      const theme = themes.includes(saved.theme) ? saved.theme : (A && A.manifest.default_theme) || world.themeId || themes[0];
      const char = st.char || null;
      const pc = (world.theme && (world.theme.player_character || world.theme.fallback_character)) || "";
      const charName = (id) => (A ? A.character(id).name || id : id);
      return [
        { id: "n", kind: "choice", value: n, text: () => (n === "auto" ? T.auto : T.factor(n)) },
        { id: "animations", kind: "choice", value: anim, text: () => (T.animNames && T.animNames[anim]) || anim },
        { id: "theme", kind: "choice", value: theme, text: () => (A && A.theme(theme) && A.theme(theme).name) || theme },
        { id: "char", kind: "choice", value: char, text: () => (char ? charName(char) : T.themeDefault(charName(pc))) },
        { id: "name", kind: "text", value: st.name || "", text: () => st.name || T.noName },
        { id: "start_menu", kind: "choice", value: st.start_menu !== false, text: () => onOff(st.start_menu !== false) },   // M2
      ];
    }
    if (view === "world") {
      const weather = WEATHER.includes(st.weather) ? st.weather : "random";
      const tpls = world.filterApi ? world.filterApi.templates() : [null, null, null];
      const conds = (f) => (f.projects || []).length + (f.states || []).length + (f.activities || []).length
        + (f.chars || []).length + (f.text ? 1 : 0);
      return [
        { id: "daynight", kind: "choice", value: st.daynight !== false, text: () => onOff(st.daynight !== false) },
        { id: "weather", kind: "choice", value: weather, text: () => T.weatherNames[weather] },
        { id: "weather_place", kind: "text", value: st.weather_place || "", text: () => st.weather_place || T.noPlace },
        { id: "life", kind: "choice", value: st.life !== false, text: () => onOff(st.life !== false) },
        { id: "levels", kind: "choice", value: st.levels !== false, text: () => onOff(st.levels !== false) },   // E3
      ].concat(tpls.map((f, i) => ({ id: `filter_tpl${i + 1}`, kind: "template", slot: i + 1, value: f ? conds(f) : null,
        text: () => (f ? T.tplSet(conds(f)) : T.tplEmpty) })));
    }
    if (view === "sound") {
      const vol = (k, d) => (Number.isFinite(Number(st[k])) ? Number(st[k]) : d);
      const sOn = st.sounds_on !== false, mOn = st.music_on !== false;
      const sv = vol("sounds_volume", 80), mv = vol("music_volume", 60);
      return [
        { id: "sounds_on", kind: "choice", value: sOn, text: () => onOff(sOn) },
        { id: "sounds_volume", kind: "choice", value: sv, text: () => T.percent(sv) },
        { id: "music_on", kind: "choice", value: mOn, text: () => onOff(mOn) },
        { id: "music_volume", kind: "choice", value: mv, text: () => T.percent(mv) },
        { id: "notice_reminder", kind: "choice", value: st.notice_reminder !== false, text: () => onOff(st.notice_reminder !== false) },
        // E4: the music pauses while a terminal is open over the map (default on); footstep sounds (default off)
        { id: "music_terminal_pause", kind: "choice", value: st.music_terminal_pause !== false, text: () => onOff(st.music_terminal_pause !== false) },
        { id: "sound_steps", kind: "choice", value: st.sound_steps === true, text: () => onOff(st.sound_steps === true) },
      ];
    }
    return [];
  },

  /** Changes a row of the sections language, movement, display, sound by one step (dir -1 or +1). */
  change(world, row, dir) {
    const A = this.ctx.assets;
    const v = row.value;
    if (row.id === "lang") this.setClient(world, { lang: v === "de" ? "en" : "de" });
    else if (row.id === "movement") this.setClient(world, { movement: step(MODES, v, dir) });
    else if (row.id === "rest") {
      if (v === "tile") {
        this.lastDrift = seconds(world, "free_drift_after_s", DRIFT_AFTER_S);
        this.setClient(world, { free_drift_after_s: 0 });
      } else this.setClient(world, { free_drift_after_s: this.lastDrift > 0 ? this.lastDrift : DRIFT_AFTER_S });
    } else if (row.id === "drift_after") this.setClient(world, { free_drift_after_s: step([0].concat(DRIFT_STEPS), v, dir) });
    else if (row.id === "drift_s") this.setClient(world, { free_drift_s: step(DRIFT_STEPS, v, dir) });
    else if (row.id === "sit_after") this.setClient(world, { sit_after_s: step(SIT_STEPS, v, dir) });
    else if (row.id === "n") this.setClient(world, { n: step(N_CHOICES, v, dir) });
    else if (row.id === "animations") this.setClient(world, { animations: animValue(step(ANIM_MODES, v, dir)) });
    else if (["sounds_on", "music_on", "notice_reminder", "music_terminal_pause", "sound_steps", "start_menu", "daynight", "life", "levels"].includes(row.id)) this.setClient(world, { [row.id]: !v });
    else if (row.id === "weather") this.setClient(world, { weather: step(WEATHER, v, dir) });
    else if (row.kind === "template") this.template(world, row);
    else if (row.id === "sounds_volume" || row.id === "music_volume") this.setClient(world, { [row.id]: step(VOLUMES, v, dir) });
    else if (row.id === "theme") {
      const ids = A ? A.themeIds() : [];
      if (ids.length) this.setClient(world, { theme: step(ids, v, dir) });      // themes.js switches in settle()
    } else if (row.id === "char") {
      const ids = [null].concat(A ? A.charIds() : []);
      const next = step(ids, v, dir);
      this.setClient(world, { char: next || undefined });
      const t = world.theme || {};
      world.player.charId = next || t.player_character || t.fallback_character || world.player.charId;
    }
  },

  /** A filter template row (C4): a set one is cleared, an empty one takes the active filter. */
  template(world, row) {
    const T = this.ctx.strings.settings, api = world.filterApi;
    if (!api) return;
    if (row.value != null) {
      api.drop(row.slot);
      this.say("info", "tpl_cleared", () => T.tplCleared(row.slot));
    } else if (api.active()) {
      api.save(row.slot);
      this.say("info", "tpl_saved", () => T.tplSaved(row.slot));
    } else {
      this.say("info", "tpl_nofilter", () => T.tplNoFilter);
    }
    if (this.s) this.s.changes++;
    this.ctx.emit("settings.changed", { key: "filter_templates", value: api.templates() });
    world.dirty = true;
  },

  // ---- player name (text field, Spec 02 §9) -------------------------------------------------------------------
  ensureInput() {
    if (this.inp) return;
    this.inp = InputState.new({});
    this.field = trackInput(this.inp);
    this.inp.on("submit", (e, cx) => {
      if (!this.s || !this.s.editing || Date.now() - this.s.lastEnter < 300) return;
      this.commitName(this.ctx.world);
      this.s.lastSubmit = Date.now();                 // its key event may still come: swallowed in key()
      this.ctx.settle(cx);
    });
  },

  startEdit(world, id) {
    this.ensureInput();
    const s = this.s;
    s.editing = true;
    s.editId = id || "name";
    try {
      this.inp.set_value((world.settings && world.settings[s.editId]) || "");
      this.inp.focus();
    } catch {}
    this.ctx.after(50, () => {
      if (this.s === s && s.editing) try { this.inp.focus(); } catch {}
    });
    const T = this.ctx.strings.settings;
    this.say("info", "edit", () => T.hint.type);
  },

  commitName(world) {
    const s = this.s;
    s.editing = false;
    s.lastEnter = Date.now();
    let v = "";
    try {
      v = String(this.inp.value() || "").replace(/\s+/g, " ").trim().slice(0, TEXT_MAX[s.editId] || 40);
    } catch {}
    this.setClient(world, { [s.editId || "name"]: v });
    s.msg = null;
    this.ctx.focusMap();
  },

  editKey(e, world) {
    const s = this.s;
    if (e.held) return true;
    if (e.key === "enter") {
      if (Date.now() - s.lastEnter > 300) this.commitName(world);
    } else if (e.key === "escape") {
      s.editing = false;
      s.msg = null;
      this.ctx.focusMap();
    }
    return true;                                      // letters belong to the field
  },

  focusTarget() {
    return this.s && this.s.editing ? this.field : null;
  },

  /** debug:type: replaces the text of the open text field (tests without real keys); Enter then saves it. */
  typeText(text) {
    if (!this.s || !this.s.editing || !this.inp) throw new Error("settings: no text field open");
    this.inp.set_value(String(text));
  },

  // ---- keys of the menu --------------------------------------------------------------------------------------
  leave() {
    if (this.s && this.s.from === "pause") this.ctx.openPanel("pause", { sel: "settings" });
    else this.ctx.closePanel();
  },

  key(e, world) {
    const s = this.s;
    if (!s) return false;
    if (s.editing) return this.editKey(e, world);
    if (s.capture) return this.captureKey(e, world);
    if (s.pending) return this.pendingKey(e, world);
    const act = MENU_ACTIONS.indexOf(e.action) >= 0 ? e.action : RAW_MENU[e.key] || e.action;
    if (e.held && act !== "up" && act !== "down") return true;     // a repeat only moves the selection
    if (e.key === "enter" && Date.now() - (s.lastSubmit || 0) < 300) {    // the Enter that saved the name
      s.lastSubmit = 0;
      return true;
    }
    if (s.view === "sections") {
      const i = s.sel.sections || 0;
      if (act === "up") s.sel.sections = (i + SECTIONS.length - 1) % SECTIONS.length;
      else if (act === "down") s.sel.sections = (i + 1) % SECTIONS.length;
      else if (act === "interact" || act === "right") {
        s.view = SECTIONS[i];
        s.slot = 0;
        s.msg = null;
      } else if (act === "back") this.leave();
      return true;
    }
    const rows = s.view === "keys" ? this.keyRows(world) : this.rows(world, s.view);
    const n = rows.length;
    const i = Math.min(s.sel[s.view] || 0, n - 1);
    const row = rows[i];
    if (act === "back") {
      s.view = "sections";
      s.msg = null;
      return true;
    }
    if (act === "up" || act === "down") {
      s.sel[s.view] = (i + (act === "up" ? n - 1 : 1)) % n;
      s.slot = 0;
      if (!e.held) s.msg = null;
      return true;
    }
    if (s.view === "keys") {
      if (row.kind === "reset_all") {
        if (act === "interact") this.resetAll(world);
        return true;
      }
      const slots = row.keys.length + 2;                       // keys, "+", "↺"
      if (act === "left") s.slot = (Math.min(s.slot, slots - 1) + slots - 1) % slots;
      else if (act === "right") s.slot = (Math.min(s.slot, slots - 1) + 1) % slots;
      else if (act === "interact") {
        const at = Math.min(s.slot, slots - 1);
        if (at === slots - 1) this.resetAction(world, row);
        else this.startCapture(world, row.id, at);
      } else if (REMOVE_KEYS.indexOf(e.key) >= 0) this.removeKey(world, row);
      return true;
    }
    if (row.kind === "text") {
      if (act === "interact") this.startEdit(world, row.id);
      return true;
    }
    if (act === "left") this.change(world, row, -1);
    else if (act === "right" || act === "interact") this.change(world, row, 1);
    return true;
  },

  // ---- drawing -----------------------------------------------------------------------------------------------
  render(world, r) {
    const sk = r.skin, S = r.strings, T = S.settings, a = r.u.a;
    const s = this.s;
    if (!s) return null;
    const w = sk.panelWidth(r.viewArt, PANEL_W);
    s.width = w;
    const kids = [];
    const hints = [];
    if (s.view === "sections") {
      kids.push(sk.list(SECTIONS.map((id) => T.sections[id]), s.sel.sections || 0, { id: "settings-sections" }));
      hints.push(sk.keyHint(menuKey(world, S, "updown"), S.keySelect), sk.keyHint(menuKey(world, S, "interact"), T.hint.open));
    } else {
      kids.push(sk.text(T.sections[s.view], { color: sk.colors.accent }));
      const rows = s.view === "keys" ? this.keyRows(world) : this.rows(world, s.view);
      const sel = Math.min(s.sel[s.view] || 0, rows.length - 1);
      const start = Math.max(0, Math.min(sel - Math.floor(VISIBLE / 2), rows.length - VISIBLE));
      const shown = rows.slice(start, start + VISIBLE);
      const lines = [];
      let group = null;
      shown.forEach((row, k) => {
        const idx = start + k;
        if (row.scope && row.scope !== group) {
          group = row.scope;
          lines.push(sk.text(T.groups[row.scope], { dim: true, wrap: true }));
        }
        lines.push(this.rowElement(world, r, row, idx === sel));
      });
      kids.push(v_flex().id("settings-rows").gap(a(sk.fontPx / 8)).children(lines));
      const row = rows[sel];
      if (s.view === "keys" && row && row.kind === "action") {
        const warns = [];
        for (const k of row.keys) for (const x of this.warnsOf(row.scope, k)) warns.push(x.text);
        if (row.id === "close_terminal") kids.push(sk.text(T.guard(GUARD.map((k) => this.keyText(k)).join(", ")), { dim: true, wrap: true }));
        for (const t of warns) kids.push(sk.text(t, { color: sk.colors.warn, wrap: true }));
        kids.push(sk.text(T.slotHint, { dim: true, wrap: true }));
      }
      if (s.view === "world") {
        const have = world.systemIds || [];
        const missing = [...new Set(Object.values(LATER))].filter((id) => have.indexOf(id) < 0);
        if (missing.length) kids.push(sk.text(T.worldLater(missing.map((id) => T.systemNames[id] || id).join(", ")), { dim: true, wrap: true }));
      }
      if (s.view === "movement" && row && (row.id === "drift_after" || row.id === "drift_s")) kids.push(sk.text(T.driftOnlyTile, { dim: true, wrap: true }));
      if (s.view === "keys" && s.file.state !== "ok") {
        kids.push(sk.text(s.file.state === "loading" ? T.keysFile.loading : T.keysFile.missing(s.file.error), { dim: true, wrap: true }));
      }
      if (s.editing) {
        kids.push(sk.input(this.inp).w_full());
      }
      hints.push(sk.keyHint(menuKey(world, S, "updown"), S.keySelect));
      if (s.view === "keys") {
        hints.push(sk.keyHint(T.keyNames.leftright, T.hint.key), sk.keyHint(menuKey(world, S, "interact"), T.hint.change),
          sk.keyHint(T.keyNames.delete, T.hint.remove));
      } else {
        hints.push(sk.keyHint(menuKey(world, S, "interact"), T.hint.change));
      }
    }
    const msg = this.messageText();
    if (msg) {
      const color = s.msg.kind === "error" ? sk.colors.warn : s.msg.kind === "warn" ? sk.colors.warn : sk.colors.text;
      kids.push(sk.text(msg, { color, wrap: true }));
    }
    hints.push(sk.keyHint(menuKey(world, S, "back"), T.hint.back));
    kids.push(sk.keyHints(hints));
    const box = sk.panel(kids, { id: "panel-settings", title: T.title, w });
    return div().id("panel-settings-box").absolute().left(0).top(0).size_full().flex().items_center().justify_center().child(box);
  },

  /** The message line; after a chord change it also says what became of keys.json. */
  messageText() {
    const s = this.s;
    if (!s || !s.msg) return "";
    const base = typeof s.msg.text === "function" ? s.msg.text() : String(s.msg.text || "");
    if (!s.msg.chord) return base;
    const T = this.ctx.strings.settings;
    const f = s.file.last;
    const extra = f === "written" ? T.keysFile.written : f === "unchanged" ? T.keysFile.unchanged
      : f === "error" ? T.keysFile.error(s.file.error) : f === "missing" ? T.keysFile.missing(s.file.error)
      : f === "blocked" ? T.keysFile.blocked : "";
    return extra ? `${base} ${extra}` : base;
  },

  rowElement(world, r, row, selected) {
    const sk = r.skin, T = r.strings.settings, a = r.u.a, s = this.s;
    const c = sk.colors;
    const bg = selected ? sk.alpha(c.accent, 0.3) : sk.alpha(c.panel, 0);
    let el = h_flex().gap(a(sk.fontPx / 2)).px(a(sk.fontPx / 4)).bg(bg).text_color(selected ? c.text : c.dim);
    if (row.kind === "reset_all") return el.child(div().child(T.rows.reset_all));
    if (row.kind === "action") {
      const slots = row.keys.map((k) => this.keyText(k)).concat([T.add, T.reset]);
      const at = Math.min(s.slot, slots.length - 1);
      const warn = row.keys.some((k) => this.warnsOf(row.scope, k).length);
      const chips = slots.map((t, j) => {
        const cur = selected && j === at;
        const capturing = cur && s.capture && s.capture.id === row.id;
        let ch = div().px(a(sk.fontPx / 4)).border(a(1))
          .border_color(cur ? c.accent : sk.alpha(c.panel, 0)).text_color(j < row.keys.length ? c.text : c.dim)
          .child(capturing ? "…" : t);
        return ch;
      });
      if (!row.keys.length) chips.unshift(div().text_color(c.dim).child(T.noKey));
      return el.child(div().flex_1().child((warn ? "! " : "") + this.label(row.id)))
        .child(h_flex().flex_wrap().gap(a(sk.fontPx / 4)).children(chips));
    }
    return el.child(div().flex_1().child(T.rows[row.id] || row.id)).child(div().text_color(c.text).child(row.text()));
  },

  dump(world) {
    const s = this.s;
    if (!s) return { open: false };
    const T = this.ctx.strings.settings;
    const out = {
      open: true, from: s.from, view: s.view, title: T.title, sections: SECTIONS.slice(),
      section_labels: SECTIONS.map((id) => T.sections[id]), sel: s.view === "sections" ? s.sel.sections || 0 : s.sel[s.view] || 0,
      slot: s.slot, capture: s.capture, pending: s.pending, editing: s.editing, edit_id: s.editing ? s.editId : null, changes: s.changes,
      message: s.msg ? { kind: s.msg.kind, code: s.msg.code, text: this.messageText() } : null,
      last_set: s.lastSet || null, width: s.width ?? null, capture_flag: !!(world.panel && world.panel.capture),
      hint_keys: { updown: menuKey(world, this.ctx.strings, "updown"), interact: menuKey(world, this.ctx.strings, "interact"),
        back: menuKey(world, this.ctx.strings, "back") },
      keys_file: { state: s.file.state, error: s.file.error, path: s.file.path, chords: s.file.chords, writes: s.file.writes,
        last: s.file.last, taken: s.file.taken },
      hypr: { state: s.hypr.state, count: s.hypr.keys.length, keys: s.hypr.keys.slice(0, 200), error: s.hypr.error },
      actions: this.list.map((a) => ({ id: a.id, scope: a.scope, label: this.label(a.id), defaults: a.defaults })),
      keys: this.keys(world),
    };
    if (s.view !== "sections") {
      const rows = s.view === "keys" ? this.keyRows(world) : this.rows(world, s.view);
      const row = rows[Math.min(out.sel, rows.length - 1)];
      out.item = row ? row.id : null;
      out.rows = rows.map((x) => (x.kind === "action"
        ? { id: x.id, scope: x.scope, keys: x.keys, warn: [].concat(...x.keys.map((k) => this.warnsOf(x.scope, k).map((w) => w.kind))) }
        : x.kind === "reset_all" ? { id: x.id } : { id: x.id, kind: x.kind, value: x.value, text: x.text(), label: T.rows[x.id] }));
    }
    return out;
  },
};

export default panel;
