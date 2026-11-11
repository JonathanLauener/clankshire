// camera.js - the camera follows the player with the same duration and curve (linear), clamped to the map edges;
// a map smaller than the window stands in the middle (Spec 02 §6, plan/facts/S1.md Q6: lockstep, no jitter).
// It replaces the camera() method of the A3 scaffold in main.js.
//
// The world layer (ui/world.js) moves by a native transition on left/top: in every render it declares the camera
// target and a duration, and GPUI animates from wherever the layer is drawn. A leg of the player is linear (in the
// free movement mode also diagonal); per axis the ideal camera is clamp(player - view/2), which is constant, then
// linear at the player's speed, then constant again. That is drawn in segments:
//   - an axis clamped at the start stands (one job in the scheduler wakes the camera at the moment the player
//     crosses the clamp line, never a timer per tile);
//   - the moving part: target = the camera at the end of the segment, duration = the time until then. Same speed
//     and curve as the player, so the figure keeps its screen position. The way starts where the figure's
//     transition starts (leg.drawnFrom: the figure drawn in the render that starts it), which after a turn lies
//     beside leg.from (the figure catches up across the new way). Both axes share one duration (world.js
//     declares one), so a diagonal leg whose axes reach their clamp lines at different times is cut there: the
//     segment ends at the first such moment (one job), the next one goes on from there.
// The declared values stay the same in every render of a segment (a re-render never restarts the transition).
// A new segment starts with a new leg, another map, another window size, a jump (teleport, map change, snap) or
// the wake-up job. Positions at rest are whole drawing pixels (crisp: whole device pixels), never beyond the map
// edge.
// Screen time: GPUI starts the figure's transition (full leg.dur, ui/figure.js) in the first render that draws the
// leg, `lag` ms after leg.t0. The camera works in the same time (leg time = now - lag): its segment ends when the
// drawn figure arrives, and the wake-up job fires when the drawn figure crosses the clamp line. The job is planned
// here, inside render(); main.js arms the scheduler after this call (settle() ran before the render).
// Jumps (player.js p.jump): the first render that sees one draws the camera at the jump's point with duration 0
// (GPUI takes the value at once instead of animating from the old map's camera) and marks the jump drawn; a leg
// started with the jump is drawn first in the next render (leg.drawn), which the camera wakes for.
// Mirror: trackMotion (ui/figure.js) follows GPUI's transition state of the world layer, so that the dump shows
// where the camera is drawn; in a moving segment a target equal to the start of the transition still running (GPUI
// would shorten that "reversing" transition) is moved by a thousandth of a pixel (never a position at rest: a
// segment that is not moving wakes once when such a moved target of the camera or the player is reached and then
// declares the whole value).
//
//   createCamera(view) -> camera
//     frame(world, viewArt, now) -> { x, y, dur, from, since, map, frame, drawn }   (from: start of a moving
//                                   segment or null; world.js draws the union of from and target, so nothing pops in
//                                   at the edge; frame: number of this render; drawn: [x, y] the camera GPUI draws
//                                   in it). Marks leg.drawn (time of the first render of a leg) and p.jump.drawn.
//     snap()                     the next frame jumps (teleport, map change)
//     restAt(world, viewArt, pos) -> [x, y] the camera at rest for a player standing at pos (whole pixels, clamped)
//     drawnAt(now)               -> [x, y] where GPUI draws the camera at `now` (mirror of the last render), or null
//                                (player.js: a stop never puts the camera at rest behind where it is drawn)
//     dump()                     { phase, x, y, dur, wake, since, woke, segments, leg, leg_dur, frame, drawn,
//                                moving_until } (woke: wake time of the last waiting segment, since: when the
//                                current one was planned, leg: id and duration of the player's leg it follows,
//                                moving_until: end of the last transition of the camera that still moves, or null)
import { STAND_MS, trackMotion, jumpPos, nudgeEnd, sampleMotion, motionEnd } from "./ui/figure.js";

export const WAKE_KEY = "camera";

function axisInfo(mv, vv) {
  if (mv <= vv) return { fixed: Math.round((mv - vv) / 2) };
  return { lo: 0, hi: mv - vv, hiR: Math.floor(mv - vv) };
}

function clampR(ax, v) {
  if (ax.fixed !== undefined) return ax.fixed;
  return Math.min(ax.hiR, Math.max(ax.lo, Math.round(v)));
}

function clampF(ax, v) {
  if (ax.fixed !== undefined) return ax.fixed;
  return Math.min(ax.hi, Math.max(ax.lo, v));
}

