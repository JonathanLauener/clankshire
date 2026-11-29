// fake.js - the fake agent source for development and tests (Spec 03 §12). It plays a scenario file
// tests/fixtures/<name>.json in the form of the real snapshots (spike/s3/dumps/): spaces, terminals as terminals()
// gives them, a timeline of changes and reactions to actions. No import of herdr: host/herdr.js reads the file and
// hands the parsed scenario here, so the logic also runs under node (tests/e2e/agents_logic.test.mjs).
//
//   makeFake(scenario, { name, wall, paused }) -> fake      (throws on a malformed scenario)
//     wall: Date.now() at the start; paused: the fake clock only moves with step() (tests)
//     fake.time(wall)          -> fake time in ms since the start (real time while playing, plus every step)
//     fake.step(ms)            moves the fake clock on (debug:step:<ms>); entries become due at the next snapshot
//     fake.pause(wall) / fake.play(wall)
//     fake.snapshot(wall)      -> { terminals, spaces, focused }: applies every due timeline entry and reaction (in
//                                 order of time, then file order), returns copies in the real form
//     fake.act(args, wall)     -> { code, stdout, stderr }: an hc call (["label", "t1", "clankshire.char=mira"], ["keys",
//                                 "t1", "enter"], ["send", "t1", "text"], ["interrupt", "t1"], ["kill", "t1"], …) is
//                                 not run but recorded in fake.log; label and kill change the fake state like the core
//                                 does (empty value removes a label), send to a blocked terminal without --force gives
//                                 exit 9 like hc (plan/facts/S3.md 4e), an unknown terminal exit 1. Then the reactions.
//     fake.log                 [{ t, at, verb, terminal, args, key }] (newest last, at most LOG_MAX): world.fakeLog,
//                              dump field fake_log
//     fake.info(wall)          -> { name, t, paused, done, total, pending, terminals }
// Scenario:
//   { "spaces": [{ id, name, machine, tabs? }], "terminals": [<terminal>], "focused": {…}?,
//     "timeline": [{ "at": ms, "terminal": "t1", "set": { "labels.clankshire.act": "code", "status": "blocked",
//                    "report": {…}, "foreground.name": "bash" } }
//                  | { "at": ms, "add": <terminal> } | { "at": ms, "terminal": "t1", "remove": true }
//                  | { "at": ms, "focused": {…} }],
//     "react": [{ "on": "keys:enter", "terminal": "t1"?, "after": ms?, "set"|"add"|"remove": … }] }
//   set: "labels.<key>" sets one label (the key may contain dots; null or "" removes it), any other path is set
//   through its dots ("report" replaces the whole report). A terminal needs only `address` and `labels`; the rest is
//   filled in like a running Claude Code session (state live, foreground claude, program claude, turn 0, …).
//   created_ms: a value below 1e12 counts from the start (negative: before it), missing: 60 s before the start plus
//   the file position in seconds (keeps the order of creation); an added terminal without one: its time of adding.
//   react.on matches the verb ("keys"), the verb with all arguments ("keys:enter", "label:clankshire.char=mira") or the
//   verb with one of the arguments; react.terminal limits it to the acting terminal; set/remove act on react.terminal,
//   else on the acting terminal; after: fake ms later.
// Pure apart from the given wall times: no clock, no files.

export const LOG_MAX = 500;
const ABS_MS = 1e12;

function clone(v) {
  return v == null ? v : JSON.parse(JSON.stringify(v));
}

function isObj(v) {
  return v !== null && typeof v === "object" && !Array.isArray(v);
}

function fail(name, msg) {
  throw new Error(`fake scenario ${name}: ${msg}`);
}

export function fillTerminal(t, i, wall0, wallNow, added) {
  const out = clone(t);
  out.address = String(out.address);
  out.labels = isObj(out.labels) ? out.labels : {};
  for (const k of Object.keys(out.labels)) if (out.labels[k] == null || out.labels[k] === "") delete out.labels[k];
  for (const k of Object.keys(out.labels)) out.labels[k] = String(out.labels[k]);
  const space = out.labels["herdr.space"] || "sp";
  const cwd = out.cwd || `/fake/${space}/${out.address}`;
  let created = out.created_ms;
  if (typeof created === "number") created = Math.abs(created) < ABS_MS ? wall0 + created : created;
  else created = added ? wallNow : wall0 - 60000 + i * 1000;
  const defaults = {
    argv: ["claude"], cols: 120, rows: 40, created_ms: created, cwd, die_with_parent: false, exit_code: null,
    finished_ms: null, identity: "ghostty", keep: true, name: null, notify: true, parent: null, pid: 900000 + i,
    reason: null, reported: true, rm: false, screen: "exact", signal: null, state: "live",
    foreground: { argv: ["claude"], cwd, name: "claude", pid: 900000 + i },
    status_ms: null, template: null, title: "", turn: 0, status: null,
    program: { key: "claude", name: "Claude Code", shell: false, agent: true }, report: null, records: {},
  };
  for (const k of Object.keys(defaults)) if (out[k] === undefined) out[k] = defaults[k];
  out.created_ms = created;
  return out;
}

