// notices.js - "needs you" notices and prompt parsing (Spec 04 §4, Spec 03 §7, Spec 02 §14).
//
//   parsePrompt(report, text = null) -> { kind, title, detail, options }
//       report: the report object ({ msg, ... }), an Agent (uses .msg) or the msg string itself.
//       "approve Bash: <cmd>"     -> kind "bash",   detail <cmd>
//       "approve Update: <path>"  -> kind "update", detail <path>
//       "approve Write: <path>"   -> kind "write",  detail <path>
//       "approve plan"            -> kind "plan",   detail null
//       "answer: <q> (<A> · <B>)" -> kind "answer", detail <q>, options [<A>, <B>]
//       anything else             -> kind null, title null, detail = raw text (null without text)
//       title: text[kind] when a table is given (keys bash, update, write, plan, answer), else null. The interface
//       never keeps a title: it looks it up when it draws (strings noticeTitles[notice.prompt], I1/B4), so a language
//       switch shows at once and changes neither rev nor updated.
//   quickAnswer(agent) -> true only for blocked + kind "permission" + a bash/update/write prompt (Spec 03 §7).
//   noticeKind(agent)  -> "permission" | "question" | "auth" | "error" | "done" | null
//       (blocked without a known kind counts as "permission", but never gets quick answers).
//   buildNotices(agents, prev, now) -> Notice[]
//       One notice per agent that is blocked, error or done (unseen). Order: permission, question, auth,
//       error, done; within a kind the oldest first (since), then address.
//       Notice = { id (= address), agent (id), address, project, task, char, kind, title (null), detail, options,
//                  prompt (parsePrompt kind), quick, since, created, updated, rev }
//       since = agent.statusMs; detail of a done notice = agent.last; of an error = the error text.
//       Updated in place: fields of the previous notice with the same id are kept (also fields the UI added),
//       created stays while the kind stays (a new kind, e.g. a confirmation that became "done" in place, is a new
//       notice: created = now, so "done" is shown its full DONE_HIDE_MS), rev counts content changes, updated = time
//       of the last content change.
//       A notice disappears as soon as its agent no longer needs attention or is gone.
//       Notices without an agent in prev (messages, agent == null) are kept until their `until` (ms) has passed
//       and come after the agent notices.
//   clipMiddle(text, max) -> text of at most max characters: start "…" end (a long command shows both ends, B4)
//   noticeView(list, { pick, now, max, hideDoneMs }) -> { order, shown, more, top }
//       order: the list turned so that the notice `pick` (id, chosen with N) comes first (no pick or a pick no longer
//       in the list: the list as it is); shown: the first `max` of order without done notices older than hideDoneMs
//       (since `created`; the picked notice is always shown); more: how many of the rest are not shown (hidden done
//       notices not counted); top: shown[0] or null (the notice the keys work on).
//   nextPick(list, pick) -> id of the notice after `pick` in the list (N), or null for a list of fewer than two
//   answerBlock({ notice, agent, now, topSince, seriesStart, pending, failed, repeat }) -> null when the quick answer 1/2 may go
//       out now, else why not: "no_notice", "repeat" (a held or repeated key), "not_quick" (Spec 03 §7), "no_agent",
//       "changed" (the agent's prompt is no longer the notice's), "pending" (an answer is on its way), "failed" (the
//       last answer did not work: only the terminal now), "fresh" (the notice's content is younger than FRESH_MS),
//       "top_changed" (the top notice changed less than TOP_MS before the key), "series" (the key belongs to a series
//       of 1/2 presses, each less than SERIES_MS after the one before, that began before the top notice last changed:
//       quickly repeated 1 never answers the agent that moved up meanwhile; a pause of SERIES_MS starts a new series).
//   soundKey(kind) -> the theme's sound for a new notice of that kind (Spec 04 §17) or null
// Pure: no side effects.

import { compareAddress } from "./ids.js";

