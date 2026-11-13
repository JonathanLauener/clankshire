// notices.js - the notice column at the top right (Spec 04 §4, package B4), drawn in the screen layer by the system
// notices (systems/notices.js layers). At most four notices (pure noticeView), below them "+ n more". Each: portrait,
// title ("Mira needs you", "Mira is done", "Mira has a problem", "Message"), project and task, one line of detail
// (the prompt's title from strings noticeTitles looked up now, the command cut in the middle so both ends show), the
// state ("Sent…", "Did not work…"); the top notice carries the keys of its kind (up to two per action, as the world's
// key map has them: "1/Z Yes · 2/U No · 3/I Terminal", W2) and a frame in the accent colour.
// Every text is looked up when drawing (Spec 04 §18): a language switch shows at once. Colours, font and portrait come
// from the theme (skin.js); nothing here assumes a picture size. The portrait keeps its size (flex_none); the text
// column takes the rest (min width 0) and wraps, so a long command shows its start and its end (clipMiddle) inside
// the card. F1: "Lau is on it" while another player has the agent's dialog view or terminal open (ui/tag.js talkersOf).
//
//   noticeKeys(n)            -> the actions offered for the notice (Spec 04 §4 table): confirmation with quick answer
//                               1 2 3 G; question, login, error and a confirmation without quick answer 3 G R; done
//                               3 G X; after an answer that did not work 3 G; a message X
//   noticeTitle(n, name, S)  -> the title line
//   hintKeys(keys, act, S)   -> the key text of an action's hint: up to HINT_KEYS of its keys in world.keys (client.json
//                               "keys" over input.js DEFAULT_KEYS), joined with "/" ("1/Z"), or null without a key
//   noticeHints(n, keys, S)  -> [{ action, keys, label }] of the hints the top notice shows
//   noticeLine(n, S)         -> the detail line ("Run Bash? npm test", "Welche Farbe? (Rot · Grün)", the error, the
//                               last words of a done agent, the message), or null
//   noticeText(t, S)         -> one of the system's own texts kept as { key, ...values } (an answer's error, a message:
//                               stillBlocked, failed { reason, error }, travel { name, project }, noFigure, noTile
//                               { name }) in the language of now; a plain string is returned as it is
//   noticesElement(world, r, view) -> the column (absolute, top right) or null without notices
import { div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { keyName } from "../strings.js";
import { alpha } from "./skin.js";
import { clipMiddle } from "../pure/notices.js";
import { agentName } from "../teleport.js";
import { talkersOf } from "./tag.js";

const EDGE = 4;              // distance from the window edge, drawing pixels (as ui/hud.js)
export const DETAIL_MAX = 64;
const WIDTH_FONTS = 26;      // width of the column in multiples of the theme's font size
const LABELS = { answer1: "yes", answer2: "no", answer3: "terminal", teleport: "go", waypoint: "way", mark_read: "read" };
export const HINT_KEYS = 2;  // keys shown per action (K1: every answer has two, 1/Z, 2/U, 3/I)

export function noticeKeys(n) {
  if (!n) return [];
  if (n.kind === "message") return ["mark_read"];
  if (n.state === "failed") return ["answer3", "teleport"];
  if (n.kind === "permission") return n.quick ? ["answer1", "answer2", "answer3", "teleport"] : ["answer3", "teleport", "waypoint"];
  if (n.kind === "done") return ["answer3", "teleport", "mark_read"];
  return ["answer3", "teleport", "waypoint"];
}

export function hintKeys(keys, act, S) {
  const list = keys && Array.isArray(keys[act]) ? keys[act].filter((k) => typeof k === "string" && k) : [];
  return list.length ? list.slice(0, HINT_KEYS).map((k) => keyName(k, S)).join("/") : null;
}

export function noticeHints(n, keys, S) {
  return noticeKeys(n).map((act) => {
    const k = hintKeys(keys, act, S);
    if (!k) return null;
    const label = n.kind === "message" && act === "mark_read" ? S.notices.keys.dismiss : S.notices.keys[LABELS[act]];
    return { action: act, keys: k, label };
  }).filter(Boolean);
}

export function noticeTitle(n, name, S) {
  const N = S.notices;
  if (n.kind === "message") return N.message;
  if (n.kind === "done") return N.done(name);
  if (n.kind === "error") return N.problem(name);
  return N.needs(name);
}

export function noticeText(t, S) {
  if (t == null) return null;
  if (typeof t !== "object") return String(t);
  const N = S.notices;
  if (t.key === "failed") {
    const own = t.reason && S.dialog && S.dialog.errors ? S.dialog.errors[t.reason] : null;
    return N.failed(own || t.error || "?");
  }
  if (t.key === "travel") return N.travel(t.name, t.project);
  if (t.key === "noFigure" || t.key === "noTile") return N[t.key](t.name);
  const v = N[t.key];
  return typeof v === "function" ? v() : v != null ? String(v) : String(t.key);
}

export function noticeLine(n, S) {
  if (n.text) return noticeText(n.text, S);
  let d = n.detail != null && n.detail !== "" ? clipMiddle(String(n.detail), DETAIL_MAX) : null;
  if (d && Array.isArray(n.options) && n.options.length) d = `${d} (${n.options.join(" · ")})`;
  const pt = n.prompt ? (S.noticeTitles && S.noticeTitles[n.prompt]) || null : n.kind === "auth" ? S.notices.auth : null;
  if (pt && d) return /[?？]$/.test(pt) ? `${pt} ${d}` : `${pt}: ${d}`;
  return pt || d || null;
}

function card(world, r, n, top) {
  const s = r.skin, a = r.u.a, S = r.strings, c = s.colors;
  const name = n.address != null ? agentName(world, r.assets, n.address) : null;
  const ag = n.address != null ? (world.agents || []).find((x) => x.address === n.address) : null;
  const lines = [s.text(noticeTitle(n, name, S), { color: top ? c.text : c.text })];
  const sub = [ag ? ag.spaceName || n.project : n.project, n.task].filter(Boolean).join(" · ");
  if (sub) lines.push(s.text(sub, { dim: true }));
  const line = noticeLine(n, S);
  if (line) lines.push(s.text(line));
  const on = n.address != null ? talkersOf(world, n.address) : [];      // F1: another player talks to it (Spec 05 §5)
  if (on.length && S.presence) lines.push(s.text(S.presence.onIt(on.join(", ")), { color: c.warn }));
  if (n.state === "sent") lines.push(s.text(S.notices.sent, { color: c.ok }));
  else if (n.state === "failed") lines.push(s.text(noticeText(n.error, S) || S.notices.stillBlocked, { color: c.warn }));
  if (top) {
    const hints = noticeHints(n, world.keys || {}, S).map((h) => s.keyHint(h.keys, h.label));
    if (hints.length) lines.push(h_flex().flex_wrap().gap(a(s.fontPx / 2)).children(hints));
  }
  const pic = n.char ? s.portrait(n.char) : (ag && ag.char ? s.portrait(ag.char) : null);
  const fig = !pic && n.address != null ? [...world.figures.values()].find((f) => f.agentId === n.address) : null;
  const img = pic || (fig ? s.portrait(fig.charId) : null);
  const portrait = img ? div().flex_none().child(img) : null;
  const body = v_flex().flex_1().min_w(a(0)).overflow_hidden().gap(a(1))
    .children(lines.map((l) => div().w_full().whitespace_normal().child(l)));
  return h_flex().id(`notice-${n.id}`).w_full().items_start().gap(a(s.fontPx / 2)).p(a(s.fontPx / 4))
    .bg(alpha(c.panel, 0.88)).border(a(top ? s.borderPx : 1)).border_color(top ? c.accent : alpha(c.panel_border, 0.6))
    .children([portrait, body].filter(Boolean));
}

export function noticesElement(world, r, view) {
  if (!view || !view.shown.length) return null;
  const s = r.skin, a = r.u.a, S = r.strings;
  const width = Math.max(s.fontPx * 12, Math.min(s.fontPx * WIDTH_FONTS, Math.floor((r.viewArt ? r.viewArt[0] : 400) * 0.45)));
  let col = v_flex().id("notices").absolute().right(a(EDGE)).top(a(EDGE)).w(a(width)).gap(a(2))
    .children(view.shown.map((n, i) => card(world, r, n, i === 0)));
  if (view.more > 0) col = col.child(h_flex().justify_end().child(s.plate(div().child(S.notices.more(view.more)))));
  return s.textBase(col);
}
