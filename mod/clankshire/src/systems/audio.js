// systems/audio.js - the system "audio" (package E4, Spec 04 §17, Spec 02 §8): which sound when, and the music.
//
// ctx.sfx(key, why?) of every system ends here (main.js hands the engine `(key, why) => world.sfx(key, why)`, init
//   below fills world.sfx): the theme's file of the key (theme.sounds, inherited through extends in the build; a
//   missing key or null stays silent), the own switch client.json sounds_on (default on), sounds_volume (default 80)
//   and the key "step" only with client.json sound_steps: true (Spec 04 §17: off by default); host/audio.js plays it
//   (app switch, limits, playSound or paplay). Callers of other packages: notices (notify.* by kind, the reminder),
//   travel.js (travel), stats (levelup).
// Events -> sounds here: ui.open -> ui.open, ui.close -> ui.close, player.map -> door (not during a travel, which has
//   its own sound), dispatch.via phase "start" (a send-off, C1) -> dispatch, player.moved (walking, not a teleport)
//   -> step; a new failed entry of world.actions.log (an action that did not work: answer, start, send) -> ui.deny.
//   Keys in an open panel (main.js wraps engine.key and calls world.sfxKey): a used move key -> ui.move (the choice
//   moved), a used interact/enter -> ui.confirm; nothing while a text field of the panel has the keyboard, nothing when
//   the key opened or closed a panel (those have ui.open / ui.close).
// Music (logic tick and the events time.phase, settings.changed, theme.changed): the theme's list music.night in the
//   phase night, else music.day (Spec 04 §15 phases; the phase from time.phase of systems/daynight.js, the first one
//   from pure/daynight.js phaseAt), absolute paths of the build; mpv volume = music_volume (default 60) x theme
//   music.volume (0..1, default 1). Off (music_on false), an empty list, the classic view and the mod's close() stop
//   it (main.js: close() and classic() call host/audio.js). A new list while one plays fades in two volume steps:
//   half, after FADE_STEP_MS the new list at half, after another FADE_STEP_MS full. While a terminal is open over the
//   map (world.mode "terminal", world.overlay) the music pauses unless client.json music_terminal_pause is false.
// Debug: debug:sfx:<key>[,<key>…] (each key once, at once: the limits apply), debug:music:file:<URI-encoded absolute
//   path>[,<path>…] (this list for day and night in this run, instead of the theme's), debug:music:theme (the theme's
//   lists again), debug:music:probe (asks mpv for volume, pause and file: dump audio.music.probe).
// Dump systems.audio: { phase, list, want, applied, fade, override, terminal, keys, denies, counts, events }; the top
//   level field "audio" of the dump is host/audio.js dump() (last sounds, music state).
import { phaseAt } from "../pure/daynight.js";

export const FADE_STEP_MS = 700;

/** The entries of the action log (host/actions.js: oldest first, trimmed to its last 30) after `last`, the newest
 *  entry seen before (the same object): all of them when `last` is null or was trimmed away meanwhile. The log keeps
 *  a fixed length once full, so an index would stop finding new entries. */
export function freshActions(log, last) {
  if (!Array.isArray(log)) return [];
  const i = last ? log.lastIndexOf(last) : -1;
  return log.slice(i + 1);
}
const MOVE = new Set(["up", "down", "left", "right"]);
const KEEP_EVENTS = 30;

const num = (v, d) => (v !== null && v !== "" && v !== undefined && Number.isFinite(Number(v)) ? Number(v) : d);

/** The sound of a key in an open panel, or null. e: input.js event { key, action, chord, held }; before/after: id of
 *  the open panel before and after the key; used: the panel used it; typing: a text field of the panel has the keys. */
export function keySound(e, before, after, used, typing) {
  if (!e || !before || !used || typing || e.chord) return null;
  if (after !== before) return null;
  if (MOVE.has(e.action)) return "ui.move";
  if (e.action === "interact" || e.key === "enter") return "ui.confirm";
  return null;
}

/** The music list of a phase of the day: "night" at night, else "day". */
export function listOf(phase) {
  return phase === "night" ? "night" : "day";
}

