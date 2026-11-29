// debug.js - debug commands and the state dump (Spec 02 §11). Reached through
// `tools/dev.sh do clankshire.debug:<what>[:<arg>…]`; only the role "world" handles them.
//
//   debug:dump[:<token>]          writes state/dump.json through dump.json.tmp and mv; the token is "req"
//   debug:tp:<x>,<y>[,<map>]      puts the player on a tile (and map)
//   debug:pos:<px>,<py>[,<map>[,<dir>]]   puts the player on a free position in drawing pixels (whole pixels, the
//                                 foot box must be free; movement mode free, player.js placeAt), facing dir if given
//   debug:spawn:<n>[:walk|stand[:<x>,<y>]]   n test figures without agent (systems/wander.js); n = 0 removes them
//   debug:open:<panel>[:<arg>]    opens a panel (registry.js, or the test panel "test")
//   debug:close                   closes the open panel
//   debug:set:<key>:<value>       client setting for this run only (value as JSON if it parses, else text):
//                                 n (2, 3, "auto"), animations (true/false), hide ("hud,tags": layers not drawn,
//                                 for the pixel probe), debug_overlay (true/false), movement (free, corner, snap,
//                                 grid: player.js), sit_after_s, free_drift_after_s, free_drift_s, lang (en, de:
//                                 the texts switch at once, strings.js; the dump shows "lang"), theme (theme id,
//                                 themes.js), project (current project key for this run; themes.js copies it to
//                                 world.projectKey); not written to client.json
//   debug:fig:<id>:<field>:<json> sets one field of a figure (state, bubble, dim, anim, dir, name, agentId)
//   debug:system:faulty           adds the deliberately broken test system (systems/faulty.js)
//   debug:fake:<scenario>[:paused], debug:fake:off|pause|play, debug:step:<ms>, debug:act:<verb>:<terminal>[:<arg>…]
//                                 fake agent source (systems/agents.js, B1)
//   debug:clear[:errors]          empties world.errors (and the error counters of the systems)
//   debug:fault:hc|core|off       C4: pretend hc is missing or the core does not answer (alerts.js), off ends it
//   debug:type:<text>             C4: the text (URI-encoded) into the open panel's text field (settings: name, place)
//   anything else                 commands of the systems (engine.command), else an error in the dump
//
//   writeDump(view, req)  -> the dump object (also written to disk)
//   buildDump(view, req)  -> the dump object (fields may grow, never disappear); view.dumpExtra(d) adds the
//                            fields of later packages
//   debugOverlay(view, r) -> small text block for the screen layer (setting debug_overlay)
import { div } from "gpui-kit";
import { window as appWindow } from "herdr";
import { deviceSize } from "./host/units.js";
import { makeWander } from "./systems/wander.js";
import faulty from "./systems/faulty.js";
import testpanel from "./ui/testpanel.js";
import { posOf, tileOf } from "./state.js";
import { tagLines } from "./ui/tag.js";
import { getLang } from "./strings.js";
import { resolveAnim } from "./pure/anim.js";

const FIG_FIELDS = ["state", "bubble", "dim", "anim", "dir", "name", "agentId"];

function parseValue(s) {
  try {
    return JSON.parse(s);
  } catch {
    return s;
  }
}

