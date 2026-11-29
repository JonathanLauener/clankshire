import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { parsePrompt, buildNotices, quickAnswer, noticeKind, clipMiddle, noticeView, nextPick, answerBlock, soundKey,
  FRESH_MS, TOP_MS, SERIES_MS, DONE_HIDE_MS } from "../../mod/clankshire/src/pure/notices.js";
import { normalizeAgents } from "../../mod/clankshire/src/pure/model.js";
import { agent, testfeld, zelt } from "./helpers.mjs";
import { createWorld, makeFigure, addFigure, mapOf, placePlayer } from "../../mod/clankshire/src/state.js";
import { besideTile, faceTo, teleportPlan, doorToward, standTile, figureOf, agentName } from "../../mod/clankshire/src/teleport.js";

const DUMPS = fileURLToPath(new URL("../../spike/s3/dumps/", import.meta.url));
// A title table of the test's own (the interface passes none: it looks titles up when it draws, strings noticeTitles).
const T = { bash: "Bash ausführen?", update: "Datei ändern?", write: "Datei schreiben?", plan: "Plan freigeben?", answer: "Frage" };

test("parsePrompt: every known form of Spec 03 §7", () => {
  assert.deepEqual(parsePrompt({ msg: "approve Bash: rm -rf x" }, T),
    { kind: "bash", title: "Bash ausführen?", detail: "rm -rf x", options: [] });
  assert.deepEqual(parsePrompt({ msg: "approve Update: /home/user/a.txt" }, T),
    { kind: "update", title: "Datei ändern?", detail: "/home/user/a.txt", options: [] });
  assert.deepEqual(parsePrompt({ msg: "approve Write: /tmp/neu.txt" }, T),
    { kind: "write", title: "Datei schreiben?", detail: "/tmp/neu.txt", options: [] });
  assert.deepEqual(parsePrompt({ msg: "approve plan" }, T),
    { kind: "plan", title: "Plan freigeben?", detail: null, options: [] });
  assert.deepEqual(parsePrompt({ msg: "answer: Welche Farbe magst du? (Rot · Grün · Blau)" }, T),
    { kind: "answer", title: "Frage", detail: "Welche Farbe magst du?", options: ["Rot", "Grün", "Blau"] });
  // Without a table no title at all (no built-in language).
  assert.deepEqual(parsePrompt({ msg: "approve Bash: rm -rf x" }),
    { kind: "bash", title: null, detail: "rm -rf x", options: [] });
  assert.equal(parsePrompt({ msg: "answer: Wer?" }).title, null);
});

test("parsePrompt: edge cases of the forms", () => {
  assert.deepEqual(parsePrompt("approve Bash: echo 'a (b) · c'").detail, "echo 'a (b) · c'", "string input");
  assert.equal(parsePrompt({ msg: "approve Bash: " }).detail, "");
  assert.deepEqual(parsePrompt({ msg: "answer: Was ist (x) genau? (Ja · Nein)" }, T),
    { kind: "answer", title: "Frage", detail: "Was ist (x) genau?", options: ["Ja", "Nein"] });
  assert.deepEqual(parsePrompt({ msg: "answer: Was meinst du (siehe oben)" }, T),
    { kind: "answer", title: "Frage", detail: "Was meinst du (siehe oben)", options: [] }, "no · : no options");
  assert.deepEqual(parsePrompt({ msg: "answer: Wie weiter?" }).options, []);
  assert.deepEqual(parsePrompt({ msg: "answer: A? (x (y) · z)" }).options, ["x (y)", "z"]);
  assert.equal(parsePrompt({ msg: "approve planning: x" }).kind, null, "only exactly 'approve plan'");
  assert.equal(parsePrompt({ msg: "approve Bash:x" }).kind, null);
  const custom = parsePrompt({ msg: "approve Bash: ls" }, { bash: "Befehl?" });
  assert.equal(custom.title, "Befehl?");
  assert.equal(parsePrompt({ msg: "approve plan" }, { bash: "Befehl?" }).title, null, "a key the table lacks: null");
});

