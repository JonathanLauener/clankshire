// daynight.js - phase of the day (Spec 04 §15, Spec 01 §5, Spec 02 §14).
//
//   phaseAt(date, hours) -> { phase, blend }
//   date:  Date or ms (local time of the computer). hours: theme.daynight.hours
//          { dawn, day, dusk, night } as hours of the day (fractions allowed); missing values use DEFAULT_HOURS.
//   phase: "dawn" | "day" | "dusk" | "night"; a phase starts exactly at its hour.
//   blend: 0 = day, 1 = night. Levels: day 0, dawn 0.5, dusk 0.5, night 1. At the start of a phase the blend
//          moves linearly from the level of the previous phase to the level of the new one within
//          TRANSITION_MIN minutes (shorter if the phase is shorter), then stays.
// Pure: no side effects (the caller passes the time).

export const DEFAULT_HOURS = { dawn: 6, day: 8, dusk: 19, night: 21 };
export const PHASES = ["dawn", "day", "dusk", "night"];
export const PHASE_LEVEL = { dawn: 0.5, day: 0, dusk: 0.5, night: 1 };
export const TRANSITION_MIN = 30;

const DAY = 1440;

export function phaseAt(date, hours) {
  const d = date instanceof Date ? date : new Date(typeof date === "number" ? date : NaN);
  const ms = d.getTime();
  if (!isFinite(ms)) return { phase: "day", blend: 0 };
  const m = d.getHours() * 60 + d.getMinutes() + d.getSeconds() / 60 + d.getMilliseconds() / 60000;

  const src = hours && typeof hours === "object" && hours.hours && typeof hours.hours === "object" ? hours.hours : hours;
  const marks = [];
  for (const phase of PHASES) {
    let h = src && src[phase] != null ? Number(src[phase]) : NaN;
    if (!isFinite(h)) h = DEFAULT_HOURS[phase];
    marks.push({ phase, at: (((h * 60) % DAY) + DAY) % DAY });
  }
  marks.sort((a, b) => a.at - b.at || PHASES.indexOf(a.phase) - PHASES.indexOf(b.phase));

  let ci = marks.length - 1;
  for (let i = 0; i < marks.length; i++) if (marks[i].at <= m) ci = i;
  const cur = marks[ci];
  const prev = marks[(ci + marks.length - 1) % marks.length];
  const next = marks[(ci + 1) % marks.length];
  const elapsed = (m - cur.at + DAY) % DAY;
  const length = (next.at - cur.at + DAY) % DAY || DAY;
  const trans = Math.min(TRANSITION_MIN, length);
  const k = trans > 0 ? Math.min(1, elapsed / trans) : 1;
  const a = PHASE_LEVEL[prev.phase], b = PHASE_LEVEL[cur.phase];
  const blend = Math.round((a + (b - a) * k) * 1e6) / 1e6;
  return { phase: cur.phase, blend };
}
