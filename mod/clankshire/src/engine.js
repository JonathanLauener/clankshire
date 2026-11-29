// engine.js - the host for systems and panels (Spec 02 §8, §9), events, and the job scheduler (Spec 02 §5).
//
// Scheduler: one-shot jobs (end of a leg, transitions) keyed by name; ONE cx.timer.after for the earliest job.
//   sched.at(key, time, fn(now)), sched.cancel(key), sched.arm(cx, run) (main.js, after every turn),
//   sched.runDue(now).
// Engine:
//   new Engine(world, deps)   deps: { assets, store, strings, units, sfx, notify, walk, walkTo, stop,
//                                     onPanel(what, id), focusMap(), settle(cx) }
//   addSystem(def)            the system runs as Object.create(def): one object per world, so state that a system
//                             writes to `this` never outlives a layout switch (module objects are shared by every
//                             copy of the mod, research/herdr-app-0.1.14/AGENTS.md "Keep instance state in init").
//                             init(ctx) runs at once. Every call of a system (methods and commands) is wrapped in
//                             try/catch; a system that throws three times is switched off (Spec 02 §5), the world
//                             goes on. Errors land in world.errors and in the dump (last_error).
//   tick(now)                 logic tick: tick(world, now) of every enabled system
//   emit(type, data)          queued; flush() delivers to onEvent(evt, world) of every system (in order) and of
//                             the open panel
//   key(e)                    a key from input.js (package A4): the open panel gets it first (panelKey); without a
//                             panel key(e, world) of the systems in registry order until one returns true.
//                             e: { key, action, … } (input.js sets e.action from the key map, Spec 02 §10).
//                             -> true if used
//   layers(r)                 { overWorld: [], hud: [] } from layers(world, r) of the systems
//   animKey(now)              E1: joined animKey(world, now) of the systems ("" = none animates; main.js animKey)
//   command(text)             commands of the systems ("debug:time" -> commands["debug:time"](arg, world))
//   addPanel(def)             like addSystem: the panel runs as Object.create(def), init(ctx) once if present
//   openPanel(id, args)       -> true if the panel is open. At most one panel (Spec 02 §9): opening closes the
//                             previous one. Unknown id or open() throwing: false, no ui.open, error recorded.
//   closePanel() / panelKey(e) / panelRender(r) / panelFocus() / panelDump()
//   dumpSystems()             { <id>: { on, errors, last_error, …system.dump(world) } }
// ctx handed to systems (init(ctx)) and panels (init(ctx)):
//   { world, assets, store, strings, units, emit, sfx, notify, walk, walkTo, stop, redraw,
//     openPanel, closePanel, after, focusMap, settle }
//   notify = Herdr's app toast (Spec 04 §4); redraw() asks for a re-render after a change.
//   walk(fig, path, speed) / walkTo(fig, tile, speed) / stop(fig): walk.js with this engine.
//   openPanel(id, args) / closePanel(): as above (a system opens a panel on an event, e.g. player.interact).
//   after(ms, fn) -> { cancel() }: one-shot job in the scheduler, fn(now); an error lands in world.errors.
//   focusMap(): the keyboard back to the map (after submit or cancel of a text field, Spec 02 §9).
//   settle(cx): call it at the end of a callback the engine did not start (e.g. "submit" of an InputState): it
//     delivers the events, arms the job timer and redraws. Inside tick, onEvent, key, commands and jobs the
//     engine does this itself.
// Panels: { id, init(ctx), open(world, args), close(world), key(e, world), render(world, r), onEvent(evt, world),
//   focusTarget(world), dump(world) }; every member optional but id. focusTarget returns the panel's text field
//   (anything with focus(), e.g. an InputState) or null: the focus paths of input.js (A4) use it as the target
//   instead of the map (Spec 02 §10). A panel with a text field calls input.focus() in open() and again through
//   ctx.after(50, …), and ctx.focusMap() after submit or cancel (Spec 02 §9).
export const MAX_ERRORS = 3;
export const KEEP_ERRORS = 50;
export const KEEP_EVENTS = 60;