test("parsePrompt: unknown gives kind null and only the raw text", () => {
  assert.deepEqual(parsePrompt({ msg: "approve WebFetch: https://x" }),
    { kind: null, title: null, detail: "approve WebFetch: https://x", options: [] });
  assert.deepEqual(parsePrompt({ msg: "There's an issue" }), { kind: null, title: null, detail: "There's an issue", options: [] });
  assert.deepEqual(parsePrompt({ state: "done" }), { kind: null, title: null, detail: null, options: [] });
  assert.deepEqual(parsePrompt(null), { kind: null, title: null, detail: null, options: [] });
});

test("parsePrompt and quickAnswer on the real snapshots", () => {
  const expect = {
    "blocked-permission-bash": ["bash", true],
    "blocked-permission-edit": ["update", true],
    "blocked-permission-write": ["write", true],
    "blocked-permission-hook-waiting": ["bash", true],
    "blocked-plan": ["plan", false],
    "blocked-question": ["answer", false],
    "blocked-question-multi": ["answer", false],
  };
  for (const f of readdirSync(DUMPS).filter((n) => n.startsWith("blocked"))) {
    const name = f.slice(0, -5);
    const d = JSON.parse(readFileSync(DUMPS + f, "utf8"));
    const t = d.terminals.find((x) => x.address === d.subject);
    assert.equal(parsePrompt(t.report).kind, expect[name][0], name);
    const a = normalizeAgents({ terminals: d.terminals, spaces: d.spaces, client: null, now: d.captured_ms, prev: null })
      .find((x) => x.address === d.subject);
    assert.equal(quickAnswer(a), expect[name][1], name);
  }
  assert.equal(quickAnswer(agent({ status: "working", kind: null, msg: "approve Bash: ls" })), false);
  assert.equal(quickAnswer(agent({ status: "blocked", kind: "question", msg: "approve Bash: ls" })), false);
  assert.equal(quickAnswer(null), false);
});

function blocked(n, kind, msg, statusMs, over) {
  return agent(Object.assign({ id: "t" + n, address: "t" + n, status: "blocked", kind, msg, statusMs }, over || {}));
}

test("buildNotices: order by kind, then age", () => {
  const agents = [
    agent({ id: "t1", address: "t1", status: "done", statusMs: 10, last: "Fertig." }),
    blocked(2, "question", "answer: A? (x · y)", 50),
    agent({ id: "t3", address: "t3", status: "error", statusMs: 5, msg: "kaputt" }),
    blocked(4, "permission", "approve Bash: ls", 300),
    blocked(5, "auth", "login", 1),
    blocked(6, "permission", "approve Write: /x", 200),
    agent({ id: "t7", address: "t7", status: "working" }),
    agent({ id: "t8", address: "t8", status: "idle" }),
    blocked(9, "question", "answer: B?", 20),
  ];
  const n = buildNotices(agents, null, 1000);
  assert.deepEqual(n.map((x) => x.id), ["t6", "t4", "t9", "t2", "t5", "t3", "t1"]);
  assert.deepEqual(n.map((x) => x.kind), ["permission", "permission", "question", "question", "auth", "error", "done"]);
  const t6 = n[0];
  assert.equal(t6.title, null, "no title kept in the notice");
  assert.equal(t6.detail, "/x");
  assert.equal(t6.quick, true);
  assert.equal(t6.prompt, "write");
  assert.equal(t6.since, 200);
  assert.equal(t6.created, 1000);
  assert.equal(t6.rev, 0);
  assert.deepEqual(n.find((x) => x.id === "t2").options, ["x", "y"]);
  assert.equal(n.find((x) => x.id === "t3").detail, "kaputt");
  assert.equal(n.find((x) => x.id === "t1").detail, "Fertig.");
  // Equal age: address order.
  const eq = buildNotices([blocked(10, "permission", "approve plan", 7), blocked(2, "permission", "approve plan", 7)], null, 0);
  assert.deepEqual(eq.map((x) => x.id), ["t2", "t10"]);
});

