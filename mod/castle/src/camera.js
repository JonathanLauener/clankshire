// camera.js - the camera follows the player with the same duration and curve (linear), clamped to the map edges;
// a map smaller than the window stands in the middle (Spec 02 §6, plan/facts/S1.md Q6: lockstep, no jitter).
// It replaces the camera() method of the A3 scaffold in main.js.
//
// The world (ui/world.js) hangs in two nested layers that move by native transitions on left/top: the camera layer
// "world" and inside it the wait layer "world-wait"; the camera is the sum of both. In every render each layer
// declares a target and a duration per axis, and GPUI animates each from wherever it is drawn. A leg of the player
// is linear (in the free movement mode also diagonal); per axis the ideal camera is clamp(player - view/2), which
// is constant, then linear at the player's speed, then constant again. The whole of it is declared in the render
// that starts the leg (the render that starts the figure's transition, ui/figure.js). Per axis a plan for the sum:
//   - rest: stand at a value (clamped the whole way, a map smaller than the view, the player standing);
//   - move: from where the sum is drawn to the camera at the end of the moving part (a clamp line or the leg's end,
//     whole pixels) in the time until the drawn figure gets there;
//   - wait (clamped at the start: the drawn figure is within half a view of the edge and walks out of it): the sum
//     stands until the drawn figure crosses the clamp line and moves from there: the camera layer at the camera's
//     speed from now until the end of the moving part, the wait layer at the same speed against it until the
//     crossing, both in GPUI's own time from this render (no render at the crossing; G2 rework 4: a wake-up job
//     that started the moving part came late under load, the camera trailed the figure, and after a turn a stop
//     drew it back, test_walk_camera.py).
// Both layers of an axis are declared as one pair (pairPlan): each new plan starts both afresh with the durations
// of the plan, or keeps both, never one of them (review of G2 rework 4: a wait layer that kept a transition to the
// same target ending 14 ms later while the camera layer took a new one of 3.4 s threw the camera 21 px ahead of
// the figure; both kept a transition ending 1.7 s before the plan and the camera reached the clamp line early).
// GPUI keeps a running transition when the same target comes again, whatever the duration, and shortens one whose
// new target is its own start ("reversing", by its own progress: two layers of one axis shortened differently,
// so a stop while waiting threw the camera up to 47 px past the map edge and back). So a pair never declares such
// a target: it is moved by a few thousandths of a pixel (the camera layer's while the wait layer can go to or stay
// at 0, else both against each other), and a plan at rest with moved targets wakes once when they are reached and
// declares the whole values with duration 0. A sum already within AT_REST of its rest point stops there at once
// (both layers duration 0: invisible).
// Each axis has its own durations, so the axes need no common cut. The way starts where the figure's transition
// starts (leg.drawnFrom: the figure drawn in the render that starts it), which after a turn lies beside leg.from
// (the figure catches up across the new way), and on an axis where ui/figure.js keeps the figure's running
// transition (the same target, about to end: keptEnds) it ends with that (leg.drawnDur); the camera starts from
// where both layers are drawn. Drawn more than
// RESYNC_PX off the start of its way (the window was resized: the clamp lines moved), the sum goes there in
// STAND_MS and the next plan starts from it (a wake-up job; before, a waiting camera stood beyond the new map edge).
// One job still wakes the camera when the drawn figure crosses a clamp line (never a timer per tile): the dump shows
// "move" from then on, and the new plan hands the wait layer's part back to the camera layer (same duration, same
// path); it may come late without any effect on the picture.
// The declared values stay the same in every render of a segment (a re-render never restarts a transition).
// A new segment starts with a new leg, another map, another window size, a jump (teleport, map change, snap) or
// the wake-up job. Positions at rest are whole drawing pixels (crisp: whole device pixels; the wait layer at 0),
// never beyond the map edge (the far clamp line is floor(map - view) also while moving).
// Screen time: GPUI starts the figure's transition (full leg.dur, ui/figure.js) in the first render that draws the
// leg, `lag` ms after leg.t0. The camera works in the same time (leg time = now - lag): its moving part ends when the
// drawn figure arrives, and the wake-up job fires when the drawn figure crosses the clamp line. The job is planned
// here, inside render(); main.js arms the scheduler after this call (settle() ran before the render).
// Jumps (player.js p.jump): the first render that sees one draws the camera at the jump's point with duration 0
// (GPUI takes the value at once instead of animating from the old map's camera) and marks the jump drawn; a leg
// started with the jump is drawn first in the next render (leg.drawn), which the camera wakes for.
// Mirror: both layers follow gpui-kit motion.rs transition_with_status (declare(): the first value at once, duration
// 0 at once, the same target keeps the running transition, a target equal to its start shortens it by its progress),
// so the dump shows where GPUI draws the camera (camera_seg.drawn, player.drawn[].cam, log).
//
//   createCamera(view) -> camera
//     frame(world, viewArt, now) -> { x, y, dur, from, span, cam, camDur, wait, waitDur, since, map, frame, drawn }
//                                   x, y: the camera (where it goes; on a waiting axis where it stands), dur: until
//                                   it stops moving; cam/camDur and wait/waitDur: per axis what the camera layer and
//                                   the wait layer declare (world.js); from: where it is drawn when the segment
//                                   starts, span: { x0, x1, y0, y1 } every place of the segment (world.js draws that
//                                   rectangle, so nothing pops in at the edge); frame: number of this render; drawn:
//                                   [x, y] the camera GPUI draws in it). Marks leg.drawn (time of the first render of
//                                   a leg) and p.jump.drawn.
//     snap()                     the next frame jumps (teleport, map change)
//     restAt(world, viewArt, pos) -> [x, y] the camera at rest for a player standing at pos (whole pixels, clamped)
//     drawnAt(now)               -> [x, y] where GPUI draws the camera at `now` (mirrors of the last render), or null
//                                (player.js: a stop never puts the camera at rest behind where it is drawn)
//     dump()                     { phase, x, y, dur, wake, since, woke, segments, leg, leg_dur, frame, drawn,
//                                moving_until, log } (woke: wake time of the last waiting segment, since: when the
//                                current one was planned, leg: id and duration of the player's leg it follows,
//                                moving_until: end of the last transition of the camera that still moves, or null,
//                                log: per render what both layers declared and how GPUI draws them)
import { STAND_MS, jumpPos, nudgeEnd, sampleMotion, motionEnd, keptEnds } from "./ui/figure.js";
import { targetOf } from "./state.js";

