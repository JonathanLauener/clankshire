// keysfile.js - the chords of the world in <appHome>/keys.json (Spec 03 §11, package M1). keys.json belongs to the
// app and the user: only clankshire's chord entries are replaced in the text (pure/keys.js applyChordsText), every other
// byte stays as written (foreign entries, formatting, numbers); new entries are written as
// tools/clankshirelib/cmd_install.py writes them (json.dump, indent 2), so on a file `tools/clankshire install` wrote the
// result is what Python's merge gives, and writing twice changes nothing. Written through keys.json.clankshire-tmp and `mv` (the app reloads keys.json live and must never read half a
// file). A missing or unreadable keys.json is never replaced: the app's default keys live only in the app.
//
//   keysPath()             -> <appHome>/keys.json
//   readKeys()             -> { ok, path, chords, binds, taken, error }: clankshire's chords, the other entries
//                             (warnings) and the foreign entries where a chord is written (pure/keys.js takenKeys)
//   writeChords(chords)    -> { result: "written" | "unchanged" | "error", error, chords, taken }: chords as the
//                             file says them now (a chord a foreign entry blocks is left out)
//   hyprBinds()            -> { ok, keys: [keystroke], error } from `hyprctl binds -j` (warnings; Hyprland grabs them)
import { exec, appHome, readTextFile } from "herdr";
import * as fs from "fs/promises";
import { parseJson, chordsOf, applyChordsText, appBinds, takenKeys, hyprKeys } from "../pure/keys.js";

export function keysPath() {
  return `${appHome()}/keys.json`;
}

function message(e) {
  return e && e.message ? e.message : String(e);
}

async function load() {
  const path = keysPath();
  let text;
  try {
    text = await readTextFile(path);
  } catch (e) {
    return { path, error: `not found: ${message(e)}` };
  }
  if (text == null) return { path, error: "not found" };
  let doc;
  try {
    doc = parseJson(text);
  } catch (e) {
    return { path, error: message(e) };
  }
  if (doc.t !== "obj" || !doc.e.every(([, v]) => v.t === "obj")) return { path, error: "not an object of sections" };
  return { path, text, doc };
}

export async function readKeys() {
  const f = await load();
  if (f.error) return { ok: false, path: f.path, chords: null, binds: {}, taken: {}, error: f.error };
  return { ok: true, path: f.path, chords: chordsOf(f.doc), binds: appBinds(f.doc), taken: takenKeys(f.doc), error: null };
}

export async function writeChords(chords) {
  const f = await load();
  if (f.error) return { result: "error", error: f.error, chords: null };
  let text;
  try {
    text = applyChordsText(f.text, chords);
  } catch (e) {
    return { result: "error", error: message(e), chords: null };
  }
  const next = parseJson(text);
  if (text === f.text) return { result: "unchanged", error: null, chords: chordsOf(next), taken: takenKeys(next) };
  const tmp = `${f.path}.clankshire-tmp`;
  try {
    await fs.writeFile(tmp, text);
    const r = await exec("mv", ["-f", tmp, f.path]);
    if (r.code !== 0) throw new Error(`mv: ${r.stderr}`);
  } catch (e) {
    return { result: "error", error: message(e), chords: null };
  }
  return { result: "written", error: null, chords: chordsOf(next), taken: takenKeys(next) };
}

export async function hyprBinds() {
  try {
    const r = await exec("hyprctl", ["binds", "-j"]);
    if (r.code !== 0) return { ok: false, keys: [], error: (r.stderr || "").trim() || `exit ${r.code}` };
    return { ok: true, keys: hyprKeys(JSON.parse(r.stdout)), error: null };
  } catch (e) {
    return { ok: false, keys: [], error: message(e) };
  }
}
