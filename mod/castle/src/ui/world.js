// world.js - the drawing order of the world (Spec 02 §4). There is no z-index: later children lie on top.
//   1. viewport (the root in main.js: relative, size_full, overflow_hidden) with the world layer in two nested
//      layers (camera.js): div().id("world").absolute() at a(-camera layer) and inside it div().id("world-wait")
//      at a(-wait layer); the camera is their sum. Each declares its own transition per axis in every render.
//   2. ground chunks, at night night_ground on top with opacity world.night
//   3. depth layer: props, figures, player, sorted by the y of the anchor point (pure/sort.js), fixed ids
//   4. front chunks, at night night_front
//   5. overWorld layers of the systems
//   6. tag layer: name tags and bubbles in world coordinates
//   7. screen layer outside the world (built by main.js): HUD, hud layers of the systems, panel, debug
// Only chunks and figures that meet the visible rectangle (plus one tile) are drawn. During a camera move the
// rectangle is the union of every view of the segment (camera span: start, standing place, target), so nothing pops
// in at the edge.
//
//   viewRect(world, r)              -> { x0, y0, x1, y1 } in drawing pixels (camera span, plus one tile)
//   drawnFigures(world, rect, now)  -> figures of the current map that meet the rectangle (player excluded)
//   worldLayer(world, r, overWorld) -> { el, depth: [[id, y], ...] } (depth = drawn order, for the dump)
import { div, image } from "gpui-kit";
import { byDepth } from "../pure/sort.js";
import { posOf } from "../state.js";
import { figureElement, propElement } from "./figure.js";
import { tagElement } from "./tag.js";

export function viewRect(world, r) {
  const tile = (world.map && world.map.tile) || 1;
  const cam = r.camera;
  const from = cam.from || cam;
  const sp = cam.span || { x0: Math.min(cam.x, from.x), y0: Math.min(cam.y, from.y),
    x1: Math.max(cam.x, from.x), y1: Math.max(cam.y, from.y) };
  return {
    x0: sp.x0 - tile,
    y0: sp.y0 - tile,
    x1: sp.x1 + r.viewArt[0] + tile,
    y1: sp.y1 + r.viewArt[1] + tile,
  };
}

function meets(rect, x0, y0, x1, y1) {
  return x1 >= rect.x0 && x0 <= rect.x1 && y1 >= rect.y0 && y0 <= rect.y1;
}

function figureBox(fig, now) {
  // The way still to go: from the current position to the end of the leg (a figure crossing the edge stays).
  const p = posOf(fig, now);
  const t = fig.leg ? fig.leg.to : p;
  return [Math.min(p[0], t[0]), Math.min(p[1], t[1]), Math.max(p[0], t[0]), Math.max(p[1], t[1])];
}

export function drawnFigures(world, rect, now) {
  const out = [];
  const margin = ((world.map && world.map.tile) || 1) * 2;
  for (const fig of world.figures.values()) {
    if (fig.mapId !== world.mapId) continue;
    const b = figureBox(fig, now);
    if (meets(rect, b[0] - margin, b[1] - margin, b[2] + margin, b[3] + margin)) out.push(fig);
  }
  return out;
}

function chunkElements(world, r, layer, rect, opacity) {
  const list = r.assets.chunks(world.map, layer, r.N);
  const out = [];
  for (const c of list) {
    if (!c.file || !meets(rect, c.x, c.y, c.x + c.w, c.y + c.h)) continue;
    let el = image(c.file).id(`${layer}-${c.x}_${c.y}`).absolute()
      .left(r.u.a(c.x)).top(r.u.a(c.y)).w(r.u.a(c.w)).h(r.u.a(c.h));
    if (opacity < 1) el = el.opacity(opacity);
    out.push(el);
  }
  return out;
}

export function worldLayer(world, r, overWorld) {
  const map = world.map;
  const a = r.u.a;
  const rect = viewRect(world, r);
  const now = r.now;
  const night = Math.max(0, Math.min(1, Number(world.night) || 0));
  const cam = r.camera;
  const lin = (d) => ({ duration: Math.max(0, d || 0), easing: "linear" });
  const camV = cam.cam || [cam.x, cam.y], camD = cam.camDur || [cam.dur, cam.dur];
  const waitV = cam.wait || [0, 0], waitD = cam.waitDur || camD;

  // 3. depth layer
  const items = [];
  for (const p of map.props || []) {
    const s = p.size || [0, 0], an = p.anchor || [0, 0];
    const x0 = p.at_px[0] - an[0], y0 = p.at_px[1] - an[1];
    if (!meets(rect, x0, y0, x0 + s[0], y0 + s[1])) continue;
    items.push({ id: `prop-${p.id}`, y: p.at_px[1], prop: p });
  }
  const figs = drawnFigures(world, rect, now);
  for (const f of figs) items.push({ id: `fig-${f.id}`, y: posOf(f, now)[1], fig: f });
  const pl = world.player;
  const showPlayer = pl.mapId === world.mapId && pl.charId;
  if (showPlayer) items.push({ id: "fig-player", y: posOf(pl, now)[1], fig: pl });
  items.sort(byDepth);
  const depthEls = [];
  const depth = [];
  for (const it of items) {
    const el = it.prop ? propElement(it.prop, r) : figureElement(it.fig, r);
    if (!el) continue;
    depthEls.push(el);
    depth.push([it.id, Math.round(it.y * 100) / 100]);
  }

  // 6. tag layer
  const tags = [];
  if (!world.hide.tags) {
    for (const f of figs) {
      const t = tagElement(f, r);
      if (t) tags.push(t);
    }
  }

  const w = map.size[0] * map.tile, h = map.size[1] * map.tile;
  const inner = div().id("world-wait").absolute().left(a(-waitV[0])).top(a(-waitV[1])).w(a(w)).h(a(h))
    .transition("left", lin(waitD[0])).transition("top", lin(waitD[1]))
    .children(chunkElements(world, r, "ground", rect, 1))
    .children(night > 0 ? chunkElements(world, r, "night_ground", rect, night) : [])
    .children(depthEls)
    .children(chunkElements(world, r, "front", rect, 1))
    .children(night > 0 ? chunkElements(world, r, "night_front", rect, night) : [])
    .children(overWorld || [])
    .children(tags);
  const el = div().id("world").absolute().left(a(-camV[0])).top(a(-camV[1])).w(a(w)).h(a(h))
    .transition("left", lin(camD[0])).transition("top", lin(camD[1]))
    .child(inner);
  return { el, depth, figures: figs };
}
