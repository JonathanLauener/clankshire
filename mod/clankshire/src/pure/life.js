// life.js - what a free figure does next (Spec 04 §16, package E2). Pure: no clock, no randomness of its own; the
// "random" choices come from a hash of a start value (seed), the figure id and a counter, so the same start value
// gives the same choices (repeatable tests, Abnahme E2).
//
//   ACTS                       the activities: sit (at the fire, slot sit), stroll (to a stroll point), visit (another
//                              free figure, both slot talk, bubble "…"), sleep (a bed place, slot sleep, bubble "z"),
//                              round (the leader walks past three places), home (stand at the home tile: the director)
//   nextIdle(fig, env) -> { act, partner, point, stops, ms, next, k, w }
//     fig: { id, k (decisions so far, default 0), last: [act, …] (newest last), lastAt (time of the last decision or
//            null), leader (true for the theme's leader) }
//     env: { now (ms of the life clock), phase ("dawn" | "day" | "dusk" | "night", pure/daynight.js phaseAt), seed
//            (start value, default 1), free: [id] (other free figures that can be visited now; the asking figure is
//            ignored), stroll: number of stroll points, stops: number of round candidates, force (an act to take
//            when possible, debug and "to the fire") }
//     act: the chosen activity; partner: the visited figure's id (visit); point: index of the stroll point (stroll);
//     stops: three distinct indices of round candidates (round); ms: how long the act lasts once arrived (talk time of
//     a visit, stand time per stop of a round); next: earliest time of the next decision, at least DECIDE_MIN_MS and at
//     most DECIDE_MAX_MS after now plus the act's own time (sit, sleep, home); k: the new counter; w: the weights used.
//   decideAt(fig, env) -> time of the figure's next decision: its first one staggered within FIRST_MAX_MS of now
//                         (figures never decide all at once), afterwards never sooner than DECIDE_MIN_MS after the last
//   weightsFor(fig, env) -> { act: weight } (phase table x trait of the figure x repetition rule x what is possible)
//   rand(seed, id, k, salt) -> [0, 1), the hash all choices use
//
// Rules: the weights depend on the phase of the day (night: mostly sleep; day: no sleep) and on the figure (a trait per
// figure and act from the hash, 0.6 to 1.4). The same act as last time counts a quarter, a third time in a row never
// (a sleeping figure at night may sleep on). A visit needs another free figure, a stroll a stroll point, a round (only
// the leader) three candidates. Nothing possible: home.

export const ACTS = ["sit", "stroll", "visit", "sleep", "round", "home"];
export const DECIDE_MIN_MS = 8000;
export const DECIDE_MAX_MS = 20000;
export const FIRST_MAX_MS = 6000;
export const VISIT_MIN_MS = 6000;
export const VISIT_MAX_MS = 15000;
export const ROUND_STOPS = 3;

// Weights per phase of the day (Spec 04 §16). round only counts for the leader.
export const PHASE_WEIGHTS = {
  dawn: { sit: 3, stroll: 3, visit: 2, sleep: 1, round: 3, home: 1 },
  day: { sit: 3, stroll: 3, visit: 2, sleep: 0, round: 4, home: 1 },
  dusk: { sit: 4, stroll: 2, visit: 3, sleep: 1, round: 2, home: 1 },
  night: { sit: 0.5, stroll: 0.2, visit: 0.2, sleep: 10, round: 0, home: 0.3 },
};

// How long an act lasts once arrived, [min, max] ms.
const DURATION = {
  sit: [15000, 40000], stroll: [5000, 12000], visit: [VISIT_MIN_MS, VISIT_MAX_MS], sleep: [60000, 150000],
  round: [3000, 6000], home: [10000, 25000],
};

function hashStr(s, h) {
  let x = h >>> 0;
  for (let i = 0; i < s.length; i++) {
    x ^= s.charCodeAt(i);
    x = Math.imul(x, 16777619) >>> 0;
  }
  return x >>> 0;
}

/** A number in [0, 1) from the start value, the figure, the counter and a salt (FNV-1a, then a finaliser). */
export function rand(seed, id, k, salt) {
  let h = hashStr(String(id), 2166136261);
  h = hashStr(":" + String(seed == null ? 1 : seed) + ":" + String(k == null ? 0 : k) + ":" + String(salt || ""), h);
  h ^= h >>> 16;
  h = Math.imul(h, 2246822507) >>> 0;
  h ^= h >>> 13;
  h = Math.imul(h, 3266489909) >>> 0;
  h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
}

function between(r, range) {
  return Math.round(range[0] + r * (range[1] - range[0]));
}

