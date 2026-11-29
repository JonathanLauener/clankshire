// dialog.js - the logic of the dialog view (Spec 04 §5, Spec 03 §5–§7; package B3), pure: the agent's situation,
// the options of the input panel, the action menu, the history file, Markdown as plain text and the pages of the
// answer panel.
//
//   situation(agent, fig, leaderId) -> { kind, prompt, quick, detail, question, choices }
//       kind: "resident" (no agent), "leader" (the theme's leader without agent), "starting", "working",
//       "permission" (Bash or a file change: quick answers), "plan", "question", "auth", "blocked" (unknown
//       prompt), "error", "done", "idle". prompt = parsePrompt kind (bash, update, write, plan, answer);
//       detail = the command, path or question; choices = the options of a question (to read only).
//   OPTIONS / boxOptions(sit) -> ["yes", "no", "terminal"] for quick answers (Spec 03 §7: "Ja" = enter, "Nein" = esc;
//       never "Yes, always"), ["terminal"] for everything that is answered in the terminal (plan, question, auth,
//       unknown prompt, start-up), [] when the box is a text field. Questions of AskUserQuestion are not answered
//       with keys: the report shows only the first question, a digit answers one question of several and moves on
//       (plan/facts/S3.md 4d), so a key is not a sure answer.
//   menuItems(agent, o) -> the action menu (Tab): "terminal" · "interrupt" (working or blocked) · "seen" (done) ·
//       "dismiss", for the leader also "commands"; without agent "order" (a resident: the command menu with the figure
//       chosen) or "talk" and "commands" (the leader: her terminal, started first; the command menu); last "follow"
//       or "unfollow" (C1, Spec 04 §10, PLAN §13). o = { leader: the figure is the theme's leader, following }.
//       Interrupt and dismiss ask first (confirm).
//   KEYS / keymap(override) -> { action: [keystrokes] } of the dialog view (Spec 04 §5, overridable with client.json
//       "keys" under the same action names), and actionOf(map, keystroke).
//   safeId(s)              -> the file name part the hook writes (hooks/clankshire-hook.sh id(): [A-Za-z0-9_.:-], at most
//                             200 characters, "." and ".." become "_")
//   parseHistory(text, opts) -> { entries, session, bad, total }: the JSONL history of one terminal (Spec 03 §5)
//       { ts, session, role: "user" | "agent", text } per line; lines that do not parse (a line still being written)
//       are skipped; entries are those of the running session (the session of the newest entry), oldest first.
//   historyEntries(list)   -> the same from a list of objects (fake source: tests/fixtures/dialog-*.json "history")
//   markdownBlocks(text)   -> [{ text, code }] one per source line: Markdown as plain text (emphasis, inline code,
//       headings, links, quotes and list marks reduced to text), lines of fenced code blocks marked code
//   charUnits(ch)          -> estimated advance of one character in em (narrow, wide, capitals, others)
//   wrapBlocks(blocks, layout) -> visual lines [{ text, code }]; layout = { width (em of the text font that fit in a
//       line), codeCols (characters of the code font per line), minEm (optional: no character counts less than this,
//       e.g. 0.6 for a font whose characters may all be 0.6 em wide, a monospaced one) }: words wrapped greedily (a
//       word longer than a line is cut), code lines cut at codeCols, an empty source line stays an empty line
//   paginate(text, layout) -> pages [[{ text, code }]], layout.rows lines per page; at least one (empty) page
//   bookOf(entries, layout) -> [{ role, text, pages, ts }] (pages per entry), computed once per text and layout
//   stepPage(book, at, dir) -> the next position { entry, page } (dir +1 / -1) over the pages of every entry, or the
//       same position at either end
//   composeText(lines, current) -> the message: the committed lines (Umschalt+Enter) and the field's text, joined by
//       "\n"; trailing empty lines dropped, "" when only white space is left
//   floatLift(t, period, px) -> whole device pixels a panel floats up at time t (ms): px · (1 − cos 2πt/period) / 2,
//       rounded; 0 without period or px. Changes only 2·px times per period (the animation clock redraws then).
//   nineSlice(o)           -> pieces of a frame picture (Spec 01 §5 "dialog": box and bubble, nine parts, corners fixed,
//       edges and middle repeated) for a target of w × h device pixels: [{ x, y, w, h, ox, oy, sw, sh }] = a clip window
//       at x, y of w × h that shows the whole picture (sw × sh at factor k) shifted by ox, oy. o = { size: [w, h]
//       in zp, border: [l, t, r, b] in zp, k, w, h }. A part thinner than MIN_TILE device pixels is stretched instead
//       of repeated (too many pieces otherwise); null when the picture or the target does not fit the border.
// No imports outside pure/, no side effects.
import { parsePrompt, QUICK_PROMPTS } from "./notices.js";

