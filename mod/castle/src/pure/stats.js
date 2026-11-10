// stats.js - points and levels of a figure (Spec 04 §13, Spec 02 §14).
//
//   levelFor(xp)  -> { level, into, need }
//       Level n needs round(100 * n^1.5) points in total (level 1: 100, 2: 283, 3: 520, 4: 800).
//       Below 100 points: level 0. into = points since the current level, need = points of the whole step
//       to the next level (progress bar = into / need).
//   applyEvent(stats, evt) -> new stats object (the input is not changed)
//       stats: EMPTY_STATS shape { xp, level, rounds, tools, workMs, waitMs, workXp, round } or null.
//       evt:   { type | event, ts, tool?, act?, ms? }; the hook log lines (Spec 03 §5) fit directly:
//         "prompt": a round starts at ts.
//         "tool":   a tool change (tool differs from the previous tool of the round) gives 1 point,
//                   at most 20 points per round; `tools` counts every change.
//         "stop":   the round is complete: 10 points, rounds + 1, work time += ts - start of the round.
//         "work":   work time += ms (for other sources of work time).
//         "wait":   waiting time (blocked) += ms.
//       Every full 10 minutes of work time give 5 points (counted over all rounds). Unknown events change
//       nothing. A round interrupted without "stop" adds no work time.
// Pure: no side effects.

export const XP_ROUND = 10;
export const XP_TOOL = 1;
export const XP_TOOL_MAX = 20;
export const XP_WORK = 5;
export const WORK_BLOCK_MS = 10 * 60 * 1000;

export const EMPTY_STATS = { xp: 0, level: 0, rounds: 0, tools: 0, workMs: 0, waitMs: 0, workXp: 0, round: null };

export function xpForLevel(n) {
  return n <= 0 ? 0 : Math.round(100 * Math.pow(n, 1.5));
}

export function levelFor(xp) {
  const x = typeof xp === "number" && isFinite(xp) && xp > 0 ? xp : 0;
  let n = Math.floor(Math.pow(x / 100, 2 / 3));
  while (n > 0 && xpForLevel(n) > x) n--;
  while (xpForLevel(n + 1) <= x) n++;
  const base = xpForLevel(n);
  return { level: n, into: x - base, need: xpForLevel(n + 1) - base };
}

function num(v) {
  return typeof v === "number" && isFinite(v) ? v : 0;
}

export function applyEvent(stats, evt) {
  const src = stats && typeof stats === "object" ? stats : EMPTY_STATS;
  const s = Object.assign({}, EMPTY_STATS, src);
  for (const k of ["xp", "rounds", "tools", "workMs", "waitMs", "workXp"]) s[k] = num(s[k]);
  s.round = src.round && typeof src.round === "object" ? Object.assign({}, src.round) : null;
  if (!evt || typeof evt !== "object") return s;
  const type = evt.type != null ? evt.type : evt.event;
  const ts = typeof evt.ts === "number" ? evt.ts : null;

  if (type === "prompt") {
    s.round = { start: ts, tools: 0, lastTool: null };
  } else if (type === "tool") {
    if (!s.round) s.round = { start: null, tools: 0, lastTool: null };
    const tool = evt.tool != null ? evt.tool : null;
    if (tool !== s.round.lastTool) {
      if (s.round.tools < XP_TOOL_MAX) s.xp += XP_TOOL;
      s.round.tools++;
      s.tools++;
      s.round.lastTool = tool;
    }
  } else if (type === "stop") {
    s.xp += XP_ROUND;
    s.rounds++;
    if (s.round && typeof s.round.start === "number" && ts != null && ts > s.round.start) s.workMs += ts - s.round.start;
    s.round = null;
  } else if (type === "work") {
    if (num(evt.ms) > 0) s.workMs += evt.ms;
  } else if (type === "wait") {
    if (num(evt.ms) > 0) s.waitMs += evt.ms;
  } else {
    return s;
  }
  const earned = Math.floor(s.workMs / WORK_BLOCK_MS) * XP_WORK;
  if (earned > s.workXp) {
    s.xp += earned - s.workXp;
    s.workXp = earned;
  }
  s.level = levelFor(s.xp).level;
  return s;
}
