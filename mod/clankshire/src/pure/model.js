// model.js - raw Herdr snapshot -> Agent records (Spec 03 §2, Spec 02 §14).
//
//   normalizeAgents({ terminals, spaces, client, now, prev }) -> Agent[]
//   endedTerminals({ terminals, spaces, client, now }) -> [{ address, project, char }]   the terminals the rule
//       "beendet" takes out (running, herdr.space, clankshire.char of a former agent, no agent any more): their clankshire.char
//       is reserved for them (Spec 03 §4 rule 2, pure/assign.js `reserved`), sorted by address
//
// terminals: terminals() (or the fake source), spaces: spaces(), client: client.json (for shared_core),
// now: ms, prev: the Agent[] returned by the previous call (or null on the first call).
//
// An agent is a terminal that runs (state "live" or no state field), carries labels["herdr.space"] and has
// status != null or the label clankshire.char. Plain shells are not agents.
// Ended (Spec 03 §2, rule "beendet", B1): a terminal from tab.new lives on as a shell after Claude ends and keeps its
// clankshire.* labels (spike/s3/dumps/exited-to-shell.json). So a terminal with status == null and foreground.name !=
// "claude" is no agent once turn > 0 or it is older than EXIT_GRACE_MS (now - created_ms; covers the time before the
// wrapper starts claude). Without now or created_ms only the turn counts. Claude started again in that shell makes it
// an agent again (with the same clankshire.char).
// Agent = { id, address, machine, project, spaceName, tab, tabName, char, role, task, activity, status, kind,
//           msg, progress, last, starting, turn, statusMs, parent, cwd, program, created }
//   id/parent/tab: without machine prefix. address: full ("burg/t7").
//   status: raw blocked/error/working kept; otherwise done if turn > Number(labels["herdr.seen"]),
//           else idle; without (numeric) herdr.seen: done if turn > 0.
//   kind: report.kind ("permission" | "question" | "auth") only while blocked, else null.
//   task: clankshire.task, else the tab name if the tab is `named`, else report.title, else null.
//   activity: clankshire.act (one of the eight activities) only while working. last: clankshire.last only when done/idle.
//   starting: clankshire.char set, raw status null and foreground.name == "claude" (start-up, trust dialog).
//   statusMs: prev.statusMs while the status stays the same; on a change: now. First sight (no prev record):
//           spaces()[].tabs[].changed_at if known and not in the future, else now.
//   program: program.key ("claude", ...) or null. created: created_ms (used by assign.js for the order).
// Output is sorted by address (machine, terminal number). Pure: no side effects.

import { splitAddress, stripMachine, projectKey, compareAddress } from "./ids.js";

export const ACTIVITIES = ["code", "read", "plan", "test", "research", "shell", "delegate", "rest"];
export const EXIT_GRACE_MS = 15000;
const KINDS = ["permission", "question", "auth"];

function str(v) {
  return typeof v === "string" && v !== "" ? v : null;
}

function findSpace(spaces, spaceId, machine) {
  if (!Array.isArray(spaces) || spaceId == null) return null;
  const want = stripMachine(spaceId);
  let loose = null;
  for (const sp of spaces) {
    if (!sp || stripMachine(sp.id) !== want) continue;
    const m = sp.machine != null && sp.machine !== "" ? sp.machine : splitAddress(sp.id).machine;
    if ((m || null) === (machine || null)) return sp;
    if (!loose) loose = sp;
  }
  return loose;
}

function findTab(space, tabId) {
  if (!space || !Array.isArray(space.tabs) || tabId == null) return null;
  const want = stripMachine(tabId);
  for (const tb of space.tabs) if (tb && stripMachine(tb.id) === want) return tb;
  return null;
}

/** Label clankshire.<key>; terminals labelled before the rename to Clankshire carry castle.<key>, which still counts. */
function label(labels, key) {
  const v = labels["clankshire." + key];
  return v != null && v !== "" ? v : labels["castle." + key];
}

export function agentStatus(t) {
  const raw = t.status;
  if (raw === "blocked" || raw === "error" || raw === "working") return raw;
  const turn = typeof t.turn === "number" ? t.turn : 0;
  const labels = t.labels || {};
  const seenRaw = labels["herdr.seen"];
  const seen = seenRaw == null || seenRaw === "" ? NaN : Number(seenRaw);
  if (Number.isFinite(seen)) return turn > seen ? "done" : "idle";
  return turn > 0 ? "done" : "idle";
}

