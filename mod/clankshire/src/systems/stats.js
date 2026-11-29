// stats.js - the system "stats" (package E3): levels of the characters and the chronicle's data (Spec 04 §13).
//
// The statistics are made outside the mod (the mod writes only under the app home): tools/clankshire stats --update
// (tools/clankshirelib/statslib.py) reads the event log ${CLANKSHIRE_STATE_DIR:-~/.local/state/clankshire}/events.jsonl of the hook
// and writes stats.json next to it. This system
//   1. runs that update through exec (tools/clankshire as <appHome>/data/clankshire/tools.json names it, written by
//      tools/clankshire install) at most every UPDATE_MS and TURN_DELAY_MS after every agent.turn (the hook's "stop" line
//      lands about when the turn changes), never two at once and never closer than MIN_GAP_MS. It hands over who
//      every agent of this machine is (--terms {"<terminal>": {"char", "project", "name", "since"}}: world.cast, else
//      the agent's clankshire.char; an extra figure "extra-<id>" counts for its project only, char null; since = when that
//      owner took the terminal over: the terminal's created_ms, or the moment this world saw the owner change, so an
//      event counts for the character the terminal had when it happened, statslib.py). A failed run (exit code not 0)
//      stays in world.stats.error (the chronicle shows it) and raises the alert "stats" (alerts.js) until a run
//      succeeds again,
//   2. reads the result only through store.stats() (host/store.js: stats.json locally, the relay's statistics while a
//      shared session runs, F1) and keeps it in world.stats { data, source, at, error } (the chronicle shows it) and the
//      levels in world.levels { <char>: { level, xp, into, need } } (ui/tag.js shows the level beside the name),
//   3. notices level-ups: the first result of a world (also after a restart and a layout switch) and the first
//      result of another source (store.stats() switches between stats.json and the relay with a shared session, F1)
//      are taken over silently (never a level-up after the fact); a result without statistics (no "updated": no
//      stats.json yet, a failed read, a relay without statistics) changes nothing; later a character whose level rose
//      gets a notice "Mira is now
//      level 4" for BANNER_MS at the top (hud layer, at most BANNER_MAX lines), the sound levelup (ctx.sfx; a no-op until
//      E4) and CHEER_MS of the slot cheer on its figures of the current project (not walking, not under an escort of
//      C1, never another player's figure or a test figure). With "show levels" off (client.json levels: false, the
//      settings' World section) the levels are kept, but neither shown nor announced.
//   4. writes the blockades of this machine's agents to the same log (the waiting time): the start when an agent
//      becomes blocked, the end when it no longer is or goes (tools/clankshire stats --log block|unblock, one process each,
//      in order). Only one client writes them (Spec 05 §6): an agent of this machine (no machine prefix) whose project is
//      in the local realm, or any of this machine's agents when client.json shared_core is "self". With the fake source
//      on nothing is written and no assignment is handed over, unless debug:stats:fake:on (tests). The logic tick does
//      not run while the world is hidden (a layout that hides it, Spec 02 §5): a job every HIDDEN_POLL_MS then reads
//      the agents' states itself (one snapshot of the source, pure/model.js) and writes the blockades as well. While the
//      mod does not run at all (classic view, app closed) no blockade is written (Spec 04 §13).
// Key: the action "chronicle" (default K) opens the panel "chronicle" (ui/chronicle.js).
// Commands: debug:stats:run (an update now), debug:stats:fake:on|off, debug:stats:every:<ms> (UPDATE_MS for tests),
//   debug:stats:poll (the hidden poll once now, also while shown).
// Dump (systems.stats): tool, dir, runs, busy, last { code, ms, error, at }, due_in, adopted, levels { char: level },
//   levelups [{ char, from, to, t }], banner [{ char, level }], cheer [figure ids], blocked [addresses], logged
//   [{ event, terminal, char, project, how }] (how: "tick" | "poll"), source, updated, terms (count), since
//   { terminal: since } (the last hand-over), polls (hidden polls that read the agents), fake.
import { exec, appHome, readTextFile } from "herdr";
import { div } from "gpui-kit";
import { v_flex } from "gpui-base";
import { followLevels } from "../pure/stats.js";
import { normalizeAgents } from "../pure/model.js";
import { raise, clear as clearAlert } from "../alerts.js";

export const UPDATE_MS = 30000;
export const TURN_DELAY_MS = 1500;
export const MIN_GAP_MS = 2000;
export const BANNER_MS = 6000;
export const BANNER_MAX = 3;
export const CHEER_MS = 3000;
export const HIDDEN_POLL_MS = 5000;
export const HIDDEN_AFTER_MS = 2000;     // no logic tick for this long: the world is hidden
const KEEP = 20;
const EDGE = 4;

