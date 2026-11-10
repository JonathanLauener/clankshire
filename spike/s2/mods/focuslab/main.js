// focuslab: the smallest fullscreen keyboard mod with the focus pattern measured in spike S2.
// Template for package A4 (plan/facts/S2.md, "Festlegungen").
//
// Roles (props.role): "map" (default, the fullscreen block) and "termbar" (the 34 px bar on top of
// the terminal overlay; a second copy of this same mod).
//
// Focus pattern:
//  1. init: handle = cx.focus_handle(), root .track_focus(handle) and .key_context(CTX), handle.focus()
//     at once and again after 300 ms (the app's own restore_focus can run after init).
//  2. Tab: the UI kit binds tab/shift-tab (focus next) in its ShellRoot context from app start until
//     keys.json is first reloaded, and that binding beats a keys.json "mod:<map>" entry. So init binds
//     tab/shift-tab itself with cx.bind_keys under the root's own key context (deeper, so it wins).
//     A keys.json reload drops this binding again (and the kit's); keep "tab" in mod:<map> as well.
//  3. Take the keyboard back on: command "focus" (also the emergency chord in keys.json), our
//     terminal overlay going away (the termbar's close() sends "closed:<overlay id>"), a click
//     into the map, focused() changing, and ("lost") while the keyboard is gone. focused() and lost
//     both ask `herdr-app status` first and only take the keyboard when it lists no overlay (toasts
//     aside): palette, settings, help, dialogs and windows keep it. Lost runs every LOST_MS (200 ms:
//     the map has the keyboard 50-240 ms after Esc closed the palette; a key before that goes nowhere;
//     about 1.6 % CPU while the palette stays open). Nothing tells the mod that the palette closed.
//  4. No blind watchdog: the checks only run while the map lacks the keyboard and look at the app's
//     overlay list first. They are only safe where nothing but the map and overlays can hold the
//     keyboard: no terminal block, no stack with an agent block (a hidden map would take it).
//  5. Terminal mode: the dialog's terminal has the keyboard when focused() = { pane: null, terminal }.
//     When it loses it (palette/settings/help used over the dialog, a click on the bar) and the
//     overlay list shows only our dialog, the dialog is opened again: that hands the keyboard back
//     ("terminal" path). pane.focus {terminal} does not reach a terminal block in an overlay.
//  6. Held keys are a set from on_key_down/on_key_up; repeats (is_held) are ignored; the set is
//     cleared when an overlay or panel opens, when the keyboard is gone and when the window is not
//     active (is_focused() stays true then, and the key-up goes to the other window).
//  7. Our dialog must not outlive the map: close() closes it (layout switch), and a new map copy asks
//     "hello" so a termbar left from an older copy (hot reload) answers "termbar:<id>:<terminal>"
//     and the map closes that orphan. The termbar only sends "closed:" while the map is in the shown
//     layout (after a layout switch run() would post an "unknown command" error toast).
//  8. keys.json: "tab" (and "shift-tab") in mod:<map>, emergency chord in layout:<map> on
//     "<map>.focus", ctrl-shift-w/x there on "<map>.close-terminal" (plan/facts/S2.md).
//  9. Commands from outside: `herdr-app do focuslab.<command>` (tools/dev.sh do ...). The text after
//     the first "." arrives in nextCommand() unchanged, e.g. "key:down:w". Arguments (JSON) are dropped.
// 10. State dump: "debug:dump[:<token>]" writes <appHome>/data/focuslab/dump.json through a temporary
//     file and mv (readers never see a half file); "req" is the token, seq grows by one per dump.
//
// Spike-only switches: props.focus = "both" | "init" | "delay" | "none" (start variants),
// props.paths = "<csv>" (refocus paths at init) and the command "debug:paths:<csv>".

import { View, div } from "gpui-kit";
import { v_flex, h_flex, InputState, Input } from "gpui-base";
import { props, run, exec, openOverlay, closeOverlay, focused, nextCommand, terminals, appHome, layout, window as appWindow } from "herdr";
import * as fs from "fs/promises";

const MOD = "focuslab";
const TILE = 24;
const GRID = { w: 40, h: 22 };
const STEP_MS = 150;
const MOVES = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0], w: [0, -1], s: [0, 1], a: [-1, 0], d: [1, 0] };
const PATHS = ["start", "command", "overlay", "click", "focused", "lost", "terminal"];
const LOST_MS = 200;
const CTX = "FocusLabMap";                 // the map root's key context (Tab binding below)
const TOAST_MODS = ["toast", "s2toast"];   // toasts never hold the keyboard
const KEEP_EVENTS = 300;