export class Scheduler {
  constructor() {
    this.jobs = new Map();
    this.task = null;
    this.armedAt = Infinity;
  }

  at(key, time, fn) {
    this.jobs.set(key, { time, fn });
  }

  cancel(key) {
    this.jobs.delete(key);
  }

  next() {
    let t = Infinity;
    for (const j of this.jobs.values()) if (j.time < t) t = j.time;
    return t;
  }

  /** Makes sure one timer waits for the earliest job. */
  arm(cx, run) {
    const t = this.next();
    if (this.task && t === this.armedAt) return;
    if (this.task) this.task.cancel();
    this.task = null;
    this.armedAt = t;
    if (t === Infinity) return;
    this.task = cx.timer.after(Math.max(0, Math.ceil(t - Date.now())), (cx) => {
      this.task = null;
      this.armedAt = Infinity;
      run(cx);
    });
  }

  /** Runs every job due by `now` (earliest first); jobs added meanwhile wait for the next arm. */
  runDue(now, onError) {
    const due = [];
    for (const [k, j] of this.jobs) if (j.time <= now + 1) due.push([k, j]);
    due.sort((a, b) => a[1].time - b[1].time);
    for (const [k, j] of due) {
      if (this.jobs.get(k) !== j) continue;
      this.jobs.delete(k);
      try {
        j.fn(now);
      } catch (e) {
        if (onError) onError(k, e);
      }
    }
  }

  stop() {
    if (this.task) this.task.cancel();
    this.task = null;
    this.armedAt = Infinity;
    this.jobs.clear();
  }
}

export class Engine {
  constructor(world, deps) {
    this.world = world;
    this.deps = deps || {};
    deps = this.deps;
    this.assets = deps.assets || null;
    this.sched = new Scheduler();
    this.systems = [];
    this.panels = new Map();
    this.queue = [];
    this.events = [];
    this.afterSeq = 0;
    const self = this;
    this.ctx = {
      world,
      assets: deps.assets,
      store: deps.store,
      strings: deps.strings,
      units: deps.units,
      emit: (type, data) => self.emit(type, data),
      sfx: deps.sfx || (() => {}),
      notify: deps.notify || (() => {}),
      walk: (fig, path, speed) => deps.walk(self, fig, path, speed),
      walkTo: (fig, tile, speed) => deps.walkTo(self, fig, tile, speed),
      stop: (fig) => deps.stop(self, fig),
      redraw: () => { world.dirty = true; },
      openPanel: (id, args) => self.openPanel(id, args),
      closePanel: () => self.closePanel(),
      after: (ms, fn) => self.after(ms, fn),
      focusMap: () => { if (deps.focusMap) deps.focusMap(); },
      settle: (cx) => {
        if (deps.settle) deps.settle(cx);
        else world.dirty = true;
      },
    };
  }

  // ---- errors --------------------------------------------------------------------------------
  error(where, e) {
    const msg = e && e.message ? e.message : String(e);
    this.world.errors.push({ t: Date.now(), where, msg });
    if (this.world.errors.length > KEEP_ERRORS) this.world.errors.splice(0, this.world.errors.length - KEEP_ERRORS);
    this.world.dirty = true;
  }

  /** One error of a system (any method or command): counted, recorded, the system off after MAX_ERRORS. */
  fail(sys, where, e) {
    sys.errors++;
    sys.last = `${where}: ${e && e.message ? e.message : e}`;
    this.error(`system ${sys.id}.${where}`, e);
    if (sys.on && sys.errors >= MAX_ERRORS) {
      sys.on = false;
      this.error(`system ${sys.id}`, new Error(`switched off after ${sys.errors} errors`));
    }
  }

