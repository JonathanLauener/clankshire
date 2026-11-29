import { test } from "node:test";
import assert from "node:assert/strict";
import { splitLines, asciiLine, parseLine, MAX_LINE } from "../../mod/clankshire/src/host/net.js";
import { utf8Bytes, utf8Text } from "../../mod/clankshire/src/pure/hmac.js";

const bytes = (s) => utf8Bytes(s);

test("splitLines: whole lines only, a character split across two reads stays whole (F0 utf8)", () => {
  const all = bytes('{"t":"join","name":"Jürg"}\n{"t":"ka"}\n');
  const cut = Array.from(all).indexOf(0xc3) + 1;              // inside the "ü"
  let r = splitLines(new Uint8Array(0), all.slice(0, cut));
  assert.equal(r.lines.length, 0);
  r = splitLines(r.rest, all.slice(cut));
  assert.deepEqual(r.lines.map((l) => utf8Text(l)), ['{"t":"join","name":"Jürg"}', '{"t":"ka"}']);
  assert.equal(r.rest.length, 0);
});

test("splitLines: several lines in one read, a half line kept for the next", () => {
  const r = splitLines(new Uint8Array(0), bytes('a\nb\nc'));
  assert.deepEqual(r.lines.map((l) => utf8Text(l)), ["a", "b"]);
  assert.equal(utf8Text(r.rest), "c");
});

test("splitLines: an endless line is dropped instead of growing", () => {
  const r = splitLines(new Uint8Array(0), new Uint8Array(MAX_LINE + 10).fill(0x78));
  assert.equal(r.rest.length, 0);
  assert.equal(r.lines.length, 0);
});

test("asciiLine: only ASCII, the same object back", () => {
  const o = { t: "hello", name: "Zürich \u{1F3F0}", v: 1 };
  const line = asciiLine(o);
  assert.ok(/^[\x00-\x7e]*$/.test(line), line);
  assert.ok(line.includes("\\u00fc"));
  assert.deepEqual(JSON.parse(line), o);
});

test("parseLine: objects only", () => {
  assert.deepEqual(parseLine(bytes('{"t":"ka"}')), { t: "ka" });
  assert.equal(parseLine(bytes("[1,2]")), null);
  assert.equal(parseLine(bytes("{broken")), null);
  assert.equal(parseLine(bytes("null")), null);
});

test("configure: a new name or character is no new login; host, port, secret or cid are", async () => {
  const { createNet, WELCOME_MS, DEAD_MS } = await import("../../mod/clankshire/src/host/net.js");
  assert.ok(WELCOME_MS < DEAD_MS, "a session without welcome ends before the dead dog would (ka keeps that quiet)");
  const N = createNet({});
  const cfg = (name, char, port = 47810, cid = "c1") => ({ host: "127.0.0.1", port, secret: "s".repeat(32),
    hello: { name, char, cid } });
  N.configure(cfg("Anna", "du"));
  const g = N.gen;
  N.configure(cfg("Anna", "buero_chef"));                 // a theme switch changes the character
  N.configure(cfg("Anna B.", "buero_chef"));
  assert.equal(N.gen, g);
  assert.equal(N.cfg.hello.char, "buero_chef");
  assert.equal(N.cfg.hello.name, "Anna B.");
  N.configure(cfg("Anna B.", "buero_chef", 47811));
  assert.equal(N.gen, g + 1);
  N.configure(cfg("Anna B.", "buero_chef", 47811, "c2"));
  assert.equal(N.gen, g + 2);
  N.configure(null);
  assert.equal(N.cfg, null);
  assert.equal(N.gen, g + 3);
});