const dataDir = () => `${appHome()}/data/${MOD}`;

export default class FocusLab extends View {
  init(p, cx) {
    this.role = p?.role ?? props()?.role ?? "map";
    if (this.role === "termbar") { this.initTermbar(cx); return; }
    this.handle = cx.focus_handle();
    this.player = [4, 4];
    this.dir = "down";
    this.held = [];            // held direction keys, newest last
    this.stepTimer = null;
    this.mode = "walk";        // walk | terminal | input
    this.overlay = null;       // { id, terminal, kind, opened }
    this.input = null;
    this.lastInput = null;
    this.notices = [];
    this.events = [];
    this.errors = [];
    this.seq = 0;
    this.renders = 0;
    this.t0 = Date.now();
    this.paths = new Set((p?.paths ?? props()?.paths ?? PATHS.join(",")).split(",").filter((x) => PATHS.includes(x)));
    this.lastFocused = JSON.stringify(focused() ?? null);
    this.focusTrace = [];
    this.variant = p?.focus ?? props()?.focus ?? "both";

    try {
      // Beats the UI kit's tab binding (ShellRoot) from app start on; see the header, point 2.
      cx.bind_keys([{ keystroke: "tab", action: `${MOD}.tab`, context: CTX }, { keystroke: "shift-tab", action: `${MOD}.tab`, context: CTX }]);
    } catch (e) { this.error(`bind_keys: ${e}`); }
    if (this.variant === "init" || this.variant === "both") this.handle.focus();
    this.sample("init");
    for (const ms of [0, 50, 100, 300, 600, 1000, 2000, 4000]) {
      cx.timer.after(ms, (cx) => {
        if (ms === 300 && (this.variant === "delay" || this.variant === "both")) this.refocus(cx, "start");
        this.sample(`+${ms}`);
      });
    }
    cx.timer.every(LOST_MS, (cx) => { this.checkLost(cx); this.checkTerminal(cx); });
    // A termbar left from an older copy of this mod (hot reload) answers with termbar:<id>:<terminal>.
    cx.timer.after(150, () => run(`${MOD}.hello`));
    cx.spawn(async () => { await fs.mkdir(dataDir(), { recursive: true }).catch(() => {}); });
    cx.spawn(async (cx) => {
      for (;;) {
        const c = await nextCommand();
        try { await this.command(c, cx); } catch (e) { this.error(`command ${c}: ${e}`); }
        cx.notify();
      }
    });
  }

  // ---- bookkeeping -------------------------------------------------------------------------
  log(type, data = {}) {
    this.events.push({ t: Date.now(), type, focused: this.handle?.is_focused() ?? null, ...data });
    if (this.events.length > KEEP_EVENTS) this.events.splice(0, this.events.length - KEEP_EVENTS);
  }

  error(text) { this.errors.push({ t: Date.now(), text }); this.log("error", { text }); }

  sample(at) {
    this.focusTrace.push({ at, ms: Date.now() - this.t0, focused: this.handle.is_focused(), active: appWindow()?.active ?? null });
  }

  // ---- focus -------------------------------------------------------------------------------
  /** Takes the keyboard back, unless an own overlay or panel should keep it. */
  refocus(cx, why) {
    if (!this.paths.has(why) && why !== "always") { this.log("refocus-skipped", { why }); return; }
    if (this.mode === "terminal") { this.log("refocus-blocked", { why }); return; }
    const before = this.handle.is_focused();
    if (this.mode === "input" && this.input) this.input.focus();
    else this.handle.focus();
    this.log("refocus", { why, before });
    cx?.notify();
  }

  /** Called from render: focused() changed (tab.new, agent.focus, a pane closing, ...). */
  focusedChanged(cx) {
    const now = JSON.stringify(focused() ?? null);
    if (now === this.lastFocused) return;
    this.log("focused-changed", { from: this.lastFocused, to: now });
    this.lastFocused = now;
    if (this.mode !== "walk" || this.handle.is_focused()) return;
    // A short delay lets the app finish its own restore_focus first; then only without an overlay
    // (a tab's terminal can end while the palette or settings are open).
    cx.timer.after(30, (cx) => this.refocusIfClear(cx, "focused", false));
  }