  // ---- jobs ----------------------------------------------------------------------------------
  /** ctx.after: a one-shot job in ms; returns { cancel() }. */
  after(ms, fn) {
    const key = `after:${++this.afterSeq}`;
    this.sched.at(key, Date.now() + Math.max(0, Number(ms) || 0), (now) => fn(now));
    return { key, cancel: () => this.sched.cancel(key) };
  }

  // ---- systems -------------------------------------------------------------------------------
  addSystem(def) {
    if (!def || !def.id) {
      this.error("system", new Error("system without id"));
      return null;
    }
    const old = this.systems.find((s) => s.id === def.id);
    if (old) return old;
    const sys = { id: def.id, def: Object.create(def), src: def, on: true, errors: 0, last: null };
    this.systems.push(sys);
    this.call(sys, "init", this.ctx);
    return sys;
  }

  /** Calls one method of a system; errors are recorded and switch the system off after MAX_ERRORS. */
  call(sys, method, ...args) {
    if (!sys.on) return undefined;
    const fn = sys.def[method];
    if (typeof fn !== "function") return undefined;
    try {
      return fn.apply(sys.def, args);
    } catch (e) {
      this.fail(sys, method, e);
      return undefined;
    }
  }

  tick(now) {
    for (const s of this.systems) this.call(s, "tick", this.world, now);
  }

  // ---- events --------------------------------------------------------------------------------
  emit(type, data) {
    this.queue.push({ type, data: data ?? null, t: Date.now() });
  }

  flush() {
    let guard = 0;
    while (this.queue.length && guard++ < 1000) {
      const evt = this.queue.shift();
      this.events.push(evt);
      if (this.events.length > KEEP_EVENTS) this.events.splice(0, this.events.length - KEEP_EVENTS);
      for (const s of this.systems) this.call(s, "onEvent", evt, this.world);
      if (this.world.panel) this.panelCall("onEvent", evt, this.world);
    }
  }

  // ---- keys ----------------------------------------------------------------------------------
  /** A key (input.js, A4): the open panel first, else the systems in order. true = used. */
  key(e) {
    if (this.world.panel) return this.panelKey(e);
    for (const s of this.systems) {
      if (this.call(s, "key", e, this.world)) {
        this.world.dirty = true;
        return true;
      }
    }
    return false;
  }

  // ---- drawing -------------------------------------------------------------------------------
  layers(r) {
    const out = { overWorld: [], hud: [] };
    for (const s of this.systems) {
      const l = this.call(s, "layers", this.world, r);
      if (!l) continue;
      if (Array.isArray(l.overWorld)) out.overWorld.push(...l.overWorld.filter(Boolean));
      if (Array.isArray(l.hud)) out.hud.push(...l.hud.filter(Boolean));
    }
    return out;
  }

  /** E1: what the systems animate in the shared animation timer (Spec 02 §5, §8): animKey(world, now) of every system
   *  -> text that changes when a shown frame of the system changes, "" when nothing of it animates. main.js keeps the
   *  timer running while the joined key is not empty and redraws when it changes (weather frames, no own timer). */
  animKey(now) {
    let key = "";
    for (const s of this.systems) {
      const k = this.call(s, "animKey", this.world, now);
      if (k) key += `${s.id}:${k};`;
    }
    return key;
  }

  // ---- commands ------------------------------------------------------------------------------
  /** A command of a system: the longest key that equals the text or prefixes it followed by ":". */
  command(text) {
    let best = null;
    for (const s of this.systems) {
      const cmds = s.on ? s.def.commands : null;
      if (!cmds) continue;
      for (const k of Object.keys(cmds)) {
        if ((text === k || text.startsWith(k + ":")) && (!best || k.length > best.k.length)) best = { s, k };
      }
    }
    if (!best) return false;
    const arg = text.length > best.k.length ? text.slice(best.k.length + 1) : "";
    const fn = best.s.def.commands[best.k];
    try {
      fn.call(best.s.def, arg, this.world);
    } catch (e) {
      this.fail(best.s, `command ${best.k}`, e);
    }
    return true;
  }

