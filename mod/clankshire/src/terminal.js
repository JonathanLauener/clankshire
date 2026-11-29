// terminal.js - the real terminal over the map (Spec 03 §8, Spec 04 §6, Spec 02 §10; package B3). Technique of
// spike/s2/mods/focuslab/ (plan/facts/S2.md "Festlegungen" 4 and 5), taken over:
//   - a "dialog" overlay (it hands its terminal the keyboard by itself; Esc goes to the program) with two blocks: the
//     34 px bar (this mod again, role "termbar", ui/termbar.js) and the terminal. world.overlay = { id, terminal,
//     kind: "dialog", type: "agent" | "shell", from: "dialog" | "world", agent, char, name, task, opened, reopened }.
//   - while it is open: world.mode "terminal" (the animation timer stops, main.js animAllowed), held keys emptied.
//   - it closes with Ctrl+Q (and ctrl-shift-w/x: keys.json layout:clankshire -> clankshire.close-terminal), the bar's ✕, a
//     click beside it, overlay.close, the emergency chord (clankshire.focus, input.js) and closeOverlay. Every way runs
//     the bar's close(), which reports clankshire.closed:<id> while the map is shown; input.js overlayGone then takes the
//     keyboard back onto the focus target: the dialog view's text field when the terminal was opened from there
//     (its panel stays open underneath; sync() puts world.mode back to "dialog"), else the map.
//   - an agent that ends while its terminal is open (rule "beendet", Spec 03 §2: event agent.gone) closes it; a
//     terminal from tab.new goes on as a shell in its tab (no hc kill). The world says "<Name> is gone" (app toast).
//   - the map's close() closes its dialog (a layout switch does not); a new map sends "hello" 150 ms after init and
//     closes every dialog whose bar answers termbar:<id>:<terminal> with an id that is not its own (hot reload).
//   - path "terminal" (every 200 ms, only kind dialog, window active, dialog older than 400 ms): when focused() does
//     not name the dialog's terminal with pane null and `herdr-app status` lists no overlay but "layout" (toasts
//     aside), the palette, the settings, the help or a click on the bar took the keyboard: the dialog opens again.
//   - C (Spec 04 §6): a shell in the project folder as the tab "My tent" ("Eigenes Zelt"), made once per project and
//     used again (found by its tab name in either language), shown in the same way.
//   - T (Spec 04 §1): the terminal of the nearest figure with an agent.
//   - A real key opens the terminal only once it is let go (afterRelease): the dialog takes the keyboard at once, and
//     the app's key repeat of a key still held would type into the program (T, Ctrl+T: Claude's task list, Enter:
//     an answer). The app repeats a held key as pairs of key-up and key-down (checked in the app: up and the next
//     down 0 to 1 ms apart, every 25 ms; is_held stays false), so a key counts as let go when its last event is an
//     up at least RELEASE_GAP_MS old, and a key-down within REPEAT_GAP_MS after an up of the same key is a repeat
//     (isRepeat, also for the dialog view). The events come from the dialog view (keyDown, keyUp) and from input.js's
//     key log (presses); a key not let go within RELEASE_MAX_MS opens nothing. A command opens at once.
//
//   createTerminal(view) -> terminal          (main.js; world.terminal = terminal for the systems and actions.js)
//     init(cx)                 hello 150 ms after init, the timer of the path "terminal"
//     openAgent(agent, from)   -> { ok, error }  the agent's terminal over the map
//     openShell()              -> Promise<{ ok, error }>  C: own shell of the current project
//     open(spec)               opens (or opens again) a dialog: spec = { terminal, type, from, agent, char, name, task }
//     close(why)               closes our dialog (its bar then reports closed:<id>)
//     afterRelease(key, via, fn) runs fn once the real key `key` is let go (a command: at once)
//     keyDown(key) / keyUp(key) real key events the dialog view saw (on_key_down, on_key_up)
//     isRepeat(key, now)       a key-down now is the app's repeat of a held key (an up of it just before)
//     command(verb, rest, cx)  close-terminal (terminal open: close it; else the dialog view: leave it), termbar:<id>:
//                              <terminal>, hello -> true when handled
//     agentGone(address, name) the agent of the open terminal ended: close, notice
//     sync()                   world.mode follows world.overlay and world.panel (main.js settle)
//     close()                  the map's close()
//     dump()                   { opened, closed, reopened, orphans, shells, notice, log }
import { run, exec, openOverlay, closeOverlay, focused as appFocused, window as appWindow, spaces as appSpaces,
  terminals as appTerminals } from "herdr";
