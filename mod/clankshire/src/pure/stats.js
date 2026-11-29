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
//   levelsOf(data) -> { <char>: { level, xp, into, need } } from a stats.json (tools/clankshirelib/statslib.py, E3);
//       entries without a numeric level are left out
//   levelUps(before, after) -> [{ char, from, to }] of the characters whose level rose (a character missing in
//       `before` was level 0), sorted by char (systems/stats.js, E3)
//   followLevels(prev, data, source) -> { levels, adopted, source, ups }   one result of the statistics after another
//       (systems/stats.js): prev = { levels, adopted, source } (or null at the start of a world). A result without
//       "updated" (no stats.json yet, a failed read, a relay without statistics) changes nothing; the first result
//       with statistics and the first of another source are taken over silently (ups []); otherwise ups = levelUps.
//   tagLevel(fig, world) -> the level beside the name in the tag (ui/tag.js), or null: level 0 or none, no
//       world.levels, "show levels" off (world.settings.levels false), the player's figure, another player's figure
//       (fig.remote), a test figure (fig.test), a figure without charId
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

/** The levels of a stats.json: { <char>: { level, xp, into, need } } (anything odd left out). */
export function levelsOf(data) {
  const out = {};
  const l = data && typeof data === "object" && data.levels && typeof data.levels === "object" ? data.levels : {};
  for (const [c, v] of Object.entries(l)) {
    if (v && typeof v.level === "number" && isFinite(v.level)) {
      out[c] = { level: v.level, xp: Number(v.xp) || 0, into: Number(v.into) || 0, need: Number(v.need) || 0 };
    }
  }
  return out;
}

/** Characters whose level rose from `before` to `after` ({ char: { level } }): [{ char, from, to }]. */
export function levelUps(before, after) {
  const out = [];
  for (const [c, v] of Object.entries(after || {})) {
    const from = before && before[c] ? before[c].level : 0;
    if (v.level > from) out.push({ char: c, from, to: v.level });
  }
  return out.sort((a, b) => (a.char < b.char ? -1 : a.char > b.char ? 1 : 0));
}

export function followLevels(prev, data, source) {
  const p = prev || { levels: null, adopted: false, source: undefined };
  const keep = { levels: p.levels || {}, adopted: !!p.adopted, source: p.source, ups: [] };
  if (!data || typeof data !== "object" || typeof data.updated !== "number") return keep;
  const levels = levelsOf(data);
  const src = source == null ? null : source;
  if (!p.adopted || src !== p.source) return { levels, adopted: true, source: src, ups: [] };
  return { levels, adopted: true, source: src, ups: levelUps(p.levels, levels) };
}

export function tagLevel(fig, world) {
  if (!fig || fig.isPlayer || fig.remote || fig.test || !fig.charId) return null;
  if (!world || (world.settings && world.settings.levels === false) || !world.levels) return null;
  const l = world.levels[fig.charId];
  const n = l && typeof l.level === "number" ? l.level : 0;
  return n >= 1 ? n : null;
}
