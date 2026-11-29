import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { normalizeAgents, agentStatus, isAgentTerminal } from "../../mod/clankshire/src/pure/model.js";

const DUMPS = fileURLToPath(new URL("../../spike/s3/dumps/", import.meta.url));
const SPACE = "sp843d059392df52f89e5ac69e2c92076c";
const PROJECT = "shared:" + SPACE;
const TAB_B = "tb2df416ae39efb050729b3b78e86a5305";
const TAB_A = "tb3e9d622582aaf2f12126022bbd0e7fba";
const WORK = "/home/user/herdr-castle/spike/s3/work";   // the cwd recorded in the dumps (before the rename to Clankshire)

function load(name) {
  return JSON.parse(readFileSync(DUMPS + name + ".json", "utf8"));
}

function run(d, client = { shared_core: "self" }, prev = null, now = d.captured_ms) {
  return normalizeAgents({ terminals: d.terminals, spaces: d.spaces, client, now, prev });
}

const PROBE_B = {
  id: "t3", address: "t3", machine: null, project: PROJECT, spaceName: "lab", tab: TAB_B, tabName: "probe-b",
  char: null, role: null, task: "probe-b", activity: null, status: "blocked", kind: "permission", msg: null,
  progress: null, last: null, starting: false, turn: 0, statusMs: 0, parent: null, cwd: WORK + "/b",
  program: "claude", created: 1794302991239,
};
const PROBE_A = Object.assign({}, PROBE_B, {
  id: "t2", address: "t2", tab: TAB_A, tabName: "probe-a", task: "probe-a", cwd: WORK + "/a", created: 1794302896504,
});

// Expected agent list (address:status) and the full record of the subject terminal of every dump.
const EXPECTED = {
  "blocked-permission-bash": {
    list: ["t3:blocked"],
    subject: Object.assign({}, PROBE_B, { msg: "approve Bash: touch marker1.txt", turn: 2, statusMs: 1794303015757 }),
  },
  "blocked-permission-edit": {
    list: ["t3:blocked"],
    subject: Object.assign({}, PROBE_B, { msg: "approve Update: " + WORK + "/b/liste.txt", turn: 11, statusMs: 1794303207388 }),
  },
  "blocked-permission-write": {
    list: ["t3:blocked"],
    subject: Object.assign({}, PROBE_B, { msg: "approve Write: " + WORK + "/b/neu.txt", turn: 14, statusMs: 1794303235915 }),
  },
  "blocked-plan": {
    list: ["t3:blocked"],
    subject: Object.assign({}, PROBE_B, { msg: "approve plan", turn: 24, statusMs: 1794303365026 }),
  },
  "blocked-question": {
    list: ["t3:blocked"],
    subject: Object.assign({}, PROBE_B, {
      kind: "question", msg: "answer: Welche Farbe magst du? (Rot · Grün · Blau)", turn: 15, statusMs: 1794303249428,
    }),
  },
  "blocked-question-multi": {
    list: ["t3:blocked"],
    subject: Object.assign({}, PROBE_B, {
      kind: "question", msg: "answer: Welche Farbe magst du? (Rot · Grün · Blau)", turn: 20, statusMs: 1794303289473,
    }),
  },
  "blocked-permission-hook-waiting": {
    // t3 fell back to its shell without clankshire.char: not an agent. t8, t11: no herdr.seen and turn 1 -> done.
    list: ["t8:done", "t9:idle", "t11:done", "t12:blocked"],
    subject: Object.assign({}, PROBE_B, {
      id: "t12", address: "t12", tab: "tb-s3-perm", tabName: "4", char: "wache", task: null,
      msg: "approve Bash: touch perm1.txt", turn: 1, statusMs: 1794303830374, cwd: WORK + "/e", created: 1794303828026,
    }),
  },
  "done": {
    list: ["t2:done"],
    subject: Object.assign({}, PROBE_A, {
      status: "done", kind: null, turn: 1, statusMs: 1794302901646,
      last: "Das aktuelle Datum und die Uhrzeit sind Dienstag, 10. November 2026, 10:28:20 Uhr (CET).",
    }),
  },
  "done-seen": {
    list: ["t2:idle"],
    subject: Object.assign({}, PROBE_A, {
      status: "idle", kind: null, turn: 1, statusMs: 1794302901646,
      last: "Das aktuelle Datum und die Uhrzeit sind Dienstag, 10. November 2026, 10:28:20 Uhr (CET).",
    }),
  },
  "error": {
    list: ["t3:done", "t4:error"],
    subject: Object.assign({}, PROBE_A, {
      id: "t4", address: "t4", tab: "tb6951c9312c064a2e0b1a7063f0e7338e", tabName: "probe-err", task: "probe-err",
      status: "error", kind: null, turn: 1, statusMs: 1794303450087, created: 1794303448253,
      msg: "There's an issue with the selected model (claude-gibt-es-nicht-1). It may not exist or you may not have access to it. Run /model to pick a different model.",
    }),
  },
  "exited-to-shell": { list: [], subject: undefined },
  "idle-after-esc": {
    // Raw status "idle", but turn 4 > herdr.seen 0: the rule of Spec 03 §2 gives done (the app shows done too).
    list: ["t3:done"],
    subject: Object.assign({}, PROBE_B, {
      status: "done", kind: null, turn: 4, statusMs: 1794303049797,
      last: "Der Befehl `touch marker1.txt` wurde ausgeführt und lief ohne Ausgabe durch.",
    }),
  },
  "idle": {
    list: ["t3:done", "t8:done", "t9:idle"],
    subject: Object.assign({}, PROBE_B, {
      id: "t9", address: "t9", tab: "tb-s3-idle", tabName: "4", char: "ruhe", task: null, status: "idle", kind: null,
      turn: 0, statusMs: 1794303593671, cwd: WORK + "/c", created: 1794303593037,
    }),
  },
  "trust-dialog": {
    list: ["t3:done", "t8:done", "t9:idle", "t10:idle"],
    subject: Object.assign({}, PROBE_B, {
      id: "t10", address: "t10", tab: "tb-s3-trust", tabName: "4", char: "fremd", task: null, status: "idle",
      kind: null, starting: true, turn: 0, statusMs: 1794303636493, created: 1794303623427,
      cwd: "/tmp/claude-1000/-home-user-herdr-castle/00000000-0000-4000-8000-000000000002/scratchpad/fremd-ordner",
    }),
  },
  "working": {
    list: ["t2:working"],
    subject: Object.assign({}, PROBE_A, {
      status: "working", kind: null, activity: "shell", msg: "Printing current date and time", turn: 0,
      statusMs: 1794302897643,
    }),
  },
  "working-subagent": {
    list: ["t3:working"],
    subject: Object.assign({}, PROBE_B, {
      status: "working", kind: null, activity: "delegate", msg: "Counting .txt files in folder", turn: 27,
      statusMs: 1794303416572,
    }),
  },
};

