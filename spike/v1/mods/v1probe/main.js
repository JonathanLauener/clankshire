// v1probe: V1 facts probe for herdr-app 0.1.15.
// - an 8 Hz timer that counts ticks and calls cx.notify(); render() counts draws (visible vs hidden window),
// - dumps every key of window() (to see undocumented fields), the runtime exports of "herdr" and "gpui-base",
// - commands (herdr-app do v1probe.<cmd>): dump:<token>, notify:<level>:<title>, notice:<json> (from v1toast),
//   run:<command>:<json> (a failing app command makes an app toast). The dump carries terminals() as the mod sees it.
// The dump goes to <appHome>/data/v1probe/dump.json through a temporary file and mv; "req" is the token.
import { View, div } from "gpui-kit";
import * as H from "herdr";
import * as B from "gpui-base";
import * as fs from "fs/promises";

const dir = () => `${H.appHome()}/data/v1probe`;

export default class V1Probe extends View {
  init(_p, cx) {
    this.ticks = 0;
    this.renders = 0;
    this.notices = [];
    this.events = [];
    this.windows = [];
    this.lastWin = null;
    this.seq = 0;
    cx.timer.every(125, (cx) => {
      this.ticks++;
      const w = JSON.stringify(H.window());
      if (w !== this.lastWin) { this.lastWin = w; this.windows.push({ t: Date.now(), w: JSON.parse(w) }); if (this.windows.length > 50) this.windows.shift(); }
      cx.notify();
    });
    cx.spawn(async (cx) => {
      await fs.mkdir(dir(), { recursive: true }).catch(() => {});
      for (;;) {
        const c = await H.nextCommand();
        try { await this.command(c, cx); } catch (e) { this.log("error", { c, e: String(e) }); }
      }
    });
  }

  log(type, data = {}) {
    this.events.push({ t: Date.now(), type, ...data });
    if (this.events.length > 200) this.events.shift();
  }

  async command(c, cx) {
    const [verb, ...rest] = c.split(":");
    const arg = rest.join(":");
    if (verb === "dump") {
      const tmp = `${dir()}/dump.json.tmp`;
      await fs.writeFile(tmp, JSON.stringify(this.dump(arg || null), null, 1));
      await H.exec("mv", ["-f", tmp, `${dir()}/dump.json`]);
    } else if (verb === "notify") {
      const [level, ...title] = rest;
      const id = H.notify({ title: title.join(":") || "v1", body: "v1 body", level: level || "info", timeout: 8000 });
      this.log("notify", { id, level });
    } else if (verb === "notice") {
      let p = null;
      try { p = JSON.parse(decodeURIComponent(arg)); } catch (_e) { p = { raw: arg }; }
      this.notices.push({ t: Date.now(), props: p });
    } else if (verb === "run") {
      const [name, ...json] = rest;
      try { await H.run(name, json.length ? JSON.parse(json.join(":")) : undefined); this.log("run", { name, ok: true }); }
      catch (e) { this.log("run", { name, ok: false, e: String(e) }); }
    } else {
      this.log("unknown", { c });
    }
    cx.notify();
  }

  dump(req) {
    let win = null;
    try { win = H.window(); } catch (e) { win = { error: String(e) }; }
    return {
      seq: ++this.seq, t: Date.now(), req, ticks: this.ticks, renders: this.renders,
      window: win, window_keys: win ? Object.keys(win).sort() : [], windows: this.windows,
      herdr_exports: Object.keys(H).sort(), base_exports: Object.keys(B).sort(),
      notices: this.notices, events: this.events, terminals: H.terminals(),
    };
  }

  render() {
    this.renders++;
    return div().id("v1probe").size_full().bg("#14161c").text_color("#d0d4dc").p(8)
      .child(`v1probe ticks ${this.ticks} renders ${this.renders} notices ${this.notices.length}`);
  }
}
