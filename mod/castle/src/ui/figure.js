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
// Sizes come from the manifest (cell, anchor, cols, rows, prop size); nothing here knows a picture size.
import { div, image } from "gpui-kit";
import { resolveAnim, frameAt } from "../pure/anim.js";
import { targetOf } from "../state.js";

export const STAND_MS = 16;      // transition declared while standing (an instant move, e.g. teleport)

// The standing player does not play its idle slot (frame 0 only). Reason: the player is always on the map, so an
// idle with several frames would wake the animation timer and redraw the window for ever, against Spec 02 §5 and
// §13 ("nichts animiert: etwa 0 Fenster-Zeichnungen") and the A3 acceptance "Ruhe". This overrides the frames and
// fps of the content (Spec 01 §2, §3: the placeholder "du" has idle with 2 frames at 2 fps). The conflict is open
// (A3 report, question to the user); false lets the standing player play idle like every other figure.
// Only the slot actually shown counts: a sitting player (G2, player.js; the user asked for an animation when
// standing still) plays the frames and fps of its "sit" slot from the content like every figure, and the animation
// timer runs while it sits if that slot has more than one frame. A character without "sit" falls back to idle
// (Spec 01 §3), which stays still.
export const STILL_PLAYER = true;

export function animates(fig, anim) {
  if (!anim || !(anim.frames > 1)) return false;
  return !(STILL_PLAYER && fig.isPlayer && !fig.leg && anim.slot === "idle");
}

export function motionOf(fig) {
  return { duration: fig.leg ? Math.max(0, fig.leg.dur) : STAND_MS, easing: "linear" };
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
  const t = targetOf(fig);
  const lin = motionOf(fig);
  const fid = `fig-${fig.id}`;
  let clip = div().absolute().left(0).top(0).w(a(cw)).h(a(chh)).overflow_hidden()
    .child(image(sheet).id(`${fid}-sheet`).absolute()
      .left(a(-fr.col * cw)).top(a(-fr.row * chh)).w(a(sw)).h(a(sh)));
  if (fig.state === "needs_you") {
    // Hop while the agent needs the user (Spec 04 §3): wrapper with .loop("top").
    const hop = Math.max(1, Math.round(chh / 16));
    clip = clip.loop("top", { from: 0, to: r.u.aLoop(-hop), period: 600 });
  }
  let el = div().id(fid).absolute()
    .left(a(t[0] - ax)).top(a(t[1] - ay)).w(a(cw)).h(a(chh))
    .transition("left", lin).transition("top", lin)
    .child(clip);
  if (fig.dim) el = el.opacity(0.35);
  return el;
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