function lastOf(fig) {
  return Array.isArray(fig && fig.last) ? fig.last : [];
}

function phaseOf(env) {
  const p = env && env.phase;
  return PHASE_WEIGHTS[p] ? p : "day";
}

function others(fig, env) {
  const free = Array.isArray(env && env.free) ? env.free : [];
  return free.filter((id) => id != null && id !== fig.id).map(String).sort();
}

/** Whether the act can happen at all now (whatever the phase and the repetition rule say). */
export function possibleAct(act, fig, env) {
  const f = fig || {};
  const e = env || {};
  if (act === "visit") return others(f, e).length > 0;
  if (act === "stroll") return e.stroll > 0;
  if (act === "round") return !!f.leader && e.stops >= ROUND_STOPS;
  return ACTS.indexOf(act) >= 0;
}

export function weightsFor(fig, env) {
  const f = fig || {};
  const e = env || {};
  const phase = phaseOf(e);
  const base = PHASE_WEIGHTS[phase];
  const seed = e.seed == null ? 1 : e.seed;
  const last = lastOf(f);
  const prev = last.length ? last[last.length - 1] : null;
  const prev2 = last.length > 1 ? last[last.length - 2] : null;
  const w = {};
  for (const act of ACTS) {
    let v = base[act] || 0;
    if (act === "round" && !f.leader) v = 0;
    if (act === "visit" && !others(f, e).length) v = 0;
    if (act === "stroll" && !(e.stroll > 0)) v = 0;
    if (act === "round" && !(e.stops >= ROUND_STOPS)) v = 0;
    if (v > 0) v *= 0.6 + 0.8 * rand(seed, f.id, 0, "trait:" + act);
    const sleepOn = act === "sleep" && phase === "night";
    if (v > 0 && act === prev && !sleepOn) v *= prev2 === act ? 0 : 0.25;
    w[act] = Math.round(v * 1000) / 1000;
  }
  return w;
}

/** Earliest time of the next decision (the system decides at the logic tick at or after it). */
export function decideAt(fig, env) {
  const f = fig || {};
  const e = env || {};
  const now = typeof e.now === "number" ? e.now : 0;
  const seed = e.seed == null ? 1 : e.seed;
  if (typeof f.lastAt !== "number") return now + Math.round(rand(seed, f.id, 0, "first") * FIRST_MAX_MS);
  return Math.max(now, f.lastAt + DECIDE_MIN_MS);
}

function pickWeighted(w, r) {
  let total = 0;
  for (const act of ACTS) total += w[act] > 0 ? w[act] : 0;
  if (!(total > 0)) return "home";
  let x = r * total;
  for (const act of ACTS) {
    const v = w[act] > 0 ? w[act] : 0;
    if (x < v) return act;
    x -= v;
  }
  for (let i = ACTS.length - 1; i >= 0; i--) if (w[ACTS[i]] > 0) return ACTS[i];
  return "home";
}

function pickStops(seed, id, k, n) {
  const out = [];
  for (let i = 0; out.length < ROUND_STOPS && i < 50; i++) {
    const j = Math.floor(rand(seed, id, k, "stop:" + i) * n);
    if (out.indexOf(j) < 0) out.push(j);
  }
  return out.length === ROUND_STOPS ? out : null;
}

export function nextIdle(fig, env) {
  const f = fig || {};
  const e = env || {};
  const now = typeof e.now === "number" ? e.now : 0;
  const seed = e.seed == null ? 1 : e.seed;
  const k = (Number.isInteger(f.k) ? f.k : 0) + 1;
  const w = weightsFor(f, e);
  let act = pickWeighted(w, rand(seed, f.id, k, "act"));
  if (e.force && possibleAct(e.force, f, e)) act = e.force;
  const out = { act, partner: null, point: null, stops: null, ms: between(rand(seed, f.id, k, "ms"), DURATION[act]), next: 0, k, w };
  if (act === "visit") {
    const free = others(f, e);
    out.partner = free[Math.floor(rand(seed, f.id, k, "partner") * free.length)];
  } else if (act === "stroll") {
    out.point = Math.floor(rand(seed, f.id, k, "point") * e.stroll);
  } else if (act === "round") {
    out.stops = pickStops(seed, f.id, k, e.stops);
    if (!out.stops) {
      out.act = "home";
      out.ms = between(rand(seed, f.id, k, "ms"), DURATION.home);
    }
  }
  const gap = between(rand(seed, f.id, k, "gap"), [DECIDE_MIN_MS, DECIDE_MAX_MS]);
  const own = out.act === "sit" || out.act === "sleep" || out.act === "home" ? out.ms : 0;
  out.next = now + Math.max(gap, own);
  return out;
}
