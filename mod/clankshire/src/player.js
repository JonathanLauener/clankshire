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
//           slides onto the gap's line first (corner correction; also onto the line of the foot tile, so a door
//           beside the foot tile is reached from its upper half). Letting go of every key (third G2 user test: "I
//           hate the snapping ... I do not want tile based movement only tile based collision"): the figure stands
//           where it is drawn, on a whole drawing pixel (crisp; pure/freemove.js restPoint), never back against the
//           way it went: GPUI runs the walking transition on until the next render and starts any new one from the
//           value drawn then, so the stop is decided in that render (frame(), from ui/figure.js's mirror of the
//           drawn value; G2 review: deciding at the key-up drew the figure and the camera past the rest point
//           first and pulled them back up to 4.5 px). The rest point is the next whole pixel forward (at most 1 px),
//           one pixel more if the camera at rest would otherwise go back (at most 2 px), a "rest" leg of a few ms
//           at the leg's speed that keeps the slot; never into a door. One job (STOP_WAIT_MS) decides from the
//           logical position if no render comes; with nothing drawn yet (logic tests) the stop is decided at once.
//           Also against a wall with keys held. "Forward" is the way the figure is drawn moving in the last render
//           (drawnWay(): after a turn it catches up across the new way), also when the job decides or a leg ends at
//           a wall with the key held (review of G2 rework 4: the leg's own way put the figure up to 0.34 px back
//           across). When the figure stands, one more render comes once it is drawn there (frame(), a job), so the
//           last render shows it at rest.
//           A door or gate triggers when the foot point enters its tile. Facing: the newest held key while the way
//           goes that way, else the way. The player's tile (dump player.tile, player.moved, E, positions.json) is
//           the tile under the foot point (tileOfPos; the grid modes keep the tile of the nearest anchor, equal on
//           an anchor).
//           Drift (the user's own suggestion, client.json "free_drift_after_s", default 5, 0 = off, and
//           "free_drift_s", default 10; pause menu "Ruheplatz: frei / zur Kachel"): standing free_drift_after_s
//           without input, off an anchor, the figure glides onto the nearest free tile anchor (driftTarget: never a
//           door, never through one) in ONE linear transition of free_drift_s (never faster than walking), slot idle
//           and still (leg.still: no animation timer), then sits (if sit_after_s is over by then; else at
//           sit_after_s). Started by the logic tick (no timer of its own). Every fresh key or Shift stops it at
//           once where the figure is (activity(): a rest leg from the current position; a walking key starts its
//           leg in the same turn). Sitting waits while a drift is still due. Off: the figure sits after
//           sit_after_s where it stands. Behind a panel (pause menu, help, dialog) and in the terminal the world goes
//           on: the drift and sitting come as without it (a key in the panel counts as input, input.js); not
//           during a door's fade and not while another map is shown (then sitting does not wait for the drift).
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
//     Free mode: the own tile is the tile under the foot point and the facing tile the one next to it; a figure is
//     "in front" when its anchor lies ahead of the foot point (at most 1.5 tiles along the facing direction, at
//     most half a tile beside it), "near" within 1.5 tiles of the foot point (drawing pixels). A door in front is
//     walked into by the free rules (autoWalk: plan() along the facing direction, corner correction onto the door's
//     line included, from anywhere in the foot tile; a few legs at most; letting go does not stop it, a walking
//     key does).
//   - Position per map in positions.json ({ last, maps: { <map>: [x, y, dir] } }), saved 400 ms after the figure
//     comes to rest, on every map change and in the map's close() (layout switch, window closed); while walking the
//     tile saved is the one the figure would stop on if the keys were let go now. Free mode: [x, y, dir, px, py],
//     px/py the free position in drawing pixels (where it would stand if let go now), x/y its foot tile; a file
//     with [x, y, dir] (older, or written in a grid mode) loads onto the tile (placeSaved). close() leaves a file alone that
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
//     teleport(tile, mapId, dir, pos)   debug:tp and portals: stands at once, camera snaps, map switches if needed
//                            (pos: a free position in drawing pixels instead of the tile's anchor, debug:pos)
//     placeAt(pos, mapId, dir)   debug:pos: teleport onto a free position (whole drawing pixels, box free) or throws
//     placeSaved(mapId, saved, spawn)   startMap (main.js): the entry of positions.json, else the spawn
//     frame(now, viewArt)    main.js, in every render before the camera: a stop waiting for this render (free mode)
//                            is decided from where the figure is drawn now
//     sync(now)              player.tile = tile of the current position; player.moved for every tile passed
//     tick(now)              logic tick: sync, HUD hint, drift (free mode), sitting
//     reset()                after startMap: bookkeeping for the placed player
//     activity(now)          a fresh key (input.js): stops a drift, stands up from sitting, the wait starts again
//     savePosition(now, byExec)  positions.json at once -> promise (byExec: sh printf + mv, for close())
//     close()                the map's close(): save at once -> promise
//     dump()                 { speed, run, leg, blocked_entered, slot, sit_at, trace (the last legs with the time
//                            of their first render, camera.js sets leg.drawn; jumps and teleports with the time
//                            of the render that drew them), movement, presses (what every press did: leg, jump,
//                            pending, same, blocked, locked), drawn (ui/figure.js: what each render drew),
//                            moving_until (end of the figure's last transition that still moves), … }
import { exec, readTextFile } from "herdr";
import { DIRS } from "./pure/grid.js";
import { tileCenter, tileAt, posAt, legDir } from "./pure/motion.js";
import { footBox, boxAt, boxFree, plan as freePlan, settleRoute, restPoint, driftTarget, footCross, footTile, unit,
  PORTAL_EPS } from "./pure/freemove.js";
import { sampleMotion, motionEnd, STAND_MS } from "./ui/figure.js";
import { resolveAnim } from "./pure/anim.js";
import { setMap, mapOf, placePlayer, setAnim, posOf, tileOf } from "./state.js";
import { DEFAULTS } from "./host/store.js";

