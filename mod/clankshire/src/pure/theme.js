// theme.js - parts of a theme package (Spec 01 §0, package T1), pure: texts per language, which theme the world
// shows, the dialog background for a tile, the close-up slot, whole-factor fitting, the title picture.
// Every input is the baked manifest (tools/clankshire build): a theme entry has `from` ({ part: theme id }), maps and
// characters have `from` (the theme they come from), pictures are { size: [w, h], files: { <factor>: path } }.
//
//   LANGS, DEFAULT_LANG             "en" is the default and the substitute for every language
//   textOf(v, lang)       -> string  v: "…" (every language) or { en: "…", de: "…" }; lang, else en, else the first
//   tableOf(v, lang)      -> object  v: { en: { code: "…" }, de: {…} } (lang over en) or one table for all languages
//   fillN(template, n)    -> "Mercenary 3" from "Mercenary {n}"; a template without {n} gets " n" appended
//   linesOf(char, theme, lang) -> { greeting, ack: [] }: the character's lines in lang, else its English ones, else
//                                 (greeting only) its older field "greeting", else the theme's lines in lang, else the
//                                 theme's English ones (each key on its own)
//   pickAck(lines, k)     -> one of lines.ack (k: any whole number, e.g. a counter), or null
//   pickTheme(o)          -> { id, by, requested, unknown }: o = { ids, project, projects, settings, legacy,
//                            defaultId, baseId }; order: world.json projects[project].theme ("project"), client.json
//                            theme ("client"), world.json default_theme of older files ("world"), the content's
//                            default theme ("default"), the base theme ("base"), the first id ("first"). An id that
//                            does not exist is skipped and named in `unknown`. An entry with "auto": true (written on
//                            first sight by systems/projects.js, C2, not set up by the user) does not choose.
//   areaAt(areas, tile)   -> the first area whose rect [x, y, w, h] (tiles) holds the tile, or null
//   dialogBackground(map, tile, theme) -> { kind: "image", pic, source: "area" | "map" | "theme", area, from } or
//                            { kind: "color", color, source: "color" }: an area of the map, the map's dialog_bg,
//                            the theme's dialog.bg (own or inherited), the theme colour ui.colors.backdrop
//   closeupSlot(closeup, slot) -> the slot to show: slot if present, else dialog.idle (Spec 01 §0), else null
//   factorsOf(pic)        -> the whole factors a picture was baked at, ascending
//   fitInteger(size, box, factors) -> { k, w, h, x, y }: the largest factor whose picture fits into the box,
//                            centred (x, y may be negative when even the smallest factor is too big: centred crop);
//                            size and box in the same unit (device pixels for the dialog view), never distorted
//   dialogFit(o)          -> { k, by, bg, closeup, mismatch }: ONE whole factor for the whole dialog view (Spec 01 §7, issue #39).
//                            o = { bg: [w, h] | null, closeup: [w, h] | null, box: [w, h], bgFactors, closeupFactors,
//                            top }, sizes in drawing pixels of the pictures, box in device pixels. With a background
//                            picture it alone decides k: the largest of its factors with which it sticks out of the
//                            box by at most 12.5 % per axis (DIALOG_OVERFLOW; then centred and cropped, else it fits
//                            and stands centred on the backdrop colour); none: the smallest, centred crop. Without one
//                            the close-up decides (fitInteger: it fits whole; not even 1: centred crop).
//                            bg = { w, h, x, y, crop } in device pixels (null without picture); closeup = { w, h, y,
//                            clip_h, crop, k, baked } top aligned at `top` (device pixels, default 0) and cut at the
//                            bottom of the box (clip_h); its x is the layout's. The close-up uses k when it was baked
//                            at k (baked: true). When not (the build bakes close-ups to fewer factors than a small
//                            background needs, Spec 01 §7): k stays the background's and the close-up takes the largest
//                            factor it has below k (else its smallest), baked: false, mismatch: true on the result, so
//                            that the dump shows the contradiction instead of a silently smaller k for the view.
//   titleOf(theme, maps)  -> { kind: "image", pic, source: "title" | "dialog" | "map", from } or a colour: of the
//                            theme's title picture, its dialog background and the start map's dialog_bg the one from
//                            the nearest theme of the chain (own before inherited); within one theme in that order;
//                            without any picture the colour ui.colors.backdrop
//   MIN_TILES = 24, MIN_TILES_FLOOR = 8
//   minTilesOf(theme)     -> theme.json view.min_tiles (own or inherited, Spec 01 §5): how many tiles must fit across the
//                            window at least (host/units.js chooseN); a whole number >= 8, else MIN_TILES
export const LANGS = ["en", "de"];
export const DEFAULT_LANG = "en";

