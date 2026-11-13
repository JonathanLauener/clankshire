// tag.js - name tags and bubbles (Spec 04 §3), drawn in the tag layer (Spec 02 §4 point 6) in world
// coordinates with the same transition as their figure (same duration, same curve; plan/facts/S1.md S4).
//
//   tagLines(fig, world, strings, assets) -> [name, line2 | null]
//       line 2 only for figures with an agent: "<task>: <activity word>" (task cut to strings.tagTaskMax),
//       "wartet auf dich" (blocked), "fertig" (done), "Fehler" (error).
//       F1 (Spec 05 §5): a figure of another player (fig.remote, systems/presence.js) has its name and, while it is
//       away, "away"; a figure whose agent another player talks to gets a third line "Lau is on it".
//   talkersOf(world, address) -> names of the other players (world.players) talking to that agent now (F1); only for
//       an agent of the shared realm (the relay's ids have no machine prefix: a laptop's local "t3" is not "burg/t3")
//   tagLevel(fig, world) -> the character's level for the tag (E3, Spec 04 §13: small beside the name), or null: level 0,
//       no statistics yet (world.levels of systems/stats.js), "show levels" off (client.json levels: false), the
//       player's own figure and other players' figures (fig.remote), test figures (fig.test); pure/stats.js
//   tagProgress(fig, world) -> 0..1 or null: agent.progress (a fraction, or a percentage above 1)
//   tagElement(fig, r) -> element with the fixed id "tag-<id>", or null (player, dimmed figure but an away player, no
//       sprite).
//       Position and transition from ui/figure.js figureMotion (B1 rework 1): a tag not drawn in the previous render
//       starts where its figure is now, like the figure's element.
//       Centred over the figure, bottom edge 4 drawing pixels above the head (sprite.head_top); dark half
//       transparent plate with a 2 px stripe in the character's tag_color on the left; bubble above it
//       (fig.bubble: "!", "?", "✓", "×", "z"), bobbing with .loop("top").
import { div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { figureMotion, askNextRender } from "./figure.js";
import { alpha } from "./skin.js";
import { stripMachine } from "../pure/ids.js";
import { tagLevel } from "../pure/stats.js";

export { tagLevel };

const GAP = 4;          // drawing pixels between the head and the tag (Spec 04 §3)
const STRIPE = 2;       // width of the colour stripe (Spec 04 §3)

function cut(s, n) {
  const t = String(s ?? "");
  return t.length > n ? t.slice(0, Math.max(1, n - 1)) + "…" : t;
}

export function tagLines(fig, world, strings, assets) {
  const ch = assets.character(fig.charId, world.theme);
  const name = fig.name || ch.name || fig.id;
  if (fig.remote) return [name, fig.away && strings.presence ? strings.presence.away : null];
  const agent = agentOf(fig, world);
  if (!agent) return [name, null];
  const lines = [name, agentLine(agent, world, strings)];
  const on = talkersOf(world, agent.address);
  if (on.length && strings.presence) lines.push(strings.presence.onIt(on.join(", ")));
  return lines;
}

function agentLine(agent, world, strings) {
  if (agent.status === "blocked") return strings.tagWaiting;
  if (agent.status === "done") return strings.tagDone;
  if (agent.status === "error") return strings.tagError;
  const words = (world.theme && world.theme.activity_words) || {};
  const word = agent.activity ? words[agent.activity] || agent.activity : null;
  const task = agent.task ? cut(agent.task, strings.tagTaskMax) : null;
  if (task && word) return `${task}: ${word}`;
  return task || word || null;
}

export function talkersOf(world, address) {
  const ps = world && world.players;
  if (!ps || address == null) return [];
  const ag = (world.agents || []).find((a) => a && a.address === address);
  if (!ag || typeof ag.project !== "string" || !ag.project.startsWith("shared:")) return [];   // local: nobody else's
  const id = stripMachine(address);
  const out = [];
  for (const p of Object.values(ps)) if (p && !p.away && p.talk === id && p.name) out.push(p.name);
  return out.sort();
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
  if (fig.isPlayer || (fig.dim && !fig.remote)) return null;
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
  const level = tagLevel(fig, r.world);
  const rows = lines.filter(Boolean).map((l) => div().child(l));
  // E3: the level beside the name, dimmed (one font size only: whole multiples of font_px, Spec 04 §3)
  if (level != null && r.strings.stats) {
    rows[0] = h_flex().gap(a(fp / 2)).child(div().child(lines[0]))
      .child(div().text_color(skin.colors.dim).child(r.strings.stats.tagLevel(level)));
  }
  const text = v_flex().children(rows)
    .when(progress != null, (el) => el.child(skin.bar(progress, { w: fp * 8 })));
  const plate = skin.textBase(div().relative().bg(alpha(skin.colors.panel, 0.7)).pl(a(STRIPE + 2)).pr(a(2)))
    .whitespace_nowrap()
    .child(div().absolute().left(0).top(0).h_full().w(a(STRIPE)).bg(ch.tag_color || skin.colors.accent))
    .child(text);
  let box = v_flex().size_full().items_center().justify_end();
  if (fig.bubble) {
    let b = skin.textBase(div().relative().px(a(2)).mb(a(1)).bg(alpha(skin.colors.panel, 0.85))
      .text_color(bubbleColour(fig.bubble, skin.colors)));
    // C4: the bubble bobs only while animations run (r.animOn): "Animationen aus" brings the load to about zero
    if (r.animOn !== false) b = b.loop("top", { from: 0, to: r.u.aLoop(-2), period: 900 });
    b = b.child(fig.bubble);
    box = box.child(b);
  }
  box = box.child(plate);
  const el = div().id(`tag-${fig.id}`).absolute()
    .left(a(t[0] - W / 2)).top(a(bottom - H)).w(a(W)).h(a(H))
    .transition("left", lin).transition("top", lin)
    .child(box);
  return mo.follow ? askNextRender(el) : el;
}
