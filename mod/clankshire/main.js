// main.js - Clankshire: a walkable pixel world as a Herdr mod (plan/specs/02-engine.md).
//
// Roles (props.role): "world" (default; the full-screen map) and "termbar" (the bar over the terminal dialog,
// a second copy of this mod: ui/termbar.js, package B3).
//
// The world view (technique from spike/s1/mods/renderlab/ and spike/s2/mods/focuslab/):
// - boot: state files (host/store.js), manifest (host/assets.js), theme, start map, player, systems
// - units: display scale from hyprctl, N from the window width, zoom read in every render (host/units.js)
// - drawing: ui/world.js in the order of Spec 02 §4, screen layer (HUD, system layers, panel) on top
// - clocks (Spec 02 §5): no timer per frame; movement = native transitions; one shared animation timer
//   (125 ms) that notifies only when a shown frame changes and stops when nothing animates, the mode is
//   "terminal", animations are off (client.json "animations", pure/animclock.js) or, in the default mode "hidden"
//   (N1, user 2026-11-12: "Pause only if not visible on screen + idle"), the window is not on screen and idle
//   for 30 s (no input, no command but dumps, no agent or notice event); visible and unfocused it keeps
//   running. The app tells no visibility (window(): active, maximized, fullscreen only); on Hyprland hyprctl
//   tells whether a monitor shows the window's workspace (probeVisible, once a second while it matters); without
//   that answer the window counts as visible. A logic tick (500 ms) for the systems; one-shot jobs (end of a
//   leg) in one scheduler timer (engine.js)
// - commands from outside: nextCommand(), handled in order; debug channel and dump in debug.js
// Hook points for later packages: SYSTEMS/PANELS in registry.js (systems and panels reach the engine through
// ctx: events, panels, jobs, focus; keys through engine.key), command verbs for notices (B4) below. B3: terminal.js
// (world.terminal: the terminal over the map, commands close-terminal/termbar, mode "terminal"), host/actions.js
// (world.actions), ui/dialog.js (the dialog view: its black plate drawn after the panel, its close-up frame and the
// panels' floating in animKey, Tab routed to it as clankshire.tab arrives as a command, the world left out of the tree
// while the view covers it). A4: input.js (focus, held keys, key map), player.js (walking, E, positions), camera.js (this.camera()),
// portals.js (doors with the fade plate in the screen layer, gates). T1: themes.js picks the theme (per project,
// client.json "theme", the content's default) in boot() and switches in settle() (debug:set:theme:<id>).
// C2: travel.js (view.travel, world.travel): travel between projects, used by the start menu, the projects panel and
// systems/projects.js; its black plate is a hud layer of that system.
// F1: host/net.js (this.net = world.net, the relay connection for systems/presence.js; dump fields net, players).
// M2: ui/start.js, the start menu at the first start of the world after the app start (view.start, world.start).
// While it waits for a choice (also while the settings opened from it are open) the world does not run: no map drawn
// (its background covers the window), no logic timer (created in settle() only once no choice is pending), no job
// timer, no system tick, no theme switch (a theme set in those settings applies with the choice, so no theme.changed
// reaches the systems), debug:step / debug:act held until the choice; the choice starts the world as after an app
// start.
// E4: host/audio.js (this.audio = world.audio): sounds (playSound/paplay) and the music process; systems/audio.js fills
// world.sfx, which ctx.sfx calls, and world.sfxKey, which the wrapped engine.key calls for keys in an open panel.
// close() and classic() end the music; init ends a music guard left from an older copy (hot reload, crash).
import { View, div } from "gpui-kit";
import { props, nextCommand, run, layout, exec, notify as appNotify, window as appWindow, updates as appUpdates } from "herdr";
import S, { setLang } from "./src/strings.js";
import { SYSTEMS, PANELS } from "./src/registry.js";
import { makeUnits, chooseN, detectScale, readZoom, deviceSize } from "./src/host/units.js";
import { minTilesOf } from "./src/pure/theme.js";
import { loadManifest, makeAssets } from "./src/host/assets.js";
import { makeStore } from "./src/host/store.js";
import { createWorld, setMap } from "./src/state.js";
import { Engine } from "./src/engine.js";
import { walkPath, walkTo, stopWalk } from "./src/walk.js";
import { createInput } from "./src/input.js";
import { createPlayer } from "./src/player.js";
import { createCamera } from "./src/camera.js";
import { createPortals } from "./src/portals.js";
import { createThemes } from "./src/themes.js";
import { debugCommand, writeDump, debugOverlay } from "./src/debug.js";
import { worldLayer } from "./src/ui/world.js";
import { hudElements, clockText } from "./src/ui/hud.js";
import { figureFrame, propFrame, animates } from "./src/ui/figure.js";
import { createTerminal } from "./src/terminal.js";
import { createActions } from "./src/host/actions.js";
import { fadeElement as dialogFade } from "./src/ui/dialog.js";
import { initTermbar, renderTermbar, closeTermbar } from "./src/ui/termbar.js";
import { createStart } from "./src/ui/start.js";
import { createTravel } from "./src/travel.js";
import { animMode, animPause, needsProbe } from "./src/pure/animclock.js";
import { createNet } from "./src/host/net.js";
import { raise, clear as clearAlert, banner, alertText } from "./src/alerts.js";
import { MOD_VERSION } from "./src/version.js";
import { keyName } from "./src/strings.js";
import { keystrokeLabel } from "./src/pure/keys.js";
import { createAudio } from "./src/host/audio.js";

