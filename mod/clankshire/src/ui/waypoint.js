// waypoint.js - the waypoint (R, Spec 04 §4 and §2; package B4): the user walks himself, the world shows the way.
//   - a ring under the target figure (layer 5 over the world, with the figure's own motion: ui/figure.js figureMotion),
//   - an arrow at the window's edge with name and distance in tiles while the target is out of view,
//   - a line under the HUD at the top left (ui/hud.js): arrow, name, distance.
// A figure on another map of the project (an interior): the target is the door of the shown map on the way there
// (teleport.js doorToward; the ring lies on that door). world.waypoint = { agent, since } is set and ended by the
// system notices (arrival, R again, teleport, the figure gone).
//
//   waypointTarget(world, assets, now) -> null or { name, via: "figure" | "door", map, tile, at: [px, py] (anchor),
//                                         dist (tiles, rounded), dir (arrow), fig, edge (off screen: computed in render) }
//   waypointLayers(world, r)           -> { overWorld: [ring], hud: [edge arrow], edge: side of the arrow or null }
//   waypointBadge(world, r)            -> the HUD line or null
import { div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { posOf } from "../state.js";
import { tileCenter, tileAt } from "../pure/motion.js";
import { figureOf, doorToward, agentName } from "../teleport.js";
import { figureMotion, askNextRender } from "./figure.js";
import { alpha } from "./skin.js";

const EDGE = 4;
const ARROWS = ["→", "↘", "↓", "↙", "←", "↖", "↑", "↗"];

export function arrowOf(dx, dy) {
  if (!dx && !dy) return "•";
  const k = Math.round(Math.atan2(dy, dx) / (Math.PI / 4));
  return ARROWS[((k % 8) + 8) % 8];
}

export function waypointTarget(world, assets, now) {
  const wp = world.waypoint;
  if (!wp || !world.map) return null;
  const fig = figureOf(world, wp.agent);
  if (!fig) return null;
  const T = world.map.tile || 1;
  let at, tile, via;
  if (fig.mapId === world.mapId) {
    at = posOf(fig, now);
    tile = tileAt(T, at);
    via = "figure";
  } else {
    const door = doorToward(world, assets, world.mapId, fig.mapId);
    if (!door) return null;
    tile = [door.at[0], door.at[1]];
    at = tileCenter(T, tile);
    via = "door";
  }
  const pp = posOf(world.player, now);
  const dx = at[0] - pp[0], dy = at[1] - pp[1];
  return { name: agentName(world, assets, wp.agent), via, map: world.mapId, tile, at, dist: Math.round(Math.hypot(dx, dy) / T),
    dir: arrowOf(dx, dy), fig, edge: null };
}

function label(t, S) {
  const where = t.via === "door" ? ` (${S.notices.door})` : "";
  return `${t.dir} ${t.name}${where} · ${S.notices.tiles(t.dist)}`;
}

function ring(t, r) {
  const a = r.u.a, c = r.skin.colors, T = r.world.map.tile || 1;
  let to = t.at, lin = { duration: 0, easing: "linear" }, follow = false;
  if (t.via === "figure") {
    const mo = figureMotion(t.fig, r, "ring");
    to = mo.to;
    lin = mo.lin;
    follow = mo.follow;
  }
  const w = T, h = Math.max(2, Math.round(T * 0.4));
  let el = div().id("waypoint-ring").absolute().left(a(to[0] - w / 2)).top(a(to[1] - h + 1)).w(a(w)).h(a(h))
    .rounded_full().border(a(1)).border_color(c.accent).bg(alpha(c.accent, 0.18))
    .transition("left", lin).transition("top", lin);
  if (follow) el = askNextRender(el);
  return el;
}

/** The point on the window's edge (drawing pixels of the view) on the line from the player to the target, or null when
 *  the target is in view. */
function edgePoint(world, r, t) {
  const cam = r.camera || { x: 0, y: 0 };
  const [vw, vh] = r.viewArt || [0, 0];
  const m = r.skin.fontPx * 2;
  const pp = posOf(world.player, r.now);
  const px = pp[0] - cam.x, py = pp[1] - cam.y;
  const tx = t.at[0] - cam.x, ty = t.at[1] - cam.y;
  if (tx >= m && tx <= vw - m && ty >= m && ty <= vh - m) return null;
  const dx = tx - px, dy = ty - py;
  let k = 1;
  if (dx > 0) k = Math.min(k, (vw - m - px) / dx);
  if (dx < 0) k = Math.min(k, (m - px) / dx);
  if (dy > 0) k = Math.min(k, (vh - m - py) / dy);
  if (dy < 0) k = Math.min(k, (m - py) / dy);
  k = Math.max(0, k);
  return { x: px + dx * k, y: py + dy * k, side: Math.abs(dx) * vh >= Math.abs(dy) * vw ? (dx > 0 ? "right" : "left") : (dy > 0 ? "bottom" : "top") };
}

function edgeArrow(world, r, t, p) {
  const s = r.skin, a = r.u.a;
  const [vw, vh] = r.viewArt || [0, 0];
  const fp = s.fontPx;
  let el = h_flex().id("waypoint-edge").absolute();
  if (p.side === "right") el = el.right(a(EDGE)).top(a(Math.max(EDGE, Math.min(vh - 3 * fp, p.y - fp))));
  else if (p.side === "left") el = el.left(a(EDGE)).top(a(Math.max(EDGE, Math.min(vh - 3 * fp, p.y - fp))));
  else if (p.side === "top") el = el.top(a(EDGE + 2 * fp)).left(a(Math.max(EDGE, Math.min(vw - 16 * fp, p.x - 6 * fp))));
  else el = el.bottom(a(EDGE + 2 * fp)).left(a(Math.max(EDGE, Math.min(vw - 16 * fp, p.x - 6 * fp))));
  return el.child(s.plate(div().text_color(s.colors.text).child(label(t, r.strings)), { alpha: 0.85 }));
}

export function waypointLayers(world, r) {
  const out = { overWorld: [], hud: [] };
  const t = waypointTarget(world, r.assets, r.now);
  if (!t) return out;
  out.overWorld.push(ring(t, r));
  const p = edgePoint(world, r, t);
  if (p) out.hud.push(edgeArrow(world, r, t, p));
  out.edge = p ? p.side : null;
  return out;
}

export function waypointBadge(world, r) {
  const t = waypointTarget(world, r.assets, r.now);
  if (!t) return null;
  return r.skin.plate(div().id("hud-waypoint").child(label(t, r.strings)));
}
