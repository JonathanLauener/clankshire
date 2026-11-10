// assets.js - the baked content (Spec 01 §7): build/manifest.json and the files it names.
// tools/castle install copies build/ to <appHome>/data/castle/build/; image() paths are relative to appHome.
//
//   loadManifest()          -> manifest object (async; throws with a readable message when missing)
//   makeAssets(manifest)    -> assets:
//     scales                build steps N that have files
//     file(rel)             path for image(): "data/castle/build/<rel>"
//     theme(id)             theme entry with `id` (unknown id -> first theme)
//     map(id)               map entry with `id`, or null
//     character(id, theme)  { id, name, role, tag_color, sprite, portrait, fallback }: a missing character
//                           or one without sprite gets the sprite of theme.fallback_character (Spec 01 §2)
//     sheet(sprite, N)      image path of the sprite sheet for N (null if the build has none)
//     sheetSize(sprite)     [w, h] of the sheet in drawing pixels (cols * cell, rows * cell)
//     chunks(map, layer, N) [{ file, x, y, w, h }] in drawing pixels, file ready for image()
//     propFile(prop, N)     image path of a prop strip for N
// Nothing here knows a picture size: every size comes from the manifest.
import { readTextFile, appHome } from "herdr";

export const BUILD = "data/castle/build";

export async function loadManifest() {
  const text = await readTextFile(`${appHome()}/${BUILD}/manifest.json`);
  if (text == null) throw new Error(`${BUILD}/manifest.json missing (run tools/castle build and install)`);
  const m = JSON.parse(text);
  if (!m || m.format !== 1) throw new Error("manifest.json: format is not 1");
  return m;
}

export function makeAssets(manifest) {
  const m = manifest || {};
  const themes = m.themes || {};
  const maps = m.maps || {};
  const chars = m.characters || {};
  const charCache = new Map();
  const A = {
    manifest: m,
    scales: (m.scales || []).map(Number).filter((n) => n >= 1),
    file: (rel) => (rel ? `${BUILD}/${rel}` : null),
    themeIds: () => Object.keys(themes),
    mapIds: () => Object.keys(maps),
    charIds: () => Object.keys(chars),
  };

  A.theme = (id) => {
    const key = id && themes[id] ? id : Object.keys(themes)[0];
    return key ? Object.assign({ id: key }, themes[key]) : { id: null, ui: {}, activity_places: {}, activity_words: {} };
  };

  A.map = (id) => (id && maps[id] ? Object.assign({ id }, maps[id]) : null);

  A.character = (id, theme) => {
    const fb = theme?.fallback_character || null;
    const key = `${id}|${fb}`;
    if (charCache.has(key)) return charCache.get(key);
    const own = chars[id] || null;
    const fallback = fb && chars[fb] ? chars[fb] : null;
    const hasSprite = (c) => !!(c && c.sprite && c.sprite.sheets && Object.keys(c.sprite.sheets).length);
    const spriteFrom = hasSprite(own) ? own : hasSprite(fallback) ? fallback : null;
    const out = {
      id,
      name: own?.name ?? id,
      role: own?.role ?? null,
      greeting: own?.greeting ?? null,
      tag_color: own?.tag_color ?? fallback?.tag_color ?? null,
      sprite: spriteFrom ? spriteFrom.sprite : null,
      portrait: (own && own.portrait) || (spriteFrom && spriteFrom.portrait) || null,
      fallback: !hasSprite(own),
      known: !!own,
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

  return A;
}
