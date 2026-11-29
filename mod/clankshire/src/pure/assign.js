// assign.js - which character (figure) belongs to which agent (Spec 03 §4, Spec 02 §14).
//
//   assignCharacters(agents, residents, fallback)
//     -> { byAgent: { <agent id>: <char id> }, byAddress: { <address>: <char id> },
//          write: [{ address, char }], extras: { <address>: { id: "extra-<id>", char, name, n, agent } } }
//
// agents:    Agent[] from model.js (uses id, address, project, char, role, created).
// residents: residents of the project map in assignment order: string[] (same for every project),
//            { <projectKey>: string[] } or (projectKey) => string[].
// fallback:  theme.fallback_character as a string, or an options object
//            { char, leader, known, extraName, reserved }:
//              char:   theme.fallback_character (sprite of the extra figures)
//              leader: theme.leader: string, { <projectKey>: string } or (projectKey) => string
//              known:  characters that exist (Set, array, object with ids as keys or (id) => bool);
//                      missing = every id counts as existing
//              extraName: name of the extra figures in the user's language, from the theme's extra_name
//                      (assets.extraName, Spec 01 §5): a template with {n} ("Mercenary {n}"), a stem without {n}
//                      (" n" is appended) or (n) => string; default "Agent {n}" (theme.js fillN)
//              reserved: per project the clankshire.char of ended terminals (back at their shell, model.js
//                      endedTerminals): string[] (every project), { <projectKey>: string[] } or (projectKey) => string[]
// Rules per project (all clients get the same result; input order does not matter):
//   1. clankshire.char of an existing character holds. Same character on two agents of one project: the lower
//      terminal number keeps it, the other one is treated as unlabelled.
//   2. Unlabelled agents, by creation time (then terminal number), get the next free resident. The leader only
//      goes to agents with role "orchestrator" (who get the leader first if she is free). A reserved resident (its
//      name is the clankshire.char of an ended terminal of the project) goes out only when no other resident is free
//      (B1 rework 1): a shell where claude starts again gets its figure back, a working agent loses its figure to
//      it only when the residents had run out (then rule 1 as written). Several ended terminals with the same name
//      (only after a reserved resident went out, or from labels set by hand or by an older version): the first to
//      start again gets it; one with a lower number that starts later takes it by rule 1 as well.
//   3. No resident left: an extra figure "extra-<terminal id>" with the fallback character, named
//      extraName with n filled in (n counts per project in creation order), no label.
//   `write` lists the labels to write for rule 2 (only where the label differs).
// byAgent is keyed by agent id (unique within a machine); byAddress is unique everywhere.
// Pure: no side effects.

import { compareAddress, terminalNumber } from "./ids.js";
import { fillN } from "./theme.js";

function listFor(src, project) {
  let v = src;
  if (typeof src === "function") v = src(project);
  else if (src && !Array.isArray(src) && typeof src === "object") v = src[project];
  return Array.isArray(v) ? v : [];
}

function valueFor(src, project) {
  if (typeof src === "function") return src(project) || null;
  if (typeof src === "string") return src || null;
  if (src && typeof src === "object") return typeof src[project] === "string" ? src[project] : null;
  return null;
}

function existsFn(known) {
  if (known == null) return () => true;
  if (typeof known === "function") return (id) => !!known(id);
  if (typeof known.has === "function") return (id) => known.has(id);
  if (Array.isArray(known)) return (id) => known.indexOf(id) >= 0;
  if (typeof known === "object") return (id) => Object.prototype.hasOwnProperty.call(known, id);
  return () => true;
}

function byNumber(a, b) {
  const na = terminalNumber(a.id), nb = terminalNumber(b.id);
  if (na !== nb) return na < nb ? -1 : 1;
  return compareAddress(a.address, b.address);
}

function byCreated(a, b) {
  const ca = typeof a.created === "number" ? a.created : Infinity;
  const cb = typeof b.created === "number" ? b.created : Infinity;
  if (ca !== cb) return ca < cb ? -1 : 1;
  return byNumber(a, b);
}

export function assignCharacters(agents, residents, fallback) {
  const opts = fallback && typeof fallback === "object" ? fallback : { char: fallback };
  const fbChar = typeof opts.char === "string" && opts.char ? opts.char : null;
  const nameOf = typeof opts.extraName === "function" ? (n) => String(opts.extraName(n)) : (n) => fillN(opts.extraName, n);
  const exists = existsFn(opts.known);

  const groups = {};
  const seen = {};
  const list = (Array.isArray(agents) ? agents : []).filter((a) => a && a.address != null);
  list.sort((a, b) => compareAddress(a.address, b.address));
  for (const a of list) {
    if (seen[a.address]) continue;
    seen[a.address] = true;
    const p = a.project == null ? "" : String(a.project);
    (groups[p] || (groups[p] = [])).push(a);
  }

  const chosen = {};   // address -> char id
  const write = [];
  const extras = {};
  for (const project of Object.keys(groups).sort()) {
    const group = groups[project];
    const holders = {};
    for (const a of group.slice().sort(byNumber)) {
      if (a.char && exists(a.char) && !holders[a.char]) {
        holders[a.char] = a.address;
        chosen[a.address] = a.char;
      }
    }
    const leader = valueFor(opts.leader, project);
    const res = listFor(residents, project);
    const reserved = new Set(listFor(opts.reserved, project));
    let n = 0;
    for (const a of group.filter((x) => chosen[x.address] === undefined).sort(byCreated)) {
      // Candidates in order: the leader for an orchestrator, then the residents; a reserved one only in the second
      // round (no other one free).
      const cand = [];
      if (a.role === "orchestrator" && leader && exists(leader)) cand.push(leader);
      for (const r of res) if (typeof r === "string" && r && r !== leader && exists(r)) cand.push(r);
      let pick = cand.find((r) => !holders[r] && !reserved.has(r)) || null;
      if (!pick) pick = cand.find((r) => !holders[r]) || null;
      if (pick) {
        holders[pick] = a.address;
        chosen[a.address] = pick;
        if (a.char !== pick) write.push({ address: a.address, char: pick });
      } else {
        n++;
        const id = "extra-" + a.id;
        chosen[a.address] = id;
        extras[a.address] = { id, char: fbChar, name: nameOf(n), n, agent: a.id };
      }
    }
  }

  const byAgent = {};
  const byAddress = {};
  for (const a of list) {
    if (chosen[a.address] === undefined) continue;
    byAddress[a.address] = chosen[a.address];
    byAgent[a.id] = chosen[a.address];
  }
  write.sort((a, b) => compareAddress(a.address, b.address));
  return { byAgent, byAddress, write, extras };
}
