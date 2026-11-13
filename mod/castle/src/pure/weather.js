// weather.js - choice and translation of the weather (package E1, Spec 04 §15). Pure: the caller passes time and seed.
//
//   KINDS                         ["clear", "rain", "fog", "snow"]
//   WEIGHTS                       weight of each kind for the random weather (snow only in WINTER months)
//   rng(seed)                     -> () => number in [0, 1): mulberry32, same seed gives the same sequence
//   pickWeather(r, kinds, month)  -> one of kinds (weighted; kinds the theme does not have never come); r() is used
//                                    once. month 1..12 (snow weight 0 outside WINTER). Without kinds: "clear"
//   holdMinutes(r)                -> minutes until the next change: MIN_HOLD..MAX_HOLD, r() used once
//   nextRandom(state, now, kinds, month) -> { kind, until, seed }: the random weather after `state`
//                                    ({ seed, kind, until } or null). A state still valid (now < until) comes back
//                                    unchanged; else a new kind and a new hold from the state's seed (the seed moves
//                                    on, so the sequence is fixed by the first seed)
//   wmoKind(code)                 -> kind of a WMO weather code (Open-Meteo "weather_code"), or null when unknown
//   geocodeUrl(base, place)       -> URL of the Open-Meteo geocoding search for a place (first hit)
//   forecastUrl(base, lat, lon)   -> URL of the Open-Meteo forecast with the current weather code
//   parseGeocode(json)            -> { lat, lon, name } of the first hit, or null
//   parseForecast(json)           -> { code, kind } of current.weather_code, or null
//   available(kind, kinds)        -> kind when the theme has it, else "clear" (a theme without snow shows clear)
// Real weather: no key, at most every REAL_EVERY_MS (Spec 04 §15); the service and the place come from the caller.

export const KINDS = ["clear", "rain", "fog", "snow"];
export const WEIGHTS = { clear: 6, rain: 2, fog: 1, snow: 1.5 };
export const WINTER = [11, 12, 1, 2, 3];
export const MIN_HOLD = 20;          // minutes (Spec 04 §15: a change every 20 to 90 minutes)
export const MAX_HOLD = 90;
export const REAL_EVERY_MS = 30 * 60 * 1000;
export const GEO_BASE = "https://geocoding-api.open-meteo.com";
export const API_BASE = "https://api.open-meteo.com";

export function rng(seed) {
  let a = (Number(seed) >>> 0) || 0x9e3779b9;
  return function next() {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function weightOf(kind, month) {
  if (kind === "snow" && WINTER.indexOf(month) < 0) return 0;
  return WEIGHTS[kind] || 0;
}

export function pickWeather(r, kinds, month) {
  const list = (Array.isArray(kinds) ? kinds : []).filter((k) => KINDS.indexOf(k) >= 0);
  const x = r();
  const total = list.reduce((s, k) => s + weightOf(k, month), 0);
  if (!list.length || total <= 0) return "clear";            // "clear" draws nothing, whatever the theme lists
  let acc = 0;
  for (const k of list) {
    acc += weightOf(k, month) / total;
    if (x < acc) return k;
  }
  for (let i = list.length - 1; i >= 0; i--) if (weightOf(list[i], month) > 0) return list[i];
  return list[0];
}

export function holdMinutes(r) {
  return MIN_HOLD + Math.floor(r() * (MAX_HOLD - MIN_HOLD + 1));
}

export function nextRandom(state, now, kinds, month) {
  if (state && Number.isFinite(state.until) && now < state.until && (kinds || []).indexOf(state.kind) >= 0) return state;
  const seed = state && Number.isFinite(state.seed) ? state.seed >>> 0 : 1;
  const r = rng(seed);
  const kind = pickWeather(r, kinds, month);
  const until = now + holdMinutes(r) * 60000;
  const nextSeed = Math.floor(r() * 4294967296) >>> 0;
  return { kind, until, seed: nextSeed };
}

export function wmoKind(code) {
  if (code == null || code === "" || typeof code === "boolean") return null;
  const c = Number(code);
  if (!Number.isInteger(c) || c < 0) return null;
  if (c <= 3) return "clear";
  if (c === 45 || c === 48) return "fog";
  if ((c >= 51 && c <= 67) || (c >= 80 && c <= 82) || (c >= 95 && c <= 99)) return "rain";
  if ((c >= 71 && c <= 77) || c === 85 || c === 86) return "snow";
  return null;
}

function trimBase(base) {
  return String(base || "").replace(/\/+$/, "");
}

export function geocodeUrl(base, place) {
  return `${trimBase(base || GEO_BASE)}/v1/search?name=${encodeURIComponent(String(place || "").trim())}&count=1&format=json`;
}

export function forecastUrl(base, lat, lon) {
  const f = (v) => String(Math.round(Number(v) * 1e4) / 1e4);
  return `${trimBase(base || API_BASE)}/v1/forecast?latitude=${f(lat)}&longitude=${f(lon)}&current=weather_code`;
}

export function parseGeocode(json) {
  const hit = json && Array.isArray(json.results) ? json.results[0] : null;
  if (!hit) return null;
  const lat = Number(hit.latitude), lon = Number(hit.longitude);
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return null;
  return { lat, lon, name: typeof hit.name === "string" ? hit.name : null };
}

export function parseForecast(json) {
  const cur = json && json.current;
  if (!cur || cur.weather_code == null) return null;
  const kind = wmoKind(cur.weather_code);
  return kind ? { code: Number(cur.weather_code), kind } : null;
}

export function available(kind, kinds) {
  return Array.isArray(kinds) && kinds.indexOf(kind) >= 0 ? kind : "clear";
}