export const NOTICE_ORDER = ["permission", "question", "auth", "error", "done"];
export const QUICK_PROMPTS = ["bash", "update", "write"];
export const VISIBLE_MAX = 4;          // notices in view at once (Spec 04 §4)
export const DONE_HIDE_MS = 20000;     // "done" leaves the view after 20 s, stays in the list (N)
export const MESSAGE_MS = 8000;        // a message (notice:<text>) goes after 8 s
export const FRESH_MS = 600;           // a notice whose content just appeared takes no quick answer yet (B3 ARM_MS)
export const TOP_MS = 400;             // a key within this time after the top notice changed is dropped
export const SERIES_MS = 700;          // 1/2 presses closer than this belong to one series (answerBlock "series")
export const FAIL_MS = 5000;           // still blocked this long after an answer: "did not work" (Spec 03 §7)
export const REMIND_MS = 120000;       // reminder sound while confirmations are open (Spec 04 §4)
const SOUNDS = { permission: "notify.permission", auth: "notify.permission", question: "notify.question",
  error: "notify.error", done: "notify.done" };

const PREFIXES = [
  ["approve Bash: ", "bash"],
  ["approve Update: ", "update"],
  ["approve Write: ", "write"],
];

function titleOf(text, kind) {
  return text && typeof text[kind] === "string" ? text[kind] : null;
}

// Split "Question? (A · B · C)" into the question and the options (last parenthesised group with "·").
function splitOptions(body) {
  const s = body.trim();
  if (s.charAt(s.length - 1) !== ")") return { detail: s, options: [] };
  let depth = 0;
  for (let i = s.length - 1; i >= 0; i--) {
    const c = s.charAt(i);
    if (c === ")") depth++;
    else if (c === "(") {
      depth--;
      if (depth === 0) {
        const inner = s.slice(i + 1, s.length - 1);
        if (inner.indexOf("·") < 0) return { detail: s, options: [] };
        const options = inner.split("·").map((x) => x.trim()).filter((x) => x !== "");
        return { detail: s.slice(0, i).trim(), options };
      }
    }
  }
  return { detail: s, options: [] };
}

export function parsePrompt(report, text = null) {
  let msg = null;
  if (typeof report === "string") msg = report;
  else if (report && typeof report.msg === "string") msg = report.msg;
  if (msg == null) return { kind: null, title: null, detail: null, options: [] };
  for (const [prefix, kind] of PREFIXES) {
    if (msg.indexOf(prefix) === 0) {
      return { kind, title: titleOf(text, kind), detail: msg.slice(prefix.length).trim(), options: [] };
    }
  }
  if (/^approve plan(?:$|[\s:])/.test(msg)) {
    const rest = msg.slice("approve plan".length).replace(/^[\s:]+/, "").trim();
    return { kind: "plan", title: titleOf(text, "plan"), detail: rest || null, options: [] };
  }
  if (/^answer:(?:$|\s)/.test(msg)) {
    const p = splitOptions(msg.slice("answer:".length));
    return { kind: "answer", title: titleOf(text, "answer"), detail: p.detail, options: p.options };
  }
  return { kind: null, title: null, detail: msg, options: [] };
}

export function quickAnswer(agent) {
  if (!agent || agent.status !== "blocked" || agent.kind !== "permission") return false;
  return QUICK_PROMPTS.indexOf(parsePrompt(agent).kind) >= 0;
}

export function noticeKind(agent) {
  if (!agent) return null;
  if (agent.status === "blocked") return agent.kind === "question" || agent.kind === "auth" ? agent.kind : "permission";
  if (agent.status === "error") return "error";
  if (agent.status === "done") return "done";
  return null;
}

function contentKey(n) {
  return JSON.stringify([n.kind, n.title, n.detail, n.options, n.prompt, n.quick, n.task, n.project, n.char]);
}