test("every real snapshot becomes the expected agent records", () => {
  const files = readdirSync(DUMPS).filter((f) => f.endsWith(".json")).map((f) => f.slice(0, -5)).sort();
  assert.deepEqual(files, Object.keys(EXPECTED).sort(), "one expectation per dump");
  for (const name of files) {
    const d = load(name);
    const agents = run(d);
    assert.deepEqual(agents.map((a) => a.address + ":" + a.status), EXPECTED[name].list, name);
    assert.deepEqual(agents.find((a) => a.address === d.subject), EXPECTED[name].subject, name);
  }
});

test("other agents of the snapshots: children, labels, last only when done/idle", () => {
  const d = load("blocked-permission-hook-waiting");
  const by = Object.fromEntries(run(d).map((a) => [a.address, a]));
  assert.equal(by.t8.parent, "t5");
  assert.equal(by.t8.char, "kind2");
  assert.equal(by.t8.last, "Hallo!");
  assert.equal(by.t8.activity, null);
  assert.equal(by.t11.last.length, 300, "clankshire.last as written by the hook");
  assert.equal(by.t9.last, null);
  // error: clankshire.act "plan" is stale and must not show.
  const e = run(load("error")).find((a) => a.address === "t4");
  assert.equal(e.activity, null);
});

test("project key follows client.shared_core", () => {
  const d = load("working");
  assert.equal(run(d, { shared_core: "self" })[0].project, PROJECT);
  assert.equal(run(d, { shared_core: null })[0].project, "local:" + SPACE);
  assert.equal(run(d, null)[0].project, "local:" + SPACE);
  assert.equal(run(d, { shared_core: "burg" })[0].project, "local:" + SPACE);
});

test("statusMs: kept while the status stays, now on a change, changed_at on first sight", () => {
  const d = load("working");
  const first = run(d, undefined, null, 5000000000000);
  assert.equal(first[0].statusMs, 1794302897643, "first sight uses changed_at");
  const same = run(d, undefined, [Object.assign({}, first[0], { statusMs: 1234 })], 1794302999999);
  assert.equal(same[0].statusMs, 1234, "same status keeps the time");
  const changed = run(load("done"), undefined, first, 1794302950000);
  assert.equal(changed[0].status, "done");
  assert.equal(changed[0].statusMs, 1794302950000, "status change uses now");
  // A changed_at in the future of `now` is not trusted.
  const early = run(d, undefined, null, 1000);
  assert.equal(early[0].statusMs, 1000);
  // No tab information: now.
  const noTab = normalizeAgents({ terminals: d.terminals, spaces: [], client: null, now: 77, prev: null });
  assert.equal(noTab[0].statusMs, 77);
  assert.equal(noTab[0].spaceName, null);
  assert.equal(noTab[0].task, null);
});

