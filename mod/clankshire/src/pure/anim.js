// anim.js - animation slots with fallback chains (Spec 01 §3, §7).
//
//   resolveAnim(sprite, slot, dir) -> { row, col, frames, fps, loop, durations, slot, dir }
//       sprite: manifest sprite { anims: { <slot>: { <dir>: { row, col?, frames, fps?, loop?, durations? } } } }
//       (an entry without directions, i.e. { row, frames, ... } directly under the slot, serves every direction).
//       Slot chain: walk -> idle; work.<kind> -> work -> idle; sit -> idle; sleep -> sit -> idle; need -> idle;
//       wonder -> need -> idle; cheer -> idle; talk -> idle; unknown slots -> idle.
//       Direction: the asked one, else down, else the first present (down, left, right, up, then others).
//       A slot that exists in any direction is used (with the direction fallback) before the chain moves on.
//       `slot` and `dir` in the result are the ones actually used. Defaults: col 0, frames 1, fps 8, loop true,
//       durations null. A sprite without any usable slot gives { row: 0, frames: 1, ... }.
//   frameAt(anim, elapsedMs) -> frame index (0 .. frames-1); durations (ms per frame) win over fps;
//       loop false holds the last frame; fps 0 or a single frame -> 0.
//   slotChain(slot) -> [slot, ..., "idle"]
// Pure: no side effects.

const CHAINS = {
  idle: [],
  walk: ["idle"],
  work: ["idle"],
  sit: ["idle"],
  sleep: ["sit", "idle"],
  need: ["idle"],
  wonder: ["need", "idle"],
  cheer: ["idle"],
  talk: ["idle"],
};
const DIR_ORDER = ["down", "left", "right", "up"];

export function slotChain(slot) {
  if (typeof slot !== "string" || !slot || slot === "idle") return ["idle"];
  if (slot.indexOf("work.") === 0) return [slot, "work", "idle"];
  const rest = CHAINS[slot];
  return [slot].concat(rest || ["idle"]);
}

function isAnim(a) {
  return !!a && typeof a === "object" && typeof a.row === "number" && isFinite(a.row);
}

function pickDir(byDir, dir) {
  if (isAnim(byDir[dir])) return dir;
  for (const d of DIR_ORDER) if (isAnim(byDir[d])) return d;
  for (const k of Object.keys(byDir)) if (isAnim(byDir[k])) return k;
  return null;
}

function shape(a, slot, dir) {
  const frames = Math.floor(a.frames);
  return {
    row: a.row,
    col: typeof a.col === "number" && a.col > 0 ? Math.floor(a.col) : 0,
    frames: frames >= 1 ? frames : 1,
    fps: typeof a.fps === "number" && a.fps >= 0 ? a.fps : 8,
    loop: a.loop !== false,
    durations: Array.isArray(a.durations) && a.durations.length ? a.durations.slice() : null,
    slot,
    dir,
  };
}

export function resolveAnim(sprite, slot, dir) {
  const anims = sprite && sprite.anims && typeof sprite.anims === "object" ? sprite.anims : {};
  for (const s of slotChain(slot)) {
    const entry = anims[s];
    if (!entry || typeof entry !== "object") continue;
    if (isAnim(entry)) return shape(entry, s, typeof dir === "string" ? dir : "down");
    const d = pickDir(entry, dir);
    if (d) return shape(entry[d], s, d);
  }
  return { row: 0, col: 0, frames: 1, fps: 8, loop: true, durations: null, slot: "idle", dir: "down" };
}

export function frameAt(anim, elapsedMs) {
  if (!anim) return 0;
  const frames = anim.frames >= 1 ? Math.floor(anim.frames) : 1;
  if (frames <= 1) return 0;
  const t = elapsedMs > 0 ? elapsedMs : 0;
  const loop = anim.loop !== false;
  const fps = typeof anim.fps === "number" ? anim.fps : 8;
  const durs = anim.durations;
  if (Array.isArray(durs) && durs.length) {
    const base = fps > 0 ? 1000 / fps : 125;
    const d = [];
    let total = 0;
    for (let i = 0; i < frames; i++) {
      const v = durs[i];
      const x = typeof v === "number" && v > 0 ? v : base;
      d.push(x);
      total += x;
    }
    if (!loop && t >= total) return frames - 1;
    let r = loop ? t % total : t;
    for (let i = 0; i < frames; i++) {
      if (r < d[i]) return i;
      r -= d[i];
    }
    return frames - 1;
  }
  if (!(fps > 0)) return 0;
  const idx = Math.floor((t * fps) / 1000 + 1e-9);
  return loop ? idx % frames : Math.min(idx, frames - 1);
}
