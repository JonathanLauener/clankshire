// input.js - keyboard focus, held keys and the key map (Spec 02 §10, Spec 04 §1). The focus pattern is the one of
// spike/s2/mods/focuslab/ (plan/facts/S2.md "Festlegungen"), taken over, not reinvented:
//  1. init: handle = cx.focus_handle(); the root gets .track_focus(handle) and .key_context("ClankshireMap");
//     cx.bind_keys binds tab/shift-tab to clankshire.tab in that context (the UI kit binds Tab in ShellRoot and would
//     take the keyboard; keys.json "mod:clankshire" holds the same entries for after a reload of keys.json);
//     handle.focus() at once and again after 300 ms (the app's own restore_focus can run after init). Deviation
//     from the letter of Spec 02 §10 / plan/facts/S2.md "Festlegungen" 1 (reported): both calls only when no
//     overlay but toasts is open (they ask `herdr-app status` like the paths below, so "at once" is about 10 ms
//     after init). A new copy of the map (layout switch with the classic chord, hot reload) started while the settings
//     are open took their keyboard with a plain focus() in init: the settings stayed visible, Esc no longer closed
//     them (A4 review, 3 of 3).
//  2. The keyboard comes back on: command "focus" (also the emergency chord; it closes our terminal dialog first
//     and then every other overlay but toasts, e.g. the settings, so the keyboard never lands under a visible
//     overlay; at once and again after 50 ms like closed:<id>), "closed:<overlay-id>" of our own
//     terminal dialog (at once and after 50 ms; any other id is a stale message), a click into the map (GPUI focuses
//     the track_focus element itself), a change of focused() (compared in render, checked 30 ms later) and "lost"
//     (every 200 ms, only while the focus target lacks the keyboard and the window is active). The focused() path
//     and "lost" ask `herdr-app status` first and only take the keyboard when no overlay but toasts is open:
//     palette, settings, help and dialogs keep it. No blind watchdog. Both run in every mode but "terminal".
//     The focus target is the open panel's text field (engine.panelFocus()), else the handle.
//  3. Held keys: a list of direction keys from on_key_down/on_key_up, newest last (the newest wins); repeats
//     (is_held) are ignored, also their modifiers (GPUI on Wayland copies the modifiers of the first press into
//     every repeat, so a repeat would undo a Shift pressed or let go meanwhile). Running: the keys of the action
//     "run" (Spec 04 §1, default Shift: real Shift comes from on_modifiers_changed and the modifiers of fresh key
//     events, key:down:shift from outside; any other key of "run" is held like a direction key). While real keys
//     are held, a check timer (150 ms) lets go of them when the map lacks the keyboard or the window is not active
//     (is_focused() stays true then and the key-up goes to the other window; the render after a window
//     (de)activation does the same check at once); it never moves anything and never notifies. Keys that came from
//     outside (key:down) are exempt from that check. The list is emptied when a panel or the terminal opens.
//     Letting go = player.update(): the figure stops at the next tile anchor (grid modes) or right where it is
//     (movement mode free; player.js, one long transition per run, Spec 02 §6). Every fresh key and a Shift press
//     count as input for sitting and the drift (player.activity, G2): a drift stops where the figure is, a
//     sitting figure stands up in the same turn, a walking key starts its leg at once.
//  4. Keys -> actions through a table (Spec 04 §1, overridable in client.json "keys": { <action>: [<key>, …] }).
//     A key goes to the open panel first, without a panel to the systems (engine.key); what nobody uses is the
//     world's: walking, E (player.interact), Esc (pause menu), H (help). Over a panel the action "back" closes
//     it when the panel does not use it (the engine only knows the raw Esc). Keys bound in keys.json never reach
//     on_key_down (only on_key_up), so no single letter is bound there outside "mod:clankshire".
//  5. Settings (package M1): client.json "keys" also holds a copy of the chords of keys.json ({ focus,
//     close_terminal, classic }, pure/keys.js CHORDS); map() puts them into world.chords (the dialog view names its
//     leave key from there). While the settings wait for a new key (world.panel.capture), a key with Ctrl, Alt or
//     Super goes to them as well (otherwise chords never reach a panel). After the settings wrote keys.json
//     (world.keysFileWrites counts it) the app reloads the file and drops the bindings of cx.bind_keys (Spec 02 §10):
//     the Tab binding of the map is made again 400 ms and 1500 ms later (the "mod:clankshire" entries hold anyway).
//
//   createInput(view) -> input
//     init(cx)                once in the world's init
//     decorate(root)          focus handle, key context, key handlers, click on the root element
//     focused()               whether the map has the keyboard (dump field "focused", true to the fact)
//     command(verb, rest, cx) focus, tab, closed:<id>, key:down|up:<key>, debug:overlay:<terminal>|close -> true
//     clear(why)              empties the held keys (panel or terminal opens): the figure stops (player.js)
//     focusMap()              the keyboard to the focus target (ctx.focusMap of panels and systems, Spec 02 §9)
//     render(cx)              at the start of every render: the focused() comparison; held real keys are let go at
//                             once when the window is inactive or the keyboard gone (the app redraws on that)
//     wantDir()               direction of the newest held key or null (player.js)
//     wantVec()               [x, y] of the held keys, per axis the newest (movement mode free, player.js)
//     running()               a key of the action "run" held (default Shift: real or key:down:shift)
//     keyLabel(action)        first key of an action as the HUD writes it ("E")
//     close()                 timers off (the map's close())
//     dump()                  { held, shift, keys, tab, log, presses (every key event and every change of real
//                             Shift, via "modifiers", with its time), … }
//   trackInput(state)         a text field (gpui-base InputState) as a focus target with is_focused() (from its
//                             focus/blur events): a panel's focusTarget may return it so that "lost" can see
//                             whether the field still has the keyboard. A target without is_focused() is never
//                             taken back by "lost" or the focused() path (only by "focus", click, closed).
import { exec, run, focused as appFocused, openOverlay, closeOverlay, window as appWindow } from "herdr";
import { DIRS } from "./pure/grid.js";
import { CHORDS } from "./pure/keys.js";

