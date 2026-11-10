// pause.js - the pause menu (Spec 04 §14), simple version of package A4: Weiter · Hilfe. Settings follow in
// package C4. Esc in the world opens it (input.js), Esc or "Weiter" closes it; W/S or the arrows choose, E or Enter
// confirms. The world goes on behind it, the player stands (an open panel empties the held keys).
import { div } from "gpui-kit";
import { h_flex } from "gpui-base";

const ITEMS = ["resume", "help"];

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
    if (e.action === "up") p.sel = (p.sel + ITEMS.length - 1) % ITEMS.length;
    else if (e.action === "down") p.sel = (p.sel + 1) % ITEMS.length;
    else if (e.action === "interact" && !e.held) this.choose(world, ITEMS[p.sel]);
    else if (e.action === "help" && !e.held) this.choose(world, "help");
    else return e.action !== "back";       // Esc: not used, the engine closes the panel
    return true;
  },
  choose(world, item) {
    world.panel.chosen = item;
    if (item === "resume") this.ctx.closePanel();
    else if (item === "help") this.ctx.openPanel("help");
  },
  render(world, r) {
    const s = r.skin, S = r.strings;
    const sel = world.panel.sel || 0;
    const box = s.panel([
      s.list(ITEMS.map((id) => S.pauseItems[id]), sel, { id: "pause-list" }),
      h_flex().gap(r.u.a(s.fontPx)).children([
        s.keyHint(S.keyNames.updown, S.keySelect),
        s.keyHint(S.keyNames.enter, S.keyConfirm),
        s.keyHint(S.keyNames.escape, S.keyBack),
      ]),
    ], { id: "panel-pause", title: S.pauseTitle });
    return div().id("panel-pause-box").absolute().left(0).top(0).size_full().flex().items_center().justify_center().child(box);
  },
  dump(world) {
    return { sel: world.panel.sel, item: ITEMS[world.panel.sel], items: ITEMS.slice(), chosen: world.panel.chosen };
  },
};