const MOD = "clankshire";
const ANIM_MS = 125;       // shared animation timer (plan/FACTS.md: 8 Hz)
const LOGIC_MS = 500;      // logic tick (Spec 02 §5)
const PROBE_MS = 1000;     // visibility probe while it matters (N1)
// Verbs of Spec 02 §10 that A3 receives but other packages handle: notice (B4). close-terminal/termbar are
// terminal.js (B3); focus/tab/key/closed are input.js (A4). "hello" is for the terminal bars only.
const LATER = new Set(["notice"]);

export default class Clankshire extends View {
  init(p, cx) {
    this.role = p?.role ?? props()?.role ?? "world";
    if (this.role === "termbar") {
      this.initTermbar(cx);
      return;
    }
    this.t0 = Date.now();
    this.strings = S;
    this.world = createWorld();
    this.units = makeUnits();
    this.store = makeStore();
    this.input = createInput(this);
    this.player = createPlayer(this);
    this.cameraCtl = createCamera(this);
    this.portals = createPortals(this);
    this.themes = createThemes(this);
    this.terminal = createTerminal(this);
    this.world.terminal = this.terminal;           // B3: for the systems (dialog, terminal) and host/actions.js
    this.world.actions = createActions(this);
    this.world.teleport = (tile, mapId, dir) => this.player.teleport(tile, mapId, dir);   // B4: G next to a figure
    this.world.dialogFade = null;
    this.net = createNet({ settle: (cx) => this.settle(cx) });   // F1: the relay connection (systems/presence.js)
    this.world.net = this.net;
    this.start = createStart(this);                 // M2: the start menu
    this.world.start = this.start;
    this.travel = createTravel(this);               // C2: travel between projects (systems/projects.js, ui/projects.js)
    this.world.travel = this.travel;
    this.audio = createAudio();                     // E4: sounds and music (systems/audio.js)
    this.world.audio = this.audio;
    this.logicTask = null;
    this.assets = null;
    this.engine = null;
    this.skin = null;
    this.size = null;
    this.scale = null;
    this.scaleHow = null;
    this.scaleGen = 0;
    this.detecting = false;
    this.N = null;
    this.viewArt = null;
    this.renders = 0;
    this.seq = 0;
    this.ready = false;
    this.readyMs = null;
    this.bootError = null;
    this.animTask = null;
    this.lastActivity = Date.now();   // N1: last input, command (but dumps) or agent/notice event
    this.seenInput = null;
    this.vis = { visible: null, how: null, at: 0, busy: false, probes: 0, pid: null };
    this.logicOn = true;
    this.cam = null;
    this.drawn = [];
    this.drawnProps = [];
    this.lastDepth = [];
    this.hudMinute = null;

    try {
      this.input.init(cx);
    } catch (e) {
      this.world.errors.push({ t: Date.now(), where: "input.init", msg: String(e) });
    }
    try {
      this.terminal.init(cx);
    } catch (e) {
      this.world.errors.push({ t: Date.now(), where: "terminal.init", msg: String(e) });
    }
    try {
      this.audio.init();                            // E4: ends a music guard of an older copy (hot reload: no close())
    } catch (e) {
      this.world.errors.push({ t: Date.now(), where: "audio.init", msg: String(e) });
    }
    try {
      this.net.init(cx);                            // F1: one task; it connects only when presence configures it
    } catch (e) {
      this.world.errors.push({ t: Date.now(), where: "net.init", msg: String(e) });
    }
    // State files first: client.json can steer the scale detection (scale_via, scale) and N.
    this.storeReady = new Promise((resolve) => {
      cx.spawn(async () => {
        try {
          await this.store.loadAll();
        } catch (e) {
          this.store.errors.push(String(e));
        }
        resolve();
      });
    });
    this.redetect(cx);
    this.booting = new Promise((resolve) => {
      cx.spawn(async (cx) => {
        await this.boot();
        resolve();
        this.settle(cx);
      });
    });
    cx.spawn(async (cx) => {
      for (;;) {
        const c = await nextCommand();
        try {
          await this.command(c, cx);
        } catch (e) {
          this.error(`command ${c}`, e);
        }
        this.settle(cx);
      }
    });
  }