export const OPTIONS = { yes: "yes", no: "no", terminal: "terminal" };
export const ACK_MS = 2500;          // the acknowledgement line stays this long before the activity shows
export const FAIL_MS = 5000;         // an answer that leaves the agent blocked this long did not work (Spec 03 §7)

export function situation(agent, fig, leaderId) {
  const out = { kind: null, prompt: null, quick: false, detail: null, question: null, choices: [] };
  if (!agent) {
    out.kind = fig && leaderId && fig.charId === leaderId ? "leader" : "resident";
    return out;
  }
  if (agent.starting) {
    out.kind = "starting";
    return out;
  }
  const st = agent.status;
  if (st === "blocked") {
    const p = parsePrompt(agent);
    out.prompt = p.kind;
    out.detail = p.detail;
    if (agent.kind === "question" || p.kind === "answer") {
      out.kind = "question";
      out.question = p.detail;
      out.choices = p.options.slice();
    } else if (agent.kind === "auth") {
      out.kind = "auth";
    } else if (p.kind === "plan") {
      out.kind = "plan";
    } else if (agent.kind === "permission" && QUICK_PROMPTS.indexOf(p.kind) >= 0) {
      out.kind = "permission";
      out.quick = true;
    } else {
      out.kind = "blocked";
    }
    return out;
  }
  if (st === "working" || st === "error" || st === "done" || st === "idle") {
    out.kind = st;
    if (st === "error") out.detail = agent.msg != null ? String(agent.msg) : null;
    return out;
  }
  out.kind = "idle";
  return out;
}

export function boxOptions(sit) {
  if (!sit) return [];
  if (sit.kind === "permission" && sit.quick) return [OPTIONS.yes, OPTIONS.no, OPTIONS.terminal];
  if (["plan", "question", "auth", "blocked", "starting"].indexOf(sit.kind) >= 0) return [OPTIONS.terminal];
  return [];
}

export function menuItems(agent, o) {
  const opts = o || {};
  const out = [];
  if (!agent) {
    if (opts.leader) out.push("talk", "commands");
    else out.push("order");
  } else {
    out.push("terminal");
    if (agent.status === "working" || agent.status === "blocked") out.push("interrupt");
    if (agent.status === "done") out.push("seen");
    out.push("dismiss");
    if (opts.leader) out.push("commands");
  }
  out.push(opts.following ? "unfollow" : "follow");
  return out;
}

// ---- keys of the dialog view (Spec 04 §5; the user checks them, M1 makes them editable in a menu) ----------------
// Keystrokes as GPUI writes them ("ctrl-t", "shift-enter"). Ctrl+Q (leave) and Tab (menu) are chords of keys.json
// and the map's own Tab binding (clankshire.close-terminal, clankshire.tab): they reach the dialog as commands.
// K1 (the user's split keyboard: Ctrl is the right outer thumb, so Ctrl goes with keys of the left hand; no F-keys,
// no PgUp/PgDn; Up on a layer): pages on Ctrl+R / Ctrl+F (index finger, up and down), options also on Ctrl+W /
// Ctrl+S (like walking), help on Ctrl+G; a new line also on Alt+Enter (left index finger on the left Alt, right
// thumb on Enter: Shift+Enter needs the right thumb on two keys at once). None of them is a key of the text field
// (pure/keys.js TEXT_KEYS) or bound by Herdr.
export const KEYS = {
  dialog_send: ["enter"],
  dialog_newline: ["shift-enter", "alt-enter"],
  dialog_page_up: ["ctrl-r"],
  dialog_page_down: ["ctrl-f"],
  dialog_up: ["up", "ctrl-w"],
  dialog_down: ["down", "ctrl-s"],
  dialog_terminal: ["ctrl-t"],
  dialog_help: ["ctrl-g"],
  dialog_menu: ["tab"],
};