  dumpSystems() {
    const out = {};
    for (const s of this.systems) {
      const own = s.on ? this.call(s, "dump", this.world) : null;
      out[s.id] = Object.assign({ on: s.on, errors: s.errors, last_error: s.last }, own || {});
    }
    return out;
  }

  // ---- panels --------------------------------------------------------------------------------
  addPanel(def) {
    if (!def || !def.id) {
      this.error("panel", new Error("panel without id"));
      return null;
    }
    if (this.panels.has(def.id)) return this.panels.get(def.id);
    const p = Object.create(def);
    if (typeof p.init === "function") {
      try {
        p.init(this.ctx);
      } catch (e) {
        this.error(`panel ${def.id}.init`, e);
        return null;
      }
    }
    this.panels.set(def.id, p);
    return p;
  }

  panelCall(method, ...args) {
    const open = this.world.panel;
    const p = open && this.panels.get(open.id);
    if (!p || typeof p[method] !== "function") return undefined;
    try {
      return p[method](...args);
    } catch (e) {
      this.error(`panel ${open.id}.${method}`, e);
      if (method !== "close" && this.world.panel === open) this.closePanel(true);
      return undefined;
    }
  }

  openPanel(id, args) {
    const p = this.panels.get(id);
    if (!p) {
      this.error("panel", new Error(`unknown panel ${id}`));
      return false;
    }
    if (this.world.panel && !this.closePanel()) return false;
    const a = args ?? null;
    const rec = { id, args: a, since: Date.now() };
    this.world.panel = rec;
    this.world.mode = id;
    this.world.dirty = true;
    let failed = false;
    if (typeof p.open === "function") {
      try {
        p.open(this.world, a);
      } catch (e) {
        failed = true;
        this.error(`panel ${id}.open`, e);
      }
    }
    if (this.world.panel !== rec) return false;      // open() closed it or opened another panel
    if (failed) {
      this.world.panel = null;
      if (this.world.mode === id) this.world.mode = "walk";
      return false;
    }
    rec.announced = true;
    if (this.deps.onPanel) this.deps.onPanel("open", id);
    this.emit("ui.open", { panel: id, args: a });
    return true;
  }

  /** Closes the open panel (close() is skipped after a failure of the panel). ui.close only after ui.open. */
  closePanel(failed = false) {
    const open = this.world.panel;
    if (!open || open.closing) return false;
    open.closing = true;
    if (!failed) this.panelCall("close", this.world);
    if (this.world.panel === open) this.world.panel = null;
    if (this.world.mode === open.id) this.world.mode = "walk";
    if (open.announced) {
      if (this.deps.onPanel) this.deps.onPanel("close", open.id);
      this.emit("ui.close", { panel: open.id });
    }
    this.world.dirty = true;
    return true;
  }

  /** A key for the open panel: true = used. Esc closes when the panel does not use it. */
  panelKey(e) {
    if (!this.world.panel) return false;
    const used = this.panelCall("key", e, this.world);
    if (used) {
      this.world.dirty = true;
      return true;
    }
    // The back action (Esc by default, remappable in client.json; input.js sets e.action) closes the panel.
    if (e && e.action === "back") return this.closePanel();
    return false;
  }

  panelRender(r) {
    return this.panelCall("render", this.world, r) || null;
  }

  /** The open panel's text field (focusTarget) or null: the focus target instead of the map (A4). */
  panelFocus() {
    if (!this.world.panel) return null;
    return this.panelCall("focusTarget", this.world) || null;
  }

  panelDump() {
    if (!this.world.panel) return null;
    const own = this.panelCall("dump", this.world);
    return Object.assign({ id: this.world.panel.id, args: this.world.panel.args }, own || {});
  }
}
