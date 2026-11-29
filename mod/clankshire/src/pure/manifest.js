// manifest.js - puts the split build manifest together again (Spec 01 §7, T5).
// build/manifest.json is an index: every field of the manifest but `themes`, which it replaces with
// `theme_files: { <id>: "manifest/<id>.<hash>.json" }`; each of those files holds the compact theme entry. The mod
// reads text files with readTextFile, which returns at most 1 MiB, so one file per theme keeps every file small.
//
//   assemble(index, readTheme) -> Promise<manifest>: index is the parsed manifest.json, readTheme(rel) returns the
//     file's text (or a Promise of it; rel relative to build/), null when it is missing. The result is the object the
//     build put together before splitting it: every field of the index in its order, `themes` in place of
//     `theme_files`. An old manifest that still holds `themes` (no `theme_files`) comes back unchanged.
//     Rejects with an Error naming the file when a theme file is missing or not JSON.

const HINT = "run tools/clankshire build and install";

export function assemble(index, readTheme) {
  if (!index || typeof index !== "object" || !("theme_files" in index)) return Promise.resolve(index);
  const names = index.theme_files || {};
  const ids = Object.keys(names);
  return Promise.all(ids.map((id) => Promise.resolve(readTheme(names[id])))).then((texts) => {
    const themes = {};
    ids.forEach((id, i) => {
      const rel = names[id];
      if (texts[i] == null) throw new Error(`build/${rel} missing (theme ${id}; ${HINT})`);
      try {
        themes[id] = JSON.parse(texts[i]);
      } catch (e) {
        throw new Error(`build/${rel} is broken (theme ${id}: ${e && e.message ? e.message : e}; ${HINT})`);
      }
    });
    const out = {};
    for (const k of Object.keys(index)) {
      if (k === "theme_files") out.themes = themes;
      else out[k] = index[k];
    }
    return out;
  });
}
