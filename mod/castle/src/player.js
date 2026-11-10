// player.js - the user's figure walks (Spec 02 §6) with the technique of plan/facts/S1.md Q6: ONE long linear
// transition per run, never a timer per tile.
//   - A direction is held: the target is the last free tile in that direction (the run stops ON the first portal
//     tile, so a door is entered), one leg there at 4.5 tiles/s (8 with Shift).
//   - Let go: the new target is the next tile anchor in the walking direction (never short of the first tile of a
//     run started from rest: a short tap walks exactly one tile); the duration comes from the remaining way.
//   - The newest pressed key wins (Spec 02 §6): every press decides what happens at the next tile anchor and
//     replaces what an older press decided there. The way back (e.g. d, then a while walking) turns at once, no
//     wait for a tile anchor: a new leg back to the tile the figure came from, on to the end of the run while the
//     key is held. A right angle: the leg is cut at the next tile anchor, where the newest held or pending direction
//     starts a new run. Same direction again: the leg is re-aimed at the end of the run from where the figure is
//     now (a new transition starts from the drawn position) and a pending right angle is dropped. A press that
//     lands after the end of a leg by the clock but before its end job is still a press (it beats a pending turn).
//     Shift changed: cut at the next anchor whatever keys come meanwhile, the new speed starts there (held key,
//     pending turn, or on to min); a running transition keeps its duration while its target stays the same, so
//     every re-aim and every turn sets a new target.
//   - No queue of taps (G2, user test: spamming a key kept the figure walking for seconds). A press while walking
//     the same way makes the run go at least one tile beyond the next anchor ahead (a press is never lost) and
//     never further, so after the last release the figure walks at most to the next anchor and one tile on. A
//     right-angle press let go before the leg ends is kept ("pending", only the newest one, no chain) and walks
//     one tile at the next anchor, unless a newer press replaced it before.
//   - Sitting (G2): standing without input for client.json "sit_after_s" (default 10, 0 = never) the figure shows
//     the slot "sit" (Spec 01 §3; a character without it falls back to idle). Every fresh key or Shift stands it
//     up (activity(), input.js); a walking key starts its leg in the same turn. Checked in the logic tick (500 ms),
//     no job or timer of its own.
//   - Key repeats are ignored (input.js). There is no "transition finished" event: the position always comes from
//     motion.posAt(leg, now), the end of a leg is one job in the engine's scheduler ("leg:player").
//   - Slot "walk" while moving, "idle" when standing, facing the walking direction; a blocked first tile only turns
//     the figure. Event player.moved per tile ({ tile, map, dir, from }); the tiles a leg passed are reported at its
//     end, at every re-aim and in the logic tick (no timer per tile). debug:dump syncs them first.
//   - Portal tiles (portals.js): entering a door starts the fade, a gate sends ui.open "projects".
//   - E (interact): the target in front of the player (Spec 04 §5): a figure on the facing tile, a door, gate or sign
//     on the facing tile, one on the own tile, else the nearest figure within 1.5 tiles. Sends player.interact with
//     the target; a door is entered, a gate opens the projects. world.hints shows what E would do now (HUD).
//   - Position per map in positions.json ({ last, maps: { <map>: [x, y, dir] } }), saved 400 ms after the figure
//     comes to rest, on every map change and in the map's close() (layout switch, window closed); while walking the
//     tile saved is the one the figure would stop on if the keys were let go now. close() leaves a file alone that
//     someone else wrote since this copy last read or wrote it (a test preparing a fresh world before the switch),
//     and writes through exec only: when the window closes, fs.writeFile no longer completes, exec still goes out
//     (plan/facts/S2.md Nr. 16, seen again in A4).
//
//   createPlayer(view) -> player
//     update(why)            decides after any change of keys, Shift, panel, lock, or at the end of a leg
//     interact()             E: -> the target or null
//     target(now)            what E would reach now ({ kind: figure|door|gate|sign, … } or null)
//     teleport(tile, mapId, dir)   debug:tp and portals: stands at once, camera snaps, map switches if needed
//     sync(now)              player.tile = tile of the current position; player.moved for every tile passed
//     tick(now)              logic tick: sync, HUD hint, sitting
//     reset()                after startMap: bookkeeping for the placed player
//     activity(now)          a fresh key (input.js): stands up from sitting, the wait for sitting starts again
//     savePosition(now, byExec)  positions.json at once -> promise (byExec: sh printf + mv, for close())
//     close()                the map's close(): save at once -> promise
//     dump()                 { speed, run, leg, blocked_entered, slot, sit_at, trace (the last legs with the time
//                            of their first render, camera.js sets leg.drawn), … }
import { exec, readTextFile } from "herdr";
import { DIRS } from "./pure/grid.js";
import { tileCenter, posAt, legDir } from "./pure/motion.js";
import { resolveAnim } from "./pure/anim.js";
import { setMap, placePlayer, setAnim, posOf, tileOf } from "./state.js";
import { DEFAULTS } from "./host/store.js";