function push(list, item) {
  list.push(item);
  if (list.length > KEEP) list.splice(0, list.length - KEEP);
}

/** tools/clankshire as it named itself in <appHome>/data/clankshire/tools.json ({ clankshire, python }), or null. */
async function clankshireTool() {
  try {
    const o = JSON.parse(await readTextFile(`${appHome()}/data/clankshire/tools.json`));
    return o && typeof o.clankshire === "string" && o.clankshire ? { clankshire: o.clankshire, python: o.python || "python3" } : null;
  } catch {
    return null;
  }
}

const stats = {
  id: "stats",

  init(ctx) {
    this.ctx = ctx;
    this.tool = undefined;        // { clankshire, python } | null once looked up
    this.dir = null;              // the state folder of the app's environment (dump only)
    this.busy = false;
    this.due = 0;                 // run the next update at or after this time
    this.lastRun = 0;
    this.runs = 0;
    this.last = null;
    this.levels = null;           // null until the first result of this world: taken over silently
    this.adopted = false;
    this.source = undefined;      // source of the levels taken over ("local" | "relay" | null)
    this.owners = new Map();      // terminal -> { char, project, since } handed over last
    this.lastTick = 0;
    this.pollJob = null;
    this.polls = 0;
    this.levelups = [];
    this.banners = [];            // { char, level, t }
    this.cheer = new Map();       // figure id -> { until, since }
    this.blocked = new Map();     // address -> { terminal, char, project }
    this.logged = [];
    this.logChain = Promise.resolve();
    this.withFake = false;
    this.terms = 0;
    this.every = UPDATE_MS;
    ctx.world.levels = null;
    ctx.world.stats = null;
    ctx.world.statsApi = { refresh: () => this.refresh() };
    exec("sh", ["-c", 'printf "%s" "${CLANKSHIRE_STATE_DIR:-$HOME/.local/state/clankshire}"'])
      .then((r) => { this.dir = r && r.code === 0 ? String(r.stdout || "") : null; })
      .catch(() => {});
  },

  refresh() {
    this.due = Math.min(this.due, Date.now());
  },

  fakeOn(world) {
    return !!(world.herdr && world.herdr.fake);
  },

  /** An agent whose blockades this client writes and whose terminal it names (see the head, point 4). */
  mine(world, ag) {
    if (!ag || ag.machine) return false;
    if (this.fakeOn(world) && !this.withFake) return false;
    const core = world.settings ? world.settings.shared_core : null;
    return typeof ag.project === "string" && (ag.project.startsWith("local:") || core === "self");
  },

  charOf(world, ag) {
    const cast = world.cast || {};
    if (cast.extras && cast.extras[ag.address]) return null;
    const byAddress = cast.byAddress || {};
    // an agent the cast does not know yet (seen by the hidden poll): its clankshire.char label
    const c = ag.address in byAddress ? byAddress[ag.address] : ag.char;
    return typeof c === "string" && c && !c.startsWith("extra-") ? c : null;
  },

  /** When the owner of a terminal took it over: its created_ms for a terminal new to this world (or newer than the
   *  owner noted), else the moment this world saw the owner change. */
  sinceOf(term, char, project, created, now) {
    const o = this.owners.get(term);
    let since;
    if (typeof created === "number" && created > 0 && created <= now && (!o || created > o.since)) since = created;
    else if (!o) since = now;
    else if (o.char !== char || o.project !== project) since = now;
    else since = o.since;
    this.owners.set(term, { char, project, since });
    return since;
  },

  termsOf(world, now) {
    const out = {};
    for (const ag of world.agents || []) {
      if (!this.mine(world, ag) || ag.id == null) continue;
      const term = String(ag.id), char = this.charOf(world, ag);
      out[term] = { char, project: ag.project, name: ag.spaceName || null,
        since: this.sinceOf(term, char, ag.project, ag.created, now) };
    }
    return out;
  },

  // ---- the update ------------------------------------------------------------------------------------------------
  async run(world) {
    this.busy = true;
    const t0 = Date.now();
    this.lastRun = t0;
    this.runs++;
    const last = { at: t0, code: null, ms: null, error: null };
    try {
      if (this.tool === undefined) this.tool = await clankshireTool();
      if (this.tool) {
        const terms = this.termsOf(world, t0);
        this.terms = Object.keys(terms).length;
        const r = await exec(this.tool.python, [this.tool.clankshire, "stats", "--update", "--quiet", `--terms=${JSON.stringify(terms)}`]);
        last.code = r ? r.code : null;
        if (!r || r.code !== 0) last.error = String((r && (r.stderr || r.error)) || "no answer").split("\n")[0].slice(0, 200);
      } else {
        last.error = "no tools.json";
      }
      const res = await this.ctx.store.stats("all");
      this.apply(world, res, Date.now());
    } catch (e) {
      last.error = String(e && e.message ? e.message : e).slice(0, 200);
    } finally {
      // what went wrong stays readable: in the chronicle and as an alert (not for "no tools.json": not installed)
      if (world.stats || last.error) world.stats = Object.assign({}, world.stats || {}, { error: last.error });
      this.alert(world, last);
      last.ms = Date.now() - t0;
      this.last = last;
      this.busy = false;
      this.due = Date.now() + this.every;
      world.dirty = true;
      this.ctx.redraw();
    }
  },

  alert(world, last) {
    const err = this.tool && last && last.error ? last.error : null;
    const cur = (world.alerts || []).find((a) => a.code === "stats");
    if (!err) {
      if (cur) clearAlert(world, "stats");
      return;
    }
    if (cur && cur.arg === err) return;   // the same cause: no new banner every run
    clearAlert(world, "stats");
    raise(world, "stats", err);
  },

  apply(world, res, now) {
    const data = res && res.stats && typeof res.stats === "object" ? res.stats : {};
    const source = (res && res.source) || null;
    world.stats = { data, source, at: now, error: null };
    // no statistics in the result: the levels stay; the first statistics of this world or of another source are
    // taken over silently (pure/stats.js followLevels)
    const f = followLevels({ levels: this.levels, adopted: this.adopted, source: this.source }, data, source);
    this.adopted = f.adopted;
    this.source = f.source;
    this.levels = f.levels;
    world.levels = f.levels;
    for (const u of f.ups) this.levelUp(world, u, now);
  },

  levelUp(world, u, now) {
    push(this.levelups, Object.assign({ t: now, shown: world.settings ? world.settings.levels !== false : true }, u));
    if (world.settings && world.settings.levels === false) return;
    this.banners = this.banners.filter((b) => b.char !== u.char && now - b.t < BANNER_MS);
    this.banners.push({ char: u.char, level: u.to, t: now });
    if (typeof this.ctx.sfx === "function") this.ctx.sfx("levelup");
    for (const fig of world.figures ? world.figures.values() : []) {
      if (fig.charId !== u.char || fig.remote || fig.peer || fig.test || fig.isPlayer) continue;
      this.cheer.set(fig.id, { until: now + CHEER_MS, since: now });
    }
  },

  // ---- blockades -------------------------------------------------------------------------------------------------
  log(event, b, how) {
    push(this.logged, { event, terminal: b.terminal, char: b.char, project: b.project, how, t: Date.now() });
    this.logChain = this.logChain.then(async () => {
      if (this.tool === undefined) this.tool = await clankshireTool();
      if (!this.tool) return;
      const args = [this.tool.clankshire, "stats", "--log", event, `--terminal=${b.terminal}`, "--quiet"];
      if (b.char) args.push(`--char=${b.char}`);
      if (b.project) args.push(`--project=${b.project}`);
      if (b.kind) args.push(`--kind=${b.kind}`);
      await exec(this.tool.python, args);
    }).catch(() => {});
  },

  trackBlocks(world, agents, how) {
    const now = new Map();
    for (const ag of agents || []) {
      if (ag.status !== "blocked" || !this.mine(world, ag) || ag.id == null) continue;
      now.set(ag.address, { terminal: String(ag.id), char: this.charOf(world, ag), project: ag.project, kind: ag.kind || null });
    }
    for (const [addr, b] of now) if (!this.blocked.has(addr)) this.log("block", b, how);
    for (const [addr, b] of this.blocked) if (!now.has(addr)) this.log("unblock", b, how);
    this.blocked = now;
  },

  /** The job while the world is hidden (no logic tick): the agents' states from one snapshot of the source. */
  armPoll() {
    if (this.pollJob) return;
    this.pollJob = this.ctx.after(HIDDEN_POLL_MS, (t) => {
      this.pollJob = null;
      this.hiddenPoll(this.ctx.world, t, false);
      this.armPoll();
    });
  },

  hiddenPoll(world, now, force) {
    if (!force && now - this.lastTick < HIDDEN_AFTER_MS) return;     // the logic tick runs: it tracks them
    const src = world.herdr;
    if (!src || typeof src.snapshot !== "function" || (this.fakeOn(world) && !this.withFake)) return;
    const snap = src.snapshot(now);
    const agents = normalizeAgents({ terminals: snap.terminals, spaces: snap.spaces, client: world.settings, now, prev: null });
    this.polls++;
    this.trackBlocks(world, agents, "poll");
  },

  // ---- system interface ------------------------------------------------------------------------------------------
  tick(world, now) {
    this.lastTick = now;
    this.armPoll();
    this.trackBlocks(world, world.agents, "tick");
    if (!this.busy && now >= this.due && now - this.lastRun >= MIN_GAP_MS) this.run(world);
    // the cheer of a level-up: the agents system sets the director's slot every tick, this runs after it
    for (const [id, c] of this.cheer) {
      const fig = world.figures ? world.figures.get(id) : null;
      if (!fig || now >= c.until) {
        this.cheer.delete(id);
        continue;
      }
      if (fig.leg || fig.escort) continue;
      if (fig.anim !== "cheer" || fig.since !== c.since) {
        fig.anim = "cheer";
        fig.since = c.since;
        world.dirty = true;
      }
    }
    if (this.banners.length && this.banners.some((b) => now - b.t >= BANNER_MS)) {
      this.banners = this.banners.filter((b) => now - b.t < BANNER_MS);
      world.dirty = true;
    }
  },

  onEvent(evt, world) {
    if (evt.type === "agent.turn") this.due = Math.min(this.due, Date.now() + TURN_DELAY_MS);
  },

  key(e, world) {
    if (e.action !== "chronicle") return false;
    if (!e.held) this.ctx.openPanel("chronicle");
    return true;
  },

  layers(world, r) {
    const out = { overWorld: [], hud: [] };
    if (!this.banners.length || world.mode === "terminal") return out;
    const s = r.skin, a = r.u.a, S = r.strings;
    if (!S.stats) return out;
    const shown = this.banners.filter((b) => r.now - b.t < BANNER_MS).slice(-BANNER_MAX);
    if (!shown.length) return out;
    const name = (c) => {
      const ch = r.assets ? r.assets.character(c, world.theme) : null;
      const fig = world.figures ? world.figures.get(c) : null;
      return (fig && fig.name) || (ch && ch.name) || c;
    };
    const lines = shown.map((b) => r.assets && s.text(S.stats.levelUp(name(b.char), b.level), { color: s.colors.accent }));
    out.hud.push(div().id("stats-levelup").absolute().left(0).right(0).top(a(EDGE + s.fontPx * 7)).flex().justify_center()
      .child(s.plate(v_flex().items_center().children(lines.filter(Boolean)))));
    return out;
  },

  commands: {
    "debug:stats"(arg, world) {
      const s = String(arg || "");
      const i = s.indexOf(":");
      const verb = i < 0 ? s : s.slice(0, i);
      const rest = i < 0 ? "" : s.slice(i + 1);
      if (verb === "run") {
        this.due = 0;
        this.lastRun = 0;
      } else if (verb === "fake") this.withFake = rest === "on";
      else if (verb === "every") this.every = Math.max(1000, Number(rest) || UPDATE_MS);
      else if (verb === "poll") this.hiddenPoll(world, Date.now(), true);
      else this.cmdError = `debug:stats: unknown verb ${verb}`;
    },
  },

  dump(world) {
    const now = Date.now();
    const d = world.stats && world.stats.data ? world.stats.data : null;
    const levels = {};
    for (const [c, v] of Object.entries(this.levels || {})) levels[c] = v.level;
    return {
      tool: this.tool ? this.tool.clankshire : this.tool === null ? null : "unknown", dir: this.dir, runs: this.runs,
      busy: this.busy, last: this.last, due_in: Math.max(0, this.due - now), adopted: this.adopted, levels,
      levelups: this.levelups.slice(), banner: this.banners.filter((b) => now - b.t < BANNER_MS).map((b) => ({ char: b.char, level: b.level })),
      cheer: [...this.cheer.keys()], blocked: [...this.blocked.keys()], logged: this.logged.slice(),
      source: world.stats ? world.stats.source : null, updated: d ? d.updated || null : null, terms: this.terms,
      since: Object.fromEntries([...this.owners].map(([k, v]) => [k, v.since])), polls: this.polls,
      fake: this.withFake, every: this.every, cmd_error: this.cmdError || null,
    };
  },
};

export default stats;