function isObj(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

export function textOf(v, lang) {
  if (typeof v === "string") return v;
  if (!isObj(v)) return "";
  for (const k of [lang, DEFAULT_LANG]) if (typeof v[k] === "string" && v[k]) return v[k];
  for (const k of Object.keys(v)) if (typeof v[k] === "string" && v[k]) return v[k];
  return "";
}

export function tableOf(v, lang) {
  if (!isObj(v)) return {};
  const perLang = LANGS.some((l) => isObj(v[l]));
  if (!perLang) return Object.assign({}, v);
  return Object.assign({}, isObj(v[DEFAULT_LANG]) ? v[DEFAULT_LANG] : {}, isObj(v[lang]) ? v[lang] : {});
}

export function fillN(template, n) {
  const t = typeof template === "string" && template ? template : "Agent {n}";
  return t.indexOf("{n}") >= 0 ? t.split("{n}").join(String(n)) : t + " " + n;
}

function linesIn(src, lang) {
  return isObj(src) && isObj(src[lang]) ? src[lang] : null;
}

export function linesOf(char, theme, lang) {
  // older files: one greeting for every language (character.json "greeting"), before the theme's greetings
  const legacy = char && typeof char.greeting === "string" && char.greeting ? { greeting: char.greeting } : null;
  const sources = [linesIn(char && char.lines, lang), linesIn(char && char.lines, DEFAULT_LANG), legacy,
    linesIn(theme && theme.lines, lang), linesIn(theme && theme.lines, DEFAULT_LANG)];
  let greeting = null, ack = [];
  for (const s of sources) {
    if (!s) continue;
    if (greeting == null && typeof s.greeting === "string" && s.greeting) greeting = s.greeting;
    if (!ack.length && Array.isArray(s.ack)) ack = s.ack.filter((x) => typeof x === "string" && x);
  }
  return { greeting, ack };
}

export function pickAck(lines, k) {
  const a = lines && Array.isArray(lines.ack) ? lines.ack : [];
  if (!a.length) return null;
  const i = Math.abs(Math.floor(Number(k) || 0)) % a.length;
  return a[i];
}

export function pickTheme(o) {
  const ids = Array.isArray(o && o.ids) ? o.ids : [];
  const has = (id) => typeof id === "string" && ids.indexOf(id) >= 0;
  const unknown = [];
  const entry = o && o.project != null && isObj(o.projects) && isObj(o.projects[o.project]) ? o.projects[o.project] : null;
  const project = entry && !entry.auto ? entry.theme : null;
  const tries = [[project, "project"], [o && o.settings ? o.settings.theme : null, "client"], [o ? o.legacy : null, "world"],
    [o ? o.defaultId : null, "default"], [o ? o.baseId : null, "base"], [ids[0], "first"]];
  let requested = null;
  for (const [id, by] of tries) {
    if (id == null || id === "") continue;
    if (requested == null && (by === "project" || by === "client" || by === "world")) requested = id;
    if (has(id)) return { id, by, requested, unknown: unknown.length ? unknown : null };
    if (by === "project" || by === "client" || by === "world") unknown.push(id);
  }
  return { id: null, by: null, requested, unknown: unknown.length ? unknown : null };
}

export function areaAt(areas, tile) {
  if (!Array.isArray(areas) || !Array.isArray(tile)) return null;
  for (const a of areas) {
    const r = a && a.rect;
    if (!Array.isArray(r) || r.length !== 4) continue;
    if (tile[0] >= r[0] && tile[0] < r[0] + r[2] && tile[1] >= r[1] && tile[1] < r[1] + r[3]) return a;
  }
  return null;
}

function hasPic(p) {
  return !!(p && p.files && Object.keys(p.files).length && Array.isArray(p.size));
}

function backdrop(theme) {
  const c = theme && theme.ui && theme.ui.colors;
  return (c && c.backdrop) || "#000000";
}

export function dialogBackground(map, tile, theme) {
  const from = (map && map.from) || null;
  const area = map ? areaAt(map.areas, tile) : null;
  if (area && hasPic(area.dialog_bg)) return { kind: "image", pic: area.dialog_bg, source: "area", area: area.id || null, from };
  if (map && hasPic(map.dialog_bg)) return { kind: "image", pic: map.dialog_bg, source: "map", area: null, from };
  const bg = theme && theme.dialog ? theme.dialog.bg : null;
  if (hasPic(bg)) {
    const f = theme.from && theme.from["dialog.bg"] ? theme.from["dialog.bg"] : theme.id || null;
    return { kind: "image", pic: bg, source: "theme", area: null, from: f };
  }
  return { kind: "color", color: backdrop(theme), source: "color", area: null, from: null };
}

export function closeupSlot(closeup, slot) {
  const anims = closeup && closeup.anims;
  if (!isObj(anims)) return null;
  if (slot && anims[slot]) return slot;
  return anims["dialog.idle"] ? "dialog.idle" : null;
}

export function factorsOf(pic) {
  const files = pic && pic.files;
  if (!isObj(files)) return [];
  return Object.keys(files).map(Number).filter((n) => n >= 1).sort((a, b) => a - b);
}

export function fitInteger(size, box, factors) {
  const ks = (Array.isArray(factors) && factors.length ? factors : [1]).slice().sort((a, b) => a - b);
  const w = size[0], h = size[1];
  let k = ks[0];
  for (const f of ks) if (w * f <= box[0] && h * f <= box[1]) k = f;
  return { k, w: w * k, h: h * k, x: Math.floor((box[0] - w * k) / 2), y: Math.floor((box[1] - h * k) / 2) };
}

export const DIALOG_OVERFLOW = 0.125;

function isSize(v) {
  return Array.isArray(v) && v.length >= 2 && v[0] > 0 && v[1] > 0;
}

function factorList(f) {
  const ks = (Array.isArray(f) ? f : []).map(Number).filter((n) => Number.isInteger(n) && n >= 1);
  return ks.length ? ks.sort((a, b) => a - b) : [1];
}

export function dialogFit(o) {
  const box = o && isSize(o.box) ? o.box : [1, 1];
  const bg = o && isSize(o.bg) ? o.bg : null;
  const cu = o && isSize(o.closeup) ? o.closeup : null;
  const bgKs = factorList(o && o.bgFactors);
  const cuKs = factorList(o && o.closeupFactors);
  const tol = o && typeof o.tol === "number" ? o.tol : DIALOG_OVERFLOW;
  const top = o && Number.isFinite(o.top) ? Math.max(0, Math.floor(o.top)) : 0;
  const out = { k: 1, by: "none", bg: null, closeup: null, mismatch: false };
  if (bg) {
    // The background alone decides (Spec 01 §7, #39); the close-up follows below.
    let k = null;
    for (const f of bgKs) if (bg[0] * f <= box[0] * (1 + tol) && bg[1] * f <= box[1] * (1 + tol)) k = f;
    if (k == null) k = bgKs[0];
    const w = bg[0] * k, h = bg[1] * k;
    out.k = k;
    out.by = "background";
    out.bg = { w, h, x: Math.floor((box[0] - w) / 2), y: Math.floor((box[1] - h) / 2), crop: w > box[0] || h > box[1] };
  } else if (cu) {
    out.k = fitInteger(cu, [box[0], Math.max(1, box[1] - top)], cuKs).k;
    out.by = "closeup";
  }
  if (cu) {
    const baked = cuKs.indexOf(out.k) >= 0;
    const kc = baked ? out.k : (cuKs.filter((f) => f < out.k).pop() || cuKs[0]);
    const w = cu[0] * kc, h = cu[1] * kc;
    const clip = Math.max(0, Math.min(h, box[1] - top));
    out.closeup = { w, h, y: top, clip_h: clip, crop: clip < h, k: kc, baked };
    out.mismatch = !baked;
  }
  return out;
}

export function titleOf(theme, maps) {
  const id = theme ? theme.id || null : null;
  const from = (theme && theme.from) || {};
  const chain = theme && Array.isArray(theme.chain) && theme.chain.length ? theme.chain : [id];
  const rank = (f) => (chain.indexOf(f) < 0 ? chain.length : chain.indexOf(f));
  const found = [];
  if (theme && hasPic(theme.title)) found.push({ pic: theme.title, source: "title", from: from.title || id });
  const bg = theme && theme.dialog ? theme.dialog.bg : null;
  if (hasPic(bg)) found.push({ pic: bg, source: "dialog", from: from["dialog.bg"] || id });
  const start = theme && maps ? maps[theme.map_template] : null;
  if (start && hasPic(start.dialog_bg)) found.push({ pic: start.dialog_bg, source: "map", from: start.from || null });
  if (!found.length) return { kind: "color", color: backdrop(theme), source: "color", from: null };
  let best = found[0];
  for (const c of found) if (rank(c.from) < rank(best.from)) best = c;
  return { kind: "image", pic: best.pic, source: best.source, from: best.from };
}

export const MIN_TILES = 24;
export const MIN_TILES_FLOOR = 8;

export function minTilesOf(theme) {
  const v = theme && isObj(theme.view) ? theme.view.min_tiles : undefined;
  return Number.isInteger(v) && v >= MIN_TILES_FLOOR ? v : MIN_TILES;
}
