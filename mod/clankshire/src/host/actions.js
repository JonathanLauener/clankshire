// actions.js - what the world may do to an agent (Spec 03 §6, package B3). Every action returns a Promise of
// { ok, error, reason } (error: a short text for the dump and the log, null when ok; reason: the mod's own cause as
// a key of strings dialog.errors (no_source, no_agent, empty, blocked, no_space, no_terminal, no_answer, exit), shown
// translated; without a reason the error is hc's or the app's own message, shown as it came). All hc calls go through world.herdr.hc
// (host/herdr.js): while the fake source is on (debug:fake) they are recorded in world.fakeLog instead of run, and
// the scenario's reactions apply (Spec 03 §12).
//
//   createActions(view) -> actions        view: { world, assets } (main.js)
//     answerKeys(agent, keys)   hc keys <address> <key…>: answers a prompt (Spec 03 §7: "Ja" = enter, "Nein" = esc
//                               for Bash and file changes only; works while blocked; never "Yes, always")
//     send(agent, text)         hc send <address> <text>: refused here (and by hc, exit 9) while the agent is blocked;
//                               never --force (at a permission prompt the closing Enter would confirm, plan/facts/
//                               S3.md 4e). hc waits about 3 s after the user's own typing in that terminal: the
//                               caller shows "sent …" until the state changes.
//     interrupt(agent)          hc interrupt <address>
//     openTerminal(agent, from) the terminal over the map (terminal.js, Spec 03 §8); from: "dialog" | "world"
//     markSeen(agent)           hc label <address> herdr.seen=<turn>: "done" seen without opening the terminal
//     startAgent(opts)          a new agent (Spec 03 §9): herdr-app do tab.new { space, name, folder, argv, task }
//                               (name: the short task name; task: the whole prompt, the agent's first message)
//                               with argv = claude --append-system-prompt-file <persona> -n <Name>
//                               [--permission-mode plan|acceptEdits] [--model <m>], then hc label <terminal>
//                               clankshire.char=<id> clankshire.task=<task> (clankshire.role=orchestrator for the leader); then the
//                               keyboard back to the map or the open panel's field (tab.new takes it, plan/facts/S3.md 6).
//                               opts = { char, name, task, prompt, space, folder, persona, leader, mode (MODES key),
//                               model }. The leader (C1) starts only through `clankshire leader start --ensure` (her
//                               orchestrator prompt: persona, theme's orchestrator.md, role, commands; tools/clankshirelib/
//                               cmd_leader.py; the prompt as --task=<text>, one element), with the tool named in
//                               <appHome>/data/clankshire/tools.json (cmd_dispatch.remember_tool: written by clankshire
//                               dispatch, roster and leader). Without that file she is not started (reason no_tool):
//                               a leader without her commands would only block the real one. While a leader start for
//                               a space is running, another one for that space is refused (reason leader_starting).
//                               -> { ok, terminal, spec, via: "tab.new" | "clankshire" }.
//                               Fake source: recorded as hc run tab.new <json> (a reaction "on": "run" may add the
//                               terminal); no process is started.
//     label(agent, pairs)       hc label <address> k=v …
//     endAgent(agent)           hc kill <address> (only after the user confirmed)
//     log                       the last actions [{ t, verb, address, ok, error }] (dump)
import { exec, appHome, readTextFile } from "herdr";

const KEEP = 30;
export const TASK_MAX = 40;          // clankshire.task: a short name for the tag (Spec 03 §3)
// The modes of the command menu (Spec 04 §10) -> claude --permission-mode (tools/clankshirelib/cmd_dispatch.py MODES)
export const MODES = { normal: null, plan: "plan", "accept-edits": "acceptEdits" };

/** tools/clankshire as it named itself in <appHome>/data/clankshire/tools.json ({ clankshire, python }), or null. */
async function clankshireTool() {
  try {
    const o = JSON.parse(await readTextFile(`${appHome()}/data/clankshire/tools.json`));
    return o && typeof o.clankshire === "string" && o.clankshire ? { clankshire: o.clankshire, python: o.python || "python3" } : null;
  } catch {
    return null;
  }
}

function addressOf(agent) {
  return agent && agent.address != null ? String(agent.address) : null;
}

