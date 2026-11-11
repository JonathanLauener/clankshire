// player.js - the user's figure walks (Spec 02 §6) with the technique of plan/facts/S1.md Q6: ONE long linear
// transition per run, never a timer per tile.
//
// Movement modes (G2, second user test: "Free movement ... could you give me options to playtest each?"):
// client.json "movement" (default "free"), debug:set:movement:<mode>, pause menu entry "Bewegung". Only the player;
// figures stay on the grid. Every mode moves by transitions; the end of a leg, a wall contact, the end of a slide
// or a glide is one job ("leg:player"), never a timer per frame or per tile.
//   free    no grid while walking. The held direction keys give a vector (two keys a diagonal; of two opposite keys
//           the newer one), speed normalised (4.5 or 8 tiles/s along the way). The foot box (pure/freemove.js, from
//           the tile size) moves against the collision grid: a leg runs to the wall contact; a blocked diagonal
//           slides along the free axis until the diagonal is free again; a straight walk at the edge of a gap
//           slides onto the gap's line first (corner correction). Letting go of every key: a short leg onto the
//           nearest free tile anchor (the figure always rests on the grid). A door or gate triggers when the foot
//           point enters its tile. Facing: the newest held key while the way goes that way, else the way.
//   corner  grid; a right angle turns at once: the figure glides diagonally onto the anchor of the tile next to its
//           nearest tile in the new direction, then walks on straight (a new press during a glide re-aims it at
//           once; letting go never cancels a glide). Ends on the grid.
//   snap    grid; a right angle turns at once: the figure jumps onto its nearest tile anchor (at most half a tile)
//           and walks in the new direction.
//   grid    as below (A4/G2): a right angle at the next tile anchor.
//   In corner and snap only a fresh press turns at once; a key let go that hands back to an older key of another
//   axis turns at the next anchor like grid (a quick tap of a right angle is never undone). A turn whose tile is
//   blocked falls back to grid (at the next anchor). Shift changes the speed at once in free, corner and snap
//   (G2 review; grid: at the next anchor, Spec 02 §6): a new target takes the new speed at once, the same target
//   is reached by way of the point half way there (GPUI keeps a running duration while the target stays).
//   Changing the mode: a figure off the grid settles on the nearest free anchor first.
// Jumps (teleport, map change, snap): p.jump marks the position; the first render after it (camera.js) draws the
// figure and the camera there with duration 0 and only the next render starts a leg's transition. Reason (G2 bug
// "my character flies in from the side"): GPUI animates a changed target from the value drawn last (the element
// fig-player keeps its transition state across maps); a key held through a door started the new map's leg in the
// same turn as the teleport, so the figure flew from the old door's coordinates across the new map.
//
// Mode grid in detail:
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
//     update(why)            decides after any change of keys, Shift, panel, lock, or at the end of a leg (by mode)
//     mode()                 the movement mode in force ("free" | "corner" | "snap" | "grid")
//     settingsChanged(key)   debug:set / the pause menu changed a client setting (movement: switch now)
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
//                            of their first render, camera.js sets leg.drawn; jumps and teleports with the time
//                            of the render that drew them), movement, presses (what every press did: leg, jump,
//                            pending, same, blocked, locked), drawn (ui/figure.js: what each render drew), … }
import { exec, readTextFile } from "herdr";
import { DIRS } from "./pure/grid.js";
import { tileCenter, tileAt, posAt, legDir } from "./pure/motion.js";
import { footBox, plan as freePlan, settleTarget, footCross, unit, PORTAL_EPS } from "./pure/freemove.js";
import { resolveAnim } from "./pure/anim.js";
import { setMap, placePlayer, setAnim, posOf, tileOf } from "./state.js";
import { DEFAULTS } from "./host/store.js";

