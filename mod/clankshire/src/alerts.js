// alerts.js - readable problems for the user (package C4, robustness): what went wrong in words, not a stack trace.
// world.errors keeps the technical errors (Spec 02 §5, the help lists them); world.alerts holds what the user should
// know and can act on: content missing or broken, a project's map missing, a character missing, a state file (client.json) broken,
// hc not found, the core not reachable. The world keeps running in every case (the manifest case shows the safe
// screen of main.js instead of the map: help and the classic view still work).
// The newest alert stands as a banner at the top of the HUD for BANNER_MS (ui/hud.js), every alert stays listed in
// the help (ui/help.js) until its cause is gone (clear). Texts: strings.alerts.<code>(arg) (en.js, de.js), looked up
// when drawn.
//
//   raise(world, code, arg?) -> true when it is new (the same code and arg again: nothing)
//   clear(world, code)       removes the alerts of that code (the cause is gone, e.g. the core answers again)
//   alertText(a, S, world?)  -> the text of an alert in the current language; a text that names keys (map_missing)
//                               takes them from the world's current key map (world.keys, client.json "keys")
//   banner(world, now)       -> the alert to show as a banner now, or null
//   CODES                    the codes, for the strings test
import { keyName } from "./strings.js";
import { panelKeys } from "./pure/keys.js";

export const BANNER_MS = 15000;
export const CODES = ["manifest", "map_missing", "char_missing", "file_broken", "hc_missing", "core_down", "boot", "stats"];

export function raise(world, code, arg) {
  if (!world) return false;
  if (!Array.isArray(world.alerts)) world.alerts = [];
  const a = arg == null ? null : String(arg);
  const key = `${code}|${a ?? ""}`;
  if (world.alerts.some((x) => x.key === key)) return false;
  world.alerts.push({ key, code, arg: a, t: Date.now() });
  if (world.alerts.length > 20) world.alerts.splice(0, world.alerts.length - 20);
  world.dirty = true;
  return true;
}

export function clear(world, code) {
  if (!world || !Array.isArray(world.alerts)) return;
  const n = world.alerts.length;
  world.alerts = world.alerts.filter((x) => x.code !== code);
  if (world.alerts.length !== n) world.dirty = true;
}

/** The keys an alert's text names, as the user reads them: { projects: "P", change: "U" } (rebindable, C4). */
function alertKeys(world, S) {
  const k = world && world.keys ? world.keys : {};
  const change = panelKeys(world && world.settings ? world.settings.keys : null).project_change;
  return {
    projects: keyName((k.projects && k.projects[0]) || "p", S),
    change: keyName((change && change[0]) || "u", S),
  };
}

export function alertText(a, S, world) {
  const f = S && S.alerts ? S.alerts[a.code] : null;
  if (typeof f === "function") return f(a.arg ?? "", alertKeys(world, S));
  return typeof f === "string" ? f : `${a.code}${a.arg ? ": " + a.arg : ""}`;
}

export function banner(world, now) {
  const l = world && Array.isArray(world.alerts) ? world.alerts : [];
  for (let i = l.length - 1; i >= 0; i--) if (now - l[i].t < BANNER_MS) return l[i];
  return null;
}