  // ---- start ---------------------------------------------------------------------------------
  async boot() {
    const w = this.world;
    try {
      await this.storeReady;
      for (const e of this.store.errors) w.errors.push({ t: Date.now(), where: "store", msg: e });
      // C4: a state file that is there but no JSON object: the world runs with the defaults, the text is kept as
      // <name>.broken (the next save would overwrite it) and an alert says so
      for (const name of Object.keys(this.store.broken || {})) {
        raise(w, "file_broken", name);
        this.store.writeAtomic(`${this.store.dir()}/${name}.broken`, this.store.broken[name]).catch(() => {});
      }
      w.settings = Object.assign({}, this.store.data["client.json"]);
      this.syncLang();
      w.worldFile = this.store.data["world.json"];
      this.start.boot();                     // M2: start menu or not; the last project before the theme is picked
      let manifest;
      try {
        manifest = await loadManifest();
      } catch (e) {
        const why = e && e.message ? e.message : String(e);
        raise(w, "manifest", /manifest/.test(why) ? why : `manifest.json: ${why}`);   // C4: the safe screen says it
        throw e;
      }
      this.assets = makeAssets(manifest);
      w.versionsOf = () => this.versions();
      this.themes.boot();                    // theme (themes.js): w.theme, w.themeId, w.manifest, this.skin
      this.engine = new Engine(w, {
        assets: this.assets, store: this.store, strings: S, units: this.units,
        sfx: (key, why) => (w.sfx ? w.sfx(key, why) : null),   // E4: systems/audio.js
        notify: (n) => appNotify(n),
        walk: walkPath, walkTo, stop: stopWalk,
        onPanel: (what) => { if (what === "open") this.input.clear("panel"); },
        focusMap: () => this.input.focusMap(),
        settle: (cx) => this.settle(cx),
      });
      for (const pnl of PANELS) this.engine.addPanel(pnl);
      this.hookKeySounds();                  // E4: ui.move / ui.confirm for keys an open panel used
      this.startMap();
      for (const sys of SYSTEMS) this.engine.addSystem(sys);
      w.systemIds = SYSTEMS.map((x) => x.id);   // C4: the settings say which switches wait for a later system
      this.start.afterBoot();                // M2: opens the start menu, or the world runs at once
      if (w.herdr && w.herdr.probeHc) w.herdr.probeHc().then(() => { w.dirty = true; }, () => {});   // C4: hc there?
    } catch (e) {
      this.bootError = e && e.message ? e.message : String(e);
      if (!(w.alerts || []).some((a) => a.code === "manifest")) raise(w, "boot", this.bootError);
      this.error("boot", e);
    }
    w.dirty = true;
  }

  /** E4: a key an open panel used may sound (systems/audio.js keySound): engine.key wrapped once per engine. */
  hookKeySounds() {
    const eng = this.engine, w = this.world;
    const key0 = eng.key.bind(eng);
    eng.key = (e) => {
      const before = w.panel ? w.panel.id : null;
      const typing = before ? !!eng.panelFocus() : false;
      const used = key0(e);
      if (before && w.sfxKey) {
        try {
          w.sfxKey(e, before, used, typing);
        } catch (err) {
          this.error("sfxKey", err);
        }
      }
      return used;
    };
  }

  /** Start map: map of the last position (positions.json "last", Spec 04 §14), else the theme's template. */
  startMap() {
    const w = this.world, A = this.assets;
    const pos = this.store.data["positions.json"] || {};
    const candidates = [pos.last, w.theme.map_template, A.mapIds()[0]];
    const mapId = candidates.find((id) => id && A.map(id));
    if (!mapId || !setMap(w, A, mapId)) throw new Error("no map in the manifest");
    // C4: the map of the last position or of the restored project (world.json) is gone: say so, as travel.js place
    // does on a travel
    const wp = w.worldFile && w.worldFile.projects && w.projectKey != null ? w.worldFile.projects[w.projectKey] : null;
    for (const id of [pos.last, wp && wp.map]) if (typeof id === "string" && id && !A.map(id)) raise(w, "map_missing", id);
    w.player.charId = w.settings.char || w.theme.player_character || w.theme.fallback_character;
    const saved = pos.maps && pos.maps[mapId];
    const spawn = (w.map.spawns && w.map.spawns.default) || [0, 0, "down"];
    // [x, y, dir] or, saved in free mode, [x, y, dir, px, py] (player.js placeSaved; a blocked one: the spawn)
    this.player.placeSaved(mapId, saved, spawn);
    this.player.reset();
  }

  // ---- display scale -------------------------------------------------------------------------
  redetect(cx) {
    const gen = ++this.scaleGen;
    this.detecting = true;
    cx.spawn(async (cx) => {
      await this.storeReady;
      const r = await detectScale(this.store.data["client.json"]);
      if (gen !== this.scaleGen) return;
      this.detecting = false;
      if (r.scale !== this.scale) this.world.dirty = true;
      this.scale = r.scale;
      this.scaleHow = r.how;
      this.settle(cx);
    });
  }

  sizeChanged(size, cx) {
    const changed = !this.size || this.size.width !== size.width || this.size.height !== size.height;
    this.size = { width: size.width, height: size.height };
    if (changed && !this.detecting) this.redetect(cx);      // another monitor may have another scale
    if (changed) cx.notify();
  }

