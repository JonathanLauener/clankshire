// Package N1: when the shared animation timer may run (pure/animclock.js). The user (2026-11-12): "Pause only if not
// visible on screen + idle, otherwise keep alive", a switch On / Pause when hidden (default) / Off.
import { test } from "node:test";
import assert from "node:assert/strict";
import { ANIM_MODES, QUIET_MS, animMode, animValue, needsProbe, animPause } from "../../mod/clankshire/src/pure/animclock.js";

test("modes from client.json: the old false stays Off, absent and true are the default", () => {
  assert.deepEqual(ANIM_MODES, ["on", "hidden", "off"]);
  assert.equal(QUIET_MS, 30000);
  assert.equal(animMode({}), "hidden");
  assert.equal(animMode(null), "hidden");
  assert.equal(animMode({ animations: true }), "hidden");
  assert.equal(animMode({ animations: "hidden" }), "hidden");
  assert.equal(animMode({ animations: "on" }), "on");
  assert.equal(animMode({ animations: false }), "off");
  assert.equal(animMode({ animations: "off" }), "off");
  assert.equal(animMode({ animations: "nonsense" }), "hidden");
  for (const m of ANIM_MODES) assert.equal(animMode({ animations: animValue(m) }), m);
  assert.equal(animValue("off"), false);
});

test("visible and unfocused keeps running; hidden and idle for 30 s stands; any activity runs again", () => {
  const base = { mode: "hidden", active: false, visible: true, quietMs: 60000 };
  assert.equal(animPause(base), null, "visible on a second monitor while the user types elsewhere");
  assert.equal(animPause({ ...base, visible: false }), "hidden");
  assert.equal(animPause({ ...base, visible: false, quietMs: QUIET_MS - 1 }), null, "not idle long enough");
  assert.equal(animPause({ ...base, visible: false, quietMs: 0 }), null, "an input or agent change just now");
  assert.equal(animPause({ ...base, visible: null }), null, "no answer from the platform counts as visible");
  assert.equal(animPause({ ...base, visible: false, active: true }), "hidden",
    "moved to a workspace nobody sees it stays active on Hyprland (G4): the probe decides");
});

test("On never pauses, Off always stands", () => {
  assert.equal(animPause({ mode: "on", active: false, visible: false, quietMs: 1e9 }), null);
  assert.equal(animPause({ mode: "off", active: true, visible: true, quietMs: 0 }), "off");
});

test("the probe is asked only while it matters", () => {
  assert.equal(needsProbe({ mode: "hidden", active: false, quietMs: QUIET_MS }), true);
  assert.equal(needsProbe({ mode: "hidden", active: true, quietMs: 1e9 }), true);
  assert.equal(needsProbe({ mode: "hidden", active: false, quietMs: 1000 }), false);
  assert.equal(needsProbe({ mode: "on", active: false, quietMs: 1e9 }), false);
  assert.equal(needsProbe({ mode: "off", active: false, quietMs: 1e9 }), false);
  assert.equal(needsProbe(null), false);
});