export function createCamera(view) {
  return {
    seg: null,          // { key, x, y, dur, from, since, map, phase, wake }
    forceSnap: false,
    woke: null,
    segments: 0,
    frames: 0,
    mirror: { ch: [null, null], frame: null },

    snap() {
      this.forceSnap = true;
    },

    restAt(world, viewArt, pos) {
      const m = world.map, T = m.tile;
      const ax = [axisInfo(m.size[0] * T, viewArt[0]), axisInfo(m.size[1] * T, viewArt[1])];
      return [clampR(ax[0], pos[0] - viewArt[0] / 2), clampR(ax[1], pos[1] - viewArt[1] / 2)];
    },

    drawnAt(now) {
      return this.mirror.frame === this.frames ? sampleMotion(this.mirror, now) : null;
    },

    frame(world, viewArt, now) {
      this.frames++;
      const m = world.map;
      const p = world.player;
      const onMap = p.mapId === world.mapId;
      // debug:set:jumpfix:false draws jumps as before the G2 fix (evidence for the fly-in; never in normal use).
      const jump = onMap && p.jump && p.jump.frame == null && world.settings.jumpfix !== false ? p.jump : null;
      if (jump) {                                      // this render draws the jump (duration 0)
        jump.frame = this.frames;
        jump.drawn = now;
      }
      const leg = onMap ? p.leg : null;
      if (leg && leg.drawn == null && !jump) {        // this render starts the figure's transition
        leg.drawn = now;
        // ... from where the figure is drawn now (GPUI starts it there): the camera follows that way, not leg.from
        // (after a turn the figure catches up across the new way for the whole leg; the camera, clamped on the
        // other axis, jumped to the logical place and a stop then moved the map back, G2 review)
        const fresh = p.mirror && p.mirror.frame === this.frames - 1;
        leg.drawnFrom = fresh ? sampleMotion(p.mirror, now) : null;
      }
      const rest = onMap ? `rest${p.pos[0]},${p.pos[1]}` : "away";
      const key = `${world.mapId}|${viewArt[0]}x${viewArt[1]}|${leg ? "leg" + leg.id : rest}${jump ? "|jump" + jump.id : ""}`;
      const s = this.seg;
      if (s && s.key === key && !this.forceSnap && !jump && !(s.wake && now >= s.wake)) return this.drawn(s, now);
      const snap = this.forceSnap || !!jump || !s || s.map !== world.mapId;
      this.forceSnap = false;
      if (s && s.wake && now >= s.wake) this.woke = s.wake;
      const T = m.tile;
      const ax = [axisInfo(m.size[0] * T, viewArt[0]), axisInfo(m.size[1] * T, viewArt[1])];
      const half = [viewArt[0] / 2, viewArt[1] / 2];
      const out = { key, map: world.mapId, x: 0, y: 0, dur: STAND_MS, from: null, since: now, phase: "rest", wake: null,
        leg: leg ? leg.id : null, legDur: leg ? leg.dur : null, jump: jump ? jump.id : null };
      if (!onMap) {                        // the player is on another map: the middle of this one
        out.x = clampR(ax[0], (m.size[0] * T) / 2 - half[0]);
        out.y = clampR(ax[1], (m.size[1] * T) / 2 - half[1]);
      } else if (!leg || snap) {           // standing, or a jump (teleport, map change, snap): stand at once
        const pos = jump ? jumpPos(p, now) : leg ? posNow(leg, now - lagOf(leg, now)) : p.pos;
        out.x = clampR(ax[0], pos[0] - half[0]);
        out.y = clampR(ax[1], pos[1] - half[1]);
        if (snap) {
          out.dur = 0;                     // GPUI takes the value at once (no transition from the old place)
          out.phase = "jump";
        }
        if (leg) out.wake = now + 1;       // a leg runs: follow it from the next frame on
      } else {
        this.follow(out, leg, ax, half, now);
      }
      // GPUI shortens a transition back to its own start ("reversing"): never declare exactly that point.
      out.decl = this.segments + 1;                    // a new declaration (trackMotion: same target, new timing)
      const nudged = trackMotion(this.mirror, [out.x, out.y], out.dur, now, this.frames, out.phase === "move", out.decl);
      out.x = nudged[0];
      out.y = nudged[1];
      if (out.phase !== "move") {
        // A moved target (camera or player) still on its way: one wake-up at its end, then the rest positions are
        // declared whole (trackMotion; the figure's mirror is read before ui/figure.js draws it in this render).
        const ends = [nudgeEnd(this.mirror), onMap ? nudgeEnd(p.mirror) : null].filter((e) => e != null && e >= now);
        if (ends.length) {
          const w = Math.max(...ends) + 1;
          out.wake = out.wake ? Math.min(out.wake, w) : w;
        }
      }
      this.seg = out;
      this.segments++;
      const eng = view.engine;
      if (eng) {
        if (out.wake) eng.sched.at(WAKE_KEY, out.wake, () => { world.dirty = true; });
        else eng.sched.cancel(WAKE_KEY);
      }
      return this.drawn(out, now, true);
    },

    /** The segment for this render: its frame number and where GPUI draws the camera now (mirror). */
    drawn(seg, now, tracked) {
      if (!tracked) trackMotion(this.mirror, [seg.x, seg.y], seg.dur, now, this.frames, false, seg.decl);
      seg.frame = this.frames;
      seg.drawn = this.mirror.value ? [this.mirror.value[0], this.mirror.value[1]] : [seg.x, seg.y];
      return seg;
    },

    /** One leg: per axis constant, waiting at the clamp line, or linear between the clamp lines (see the head of
     *  this file). Times are leg times of the drawn figure: tl = now - lag; wake-up times go back to the clock
     *  (+ lag). */
    follow(out, leg, ax, half, now) {
      const lag = lagOf(leg, now);
      const tl = now - lag;
      const t0 = leg.t0, t1 = leg.t0 + leg.dur;
      const from = leg.drawnFrom || leg.from;            // where the figure's transition started (drawn)
      const axes = [];
      for (let i = 0; i < 2; i++) {
        const a = ax[i];
        const u0 = from[i] - half[i], u1 = leg.to[i] - half[i];
        if (a.fixed !== undefined || leg.dur <= 0 || Math.abs(u0 - u1) < 1e-6) {
          axes.push({ rest: clampR(a, u1) });
          continue;
        }
        const at = (v) => t0 + ((v - u0) / (u1 - u0)) * leg.dur;
        let sa = t0, sb = t1;
        if (u1 > u0) {
          if (u0 < a.lo) sa = at(a.lo);
          if (u1 > a.hi) sb = at(a.hi);
        } else {
          if (u0 > a.hi) sa = at(a.hi);
          if (u1 < a.lo) sb = at(a.lo);
        }
        if (sa >= sb) {                    // clamped on one side the whole way
          axes.push({ rest: clampR(a, u1) });
          continue;
        }
        // At the leg's ends exactly u0 and u1: interpolated, 528 - 255.5 came out as 272.4999… and rounded to another
        // pixel than the camera at rest (272.5 -> 273): the map moved 1 px back after a stop (G2 review).
        const u = (t) => clampF(a, t >= t1 ? u1 : t <= t0 ? u0 : u0 + (u1 - u0) * ((t - t0) / leg.dur));
        axes.push({ sa, sb, u, start: clampR(a, u(sa)), end: clampR(a, u(sb)) });
      }
      // The segment ends at the first event after tl: an axis reaches its clamp line (or the leg ends), or a
      // waiting axis starts.
      let te = Infinity, moving = false, waiting = false;
      for (const x of axes) {
        if (x.rest !== undefined) continue;
        if (tl < x.sa) {
          waiting = true;
          te = Math.min(te, x.sa);
        } else if (tl < x.sb) {
          moving = true;
          te = Math.min(te, x.sb);
        }
      }
      const val = (x, t) => (x.rest !== undefined ? x.rest : t < x.sa ? x.start : t >= x.sb ? x.end : x.u(t));
      if (!moving) {
        out.x = val(axes[0], tl);
        out.y = val(axes[1], tl);
        if (waiting) {                     // clamped at the start: stand until the drawn player crosses the line
          out.phase = "wait";
          out.wake = te + lag;
        }
        return;
      }
      // Moving: every axis to its value at te (a clamp line or the leg end: whole pixels; a cut: exact).
      const cur = [val(axes[0], tl), val(axes[1], tl)];
      const tgt = axes.map((x) => (x.rest !== undefined ? x.rest : te >= x.sb - 1e-9 ? x.end : te < x.sa ? x.start : x.u(te)));
      out.x = tgt[0];
      out.y = tgt[1];
      out.dur = Math.max(0, te - tl);      // ends when the drawn figure gets there (same speed and curve)
      out.phase = "move";
      out.from = { x: cur[0], y: cur[1] };
      if (axes.some((x) => x.rest === undefined && x.sb > te + 1e-6)) out.wake = te + lag;   // more to come in this leg
    },

    dump() {
      const s = this.seg;
      return s ? { phase: s.phase, x: s.x, y: s.y, dur: Math.round(s.dur), wake: s.wake, since: s.since,
        woke: this.woke || null, segments: this.segments, leg: s.leg,
        leg_dur: s.legDur == null ? null : Math.round(s.legDur), frame: s.frame, drawn: s.drawn || null,
        jump: s.jump || null, moving_until: motionEnd(this.mirror) } : null;
    },
  };
}

/** How much later than leg.t0 the figure's transition started (its first render; this one if not drawn yet). */
function lagOf(leg, now) {
  return Math.max(0, (leg.drawn != null ? leg.drawn : now) - leg.t0);
}

function posNow(leg, now) {
  const k = leg.dur > 0 ? Math.max(0, Math.min(1, (now - leg.t0) / leg.dur)) : 1;
  return [leg.from[0] + (leg.to[0] - leg.from[0]) * k, leg.from[1] + (leg.to[1] - leg.from[1]) * k];
}
