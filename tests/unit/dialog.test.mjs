// Logic of the dialog view (package B3, Spec 04 §5, Spec 03 §5–§7): situation, options, menu, keys, history file,
// Markdown as plain text, pages.
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  situation, boxOptions, menuItems, keymap, actionOf, KEYS, safeId, parseHistory, historyEntries, markdownBlocks,
  wrapBlocks, paginate, bookOf, stepPage, composeText, charUnits, floatLift, nineSlice, MIN_TILE,
} from "../../mod/clankshire/src/pure/dialog.js";

const ag = (o) => Object.assign({ address: "t1", id: "t1", status: "idle", kind: null, msg: null, starting: false, turn: 1 }, o);

test("situation: every state of an agent, residents and the leader", () => {
  assert.equal(situation(null, { charId: "mira" }, "edda").kind, "resident");
  assert.equal(situation(null, { charId: "edda" }, "edda").kind, "leader");
  assert.equal(situation(ag({ starting: true, status: "idle" })).kind, "starting");
  assert.equal(situation(ag({ status: "working" })).kind, "working");
  const bash = situation(ag({ status: "blocked", kind: "permission", msg: "approve Bash: npm test" }));
  assert.deepEqual([bash.kind, bash.prompt, bash.quick, bash.detail], ["permission", "bash", true, "npm test"]);
  assert.equal(situation(ag({ status: "blocked", kind: "permission", msg: "approve Update: /a/b.py" })).quick, true);
  assert.equal(situation(ag({ status: "blocked", kind: "permission", msg: "approve Write: /a/c.py" })).quick, true);
  const plan = situation(ag({ status: "blocked", kind: "permission", msg: "approve plan" }));
  assert.deepEqual([plan.kind, plan.quick], ["plan", false]);
  const q = situation(ag({ status: "blocked", kind: "question", msg: "answer: Welche Farbe? (Rot · Grün · Blau)" }));
  assert.deepEqual([q.kind, q.question, q.choices], ["question", "Welche Farbe?", ["Rot", "Grün", "Blau"]]);
  assert.equal(situation(ag({ status: "blocked", kind: "auth", msg: "auth: please log in" })).kind, "auth");
  assert.equal(situation(ag({ status: "blocked", kind: "permission", msg: "something new" })).kind, "blocked");
  const err = situation(ag({ status: "error", msg: "API Error: overloaded" }));
  assert.deepEqual([err.kind, err.detail], ["error", "API Error: overloaded"]);
  assert.equal(situation(ag({ status: "done" })).kind, "done");
  assert.equal(situation(ag({ status: "idle" })).kind, "idle");
});

test("options in the box: quick answers only for Bash and file changes, never 'Yes, always'; the rest in the terminal", () => {
  assert.deepEqual(boxOptions(situation(ag({ status: "blocked", kind: "permission", msg: "approve Bash: ls" }))), ["yes", "no", "terminal"]);
  for (const msg of ["approve plan", "answer: Farbe? (A · B)", "auth: login", "weird"]) {
    const kind = msg.startsWith("answer") ? "question" : msg.startsWith("auth") ? "auth" : "permission";
    assert.deepEqual(boxOptions(situation(ag({ status: "blocked", kind, msg }))), ["terminal"], msg);
  }
  assert.deepEqual(boxOptions(situation(ag({ starting: true }))), ["terminal"]);
  for (const st of ["working", "done", "idle", "error"]) assert.deepEqual(boxOptions(situation(ag({ status: st }))), [], st);
  assert.deepEqual(boxOptions(situation(null, {}, null)), [], "residents: the text field (a new task)");
});

test("action menu: terminal, interrupt while it works or waits, read when done, dismiss, follow (C1)", () => {
  assert.deepEqual(menuItems(ag({ status: "working" })), ["terminal", "interrupt", "dismiss", "follow"]);
  assert.deepEqual(menuItems(ag({ status: "blocked" })), ["terminal", "interrupt", "dismiss", "follow"]);
  assert.deepEqual(menuItems(ag({ status: "done" })), ["terminal", "seen", "dismiss", "follow"]);
  assert.deepEqual(menuItems(ag({ status: "idle" }), { following: true }), ["terminal", "dismiss", "unfollow"]);
  // C1: a resident without agent gets a task through the command menu, the leader is talked to or gives commands
  assert.deepEqual(menuItems(null), ["order", "follow"]);
  assert.deepEqual(menuItems(null, { leader: true }), ["talk", "commands", "follow"]);
  assert.deepEqual(menuItems(ag({ status: "working" }), { leader: true, following: true }),
    ["terminal", "interrupt", "dismiss", "commands", "unfollow"]);
});