import { projectKey, stripMachine } from "./pure/ids.js";
import { LANGS, getLang } from "./strings.js";
import { posOf } from "./state.js";

export const PATH_MS = 200;
export const PATH_MIN_AGE_MS = 400;
export const HELLO_MS = 150;
export const BAR_PX = 34;
export const SHELL_NEW_MS = 5000;
export const RELEASE_POLL_MS = 25;
export const RELEASE_GAP_MS = 50;        // an up this old with no down after it: the key is let go
export const REPEAT_GAP_MS = 30;         // a down this soon after an up of the same key: the app's key repeat
export const RELEASE_MAX_MS = 3000;
const KEEP_LOG = 40;
const TOASTS = ["toast"];

export function createTerminal(view) {
  return {
    opened: 0,
    closed: 0,
    reopened: 0,
    orphans: 0,
    checking: false,
    shells: {},           // project key -> { terminal, made } of its own shell (this run)
    notice: null,
    log: [],
    pending: null,        // { key, t } of a terminal waiting for its key to be let go
    keyEvents: [],        // [{ t, key, kind: "down" | "up" }] real key events the dialog view saw

    get world() {
      return view.world;
    },

    note(type, data) {
      this.log.push(Object.assign({ t: Date.now(), type }, data || {}));
      if (this.log.length > KEEP_LOG) this.log.splice(0, this.log.length - KEEP_LOG);
    },

    init(cx) {
      cx.timer.after(HELLO_MS, () => {
        try {
          run("clankshire.hello");
        } catch {}
      });
      this.pathTask = cx.timer.every(PATH_MS, (cx) => this.checkPath(cx));
    },

    // ---- the key that opens ----------------------------------------------------------------------------------
    afterRelease(key, via, fn) {
      const k = String(key || "").toLowerCase();
      if (via === "command" || !k || !view.engine) {
        fn();
        return;
      }
      const t0 = Date.now();
      const p = { key: k, t: t0 };
      this.pending = p;
      this.note("wait-release", { key: k });
      const check = () => {
        if (this.pending !== p) return;
        if (this.released(k, t0)) {
          this.pending = null;
          fn();
          return;
        }
        if (Date.now() - t0 > RELEASE_MAX_MS) {
          this.pending = null;
          this.note("release-timeout", { key: k });
          return;
        }
        view.engine.after(RELEASE_POLL_MS, check);
      };
      view.engine.after(RELEASE_POLL_MS, check);
    },

    /** The newest real event of key k (dialog view and input.js), or null. */
    lastEvent(k) {
      let best = null;
      for (let i = this.keyEvents.length - 1; i >= 0; i--) {
        if (this.keyEvents[i].key === k) {
          best = this.keyEvents[i];
          break;
        }
      }
      const ps = view.input && Array.isArray(view.input.presses) ? view.input.presses : [];
      for (let i = ps.length - 1; i >= 0; i--) {
        const p = ps[i];
        if (p.key !== k || p.via !== "key" || (p.kind !== "up" && p.kind !== "down")) continue;
        if (!best || p.t > best.t || (p.t === best.t && p.kind === "down")) best = p;
        break;
      }
      return best;
    },

    released(k, t0, now = Date.now()) {
      const ev = this.lastEvent(k);
      return !!(ev && ev.kind === "up" && ev.t >= t0 && now - ev.t >= RELEASE_GAP_MS);
    },

    isRepeat(key, now = Date.now()) {
      const k = String(key || "").toLowerCase();
      let up = null;
      for (let i = this.keyEvents.length - 1; i >= 0; i--) {
        if (this.keyEvents[i].key === k && this.keyEvents[i].kind === "up") {
          up = this.keyEvents[i].t;
          break;
        }
      }
      const ps = view.input && Array.isArray(view.input.presses) ? view.input.presses : [];
      for (let i = ps.length - 1; i >= 0; i--) {
        if (ps[i].key === k && ps[i].kind === "up" && ps[i].via === "key") {
          if (up == null || ps[i].t > up) up = ps[i].t;
          break;
        }
      }
      return up != null && now - up < REPEAT_GAP_MS;
    },

    keyDown(key) {
      this.keyEvents.push({ t: Date.now(), key, kind: "down" });
      if (this.keyEvents.length > 16) this.keyEvents.splice(0, this.keyEvents.length - 16);
    },

    keyUp(key) {
      this.keyEvents.push({ t: Date.now(), key, kind: "up" });
      if (this.keyEvents.length > 16) this.keyEvents.splice(0, this.keyEvents.length - 16);
    },

    // ---- opening ---------------------------------------------------------------------------------------------
    open(spec) {
      const w = this.world;
      if (!spec || !spec.terminal) return { ok: false, error: "no terminal", reason: "no_terminal" };
      if (w.overlay && w.overlay.id) {
        try {
          closeOverlay(w.overlay.id);
        } catch {}
      }
      if (view.input) view.input.clear("terminal");
      const S = view.strings;
      const props = {
        role: "termbar", owner: "clankshire", terminal: spec.terminal, type: spec.type || "agent", char: spec.char || null,
        name: spec.name || null, task: spec.task || null, theme: w.themeId || null, lang: getLang(),
      };
      let id = null;
      try {
        id = openOverlay({
          kind: "dialog", width: 0.92, height: 0.9, key: "clankshire-terminal",
          layout: { type: "column", children: [
            { type: "block", size: { px: BAR_PX }, content: { mod: "clankshire", props } },
            { type: "block", content: { terminal: spec.terminal } },
          ] },
        });
      } catch (e) {
        return { ok: false, error: e && e.message ? e.message : String(e) };
      }
      if (!id) return { ok: false, error: "no overlay", reason: "terminal_failed" };
      const again = !!(w.overlay && w.overlay.terminal === spec.terminal && spec.again);
      w.overlay = {
        id, terminal: spec.terminal, kind: "dialog", type: spec.type || "agent", from: spec.from || "world",
        agent: spec.agent || null, char: spec.char || null, name: spec.name || null, task: spec.task || null,
        opened: Date.now(), reopened: again ? (w.overlay.reopened || 0) + 1 : 0,
      };
      w.mode = "terminal";
      w.dirty = true;
      this.opened++;
      this.note(again ? "reopen" : "open", { id, terminal: spec.terminal, from: w.overlay.from, type: w.overlay.type });
      return { ok: true, error: null, id };
    },

    openAgent(agent, from) {
      if (!agent || !agent.address) return { ok: false, error: "no agent", reason: "no_agent" };
      const w = this.world;
      const fig = [...w.figures.values()].find((f) => f.agentId === agent.address || f.agentId === agent.id) || null;
      const name = this.nameOf(fig, agent);
      return this.open({ terminal: agent.address, type: "agent", from: from || "world", agent: agent.address,
        char: fig ? fig.charId : agent.char || null, name, task: agent.task || null });
    },

    nameOf(fig, agent) {
      const A = view.assets;
      if (fig && fig.name) return fig.name;
      if (fig && A) return A.character(fig.charId, this.world.theme).name;
      if (agent && agent.char && A) return A.character(agent.char, this.world.theme).name;
      return agent ? agent.address : null;
    },

    /** C: the own shell of the current project (a tab "My tent" in its space), made once and used again. */
    async openShell() {
      const w = this.world, S = view.strings;
      const sp = this.projectSpace();
      if (!sp) return this.fail("no space", "no_space");
      const key = projectKey(sp, w.settings);
      const names = this.tentNames();
      const mine = this.shells[key] || null;
      let term = mine ? mine.terminal : null;
      const all = Array.isArray(appTerminals()) ? appTerminals() : [];
      const live = all.filter((t) => t && (t.state == null || t.state === "live"));
      // A new tab's terminal shows up in terminals() only after a while: until then the one made stays ours.
      if (term && !live.some((t) => t.address === term)
        && (all.some((t) => t && t.address === term) || Date.now() - mine.made > SHELL_NEW_MS)) term = null;
      if (!term) {
        const tabs = (sp.tabs || []).filter((tb) => tb && names.indexOf(tb.name) >= 0).map((tb) => stripMachine(tb.id));
        const t = live.find((x) => x.labels && tabs.indexOf(stripMachine(x.labels["herdr.tab"] || "")) >= 0 && !x.status);
        term = t ? t.address : null;
      }
      if (!term) {
        const spec = { space: sp.id, name: S.ownTent };
        if (sp.folder) spec.folder = sp.folder;
        try {
          const r = await exec("herdr-app", ["do", "tab.new", JSON.stringify(spec)]);
          if (r.code !== 0) return this.fail(String(r.stderr || r.stdout || "tab.new").trim().slice(0, 200));
          const out = JSON.parse(r.stdout);
          term = out && (out.terminal || (out.result && out.result.terminal)) || null;
        } catch (e) {
          return this.fail(e && e.message ? e.message : String(e));
        }
        if (!term) return this.fail("tab.new gave no terminal", "no_terminal");
        this.note("shell-made", { terminal: term, space: sp.id });
      }
      if (!mine || mine.terminal !== term) this.shells[key] = { terminal: term, made: Date.now() };
      return this.open({ terminal: String(term), type: "shell", from: w.panel ? "dialog" : "world", name: S.ownTent, task: sp.name || null });
    },

    /** A failure the user sees: the mod's own cause (`reason`, a key of strings dialog.errors) in the interface
     *  language, else the message of the app as it came. */
    fail(msg, reason) {
      const E = view.strings && view.strings.dialog ? view.strings.dialog.errors : null;
      const text = reason && E && E[reason] ? E[reason] : msg;
      this.notice = { t: Date.now(), text };
      this.note("fail", { msg, reason: reason || null });
      try {
        if (view.engine) view.engine.ctx.notify({ title: text, level: "warning" });
      } catch {}
      return { ok: false, error: msg, reason: reason || null };
    },

    tentNames() {
      const out = [view.strings.ownTent];
      for (const k of Object.keys(LANGS)) if (LANGS[k].ownTent && out.indexOf(LANGS[k].ownTent) < 0) out.push(LANGS[k].ownTent);
      return out;
    },

    /** The real space of the current project, else the focused space, else the first one (C works with the fake
     *  agent source too: its spaces do not exist in the app). */
    projectSpace() {
      const w = this.world;
      const list = Array.isArray(appSpaces()) ? appSpaces() : [];
      if (!list.length) return null;
      const byKey = w.projectKey != null ? list.find((sp) => sp && projectKey(sp, w.settings) === w.projectKey) : null;
      if (byKey) return byKey;
      const f = appFocused();
      const byFocus = f && f.space != null ? list.find((sp) => sp && stripMachine(sp.id) === stripMachine(f.space)) : null;
      return byFocus || list[0];
    },

    // ---- closing ---------------------------------------------------------------------------------------------
    close(why) {
      const w = this.world;
      const o = w.overlay;
      if (!o || !o.id) return false;
      this.closed++;
      this.note("close", { id: o.id, why });
      try {
        closeOverlay(o.id);
      } catch {}
      // The bar's close() reports closed:<id> (input.js overlayGone takes the keyboard back). Should that message
      // never come (the bar already gone), the world must not stay in terminal mode.
      if (view.engine) {
        view.engine.after(1000, () => {
          if (w.overlay && w.overlay.id === o.id) {
            this.note("close-fallback", { id: o.id });
            w.overlay = null;
            this.sync();
            if (view.input) view.input.focusMap();
          }
        });
      }
      return true;
    },

    agentGone(address) {
      const o = this.world.overlay;
      if (!o || o.type !== "agent" || o.agent !== address) return false;
      this.close("agent-gone");
      return true;
    },

    sync() {
      const w = this.world;
      if (w.overlay) {
        if (w.mode !== "terminal") w.mode = "terminal";
        return;
      }
      if (w.mode === "terminal") w.mode = w.panel ? w.panel.id : "walk";
      else if (w.panel && w.mode === "walk") w.mode = w.panel.id;
    },

    // ---- commands ---------------------------------------------------------------------------------------------
    command(verb, rest, cx) {
      const w = this.world;
      if (verb === "close-terminal") {
        if (w.overlay) {
          this.close("command");
          return true;
        }
        const d = view.engine ? view.engine.panels.get("dialog") : null;
        if (d && w.panel && w.panel.id === "dialog") d.leave(w, "ctrl-q");
        else this.note("close-nothing");
        return true;
      }
      if (verb === "termbar") {
        const id = rest[0] || "";
        const term = rest.slice(1).join(":");
        if (w.overlay && w.overlay.id === id) {
          this.note("termbar-ok", { id });
          return true;
        }
        // A bar of a dialog this map does not know (left from an older copy after a hot reload): close it.
        this.orphans++;
        this.note("orphan-closed", { id, terminal: term });
        try {
          closeOverlay(id);
        } catch {}
        if (!w.overlay && view.input) {
          view.input.refocus(cx, "overlay");
          cx.timer.after(50, (cx) => {
            if (!w.overlay && view.input.targetHas() === false) view.input.refocus(cx, "overlay");
          });
        }
        return true;
      }
      if (verb === "hello") return true;                // our own hello; the bars answer it
      return false;
    },

    // ---- path "terminal" ---------------------------------------------------------------------------------------
    checkPath(cx) {
      const w = this.world;
      const o = w.overlay;
      if (!o || o.kind !== "dialog" || w.mode !== "terminal" || this.checking) return;
      if (Date.now() - o.opened < PATH_MIN_AGE_MS || !appWindow()?.active) return;
      const has = () => {
        const f = appFocused();
        return !!(f && f.pane === null && f.terminal != null && stripMachine(f.terminal) === stripMachine(o.terminal));
      };
      if (has()) return;
      this.checking = true;
      cx.spawn(async (cx) => {
        try {
          const st = JSON.parse((await exec("herdr-app", ["status"])).stdout);
          const open = (st.overlays || []).filter((x) => TOASTS.indexOf(x) < 0);
          if (w.overlay !== o || has()) return;
          if (open.length === 1 && open[0] === "layout") {
            this.reopened++;
            this.note("path-terminal", { id: o.id, terminal: o.terminal, focused: appFocused() ?? null });
            this.open({ terminal: o.terminal, type: o.type, from: o.from, agent: o.agent, char: o.char, name: o.name,
              task: o.task, again: true });
            if (view.settle) view.settle(cx);
          }
        } catch (e) {
          this.note("path-error", { msg: String(e) });
        } finally {
          this.checking = false;
        }
      });
    },

    closeMap() {
      if (this.pathTask) this.pathTask.cancel();
      this.pathTask = null;
      const o = this.world.overlay;
      if (o && o.id) {
        try {
          closeOverlay(o.id);
        } catch {}
      }
    },

    dump() {
      return { opened: this.opened, closed: this.closed, reopened: this.reopened, orphans: this.orphans,
        shells: Object.assign({}, this.shells), notice: this.notice, pending: this.pending, log: this.log.slice(-KEEP_LOG) };
    },
  };
}

