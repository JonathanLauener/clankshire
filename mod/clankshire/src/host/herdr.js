// herdr.js - the only place that asks Herdr for agent data (Spec 03 §1): one snapshot per logic tick from the real
// source or from the fake source (host/fake.js, Spec 03 §12), and the one way to call hc, so that actions are recorded
// instead of run while the fake source is on.
//
//   createHerdr() -> source
//     source.snapshot(now) -> { terminals, spaces, focused, settings, window, fake }
//         real: terminals(), spaces(), focused() of the app (live data, at most 500 ms old when read in the logic
//         tick; render() does not run while the window is not drawn, plan/facts/S3.md 2b, so the logic tick reads
//         them, never render). Fake: terminals, spaces and focused of the scenario; settings() and window() always
//         come from the app. fake = the scenario name or null. agents() and panes() are never used (no labels, no
//         report, Spec 03 §1).
//     source.hc(args) -> Promise<{ ok, code, stdout, stderr, error }>   real: hc(args) of the app (a process call: never
//         from render, never twice for the same value, Spec 03 §3); fake: recorded in the fake log (fake.act).
//     source.label(address, pairs) -> Promise   pairs: { "clankshire.char": "mira" } or ["clankshire.char=mira"]
//     source.loadScenario(name) -> Promise<object>   tests/fixtures/<name>.json: first
//         <appHome>/data/clankshire/fixtures/<name>.json, then <appHome>/../../../tests/fixtures/<name>.json (a dev instance
//         lives in <repo>/.dev/<INST>/home, tools/dev.sh); a name with "/" is a path. Throws when none is readable.
//     source.useFake(scenario, name, { paused }) / source.useReal()
//     source.fake        the running fake (host/fake.js) or null; source.fake.log is world.fakeLog
//     source.calls       number of real hc calls (dump)
import { terminals, spaces, focused, settings, window as appWindow, hc as appHc, appHome, readTextFile } from "herdr";
import { makeFake } from "./fake.js";

function safe(fn, fallback) {
  try {
    const v = fn();
    return v === undefined ? fallback : v;
  } catch {
    return fallback;
  }
}

// C4 (robustness): an hc that cannot be started (not installed, not in PATH) and a core that does not answer
// (terminals() or spaces() throw) are noted in H.hcMissing / H.coreDown; main.js turns them into alerts (alerts.js).
// H.fault = { hc, core } pretends either for the e2e tests (debug:fault:hc|core|off, systems/agents.js).
const HC_MISSING = /not found|no such file|enoent|os error 2/i;

// C4 (tests of the classic view): a fake source started with debug:fake:<scenario>[:paused]:carry outlives one world
// (a layout switch makes a new world from the same modules, like real agents outlive it): the next createHerdr()
// takes it over once.
export const carried = { fake: null };

export function createHerdr() {
  const H = { fake: carried.fake, calls: 0, failures: 0, lastError: null, hcMissing: false, coreDown: false, coreError: null,
    fault: { hc: false, core: false } };
  carried.fake = null;

  /** terminals() and spaces() of the app; a throw (or the core fault) marks the core as not reachable. */
  const live = () => {
    let err = null;
    const call = (fn) => {
      try {
        if (H.fault.core) throw new Error("core not reachable (debug:fault:core)");
        const v = fn();
        return Array.isArray(v) ? v : [];
      } catch (e) {
        err = err || String(e && e.message ? e.message : e);
        return [];
      }
    };
    const ts = call(terminals), sp = call(spaces);
    H.coreDown = !!err;
    H.coreError = err;
    return { ts, sp };
  };

  H.snapshot = (now) => {
    const st = safe(settings, null);
    const win = safe(appWindow, null);
    if (H.fake) {
      if (H.fault.core) live();
      else H.coreDown = false;
      const f = H.fake.snapshot(now);
      return { terminals: f.terminals, spaces: f.spaces, focused: f.focused, settings: st, window: win, fake: H.fake.name };
    }
    const { ts, sp } = live();
    return {
      terminals: Array.isArray(ts) ? ts : [], spaces: Array.isArray(sp) ? sp : [], focused: safe(focused, null),
      settings: st, window: win, fake: null,
    };
  };

  H.hc = async (args) => {
    const list = (Array.isArray(args) ? args : []).map((a) => String(a));
    if (H.fault.hc) {
      H.failures++;
      H.hcMissing = true;
      H.lastError = `hc ${list[0]}: command not found (debug:fault:hc)`;
      return { ok: false, code: 127, stdout: "", stderr: "", error: H.lastError };
    }
    if (H.fake) {
      const r = H.fake.act(list, Date.now());
      return { ok: r.code === 0, code: r.code, stdout: r.stdout, stderr: r.stderr, error: r.code === 0 ? null : r.stderr };
    }
    H.calls++;
    try {
      const r = await appHc(list);
      const ok = r && r.code === 0;
      if (!ok) {
        H.failures++;
        H.lastError = `hc ${list[0]}: exit ${r ? r.code : "?"} ${r ? (r.stderr || "").trim() : ""}`;
        if (r && r.code === 127) H.hcMissing = true;     // the shell's "command not found"
      } else {
        H.hcMissing = false;
      }
      return { ok, code: r ? r.code : -1, stdout: r ? r.stdout : "", stderr: r ? r.stderr : "", error: ok ? null : H.lastError };
    } catch (e) {
      H.failures++;
      H.lastError = `hc ${list[0]}: ${e && e.message ? e.message : e}`;
      if (HC_MISSING.test(H.lastError)) H.hcMissing = true;
      return { ok: false, code: -1, stdout: "", stderr: "", error: H.lastError };
    }
  };

  /** Whether hc can be started at all (once at boot, main.js; again after debug:fault): `hc --version`, not counted
   *  in H.calls. Sets H.hcMissing. */
  H.probeHc = async () => {
    if (H.fault.hc) {
      H.hcMissing = true;
      return false;
    }
    try {
      const r = await appHc(["--version"]);
      H.hcMissing = !r || r.code === 127;
    } catch (e) {
      H.hcMissing = HC_MISSING.test(String(e && e.message ? e.message : e));
    }
    return !H.hcMissing;
  };

  H.label = (address, pairs) => {
    const list = Array.isArray(pairs) ? pairs.slice() : Object.keys(pairs || {}).map((k) => `${k}=${pairs[k] ?? ""}`);
    return H.hc(["label", address, ...list]);
  };

  H.loadScenario = async (name) => {
    const n = String(name || "");
    if (!n) throw new Error("debug:fake needs a scenario name");
    const home = appHome();
    const paths = n.indexOf("/") >= 0 ? [n]
      : [`${home}/data/clankshire/fixtures/${n}.json`, `${home}/../../../tests/fixtures/${n}.json`];
    for (const p of paths) {
      let text = null;
      try {
        text = await readTextFile(p);
      } catch {
        text = null;
      }
      if (text == null) continue;
      return JSON.parse(text);
    }
    throw new Error(`fake scenario ${n} not found (${paths.join(", ")})`);
  };

  H.useFake = (scenario, name, opts) => {
    H.fake = makeFake(scenario, { name, wall: Date.now(), paused: !!(opts && opts.paused) });
    return H.fake;
  };

  H.useReal = () => {
    H.fake = null;
  };

  return H;
}