export const WAKE_KEY = "camera";
const KEEP_LOG = 120;
const SAME = 0.0005;         // art px: closer values may be one f32 value in GPUI (device px): never declared as "other"
const AT_REST = 0.01;        // art px: a sum this close to its rest point stops there at once (invisible)
const HEADING = 0.005;       // art px: a pair whose targets add up to the rest point this closely is on its way there
const END_SLACK = 0.5;       // ms: a running transition ending this close to the plan's end is the plan's transition
const RESTART_SLACK = 4;     // ms: standing, a transition on its way there that ends later than declared by more restarts
const RESYNC_PX = 1;         // art px: a moving or waiting sum drawn this far off its way gets there in STAND_MS first
const OFFSETS = [0, 0.002, -0.002, 0.004, -0.004, 0.006, -0.006];   // art px: moved targets (pairPlan)

function r3(v) {
  return Math.round(v * 1000) / 1000;
}

function axisInfo(mv, vv) {
  if (mv <= vv) return { fixed: Math.round((mv - vv) / 2) };
  // The far clamp line is the whole pixel at rest (floor) for moving segments too: a moving camera clamped at the
  // fractional mv - vv went past the place it rests at and was drawn back at a stop (up to 1 px; a view of
  // 510.99998 art px made 577.0000153 against 577 at rest and a chain of reversing nudges, G2 rework 4).
  const hi = Math.floor(mv - vv);
  return { lo: 0, hi, hiR: hi };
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
    seg: null,          // { key, x, y, dur, from, span, cam, camDur, wait, waitDur, since, map, phase, wake }
    forceSnap: false,
    woke: null,
    segments: 0,
    frames: 0,
    mirror: { ch: [null, null], frame: null },     // the camera layer ("world"), as GPUI keeps it (declare())
    mirrorW: { ch: [null, null], frame: null },    // the wait layer ("world-wait"): 0 except while an axis waits
    log: [],            // what each render declared and how GPUI draws it (dump camera_seg.log)

    snap() {
      this.forceSnap = true;
    },

    restAt(world, viewArt, pos) {
      const m = world.map, T = m.tile;
      const ax = [axisInfo(m.size[0] * T, viewArt[0]), axisInfo(m.size[1] * T, viewArt[1])];
      return [clampR(ax[0], pos[0] - viewArt[0] / 2), clampR(ax[1], pos[1] - viewArt[1] / 2)];
    },

    drawnAt(now) {
      return this.layersAt(now, this.frames);
    },

    /** Where GPUI draws the camera (the sum of both layers) at `now`, if both were drawn in render `frame`. */
    layersAt(now, frame) {
      if (this.mirror.frame !== frame || this.mirrorW.frame !== frame) return null;
      const a = sampleMotion(this.mirror, now), b = sampleMotion(this.mirrorW, now);
      return a && b ? [a[0] + b[0], a[1] + b[1]] : null;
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
        // An axis whose target stays and whose running transition is about to end: ui/figure.js keeps it (GPUI
        // goes on with it), so the figure arrives there at its end, not at the leg's (review of G2 rework 4: the
        // camera crept across for the whole leg while the figure was there after 4 ms).
        const kept = fresh ? keptEnds(p.mirror, targetOf(p), Math.max(0, leg.dur), now, this.frames, true, `leg${leg.id}`) : [null, null];
        leg.drawnDur = kept.map((e) => (e != null && e - now < leg.dur ? e - now : null));
      }
      const rest = onMap ? `rest${p.pos[0]},${p.pos[1]}` : "away";
      const key = `${world.mapId}|${viewArt[0]}x${viewArt[1]}|${leg ? "leg" + leg.id : rest}${jump ? "|jump" + jump.id : ""}`;
      const s = this.seg;
      // debug:set:camera_wake_late:<ms> lets the camera's wake-up come that much later (a slow timer or frame under
      // load; evidence for G2 rework 4, never in normal use).
      const late = Math.max(0, Number(world.settings.camera_wake_late) || 0);
      if (s && s.key === key && !this.forceSnap && !jump && !(s.wake && now >= s.wake + late)) return this.drawn(s, now);
      const snap = this.forceSnap || !!jump || !s || s.map !== world.mapId;
      this.forceSnap = false;
      if (s && s.wake && now >= s.wake + late) this.woke = s.wake;
      // GPUI keeps a layer's transition state only while the layer is drawn in every render.
      const live = this.mirror.frame === this.frames - 1 && this.mirrorW.frame === this.frames - 1
        && [this.mirror, this.mirrorW].every((x) => x.ch[0] && x.ch[1]);
      if (!live) {
        this.mirror.ch = [null, null];
        this.mirrorW.ch = [null, null];
      }
      const T = m.tile;
      const ax = [axisInfo(m.size[0] * T, viewArt[0]), axisInfo(m.size[1] * T, viewArt[1])];
      const half = [viewArt[0] / 2, viewArt[1] / 2];
      const out = { key, map: world.mapId, x: 0, y: 0, dur: STAND_MS, from: null, span: null, since: now, phase: "rest",
        wake: null, leg: leg ? leg.id : null, legDur: leg ? leg.dur : null, jump: jump ? jump.id : null,
        cam: [0, 0], camDur: [0, 0], wait: [0, 0], waitDur: [0, 0], waits: [false, false], plans: [null, null] };
      const standAt = (v) => v.map((r) => ({ kind: snap ? "set" : "rest", v: r, now: r, dur: STAND_MS, keep: false }));
      if (!onMap) {                        // the player is on another map: the middle of this one
        out.plans = standAt([clampR(ax[0], (m.size[0] * T) / 2 - half[0]), clampR(ax[1], (m.size[1] * T) / 2 - half[1])]);
      } else if (!leg || snap) {           // standing, or a jump (teleport, map change, snap): stand at once
        const pos = jump ? jumpPos(p, now) : leg ? posNow(leg, now - lagOf(leg, now)) : p.pos;
        out.plans = standAt([clampR(ax[0], pos[0] - half[0]), clampR(ax[1], pos[1] - half[1])]);
        if (leg) out.wake = now + 1;       // a leg runs: follow it from the next frame on
      } else {
        this.follow(out, leg, ax, half, now, live);
      }
      if (snap) {
        out.dur = 0;                       // GPUI takes the value at once (no transition from the old place)
        out.phase = "jump";
      }
      // Per axis both layers' declarations for the plan of their sum (pairPlan).
      let restEnd = null;
      out.from = { x: 0, y: 0 };
      out.span = {};
      for (let i = 0; i < 2; i++) {
        const pl = out.plans[i];
        const cs = live ? this.mirror.ch[i] : null, ws = live ? this.mirrorW.ch[i] : null;
        const d = pairPlan(cs, ws, pl, now);
        out.cam[i] = d.C;
        out.camDur[i] = d.Dc;
        out.wait[i] = d.W;
        out.waitDur[i] = d.Dw;
        if (d.end != null && d.end >= now) restEnd = Math.max(restEnd == null ? -Infinity : restEnd, d.end);
        const sum = d.C + d.W;
        if (!out.waits[i]) out[i ? "y" : "x"] = sum;     // a waiting axis shows where it stands (follow)
        const drawn = cs && ws && pl.kind !== "set" ? sampleMotion1(cs, now) + sampleMotion1(ws, now) : pl.now;
        const vals = [drawn, sum, pl.v, pl.now].concat(pl.also || [], pl.mid !== undefined ? [pl.mid] : []);
        out.from[i ? "y" : "x"] = drawn;
        out.span[i ? "y0" : "x0"] = Math.min(...vals);
        out.span[i ? "y1" : "x1"] = Math.max(...vals);
      }
      // Moved targets still on their way: one wake-up at their end, then the whole values (pairPlan: duration 0);
      // the same for a moved target of the player standing (its mirror is read before ui/figure.js draws it).
      const ends = restEnd != null ? [restEnd] : [];
      if (out.phase === "rest" && onMap) {
        const e = nudgeEnd(p.mirror);
        if (e != null && e >= now) ends.push(e);
      }
      if (ends.length) {
        const w = Math.max(...ends) + 1;
        out.wake = out.wake ? Math.min(out.wake, w) : w;
      }
      this.seg = out;
      this.segments++;
      const eng = view.engine;
      if (eng) {
        if (out.wake) eng.sched.at(WAKE_KEY, out.wake + late, () => { world.dirty = true; });
        else eng.sched.cancel(WAKE_KEY);
      }
      return this.drawn(out, now, true);
    },

    /** The segment for this render: both layers declared to GPUI (the mirrors), its frame number and where GPUI
     *  draws the camera now. A re-render declares the same values: GPUI goes on with what runs. */
    drawn(seg, now, tracked) {
      for (const [mm, v, d] of [[this.mirror, seg.cam, seg.camDur], [this.mirrorW, seg.wait, seg.waitDur]]) {
        if (mm.frame !== this.frames && mm.frame !== this.frames - 1) mm.ch = [null, null];   // GPUI starts afresh
        mm.frame = this.frames;
        mm.value = [declare(mm, 0, v[0], d[0], now), declare(mm, 1, v[1], d[1], now)];
      }
      seg.frame = this.frames;
      const a = this.mirror.value, b = this.mirrorW.value;
      seg.drawn = [a[0] + b[0], a[1] + b[1]];
      const chs = (m) => m.ch.map((st) => (st ? [r3(st.from), r3(st.target), st.start, Math.round(st.dur)] : null));
      this.log.push({ t: now, frame: this.frames, phase: seg.phase, new: !!tracked, x: r3(seg.x), y: r3(seg.y),
        dur: Math.round(seg.dur), drawn: seg.drawn.map(r3), ch: chs(this.mirror), wait: chs(this.mirrorW) });
      if (this.log.length > KEEP_LOG) this.log.shift();
      return seg;
    },

    /** One leg (see the head of this file): per axis a plan for the sum of both layers (out.plans: rest, move or
     *  wait, each with its own durations). Times are leg times of the drawn figure: tl = now - lag; wake-up times
     *  go back to the clock (+ lag). live: both layers were drawn in the last render (else GPUI takes the values
     *  at once, and the next frame plans the way from there). */
    follow(out, leg, ax, half, now, live) {
      const lag = lagOf(leg, now);
      const tl = now - lag;
      const from = leg.drawnFrom || leg.from;            // where the figure's transition started (drawn)
      const plan = [];
      for (let i = 0; i < 2; i++) {
        const a = ax[i];
        // The figure's way on this axis: the leg's duration, or a kept transition's (frame(): leg.drawnDur).
        const dur = leg.drawnDur && leg.drawnDur[i] != null ? leg.drawnDur[i] : leg.dur;
        const t0 = leg.t0, t1 = leg.t0 + dur;
        const u0 = from[i] - half[i], u1 = leg.to[i] - half[i];
        if (a.fixed !== undefined || dur <= 0 || Math.abs(u0 - u1) < 1e-6) {
          plan.push({ rest: clampR(a, u1), now: clampR(a, u1) });
          continue;
        }
        const at = (v) => t0 + ((v - u0) / (u1 - u0)) * dur;
        let sa = t0, sb = t1;
        if (u1 > u0) {
          if (u0 < a.lo) sa = at(a.lo);
          if (u1 > a.hi) sb = at(a.hi);
        } else {
          if (u0 > a.hi) sa = at(a.hi);
          if (u1 < a.lo) sb = at(a.lo);
        }
        if (sa >= sb) {                    // clamped on one side the whole way
          plan.push({ rest: clampR(a, u1), now: clampR(a, u1) });
          continue;
        }
        // At the leg's ends exactly u0 and u1: interpolated, 528 - 255.5 came out as 272.4999… and rounded to another
        // pixel than the camera at rest (272.5 -> 273): the map moved 1 px back after a stop (G2 review).
        const u = (t) => clampF(a, t >= t1 ? u1 : t <= t0 ? u0 : u0 + (u1 - u0) * ((t - t0) / dur));
        // A waiting axis stands on its clamp line (start, whole), not on u(sa): that is the line up to float noise
        // (576.9999999 against 577), which made reversing nudges that gave way only at rest (G2 rework 4).
        const start = clampR(a, u(sa)), end = clampR(a, u(sb));
        if (tl >= sb - 1e-9) plan.push({ rest: end, now: end });
        else if (tl >= sa - 1e-9) plan.push({ move: end, sb, u, now: u(tl) });
        else plan.push({ wait: start, end, sa, sb, u, now: start });
      }
      const runs = plan.filter((x) => x.rest === undefined).map((x) => x.sb - tl);
      const restDur = runs.length ? Math.max(...runs) : STAND_MS;
      let moving = false, waiting = false, wake = Infinity;
      for (let i = 0; i < 2; i++) {
        const x = plan[i];
        const cs = this.mirror.ch[i], ws = this.mirrorW.ch[i];
        const drawn = live ? sampleMotion1(cs, now) + sampleMotion1(ws, now) : x.now;
        if (x.wait !== undefined) {
          out.waits[i] = true;
          out[i ? "y" : "x"] = x.wait;
        }
        if (x.rest !== undefined) {
          // Far off (the window was resized): there in STAND_MS, not over the other axis' whole way.
          out.plans[i] = { kind: "rest", v: x.rest, now: x.rest, dur: Math.abs(drawn - x.rest) > RESYNC_PX ? STAND_MS : restDur,
            keep: true };
          continue;
        }
        if (x.move !== undefined) moving = true;
        else {
          waiting = true;
          wake = Math.min(wake, x.sa + lag);   // the drawn figure crosses the clamp line: "move" from then on
        }
        if (!live) {                       // nothing drawn to start from: GPUI takes the value now, plan again next frame
          out.plans[i] = { kind: "set", v: x.now, now: x.now };
          wake = Math.min(wake, now + 1);
        } else if (Math.abs(drawn - x.now) > RESYNC_PX && (x.wait !== undefined || x.sb - tl > STAND_MS)) {
          // Drawn off its way (the window was resized: the clamp lines moved): back on it in STAND_MS. A moving
          // axis goes on from there (two pieces, as a wait); a waiting one stands there and plans again then (a
          // third piece, standing between the two, is more than two layers can draw).
          if (x.move !== undefined) {
            out.plans[i] = { kind: "wait", v: x.move, mid: x.u(tl + STAND_MS), now: x.now, dw: STAND_MS, dc: x.sb - tl };
          } else {
            out.plans[i] = { kind: "move", v: x.wait, now: x.now, dur: STAND_MS, also: [x.end] };
            wake = Math.min(wake, now + STAND_MS + 1);
          }
        } else if (x.move !== undefined) {
          out.plans[i] = { kind: "move", v: x.move, now: x.now, dur: x.sb - tl };   // ends when the drawn figure gets there
        } else {
          out.plans[i] = { kind: "wait", v: x.end, now: x.wait, dw: x.sa - tl, dc: x.sb - tl };
        }
      }
      if (moving || waiting) out.dur = Math.max(...runs);
      out.phase = moving ? "move" : waiting ? "wait" : "rest";
      if (wake < Infinity) out.wake = wake;
    },

    dump() {
      const s = this.seg;
      const ends = [motionEnd(this.mirror), motionEnd(this.mirrorW)].filter((e) => e != null);
      return s ? { phase: s.phase, x: s.x, y: s.y, dur: Math.round(s.dur), wake: s.wake, since: s.since,
        woke: this.woke || null, segments: this.segments, leg: s.leg,
        leg_dur: s.legDur == null ? null : Math.round(s.legDur), frame: s.frame, drawn: s.drawn || null,
        jump: s.jump || null, moving_until: ends.length ? Math.max(...ends) : null, log: this.log.slice() } : null;
    },
  };
}