test("buildNotices: one notice per agent, updated in place", () => {
  const a1 = blocked(1, "permission", "approve Bash: ls", 100);
  const first = buildNotices([a1, a1], null, 1000);
  assert.equal(first.length, 1, "never two notices for one agent");
  first[0].sent = 1200; // a field the UI adds
  const same = buildNotices([a1], first, 2000);
  assert.equal(same.length, 1);
  assert.equal(same[0].rev, 0);
  assert.equal(same[0].updated, 1000);
  assert.equal(same[0].created, 1000);
  assert.equal(same[0].sent, 1200, "UI fields stay");
  const changed = buildNotices([blocked(1, "question", "answer: Wer? (A · B)", 100)], same, 3000);
  assert.equal(changed.length, 1);
  assert.equal(changed[0].id, "t1");
  assert.equal(changed[0].kind, "question");
  assert.equal(changed[0].rev, 1);
  assert.equal(changed[0].updated, 3000);
  assert.equal(changed[0].created, 3000, "a new kind is a new notice: created starts again");
  assert.equal(changed[0].quick, false);
  assert.notEqual(changed[0], same[0], "a new object, the old one is not changed");
  assert.equal(same[0].kind, "permission");
});

test("buildNotices: notices disappear when the agent goes on or is gone", () => {
  const a1 = blocked(1, "permission", "approve Bash: ls", 100);
  const a2 = agent({ id: "t2", address: "t2", status: "done", statusMs: 50 });
  const n1 = buildNotices([a1, a2], null, 1000);
  assert.equal(n1.length, 2);
  const n2 = buildNotices([Object.assign({}, a1, { status: "working", kind: null }), a2], n1, 2000);
  assert.deepEqual(n2.map((x) => x.id), ["t2"]);
  const n3 = buildNotices([Object.assign({}, a2, { status: "idle" })], n2, 3000);
  assert.deepEqual(n3, [], "seen: idle");
  const n4 = buildNotices([], n1, 4000);
  assert.deepEqual(n4, [], "agents gone");
  // Back to blocked later: a fresh notice.
  const n5 = buildNotices([blocked(1, "permission", "approve Bash: ls", 5000)], n2, 5000);
  assert.equal(n5[0].created, 5000);
  assert.equal(n5[0].rev, 0);
});

test("buildNotices: a confirmation that turns into done in place is shown as done for the full time", () => {
  const p = buildNotices([blocked(1, "permission", "approve Bash: ls", 100)], null, 1000);
  const later = buildNotices([blocked(1, "permission", "approve Bash: ls", 100)], p, 22000);
  assert.equal(later[0].created, 1000, "the same kind keeps created");
  const done = buildNotices([agent({ id: "t1", address: "t1", status: "done", statusMs: 22100, turn: 2 })], later, 22100);
  assert.equal(done[0].kind, "done");
  assert.equal(done[0].created, 22100);
  assert.deepEqual(noticeView(done, { now: 22100 }).shown.map((n) => n.id), ["t1"], "done in view at once");
  assert.deepEqual(noticeView(done, { now: 22100 + DONE_HIDE_MS - 1 }).shown.map((n) => n.id), ["t1"]);
  assert.deepEqual(noticeView(done, { now: 22100 + DONE_HIDE_MS }).shown, [], "hidden after DONE_HIDE_MS");
});

test("buildNotices: notices without agent (app toasts) stay until `until`", () => {
  const toast = { id: "toast-1", agent: null, kind: "message", detail: "Layout changed elsewhere", until: 8000, created: 0 };
  const n = buildNotices([blocked(1, "permission", "approve plan", 1)], [toast], 5000);
  assert.deepEqual(n.map((x) => x.id), ["t1", "toast-1"]);
  assert.deepEqual(buildNotices([], [toast], 8000), []);
});

