import { test } from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";
import {
  rng, pickWeather, holdMinutes, nextRandom, wmoKind, geocodeUrl, forecastUrl, parseGeocode, parseForecast, available,
  MIN_HOLD, MAX_HOLD, KINDS,
} from "../../mod/clankshire/src/pure/weather.js";

const ALL = ["clear", "rain", "fog", "snow"];

test("rng: same seed, same sequence; values in [0, 1)", () => {
  const a = rng(42), b = rng(42), c = rng(43);
  const sa = Array.from({ length: 20 }, a), sb = Array.from({ length: 20 }, b), sc = Array.from({ length: 20 }, c);
  assert.deepEqual(sa, sb);
  assert.notDeepEqual(sa, sc);
  for (const x of sa) assert.ok(x >= 0 && x < 1);
});

test("random weather is deterministic for a fixed seed", () => {
  const run = (seed) => {
    let s = { seed, kind: null, until: -1 };
    const out = [];
    let now = 0;
    for (let i = 0; i < 30; i++) {
      s = nextRandom(s, now, ALL, 12);
      out.push([s.kind, s.until - now]);
      now = s.until;
    }
    return out;
  };
  assert.deepEqual(run(7), run(7));
  assert.notDeepEqual(run(7), run(8));
  for (const [kind, ms] of run(7)) {
    assert.ok(ALL.includes(kind), kind);
    assert.ok(ms >= MIN_HOLD * 60000 && ms <= MAX_HOLD * 60000, String(ms));
  }
});

test("a valid state stays; an expired one changes", () => {
  const s = { seed: 5, kind: "rain", until: 1000 };
  assert.equal(nextRandom(s, 999, ALL, 1), s);
  const n = nextRandom(s, 1000, ALL, 1);
  assert.notEqual(n, s);
  assert.ok(n.until >= 1000 + MIN_HOLD * 60000);
  assert.notEqual(n.seed, 5);
  // a kind the theme lost (theme switch) is replaced at once
  assert.notEqual(nextRandom({ seed: 5, kind: "snow", until: 1e12 }, 0, ["clear"], 1).kind, "snow");
});

test("weights: clear most often, snow never outside winter, only the theme's kinds", () => {
  const r = rng(1);
  const count = (kinds, month) => {
    const c = {};
    for (let i = 0; i < 4000; i++) {
      const k = pickWeather(r, kinds, month);
      c[k] = (c[k] || 0) + 1;
    }
    return c;
  };
  const winter = count(ALL, 1);
  assert.ok(winter.clear > winter.rain && winter.rain > winter.fog, JSON.stringify(winter));
  assert.ok(winter.snow > 0);
  const summer = count(ALL, 7);
  assert.equal(summer.snow, undefined, JSON.stringify(summer));
  assert.deepEqual(Object.keys(count(["clear"], 7)), ["clear"]);
  assert.deepEqual(Object.keys(count(["snow"], 7)), ["clear"], "only snow out of season: clear");
  assert.equal(pickWeather(r, [], 5), "clear");
  assert.equal(pickWeather(r, ["rain", "bogus"], 5), "rain");
  const h = holdMinutes(() => 0.9999);
  assert.ok(h <= MAX_HOLD && holdMinutes(() => 0) === MIN_HOLD);
});

test("WMO codes to kinds (Open-Meteo weather_code)", () => {
  for (const c of [0, 1, 2, 3]) assert.equal(wmoKind(c), "clear");
  for (const c of [45, 48]) assert.equal(wmoKind(c), "fog");
  for (const c of [51, 55, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99]) assert.equal(wmoKind(c), "rain", String(c));
  for (const c of [71, 73, 75, 77, 85, 86]) assert.equal(wmoKind(c), "snow", String(c));
  for (const c of [4, 44, 100, -1, "x", null, 2.5]) assert.equal(wmoKind(c), null, String(c));
  assert.equal(wmoKind("61"), "rain", "a code as text");
  assert.deepEqual(KINDS, ALL);
});

test("service answers to data; broken answers to null", () => {
  assert.deepEqual(parseGeocode({ results: [{ name: "Bern", latitude: 46.948, longitude: 7.4474 }] }),
    { lat: 46.948, lon: 7.4474, name: "Bern" });
  assert.equal(parseGeocode({}), null);
  assert.equal(parseGeocode({ results: [] }), null);
  assert.equal(parseGeocode({ results: [{ latitude: "x", longitude: 1 }] }), null);
  assert.equal(parseGeocode(null), null);
  assert.deepEqual(parseForecast({ current: { time: "2026-11-13T12:00", weather_code: 63 } }), { code: 63, kind: "rain" });
  assert.deepEqual(parseForecast({ current: { weather_code: 0 } }), { code: 0, kind: "clear" });
  assert.equal(parseForecast({ current: { weather_code: 42 } }), null);
  assert.equal(parseForecast({ error: true, reason: "x" }), null);
  assert.equal(parseForecast(undefined), null);
});