export const WALK_TPS = 4.5;
export const RUN_TPS = 8;
export const LEG_KEY = "leg:player";
export const SAVE_MS = 400;
export const TALK_RADIUS = 1.5;      // tiles (Spec 04 §5)
export const SIT_AFTER_S = 10;       // client.json "sit_after_s" default (G2: sit after about 10 s without input)
const OPPOSITE = { up: "down", down: "up", left: "right", right: "left" };
const EPS = 1e-6;
const KEEP_BLOCKED = 20;
const KEEP_TRACE = 80;

/** JSON values equal regardless of key order. */
function sameJson(a, b) {
  if (a === b) return true;
  if (!a || !b || typeof a !== "object" || typeof b !== "object" || Array.isArray(a) !== Array.isArray(b)) return false;
  const ka = Object.keys(a), kb = Object.keys(b);
  return ka.length === kb.length && ka.every((k) => Object.prototype.hasOwnProperty.call(b, k) && sameJson(a[k], b[k]));
}

function same(a, b) {
  return !!a && !!b && Math.abs(a[0] - b[0]) < EPS && Math.abs(a[1] - b[1]) < EPS;
}

function stepTile(t, dir, n = 1) {
  const d = DIRS[dir];
  return d ? [t[0] + d[0] * n, t[1] + d[1] * n] : [t[0], t[1]];
}

