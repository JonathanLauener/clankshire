// assets.js - the baked content (Spec 01 §7): build/manifest.json and the files it names, one theme at a time.
// build/manifest.json is an index; each theme entry is a file of its own (theme_files, T5: readTextFile returns at
// most 1 MiB). loadManifest() reads them all and hands on the one object (pure/manifest.js assemble).
// tools/clankshire install copies build/ to <appHome>/data/clankshire/build/; image() paths are relative to appHome.
// The manifest holds every theme resolved against its chain (extends): characters, maps, settings and `from` (which
// theme each part comes from). makeAssets() starts on the content's default theme; src/themes.js picks the theme of
// the world (Spec 01 §0) and calls useTheme(). Texts of the theme follow the interface language (strings.js
// getLang(), English as substitute): names, roles, map and place names, activity words, lines, extra_name.
//
//   loadManifest()          -> manifest object, every theme under `themes` (async; throws with a readable message
//                           naming the file when the index or a theme file is missing or broken)
//   makeAssets(manifest)    -> assets:
//     scales                build steps N that have files
//     file(rel)             path for image(): "data/clankshire/build/<rel>"
//     themeIds()            every theme of the manifest
//     useTheme(id)          switches to theme id (unknown: the default theme, else the base theme, else the first);
//                           returns the id used. map(), character(), mapIds(), charIds() then answer for it
//     themeId()             the current theme
//     theme(id?)            theme entry with `id` (default: the current one); `name`, `activity_words` and `extra_name`
//                           read in the current language (getters)
//     view()                { format, scales, maps, characters, themes } of the current theme, for world.manifest
//                           (state.js reads maps from it)
//     map(id)               map entry with `id` (current theme), or null; `name` and places[].name in the current
//                           language (getters, so a cached map follows a language switch)
//     character(id, theme?) { id, name, role, greeting, tag_color, sprite, portrait, closeup, fallback, known, from }:
//                           a character the theme lacks gets the sprite of theme.fallback_character (Spec 01 §2)
//     sheet(sprite, N)      image path of the sprite sheet for N (null if the build has none)
//     sheetSize(sprite)     [w, h] of the sheet in drawing pixels (cols * cell, rows * cell)
//     chunks(map, layer, N) [{ file, x, y, w, h }] in drawing pixels, file ready for image()
//     propFile(prop, N)     image path of a prop strip for N
//   Parts of the dialog view and the start menu (B3, M2), every picture as
//   { size: [w, h] drawing pixels, files: { <factor>: path for image() }, factors: [1, 2, …] }; fit it with
//   fitInteger(pic.size times the device pixels per drawing pixel … see pure/theme.js) and take files[k]:
//     text(v, lang?)        a theme text ("…" or { en, de }) in lang (default: the interface language)
//     lines(charId, lang?)  { greeting, ack: [] } (character, else theme; language, else English)
//     ack(charId, k, lang?) one acknowledgement sentence (k: a counter), or null
//     extraName(n, lang?)   name of the n-th extra figure ("Mercenary 3"; default "Agent n")
//     activityWord(activity, lang?)   word of a fixed activity (code, read, …) or the activity itself
//     dialogBackground(mapId, tile)   { kind: "image", pic, source: "area"|"map"|"theme", area, from } or
//                           { kind: "color", color, source: "color" } for the tile the player stands on
//     closeup(charId)       { size, source: "closeup"|"sprite", from, anims: { <slot>: { frames, fps, loop, files } },
//                           factors } or null; source "sprite": the idle frames of the sprite (Spec 01 §0 substitute)
//     closeupSlot(charId, slot)   the slot to play (slot, else dialog.idle)
//     dialogFrame("box"|"bubble") { size, border: [l, t, r, b], files, factors } or null (then draw from ui.colors)
//     title()               { kind: "image", pic, source: "title"|"dialog"|"map", from } or a colour (M2)
//     parts()               { <part>: <theme id> } of the current theme: own or inherited (dump)
// Nothing here knows a picture size: every size comes from the manifest.
import { readTextFile, appHome } from "herdr";
import { getLang } from "../strings.js";
import {
  textOf, tableOf, fillN, linesOf, pickAck, dialogBackground as bgFor, closeupSlot as slotOf, factorsOf, titleOf,
} from "../pure/theme.js";
import { assemble } from "../pure/manifest.js";