  // ---- turns: every callback ends here ------------------------------------------------------
  /** Delivers events, arms the job timer, starts or stops the animation timer, redraws when needed. */
  settle(cx) {
    const w = this.world;
    this.syncLang();
    if (!this.start.active()) this.themes.sync();   // debug:set:theme, a project's own theme (themes.js); M2: not
    if (this.engine) {                              // before the start menu's choice
      this.start.sync();                       // M2: the settings opened from the start menu closed: back to it
      this.noteEvents();                       // N1: agent and notice events wake the animation timer
      this.engine.flush();
      this.terminal.sync();                    // world.mode follows the terminal overlay and the panel (B3)
      if (this.start.holdsTimers()) this.disarmJobs();
      else this.engine.sched.arm(cx, (cx) => this.due(cx));
    }
    this.syncLogic(cx);
    if (w.dirty) {
      w.dirty = false;
      // C3: under an opaque panel (covers(), the overview map) a change of the world shows nothing; only the panel's
      // own changes (w.coverDirty: its logic-tick snapshot, a key) redraw (Spec 02 §13). Closing it redraws as usual.
      if (!this.panelCovers() || w.coverDirty) cx.notify();
      w.coverDirty = false;
    }
    // An input, an agent change or the window shown again lifts the pause (N1): the timer starts here at once, not
    // only with the next render, because a window no monitor shows gets no render (G4, .dev/coord.md 13:15).
    if (this.ready && !this.animTask && this.animAllowed() && this.animKey(Date.now()).any) {
      this.syncAnim(cx, true);
      cx.notify();
    }
  }

  /** Texts in the language of client.json "lang" (strings.js, default English). A change takes effect at once:
   *  the HUD hint is looked up again and the world redrawn (debug:set:lang, later the settings menu M1). */
  syncLang() {
    const w = this.world;
    if (!w.settings || !setLang(w.settings.lang)) return;
    w.dirty = true;
    if (this.engine && w.map) this.player.hint(Date.now());
  }

  /** The logic timer (Spec 02 §5) runs once the engine exists and the start menu has its choice (M2). */
  syncLogic(cx) {
    const want = !!this.engine && !(this.start && this.start.holdsTimers());
    if (want && !this.logicTask) this.logicTask = cx.timer.every(LOGIC_MS, (cx) => this.logic(cx));
    else if (!want && this.logicTask) {
      this.logicTask.cancel();
      this.logicTask = null;
    }
  }

  /** No job timer while the start menu is open (M2): jobs wait (none is due before a choice). */
  disarmJobs() {
    const s = this.engine.sched;
    if (s.task) s.task.cancel();
    s.task = null;
    s.armedAt = Infinity;
  }

  due(cx) {
    this.engine.sched.runDue(Date.now(), (k, e) => this.error(`job ${k}`, e));
    this.settle(cx);
  }

  logic(cx) {
    if (!this.engine) return;
    this.logicOn = this.isShown();
    if (!this.logicOn) return;                      // hidden: no logic (Spec 02 §5)
    if (this.start.active()) {                      // M2: no system ticks before the start menu's choice
      this.settle(cx);
      return;
    }
    const now = Date.now();
    this.world.now = now;
    this.checkVisible(cx, now);
    this.engine.tick(now);
    this.player.tick(now);
    this.syncAlerts(now);
    if (this.ready && clockText(now, S) !== this.hudMinute) this.world.dirty = true;
    this.settle(cx);
  }

  // ---- alerts and versions (package C4) ---------------------------------------------------------
  /** Logic tick: hc and the core (host/herdr.js flags), characters the content lacks, the banner's end (alerts.js). */
  syncAlerts(now) {
    const w = this.world, src = w.herdr;
    if (src) {
      if (src.hcMissing) raise(w, "hc_missing");
      else clearAlert(w, "hc_missing");
      if (src.coreDown) raise(w, "core_down", src.coreError || "");
      else clearAlert(w, "core_down");
    }
    // a character no theme of the content has (a typo in client.json "char", a clankshire.char label, world.json
    // residents) or one without any sprite: the figure shows the fallback or nothing, the alert names it
    if (this.assets) {
      if (!this.allChars) {
        this.allChars = new Set();
        for (const t of Object.values(this.assets.manifest.themes || {})) for (const id of Object.keys(t.characters || {})) this.allChars.add(id);
      }
      this.charsSeen = this.charsSeen || new Set();
      const figs = [w.player, ...w.figures.values()];
      for (const f of figs) {
        const id = f && f.charId;
        if (!id || f.remote || this.charsSeen.has(`${w.themeId}|${id}`)) continue;
        this.charsSeen.add(`${w.themeId}|${id}`);
        const ch = this.assets.character(id, w.theme);
        if (!this.allChars.has(id) || !ch.sprite) raise(w, "char_missing", id);
      }
    }
    const b = banner(w, now);
    const key = b ? b.key + b.t : null;
    if (key !== this.bannerKey) {
      this.bannerKey = key;
      w.dirty = true;
    }
  }

  /** Versions for the help (Spec 04 §14): app and core from herdr updates(), the mod's, the build's date. */
  versions() {
    let u = null;
    try {
      u = appUpdates();
    } catch {}
    const m = this.assets ? this.assets.manifest : null;
    return { app: (u && u.app && u.app.version) || null, core: (u && u.core && u.core.version) || null,
      mod: MOD_VERSION, build: (m && m.built) || null };
  }

