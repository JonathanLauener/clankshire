// figure.js - draws a figure (route A, plan/FACTS.md "Figuren-Technik"): an outer div of cell size at
// pos - anchor with a linear left/top transition, inside it a clip window (overflow_hidden), inside that the
// whole sheet as image() with a negative left/top for the column and row of the current frame.
// The rest of the engine only knows figureElement(fig, r) and propElement(prop, r).
//
//   figureFrame(fig, sprite, now, animOn) -> { row, col, anim }   anim from pure/anim.js with its fallbacks;
//       col = anim.col + frame; the frame is 0 while animations are off and when animates() is false.
//   animates(fig, anim)    -> whether this figure's slot plays its frames (main.js runs the animation timer
//       only while a drawn figure animates)
//   STILL_PLAYER           the standing player shows frame 0 of its idle slot (a sitting one plays sit), see below
//   figureElement(fig, r)  -> element with the fixed id "fig-<id>" (null without sprite)
//   propFrame(prop, now, animOn) -> frame index of a prop strip
//   propElement(prop, r)   -> element with the fixed id "prop-<id>"
//   motionOf(fig)          -> { duration, easing: "linear" }: declared in every render, also standing
//   trackMotion(m, target, dur, now, frame, nudge, decl) -> target   follows GPUI's transition state of one element
//       (gpui-kit motion.rs transition_with_status: the first value is taken at once, a new target transitions from
//       the value drawn at that instant, duration 0 takes the target at once, a target equal to the start of the
//       running transition shortens it by the part already gone, "reversing"). m.value = what this render draws.
//       nudge (only for a leg, never at rest): such a reversing target, while that transition still runs, is moved
//       by a thousandth of a drawing pixel, so the declared duration holds. Without nudge (at rest) a moved target
//       gives way to the real one once its transition is over (positions at rest are whole drawing pixels, Spec 02
//       §6); while it still runs GPUI goes on to it (lockstep) and nudgeEnd(m) says when to draw again (unless it
//       would run clearly longer than declared: then it gives way at once, see below).
//       An element not drawn in the previous render starts afresh (GPUI drops its state).
//       The same target declared again keeps GPUI's running transition whatever the new duration. When that
//       transition (still moving) would end clearly later than the declaration says (a stop: the rest of a cut
//       leg's long transition, G2 review: the camera crept on for 2 s and the map moved 1 device pixel late), or,
//       for a new declaration `decl` (a new leg, a new camera segment), clearly earlier (a diagonal into the wall a
//       straight leg was going to: the axis kept the straight leg's timing and the figure was drawn up to 17 px off
//       its way, the camera then jumped), the target is moved by a thousandth of a pixel (on the far side) so that
//       GPUI takes the declared duration; at rest it gives way to the whole value afterwards like a reversing nudge.
//   keptEnds(m, target, dur, now, frame, nudge, decl) -> [end|null, end|null]   per axis the end of a running
//                             transition trackMotion would keep for that declaration (camera.js: the figure's way)
//   nudgeEnd(m)            -> when the moved target of a mirror is reached (end of its transition), or null
//   sampleMotion(m, now)   -> [x, y] where GPUI draws the element at `now` (the transitions of the last render), or
//                             null without a state (player.js decides a stop from it)
//   motionEnd(m)           -> when the last transition of a mirror that still moves ends (GPUI draws frames until
//                             then), or null (dump: nothing creeps on after a stop)
//   jumpPos(p, now)        -> where the player is drawn in a jump frame (player.js p.jump; camera.js marks it)
//   figureMotion(fig, r, which) -> { to, lin, fresh, follow }   what the element of another figure (which "fig") or
//                             its tag ("tag", ui/tag.js) declares in this render, see below
// The player (G2): in the render that draws a jump (teleport, map change, snap; camera.js sets jump.frame) its
// element declares the jump's point with duration 0, so GPUI does not animate from the old place (the fly-in of
// the G2 user test); the mirror's values of every render go to p.drawnLog (dump player.drawn).
// The other figures (B1 rework 1, review b1v1; Spec 02 §6 "Sprünge ohne Hereinfliegen"): an element not drawn in the
// previous render (the player changed the map, a new figure, a figure stepping out of a door onto the shown map) is
// new to GPUI, which takes its first value at once; declared as leg.to it stood at the end of its straight leg at
// once and waited there. So its first render declares where the figure is now (posOf, duration 0) and asks for the
// next render at once: on_size_change of the new element runs after the layout of that render (no timer per
// figure). That next render declares the rest of the leg with the time left until the leg's end, not its whole
// duration; later renders declare leg.to and leg.dur as before (GPUI keeps a running transition to the same target).
// "Drawn in the previous render" is told by the render number (camera.js frame); fig.drawState keeps it per element.
// Sizes come from the manifest (cell, anchor, cols, rows, prop size); nothing here knows a picture size.
import { div, image } from "gpui-kit";
import { resolveAnim, frameAt } from "../pure/anim.js";
import { targetOf, posOf } from "../state.js";

