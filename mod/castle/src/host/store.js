// store.js - state files in <appHome>/data/castle/state/ (Spec 01 §6). The mod writes only under appHome.
//
//   makeStore()              -> store
//     store.dir()            absolute path of the state folder
//     store.load(name)       parsed file merged over its defaults (missing or broken file -> defaults);
//                            the result is also kept in store.data[name]
//     store.save(name, obj)  writes JSON through <name>.tmp and mv (a reader never sees half a file)
//     store.writeAtomic(path, text)  the same for any file under the state folder (the dump uses it)
//     store.loadAll()        client.json, world.json, positions.json
// Defaults (fields of the files, Spec 01 §6; positions.json as A3 defines it):
//   client.json     { format, n: "auto", animations: true, movement: "free", free_drift_after_s: 5, free_drift_s: 10,
//                   lang: "en", name: "", sounds_on: true, sounds_volume: 80, music_on: true, music_volume: 60,
//                   notice_reminder: true (reminder sound every 2 min for open confirmations, B4 reads it),
//                   start_menu: true (the start menu at the first start of the world after the app start, ui/start.js, M2),
//                   scale?: number, char?: string, theme?: string, sit_after_s?: number, keys?: { <action>: [keys] },
//                   … } (movement and the drift: player.js; lang: "en" or "de", the texts of the interface,
//                   strings.js; name, sounds_*, music_*: the settings, ui/settings.js, package M1 (sound and music
//                   take effect with package E4); keys: only the actions that differ from their defaults, the chords
//                   as a copy of keys.json)
//   world.json      { format, default_theme: null, projects: {} }
//   positions.json  { format, last: <map id> | null, maps: { <map id>: [x, y, dir] | [x, y, dir, px, py] } }
//                   (px, py: the free position in drawing pixels, written in the movement mode free; player.js)
//                   last = map of the last position ("Start: letzte Position", Spec 04 §14).
// Writes of world.json go through store.save only (later shared through the relay, Spec 05).
import { exec, appHome, readTextFile } from "herdr";
import * as fs from "fs/promises";

export const DEFAULTS = {
  // movement: player.js MODES; free_drift_*: player.js DRIFT_AFTER_S, DRIFT_S (the drift onto a tile in mode free)
  // name, sounds_*, music_*: ui/settings.js (M1)
  "client.json": { format: 1, n: "auto", animations: true, movement: "free", free_drift_after_s: 5, free_drift_s: 10,
    lang: "en", name: "", sounds_on: true, sounds_volume: 80, music_on: true, music_volume: 60, notice_reminder: true,
    start_menu: true },
  "world.json": { format: 1, default_theme: null, projects: {} },
  "positions.json": { format: 1, last: null, maps: {} },
};

function clone(v) {
  return v == null ? v : JSON.parse(JSON.stringify(v));
}

export function makeStore() {
  const S = { data: {}, errors: [] };
  S.dir = () => `${appHome()}/data/castle/state`;

  S.ensureDir = async () => {
    if (S.made) return;
    await fs.mkdir(S.dir(), { recursive: true });
    S.made = true;
  };

  S.load = async (name) => {
    const base = clone(DEFAULTS[name] || {});
    let text = null;
    try {
      text = await readTextFile(`${S.dir()}/${name}`);
    } catch (e) {
      S.errors.push(`${name}: ${e}`);
    }
    let obj = base;
    if (text != null && text.trim()) {
      try {
        const parsed = JSON.parse(text);
        if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) obj = Object.assign(base, parsed);
        else S.errors.push(`${name}: not a JSON object`);
      } catch (e) {
        S.errors.push(`${name}: ${e}`);
      }
    }
    S.data[name] = obj;
    return obj;
  };

  S.loadAll = async () => {
    for (const name of Object.keys(DEFAULTS)) await S.load(name);
    return S.data;
  };

  S.writeAtomic = async (path, text) => {
    await S.ensureDir();
    const tmp = `${path}.tmp`;
    await fs.writeFile(tmp, text);
    const r = await exec("mv", ["-f", tmp, path]);
    if (r.code !== 0) throw new Error(`mv ${path}: ${r.stderr}`);
  };

  S.save = async (name, obj) => {
    const data = Object.assign({ format: 1 }, obj);
    S.data[name] = data;
    await S.writeAtomic(`${S.dir()}/${name}`, JSON.stringify(data, null, 1));
  };

  return S;
}