  /** Whether the shown layout shows this mod as the world (not hidden, not a background stack child). */
  isShown() {
    let tree = null;
    try {
      tree = layout();
    } catch {
      this.shownHow = "no-layout";
      return true;
    }
    if (!tree || typeof tree !== "object") {
      this.shownHow = "no-layout";
      return true;
    }
    const walk = (n) => {
      if (!n || typeof n !== "object" || n.hidden) return false;
      const c = n.content;
      if (c && c.mod === MOD && (c.props?.role ?? "world") === "world") return true;
      const kids = Array.isArray(n.children) ? n.children : [];
      if (n.type === "stack" && n.active) return kids.some((k) => k && k.id === n.active && walk(k));
      return kids.some(walk);
    };
    const shown = walk(tree);
    this.shownHow = shown ? "layout" : "hidden";
    return shown;
  }

  // ---- animation timer -----------------------------------------------------------------------
  /** Inputs of the pause rule (pure/animclock.js): mode, window active, visibility, idle time. */
  animState(now) {
    const p = this.player;
    if (p && p.lastInput != null && p.lastInput !== this.seenInput) {   // keys (player.activity, input.js)
      this.seenInput = p.lastInput;
      this.lastActivity = Math.max(this.lastActivity, p.lastInput);
    }
    let active = null;
    try {
      active = appWindow()?.active ?? null;
    } catch {}
    return { mode: animMode(this.world.settings), active, visible: this.vis.visible, quietMs: now - this.lastActivity };
  }

  animAllowed() {
    if (this.world.mode === "terminal" || !this.logicOn) return false;
    return animPause(this.animState(Date.now())) === null;
  }

  /** Agent and notice events in the engine's queue count as activity (N1). */
  noteEvents() {
    const q = this.engine ? this.engine.queue : null;
    if (q && q.some((e) => e && typeof e.type === "string" && (e.type.startsWith("agent.") || e.type.startsWith("notice.")))) {
      this.lastActivity = Date.now();
    }
  }

  /** Logic tick: asks the platform whether the window is on screen while the pause rule needs it (mode "hidden",
   *  idle; also when active: Hyprland keeps a window moved to an unseen workspace active, G4), at most once per
   *  PROBE_MS; otherwise forgets the last answer. */
  checkVisible(cx, now) {
    const v = this.vis;
    if (!needsProbe(this.animState(now))) {
      v.visible = null;
      return;
    }
    if (v.busy || now - v.at < PROBE_MS) return;
    v.busy = true;
    v.at = now;
    cx.spawn(async (cx) => {
      const r = await this.probeVisible();
      v.busy = false;
      v.probes++;
      const was = v.visible;
      v.visible = r.visible;
      v.how = r.how;
      if (was !== v.visible) this.settle(cx);   // shown again: the timer restarts at once (settle)
    });
  }

  /** Whether a monitor shows this window (Hyprland: hyprctl clients/monitors, the window found by the app's pid as
   *  in host/units.js). -> { visible: true | false | null, how }; null when there is no answer (other platforms). */
  async probeVisible() {
    try {
      if (this.vis.pid == null) this.vis.pid = (await exec("sh", ["-c", "echo $PPID"])).stdout.trim();
      const clients = JSON.parse((await exec("hyprctl", ["clients", "-j"])).stdout);
      const me = clients.find((c) => String(c.pid) === this.vis.pid);
      if (!me || !me.workspace) return { visible: null, how: "hyprctl:no-window" };
      if (me.mapped === false || me.hidden === true) return { visible: false, how: "hyprctl:unmapped" };
      const mons = JSON.parse((await exec("hyprctl", ["monitors", "-j"])).stdout);
      const ws = me.workspace.id;
      const shown = mons.some((m) => m && !m.disabled && m.dpmsStatus !== false
        && ((m.activeWorkspace && m.activeWorkspace.id === ws) || (m.specialWorkspace && m.specialWorkspace.id === ws)));
      return { visible: shown, how: "hyprctl" };
    } catch {
      return { visible: null, how: "none" };
    }
  }

  /** Dump field anim_clock (N1). */
  animDump(now) {
    const st = this.animState(now);
    return { mode: st.mode, active: st.active, visible: this.vis.visible, how: this.vis.how, probes: this.vis.probes,
      quiet_ms: Math.max(0, st.quietMs), paused: animPause(st), running: !!this.animTask };
  }

  /** C3: an opaque panel other than the dialog view (covers(), e.g. the overview map) hides the world: out of the
   *  tree and no animation timer for it (Spec 02 §13). */
  panelCovers() {
    const w = this.world, eng = this.engine;
    if (!w.panel || w.panel.id === "dialog" || !eng) return false;
    const p = eng.panels.get(w.panel.id);
    return !!(p && typeof p.covers === "function" && p.covers());
  }

