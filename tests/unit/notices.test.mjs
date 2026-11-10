import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { parsePrompt, buildNotices, quickAnswer, noticeKind, TEXT_DE } from "../../mod/castle/src/pure/notices.js";
import { normalizeAgents } from "../../mod/castle/src/pure/model.js";
import { agent } from "./helpers.mjs";

const DUMPS = fileURLToPath(new URL("../../spike/s3/dumps/", import.meta.url));

test("parsePrompt: every known form of Spec 03 §7", () => {
  assert.deepEqual(parsePrompt({ msg: "approve Bash: rm -rf x" }),
    { kind: "bash", title: "Bash ausführen?", detail: "rm -rf x", options: [] });
  assert.deepEqual(parsePrompt({ msg: "approve Update: /home/deep/a.txt" }),
    { kind: "update", title: "Datei ändern?", detail: "/home/deep/a.txt", options: [] });
  assert.deepEqual(parsePrompt({ msg: "approve Write: /tmp/neu.txt" }),
    { kind: "write", title: "Datei schreiben?", detail: "/tmp/neu.txt", options: [] });
  assert.deepEqual(parsePrompt({ msg: "approve plan" }),
    { kind: "plan", title: "Plan freigeben?", detail: null, options: [] });
  assert.deepEqual(parsePrompt({ msg: "answer: Welche Farbe magst du? (Rot · Grün · Blau)" }),
    { kind: "answer", title: "Frage", detail: "Welche Farbe magst du?", options: ["Rot", "Grün", "Blau"] });
});

test("parsePrompt: edge cases of the forms", () => {
  assert.deepEqual(parsePrompt("approve Bash: echo 'a (b) · c'").detail, "echo 'a (b) · c'", "string input");
  assert.equal(parsePrompt({ msg: "approve Bash: " }).detail, "");
  assert.deepEqual(parsePrompt({ msg: "answer: Was ist (x) genau? (Ja · Nein)" }),
    { kind: "answer", title: "Frage", detail: "Was ist (x) genau?", options: ["Ja", "Nein"] });
  assert.deepEqual(parsePrompt({ msg: "answer: Was meinst du (siehe oben)" }),
    { kind: "answer", title: "Frage", detail: "Was meinst du (siehe oben)", options: [] }, "no · : no options");
  assert.deepEqual(parsePrompt({ msg: "answer: Wie weiter?" }).options, []);
  assert.deepEqual(parsePrompt({ msg: "answer: A? (x (y) · z)" }).options, ["x (y)", "z"]);
  assert.equal(parsePrompt({ msg: "approve planning: x" }).kind, null, "only exactly 'approve plan'");
  assert.equal(parsePrompt({ msg: "approve Bash:x" }).kind, null);
  const custom = parsePrompt({ msg: "approve Bash: ls" }, { bash: "Befehl?" });
  assert.equal(custom.title, "Befehl?");
  assert.equal(TEXT_DE.answer, "Frage");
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
  assert.equal(t6.title, "Datei schreiben?");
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
  assert.equal(changed[0].created, 1000);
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
  assert.equal(n[0].title, "Bash ausführen?");
  assert.equal(n[0].detail, "touch perm1.txt");
  assert.equal(n[0].char, "wache");
  assert.equal(n[1].detail, "Hallo!");
});