test("noticeKind", () => {
  assert.equal(noticeKind(agent({ status: "blocked", kind: null })), "permission");
  assert.equal(noticeKind(agent({ status: "blocked", kind: "auth" })), "auth");
  assert.equal(noticeKind(agent({ status: "working" })), null);
  assert.equal(noticeKind(agent({ status: "idle" })), null);
  assert.equal(noticeKind(null), null);
});

test("buildNotices on a real snapshot", () => {
  const d = JSON.parse(readFileSync(DUMPS + "blocked-permission-hook-waiting.json", "utf8"));
  const agents = normalizeAgents({ terminals: d.terminals, spaces: d.spaces, client: { shared_core: "self" }, now: d.captured_ms, prev: null });
  const n = buildNotices(agents, null, d.captured_ms);
  assert.deepEqual(n.map((x) => [x.id, x.kind]), [["t12", "permission"], ["t8", "done"], ["t11", "done"]]);
  assert.equal(n[0].title, null);
  assert.equal(n[0].prompt, "bash");
  assert.equal(n[0].detail, "touch perm1.txt");
  assert.equal(n[0].char, "wache");
  assert.equal(n[1].detail, "Hallo!");
});

test("clipMiddle keeps the start and the end of a long command", () => {
  assert.equal(clipMiddle("npm test", 20), "npm test");
  const long = "rm -rf /home/user/projects/very/long/path/that/goes/on/and/on --force";
  const c = clipMiddle(long, 21);
  assert.equal(Array.from(c).length, 21);
  assert.ok(c.startsWith("rm -rf /ho") && c.endsWith("--force") && c.includes("…"), c);
  assert.equal(clipMiddle(null, 10), null);
  assert.equal(Array.from(clipMiddle("äöüäöüäöüäöü", 5)).length, 5, "code points, not bytes");
});

function six(now) {
  return buildNotices([1, 2, 3, 4, 5, 6].map((i) => blocked(i, "permission", "approve Bash: ls " + i, i * 10)), null, now);
}

test("noticeView: at most four, + n more, N turns the list", () => {
  const list = six(1000);
  const v = noticeView(list, { now: 1000 });
  assert.deepEqual(v.shown.map((n) => n.id), ["t1", "t2", "t3", "t4"]);
  assert.equal(v.more, 2);
  assert.equal(v.top.id, "t1");
  let pick = null;
  const tops = [];
  for (let i = 0; i < 7; i++) {
    tops.push(noticeView(list, { now: 1000, pick }).top.id);
    pick = nextPick(list, pick);
  }
  assert.deepEqual(tops, ["t1", "t2", "t3", "t4", "t5", "t6", "t1"], "N goes through all six");
  const v5 = noticeView(list, { now: 1000, pick: "t5" });
  assert.deepEqual(v5.shown.map((n) => n.id), ["t5", "t6", "t1", "t2"]);
  assert.equal(noticeView(list, { pick: "gone", now: 1000 }).top.id, "t1", "a pick no longer there: the natural top");
  assert.equal(nextPick(list.slice(0, 1), null), null);
  assert.deepEqual(noticeView([], { now: 0 }), { order: [], shown: [], more: 0, top: null });
});

test("noticeView: done leaves the view after 20 s but stays in the list", () => {
  const list = buildNotices([
    blocked(1, "question", "answer: A?", 5),
    agent({ id: "t2", address: "t2", status: "done", statusMs: 1, last: "ok" }),
  ], null, 1000);
  assert.deepEqual(noticeView(list, { now: 1000 + DONE_HIDE_MS - 1 }).shown.map((n) => n.id), ["t1", "t2"]);
  const late = noticeView(list, { now: 1000 + DONE_HIDE_MS });
  assert.deepEqual(late.shown.map((n) => n.id), ["t1"]);
  assert.equal(late.more, 0, "a hidden done notice is not counted as more");
  assert.deepEqual(late.order.map((n) => n.id), ["t1", "t2"], "still in the list");
  assert.equal(noticeView(list, { now: 1000 + DONE_HIDE_MS, pick: "t2" }).top.id, "t2", "N shows it again");
  const onlyDone = buildNotices([agent({ id: "t2", address: "t2", status: "done", statusMs: 1 })], null, 0);
  assert.equal(noticeView(onlyDone, { now: DONE_HIDE_MS }).top, null, "an old done notice is not the top by itself");
});

