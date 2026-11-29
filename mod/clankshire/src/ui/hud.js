// hud.js - the always visible, small HUD (Spec 04 §2) in the screen layer (Spec 02 §4 point 7).
// A3 draws: top left project, map and clock; bottom right the counters over all projects and the error sign.
// Later packages add their parts here: filter badge (C3), key hints (A4). E1: the weather sign (world.weather.shown,
// systems/weather.js) as the last word of the top left plate, only while a weather is shown (not clear, not off, not
// in an interior). B4: the waypoint's line
// under the top left plate (ui/waypoint.js waypointBadge: arrow, name, distance in tiles).
// C4: the newest alert (alerts.js) as a banner at the top centre for its first seconds, with the help key.
// C3: while a filter is active (systems/filter.js) its badge stands under the top left plate ("Filter: 2 projects") and
// the counters count only the agents it shows (world.agentShown; "show blocked always" keeps the waiting ones).
//
//   counts(agents)          -> { working, waiting, done } (waiting = blocked or error)
//   filterBadge(world, strings) -> the badge's text while a filter is active, else null
//   projectName(world, strings) -> the text top left: world.json name, space name, key or "no project"
//   hudElements(world, r)   -> [elements] (absolute, over the world); notes world.hudDrawn { counts, badge } (C3: what
//                             it drew, systems/filter.js dump "hud")
//   clockText(now, strings) -> "HH:MM" (the logic tick redraws when it changes)
import { div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { keyName } from "../strings.js";
import { waypointBadge } from "./waypoint.js";
import { banner, alertText } from "../alerts.js";

const EDGE = 4;     // distance from the window edge, drawing pixels

export function counts(agents) {
  const c = { working: 0, waiting: 0, done: 0 };
  for (const ag of agents || []) {
    if (ag.status === "working") c.working++;
    else if (ag.status === "blocked" || ag.status === "error") c.waiting++;
    else if (ag.status === "done") c.done++;
  }
  return c;
}

export function filterBadge(world, strings) {
  const api = world && world.filterApi;
  if (!api || !api.active()) return null;
  const f = api.get();
  return strings.filter.badge({ projects: f.projects.length, states: f.states.length, activities: f.activities.length,
    chars: f.chars.length, text: f.text.trim() });
}

export function clockText(now, strings) {
  return strings.clock(new Date(now));
}

// The name from world.json, else the name of the project's space (world.projectName, systems/agents.js, B1), else
// the key itself.
export function projectName(world, strings) {
  const key = world.projectKey;
  const p = key && world.worldFile && world.worldFile.projects ? world.worldFile.projects[key] : null;
  return (p && p.name) || (key != null && world.projectName) || key || strings.noProject;
}

export function hudElements(world, r) {
  const a = r.u.a;
  const skin = r.skin;
  const S = r.strings;
  const out = [];
  const mapName = world.map ? world.map.name || world.mapId : S.noMap;
  const wx = world.weather && world.weather.shown;
  const wxSign = wx && S.weather && S.weather.sign ? S.weather.sign[wx] || null : null;      // E1
  world.hudWeather = wxSign;
  const topLeft = v_flex().id("hud-tl").absolute().left(a(EDGE)).top(a(EDGE)).gap(a(1))
    .child(skin.plate(h_flex().gap(a(skin.fontPx)).child(div().child(projectName(world, S)))
      .child(div().child(mapName)).child(div().child(clockText(r.now, S)))
      .children(wxSign ? [div().id("hud-weather").text_color(skin.colors.dim).child(wxSign)] : [])));
  const wp = world.waypoint ? waypointBadge(world, r) : null;
  const badge = filterBadge(world, S);
  out.push(topLeft.children([badge ? skin.plate(div().id("hud-filter").text_color(skin.colors.warn).child(badge)) : null, wp]
    .filter(Boolean)));

  const shown = typeof world.agentShown === "function" ? (world.agents || []).filter((ag) => world.agentShown(ag.address))
    : world.agents;
  const c = counts(shown);
  const br = h_flex().id("hud-br").absolute().right(a(EDGE)).bottom(a(EDGE)).gap(a(skin.fontPx / 2));
  const err = world.errors && world.errors.length
    ? skin.plate(div().text_color(skin.colors.warn).child(`⚠ ${S.errorsCount(world.errors.length)}`))
    : null;
  out.push(br.children([err, skin.plate(div().child(S.counter(c.working, c.waiting, c.done)))].filter(Boolean)));
  world.hudDrawn = { counts: c, badge };   // C3: what the HUD last drew (dump systems.filter.hud), for the tests

  // C4: the newest problem in words (alerts.js) as a banner at the top for BANNER_MS; the help lists every one
  const b = banner(world, r.now);
  if (b) {
    const help = (world.keys && world.keys.help && world.keys.help[0]) || "h";
    out.push(div().id("hud-alert").absolute().left(0).right(0).top(a(EDGE + skin.fontPx * 2)).flex().justify_center()
      .child(skin.plate(v_flex().max_w(a(360)).child(div().text_color(skin.colors.warn).child(alertText(b, S, world)))
        .child(div().text_color(skin.colors.dim).child(S.alertHint(keyName(help, S)))))));
  }

  if (world.hints && world.hints.length) {
    out.push(h_flex().id("hud-bl").absolute().left(a(EDGE)).bottom(a(EDGE)).gap(a(skin.fontPx))
      .children(world.hints.map((h) => skin.plate(skin.keyHint(keyName(h.key, S), (S.hints && S.hints[h.kind]) || h.label)))));
  }
  return out;
}