// ---- GPUI's transition of one layer channel (gpui-kit motion.rs transition_with_status, linear) ----------------
function progress(st, now) {
  return st.dur > 0 ? Math.max(0, Math.min(1, (now - st.start) / st.dur)) : 1;
}

function sampleMotion1(st, now) {
  return st.from + (st.target - st.from) * progress(st, now);
}

function endOf(st) {
  return st.start + st.dur;
}

function runs(st, now) {
  return st.from !== st.target && now < endOf(st);
}

/** One declaration of a layer channel as GPUI takes it: -> the value this render draws (m.ch[c]: GPUI's state).
 *  First value and duration 0: at once; the same target: the running transition goes on whatever the duration; a
 *  new target: from the value drawn now, a target equal to the running transition's start shortened by its
 *  progress ("reversing"). */
function declare(m, c, target, dur, now) {
  const st = m.ch[c];
  if (!st) {
    m.ch[c] = { from: target, target, start: now, dur: Math.max(0, dur), rf: 1 };
    return target;
  }
  if (!(dur > 0)) {
    if (st.from !== target || st.target !== target) m.ch[c] = { from: target, target, start: now, dur: 0, rf: 1 };
    return target;
  }
  const k = progress(st, now);
  const sampled = st.from + (st.target - st.from) * k;
  if (st.target === target) return sampled;
  const rf = target === st.from ? Math.max(0, Math.min(1, k * st.rf + (1 - st.rf))) : 1;
  m.ch[c] = { from: sampled, target, start: now, dur: dur * rf, rf };
  return dur * rf > 0 ? sampled : target;
}

