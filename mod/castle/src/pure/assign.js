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
//            { char, leader, known, extraName }:
//              char:   theme.fallback_character (sprite of the extra figures)
//              leader: theme.leader: string, { <projectKey>: string } or (projectKey) => string
//              known:  characters that exist (Set, array, object with ids as keys or (id) => bool);
//                      missing = every id counts as existing
//              extraName: name of the extra figures in the user's language, from the theme's extra_name
//                      (assets.extraName, Spec 01 §5): a template with {n} ("Mercenary {n}"), a stem without {n}
//                      (" n" is appended) or (n) => string; default "Agent {n}" (theme.js fillN)
// Rules per project (all clients get the same result; input order does not matter):
//   1. castle.char of an existing character holds. Same character on two agents of one project: the lower
//      terminal number keeps it, the other one is treated as unlabelled.
//   2. Unlabelled agents, by creation time (then terminal number), get the next free resident. The leader only
//      goes to agents with role "orchestrator" (who get the leader first if she is free).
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
    let n = 0;
    for (const a of group.filter((x) => chosen[x.address] === undefined).sort(byCreated)) {
      let pick = null;
      if (a.role === "orchestrator" && leader && !holders[leader] && exists(leader)) pick = leader;
      if (!pick) {
        for (const r of res) {
          if (typeof r !== "string" || !r || r === leader || holders[r] || !exists(r)) continue;
          pick = r;
          break;
        }
      }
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
