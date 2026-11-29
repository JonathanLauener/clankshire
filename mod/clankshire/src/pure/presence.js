// presence.js - the pure parts of the shared world (F1, Spec 05 §4, §5): the answer guard of systems/presence.js and the
// shared storage of host/store.js. Tested in tests/unit/presence.test.mjs.
//
//   promptRegion(text)  -> the prompt dialog of a screen: from the last box line (U+2500) above the last "Esc to cancel"
//                          (any case: Codex writes "esc to cancel") down to it; null without one (F0 2b: the footer
//                          below the box changes while a prompt waits, the dialog does not)
//   promptHash(text)    -> 16 hex digits of sha256 over promptRegion, "none" without a dialog
//   blockedOf(stdout)   -> hc get <t> --json: true (blocked), false (another state), null (unknown or no JSON);
//                          status is the report object { kind, msg, state } (plan/facts/V1.md) or a plain word
//   turnOf(stdout)      -> hc get <t> --json "turn" (a number) or null
//   samePrompt(seen, fresh) -> whether a fresh look { hash, turn } shows the prompt this player saw { hash, turn }:
//                          a different known turn is another prompt (the core's turn rises on every move into
//                          blocked, plan/facts/S3.md), two real hashes must be equal; a hash "none" on either side
//                          counts only when both turns are known and equal; no record: false
//   answerKey(turn, hash) -> the "prompt" of {"t":"answer"} (Spec 05 §4): "<turn>-<hash>" so that an identical prompt
//                          asked again later is another key; null when it would name no prompt (no turn, no hash)
//   guardDecision(fresh, seen) -> null (the key may go out, the relay may still decide) or a reason:
//                          "answered" (not blocked any more), "unknown" (state unknown: Spec 05 §5 lets the key out
//                          only on blocked), "new_prompt" (not the prompt seen)
//   canon(v)            -> JSON text with sorted object keys (equality of world.json entries)
//   sharedPart(obj)     -> { format: 1, projects: only the "shared:" projects of obj }
//   mergeShared(base, remote) -> base with its "shared:" projects replaced by those of remote
//   reconcileShared(local, remote, dirty, welcome) -> { world, push }: the relay's world.json (remote) over the local
//                          one, but entries in `dirty` (keys changed here and not yet confirmed by the relay) keep
//                          their local value or absence, and with welcome (the first state of a session) local
//                          "shared:" entries the relay lacks stay too (a later "world" without them is a deletion by
//                          another player); push = the shared part to send as world.set when it differs from the
//                          relay's, else null
//   changedShared(before, after) -> keys of "shared:" projects whose canon() differs between two world.json objects
// Pure: imports only pure/, no clock, no side effects.
import { sha256, hex } from "./hmac.js";

const SHARED = "shared:";

export function promptRegion(text) {
  const ls = String(text == null ? "" : text).split("\n").map((l) => l.replace(/\s+$/, ""));
  let end = -1;
  for (let i = ls.length - 1; i >= 0; i--) if (/esc to cancel/i.test(ls[i])) { end = i; break; }
  if (end < 0) return null;
  let start = 0;
  for (let i = end; i >= 0; i--) if (ls[i].startsWith("─")) { start = i; break; }
  return ls.slice(start, end + 1).join("\n");
}

export function promptHash(text) {
  const r = promptRegion(text);
  return r == null ? "none" : hex(sha256(r)).slice(0, 16);
}

function parse(stdout) {
  try {
    const o = JSON.parse(String(stdout == null ? "" : stdout));
    return o && typeof o === "object" && !Array.isArray(o) ? o : null;
  } catch (e) {
    return null;
  }
}

export function blockedOf(stdout) {
  const o = parse(stdout);
  if (!o) return null;
  const st = o.status !== undefined ? o.status : o.terminal && typeof o.terminal === "object" ? o.terminal.status : undefined;
  if (typeof st === "string") return st === "blocked";
  if (st && typeof st === "object" && typeof st.state === "string") return st.state === "blocked";
  return null;
}