test("answerBlock: the quick answer only under every condition", () => {
  const a = blocked(1, "permission", "approve Bash: npm test", 100);
  const n = buildNotices([a], null, 1000)[0];
  const ok = { notice: n, agent: a, now: 1000 + FRESH_MS, topSince: 1000 };
  assert.equal(answerBlock(ok), null);
  assert.equal(answerBlock(Object.assign({}, ok, { notice: null })), "no_notice");
  assert.equal(answerBlock(Object.assign({}, ok, { repeat: true })), "repeat");
  assert.equal(answerBlock(Object.assign({}, ok, { pending: true })), "pending");
  assert.equal(answerBlock(Object.assign({}, ok, { failed: true })), "failed");
  assert.equal(answerBlock(Object.assign({}, ok, { now: 1000 + FRESH_MS - 1 })), "fresh", "just appeared");
  assert.equal(answerBlock(Object.assign({}, ok, { topSince: ok.now - TOP_MS + 1 })), "top_changed");
  assert.equal(answerBlock(Object.assign({}, ok, { topSince: ok.now - TOP_MS })), null);
  assert.equal(answerBlock(Object.assign({}, ok, { agent: null })), "no_agent");
  assert.equal(answerBlock(Object.assign({}, ok, { agent: blocked(2, "permission", "approve Bash: npm test", 1) })), "no_agent",
    "never to another agent");
  assert.equal(answerBlock(Object.assign({}, ok, { agent: blocked(1, "permission", "approve Bash: rm -rf /", 100) })), "changed");
  assert.equal(answerBlock(Object.assign({}, ok, { agent: Object.assign({}, a, { status: "working" }) })), "not_quick");
  // A question, a plan, a login, an error: never.
  for (const [kind, msg] of [["question", "answer: A? (x · y)"], ["permission", "approve plan"], ["auth", "login"]]) {
    const b = blocked(3, kind, msg, 1);
    assert.equal(answerBlock({ notice: buildNotices([b], null, 0)[0], agent: b, now: 99999, topSince: 0 }), "not_quick", msg);
  }
  // A series of quick presses that began before the top notice changed answers nobody; a new series does.
  assert.equal(answerBlock(Object.assign({}, ok, { seriesStart: 999 })), "series", "series began before the top changed");
  assert.equal(answerBlock(Object.assign({}, ok, { seriesStart: 1000 })), null, "began with the top notice");
  assert.equal(answerBlock(Object.assign({}, ok, { seriesStart: ok.now })), null, "this press starts the series");
  assert.ok(SERIES_MS > 300 && SERIES_MS < 1000, "a pause of well under a second starts a new series");
  // A changed prompt of the same agent is fresh again (updated moves).
  const n2 = buildNotices([blocked(1, "permission", "approve Bash: ls", 100)], [n], 5000)[0];
  assert.equal(n2.updated, 5000);
  assert.equal(answerBlock({ notice: n2, agent: blocked(1, "permission", "approve Bash: ls", 100), now: 5100, topSince: 0 }), "fresh");
});

test("soundKey", () => {
  assert.equal(soundKey("permission"), "notify.permission");
  assert.equal(soundKey("question"), "notify.question");
  assert.equal(soundKey("done"), "notify.done");
  assert.equal(soundKey("error"), "notify.error");
  assert.equal(soundKey("message"), null);
});

// ---- teleport.js (G) and the waypoint's door ----------------------------------------------------------------------
function tworld() {
  const w = createWorld();
  w.manifest = { maps: { testfeld: testfeld(), "testfeld/zelt": zelt() } };
  w.mapId = "testfeld";
  w.map = mapOf(w, null, "testfeld");
  w.projectKey = "shared:sp1";
  placePlayer(w, [9, 5], "down", "testfeld");
  return w;
}

