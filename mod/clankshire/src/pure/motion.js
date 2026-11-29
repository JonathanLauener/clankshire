// motion.js - movement over time (Spec 02 §3, §6, §14).
//
// Units: paths are in TILES, legs are in DRAWING PIXELS (Zeichenpixel) of the figure's anchor point.
// The anchor of a tile is its bottom centre: tileCenter(tile, [x, y]) = [x*tile + floor(tile/2), y*tile + tile - 1]
// (the last pixel row inside the tile; a sprite drawn at pos - anchor stands with its feet on that row).
//
//   tileCenter(tile, [x, y])               -> [px, py]
//   tileAt(tile, [px, py])                 -> [x, y]  tile that contains a drawing-pixel point (inverse of tileCenter)
//   legsFromPath(path, tilesPerSec, tile)  -> [{ from:[px,py], to:[px,py], dur, tile:[x,y] }]
//       One leg per straight piece of the path (consecutive steps in the same direction are merged).
//       dur in ms = tiles / tilesPerSec * 1000 (not rounded). `tile` is the tile where the leg ends.
//       The caller sets leg.t0 when the leg starts. A path with fewer than two tiles gives [].
//   posAt(leg, now)                        -> { x, y, done }  linear in time, clamped to the leg
//   stopAtNextTile(leg, now, tile)         -> { to:[px,py], dur, tile:[x,y] }
//       The player let go of the key: the new target is the next tile anchor in the walking direction at the
//       same speed (never beyond leg.to). Exactly on an anchor: dur 0. Finished leg: leg.to with dur 0.
//   legDir(leg)                            -> "down" | "left" | "right" | "up" | null
// Pure: no imports outside pure/, no side effects, time is always an argument.

const EPS = 1e-6;

export function tileCenter(tile, at) {
  return [at[0] * tile + Math.floor(tile / 2), at[1] * tile + tile - 1];
}

export function tileAt(tile, p) {
  return [Math.floor(p[0] / tile), Math.floor(p[1] / tile)];
}

function sign(v) {
  return v > 0 ? 1 : v < 0 ? -1 : 0;
}

export function legsFromPath(path, tilesPerSec, tile) {
  if (!Array.isArray(path) || path.length < 2 || !(tilesPerSec > 0)) return [];
  // Drop repeated tiles so that zero-length steps do not split pieces.
  const pts = [path[0]];
  for (let i = 1; i < path.length; i++) {
    const a = pts[pts.length - 1], b = path[i];
    if (a[0] !== b[0] || a[1] !== b[1]) pts.push(b);
  }
  const legs = [];
  let start = 0;
  for (let i = 1; i < pts.length; i++) {
    const sx = sign(pts[i][0] - pts[i - 1][0]), sy = sign(pts[i][1] - pts[i - 1][1]);
    const next = pts[i + 1];
    if (next) {
      const nx = sign(next[0] - pts[i][0]), ny = sign(next[1] - pts[i][1]);
      if (nx === sx && ny === sy) continue;
    }
    const a = pts[start], b = pts[i];
    const tiles = Math.abs(b[0] - a[0]) + Math.abs(b[1] - a[1]);
    legs.push({
      from: tileCenter(tile, a),
      to: tileCenter(tile, b),
      dur: (tiles / tilesPerSec) * 1000,
      tile: [b[0], b[1]],
    });
    start = i;
  }
  return legs;
}

export function posAt(leg, now) {
  const from = leg.from, to = leg.to;
  const t0 = leg.t0 || 0, dur = leg.dur || 0;
  if (dur <= 0 || now >= t0 + dur) return { x: to[0], y: to[1], done: true };
  if (now <= t0) return { x: from[0], y: from[1], done: false };
  const k = (now - t0) / dur;
  return { x: from[0] + (to[0] - from[0]) * k, y: from[1] + (to[1] - from[1]) * k, done: false };
}

function nextAnchor(p, dir, off, tile, limit) {
  if (dir > 0) return Math.min(off + Math.ceil((p - off) / tile - EPS) * tile, limit);
  return Math.max(off + Math.floor((p - off) / tile + EPS) * tile, limit);
}

export function stopAtNextTile(leg, now, tile) {
  const p = posAt(leg, now);
  const to = leg.to, from = leg.from;
  if (p.done) return { to: [to[0], to[1]], dur: 0, tile: tileAt(tile, to) };
  const dx = to[0] - from[0], dy = to[1] - from[1];
  const len = Math.abs(dx) + Math.abs(dy);
  const speed = leg.dur > 0 ? len / leg.dur : 0;
  const ox = Math.floor(tile / 2), oy = tile - 1;
  const tx = dx === 0 ? to[0] : nextAnchor(p.x, sign(dx), ox, tile, to[0]);
  const ty = dy === 0 ? to[1] : nextAnchor(p.y, sign(dy), oy, tile, to[1]);
  const dist = Math.abs(tx - p.x) + Math.abs(ty - p.y);
  return { to: [tx, ty], dur: speed > 0 ? dist / speed : 0, tile: tileAt(tile, [tx, ty]) };
}

export function legDir(leg) {
  if (!leg) return null;
  const dx = leg.to[0] - leg.from[0], dy = leg.to[1] - leg.from[1];
  if (dx === 0 && dy === 0) return null;
  if (Math.abs(dy) >= Math.abs(dx)) return dy > 0 ? "down" : "up";
  return dx > 0 ? "right" : "left";
}