  /** Frames of everything drawn that animates: a key that changes when a shown frame changes. */
  animKey(now) {
    let key = "", any = false;
    if (!this.assets) return { key, any };
    if (this.start && this.start.active()) return { key: "start", any };   // M2: the menu covers the world
    if (this.panelCovers()) return { key: "covered", any };                // C3: the overview map covers the world
    const w = this.world;
    // The dialog view covers the world: only its close-up animates (B3).
    const d = w.dialogPanel;
    if (w.panel && w.panel.id === "dialog" && d && d.s && d.s.phase !== "out") return d.animKey(w, now);
    const figs = this.drawn.slice();
    if (w.player.mapId === w.mapId) figs.push(w.player);
    for (const f of figs) {
      const ch = this.assets.character(f.charId, w.theme);
      if (!ch.sprite) continue;
      const fr = figureFrame(f, ch.sprite, now, true);
      f.frame = fr.col - fr.anim.col;
      if (animates(f, fr.anim)) any = true;
      key += `${fr.row}.${fr.col},`;
    }
    for (const p of this.drawnProps) {
      any = true;
      key += `${propFrame(p, now, true)},`;
    }
    const sys = this.engine ? this.engine.animKey(now) : "";     // E1: frames of the systems (weather)
    if (sys) {
      any = true;
      key += `|${sys}`;
    }
    return { key, any };
  }

  syncAnim(cx, needed) {
    const want = needed && this.animAllowed();
    if (want && !this.animTask) {
      this.animTask = cx.timer.every(ANIM_MS, (cx) => this.animTick(cx));
    } else if (!want && this.animTask) {
      this.animTask.cancel();
      this.animTask = null;
    }
  }

  animTick(cx) {
    const k = this.animKey(Date.now());
    if (!k.any || !this.animAllowed()) {
      if (this.animTask) this.animTask.cancel();
      this.animTask = null;
      if (k.key !== this.frameKey) cx.notify();     // draw the resting frame 0
      return;
    }
    if (k.key !== this.frameKey) {
      this.frameKey = k.key;
      cx.notify();
    }
  }

  // ---- camera (camera.js, package A4) -------------------------------------------------------
  /** Follows the player in lockstep, clamped to the map; a map smaller than the view stands in the middle. */
  camera(viewArt, now) {
    return this.cameraCtl.frame(this.world, viewArt, now ?? Date.now());
  }

  // ---- player --------------------------------------------------------------------------------
  /** Puts the player on a tile (debug:tp, doors). Another map id switches the map (player.js). */
  teleport(tile, mapId) {
    this.player.teleport(tile, mapId);
  }

  /** Extra dump fields of package A4 (debug.js calls it with the dump object). */
  dumpExtra(d) {
    if (this.input) d.input = this.input.dump();
    if (this.player && d.player) Object.assign(d.player, this.player.dump());
    if (this.cameraCtl) d.camera_seg = this.cameraCtl.dump();
    if (this.terminal) d.terminal = this.terminal.dump();                 // B3
    d.world_hidden = !!this.worldHidden;                                  // B3: the dialog view covers the world
    d.actions = this.world.actions ? this.world.actions.log.slice() : [];
    d.dialog_notice = this.world.dialogNotice || null;
    if (this.portals) d.portal = this.portals.dump();
    if (this.themes) d.theme_info = this.themes.dump();
    if (this.start) d.start = this.start.dump();                          // M2
    d.anim_clock = this.animDump(Date.now());                             // N1
    if (this.audio) d.audio = this.audio.dump();                          // E4: last sounds, music state
    if (this.net) d.net = this.net.dump();                                // F1: the relay connection
    d.players = this.world.players || {};                                 // F1: the other players (presence)
    d.alerts = (this.world.alerts || []).map((a) => ({ code: a.code, arg: a.arg, text: alertText(a, S, this.world), t: a.t }));   // C4
    d.banner = (() => { const b = banner(this.world, Date.now()); return b ? b.code : null; })();
    d.safe = this.bootError && !this.world.map ? Object.assign({ help: false, keys: 0 }, this.safe || {}, { hint: this.safeHint || null }) : null;
    d.versions = this.versions();
    return d;
  }

  // ---- commands from outside -----------------------------------------------------------------
  async command(c, cx) {
    const [verb, ...rest] = c.split(":");
    if (verb === "debug" && rest[0] === "dump") {
      if (this.engine && this.world.map) this.player.sync(Date.now());   // the tiles passed so far (player.moved)
      await writeDump(this, rest.slice(1).join(":") || null);
      return;
    }
    if (verb === "hello") return;                   // for the terminal bars (Spec 02 §11)
    this.lastActivity = Date.now();                 // N1: every command but dumps counts as input
    await this.booting;
    if (!this.engine) {
      // C4: no world (content missing): keys from outside still reach the safe screen (help, classic view)
      if (this.input.command(verb, rest, cx)) return;
      if (verb === "debug" && rest[0] === "classic") return this.classic();
      throw new Error(`not started: ${this.bootError}`);
    }
    if (this.terminal.command(verb, rest, cx)) return;      // close-terminal, termbar (B3)
    const dlg = this.world.dialogPanel;
    if (verb === "tab" && dlg && dlg.s && this.world.mode === "dialog") {
      this.input.command(verb, rest, cx);                  // counted as before; Tab is the dialog's action menu (B3)
      dlg.handleKey(this.world, { key: "tab", keystroke: "tab", via: "command" });
      this.world.dirty = true;
      return;
    }
    if (this.input.command(verb, rest, cx)) return;
    if (this.start.hold(c)) return;                 // M2: debug:step / debug:act wait for the start menu's choice
    if (verb === "debug") {
      await debugCommand(this, rest[0] || "", rest.slice(1).join(":"), cx);
      return;
    }
    if (this.engine.command(c)) return;
    if (LATER.has(verb)) return;
    throw new Error(`unknown command ${c}`);
  }