/** Whether a layer channel declared with (X, D) is drawn on the straight way from where it is now to X in D ms:
 *  never a target GPUI would keep with another end, nor one it would shorten (its running transition's start),
 *  nor one within SAME of either (it might be the same f32 value in GPUI). */
function fits(st, X, D, now) {
  if (Math.abs(X - st.target) < SAME) {
    if (X !== st.target) return false;
    return !runs(st, now) || Math.abs(endOf(st) - (now + D)) <= END_SLACK;
  }
  return !(Math.abs(X - st.from) < SAME && runs(st, now));
}

/** Both layers of one axis for a plan of their sum -> { C, Dc, W, Dw, end } (camera layer and wait layer: target and
 *  duration; end: when moved targets of a plan at rest are reached, the wake-up that then declares the whole values).
 *  cs, ws: GPUI's state of both channels (null: not drawn in the last render, GPUI takes the values at once).
 *  plan.kind: "set" (at once), "rest" (v in dur; keep: a pair already on its way there keeps its end however late),
 *  "move" (to v in dur), "wait" (to mid in dw ms, mid = where the sum stands by default, then on to v by dc). Each
 *  new plan starts both channels afresh with the plan's durations, or keeps both. A target GPUI would keep with
 *  another end or shorten is moved by a few thousandths (OFFSETS): the camera layer's alone while the wait layer
 *  can go to (or stay at) 0, else against the wait layer's (their sum still ends at v). */