  /**
   * Only while the keyboard is gone from the map: if the app lists no overlay (palette, settings, help,
   * a dialog, a window), nothing in a map-only layout may hold it, so take it back. Costs one
   * `herdr-app status` (about 10 ms) per 500 ms while lost; nothing while the map has the keyboard.
   */
  checkLost(cx) {
    if (!this.paths.has("lost") || this.mode !== "walk" || this.handle.is_focused()) return;
    if (!appWindow()?.active) return;
    this.refocusIfClear(cx, "lost", true);
  }

  /** The app's overlays (toasts aside), from `herdr-app status` (about 10 ms). */
  async openOverlays() {
    const st = JSON.parse((await exec("herdr-app", ["status"])).stdout);
    return (st.overlays ?? []).filter((o) => !TOAST_MODS.includes(o));
  }

  /** Takes the keyboard back only if no overlay (palette, settings, help, dialog, window) is open. */
  refocusIfClear(cx, why, quiet) {
    if (this.checking || this.mode !== "walk" || this.handle.is_focused()) return;
    this.checking = true;
    cx.spawn(async (cx) => {
      try {
        const open = await this.openOverlays();
        const key = open.join(",");
        if (!quiet || key !== this.lostOpen) { this.lostOpen = key; this.log(`${why}-check`, { open }); }
        if (!open.length && this.mode === "walk" && !this.handle.is_focused()) this.refocus(cx, why);
      } catch (e) {
        this.error(`${why}-check: ${e}`);
      } finally {
        this.checking = false;
      }
    });
  }

  /**
   * Terminal mode: the dialog's terminal holds the keyboard when focused() names it with pane null.
   * If not (palette/settings/help were used over it, the bar was clicked) and only our dialog is
   * open, open the dialog again: a dialog hands its terminal the keyboard when it opens.
   */
  checkTerminal(cx) {
    const o = this.overlay;
    if (!this.paths.has("terminal") || this.mode !== "terminal" || !o || o.kind !== "dialog" || this.checking) return;
    if (Date.now() - o.opened < 400 || !appWindow()?.active) return;
    const f = focused();
    if (f && f.pane === null && f.terminal === o.terminal) return;
    this.checking = true;
    cx.spawn(async (cx) => {
      try {
        const open = await this.openOverlays();
        if (this.overlay !== o) return;
        const f2 = focused();
        if (f2 && f2.pane === null && f2.terminal === o.terminal) return;
        if (open.length === 1 && open[0] === "layout") {
          this.log("term-refocus", { id: o.id, terminal: o.terminal, focused: f2 ?? null });
          this.openTerminal(cx, o.terminal, "dialog");
        }
      } catch (e) {
        this.error(`terminal-check: ${e}`);
      } finally {
        this.checking = false;
      }
    });
  }

  // ---- keys --------------------------------------------------------------------------------
  keyDown(e, cx, via = "key") {
    this.log("down", { via, key: e.key, keystroke: e.keystroke, char: e.key_char ?? null, held: e.is_held ?? null, mods: mods(e.modifiers) });
    if (this.mode === "input") {
      if (e.key === "escape") { this.closePanel(cx); cx.stop_propagation?.(); }
      return;
    }
    if (this.mode !== "walk") return;
    if (e.is_held) return;                                  // own timer, not key repeat
    if (MOVES[e.key] && !hasMods(e.modifiers)) {
      if (!this.held.length) this.external = via === "command";   // keys from outside survive a lost keyboard
      if (!this.held.includes(e.key)) this.held.push(e.key);
      this.step();
      this.ensureTimer(cx);
      cx.notify();
    } else if (e.key === "enter") {
      this.openTerminal(cx, null, "dialog");
    } else if (e.key === "i") {
      this.openPanel(cx);
    }
  }

  keyUp(e, cx, via = "key") {
    this.log("up", { via, key: e.key, keystroke: e.keystroke ?? null, mods: mods(e.modifiers) });
    const i = this.held.indexOf(e.key);
    if (i >= 0) this.held.splice(i, 1);
    if (!this.held.length) this.stopTimer();
    cx.notify();
  }

  clearHeld(why) {
    if (this.held.length) this.log("held-cleared", { why, keys: [...this.held] });
    this.held = [];
    this.stopTimer();
  }

