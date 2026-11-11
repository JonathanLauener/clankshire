// portals.js - doors and gates of a map (Spec 01 §4 "portals", Spec 02 §6, Spec 04 §12).
//   door: entering the tile (player.js ends every run ON the first portal tile; movement mode free: when the foot
//         point enters it, never by resting or drifting, pure/freemove.js restPoint/driftTarget) locks the input, fades a black
//         plate in over 150 ms, switches the map, puts the player on the spawn of the target map (portal.spawn, else
//         "default") and fades out again. Keys held through the fade walk on afterwards. positions.json keeps the
//         tile the player left from and the new one.
//   gate: sends ui.open with panel "projects" (the panel follows in package C2).
// A spawn may lie on a door (testfeld "haus_aus"): standing there does not trigger it, only entering it again.
//
//   createPortals(view) -> portals
//     at(mapId, tile)          portal on that tile of that map, or null
//     enter(portal, how)       door: starts the change (true: the caller stops); gate: ui.open (false)
//     locked()                 true while the screen fades to black (input locked)
//     fadeElement(r)           the black plate for the screen layer: always drawn (opacity 0 at rest, a fixed id,
//                              transition declared in every render, so the first fade is animated too)
//     dump()                   { phase, portal, changes, gates }
import { div } from "gpui-kit";
import { mapOf } from "./state.js";

export const FADE_MS = 150;
const JOB = "portal";

export function createPortals(view) {
  return {
    phase: null,          // null | "out" (fading to black, input locked) | "in" (fading back)
    portal: null,
    changes: 0,
    gates: 0,
    since: 0,

    get world() {
      return view.world;
    },

    at(mapId, tile) {
      const m = mapOf(this.world, view.assets || null, mapId);
      if (!m || !Array.isArray(m.portals)) return null;
      return m.portals.find((p) => Array.isArray(p.at) && p.at[0] === tile[0] && p.at[1] === tile[1]) || null;
    },

    locked() {
      return this.phase === "out";
    },

    enter(portal, how) {
      if (!portal) return false;
      const w = this.world, eng = view.engine;
      if (portal.kind === "gate") {
        this.gates++;
        eng.emit("ui.open", { panel: "projects", args: { gate: [portal.at[0], portal.at[1]], map: w.mapId, how } });
        return false;
      }
      if (portal.kind !== "door" || this.phase === "out") return this.phase === "out";
      const now = Date.now();
      this.phase = "out";
      this.portal = { at: [portal.at[0], portal.at[1]], to: portal.to, spawn: portal.spawn || null, from: w.mapId, how };
      this.since = now;
      if (view.player) view.player.savePosition(now);
      w.dirty = true;
      eng.sched.at(JOB, now + FADE_MS, (t) => this.change(t));
      return true;
    },

    /** Black screen: switch the map, stand on the spawn, fade back. */
    change(now) {
      const w = this.world, eng = view.engine;
      const pt = this.portal;
      this.phase = "in";
      this.since = now;
      w.dirty = true;
      eng.sched.at(JOB, now + FADE_MS, () => {
        this.phase = null;
      });
      const m = pt && pt.to ? mapOf(w, view.assets || null, pt.to) : null;
      if (!m) {
        eng.error("portal", new Error(`door ${pt ? pt.from + " " + pt.at.join(",") : "?"}: unknown map ${pt ? pt.to : "?"}`));
        if (view.player) view.player.update("portal-failed");
        return;
      }
      const spawns = m.spawns || {};
      const sp = (pt.spawn && spawns[pt.spawn]) || spawns.default || [0, 0, "down"];
      this.changes++;
      view.player.teleport([sp[0], sp[1]], pt.to, sp[2] || null);   // emits player.map, saves, walks on if held
      view.player.savePosition(now);
    },

    fadeElement(r) {
      const o = this.phase === "out" ? 1 : 0;
      return div().id("portal-fade").absolute().left(0).top(0).size_full().bg("#000000").opacity(o)
        .transition("opacity", { duration: FADE_MS, easing: "linear" });
    },

    dump() {
      return { phase: this.phase, portal: this.portal, changes: this.changes, gates: this.gates };
    },
  };
}
