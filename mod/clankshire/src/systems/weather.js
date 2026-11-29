// weather.js - the system "weather" (E1): clear, rain, fog, snow as a layer over the world (Spec 04 §15, Spec 02 §4,
// §5, §8).
//
// Source (client.json "weather", settings; default "random"):
//   random  pure/weather.js nextRandom: a weighted kind of the theme's weather.kinds, held 20 to 90 minutes
//   real    a free weather service without a key (Open-Meteo): the place of client.json "weather_place" geocoded
//           once per place, then the current weather code (WMO -> kind, pure/weather.js). One attempt at most every
//           REAL_EVERY_MS (30 min) or when the place changes, from the logic tick (never from render), through
//           `curl` (exec, timeout). Any failure (no place, no network, a broken answer) falls back to random silently:
//           nothing in world.errors, dump real.error and fallback true
//   off     no weather
// debug:weather:<kind> fixes a kind for this run (debug:weather:auto lets the source decide again);
// debug:weather:url:<base> (URI-encoded) sends both requests to another address (tests: a wrong address or a local
// stub, never the real service); before it client.json "weather_url" (tools/e2e.py writes an address where nothing
// answers into every fresh world), else Open-Meteo. debug:weather:fetch forgets the last attempt (the next tick asks
// again).
// Drawing (layers, overWorld, after daynight): the theme's picture of the kind (theme.weather.layers.<kind>: a strip
// of `frames` square cells of size[0] drawing pixels, files per N; Spec 01 §5), tiled over the visible rectangle and
// clipped to the map. Without "drift" the frames cycle at `fps` (rain, snow: four frames of a tileable surface); with
// "drift" every frame is a surface of its own, drawn on top of each other and moved by drift[i] drawing pixels per
// second in steps of 1/fps s (fog: two slowly wandering surfaces). The step comes from the clock and changes only in
// the shared animation timer (animKey, Spec 02 §5): no timer of its own, no native loop, no redraw at the full rate.
// Animations off (r.animOn false): the layer stands on its last step. Nothing in interiors (map id "<map>/<id>"),
// nothing with "off", nothing for "clear" or a kind the theme has no picture for.
// world.weather = { kind, shown, source } for the HUD sign (ui/hud.js; shown null: no sign).
// Event weather.changed { from, to } when the shown weather changes.
// Dump (systems.weather): mode, kind, shown, source, fallback, until_ms, step, frame, frames_drawn, layer, tiles,
//   real { place, at, ok, kind, code, error, fetches, busy, coords }, url.
import { div, image } from "gpui-kit";
import { exec } from "herdr";
import {
  nextRandom, available, geocodeUrl, forecastUrl, parseGeocode, parseForecast, REAL_EVERY_MS, GEO_BASE, API_BASE, KINDS,
} from "../pure/weather.js";
import { viewRect } from "../ui/world.js";
import { isInterior } from "./daynight.js";

export const MODES = ["real", "random", "off"];
export const CURL_S = 8;          // seconds per request

function modeOf(world) {
  const m = world.settings && world.settings.weather;
  return MODES.includes(m) ? m : "random";
}

function kindsOf(world) {
  const k = world.theme && world.theme.weather && world.theme.weather.kinds;
  return Array.isArray(k) && k.length ? k.filter((x) => KINDS.includes(x)) : ["clear"];
}

function layerOf(world, kind) {
  const ly = world.theme && world.theme.weather && world.theme.weather.layers;
  const l = ly && kind ? ly[kind] : null;
  return l && Array.isArray(l.size) && l.size[0] > 0 && l.files ? l : null;
}

async function getJson(url) {
  const res = await exec("curl", ["-sS", "--fail", "-m", String(CURL_S), "--max-filesize", "1000000", url],
    { timeout: (CURL_S + 2) * 1000 });
  if (!res || res.code !== 0) throw new Error(`curl ${res ? res.code : "?"}: ${(res && res.stderr || "").trim().slice(0, 120)}`);
  return JSON.parse(res.stdout);
}

