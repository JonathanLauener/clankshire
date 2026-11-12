// tag.js - name tags and bubbles (Spec 04 §3), drawn in the tag layer (Spec 02 §4 point 6) in world
// coordinates with the same transition as their figure (same duration, same curve; plan/facts/S1.md S4).
//
//   tagLines(fig, world, strings, assets) -> [name, line2 | null]
//       line 2 only for figures with an agent: "<task>: <activity word>" (task cut to strings.tagTaskMax),
//       "wartet auf dich" (blocked), "fertig" (done), "Fehler" (error).
//   tagProgress(fig, world) -> 0..1 or null: agent.progress (a fraction, or a percentage above 1)
//   tagElement(fig, r) -> element with the fixed id "tag-<id>", or null (player, dimmed figure, no sprite).
//       Position and transition from ui/figure.js figureMotion (B1 rework 1): a tag not drawn in the previous render
//       starts where its figure is now, like the figure's element.
//       Centred over the figure, bottom edge 4 drawing pixels above the head (sprite.head_top); dark half
//       transparent plate with a 2 px stripe in the character's tag_color on the left; bubble above it
//       (fig.bubble: "!", "?", "✓", "×", "z"), bobbing with .loop("top").
import { div } from "gpui-kit";
import { v_flex } from "gpui-base";
import { figureMotion, askNextRender } from "./figure.js";
import { alpha } from "./skin.js";

const GAP = 4;          // drawing pixels between the head and the tag (Spec 04 §3)
const STRIPE = 2;       // width of the colour stripe (Spec 04 §3)

function cut(s, n) {
  const t = String(s ?? "");
  return t.length > n ? t.slice(0, Math.max(1, n - 1)) + "…" : t;
}

export function tagLines(fig, world, strings, assets) {
  const ch = assets.character(fig.charId, world.theme);
  const name = fig.name || ch.name || fig.id;
  const agent = agentOf(fig, world);
  if (!agent) return [name, null];
  if (agent.status === "blocked") return [name, strings.tagWaiting];
  if (agent.status === "done") return [name, strings.tagDone];
  if (agent.status === "error") return [name, strings.tagError];
  const words = (world.theme && world.theme.activity_words) || {};
  const word = agent.activity ? words[agent.activity] || agent.activity : null;
  const task = agent.task ? cut(agent.task, strings.tagTaskMax) : null;
  if (task && word) return [name, `${task}: ${word}`];
  return [name, task || word || null];
}

function agentOf(fig, world) {
  return fig.agentId ? (world.agents || []).find((x) => x.id === fig.agentId || x.address === fig.agentId) || null : null;
}

export function tagProgress(fig, world) {
  const ag = agentOf(fig, world);
  const p = ag ? Number(ag.progress) : NaN;
  if (!ag || ag.progress == null || !Number.isFinite(p)) return null;
  return Math.max(0, Math.min(1, p > 1 ? p / 100 : p));
}

function bubbleColour(sym, colors) {
  if (sym === "!") return colors.warn;
  if (sym === "✓") return colors.ok;
  if (sym === "×") return colors.accent;
  return colors.dim;
}

export function tagElement(fig, r) {
  if (fig.isPlayer || fig.dim) return null;
  const ch = r.assets.character(fig.charId, r.theme);
  const sp = ch && ch.sprite;
  if (!sp) return null;
  const a = r.u.a;
  const skin = r.skin;
  const fp = skin.fontPx;
  const lines = tagLines(fig, r.world, r.strings, r.assets);
  const mo = figureMotion(fig, r, "tag");            // where the figure's element goes (a new tag as a new figure)
  const t = mo.to;
  const headTop = typeof sp.head_top === "number" ? sp.head_top : 0;
  const bottom = t[1] - sp.anchor[1] + headTop - GAP;     // bottom edge of the tag, drawing pixels
  const W = fp * 30, H = fp * 7;                          // the box the plate is centred in
  const lin = mo.lin;

  const progress = tagProgress(fig, r.world);
  const text = v_flex().children(lines.filter(Boolean).map((l) => div().child(l)))
    .when(progress != null, (el) => el.child(skin.bar(progress, { w: fp * 8 })));
  const plate = skin.textBase(div().relative().bg(alpha(skin.colors.panel, 0.7)).pl(a(STRIPE + 2)).pr(a(2)))
    .whitespace_nowrap()
    .child(div().absolute().left(0).top(0).h_full().w(a(STRIPE)).bg(ch.tag_color || skin.colors.accent))
    .child(text);
  let box = v_flex().size_full().items_center().justify_end();
  if (fig.bubble) {
    const b = skin.textBase(div().relative().px(a(2)).mb(a(1)).bg(alpha(skin.colors.panel, 0.85))
      .text_color(bubbleColour(fig.bubble, skin.colors)))
      .loop("top", { from: 0, to: r.u.aLoop(-2), period: 900 })
      .child(fig.bubble);
    box = box.child(b);
  }
  box = box.child(plate);
  const el = div().id(`tag-${fig.id}`).absolute()
    .left(a(t[0] - W / 2)).top(a(bottom - H)).w(a(W)).h(a(H))
    .transition("left", lin).transition("top", lin)
    .child(box);
  return mo.follow ? askNextRender(el) : el;
}
