// pause.js - the pause menu (Spec 04 §14), simple version of package A4: Weiter · Bewegung · Ruheplatz · Hilfe.
// Settings follow in package C4. Esc in the world opens it (input.js), Esc or "Weiter" closes it; W/S or the arrows
// choose, E or Enter confirms. The world goes on behind it, the player stands (an open panel empties the held keys).
// "Bewegung: <Name>" (G2, the user wants to playtest every movement mode): E/Enter or right switches to the next
// mode, left to the previous one; the mode is written to client.json "movement" at once (player.js MODES, takes
// effect when the player decides next) and the line below the list says what it does.
// "Ruheplatz: frei / zur Kachel" (third G2 user test, to try both): where the figure of the movement mode free rests.
// E/Enter, left or right toggles client.json "free_drift_after_s" between 0 (frei: it stays where it was let go and
// sits there) and the default 5 s (zur Kachel: it drifts slowly onto the nearest tile, then sits; player.js), saved
// at once; the line below says what it does (and that it only applies to "Frei").
// "Einstellungen" (package M1) opens the settings (ui/settings.js, args { from: "pause" }); their Esc comes back here
// with that line chosen (open(world, { sel: "settings" })). The menu is at most PANEL_W drawing pixels wide and never
// wider than the window (skin.panelWidth); the line below the list wraps (I1: a half wide window cut it off).
// "Klassische Ansicht" (Spec 04 §14, package M2): layout.switch main, the normal Herdr layout.
// The key hints name the current keys of up/down, interact and back (settings.js menuKey), so a rebound key shows.
import { div } from "gpui-kit";
import { run } from "herdr";
import { MODES, DEFAULT_MODE, DRIFT_AFTER_S, DRIFT_S } from "../player.js";
import { menuKey } from "./settings.js";

const ITEMS = ["resume", "movement", "rest", "settings", "help", "classic"];
export const PANEL_W = 240;               // drawing pixels
const CHANGE = ["movement", "rest"];       // lines that left/right and E/Enter change

function currentMode(world) {
  const m = world.settings ? world.settings.movement : undefined;
  return MODES.includes(m) ? m : DEFAULT_MODE;
}

/** client.json "free_drift_after_s" / "free_drift_s" as player.js reads them (missing or not a number: default). */
function seconds(world, key, def) {
  const v = world.settings ? world.settings[key] : undefined;
  if (v === undefined || v === null || v === "") return def;
  const n = Number(v);
  return Number.isFinite(n) ? Math.max(0, n) : def;
}

function currentRest(world) {
  return seconds(world, "free_drift_after_s", DRIFT_AFTER_S) > 0 ? "tile" : "free";
}

/** The texts the menu shows now (strings.js, read at every render): the list lines and the line below them. */
function texts(world, S) {
  const sel = world.panel.sel || 0;
  const mode = currentMode(world);
  const rest = currentRest(world);
  const label = (id) => (id === "movement" ? S.pauseItems.movement(S.movementNames[mode] || mode)
    : id === "rest" ? S.pauseItems.rest(S.restNames[rest])
    : id === "settings" ? S.settings.pauseItem : S.pauseItems[id]);
  let hint;
  if (ITEMS[sel] === "rest") {
    hint = rest === "tile"
      ? S.restHints.tile(seconds(world, "free_drift_after_s", DRIFT_AFTER_S), seconds(world, "free_drift_s", DRIFT_S))
      : S.restHints.free;
    if (mode !== "free") hint = `${hint} ${S.restHints.onlyFree}`;
  } else {
    hint = S.movementHints[mode] || "";
  }
  return { labels: ITEMS.map(label), hint };
}

