import { test } from "node:test";
import assert from "node:assert/strict";
import { phaseAt, DEFAULT_HOURS, PHASE_LEVEL } from "../../mod/clankshire/src/pure/daynight.js";

const H = { dawn: 6, day: 8, dusk: 19, night: 21 };
const at = (h, m = 0, s = 0) => new Date(2026, 10, 10, h, m, s);

function close(a, b) {
  assert.ok(Math.abs(a - b) < 1e-6, a + " != " + b);
}

test("phases at their boundaries", () => {
  assert.deepEqual(phaseAt(at(5, 59, 59), H).phase, "night");
  assert.deepEqual(phaseAt(at(6, 0), H), { phase: "dawn", blend: 1 }, "starts with the night level");
  assert.deepEqual(phaseAt(at(6, 30), H), { phase: "dawn", blend: 0.5 });
  assert.deepEqual(phaseAt(at(7, 59), H), { phase: "dawn", blend: 0.5 });
  assert.deepEqual(phaseAt(at(8, 0), H), { phase: "day", blend: 0.5 });
  assert.deepEqual(phaseAt(at(8, 30), H), { phase: "day", blend: 0 });
  assert.deepEqual(phaseAt(at(12, 0), H), { phase: "day", blend: 0 });
  assert.deepEqual(phaseAt(at(18, 59, 59), H), { phase: "day", blend: 0 });
  assert.deepEqual(phaseAt(at(19, 0), H), { phase: "dusk", blend: 0 });
  assert.deepEqual(phaseAt(at(19, 30), H), { phase: "dusk", blend: 0.5 });
  assert.deepEqual(phaseAt(at(21, 0), H), { phase: "night", blend: 0.5 });
  assert.deepEqual(phaseAt(at(21, 30), H), { phase: "night", blend: 1 });
  assert.deepEqual(phaseAt(at(0, 0), H), { phase: "night", blend: 1 }, "midnight wraps");
  assert.deepEqual(phaseAt(at(3, 0), H), { phase: "night", blend: 1 });
});

test("soft transition is linear over 30 minutes", () => {
  close(phaseAt(at(6, 15), H).blend, 0.75);
  close(phaseAt(at(8, 15), H).blend, 0.25);
  close(phaseAt(at(19, 15), H).blend, 0.25);
  close(phaseAt(at(21, 6), H).blend, 0.6);
  close(phaseAt(at(21, 29, 59), H).blend, 0.5 + 0.5 * (29 * 60 + 59) / 1800);
});

test("ms input, defaults, fractional hours, short phases, invalid input", () => {
  assert.deepEqual(phaseAt(at(12).getTime(), H), { phase: "day", blend: 0 });
  assert.deepEqual(phaseAt(at(7), undefined).phase, "dawn", "defaults");
  assert.deepEqual(DEFAULT_HOURS, H);
  assert.deepEqual(phaseAt(at(7), { dawn: 7.5 }).phase, "night", "missing values use the defaults");
  assert.deepEqual(phaseAt(at(7, 30), { dawn: 7.5 }).phase, "dawn");
  assert.deepEqual(phaseAt(at(7), { hours: { dawn: 6.5, day: 9, dusk: 18, night: 22 } }).phase, "dawn", "theme.daynight works too");
  // Dawn lasts only 10 minutes: the transition takes 10 minutes.
  const short = { dawn: 6, day: 6 + 10 / 60, dusk: 19, night: 21 };
  assert.deepEqual(phaseAt(at(6, 5), short), { phase: "dawn", blend: 0.75 });
  assert.deepEqual(phaseAt(at(6, 10), short), { phase: "day", blend: 0.5 });
  assert.deepEqual(phaseAt(new Date(NaN), H), { phase: "day", blend: 0 });
  assert.deepEqual(phaseAt("morgen", H), { phase: "day", blend: 0 });
  assert.equal(PHASE_LEVEL.night, 1);
  assert.equal(PHASE_LEVEL.day, 0);
});
