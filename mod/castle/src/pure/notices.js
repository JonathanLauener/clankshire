// notices.js - "braucht dich" notices and prompt parsing (Spec 04 §4, Spec 03 §7, Spec 02 §14).
//
//   parsePrompt(report, text = TEXT_DE) -> { kind, title, detail, options }
//       report: the report object ({ msg, ... }), an Agent (uses .msg) or the msg string itself.
//       "approve Bash: <cmd>"     -> kind "bash",   title "Bash ausführen?",  detail <cmd>
//       "approve Update: <path>"  -> kind "update", title "Datei ändern?",    detail <path>
//       "approve Write: <path>"   -> kind "write",  title "Datei schreiben?", detail <path>
//       "approve plan"            -> kind "plan",   title "Plan freigeben?",  detail null
//       "answer: <q> (<A> · <B>)" -> kind "answer", title "Frage", detail <q>, options [<A>, <B>]
//       anything else             -> kind null, title null, detail = raw text (null without text)
//       `text` replaces the titles (keys bash, update, write, plan, answer), e.g. strings.js noticeTitles.
//   quickAnswer(agent) -> true only for blocked + kind "permission" + a bash/update/write prompt (Spec 03 §7).
//   noticeKind(agent)  -> "permission" | "question" | "auth" | "error" | "done" | null
//       (blocked without a known kind counts as "permission", but never gets quick answers).
//   buildNotices(agents, prev, now) -> Notice[]
//       One notice per agent that is blocked, error or done (unseen). Order: permission, question, auth,
//       error, done; within a kind the oldest first (since), then address.
//       Notice = { id (= address), agent (id), address, project, task, char, kind, title, detail, options,
//                  prompt (parsePrompt kind), quick, since, created, updated, rev }
//       since = agent.statusMs; detail of a done notice = agent.last; of an error = the error text.
//       Updated in place: fields of the previous notice with the same id are kept (also fields the UI added),
//       created stays, rev counts content changes, updated = time of the last content change.
//       A notice disappears as soon as its agent no longer needs attention or is gone.
//       Notices without an agent in prev (e.g. app toasts, agent == null) are kept until their `until` (ms)
//       has passed and come after the agent notices.
// Pure: no side effects.

import { compareAddress } from "./ids.js";

export const TEXT_DE = {
  bash: "Bash ausführen?",
  update: "Datei ändern?",
  write: "Datei schreiben?",
  plan: "Plan freigeben?",
  answer: "Frage",
};

export const NOTICE_ORDER = ["permission", "question", "auth", "error", "done"];
export const QUICK_PROMPTS = ["bash", "update", "write"];

const PREFIXES = [
  ["approve Bash: ", "bash"],
  ["approve Update: ", "update"],
  ["approve Write: ", "write"],
];

function titleOf(text, kind) {
  const t = text && typeof text[kind] === "string" ? text[kind] : TEXT_DE[kind];
  return t == null ? null : t;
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

export function parsePrompt(report, text = TEXT_DE) {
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
    n.created = old && typeof old.created === "number" ? old.created : now;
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