export const KEY_CONTEXT = "ClankshireMap";
export const LOST_MS = 200;           // "lost" path (S2: back 47-239 ms after Esc)
export const HOLD_CHECK_MS = 150;     // check timer while real keys are held
export const START_FOCUS_MS = 300;    // second focus() after init (S2 Nr. 2)
const FOCUSED_DELAY_MS = 30;          // focused() changed: check after the app's own restore_focus
const CLOSED_AGAIN_MS = 50;           // closed:<id>: focus at once and after 50 ms
const TOAST_OVERLAYS = ["toast"];     // toasts never hold the keyboard
// `herdr-app status` lists an overlay by its mod name ("layout" for one with blocks); the app's own overlays have
// fixed ids (research/src/herdr-app/src/window.rs "app.settings", "app.palette", "app.help").
const APP_OVERLAY_IDS = { "frame-settings": "settings", "frame-palette": "palette", help: "help" };
const KEEP_LOG = 40;
const KEEP_PRESSES = 120;
const REBIND_MS = [400, 1500];        // the Tab binding again after the settings wrote keys.json (head, point 5)

// Spec 04 §1: action -> keys (GPUI key names of the QWERTZ layout; Shift is a modifier). Panels and systems see
// e.action. K1 (the user's split keyboard, hands in the home position, no F-keys, no PgUp/PgDn; digits and arrows
// on other layers, but ↓): every action has a key on the base layer. The answers keep 1/2/3 (the numbers of Claude Code's
// own prompt) and add Z/U/I (right top row, away from H J K L, where the layer's arrows lie); search is "-" (the
// key US "/" sits on; "/" itself is Shift+7 on QWERTZ); help is H only (F1 does not exist there).
export const DEFAULT_KEYS = {
  up: ["w", "up"], down: ["s", "down"], left: ["a", "left"], right: ["d", "right"],
  run: ["shift"],
  interact: ["e", "enter"],
  terminal: ["t"],
  teleport: ["g"],
  answer1: ["1", "z"], answer2: ["2", "u"], answer3: ["3", "i"],
  next_notice: ["n"],
  waypoint: ["r"], mark_read: ["x"],
  overview: ["m"],
  filter: ["f"],
  search: ["-", "/"],
  commands: ["o"],
  projects: ["p"],
  chronicle: ["k"],
  shell: ["c"],
  help: ["h"],
  back: ["escape"],
};
const WALK = ["up", "down", "left", "right"];

