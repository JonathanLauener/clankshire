// themes.js - which theme the world shows (Spec 01 §0, package T1) and the switch between themes.
//
// Order (pure/theme.js pickTheme): world.json projects.<project>.theme (once a project is known), else the setting
// client.json "theme" (the default in the settings), else world.json "default_theme" of older files, else the
// content's default theme (manifest default_theme, content/defaults.json), else the base theme. A theme that does not
// exist is skipped and shown as an error in the dump (once per choice: again when it is chosen anew after another
// pick). debug:set:theme:<id> sets the setting for this run (debug.js). debug:set:project:<key> sets the current
// project for this run (world.projectKey, "<realm>:<space>" as in pure/ids.js; without a value or null: none) until
// the projects panel (C2) or the start menu (M2) set it; then world.json projects.<key>.theme applies. settle() calls
// sync(), so the switch takes effect at once:
//   - assets answer for the new theme (characters, maps, texts), skin from its colours and fonts, world.manifest and
//     the map cache renewed;
//   - the player stays on the same map and tile when the new theme has that map (and the tile is free there), else
//     goes to the default spawn of the new theme's start map; figures on maps the theme lacks are removed;
//   - the player's character: client.json "char", else the theme's player_character, else its fallback_character;
//   - the event "theme.changed" { theme, from, map } tells the systems.
//
//   createThemes(view) -> themes
//     pick()     -> { id, by, requested, unknown } (pure/theme.js pickTheme)
//     boot()     the picked theme before the start map is chosen (main.js boot)
//     sync()     switches when the pick changed (main.js settle); true when it switched
//     dump()     -> the dump field theme_info: id, name, chain, by, requested, unknown, available, default, base,
//                parts ({ part: theme id }, own or inherited), dialog_bg (for the player's tile), closeups and lines
//                (every character of the theme, current language), title, extra_name, switches
import { setMap, removeFigure } from "./state.js";
import { makeSkin } from "./ui/skin.js";
import { pickTheme } from "./pure/theme.js";

export function createThemes(view) {
  const T = { picked: null, switches: 0, reported: {} };

  // debug:set:project:<key> arrives as the client setting "project" (debug.js): it moves to world.projectKey
  T.takeProject = () => {
    const w = view.world, s = w.settings;
    if (!s || !Object.prototype.hasOwnProperty.call(s, "project")) return;
    const v = s.project;
    delete s.project;
    w.projectKey = v == null || v === "" || v === true ? null : String(v);
    w.dirty = true;
  };

  T.pick = () => {
    const w = view.world, A = view.assets;
    const wf = w.worldFile || {};
    return pickTheme({
      ids: A.themeIds(), project: w.projectKey, projects: wf.projects, settings: w.settings,
      legacy: wf.default_theme, defaultId: A.manifest.default_theme, baseId: A.manifest.base_theme,
    });
  };

  // an unknown id is reported once while it stays chosen (settle() asks every time); a pick without it forgets it,
  // so choosing it again reports it again
  T.report = (p) => {
    const now = {};
    for (const id of p.unknown || []) {
      now[id] = true;
      if (T.reported[id]) continue;
      view.error("theme", new Error(`unknown theme ${id} (themes: ${view.assets.themeIds().join(", ")})`));
    }
    T.reported = now;
  };

  T.install = (p) => {
    const w = view.world, A = view.assets;
    A.useTheme(p.id);
    w.theme = A.theme();
    w.themeId = w.theme.id;
    w.manifest = A.view();
    w.maps = {};
    view.skin = makeSkin(w.theme, view.units, A);
    T.picked = p;
    T.report(p);
  };

  T.boot = () => {
    T.takeProject();
    T.install(T.pick());
  };

  T.sync = () => {
    const w = view.world;
    if (!view.assets || !view.engine || !w.map) return false;
    T.takeProject();
    const p = T.pick();
    T.report(p);
    if (!p.id || p.id === w.themeId) {
      T.picked = p;
      return false;
    }
    T.apply(p);
    return true;
  };

  T.apply = (p) => {
    const w = view.world, A = view.assets, pl = w.player;
    const prev = w.themeId, prevMap = w.mapId;
    const tile0 = pl.tile ? [pl.tile[0], pl.tile[1]] : null, dir0 = pl.dir;
    T.install(p);
    for (const f of [...w.figures.values()]) if (!A.map(f.mapId)) removeFigure(w, f.id);
    pl.charId = w.settings.char || w.theme.player_character || w.theme.fallback_character;
    let mapId = prevMap && A.map(prevMap) ? prevMap : null;
    if (!mapId) mapId = [w.theme.map_template, ...A.mapIds()].find((id) => id && A.map(id));
    setMap(w, A, mapId);
    let tile = mapId === prevMap ? tile0 : null, dir = dir0;
    if (!tile || !w.map.grid.free(tile[0], tile[1])) {
      const s = (w.map.spawns && w.map.spawns.default) || [0, 0, "down"];
      tile = [s[0], s[1]];
      dir = s[2] || dir0;
    }
    view.player.teleport(tile, mapId, dir);
    view.engine.emit("theme.changed", { theme: w.themeId, from: prev, map: mapId });
    T.switches++;
    w.dirty = true;
  };

  T.dump = () => {
    const w = view.world, A = view.assets;
    if (!A || !w.theme) return null;
    const raw = A.manifest.themes[w.themeId] || {};
    const pl = w.player;
    const bg = pl.mapId ? A.dialogBackground(pl.mapId, pl.tile) : null;
    const closeups = {}, lines = {};
    for (const cid of A.charIds()) {
      const cu = A.closeup(cid);
      closeups[cid] = cu ? { source: cu.source, from: cu.from, size: cu.size, slots: Object.keys(cu.anims), factors: cu.factors.length } : null;
      lines[cid] = A.lines(cid);
    }
    const title = A.title();
    return {
      id: w.themeId, name: w.theme.name, chain: raw.chain || [w.themeId],
      by: T.picked ? T.picked.by : null, requested: T.picked ? T.picked.requested : null,
      unknown: T.picked ? T.picked.unknown : null,
      available: A.themeIds(), default: A.manifest.default_theme || null, base: A.manifest.base_theme || null,
      parts: A.parts(),
      dialog_bg: bg ? {
        map: pl.mapId, tile: pl.tile, source: bg.source, area: bg.area || null, from: bg.from || null,
        size: bg.pic ? bg.pic.size : null, file: bg.pic ? bg.pic.files[String(bg.pic.factors[0])] : null,
        color: bg.color || null,
      } : null,
      closeups, lines,
      title: { source: title.source, from: title.from || null },
      extra_name: A.extraName(1),
      switches: T.switches,
    };
  };

  return T;
}