  error(where, e) {
    const msg = e && e.message ? e.message : String(e);
    if (this.engine) this.engine.error(where, e);
    else this.world.errors.push({ t: Date.now(), where, msg });
    this.world.dirty = true;
  }

  /** An error inside render(): recorded once per distinct message, without asking for another render. */
  renderError(where, e) {
    const msg = e && e.message ? e.message : String(e);
    this.renderErrors = this.renderErrors || {};
    if (this.renderErrors[where] === msg) return;
    this.renderErrors[where] = msg;
    const w = this.world;
    const dirty = w.dirty;
    if (this.engine) this.engine.error(where, e);
    else w.errors.push({ t: Date.now(), where, msg });
    w.dirty = dirty;
  }

  // ---- drawing -------------------------------------------------------------------------------
  render(cx) {
    if (this.role === "termbar") return this.renderTermbar();
    this.renders++;
    const w = this.world;
    try {
      this.input.render(cx);
    } catch (e) {
      this.renderError("input.render", e);
    }
    const backdrop = (w.theme && w.theme.ui && w.theme.ui.colors && w.theme.ui.colors.backdrop) || "#000000";
    let root = div().id("root").relative().size_full().overflow_hidden().bg(backdrop)
      .on_size_change((size, cx) => this.sizeChanged(size, cx));
    root = this.input.decorate(root);
    if (this.bootError && !w.map) return this.renderSafe(root);
    if (!this.size || !this.scale || !w.map || !this.engine) {
      this.syncAnim(cx, false);
      return root;
    }
    const now = Date.now();
    w.now = now;
    const dev = deviceSize(this.size, this.scale);
    const scales = this.assets.scales.filter((n) => w.map.chunks && w.map.chunks[String(n)]);
    const N = chooseN(dev[0], scales, w.map.tile, minTilesOf(w.theme), w.settings.n);   // theme view.min_tiles
    this.N = N;
    this.units.set(readZoom(), this.scale, N);
    const viewArt = [this.units.devToArt(dev[0]), this.units.devToArt(dev[1])];
    this.viewArt = viewArt;
    if (this.start.active()) return this.renderStart(root, cx, now, N, viewArt);   // M2: the world waits
    // A stop of the free movement mode is decided here, from where the figure is drawn now (player.js frame()).
    try {
      this.player.frame(now, viewArt);
    } catch (e) {
      this.renderError("player.frame", e);
    }
    const camera = this.camera(viewArt, now);      // the render's clock: figure and camera share it
    // The camera plans its wake-up job inside this render (camera.js); settle() armed the job timer before it.
    this.engine.sched.arm(cx, (cx) => this.due(cx));
    w.camera = { x: camera.x, y: camera.y };
    const animOn = this.animAllowed();
    const r = {
      world: w, u: this.units, N, now, assets: this.assets, theme: w.theme, skin: this.skin, strings: S,
      camera, viewArt, animOn,
    };
    const layers = this.engine.layers(r);
    // B3: once the dialog view covers the window, the world stays out of the tree: its loops (hopping figures,
    // bobbing bubbles) would keep redrawing the window under the opaque view (Spec 02 §13).
    const dlg = w.dialogPanel;
    const covered = !!(w.panel && w.panel.id === "dialog" && dlg && dlg.covers && dlg.covers()) || this.panelCovers();
    this.worldHidden = covered;
    if (!covered) {
      const drawn = worldLayer(w, r, layers.overWorld);
      this.lastDepth = drawn.depth;
      this.drawn = drawn.figures;
      this.drawnProps = (w.map.props || []).filter((p) => p.frames > 1 && drawn.depth.some((d) => d[0] === `prop-${p.id}`));
      root = root.child(drawn.el);
      root = root.child(this.portals.fadeElement(r));
      if (!w.hide.hud) root = root.children(hudElements(w, r));
      root = root.children(layers.hud);
    }
    const panel = this.engine.panelRender(r);
    if (panel) root = root.child(panel);
    root = root.child(dialogFade(w));               // the dialog view's black plate, always drawn (B3)
    if (w.settings.debug_overlay) root = root.child(debugOverlay(this, r));
    this.hudMinute = clockText(now, S);
    const k = this.animKey(now);
    this.frameKey = k.key;
    this.syncAnim(cx, k.any);
    if (!this.ready) {
      this.ready = true;
      this.readyMs = now - this.t0;
    }
    return root;
  }

