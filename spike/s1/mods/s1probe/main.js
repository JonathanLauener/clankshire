// s1probe: checks the basics the lab relies on (commands from outside, file output, exec, sizes).
import { View, div } from "gpui-kit";
import { exec, settings, window as hwin, nextCommand, appHome, shared, setShared } from "herdr";
import * as fs from "fs/promises";

export default class Probe extends View {
  init(_props, cx) {
    this.log = [];
    this.size = null;
    this.cmds = [];
    if (!shared("frame.welcomed")) setShared("frame.welcomed", "skipped");
    cx.spawn(async (cx) => {
      for (;;) {
        const c = await nextCommand();
        this.cmds.push(c);
        await this.dump(c);
        cx.notify();
      }
    });
    cx.spawn(async (cx) => {
      await this.dump("init");
    });
  }

  async dump(why) {
    const out = { why, t: Date.now(), cmds: this.cmds, size: this.size, zoom: settings()?.zoom, win: hwin(), appHome: appHome() };
    try { out.vp = globalThis.window?.viewport_size?.(); } catch (e) { out.vpErr = String(e); }
    try { out.bounds = globalThis.window?.bounds?.(); } catch (e) { out.bErr = String(e); }
    try {
      const r = await exec("sh", ["-c", "echo $PPID; echo ${HYPRLAND_INSTANCE_SIGNATURE:-none}; hyprctl monitors -j | head -c 200"]);
      out.sh = r.stdout;
    } catch (e) { out.shErr = String(e); }
    try { await fs.mkdir("data/s1probe", { recursive: true }); } catch (e) { out.mkErr = String(e); }
    try { await fs.writeFile("data/s1probe/dump.json", JSON.stringify(out, null, 1)); } catch (e) { out.wErr = String(e); console.log("write failed", String(e)); }
  }

  render(cx) {
    return div().id("root").size_full().bg("#203040").text_color("#ffffff").p(20)
      .on_size_change((size, cx) => { this.size = size; cx.notify(); })
      .child(`probe ${JSON.stringify(this.size)} cmds=${this.cmds.join(",")}`);
  }
}
