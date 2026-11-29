// registry.js - the systems and panels of the world (Spec 02 §8, §9). One line per entry.
//
// A system is a file in systems/ that default-exports { id, init(ctx), tick(world, now), onEvent(evt, world),
// key(e, world), layers(world, r), animKey(world, now), commands: { "debug:x": (arg, world) => {} }, dump(world) }
// (every member optional but id; animKey (E1): text that changes with a shown frame, "" = nothing animates). key(e, world) gets the keys of the world (no panel open; e.key, e.action from input.js, A4)
// and returns true when it used one (e.g. notices: 1, 2, 3, N, G, R, X).
// A panel is a file in ui/ that default-exports { id, init(ctx), open(world, args), close(world), key(e, world),
// render(world, r), onEvent(evt, world), focusTarget(world), dump(world) } (every member optional but id).
// To add one: import it below and put it into SYSTEMS or PANELS. Order of SYSTEMS = order of calls and layers.
// ctx (engine.js, handed to init of systems and panels): { world, assets, store, strings, units, emit, sfx,
//   notify, walk, walkTo, stop, redraw, openPanel, closePanel, after, focusMap, settle }.
// State: the engine runs every entry as Object.create(<entry>), one object per world, and `this` is that object.
//   Set all state in init() (a layout switch makes a new world from the same module objects, AGENTS.md). Never
//   mutate objects or arrays written into the literal itself: those stay shared between worlds.
// r (render context, main.js): { world, u (units: a, dp, aLoop), N, now, assets, theme, skin, strings, camera,
//   viewArt, animOn }. render() and layers() only describe elements: no paths, no files, no cx.notify().
// Events (ctx.emit / onEvent): Spec 02 §8; A3 sends ui.open, ui.close, figure.arrived, player.moved,
//   player.map, settings.changed. C2: project.changed (travel.js), project.travel (B4, systems/projects.js travels),
//   project.updated { key, why } (the current project's figures anew: travel, an edited entry; systems/agents.js).
// Test-only entries (systems/wander.js, systems/faulty.js, ui/testpanel.js) are added by debug.js, not here.
//
// C3: systems/filter.js (keys M, F, -: the panels below; the filter's dims, notices and counters; the agent order),
//   events filter.changed { why, active }.
// E2: systems/life.js (events life.act, life.cheer, life.welcome, life.messenger, life.update) and ui/news.js.
// E3: systems/stats.js (key K: the chronicle below; world.levels, world.stats, world.statsApi).
// E1: systems/daynight.js (phase, night version, glows, dusk plane; event time.phase; debug:time) and
//   systems/weather.js (clear, rain, fog, snow over the world; event weather.changed; debug:weather). Both draw in
//   overWorld, daynight first; the weather's frames change in the shared animation timer through animKey(world, now)
//   (engine.js animKey, main.js).
// E4: systems/audio.js (ctx.sfx through world.sfx: the theme's sounds, events -> sounds, keys in panels through
//   world.sfxKey; music per phase of the day in its own process, host/audio.js; debug:sfx, debug:music).

import pause from "./ui/pause.js";
import help from "./ui/help.js";
import settings from "./ui/settings.js";
import agents from "./systems/agents.js";
import dialog, { dialogSystem } from "./ui/dialog.js";
import { terminalSystem } from "./terminal.js";
import notices from "./systems/notices.js";
import start, { startSystem } from "./ui/start.js";
import dispatch, { escortSystem } from "./ui/dispatch.js";
import projects, { travelGuard } from "./systems/projects.js";
import projectsPanel from "./ui/projects.js";
import presence from "./systems/presence.js";
import filter from "./systems/filter.js";
import overview from "./ui/overview.js";
import filterPanel from "./ui/filterpanel.js";
import finder from "./ui/finder.js";
import life from "./systems/life.js";
import news from "./ui/news.js";
import stats from "./systems/stats.js";
import chronicle from "./ui/chronicle.js";
import daynight from "./systems/daynight.js";
import weather from "./systems/weather.js";
import audio from "./systems/audio.js";

export const SYSTEMS = [
  travelGuard,           // C2: first: while a travel fades or waits black, every key of the world ends here
  agents,                // B1: agents as figures, fake source (debug:fake, debug:step)
  life,                  // E2: life of the free figures (world.goalOverride over the escort), welcome, messenger; before
                         //     dialogSystem: E on the messenger opens its panel "news" first
  dialogSystem,          // B3: E on a figure opens the dialog view, agent.gone closes it, history in the logic tick
  terminalSystem,        // B3: keys C (own shell) and T (nearest agent's terminal), agent.gone closes its terminal
  notices,               // B4: "needs you" notices top right, quick answers 1/2, terminal 3, N, G teleport, R waypoint, X
  startSystem,           // M2: debug:start:arm (no tick; the start menu itself is the panel below and main.js)
  escortSystem,          // C1: key O (command menu), figures to the leader after a send-off, "follow me"
  projects,              // C2: world.json per space, key P, gates, project.travel, the travel's fade (after agents)
  presence,              // F1: other players through the relay (world.players, figures, talk, answer guard)
  filter,                // C3: keys M, F, - (overview, filter, quick search), dims, agent order (after agents)
  stats,                 // E3: tools/clankshire stats, levels, level-ups (cheer after the agents' slot), blockades, key K
  daynight,              // E1: time of day after the clock: night version, glows, planes (overWorld), time.phase
  weather,               // E1: weather layer over the world (after daynight), HUD sign, random or real source
  audio,                 // E4: sounds of the events (ctx.sfx), music per phase (after daynight: time.phase), last
];

export const PANELS = [
  pause,                 // A4: Esc in the world (Spec 04 §14)
  help,                  // A4: H (K1: no F keys; Spec 04 §14)
  settings,              // M1: from the pause menu (Spec 04 §14): keys, language, movement, display, sound
  dialog,                // B3: the dialog view (Spec 04 §5)
  start,                 // M2: the start menu at the first start of the world (main.js view.start opens it)
  dispatch,              // C1: the command menu (Spec 04 §10): send a character off, tab "Troop"
  projectsPanel,         // C2: the project list (Spec 04 §11): travel, N new project, U map or theme
  overview,              // C3: the overview map (Spec 04 §7): mini map with markers, every agent by project
  filterPanel,           // C3: the filter (Spec 04 §8): projects, state, activity, character, text, templates 1-3
  finder,                // C3: the quick search (Spec 04 §9): text field, at most eight hits
  news,                  // E2: the messenger's news (Herdr update ready: headlines, restart after a confirmation)
  chronicle,             // E3: the chronicle (Spec 04 §13): tabs Troop and Projects, today / 7 days / all time
];
