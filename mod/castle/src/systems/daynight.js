// daynight.js - the system "daynight" (E1): times of day after the real clock (Spec 04 §15, Spec 02 §4, §5, §8).
//
// Logic tick (Spec 02 §5): phase and blend from pure/daynight.js phaseAt (hours of the theme, theme.daynight.hours;
// the manifest holds every theme resolved, so an inherited value is already there). The blend is quantised ONCE to a
// step of 1/STEPS (q); both drawn values come from q, so they change on the same tick: a 30-minute transition moves the
// blend by 0.5, i.e. 4 steps, a new value every 7.5 minutes (never a value per frame, and a 60-s fade is long over
// before the next step starts):
//   night  = q                           -> world.night: opacity of the map's night version (ui/world.js draws
//                                           night_ground and night_front with a native opacity transition of
//                                           world.nightFadeMs = FADE_MS), of the dark plane over the world (figures a
//                                           little darker at night: ONE plane of night_tint over the whole map, not one
//                                           per figure; NIGHT_DIM) and of the glow pictures (GLOW_ALPHA)
//   dusk   = 1 - |2 q - 1| in the evening (phases dusk and night), else 0 (steps of 2/STEPS)
//                                        -> a plane of dusk_tint over the world (DUSK_ALPHA)
// Every element declares an opacity transition of FADE_MS: a new step fades in over 60 s natively. A value that
// starts from 0 is first drawn at EPS (the element exists, nearly invisible) and moves to its value one tick later,
// so it fades in too; a value that goes to 0 fades to EPS and the element goes FADE_MS later. A map change (doors,
// travel), a theme change, the first tick, the switch and debug:time jump at once (no transition for one second).
// Glow pictures: the baked glow of each light (map.lights at tile centres, props with `light` at at_px + dx/dy;
// map.glows[<radius>][N], white with soft alpha: there is no tint, Spec 02 stumbling blocks), only at night.
// Interiors (map id "<map>/<interior>", Spec 01 §4): their own constant brightness: no night version, no planes, no
// glows. The switch "daynight" of client.json (settings, default on) off: nothing is drawn (at once). The phase
// still follows the clock, also with animations off.
// Event time.phase { from, to } when the phase changes (not on the first tick).
// Theme values (Spec 01 §5, optional, defaults below): daynight.hours, night_tint, dusk_tint, night_dim, dusk_alpha,
//   glow_alpha.
// Debug: debug:time:<HH:MM> (a fixed clock time for this run), debug:time:real (the real clock again).
// Dump (systems.daynight): on, interior, clock, override, phase, blend, night, dusk, fade_ms, lights, glow, planes.
import { div, image } from "gpui-kit";
import { phaseAt } from "../pure/daynight.js";
import { viewRect } from "../ui/world.js";

export const STEPS = 8;             // blend steps per unit: 1/8 (a transition of 0.5 in 30 min: 4 steps, every 7.5 min)
export const FADE_MS = 60000;       // native opacity transition of a step
export const EPS = 0.001;           // a value on its way in or out: the element exists, nearly invisible
export const JUMP_MS = 1000;        // after a jump: no transition for this long (one render at least)
export const NIGHT_DIM = 0.25;      // opacity of the night_tint plane at full night (figures a little darker)
export const DUSK_ALPHA = 0.22;     // opacity of the dusk_tint plane at its strongest
export const GLOW_ALPHA = 0.55;     // opacity of a glow picture at full night
const DEF_NIGHT = "#2a3358";
const DEF_DUSK = "#a2603c";

export const quant = (v) => Math.round(Math.max(0, Math.min(1, v)) * STEPS) / STEPS;

/** The drawn values of a blend: { night, dusk }, both from the one quantised blend (they change together). */
export function levelsOf(blend, evening) {
  const q = quant(blend);
  return { night: q, dusk: evening ? 1 - Math.abs(2 * q - 1) : 0 };
}
const num = (v, d) => (Number.isFinite(Number(v)) && v !== null && v !== "" ? Number(v) : d);