export function createPlayer(view) {
  return {
    seq: 0,
    min: null,            // { tile, dir }: the run goes at least to this tile (a tap walks one tile, every tap one more)
    pending: null,        // { dir }: a key of another direction pressed while walking; walks one tile at the leg end
    lastTile: null,       // tile last reported with player.moved
    lastMap: null,
    blocked: [],          // blocked tiles the figure was ever on (must stay empty)
    tilesMoved: 0,
    runs: 0,
    hintKey: null,
    saveJob: null,
    why: null,            // reason of the update() that is running (trace)
    trace: [],            // the last legs { leg, why } and teleports { why: "teleport", t0, at, tile } (dump: when
                          // each leg was drawn first, camera.js sets leg.drawn; the e2e tests time keys with it)

    get world() {
      return view.world;
    },
    get eng() {
      return view.engine;
    },

    tile() {
      const m = this.world.map;
      return (m && m.tile) || 1;
    },

    grid() {
      return this.world.map && this.world.map.grid;
    },

    /** Fractional tile index of a drawing-pixel position along one axis (anchors are whole numbers). */
    index(p, axis) {
      const T = this.tile();
      const off = axis === 0 ? Math.floor(T / 2) : T - 1;
      return (p[axis] - off) / T;
    },

    /** Tile of the nearest anchor (the logical tile of the figure). */
    nearest(p) {
      return [Math.round(this.index(p, 0)), Math.round(this.index(p, 1))];
    },

    /** Last anchor at or behind p in direction dir. */
    baseTile(p, dir) {
      const d = DIRS[dir];
      const t = this.nearest(p);
      const axis = d[0] ? 0 : 1, s = d[0] || d[1];
      const i = this.index(p, axis);
      t[axis] = s > 0 ? Math.floor(i + EPS) : Math.ceil(i - EPS);
      return t;
    },

    /** Next anchor at or ahead of p in direction dir. */
    nextTile(p, dir) {
      const d = DIRS[dir];
      const t = this.nearest(p);
      const axis = d[0] ? 0 : 1, s = d[0] || d[1];
      const i = this.index(p, axis);
      t[axis] = s > 0 ? Math.ceil(i - EPS) : Math.floor(i + EPS);
      return t;
    },

    /** The run from `tile` in `dir`: free tiles ahead, ending ON the first portal tile. -> { n, tile } */
    runEnd(tile, dir) {
      const grid = this.grid();
      const m = this.world.map;
      let n = 0;
      if (!grid) return { n, tile: [tile[0], tile[1]] };
      const max = (m.size[0] + m.size[1]) | 0;
      for (let k = 1; k <= max; k++) {
        const t = stepTile(tile, dir, k);
        if (!grid.free(t[0], t[1])) break;
        n = k;
        if (view.portals && view.portals.at(this.world.mapId, t)) break;
      }
      return { n, tile: stepTile(tile, dir, n) };
    },

    allowed() {
      const w = this.world;
      return !w.panel && w.mode === "walk" && w.player.mapId === w.mapId && !(view.portals && view.portals.locked());
    },

    // ---- the decision ------------------------------------------------------------------------
    update(why) {
      const w = this.world, p = w.player, eng = this.eng;
      if (!eng || !w.map || p.mapId !== w.mapId) return;
      this.why = why;
      const now = Date.now();
      const input = view.input;
      const ok = this.allowed() && !!input;
      const want = ok ? input.wantDir() : null;
      const speed = input && input.running() ? RUN_TPS : WALK_TPS;
      if (!ok || why === "clear") this.pending = null;      // a panel, the terminal, a door or a focus loss
      if (!p.leg) {
        let dir = want, goal = "run";
        if (this.pending) {
          // Tapped while the last leg ran and already let go: one tile that way. A press right now is newer and
          // wins (a key that lands between the end of a leg by the clock and its end job, A4 review).
          if (!(why === "press" && want) && dir !== this.pending.dir) {
            dir = this.pending.dir;
            goal = "tap";
          }
          this.pending = null;
        }
        const m = this.min;
        if (!dir && ok && m && this.beyond(m.tile, p.tile, m.dir)) {
          // The leg was cut at this anchor for a new speed (Shift) and no key is held: on to the least end of the
          // run at the new speed (a tap or a press while walking is never lost by a speed change).
          dir = m.dir;
          goal = "min";
        }
        if (!dir) {
          this.rest(now);
          return;
        }
        if (p.dir !== dir) {
          p.dir = dir;
          w.dirty = true;
        }
        const end = this.runEnd(p.tile, dir);
        if (end.n === 0) {                     // blocked: only turn
          this.rest(now);
          return;
        }
        let to;
        if (goal === "min") {
          to = this.beyond(m.tile, end.tile, dir) ? end.tile : m.tile;
        } else {
          this.min = { tile: stepTile(p.tile, dir), dir };
          to = goal === "tap" ? this.min.tile : end.tile;
        }
        this.runs++;
        this.startLeg(now, tileCenter(this.tile(), p.tile), to, speed);
        return;
      }
      // Walking. A leg that is over by the clock but whose end job has not run yet ends first (a door is entered);
      // the decision after it keeps the reason (a press stays a press).
      if (now >= p.leg.t0 + p.leg.dur) {
        this.legEnd(now, why);
        return;
      }
      const cur = legDir(p.leg);
      const pos = posOf(p, now);
      const back = OPPOSITE[cur];
      if (why === "press" && want) {           // a fresh press while walking (the newest held key)
        this.pending = null;                   // the newest press wins: a remembered right angle is dropped
        if (want === cur) {
          this.pressAhead(pos, cur);           // the same way again: one tile beyond the next anchor, no queue
        } else if (want !== back) {
          this.pending = { dir: want };        // a right angle: at the next anchor; only the newest is kept
        }                                      // the way back: at once (below)
      }
      const dir = this.pending ? this.pending.dir : want;
      if (dir && dir === back) {               // also when letting go hands back to an older key of that way
        this.reverse(now, pos, dir, speed);
        return;
      }
      let goal;
      if (speed !== p.leg.speed) {
        // Another speed (Shift): cut at the next tile anchor, whatever comes meanwhile (presses and releases while
        // spamming re-aimed the leg for ever, A4 review); the leg end walks on at the new speed (held key, pending
        // turn, or the least end min of the run). GPUI keeps the duration of a running transition while its target
        // stays the same (gpui-kit motion.rs), so a leg is never re-timed towards the same target.
        goal = this.nextTile(pos, cur);
        if (same(tileCenter(this.tile(), goal), pos)) {      // exactly on that anchor (the leg began this moment)
          this.endHere(now, pos);
          this.update(why);
          return;
        }
      } else if (dir === cur) {
        goal = this.runEnd(this.baseTile(pos, cur), cur).tile;
      } else {
        // Let go or a right angle: cut at the next tile anchor (let go: never short of min; a turn drops the extra
        // tile of a repeated press, the newest key wins).
        goal = this.stopTile(pos, cur, !!dir);
      }
      const to = tileCenter(this.tile(), goal);
      if (same(to, p.leg.to)) return;
      this.startLeg(now, pos, goal, p.leg.speed);
    },

    /** Whether tile a lies beyond tile b in direction dir on the same line. */
    beyond(a, b, dir) {
      const d = DIRS[dir];
      if (!d || !a || !b) return false;
      const axis = d[0] ? 0 : 1, s = d[0] || d[1];
      return a[1 - axis] === b[1 - axis] && (a[axis] - b[axis]) * s > 0;
    },

    /** Ends the running leg where the figure is (an anchor) without deciding anything (the caller does). */
    endHere(now, at) {
      const p = this.world.player;
      this.eng.sched.cancel(LEG_KEY);
      p.pos = [at[0], at[1]];
      p.leg = null;
      this.sync(now);
      p.tile = this.nearest(at);
    },

    /** Where a leg in direction dir stops: the next tile anchor, never short of min. turning: the extra tile of a
     *  repeated press does not count (a turn or a speed change happens at the next anchor). */
    stopTile(pos, dir, turning) {
      let goal = this.nextTile(pos, dir);
      const m = this.min;
      if (m && m.dir === dir && !(turning && m.extra)) {
        const axis = DIRS[dir][0] ? 0 : 1, s = DIRS[dir][0] || DIRS[dir][1];
        if ((m.tile[axis] - goal[axis]) * s > 0) goal = [m.tile[0], m.tile[1]];
      }
      return goal;
    },

    /** Another press in the walking direction: the run goes at least one tile beyond the next anchor ahead (so a
     *  press is never lost), but never further: presses do not pile up (G2: no queue of taps). Never beyond the
     *  end of the run. */
    pressAhead(pos, dir) {
      const axis = DIRS[dir][0] ? 0 : 1, s = DIRS[dir][0] || DIRS[dir][1];
      const base = this.baseTile(pos, dir);
      const end = this.runEnd(base, dir).tile;
      let t = stepTile(base, dir, 2);
      if ((t[axis] - end[axis]) * s > 0) t = end;
      this.min = { tile: t, dir, extra: true };
    },

    /** The way back, at once (no wait for a tile anchor): to the tile the figure came from, on to the end of the run
     *  while the key is held. Always a new target, so GPUI starts a new transition from where the figure is drawn. */
    reverse(now, pos, dir, speed) {
      const base = this.baseTile(pos, dir);    // the anchor ahead in the old direction (or the one it stands on)
      const end = this.runEnd(base, dir);
      if (end.n === 0) {                       // exactly on an anchor with a wall behind: stand there, turned
        this.standAt(now, tileCenter(this.tile(), base), dir);
        return;
      }
      const first = stepTile(base, dir);       // the tile it came from
      this.min = { tile: first, dir };
      const held = !!view.input && view.input.wantDir() === dir;
      this.runs++;
      this.startLeg(now, pos, held ? end.tile : first, speed);
    },

    /** Ends the leg where the figure is (an anchor) and stands there. */
    standAt(now, at, dir) {
      const w = this.world, p = w.player;
      this.eng.sched.cancel(LEG_KEY);
      p.pos = [at[0], at[1]];
      p.leg = null;
      this.sync(now);
      p.tile = this.nearest(at);
      if (dir) p.dir = dir;
      w.dirty = true;
      this.rest(now);
    },

    startLeg(now, from, tile, speed) {
      const w = this.world, p = w.player, T = this.tile();
      this.sync(now);
      const to = tileCenter(T, tile);
      const dist = Math.abs(to[0] - from[0]) + Math.abs(to[1] - from[1]);
      const dur = (dist / (speed * T)) * 1000;
      p.leg = { id: ++this.seq, from: [from[0], from[1]], to, t0: now, dur, tile: [tile[0], tile[1]], speed };
      this.trace.push({ leg: p.leg, why: this.why });
      if (this.trace.length > KEEP_TRACE) this.trace.shift();
      p.speed = speed;
      p.dir = legDir(p.leg) || p.dir;
      setAnim(p, "walk", now);
      if (this.saveJob) this.saveJob.cancel();
      this.saveJob = null;
      this.eng.sched.at(LEG_KEY, now + dur, (t) => this.legEnd(t));
      w.dirty = true;
    },

    /** End of a leg (its job, or update() when the clock is past it): stand on its tile, a door is entered, then
     *  the next decision with the reason `why` (a press that came in just then stays a press). */
    legEnd(now, why = "leg-end") {
      const w = this.world, p = w.player;
      const leg = p.leg;
      if (!leg) return;
      this.eng.sched.cancel(LEG_KEY);
      p.pos = [leg.to[0], leg.to[1]];
      p.leg = null;
      this.sync(now);
      p.tile = [leg.tile[0], leg.tile[1]];
      const moved = !same(leg.from, leg.to);
      const portal = moved && view.portals ? view.portals.at(w.mapId, p.tile) : null;
      if (portal && view.portals.enter(portal, "step")) return;
      this.update(why);
      if (!p.leg) this.restedAt = now;
    },

    rest(now) {
      const w = this.world, p = w.player;
      if (p.leg) return;
      this.min = null;
      if (p.anim !== "idle" && p.anim !== "sit") {
        setAnim(p, "idle", now);
        w.dirty = true;
      }
      this.planSit(now);
      this.hint(now);
      this.scheduleSave();
    },

    // ---- sitting (G2) ------------------------------------------------------------------------
    /** client.json "sit_after_s" (default 10, 0 = never) in ms; debug:set:sit_after_s:<s> for tests. */
    sitAfterMs() {
      const v = this.world.settings ? this.world.settings.sit_after_s : undefined;
      const sec = v === undefined || v === null || v === "" ? SIT_AFTER_S : Number(v);
      return Number.isFinite(sec) && sec > 0 ? sec * 1000 : 0;
    },

    /** (Re)starts the wait: the standing figure sits sitAfterMs() after this moment (no input since). */
    planSit(now) {
      this.quietSince = now;
    },

    /** When the figure would sit (ms since the epoch), or null (walking, sitting, or never). */
    sitAt() {
      const p = this.world.player, ms = this.sitAfterMs();
      return !ms || p.leg || p.anim === "sit" || this.quietSince == null ? null : this.quietSince + ms;
    },

    /** Logic tick (500 ms, no timer of its own): slot "sit" once the wait is over (Spec 01 §3; a character without
     *  it shows idle, pure/anim.js). Not while a walking key is held (pushing against a wall). */
    sitCheck(now) {
      const w = this.world, p = w.player;
      const at = this.sitAt();
      if (at == null || now < at || p.mapId !== w.mapId) return;
      if (view.input && view.input.wantDir()) {
        this.planSit(now);
        return;
      }
      setAnim(p, "sit", now);
      this.sits = (this.sits || 0) + 1;
      w.dirty = true;
    },

    /** Every fresh key or Shift (input.js): a sitting figure stands up and the wait starts again. A walking key
     *  starts its leg in the same turn (slot walk at once, no time to get up). */
    activity(now) {
      const w = this.world, p = w.player;
      if (!this.eng || !w.map) return;
      this.lastInput = now;
      if (p.anim === "sit" && !p.leg) {
        setAnim(p, "idle", now);
        w.dirty = true;
      }
      if (!p.leg) this.planSit(now);
    },

    // ---- tiles and events --------------------------------------------------------------------
    sync(now) {
      const w = this.world, p = w.player;
      if (!w.map || p.mapId !== w.mapId) return;
      const cur = this.nearest(posOf(p, now));
      const last = this.lastTile;
      if (last && this.lastMap === p.mapId && cur[0] === last[0] && cur[1] === last[1]) return;
      const grid = this.grid();
      const steps = [];
      if (last && this.lastMap === p.mapId && (cur[0] === last[0] || cur[1] === last[1])) {
        const dx = Math.sign(cur[0] - last[0]), dy = Math.sign(cur[1] - last[1]);
        let t = [last[0], last[1]];
        while (t[0] !== cur[0] || t[1] !== cur[1]) {
          const from = t;
          t = [t[0] + dx, t[1] + dy];
          steps.push([from, t]);
        }
      } else {
        steps.push([last, cur]);
      }
      const dir = p.leg ? legDir(p.leg) || p.dir : p.dir;
      for (const [from, t] of steps) {
        if (grid && !grid.free(t[0], t[1])) {
          this.blocked.push({ map: p.mapId, tile: t, t: now });
          if (this.blocked.length > KEEP_BLOCKED) this.blocked.shift();
        }
        if (from) this.tilesMoved++;
        this.eng.emit("player.moved", { tile: [t[0], t[1]], map: p.mapId, dir, from: from ? [from[0], from[1]] : null });
      }
      this.lastTile = [cur[0], cur[1]];
      this.lastMap = p.mapId;
      p.tile = [cur[0], cur[1]];
    },

    reset() {
      const p = this.world.player;
      this.lastTile = [p.tile[0], p.tile[1]];
      this.lastMap = p.mapId;
      this.min = null;
      this.savedKey = `${p.mapId}:${p.tile[0]},${p.tile[1]},${p.dir}`;
      this.hint(Date.now());
      this.planSit(Date.now());
    },

    tick(now) {
      if (!this.eng || !this.world.map) return;
      this.sync(now);
      this.hint(now);
      this.sitCheck(now);
    },

    // ---- teleport ----------------------------------------------------------------------------
    teleport(tile, mapId, dir) {
      const w = this.world, p = w.player, eng = this.eng;
      const target = mapId || w.mapId;
      const other = target !== w.mapId;
      if (other && !setMap(w, view.assets, target)) throw new Error(`unknown map ${target}`);
      eng.sched.cancel(LEG_KEY);
      p.legs = [];
      p.leg = null;
      this.min = null;
      this.pending = null;
      placePlayer(w, tile, dir || null, target);
      this.trace.push({ leg: null, why: "teleport", t0: Date.now(), at: [p.pos[0], p.pos[1]], tile: [tile[0], tile[1]] });
      if (this.trace.length > KEEP_TRACE) this.trace.shift();
      if (view.cameraCtl) view.cameraCtl.snap();
      this.lastTile = [tile[0], tile[1]];
      this.lastMap = target;
      eng.emit("player.moved", { tile: [tile[0], tile[1]], map: target, dir: p.dir, from: null, teleport: true });
      if (other) eng.emit("player.map", { map: target });
      this.hintKey = null;
      this.hint(Date.now());
      this.scheduleSave();
      this.update("teleport");             // a key still held walks on (after a door)
    },

    // ---- interaction (Spec 04 §5) ------------------------------------------------------------
    target(now) {
      const w = this.world, p = w.player;
      if (!w.map || p.mapId !== w.mapId) return null;
      const pos = posOf(p, now);
      const here = this.nearest(pos);
      const front = stepTile(here, p.dir);
      const figs = [];
      for (const f of w.figures.values()) {
        if (f.mapId !== w.mapId) continue;
        let t;
        try {
          t = tileOf(w, f, now);
        } catch {
          continue;
        }
        figs.push({ f, t });
      }
      const figAt = (t) => figs.find((x) => x.t[0] === t[0] && x.t[1] === t[1]);
      const what = (t, where) => {
        const portal = view.portals ? view.portals.at(w.mapId, t) : null;
        if (portal) return { kind: portal.kind === "door" ? "door" : "gate", at: [t[0], t[1]], to: portal.to || null, spawn: portal.spawn || null, where };
        const place = (w.map.places || []).find((pl) => Array.isArray(pl.sign) && pl.sign[0] === t[0] && pl.sign[1] === t[1]);
        if (place) return { kind: "sign", at: [t[0], t[1]], place: place.id, name: place.name || place.id, where };
        return null;
      };
      const f0 = figAt(front);
      if (f0) return { kind: "figure", id: f0.f.id, at: [f0.t[0], f0.t[1]], where: "front" };
      const a = what(front, "front") || what(here, "here");
      if (a) return a;
      let best = null;
      for (const x of figs) {
        const dist = Math.hypot(x.t[0] - here[0], x.t[1] - here[1]);
        if (dist <= TALK_RADIUS + EPS && (!best || dist < best.dist)) best = { x, dist };
      }
      return best ? { kind: "figure", id: best.x.f.id, at: [best.x.t[0], best.x.t[1]], where: "near" } : null;
    },

    interact() {
      const w = this.world, p = w.player;
      if (!this.allowed()) return null;
      const now = Date.now();
      const t = this.target(now);
      this.eng.emit("player.interact", { target: t, tile: this.nearest(posOf(p, now)), map: w.mapId });
      if (!t) return null;
      if (t.kind === "door" || t.kind === "gate") {
        const portal = view.portals.at(w.mapId, t.at);
        if (t.where === "here" || t.kind === "gate") view.portals.enter(portal, "interact");
        else if (!p.leg) {
          this.min = { tile: t.at, dir: p.dir };
          this.why = "interact";
          this.startLeg(now, tileCenter(this.tile(), p.tile), t.at, WALK_TPS);   // walks in, the door does the rest
        }
      }
      w.dirty = true;
      return t;
    },

    /** world.hints: what E would do now (HUD bottom left, Spec 04 §2). Redraws only when it changes. */
    hint(now) {
      const w = this.world;
      const S = view.strings || {};
      const t = this.allowed() ? this.target(now) : null;
      const label = t && S.hints ? S.hints[t.kind] : null;
      const key = label ? `${t.kind}:${label}` : "";
      if (key === this.hintKey) return;
      this.hintKey = key;
      w.hints = label ? [{ key: view.input ? view.input.keyLabel("interact") : "E", label, kind: t.kind }] : [];
      w.dirty = true;
    },

    // ---- positions.json ----------------------------------------------------------------------
    scheduleSave() {
      if (!this.eng || this.saveJob) return;
      this.saveJob = this.eng.after(SAVE_MS, (now) => {
        this.saveJob = null;
        this.savePosition(now);
      });
    },

    savePosition(now, byExec) {
      const w = this.world, p = w.player, store = view.store;
      if (!store || !p.mapId) return Promise.resolve();
      const cur = store.data["positions.json"] || { format: 1, last: null, maps: {} };
      // Walking: the tile it would stop on if the keys were let go now (a free tile of the run).
      const t = p.leg && p.mapId === w.mapId
        ? this.stopTile(posOf(p, now || Date.now()), legDir(p.leg) || p.dir) : p.tile;
      const key = `${p.mapId}:${t[0]},${t[1]},${p.dir}`;
      if (key === this.savedKey) return Promise.resolve();
      this.savedKey = key;
      const maps = Object.assign({}, cur.maps || {});
      maps[p.mapId] = [t[0], t[1], p.dir];
      const next = Object.assign({}, cur, { format: 1, last: p.mapId, maps });
      store.data["positions.json"] = next;
      this.saves = (this.saves || 0) + 1;
      const saving = (byExec ? this.writeByExec(store, next) : store.save("positions.json", next))
        .catch((e) => view.error("positions.json", e));
      this.saving = saving.then(() => { if (this.saving === saving) this.saving = null; });
      return saving;
    },

    /** Like store.save, but only through exec (its own temporary name, so it never meets a save in flight). */
    writeByExec(store, obj) {
      const data = Object.assign({ format: 1 }, obj);
      store.data["positions.json"] = data;
      const path = `${store.dir()}/positions.json`;
      return exec("sh", ["-c", 'printf "%s" "$2" > "$1.close.tmp" && mv -f "$1.close.tmp" "$1"', "castle-save", path,
        JSON.stringify(data, null, 1)]).then((r) => {
        if (r.code !== 0) throw new Error(`positions.json: ${r.stderr}`);
      });
    },

    /** The map's close() (layout switch, window closed; a hot reload has none): positions.json at once, unless the
     *  file on disk is no longer the one this copy read or wrote (then the other writer wins). */
    async close() {
      if (this.saveJob) this.saveJob.cancel();
      this.saveJob = null;
      const store = view.store;
      if (!store || !store.dir) return;
      try {
        if (this.saving) await this.saving;
        let text = null;
        try {
          text = await readTextFile(`${store.dir()}/positions.json`);
        } catch {}
        if (text != null && text.trim()) {
          const disk = Object.assign(JSON.parse(JSON.stringify(DEFAULTS["positions.json"])), JSON.parse(text));
          if (!sameJson(disk, store.data["positions.json"] || DEFAULTS["positions.json"])) return;
        }
        await this.savePosition(Date.now(), true);
      } catch (e) {
        view.error("positions.json", e);
      }
    },

    /** The slot the player's figure shows (after the fallback chain of Spec 01 §3), e.g. "idle" for a "sit" the
     *  character does not have. */
    slot() {
      const w = this.world, p = w.player;
      const ch = view.assets && p.charId ? view.assets.character(p.charId, w.theme) : null;
      return ch && ch.sprite ? resolveAnim(ch.sprite, p.anim || "idle", p.dir || "down").slot : null;
    },

    dump() {
      const p = this.world.player;
      const now = Date.now();
      return {
        speed: p.speed, running: !!(view.input && view.input.running()),
        want: view.input ? view.input.wantDir() : null,
        leg: p.leg ? { from: p.leg.from, to: p.leg.to, tile: p.leg.tile, dur: Math.round(p.leg.dur), left_ms: Math.max(0, Math.round(p.leg.t0 + p.leg.dur - now)), speed: p.leg.speed } : null,
        legs: this.seq, runs: this.runs, tiles_moved: this.tilesMoved,
        min: this.min, pending: this.pending ? this.pending.dir : null,
        blocked_entered: this.blocked, target: this.target(now), hints: this.world.hints, saves: this.saves || 0,
        locked: !!(view.portals && view.portals.locked()), rested_at: this.restedAt || null,
        slot: this.slot(), sit_after_s: this.sitAfterMs() / 1000, sit_at: this.sitAt(), sits: this.sits || 0,
        last_input: this.lastInput || null,
        trace: this.trace.map((x) => (x.leg ? { id: x.leg.id, why: x.why, t0: x.leg.t0, drawn: x.leg.drawn ?? null,
          from: x.leg.from, to: x.leg.to, tile: x.leg.tile, dur: x.leg.dur, speed: x.leg.speed }
          : { id: null, why: x.why, t0: x.t0, drawn: null, from: x.at, to: x.at, tile: x.tile, dur: 0, speed: null })),
      };
    },
  };
}
