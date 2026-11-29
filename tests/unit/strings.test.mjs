// The texts of the interface in two languages (package I1, Spec 02 §1, Spec 04 §18): strings/en.js and
// strings/de.js have the same keys and the same placeholders per key; strings.js picks the language
// (default English, a missing key falls back to English) and switches the one live table in place.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import en from "../../mod/clankshire/src/strings/en.js";
import de from "../../mod/clankshire/src/strings/de.js";
import S, { setLang, getLang, langOf, merge, keyName, fmt, LANGS, DEFAULT_LANG } from "../../mod/clankshire/src/strings.js";

function plain(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

// Every leaf as [path, value]: nested tables are walked, functions and strings are leaves.
function leaves(t, path = "") {
  const out = [];
  for (const k of Object.keys(t).sort()) {
    const p = path ? `${path}.${k}` : k;
    if (plain(t[k])) out.push(...leaves(t[k], p));
    else out.push([p, t[k]]);
  }
  return out;
}

// A stand-in for any argument: every property and call gives another one, and turned into text it writes its
// path, e.g. "⟦i.camera.x⟧" or "⟦d.getHours()⟧". Truthy, so `a ? x : y` takes x in both languages.
function probe(path) {
  const fn = function () {};
  return new Proxy(fn, {
    get(_, prop) {
      if (prop === Symbol.toPrimitive || prop === "toString" || prop === "valueOf") return () => `⟦${path}⟧`;
      if (typeof prop === "symbol") return undefined;
      return probe(`${path}.${prop}`);
    },
    apply() {
      return probe(`${path}()`);
    },
  });
}

function params(fn) {
  const src = fn.toString();
  const m = src.match(/^\s*(?:function\b[^(]*)?\(([^)]*)\)/) || src.match(/^\s*([A-Za-z_$][\w$]*)\s*=>/);
  return m ? m[1].split(",").map((s) => s.trim().replace(/=.*$/, "").trim()).filter(Boolean) : [];
}

// The placeholders of one text: {name} in a string; for a function its parameters and every argument path that
// ends up in its result (called with probes).
function placeholders(v) {
  if (typeof v === "string") return { names: [...new Set([...v.matchAll(/\{(\w+)\}/g)].map((m) => m[1]))].sort() };
  if (typeof v !== "function") return {};
  const names = params(v);
  const out = JSON.stringify(v(...names.map((n) => probe(n))));
  return { names, used: [...new Set(out.match(/⟦[^⟧]*⟧/g) || [])].sort() };
}

test("en.js and de.js have exactly the same keys", () => {
  const ke = leaves(en).map(([p]) => p);
  const kd = leaves(de).map(([p]) => p);
  assert.deepEqual(ke.filter((k) => !kd.includes(k)), [], "keys only in en.js");
  assert.deepEqual(kd.filter((k) => !ke.includes(k)), [], "keys only in de.js");
  assert.ok(ke.length > 50, `a full table (${ke.length} keys)`);
});

test("every key has the same kind of value and the same placeholders in both languages", () => {
  const d = new Map(leaves(de));
  for (const [p, v] of leaves(en)) {
    const w = d.get(p);
    assert.equal(typeof w, typeof v, `${p}: ${typeof v} in en.js, ${typeof w} in de.js`);
    if (typeof v === "string") assert.ok(v.trim() && w.trim(), `${p}: empty text`);
    if (typeof v === "number") assert.equal(w, v, `${p}: a number (not a text) is the same in both`);
    assert.deepEqual(placeholders(w), placeholders(v), `${p}: placeholders`);
  }
});

test("the placeholder check sees parameters and the arguments a text uses", () => {
  assert.deepEqual(placeholders("{name} needs you"), { names: ["name"] });
  assert.deepEqual(placeholders((n) => `${n} errors`), { names: ["n"], used: ["⟦n⟧"] });
  assert.deepEqual(placeholders((a, b) => `${a}`), { names: ["a", "b"], used: ["⟦a⟧"] }, "an unused parameter is seen");
  assert.notDeepEqual(placeholders((a, b) => `${a}`), placeholders((a, b) => `${a} ${b}`));
  assert.deepEqual(placeholders(en.clock).used, ["⟦d.getHours()⟧", "⟦d.getMinutes()⟧"]);
  assert.equal(placeholders(en.debugLines).used.length, 10, "debugLines: N, scale, how, zoom, map, camera x/y, figures, renders, errors");
});

test("the tables are what they claim: English is not German", () => {
  assert.equal(en.pauseItems.resume, "Resume");
  assert.equal(de.pauseItems.resume, "Weiter");
  assert.equal(en.helpTitle, "Help");
  assert.equal(de.helpTitle, "Hilfe");
  assert.equal(en.hints.figure, "Talk");
  assert.equal(de.hints.figure, "ansprechen");
  const same = leaves(en).filter(([p, v]) => typeof v === "string" && /[a-z]{3}/.test(v) && v === new Map(leaves(de)).get(p));
  // Words that are the same in both languages (names, symbols, "Filter", "Pause", "Enter", "Terminal", the language
  // names "English"/"Deutsch", "Super", …) are few.
  assert.ok(same.length <= 10, `same text in both: ${same.map(([p]) => p).join(", ")}`);
});

test("no umlauts and no typical German words in en.js", () => {
  for (const [p, v] of leaves(en)) {
    const text = typeof v === "function" ? JSON.stringify(v(...params(v).map((n) => probe(n)))) : String(v);
    assert.ok(!/[äöüÄÖÜß„“]/.test(text), `${p}: ${text}`);
    assert.ok(!/\b(und|oder|der|die|das|nicht|keine?|Fehler|Figur|Taste|zur|nach|wartet|fertig)\b/.test(text), `${p}: ${text}`);
  }
});

test("strings.js: English by default, de on request, anything else English", () => {
  assert.equal(DEFAULT_LANG, "en");
  assert.deepEqual(Object.keys(LANGS).sort(), ["de", "en"]);
  assert.equal(langOf(undefined), "en");
  assert.equal(langOf("de"), "de");
  assert.equal(langOf("fr"), "en");
  assert.equal(langOf(""), "en");
  assert.equal(langOf("constructor"), "en");
  assert.equal(getLang(), "en");
  assert.equal(S.pauseItems.resume, "Resume");
});

test("setLang switches the one live table in place (holders of S see the new language)", () => {
  const held = S;                          // e.g. view.strings, ctx.strings, r.strings
  try {
    assert.equal(setLang("de"), true);
    assert.equal(getLang(), "de");
    assert.equal(held.pauseItems.resume, "Weiter");
    assert.equal(held.pauseItems.movement(held.movementNames.free), "Bewegung: Frei");
    assert.equal(held.counter(3, 1, 2), "3 arbeiten · 1 wartet · 2 fertig");
    assert.equal(setLang("de"), false, "no change");
    assert.equal(setLang("xx"), true, "unknown: English");
    assert.equal(getLang(), "en");
    assert.equal(held.pauseItems.resume, "Resume");
    assert.equal(held.counter(3, 1, 2), "3 working · 1 waiting · 2 done");
    assert.deepEqual(leaves(held).map(([p]) => p), leaves(en).map(([p]) => p), "every key present after switching");
  } finally {
    setLang("en");
  }
});

test("a key missing in a language falls back to English, key by key (nested tables too)", () => {
  const base = { a: "A", b: (n) => `${n} B`, t: { x: "X", y: "Y" } };
  const m = merge(base, { a: "Ä", t: { y: "Ü" } });
  assert.equal(m.a, "Ä");
  assert.equal(m.b(1), "1 B");
  assert.deepEqual(m.t, { x: "X", y: "Ü" });
  assert.deepEqual(base, { a: "A", b: base.b, t: { x: "X", y: "Y" } }, "base unchanged");
  assert.equal(merge(base, {}).t === base.t, true);
});

// Every label next to a key in a key hint (skin.keyHint: "[E] Talk", "[Esc] Back").
function keyHintLabels(t) {
  return [...Object.entries(t.hints).map(([k, v]) => [`hints.${k}`, v]),
    ...["keyClose", "keyChange", "keySelect", "keyConfirm", "keyBack"].map((k) => [k, t[k]])];
}

test("key hint labels: never the name of a key, and in English all written the same way", () => {
  for (const [lang, t] of Object.entries({ en, de })) {
    const names = Object.values(t.keyNames).map((n) => n.toLowerCase());
    for (const [p, v] of keyHintLabels(t)) {
      assert.ok(!names.includes(v.toLowerCase()), `${lang} ${p}: "${v}" reads like a key ("[E] ${v}")`);
    }
  }
  for (const [p, v] of keyHintLabels(en)) assert.match(v, /^[A-Z]/, `en ${p}: "${v}" capitalised like the others`);
});

test("keyName: the key as the user reads it, in the current language (HUD and help)", () => {
  try {
    assert.equal(keyName("space"), "Space");
    assert.equal(keyName("escape"), "Esc");
    assert.equal(keyName("e"), "E", "one letter: capital");
    assert.equal(keyName("E"), "E", "already a label (input.js keyLabel)");
    assert.equal(keyName("f1"), "F1");
    assert.equal(keyName("pageup"), "pageup", "unknown name: as it is");
    assert.equal(keyName("constructor"), "constructor", "no inherited property as a name");
    setLang("de");
    assert.equal(keyName("space"), "Leertaste", "the live table: switched with the language");
    assert.equal(keyName("shift"), "Umschalt");
    assert.equal(keyName("space", en), "Space", "an explicit table");
  } finally {
    setLang("en");
  }
});

test("fmt fills {name} placeholders (Spec 04 §18) and leaves unknown ones and non-texts alone", () => {
  assert.equal(fmt("{name} needs you", { name: "Mira" }), "Mira needs you");
  assert.equal(fmt("{a} · {b} · {a}", { a: 1, b: 0 }), "1 · 0 · 1");
  assert.equal(fmt("{name} needs you", {}), "{name} needs you");
  assert.equal(fmt("{name} needs you", { name: null }), "{name} needs you");
  assert.equal(fmt("{toString}", {}), "{toString}", "no inherited property");
  assert.equal(fmt("no placeholder"), "no placeholder");
  const f = (n) => `${n}`;
  assert.equal(fmt(f, { n: 1 }), f, "a function text is returned as it is");
});

test("no module under mod/clankshire/ imports the old strings.de.js or a language table directly", () => {
  const root = fileURLToPath(new URL("../../mod/clankshire/", import.meta.url));
  const files = [];
  const walk = (dir) => {
    for (const e of readdirSync(dir, { withFileTypes: true })) {
      if (e.isDirectory()) walk(dir + e.name + "/");
      else if (e.name.endsWith(".js")) files.push(dir + e.name);
    }
  };
  walk(root);
  for (const f of files) {
    if (f.endsWith("/src/strings.js")) continue;
    const c = readFileSync(f, "utf8");
    assert.ok(!/from\s+["'][^"']*strings\.de\.js["']/.test(c), `${f} imports strings.de.js`);
    assert.ok(!/from\s+["'][^"']*strings\/(en|de)\.js["']/.test(c), `${f} imports a language table: use strings.js`);
    assert.ok(!/keyHint\(\s*["'`]/.test(c), `${f}: a key name written into a key hint; take it from S.keyNames`);
  }
});