test("labels written before the rename to Clankshire (castle.*) still count, the new ones win", () => {
  const t = { address: "t1", state: "live", status: "working", turn: 0,
    labels: { "herdr.space": "sp1", "castle.char": "mira", "castle.task": "alt", "castle.act": "code", "clankshire.task": "neu" } };
  const [a] = normalizeAgents({ terminals: [t], spaces: [], now: 1000 });
  assert.equal(a.char, "mira");
  assert.equal(a.task, "neu");
  assert.equal(a.activity, "code");
  assert.equal(isAgentTerminal(Object.assign({}, t, { status: null })), true);
});

test("agent condition: live, herdr.space, status or clankshire.char", () => {
  const base = { address: "t1", state: "live", labels: { "herdr.space": "sp1" }, status: "working", turn: 0 };
  assert.equal(isAgentTerminal(base), true);
  assert.equal(isAgentTerminal(Object.assign({}, base, { state: "finished" })), false);
  assert.equal(isAgentTerminal(Object.assign({}, base, { state: undefined })), true, "fake fixtures may omit state");
  assert.equal(isAgentTerminal(Object.assign({}, base, { labels: {} })), false);
  assert.equal(isAgentTerminal(Object.assign({}, base, { status: null })), false, "plain shell");
  assert.equal(isAgentTerminal(Object.assign({}, base, { status: null, labels: { "herdr.space": "sp1", "clankshire.char": "mira" } })), true);
  assert.equal(isAgentTerminal(null), false);
});

test("status rule", () => {
  const t = (status, turn, seen) => ({ status, turn, labels: seen === undefined ? {} : { "herdr.seen": seen } });
  assert.equal(agentStatus(t("blocked", 3, "0")), "blocked");
  assert.equal(agentStatus(t("error", 3, "3")), "error");
  assert.equal(agentStatus(t("working", 0, "0")), "working");
  assert.equal(agentStatus(t("done", 2, "1")), "done");
  assert.equal(agentStatus(t("done", 2, "2")), "idle");
  assert.equal(agentStatus(t("idle", 0, "0")), "idle");
  assert.equal(agentStatus(t("idle", 1, undefined)), "done");
  assert.equal(agentStatus(t("idle", 0, undefined)), "idle");
  assert.equal(agentStatus(t(null, 1, "1")), "idle");
  assert.equal(agentStatus(t("done", 1, "")), "done", "empty herdr.seen counts as missing");
  assert.equal(agentStatus(t("done", 1, "x")), "done", "non-numeric herdr.seen counts as missing");
});

test("machine prefix is cut everywhere except address; fake-style terminals", () => {
  const terminals = [
    { address: "burg/t7", labels: { "herdr.space": "sp3", "herdr.tab": "tb9", "clankshire.task": "Sortierbot", "clankshire.act": "code" },
      status: "working", report: { state: "working", msg: "…", title: "Titel" }, reported: true, parent: "burg/t5", turn: 2 },
    { address: "t7", labels: { "herdr.space": "sp1", "clankshire.act": "fliegen" }, status: "working", turn: 0,
      report: { state: "working", title: "Bericht-Titel", progress: 0.5 } },
    { address: "t2", labels: { "herdr.space": "sp1" }, status: "blocked", turn: 1, report: { state: "blocked", kind: "weird", msg: "x" } },
  ];
  const spaces = [
    { id: "sp3", name: "Teichner", machine: "burg", tabs: [{ id: "tb9", name: "sort", named: true }] },
    { id: "sp1", name: "Daheim", machine: null, tabs: [] },
  ];
  const a = normalizeAgents({ terminals, spaces, client: { shared_core: "burg" }, now: 10, prev: null });
  assert.deepEqual(a.map((x) => x.address), ["t2", "t7", "burg/t7"]);
  const remote = a[2];
  assert.equal(remote.id, "t7");
  assert.equal(remote.machine, "burg");
  assert.equal(remote.project, "shared:sp3");
  assert.equal(remote.parent, "t5");
  assert.equal(remote.task, "Sortierbot", "clankshire.task wins over the tab name");
  assert.equal(remote.spaceName, "Teichner");
  assert.equal(remote.activity, "code");
  const local = a[1];
  assert.equal(local.project, "local:sp1");
  assert.equal(local.task, "Bericht-Titel", "report.title as last resort");
  assert.equal(local.activity, null, "unknown activity is dropped");
  assert.equal(local.progress, 0.5);
  assert.equal(local.created, null);
  assert.equal(a[0].kind, null, "unknown kind is dropped");
  // Space ids with a machine prefix match too.
  const b = normalizeAgents({
    terminals: [terminals[0]], spaces: [{ id: "burg/sp3", name: "Teichner", tabs: [{ id: "burg/tb9", name: "sort", named: true }] }],
    client: { shared_core: "burg" }, now: 10, prev: null,
  });
  assert.equal(b[0].spaceName, "Teichner");
  assert.equal(b[0].tabName, "sort");
  assert.equal(b[0].tab, "tb9");
});

