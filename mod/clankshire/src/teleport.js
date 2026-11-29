// teleport.js - where G puts the player and where the waypoint points (Spec 04 §4, §2; package B4).
// No drawing, no Herdr calls: the system notices (systems/notices.js) carries the plan out.
//
//   figureOf(world, address)            -> the figure of that agent (any map of the current project) or null
//   standTile(world, fig)               -> the tile the figure stands on, or the tile its walk ends on
//   doorTiles(map)                      -> Set "x,y" of every portal tile of the map (doors and gates)
//   takenTiles(world, mapId, skip)      -> Set "x,y" of the tiles other figures of that map stand on or walk to
//   besideTile(map, at, from, taken)    -> the free tile next to `at` (four neighbours: never blocked, never a portal,
//                                          never taken), the one nearest to `from` (the player, same map) first, else in
//                                          the order below, left, right, above; none free: the nearest free tile within
//                                          three steps (grid.nearestFree), else null
//   faceTo(from, to)                    -> "up" | "down" | "left" | "right": the view from tile `from` to tile `to`
//   teleportPlan(world, assets, address, now)
//                                       -> { ok: true, map, tile, dir, pos, fig } next to the agent's figure, over maps
//                                          and interiors of the project; or { ok: false, why, project }: why
//                                          "no_agent", "other_project" (travel first: event project.travel, C2),
//                                          "no_figure", "no_tile"
//   agentName(world, assets, address)   -> the name the user knows the agent by: its figure's name, the extra figure's
//                                          name, the character of the assignment (world.cast, every project), the
//                                          clankshire.char label, the task, else the address
//   doorToward(world, assets, from, to) -> the first door portal of map `from` on the way to map `to` (breadth-first
//                                          over door portals of the manifest's maps), or null
import { mapOf, posOf, mapTile } from "./state.js";
import { nearestFree } from "./pure/grid.js";
import { tileCenter, tileAt } from "./pure/motion.js";

const NEIGHBOURS = [[0, 1], [-1, 0], [1, 0], [0, -1]];      // below, left, right, above

function isTile(t) {
  return Array.isArray(t) && t.length >= 2 && Number.isInteger(t[0]) && Number.isInteger(t[1]);
}

export function figureOf(world, address) {
  if (address == null) return null;
  for (const f of world.figures.values()) if (f.agentId === address) return f;
  const ag = (world.agents || []).find((a) => a.address === address);
  if (ag) for (const f of world.figures.values()) if (f.agentId === ag.id) return f;
  return null;
}

export function standTile(world, fig) {
  if (fig.leg) {
    const legs = Array.isArray(fig.legs) ? fig.legs : [];
    const last = legs.length ? legs[legs.length - 1] : fig.leg;
    if (last && isTile(last.tile)) return [last.tile[0], last.tile[1]];
    return tileAt(mapTile(world, fig.mapId), fig.leg.to);
  }
  return [fig.tile[0], fig.tile[1]];
}

export function doorTiles(map) {
  const out = new Set();
  for (const p of (map && map.portals) || []) if (p && isTile(p.at)) out.add(p.at[0] + "," + p.at[1]);
  return out;
}

export function takenTiles(world, mapId, skip) {
  const out = new Set();
  for (const f of world.figures.values()) {
    if (f === skip || f.mapId !== mapId) continue;
    out.add(f.tile[0] + "," + f.tile[1]);
    const t = standTile(world, f);
    out.add(t[0] + "," + t[1]);
  }
  return out;
}

export function besideTile(map, at, from, taken) {
  const grid = map && map.grid;
  if (!grid || !isTile(at)) return null;
  const doors = doorTiles(map);
  const busy = taken || new Set();
  const ok = (x, y) => grid.free(x, y) && !doors.has(x + "," + y) && !busy.has(x + "," + y);
  const cands = NEIGHBOURS.map(([dx, dy], i) => ({ t: [at[0] + dx, at[1] + dy], i })).filter((c) => ok(c.t[0], c.t[1]));
  if (cands.length) {
    if (isTile(from)) {
      const d = (t) => Math.abs(t[0] - from[0]) + Math.abs(t[1] - from[1]);
      cands.sort((a, b) => d(a.t) - d(b.t) || a.i - b.i);
    }
    return cands[0].t;
  }
  const block = new Set(busy);
  block.add(at[0] + "," + at[1]);
  for (const k of doors) block.add(k);
  return nearestFree(grid, at, block, 3);
}

export function faceTo(from, to) {
  const dx = to[0] - from[0], dy = to[1] - from[1];
  if (Math.abs(dx) > Math.abs(dy)) return dx < 0 ? "left" : "right";
  return dy < 0 ? "up" : "down";
}

export function teleportPlan(world, assets, address, now) {
  const ag = (world.agents || []).find((a) => a.address === address) || null;
  if (!ag) return { ok: false, why: "no_agent", project: null };
  const fig = figureOf(world, address);
  if (!fig) {
    const other = world.projectKey != null && ag.project != null && ag.project !== world.projectKey;
    return { ok: false, why: other ? "other_project" : "no_figure", project: ag.project ?? null };
  }
  const map = mapOf(world, assets || null, fig.mapId);
  if (!map) return { ok: false, why: "no_tile", project: ag.project ?? null };
  const at = standTile(world, fig);
  const pl = world.player;
  const from = pl.mapId === fig.mapId ? tileAt(map.tile || 1, posOf(pl, now)) : null;
  const tile = besideTile(map, at, from, takenTiles(world, fig.mapId, fig));
  if (!tile) return { ok: false, why: "no_tile", project: ag.project ?? null };
  return { ok: true, map: fig.mapId, tile, dir: faceTo(tile, at), pos: tileCenter(map.tile || 1, tile), fig: fig.id, at };
}

export function doorToward(world, assets, from, to) {
  if (!from || !to || from === to) return null;
  const prev = { [from]: null };
  const queue = [from];
  for (let head = 0; head < queue.length; head++) {
    const id = queue[head];
    const m = mapOf(world, assets || null, id);
    for (const p of (m && m.portals) || []) {
      if (!p || p.kind === "gate" || !p.to || !isTile(p.at) || p.to in prev) continue;
      prev[p.to] = { from: id, portal: p };
      if (p.to === to) {
        let step = prev[p.to];
        while (step.from !== from) step = prev[step.from];
        return step.portal;
      }
      queue.push(p.to);
    }
  }
  return null;
}

export function agentName(world, assets, address) {
  const A = assets;
  const fig = figureOf(world, address);
  if (fig && fig.name) return fig.name;
  if (fig) return (A && A.character(fig.charId, world.theme).name) || fig.charId;
  const cast = world.cast || {};
  const ex = cast.extras && cast.extras[address];
  if (ex) return A ? A.extraName(ex.n) : ex.name || address;
  const ag = (world.agents || []).find((a) => a.address === address) || null;
  const char = (cast.byAddress && cast.byAddress[address]) || (ag && ag.char) || null;
  if (char && A) return A.character(char, world.theme).name || char;
  return (ag && ag.task) || String(address);
}
