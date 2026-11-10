// fuzzy.js - fuzzy matching for the quick search (Spec 04 §9, Spec 02 §14).
//
//   score(query, text) -> number; 0 = no match, higher = better.
//   The query letters must appear in order in the text (case- and accent-insensitive, ß = ss). Bonuses for
//   matches at the start, at word starts and for consecutive letters, small penalty for gaps; an exact match
//   beats a prefix match, a prefix match beats a match in the middle. An empty query scores 1 (matches all).
// Pure: no side effects.

import { fold } from "./filters.js";

const MATCH = 16;
const CONSECUTIVE = 12;
const WORD_START = 10;
const FIRST_CHAR = 8;
const GAP = 1;
const PREFIX = 30;
const EXACT = 60;

function isWordChar(c) {
  return /[a-z0-9]/.test(c);
}

export function score(query, text) {
  const q = fold(query).trim();
  if (!q) return 1;
  const t = fold(text);
  const m = q.length, n = t.length;
  if (m > n) return 0;

  const bonus = new Array(n);
  for (let j = 0; j < n; j++) {
    let b = 0;
    if (j === 0) b += FIRST_CHAR + WORD_START;
    else if (!isWordChar(t[j - 1]) && isWordChar(t[j])) b += WORD_START;
    else if (/[0-9]/.test(t[j]) && !/[0-9]/.test(t[j - 1])) b += WORD_START / 2;
    bonus[j] = b;
  }

  // best[j]: best score with query[0..i] matched and query[i] at text[j]; -Infinity if impossible.
  let prev = new Array(n).fill(-Infinity);
  for (let j = 0; j < n; j++) if (t[j] === q[0]) prev[j] = MATCH + bonus[j] - GAP * j * 0.25;
  for (let i = 1; i < m; i++) {
    const cur = new Array(n).fill(-Infinity);
    let run = -Infinity;    // max over k <= j-2 of prev[k] + GAP*k
    for (let j = i; j < n; j++) {
      if (j - 2 >= 0 && prev[j - 2] > -Infinity) run = Math.max(run, prev[j - 2] + GAP * (j - 2));
      if (t[j] !== q[i]) continue;
      let best = -Infinity;
      if (prev[j - 1] > -Infinity) best = prev[j - 1] + CONSECUTIVE;
      if (run > -Infinity) best = Math.max(best, run - GAP * (j - 1));
      if (best > -Infinity) cur[j] = best + MATCH + bonus[j];
    }
    prev = cur;
  }
  let top = -Infinity;
  for (let j = 0; j < n; j++) if (prev[j] > top) top = prev[j];
  if (top === -Infinity) return 0;
  if (t === q) top += EXACT;
  else if (t.indexOf(q) === 0) top += PREFIX;
  else if (t.indexOf(q) > 0) top += PREFIX / 3;
  return Math.max(1, Math.round(top));
}