test("output does not depend on the order of the terminals", () => {
  const d = load("trust-dialog");
  const a = run(d);
  const b = normalizeAgents({ terminals: d.terminals.slice().reverse(), spaces: d.spaces, client: { shared_core: "self" }, now: d.captured_ms, prev: null });
  assert.deepEqual(a, b);
  assert.deepEqual(normalizeAgents({}), []);
  assert.deepEqual(normalizeAgents(null), []);
});

test("rule 'beendet': a tab.new terminal back at its shell is no agent (Spec 03 §2, exited-to-shell.json)", () => {
  // The real dump after /exit in a tab.new terminal: status null, foreground bash, program shell, turn 1, clankshire.*
  // labels left behind (clankshire.act, clankshire.last). Without a SessionEnd hook clankshire.char stays too: add it.
  const d = load("exited-to-shell");
  const withChar = (patch) => {
    const terminals = d.terminals.map((t) => (t.address !== d.subject ? t
      : Object.assign({}, t, { labels: Object.assign({}, t.labels, { "clankshire.char": "mira" }) }, patch || {})));
    return normalizeAgents({ terminals, spaces: d.spaces, client: null, now: d.captured_ms, prev: null });
  };
  const subject = d.terminals.find((t) => t.address === d.subject);
  assert.equal(subject.status, null);
  assert.equal(subject.foreground.name, "bash");
  assert.equal(subject.turn, 1);
  assert.deepEqual(withChar().map((a) => a.address), [], "turn > 0 and back at the shell: gone");
  // turn 0, but created long before now: gone as well.
  assert.deepEqual(withChar({ turn: 0 }).map((a) => a.address), [], "older than 15 s: gone");
  // turn 0 and young (the wrapper has not started claude yet): still an agent, idle, not starting.
  const young = withChar({ turn: 0, created_ms: d.captured_ms - 5000 });
  assert.deepEqual(young.map((a) => a.address + ":" + a.status), [d.subject + ":idle"]);
  assert.equal(young[0].starting, false);
  assert.equal(young[0].char, "mira");
  // Claude started again in that shell: the same figure is an agent again.
  const again = withChar({ foreground: Object.assign({}, subject.foreground, { name: "claude" }) });
  assert.deepEqual(again.map((a) => a.address + ":" + a.char + ":" + a.starting), [d.subject + ":mira:true"]);
  const working = withChar({ status: "working", foreground: Object.assign({}, subject.foreground, { name: "claude" }) });
  assert.deepEqual(working.map((a) => a.address + ":" + a.status), [d.subject + ":working"]);
});

test("rule 'beendet' in isAgentTerminal: turn, age (now - created_ms), foreground", () => {
  const base = { address: "t1", state: "live", labels: { "herdr.space": "sp1", "clankshire.char": "mira" }, status: null,
    turn: 0, created_ms: 100000, foreground: { name: "bash" } };
  const now = 100000 + 15000;
  assert.equal(isAgentTerminal(base, now), true, "exactly 15 s: not older yet");
  assert.equal(isAgentTerminal(base, now + 1), false, "older than 15 s");
  assert.equal(isAgentTerminal(base), true, "without now only the turn counts");
  assert.equal(isAgentTerminal(Object.assign({}, base, { turn: 2 }), 100001), false, "turn > 0");
  assert.equal(isAgentTerminal(Object.assign({}, base, { turn: 2, foreground: { name: "claude" } }), now + 1), true);
  assert.equal(isAgentTerminal(Object.assign({}, base, { turn: 2, status: "idle" }), now + 1), true, "a status wins");
  assert.equal(isAgentTerminal(Object.assign({}, base, { turn: 1, foreground: undefined }), now), false,
    "no foreground counts as not claude");
  assert.equal(isAgentTerminal(Object.assign({}, base, { created_ms: undefined }), now + 99999), true, "age unknown");
});