/** One faded value: shown = what the elements get. -> true when shown changed. */
export function stepFade(f, target, now, jump) {
  const was = f.shown;
  if (jump) {
    f.shown = target;
    f.offAt = 0;
  } else if (target > 0) {
    f.shown = f.shown === 0 ? EPS : target;
    f.offAt = 0;
  } else if (f.shown > EPS) {
    f.shown = EPS;
    f.offAt = now + FADE_MS;
  } else if (f.shown > 0 && (!f.offAt || now >= f.offAt)) {
    f.shown = 0;
    f.offAt = 0;
  }
  return f.shown !== was;
}

export function isInterior(mapId) {
  return typeof mapId === "string" && mapId.indexOf("/") > 0;
}

/** The lights of a map: [{ x, y, radius }] in drawing pixels (centre) and tiles (radius). */
export function mapLights(map) {
  const t = (map && map.tile) || 1;
  const out = [];
  for (const l of (map && map.lights) || []) {
    if (Array.isArray(l.at) && Number.isFinite(Number(l.radius))) out.push({ x: l.at[0] * t + t / 2, y: l.at[1] * t + t / 2, radius: Number(l.radius) });
  }
  for (const p of (map && map.props) || []) {
    const l = p.light;
    if (l && Array.isArray(p.at_px) && Number.isFinite(Number(l.radius))) {
      out.push({ x: p.at_px[0] + num(l.dx, 0), y: p.at_px[1] + num(l.dy, 0), radius: Number(l.radius) });
    }
  }
  return out;
}

function clockOf(now, override) {
  const d = new Date(now);
  if (override != null) d.setHours(Math.floor(override / 60), override % 60, 0, 0);
  return d;
}