/** What the music should do: null (silent) or { files, volume, paused, list }. o: { settings, music (theme.music),
 *  phase, override (array of files or null), terminal (a terminal is open), toFile (theme path -> absolute) }. */
export function musicWant(o) {
  const st = o.settings || {};
  if (st.music_on === false) return null;
  const mu = o.music && typeof o.music === "object" ? o.music : {};
  const list = listOf(o.phase);
  let files = o.override;
  if (!files) files = (Array.isArray(mu[list]) ? mu[list] : []).map((f) => (o.toFile ? o.toFile(f) : f));
  files = files.filter((f) => typeof f === "string" && f);
  if (!files.length) return null;
  const v = Math.max(0, Math.min(100, num(st.music_volume, 60)));
  const k = Math.max(0, Math.min(1, num(mu.volume, 1)));
  const paused = !!o.terminal && st.music_terminal_pause !== false;
  return { files, volume: Math.round(v * k), paused, list: o.override ? "debug" : list };
}

export default {
  id: "audio",

  init(ctx) {
    this.ctx = ctx;
    const w = ctx.world;
    this.host = w.audio || null;
    this.phase = null;
    this.override = null;
    this.fade = null;
    this.applied = { key: "", volume: null, paused: false };
    this.want = null;
    this.counts = {};
    this.events = [];
    this.denies = 0;
    this.keys = 0;
    const log0 = w.actions && Array.isArray(w.actions.log) ? w.actions.log : [];
    this.lastAction = log0.length ? log0[log0.length - 1] : null;
    w.sfx = (key, why) => this.sfx(w, key, why);
    w.sfxKey = (e, before, used, typing) => this.panelKey(w, e, before, used, typing);
  },

  note(type, data) {
    this.events.push(Object.assign({ t: Date.now(), type }, data || {}));
    if (this.events.length > KEEP_EVENTS) this.events.splice(0, this.events.length - KEEP_EVENTS);
  },

  /** One sound of the theme (ctx.sfx). -> the host's answer { ok, skip, via } or null without host. */
  sfx(world, key, why) {
    if (!this.host || typeof key !== "string" || !key) return null;
    const st = world.settings || {};
    const sounds = world.theme && world.theme.sounds && typeof world.theme.sounds === "object" ? world.theme.sounds : {};
    const rel = typeof sounds[key] === "string" && sounds[key] ? sounds[key] : null;
    const A = this.ctx.assets;
    const file = rel && A && typeof A.file === "function" ? this.host.abs(A.file(rel)) : null;
    const r = this.host.play(key, file, {
      on: st.sounds_on !== false, volume: num(st.sounds_volume, 80), why: why || null,
      skip: key === "step" && st.sound_steps !== true ? "step_off" : null,
    });
    this.counts[key] = (this.counts[key] || 0) + (r && r.ok ? 1 : 0);
    return r;
  },

  panelKey(world, e, before, used, typing) {
    const k = keySound(e, before, world.panel ? world.panel.id : null, used, typing);
    if (!k) return;
    this.keys++;
    this.sfx(world, k, `key:${before}`);
  },

  onEvent(evt, world) {
    const d = evt.data || {};
    const t = evt.type;
    if (t === "ui.open") this.sfx(world, "ui.open", `ui.open:${d.panel}`);
    else if (t === "ui.close") this.sfx(world, "ui.close", `ui.close:${d.panel}`);
    else if (t === "player.map") {
      const tr = world.travel;
      if (!(tr && tr.phase)) this.sfx(world, "door", `map:${d.map}`);
    } else if (t === "dispatch.via" && d.phase === "start") this.sfx(world, "dispatch", `send:${d.fig}`);
    else if (t === "player.moved" && !d.teleport) {
      if (world.settings && world.settings.sound_steps === true) this.sfx(world, "step", "walk");
    } else if (t === "time.phase") {
      this.note("phase", { from: d.from, to: d.to });
      this.phase = d.to || this.phase;
      this.sync(world, Date.now(), "phase");
    } else if (t === "settings.changed" || t === "theme.changed") {
      this.sync(world, Date.now(), t === "theme.changed" ? "theme" : "settings");
    }
  },

  tick(world, now) {
    const log = world.actions && Array.isArray(world.actions.log) ? world.actions.log : null;
    if (log) {
      const fresh = freshActions(log, this.lastAction);
      this.lastAction = log.length ? log[log.length - 1] : null;
      if (fresh.some((a) => a && a.ok === false)) {
        this.denies++;
        this.sfx(world, "ui.deny", "action_failed");
      }
    }
    this.sync(world, now, "tick");
  },

  terminalOpen(world) {
    return world.mode === "terminal" || !!(world.overlay && world.overlay.kind === "dialog");
  },

  /** Brings the music to what it should be (logic tick, events, commands). */
  sync(world, now, why) {
    const H = this.host;
    if (!H || H.closed) return;
    if (this.phase == null) this.phase = phaseAt(new Date(now), world.theme && world.theme.daynight).phase;
    const A = this.ctx.assets;
    const want = musicWant({
      settings: world.settings, music: world.theme && world.theme.music, phase: this.phase, override: this.override,
      terminal: this.terminalOpen(world),
      toFile: (rel) => (A && typeof A.file === "function" ? H.abs(A.file(rel)) : null),
    });
    this.want = want;
    const key = want ? want.files.join("|") : "";
    const ap = this.applied;
    if (key !== ap.key) {
      const fade = ap.key && (why === "phase" || why === "theme" || why === "tick");
      this.note("list", { why, from: ap.key ? ap.key.split("|").length : 0, to: want ? want.files.length : 0, fade: !!fade });
      if (fade) this.fadeTo(world, want, now);
      else if (want) H.musicStart(want.files, want.volume, want.paused);
      else H.musicStop(why === "settings" ? "off" : why);
      this.applied = { key, volume: want ? want.volume : null, paused: want ? want.paused : false };
      return;
    }
    if (!want || this.fade) return;
    if (want.volume !== ap.volume) {
      H.musicVolume(want.volume);
      ap.volume = want.volume;
    }
    if (want.paused !== ap.paused) {
      H.musicPause(want.paused);
      ap.paused = want.paused;
      this.note(want.paused ? "pause" : "resume", { why });
    }
  },

  /** Two volume steps out, the new list (or silence), two steps in. */
  fadeTo(world, want, now) {
    const H = this.host;
    const cur = num(this.applied.volume, want ? want.volume : 0);
    const half = Math.round((want ? Math.min(cur, want.volume) : cur) / 2);
    const id = (this.fade ? this.fade.id : 0) + 1;
    this.fade = { id, since: now, to: want ? want.list : null };
    H.musicVolume(half);
    this.ctx.after(FADE_STEP_MS, () => {
      if (!this.fade || this.fade.id !== id) return;
      const w = this.want;
      if (!w) {
        H.musicStop("faded");
        this.fade = null;
        return;
      }
      H.musicStart(w.files, Math.round(w.volume / 2), w.paused);
      this.applied = { key: w.files.join("|"), volume: Math.round(w.volume / 2), paused: w.paused };
      this.ctx.after(FADE_STEP_MS, () => {
        if (!this.fade || this.fade.id !== id) return;
        this.fade = null;
        this.sync(world, Date.now(), "fade");
      });
    });
  },

  commands: {
    "debug:sfx": function (arg, world) {
      for (const k of String(arg || "").split(",").map((x) => x.trim()).filter(Boolean)) this.sfx(world, k, "debug");
    },
    "debug:music": function (arg, world) {
      const [what, ...rest] = String(arg || "").split(":");
      if (what === "file") {
        this.override = rest.join(":").split(",").filter(Boolean).map((x) => decodeURIComponent(x));
        this.sync(world, Date.now(), "debug");
      } else if (what === "theme") {
        this.override = null;
        this.sync(world, Date.now(), "debug");
      } else if (what === "probe") {
        if (this.host) this.host.probe();
      } else throw new Error(`debug:music: file:<path>|theme|probe, not ${arg}`);
    },
  },

  dump(world) {
    return {
      phase: this.phase, list: this.want ? this.want.list : null, want: this.want, applied: Object.assign({}, this.applied),
      fade: this.fade, override: this.override, terminal: this.terminalOpen(world), keys: this.keys, denies: this.denies,
      counts: Object.assign({}, this.counts), events: this.events.slice(-12), host: !!this.host,
    };
  },
};
