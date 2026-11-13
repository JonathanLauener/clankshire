// store.js - state files in <appHome>/data/castle/state/ (Spec 01 §6). The mod writes only under appHome.
//
//   makeStore()              -> store
//     store.dir()            absolute path of the state folder
//     store.load(name)       parsed file merged over its defaults (missing or broken file -> defaults);
//                            the result is also kept in store.data[name]
//     store.save(name, obj)  writes JSON through <name>.tmp and mv (a reader never sees half a file)
//     store.writeAtomic(path, text)  the same for any file under the state folder (the dump uses it)
//     store.loadAll()        client.json, world.json, positions.json
//   world.json (package C2; the only writer of the file, later shared through the relay, Spec 05):
//     store.updateWorld(fn)  fn(copy) changes a copy of world.json (or returns a new object). Applied at once to the
//                            copy in memory (store.data["world.json"] is replaced, so a caller sets world.worldFile to
//                            it in the same turn), then in order, one write at a time: the file is read again and fn
//                            runs once more on what is on disk (a change made meanwhile by someone else stays), the
//                            result is written (<name>.tmp, mv) and becomes store.data["world.json"], with the fns of
//                            later calls whose writes are still waiting applied on top again (memory never goes back
//                            to an older state). -> Promise of the written object. fn must therefore be repeatable (a
//                            patch, not a diff of the old copy).
//     store.reloadWorld()    reads world.json again: -> Promise<true> when the text differs from the last one read or
//                            written (store.data["world.json"] is then the new content), false otherwise. Edits from
//                            outside (an editor, a later relay) take effect without a restart (systems/projects.js).
//     store.worldWrites      number of world.json writes (dump)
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
// Writes of world.json go through store.updateWorld only (later shared through the relay, Spec 05).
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

  // ---- world.json (C2) -----------------------------------------------------------------------------------------
  const WORLD = "world.json";
  S.worldWrites = 0;
  S.worldText = null;          // text last read or written (reloadWorld compares against it)
  S.worldChain = null;

  const parseWorld = (text) => {
    const base = clone(DEFAULTS[WORLD]);
    if (text == null || !String(text).trim()) return base;
    const parsed = JSON.parse(text);
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error("not a JSON object");
    return Object.assign(base, parsed);
  };

  const applyWorld = (obj, fn) => {
    const copy = clone(obj && typeof obj === "object" ? obj : DEFAULTS[WORLD]);
    if (!copy.projects || typeof copy.projects !== "object" || Array.isArray(copy.projects)) copy.projects = {};
    const r = fn(copy);
    return Object.assign({ format: 1 }, r && typeof r === "object" ? r : copy);
  };

  const queued = [];            // jobs { fn } of updateWorld whose write has not finished yet, in order
  S.updateWorld = (fn) => {
    S.data[WORLD] = applyWorld(S.data[WORLD], fn);
    const job = { fn };
    queued.push(job);
    const write = async () => {
      try {
        let disk = null;
        try {
          disk = parseWorld(await readTextFile(`${S.dir()}/${WORLD}`));
        } catch (e) {
          disk = null;                                   // missing or broken: the copy in memory is the base
        }
        const next = disk ? applyWorld(disk, fn) : S.data[WORLD];
        const text = JSON.stringify(next, null, 1);
        await S.writeAtomic(`${S.dir()}/${WORLD}`, text);
        S.worldText = text;
        S.worldWrites++;
        // the copy in memory: what was written plus the changes still waiting for their own write (they are already
        // applied in memory; dropping them here would show an older state until their writes land)
        // (without a file the copy in memory was written: it holds them already)
        let mem = next;
        if (disk) for (const j of queued) if (j !== job) mem = applyWorld(mem, j.fn);
        S.data[WORLD] = mem;
        return next;
      } finally {
        const i = queued.indexOf(job);
        if (i >= 0) queued.splice(i, 1);
      }
    };
    const prev = S.worldChain;
    const run = prev ? prev.then(write, write) : write();
    const done = run.catch((e) => {
      S.errors.push(`${WORLD}: ${e}`);
      return null;
    });
    S.worldChain = done;
    done.then(() => { if (S.worldChain === done) S.worldChain = null; });
    return run;
  };

  S.reloadWorld = async () => {
    if (S.worldChain) return false;                      // a write is under way: it reads the file itself
    let text = null;
    try {
      text = await readTextFile(`${S.dir()}/${WORLD}`);
    } catch {
      return false;
    }
    if (text == null || S.worldChain) return false;
    if (S.worldText === null) {                          // first look: remember, compare with what was loaded
      S.worldText = text;
      let obj;
      try {
        obj = parseWorld(text);
      } catch {
        return false;
      }
      if (JSON.stringify(obj) === JSON.stringify(S.data[WORLD])) return false;
      S.data[WORLD] = obj;
      return true;
    }
    if (text === S.worldText) return false;
    S.worldText = text;
    try {
      S.data[WORLD] = parseWorld(text);
    } catch (e) {
      S.errors.push(`${WORLD}: ${e}`);
      return false;
    }
    return true;
  };

  return S;
}
