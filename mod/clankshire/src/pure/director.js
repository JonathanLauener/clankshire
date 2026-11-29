// director.js - where a figure should be and what it shows (Spec 02 §7, §14). Gives goals, not paths:
// the caller computes the path with grid.findPath and the legs with motion.legsFromPath.
//
//   nextGoal(fig, agent, env) -> goal
//
// fig:   Figure { id, charId, mapId, tile, leg, path, goal } - `goal` is the result of the previous call
//        (store every result in fig.goal; it carries the memory for the inertia rules).
// agent: Agent from model.js or null (resident without agent).
// env:   { now, map, theme, taken } plus optional overrides
//        { activityDelay, minStay, cheerMs, speedWalk, speedTask } (defaults: the constants below).
//        map:   current project map, or the array of the project's maps (main map first, interiors with `id`).
//        taken: reserved tiles of the other figures (targets, waiting places, tiles of standing figures):
//               a Set of keys (spots.spotKey; the key of this figure's own previous target is ignored), or
//               a Map key -> figure id (keys of fig.id count as free; a key of its target held by another
//               figure makes it leave at once). With several maps use the qualified keys "<mapId>:x,y".
//
// goal = { state, anim, bubble, place, spot, face, speed,          (Spec 02 §14)
//          at, map, kind, stay,                                   where to go
//          agent, intent, pending, target, arrivedAt, since, doneSince }   memory for the next call
//   stay:  true = stop at the next tile boundary (motion.stopAtNextTile) and stand; at/map are null then.
//   at/map: target tile and map id; kind: place kind used; place/spot: place id and spot index (or null).
//   face:  view direction once arrived (null = keep). speed: tiles per second for the way there.
//   state: walking while not at the target, then working | rest | home | done; needs_you / error / done
//          for the standing states. anim: slot name for anim.resolveAnim. bubble: "!", "?", "✓", "×" or null.
//
// Rules (Spec 02 §7):
//   blocked -> stand still at once, needs_you, slot need (permission, auth, unknown) or wonder (question), "!"/"?"
//   error   -> stand still, error, slot idle, "×"
//   done    -> stand CHEER_MS with slot cheer, then walk to the rest place; bubble "✓" while done (until seen)
//   working -> place kind theme.activity_places[activity] ("plan" if the activity is missing), slot
//              spot.anim or work.<kind>, face of the spot, speed SPEED_TASK
//   idle    -> rest place (activity_places.rest), slot spot.anim or sit, state rest
//   none    -> home tile (homes[charId], else a campfire spot), slot idle, state home
// Inertia: a new activity (also idle) counts only after it lasted ACTIVITY_DELAY_MS; an arrived figure
// stays MIN_STAY_MS at its place before it leaves for another. blocked/error/done act at once. The first goal
// of a figure and a change of its agent (new agent, agent gone) act at once, too.
// Intents (memory): an activity, "idle" (idle agent) or "home" (no agent).
// Pure: no side effects, time comes from env.now.

import { pickSpot, homeSpot, spotKey } from "./spots.js";

export const ACTIVITY_DELAY_MS = 2500;
export const MIN_STAY_MS = 6000;
export const CHEER_MS = 3000;
export const SPEED_WALK = 3;
export const SPEED_TASK = 4.5;

const ACTIVITIES = ["code", "read", "plan", "test", "research", "shell", "delegate", "rest"];

function num(v, d) {
  return typeof v === "number" && isFinite(v) ? v : d;
}

function isTile(t) {
  return Array.isArray(t) && t.length >= 2 && Number.isInteger(t[0]) && Number.isInteger(t[1]);
}

function sameTile(a, b) {
  return isTile(a) && isTile(b) && a[0] === b[0] && a[1] === b[1];
}

function sameMap(figMap, targetMap) {
  return figMap == null || targetMap == null || figMap === targetMap;
}

function keysOf(t) {
  if (!t || !isTile(t.at)) return [];
  const ks = [spotKey(t.at)];
  if (t.map != null) ks.push(spotKey(t.at, t.map));
  return ks;
}

// View of the reservations of OTHER figures.
function othersView(taken, figId, own) {
  if (!taken) return { has: () => false };
  if (typeof taken.get === "function") {
    return {
      has(k) {
        const o = taken.get(k);
        return o !== undefined && o !== null && o !== figId;
      },
    };
  }
  if (typeof taken.has === "function") return { has: (k) => !own[k] && taken.has(k) };
  return { has: () => false };
}

function arriveState(intent, done) {
  if (intent === "home") return "home";
  if (intent === "idle") return done ? "done" : "rest";
  return "working";
}

function arriveAnim(target) {
  if (target.anim) return target.anim;
  if (target.intent === "home") return "idle";
  if (target.intent === "idle") return "sit";
  return typeof target.kind === "string" && target.kind !== "home" && target.kind !== "spawn" ? "work." + target.kind : "work";
}