function shortError(r) {
  if (!r) return "no answer";
  const raw = String(r.stderr || r.error || "").trim();
  try {
    const o = JSON.parse(raw);
    if (o && o.error && o.error.message) return String(o.error.message);
  } catch {}
  const m = /"message"\s*:\s*"([^"]+)"/.exec(raw);
  if (m) return m[1];
  return raw.split("\n")[0].slice(0, 200) || `exit ${r.code}`;
}

/** The mod's own cause of a failed call (no answer at all, or an exit without any message), else null: hc's own
 *  message is shown as it came. */
function reasonOf(r) {
  if (!r) return "no_answer";
  const raw = String(r.stderr || r.error || "").trim();
  return raw ? null : "exit";
}

/** The short task name of a new agent: the first line of the prompt, cut to TASK_MAX characters. */
export function taskName(prompt) {
  const first = String(prompt || "").split("\n").find((l) => l.trim()) || "";
  const t = first.trim().replace(/\s+/g, " ");
  const chars = Array.from(t);
  return chars.length > TASK_MAX ? chars.slice(0, TASK_MAX - 1).join("") + "…" : t;
}

export function createActions(view) {
  const A = { log: [] };
  const world = () => view.world;

  const note = (verb, address, r) => {
    A.log.push({ t: Date.now(), verb, address, ok: !!r.ok, error: r.error || null, reason: r.reason || null });
    if (A.log.length > KEEP) A.log.splice(0, A.log.length - KEEP);
    return r;
  };

  const hc = async (verb, address, args) => {
    const src = world().herdr;
    if (!src) return note(verb, address, { ok: false, error: "no agent source", reason: "no_source" });
    if (!address) return note(verb, address, { ok: false, error: "no agent", reason: "no_agent" });
    const r = await src.hc([verb, address, ...args]);
    if (r && r.ok) return note(verb, address, { ok: true, error: null, code: r.code });
    return note(verb, address, { ok: false, error: shortError(r), reason: reasonOf(r), code: r ? r.code : null });
  };

  A.answerKeys = (agent, keys) => hc("keys", addressOf(agent), (keys || []).map(String));

  A.send = async (agent, text) => {
    const address = addressOf(agent);
    if (agent && agent.status === "blocked") return note("send", address, { ok: false, error: "blocked", reason: "blocked", code: 9 });
    if (typeof text !== "string" || !text) return note("send", address, { ok: false, error: "empty", reason: "empty" });
    return hc("send", address, [text]);
  };

  A.interrupt = (agent) => hc("interrupt", addressOf(agent), []);

  A.markSeen = (agent) => hc("label", addressOf(agent), [`herdr.seen=${agent && Number.isFinite(agent.turn) ? agent.turn : 0}`]);

  A.label = (agent, pairs) => {
    const list = Array.isArray(pairs) ? pairs.slice() : Object.keys(pairs || {}).map((k) => `${k}=${pairs[k] ?? ""}`);
    return hc("label", addressOf(agent), list);
  };

  A.endAgent = (agent) => hc("kill", addressOf(agent), []);

  A.openTerminal = async (agent, from) => {
    const t = world().terminal;
    if (!t) return note("terminal", addressOf(agent), { ok: false, error: "no terminal support", reason: "no_terminal" });
    const r = t.openAgent(agent, from || "world");
    return note("terminal", addressOf(agent), r);
  };

  /** The keyboard back where it was (tab.new moves the app's focus to the new tab): after tab.new and again after
   *  the labels (the app's own focus change may come late). */
  const refocus = () => {
    const inp = view.input;
    if (!inp || !inp.focusMap) return;
    try { inp.focusMap(); } catch {}
  };

  /** The leader through tools/clankshire (her orchestrator prompt); null when the tool is unknown here. */
  const startLeaderViaTool = async (o, spec) => {
    const tool = await clankshireTool();
    if (!tool) return null;
    // option=value, one element each: a value starting with "-" (a task "- Goal: …") is never read as an option
    const args = [tool.clankshire, "leader", "start", "--ensure", "--json", `--space=${o.space}`];
    if (o.folder) args.push(`--cwd=${o.folder}`);
    if (o.model) args.push(`--model=${o.model}`);
    if (o.prompt) args.push(`--task=${o.prompt}`);
    let r;
    try {
      r = await exec(tool.python, args);
    } catch (e) {
      return note("start", null, { ok: false, error: e && e.message ? e.message : String(e), spec, via: "clankshire" });
    }
    if (!r || r.code !== 0) return note("start", null, { ok: false, error: shortError(r).replace(/^clankshire leader: /, ""), reason: reasonOf(r), spec, via: "clankshire" });
    let out = null;
    try { out = JSON.parse(r.stdout); } catch {}
    const terminal = out && out.address ? String(out.address) : null;
    if (!terminal) return note("start", null, { ok: false, error: "clankshire leader gave no terminal", reason: "no_terminal", spec, via: "clankshire" });
    return note("start", terminal, { ok: true, error: null, terminal, spec, via: "clankshire", already: !!out.already, sent: !!out.sent });
  };

  const leaderPending = new Set();     // spaces with a leader start under way (no second one meanwhile)

  A.startAgent = async (opts) => {
    const o = opts || {};
    const w = world();
    const task = o.task || taskName(o.prompt);
    const persona = o.persona ? `${appHome()}/data/clankshire/build/${o.persona}` : null;
    const argv = ["claude"];
    if (persona) argv.push("--append-system-prompt-file", persona);
    if (o.name) argv.push("-n", o.name);
    const mode = o.mode && MODES[o.mode] ? MODES[o.mode] : null;
    if (mode) argv.push("--permission-mode", mode);
    if (o.model) argv.push("--model", String(o.model));
    // tab.new's `task` is the agent's first message (the app types it in, research/herdr-app-0.1.14/AGENTS.md):
    // the whole prompt goes there, once; the short task name names the tab and the label.
    const spec = { space: o.space || null, name: task, argv };
    if (o.prompt) spec.task = o.prompt;
    if (o.folder) spec.folder = o.folder;
    const labels = [`clankshire.char=${o.char}`, `clankshire.task=${task}`];
    if (o.leader) labels.push("clankshire.role=orchestrator");
    const src = w.herdr;
    const pendKey = o.leader ? String(o.space || "") : null;
    if (pendKey != null && leaderPending.has(pendKey)) return note("start", null, { ok: false, error: "leader is starting", reason: "leader_starting", spec });
    if (pendKey != null) leaderPending.add(pendKey);
    try {
      return await startOne(o, w, src, spec, labels);
    } finally {
      if (pendKey != null) leaderPending.delete(pendKey);
    }
  };

  const startOne = async (o, w, src, spec, labels) => {
    if (src && src.fake) {
      const r = await src.hc(["run", "tab.new", JSON.stringify(Object.assign({}, spec, { labels }))]);
      return note("start", null, r.ok ? { ok: true, error: null, spec, via: "tab.new" } : { ok: false, error: shortError(r), reason: reasonOf(r), spec });
    }
    if (!spec.space) return note("start", null, { ok: false, error: "no space", reason: "no_space" });
    if (o.leader) {
      const viaTool = await startLeaderViaTool(o, spec);
      return viaTool || note("start", null, { ok: false, error: "no tools.json", reason: "no_tool", spec, via: "clankshire" });
    }
    let out = null;
    try {
      const r = await exec("herdr-app", ["do", "tab.new", JSON.stringify(spec)]);
      refocus();
      if (r.code !== 0) return note("start", null, { ok: false, error: shortError(r), reason: reasonOf(r), spec });
      out = JSON.parse(r.stdout);
    } catch (e) {
      return note("start", null, { ok: false, error: e && e.message ? e.message : String(e), spec });
    }
    const terminal = out && (out.terminal || (out.result && out.result.terminal));
    if (!terminal) return note("start", null, { ok: false, error: "tab.new gave no terminal", reason: "no_terminal", spec });
    const lr = await src.hc(["label", String(terminal), ...labels]);
    refocus();
    if (lr && lr.ok) return note("start", String(terminal), { ok: true, error: null, terminal: String(terminal), spec, via: "tab.new" });
    return note("start", String(terminal), { ok: false, error: shortError(lr), reason: reasonOf(lr), terminal: String(terminal), spec });
  };

  return A;
}