function fillSpace(s, i) {
  const out = clone(s);
  out.id = String(out.id);
  const defaults = {
    index: i + 1, name: out.id, named: true, folder: null, machine: null, branch: null, active: i === 0,
    status: null, tabs: [],
  };
  for (const k of Object.keys(defaults)) if (out[k] === undefined) out[k] = defaults[k];
  if (!Array.isArray(out.tabs)) out.tabs = [];
  return out;
}

// Sets one path of a `set` object on a terminal.
export function setPath(t, path, value) {
  if (path === "labels" && isObj(value)) {
    t.labels = {};
    for (const k of Object.keys(value)) if (value[k] != null && value[k] !== "") t.labels[k] = String(value[k]);
    return;
  }
  if (path.indexOf("labels.") === 0) {
    const key = path.slice(7);
    if (!t.labels) t.labels = {};
    if (value == null || value === "") delete t.labels[key];
    else t.labels[key] = String(value);
    return;
  }
  const parts = path.split(".");
  let o = t;
  for (let i = 0; i < parts.length - 1; i++) {
    if (!isObj(o[parts[i]])) o[parts[i]] = {};
    o = o[parts[i]];
  }
  o[parts[parts.length - 1]] = clone(value);
}

function checkEntry(name, e, where) {
  if (!isObj(e)) fail(name, `${where}: not an object`);
  const kinds = ["set", "add", "remove", "focused"].filter((k) => e[k] !== undefined);
  if (kinds.length !== 1) fail(name, `${where}: needs exactly one of set, add, remove, focused`);
  if (e.set !== undefined && !isObj(e.set)) fail(name, `${where}: set must be an object`);
  if (e.add !== undefined && (!isObj(e.add) || e.add.address == null)) fail(name, `${where}: add needs a terminal with address`);
}