/** The system of the terminal (registry.js): keys C and T in the world, agent.gone closes the agent's terminal. */
export const terminalSystem = {
  id: "terminal",
  init(ctx) {
    this.ctx = ctx;
  },
  key(e, world) {
    const t = world.terminal;
    if (!t || e.held) return false;
    if (e.action === "shell") {
      t.afterRelease(e.key, e.via, () => t.openShell().then(() => { world.dirty = true; }));
      return true;
    }
    if (e.action === "terminal") {
      const ag = nearestAgent(world);
      if (!ag) return false;
      t.afterRelease(e.key, e.via, () => {
        if (world.overlay || world.panel) return;
        world.actions.openTerminal(ag, "world");
        world.dirty = true;
      });
      return true;
    }
    return false;
  },
  onEvent(evt, world) {
    if (evt.type !== "agent.gone" || !world.terminal || !evt.data) return;
    const o = world.overlay;
    if (!o || o.type !== "agent" || o.agent !== evt.data.agent) return;
    world.terminal.agentGone(evt.data.agent);
    const S = this.ctx.strings;
    const name = o.name || evt.data.agent;
    world.terminal.notice = { t: Date.now(), text: S.dialog.gone(name) };
    this.ctx.notify({ title: S.dialog.gone(name), level: "info" });
  },
  dump(world) {
    return world.terminal ? world.terminal.dump() : {};
  },
};

/** The agent of the figure nearest to the player on the shown map, or null. */
export function nearestAgent(world, now = Date.now()) {
  const pp = posOf(world.player, now);
  let best = null;
  for (const f of world.figures.values()) {
    if (f.mapId !== world.mapId || !f.agentId) continue;
    const ag = (world.agents || []).find((a) => a.address === f.agentId || a.id === f.agentId);
    if (!ag) continue;
    const fp = posOf(f, now);
    const d = Math.hypot(fp[0] - pp[0], fp[1] - pp[1]);
    if (!best || d < best.d) best = { d, ag };
  }
  return best ? best.ag : null;
}
