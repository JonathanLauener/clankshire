// filters.js - the agent filter (Spec 04 §8, Spec 02 §14).
//
//   matches(agent, filter) -> boolean
//   filter = { projects: [], states: [], activities: [], chars: [], text: "", keepBlocked: true }
//   An empty list (or a missing field, or no filter at all) means no restriction; all fields must match.
//   states:     "needs_you" (braucht mich: blocked or error), "working" (arbeitet), "done" (fertig),
//               "idle" (frei); the raw statuses "blocked" and "error" are accepted too.
//   activities: agent.activity (only working agents have one).
//   chars:      agent.char, or agent.charId if the caller added the assigned character.
//   text:       case- and accent-insensitive substring of name (if the caller added it), char, task, project,
//               spaceName, tabName, id, activity or msg.
//   keepBlocked (default true): blocked and error agents always match ("Blockierte immer zeigen").
//   EMPTY_FILTER: a filter without restrictions. stateOf(agent) -> filter state of an agent.
// Pure: no side effects.

export const EMPTY_FILTER = { projects: [], states: [], activities: [], chars: [], text: "", keepBlocked: true };

export function stateOf(agent) {
  const s = agent && agent.status;
  if (s === "blocked" || s === "error") return "needs_you";
  if (s === "working" || s === "done" || s === "idle") return s;
  return null;
}

export function fold(s) {
  let t = String(s == null ? "" : s).toLowerCase().replace(/ä/g, "a").replace(/ö/g, "o").replace(/ü/g, "u");
  if (typeof t.normalize === "function") {
    try {
      t = t.normalize("NFD").replace(/[̀-ͯ]/g, "");
    } catch (err) {
      // keep the plain lower-case text
    }
  }
  return t.replace(/ß/g, "ss");
}

function restricted(list) {
  return Array.isArray(list) && list.length > 0;
}

export function matches(agent, filter) {
  if (!agent) return false;
  const f = filter || {};
  const s = agent.status;
  if (f.keepBlocked !== false && (s === "blocked" || s === "error")) return true;
  if (restricted(f.projects) && f.projects.indexOf(agent.project) < 0) return false;
  if (restricted(f.states)) {
    const st = stateOf(agent);
    if (f.states.indexOf(st) < 0 && f.states.indexOf(s) < 0) return false;
  }
  if (restricted(f.activities) && (agent.activity == null || f.activities.indexOf(agent.activity) < 0)) return false;
  if (restricted(f.chars)) {
    const ok = (agent.char != null && f.chars.indexOf(agent.char) >= 0) ||
               (agent.charId != null && f.chars.indexOf(agent.charId) >= 0);
    if (!ok) return false;
  }
  const text = typeof f.text === "string" ? fold(f.text.trim()) : "";
  if (text) {
    const fields = [agent.name, agent.char, agent.charId, agent.task, agent.project, agent.spaceName,
                    agent.tabName, agent.id, agent.activity, agent.msg];
    let hit = false;
    for (const v of fields) {
      if (v != null && fold(v).indexOf(text) >= 0) {
        hit = true;
        break;
      }
    }
    if (!hit) return false;
  }
  return true;
}