test("keys of the dialog view: defaults, client.json overrides by action, Esc is never an action", () => {
  const m = keymap(null);
  assert.equal(actionOf(m, "enter"), "dialog_send");
  assert.equal(actionOf(m, "shift-enter"), "dialog_newline");
  assert.equal(actionOf(m, "alt-enter"), "dialog_newline");   // K1: Shift and Enter are both under the right thumb
  assert.equal(actionOf(m, "ctrl-r"), "dialog_page_up");
  assert.equal(actionOf(m, "ctrl-f"), "dialog_page_down");
  assert.equal(actionOf(m, "ctrl-w"), "dialog_up");
  assert.equal(actionOf(m, "pageup"), null, "no PgUp on the user's keyboard (K1)");
  assert.equal(actionOf(m, "ctrl-t"), "dialog_terminal");
  assert.equal(actionOf(m, "tab"), "dialog_menu");
  assert.equal(actionOf(m, "ctrl-g"), "dialog_help");
  assert.equal(actionOf(m, "escape"), null);
  assert.equal(actionOf(m, "a"), null, "letters go into the text field");
  const o = keymap({ dialog_terminal: "ctrl-y", walk: ["x"], dialog_help: ["F2", 3] });
  assert.equal(actionOf(o, "ctrl-y"), "dialog_terminal");
  assert.equal(actionOf(o, "ctrl-t"), null);
  assert.deepEqual(o.dialog_help, ["f2"]);
  assert.ok(!("walk" in o));
  assert.deepEqual(KEYS.dialog_send, ["enter"], "the defaults stay untouched");
});

test("history file: one JSON line per entry, the running session, lines being written are skipped", () => {
  assert.equal(safeId("clankshire-b3"), "clankshire-b3");
  assert.equal(safeId("a/b c"), "a_b_c");
  assert.equal(safeId(".."), "_");
  const lines = [
    { ts: 1, session: "old", role: "user", text: "alt" },
    { ts: 2, session: "old", role: "agent", text: "alte Antwort" },
    { ts: 3, session: "s2", role: "user", text: 'Frage mit "Zitat"\nund Zeile' },
    { ts: 4, session: "s2", role: "agent", text: "Antwort ä 🏰" },
  ].map((x) => JSON.stringify(x));
  const r = parseHistory(lines.join("\n") + "\n" + '{"ts":5,"session":"s2","role":"agent","text":"halb');
  assert.equal(r.session, "s2");
  assert.deepEqual(r.entries.map((e) => [e.role, e.text]), [["user", 'Frage mit "Zitat"\nund Zeile'], ["agent", "Antwort ä 🏰"]]);
  assert.equal(r.bad, 1);
  assert.equal(r.total, 4);
  assert.deepEqual(parseHistory("").entries, []);
  assert.deepEqual(parseHistory(null).session, null);
  assert.equal(parseHistory('{"role":"x","text":"a"}\n[1]\n{"role":"user","text":5}').bad, 3);
  const f = historyEntries([{ role: "user", text: "a" }, { role: "agent", text: "b", session: "x" }, null, { role: "agent" }]);
  assert.deepEqual(f.entries.map((e) => e.text), ["b"], "the session of the newest entry");
});

test("Markdown as plain text: emphasis, inline code, headings, links, lists, quotes; code blocks stay code", () => {
  const md = "# Ergebnis\n\nDas ist **fett**, *kursiv*, `code` und [Doku](https://x.y).\n- Punkt eins\n* Punkt zwei\n"
    + "- [x] erledigt\n> zitiert\n\n```js\nconst a_b = 1;  \n  if (x) {}\n```\nsnake_case_name bleibt.\n---\n";
  const b = markdownBlocks(md);
  assert.deepEqual(b.map((x) => x.text), ["Ergebnis", "", "Das ist fett, kursiv, code und Doku (https://x.y).", "• Punkt eins",
    "• Punkt zwei", "☑ erledigt", "│ zitiert", "", "const a_b = 1;  ", "  if (x) {}", "snake_case_name bleibt.", "———"]);
  assert.deepEqual(b.map((x) => x.code), [false, false, false, false, false, false, false, false, true, true, false, false]);
  assert.deepEqual(markdownBlocks("~~~\nx\n~~~").map((x) => [x.text, x.code]), [["x", true]]);
  assert.deepEqual(markdownBlocks("```\nunclosed"), [{ text: "unclosed", code: true }], "an open fence runs to the end");
  assert.deepEqual(markdownBlocks(""), []);
});