export const BUILD = "data/clankshire/build";
export { fitInteger } from "../pure/theme.js";

export async function loadManifest() {
  const text = await readTextFile(`${appHome()}/${BUILD}/manifest.json`);
  if (text == null) throw new Error(`${BUILD}/manifest.json missing (run tools/clankshire build and install)`);
  const index = JSON.parse(text);
  if (!index || index.format !== 1) throw new Error("manifest.json: format is not 1");
  const m = await assemble(index, (rel) => readTextFile(`${appHome()}/${BUILD}/${rel}`));
  if (!m.themes || !Object.keys(m.themes).length) throw new Error("manifest.json: no themes (run tools/clankshire build)");
  return m;
}

function langOr(lang) {
  return typeof lang === "string" && lang ? lang : getLang() || "en";
}

export function makeAssets(manifest) {
  const m = manifest || {};
  const themes = m.themes || {};
  let cur = null;
  let maps = {};
  let chars = {};
  const charCache = new Map();
  const A = {
    manifest: m,
    scales: (m.scales || []).map(Number).filter((n) => n >= 1),
    file: (rel) => (rel ? `${BUILD}/${rel}` : null),
    themeIds: () => Object.keys(themes),
    mapIds: () => Object.keys(maps),
    charIds: () => Object.keys(chars),
  };

  A.useTheme = (id) => {
    const ids = Object.keys(themes);
    const key = [id, m.default_theme, m.base_theme, ids[0]].find((k) => k && themes[k]) || null;
    cur = key;
    maps = key ? themes[key].maps || {} : {};
    chars = key ? themes[key].characters || {} : {};
    charCache.clear();
    return key;
  };

  A.themeId = () => cur;

  A.theme = (id) => {
    const key = id && themes[id] ? id : cur;
    const raw = key ? themes[key] : null;
    if (!raw) return { id: null, ui: {}, activity_places: {}, activity_words: {}, from: {}, dialog: {} };
    const t = {};
    for (const k of Object.keys(raw)) {
      if (k === "characters" || k === "maps" || k === "name" || k === "activity_words" || k === "extra_name") continue;
      t[k] = raw[k];
    }
    t.id = key;
    Object.defineProperty(t, "name", { enumerable: true, get: () => textOf(raw.name, langOr()) || key });
    Object.defineProperty(t, "activity_words", { enumerable: true, get: () => tableOf(raw.activity_words, langOr()) });
    Object.defineProperty(t, "extra_name", { enumerable: true, get: () => textOf(raw.extra_name, langOr()) || "Agent {n}" });
    t.raw = raw;
    return t;
  };

  const named = (obj, rawName, fallback) => {
    Object.defineProperty(obj, "name", { enumerable: true, configurable: true, get: () => textOf(rawName, langOr()) || fallback });
    return obj;
  };

  A.map = (id) => {
    const raw = id ? maps[id] : null;
    if (!raw) return null;
    const out = {};
    for (const k of Object.keys(raw)) if (k !== "name" && k !== "places" && k !== "areas") out[k] = raw[k];
    out.id = id;
    named(out, raw.name, id);
    out.places = (raw.places || []).map((p) => {
      const q = {};
      for (const k of Object.keys(p)) if (k !== "name") q[k] = p[k];
      return named(q, p.name, p.id);
    });
    out.areas = (raw.areas || []).map((a) => {
      const q = {};
      for (const k of Object.keys(a)) if (k !== "name") q[k] = a[k];
      return named(q, a.name, a.id);
    });
    return out;
  };

  A.view = () => {
    const vm = {};
    for (const id of Object.keys(maps)) vm[id] = A.map(id);
    return { format: m.format, scales: m.scales, maps: vm, characters: chars, themes, theme: cur };
  };

  const hasSprite = (c) => !!(c && c.sprite && c.sprite.sheets && Object.keys(c.sprite.sheets).length);

  A.character = (id, theme) => {
    const fb = (theme && theme.fallback_character) || (themes[cur] && themes[cur].fallback_character) || null;
    const lang = langOr();
    const key = `${cur}|${id}|${fb}|${lang}`;
    if (charCache.has(key)) return charCache.get(key);
    const own = chars[id] || null;
    const fallback = fb && chars[fb] ? chars[fb] : null;
    const spriteFrom = hasSprite(own) ? own : hasSprite(fallback) ? fallback : null;
    const lines = linesOf(own, themes[cur], lang);
    const out = {
      id,
      name: own ? textOf(own.name, lang) || id : id,
      role: own && own.role != null ? textOf(own.role, lang) || null : null,
      greeting: lines.greeting,
      tag_color: own?.tag_color ?? fallback?.tag_color ?? null,
      sprite: spriteFrom ? spriteFrom.sprite : null,
      portrait: (own && own.portrait) || (spriteFrom && spriteFrom.portrait) || null,
      closeup: (own && own.closeup) || (fallback && fallback.closeup) || null,
      fallback: !own || !!own.fallback || !hasSprite(own),
      known: !!own,
      from: own ? own.from || cur : null,
    };
    charCache.set(key, out);
    return out;
  };

  A.sheet = (sprite, N) => A.file(sprite?.sheets?.[String(N)]);

  A.sheetSize = (sprite) => {
    const cell = sprite?.cell || [1, 1];
    return [cell[0] * (sprite?.cols || 1), cell[1] * (sprite?.rows || 1)];
  };

  A.chunks = (map, layer, N) => {
    const list = map?.chunks?.[String(N)]?.[layer] || [];
    return list.map((c) => ({ file: A.file(c.file), x: c.x, y: c.y, w: c.w, h: c.h }));
  };

  A.propFile = (prop, N) => A.file(prop?.files?.[String(N)]);

  // ---- parts of the dialog view and the start menu ------------------------------------------------------------
  const pic = (p) => {
    if (!p || !p.files) return null;
    const files = {};
    for (const k of Object.keys(p.files)) files[k] = A.file(p.files[k]);
    return { size: p.size, files, factors: factorsOf(p) };
  };

  A.text = (v, lang) => textOf(v, langOr(lang));

  A.lines = (charId, lang) => linesOf(chars[charId] || null, themes[cur], langOr(lang));

  A.ack = (charId, k, lang) => pickAck(A.lines(charId, lang), k);

  A.extraName = (n, lang) => fillN(textOf(themes[cur] && themes[cur].extra_name, langOr(lang)), n);

  A.activityWord = (activity, lang) => {
    const t = tableOf(themes[cur] && themes[cur].activity_words, langOr(lang));
    return t[activity] || activity;
  };

  A.dialogBackground = (mapId, tile) => {
    const r = bgFor(maps[mapId] || null, tile, themes[cur] || null);
    return r.kind === "image" ? Object.assign({}, r, { pic: pic(r.pic) }) : r;
  };

  A.closeup = (charId) => {
    const c = A.character(charId);
    const cu = c.closeup;
    if (!cu || !cu.anims) return null;
    const anims = {};
    for (const slot of Object.keys(cu.anims)) {
      const a = cu.anims[slot];
      const files = {};
      for (const k of Object.keys(a.files || {})) files[k] = A.file(a.files[k]);
      anims[slot] = Object.assign({}, a, { files });
    }
    const first = cu.anims["dialog.idle"] || cu.anims[Object.keys(cu.anims)[0]];
    return { size: cu.size, source: cu.source, from: cu.from || null, anims, factors: factorsOf(first) };
  };

  A.closeupSlot = (charId, slot) => slotOf(A.character(charId).closeup, slot);

  A.dialogFrame = (which) => {
    const d = themes[cur] && themes[cur].dialog ? themes[cur].dialog[which] : null;
    const p = pic(d);
    return p ? Object.assign(p, { border: d.border }) : null;
  };

  A.title = () => {
    const r = titleOf(themes[cur] || null, maps);
    return r.kind === "image" ? Object.assign({}, r, { pic: pic(r.pic) }) : r;
  };

  A.parts = () => Object.assign({}, (themes[cur] && themes[cur].from) || {});

  A.useTheme(m.default_theme);
  return A;
}
