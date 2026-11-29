// dialog.js - the dialog view (Spec 04 §5, package B3; the user's mockup drafts/dialog-mockup/, 2026-11-11): the user
// walks up to a character and talks to it (E). The world fades over black into a view of its own: the close-up of the
// character on the right in front of the background of the area the player stands in, at the top left the answer
// panel with the agent's whole last reply (in pages, with the history of the running session), at the bottom over the
// whole width the input panel. Both in the style of a terminal panel: a nearly black, slightly see-through fill, a line
// with round corners, the title in the top border (the agent's name; "Reply"), a hard shadow, gently floating. Nothing
// else: no heading, no name, role, state or task line outside the panels, no key bar but the hint in the input panel.
// From here the agent's real terminal opens over the world.
//
// Pieces (registry.js): the panel (default export, id "dialog"), the system dialogSystem (E on a figure opens the
// panel: event player.interact; agent.gone closes it; the logic tick reads the history; debug:dialog) and
// fadeElement (main.js draws the black plate after the panel, always, like the doors' plate in portals.js).
//
// Behaviour:
//   - Fade over black in and out (FADE_MS, the doors' technique: a plate that is always drawn, opacity 0 at rest,
//     transition declared in every render). While the screen goes black the view is drawn with opacity 0 (the text
//     field exists from the first frame: keys typed right after E land in it); nothing moves in (the world keeps its
//     elements underneath, the player stands where he stood). Once the view covers the world, main.js leaves the world
//     out of the tree (worldHidden): its loops (hopping figures, bobbing bubbles) would redraw the window for nothing
//     (Spec 02 §13). The world goes on in the logic tick, the player stands, the figure turns to him.
//   - Background: assets.dialogBackground for the map and the tile under the player's foot point (area, map, theme,
//     colour). Close-up: assets.closeup (slots dialog.idle, dialog.talk while a new line shows, dialog.think while
//     the agent works; without them the still or the sprite's idle frames). ONE whole factor for the whole view
//     (issue #39, pure/theme.js dialogFit): the background decides k, the close-up uses the same k, on the right, top
//     aligned, cut at the bottom; pictures 1:1 in device pixels, never smoothed. A close-up the build has no file for
//     at that k is drawn at its largest factor below and reported (dump closeup.k, k_mismatch).
//   - The look comes from the theme (Spec 01 §12, ui.dialog: font; the text sizes text_px, title_px, hint_px in logical
//     pixels like a terminal font (device pixels = value x display scale x app zoom, independent of N: W1); line,
//     radius, shadow, floating and margins in drawing pixels through N like the rest of the interface (Spec 02 §2);
//     fill opacity, colours over ui.colors; dialogStyle). The panels float by whole device pixels on the shared animation clock (pure/dialog.js floatLift,
//     main.js animKey: about 2·float_px redraws per period, no timer per frame; off with animations off); the shadow
//     stays where it is. A theme frame (dialog.bubble for the answer, dialog.box for the input, nine parts, Spec 01
//     §5) replaces line and fill.
//   - Answer panel: the whole last reply (history from the hook, host/history.js), Markdown as plain text, code lines
//     tinted, in pages (pure/dialog.js paginate: computed once per text and layout, never in render; "▼ more" at the
//     bottom right while a page follows); the page keys (Ctrl+R/Ctrl+F) and the wheel page through the replies and inputs of the session
//     (the title then names who spoke). While the agent works: its activity live. After sending: one of the
//     character's lines.ack at once (in the interface language), then the activity, then the new reply. As high as
//     its lines (the longest page of the reply shown), at most up to the input panel.
//   - Input panel: the prompt ❯ in the accent colour and a text field (gpui-base Input, single line: a Textarea takes
//     Tab, the page keys and the arrows for itself, checked in the app; Shift+Enter commits the line and starts a new
//     one, the committed lines stand above the field); at its bottom the state of the last action (sending, sent, did
//     not work) on the left and the hint "Enter send · Ctrl+Q back" on the right. Enter sends (actions.send: hc send,
//     never --force). A decision (Bash or file change) puts its options into this panel (Yes = enter, No = esc through
//     hc keys, plan/facts/S3.md; then markSeen as soon as the agent is no longer blocked, Spec 03 §7; still blocked
//     after 5 s: "did not work"); a plan, a question, a login or the start offer only "Answer in the terminal".
//     Nothing is ever confirmed by accident: an option is chosen only by a fresh press of Enter (never a key repeat),
//     not within ARM_MS after the options appeared, not while text stands in the field (that Enter meant the text) and
//     not while an answer is still on its way. Residents without agent and the leader: the text is a new task
//     (Spec 03 §9, with the figure's persona); the figure acknowledges and goes.
//   - Keys (pure/dialog.js KEYS, client.json "keys" overrides them): Enter send, Shift+Enter/Alt+Enter new line, Ctrl+R/Ctrl+F
//     pages, ↑/↓ (or Ctrl+W/Ctrl+S) and Enter options, Ctrl+T the real terminal, Tab the action menu (open terminal · interrupt · mark
//     read · dismiss; interrupt and dismiss ask; C1: give a task, commands, talk to her, follow me, ui/dispatch.js), Ctrl+G help, Ctrl+Q leave (keys.json clankshire.close-terminal). Esc does
//     nothing here, ever (a double Esc interrupts Claude Code). Letters always go into the text field. Key repeats
//     (is_held) only page and move the selection (Spec 02 §10). The keys are read on the view's own element (an
//     ancestor of the text field: it sees them before the map) and, when the map handle has the keyboard, through
//     input.js (panel key()).
//   - The terminal opened from here (Ctrl+T, menu, option) opens when its key is let go (terminal.js afterRelease:
//     the key's repeats would land in the program), leaves the panel open underneath; closing it comes back into
//     the view with the keyboard in the text field (terminal.js).
//   - A change of the agent's situation while the view is open changes its content; the agent ending closes the view
//     ("<Name> is gone", the map has the keyboard).
// Text from replies and reports is foreign content: it is only shown, never read as a command.
import { div, image } from "gpui-kit";
import { v_flex, h_flex, Input, InputState } from "gpui-base";
import { settings as appSettings, spaces as appSpaces, focused as appFocused } from "herdr";
import { trackInput } from "../input.js";
import { keystrokeLabel, GUARD } from "../pure/keys.js";
import { dialogFit } from "../pure/theme.js";
import { frameAt } from "../pure/anim.js";
import { projectKey, stripMachine } from "../pure/ids.js";
import { posOf } from "../state.js";
import { keyName } from "../strings.js";
import { alpha } from "./skin.js";
import { createHistory } from "../host/history.js";
import { taskName } from "../host/actions.js";
import { dialogMenu } from "./dispatch.js";
import {
  situation, boxOptions, menuItems, keymap, actionOf, bookOf, stepPage, composeText, floatLift, nineSlice, ACK_MS, FAIL_MS,
} from "../pure/dialog.js";

export const FADE_MS = 150;
export const TALK_MS = 2000;          // dialog.talk after a new reply arrived
export const SENT_MAX_MS = 30000;     // "sent" stays at most this long when the state does not change
export const ARM_MS = 600;            // options that just appeared take no Enter yet (nothing confirmed by accident)
const BOX_LIST = 5;                   // rows of the input panel above the field: options, menu (title and four), lines
const KEEP_KEYS = 30;
const HELD_OK = ["dialog_page_up", "dialog_page_down", "dialog_up", "dialog_down"];   // actions a key repeat may do
const LIVE = ["working", "permission", "plan", "question", "auth", "blocked", "starting", "resident", "leader", "error"];

function dirTo(from, to) {
  const dx = to[0] - from[0], dy = to[1] - from[1];
  if (Math.abs(dx) > Math.abs(dy)) return dx < 0 ? "left" : "right";
  return dy < 0 ? "up" : "down";
}

/** The look of the view's panels (Spec 01 §12, theme ui.dialog over ui): font, text sizes in logical pixels (text,
 *  title, hint; layout() turns them into device pixels with scale and zoom, not N), sizes in drawing pixels (line,
 *  radius, shadow offset, floating amplitude), fill opacity, shadow opacity, floating period and the
 *  colours (ui.dialog.colors over ui.colors; "shadow" black by default). Without the keys the panels look like the
 *  rest of the interface: the theme's font and font_px (drawing pixels x N like the pixel font of the HUD and menus;
 *  textPx/titlePx/hintPx are then null and fontPx holds font_px), border_px, square corners, opaque, no shadow, no
 *  floating. */