test("URLs: place encoded, base without trailing slash, defaults", () => {
  assert.equal(geocodeUrl("http://127.0.0.1:9/", " Zürich "),
    "http://127.0.0.1:9/v1/search?name=Z%C3%BCrich&count=1&format=json");
  assert.equal(forecastUrl("http://x", 46.94801234, 7.4474),
    "http://x/v1/forecast?latitude=46.948&longitude=7.4474&current=weather_code");
  assert.match(geocodeUrl(null, "a"), /^https:\/\/geocoding-api\.open-meteo\.com\/v1\/search\?name=a/);
  assert.match(forecastUrl("", 1, 2), /^https:\/\/api\.open-meteo\.com\/v1\/forecast\?/);
});

test("available: a kind the theme lacks shows clear", () => {
  assert.equal(available("snow", ALL), "snow");
  assert.equal(available("snow", ["clear"]), "clear");
  assert.equal(available("rain", undefined), "clear");
});

// systems/daynight.js imports the app's "gpui-kit" (and through ui/world.js "gpui-base"), which do not exist in node
// (nothing here draws).
const STUBS = {
  "gpui-kit": "export const div = () => ({}); export const image = () => ({});",
  "gpui-base": "export const v_flex = () => ({}); export const h_flex = () => ({}); export const Input = () => ({}); export class InputState {}",
};
registerHooks({
  resolve(spec, ctx, next) {
    if (Object.prototype.hasOwnProperty.call(STUBS, spec)) {
      return { url: "data:text/javascript," + encodeURIComponent(STUBS[spec]), shortCircuit: true };
    }
    return next(spec, ctx);
  },
});
const DN = await import("../../mod/clankshire/src/systems/daynight.js");

/** Runs the system's logic tick every `stepS` seconds from local h0:m0 for `minutes`; -> the times (ms since start)
 * at which a drawn value (world.night or the dusk plane) changed and the times at which world.dirty was set. */
function simulate(h0, m0, minutes, stepS = 5) {
  const sys = Object.create(DN.default);
  sys.init({ emit() {} });
  const world = { mapId: "lager", theme: { id: "lager", daynight: { hours: { dawn: 6, day: 8, dusk: 19, night: 21 } } },
    settings: {}, errors: [], dirty: false, night: 0 };
  const start = new Date(2026, 10, 13, h0, m0, 0, 0).getTime();
  const changes = [], dirty = [];
  let last = null;
  for (let t = 0; t <= minutes * 60000; t += stepS * 1000) {
    world.dirty = false;
    sys.tick(world, start + t);
    const v = `${world.night}|${sys.dusk.shown}`;
    if (last !== null && v !== last) changes.push(t);
    if (world.dirty && t > 0) dirty.push(t);
    last = v;
  }
  return { changes, dirty };
}

/** Changes closer than `gapMs` to the one before belong to its group (a fade-in from EPS one tick later, the
 * removal FADE_MS after a fade-out): -> the start times of the groups. */
const groups = (ts, gapMs) => ts.filter((t, i) => i === 0 || t - ts[i - 1] > gapMs);

test("daynight: night and dusk come from one stepped blend and change on the same tick", () => {
  for (let b = 0; b <= 1; b += 0.01) {
    const ev = DN.levelsOf(b, true), mo = DN.levelsOf(b, false);
    assert.equal(ev.night, DN.quant(b));
    assert.equal(ev.dusk, 1 - Math.abs(2 * ev.night - 1));
    assert.equal(mo.dusk, 0);
  }
  assert.equal(DN.levelsOf(0.25, true).dusk, 0.5);
  assert.equal(DN.levelsOf(0.5, true).dusk, 1);
});

test("daynight: an evening (18:55-21:55) has 4 value steps per 30-minute transition, 7.5 minutes apart", () => {
  const { changes, dirty } = simulate(18, 55, 180);
  const g = groups(changes, DN.FADE_MS + 5000);
  assert.equal(g.length, 8, `value groups at ${g.map((t) => t / 60000 - 5)} min after 19:00`);
  const gaps = g.slice(1).map((t, i) => t - g[i]).filter((d) => d < 60 * 60000);
  for (const d of gaps) assert.ok(d >= 7.5 * 60000 - 5000, `two steps ${d / 1000} s apart`);
  // nothing in between: every redraw belongs to a step (no redraw from a running value of its own)
  assert.equal(groups(dirty, DN.FADE_MS + 5000).length, 8, `redraw groups at ${dirty.map((t) => t / 60000 - 5)}`);
  // the time spent in a 60-s fade: at most 4 fades per transition, i.e. at most 2 * 4 minutes of an evening
  assert.ok(changes.length <= 20, `${changes.length} changes`);
});

test("daynight: a quiet night and a quiet day change nothing", () => {
  assert.deepEqual(simulate(22, 0, 60).changes, []);
  assert.deepEqual(simulate(12, 0, 60).changes, []);
  // one redraw at the first tick after the start's jump second (the 60-s transition is declared from then on), no more
  assert.deepEqual(simulate(22, 0, 60).dirty, [5000]);
});