export const STAND_MS = 16;      // transition declared while standing (an instant move, e.g. teleport)
const REVERSE_NUDGE = 0.002;     // drawing pixels (trackMotion)
const RESTART_SLACK = 4;         // ms: a running transition of the same target ending this much later restarts
const EARLY_SLACK = 20;          // ms: ... or, for a new declaration, ending this much earlier (and still running)
const KEEP_DRAWN = 120;
const KEEP_DECL = 12;

export function trackMotion(m, target, dur, now, frame, nudge, decl) {
  const fresh = m.frame == null || (m.frame !== frame && m.frame !== frame - 1);
  if (fresh) m.ch = [null, null];
  m.frame = frame;
  const out = [target[0], target[1]];
  const value = [0, 0];
  const from = [0, 0];
  for (let c = 0; c < 2; c++) {
    let tg = out[c];
    const st = m.ch[c];
    const how = decide(st, tg, dur, now, nudge, decl);
    if (how === "set") {
      if (!st || st.from !== tg || st.target !== tg) m.ch[c] = { from: tg, target: tg, orig: tg, start: now, dur: Math.max(0, dur), decl };
      else st.decl = decl;
      value[c] = tg;
      from[c] = tg;
      continue;
    }
    const k = st.dur > 0 ? Math.max(0, Math.min(1, (now - st.start) / st.dur)) : 1;
    const sampled = st.from + (st.target - st.from) * k;
    if (how === "new") {
      const orig = tg;
      // Only while that transition still runs (finished, GPUI's factor is 1) and never at rest (the caller).
      if (nudge && Math.abs(tg - st.from) < REVERSE_NUDGE / 2 && k > 0 && k < 1) tg = st.from + REVERSE_NUDGE;
      m.ch[c] = { from: sampled, target: tg, orig, start: now, dur, decl };
      out[c] = tg;
    } else if (how === "give") {
      // At rest the moved target gives way to the real one once its transition is over (G2 review: the camera
      // stood on x.002); a transition of a thousandth of a pixel, invisible. At once if that transition would end
      // clearly later than declared (a stop: a moved target of a long leg kept GPUI drawing for seconds).
      m.ch[c] = { from: sampled, target: tg, orig: tg, start: now, dur, decl };
    } else if (how === "retime") {
      // The same target (also one moved before), but the running transition ends clearly later (or, newly
      // declared, earlier) than declared (see the head): moved by a thousandth beyond the target, never onto the
      // running target itself (GPUI would keep it).
      const sg = tg >= sampled ? 1 : -1;
      let moved = tg + sg * REVERSE_NUDGE;
      if (moved === st.target) moved = tg - sg * REVERSE_NUDGE;
      m.ch[c] = { from: sampled, target: moved, orig: tg, start: now, dur, decl };
      out[c] = moved;
    } else {
      out[c] = st.target;            // the same target (as declared before): GPUI goes on, whatever the duration
      st.decl = decl;
    }
    value[c] = sampled;
    from[c] = m.ch[c].from;
  }
  m.value = value;
  m.from = from;
  return out;
}