export function buildNotices(agents, prev, now) {
  const prevBy = {};
  const other = [];
  for (const n of Array.isArray(prev) ? prev : []) {
    if (!n || typeof n !== "object") continue;
    if (n.agent != null && n.id != null) prevBy[n.id] = n;
    else if (!(typeof n.until === "number" && n.until <= now)) other.push(n);
  }

  const out = [];
  const done = {};
  for (const a of Array.isArray(agents) ? agents : []) {
    const kind = noticeKind(a);
    if (!kind || a.address == null || done[a.address]) continue;
    done[a.address] = true;
    const p = kind === "done" ? { kind: null, title: null, detail: a.last != null ? a.last : null, options: [] } : parsePrompt(a);
    const old = prevBy[a.address] || null;
    const n = {
      id: a.address,
      agent: a.id,
      address: a.address,
      project: a.project != null ? a.project : null,
      task: a.task != null ? a.task : null,
      char: a.char != null ? a.char : null,
      kind,
      title: p.title,
      detail: p.detail,
      options: p.options,
      prompt: p.kind,
      quick: quickAnswer(a),
      since: typeof a.statusMs === "number" ? a.statusMs : old && typeof old.since === "number" ? old.since : now,
    };
    const changed = !old || contentKey(old) !== contentKey(n);
    n.created = old && old.kind === kind && typeof old.created === "number" ? old.created : now;
    n.updated = changed || typeof old.updated !== "number" ? now : old.updated;
    n.rev = !old ? 0 : (typeof old.rev === "number" ? old.rev : 0) + (changed ? 1 : 0);
    out.push(Object.assign({}, old || {}, n));
  }
  out.sort((x, y) => {
    const kx = NOTICE_ORDER.indexOf(x.kind), ky = NOTICE_ORDER.indexOf(y.kind);
    if (kx !== ky) return kx - ky;
    if (x.since !== y.since) return x.since < y.since ? -1 : 1;
    return compareAddress(x.address, y.address);
  });
  return out.concat(other);
}

export function clipMiddle(text, max) {
  if (text == null) return text;
  const chars = Array.from(String(text));
  const n = Math.max(3, Math.floor(Number(max) || 0));
  if (chars.length <= n) return chars.join("");
  const tail = Math.floor((n - 1) / 2);
  const head = n - 1 - tail;
  return chars.slice(0, head).join("") + "…" + chars.slice(chars.length - tail).join("");
}

export function noticeView(list, opts) {
  const o = opts || {};
  const all = Array.isArray(list) ? list.filter((n) => n && n.id != null) : [];
  const max = o.max > 0 ? o.max : VISIBLE_MAX;
  const hide = typeof o.hideDoneMs === "number" ? o.hideDoneMs : DONE_HIDE_MS;
  const now = typeof o.now === "number" ? o.now : 0;
  const i = o.pick != null ? all.findIndex((n) => n.id === o.pick) : -1;
  const order = i > 0 ? all.slice(i).concat(all.slice(0, i)) : all.slice();
  const visible = order.filter((n, k) => (k === 0 && i >= 0) || !(n.kind === "done" && typeof n.created === "number" && now - n.created >= hide));
  const shown = visible.slice(0, max);
  return { order, shown, more: visible.length - shown.length, top: shown[0] || null };
}

export function nextPick(list, pick) {
  const all = Array.isArray(list) ? list.filter((n) => n && n.id != null) : [];
  if (all.length < 2) return null;
  const i = pick != null ? all.findIndex((n) => n.id === pick) : -1;
  return all[(Math.max(0, i) + 1) % all.length].id;
}

export function answerBlock(o) {
  const n = o && o.notice;
  if (!n) return "no_notice";
  if (o.repeat) return "repeat";
  if (!n.quick) return "not_quick";
  const a = o.agent;
  if (!a || a.address !== n.address) return "no_agent";
  if (!quickAnswer(a)) return "not_quick";
  const p = parsePrompt(a);
  if (p.kind !== n.prompt || p.detail !== n.detail) return "changed";
  if (o.pending) return "pending";
  if (o.failed) return "failed";
  const now = typeof o.now === "number" ? o.now : 0;
  const since = typeof n.updated === "number" ? n.updated : typeof n.created === "number" ? n.created : now;
  if (now - since < FRESH_MS) return "fresh";
  if (typeof o.topSince === "number" && now - o.topSince < TOP_MS) return "top_changed";
  if (typeof o.topSince === "number" && typeof o.seriesStart === "number" && o.topSince > o.seriesStart) return "series";
  return null;
}

export function soundKey(kind) {
  return SOUNDS[kind] || null;
}