export function makeFake(scenario, opts) {
  const o = opts || {};
  const name = o.name || "fake";
  const wall0 = typeof o.wall === "number" ? o.wall : 0;
  const sc = scenario;
  if (!isObj(sc)) fail(name, "not an object");
  if (!Array.isArray(sc.terminals)) fail(name, "terminals must be a list");
  if (sc.spaces !== undefined && !Array.isArray(sc.spaces)) fail(name, "spaces must be a list");
  const timeline = Array.isArray(sc.timeline) ? sc.timeline : [];
  const reacts = Array.isArray(sc.react) ? sc.react : [];
  timeline.forEach((e, i) => {
    checkEntry(name, e, `timeline[${i}]`);
    if (typeof e.at !== "number") fail(name, `timeline[${i}]: at must be a number (ms)`);
    if ((e.set !== undefined || e.remove !== undefined) && e.terminal == null) fail(name, `timeline[${i}]: terminal missing`);
  });
  reacts.forEach((r, i) => {
    checkEntry(name, r, `react[${i}]`);
    if (typeof r.on !== "string" || !r.on) fail(name, `react[${i}]: on must be a text like "keys:enter"`);
  });
  const seen = {};
  for (const t of sc.terminals) {
    if (!isObj(t) || t.address == null) fail(name, "every terminal needs an address");
    if (seen[t.address]) fail(name, `terminal ${t.address} twice`);
    seen[t.address] = true;
  }

  const F = {
    name,
    log: [],
    paused: !!o.paused,
    offset: 0,            // ms added by step()
    pausedAt: 0,          // fake time while paused
    playWall: wall0,      // wall time the clock last started from
    playBase: 0,          // fake time at playWall
  };
  let terminals = sc.terminals.map((t, i) => fillTerminal(t, i, wall0, wall0, false));
  let spaces = (sc.spaces || []).map((s, i) => fillSpace(s, i));
  let focused = isObj(sc.focused) ? clone(sc.focused) : null;
  let added = terminals.length;
  // Timeline in time order, file order for equal times; pending reactions join it.
  const queue = timeline.map((e, i) => ({ at: e.at, seq: i, entry: e, terminal: e.terminal }));
  queue.sort((a, b) => a.at - b.at || a.seq - b.seq);
  let seq = queue.length;
  let done = 0;

  F.time = (wall) => {
    if (F.paused) return F.pausedAt + F.offset;
    const w = typeof wall === "number" ? wall : F.playWall;
    return F.playBase + Math.max(0, w - F.playWall) + F.offset;
  };

  F.step = (ms) => {
    const n = Number(ms);
    if (!Number.isFinite(n) || n < 0) throw new Error(`debug:step needs ms >= 0: ${ms}`);
    F.offset += n;
  };

  F.pause = (wall) => {
    if (F.paused) return;
    F.pausedAt = F.time(wall) - F.offset;
    F.paused = true;
  };

  F.play = (wall) => {
    if (!F.paused) return;
    F.playBase = F.pausedAt;
    F.playWall = wall;
    F.paused = false;
  };

  function find(address) {
    return terminals.find((t) => t.address === String(address)) || null;
  }

  function apply(item, wall) {
    const e = item.entry;
    if (e.focused !== undefined) {
      focused = isObj(e.focused) ? clone(e.focused) : null;
      return;
    }
    if (e.add !== undefined) {
      const t = fillTerminal(e.add, added++, wall0, wall, true);
      terminals = terminals.filter((x) => x.address !== t.address).concat([t]);
      return;
    }
    const address = item.terminal;
    if (address == null) return;
    if (e.remove) {
      terminals = terminals.filter((x) => x.address !== String(address));
      return;
    }
    const t = find(address);
    if (!t) return;
    for (const path of Object.keys(e.set)) setPath(t, path, e.set[path]);
  }

  function runDue(wall) {
    const now = F.time(wall);
    queue.sort((a, b) => a.at - b.at || a.seq - b.seq);
    while (queue.length && queue[0].at <= now) {
      const item = queue.shift();
      if (item.seq < timeline.length) done++;
      apply(item, wall);
    }
  }

  F.snapshot = (wall) => {
    runDue(wall);
    return { terminals: clone(terminals), spaces: clone(spaces), focused: clone(focused) };
  };

  function matches(on, verb, key, args) {
    if (on === verb || on === key) return true;
    for (const a of args) if (on === verb + ":" + a) return true;
    return false;
  }

  F.act = (args, wall) => {
    const list = Array.isArray(args) ? args.map((a) => String(a)) : [];
    const verb = list[0] || "";
    const address = list.length > 1 ? list[1] : null;
    const rest = list.slice(2);
    const key = rest.length ? verb + ":" + rest.join(" ") : verb;
    const at = F.time(wall);
    F.log.push({ t: wall, at, verb, terminal: address, args: rest, key });
    if (F.log.length > LOG_MAX) F.log.splice(0, F.log.length - LOG_MAX);
    const t = address != null ? find(address) : null;
    let res = { code: 0, stdout: "", stderr: "" };
    if (address != null && !t && verb !== "run") {
      res = { code: 1, stdout: "", stderr: JSON.stringify({ error: { kind: "not_found", message: `no terminal ${address}` } }) };
    } else if (verb === "label" && t) {
      for (const pair of rest) {
        const i = pair.indexOf("=");
        if (i <= 0) continue;
        setPath(t, "labels." + pair.slice(0, i), pair.slice(i + 1));
      }
    } else if (verb === "kill" && t) {
      terminals = terminals.filter((x) => x !== t);
    } else if (verb === "send" && t && t.status === "blocked" && rest.indexOf("--force") < 0) {
      const kind = t.report && t.report.kind ? ` (${t.report.kind})` : "";
      res = { code: 9, stdout: "", stderr: JSON.stringify({ error: { kind: "blocked", message: `${address} is blocked${kind}` } }) };
    }
    if (res.code === 0) {
      for (const r of reacts) {
        if (!matches(r.on, verb, key, rest)) continue;
        if (r.terminal != null && String(r.terminal) !== address) continue;
        const item = { at: at + (typeof r.after === "number" ? Math.max(0, r.after) : 0), seq: seq++, entry: r,
          terminal: r.terminal != null ? String(r.terminal) : address };
        if (item.at <= at) apply(item, wall);
        else queue.push(item);
      }
    }
    return res;
  };

  F.info = (wall) => ({
    name, t: Math.round(F.time(wall)), paused: F.paused, done, total: timeline.length,
    pending: queue.length, terminals: terminals.map((t) => t.address),
  });

  return F;
}