/** What trackMotion does with one axis: "set" (taken at once), "new" (a new target), "give" (a moved target gives
 *  way at rest), "retime" (the same target with the declared duration), "keep" (GPUI goes on as it runs). */
function decide(st, tg, dur, now, nudge, decl) {
  if (!st || dur <= 0) return "set";
  const k = st.dur > 0 ? Math.max(0, Math.min(1, (now - st.start) / st.dur)) : 1;
  if (tg !== st.target && tg !== st.orig) return "new";
  if (!nudge && tg === st.orig && st.target !== tg && (k >= 1 || st.start + st.dur > now + Math.max(0, dur) + RESTART_SLACK)) return "give";
  if (st.from !== st.target && k < 1 && retime(st, now, dur, decl)) return "retime";
  return "keep";
}

/** Per axis: the end of a running transition that trackMotion would keep for this declaration (GPUI goes on with
 *  it instead of the declared duration: the same target, a transition about to end), else null. camera.js asks
 *  before ui/figure.js declares the player's leg: on such an axis the figure arrives then, not at the leg's end. */
export function keptEnds(m, target, dur, now, frame, nudge, decl) {
  const fresh = !m || m.frame == null || (m.frame !== frame && m.frame !== frame - 1);
  return [0, 1].map((c) => {
    const st = fresh ? null : m.ch[c];
    if (decide(st, target[c], dur, now, nudge, decl) !== "keep" || st.from === st.target) return null;
    const end = st.start + st.dur;
    return end > now ? end : null;
  });
}

/** Whether a running transition of the same target must take the declared duration (trackMotion). */
function retime(st, now, dur, decl) {
  const end = st.start + st.dur, want = now + Math.max(0, dur);
  if (end > want + RESTART_SLACK) return true;
  // Earlier: only with a good part still to go (a transition about to end, e.g. a glide's last lag ms, ends anyway).
  return decl !== undefined && st.decl !== decl && end < want - EARLY_SLACK && end - now > EARLY_SLACK;
}

export function nudgeEnd(m) {
  let end = null;
  for (const st of (m && m.ch) || []) if (st && st.target !== st.orig) end = Math.max(end == null ? -Infinity : end, st.start + st.dur);
  return end;
}

export function motionEnd(m) {
  let end = null;
  for (const st of (m && m.ch) || []) if (st && st.from !== st.target) end = Math.max(end == null ? -Infinity : end, st.start + st.dur);
  return end;
}

export function sampleMotion(m, now) {
  if (!m || !m.ch || !m.ch[0] || !m.ch[1]) return null;
  return m.ch.map((st) => {
    const k = st.dur > 0 ? Math.max(0, Math.min(1, (now - st.start) / st.dur)) : 1;
    return st.from + (st.target - st.from) * k;
  });
}

export function jumpPos(p, now) {
  return p.leg && p.leg.drawn == null ? p.leg.from : posOf(p, now);
}

// The standing player does not play its idle slot (frame 0 only). Reason: the player is always on the map, so an
// idle with several frames would wake the animation timer and redraw the window for ever, against Spec 02 §5 and
// §13 ("nichts animiert: etwa 0 Fenster-Zeichnungen") and the A3 acceptance "Ruhe". This overrides the frames and
// fps of the content (Spec 01 §2, §3: the placeholder "du" has idle with 2 frames at 2 fps). The conflict is open
// (A3 report, question to the user); false lets the standing player play idle like every other figure.
// Only the slot actually shown counts: a sitting player (G2, player.js; the user asked for an animation when
// standing still) plays the frames and fps of its "sit" slot from the content like every figure, and the animation
// timer runs while it sits if that slot has more than one frame. A character without "sit" falls back to idle
// (Spec 01 §3), which stays still. The same stillness holds during a leg marked `still` (player.js, free mode: the
// few-ms rest leg onto whole pixels and the slow drift onto a tile keep the standing slot, third G2 user test:
// "walk animation off or very calm"), so a drift of 10 s never runs the animation timer.
export const STILL_PLAYER = true;