export function nextGoal(fig, agent, env) {
  const e = env || {};
  const f = fig || {};
  const now = e.now;
  const cfg = {
    delay: num(e.activityDelay, ACTIVITY_DELAY_MS),
    stay: num(e.minStay, MIN_STAY_MS),
    cheer: num(e.cheerMs, CHEER_MS),
    walk: num(e.speedWalk, SPEED_WALK),
    task: num(e.speedTask, SPEED_TASK),
  };
  const who = agent ? (agent.address != null ? agent.address : agent.id != null ? agent.id : null) : null;
  const mem = f.goal && typeof f.goal === "object" ? f.goal : null;
  const sameAgent = !!mem && (mem.agent === undefined ? null : mem.agent) === who;
  const moving = !!f.leg || (Array.isArray(f.path) && f.path.length > 0);
  const here = isTile(f.tile) ? f.tile : null;

  const target0 = mem && mem.target && isTile(mem.target.at) ? mem.target : null;
  const atTarget0 = !!target0 && !moving && sameTile(here, target0.at) && sameMap(f.mapId, target0.map);
  const own = {};
  for (const k of keysOf(target0)) own[k] = true;
  const taken = othersView(e.taken, f.id, own);
  const conflict = !!target0 && keysOf(target0).some((k) => taken.has(k));

  const out = {
    agent: who,
    intent: sameAgent ? mem.intent : null,
    pending: sameAgent ? mem.pending : null,
    target: target0,
    arrivedAt: atTarget0 ? (mem && typeof mem.arrivedAt === "number" ? mem.arrivedAt : now) : null,
    since: mem && typeof mem.since === "number" ? mem.since : null,
    doneSince: null,
  };

  function stand(state, anim, bubble) {
    out.pending = null;
    return Object.assign({
      state, anim, bubble,
      place: atTarget0 ? target0.place : null,
      spot: atTarget0 ? target0.spot : null,
      face: null, speed: cfg.walk, at: null, map: null, kind: null, stay: true,
    }, out);
  }

  function travel(intent, done) {
    const places = (e.theme && e.theme.activity_places) || {};
    const key = intent === "idle" ? "rest" : intent;
    const want = intent === "home" ? "@home" : typeof places[key] === "string" ? places[key] : null;
    const from = { tile: here, mapId: f.mapId != null ? f.mapId : null, charId: f.charId != null ? f.charId : null };
    let cand = intent === "home" ? homeSpot(e.map, taken, from) || pickSpot(e.map, "campfire", taken, from)
                                 : pickSpot(e.map, want, taken, from);
    cand = Object.assign({}, cand, { want, intent });

    let next = cand;
    if (target0 && !conflict) {
      if (target0.want === want && !(target0.spot == null && cand.spot != null)) next = Object.assign({}, target0, { intent });
      else if (!done && sameAgent && atTarget0 && now - out.arrivedAt < cfg.stay) next = target0;   // minStay
    }
    if (!next || !isTile(next.at)) {
      out.target = null;
      return stand(arriveState(intent, done), "idle", done ? "✓" : null);
    }
    if (!target0 || !sameTile(next.at, target0.at) || next.map !== target0.map) {
      out.since = now;
      out.arrivedAt = null;
    }
    out.target = next;
    const arrived = !moving && sameTile(here, next.at) && sameMap(f.mapId, next.map);
    if (arrived && out.arrivedAt == null) out.arrivedAt = now;
    return Object.assign({
      state: arrived ? arriveState(next.intent, done) : "walking",
      anim: arrived ? arriveAnim(next) : "walk",
      bubble: done ? "✓" : null,
      place: next.place != null ? next.place : null,
      spot: next.spot != null ? next.spot : null,
      face: next.face || null,
      speed: ACTIVITIES.indexOf(intent) >= 0 && intent !== "rest" ? cfg.task : cfg.walk,
      at: [next.at[0], next.at[1]],
      map: next.map != null ? next.map : null,
      kind: next.kind != null ? next.kind : null,
      stay: false,
    }, out);
  }

  const status = agent ? agent.status : null;
  if (status === "blocked") {
    const q = agent.kind === "question";
    return stand("needs_you", q ? "wonder" : "need", q ? "?" : "!");
  }
  if (status === "error") return stand("error", "idle", "×");
  if (status === "done") {
    out.doneSince = typeof agent.statusMs === "number" ? agent.statusMs
      : sameAgent && typeof mem.doneSince === "number" ? mem.doneSince : now;
    if (now - out.doneSince < cfg.cheer) return stand("done", "cheer", "✓");
    out.intent = "idle";
    out.pending = null;
    return travel("idle", true);
  }

  let desired = "home";
  if (agent && status === "working") desired = ACTIVITIES.indexOf(agent.activity) >= 0 ? agent.activity : "plan";
  else if (agent) desired = "idle";

  if (out.intent == null || out.intent === desired) {
    out.intent = desired;
    out.pending = null;
  } else {
    const p = out.pending;
    const since = p && p.intent === desired && typeof p.since === "number" ? p.since : now;
    if (now - since >= cfg.delay) {
      out.intent = desired;
      out.pending = null;
    } else {
      out.pending = { intent: desired, since };
    }
  }
  return travel(out.intent, false);
}