export function keymap(override) {
  const out = {};
  for (const k of Object.keys(KEYS)) out[k] = KEYS[k].slice();
  if (override && typeof override === "object") {
    for (const k of Object.keys(override)) {
      if (!(k in out)) continue;
      const l = Array.isArray(override[k]) ? override[k] : [override[k]];
      out[k] = l.filter((x) => typeof x === "string" && x).map((x) => x.toLowerCase());
    }
  }
  return out;
}

export function actionOf(map, keystroke) {
  const ks = String(keystroke || "").toLowerCase();
  for (const k of Object.keys(map || {})) if (map[k].indexOf(ks) >= 0) return k;
  return null;
}

// ---- history (Spec 03 §5) ------------------------------------------------------------------------------------
export function safeId(s) {
  let t = String(s == null ? "" : s).slice(0, 200).replace(/[^A-Za-z0-9_.:-]/g, "_");
  if (t === "." || t === "..") t = "_";
  return t;
}

function entryOf(o) {
  if (!o || typeof o !== "object") return null;
  const role = o.role === "user" ? "user" : o.role === "agent" ? "agent" : null;
  if (!role || typeof o.text !== "string") return null;
  return { ts: typeof o.ts === "number" ? o.ts : null, session: o.session != null ? String(o.session) : "", role, text: o.text };
}

function lastSession(all) {
  if (!all.length) return { entries: [], session: null };
  const session = all[all.length - 1].session;
  return { entries: all.filter((e) => e.session === session), session };
}

export function parseHistory(text) {
  const all = [];
  let bad = 0;
  const s = typeof text === "string" ? text : "";
  for (const line of s.split("\n")) {
    if (!line.trim()) continue;
    let o = null;
    try {
      o = JSON.parse(line);
    } catch {
      bad++;
      continue;
    }
    const e = entryOf(o);
    if (e) all.push(e);
    else bad++;
  }
  const r = lastSession(all);
  return { entries: r.entries, session: r.session, bad, total: all.length };
}

export function historyEntries(list) {
  const all = [];
  for (const o of Array.isArray(list) ? list : []) {
    const e = entryOf(o);
    if (e) all.push(e);
  }
  const r = lastSession(all);
  return { entries: r.entries, session: r.session, bad: 0, total: all.length };
}

// ---- Markdown as plain text ------------------------------------------------------------------------------------
function inline(s) {
  let t = s;
  t = t.replace(/!\[([^\]]*)\]\([^)]*\)/g, "$1");                        // images: the alt text
  t = t.replace(/\[([^\]]+)\]\(([^)\s]+)[^)]*\)/g, (m, a, u) => (a === u ? a : `${a} (${u})`));
  t = t.replace(/`([^`]+)`/g, "$1");                                     // inline code
  t = t.replace(/(\*\*|__)(?=\S)([^\n]*?\S)\1/g, "$2");                 // strong
  t = t.replace(/(^|[^\w*])\*(?=\S)([^*\n]*?\S)\*(?!\w)/g, "$1$2");     // emphasis with * (not in a_b*c)
  t = t.replace(/(^|[^\w])_(?=\S)([^_\n]*?\S)_(?!\w)/g, "$1$2");        // emphasis with _ (snake_case stays)
  t = t.replace(/~~(?=\S)([^~\n]*?\S)~~/g, "$1");
  return t;
}

export function markdownBlocks(text) {
  const out = [];
  const lines = String(text == null ? "" : text).replace(/\r\n?/g, "\n").replace(/\t/g, "    ").split("\n");
  let fence = null;
  for (const raw of lines) {
    const f = /^\s*(```+|~~~+)/.exec(raw);
    if (fence) {
      if (f && f[1][0] === fence[0] && f[1].length >= fence.length && !raw.trim().slice(f[1].length).trim()) {
        fence = null;
        continue;
      }
      out.push({ text: raw, code: true });
      continue;
    }
    if (f) {
      fence = f[1];
      continue;
    }
    let l = raw;
    const h = /^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$/.exec(l);
    if (h) l = h[1];
    else if (/^\s{0,3}([-*_])(\s*\1){2,}\s*$/.test(l)) l = "———";
    else {
      l = l.replace(/^(\s*)>\s?/, "$1│ ");
      l = l.replace(/^(\s*)[-*+]\s+\[( |x|X)\]\s+/, (m, sp, x) => `${sp}${x === " " ? "☐" : "☑"} `);
      l = l.replace(/^(\s*)[-*+]\s+/, "$1• ");
    }
    out.push({ text: inline(l).replace(/\s+$/, ""), code: false });
  }
  while (out.length && !out[out.length - 1].code && !out[out.length - 1].text) out.pop();
  while (out.length && !out[0].code && !out[0].text) out.shift();
  return out;
}