export const WALK_TPS = 4.5;
export const RUN_TPS = 8;
export const LEG_KEY = "leg:player";
const JUMP_WAIT_MS = 100;    // N1: a leg begun at a teleport ends no earlier than the render drawing it, at most this late
export const SAVE_MS = 400;
export const TALK_RADIUS = 1.5;      // tiles (Spec 04 §5)
export const SIT_AFTER_S = 10;       // client.json "sit_after_s" default (G2: sit after about 10 s without input)
export const DRIFT_AFTER_S = 5;      // client.json "free_drift_after_s" default (third G2 test; 0 = stay free)
export const DRIFT_S = 10;           // client.json "free_drift_s" default: the drift onto the tile takes this long
const AUTO_LEGS = 6;                 // free mode, E into a door in front: at most this many legs (never loop)
export const MODES = ["free", "corner", "snap", "grid"];
export const DEFAULT_MODE = "free";  // client.json "movement" default (G2: the user chose free movement)
const OPPOSITE = { up: "down", down: "up", left: "right", right: "left" };
const EPS = 1e-6;
const KEEP_BLOCKED = 20;
const KEEP_TRACE = 80;
const KEEP_PRESSES = 120;
const STUCK_LEGS = 8;                // free: this many legs in a row without real progress -> stand (never loop)
const VIA_MIN_MS = 16;               // corner, snap: a speed change this close to a leg's end waits for the next leg
const STOP_WAIT_MS = 100;            // free: a stop waits this long at most for the render that decides it (stopEnd)
const SETTLE_KEY = "settle:player";   // one render when the standing figure is drawn there (frame())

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
    auto: null,           // free: { dir, legs } E walks into a door in front (autoWalk)
    quietSince: null,     // when the wait for drift and sitting began (planSit)
    drifted: false,       // free: the drift of this quiet spell is done (or there was no tile to drift onto)
    drifts: 0,            // drifts started (dump)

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

    /** Tile of the nearest anchor (the logical tile of the figure in the grid modes). */
    nearest(p) {
      return [Math.round(this.index(p, 0)), Math.round(this.index(p, 1))];
    },

    /** The player's tile at a position: free mode the tile under the foot point (doors and gates trigger there),
     *  the grid modes the tile of the nearest anchor (the same on an anchor). */
    tileOfPos(p) {
      return this.mode() === "free" ? tileAt(this.tile(), p) : this.nearest(p);
    },

    /** isPortal(tile) of the shown map for pure/freemove.js, or null without portals. */
    portalTest() {
      const mapId = this.world.mapId;
      return view.portals ? (t) => !!view.portals.at(mapId, t) : null;
    },

    /** Free mode: where the figure stands if let go at pos (whole drawing pixels, box free, never into a door);
     *  dir: the way it went (never back against it; else the nearest pixel). */
    restAt(pos, dir) {
      const grid = this.grid(), T = this.tile();
      return grid ? restPoint(grid, T, footBox(T), pos, this.portalTest(), dir || null) : [Math.round(pos[0]), Math.round(pos[1])];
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
      else if (this.seq !== b.seq) result = p.leg && legKind(p.leg) === "rest" ? "blocked" : "leg";   // free: a wall, rounded
      else if (this.pending && this.pending.dir === b.want) result = "pending";
      else if (p.leg && p.leg.stop != null) result = "blocked";          // free: stops (decided in the render)
      else if (p.leg) result = "same";
      else result = "blocked";
      this.presses.push({ t: b.t, dir: b.want, mode, result, leg: this.seq !== b.seq ? this.seq : null,
        jump: this.jumpSeq !== b.jumps ? this.jumpSeq : null });
      if (this.presses.length > KEEP_PRESSES) this.presses.shift();
    },

    /** debug:set and the pause menu: a changed client setting takes effect at once (the drift switched off stops a
     *  running drift where the figure is; switched on, the logic tick starts it when it is due). */
    settingsChanged(key) {
      if (key === "movement") {
        this.update("mode");
        return;
      }
      if (key === "free_drift_after_s" || key === "free_drift_s") {
        const p = this.world.player;
        if (p.leg && legKind(p.leg) === "drift" && !this.driftAfterMs()) this.stopDrift(Date.now());
      }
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
      this.auto = null;
      if (mode !== "free" && (!this.onAnchor(pos) || (p.leg && p.leg.free))) {
        this.why = "mode";
        this.settleTo(now, pos, legSpeed(p.leg));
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
        if (p.leg.free.kind !== "settle") this.settleTo(now, posOf(p, now), legSpeed(p.leg));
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
      p.tile = this.tileOfPos(at);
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
      p.tile = this.tileOfPos(at);
      if (dir) p.dir = dir;
      w.dirty = true;
      this.rest(now);
    },

    /** A leg to the anchor of `tile`. extra: { glide: dir } (corner), { auto: true } (E walks into a door). */
    startLeg(now, from, tile, speed, extra) {
      return this.startLegPx(now, from, tileCenter(this.tile(), tile), [tile[0], tile[1]], speed, extra);
    },

    /** A leg to a drawing-pixel point (free mode: a wall contact, a portal entry, a rest point, a drift anchor).
     *  The duration comes from the straight distance (a diagonal is as fast as a straight walk). extra.free: the
     *  plan (pure/freemove.js); extra.face: the facing direction (else the way's); extra.dur: a fixed duration (the
     *  drift; the speed follows from it); extra.keepAnim: the slot stays (rest, drift); extra.still: ui/figure.js
     *  plays no frames of a standing slot during this leg (rest, drift). */
    startLegPx(now, from, to, tile, speed, extra) {
      const w = this.world, p = w.player, T = this.tile();
      this.sync(now);
      const dist = Math.hypot(to[0] - from[0], to[1] - from[1]);
      const fixed = extra && extra.dur != null;
      const dur = fixed ? extra.dur : (dist / (speed * T)) * 1000;
      if (fixed) speed = dur > 0 ? dist / T / (dur / 1000) : WALK_TPS;
      p.leg = { id: ++this.seq, from: [from[0], from[1]], to: [to[0], to[1]], t0: now, dur,
        tile: tile ? [tile[0], tile[1]] : this.tileOfPos(to), speed };
      if (extra) Object.assign(p.leg, extra, { dur, speed });
      this.trace.push({ leg: p.leg, why: this.why });
      if (this.trace.length > KEEP_TRACE) this.trace.shift();
      if (!fixed) p.speed = speed;
      p.dir = (extra && extra.face) || legDir(p.leg) || p.dir;
      if (!(extra && extra.keepAnim)) setAnim(p, "walk", now);
      if (this.saveJob) this.saveJob.cancel();
      this.saveJob = null;
      this.eng.sched.at(LEG_KEY, now + dur, (t) => this.legEndJob(t));
      w.dirty = true;
      return p.leg;
    },

    /** The leg's end job. N1 (G2 review): a leg begun at a teleport (a key held through a door) that ends before the
     *  render drawing the teleport (p.jump.frame still null) waits for it, at most JUMP_WAIT_MS after the teleport.
     *  Otherwise a door whose exit lies right under the spawn (a leg of 1 px into the exit, a few ms long) drew its
     *  first frame 1 px under the spawn (jumpPos: the undrawn leg's start, else where the figure is), tests/fixtures/
     *  n1-door-down.json. */
    legEndJob(now) {
      const p = this.world.player, leg = p.leg, j = p.jump;
      if (leg && j && j.why === "teleport" && j.frame == null && j.map === p.mapId && leg.t0 >= j.t0
        && now < j.t0 + JUMP_WAIT_MS) {
        this.eng.sched.at(LEG_KEY, Math.min(now + 4, j.t0 + JUMP_WAIT_MS), (t) => this.legEndJob(t));
        return;
      }
      this.legEnd(now);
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
        const speed = v.speed || (view.input && view.input.running() ? RUN_TPS : WALK_TPS);   // settleTo: its speed
        this.why = "via";
        this.startLegPx(now, p.pos, v.to, v.tile, speed, v.extra);
        this.update(why);
        return;
      }
      if (leg.free) {
        // Free mode: the foot point entered a portal tile (door: the fade begins; gate: ui.open, then on), a wall
        // contact, the end of a slide, nudge or rest leg, or the settle anchor: decide again from here. The end
        // of a drift stands and sits (driftEnd), it decides nothing.
        const T = this.tile();
        const k = leg.free.kind;
        if (k !== "rest") this.lastDir = this.drawnWay(leg) || legVec(leg);   // how it is drawn moving (a wall)
        if (k === "drift") {
          this.driftEnd(now, why);
          return;
        }
        if (k !== "rest") this.tiny = Math.hypot(leg.to[0] - leg.from[0], leg.to[1] - leg.from[1]) < T / 64 ? this.tiny + 1 : 0;
        if (leg.free.end === "portal" && view.portals) {
          const portal = view.portals.at(w.mapId, leg.free.portal);
          this.auto = null;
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
      p.tile = this.tileOfPos(at);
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
     *  each a job; no key: stand where the figure is (restHere, whole drawing pixels). During the door's fade
     *  nothing moves. */
    freeUpdate(why) {
      const w = this.world, p = w.player;
      if (view.portals && view.portals.locked()) return;
      this.why = why;
      const now = Date.now();
      if (p.leg && now >= p.leg.t0 + p.leg.dur) {
        if (p.leg.stop != null) {
          this.stopEnd(now);                         // no render came: stands, then the decision below
          this.why = why;
        } else {
          this.legEnd(now, why);
          return;
        }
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
        // Let go (third G2 user test: no snapping): stand right here. A rest leg, a drift, E's walk into a door or
        // a settle (mode change) already running goes on; E's walk takes its next leg.
        const k = p.leg ? legKind(p.leg) : null;
        if (p.leg && (p.leg.auto || k === "rest" || k === "drift" || k === "settle")) return;
        if (!p.leg && this.auto) {
          this.autoStep(now);
          return;
        }
        this.restHere(now, pos, speed);
        return;
      }
      this.auto = null;
      let pl = this.tiny >= STUCK_LEGS ? null : this.freePlan(pos, vec, want);
      if (!pl) {                                     // blocked: stand there (whole pixels), turned to the newest key
        if (want && p.dir !== want) {
          p.dir = want;
          w.dirty = true;
        }
        this.tiny = 0;
        this.restHere(now, pos, speed);
        return;
      }
      if (p.leg && same(pl.to, p.leg.to)) {
        if (p.leg.stop != null) {                    // pressed again before the stop was drawn: walks on
          p.leg.stop = null;
          const leg = p.leg;
          this.eng.sched.at(LEG_KEY, leg.t0 + leg.dur, (t) => this.legEndJob(t));
        }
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
      const prefer = want === "up" || want === "down" ? 1 : 0;
      return freePlan(grid, T, footBox(T), pos, vec, { isPortal: this.portalTest(), prefer });
    },

    /** Free mode: the figure stands where it is, on a whole drawing pixel never back against the way it went
     *  (pure/freemove.js restPoint: crisp, at most 1 px, never into a door). While a leg is drawn moving the
     *  decision waits for the next render (deferStop, frame()). Off by a fraction: a rest leg of a few ms at the
     *  leg's speed that keeps the slot (no jump; GPUI goes on from the drawn value); exactly there: stand.
     *  dir: the way the figure went (default: the running leg's, else the last leg's). */
    restHere(now, pos, speed, dir) {
      const w = this.world, p = w.player;
      if (p.leg && p.leg.stop != null) return;      // already waits for the render
      if (p.leg && this.deferStop(now)) return;
      const d = dir || (p.leg ? legVec(p.leg) : this.lastDir) || null;
      const r = this.restAt(pos, d);
      if (same(r, pos)) {
        if (p.leg) this.endHere(now, r);
        p.pos = [r[0], r[1]];
        p.tile = this.tileOfPos(r);
        this.rest(now);
        return;
      }
      this.startLegPx(now, pos, r, null, p.leg ? legSpeed(p.leg) : speed, { free: { kind: "rest", end: "rest", portal: null,
        dir: unit([r[0] - pos[0], r[1] - pos[1]]) }, face: p.dir, keepAnim: true, still: true });
    },

    /** A stop while a leg is drawn moving (free mode): the leg runs on (logically too) until the next render
     *  decides where the figure stands (frame(): GPUI draws the walking transition until then and starts the next
     *  one from the value drawn in that render). One job: stopEnd after STOP_WAIT_MS if no render comes, for a leg
     *  that ends in a portal tile 1 ms before it (a stop never enters a door). Nothing drawn yet (no mirror: logic
     *  tests, before the first render) or a still leg (rest, drift): false, decided at once. */
    deferStop(now) {
      const p = this.world.player, leg = p.leg;
      if (!leg || leg.still || !view.cameraCtl || !p.mirror || !p.mirror.ch || !p.mirror.ch[0]) return false;
      const end = leg.t0 + leg.dur;
      if (now >= end) return false;
      leg.stop = now;
      leg.stopWhy = this.why;
      const portal = !!(leg.free && leg.free.end === "portal");
      this.eng.sched.at(LEG_KEY, Math.max(now, Math.min(portal ? end - 1 : end, now + STOP_WAIT_MS)), (t) => this.stopEnd(t));
      this.world.dirty = true;
      return true;
    },

    /** main.js, in every render before the camera plans its segment: a stop waiting for this render is decided from
     *  where GPUI draws the figure now and the way it is drawn moving (the mirror of ui/figure.js sampled at now:
     *  the transitions declared in the last render; a leg started after that render is not drawn yet). The way is
     *  the last render's target against where that render drew the figure, in drawing pixels rounded to 0.01 as the
     *  dump shows them (player.drawn): an axis moves when that way is at least 0.01 px. A catch-up across the way of
     *  a few thousandths (a new leg from a logical place the drawn figure nearly matched) counts as standing, so
     *  that axis rests on the nearest pixel, not up to 0.99 px "forward" (G2 rework 4: drawn at 830.86 and moving
     *  0.005 px up over 2.6 s, it rested at 830). */
    frame(now, viewArt) {
      const w = this.world, p = w.player, leg = p.leg;
      if (this.eng && w.map && !leg && p.mapId === w.mapId) this.settle(now);
      if (!this.eng || !w.map || !leg || leg.stop == null || p.mapId !== w.mapId) return;
      const dirty = w.dirty;
      const cam = view.cameraCtl;
      const drawn = cam && p.mirror && p.mirror.frame === cam.frames ? sampleMotion(p.mirror, now) : null;
      if (drawn) {
        this.resolveStop(now, drawn, viewArt, this.mirrorWay(drawn));
      } else {
        this.resolveStop(now, posOf(p, now), viewArt, null);
      }
      w.dirty = dirty;                                   // this render draws it
    },

    /** The way the figure is drawn moving: the last render's target against where it drew the figure, per axis in
     *  drawing pixels rounded to 0.01 as the dump shows them (an axis below 0.01 stands). */
    mirrorWay(fallback) {
      const m = this.world.player.mirror;
      const prev = m.value || fallback;
      return m.ch.map((st, c) => {
        const v = round2(st.target) - round2(prev[c]);
        return Math.abs(v) > 1e-3 ? v : 0;
      });
    },

    /** mirrorWay() for `leg` if the last render drew it (ui/figure.js mirror of that render), else null. */
    drawnWay(leg) {
      const p = this.world.player, m = p.mirror, cam = view.cameraCtl;
      if (!leg || leg.drawn == null || !cam || !m || !m.value || !m.ch || !m.ch[0] || !m.ch[1] || m.frame !== cam.frames) return null;
      return this.mirrorWay(m.value);
    },

    /** Standing (frame(), every render): while the figure is still drawn on its way to where it stands, one job
     *  for a render once it is there (the last render then draws it at rest: dump player.drawn). */
    settle(now) {
      const p = this.world.player, cam = view.cameraCtl, m = p.mirror;
      if ((p.jump && p.jump.frame == null) || !cam || !m || m.frame !== cam.frames) return;
      const d = sampleMotion(m, now);
      if (!d || (Math.abs(d[0] - p.pos[0]) <= 0.005 && Math.abs(d[1] - p.pos[1]) <= 0.005)) return;
      const end = Math.max(now + STAND_MS, motionEnd(m) || 0);
      this.eng.sched.at(SETTLE_KEY, end + 1, () => { this.world.dirty = true; });
    },

    /** The stop's job (no render came within STOP_WAIT_MS, or a portal ahead): decided from the logical position,
     *  never past the leg's end (a portal leg: 1 ms before it), forward along the way the last render drew. */
    stopEnd(now) {
      const p = this.world.player, leg = p.leg;
      if (!leg) return;
      if (leg.stop == null) {
        this.legEnd(now);
        return;
      }
      const end = leg.t0 + leg.dur;
      const portal = !!(leg.free && leg.free.end === "portal");
      const t = Math.max(leg.t0, Math.min(now, portal ? end - 1 : end));
      const k = leg.dur > 0 ? (t - leg.t0) / leg.dur : 1;
      // Forward along the way it is drawn moving (after a turn it catches up across the leg's own way).
      this.resolveStop(now, [leg.from[0] + (leg.to[0] - leg.from[0]) * k, leg.from[1] + (leg.to[1] - leg.from[1]) * k], null,
        this.drawnWay(leg));
    },

    /** Stands at pos (where the figure is drawn, or the logical position): on the first whole pixel forward along
     *  `way` (how the figure is drawn moving; null: the leg's way) whose box is free and that enters no door;
     *  viewArt given (a render): the camera at rest for that point must not lie behind where the camera is drawn
     *  now (else one pixel further). A drawn point whose box is not free (GPUI's straight line cut a corner) falls
     *  back to the logical position. */
    resolveStop(now, pos, viewArt, way) {
      const w = this.world, p = w.player, leg = p.leg;
      const T = this.tile(), grid = this.grid(), fb = footBox(T), isP = this.portalTest();
      let dir = way || legVec(leg);
      const speed = legSpeed(leg);
      this.why = leg.stopWhy || "release";
      leg.stop = null;
      const cam = viewArt && view.cameraCtl && view.cameraCtl.drawnAt ? view.cameraCtl : null;
      const camNow = cam ? cam.drawnAt(now) : null;
      const accept = camNow ? (q) => {
        const c = cam.restAt(w, viewArt, q);
        for (let i = 0; i < 2; i++) {
          const s = Math.abs(dir[i]) > 1e-6 ? Math.sign(dir[i]) : 0;
          if (s && (c[i] - camNow[i]) * s < -0.01) return false;
        }
        return true;
      } : null;
      let from = [pos[0], pos[1]];
      let r = grid ? restPoint(grid, T, fb, from, isP, dir, accept) : [Math.round(from[0]), Math.round(from[1])];
      if (grid && !boxFree(grid, T, boxAt(r, fb))) {
        from = posOf(p, now);
        dir = legVec(leg);
        r = restPoint(grid, T, fb, from, isP, dir);
      }
      if (leg.free && leg.free.end === "portal" && isP && isP(footTile(T, r))) {
        this.legEnd(now);                                // drawn inside the door the leg enters: it is entered
        return;
      }
      leg.cut = now;
      if (same(r, from)) {
        this.endHere(now, r);
        this.rest(now);
        w.dirty = true;
        return;
      }
      this.startLegPx(now, from, r, null, speed, { free: { kind: "rest", end: "rest", portal: null,
        dir: unit([r[0] - from[0], r[1] - from[1]]) }, face: p.dir, keepAnim: true, still: true });
    },

    /** Free mode, E with a door in front: walk into it by the free rules (plan() along the facing direction, the
     *  corner correction slides onto the door's line first); the foot point entering the door tile starts the fade
     *  (legEnd). At most AUTO_LEGS legs; blocked: stand. Letting go does not stop it, a walking key does. */
    autoWalk(now, dir) {
      this.auto = { dir, legs: 0 };
      this.why = "interact";
      this.autoStep(now);
    },

    autoStep(now) {
      const p = this.world.player, a = this.auto;
      const pos = posOf(p, now);
      const pl = a && a.legs < AUTO_LEGS ? this.freePlan(pos, DIRS[a.dir], a.dir) : null;
      if (!pl) {
        this.auto = null;
        this.restHere(now, pos, WALK_TPS);
        return;
      }
      a.legs++;
      this.startLegPx(now, pos, pl.to, null, WALK_TPS, { free: pl, face: a.dir, auto: true });
    },

    // ---- free: the drift onto a tile (third G2 user test, the user's suggestion) -----------------------
    /** client.json "free_drift_after_s" (default 5, 0 = stay free) in ms. */
    driftAfterMs() {
      return secondsSetting(this.world.settings, "free_drift_after_s", DRIFT_AFTER_S) * 1000;
    },

    /** client.json "free_drift_s" (default 10) in ms: the duration of the drift (never faster than walking). */
    driftMs() {
      return secondsSetting(this.world.settings, "free_drift_s", DRIFT_S) * 1000;
    },

    /** A drift is still due in this quiet spell: free mode, drift on, standing off an anchor, not drifted yet. */
    driftPending() {
      const p = this.world.player;
      return this.mode() === "free" && !!this.driftAfterMs() && !this.drifted && !p.leg && p.anim !== "sit"
        && !this.onAnchor(p.pos);
    },

    /** The drift cannot start now: another map is shown, or a door's fade runs. Sitting does not wait for it then. */
    driftBlocked() {
      const w = this.world;
      return w.player.mapId !== w.mapId || !!(view.portals && view.portals.locked());
    },

    /** When the drift starts (the logic tick may start it up to 500 ms later), or null. */
    driftAt() {
      return this.driftPending() && this.quietSince != null ? this.quietSince + this.driftAfterMs() : null;
    },

    /** Logic tick: once the figure stood free_drift_after_s without input, one linear leg of free_drift_s onto the
     *  nearest free tile anchor (driftTarget: never a door, never through one), slot unchanged and still. No tile
     *  to drift onto: it stays (and sits at sit_after_s). Behind a panel too (the world goes on there; G2 review:
     *  the figure never sat behind the pause menu); not while blocked (driftBlocked), not while a key is held. */
    driftCheck(now) {
      const w = this.world, p = w.player;
      const at = this.driftAt();
      if (at == null || now < at || this.driftBlocked()) return;
      if (view.input && view.input.wantDir()) return;
      const grid = this.grid();
      if (!grid) return;
      const T = this.tile();
      this.drifted = true;                             // once per quiet spell (a new input starts the wait again)
      const tile = driftTarget(grid, T, footBox(T), p.pos, this.portalTest());
      if (!tile) return;
      const to = tileCenter(T, tile);
      const dist = Math.hypot(to[0] - p.pos[0], to[1] - p.pos[1]);
      if (dist < EPS) return;
      const dur = Math.max(this.driftMs(), (dist / (WALK_TPS * T)) * 1000);
      this.drifts++;
      this.why = "drift";
      this.startLegPx(now, p.pos, to, tile, WALK_TPS, { free: { kind: "drift", end: "drift", portal: null,
        dir: unit([to[0] - p.pos[0], to[1] - p.pos[1]]) }, face: p.dir, keepAnim: true, still: true, dur });
    },

    /** End of the drift: stands on the anchor; sits at once if sit_after_s is over by now (else sitCheck sits at
     *  sit_after_s). The wait is not restarted (nothing was pressed). */
    driftEnd(now, why) {
      const w = this.world, p = w.player;
      this.restedAt = now;
      if (view.input && view.input.wantDir()) {        // a key held from outside: walk on (presses stop a drift)
        this.update(why);
        return;
      }
      if (p.anim !== "idle" && p.anim !== "sit") setAnim(p, "idle", now);
      w.dirty = true;
      this.sitCheck(now);
      this.hint(now);
      this.scheduleSave();
    },

    /** Every press stops a drift at once where the figure is (a rest leg from the current position). */
    stopDrift(now) {
      const p = this.world.player;
      if (!p.leg || legKind(p.leg) !== "drift") return;
      const pos = posOf(p, now);
      const dir = legVec(p.leg);
      this.why = "drift-stop";
      this.endHere(now, pos);
      this.restHere(now, pos, WALK_TPS, dir);
    },

    /** A short leg onto the nearest free tile anchor (a change to a grid mode). Entering a portal tile on the way
     *  ends it there like walking does. Exactly there: stand. With fine collision (W1) the anchor may only be
     *  reachable by a way of straight pieces (settleRoute's path: each leg carries the next as leg.via); no way at
     *  all: the figure stays where it is (never onto a blocked tile, never through a blocked cell; review of W1). */
    settleTo(now, pos, speed) {
      const w = this.world, p = w.player;
      const grid = this.grid();
      const T = this.tile();
      const route = grid ? settleRoute(grid, T, footBox(T), pos) : { tile: this.nearest(pos), path: [] };
      if (!route) {
        if (p.leg) this.endHere(now, pos);
        p.pos = [pos[0], pos[1]];
        this.rest(now);
        return;
      }
      const tile = route.tile;
      const to = tileCenter(T, tile);
      if (same(to, pos)) {
        if (p.leg) this.endHere(now, to);
        p.pos = [to[0], to[1]];
        p.tile = [tile[0], tile[1]];
        this.rest(now);
        return;
      }
      const mapId = w.mapId;
      const isPortal = view.portals ? (t) => !!view.portals.at(mapId, t) : null;
      // one straight piece from a to b: its leg extra, or a shorter leg into a portal tile on the way
      const piece = (a, b, last) => {
        const dist = Math.hypot(b[0] - a[0], b[1] - a[1]);
        const d = unit([b[0] - a[0], b[1] - a[1]]);
        const pc = isPortal ? footCross(T, a, d, dist, isPortal) : null;
        if (pc && pc.dist + PORTAL_EPS < dist) {
          const s = pc.dist + PORTAL_EPS;
          return { to: [a[0] + d[0] * s, a[1] + d[1] * s], tile: null, portal: true,
            extra: { free: { kind: "settle", end: "portal", portal: pc.tile, dir: d }, face: p.dir } };
        }
        return { to: [b[0], b[1]], tile: last ? tile : null, portal: false,
          extra: { free: { kind: "settle", end: last ? "settle" : "via", portal: null, dir: d }, face: p.dir } };
      };
      // the pieces pos -> path... -> anchor; a piece that enters a portal tile is the last one; each later piece
      // rides on the one before as leg.via (legEnd starts it)
      const pts = [pos, ...route.path.filter((q) => !same(q, pos) && !same(q, to)), to];
      const pieces = [];
      for (let i = 1; i < pts.length; i++) {
        const pc = piece(pts[i - 1], pts[i], i === pts.length - 1);
        pieces.push(pc);
        if (pc.portal) break;
      }
      for (let i = pieces.length - 1; i > 0; i--) {
        const nx = pieces[i];
        pieces[i - 1].extra.via = { to: nx.to, tile: nx.tile || this.nearest(nx.to), extra: nx.extra, speed };
      }
      this.startLegPx(now, pos, pieces[0].to, pieces[0].tile, speed, pieces[0].extra);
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

    /** (Re)starts the wait: the standing figure sits sitAfterMs() after this moment (no input since); in free mode
     *  it drifts driftAfterMs() after it. */
    planSit(now) {
      this.quietSince = now;
      this.drifted = false;
    },

    /** When the figure would sit (ms since the epoch), or null (walking, sitting, or never). A drift due or
     *  running comes first: then the later of the wait and the drift's (expected) end. */
    sitAt() {
      const p = this.world.player, ms = this.sitAfterMs();
      if (!ms || p.anim === "sit" || this.quietSince == null) return null;
      if (p.leg) return legKind(p.leg) === "drift" ? Math.max(this.quietSince + ms, p.leg.t0 + p.leg.dur) : null;
      if (this.driftPending() && !this.driftBlocked()) {
        return Math.max(this.quietSince + ms, this.quietSince + this.driftAfterMs() + this.driftMs());
      }
      return this.quietSince + ms;
    },

    /** Logic tick (500 ms, no timer of its own): slot "sit" once the wait is over (Spec 01 §3; a character without
     *  it shows idle, pure/anim.js). Not while a walking key is held (pushing against a wall), not while a drift
     *  is due and can start (it sits at the drift's end). */
    sitCheck(now) {
      const w = this.world, p = w.player;
      const at = this.sitAt();
      if (at == null || now < at || p.mapId !== w.mapId || p.leg || (this.driftPending() && !this.driftBlocked())) return;
      if (view.input && view.input.wantDir()) {
        this.planSit(now);
        return;
      }
      setAnim(p, "sit", now);
      this.sits = (this.sits || 0) + 1;
      w.dirty = true;
    },

    /** Every fresh key or Shift (input.js): a drift stops where the figure is, a sitting figure stands up and the
     *  wait starts again. A walking key starts its leg in the same turn (slot walk at once, no time to get up). */
    activity(now) {
      const w = this.world, p = w.player;
      if (!this.eng || !w.map) return;
      this.lastInput = now;
      if (p.leg && legKind(p.leg) === "drift") this.stopDrift(now);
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
      const cur = this.tileOfPos(posOf(p, now));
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
      // Fine collision (W1, grid.k > 1): a tile with a small thing in it is blocked for anchors but the foot point
      // may enter it (free mode), and the nearest anchor of a free position may be such a tile (a grid mode right
      // after the change, a settle leg); what counts is the foot box where the figure is now (review of W1). In a
      // grid mode the tile must be blocked as well (walking between two free anchors may brush a thin thing).
      const fine = grid && grid.k > 1;
      const T = this.tile();
      const boxBad = fine && !boxFree(grid, T, boxAt(posOf(p, now), footBox(T)));
      const free = this.mode() === "free";
      for (let i = 0; i < steps.length; i++) {
        const [from, t] = steps[i];
        const bad = !fine ? !grid || !grid.free(t[0], t[1])
          : boxBad && i === steps.length - 1 && (free || !grid.free(t[0], t[1]));
        if (grid && bad) {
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
      this.auto = null;
      if (this.curMode === null) this.curMode = this.mode();
      this.savedKey = this.saveKey(p.mapId, this.saveEntry(Date.now()));
      this.hint(Date.now());
      this.planSit(Date.now());
    },

    tick(now) {
      if (!this.eng || !this.world.map) return;
      if (this.curMode !== null && this.mode() !== this.curMode) this.update("mode");   // client.json changed
      this.sync(now);
      this.hint(now);
      this.driftCheck(now);
      this.sitCheck(now);
    },

    // ---- teleport ----------------------------------------------------------------------------
    /** pos (debug:pos): a free position in drawing pixels on that map instead of the tile's anchor (placeAt checks
     *  it; `tile` is its foot tile). */
    teleport(tile, mapId, dir, pos) {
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
      this.auto = null;
      placePlayer(w, tile, dir || null, target);
      if (pos) p.pos = [pos[0], pos[1]];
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

    /** debug:pos: onto a free position (drawing pixels, rounded to whole pixels) of the shown or another map; the
     *  foot box must be free there. dir: facing (optional). */
    placeAt(pos, mapId, dir) {
      const w = this.world;
      const target = mapId || w.mapId;
      const m = mapOf(w, view.assets || null, target);
      if (!m) throw new Error(`unknown map ${target}`);
      const T = m.tile || 1;
      const at = [Math.round(pos[0]), Math.round(pos[1])];
      if (!boxFree(m.grid, T, boxAt(at, footBox(T)))) throw new Error(`debug:pos ${at.join(",")}: foot box blocked on ${target}`);
      if (dir && !DIRS[dir]) throw new Error(`debug:pos: unknown direction ${dir}`);
      this.teleport(tileAt(T, at), target, dir || null, at);
    },

    /** startMap (main.js): the entry of positions.json for this map. [x, y, dir, px, py] in free mode: the free
     *  position when its foot box is free; [x, y, dir] (older files, grid modes) or a blocked free position: the
     *  tile if free; else the spawn. -> "pos" | "tile" | "spawn" */
    placeSaved(mapId, saved, spawn) {
      const w = this.world, p = w.player, m = w.map, T = m.tile || 1;
      const ok = Array.isArray(saved);
      const pos = ok && saved.length >= 5 && Number.isFinite(saved[3]) && Number.isFinite(saved[4]) ? [saved[3], saved[4]] : null;
      if (pos && this.mode() === "free" && boxFree(m.grid, T, boxAt(pos, footBox(T)))) {
        placePlayer(w, tileAt(T, pos), saved[2] || "down", mapId);
        p.pos = [pos[0], pos[1]];
        return "pos";
      }
      const tileOk = ok && Number.isFinite(saved[0]) && Number.isFinite(saved[1]) && m.grid.free(saved[0], saved[1]);
      const at = tileOk ? saved : spawn;
      placePlayer(w, [at[0], at[1]], at[2] || "down", mapId);
      return tileOk ? "tile" : "spawn";
    },

    // ---- interaction (Spec 04 §5) ------------------------------------------------------------
    /** Grid modes: the own tile is the tile of the nearest anchor, a figure on the facing tile is in front, near
     *  is within 1.5 tiles (tile distance). Free mode: the own tile is the one under the foot point, the facing
     *  tile the one next to it (doors, gates, signs); a figure is in front when its anchor lies ahead of the foot
     *  point (0 < along <= 1.5 tiles, at most half a tile beside the line of sight; the nearest along), near
     *  within 1.5 tiles of the foot point (drawing pixels). */
    target(now) {
      const w = this.world, p = w.player;
      if (!w.map || p.mapId !== w.mapId) return null;
      const pos = posOf(p, now);
      const free = this.mode() === "free";
      const T = this.tile();
      const here = free ? tileAt(T, pos) : this.nearest(pos);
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
        figs.push({ f, t, fp: posOf(f, now) });
      }
      const figAt = (t) => figs.find((x) => x.t[0] === t[0] && x.t[1] === t[1]);
      const what = (t, where) => {
        const portal = view.portals ? view.portals.at(w.mapId, t) : null;
        if (portal) return { kind: portal.kind === "door" ? "door" : "gate", at: [t[0], t[1]], to: portal.to || null, spawn: portal.spawn || null, where };
        const place = (w.map.places || []).find((pl) => Array.isArray(pl.sign) && pl.sign[0] === t[0] && pl.sign[1] === t[1]);
        if (place) return { kind: "sign", at: [t[0], t[1]], place: place.id, name: place.name || place.id, where };
        return null;
      };
      let f0 = null;
      if (free) {
        const d = DIRS[p.dir] || [0, 1];
        let best = null;
        for (const x of figs) {
          const v = [x.fp[0] - pos[0], x.fp[1] - pos[1]];
          const along = v[0] * d[0] + v[1] * d[1], beside = Math.abs(v[0] * d[1] - v[1] * d[0]);
          if (along > EPS && along <= TALK_RADIUS * T + EPS && beside <= T / 2 + EPS && (!best || along < best.along)) best = { x, along };
        }
        f0 = best ? best.x : null;
      } else {
        f0 = figAt(front);
      }
      if (f0) return { kind: "figure", id: f0.f.id, at: [f0.t[0], f0.t[1]], where: "front" };
      const a = what(front, "front") || what(here, "here");
      if (a) return a;
      let best = null;
      for (const x of figs) {
        const dist = free ? Math.hypot(x.fp[0] - pos[0], x.fp[1] - pos[1]) / T : Math.hypot(x.t[0] - here[0], x.t[1] - here[1]);
        if (dist <= TALK_RADIUS + EPS && (!best || dist < best.dist)) best = { x, dist };
      }
      return best ? { kind: "figure", id: best.x.f.id, at: [best.x.t[0], best.x.t[1]], where: "near" } : null;
    },

    interact() {
      const w = this.world, p = w.player;
      if (!this.allowed()) return null;
      const now = Date.now();
      const t = this.target(now);
      this.eng.emit("player.interact", { target: t, tile: this.tileOfPos(posOf(p, now)), map: w.mapId });
      if (!t) return null;
      if (t.kind === "door" || t.kind === "gate") {
        const portal = view.portals.at(w.mapId, t.at);
        if (t.where === "here" || t.kind === "gate") view.portals.enter(portal, "interact");
        else if (this.mode() === "free") {
          // walks in by the free rules from where it stands (a rest leg of the press may run)
          if (!p.leg || legKind(p.leg) === "rest" || p.leg.stop != null) this.autoWalk(now, p.dir);
        } else if (!p.leg) {
          this.min = { tile: t.at, dir: p.dir };
          this.why = "interact";
          // walks in, the door does the rest (auto: a mode change on the way does not stop it)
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

    /** The entry of positions.json for the player now: [x, y, dir] in the grid modes (walking: the tile it would
     *  stop on if the keys were let go now, a free tile of the run; a glide or a settle: the nearest tile, always
     *  free); free mode [x, y, dir, px, py]: where it would stand if let go now (restAt: whole drawing pixels, box
     *  free) and the tile under that foot point. */
    saveEntry(now) {
      const w = this.world, p = w.player;
      const t0 = now || Date.now();
      if (this.mode() === "free" && p.mapId === w.mapId && w.map) {
        const at = p.leg ? this.restAt(posOf(p, t0)) : p.pos;
        const t = tileAt(this.tile(), at);
        return [t[0], t[1], p.dir, round2(at[0]), round2(at[1])];
      }
      const loose = p.leg && (p.leg.free || p.leg.glide);
      const t = p.leg && p.mapId === w.mapId
        ? (loose ? this.nearest(posOf(p, t0)) : this.stopTile(posOf(p, t0), legDir(p.leg) || p.dir))
        : p.tile;
      return [t[0], t[1], p.dir];
    },

    saveKey(mapId, entry) {
      return `${mapId}:${entry.join(",")}`;
    },

    savePosition(now, byExec) {
      const w = this.world, p = w.player, store = view.store;
      if (!store || !p.mapId) return Promise.resolve();
      const cur = store.data["positions.json"] || { format: 1, last: null, maps: {} };
      const entry = this.saveEntry(now);
      const key = this.saveKey(p.mapId, entry);
      if (key === this.savedKey) return Promise.resolve();
      this.savedKey = key;
      const maps = Object.assign({}, cur.maps || {});
      maps[p.mapId] = entry;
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
      return exec("sh", ["-c", 'printf "%s" "$2" > "$1.close.tmp" && mv -f "$1.close.tmp" "$1"', "clankshire-save", path,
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
          kind: legKind(p.leg), end: p.leg.free ? p.leg.free.end : null, stop: p.leg.stop ?? null } : null,
        presses: this.presses.slice(),
        drawn: (p.drawnLog || []).slice(), moving_until: motionEnd(p.mirror),
        jump: p.jump ? { id: p.jump.id, why: p.jump.why, at: p.jump.at, t0: p.jump.t0, drawn: p.jump.drawn, map: p.jump.map } : null,
        legs: this.seq, runs: this.runs, tiles_moved: this.tilesMoved,
        min: this.min, pending: this.pending ? this.pending.dir : null,
        blocked_entered: this.blocked, target: this.target(now), hints: this.world.hints, saves: this.saves || 0,
        locked: !!(view.portals && view.portals.locked()), rested_at: this.restedAt || null,
        slot: this.slot(), sit_after_s: this.sitAfterMs() / 1000, sit_at: this.sitAt(), sits: this.sits || 0,
        last_input: this.lastInput || null, quiet_since: this.quietSince,
        // free mode: the drift onto a tile (after_s 0 = off; at: when it is due, null if not; done: this quiet
        // spell's drift is over or had no tile; rest: where the figure would stand if let go now)
        drift: { after_s: this.driftAfterMs() / 1000, dur_s: this.driftMs() / 1000, at: this.driftAt(),
          running: !!(p.leg && legKind(p.leg) === "drift"), done: !!this.drifted, count: this.drifts },
        rest: this.mode() === "free" && this.world.map ? this.restAt(posOf(p, now)) : null,
        auto: this.auto ? { dir: this.auto.dir, legs: this.auto.legs } : null,
        trace: this.trace.map((x) => (x.leg ? { id: x.leg.id, why: x.why, t0: x.leg.t0, drawn: x.leg.drawn ?? null,
          from: x.leg.from, to: x.leg.to, tile: x.leg.tile, dur: x.leg.dur, speed: x.leg.speed, kind: legKind(x.leg),
          end: x.leg.free ? x.leg.free.end : null, cut: x.leg.cut ?? null, glide: x.leg.glide || null,
          auto: !!x.leg.auto }
          : { id: null, why: x.why, t0: x.t0, drawn: x.jump ? x.jump.drawn : null, from: x.at, to: x.at, tile: x.tile,
            dur: 0, speed: null, kind: "jump", jump: x.jump ? x.jump.id : null, jump_from: x.jump ? x.jump.from : null,
            map: x.jump ? x.jump.map : null })),
      };
    },
  };
}

/** "move" | "slide" | "nudge" | "settle" | "rest" | "drift" | "waypoint" (free), "via" (corner, snap: half way
 *  after a speed change), "glide" (corner), "auto" (E into a door, grid modes), "walk". */
function legKind(leg) {
  if (leg.free) return leg.free.end === "waypoint" ? "waypoint" : leg.free.kind;
  if (leg.via) return "via";
  if (leg.glide) return "glide";
  if (leg.auto) return "auto";
  return "walk";
}

/** The unit vector of a leg's way ([0, 0] for none). */
function legVec(leg) {
  if (!leg) return [0, 0];
  if (leg.free && leg.free.dir && leg.free.end !== "waypoint") return [leg.free.dir[0], leg.free.dir[1]];
  return unit([leg.to[0] - leg.from[0], leg.to[1] - leg.from[1]]);
}

/** The speed for a settle onto the grid after a leg (a mode change): the leg's, never slower than walking (a drift
 *  is slow). */
function legSpeed(leg) {
  return leg && leg.speed >= WALK_TPS ? leg.speed : WALK_TPS;
}

/** A setting in seconds >= 0 (missing or empty: the default; not a number: the default; negative: 0). */
function secondsSetting(settings, key, def) {
  const v = settings ? settings[key] : undefined;
  if (v === undefined || v === null || v === "") return def;
  const n = Number(v);
  return Number.isFinite(n) ? Math.max(0, n) : def;
}

function round2(v) {
  return Math.round(v * 100) / 100;
}