export const WALK_TPS = 4.5;
export const RUN_TPS = 8;
export const LEG_KEY = "leg:player";
export const SAVE_MS = 400;
export const TALK_RADIUS = 1.5;      // tiles (Spec 04 §5)
export const SIT_AFTER_S = 10;       // client.json "sit_after_s" default (G2: sit after about 10 s without input)
export const MODES = ["free", "corner", "snap", "grid"];
export const DEFAULT_MODE = "free";  // client.json "movement" default (G2: the user chose free movement)
const OPPOSITE = { up: "down", down: "up", left: "right", right: "left" };
const EPS = 1e-6;
const KEEP_BLOCKED = 20;
const KEEP_TRACE = 80;
const KEEP_PRESSES = 120;
const STUCK_LEGS = 8;                // free: this many legs in a row without real progress -> stand (never loop)
const VIA_MIN_MS = 16;               // corner, snap: a speed change this close to a leg's end waits for the next leg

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
    curMode: null,        // the mode the last update() ran in (a change switches, switchMode)
    modeChanges: 0,
    jumpSeq: 0,
    presses: [],          // what each press did (dump; e2e: reaction and "no press lost")
    depth: 0,             // update() nesting (a press is logged once)
    tiny: 0,              // free: legs in a row without real progress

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
    /** The movement mode in force: client.json "movement" (debug:set:movement, pause menu), else "free". */
    mode() {
      const m = this.world.settings ? this.world.settings.movement : undefined;
      return MODES.includes(m) ? m : DEFAULT_MODE;
    },

    update(why) {
      const w = this.world, p = w.player, eng = this.eng;
      if (!eng || !w.map || p.mapId !== w.mapId) return;
      const mode = this.mode();
      const top = this.depth === 0;
      const before = top && why === "press" ? { t: Date.now(), seq: this.seq, jumps: this.jumpSeq, want: view.input ? view.input.wantDir() : null } : null;
      this.depth++;
      try {
        if (mode !== this.curMode) this.switchMode(mode);
        if (mode === "free") this.freeUpdate(why);
        else this.gridUpdate(why, mode);
      } finally {
        this.depth--;
      }
      if (before) this.notePress(before, mode);
    },

    /** What a press did (dump "presses"): "leg" (a new transition), "jump" (snap), "pending" (a right angle at the
     *  next anchor, mode grid or a blocked turn), "same" (the way already goes there: a press in the walking
     *  direction that only makes the run longer), "blocked" (a wall: the figure only turns), "locked" (door fade,
     *  panel). */
    notePress(b, mode) {
      const w = this.world, p = w.player;
      let result;
      if (!this.allowed()) result = "locked";
      else if (this.jumpSeq !== b.jumps) result = "jump";
      else if (this.seq !== b.seq) result = "leg";
      else if (this.pending && this.pending.dir === b.want) result = "pending";
      else if (p.leg) result = "same";
      else result = "blocked";
      this.presses.push({ t: b.t, dir: b.want, mode, result, leg: this.seq !== b.seq ? this.seq : null,
        jump: this.jumpSeq !== b.jumps ? this.jumpSeq : null });
      if (this.presses.length > KEEP_PRESSES) this.presses.shift();
    },

    /** debug:set and the pause menu: a changed client setting takes effect at once. */
    settingsChanged(key) {
      if (key !== "movement") return;
      this.update("mode");
    },

    /** The mode changed: pending turns and least ends belong to the old mode; a figure off the grid settles on the
     *  nearest free anchor before a grid mode decides (free takes over from anywhere). */
    switchMode(mode) {
      const prev = this.curMode;
      this.curMode = mode;
      if (prev === null) return;
      this.modeChanges++;
      this.pending = null;
      this.min = null;
      const w = this.world, p = w.player, now = Date.now();
      const pos = posOf(p, now);
      if (mode !== "free" && (!this.onAnchor(pos) || (p.leg && p.leg.free))) {
        this.why = "mode";
        this.settleTo(now, pos, p.leg ? p.leg.speed : WALK_TPS);
      }
      w.dirty = true;
    },

    /** Whether a drawing-pixel position is exactly a tile anchor. */
    onAnchor(pos) {
      return same(pos, tileCenter(this.tile(), this.nearest(pos)));
    },

    gridUpdate(why, mode) {
      const w = this.world, p = w.player;
      this.why = why;
      const now = Date.now();
      const input = view.input;
      const ok = this.allowed() && !!input;
      const want = ok ? input.wantDir() : null;
      const speed = input && input.running() ? RUN_TPS : WALK_TPS;
      if (!ok || why === "clear") this.pending = null;      // a panel, the terminal, a door or a focus loss
      if (p.leg && p.leg.free) {
        // A leg of the free mode (the mode changed while it ran): settle on the grid, then decide.
        if (now >= p.leg.t0 + p.leg.dur) {
          this.legEnd(now, why);
          return;
        }
        if (p.leg.free.kind !== "settle") this.settleTo(now, posOf(p, now), p.leg.speed);
        return;
      }
      if (!p.leg && !this.onAnchor(p.pos)) {
        this.settleTo(now, p.pos, speed);
        return;
      }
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
      if (p.leg.glide) {                       // corner: a diagonal glide onto the next line
        this.glideUpdate(now, why, want, speed);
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
          // corner, snap: the right angle at once (glide or jump); blocked there or mode grid: at the next anchor
          if (mode !== "grid" && this.turnNow(now, pos, want, speed, mode)) return;
          this.pending = { dir: want };        // a right angle: at the next anchor; only the newest is kept
        }                                      // the way back: at once (below)
      }
      const dir = this.pending ? this.pending.dir : want;
      if (dir && dir === back) {               // also when letting go hands back to an older key of that way
        this.reverse(now, pos, dir, speed);
        return;
      }
      let goal;
      if (speed !== p.leg.speed && mode === "grid") {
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
      const aim = p.leg.via ? p.leg.via.to : p.leg.to;     // a leg cut half way for a speed change still goes there
      if (speed !== p.leg.speed && mode !== "grid") {
        // corner, snap (G2 review): another speed (Shift) at once. A new target takes it at once; the same target
        // keeps GPUI's running duration, so the leg goes half way there at the new speed first (viaSpeed).
        if (same(to, aim)) this.viaSpeed(now, pos, speed);
        else this.startLeg(now, pos, goal, speed);
        return;
      }
      if (same(to, aim)) return;
      this.startLeg(now, pos, goal, p.leg.speed);
    },

    /** corner, snap (G2 review, "mash every key and it having instant reaction time"): Shift changes the speed at
     *  once. GPUI keeps the duration of a running transition while its target stays the same, so the leg goes half
     *  way to its target at the new speed (a new target) and legEnd goes on from there to the leg's own target at
     *  the speed then in force (via). Less than a frame (16 ms) before the target nothing changes (the next leg
     *  has the new speed). */
    viaSpeed(now, pos, speed) {
      const p = this.world.player, leg = p.leg;
      const R = leg.via || { to: [leg.to[0], leg.to[1]], tile: [leg.tile[0], leg.tile[1]],
        extra: leg.glide ? { glide: leg.glide } : leg.auto ? { auto: true } : null };
      const dx = R.to[0] - pos[0], dy = R.to[1] - pos[1];
      if ((Math.hypot(dx, dy) / (leg.speed * this.tile())) * 1000 < VIA_MIN_MS) return;
      let mid = [pos[0] + dx / 2, pos[1] + dy / 2];
      if (same(mid, leg.to)) mid = [pos[0] + dx / 4, pos[1] + dy / 4];   // a second change in the same instant
      this.why = "via";
      this.startLegPx(now, pos, mid, R.tile, speed, Object.assign({}, R.extra, { via: R }));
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
      if (p.leg) p.leg.cut = now;              // trace: the leg ended here before its end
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
      if (p.leg) p.leg.cut = now;
      this.eng.sched.cancel(LEG_KEY);
      p.pos = [at[0], at[1]];
      p.leg = null;
      this.sync(now);
      p.tile = this.nearest(at);
      if (dir) p.dir = dir;
      w.dirty = true;
      this.rest(now);
    },

    /** A leg to the anchor of `tile`. extra: { glide: dir } (corner), { auto: true } (E walks into a door). */
    startLeg(now, from, tile, speed, extra) {
      return this.startLegPx(now, from, tileCenter(this.tile(), tile), [tile[0], tile[1]], speed, extra);
    },

    /** A leg to a drawing-pixel point (free mode: a wall contact, a portal entry, a settle anchor). The duration
     *  comes from the straight distance (a diagonal is as fast as a straight walk). extra.free: the plan
     *  (pure/freemove.js); extra.face: the facing direction (else the way's). */
    startLegPx(now, from, to, tile, speed, extra) {
      const w = this.world, p = w.player, T = this.tile();
      this.sync(now);
      const dist = Math.hypot(to[0] - from[0], to[1] - from[1]);
      const dur = (dist / (speed * T)) * 1000;
      p.leg = { id: ++this.seq, from: [from[0], from[1]], to: [to[0], to[1]], t0: now, dur,
        tile: tile ? [tile[0], tile[1]] : this.nearest(to), speed };
      if (extra) Object.assign(p.leg, extra);
      this.trace.push({ leg: p.leg, why: this.why });
      if (this.trace.length > KEEP_TRACE) this.trace.shift();
      p.speed = speed;
      p.dir = (extra && extra.face) || legDir(p.leg) || p.dir;
      setAnim(p, "walk", now);
      if (this.saveJob) this.saveJob.cancel();
      this.saveJob = null;
      this.eng.sched.at(LEG_KEY, now + dur, (t) => this.legEnd(t));
      w.dirty = true;
      return p.leg;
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
      if (leg.via) {
        // corner, snap: half way after a speed change (viaSpeed); on to the leg's own target at the speed in force
        // now, then the usual decision (a door is entered at the end of that leg, never here).
        const v = leg.via;
        p.tile = this.nearest(p.pos);
        const speed = view.input && view.input.running() ? RUN_TPS : WALK_TPS;
        this.why = "via";
        this.startLegPx(now, p.pos, v.to, v.tile, speed, v.extra);
        this.update(why);
        return;
      }
      if (leg.free) {
        // Free mode: the foot point entered a portal tile (door: the fade begins; gate: ui.open, then on), a wall
        // contact, the end of a slide or nudge, or the settle anchor: decide again from here.
        const T = this.tile();
        this.tiny = Math.hypot(leg.to[0] - leg.from[0], leg.to[1] - leg.from[1]) < T / 64 ? this.tiny + 1 : 0;
        if (leg.free.end === "portal" && view.portals) {
          const portal = view.portals.at(w.mapId, leg.free.portal);
          if (portal && view.portals.enter(portal, "step")) return;
        }
        this.update(why);
        if (!p.leg) this.restedAt = now;
        return;
      }
      this.tiny = 0;
      const moved = !same(leg.from, leg.to);
      const portal = moved && view.portals ? view.portals.at(w.mapId, p.tile) : null;
      if (portal && view.portals.enter(portal, "step")) return;
      this.update(why);
      if (!p.leg) this.restedAt = now;
    },

    // ---- corner and snap: a right angle at once ------------------------------------------------
    /** A fresh press of a right angle while walking straight (modes corner and snap). The tile next to the nearest
     *  tile in the new direction must be free (else false: mode grid's way, at the next anchor). On that anchor
     *  already: an ordinary turn. snap: jump onto the nearest anchor and walk on from there. corner: glide
     *  diagonally onto the anchor of that next tile; walking on from there is the decision at the glide's end. */
    turnNow(now, pos, dir, speed, mode) {
      const n = this.nearest(pos);
      const g = stepTile(n, dir);
      const grid = this.grid();
      if (!grid || !grid.free(g[0], g[1])) return false;
      const anchor = tileCenter(this.tile(), n);
      this.pending = null;
      this.min = null;
      const held = !!view.input && view.input.wantDir() === dir;
      if (same(anchor, pos)) {
        this.endHere(now, anchor);
        this.startRun(now, n, dir, held, speed);
      } else if (mode === "snap") {
        this.jumpTo(now, anchor, "jump");
        this.startRun(now, n, dir, held, speed);
      } else {
        this.runs++;
        this.startLeg(now, pos, g, speed, { glide: dir });
      }
      return true;
    },

    /** A run from the anchor of `tile` (standing there): to the end of the run while held, else one tile. */
    startRun(now, tile, dir, held, speed) {
      const w = this.world, p = w.player;
      if (p.dir !== dir) {
        p.dir = dir;
        w.dirty = true;
      }
      const end = this.runEnd(tile, dir);
      if (end.n === 0) {
        this.rest(now);
        return;
      }
      this.min = { tile: stepTile(tile, dir), dir };
      this.runs++;
      this.startLeg(now, tileCenter(this.tile(), tile), held ? end.tile : this.min.tile, speed);
    },

    /** Puts the figure on a point at once (snap): the next render draws it there without a transition. */
    jumpTo(now, at, why) {
      const w = this.world, p = w.player;
      const from = posOf(p, now);
      if (p.leg) p.leg.cut = now;
      this.eng.sched.cancel(LEG_KEY);
      p.leg = null;
      p.pos = [at[0], at[1]];
      this.sync(now);
      p.tile = this.nearest(at);
      this.markJump(now, from, why);
    },

    /** p.jump: camera.js and ui/figure.js draw the next frame at this point with duration 0 (no fly-in). */
    markJump(now, from, why) {
      const w = this.world, p = w.player;
      p.jump = { id: ++this.jumpSeq, at: [p.pos[0], p.pos[1]], from: from ? [from[0], from[1]] : null, t0: now,
        map: p.mapId, why, frame: null, drawn: null };
      this.trace.push({ leg: null, why, t0: now, at: [p.pos[0], p.pos[1]], tile: [p.tile[0], p.tile[1]], jump: p.jump });
      if (this.trace.length > KEEP_TRACE) this.trace.shift();
      w.dirty = true;
    },

    /** A press during a glide (corner): the glide's direction again makes the walk one tile longer; another
     *  direction re-aims at once (onto the next line in that direction, the other axis on its nearest anchor);
     *  blocked there: at the glide's end. Releases and panels: the glide ends on its anchor (a tap is never
     *  undone); Shift: the new speed at once (viaSpeed, the glide's target stays). */
    glideUpdate(now, why, want, speed) {
      const p = this.world.player, leg = p.leg, G = leg.glide;
      if (why !== "press" || !want) {
        if (speed !== leg.speed) this.viaSpeed(now, posOf(p, now), speed);   // Shift: at once (G2 review)
        return;
      }
      this.pending = null;
      const grid = this.grid();
      if (want === G) {
        const t = stepTile(leg.tile, G);
        if (grid.free(t[0], t[1])) this.min = { tile: t, dir: G, extra: true };
        return;
      }
      const pos = posOf(p, now);
      const t = this.glideTarget(pos, want);
      if (!grid.free(t[0], t[1])) {
        this.pending = { dir: want };
        return;
      }
      this.min = null;
      this.runs++;
      this.startLeg(now, pos, t, speed, { glide: want });
    },

    /** The tile a glide in direction dir goes to: on dir's axis the next anchor strictly ahead, on the other axis
     *  the nearest anchor. */
    glideTarget(pos, dir) {
      const d = DIRS[dir];
      const axis = d[0] ? 0 : 1, s = d[0] || d[1];
      const i = this.index(pos, axis);
      const t = this.nearest(pos);
      t[axis] = s > 0 ? Math.floor(i + EPS) + 1 : Math.ceil(i - EPS) - 1;
      return t;
    },

    // ---- free ----------------------------------------------------------------------------------
    /** Free mode: the held keys give a vector; a leg to the next event (wall contact, end of a slide, portal tile),
     *  each a job; no key: settle on the nearest free anchor. During the door's fade nothing moves. */
    freeUpdate(why) {
      const w = this.world, p = w.player;
      if (view.portals && view.portals.locked()) return;
      this.why = why;
      const now = Date.now();
      if (p.leg && now >= p.leg.t0 + p.leg.dur) {
        this.legEnd(now, why);
        return;
      }
      const input = view.input;
      const ok = this.allowed() && !!input;
      const vec = ok ? input.wantVec() : [0, 0];
      const want = ok ? input.wantDir() : null;
      const speed = input && input.running() ? RUN_TPS : WALK_TPS;
      const pos = posOf(p, now);
      this.pending = null;
      this.min = null;
      if (!vec[0] && !vec[1]) {
        // Let go: settle; a settle already running or E's walk into a door goes on.
        if (p.leg && (p.leg.auto || (p.leg.free && p.leg.free.kind === "settle"))) return;
        this.settleTo(now, pos, speed);
        return;
      }
      let pl = this.tiny >= STUCK_LEGS ? null : this.freePlan(pos, vec, want);
      if (!pl) {                                     // blocked: stand there, turned to the newest key
        if (p.leg) this.endHere(now, pos);
        if (want && p.dir !== want) {
          p.dir = want;
          w.dirty = true;
        }
        this.tiny = 0;
        this.rest(now);
        return;
      }
      if (p.leg && same(pl.to, p.leg.to)) {
        if (p.leg.speed === speed) return;           // the way stays the same
        // Another speed towards the same point: GPUI keeps the duration of a transition whose target stays, so
        // the leg goes half way at the new speed and the rest is the next decision (Spec 02 §6).
        const dist = Math.hypot(pl.to[0] - pos[0], pl.to[1] - pos[1]);
        if (dist < 2) return;
        pl = Object.assign({}, pl, { to: [(pos[0] + pl.to[0]) / 2, (pos[1] + pl.to[1]) / 2], end: "waypoint", portal: null });
      }
      const face = want && (DIRS[want][0] * pl.dir[0] + DIRS[want][1] * pl.dir[1]) > EPS ? want : null;
      this.startLegPx(now, pos, pl.to, null, speed, { free: pl, face });
    },

    /** pure/freemove.js plan() with this map: the foot box from the tile size, portals of the shown map, slides
     *  along the axis of the newest key first. */
    freePlan(pos, vec, want) {
      const grid = this.grid();
      if (!grid) return null;
      const T = this.tile();
      const mapId = this.world.mapId;
      const isPortal = view.portals ? (t) => !!view.portals.at(mapId, t) : null;
      const prefer = want === "up" || want === "down" ? 1 : 0;
      return freePlan(grid, T, footBox(T), pos, vec, { isPortal, prefer });
    },

    /** A short leg onto the nearest free tile anchor (free mode: let go; a mode change). Entering a portal tile on
     *  the way ends it there like walking does. Exactly there: stand. */
    settleTo(now, pos, speed) {
      const w = this.world, p = w.player;
      const grid = this.grid();
      const T = this.tile();
      const tile = grid ? settleTarget(grid, T, footBox(T), pos) : this.nearest(pos);
      const to = tileCenter(T, tile);
      if (same(to, pos)) {
        if (p.leg) this.endHere(now, to);
        p.pos = [to[0], to[1]];
        p.tile = [tile[0], tile[1]];
        this.rest(now);
        return;
      }
      const dist = Math.hypot(to[0] - pos[0], to[1] - pos[1]);
      const d = unit([to[0] - pos[0], to[1] - pos[1]]);
      const mapId = w.mapId;
      const pc = view.portals ? footCross(T, pos, d, dist, (t) => !!view.portals.at(mapId, t)) : null;
      if (pc && pc.dist + PORTAL_EPS < dist) {
        const s = pc.dist + PORTAL_EPS;
        this.startLegPx(now, pos, [pos[0] + d[0] * s, pos[1] + d[1] * s], null, speed,
          { free: { kind: "settle", end: "portal", portal: pc.tile, dir: d }, face: p.dir });
        return;
      }
      this.startLegPx(now, pos, to, tile, speed, { free: { kind: "settle", end: "settle", portal: null, dir: d }, face: p.dir });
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
      if (this.curMode === null) this.curMode = this.mode();
      this.hint(Date.now());
      this.planSit(Date.now());
    },

    tick(now) {
      if (!this.eng || !this.world.map) return;
      if (this.curMode !== null && this.mode() !== this.curMode) this.update("mode");   // client.json changed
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
      const now0 = Date.now();
      const from = p.mapId ? posOf(p, now0) : null;
      if (p.leg) p.leg.cut = now0;
      eng.sched.cancel(LEG_KEY);
      p.legs = [];
      p.leg = null;
      this.min = null;
      this.pending = null;
      this.tiny = 0;
      placePlayer(w, tile, dir || null, target);
      // The next render draws figure and camera here without a transition, only the render after it starts a leg
      // of a key still held (the G2 fly-in: see the head of this file).
      this.markJump(now0, from, "teleport");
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
          // walks in, the door does the rest (free mode: letting go of keys does not stop it, auto)
          this.startLeg(now, tileCenter(this.tile(), p.tile), t.at, WALK_TPS, { auto: true });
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
      // Walking: the tile it would stop on if the keys were let go now (a free tile of the run; free mode, a
      // glide or a settle: the nearest tile, always free).
      const loose = p.leg && (p.leg.free || p.leg.glide || this.mode() === "free");
      const t = p.leg && p.mapId === w.mapId
        ? (loose ? this.nearest(posOf(p, now || Date.now())) : this.stopTile(posOf(p, now || Date.now()), legDir(p.leg) || p.dir))
        : p.tile;
      const key = `${p.mapId}:${t[0]},${t[1]},${p.dir}`;
      if (key === this.savedKey) return Promise.resolve();
      this.savedKey = key;
      const maps = Object.assign({}, cur.maps || {});
      maps[p.mapId] = [t[0], t[1], p.dir];
      const next = Object.assign({}, cur, { format: 1, last: p.mapId, maps });
      store.data["positions.json"] = next;
      this.saves = (this.saves || 0) + 1;
      // One write at a time, in order: store.save goes through one <name>.tmp, so two saves in flight (a door saves
      // at the fade's start and 150 ms later on the new map; exec is slow under load) made the second mv fail
      // (e2e: "mv: cannot move positions.json.tmp").
      const write = () => (byExec ? this.writeByExec(store, next) : store.save("positions.json", next));
      const prev = this.saving;
      const saving = (prev ? prev.then(write, write) : write()).catch((e) => view.error("positions.json", e));
      const done = saving.then(() => { if (this.saving === done) this.saving = null; });
      this.saving = done;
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
      const T = this.tile();
      return {
        movement: this.mode(), mode_changes: this.modeChanges, foot_box: footBox(T),
        speed: p.speed, running: !!(view.input && view.input.running()),
        want: view.input ? view.input.wantDir() : null,
        want_vec: view.input && view.input.wantVec ? view.input.wantVec() : null,
        leg: p.leg ? { from: p.leg.from, to: p.leg.to, tile: p.leg.tile, dur: Math.round(p.leg.dur), left_ms: Math.max(0, Math.round(p.leg.t0 + p.leg.dur - now)), speed: p.leg.speed,
          kind: legKind(p.leg), end: p.leg.free ? p.leg.free.end : null } : null,
        presses: this.presses.slice(),
        drawn: (p.drawnLog || []).slice(),
        jump: p.jump ? { id: p.jump.id, why: p.jump.why, at: p.jump.at, t0: p.jump.t0, drawn: p.jump.drawn, map: p.jump.map } : null,
        legs: this.seq, runs: this.runs, tiles_moved: this.tilesMoved,
        min: this.min, pending: this.pending ? this.pending.dir : null,
        blocked_entered: this.blocked, target: this.target(now), hints: this.world.hints, saves: this.saves || 0,
        locked: !!(view.portals && view.portals.locked()), rested_at: this.restedAt || null,
        slot: this.slot(), sit_after_s: this.sitAfterMs() / 1000, sit_at: this.sitAt(), sits: this.sits || 0,
        last_input: this.lastInput || null,
        trace: this.trace.map((x) => (x.leg ? { id: x.leg.id, why: x.why, t0: x.leg.t0, drawn: x.leg.drawn ?? null,
          from: x.leg.from, to: x.leg.to, tile: x.leg.tile, dur: x.leg.dur, speed: x.leg.speed, kind: legKind(x.leg),
          end: x.leg.free ? x.leg.free.end : null, cut: x.leg.cut ?? null, glide: x.leg.glide || null }
          : { id: null, why: x.why, t0: x.t0, drawn: x.jump ? x.jump.drawn : null, from: x.at, to: x.at, tile: x.tile,
            dur: 0, speed: null, kind: "jump", jump: x.jump ? x.jump.id : null, jump_from: x.jump ? x.jump.from : null,
            map: x.jump ? x.jump.map : null })),
      };
    },
  };
}

/** "move" | "slide" | "nudge" | "settle" | "waypoint" (free), "via" (corner, snap: half way after a speed
 *  change), "glide" (corner), "auto" (E into a door), "walk". */
function legKind(leg) {
  if (leg.free) return leg.free.end === "waypoint" ? "waypoint" : leg.free.kind;
  if (leg.via) return "via";
  if (leg.glide) return "glide";
  if (leg.auto) return "auto";
  return "walk";
}