export function dialogStyle(theme, skin) {
  const ui = (theme && theme.ui) || {};
  const d = ui.dialog && typeof ui.dialog === "object" ? ui.dialog : {};
  const num = (v, def, min) => (typeof v === "number" && Number.isFinite(v) && v >= min ? v : def);
  const colors = Object.assign({ shadow: "#000000" }, (skin && skin.colors) || {});
  const dc = d.colors && typeof d.colors === "object" ? d.colors : {};
  for (const k of Object.keys(dc)) if (typeof dc[k] === "string" && /^#[0-9a-fA-F]{6}$/.test(dc[k])) colors[k] = dc[k];
  const fontPx = (skin && skin.fontPx) || 8;
  return {
    font: typeof d.font === "string" && d.font ? d.font : (skin && skin.font) || null,
    // text sizes: logical pixels, or null when the key is missing (layout() then takes ui.font_px in drawing pixels
    // x N like the rest of the interface, review of W1: the fallback keeps its own unit)
    textPx: num(d.text_px, null, 1), titlePx: num(d.title_px, null, 1), hintPx: num(d.hint_px, null, 1), fontPx,
    linePx: num(d.line_px, (skin && skin.borderPx) || 1, 0), radiusPx: num(d.radius_px, 0, 0),
    fillAlpha: Math.min(1, num(d.fill_alpha, 1, 0)), shadowPx: num(d.shadow_px, 0, 0),
    shadowAlpha: Math.min(1, num(d.shadow_alpha, 0.6, 0)), floatPx: num(d.float_px, 0, 0), floatMs: num(d.float_ms, 2000, 100),
    colors,
  };
}

/** Device pixels of the text sizes of dialogStyle(): a size from ui.dialog is logical pixels (x scale x zoom, not
 *  rounded: the script length stays the theme's value, W1); a missing one falls back to ui.font_px in drawing pixels
 *  through N, the size of the rest of the interface (Spec 01 §12, review of W1). */
export function textSizes(st, N, fontScale) {
  const fpx = (v) => (v == null ? Math.max(1, Math.round(st.fontPx * N)) : Math.max(1, v * fontScale));
  return { ts: fpx(st.textPx), titleS: fpx(st.titlePx), hintS: fpx(st.hintPx) };
}

/** The black plate of the dialog fade (main.js draws it after the panel, always). */
export function fadeElement(world) {
  const ph = world.dialogFade || null;
  const o = ph === "out" || ph === "leave" ? 1 : 0;
  return div().id("dialog-fade").absolute().left(0).top(0).size_full().bg("#000000").opacity(o)
    .transition("opacity", { duration: FADE_MS, easing: "linear" });
}

const panel = {
  id: "dialog",

  init(ctx) {
    this.ctx = ctx;
    this.s = null;
    this.hist = createHistory();
    this.acks = 0;
    this.reading = false;
    this.keyLog = [];
    this.layoutCache = null;
    this.inp = null;
    this.field = null;
    this.lastEnter = 0;
    ctx.world.dialogPanel = this;
  },

  ensureInput() {
    if (this.inp) return;
    const S = this.ctx.strings;
    this.inp = InputState.new({});
    this.field = trackInput(this.inp);
    this.inp.on("submit", (e, cx) => this.onSubmit(e, cx));
    // the block cursor follows the text: redraw on every edit
    this.inp.on("change", (e, cx) => {
      if (!this.s) return;
      this.ctx.world.dirty = true;
      this.ctx.settle(cx);
    });
  },

  // ---- open and close ------------------------------------------------------------------------------------------
  open(world, args) {
    const id = args && typeof args === "object" ? args.figure : args;
    const fig = id != null ? world.figures.get(String(id)) : null;
    if (!fig) throw new Error(`dialog: no figure ${id}`);
    const now = Date.now();
    this.ensureInput();
    this.s = {
      fig: fig.id, char: fig.charId, opened: now, phase: "out", agent: fig.agentId || null,
      entries: [], session: null, histSource: null, histPath: null, histBad: 0, histSig: "", agentCount: null,
      book: null, bookKey: "", at: null, lines: [], ack: null, talkUntil: 0, sending: null, sent: null, answer: null,
      error: null, sel: 0, optsKey: "", menu: false, menuSel: 0, confirm: null, help: false, escIgnored: 0,
      wheel: 0, lastSit: null, started: null, fresh: {}, caretEnd: true,
    };
    this.setField("");
    if (world.panel && world.panel.id === "dialog") world.panel.chords = true;   // input.js passes Ctrl keys on (K1)
    // The figure turns to the player (Spec 04 §5); the director may turn it later.
    try {
      const p = world.player;
      if (fig.mapId === p.mapId) fig.dir = dirTo(posOf(fig, now), posOf(p, now));
    } catch {}
    world.dialogFade = "out";
    const s = this.s;
    this.ctx.after(FADE_MS, () => {
      if (this.s !== s || s.phase !== "out") return;
      s.phase = "in";
      world.dialogFade = "in";
      world.dirty = true;
      this.ctx.after(FADE_MS, () => {
        if (this.s !== s || s.phase !== "in") return;
        s.phase = "shown";
        world.dialogFade = null;
        world.dirty = true;
      });
    });
    this.focusField();
    this.ctx.after(50, () => {
      if (this.s === s && !world.overlay) this.focusField();
    });
    this.refresh(world);
  },

  /** Sets the field's text; the cursor then stands at its end (the block cursor is drawn there). */
  setField(v) {
    try {
      this.inp.set_value(v);
    } catch {}
    if (this.s) this.s.caretEnd = true;
  },

  focusField() {
    try {
      if (this.inp) this.inp.focus();
    } catch {}
  },

  /** Ctrl+Q: fade to black, close, fade back to the world. */
  leave(world, why) {
    const s = this.s;
    if (!s || s.phase === "leaving") return;
    s.phase = "leaving";
    s.leaveWhy = why || null;
    world.dialogFade = "leave";
    world.dirty = true;
    this.ctx.after(FADE_MS, () => {
      if (this.s !== s) return;
      this.ctx.closePanel();
    });
  },

  close(world) {
    const s = this.s;
    this.s = null;
    if (s) this.lastClosed = { t: Date.now(), fig: s.fig, why: s.leaveWhy || null };
    if (world.dialogFade) {
      world.dialogFade = "back";
      this.ctx.after(FADE_MS, () => {
        if (world.dialogFade === "back") {
          world.dialogFade = null;
          world.dirty = true;
        }
      });
    }
    this.ctx.focusMap();
  },

  focusTarget() {
    return this.s ? this.field : null;
  },

  /** Whether the view covers the whole window now (opaque: shown, or fading out over black), so main.js can leave
   *  the world out of the tree. While the screen goes black on opening, the world still shows. */
  covers() {
    const s = this.s;
    return !!(s && (s.phase === "in" || s.phase === "shown" || s.phase === "leaving"));
  },

  // ---- the figure, its agent, its situation --------------------------------------------------------------------
  figure(world) {
    return this.s ? world.figures.get(this.s.fig) || null : null;
  },

  agentOf(world, fig) {
    if (!fig || !fig.agentId) return null;
    return (world.agents || []).find((a) => a.address === fig.agentId || a.id === fig.agentId) || null;
  },

  situationOf(world) {
    const fig = this.figure(world);
    const agent = this.agentOf(world, fig);
    return { fig, agent, sit: situation(agent, fig, world.theme ? world.theme.leader : null) };
  },

  nameOf(world, fig) {
    const A = this.ctx.assets;
    if (!fig) return "";
    return fig.name || A.character(fig.charId, world.theme).name || fig.id;
  },

  // ---- logic tick ----------------------------------------------------------------------------------------------
  tick(world, now) {
    const s = this.s;
    if (!s) return;
    const { fig, agent, sit } = this.situationOf(world);
    if (!fig) {
      this.ctx.closePanel();
      return;
    }
    if ((agent ? agent.address : null) !== s.agent) {
      if (s.agent) s.prevAgent = s.agent;       // agent.gone may come after this tick (real source): still ours
      s.agent = agent ? agent.address : null;
      s.entries = [];
      s.histSig = "";
      s.agentCount = null;
      s.book = null;
      s.bookKey = "";
      s.at = null;
      world.dirty = true;
    }
    if (sit.kind !== s.lastSit) {
      s.lastSit = sit.kind;
      world.dirty = true;
    }
    if (s.answer) {
      if (!agent || agent.status !== "blocked") {
        if (s.answer.no && agent) world.actions.markSeen(agent);       // Spec 03 §7: no "done" after a "No"
        s.answer = null;
        world.dirty = true;
      } else if (now - s.answer.at >= FAIL_MS) {
        s.answer = null;
        s.error = { t: now, text: this.ctx.strings.dialog.stillBlocked };
        world.dirty = true;
      }
    }
    if (s.sent && agent && (agent.status !== s.sent.status || agent.turn !== s.sent.turn || now - s.sent.at > SENT_MAX_MS)) {
      s.sent = null;
      world.dirty = true;
    }
    if (s.ack && now >= s.ack.until) {
      s.ack = null;
      world.dirty = true;
    }
    this.refresh(world);
  },

  refresh(world) {
    const s = this.s;
    if (!s || this.reading) return;
    const fig = this.figure(world);
    const agent = this.agentOf(world, fig);
    if (!agent) return;
    this.reading = true;
    this.hist.read(agent, world).then((r) => {
      this.reading = false;
      if (this.s !== s || s.agent !== agent.address) return;
      this.applyHistory(world, r);
    }, () => {
      this.reading = false;
    });
  },

  applyHistory(world, r) {
    const s = this.s;
    s.histSource = r.source;
    s.histPath = r.path || null;
    s.histBad = r.bad || 0;
    const last = r.entries.length ? r.entries[r.entries.length - 1] : null;
    const sig = `${r.session}|${r.entries.length}|${last ? last.role + last.text.length + last.text.slice(-32) : ""}`;
    if (sig === s.histSig) return;
    s.histSig = sig;
    s.entries = r.entries;
    s.session = r.session;
    const agentCount = r.entries.filter((e) => e.role === "agent").length;
    const first = s.agentCount == null;
    if (!first && agentCount > s.agentCount) {
      // A new reply: it shows (after the acknowledgement), the close-up talks.
      s.at = { entry: lastIndex(r.entries, "agent"), page: 0 };
      s.talkUntil = Date.now() + TALK_MS;
    } else if (s.at && s.at.entry >= r.entries.length) {
      s.at = null;
    }
    s.agentCount = agentCount;
    if (this.layoutCache) this.ensureBook(this.layoutCache);
    world.dirty = true;
  },

  ensureBook(L) {
    const s = this.s;
    const key = `${s.histSig}|${L.width}|${L.codeCols}|${L.rows}|${L.minEm}`;
    if (key === s.bookKey && s.book) return s.book;
    s.book = bookOf(s.entries, { width: L.width, codeCols: L.codeCols, rows: L.rows, minEm: L.minEm });
    s.bookKey = key;
    return s.book;
  },

  agentGone(world, data) {
    const s = this.s;
    if (!s || !data || !data.agent || (s.agent !== data.agent && s.prevAgent !== data.agent)) return;
    const fig = this.figure(world);
    const name = this.nameOf(world, fig);
    this.ctx.closePanel();
    if (!(world.overlay && world.overlay.agent === data.agent)) {
      world.dialogNotice = { t: Date.now(), text: this.ctx.strings.dialog.gone(name) };
      this.ctx.notify({ title: this.ctx.strings.dialog.gone(name), level: "info" });
    }
  },

  // ---- what the bubble shows -----------------------------------------------------------------------------------
  /** { entry, page } of the book shown, or null for the live view. */
  position(sit) {
    const s = this.s;
    if (s.at) return s.at;
    if (LIVE.indexOf(sit.kind) >= 0) return null;
    const i = lastIndex(s.entries, "agent");
    return i >= 0 ? { entry: i, page: 0 } : null;
  },

  page(world, dir) {
    const s = this.s;
    const { sit } = this.situationOf(world);
    const book = s.book;
    if (!book || !book.length) return;
    const pos = this.position(sit);
    if (!pos) {
      if (dir < 0) {
        const e = book.length - 1;
        s.at = { entry: e, page: book[e].pages.length - 1 };
      }
      return;
    }
    const next = stepPage(book, pos, dir);
    if (dir > 0 && next.entry === pos.entry && next.page === pos.page && LIVE.indexOf(sit.kind) >= 0) s.at = null;
    else s.at = next;
    s.ack = null;
  },

  // ---- keys ------------------------------------------------------------------------------------------------------
  noteKey(k, via, what) {
    this.keyLog.push({ t: Date.now(), k, via, what });
    if (this.keyLog.length > KEEP_KEYS) this.keyLog.splice(0, this.keyLog.length - KEEP_KEYS);
  },

  /** A key-down is the app's repeat of a held key: is_held, or (as the app repeats on Wayland) a down right after
   *  an up of the same key (terminal.js isRepeat). */
  repeatOf(world, key, e) {
    if (e && (e.is_held || e.held)) return true;
    const t = world.terminal;
    return !!(t && t.isRepeat && t.isRepeat(key));
  },

  /** Keys seen on the view's own element (an ancestor of the text field): true = handled (stop propagation). */
  ownKey(e, cx) {
    const world = this.ctx.world;
    if (!this.s) return false;
    const m = e.modifiers || {};
    let ks = String(e.keystroke || e.key || "").toLowerCase();
    if (!ks) return false;
    const key = String(e.key || "").toLowerCase();
    const held = this.repeatOf(world, key, e);
    // where the field's own cursor is (it cannot be read): moved left it is no longer at the end of the text, where
    // the block cursor is drawn
    if (key === "left" || key === "home" || (key === "a" && m.control)) this.s.caretEnd = false;
    else if (key === "end" || (key === "e" && m.control)) this.s.caretEnd = true;
    if (world.terminal && world.terminal.keyDown) world.terminal.keyDown(key);
    if (!held) this.s.fresh[key] = true;
    else if (!this.s.fresh[key]) {
      // the repeat of a key held since before the view opened (E, Enter: the key that opened it): not a letter for
      // the text field, not an action
      this.s.heldIgnored = (this.s.heldIgnored || 0) + 1;
      this.noteKey(ks, "view", "held-before");
      return true;
    }
    const done = this.handleKey(world, { key, keystroke: ks, shift: !!m.shift, held, via: "view" });
    if (done) {
      world.dirty = true;
      this.ctx.settle(cx);
    }
    return done;
  },

  /** Keys through input.js (the map handle has the keyboard, or key:down from outside): every key is used here;
   *  a chord (e.chord: Ctrl/Alt held, input.js passes it on because of world.panel.chords) only when it is one of
   *  the view's keys. */
  key(e, world) {
    if (!this.s) return false;
    let ks = String(e.keystroke || e.key || "").toLowerCase();
    if (e.key === "enter" && e.shift && ks === "enter") ks = "shift-enter";
    const key = String(e.key || "").toLowerCase();
    const held = e.via === "command" ? false : this.repeatOf(world, key, e);
    const done = this.handleKey(world, { key, keystroke: ks, shift: !!e.shift, held, via: e.via === "command" ? "command" : "map" });
    return e.chord ? !!done : true;
  },

  handleKey(world, e) {
    const s = this.s;
    if (e.key === "escape" || e.keystroke === "escape") {
      if (!e.held) s.escIgnored++;                      // Esc never acts in the dialog view (Spec 04 §5)
      this.noteKey("escape", e.via, "ignored");
      return true;
    }
    const map = keymap(world.settings ? world.settings.keys : null);
    const action = actionOf(map, e.keystroke);
    if (!action) return false;
    if (s.phase === "leaving") return true;
    if ((action === "dialog_send" || action === "dialog_newline") && e.via === "view") this.lastEnter = Date.now();
    // A key repeat never sends, answers, opens or toggles anything (Spec 02 §10: is_held ignored); it only pages and
    // moves the selection. Consumed, so that the text field does not take it either.
    if (e.held && HELD_OK.indexOf(action) < 0) {
      s.heldIgnored = (s.heldIgnored || 0) + 1;
      this.noteKey(e.keystroke, e.via, "held");
      return true;
    }
    this.noteKey(e.keystroke, e.via, action);
    const list = this.listMode(world);
    if (action === "dialog_help") s.help = !s.help;
    else if (action === "dialog_page_up") this.page(world, -1);
    else if (action === "dialog_page_down") this.page(world, +1);
    else if (action === "dialog_terminal") this.openTerminal(world, e);
    else if (action === "dialog_menu") this.toggleMenu(world);
    else if (action === "dialog_up" || action === "dialog_down") {
      if (list) this.moveSel(world, action === "dialog_up" ? -1 : 1);
      else if (action === "dialog_up" && s.lines.length && !this.inp.value()) this.setField(s.lines.pop());
    } else if (action === "dialog_send") {
      if (list) this.choose(world, e);
      else this.send(world);
    } else if (action === "dialog_newline") {
      if (!list) this.newLine();
    }
    return true;
  },

  /** The Input's own submit (Enter in the field): the Enter was already handled as a key on the view's element;
   *  only without that (no key event within 300 ms) it sends here. */
  onSubmit(e, cx) {
    const world = this.ctx.world;
    if (!this.s || Date.now() - this.lastEnter < 300) return;
    if (e && e.is_held) return;                         // a repeat never acts (handleKey above)
    this.noteKey(e && e.shift ? "shift-enter" : "enter", "submit", "submit");
    if (e && e.shift) this.newLine();
    else if (this.listMode(world)) this.choose(world, { key: "enter", via: "submit" });
    else this.send(world);
    world.dirty = true;
    this.ctx.settle(cx);
  },

  newLine() {
    const s = this.s;
    s.lines.push(this.inp.value());
    this.setField("");
  },

  /** debug:dialog:type:<text>: the field's content as if typed ("\n" = Shift+Enter). */
  typeText(text) {
    if (!this.s) throw new Error("dialog not open");
    const parts = String(text).split("\n");
    this.s.lines = this.s.lines.concat(parts.slice(0, -1));
    this.setField(this.inp.value() + parts[parts.length - 1]);
  },

  clearText() {
    if (!this.s) return;
    this.s.lines = [];
    this.setField("");
  },

  // ---- the box: options, menu, confirm ------------------------------------------------------------------------
  /** The list the box shows: { kind: "confirm" | "menu" | "options", items } or null (text field). */
  list(world) {
    const s = this.s;
    if (!s) return null;
    const { fig, agent, sit } = this.situationOf(world);
    if (s.confirm) return { kind: "confirm", items: ["yes", "no"] };
    if (s.menu) {
      const leader = !!(fig && world.theme && fig.charId === world.theme.leader);
      const following = !!(fig && world.escort && world.escort.following(fig.id));
      return { kind: "menu", items: menuItems(agent, { leader, following }) };
    }
    const items = boxOptions(sit);
    return items.length ? { kind: "options", items, sit } : null;
  },

  listMode(world) {
    return !!this.list(world);
  },

  selOf(world) {
    const s = this.s;
    const l = this.list(world);
    if (!l) return 0;
    const key = `${l.kind}:${l.items.join(",")}`;
    if (key !== s.optsKey) {
      s.optsKey = key;
      s.optsAt = Date.now();                          // ARM_MS: no Enter on options the user cannot have read yet
      s.sel = l.kind === "confirm" ? 1 : 0;           // a question that asks first starts on "No"
    }
    return Math.max(0, Math.min(l.items.length - 1, s.sel));
  },

  moveSel(world, d) {
    const l = this.list(world);
    if (!l || !l.items.length) return;
    const cur = this.selOf(world);
    this.s.sel = (cur + d + l.items.length) % l.items.length;
  },

  toggleMenu(world) {
    const s = this.s;
    if (s.confirm) {
      s.confirm = null;
      return;
    }
    s.menu = !s.menu;
  },

  /** Whether Enter may choose one of the agent's options now (not the menu's or a confirm's): -> null or why not. */
  chooseBlock(world, l) {
    const s = this.s;
    if (!l || l.kind !== "options") return null;
    this.selOf(world);
    if (s.answer) return "pending";                   // an answer is on its way: never a second key (Spec 03 §7)
    if (Date.now() - (s.optsAt || 0) < ARM_MS) return "unarmed";
    if (composeText(s.lines, this.inp ? this.inp.value() : "")) return "typed";   // that Enter meant the text
    return null;
  },

  choose(world, e) {
    const s = this.s;
    const l = this.list(world);
    if (!l || !l.items.length) return;
    const why = this.chooseBlock(world, l);
    if (why) {
      s.chooseBlocked = { t: Date.now(), why };
      if (why === "typed") s.error = { t: Date.now(), text: this.ctx.strings.dialog.choiceTyped };
      return;
    }
    const item = l.items[this.selOf(world)];
    const { fig, agent } = this.situationOf(world);
    if (l.kind === "confirm") {
      const c = s.confirm;
      s.confirm = null;
      s.menu = false;
      if (item !== "yes" || !agent) return;
      const run = c.action === "interrupt" ? world.actions.interrupt(agent) : world.actions.endAgent(agent);
      this.track(world, run);
      return;
    }
    if (l.kind === "menu") {
      if (dialogMenu(this, world, item, fig, agent, e)) return;     // C1: order, commands, talk, follow (ui/dispatch.js)
      if (item === "terminal") {
        s.menu = false;
        this.openTerminal(world, e);
      } else if (item === "seen") {
        s.menu = false;
        if (agent) this.track(world, world.actions.markSeen(agent));
      } else if (item === "interrupt" || item === "dismiss") {
        s.confirm = { action: item, name: this.nameOf(world, fig) };
      }
      return;
    }
    if (item === "terminal") {
      this.openTerminal(world, e);
      return;
    }
    if (!agent) return;
    const no = item === "no";
    s.answer = { at: Date.now(), no, address: agent.address };
    s.error = null;
    if (!no) this.say(world, fig);
    this.track(world, world.actions.answerKeys(agent, [no ? "esc" : "enter"]));
  },

  /** The text of a failed action: the mod's own cause in the interface language (actions.js reason, strings
   *  dialog.errors), else the message of hc or the app as it came. */
  errorText(r) {
    const D = this.ctx.strings.dialog;
    const own = r && r.reason && D.errors ? D.errors[r.reason] : null;
    if (r && r.reason === "no_space") return own;       // a whole sentence of its own
    return D.failed(own || (r && r.error) || "?");
  },

  /** Keeps the error of an action for the input panel. */
  track(world, promise) {
    const s = this.s;
    Promise.resolve(promise).then((r) => {
      if (this.s !== s) return;
      if (r && !r.ok) {
        s.error = { t: Date.now(), text: this.errorText(r) };
        world.dirty = true;
      }
    });
  },

  /** The agent's terminal, once the key that asked for it is let go (terminal.js afterRelease: its repeats would
   *  otherwise land in the program); a command opens at once. */
  openTerminal(world, e) {
    const { agent } = this.situationOf(world);
    if (!agent) return;
    this.s.menu = false;
    const s = this.s;
    const go = () => {
      if (this.s !== s || world.overlay) return;
      this.track(world, world.actions.openTerminal(agent, "dialog"));
      world.dirty = true;
    };
    if (world.terminal && world.terminal.afterRelease) world.terminal.afterRelease(e ? e.key : null, e ? e.via : "command", go);
    else go();
  },

  /** The acknowledgement: one of the character's lines.ack in the interface language, at once. */
  say(world, fig) {
    const s = this.s;
    const A = this.ctx.assets;
    const text = A.ack(fig ? fig.charId : s.char, this.acks++) || this.ctx.strings.dialog.greeting;
    s.ack = { text, until: Date.now() + ACK_MS };
    s.talkUntil = Date.now() + ACK_MS;
    s.at = null;
  },

  send(world) {
    const s = this.s;
    const text = composeText(s.lines, this.inp.value());
    if (!text || s.sending) return;                     // never twice while hc still waits (about 3 s)
    const { fig, agent, sit } = this.situationOf(world);
    if (agent && agent.status === "blocked") {
      s.error = { t: Date.now(), text: this.ctx.strings.dialog.blockedSend };
      return;
    }
    s.lines = [];
    this.setField("");
    s.error = null;
    this.say(world, fig);
    s.sending = { since: Date.now(), text };
    const run = agent ? world.actions.send(agent, text) : this.startTask(world, fig, text, sit);
    Promise.resolve(run).then((r) => {
      if (this.s !== s) return;
      s.sending = null;
      if (r && r.ok) {
        s.sent = { at: Date.now(), text, status: agent ? agent.status : null, turn: agent ? agent.turn : null };
      } else {
        s.error = { t: Date.now(), text: this.errorText(r) };
        s.ack = null;
        if (!composeText(s.lines, this.inp.value())) {            // the text back into the box
          const parts = text.split("\n");
          s.lines = parts.slice(0, -1);
          this.setField(parts[parts.length - 1]);
        }
      }
      world.dirty = true;
    });
  },

  /** A resident without agent or the leader: the text is a new task (Spec 03 §9) with the figure's persona. */
  startTask(world, fig, text, sit) {
    const A = this.ctx.assets;
    const sp = this.spaceFor(world);
    const raw = A.manifest.themes && A.manifest.themes[world.themeId] ? A.manifest.themes[world.themeId].characters || {} : {};
    const persona = raw[fig.charId] ? raw[fig.charId].persona || null : null;
    this.s.started = { at: Date.now(), task: taskName(text) };
    return world.actions.startAgent({
      char: fig.charId, name: this.nameOf(world, fig), prompt: text, task: taskName(text), persona,
      space: sp ? sp.id : null, folder: sp ? sp.folder || null : null, leader: sit && sit.kind === "leader",
    });
  },

  /** The space of the current project (the fake source's spaces while it is on), else the focused, else the first. */
  spaceFor(world) {
    const fake = world.herdr ? world.herdr.fake : null;
    let list = [];
    try {
      list = fake ? fake.snapshot(Date.now()).spaces : appSpaces();
    } catch {
      list = [];
    }
    list = Array.isArray(list) ? list : [];
    if (!list.length) return null;
    const byKey = world.projectKey != null ? list.find((sp) => sp && projectKey(sp, world.settings) === world.projectKey) : null;
    if (byKey) return byKey;
    let f = null;
    try {
      f = fake ? null : appFocused();
    } catch {}
    const byFocus = f && f.space != null ? list.find((sp) => sp && stripMachine(sp.id) === stripMachine(f.space)) : null;
    return byFocus || list[0];
  },

  // ---- drawing -----------------------------------------------------------------------------------------------
  /** Sizes of the view in device pixels for this window, background and close-up (cached). Close-up on the right,
   *  the answer panel at the top left, half as wide as the view (N1: the mockup; where it reaches the close-up it
   *  lies in front of it, drawn after it), the input panel at the bottom over the whole width, all off the edges by
   *  `margin` (Spec 04 §5, the user's mockup). Text sizes from the theme in logical pixels (x scale x zoom, independent
   *  of N: W1); line, radius, shadow, floating and the margin in drawing pixels through N (dialogStyle). Everything
   *  that depends on the text (line height, paddings, columns and rows of the pages, the prompt) follows from ts. */
  layout(world, r) {
    const s = this.s;
    const A = this.ctx.assets;
    const u = r.u;
    const N = r.N;
    const W = Math.round(r.viewArt[0] * N), H = Math.round(r.viewArt[1] * N);
    const tile = world.player.tile;              // the tile under the foot point in movement mode free (player.js)
    const bg = A.dialogBackground(world.mapId, tile);
    const cu = A.closeup(s.char);
    const st = dialogStyle(r.theme, r.skin);
    const key = `${W}x${H}|${N}|${u.scale}|${u.zoom}|${world.themeId}|${bg.kind}:${bg.source}:${bg.area}:${world.mapId}|${s.char}|${JSON.stringify(st)}`;
    if (this.layoutCache && this.layoutCache.key === key) return this.layoutCache;
    const px = (v) => Math.round(v * N);               // drawing pixels of the theme -> device pixels (Spec 02 §2)
    const fontScale = u.scale * u.zoom;                // logical pixels of the text sizes -> device pixels (W1)
    const { ts, titleS, hintS } = textSizes(st, N, fontScale);
    const line = st.linePx > 0 ? Math.max(1, px(st.linePx)) : 0;
    const radius = px(st.radiusPx), shadow = px(st.shadowPx), float = px(st.floatPx);
    const lineH = Math.round(ts * 1.6);
    const titleH = Math.round(titleS * 1.5);
    const hintH = Math.round(hintS * 1.7);
    const padX = Math.round(ts * 1.4);
    const padTop = Math.max(Math.round(ts * 0.9), Math.ceil(titleH / 2) + Math.round(ts * 0.3));
    const padBottom = Math.round(ts * 0.4);
    const margin = Math.max(px(4), Math.round(W * 0.03));
    const top = margin + Math.ceil(titleH / 2);        // the title stands half above the panel's top line
    const gap = Math.round(margin / 2);
    const frame = 2 * line + padTop + padBottom + hintH;
    const inputMaxH = frame + (BOX_LIST + 1) * lineH;
    const fit = dialogFit({
      bg: bg.kind === "image" ? bg.pic.size : null, closeup: cu ? cu.size : null, box: [W, H],
      bgFactors: bg.kind === "image" ? bg.pic.factors : null, closeupFactors: cu ? cu.factors : null, top: margin,
    });
    const cuW = fit.closeup ? fit.closeup.w : 0;
    const minW = Math.round(W * 0.36), maxW = Math.round(W * 0.5);
    // the close-up stands at the right margin; a wide one moves right (to the edge, then cut there) to leave the
    // answer panel its least width
    let cuX = W - cuW - margin;
    const need = margin + minW + gap;
    if (cuX < need) cuX = Math.min(need, W - cuW);
    if (cuX < need) cuX = need;
    const ansW = Math.max(1, Math.min(W - 2 * margin, maxW));    // N1: 50 % of the view, in front of the close-up
    const ansMaxH = Math.max(frame + 2 * lineH, H - margin - inputMaxH - gap - top);
    const inner = ansW - 2 * padX - 2 * line;
    const rows = Math.max(2, Math.floor((ansMaxH - frame) / lineH));
    const L = {
      key, W, H, N, fontScale, st, ts, titleS, hintS, line, radius, shadow, float, lineH, titleH, hintH, padX, padTop, padBottom,
      margin, top, gap, frame, inputMaxH, fit, bg, cu, cuX, ansX: margin, ansW, ansMaxH, rows,
      width: Math.max(8, inner / ts), codeCols: Math.max(8, Math.floor(inner / (ts * 0.6))), minEm: 0.6,
      font: st.font, mono: st.font || (appSettings() || {}).font_family || "monospace", colors: st.colors,
      frames: { bubble: A.dialogFrame ? A.dialogFrame("bubble") : null, box: A.dialogFrame ? A.dialogFrame("box") : null },
    };
    this.layoutCache = L;
    return L;
  },

  /** Where the panels stand for what they show now (device pixels, without floating): the answer panel as high as
   *  its rows (`bub.rows`: the longest page of the reply shown, so paging does not change its size), the input panel
   *  as high as its rows. */
  geometry(L, bub, l) {
    const s = this.s;
    const rowsA = Math.max(1, Math.min(L.rows, bub.rows || (bub.lines ? bub.lines.length : 1) || 1));
    const answer = { x: L.ansX, y: L.top, w: L.ansW, h: L.frame + rowsA * L.lineH };
    let rows = 1;                                   // the field
    if (l) rows += l.items.length + (l.kind === "confirm" || l.kind === "menu" ? 1 : 0);
    else rows += Math.min(s.lines.length, BOX_LIST - 1);
    rows = Math.min(rows, BOX_LIST + 1);
    const h = L.frame + rows * L.lineH;
    const input = { x: L.margin, y: L.H - L.margin - h, w: L.W - 2 * L.margin, h };
    return { answer, input };
  },

  /** How far the panels float up now (whole device pixels; 0 with animations off or before the view shows). */
  liftOf(world, L, now) {
    const s = this.s;
    if (!s || !L || !L.float || s.phase === "out" || world.settings.animations === false) return 0;
    return floatLift(now - s.opened, L.st.floatMs, L.float);
  },

  /** One panel: its hard shadow (where the panel stands at rest), the panel lifted by `lift` (the theme's frame,
   *  nine parts, Spec 01 §5, at the view's factor, else fill, line and radius from the style), its title in the top
   *  border and, at its bottom, the foot row. -> [elements] */
  panelEls(which, id, L, rect, lift, r, title, body, foot) {
    const c = L.colors;
    const dp = (n) => r.u.dp(n);
    const out = [];
    if (L.shadow > 0) {
      out.push(div().id(`${id}-shadow`).absolute().left(dp(rect.x + L.shadow)).top(dp(rect.y + L.shadow)).w(dp(rect.w))
        .h(dp(rect.h)).rounded(dp(L.radius)).bg(alpha(c.shadow || "#000000", L.st.shadowAlpha)));
    }
    const y = rect.y - lift;
    let el = div().id(id).absolute().left(dp(rect.x)).top(dp(y)).w(dp(rect.w)).h(dp(rect.h));
    const inner = v_flex().child(body.flex_1()).child(h_flex().h(dp(L.hintH)).items_center().children(foot || []));
    const fr = L.frames[which];
    const ks = fr && fr.files ? Object.keys(fr.files).map(Number).filter((k) => k > 0).sort((a, b) => a - b) : [];
    const f = ks.length ? (ks.filter((k) => k <= L.fit.k).pop() || ks[0]) : null;
    const pieces = f ? nineSlice({ size: fr.size, border: fr.border, k: f, w: rect.w, h: rect.h }) : null;
    if (pieces) {
      const file = fr.files[String(f)];
      el = el.children(pieces.map((q) => div().absolute().left(dp(q.x)).top(dp(q.y)).w(dp(q.w)).h(dp(q.h)).overflow_hidden()
        .child(image(file).absolute().left(dp(q.ox)).top(dp(q.oy)).w(dp(q.sw)).h(dp(q.sh)))));
      const [bl, bt, br, bb] = fr.border.map((v) => v * f);
      el = el.child(inner.absolute().left(dp(bl)).top(dp(bt)).right(dp(br)).bottom(dp(bb)).px(dp(L.padX)).pt(dp(L.padTop))
        .pb(dp(L.padBottom)));
    } else {
      el = el.bg(alpha(c.panel, L.st.fillAlpha)).rounded(dp(L.radius)).overflow_hidden();
      if (L.line > 0) el = el.border(dp(L.line)).border_color(c.panel_border);
      el = el.child(inner.size_full().px(dp(L.padX)).pt(dp(L.padTop)).pb(dp(L.padBottom)));
    }
    out.push(el);
    if (title) {
      // the title in the top border, like a terminal panel: ╭─ Name ─────╮ (an opaque plate cuts the line)
      let t = div().id(`${id}-title`).absolute().left(dp(rect.x + Math.round(L.ts * 0.8)))
        .top(dp(y + Math.floor(L.line / 2) - Math.round(L.titleH / 2))).h(dp(L.titleH)).px(dp(Math.round(L.titleS * 0.5)))
        .flex().items_center().whitespace_nowrap().bg(c.panel).text_color(c.text).text_size(dp(L.titleS)).font_weight(700);
      if (L.font) t = t.font_family(L.font);
      out.push(t.child(String(title)));
    }
    return out;
  },

  slotOf(world, sit, now) {
    const s = this.s;
    if (s.talkUntil > now || (s.ack && s.ack.until > now)) return "dialog.talk";
    if (sit.kind === "working") return "dialog.think";
    return "dialog.idle";
  },

  closeupFrame(world, sit, L, now) {
    const s = this.s;
    const A = this.ctx.assets;
    const cu = L.cu;
    if (!cu || !L.fit.closeup) return null;
    const want = this.slotOf(world, sit, now);
    const slot = A.closeupSlot(s.char, want) || Object.keys(cu.anims)[0];
    const anim = cu.anims[slot];
    if (!anim) return null;
    if (s.slot !== slot) {
      s.slot = slot;
      s.slotSince = now;
    }
    const animOn = world.settings.animations !== false;
    const frame = animOn ? frameAt(anim, now - (s.slotSince || now)) : 0;
    const k = L.fit.closeup.k;                     // the view's k, unless the build has no file for it (dialogFit)
    const file = anim.files[String(k)] || null;
    return { slot, want, frame, k, file, frames: anim.frames || 1, animates: animOn && (anim.frames || 1) > 1 };
  },

  /** For main.js: the close-up frame and the panels' floating as a key (the animation timer redraws when it
   *  changes; floating by whole device pixels changes it 2·float times per period). */
  animKey(world, now) {
    if (!this.s || !this.layoutCache || this.s.phase === "out") return { key: "", any: false };
    const L = this.layoutCache;
    const { sit } = this.situationOf(world);
    const f = this.closeupFrame(world, sit, L, now);
    const floats = !!(L.float && world.settings.animations !== false);
    return { key: `${f ? `${f.slot}.${f.frame}` : ""}|${floats ? this.liftOf(world, L, now) : 0}`, any: !!(f && f.animates) || floats };
  },

  render(world, r) {
    const s = this.s;
    if (!s) return null;
    const now = r.now;
    const dp = (n) => r.u.dp(n);
    const L = this.layout(world, r);
    const c = L.colors;
    const D = r.strings.dialog;
    this.ensureBook(L);
    const { fig, agent, sit } = this.situationOf(world);
    const text = (t, o = {}) => {
      let el = div().h(dp(L.lineH)).flex().items_center().whitespace_nowrap().overflow_hidden()
        .text_color(o.color || c.text).text_size(dp(o.size || L.ts));
      const f = o.code ? L.mono : L.font;
      if (f) el = el.font_family(f);
      if (o.code) el = el.bg(alpha(c.panel_border, 0.1));
      if (o.bold) el = el.font_weight(700);
      return el.child(String(t == null || t === "" ? " " : t));
    };
    const small = (t, color) => {
      let el = div().whitespace_nowrap().overflow_hidden().text_color(color).text_size(dp(L.hintS));
      if (L.font) el = el.font_family(L.font);
      return el.child(String(t == null ? "" : t));
    };
    // Only background, close-up and the two panels (Spec 04 §5, the user's mockup): no heading, no name, state or
    // task line outside the panels, no key bar but the input panel's hint.
    let root = div().id("dialog-view").absolute().left(0).top(0).size_full().overflow_hidden().bg(c.backdrop || "#000000")
      .opacity(s.phase === "out" ? 0 : 1)
      .on_key_down((e, cx) => {
        if (this.ownKey(e, cx)) cx.stop_propagation();
      })
      .on_key_up((e) => {
        if (world.terminal && world.terminal.keyUp) world.terminal.keyUp(String(e.key || "").toLowerCase());
      })
      .on_scroll_wheel((e, cx) => this.wheel(world, e, cx));
    // background
    const bgf = L.fit.bg && L.bg.kind === "image" ? L.bg.pic.files[String(L.fit.k)] : null;
    if (bgf) {
      root = root.child(image(bgf).absolute().left(dp(L.fit.bg.x)).top(dp(L.fit.bg.y)).w(dp(L.fit.bg.w)).h(dp(L.fit.bg.h)));
    } else if (L.bg.kind === "color") {
      root = root.bg(L.bg.color);
    }
    // close-up on the right: a clip window of one frame, the strip moved left by the frame
    const cf = this.closeupFrame(world, sit, L, now);
    if (cf && cf.file) {
      const fw = L.fit.closeup.w, fh = L.fit.closeup.h;
      root = root.child(div().id("dialog-closeup").absolute().left(dp(L.cuX)).top(dp(L.fit.closeup.y)).w(dp(fw))
        .h(dp(L.fit.closeup.clip_h)).overflow_hidden()
        .child(image(cf.file).absolute().left(dp(-cf.frame * fw)).top(0).w(dp(fw * cf.frames)).h(dp(fh))));
    }
    const bub = this.bubble(world, sit, agent, fig, L, now);
    const l = this.list(world);
    const G = this.geometry(L, bub, l);
    const lift = this.liftOf(world, L, now);
    // answer panel: the name in its top border, the lines, "▼ more" at its bottom right while a page follows
    const body = v_flex().id("dialog-answer-text").overflow_hidden()
      .children(bub.lines.map((x) => text(x.text, { code: x.code, color: x.color })));
    const foot = [div().flex_1()];
    if (bub.more) foot.push(small(D.more, c.dim));
    root = root.children(this.panelEls("bubble", "dialog-answer", L, G.answer, lift, r, bub.head, body, foot));
    // input panel: "Reply" in its top border, options or committed lines, the prompt and the field; at its bottom
    // the state of the last action and the hint
    const st = bub.status;
    const ifoot = [small(st ? st.text : "", st ? c[st.color] || c.dim : c.dim), div().flex_1(), small(this.hintText(world, l), c.dim)];
    root = root.children(this.panelEls("box", "dialog-input", L, G.input, lift, r, D.replyTitle,
      this.inputBody(world, sit, L, l, r, text), ifoot));
    this.lastBubble = bub;
    return root;
  },

  /** The hint at the bottom right of the input panel: "Enter send · Ctrl+Q back" (the keys as mapped), with options
   *  "↑↓ choose · Enter confirm · Ctrl+Q back". Never Esc. */
  hintText(world, l) {
    const D = this.ctx.strings.dialog;
    const map = keymap(world.settings ? world.settings.keys : null);
    const k = (a) => (map[a] && map[a][0] ? this.keyLabel(map[a][0]) : "");
    const back = this.keyLabel(this.leaveKey(world));
    if (l) return D.hintChoose(`${k("dialog_up")}${k("dialog_down")}`, k("dialog_send"), back);
    return D.hint(k("dialog_send"), back);
  },

  wheel(world, e, cx) {
    const s = this.s;
    if (!s) return;
    const dy = e.delta_lines ? e.delta_lines.y : e.delta ? e.delta.y / 40 : 0;
    s.wheel += dy;
    let moved = false;
    while (s.wheel >= 1) {
      s.wheel -= 1;
      this.page(world, -1);
      moved = true;
    }
    while (s.wheel <= -1) {
      s.wheel += 1;
      this.page(world, +1);
      moved = true;
    }
    if (moved) {
      world.dirty = true;
      this.ctx.settle(cx);
    }
  },

  /** What the answer panel shows: { mode, head (its title: the name, "You" for the user's own inputs, the help's
   *  title), role, lines: [{ text, code, color }], rows (rows its height is made for: the longest page of the reply
   *  shown), more (a page follows), foot (page and entry, for the dump only), page, pages, entry, status: { text,
   *  color } of the last action or null (drawn in the input panel) }. */
  bubble(world, sit, agent, fig, L, now) {
    const s = this.s;
    const D = this.ctx.strings.dialog;
    const b = this.bubbleContent(world, sit, agent, fig, L, now);
    if (b.lines.length > L.rows) b.lines = b.lines.slice(0, L.rows);      // one page at most: the panel stays above the input
    const e = b.mode === "page" && s.book ? s.book[b.entry] : null;
    b.rows = e ? Math.max(1, ...e.pages.map((p) => p.length)) : b.lines.length;
    b.more = b.mode === "page" ? b.page < b.pages - 1 || b.entry < b.entries - 1 : false;
    b.status = s.error ? { text: s.error.text, color: "warn" } : s.sending ? { text: D.sending, color: "dim" }
      : s.sent ? { text: D.sent, color: "ok" } : null;
    return b;
  },

  bubbleContent(world, sit, agent, fig, L, now) {
    const s = this.s;
    const S = this.ctx.strings, D = S.dialog;
    const A = this.ctx.assets;
    const name = this.nameOf(world, fig);
    const wrap = (t, code) => bookOf([{ role: "agent", text: t }], L)[0].pages[0].map((x) => ({ text: x.text, code: code || x.code }));
    if (s.help) {
      const map = keymap(world.settings ? world.settings.keys : null);
      const k = (a) => (map[a] || []).map((x) => this.keyLabel(x)).join(" / ");
      // a pair of actions (back and on): "↑ ↓ / Ctrl+W Ctrl+S", their n-th keys together
      const pair = (a, b) => {
        const l1 = map[a] || [], l2 = map[b] || [];
        const out = [];
        for (let i = 0; i < Math.max(l1.length, l2.length); i++) {
          out.push([l1[i], l2[i]].filter(Boolean).map((x) => this.keyLabel(x)).join(" "));
        }
        return out.join(" / ");
      };
      const rows = [
        [D.keys.send, k("dialog_send")], [D.keys.newline, k("dialog_newline")],
        [D.keys.page, pair("dialog_page_up", "dialog_page_down")],
        [D.keys.choose, `${pair("dialog_up", "dialog_down")} · ${k("dialog_send")}`],
        [D.keys.terminal, k("dialog_terminal")], [D.keys.menu, k("dialog_menu")], [D.keys.help, k("dialog_help")],
        [D.keys.leave, this.keyLabel(this.leaveKey(world))],
      ];
      return { mode: "help", head: D.helpTitle, lines: [{ text: D.helpTitle }].concat(rows.map(([a, b]) => ({ text: `${b}  ${a}` }))), foot: "" };
    }
    if (s.ack && s.ack.until > now) return { mode: "ack", head: name, lines: wrap(s.ack.text), foot: "" };
    const pos = this.position(sit);
    if (pos && s.book && s.book[pos.entry]) {
      const e = s.book[pos.entry];
      const pg = e.pages[Math.min(pos.page, e.pages.length - 1)] || [];
      const head = e.role === "user" ? D.you : name;
      return {
        mode: "page", head, lines: pg.map((x) => ({ text: x.text, code: x.code })), page: pos.page, pages: e.pages.length,
        entry: pos.entry, entries: s.book.length, role: e.role,
        foot: `${D.page(pos.page + 1, e.pages.length)} · ${pos.entry + 1}/${s.book.length}`,
      };
    }
    const foot = "";
    if (sit.kind === "working") {
      const word = agent.activity ? A.activityWord(agent.activity) : null;
      const lines = [{ text: word ? D.working(word) : D.workingPlain }];
      if (agent.msg) lines.push(...wrap(String(agent.msg)));
      return { mode: "activity", head: name, lines, foot };
    }
    if (["permission", "plan", "question", "auth", "blocked"].indexOf(sit.kind) >= 0) {
      const title = sit.kind === "auth" ? D.authTitle : (sit.prompt && S.noticeTitles[sit.prompt]) || D.blockedTitle;
      const lines = [{ text: title }];
      if (sit.kind === "question") {
        if (sit.question) lines.push(...wrap(sit.question));
        if (sit.choices.length) {
          lines.push({ text: D.questionChoices });
          sit.choices.forEach((x, i) => lines.push({ text: `  ${i + 1}. ${x}` }));
        }
      } else if (sit.detail) {
        lines.push(...wrap(sit.detail, sit.prompt === "bash"));
      }
      if (!sit.quick) lines.push({ text: D.answerInTerminal });
      return { mode: "prompt", head: name, lines: lines.slice(0, L.rows), foot };
    }
    if (sit.kind === "starting") return { mode: "starting", head: name, lines: wrap(D.starting(name)), foot };
    if (sit.kind === "resident" || sit.kind === "leader") {
      const g = A.lines(fig.charId).greeting || D.greeting;
      return { mode: "greeting", head: name, lines: wrap(g).concat([{ text: "" }], wrap(D.taskHint)), foot: "" };
    }
    if (sit.kind === "error") {
      const lines = [{ text: D.errorTitle }].concat(sit.detail ? wrap(sit.detail) : []);
      return { mode: "error", head: name, lines, foot };
    }
    const last = agent && agent.last ? agent.last : null;
    return { mode: "empty", head: name, lines: wrap(last || D.noReply), foot };
  },

  keyLabel(k) {
    const S = this.ctx.strings;
    const n = S.dialog.keyNames && S.dialog.keyNames[k];
    return n || keystrokeLabel(k, S.settings && S.settings.mods, (x) => keyName(x, S));
  },

  /** The leave key: the first chord of clankshire.close-terminal as the settings saved it (M1; default Ctrl+Q); none
   *  left: the fixed Ctrl+Shift+W (pure/keys.js GUARD, always in keys.json). */
  leaveKey(world) {
    const c = world && world.chords && world.chords.close_terminal;
    if (!Array.isArray(c)) return "ctrl-q";
    return c[0] || GUARD[0];
  },

  /** The input panel's content (Spec 04 §5): above the field the options (the selected one marked ❯ in the accent
   *  colour), the menu (with its title) or the question of a confirm, else the committed lines (Shift+Enter); then the
   *  prompt ❯ (accent colour; dim while a list has the Enter) and the text field. */
  inputBody(world, sit, L, l, r, text) {
    const s = this.s;
    const D = r.strings.dialog, c = L.colors;
    const dp = (n) => r.u.dp(n);
    const promptW = Math.round(L.ts * 1.2);           // two cells of the monospaced font: "❯ "
    const cell = (t, o) => text(t, o).w(dp(promptW));
    const rows = [];
    if (l) {
      const sel = this.selOf(world);
      const label = (it) => {
        if (l.kind === "confirm") return D.options[it];
        if (l.kind === "menu") return D.menu[it];
        if (it === "terminal") {
          const tk = (keymap(world.settings ? world.settings.keys : null).dialog_terminal || [])[0];
          const lbl = tk ? this.keyLabel(tk) : "";
          return sit.kind === "starting" ? D.options.open(lbl) : D.options.terminal(lbl);
        }
        return D.options[it];
      };
      if (l.kind === "confirm") rows.push(text(s.confirm.action === "interrupt" ? D.confirm.interrupt(s.confirm.name) : D.confirm.dismiss(s.confirm.name)));
      if (l.kind === "menu") rows.push(text(l.items.length ? D.menuTitle : D.menuEmpty, { color: c.dim }));
      l.items.forEach((it, i) => {
        const on = i === sel;
        rows.push(h_flex().h(dp(L.lineH)).items_center().bg(on ? alpha(c.accent, 0.18) : alpha(c.panel, 0))
          .child(cell(on ? "❯" : " ", { color: c.accent, bold: true }))
          .child(text(label(it), { color: on ? c.text : c.dim })));
      });
    } else {
      for (const t of s.lines.slice(-(BOX_LIST - 1))) rows.push(h_flex().h(dp(L.lineH)).child(div().w(dp(promptW))).child(text(t)));
    }
    let field = Input.new(this.inp).flex_1().h(dp(L.lineH)).text_color(l ? c.dim : c.text).text_size(dp(L.ts));
    if (L.font) field = field.font_family(L.font);
    const prompt = cell("❯", { color: l ? c.dim : c.accent, bold: true });
    let row = h_flex().id("dialog-field").relative().h(dp(L.lineH)).items_center().child(prompt).child(field)
      .on_mouse_down("left", () => {
        if (this.s) this.s.caretEnd = false;             // a click may put the cursor anywhere
      });
    const caret = this.caretOf(L);
    if (caret.shown) {
      row = row.child(div().id("dialog-caret").absolute().left(dp(promptW + caret.x)).top(dp(Math.round((L.lineH - caret.h) / 2)))
        .w(dp(caret.w)).h(dp(caret.h)).bg(c.text));
    }
    return v_flex().justify_end().children(rows.slice(-BOX_LIST)).child(row);
  },

  /** The block cursor (Spec 04 §5: a white block): one cell of the monospaced font after the text, while the field
   *  has the keyboard and its own cursor stands at the end (the app's text field draws only a thin caret and does
   *  not tell where it is: moved left, by Home or a click, the block waits for End or the next text set). Hidden
   *  when the text would scroll. -> { shown, x, w, h, cells } in device pixels from the field's left edge. */
  caretOf(L) {
    const s = this.s;
    const v = this.inp ? this.inp.value() : "";
    let cells = 0;
    for (const ch of String(v)) {
      const cp = ch.codePointAt(0);
      if (cp >= 0x300 && cp < 0x370) continue;          // combining marks take no cell
      cells += cp > 0x2e80 ? 2 : 1;                     // CJK and emoji: two cells
    }
    const cw = L.ts * 0.6;
    const promptW = Math.round(L.ts * 1.2);
    const fieldW = L.W - 2 * L.margin - 2 * L.line - 2 * L.padX - promptW;
    const x = cells * cw, w = Math.max(1, Math.round(cw)), h = Math.round(L.ts * 1.25);
    const focused = !!(this.field && this.field.is_focused());
    return { shown: !!(s && s.caretEnd && focused && x + w <= fieldW), x, w, h, cells, at_end: !!(s && s.caretEnd), focused };
  },

  dump(world) {
    const s = this.s;
    if (!s) return { kind: "dialog", open: false, last_closed: this.lastClosed || null };
    const { fig, agent, sit } = this.situationOf(world);
    const L = this.layoutCache;
    const l = this.list(world);
    const now = Date.now();
    // the answer of the state now (the next frame draws the same); before the first frame the last drawn one
    if (L) this.ensureBook(L);
    const b = (L ? this.bubble(world, sit, agent, fig, L, now) : this.lastBubble) || {};
    const G = L && b.lines ? this.geometry(L, b, l) : null;
    const cf = L ? this.closeupFrame(world, sit, L, now) : null;
    const D = this.ctx.strings.dialog;
    const why = l && l.kind === "options" ? this.chooseBlock(world, l) : null;
    const rect = (q) => [q.x, q.y, q.w, q.h];
    return {
      kind: "dialog", open: true, figure: s.fig, char: s.char, agent: agent ? agent.address : null,
      situation: sit.kind, prompt: sit.prompt, quick: sit.quick, phase: s.phase, fade: world.dialogFade || null,
      bubble: { mode: b.mode || null, head: b.head || null, lines: (b.lines || []).map((x) => x.text), code: (b.lines || []).map((x) => !!x.code),
        page: b.page ?? null, pages: b.pages ?? null, entry: b.entry ?? null, entries: b.entries ?? null, role: b.role || null, foot: b.foot || null,
        rows: b.rows ?? null, more: !!b.more, status: b.status ? b.status.text : null },
      at: s.at, history: { source: s.histSource, length: s.entries.length, session: s.session, path: s.histPath, bad: s.histBad },
      book: s.book ? s.book.map((e) => ({ role: e.role, pages: e.pages.length })) : null,
      box: { mode: l ? l.kind : "text", text: this.inp ? this.inp.value() : null, lines: s.lines.slice(),
        compose: composeText(s.lines, this.inp ? this.inp.value() : ""), options: l ? l.items : [], sel: l ? this.selOf(world) : null,
        menu: s.menu, confirm: s.confirm ? s.confirm.action : null, help: s.help,
        armed: l && l.kind === "options" ? why !== "unarmed" : null, blocked: why,
        last_blocked: s.chooseBlocked ? s.chooseBlocked.why : null },
      input_focused: this.field ? this.field.is_focused() : null,
      caret: L ? (({ shown, x, w, h, cells, at_end }) => ({ shown, x, w, h, cells, at_end }))(this.caretOf(L)) : null,
      ack: s.ack ? s.ack.text : null, acks: this.acks, sending: !!s.sending, sent: s.sent ? s.sent.text : null,
      error: s.error ? s.error.text : null, answer: s.answer ? (s.answer.no ? "no" : "yes") : null, started: s.started,
      esc_ignored: s.escIgnored, held_ignored: s.heldIgnored || 0, keys: this.keyLog.slice(-12),
      background: L ? { kind: L.bg.kind, source: L.bg.source, area: L.bg.area || null, from: L.bg.from || null,
        size: L.bg.kind === "image" ? L.bg.pic.size : null, rect: L.fit.bg, color: L.bg.color || null,
        file: L.bg.kind === "image" ? L.bg.pic.files[String(L.fit.k)] || null : null } : null,
      closeup: L && L.cu ? { source: L.cu.source, size: L.cu.size, slot: cf ? cf.slot : null, want: cf ? cf.want : null,
        frame: cf ? cf.frame : null, file: cf ? cf.file : null, x: L.cuX, rect: L.fit.closeup,
        k: L.fit.closeup ? L.fit.closeup.k : null, baked: L.fit.closeup ? L.fit.closeup.baked : null } : null,
      k: L ? L.fit.k : null, k_by: L ? L.fit.by : null, k_mismatch: L ? !!L.fit.mismatch : null,
      layout: G ? { view: [L.W, L.H], N: L.N, font_scale: L.fontScale, ts: L.ts, title_size: L.titleS, hint_size: L.hintS, line: L.lineH,
        pad: [L.padX, L.padTop, L.padBottom], border: L.line, radius: L.radius, margin: L.margin, top: L.top,
        title_h: L.titleH, hint_h: L.hintH, shadow: L.shadow, shadow_alpha: L.st.shadowAlpha, fill_alpha: L.st.fillAlpha,
        float: L.float, float_ms: L.st.floatMs, lift: this.liftOf(world, L, now),
        answer: rect(G.answer), input: rect(G.input), front: ["closeup", "answer", "input"], answer_max_h: L.ansMaxH, input_max_h: L.inputMaxH,
        titles: { answer: b.head || null, input: D.replyTitle }, hint: this.hintText(world, l), more: !!b.more,
        cols: L.width, code_cols: L.codeCols, rows: L.rows, font: L.font, mono: L.mono,
        colors: { panel: L.colors.panel, panel_border: L.colors.panel_border, text: L.colors.text, dim: L.colors.dim,
          accent: L.colors.accent, shadow: L.colors.shadow || "#000000" },
        frames: { bubble: !!L.frames.bubble, box: !!L.frames.box } } : null,
      history_info: this.hist.info(),
    };
  },
};

function lastIndex(entries, role) {
  for (let i = (entries || []).length - 1; i >= 0; i--) if (entries[i].role === role) return i;
  return -1;
}

export default panel;

/** The system of the dialog view (registry.js): E on a figure opens it, agent.gone closes it, the logic tick reads
 *  the history; debug:dialog:type:<text> (URL-encoded, "\n" = Shift+Enter) and debug:dialog:clear for the tests. */
export const dialogSystem = {
  id: "dialog",
  init(ctx) {
    this.ctx = ctx;
  },
  onEvent(evt, world) {
    const d = world.dialogPanel;
    if (!d) return;
    if (evt.type === "player.interact") {
      // Agents and residents (Spec 04 §5); the walking dummies of debug:spawn (test figures) are neither: E on them
      // stays the bare event (tests of package A4 rely on it).
      const t = evt.data && evt.data.target;
      const fig = t && t.kind === "figure" ? world.figures.get(String(t.id)) : null;
      if (fig && !fig.test && !world.panel) this.ctx.openPanel("dialog", t.id);
    } else if (evt.type === "agent.gone") {
      d.agentGone(world, evt.data);
    }
  },
  tick(world, now) {
    const d = world.dialogPanel;
    if (d && world.panel && world.panel.id === "dialog") d.tick(world, now);
  },
  commands: {
    "debug:dialog"(arg, world) {
      const d = world.dialogPanel;
      const i = String(arg).indexOf(":");
      const verb = i < 0 ? arg : arg.slice(0, i);
      const rest = i < 0 ? "" : decodeURIComponent(arg.slice(i + 1));
      if (verb === "type") d.typeText(rest);
      else if (verb === "clear") d.clearText();
      else if (verb === "leave") d.leave(world, "command");
      else throw new Error(`debug:dialog needs type:<text>, clear or leave: ${arg}`);
      world.dirty = true;
    },
  },
};