function pairPlan(cs, ws, plan, now) {
  if (plan.kind === "set" || !cs || !ws) return { C: plan.now, Dc: 0, W: 0, Dw: 0, end: null };
  const c0 = sampleMotion1(cs, now), w0 = sampleMotion1(ws, now), s0 = c0 + w0;
  const cr = runs(cs, now), wr = runs(ws, now);
  const v = plan.v;
  if (plan.kind === "wait") {
    // The sum goes to mid in dw ms and on to v by dc: the camera layer at the speed of the second piece all the
    // way, the wait layer makes up the difference until dw (it stands: against the camera layer).
    const mid = plan.mid !== undefined ? plan.mid : s0;
    const speed = (v - mid) / (plan.dc - plan.dw);
    const bc = c0 + speed * plan.dc, bw = v - bc;
    for (const n of OFFSETS) {
      const C = bc + n, W = bw - n;
      if (fits(cs, C, plan.dc, now) && fits(ws, W, plan.dw, now)) return { C, Dc: plan.dc, W, Dw: plan.dw, end: null };
    }
    return { C: s0, Dc: 0, W: 0, Dw: 0, end: null };
  }
  const D = plan.dur;
  if (plan.kind === "rest") {
    if (!cr && !wr && cs.target === v && ws.target === 0) return { C: v, Dc: D, W: 0, Dw: D, end: null };
    if (Math.abs(s0 - v) <= AT_REST) return { C: v, Dc: 0, W: 0, Dw: 0, end: null };   // stops there at once
    // Already on its way there, both layers ending together: keep it (standing: not later than declared).
    if ((cr || wr) && Math.abs(cs.target + ws.target - v) <= HEADING && !(cr && wr && Math.abs(endOf(cs) - endOf(ws)) > END_SLACK)) {
      const end = Math.max(cr ? endOf(cs) : -Infinity, wr ? endOf(ws) : -Infinity);
      if (plan.keep || end <= now + D + RESTART_SLACK) {
        return { C: cs.target, Dc: end - now, W: ws.target, Dw: end - now, end: cs.target === v && ws.target === 0 ? null : end };
      }
    }
  }
  const cands = [];
  if (Math.abs(cs.target + ws.target - v) <= HEADING) cands.push([cs.target, ws.target]);   // its own way there
  for (const n of OFFSETS) cands.push([v + n, 0]);
  for (const n of OFFSETS) if (n) cands.push([v - n, n]);
  for (const [C, W] of cands) {
    if (fits(cs, C, D, now) && fits(ws, W, D, now)) {
      return { C, Dc: D, W, Dw: D, end: plan.kind === "rest" && (C !== v || W !== 0) ? now + D : null };
    }
  }
  return { C: plan.kind === "rest" ? v : s0, Dc: 0, W: 0, Dw: 0, end: null };
}

/** How much later than leg.t0 the figure's transition started (its first render; this one if not drawn yet). */
function lagOf(leg, now) {
  return Math.max(0, (leg.drawn != null ? leg.drawn : now) - leg.t0);
}

function posNow(leg, now) {
  const k = leg.dur > 0 ? Math.max(0, Math.min(1, (now - leg.t0) / leg.dur)) : 1;
  return [leg.from[0] + (leg.to[0] - leg.from[0]) * k, leg.from[1] + (leg.to[1] - leg.from[1]) * k];
}