test("besideTile: a free neighbour, never a wall, a portal or a taken tile; nearest to the player first", () => {
  const w = tworld();
  const m = w.map;
  assert.deepEqual(besideTile(m, [3, 6], null, new Set()), [3, 7], "below first");
  assert.deepEqual(besideTile(m, [3, 6], [1, 6], new Set()), [2, 6], "the side of the player");
  assert.deepEqual(besideTile(m, [3, 6], null, new Set(["3,7"])), [2, 6], "taken: the next");
  // (6,2) lies under the door (6,1): the door is never offered
  assert.notDeepEqual(besideTile(m, [6, 2], [6, 0], new Set()), [6, 1]);
  // (1,1) in the corner: walls left and above
  const t = besideTile(m, [1, 1], null, new Set(["1,2", "2,1"]));
  assert.ok(t && !(t[0] === 1 && t[1] === 1) && m.grid.free(t[0], t[1]), "nearest free tile further away: " + t);
});

test("faceTo", () => {
  assert.equal(faceTo([3, 7], [3, 6]), "up");
  assert.equal(faceTo([2, 6], [3, 6]), "right");
  assert.equal(faceTo([4, 6], [3, 6]), "left");
  assert.equal(faceTo([3, 5], [3, 6]), "down");
});

test("teleportPlan: next to the figure, facing it, also inside an interior; another project: travel", () => {
  const w = tworld();
  w.agents = [agent({ id: "t1", address: "t1", status: "blocked", kind: "permission", msg: "approve Bash: ls" }),
    agent({ id: "t2", address: "t2", status: "blocked", kind: "question" }),
    agent({ id: "t3", address: "t3", project: "shared:sp2", status: "blocked", kind: "permission" })];
  addFigure(w, makeFigure(w, { id: "mira", charId: "mira", agentId: "t1", tile: [12, 6] }));
  addFigure(w, makeFigure(w, { id: "bruno", charId: "bruno", agentId: "t2", tile: [3, 2], mapId: "testfeld/zelt" }));
  addFigure(w, makeFigure(w, { id: "edda", charId: "edda", tile: [12, 7] }));
  const p1 = teleportPlan(w, null, "t1", 0);
  assert.equal(p1.ok, true);
  assert.equal(p1.map, "testfeld");
  assert.notDeepEqual(p1.tile, [12, 7], "edda stands below");
  assert.equal(Math.abs(p1.tile[0] - 12) + Math.abs(p1.tile[1] - 6), 1, "a neighbour: " + p1.tile);
  assert.equal(p1.dir, faceTo(p1.tile, [12, 6]));
  assert.deepEqual(p1.pos, [p1.tile[0] * 16 + 8, p1.tile[1] * 16 + 15]);
  const p2 = teleportPlan(w, null, "t2", 0);
  assert.equal(p2.ok, true);
  assert.equal(p2.map, "testfeld/zelt");
  assert.equal(Math.abs(p2.tile[0] - 3) + Math.abs(p2.tile[1] - 2), 1);
  assert.notDeepEqual(p2.tile, [2, 3], "never the door of the tent");
  assert.deepEqual(teleportPlan(w, null, "t3", 0), { ok: false, why: "other_project", project: "shared:sp2" });
  assert.equal(teleportPlan(w, null, "t9", 0).why, "no_agent");
  assert.equal(figureOf(w, "t2").id, "bruno");
  assert.deepEqual(standTile(w, figureOf(w, "t1")), [12, 6]);
  assert.equal(agentName(w, null, "t1"), "mira", "without assets: the character id");
});

test("doorToward: the door of the shown map on the way to an interior", () => {
  const w = tworld();
  assert.deepEqual(doorToward(w, null, "testfeld", "testfeld/zelt").at, [6, 1]);
  assert.deepEqual(doorToward(w, null, "testfeld/zelt", "testfeld").at, [2, 3]);
  assert.equal(doorToward(w, null, "testfeld", "testfeld"), null);
  assert.equal(doorToward(w, null, "testfeld", "nowhere"), null);
});