  step() {
    const k = this.held[this.held.length - 1];
    const m = MOVES[k];
    if (!m) return;
    this.dir = k;
    this.player = [clamp(this.player[0] + m[0], 0, GRID.w - 1), clamp(this.player[1] + m[1], 0, GRID.h - 1)];
    this.log("step", { player: [...this.player] });
  }

  ensureTimer(cx) {
    if (this.stepTimer) return;
    this.stepTimer = cx.timer.every(STEP_MS, (cx) => {
      // Not a watchdog: it never takes the keyboard, it only lets go of the keys. is_focused() stays
      // true while another window is active, and the key-up then goes there: check both.
      if (!this.external && (!this.handle.is_focused() || appWindow()?.active === false)) {
        this.clearHeld(this.handle.is_focused() ? "window-inactive" : "focus-lost"); cx.notify(); return;
      }
      if (!this.held.length) { this.stopTimer(); return; }
      this.step();
      cx.notify();
    });
  }

  stopTimer() { if (this.stepTimer) { this.stepTimer.cancel(); this.stepTimer = null; } }

  // ---- terminal overlay --------------------------------------------------------------------
  openTerminal(cx, address, kind) {
    const term = address || this.defaultTerminal();
    if (!term) { this.error("no running terminal to open"); return; }
    if (this.overlay) closeOverlay(this.overlay.id);
    this.clearHeld("overlay");
    const id = openOverlay({
      kind, width: 0.9, height: 0.85, key: kind === "window" ? `${MOD}-terminal` : undefined,
      layout: { type: "column", children: [
        { type: "block", size: { px: 34 }, content: { mod: MOD, props: { role: "termbar", terminal: term } } },
        { type: "block", content: { terminal: term } },
      ] },
    });
    this.overlay = { id, terminal: term, kind, opened: Date.now() };
    this.mode = "terminal";
    this.log("overlay-open", { id, terminal: term, kind });
    cx.notify();
  }

  defaultTerminal() {
    const t = terminals().find((t) => t.state === "live" || t.state === "running");
    return t?.address ?? null;
  }

  closeTerminal(cx, why) {
    if (!this.overlay) return;
    const id = this.overlay.id;
    closeOverlay(id);
    this.overlayGone(cx, id, why);
  }

  /** The overlay is gone (closed by us, by a key, by a click beside it, or its program ended). */
  overlayGone(cx, id, why) {
    if (!this.overlay || this.overlay.id !== id) { this.log("overlay-gone-stale", { id, why }); return; }
    this.log("overlay-gone", { id, why, open_ms: Date.now() - this.overlay.opened });
    this.overlay = null;
    this.mode = "walk";
    this.refocus(cx, "overlay");
    // The app restores its own focus right after the overlay closes; check once more.
    cx.timer.after(50, (cx) => { if (this.mode === "walk" && !this.handle.is_focused()) this.refocus(cx, "overlay"); });
  }

  // ---- text panel (Input inside the map, focus never leaves the mod) -----------------------
  openPanel(cx) {
    this.clearHeld("panel");
    this.input = InputState.new({ value: "", placeholder: "Text, Enter sendet, Esc bricht ab" });
    this.input.on("submit", (_e, cx) => { this.lastInput = this.input.value(); this.log("input-submit", { text: this.lastInput }); this.closePanel(cx); });
    this.mode = "input";
    this.input.focus();
    cx.timer.after(50, () => this.input?.focus());
    this.log("panel-open");
    cx.notify();
  }

  closePanel(cx) {
    this.input = null;
    this.mode = "walk";
    this.handle.focus();
    this.log("panel-close");
    cx.notify();
  }