export function isAgentTerminal(t, now) {
  if (!t || typeof t !== "object") return false;
  if (t.state != null && t.state !== "live") return false;
  const labels = t.labels || {};
  if (!str(labels["herdr.space"])) return false;
  if (t.status != null) return true;
  if (!str(label(labels, "char"))) return false;
  if (t.foreground && t.foreground.name === "claude") return true;
  // Rule "beendet": back to the shell after Claude ended.
  if (typeof t.turn === "number" && t.turn > 0) return false;
  if (typeof now === "number" && typeof t.created_ms === "number" && now - t.created_ms > EXIT_GRACE_MS) return false;
  return true;
}

export function endedTerminals(input) {
  const o = input || {};
  const terminals = Array.isArray(o.terminals) ? o.terminals : [];
  const out = [];
  for (const t of terminals) {
    if (!t || typeof t !== "object" || (t.state != null && t.state !== "live")) continue;
    const labels = t.labels || {};
    const spaceId = str(labels["herdr.space"]);
    const char = str(label(labels, "char"));
    if (!spaceId || !char || isAgentTerminal(t, o.now)) continue;
    const address = String(t.address);
    const split = splitAddress(address);
    const space = findSpace(o.spaces, spaceId, split.machine);
    out.push({ address, project: projectKey(space || { id: spaceId, machine: split.machine }, o.client), char });
  }
  out.sort((a, b) => compareAddress(a.address, b.address));
  return out;
}

export function normalizeAgents(input) {
  const o = input || {};
  const terminals = Array.isArray(o.terminals) ? o.terminals : [];
  const spaces = Array.isArray(o.spaces) ? o.spaces : [];
  const now = o.now;
  const prevBy = {};
  if (Array.isArray(o.prev)) for (const a of o.prev) if (a && a.address != null) prevBy[a.address] = a;

  const out = [];
  for (const t of terminals) {
    if (!isAgentTerminal(t, now)) continue;
    const labels = t.labels || {};
    const address = String(t.address);
    const split = splitAddress(address);
    const spaceId = labels["herdr.space"];
    const space = findSpace(spaces, spaceId, split.machine);
    const spaceRef = space || { id: spaceId, machine: split.machine };
    const tabId = str(labels["herdr.tab"]);
    const tab = findTab(space, tabId);
    const report = t.report && typeof t.report === "object" ? t.report : null;
    const status = agentStatus(t);
    const char = str(label(labels, "char"));
    const act = label(labels, "act");

    let task = str(label(labels, "task"));
    if (!task && tab && tab.named && str(tab.name)) task = tab.name;
    if (!task && report && str(report.title)) task = report.title;

    let statusMs = now;
    const before = prevBy[address];
    if (before) {
      if (before.status === status && before.statusMs != null) statusMs = before.statusMs;
    } else if (tab && typeof tab.changed_at === "number" && (typeof now !== "number" || tab.changed_at <= now)) {
      statusMs = tab.changed_at;
    }

    out.push({
      id: split.id,
      address,
      machine: split.machine,
      project: projectKey(spaceRef, o.client),
      spaceName: space && space.name != null ? space.name : null,
      tab: tabId ? stripMachine(tabId) : null,
      tabName: tab && tab.name != null ? tab.name : null,
      char,
      role: str(label(labels, "role")),
      task: task || null,
      activity: status === "working" && ACTIVITIES.indexOf(act) >= 0 ? act : null,
      status,
      kind: status === "blocked" && report && KINDS.indexOf(report.kind) >= 0 ? report.kind : null,
      msg: report && report.msg != null ? report.msg : null,
      progress: report && report.progress != null ? report.progress : null,
      last: status === "done" || status === "idle" ? str(label(labels, "last")) : null,
      starting: !!char && t.status == null && !!t.foreground && t.foreground.name === "claude",
      turn: typeof t.turn === "number" ? t.turn : 0,
      statusMs,
      parent: t.parent != null && t.parent !== "" ? stripMachine(t.parent) : null,
      cwd: t.cwd != null ? t.cwd : null,
      program: t.program && t.program.key != null ? t.program.key : null,
      created: typeof t.created_ms === "number" ? t.created_ms : null,
    });
  }
  out.sort((a, b) => compareAddress(a.address, b.address));
  return out;
}