export default {
  id: "weather",

  init(ctx) {
    this.ctx = ctx;
    this.seed = (Date.now() ^ 0x5bd1e995) >>> 0;
    this.rand = null;
    this.debugKind = null;
    this.debugUrl = null;
    this.real = { geo: null, place: null, at: 0, ok: null, kind: null, code: null, error: null, fetches: 0, busy: false,
      coords: null, coordsFor: null };
    this.fallback = false;
    this.kind = "clear";
    this.source = "random";
    this.shown = null;
    this.step = null;           // last drawn step (frozen while animations are off)
    this.framesDrawn = 0;
    this.tiles = 0;
    this.seq = 0;
  },

  /** Kind, source and what is shown; tick, events and commands call it. */
  update(world, now) {
    const kinds = kindsOf(world);
    const mode = modeOf(world);
    let kind = "clear", source = mode;
    if (this.debugKind) {
      kind = this.debugKind;
      source = "debug";
    } else if (mode !== "off") {
      if (mode === "real") this.ask(world, now);
      const realOk = mode === "real" && this.real.ok === true;
      this.fallback = mode === "real" && this.real.ok === false;
      if (realOk) kind = available(this.real.kind, kinds);
      else {
        source = "random";
        this.rand = nextRandom(this.rand || { seed: this.seed, kind: null, until: -1 }, now, kinds, new Date(now).getMonth() + 1);
        kind = this.rand.kind;
      }
    } else this.fallback = false;
    const shown = (mode === "off" && !this.debugKind) || isInterior(world.mapId) || kind === "clear" || !layerOf(world, kind)
      ? null : kind;
    if (shown !== this.shown) {
      this.ctx.emit("weather.changed", { from: this.shown, to: shown });
      this.step = null;
      world.dirty = true;
    }
    this.kind = kind;
    this.source = source;
    this.shown = shown;
    world.weather = { kind, shown, source };
  },

  /** The two service addresses: debug:weather:url, else client.json weather_url, else Open-Meteo. */
  bases(world) {
    const u = world.settings && typeof world.settings.weather_url === "string" ? world.settings.weather_url.trim() : "";
    if (this.debugUrl) return [this.debugUrl, this.debugUrl];
    return u ? [u, u] : [GEO_BASE, API_BASE];
  },

  /** Real weather: one attempt when due (never from render). Errors stay here (fallback), never in world.errors. */
  ask(world, now) {
    const R = this.real;
    if (R.busy) return;
    const [geo, api] = this.bases(world);
    if (geo !== R.geo) {                    // another service: forget its place and its last attempt
      Object.assign(R, { geo, coords: null, coordsFor: null, at: 0 });
    }
    const place = String((world.settings && world.settings.weather_place) || "").trim();
    if (R.at && now - R.at < REAL_EVERY_MS && place === R.place) return;
    R.at = now;
    R.place = place;
    R.fetches++;
    if (!place) {
      R.ok = false;
      R.error = "no place";
      return;
    }
    R.busy = true;
    const seq = ++this.seq;
    const done = (ok, data) => {
      if (seq !== this.seq) return;
      R.busy = false;
      if (ok) Object.assign(R, { ok: true, kind: data.kind, code: data.code, error: null });
      else Object.assign(R, { ok: false, error: String(data && data.message ? data.message : data).slice(0, 160) });
      try {
        this.update(world, Date.now());
        this.ctx.redraw();
      } catch {}
    };
    (async () => {
      let c = R.coordsFor === place ? R.coords : null;
      if (!c) {
        c = parseGeocode(await getJson(geocodeUrl(geo, place)));
        if (!c) throw new Error(`place not found: ${place}`);
        R.coords = c;
        R.coordsFor = place;
      }
      const f = parseForecast(await getJson(forecastUrl(api, c.lat, c.lon)));
      if (!f) throw new Error("no weather code in the answer");
      return f;
    })().then((f) => done(true, f), (e) => done(false, e));
  },

  tick(world, now) {
    this.update(world, now);
  },

  onEvent(evt, world) {
    const t = evt.type;
    if (t === "player.map" || t === "project.changed" || t === "project.updated") this.update(world, Date.now());
    else if (t === "settings.changed" && evt.data && ["weather", "weather_place", "weather_url", "theme"].includes(evt.data.key)) {
      this.update(world, Date.now());
    }
  },

  /** The step of the shown layer at `now` (cycle: frame index grows; drift: every step moves the surfaces). */
  stepAt(L, now) {
    const fps = Number(L.fps) > 0 ? Number(L.fps) : 4;
    return Math.floor(now * fps / 1000);
  },

  animKey(world, now) {
    const L = this.shown && !world.hide.weather ? layerOf(world, this.shown) : null;
    if (!L) return "";
    const s = this.stepAt(L, now);
    return `${this.shown}.${Array.isArray(L.drift) ? s : s % (L.frames || 1)}`;
  },

  layers(world, r) {
    this.tiles = 0;
    // debug:set:hide:<key> hides a system's layer (the same test as animKey: hidden means not drawn, not frozen)
    const L = this.shown && !world.hide.weather ? layerOf(world, this.shown) : null;
    const map = world.map;
    const file = L && map ? r.assets.file(L.files[String(r.N)]) : null;
    if (!file) return { overWorld: [] };
    const step = r.animOn || this.step == null ? this.stepAt(L, r.now) : this.step;
    if (step !== this.step) {
      if (this.step != null) this.framesDrawn++;
      this.step = step;
    }
    const a = r.u.a;
    const cell = L.size[0];
    const frames = L.frames > 1 ? L.frames : 1;
    const fps = Number(L.fps) > 0 ? Number(L.fps) : 4;
    const W = map.size[0] * map.tile, H = map.size[1] * map.tile;
    const rect = viewRect(world, r);
    const x0 = Math.max(0, rect.x0), y0 = Math.max(0, rect.y0), x1 = Math.min(W, rect.x1), y1 = Math.min(H, rect.y1);
    const surfaces = Array.isArray(L.drift)
      ? L.drift.slice(0, frames).map((d, i) => ({ frame: i, dx: ((Math.round(d[0] * step / fps) % cell) + cell) % cell,
        dy: ((Math.round(d[1] * step / fps) % cell) + cell) % cell }))
      : [{ frame: step % frames, dx: 0, dy: 0 }];
    const kids = [];
    surfaces.forEach((s, si) => {
      const gx0 = Math.floor((x0 - s.dx) / cell), gy0 = Math.floor((y0 - s.dy) / cell);
      const gx1 = Math.floor((x1 - s.dx) / cell), gy1 = Math.floor((y1 - s.dy) / cell);
      for (let gy = gy0; gy <= gy1; gy++) {
        for (let gx = gx0; gx <= gx1; gx++) {
          kids.push(div().id(`wx-${si}-${gx}_${gy}`).absolute().left(a(gx * cell + s.dx)).top(a(gy * cell + s.dy))
            .w(a(cell)).h(a(cell)).overflow_hidden()
            .child(image(file).id(`wx-${si}-${gx}_${gy}-img`).absolute().left(a(-s.frame * cell)).top(0)
              .w(a(cell * frames)).h(a(cell))));
          this.tiles++;
        }
      }
    });
    return { overWorld: [div().id("wx").absolute().left(0).top(0).w(a(W)).h(a(H)).overflow_hidden().children(kids)] };
  },

  commands: {
    "debug:weather"(arg, world) {
      const s = String(arg || "");
      if (s.startsWith("url:")) {
        let base = s.slice(4);
        try {
          base = decodeURIComponent(base);
        } catch {}
        this.debugUrl = base || null;
      } else if (s === "fetch") {
        this.real.at = 0;
      } else if (s === "auto") {
        this.debugKind = null;
      } else if (KINDS.includes(s)) {
        this.debugKind = s;
      } else {
        world.errors.push({ t: Date.now(), where: "debug:weather", msg: `debug:weather wants ${KINDS.join("|")}|auto|fetch|url:<base>, not "${s}"` });
        world.dirty = true;
        return;
      }
      this.update(world, Date.now());
    },
  },

  dump(world) {
    const R = this.real;
    return {
      mode: modeOf(world), kind: this.kind, shown: this.shown, source: this.source, fallback: this.fallback,
      until_ms: this.rand && this.source === "random" ? Math.max(0, this.rand.until - Date.now()) : null,
      step: this.step, frame: this.step == null ? null : this.step % ((layerOf(world, this.shown) || {}).frames || 1),
      frames_drawn: this.framesDrawn, layer: this.tiles > 0, tiles: this.tiles,
      real: { place: R.place, at: R.at, ok: R.ok, kind: R.kind, code: R.code, error: R.error, fetches: R.fetches,
        busy: R.busy, coords: R.coords },
      url: (() => { const b = this.bases(world)[0]; return b === GEO_BASE ? null : b; })(),
      hud: world.hudWeather || null,
    };
  },
};