test("wrapping: words greedily into the width, long words cut, code cut at its columns", () => {
  assert.ok(charUnits("W") > charUnits("a") && charUnits("a") > charUnits("i"));
  const w = wrapBlocks([{ text: "eins zwei drei vier fünf sechs", code: false }], { width: 10, codeCols: 8 });
  assert.ok(w.length > 1);
  for (const l of w) assert.ok([...l.text].reduce((s, ch) => s + charUnits(ch), 0) <= 10 + 1e-9, l.text);
  assert.equal(w.map((l) => l.text).join(" "), "eins zwei drei vier fünf sechs");
  const long = wrapBlocks([{ text: "x".repeat(40), code: false }], { width: 10, codeCols: 8 });
  assert.equal(long.map((l) => l.text).join(""), "x".repeat(40));
  const code = wrapBlocks([{ text: "0123456789abcdef", code: true }, { text: "", code: true }], { width: 10, codeCols: 8 });
  assert.deepEqual(code.map((l) => [l.text, l.code]), [["01234567", true], ["89abcdef", true], ["", true]]);
  assert.deepEqual(wrapBlocks([{ text: "  eingerückt", code: false }], { width: 40 })[0].text, "  eingerückt", "indent kept");
});

test("pages: rows per page, at least one, no page starts with an empty line; a book over the entries", () => {
  const text = Array.from({ length: 23 }, (_, i) => `Zeile ${i + 1}`).join("\n");
  const pages = paginate(text, { width: 40, codeCols: 40, rows: 5 });
  assert.equal(pages.length, 5);
  assert.deepEqual(pages[0].map((l) => l.text), ["Zeile 1", "Zeile 2", "Zeile 3", "Zeile 4", "Zeile 5"]);
  assert.deepEqual(pages[4].map((l) => l.text), ["Zeile 21", "Zeile 22", "Zeile 23"]);
  assert.deepEqual(paginate("", { rows: 4 }), [[]]);
  const gap = paginate("a\nb\n\nc", { width: 40, rows: 2 });
  assert.deepEqual(gap.map((p) => p.map((l) => l.text)), [["a", "b"], ["c"]]);
  const book = bookOf([{ role: "user", text: "Frage" }, { role: "agent", text: text }, { role: "user", text: "noch" }],
    { width: 40, codeCols: 40, rows: 5 });
  assert.deepEqual(book.map((e) => [e.role, e.pages.length]), [["user", 1], ["agent", 5], ["user", 1]]);
  // forward over every page of every entry and back again
  let at = { entry: 0, page: 0 };
  const seen = [JSON.stringify(at)];
  for (;;) {
    const n = stepPage(book, at, 1);
    if (n.entry === at.entry && n.page === at.page) break;
    at = n;
    seen.push(JSON.stringify(at));
  }
  assert.equal(seen.length, 7);
  assert.deepEqual(at, { entry: 2, page: 0 });
  for (let i = 0; i < 6; i++) at = stepPage(book, at, -1);
  assert.deepEqual(at, { entry: 0, page: 0 });
  assert.deepEqual(stepPage(book, at, -1), { entry: 0, page: 0 }, "the start stays");
  assert.deepEqual(stepPage(book, { entry: 2, page: 0 }, -1), { entry: 1, page: 4 }, "back into the last page of the reply before");
  assert.deepEqual(stepPage([], null, 1), { entry: 0, page: 0 });
});

test("the message: committed lines and the field, joined by line breaks, trailing empty lines dropped", () => {
  assert.equal(composeText(["Zeile 1", "Zeile 2"], "Zeile 3"), "Zeile 1\nZeile 2\nZeile 3");
  assert.equal(composeText(["Sag \"Hallo\"", ""], ""), "Sag \"Hallo\"");
  assert.equal(composeText([], "  "), "");
  assert.equal(composeText([], "äöü"), "äöü");
  assert.equal(composeText(["", "b"], ""), "\nb");
});