function clone(o) {
  return JSON.parse(JSON.stringify(o));
}

/** The chords (keys.json) as client.json "keys" copies them, else keys/clankshire.json's: { focus, close_terminal, classic }. */
export function chordKeys(override) {
  const out = {};
  for (const id of Object.keys(CHORDS)) {
    const v = override && typeof override === "object" ? override[id] : undefined;
    out[id] = Array.isArray(v) ? v.filter((k) => typeof k === "string" && k).map((k) => k.toLowerCase()) : CHORDS[id].slice();
  }
  return out;
}

/** The key map of client.json "keys" over the defaults: { action: [keys] } and the reverse { key: action }. */
export function buildKeymap(override) {
  const keys = clone(DEFAULT_KEYS);
  if (override && typeof override === "object") {
    for (const [action, list] of Object.entries(override)) {
      if (!(action in keys)) continue;
      const l = Array.isArray(list) ? list : [list];
      keys[action] = l.filter((k) => typeof k === "string" && k).map((k) => k.toLowerCase());
    }
  }
  const byKey = {};
  for (const [action, list] of Object.entries(keys)) {
    for (const k of list) if (!(k in byKey)) byKey[k] = action;
  }
  return { keys, byKey };
}

export function trackInput(state) {
  let has = false;
  try {
    state.on("focus", () => { has = true; });
    state.on("blur", () => { has = false; });
  } catch {}
  return {
    state,
    focus() { state.focus(); },
    is_focused() { return has; },
  };
}

function hasChordMods(m) {
  return !!(m && (m.control || m.alt || m.platform || m.function));
}

