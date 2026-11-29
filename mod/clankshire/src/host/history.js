// history.js - reads what an agent said and was asked (Spec 03 §5, package B3): the hook appends every input
// (UserPromptSubmit) and every whole reply (Stop) of a terminal as one JSON line to
// ${CLANKSHIRE_STATE_DIR:-~/.local/state/clankshire}/history/<HC_SESSION>/<terminal>.jsonl; the dialog view shows the last
// reply and pages back through the running session.
//
//   createHistory() -> history
//     history.read(agent, world) -> Promise<{ entries, session, source, path, bad, total, error }>
//         source "file": the file of the agent's terminal, read with readTextFile (it may lie outside the app home:
//         readTextFile reads any path, checked in the app, B3; fs/promises only reads inside the home); a missing
//         file gives no entries (source "missing"), a line still being written is skipped (pure/dialog.js
//         parseHistory). source "fake": the fake source is on (host/fake.js): the scenario's terminal carries
//         "history" (a list of { role, text, session?, ts? }; tests/fixtures/dialog-*.json), set and replaced through
//         the scenario's timeline and reactions like any other field. Agents of another machine: source "remote",
//         no entries (local only, Spec 03 §5; across machines later through the service, Spec 05).
//     history.dir(world) -> the state folder in use: client setting "state_dir" (debug:set:state_dir:<path>; tests and
//         the live test point it into .dev/, like CLANKSHIRE_STATE_DIR for the hook), else CLANKSHIRE_STATE_DIR of the app's
//         environment, else ~/.local/state/clankshire (asked once through exec, about 10 ms)
//     history.reads / history.info() for the dump
// The file is read again on every call (the dialog asks once per logic tick while it is open); parsing happens only
// when the text changed.
import { readTextFile, exec } from "herdr";
import { parseHistory, historyEntries, safeId } from "../pure/dialog.js";

export function createHistory() {
  const H = { env: null, envP: null, cache: new Map(), reads: 0, errors: 0, lastPath: null, lastError: null };

  H.environment = async () => {
    if (H.env) return H.env;
    if (!H.envP) {
      H.envP = exec("sh", ["-c", 'printf "%s\\n%s" "${CLANKSHIRE_STATE_DIR:-$HOME/.local/state/clankshire}" "${HC_SESSION:-default}"'])
        .then((r) => {
          const [dir, hcs] = String(r.stdout || "").split("\n");
          H.env = { dir: dir || null, hcs: hcs || "default" };
          return H.env;
        })
        .catch((e) => {
          H.envP = null;
          throw e;
        });
    }
    return H.envP;
  };

  H.dir = async (world) => {
    const own = world && world.settings ? world.settings.state_dir : null;
    if (typeof own === "string" && own) return own.replace(/\/+$/, "");
    const env = await H.environment();
    return env.dir;
  };

  H.path = async (agent, world) => {
    const dir = await H.dir(world);
    const env = await H.environment();
    if (!dir) throw new Error("no state folder");
    return `${dir}/history/${safeId(env.hcs)}/${safeId(agent.id)}.jsonl`;
  };

  H.read = async (agent, world) => {
    H.reads++;
    if (!agent) return { entries: [], session: null, source: "none", path: null, bad: 0, total: 0, error: null };
    const fake = world && world.herdr ? world.herdr.fake : null;
    if (fake) {
      const snap = fake.snapshot(Date.now());
      const t = (snap.terminals || []).find((x) => x.address === agent.address) || null;
      const r = historyEntries(t ? t.history : null);
      return Object.assign(r, { source: "fake", path: null, error: null });
    }
    if (agent.machine) return { entries: [], session: null, source: "remote", path: null, bad: 0, total: 0, error: null };
    let path = null;
    try {
      path = await H.path(agent, world);
      H.lastPath = path;
      const text = await readTextFile(path);
      if (text == null) return { entries: [], session: null, source: "missing", path, bad: 0, total: 0, error: null };
      const old = H.cache.get(path);
      if (old && old.text === text) return old.result;
      const result = Object.assign(parseHistory(text), { source: "file", path, error: null });
      H.cache.set(path, { text, result });
      if (H.cache.size > 16) H.cache.delete(H.cache.keys().next().value);
      return result;
    } catch (e) {
      H.errors++;
      H.lastError = e && e.message ? e.message : String(e);
      return { entries: [], session: null, source: "error", path, bad: 0, total: 0, error: H.lastError };
    }
  };

  H.info = () => ({ reads: H.reads, errors: H.errors, last_path: H.lastPath, last_error: H.lastError, env: H.env });

  return H;
}
