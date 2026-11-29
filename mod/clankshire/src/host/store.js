// store.js - state files in <appHome>/data/clankshire/state/ (Spec 01 §6). The mod writes only under appHome.
//
//   makeStore()              -> store
//     store.dir()            absolute path of the state folder
//     store.load(name)       parsed file merged over its defaults (missing or broken file -> defaults);
//                            the result is also kept in store.data[name]
//     store.save(name, obj)  writes JSON through <name>.tmp and mv (a reader never sees half a file)
//     store.writeAtomic(path, text)  the same for any file under the state folder (the dump uses it)
//     store.loadAll()        client.json, world.json, positions.json
//     store.broken           { name: text } of files that were there but no JSON object (C4: main.js copies the text
//                            to <name>.broken before anything writes the file again, and raises an alert)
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
//                   strings.js; name, sounds_*, music_*: the settings, ui/settings.js, package M1 (sound and music:
//                   host/audio.js, systems/audio.js, E4); keys: only the actions that differ from their defaults, the chords
//                   as a copy of keys.json)
//   world.json      { format, default_theme: null, projects: {} }
//   positions.json  { format, last: <map id> | null, maps: { <map id>: [x, y, dir] | [x, y, dir, px, py] } }
//                   (px, py: the free position in drawing pixels, written in the movement mode free; player.js)
//                   last = map of the last position ("Start: letzte Position", Spec 04 §14).
// Writes of world.json go through store.updateWorld only (store.save("world.json", obj) is updateWorld(() => obj)).
// Shared storage (F1, Spec 05 §5): while systems/presence.js holds a session with the relay (the current project in
// realm "shared"), the "shared:<space>" projects of world.json and the statistics of the shared realm come from the
// relay. The file stays the local cache of the whole object (so a later updateWorld, which reads the file again, keeps
// the relay's state); world.worldFile follows store.data["world.json"] (systems/projects.js follow).
//     store.useRemote(remote | null)   remote = { setWorld(sharedPart) -> bool, stats(range) -> Promise }
//     store.applyRemote(world, v, welcome)  the relay's world.json (welcome, "world"): its "shared:<space>" projects
//                                      replace those of store.data["world.json"] (written through updateWorld when
//                                      they differ), except entries changed here and not yet confirmed by the relay
//                                      (store.dirty: changed without a session, or a world.set the relay refused as
//                                      stale) and, with welcome, shared entries the relay does not have: those stay
//                                      and go to the relay as world.set at once (pure/presence.js reconcileShared).
//                                      Local projects and the other fields stay.
//     store.updateWorld(fn)            when the "shared:" entries changed, they are marked dirty and, with a remote,
//                                      go to the relay as world.set (the relay answers with the new state, a dirty
//                                      key is clean once the relay's state has the same value); an edit from outside
//                                      seen by store.reloadWorld counts the same
//     store.stats(range) -> Promise    remote: the relay's statistics ({ range, stats }); local: stats.json of
//                                      ${CLANKSHIRE_STATE_DIR:-~/.local/state/clankshire} ({ range, stats }, {} if missing)
import { exec, appHome, readTextFile } from "herdr";
import * as fs from "fs/promises";
import { sharedPart, mergeShared, reconcileShared, changedShared, canon } from "../pure/presence.js";

export { sharedPart, mergeShared };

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
  const S = { data: {}, errors: [], broken: {}, remote: null, remoteV: null, remoteSets: 0, dirty: new Set(), lastShared: null };
  S.dir = () => `${appHome()}/data/clankshire/state`;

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
        else {
          S.errors.push(`${name}: not a JSON object`);
          S.broken[name] = text;
        }
      } catch (e) {
        S.errors.push(`${name}: ${e}`);
        S.broken[name] = text;                         // C4: main.js keeps a copy (<name>.broken) and says so
      }
    }
    S.data[name] = obj;
    if (name === "world.json") S.lastShared = sharedPart(obj);       // what store.save compares with (F1)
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
    if (name === "world.json") return S.updateWorld(() => clone(data));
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

  // F1: the "shared:" entries changed by a local write (not by the relay's own state): dirty, and to the relay
  const sharedChanged = (before, after) => {
    const keys = changedShared(S.lastShared || before, after);
    S.lastShared = sharedPart(after);
    if (!keys.length) return;
    for (const k of keys) S.dirty.add(k);
    if (S.remote && S.remote.setWorld(sharedPart(after))) S.remoteSets++;
  };

  const queued = [];            // jobs { fn } of updateWorld whose write has not finished yet, in order
  const update = (fn, fromRemote) => {
    const before = S.data[WORLD];
    S.data[WORLD] = applyWorld(before, fn);
    if (!fromRemote) sharedChanged(before, S.data[WORLD]);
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
  S.updateWorld = (fn) => update(fn, false);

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
      const before = S.data[WORLD];
      S.data[WORLD] = obj;
      sharedChanged(before, obj);
      return true;
    }
    if (text === S.worldText) return false;
    S.worldText = text;
    const before = S.data[WORLD];
    try {
      S.data[WORLD] = parseWorld(text);
    } catch (e) {
      S.errors.push(`${WORLD}: ${e}`);
      return false;
    }
    sharedChanged(before, S.data[WORLD]);              // an edit from outside is a local change (F1)
    return true;
  };

  // ---- shared storage (F1) -----------------------------------------------------------------------------------------
  S.useRemote = (remote) => {
    S.remote = remote || null;
    if (!S.remote) S.remoteV = null;
  };

  S.applyRemote = (world, v, welcome) => {
    const cur = S.data[WORLD] || clone(DEFAULTS[WORLD]);
    if (v != null) S.remoteV = v;
    const rp = world && world.projects && typeof world.projects === "object" ? world.projects : {};
    for (const k of [...S.dirty]) {
      const mine = cur.projects ? cur.projects[k] : undefined;
      if (canon(rp[k]) === canon(mine)) S.dirty.delete(k);     // the relay has it now
    }
    const r = reconcileShared(cur, world, S.dirty, !!welcome);
    const shared = sharedPart(r.world);
    S.lastShared = shared;
    // written like any change (the file is the cache a later updateWorld reads again), but not sent back
    if (canon(sharedPart(cur).projects) !== canon(shared.projects)) update((wf) => mergeShared(wf, shared), true);
    if (r.push) {
      for (const k of changedShared({ projects: rp }, r.push)) S.dirty.add(k);
      if (S.remote && S.remote.setWorld(r.push)) S.remoteSets++;
    }
    return S.data[WORLD];
  };

  S.stats = async (range) => {
    const r = typeof range === "string" ? range : "all";
    if (S.remote) return S.remote.stats(r);
    const res = await exec("sh", ["-c", 'cat "${CLANKSHIRE_STATE_DIR:-$HOME/.local/state/clankshire}/stats.json" 2>/dev/null']);
    let stats = {};
    try {
      const o = JSON.parse(res && res.code === 0 ? res.stdout : "{}");
      if (o && typeof o === "object" && !Array.isArray(o)) stats = o;
    } catch {}
    return { range: r, stats, source: "local" };
  };

  return S;
}