export function animates(fig, anim) {
  if (!anim || !(anim.frames > 1)) return false;
  return !(STILL_PLAYER && fig.isPlayer && (!fig.leg || fig.leg.still) && anim.slot === "idle");
}

export function motionOf(fig) {
  return { duration: fig.leg ? Math.max(0, fig.leg.dur) : STAND_MS, easing: "linear" };
}

/** What the element `which` ("fig" or "tag") of a figure other than the player declares in this render (see the
 *  head): { to: [x, y] drawing pixels of the anchor point, lin: { duration, easing }, fresh: the element was not drawn
 *  in the previous render, follow: the next render must come at once (fresh while walking) }. Called once per render
 *  and element; a second call in the same render gives the same answer. Without a render number (r.camera.frame) it
 *  declares as before: leg.to with the leg's duration. */
export function figureMotion(fig, r, which) {
  const frame = r && r.camera ? r.camera.frame : null;
  if (frame == null) return { to: targetOf(fig), lin: motionOf(fig), fresh: false, follow: false };
  const all = fig.drawState || (fig.drawState = {});
  const st = all[which] || (all[which] = { frame: null, freshFrame: null, out: null });
  if (st.frame === frame && st.out) return st.out;
  const shown = st.frame != null && st.frame === frame - 1;
  let out;
  if (!shown) {
    out = { to: posOf(fig, r.now), lin: { duration: 0, easing: "linear" }, fresh: true, follow: !!fig.leg };
    st.freshFrame = frame;
  } else if (st.freshFrame === frame - 1 && fig.leg) {
    const left = fig.leg.t0 + Math.max(0, fig.leg.dur) - r.now;
    out = { to: fig.leg.to, lin: { duration: Math.max(0, left), easing: "linear" }, fresh: false, follow: false };
  } else {
    out = { to: targetOf(fig), lin: motionOf(fig), fresh: false, follow: false };
  }
  st.frame = frame;
  st.out = out;
  if (which === "fig") logDeclared(fig, r.now, frame, out);
  return out;
}

/** fig.declLog (dump figures[].drawn): what the figure's element declared, one entry per change (a new element, a
 *  new target or duration), the newest KEEP_DECL. */
function logDeclared(fig, now, frame, out) {
  const log = fig.declLog || (fig.declLog = []);
  const last = log[log.length - 1];
  const x = round2(out.to[0]), y = round2(out.to[1]), dur = Math.round(out.lin.duration);
  if (!out.fresh && last && last.x === x && last.y === y && last.dur === dur && last.frame === frame - 1) {
    last.frame = frame;
    return;
  }
  const leg = fig.leg;
  log.push({ t: now, frame, x, y, dur, fresh: out.fresh, map: fig.mapId,
    leg: leg ? { from: [round2(leg.from[0]), round2(leg.from[1])], to: [round2(leg.to[0]), round2(leg.to[1])], t0: leg.t0,
      end: leg.t0 + Math.max(0, leg.dur) } : null });
  if (log.length > KEEP_DECL) log.shift();
}

/** The next render at once (figureMotion follow): runs after the layout of the render that drew the new element. */
export function askNextRender(el) {
  return el.on_size_change((_size, cx) => cx.notify());
}

export function figureFrame(fig, sprite, now, animOn) {
  const anim = resolveAnim(sprite, fig.anim || "idle", fig.dir || "down");
  const f = animOn && animates(fig, anim) ? frameAt(anim, now - (fig.since || 0)) : 0;
  return { row: anim.row, col: anim.col + f, anim };
}