export async function debugCommand(view, what, arg, cx) {
  const w = view.world;
  const eng = view.engine;
  if (what === "tp") {
    const parts = arg.split(",");
    const x = Number(parts[0]), y = Number(parts[1]);
    if (!Number.isFinite(x) || !Number.isFinite(y)) throw new Error(`debug:tp needs <x>,<y>: ${arg}`);
    view.teleport([Math.round(x), Math.round(y)], parts[2] ? parts[2].trim() : null);
  } else if (what === "pos") {
    const parts = arg.split(",");
    const x = Number(parts[0]), y = Number(parts[1]);
    if (!Number.isFinite(x) || !Number.isFinite(y)) throw new Error(`debug:pos needs <px>,<py>: ${arg}`);
    view.player.placeAt([x, y], parts[2] ? parts[2].trim() : null, parts[3] ? parts[3].trim() : null);
  } else if (what === "spawn") {
    const [n, mode, at] = arg.split(":");
    const count = Math.max(0, Math.floor(Number(n) || 0));
    const sys = eng.addSystem(makeWander(1));
    if (count === 0) sys.def.clear();
    else {
      const tile = at ? at.split(",").map(Number) : null;
      sys.def.spawn(count, mode || "walk", tile && tile.length === 2 && tile.every(Number.isFinite) ? tile : null);
    }
  } else if (what === "open") {
    const i = arg.indexOf(":");
    const id = i < 0 ? arg : arg.slice(0, i);
    const a = i < 0 ? null : decodeURIComponent(arg.slice(i + 1));
    if (id === testpanel.id && !eng.panels.has(id)) eng.addPanel(testpanel);
    eng.openPanel(id, a);              // the engine empties the held keys (input.clear) on open
  } else if (what === "close") {
    eng.closePanel();
  } else if (what === "set") {
    const i = arg.indexOf(":");
    const key = i < 0 ? arg : arg.slice(0, i);
    const value = i < 0 ? true : parseValue(decodeURIComponent(arg.slice(i + 1)));
    if (!key) throw new Error("debug:set needs a key");
    if (key === "hide") {
      w.hide = {};
      for (const k of String(value || "").split(",").map((s) => s.trim()).filter(Boolean)) w.hide[k] = true;
    } else {
      w.settings[key] = value;
    }
    if (view.player && view.player.settingsChanged) view.player.settingsChanged(key);   // movement: at once
    eng.emit("settings.changed", { key, value, debug: true });
    w.dirty = true;
  } else if (what === "fig") {
    const [id, field, ...v] = arg.split(":");
    const fig = w.figures.get(id);
    if (!fig) throw new Error(`unknown figure ${id}`);
    if (!FIG_FIELDS.includes(field)) throw new Error(`debug:fig cannot set ${field}`);
    fig[field] = parseValue(decodeURIComponent(v.join(":")));
    if (field === "anim") fig.since = Date.now();
    w.dirty = true;
  } else if (what === "system") {
    if (arg === "faulty") eng.addSystem(faulty);
    else throw new Error(`unknown test system ${arg}`);
  } else if (what === "fault") {
    // C4: pretend that hc cannot be started or the core does not answer (host/herdr.js H.fault; main.js shows the
    // alert in the next logic tick); "off" ends both
    const src = w.herdr;
    if (!src || !src.fault) throw new Error("debug:fault needs the agent source");
    if (arg === "off") {
      src.fault = { hc: false, core: false };
      src.hcMissing = false;
      src.coreDown = false;
    } else if (arg === "hc" || arg === "core") {
      src.fault[arg] = true;
      if (arg === "hc") await src.probeHc();
    } else throw new Error(`debug:fault:hc|core|off, not ${arg}`);
    w.dirty = true;
  } else if (what === "type") {
    // C4: text into the open panel's text field without real keys (panel.typeText; the settings' name and place)
    const p = w.panel && eng.panels.get(w.panel.id);
    if (!p || typeof p.typeText !== "function") throw new Error("debug:type needs an open panel with a text field");
    p.typeText(decodeURIComponent(arg));
    w.dirty = true;
  } else if (what === "clear") {
    w.errors = [];
    for (const s of eng.systems) s.errors = s.on ? 0 : s.errors;
    w.dirty = true;
  } else if (!eng.command(`debug:${what}${arg ? ":" + arg : ""}`)) {
    throw new Error(`unknown debug command ${what}`);
  }
}