  // ---- commands from outside ---------------------------------------------------------------
  async command(c, cx) {
    this.log("command", { c });
    const [verb, ...rest] = c.split(":");
    const arg = rest.join(":");
    if (verb === "focus") {
      if (this.overlay) this.closeTerminal(cx, "focus-command");
      if (this.mode === "input") this.closePanel(cx);
      this.refocus(cx, "command");
    } else if (verb === "closed") {
      this.overlayGone(cx, arg, "termbar-close");
    } else if (verb === "termbar") {
      // A termbar announces itself (on its start and on "hello"): ours, or left from an older copy.
      const [id, term] = [rest[0], rest.slice(1).join(":")];
      if (this.overlay?.id === id) { this.log("termbar-ok", { id }); return; }
      this.log("orphan-closed", { id, terminal: term });
      closeOverlay(id);
      if (this.mode === "walk") { this.refocus(cx, "overlay"); cx.timer.after(50, (cx) => { if (this.mode === "walk" && !this.handle.is_focused()) this.refocus(cx, "overlay"); }); }
    } else if (verb === "hello") {
      // Our own hello (every shown copy gets it); the termbar copies answer.
    } else if (verb === "close-terminal") {
      this.closeTerminal(cx, "command");
    } else if (verb === "open-terminal") {
      const [addr, kind] = arg.split(":");
      this.openTerminal(cx, addr || null, kind || "dialog");
    } else if (verb === "key") {
      // Same path as a real key: key:down:w, key:up:w
      const [dir, key] = [rest[0], rest.slice(1).join(":")];
      const e = { key, keystroke: key, modifiers: {}, is_held: dir === "down" ? false : undefined };
      if (dir === "down") this.keyDown(e, cx, "command"); else this.keyUp(e, cx, "command");
    } else if (verb === "notice") {
      // notice:<text> or notice:<JSON> (the toast sink forwards the notification's props)
      const raw = decodeURIComponent(arg);
      let n = null;
      try { n = raw.startsWith("{") ? JSON.parse(raw) : null; } catch {}
      this.notices.push(n ? { t: Date.now(), text: [n.title, n.body].filter(Boolean).join(" — "), props: n } : { t: Date.now(), text: raw });
      if (this.notices.length > 20) this.notices.shift();
    } else if (verb === "chord") {
      this.log("chord", { chord: arg });               // a keys.json binding in mod:focuslab
    } else if (verb === "tab") {
      this.log("tab");                                 // "tab": "focuslab.tab" keeps Tab from moving the keyboard
    } else if (verb === "ping") {
      this.log("ping", { sent: Number(arg), delay_ms: Date.now() - Number(arg) });
    } else if (verb === "debug") {
      await this.debug(rest[0], rest.slice(1).join(":"), cx);
    } else {
      this.error(`unknown command ${c}`);
    }
  }

  async debug(what, arg, cx) {
    if (what === "dump") {
      // Through a temporary file and mv: fs.writeFile truncates first, a reader could see an empty or
      // half file (fs/promises has no rename).
      const t = Date.now();
      // debug:dump:<token> puts the token into the dump as "req": a reader waits for its own token
      // (commands are handled in order, so the dump shows every command sent before it).
      const tmp = `${dataDir()}/dump.json.tmp`;
      await fs.writeFile(tmp, JSON.stringify(this.dump(arg || null), null, 1));
      const r = await exec("mv", ["-f", tmp, `${dataDir()}/dump.json`]);
      if (r.code !== 0) this.error(`dump mv: ${r.stderr}`);
      this.log("dumped", { write_ms: Date.now() - t });
    } else if (what === "tp") {
      const [x, y] = arg.split(",").map(Number);
      this.player = [clamp(x, 0, GRID.w - 1), clamp(y, 0, GRID.h - 1)];
    } else if (what === "paths") {
      this.paths = new Set(arg ? arg.split(",").filter((p) => PATHS.includes(p)) : []);
    } else if (what === "open" && arg === "input") {
      this.openPanel(cx);
    } else if (what === "close") {
      if (this.mode === "input") this.closePanel(cx);
      if (this.overlay) this.closeTerminal(cx, "debug-close");
    } else if (what === "run") {
      // debug:run:<command>[:<json args>] runs an app command from inside the mod (e.g. tab.new).
      const [name, ...json] = arg.split(":");
      run(name, json.length ? JSON.parse(json.join(":")) : {});
    } else if (what === "clear") {
      this.events = []; this.errors = [];
    } else {
      this.error(`unknown debug ${what}`);
    }
  }

  dump(req = null) {
    return {
      seq: ++this.seq, t: Date.now(), req, role: this.role, variant: this.variant, mode: this.mode,
      focused: this.handle.is_focused(), window_active: appWindow()?.active ?? null,
      app_focused: focused() ?? null, player: { tile: [...this.player], dir: this.dir, moving: this.held.length > 0 },
      held: [...this.held], overlay: this.overlay, input: this.lastInput, notices: this.notices,
      paths: [...this.paths], renders: this.renders, focus_trace: this.focusTrace, events: this.events, errors: this.errors,
    };
  }