export function createInput(view) {
  return {
    handle: null,
    held: [],               // [{ key, dir, via: "key" | "command" }], newest last
    shiftKey: false,        // real Shift (modifiers)
    shiftCmd: false,        // key:down:shift
    runHeld: [],            // [{ key, via }]: other keys of the action "run" (client.json "keys")
    holdTask: null,
    lostTask: null,
    checking: false,
    lastFocused: null,
    lostOpen: null,
    keymap: buildKeymap(null),
    keymapSig: "null",
    chords: chordKeys(null),
    keysWrites: 0,          // world.keysFileWrites seen (head, point 5)
    tabBinds: 0,
    tabs: 0,
    overlays: 0,
    testOverlay: null,
    log: [],
    presses: [],            // [{ t, key, kind: "down" | "up", via, held }]: every key event and real Shift change
                            // (key "shift", via "modifiers"), for timing (dump)
    t0: Date.now(),

    get world() {
      return view.world;
    },

    // ---- setup -------------------------------------------------------------------------------
    init(cx) {
      this.handle = cx.focus_handle();
      this.lastFocused = JSON.stringify(appFocused() ?? null);
      this.keysWrites = this.world ? this.world.keysFileWrites || 0 : 0;
      this.bindTab(cx, "init");
      // focus() at once and after 300 ms (S2 Nr. 2), both only without an overlay (head of this file, point 1):
      // settings left open over a layout switch or a hot reload keep the keyboard.
      this.refocusIfClear(cx, "init", false);
      cx.timer.after(START_FOCUS_MS, (cx) => this.refocusIfClear(cx, "start", false));
      this.lostTask = cx.timer.every(LOST_MS, (cx) => this.checkLost(cx));
    },

    /** Beats the UI kit's Tab binding in ShellRoot (S2 Nr. 1c); a reload of keys.json drops it again, then the
     *  "mod:clankshire" entries of keys/clankshire.json hold, and after a write of the settings it is made again. */
    bindTab(cx, why) {
      try {
        cx.bind_keys([
          { keystroke: "tab", action: "clankshire.tab", context: KEY_CONTEXT },
          { keystroke: "shift-tab", action: "clankshire.tab", context: KEY_CONTEXT },
        ]);
        this.tabBinds++;
        if (why !== "init") this.note("tab-bound", { why });
      } catch (e) {
        this.error("bind_keys", e);
      }
    },

    decorate(root) {
      if (!this.handle) return root;
      return root.track_focus(this.handle).key_context(KEY_CONTEXT)
        .on_key_down((e, cx) => this.keyDown(e, cx, "key"))
        .on_key_up((e, cx) => this.keyUp(e, cx, "key"))
        .on_modifiers_changed((e, cx) => this.modifiers(e, cx))
        .on_mouse_down("left", (_e, cx) => this.refocus(cx, "click"));   // GPUI focuses it on click anyway
    },

    close() {
      this.stopHold();
      if (this.lostTask) this.lostTask.cancel();
      this.lostTask = null;
      if (this.testOverlay) {
        try { closeOverlay(this.testOverlay); } catch {}
        this.testOverlay = null;
      }
    },

    // ---- bookkeeping -------------------------------------------------------------------------
    note(type, data) {
      this.log.push(Object.assign({ t: Date.now(), type, focused: this.focused() }, data || {}));
      if (this.log.length > KEEP_LOG) this.log.splice(0, this.log.length - KEEP_LOG);
    },

    error(where, e) {
      if (view.error) view.error(`input.${where}`, e);
    },

    /** Every key event (real and key:down|up) with its time: the e2e tests measure the delay to the walk with it. */
    logPress(kind, key, via, held) {
      this.presses.push({ t: Date.now(), key, kind, via, held: !!held });
      if (this.presses.length > KEEP_PRESSES) this.presses.splice(0, this.presses.length - KEEP_PRESSES);
    },

    settle(cx) {
      if (view.settle) view.settle(cx);
    },

    /** Rebuilt when client.json "keys" changes (also by debug:set:keys). */
    map() {
      const ov = this.world && this.world.settings ? this.world.settings.keys : null;
      const sig = JSON.stringify(ov ?? null);
      if (sig !== this.keymapSig) {
        this.keymap = buildKeymap(ov);
        this.chords = chordKeys(ov);
        this.keymapSig = sig;
      }
      if (this.world) {
        this.world.keys = this.keymap.keys;
        this.world.chords = this.chords;
      }
      return this.keymap;
    },

    actionOf(key) {
      return this.map().byKey[key] || null;
    },

    keyLabel(action) {
      const k = (this.map().keys[action] || [])[0];
      return k ? (k.length === 1 ? k.toUpperCase() : k) : "";
    },

    // ---- focus -------------------------------------------------------------------------------
    focused() {
      return this.handle ? this.handle.is_focused() : null;
    },

    target() {
      const t = view.engine ? view.engine.panelFocus() : null;
      return t && typeof t.focus === "function" ? t : this.handle;
    },

    /** Whether the focus target has the keyboard; null if a text field cannot tell (then no automatic path). */
    targetHas() {
      const t = this.target();
      if (t === this.handle) return this.handle.is_focused();
      return typeof t.is_focused === "function" ? !!t.is_focused() : null;
    },

    terminalMode() {
      return this.world && this.world.mode === "terminal";
    },

    /** Takes the keyboard back onto the focus target (never in terminal mode: the dialog's terminal has it). */
    refocus(cx, why) {
      if (!this.handle) return;
      if (this.terminalMode()) {
        this.note("refocus-blocked", { why });
        return;
      }
      const before = this.focused();
      try {
        this.target().focus();
      } catch (e) {
        this.error("refocus", e);
        this.handle.focus();
      }
      this.note("refocus", { why, before });
    },

    /** Called at the start of every render: focused() changed (tab.new, a terminal ending, a pane closing, …).
     *  Also lets go of held real keys at once when the window became inactive or the map lost the keyboard: the
     *  app redraws the window on (de)activation, so this is quicker than the 150 ms check timer (which stays). */
    render(cx) {
      this.map();                                     // world.keys for the help panel (client.json "keys")
      const writes = this.world ? this.world.keysFileWrites || 0 : 0;
      if (writes !== this.keysWrites) {               // the settings wrote keys.json (head, point 5)
        this.keysWrites = writes;
        for (const ms of REBIND_MS) cx.timer.after(ms, (cx) => this.bindTab(cx, "keys.json"));
      }
      const active = appWindow()?.active ?? null;
      if (active !== this.lastActive) {
        this.lastActive = active;
        this.note("window-active", { active });
      }
      if (this.realHeld() && !this.letGo && (active === false || !this.handle.is_focused())) {
        this.letGo = true;
        cx.timer.after(0, (cx) => {
          this.letGo = false;
          const has = this.handle.is_focused();
          if (!this.realHeld() || (has && appWindow()?.active !== false)) return;
          this.clearReal(has ? "window-inactive" : "focus-lost", "render");
          this.settle(cx);
        });
      }
      const now = JSON.stringify(appFocused() ?? null);
      if (now === this.lastFocused) return;
      this.note("focused-changed", { from: this.lastFocused, to: now });
      this.lastFocused = now;
      if (this.terminalMode() || this.targetHas() !== false) return;
      // A short delay lets the app finish its own restore_focus; then only without an overlay (a tab's terminal can
      // end while the palette or the settings are open, S2 Nr. 3).
      cx.timer.after(FOCUSED_DELAY_MS, (cx) => this.refocusIfClear(cx, "focused", false));
    },

    /** "lost": only while the focus target lacks the keyboard and the window is active. */
    checkLost(cx) {
      if (!this.handle || this.terminalMode() || this.targetHas() !== false) return;
      if (!appWindow()?.active) return;
      this.refocusIfClear(cx, "lost", true);
    },

    /** The app's overlays, toasts aside, from `herdr-app status` (about 10 ms). */
    async openOverlays() {
      const r = await exec("herdr-app", ["status"]);
      const st = JSON.parse(r.stdout);
      return (st.overlays ?? []).filter((o) => !TOAST_OVERLAYS.includes(o));
    },

    /** Takes the keyboard back only if no overlay (palette, settings, help, dialog, window) is open. */
    refocusIfClear(cx, why, quiet) {
      if (this.checking || this.terminalMode() || this.targetHas() !== false) return;
      this.checking = true;
      cx.spawn(async (cx) => {
        try {
          const open = await this.openOverlays();
          const key = open.join(",");
          if (!quiet || key !== this.lostOpen) {
            this.lostOpen = key;
            this.note(`${why}-check`, { open });
          }
          if (!open.length && !this.terminalMode() && this.targetHas() === false) this.refocus(cx, why);
        } catch (e) {
          // At app start the status may not answer yet: the check 300 ms later and the other paths follow.
          if (why === "init") this.note("init-check-failed", { msg: String(e) });
          else this.error(`${why}-check`, e);
        } finally {
          this.checking = false;
        }
      });
    },

    focusMap() {
      if (!this.handle) return;
      try {
        this.target().focus();
      } catch {
        this.handle.focus();
      }
    },

    /** Our terminal dialog is gone (closed:<id> from its bar). Package B3 owns world.overlay; this is the focus part. */
    overlayGone(cx, id, why) {
      const w = this.world;
      if (!w.overlay || w.overlay.id !== id) {
        this.note("overlay-gone-stale", { id, why });
        return;
      }
      this.note("overlay-gone", { id, why });
      w.overlay = null;
      if (w.mode === "terminal") w.mode = "walk";
      w.dirty = true;
      this.refocus(cx, "overlay");
      cx.timer.after(CLOSED_AGAIN_MS, (cx) => {
        if (!this.terminalMode() && this.targetHas() === false) this.refocus(cx, "overlay");
      });
    },

    // ---- keys --------------------------------------------------------------------------------
    keyDown(e, cx, via) {
      try {
        this.down(e, via, cx);
      } catch (err) {
        this.error("keyDown", err);
      }
      this.settle(cx);
    },

    keyUp(e, cx, via) {
      try {
        this.up(e, via);
      } catch (err) {
        this.error("keyUp", err);
      }
      this.settle(cx);
    },

    /** Real Shift from on_modifiers_changed or the modifiers of a fresh key event; a change goes to presses. */
    setShiftKey(shift) {
      if (shift === this.shiftKey) return false;
      this.shiftKey = shift;
      this.logPress(shift ? "down" : "up", "shift", "modifiers", false);
      return true;
    },

    modifiers(e, cx) {
      const shift = !!(e && e.modifiers && e.modifiers.shift);
      if (!this.setShiftKey(shift)) return;
      this.note("shift", { shift });
      if (shift && view.player) view.player.activity(Date.now());
      if (shift) this.ensureHold(cx);
      if (view.player) view.player.update("shift");
      this.settle(cx);
    },

    down(e, via, cx) {
      const w = this.world;
      const eng = view.engine;
      const key = String(e.key || "").toLowerCase();
      if (via === "key") this.note("down", { key, held: !!e.is_held });
      if (!e.is_held) this.logPress("down", key, via, false);
      if (!eng || !w.map) {
        // C4: no world could start (main.js safe screen): help and the classic view still work
        if (!e.is_held && view.bootError && view.safeKey && !hasChordMods(e.modifiers)) view.safeKey(key, this.actionOf(key));
        return;
      }
      if (!e.is_held && view.player) view.player.activity(Date.now());   // a sitting figure stands up (G2)
      if (key === "shift") {                          // a modifier as a key (key:down:shift, some platforms)
        if (via === "command") this.shiftCmd = true;
        else this.shiftKey = true;
        if (view.player) view.player.update("shift");
        return;
      }
      // A repeat carries the modifiers of the first press (GPUI on Wayland): only fresh presses tell about Shift.
      if (via === "key" && e.modifiers && !e.is_held) this.setShiftKey(!!e.modifiers.shift);
      // M1: while the settings wait for a new key, a chord is a key to capture there (head, point 5).
      if (hasChordMods(e.modifiers) && w.panel && w.panel.capture && !e.is_held && !this.terminalMode()) {
        eng.key({ key, keystroke: e.keystroke || key, action: null, shift: this.running(), held: false, via });
        return;
      }
      if (hasChordMods(e.modifiers)) {
        // chords belong to keys.json and the app; a panel that has its own chords (the dialog view: Ctrl+R/F/W/S/G/T,
        // pure/dialog.js KEYS) gets them also when the map handle has the keyboard (K1 review). Keys of keys.json
        // never come here (only on_key_up).
        if (w.panel && w.panel.chords && !this.terminalMode()) {
          eng.key({ key, keystroke: e.keystroke || key, action: null, shift: this.running(), held: !!e.is_held, via, chord: true });
        }
        return;
      }
      if (this.terminalMode()) return;                // package B3: the dialog's terminal has the keyboard
      const action = this.actionOf(key);
      const ev = { key, keystroke: e.keystroke || key, action, shift: this.running(), held: !!e.is_held, via };
      if (w.panel) {
        if (action === "back" && e.is_held) return;   // a held Esc must not close and reopen the pause menu
        if (eng.key(ev)) return;
        // "back" closes a panel that does not use it (Spec 02 §9); the engine itself only closes on the raw Esc,
        // so this is the way when client.json "keys" puts "back" on another key.
        if (action === "back") {
          eng.closePanel();
          return;
        }
        // Help works everywhere (Spec 04 §1), but not over a text field: there H is a letter.
        if (action === "help" && !e.is_held && w.panel && w.panel.id !== "help" && !eng.panelFocus()) eng.openPanel("help");
        return;
      }
      if (e.is_held) return;                          // walking never follows key repeat (Spec 02 §6)
      if (view.portals && view.portals.locked()) {
        if (WALK.includes(action)) this.press(key, action, via, cx);
        else if (action === "run") this.pressRun(key, via, cx);
        return;
      }
      if (action === "run") {                         // held like Shift, never a system's key
        this.pressRun(key, via, cx);
        return;
      }
      if (eng.key(ev)) return;                        // systems first (Spec 02 §8)
      if (WALK.includes(action)) {
        this.press(key, action, via, cx);
      } else if (action === "interact") {
        if (view.player) view.player.interact();
      } else if (action === "back") {
        eng.openPanel("pause");
      } else if (action === "help") {
        eng.openPanel("help");
      }
    },

    up(e, via) {
      const key = String(e.key || "").toLowerCase();
      if (via === "key") this.note("up", { key });
      this.logPress("up", key, via, false);
      if (key === "shift") {
        if (via === "command") this.shiftCmd = false;
        else this.shiftKey = false;
        if (view.player) view.player.update("shift");
        return;
      }
      if (via === "key" && e.modifiers) this.setShiftKey(!!e.modifiers.shift);   // a key-up has the current ones
      const runs = this.runHeld.length;
      this.runHeld = this.runHeld.filter((h) => h.key !== key);
      if (this.runHeld.length !== runs && view.player) view.player.update("shift");
      const before = this.held.length;
      this.held = this.held.filter((h) => h.key !== key);
      if (this.held.length !== before && view.player) view.player.update("release");
      if (!this.realHeld()) this.stopHold();
    },

    pressRun(key, via, cx) {
      this.runHeld = this.runHeld.filter((h) => h.key !== key);
      this.runHeld.push({ key, via });
      if (via === "key") this.ensureHold(cx);
      if (view.player) view.player.update("shift");
    },

    press(key, dir, via, cx) {
      this.held = this.held.filter((h) => h.key !== key);
      this.held.push({ key, dir, via });
      if (via === "key") this.ensureHold(cx);
      if (view.player) view.player.update("press");
    },

    wantDir() {
      return this.held.length ? this.held[this.held.length - 1].dir : null;
    },

    /** The free mode's key vector [x, y] in {-1, 0, 1}: per axis the newest held key of that axis (two keys of
     *  different axes give a diagonal; of two opposite keys the newer one wins). */
    wantVec() {
      let x = 0, y = 0, hasX = false, hasY = false;
      for (let i = this.held.length - 1; i >= 0 && !(hasX && hasY); i--) {
        const d = DIRS[this.held[i].dir];
        if (!d) continue;
        if (d[0] && !hasX) {
          x = d[0];
          hasX = true;
        } else if (d[1] && !hasY) {
          y = d[1];
          hasY = true;
        }
      }
      return [x, y];
    },

    /** A key of the action "run" is held (Spec 04 §1: Shift by default, client.json "keys" may change it). */
    running() {
      const run = this.map().keys.run || [];
      return (run.includes("shift") && (this.shiftKey || this.shiftCmd)) || this.runHeld.length > 0;
    },

    realHeld() {
      return this.held.some((h) => h.via === "key") || this.shiftKey || this.runHeld.some((h) => h.via === "key");
    },

    /** Empties the held keys (panel or terminal opens; also debug). The figure stops (player.js: at the next tile
     *  anchor in the grid modes, where it is in free mode). */
    clear(why) {
      if (this.held.length || this.shiftKey || this.shiftCmd || this.runHeld.length) {
        this.note("held-cleared", { why, keys: this.held.map((h) => h.key) });
      }
      this.held = [];
      this.runHeld = [];
      this.shiftKey = false;
      this.shiftCmd = false;
      this.stopHold();
      if (view.player) view.player.update("clear");
    },

    /** Lets go of the real keys only (check timer): keys from outside (key:down) stay. */
    clearReal(why, by = "timer") {
      this.note("held-cleared", { why, by, keys: this.held.filter((h) => h.via === "key").map((h) => h.key) });
      this.held = this.held.filter((h) => h.via !== "key");
      this.runHeld = this.runHeld.filter((h) => h.via !== "key");
      this.shiftKey = false;
      this.stopHold();
      if (view.player) view.player.update("clear");
    },

    ensureHold(cx) {
      if (this.holdTask || !cx) return;
      this.holdTask = cx.timer.every(HOLD_CHECK_MS, (cx) => {
        if (!this.realHeld()) {
          this.stopHold();
          return;
        }
        // Not a watchdog: it never takes the keyboard and never moves anything, it only lets go of the keys.
        const has = this.handle.is_focused();
        if (!has || appWindow()?.active === false) {
          this.clearReal(has ? "window-inactive" : "focus-lost");
          this.settle(cx);
        }
      });
    },

    stopHold() {
      if (this.holdTask) this.holdTask.cancel();
      this.holdTask = null;
    },

    // ---- commands from outside ---------------------------------------------------------------
    command(verb, rest, cx) {
      if (verb === "focus") {
        // Package B3 closes an open terminal first (Spec 02 §10); the dialog's bar then reports closed:<id>.
        const w = this.world;
        if (w.overlay && w.overlay.id) {
          try { closeOverlay(w.overlay.id); } catch {}
          this.overlayGone(cx, w.overlay.id, "focus-command");
        }
        this.refocus(cx, "command");
        this.closeOthers(cx);
        return true;
      }
      if (verb === "tab") {
        this.tabs++;                                  // clankshire.tab does nothing: Tab must not take the keyboard
        this.note("tab");
        return true;
      }
      if (verb === "closed") {
        this.overlayGone(cx, rest.join(":"), "termbar-close");
        return true;
      }
      if (verb === "key") {
        const dir = rest[0];
        const key = rest.slice(1).join(":");
        if ((dir !== "down" && dir !== "up") || !key) throw new Error(`key needs down|up:<key>: ${rest.join(":")}`);
        // "ctrl-f", "alt-x": the key with Ctrl/Alt held, like a real press on the map handle (key "f", keystroke
        // "ctrl-f", modifiers.control), so it takes the same chord path (K1 review); "-" and "shift-enter" stay as they are.
        const m = /^((?:(?:ctrl|alt)-)+)(.+)$/.exec(key);
        const mods = { shift: this.running() };
        if (m) {
          if (m[1].includes("ctrl-")) mods.control = true;
          if (m[1].includes("alt-")) mods.alt = true;
        }
        const e = { key: m ? m[2] : key, keystroke: key, modifiers: mods, is_held: false };
        if (dir === "down") this.down(e, "command", cx);
        else this.up(e, "command");
        return true;
      }
      if (verb === "debug" && rest[0] === "overlay") {
        this.debugOverlay(rest.slice(1).join(":"), cx);
        return true;
      }
      return false;
    },

    /** The command "focus" (emergency chord): every other open overlay but toasts is closed too (the settings,
     *  the palette, the app's help, the test dialog), so that the keyboard is not under a visible overlay that Esc
     *  no longer closes; then the keyboard again at once and after 50 ms (the app restores its own focus). */
    closeOthers(cx) {
      cx.spawn(async (cx) => {
        try {
          const open = await this.openOverlays();
          if (!open.length) return;
          this.note("focus-closes", { open });
          let others = 0;
          for (const name of open) {
            if (APP_OVERLAY_IDS[name]) closeOverlay(APP_OVERLAY_IDS[name]);
            else others++;
          }
          if (others && this.testOverlay) {
            closeOverlay(this.testOverlay);
            this.testOverlay = null;
            others--;
          }
          // Any other dialog or popup: "overlay.close" without id closes the top one (windows stay; they never
          // take the keyboard, S2 Nr. 7).
          for (let i = 0; i < others; i++) run("overlay.close");
          this.refocus(cx, "command");
          cx.timer.after(CLOSED_AGAIN_MS, (cx) => {
            if (!this.terminalMode() && this.targetHas() === false) this.refocus(cx, "command");
          });
        } catch (e) {
          this.error("focus-close", e);
        }
      });
    },

    /** debug:overlay:<terminal> opens a test dialog with that terminal and no bar (it takes the keyboard; without a
     *  bar only the "lost" path brings it back); debug:overlay:close closes it. */
    debugOverlay(arg, cx) {
      if (arg === "close") {
        if (this.testOverlay) closeOverlay(this.testOverlay);
        this.note("test-overlay-close", { id: this.testOverlay });
        this.testOverlay = null;
        return;
      }
      if (!arg) throw new Error("debug:overlay needs <terminal> or close");
      if (this.testOverlay) closeOverlay(this.testOverlay);
      this.clear("overlay");
      this.testOverlay = openOverlay({
        kind: "dialog", width: 0.8, height: 0.7,
        layout: { type: "column", children: [{ type: "block", content: { terminal: decodeURIComponent(arg) } }] },
      });
      this.overlays++;
      this.note("test-overlay-open", { id: this.testOverlay, terminal: arg });
    },

    dump() {
      return {
        held: this.held.map((h) => ({ key: h.key, dir: h.dir, via: h.via })),
        shift: { key: this.shiftKey, command: this.shiftCmd, run: this.runHeld.map((h) => h.key) },
        hold_timer: !!this.holdTask,
        lost_timer: !!this.lostTask,
        tabs: this.tabs,
        tab_binds: this.tabBinds,
        chords: this.chords,
        test_overlay: this.testOverlay,
        keys: this.map().keys,
        app_focused: appFocused() ?? null,
        log: this.log.slice(-KEEP_LOG),
        presses: this.presses.slice(),
      };
    },
  };
}
