// testpanel.js - the smallest panel (Spec 02 §9), for tests of the panel interface (debug:open:test[:<arg>]).
// Not listed in registry.js; debug.js adds it. Shows how a panel uses the skin and ctx. Its state lives in
// world.panel. Argument "close-after-<ms>": the panel closes itself through ctx.after and ctx.closePanel (the way
// back from a panel to the engine) and gives the keyboard to the map (ctx.focusMap).
import { div } from "gpui-kit";

export default {
  id: "test",
  init(ctx) {
    this.ctx = ctx;
    this.timer = null;
    this.autoClosed = 0;
  },
  open(world, args) {
    world.panel.keys = 0;
    const m = /^close-after-(\d+)$/.exec(String(args || ""));
    if (m) {
      this.timer = this.ctx.after(Number(m[1]), () => {
        this.timer = null;
        this.autoClosed++;
        this.ctx.closePanel();
        this.ctx.focusMap();
      });
    }
  },
  close(world) {
    if (this.timer) this.timer.cancel();
    this.timer = null;
  },
  key(e, world) {
    if (e && e.key === "escape") return false;   // Esc closes (the engine does it)
    world.panel.keys++;
    return true;
  },
  render(world, r) {
    const s = r.skin;
    const p = s.panel([
      s.text(r.strings.testPanelText),
      world.panel.args ? s.chip(String(world.panel.args)) : null,
      s.keyHint(r.strings.keyNames.escape, r.strings.keyClose),
    ], { id: "panel-test", title: r.strings.testPanelTitle });
    return div().id("panel-test-box").absolute().left(0).top(0).size_full().flex().items_center().justify_center().child(p);
  },
  dump(world) {
    return { keys: world.panel.keys, ctx: !!this.ctx, auto_closed: this.autoClosed, timer: !!this.timer };
  },
};
