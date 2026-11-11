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
//   client.json     { format, n: "auto", animations: true, scale?: number, char?: string, … }
//   world.json      { format, default_theme: null, projects: {} }
//   positions.json  { format, last: <map id> | null, maps: { <map id>: [x, y, dir] } }
//                   last = map of the last position ("Start: letzte Position", Spec 04 §14).
// Writes of world.json go through store.save only (later shared through the relay, Spec 05).
import { exec, appHome, readTextFile } from "herdr";
import * as fs from "fs/promises";

export const DEFAULTS = {
  "client.json": { format: 1, n: "auto", animations: true, movement: "free" },   // movement: player.js MODES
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
