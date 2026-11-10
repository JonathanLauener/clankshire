// camera.js - the camera follows the player with the same duration and curve (linear), clamped to the map edges;
// a map smaller than the window stands in the middle (Spec 02 §6, plan/facts/S1.md Q6: lockstep, no jitter).
// It replaces the camera() method of the A3 scaffold in main.js.
//
// The world layer (ui/world.js) moves by a native transition on left/top: in every render it declares the camera
// target and a duration, and GPUI animates from wherever the layer is drawn. A run of the player is one linear
// leg; along its axis the ideal camera is clamp(player - view/2), which is constant, then linear at the player's
// speed, then constant again. That is drawn as one segment per leg:
//   - the part where the camera is clamped at the start: it stands (one job in the scheduler wakes it at the
//     moment the player crosses the clamp line, never a timer per tile);
//   - the linear part: target = clamp at the moment it ends (leg end or the far clamp line), duration = the time
//     until then. Same speed and curve as the player, so the figure keeps its screen column.
// The declared values stay the same in every render of a segment (a re-render never restarts the transition).
// A new segment starts with a new leg, another map, another window size, a teleport (snap) or the wake-up job.
// Camera positions are whole drawing pixels (crisp: whole device pixels), never beyond the map edge.
// Screen time: GPUI starts the figure's transition (full leg.dur, ui/figure.js) in the first render that draws the
// leg, `lag` ms after leg.t0. The camera works in the same time (leg time = now - lag): its segment ends when the
// drawn figure arrives, and the wake-up job fires when the drawn figure crosses the clamp line. The job is planned
// here, inside render(); main.js arms the scheduler after this call (settle() ran before the render).
//
//   createCamera(view) -> camera
//     frame(world, viewArt, now) -> { x, y, dur, from, since, map }   (from: start of a moving segment or null;
//                                   world.js draws the union of from and target, so nothing pops in at the edge)
//                                   marks leg.drawn (time of the first render of a leg)
//     snap()                     the next frame jumps (teleport, map change)
//     dump()                     { phase, x, y, dur, wake, since, woke, segments, leg, leg_dur }  (woke: wake time
//                                   of the last waiting segment, since: when the current one was planned, leg: id
//                                   and duration of the player's leg it follows)
import { STAND_MS } from "./ui/figure.js";

export const WAKE_KEY = "camera";

function axisInfo(mv, vv) {
  if (mv <= vv) return { fixed: Math.round((mv - vv) / 2) };
  return { lo: 0, hi: mv - vv, hiR: Math.floor(mv - vv) };
}

function clampR(ax, v) {
  if (ax.fixed !== undefined) return ax.fixed;
  return Math.min(ax.hiR, Math.max(ax.lo, Math.round(v)));
}

export function createCamera(view) {
  return {
    seg: null,          // { key, x, y, dur, from, since, map, phase, wake }
    forceSnap: false,
    woke: null,
    segments: 0,

    snap() {
      this.forceSnap = true;
    },

    frame(world, viewArt, now) {
      const m = world.map;
      const p = world.player;
      const onMap = p.mapId === world.mapId;
      const leg = onMap ? p.leg : null;
      if (leg && leg.drawn == null) leg.drawn = now;   // this render starts the figure's transition
      const rest = onMap ? `rest${p.pos[0]},${p.pos[1]}` : "away";
      const key = `${world.mapId}|${viewArt[0]}x${viewArt[1]}|${leg ? "leg" + leg.id : rest}`;
      const s = this.seg;
      if (s && s.key === key && !this.forceSnap && !(s.wake && now >= s.wake)) return s;
      const snap = this.forceSnap || !s || s.map !== world.mapId;
      this.forceSnap = false;
      if (s && s.wake && now >= s.wake) this.woke = s.wake;
      const T = m.tile;
      const ax = [axisInfo(m.size[0] * T, viewArt[0]), axisInfo(m.size[1] * T, viewArt[1])];
      const half = [viewArt[0] / 2, viewArt[1] / 2];
      const out = { key, map: world.mapId, x: 0, y: 0, dur: STAND_MS, from: null, since: now, phase: "rest", wake: null,
        leg: leg ? leg.id : null, legDur: leg ? leg.dur : null };
      if (!onMap) {                        // the player is on another map: the middle of this one
        out.x = clampR(ax[0], (m.size[0] * T) / 2 - half[0]);
        out.y = clampR(ax[1], (m.size[1] * T) / 2 - half[1]);
      } else if (!leg || snap) {           // standing, or a jump (teleport, map change): stand at once
        const pos = leg ? posNow(leg, now - lagOf(leg, now)) : p.pos;
        out.x = clampR(ax[0], pos[0] - half[0]);
        out.y = clampR(ax[1], pos[1] - half[1]);
        if (leg) out.wake = now + 1;       // jumped in the middle of a leg: follow from the next frame on
      } else {
        this.follow(out, leg, ax, half, now);
      }
      this.seg = out;
      this.segments++;
      const eng = view.engine;
      if (eng) {
        if (out.wake) eng.sched.at(WAKE_KEY, out.wake, () => { world.dirty = true; });
        else eng.sched.cancel(WAKE_KEY);
      }
      return out;
    },

    /** One leg: per axis constant, or the linear part between the clamp lines (see the head of this file).
     *  Times are leg times of the drawn figure: tl = now - lag; the wake-up time goes back to the clock (+ lag). */
    follow(out, leg, ax, half, now) {
      const lag = lagOf(leg, now);
      const tl = now - lag;
      const t0 = leg.t0, t1 = leg.t0 + leg.dur;
      let ta = t0, tb = t1, moving = false;
      const target = [0, 0], start = [0, 0];
      for (let i = 0; i < 2; i++) {
        const a = ax[i];
        const u0 = leg.from[i] - half[i], u1 = leg.to[i] - half[i];
        if (a.fixed !== undefined || leg.dur <= 0 || u0 === u1) {
          target[i] = start[i] = clampR(a, u1);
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
          target[i] = start[i] = clampR(a, u1);
          continue;
        }
        const u = (t) => u0 + (u1 - u0) * ((t - t0) / leg.dur);
        start[i] = clampR(a, u(sa));
        target[i] = clampR(a, u(sb));
        ta = sa;
        tb = sb;
        moving = true;
      }
      if (!moving) {
        out.x = target[0];
        out.y = target[1];
        out.phase = "rest";
        return;
      }
      if (tl < ta) {                       // clamped at the start: stand until the drawn player crosses the line
        out.x = start[0];
        out.y = start[1];
        out.phase = "wait";
        out.wake = ta + lag;
        return;
      }
      out.x = target[0];
      out.y = target[1];
      out.dur = Math.max(0, tb - tl);      // ends when the drawn figure gets there (same speed and curve)
      out.phase = "move";
      out.from = { x: start[0], y: start[1] };
    },

    dump() {
      const s = this.seg;
      return s ? { phase: s.phase, x: s.x, y: s.y, dur: Math.round(s.dur), wake: s.wake, since: s.since,
        woke: this.woke || null, segments: this.segments, leg: s.leg,
        leg_dur: s.legDur == null ? null : Math.round(s.legDur) } : null;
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
