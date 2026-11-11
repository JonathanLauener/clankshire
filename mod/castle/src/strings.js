// strings.js - the texts of the user interface in the chosen language (Spec 02 §1, Spec 04 §18).
//
//   default export S      the live table: { <key>: text | (args) => text | { <key>: … } }. Always the same object;
//                         setLang() swaps its contents, so every holder (view.strings, ctx.strings, r.strings)
//                         reads the current language. Read texts when they are drawn, never keep one at load time.
//   setLang(lang) -> bool switches S to "en" or "de" (anything else: English); true when the language changed
//   getLang()     -> "en" | "de"   the language S holds now
//   langOf(v)     -> "en" | "de"   client.json "lang" as setLang reads it
//   merge(base, over)     a language over English, key by key (nested tables too): a missing key falls back
//   keyName(k, table = S) -> the name of a key as the user reads it: keyNames[k] ("space" -> "Space", "Leertaste"),
//                         else one letter in capitals ("e" -> "E"), else k as it is. Call it when drawing.
//   fmt(text, vars)       fills {name} placeholders of a text (Spec 04 §18) from vars; unknown ones stay as written
//   LANGS, DEFAULT_LANG
// The language comes from client.json "lang" (host/store.js default "en"); main.js applies it in every settle,
// so debug:set:lang:<en|de> (and later the settings menu, M1) take effect with the next redraw.
// Texts of the theme (activity words, place names, greetings, names) do not live here (Spec 01 §0).
import en from "./strings/en.js";
import de from "./strings/de.js";

export const LANGS = { en, de };
export const DEFAULT_LANG = "en";

const S = {};
let current = null;

function plain(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

export function merge(base, over) {
  if (!plain(base) || !plain(over)) return over === undefined ? base : over;
  const out = {};
  for (const k of Object.keys(base)) out[k] = Object.prototype.hasOwnProperty.call(over, k) ? merge(base[k], over[k]) : base[k];
  for (const k of Object.keys(over)) if (!(k in out)) out[k] = over[k];
  return out;
}

export function langOf(v) {
  return typeof v === "string" && Object.prototype.hasOwnProperty.call(LANGS, v) ? v : DEFAULT_LANG;
}

export function setLang(lang) {
  const l = langOf(lang);
  if (l === current) return false;
  const table = l === DEFAULT_LANG ? merge(en, {}) : merge(en, LANGS[l]);
  for (const k of Object.keys(S)) if (!(k in table)) delete S[k];
  Object.assign(S, table);
  current = l;
  return true;
}

export function getLang() {
  return current;
}

export function keyName(k, table = S) {
  const key = String(k ?? "");
  const n = table && table.keyNames ? table.keyNames[key] || table.keyNames[key.toLowerCase()] : null;
  if (typeof n === "string" && n) return n;
  return key.length === 1 ? key.toUpperCase() : key;
}

export function fmt(text, vars) {
  if (typeof text !== "string" || !vars || typeof vars !== "object") return text;
  return text.replace(/\{(\w+)\}/g, (m, k) => (Object.prototype.hasOwnProperty.call(vars, k) && vars[k] != null ? String(vars[k]) : m));
}

setLang(DEFAULT_LANG);

export default S;