test("wrapping with a least width per character (a monospaced font: 0.6 em), never wider than the line", () => {
  const text = "a.b,c i l ! ; : " + "x ".repeat(30);
  const lines = wrapBlocks([{ text, code: false }], { width: 12, codeCols: 20, minEm: 0.6 });
  for (const l of lines) assert.ok([...l.text].length * 0.6 <= 12 + 1e-9, l.text);
  const loose = wrapBlocks([{ text: ". . . . . . . . . . . . . . . . . . . .", code: false }], { width: 6, codeCols: 20 });
  const tight = wrapBlocks([{ text: ". . . . . . . . . . . . . . . . . . . .", code: false }], { width: 6, codeCols: 20, minEm: 0.6 });
  assert.ok(tight.length > loose.length, "narrow characters count 0.6 em each");
});

test("floating: whole device pixels, at most px, 2·px changes per period, 0 when off", () => {
  const seen = [];
  for (let t = 0; t < 2000; t += 125) seen.push(floatLift(t, 2000, 2));
  assert.deepEqual([Math.min(...seen), Math.max(...seen)], [0, 2]);
  let changes = 0;
  for (let i = 1; i < seen.length; i++) if (seen[i] !== seen[i - 1]) changes++;
  assert.ok(changes <= 4, `${changes} changes`);
  assert.equal(floatLift(1000, 2000, 2), 2, "the top in the middle of the period");
  assert.deepEqual([floatLift(500, 0, 2), floatLift(500, 2000, 0), floatLift(NaN, 2000, 2)], [0, 0, 0]);
});

test("nine parts of a frame: corners fixed, edges and middle repeated, the whole target covered once", () => {
  const o = { size: [24, 16], border: [4, 3, 5, 2], k: 2, w: 101, h: 57 };
  const P = nineSlice(o);
  assert.ok(P && P.length > 9);
  // every device pixel of the target is covered by exactly one piece
  const cover = new Uint8Array(o.w * o.h);
  for (const p of P) {
    assert.ok(p.w > 0 && p.h > 0 && p.x >= 0 && p.y >= 0 && p.x + p.w <= o.w && p.y + p.h <= o.h, JSON.stringify(p));
    for (let y = p.y; y < p.y + p.h; y++) for (let x = p.x; x < p.x + p.w; x++) cover[y * o.w + x]++;
  }
  assert.ok(cover.every((n) => n === 1), "covered once");
  // the corners show the picture's corners 1:1 (the picture at k, not shifted, not scaled)
  const tl = P.find((p) => p.x === 0 && p.y === 0);
  assert.deepEqual(tl, { x: 0, y: 0, w: 8, h: 6, ox: 0, oy: 0, sw: 48, sh: 32 });
  const br = P.find((p) => p.x === o.w - 10 && p.y === o.h - 4);
  assert.deepEqual(br, { x: 91, y: 53, w: 10, h: 4, ox: -38, oy: -28, sw: 48, sh: 32 });
  // the top edge repeats the picture's top edge (source x 8..38) from x = 8 on
  const top = P.filter((p) => p.y === 0 && p.x >= 8 && p.x < o.w - 10).sort((a, b) => a.x - b.x);
  assert.deepEqual(top.map((p) => [p.x, p.w, p.ox]), [[8, 30, -8], [38, 30, -38 + 30], [68, 23, -68 + 60]].map(([x, w]) => [x, w, -8]));
  // a part thinner than MIN_TILE is stretched (one piece over the span, the picture scaled along that axis)
  const thin = nineSlice({ size: [9, 9], border: [4, 4, 4, 4], k: 1, w: 40, h: 40 });
  const mid = thin.filter((p) => p.x === 4 && p.y === 4);
  assert.equal(mid.length, 1);
  assert.deepEqual([mid[0].w, mid[0].h, mid[0].sw, mid[0].sh], [32, 32, 9 * 32, 9 * 32]);
  assert.ok(1 < MIN_TILE);
  // no frame for a target smaller than its borders, or without a middle
  assert.equal(nineSlice({ size: [8, 8], border: [4, 4, 4, 4], k: 1, w: 30, h: 30 }), null);
  assert.equal(nineSlice({ size: [24, 16], border: [4, 3, 5, 2], k: 2, w: 10, h: 57 }), null);
  assert.equal(nineSlice(null), null);
});
