// spots.js - choose a work spot of a place kind (Spec 01 §4, §5; Spec 02 §6, §14).
//
//   pickSpot(map, kind, taken, from) -> { place, spot, at, face, map, kind, anim }
//   homeSpot(map, taken, from)       -> same shape with kind "home", or null without a home tile
//
// map:   a map from the manifest (places, homes, spawns, collision, collision_px, tile, optional `grid` from makeGrid,
//        optional `id`; without `grid` the tile grid of grid.gridOf),
//        or an array of the project's maps (main map first, then interiors; each with `id`).
// kind:  wanted place kind (theme.activity_places[activity]).
// taken: reserved tiles of OTHER figures (spots, waiting places, tiles of standing figures): anything with
//        has(key). Key "x,y" applies to every map; "<mapId>:x,y" (see spotKey) only to that map. With several
//        maps use the qualified form. The asking figure's own target must not be in it.
// from:  [x, y] (tile of the figure) or a figure-like object { tile, mapId, charId, home }.
// Result: place = place id or null, spot = index into place.spots or null, at = target tile, face = view
//         direction at the target or null (keep), map = map id of the target (null for a single map without id),
//         kind = place kind actually used ("home", "spawn" for the last fallbacks), anim = spot.anim or null.
// Order:
//   1. A place of `kind` with a free spot: on the figure's map first, nearest spot (Manhattan, then declaration
//      order); otherwise the first map in list order that has one (declaration order).
//   2. Places of `kind` exist but every spot is reserved: waiting place ("Ausweichplatz") = nearestFree next to
//      the nearest spot, never on a spot tile, facing the spot; spot = null.
//   3. No place of `kind` on any map (Spec 01 §5): the same with "campfire", then the home tile
//      (from.home or map.homes[charId]), then spawns.default (free tile next to it if reserved).
// Pure: no side effects.

import { gridOf as makeMapGrid, nearestFree, dirToward } from "./grid.js";

export function spotKey(at, mapId) {
  const k = at[0] + "," + at[1];
  return mapId != null && mapId !== "" ? mapId + ":" + k : k;
}

function isTile(t) {
  return Array.isArray(t) && t.length >= 2 && Number.isInteger(t[0]) && Number.isInteger(t[1]);
}

function idOf(m) {
  return m && m.id != null ? m.id : null;
}

function gridOf(m) {
  return m.grid && typeof m.grid.free === "function" ? m.grid : makeMapGrid(m);
}

function view(taken, mapId, avoid) {
  const has = taken && typeof taken.has === "function";
  return {
    has(k) {
      if (has && (taken.has(k) || (mapId != null && taken.has(mapId + ":" + k)))) return true;
      return !!(avoid && avoid[k]);
    },
  };
}

function fromInfo(from) {
  if (Array.isArray(from)) return { tile: isTile(from) ? from : null, mapId: null, charId: null, home: null };
  if (from && typeof from === "object") {
    const tile = isTile(from.tile) ? from.tile : isTile(from.at) ? from.at : null;
    return {
      tile,
      mapId: from.mapId != null ? from.mapId : from.map != null && typeof from.map !== "object" ? from.map : null,
      charId: from.charId != null ? from.charId : from.char != null ? from.char : null,
      home: isTile(from.home) ? from.home : null,
    };
  }
  return { tile: null, mapId: null, charId: null, home: null };
}

function dist(a, b) {
  return Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]);
}

function onMap(m, f) {
  return f.tile && (f.mapId == null || idOf(m) == null || f.mapId === idOf(m));
}

