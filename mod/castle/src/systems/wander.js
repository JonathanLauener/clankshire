// wander.js - test figures for debug:spawn (Spec 02 §11): figures without agent that walk between random free
// tiles with grid.findPath. The random numbers come from a fixed seed, so a test run repeats the same choices.
// Added by debug.js on the first debug:spawn (not listed in registry.js).
//
//   makeWander(seed = 1) -> system { id: "wander", init, tick, onEvent, dump, spawn(n, mode, at), clear() }
//     spawn: n figures "test-<k>" on random free tiles (or next to `at`); mode "walk" (default) or "stand".
//     Characters in turn from theme.cast (else every character of the manifest).
//   rng(seed) -> () => number in [0, 1)   (mulberry32)
import { nearestFree, tileKey } from "../pure/grid.js";
import { makeFigure, addFigure, removeFigure } from "../state.js";

export function rng(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const SPEED = 3;              // tiles per second (Spec 02 §6, figures)
const REST = [200, 1500];     // ms standing between two walks

export function makeWander(seed = 1) {
  const sys = {
    id: "wander",
    seed,
    count: 0,
    walks: 0,
    init(ctx) {
      this.ctx = ctx;
      this.random = rng(this.seed);
    },
    freeTiles(map) {
      if (map._free) return map._free;
      const out = [];
      for (let y = 0; y < map.grid.h; y++) for (let x = 0; x < map.grid.w; x++) if (map.grid.free(x, y)) out.push([x, y]);
      map._free = out;
      return out;
    },
    taken(world, except) {
      const t = new Set();
      for (const f of world.figures.values()) {
        if (f === except || f.mapId !== world.mapId) continue;
        t.add(tileKey(f.leg ? f.leg.tile : f.tile));
        if (f.goalTile) t.add(tileKey(f.goalTile));
      }
      if (world.player.mapId === world.mapId) t.add(tileKey(world.player.tile));
      return t;
    },
    pick(world, except) {
      const free = this.freeTiles(world.map);
      const taken = this.taken(world, except);
      for (let i = 0; i < 20 && free.length; i++) {
        const t = free[Math.floor(this.random() * free.length)];
        if (except && t[0] === except.tile[0] && t[1] === except.tile[1]) continue;
        if (!taken.has(tileKey(t))) return t;
      }
      return null;
    },
    rest() {
      return REST[0] + Math.floor(this.random() * (REST[1] - REST[0]));
    },
    spawn(n, mode = "walk", at = null) {
      const world = this.ctx.world;
      if (!world.map) return [];
      const theme = world.theme || {};
      const ids = (theme.cast && theme.cast.length ? theme.cast : this.ctx.assets.charIds()).filter(Boolean);
      const made = [];
      for (let i = 0; i < n; i++) {
        let tile = null;
        if (at) tile = nearestFree(world.map.grid, at, this.taken(world, null), 12);
        else tile = this.pick(world, null);
        if (!tile) break;
        const k = ++this.count;
        const fig = makeFigure(world, {
          id: `test-${k}`, charId: ids.length ? ids[(k - 1) % ids.length] : theme.fallback_character,
          name: this.ctx.strings.testFigure(k), mapId: world.mapId, tile, dir: "down", test: true, speed: SPEED,
        });
        fig.wander = mode !== "stand";
        fig.restUntil = Date.now() + this.rest();
        addFigure(world, fig);
        made.push(fig.id);
      }
      return made;
    },
    clear() {
      const world = this.ctx.world;
      for (const f of [...world.figures.values()]) if (f.test) removeFigure(world, f.id);
    },
    tick(world, now) {
      for (const fig of world.figures.values()) {
        if (!fig.test || !fig.wander || fig.leg || fig.mapId !== world.mapId || now < fig.restUntil) continue;
        let ok = false;
        for (let i = 0; i < 6 && !ok; i++) {
          const goal = this.pick(world, fig);
          if (!goal) break;
          fig.goalTile = goal;
          ok = this.ctx.walkTo(fig, goal, fig.speed);
        }
        if (ok) this.walks++;
        else fig.restUntil = now + this.rest();
      }
    },
    onEvent(evt, world) {
      if (evt.type !== "figure.arrived") return;
      const fig = world.figures.get(evt.data && evt.data.id);
      if (fig && fig.test) {
        fig.goalTile = null;
        fig.restUntil = Date.now() + this.rest();
      }
    },
    dump() {
      return { seed: this.seed, spawned: this.count, walks: this.walks };
    },
  };
  return sys;
}