export function turnOf(stdout) {
  const o = parse(stdout);
  if (!o) return null;
  const t = o.turn !== undefined ? o.turn : o.terminal && typeof o.terminal === "object" ? o.terminal.turn : undefined;
  return typeof t === "number" && isFinite(t) ? t : null;
}

function isTurn(t) {
  return typeof t === "number" && isFinite(t);
}

function realHash(h) {
  return typeof h === "string" && h !== "" && h !== "none";
}

export function samePrompt(seen, fresh) {
  if (!seen || !fresh) return false;
  const turns = isTurn(seen.turn) && isTurn(fresh.turn);
  if (turns && seen.turn !== fresh.turn) return false;
  if (realHash(seen.hash) && realHash(fresh.hash)) return seen.hash === fresh.hash;
  return turns;
}

export function answerKey(turn, hash) {
  const t = isTurn(turn) ? String(Math.round(turn)) : null;
  const h = realHash(hash) ? String(hash).replace(/[^A-Za-z0-9_-]/g, "").slice(0, 100) : null;
  if (t == null && !h) return null;
  return `${t == null ? "x" : t}-${h || "none"}`;
}

export function guardDecision(fresh, seen) {
  if (!fresh || fresh.blocked === false) return "answered";
  if (fresh.blocked !== true) return "unknown";
  if (!samePrompt(seen, fresh)) return "new_prompt";
  return null;
}

export function canon(v) {
  if (v === null || typeof v !== "object") return JSON.stringify(v === undefined ? null : v);
  if (Array.isArray(v)) return "[" + v.map(canon).join(",") + "]";
  return "{" + Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + canon(v[k])).join(",") + "}";
}

function clone(v) {
  return v == null ? v : JSON.parse(JSON.stringify(v));
}

function projectsOf(obj) {
  const ps = obj && obj.projects;
  return ps && typeof ps === "object" && !Array.isArray(ps) ? ps : {};
}

function isEntry(v) {
  return !!v && typeof v === "object" && !Array.isArray(v);
}

export function sharedPart(obj) {
  const out = { format: 1, projects: {} };
  const ps = projectsOf(obj);
  for (const k of Object.keys(ps)) if (k.startsWith(SHARED)) out.projects[k] = clone(ps[k]);
  return out;
}

export function mergeShared(base, remote) {
  const out = clone(base) || {};
  const ps = {};
  const own = projectsOf(out);
  for (const k of Object.keys(own)) if (!k.startsWith(SHARED)) ps[k] = own[k];
  const rp = projectsOf(remote);
  for (const k of Object.keys(rp)) if (k.startsWith(SHARED) && isEntry(rp[k])) ps[k] = clone(rp[k]);
  out.projects = ps;
  return out;
}

export function reconcileShared(local, remote, dirty, welcome) {
  const d = dirty instanceof Set ? dirty : new Set(Array.isArray(dirty) ? dirty : []);
  const world = mergeShared(local, remote);
  const lp = projectsOf(local);
  const rp = projectsOf(remote);
  for (const k of Object.keys(lp)) {
    if (!k.startsWith(SHARED) || !isEntry(lp[k])) continue;
    if (d.has(k) || (welcome && !(k in rp))) world.projects[k] = clone(lp[k]);
  }
  for (const k of d) if (k.startsWith(SHARED) && !(k in lp)) delete world.projects[k];
  const mine = sharedPart(world);
  const theirs = sharedPart({ projects: rp });
  for (const k of Object.keys(theirs.projects)) if (!isEntry(theirs.projects[k])) delete theirs.projects[k];
  const push = canon(mine.projects) === canon(theirs.projects) ? null : mine;
  return { world, push };
}

export function changedShared(before, after) {
  const a = projectsOf(before), b = projectsOf(after);
  const keys = new Set([...Object.keys(a), ...Object.keys(b)].filter((k) => k.startsWith(SHARED)));
  const out = [];
  for (const k of keys) if (canon(a[k]) !== canon(b[k])) out.push(k);
  return out.sort();
}
