// hud.js - the always visible, small HUD (Spec 04 §2) in the screen layer (Spec 02 §4 point 7).
// A3 draws: top left project, map and clock; bottom right the counters over all projects and the error sign.
// Later packages add their parts here: weather sign (E1), filter badge (C3), key hints (A4). B4: the waypoint's line
// under the top left plate (ui/waypoint.js waypointBadge: arrow, name, distance in tiles).
//
//   counts(agents)          -> { working, waiting, done } (waiting = blocked or error)
//   projectName(world, strings) -> the text top left: world.json name, space name, key or "no project"
//   hudElements(world, r)   -> [elements] (absolute, over the world)
//   clockText(now, strings) -> "HH:MM" (the logic tick redraws when it changes)
import { div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { keyName } from "../strings.js";
import { waypointBadge } from "./waypoint.js";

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
  const topLeft = v_flex().id("hud-tl").absolute().left(a(EDGE)).top(a(EDGE)).gap(a(1))
    .child(skin.plate(h_flex().gap(a(skin.fontPx)).child(div().child(projectName(world, S)))
      .child(div().child(mapName)).child(div().child(clockText(r.now, S)))));
  const wp = world.waypoint ? waypointBadge(world, r) : null;
  out.push(wp ? topLeft.child(wp) : topLeft);

  const c = counts(world.agents);
  const br = h_flex().id("hud-br").absolute().right(a(EDGE)).bottom(a(EDGE)).gap(a(skin.fontPx / 2));
  const err = world.errors && world.errors.length
    ? skin.plate(div().text_color(skin.colors.warn).child(`⚠ ${S.errorsCount(world.errors.length)}`))
    : null;
  out.push(br.children([err, skin.plate(div().child(S.counter(c.working, c.waiting, c.done)))].filter(Boolean)));

  if (world.hints && world.hints.length) {
    out.push(h_flex().id("hud-bl").absolute().left(a(EDGE)).bottom(a(EDGE)).gap(a(skin.fontPx))
      .children(world.hints.map((h) => skin.plate(skin.keyHint(keyName(h.key, S), (S.hints && S.hints[h.kind]) || h.label)))));
  }
  return out;
}