function inKind(order, kind, taken, f) {
  let first = null;
  for (const m of order) {
    const places = (Array.isArray(m.places) ? m.places : []).filter((p) => p && p.kind === kind);
    if (!places.length) continue;
    if (!first) first = { m, places };
    const v = view(taken, idOf(m));
    const near = onMap(m, f);
    let best = null, bestD = Infinity;
    for (const p of places) {
      const spots = Array.isArray(p.spots) ? p.spots : [];
      for (let i = 0; i < spots.length; i++) {
        const s = spots[i];
        if (!s || !isTile(s.at) || v.has(s.at[0] + "," + s.at[1])) continue;
        const d = near ? dist(f.tile, s.at) : 0;
        if (d < bestD) {
          best = { p, i, s };
          bestD = d;
        }
      }
    }
    if (best) {
      return {
        place: best.p.id != null ? best.p.id : null,
        spot: best.i,
        at: [best.s.at[0], best.s.at[1]],
        face: best.s.face || null,
        map: idOf(m),
        kind,
        anim: best.s.anim || null,
      };
    }
  }
  if (!first) return null;

  // Every spot is reserved: wait next to the place, never on a spot tile.
  const m = first.m;
  const avoid = {};
  for (const p of Array.isArray(m.places) ? m.places : []) {
    for (const s of p && Array.isArray(p.spots) ? p.spots : []) if (s && isTile(s.at)) avoid[s.at[0] + "," + s.at[1]] = true;
  }
  const anchors = [];
  for (const p of first.places) {
    const spots = (Array.isArray(p.spots) ? p.spots : []).filter((s) => s && isTile(s.at));
    if (spots.length) for (const s of spots) anchors.push({ p, at: s.at });
    else if (isTile(p.sign)) anchors.push({ p, at: p.sign });
  }
  if (onMap(m, f)) anchors.sort((a, b) => dist(f.tile, a.at) - dist(f.tile, b.at));
  const grid = gridOf(m);
  const v = view(taken, idOf(m), avoid);
  for (const a of anchors) {
    const at = nearestFree(grid, a.at, v, 6);
    if (at) {
      return { place: a.p.id != null ? a.p.id : null, spot: null, at, face: dirToward(at, a.at), map: idOf(m), kind, anim: null };
    }
  }
  return null;
}

function freeNear(m, at, taken) {
  const v = view(taken, idOf(m));
  return nearestFree(gridOf(m), at, v, 6);
}

function homeIn(order, taken, f) {
  for (const m of f.home ? [order[0]] : order) {
    if (!m) break;
    const home = f.home || (m.homes && f.charId != null && isTile(m.homes[f.charId]) ? m.homes[f.charId] : null);
    if (!home) continue;
    const at = freeNear(m, home, taken);
    if (at) return { place: null, spot: null, at, face: null, map: idOf(m), kind: "home", anim: null };
  }
  return null;
}

function ordered(map, f) {
  const maps = (Array.isArray(map) ? map : [map]).filter((m) => m && typeof m === "object");
  if (f.mapId != null) {
    const mine = maps.filter((m) => idOf(m) === f.mapId);
    if (mine.length) return mine.concat(maps.filter((m) => idOf(m) !== f.mapId));
  }
  return maps;
}

// Home tile of the character (from.home, else homes[charId] of the first map that has one), or a free tile
// next to it if it is reserved. null if the character has no home.
export function homeSpot(map, taken, from) {
  const f = fromInfo(from);
  return homeIn(ordered(map, f), taken, f);
}

export function pickSpot(map, kind, taken, from) {
  const f = fromInfo(from);
  const order = ordered(map, f);

  const chain = [];
  if (typeof kind === "string" && kind) chain.push(kind);
  if (chain.indexOf("campfire") < 0) chain.push("campfire");
  for (const k of chain) {
    const r = inKind(order, k, taken, f);
    if (r) return r;
  }

  const home = homeIn(order, taken, f);
  if (home) return home;

  // Default spawn of the main map.
  const main = order[0];
  const sp = main && main.spawns ? main.spawns.default : null;
  if (Array.isArray(sp) && Number.isInteger(sp[0]) && Number.isInteger(sp[1])) {
    const at = freeNear(main, [sp[0], sp[1]], taken) || [sp[0], sp[1]];
    return { place: null, spot: null, at, face: typeof sp[2] === "string" ? sp[2] : null, map: idOf(main), kind: "spawn", anim: null };
  }
  return {
    place: null, spot: null, at: f.tile ? [f.tile[0], f.tile[1]] : null, face: null,
    map: f.mapId != null ? f.mapId : idOf(main), kind: null, anim: null,
  };
}
