// pure/animclock.js - when the shared animation timer may run (Spec 02 §5, package N1; the user, 2026-11-12:
// "Pause only if not visible on screen + idle, otherwise keep alive", with a switch in the menu).
//
//   ANIM_MODES                 ["on", "hidden", "off"]: the three values of the settings row (Spec 04 §14), in order
//   QUIET_MS                   30000: no input and no agent change for this long counts as idle
//   animMode(settings)         -> "on" | "hidden" | "off" from client.json "animations" (Spec 01 §6): "on"; "hidden",
//                              true or absent (the default: pause when hidden and idle); "off" or false (the value
//                              before N1) -> "off"
//   animValue(mode)            -> what the settings write to client.json for a mode: "on", "hidden", false
//   needsProbe(o)              -> whether the window's visibility must be asked now: mode "hidden" and idle for
//                              QUIET_MS. Not skipped for an active window: moved to a workspace no monitor shows it
//                              stays active on Hyprland (G4, .dev/coord.md 2026-11-12 13:15). o: { mode, quietMs }
//   animPause(o)               -> null (the timer may run) or why it stands: "off" (switched off) or "hidden" (mode
//                              "hidden", not visible and idle for QUIET_MS)
//                              o: { mode, visible (true | false | null = unknown: counts as visible), quietMs }
// The layout not showing the world and the terminal mode stop the timer in main.js before this is asked.

export const ANIM_MODES = ["on", "hidden", "off"];
export const QUIET_MS = 30000;

export function animMode(settings) {
  const v = settings ? settings.animations : undefined;
  if (v === false || v === "off") return "off";
  if (v === "on") return "on";
  return "hidden";
}

export function animValue(mode) {
  if (mode === "off") return false;
  return mode === "on" ? "on" : "hidden";
}

export function needsProbe(o) {
  return !!o && o.mode === "hidden" && Number(o.quietMs) >= QUIET_MS;
}

export function animPause(o) {
  const mode = o ? o.mode : "hidden";
  if (mode === "off") return "off";
  if (mode === "on") return null;
  if (needsProbe(o) && o.visible === false) return "hidden";
  return null;
}