// ---- wrapping and pages --------------------------------------------------------------------------------------
const NARROW = "iIl!|.,:;'`()[]{}1 ";
const WIDE = "mwMW@%&#";

export function charUnits(ch) {
  if (NARROW.indexOf(ch) >= 0) return 0.42;
  if (WIDE.indexOf(ch) >= 0) return 0.9;
  if (ch >= "A" && ch <= "Z") return 0.72;
  const c = ch.codePointAt(0);
  if (c > 0x2e80) return 1.05;             // CJK, emoji: about a full em
  return 0.62;
}

let minEm = 0;                            // set by wrapBlocks for one call (layout.minEm)

function unitsOf(ch) {
  return Math.max(minEm, charUnits(ch));
}

function widthOf(s) {
  let w = 0;
  for (const ch of s) w += unitsOf(ch);
  return w;
}

function cutWord(word, width) {
  const parts = [];
  let cur = "", w = 0;
  for (const ch of word) {
    const u = unitsOf(ch);
    if (cur && w + u > width) {
      parts.push(cur);
      cur = "";
      w = 0;
    }
    cur += ch;
    w += u;
  }
  if (cur) parts.push(cur);
  return parts;
}

function wrapText(text, width) {
  if (!text) return [""];
  const indent = /^\s*/.exec(text)[0];
  const words = text.slice(indent.length).split(/ +/).filter((x) => x !== "");
  const lines = [];
  let cur = indent, w = widthOf(indent);
  const space = unitsOf(" ");
  for (const word of words) {
    const ww = widthOf(word);
    const gap = cur.trim() ? space : 0;
    if (cur.trim() && w + gap + ww > width) {
      lines.push(cur);
      cur = "";
      w = 0;
    }
    if (ww > width) {
      const parts = cutWord(word, width - w);
      for (let i = 0; i < parts.length - 1; i++) {
        lines.push(cur + parts[i]);
        cur = "";
        w = 0;
      }
      cur += parts[parts.length - 1];
      w = widthOf(cur);
      continue;
    }
    if (cur.trim()) {
      cur += " ";
      w += space;
    }
    cur += word;
    w += ww;
  }
  lines.push(cur);
  return lines;
}

export function wrapBlocks(blocks, layout) {
  const width = Math.max(4, Number(layout && layout.width) || 40);
  const cols = Math.max(4, Math.floor(Number(layout && layout.codeCols) || 40));
  minEm = Math.max(0, Number(layout && layout.minEm) || 0);
  const out = [];
  for (const b of blocks || []) {
    if (b.code) {
      const chars = Array.from(b.text.replace(/\s+$/, ""));
      if (!chars.length) out.push({ text: "", code: true });
      for (let i = 0; i < chars.length; i += cols) out.push({ text: chars.slice(i, i + cols).join(""), code: true });
    } else {
      for (const l of wrapText(b.text, width)) out.push({ text: l, code: false });
    }
  }
  return out;
}

export function paginate(text, layout) {
  const rows = Math.max(1, Math.floor(Number(layout && layout.rows) || 8));
  const lines = wrapBlocks(markdownBlocks(text), layout);
  const pages = [];
  for (let i = 0; i < lines.length; i += rows) {
    let page = lines.slice(i, i + rows);
    // no page starts with an empty line (unless it is a code line)
    while (pages.length && page.length && !page[0].code && !page[0].text) page = page.slice(1);
    if (page.length) pages.push(page);
  }
  return pages.length ? pages : [[]];
}