export default {
  id: "daynight",

  init(ctx) {
    this.ctx = ctx;
    this.override = null;          // minutes of the day (debug:time) or null = the real clock
    this.night = { shown: 0, offAt: 0 };
    this.dusk = { shown: 0, offAt: 0 };
    this.phase = null;
    this.blend = 0;
    this.mapId = undefined;
    this.themeId = undefined;
    this.jumpNext = false;
    this.fadeMs = 0;
    this.jumpAt = 0;
    this.lightsDrawn = 0;
    this.planes = [];
    this.phases = 0;
  },

  enabled(world) {
    return !world.settings || world.settings.daynight !== false;
  },

  /** Phase, blend and the faded values; called by the tick, by events and by commands. */
  update(world, now) {
    const st = phaseAt(clockOf(now, this.override), world.theme && world.theme.daynight);
    if (this.phase && st.phase !== this.phase) {
      this.phases++;
      this.ctx.emit("time.phase", { from: this.phase, to: st.phase });
    }
    this.phase = st.phase;
    this.blend = st.blend;
    const themeId = world.theme ? world.theme.id : null;
    const jump = this.jumpNext || world.mapId !== this.mapId || themeId !== this.themeId;
    this.jumpNext = false;
    this.mapId = world.mapId;
    this.themeId = themeId;
    if (jump) {
      this.jumpAt = now;
      this.fadeMs = 0;
    } else if (this.fadeMs === 0 && now - this.jumpAt >= JUMP_MS) {
      this.fadeMs = FADE_MS;
    }
    const lit = this.enabled(world) && !isInterior(world.mapId);
    const evening = st.phase === "dusk" || st.phase === "night";
    const lv = levelsOf(st.blend, evening);
    const n = lit ? lv.night : 0;
    const k = lit ? lv.dusk : 0;
    let changed = stepFade(this.night, n, now, jump);
    changed = stepFade(this.dusk, k, now, jump) || changed;
    if (world.night !== this.night.shown) {
      world.night = this.night.shown;
      changed = true;
    }
    if (world.nightFadeMs !== this.fadeMs) {
      world.nightFadeMs = this.fadeMs;
      // the transition is declared by drawn elements only: nothing drawn (day, off, interior), nothing to redraw
      if (this.night.shown > 0 || this.dusk.shown > 0) changed = true;
    }
    if (changed) world.dirty = true;
  },

  tick(world, now) {
    this.update(world, now);
  },

  onEvent(evt, world) {
    const t = evt.type;
    if (t === "player.map" || t === "project.changed" || t === "project.updated") this.update(world, Date.now());
    else if (t === "settings.changed" && evt.data && evt.data.key === "daynight") {
      this.jumpNext = true;                 // the switch acts at once: on shows the time of day, off draws nothing
      this.update(world, Date.now());
    }
  },

  layers(world, r) {
    const out = [];
    this.lightsDrawn = 0;
    this.planes = [];
    const map = world.map;
    if (!map) return { overWorld: out };
    const dn = (world.theme && world.theme.daynight) || {};
    const a = r.u.a;
    const W = (map.size ? map.size[0] : 0) * (map.tile || 1), H = (map.size ? map.size[1] : 0) * (map.tile || 1);
    const fade = { duration: this.fadeMs, easing: "linear" };
    const night = this.night.shown, dusk = this.dusk.shown;
    if (night > 0) {
      out.push(div().id("dn-dark").absolute().left(0).top(0).w(a(W)).h(a(H)).bg(dn.night_tint || DEF_NIGHT)
        .opacity(num(dn.night_dim, NIGHT_DIM) * night).transition("opacity", fade));
      this.planes.push("dark");
      const rect = viewRect(world, r);
      const glows = map.glows || {};
      const ga = num(dn.glow_alpha, GLOW_ALPHA) * night;
      mapLights(map).forEach((l, i) => {
        const g = glows[String(l.radius)];
        const file = g && r.assets.file(g[String(r.N)]);
        const R = Math.round(l.radius * (map.tile || 1));
        if (!file || R <= 0) return;
        if (l.x + R < rect.x0 || l.x - R > rect.x1 || l.y + R < rect.y0 || l.y - R > rect.y1) return;
        out.push(image(file).id(`dn-glow-${i}`).absolute().left(a(l.x - R)).top(a(l.y - R)).w(a(2 * R)).h(a(2 * R))
          .opacity(ga).transition("opacity", fade));
        this.lightsDrawn++;
      });
    }
    if (dusk > 0) {
      out.push(div().id("dn-dusk").absolute().left(0).top(0).w(a(W)).h(a(H)).bg(dn.dusk_tint || DEF_DUSK)
        .opacity(num(dn.dusk_alpha, DUSK_ALPHA) * dusk).transition("opacity", fade));
      this.planes.push("dusk");
    }
    return { overWorld: out };
  },

  commands: {
    "debug:time"(arg, world) {
      const s = String(arg || "").trim();
      if (s === "real") this.override = null;
      else {
        const m = /^(\d{1,2}):(\d{2})$/.exec(s);
        if (!m || Number(m[1]) > 23 || Number(m[2]) > 59) {
          world.errors.push({ t: Date.now(), where: "debug:time", msg: `debug:time wants HH:MM or real, not "${s}"` });
          world.dirty = true;
          return;
        }
        this.override = Number(m[1]) * 60 + Number(m[2]);
      }
      this.jumpNext = true;
      this.update(world, Date.now());
    },
  },

  dump(world) {
    const c = clockOf(Date.now(), this.override);
    const hhmm = `${String(c.getHours()).padStart(2, "0")}:${String(c.getMinutes()).padStart(2, "0")}`;
    return {
      on: this.enabled(world), interior: isInterior(world.mapId), clock: hhmm, override: this.override != null,
      phase: this.phase, blend: this.blend, night: this.night.shown, dusk: this.dusk.shown, fade_ms: this.fadeMs,
      lights: this.lightsDrawn, glow: this.lightsDrawn > 0 && this.night.shown > 0, planes: this.planes.slice(),
      phases: this.phases,
    };
  },
};