export default {
  id: "pause",
  init(ctx) {
    this.ctx = ctx;
  },
  open(world, args) {
    const back = args && typeof args === "object" ? ITEMS.indexOf(args.sel) : -1;
    world.panel.sel = back >= 0 ? back : 0;
    world.panel.chosen = null;
  },
  key(e, world) {
    const p = world.panel;
    const item = ITEMS[p.sel];
    if (e.action === "up") p.sel = (p.sel + ITEMS.length - 1) % ITEMS.length;
    else if (e.action === "down") p.sel = (p.sel + 1) % ITEMS.length;
    else if (e.action === "interact" && !e.held) this.choose(world, item);
    else if (CHANGE.includes(item) && (e.action === "left" || e.action === "right") && !e.held) {
      if (item === "movement") this.cycle(world, e.action === "left" ? -1 : 1);
      else this.toggleRest(world);
    } else if (e.action === "help" && !e.held) this.choose(world, "help");
    else return e.action !== "back";       // Esc: not used, the engine closes the panel
    return true;
  },
  choose(world, item) {
    world.panel.chosen = item;
    if (item === "resume") this.ctx.closePanel();
    else if (item === "help") this.ctx.openPanel("help");
    else if (item === "settings") this.ctx.openPanel("settings", { from: "pause" });
    else if (item === "movement") this.cycle(world, 1);
    else if (item === "rest") this.toggleRest(world);
    else if (item === "classic") this.classic(world);
  },
  /** "Klassische Ansicht" (Spec 04 §14, added by M2): the normal Herdr layout; the same chord leads back. */
  classic(world) {
    try {
      run("layout.switch", { name: "main" });
    } catch (e) {
      world.errors.push({ t: Date.now(), where: "pause.classic", msg: String(e && e.message ? e.message : e) });
    }
  },
  /** The next (step 1) or previous (-1) movement mode: in force at once and saved in client.json. */
  cycle(world, step) {
    const i = MODES.indexOf(currentMode(world));
    const mode = MODES[(i + step + MODES.length) % MODES.length];
    this.setClient(world, "movement", mode);
  },
  /** Ruheplatz: frei (free_drift_after_s 0) <-> zur Kachel (the default seconds); in force at once, saved. */
  toggleRest(world) {
    this.setClient(world, "free_drift_after_s", currentRest(world) === "tile" ? 0 : DRIFT_AFTER_S);
  },
  /** One client setting: into world.settings and client.json at once, settings.changed for the systems. */
  setClient(world, key, value) {
    world.settings[key] = value;
    world.panel.changes = (world.panel.changes || 0) + 1;
    const store = this.ctx.store;
    if (store) {
      const next = Object.assign({}, store.data["client.json"] || {}, { [key]: value });
      store.data["client.json"] = next;
      world.panel.saving = store.save("client.json", next).then(() => {
        world.panel.saved = value;
        world.panel.savedKey = key;
      }, (e) => {
        world.errors.push({ t: Date.now(), where: "client.json", msg: String(e && e.message ? e.message : e) });
      });
    }
    this.ctx.emit("settings.changed", { key, value });
    this.ctx.redraw();
  },
  render(world, r) {
    const s = r.skin, S = r.strings;
    const sel = world.panel.sel || 0;
    const t = texts(world, S);
    const w = s.panelWidth(r.viewArt, PANEL_W);
    world.panel.width = w;
    const box = s.panel([
      s.list(t.labels, sel, { id: "pause-list" }),
      s.text(t.hint, { dim: true, wrap: true }),
      s.keyHints([
        s.keyHint(menuKey(world, S, "updown"), S.keySelect),
        s.keyHint(menuKey(world, S, "interact"), CHANGE.includes(ITEMS[sel]) ? S.keyChange : S.keyConfirm),
        s.keyHint(menuKey(world, S, "back"), S.keyBack),
      ]),
    ], { id: "panel-pause", title: S.pauseTitle, w });
    return div().id("panel-pause-box").absolute().left(0).top(0).size_full().flex().items_center().justify_center().child(box);
  },
  dump(world) {
    const S = this.ctx.strings, t = texts(world, S);
    return { sel: world.panel.sel, item: ITEMS[world.panel.sel], items: ITEMS.slice(), chosen: world.panel.chosen,
      title: S.pauseTitle, labels: t.labels, hint: t.hint,
      movement: currentMode(world), rest: currentRest(world),
      drift_after_s: seconds(world, "free_drift_after_s", DRIFT_AFTER_S),
      saved: world.panel.saved ?? null, saved_key: world.panel.savedKey || null, changes: world.panel.changes || 0,
      width: world.panel.width ?? null,
      hint_keys: { updown: menuKey(world, S, "updown"), interact: menuKey(world, S, "interact"), back: menuKey(world, S, "back") } };
  },
};