export function bookOf(entries, layout) {
  return (entries || []).map((e) => ({ role: e.role, text: e.text, ts: e.ts, pages: paginate(e.text, layout) }));
}

export function stepPage(book, at, dir) {
  if (!book || !book.length) return { entry: 0, page: 0 };
  let e = Math.max(0, Math.min(book.length - 1, at && Number.isInteger(at.entry) ? at.entry : book.length - 1));
  let p = at && Number.isInteger(at.page) ? at.page : 0;
  p = Math.max(0, Math.min(book[e].pages.length - 1, p));
  if (dir > 0) {
    if (p < book[e].pages.length - 1) return { entry: e, page: p + 1 };
    if (e < book.length - 1) return { entry: e + 1, page: 0 };
    return { entry: e, page: p };
  }
  if (p > 0) return { entry: e, page: p - 1 };
  if (e > 0) return { entry: e - 1, page: book[e - 1].pages.length - 1 };
  return { entry: e, page: p };
}

export function composeText(lines, current) {
  const all = (Array.isArray(lines) ? lines : []).concat([current == null ? "" : String(current)]);
  while (all.length && !all[all.length - 1].trim()) all.pop();
  const text = all.join("\n");
  return text.trim() ? text : "";
}

export function floatLift(t, period, px) {
  const T = Number(period), A = Number(px);
  if (!(T > 0) || !(A > 0) || !Number.isFinite(Number(t))) return 0;
  return Math.round((A * (1 - Math.cos((2 * Math.PI * Number(t)) / T))) / 2);
}

export const MIN_TILE = 8;

export function nineSlice(o) {
  const size = o && Array.isArray(o.size) ? o.size : null;
  const b = o && Array.isArray(o.border) ? o.border : null;
  const k = o && o.k > 0 ? o.k : 1;
  const W = Math.round(o && o.w > 0 ? o.w : 0), H = Math.round(o && o.h > 0 ? o.h : 0);
  if (!size || !b || b.length < 4 || !W || !H) return null;
  const SW = size[0] * k, SH = size[1] * k;
  const [l, t, r, bt] = b.map((v) => Math.max(0, v) * k);
  const MW = SW - l - r, MH = SH - t - bt;
  if (MW <= 0 || MH <= 0 || l + r > W || t + bt > H) return null;
  const out = [];
  // one source part (sx, sy, sw, sh) over the target span (dx, dy, dw, dh): repeated, or stretched when thin
  const part = (sx, sy, sw, sh, dx, dy, dw, dh) => {
    if (dw <= 0 || dh <= 0 || sw <= 0 || sh <= 0) return;
    const tileX = dw > sw && sw < MIN_TILE ? dw : sw;          // stretched along x: one piece the width of the span
    const tileY = dh > sh && sh < MIN_TILE ? dh : sh;
    const fx = tileX / sw, fy = tileY / sh;                    // 1 when repeated
    for (let y = 0; y < dh; y += tileY) {
      for (let x = 0; x < dw; x += tileX) {
        out.push({ x: dx + x, y: dy + y, w: Math.min(tileX, dw - x), h: Math.min(tileY, dh - y),
          ox: -Math.round(sx * fx) || 0, oy: -Math.round(sy * fy) || 0, sw: Math.round(SW * fx), sh: Math.round(SH * fy) });
      }
    }
  };
  const cw = W - l - r, ch = H - t - bt;
  part(0, 0, l, t, 0, 0, l, t);
  part(l, 0, MW, t, l, 0, cw, t);
  part(SW - r, 0, r, t, W - r, 0, r, t);
  part(0, t, l, MH, 0, t, l, ch);
  part(l, t, MW, MH, l, t, cw, ch);
  part(SW - r, t, r, MH, W - r, t, r, ch);
  part(0, SH - bt, l, bt, 0, H - bt, l, bt);
  part(l, SH - bt, MW, bt, l, H - bt, cw, bt);
  part(SW - r, SH - bt, r, bt, W - r, H - bt, r, bt);
  return out;
}