function figureDump(view, f, now) {
  const w = view.world;
  const ch = view.assets ? view.assets.character(f.charId, w.theme) : null;
  const p = posOf(f, now);
  let tile = null;
  try {
    tile = tileOf(w, f, now);
  } catch {}                                       // a figure on a map the manifest does not know: tile null
  return {
    id: f.id, char: f.charId, agent: f.agentId, map: f.mapId,
    tile, pos: [Math.round(p[0] * 100) / 100, Math.round(p[1] * 100) / 100],
    state: f.state, anim: f.anim, dir: f.dir, moving: !!f.leg,
    goal: f.goal ? f.goal.place || f.goal.kind || null : null,
    tag: view.assets ? tagLines(f, w, view.strings, view.assets) : null,
    bubble: f.bubble, dim: f.dim, steps: f.steps, fallback: ch ? ch.fallback : null, test: f.test,
    // B1: the slot actually drawn (fallback chain of pure/anim.js), the spot and the target of the director's goal
    slot: ch && ch.sprite ? resolveAnim(ch.sprite, f.anim || "idle", f.dir || "down").slot : null,
    spot: f.spot ?? null, target: targetDump(f), stay: f.goal ? !!f.goal.stay : null, hop: f.hop ? f.hop.to : null,
    // B1 rework 1: what the figure's element declared (ui/figure.js figureMotion; the player has player.drawn)
    drawn: f.isPlayer ? null : (f.declLog || []).slice(),
    // E2: the figure's own life (systems/life.js): { act, until (life clock ms), phase } or null
    life: f.life ?? null,
  };
}

function targetDump(f) {
  const t = f.goal && f.goal.target;
  if (!t || !Array.isArray(t.at)) return null;
  return { at: t.at, map: t.map ?? f.mapId, place: t.place ?? null, spot: t.spot ?? null, kind: t.kind ?? null,
    intent: t.intent ?? null };
}

export function buildDump(view, req) {
  const w = view.world;
  const now = Date.now();
  const pl = w.player;
  const eng = view.engine;
  const u = view.units;
  const d = {
    t: now, seq: ++view.seq, req: req ?? null,
    role: view.role, ready: !!view.ready, start_ms: view.readyMs, boot_error: view.bootError || null,
    mode: w.mode, focused: view.input ? view.input.focused() : null,
    window_active: appWindow()?.active ?? null,
    n: view.N || null, scale: view.scale || null, scale_how: view.scaleHow || null, zoom: u ? u.zoom : null,
    view: view.size ? [view.size.width, view.size.height] : null,
    view_dev: view.size && view.scale ? deviceSize(view.size, view.scale) : null,
    view_art: view.viewArt || null,
    project: w.projectKey, theme: w.themeId, map: w.mapId, lang: getLang(),
    map_size: w.map ? [w.map.size[0], w.map.size[1], w.map.tile] : null,
    camera: [w.camera.x, w.camera.y],
    player: {
      map: pl.mapId, tile: pl.tile, pos: posOf(pl, now), dir: pl.dir, moving: !!pl.leg, char: pl.charId, anim: pl.anim,
      fallback: view.assets && pl.charId ? view.assets.character(pl.charId, w.theme).fallback : null,
    },
    figures: [...w.figures.values()].map((f) => figureDump(view, f, now)),
    depth: view.lastDepth || [],
    agents: w.agents, notices: w.notices,
    fake_log: w.fakeLog || null,                    // B1: actions recorded by the fake source (Spec 03 §12)
    panel: eng ? eng.panelDump() : null, overlay: w.overlay,
    timers: { anim: !!view.animTask, logic: !!view.logicOn, jobs: eng ? eng.sched.jobs.size : 0, shown: view.shownHow || null },
    renders: view.renders,
    settings: w.settings, hide: Object.keys(w.hide),
    systems: eng ? eng.dumpSystems() : {},
    events: eng ? eng.events.map((e) => ({ t: e.t, type: e.type, data: e.data })) : [],
    errors: w.errors,
  };
  return view.dumpExtra ? view.dumpExtra(d) : d;    // fields of later packages (A4: input, player, camera, portal)
}

export async function writeDump(view, req) {
  const d = buildDump(view, req);
  await view.store.writeAtomic(`${view.store.dir()}/dump.json`, JSON.stringify(d, null, 1));
  return d;
}

export function debugOverlay(view, r) {
  const w = view.world;
  const lines = view.strings.debugLines({
    N: r.N, scale: view.scale, how: view.scaleHow, zoom: r.u.zoom, map: w.mapId, camera: w.camera,
    figures: w.figures.size, renders: view.renders, anim: !!view.animTask, errors: w.errors.length,
  });
  return div().id("debug-overlay").absolute().left(r.u.a(4)).bottom(r.u.a(20))
    .child(r.skin.plate(div().children(lines.map((l) => div().child(l))), { alpha: 0.85 }));
}