  // ---- drawing -----------------------------------------------------------------------------
  render(cx) {
    if (this.role === "termbar") return this.renderTermbar();
    this.renders++;
    this.focusedChanged(cx);
    const has = this.handle.is_focused();
    const root = div().id("root").relative().size_full().overflow_hidden().bg("#14161c").text_color("#d0d4dc")
      .track_focus(this.handle)
      .key_context(CTX)               // the Tab binding from init lives here (header, point 2)
      .on_key_down((e, cx) => this.keyDown(e, cx))
      .on_key_up((e, cx) => this.keyUp(e, cx))
      .on_mouse_down("left", (_e, cx) => this.refocus(cx, "click"))   // GPUI focuses a track_focus element on click anyway
      .child(div().id("player").absolute().left(this.player[0] * TILE).top(40 + this.player[1] * TILE).size(TILE).rounded(4)
        .bg(has ? "#e0b040" : "#606470"))
      .child(h_flex().absolute().left(8).top(8).gap(16).text_size(13)
        .child(div().text_color(has ? "#80e080" : "#e08080").child(has ? "Tastatur: Karte" : "Tastatur: woanders"))
        .child(div().child(`Modus ${this.mode}`))
        .child(div().child(`Position ${this.player[0]},${this.player[1]}`))
        .child(div().child(`gedrückt ${this.held.join(" ") || "-"}`))
        .when(this.notices.length > 0, (el) => el.child(div().text_color("#a0c0ff").child(`Hinweis: ${this.notices[this.notices.length - 1].text}`))));
    if (this.mode === "input" && this.input) {
      root.child(v_flex().absolute().left(40).bottom(40).w(520).p(14).gap(8).rounded(8).bg("#262a34")
        .child(div().text_size(13).child("Eingabe (Enter sendet, Esc bricht ab)"))
        .child(Input.new(this.input).h(34).px(10).rounded(6).border_1().border_color("#80a0ff").bg("#101218").text_size(13)));
    }
    return root;
  }

  // ---- termbar role ------------------------------------------------------------------------
  /** The bar announces itself to the map (and again on "hello"), so a map can close a bar left over
   *  from an older copy of this mod (hot reload). Every other command is the map's. */
  initTermbar(cx) {
    if ((props()?.owner ?? MOD) !== MOD) return;     // a bar another mod opened (s2lab) has no map here
    const announce = () => run(`${MOD}.termbar:${props()?.overlay ?? ""}:${props()?.terminal ?? ""}`);
    cx.timer.after(0, announce);
    cx.spawn(async () => {
      for (;;) {
        const c = await nextCommand();
        if (c === "hello") announce();
      }
    });
  }

  renderTermbar() {
    const p = props() ?? {};
    return h_flex().id("termbar").size_full().px(12).gap(12).items_center().bg("#262a34").text_color("#d0d4dc").text_size(12)
      .child(div().font_semibold().child(`Terminal ${p.terminal ?? "?"}`))
      .child(div().flex_1())
      .child(div().text_color("#9098a8").child("ctrl-shift-w schließt"))
      .child(div().id("close").px(8).py(2).rounded(5).cursor_pointer().hover((s) => s.bg("#3a4050"))
        .on_mouse_down("left", (_e, cx) => cx.stop_propagation())
        .on_click(() => closeOverlay(p.overlay)).child("✕"));
  }

  /** The termbar's copy goes with its overlay: tell the map (any way the overlay closed). The map's
   *  copy goes with a layout switch (not with a hot reload): close our dialog, it would stay open. */
  async close() {
    if (this.role === "termbar") {
      // After a layout switch the map is gone: run() would post "unknown command" as an error toast.
      if ((props()?.owner ?? MOD) === MOD && hasMap(layout())) run(`${MOD}.closed:${props()?.overlay ?? ""}`);
      return;
    }
    this.stopTimer();
    if (this.overlay) { const id = this.overlay.id; this.overlay = null; closeOverlay(id); }
  }
}

/** Whether a layout tree (layouts/*.json) shows this mod as the map. */
function hasMap(node) {
  if (!node || typeof node !== "object") return false;
  const c = node.content;
  if (c && c.mod === MOD && (c.props?.role ?? "map") === "map") return true;
  return (node.children ?? []).some(hasMap);
}

function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
function hasMods(m) { return !!(m && (m.control || m.alt || m.platform || m.function)); }
function mods(m) { return m ? Object.keys(m).filter((k) => m[k]).join("+") : ""; }