export function figureElement(fig, r) {
  const ch = r.assets.character(fig.charId, r.theme);
  const sp = ch && ch.sprite;
  const sheet = sp && r.assets.sheet(sp, r.N);
  if (!sheet) return null;
  const a = r.u.a;
  const [cw, chh] = sp.cell;
  const [ax, ay] = sp.anchor;
  const [sw, sh] = r.assets.sheetSize(sp);
  const fr = figureFrame(fig, sp, r.now, r.animOn);
  let t = targetOf(fig);
  let lin = motionOf(fig);
  let follow = false;
  if (!fig.isPlayer) {
    const mo = figureMotion(fig, r, "fig");
    t = mo.to;
    lin = mo.lin;
    follow = mo.follow;
  } else {
    const cam = r.camera || {};
    const jumpNow = !!(fig.jump && fig.jump.frame != null && fig.jump.frame === cam.frame);
    if (jumpNow) {                     // drawn there at once (no transition from the old place or map)
      t = jumpPos(fig, r.now);
      lin = { duration: 0, easing: "linear" };
    }
    fig.mirror = fig.mirror || { ch: [null, null], frame: null };
    const decl = jumpNow ? `jump${fig.jump.id}` : fig.leg ? `leg${fig.leg.id}` : "rest";
    t = trackMotion(fig.mirror, t, lin.duration, r.now, cam.frame, !!fig.leg && !jumpNow, decl);
    const log = fig.drawnLog || (fig.drawnLog = []);
    const v = fig.mirror.value, f = fig.mirror.from;
    log.push({ t: r.now, map: r.world ? r.world.mapId : fig.mapId, x: round2(v[0]), y: round2(v[1]),
      from: [round2(f[0]), round2(f[1])], to: [round2(t[0]), round2(t[1])], dur: Math.round(lin.duration),
      jump: jumpNow ? fig.jump.id : null, leg: fig.leg ? fig.leg.id : null,
      cam: cam.drawn ? [round2(cam.drawn[0]), round2(cam.drawn[1])] : null });
    if (log.length > KEEP_DRAWN) log.shift();
  }
  const fid = `fig-${fig.id}`;
  let clip = div().absolute().left(0).top(0).w(a(cw)).h(a(chh)).overflow_hidden()
    .child(image(sheet).id(`${fid}-sheet`).absolute()
      .left(a(-fr.col * cw)).top(a(-fr.row * chh)).w(a(sw)).h(a(sh)));
  if (fig.state === "needs_you" && r.animOn !== false) {
    // Hop while the agent needs the user (Spec 04 §3): wrapper with .loop("top"). C4: not while animations are off
    // or paused (r.animOn): a native loop redraws the window at the display's rate whatever the animation timer does.
    const hop = Math.max(1, Math.round(chh / 16));
    clip = clip.loop("top", { from: 0, to: r.u.aLoop(-hop), period: 600 });
  }
  let el = div().id(fid).absolute()
    .left(a(t[0] - ax)).top(a(t[1] - ay)).w(a(cw)).h(a(chh))
    .transition("left", lin).transition("top", lin)
    .child(clip);
  if (fig.dim) el = el.opacity(0.35);
  if (follow) el = askNextRender(el);
  return el;
}

function round2(v) {
  return Math.round(v * 100) / 100;
}

export function propFrame(prop, now, animOn) {
  if (!animOn || !(prop.frames > 1)) return 0;
  return frameAt({ frames: prop.frames, fps: prop.fps, loop: true }, now);
}

export function propElement(prop, r) {
  const file = r.assets.propFile(prop, r.N);
  if (!file || !Array.isArray(prop.size) || !Array.isArray(prop.at_px)) return null;
  const a = r.u.a;
  const [w, h] = prop.size;
  const [ax, ay] = prop.anchor || [0, 0];
  const frames = prop.frames > 1 ? prop.frames : 1;
  const f = propFrame(prop, r.now, r.animOn);
  const pid = `prop-${prop.id}`;
  const still = { duration: STAND_MS, easing: "linear" };
  return div().id(pid).absolute().left(a(prop.at_px[0] - ax)).top(a(prop.at_px[1] - ay)).w(a(w)).h(a(h))
    .transition("left", still).transition("top", still)
    .overflow_hidden()
    .child(image(file).id(`${pid}-img`).absolute().left(a(-f * w)).top(0).w(a(w * frames)).h(a(h)));
}
