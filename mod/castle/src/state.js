// state.js - the World object (Spec 02 §3) and its figures. Only the main view changes it (systems through ctx).
//
//   createWorld()                    -> world (empty; main.js fills it after the manifest is loaded)
//   setMap(world, assets, mapId)     -> true if the map exists; sets world.mapId/world.map (+ grid, cached; the
//                                       grid has the cells of collision_px, pure/grid.js gridOf)
//   mapOf(world, assets, mapId)      -> map entry with `id` and `grid` (cached), or null. Loads any map of the
//                                       manifest, not only the shown one: through assets.map, or without assets
//                                       from world.manifest. Figures of every map use the grid and tile size of
//                                       THEIR map (world.figures holds the figures of all maps, Spec 02 §3).
//   mapTile(world, mapId)            -> tile size of that map; throws for a map the manifest does not know
//   makeFigure(world, spec)          -> Figure (Spec 02 §3) standing on spec.tile of spec.mapId (default: the
//                                       shown map); throws for an unknown map
//   addFigure(world, fig) / removeFigure(world, id)
//   posOf(fig, now)                  -> [px, py] where the figure is now (drawing pixels of the anchor)
//   targetOf(fig)                    -> [px, py] where its transition goes (leg end, else pos)
//   tileOf(world, fig, now)          -> [x, y] tile of the current position (throws for an unknown map)
//   setAnim(fig, slot, now)          -> changes the slot; `since` restarts only on a real change
//   placePlayer(world, tile, dir, mapId)
// Positions are drawing pixels of the anchor point (motion.tileCenter: bottom centre of the tile).
import { gridOf } from "./pure/grid.js";
import { tileCenter, tileAt, posAt } from "./pure/motion.js";

export function createWorld() {
  return {
    now: Date.now(),
    mapId: null,
    map: null,
    maps: {},                 // map id -> map with grid (cache)
    projectKey: null,
    player: {
      id: "player", charId: null, mapId: null, tile: [0, 0], pos: [0, 0], dir: "down", leg: null,
      speed: 4.5, anim: "idle", since: 0, steps: 0, isPlayer: true,
    },
    figures: new Map(),
    agents: [],
    mode: "walk",
    panel: null,              // { id, args } of the open panel
    overlay: null,            // terminal overlay (package B3)
    notices: [],
    filter: null,
    settings: {},             // client.json merged with defaults, plus debug overrides
    theme: null,
    themeId: null,
    manifest: null,
    errors: [],
    night: 0,                 // 0 = day, 1 = night: opacity of the night layers (package E1)
    camera: { x: 0, y: 0 },   // top-left of the view in drawing pixels (last render)
    hints: [],                // key hints for the HUD (package A4)
    hide: {},                 // debug: layers not drawn ({ hud: true, tags: true })
    dirty: false,             // something visible changed: the main view calls cx.notify()
  };
}

export function mapOf(world, assets, mapId) {
  if (!mapId) return null;
  if (world.maps[mapId]) return world.maps[mapId];
  const m = assets ? assets.map(mapId) : manifestMap(world, mapId);
  if (!m) return null;
  m.grid = gridOf(m);                // tile grid plus the cells of collision_px (Spec 01 §4)
  world.maps[mapId] = m;
  return m;
}

function manifestMap(world, mapId) {
  const e = world.manifest && world.manifest.maps ? world.manifest.maps[mapId] : null;
  return e ? Object.assign({ id: mapId }, e) : null;
}

export function setMap(world, assets, mapId) {
  const m = mapOf(world, assets, mapId);
  if (!m) return false;
  world.mapId = mapId;
  world.map = m;
  world.dirty = true;
  return true;
}

export function makeFigure(world, spec) {
  const tile = spec.tile ? [spec.tile[0], spec.tile[1]] : [0, 0];
  const mapId = spec.mapId ?? world.mapId;
  const size = mapTile(world, mapId);
  return {
    id: spec.id,
    charId: spec.charId,
    agentId: spec.agentId ?? null,
    name: spec.name ?? null,
    mapId,
    tile,
    pos: tileCenter(size, tile),
    leg: null,
    legs: [],
    path: [],
    dir: spec.dir || "down",
    anim: spec.anim || "idle",
    frame: 0,
    state: spec.state || "home",
    goal: null,
    spot: null,
    bubble: null,
    dim: false,
    since: world.now,
    speed: spec.speed ?? 3,
    steps: 0,
    test: !!spec.test,
  };
}

export function mapTile(world, mapId) {
  const id = mapId || world.mapId;
  const m = mapOf(world, null, id);
  if (!m) throw new Error(`unknown map ${id}`);
  return m.tile || 1;
}

export function addFigure(world, fig) {
  world.figures.set(fig.id, fig);
  world.dirty = true;
  return fig;
}

export function removeFigure(world, id) {
  const ok = world.figures.delete(id);
  if (ok) world.dirty = true;
  return ok;
}

export function posOf(fig, now) {
  if (!fig.leg) return fig.pos;
  const p = posAt(fig.leg, now);
  return [p.x, p.y];
}

export function targetOf(fig) {
  return fig.leg ? fig.leg.to : fig.pos;
}

export function tileOf(world, fig, now) {
  return tileAt(mapTile(world, fig.mapId), posOf(fig, now));
}

export function setAnim(fig, slot, now) {
  if (fig.anim !== slot) {
    fig.anim = slot;
    fig.since = now;
  }
}

export function placePlayer(world, tile, dir, mapId) {
  const p = world.player;
  if (mapId) p.mapId = mapId;
  p.tile = [tile[0], tile[1]];
  p.pos = tileCenter(mapTile(world, p.mapId), p.tile);
  p.leg = null;
  if (dir) p.dir = dir;
  p.anim = "idle";
  world.dirty = true;
}
