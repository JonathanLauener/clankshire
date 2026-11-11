// pause.js - the pause menu (Spec 04 §14), simple version of package A4: Weiter · Bewegung · Hilfe. Settings follow
// in package C4. Esc in the world opens it (input.js), Esc or "Weiter" closes it; W/S or the arrows choose, E or
// Enter confirms. The world goes on behind it, the player stands (an open panel empties the held keys).
// "Bewegung: <Name>" (G2, the user wants to playtest every movement mode): E/Enter or right switches to the next
// mode, left to the previous one; the mode is written to client.json "movement" at once (player.js MODES, takes
// effect when the player decides next) and the line below the list says what it does.
import { div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { MODES, DEFAULT_MODE } from "../player.js";

const ITEMS = ["resume", "movement", "help"];

function currentMode(world) {
  const m = world.settings ? world.settings.movement : undefined;
  return MODES.includes(m) ? m : DEFAULT_MODE;
}

export default {
  id: "pause",
  init(ctx) {
    this.ctx = ctx;
  },
  open(world) {
    world.panel.sel = 0;
    world.panel.chosen = null;
  },
  key(e, world) {
    const p = world.panel;
    const item = ITEMS[p.sel];
    if (e.action === "up") p.sel = (p.sel + ITEMS.length - 1) % ITEMS.length;
    else if (e.action === "down") p.sel = (p.sel + 1) % ITEMS.length;
    else if (e.action === "interact" && !e.held) this.choose(world, item);
    else if (item === "movement" && (e.action === "left" || e.action === "right") && !e.held) {
      this.cycle(world, e.action === "left" ? -1 : 1);
    } else if (e.action === "help" && !e.held) this.choose(world, "help");
    else return e.action !== "back";       // Esc: not used, the engine closes the panel
    return true;
  },
  choose(world, item) {
    world.panel.chosen = item;
    if (item === "resume") this.ctx.closePanel();
    else if (item === "help") this.ctx.openPanel("help");
    else if (item === "movement") this.cycle(world, 1);
  },
  /** The next (step 1) or previous (-1) movement mode: in force at once and saved in client.json. */
  cycle(world, step) {
    const i = MODES.indexOf(currentMode(world));
    const mode = MODES[(i + step + MODES.length) % MODES.length];
    world.settings.movement = mode;
    world.panel.changes = (world.panel.changes || 0) + 1;
    const store = this.ctx.store;
    if (store) {
      const next = Object.assign({}, store.data["client.json"] || {}, { movement: mode });
      store.data["client.json"] = next;
      world.panel.saving = store.save("client.json", next).then(() => { world.panel.saved = mode; }, (e) => {
        world.errors.push({ t: Date.now(), where: "client.json", msg: String(e && e.message ? e.message : e) });
      });
    }
    this.ctx.emit("settings.changed", { key: "movement", value: mode });
    this.ctx.redraw();
  },
  render(world, r) {
    const s = r.skin, S = r.strings;
    const sel = world.panel.sel || 0;
    const mode = currentMode(world);
    const label = (id) => (id === "movement" ? S.pauseItems.movement(S.movementNames[mode] || mode) : S.pauseItems[id]);
    const box = s.panel([
      s.list(ITEMS.map(label), sel, { id: "pause-list" }),
      s.text(S.movementHints[mode] || "", { dim: true }),
      h_flex().gap(r.u.a(s.fontPx)).children([
        s.keyHint(S.keyNames.updown, S.keySelect),
        s.keyHint(S.keyNames.enter, ITEMS[sel] === "movement" ? S.keyChange : S.keyConfirm),
        s.keyHint(S.keyNames.escape, S.keyBack),
      ]),
    ], { id: "panel-pause", title: S.pauseTitle });
    return div().id("panel-pause-box").absolute().left(0).top(0).size_full().flex().items_center().justify_center().child(box);
  },
  dump(world) {
    return { sel: world.panel.sel, item: ITEMS[world.panel.sel], items: ITEMS.slice(), chosen: world.panel.chosen,
      movement: currentMode(world), saved: world.panel.saved || null, changes: world.panel.changes || 0 };
  },
};