  // ---- safe screen (package C4) -------------------------------------------------------------------
  /** No world could start (content missing or broken, boot failed): a plain screen in the window's own pixels with
   *  what went wrong and what to do; H shows the keys, the versions and the errors, Enter/E switches to the classic
   *  view (the chord of keys.json works anyway). Keys come from input.js (safeKey). */
  renderSafe(root) {
    const w = this.world, T = S.safe;
    const a = (w.alerts || []).find((x) => x.code === "manifest" || x.code === "boot");
    const line = (t, opts) => div().text_color((opts && opts.color) || "#e8e8e8").text_size(opts && opts.big ? 22 : 15).child(t);
    const classic = this.chordText("classic");
    const kids = [line(S.title, { big: true }), line(a ? alertText(a, S, w) : this.bootError || "", { color: "#ffcc66" }), line(T.what)];
    // the keys safeKey acts on: the user's own key map (client.json "keys"), not the defaults
    const km = (this.input && this.input.map ? this.input.map().keys : null) || {};
    const names = (l, d) => (l && l.length ? l : [d]).map((k) => keyName(k, S)).join("/");
    const help = names(km.help, "h"), enter = names(km.interact, "enter");
    this.safeHint = { help, interact: enter };
    kids.push(line(T.keys(help, enter, classic), { color: "#aaaaaa" }));
    if (this.safe && this.safe.help) {
      const v = this.versions();
      kids.push(line(T.helpTitle, { color: "#ffffff" }));
      kids.push(line(T.classic(classic)), line(T.focus(this.chordText("focus"))), line(T.doctor));
      kids.push(line(T.versions(v.app || "?", v.core || "?", v.mod, v.build || "–"), { color: "#aaaaaa" }));
      for (const e of (w.errors || []).slice(-5)) kids.push(line(`${e.where}: ${e.msg}`, { color: "#aaaaaa" }));
    }
    this.syncAnim(null, false);
    return root.child(div().id("clankshire-safe").absolute().left(24).top(24).right(24).flex().flex_col().gap(10).children(kids));
  }

  /** The name of a chord as the user reads it ("Ctrl+Esc"): client.json's copy of keys.json, else the default. */
  chordText(id) {
    const l = (this.world.chords && this.world.chords[id]) || (this.input.chords && this.input.chords[id]) || [];
    const ks = l[0] || ({ classic: "ctrl-escape", focus: "ctrl-space", close_terminal: "ctrl-q" })[id];
    return keystrokeLabel(ks, S.settings.mods, (k) => (S.settings.keyNames && S.settings.keyNames[k]) || keyName(k, S));
  }

  /** A key on the safe screen (input.js, only while no world runs): help toggles the help, interact the classic view. */
  safeKey(key, action) {
    this.safe = this.safe || { help: false, keys: 0 };
    this.safe.keys++;
    if (action === "help") this.safe.help = !this.safe.help;
    else if (action === "back") this.safe.help = false;
    else if (action === "interact") this.classic();
    this.world.dirty = true;
  }

  /** The classic view (the normal Herdr layout), also without a world. */
  classic() {
    try {
      if (this.audio) this.audio.musicStop("classic");   // E4: close() ends it as well (the layout switch runs it)
      run("layout.switch", { name: "main" });
    } catch (e) {
      this.error("classic", e);
    }
  }

  /** M2: while the start menu waits for a choice only its background and the open panel (the start menu, or the
   *  settings opened from it) are drawn: no map, no camera, no figure, no animation timer. */
  renderStart(root, cx, now, N, viewArt) {
    const w = this.world;
    const r = {
      world: w, u: this.units, N, now, assets: this.assets, theme: w.theme, skin: this.skin, strings: S,
      camera: null, viewArt, animOn: false,
    };
    this.worldHidden = true;
    this.drawn = [];
    this.drawnProps = [];
    try {
      root = root.child(this.start.background(r));
    } catch (e) {
      this.renderError("start.background", e);
    }
    const panel = this.engine.panelRender(r);
    if (panel) root = root.child(panel);
    this.frameKey = "start";
    this.syncAnim(cx, false);
    if (!this.ready) {
      this.ready = true;
      this.readyMs = now - this.t0;
    }
    return root;
  }

  async close(cx) {
    if (this.role === "termbar") {
      closeTermbar(this);
      return;
    }
    if (this.audio) this.audio.close();             // E4: the music guard ends now (exec still goes out in close)
    if (this.terminal) this.terminal.closeMap();   // the dialog does not outlive the map (Spec 03 §8)
    if (this.net) this.net.close();                 // F1: the others see "away" (Spec 05 §4)
    if (this.input) this.input.close();
    if (this.player) await this.player.close();     // positions.json now: a walk or a fresh stop is not lost
    if (this.animTask) this.animTask.cancel();
    this.animTask = null;
    if (this.logicTask) this.logicTask.cancel();
    if (this.engine) this.engine.sched.stop();
  }

  // ---- role termbar (ui/termbar.js, B3) ---------------------------------------------------------------------
  initTermbar(cx) {
    initTermbar(this, cx);
  }

  renderTermbar() {
    return renderTermbar(this);
  }
}
