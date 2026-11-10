// s1reload: hot-reload hygiene (Q14). VERSION is rewritten by run_reload.py; `s1reload.ping` writes it out.
import { View, div, image } from "gpui-kit";
import { nextCommand } from "herdr";
import * as fs from "fs/promises";

const VERSION = 0;

export default class Reload extends View {
  init(_props, cx) {
    this.pings = 0;
    cx.spawn(async () => {
      try { await fs.writeFile("data/s1reload-init.json", JSON.stringify({ version: VERSION, t: Date.now() })); } catch {}
    });
    cx.spawn(async (cx) => {
      for (;;) {
        await nextCommand();
        this.pings++;
        await fs.writeFile("data/s1reload.json", JSON.stringify({ version: VERSION, t: Date.now(), pings: this.pings }));
        cx.notify();
      }
    });
  }

  render() {
    return div().id("root").relative().size_full().bg("#203020").text_color("#ffffff")
      .child(image("mods/s1reload/pic.png").id("pic").absolute().left(32).top(32).w(51.2).h(51.2))
      .child(div().absolute().left(32).top(120).child(`version ${VERSION}`));
  }
}
