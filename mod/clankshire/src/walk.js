// walk.js - figures walk along paths: one native left/top transition per straight leg (Spec 02 §5, §6).
// The end of a leg is a one-shot job in the scheduler (engine.js), never a timer per frame.
//
//   walkTo(eng, fig, goal, speed)   -> true if a way was found. Computes the path with grid.findPath from the
//                                      figure's tile; a moving figure first stops at its next tile anchor and
//                                      then turns towards the goal. A standing figure already on the goal
//                                      arrives at once (true).
//   walkPath(eng, fig, path, speed) -> true if started. path in tiles, path[0] = the tile the figure stands on
//                                      (a moving figure is handed to walkTo with the last tile of the path);
//                                      a path of one tile = already there: arrives at once.
//   stopWalk(eng, fig)              -> the figure stops at the next tile anchor (motion.stopAtNextTile).
// eng: { world, assets, sched, emit, error } (engine.js). On arrival (also at once): anim = fig.restAnim or
// "idle", event figure.arrived.
// Grid and tile size are those of the figure's own map (fig.mapId), loaded from the manifest if that map was
// never shown (state.mapOf). A figure on a map the manifest does not know cannot walk: false, error recorded.
// fig.leg = { from, to, t0, dur, tile } is what the renderer draws (target leg.to, duration leg.dur).
import { findPath } from "./pure/grid.js";
import { legsFromPath, legDir, stopAtNextTile } from "./pure/motion.js";
import { setAnim, mapOf } from "./state.js";

function mapFor(eng, fig) {
  const id = fig.mapId || eng.world.mapId;
  const m = mapOf(eng.world, eng.assets || null, id);
  if (!m && eng.error) eng.error("walk", new Error(`figure ${fig.id}: unknown map ${id}`));
  return m;
}

function tileSize(eng, fig) {
  const m = mapFor(eng, fig);
  return m?.tile || 1;
}

function key(fig) {
  return `leg:${fig.id}`;
}

export function walkPath(eng, fig, path, speed) {
  if (fig.leg && path && path.length) return walkTo(eng, fig, path[path.length - 1], speed);   // moving: turn first
  if (!path || !path.length) return false;
  const now = Date.now();
  if (path.length === 1 && path[0][0] === fig.tile[0] && path[0][1] === fig.tile[1]) {
    eng.sched.cancel(key(fig));
    fig.after = null;
    fig.legs = [];
    arrive(eng, fig, now);
    return true;
  }
  const m = mapFor(eng, fig);
  if (!m) return false;
  const legs = legsFromPath(path, speed || fig.speed, m.tile || 1);
  eng.sched.cancel(key(fig));
  fig.after = null;
  if (!legs.length) return false;
  fig.path = path.map((t) => [t[0], t[1]]);
  fig.legs = legs;
  startLeg(eng, fig, now);
  return true;
}

export function walkTo(eng, fig, goal, speed) {
  if (!goal) return false;
  const m = mapFor(eng, fig);
  const grid = m && m.grid;
  if (!grid) return false;
  if (fig.leg) {
    // Turn at the next tile anchor: shorten the running leg, then walk on from there.
    const now = Date.now();
    const s = stopAtNextTile(fig.leg, now, tileSize(eng, fig));
    const path = findPath(grid, s.tile, goal);
    if (!path) return false;
    fig.legs = [];
    fig.leg = { from: posNow(fig, now), to: s.to, t0: now, dur: s.dur, tile: s.tile };
    fig.after = () => walkPath(eng, fig, path, speed);
    eng.sched.at(key(fig), now + s.dur, (t) => endLeg(eng, fig, t));
    eng.world.dirty = true;
    return true;
  }
  const path = findPath(grid, fig.tile, goal);
  if (!path) return false;
  return walkPath(eng, fig, path, speed);     // one tile: already there, arrives at once
}

export function stopWalk(eng, fig) {
  if (!fig.leg) return;
  const now = Date.now();
  const s = stopAtNextTile(fig.leg, now, tileSize(eng, fig));
  fig.legs = [];
  fig.after = null;
  fig.leg = { from: posNow(fig, now), to: s.to, t0: now, dur: s.dur, tile: s.tile };
  eng.sched.at(key(fig), now + s.dur, (t) => endLeg(eng, fig, t));
  eng.world.dirty = true;
}

function posNow(fig, now) {
  const l = fig.leg;
  if (!l) return [fig.pos[0], fig.pos[1]];
  const k = l.dur > 0 ? Math.max(0, Math.min(1, (now - l.t0) / l.dur)) : 1;
  return [l.from[0] + (l.to[0] - l.from[0]) * k, l.from[1] + (l.to[1] - l.from[1]) * k];
}

function startLeg(eng, fig, now) {
  const leg = fig.legs.shift();
  fig.leg = { from: [fig.pos[0], fig.pos[1]], to: leg.to, t0: now, dur: leg.dur, tile: leg.tile };
  fig.dir = legDir(fig.leg) || fig.dir;
  setAnim(fig, fig.walkAnim || "walk", now);
  eng.world.dirty = true;
  eng.sched.at(key(fig), now + leg.dur, (t) => endLeg(eng, fig, t));
}

function endLeg(eng, fig, now) {
  const leg = fig.leg;
  if (!leg) return;
  if (!fig.isPlayer && eng.world.figures.get(fig.id) !== fig) return;   // removed meanwhile
  const ts = tileSize(eng, fig);
  fig.steps += Math.round((Math.abs(leg.to[0] - fig.pos[0]) + Math.abs(leg.to[1] - fig.pos[1])) / ts);
  fig.pos = [leg.to[0], leg.to[1]];
  fig.tile = [leg.tile[0], leg.tile[1]];
  fig.leg = null;
  if (fig.legs.length) {
    startLeg(eng, fig, now);
    return;
  }
  const after = fig.after;
  fig.after = null;
  if (after && after()) return;
  arrive(eng, fig, now);
}

function arrive(eng, fig, now) {
  fig.path = [];
  setAnim(fig, fig.restAnim || "idle", now);
  eng.world.dirty = true;
  eng.emit("figure.arrived", { id: fig.id, map: fig.mapId, tile: [fig.tile[0], fig.tile[1]] });
}
