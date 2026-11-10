// s1lab: the S1 spike's test bench. Driven from outside:
//   write data/s1lab/cfg.json, then `herdr-app do s1lab.load`; `s1lab.dump` writes data/s1lab/state.json;
//   other commands go to the scene (`s1lab.go`, `s1lab.release`, `s1lab.gen2`, ...).
import { View, div } from "gpui-kit";
import { exec, settings, window as hwin, nextCommand, appHome, shared, setShared, readTextFile } from "herdr";
import * as fs from "fs/promises";
import { makeUnits, pngSize } from "./src/pure/units.js";
import * as clip from "./src/clip.js";
import * as crisp from "./src/crisp.js";
import * as world from "./src/world.js";
import * as font from "./src/font.js";
import * as gen from "./src/gen.js";
import * as freeze from "./src/freeze.js";

const SCENES = { clip, crisp, world, font, gen, freeze };
const DATA = "data/s1lab";

export default class Lab extends View {
  init(_props, cx) {
    if (!shared("frame.welcomed")) setShared("frame.welcomed", "skipped");
    this.cfg = { scene: "blank" };
    this.renders = 0;
    this.renderMs = 0;
    this.log = [];
    this.size = null;
    this.scale = 1.25;
    this.detect = null;
    this.timers = [];
    this.state = {};
    this.loadedAt = 0;
    cx.spawn(async (cx) => {
      for (;;) {
        const c = await nextCommand();
        try { await this.command(c, cx); } catch (e) { this.note("error", { cmd: c, e: String(e), stack: e?.stack }); }
        cx.notify();
      }
    });
    cx.spawn(async (cx) => {
      try { await fs.mkdir(DATA, { recursive: true }); } catch {}
      await this.loadCfg(cx);
      cx.notify();
    });
  }

  note(kind, data) {
    this.log.push({ t: Date.now(), kind, ...(data ?? {}) });
    if (this.log.length > 4000) this.log.splice(0, this.log.length - 4000);
  }

  stopTimers() {
    for (const t of this.timers) { try { t.cancel(); } catch {} }
    this.timers = [];
  }

  every(cx, ms, fn) { const t = cx.timer.every(ms, fn); this.timers.push(t); return t; }
  after(cx, ms, fn) { const t = cx.timer.after(ms, fn); this.timers.push(t); return t; }

  async loadCfg(cx) {
    const text = await readTextFile(`${appHome()}/${DATA}/cfg.json`).catch(() => null);
    if (!text) return;
    this.stopTimers();
    this.cfg = JSON.parse(text);
    this.state = {};
    this.log = [];
    this.renders = 0;
    this.renderMs = 0;
    this.loadedAt = Date.now();
    const sc = SCENES[this.cfg.scene];
    if (sc?.start) sc.start(this, cx);
    this.note("loaded", { scene: this.cfg.scene });
  }

  async command(c, cx) {
    this.note("cmd", { c });
    if (c === "load") return this.loadCfg(cx);
    if (c === "dump") return this.dump();
    if (c === "detect") return this.detectScale();
    const sc = SCENES[this.cfg.scene];
    if (sc?.command) return sc.command(this, c, cx);
  }

  units() {
    const zoom = Number(settings()?.zoom) || 1;
    return makeUnits(zoom, this.cfg.scale || this.scale || 1.25, this.cfg.N || 2);
  }

  /** Display scale two ways: hyprctl (monitor of this window's pid) and screenshot width / viewport width. */
  async detectScale() {
    const out = { t: Date.now(), zoom: settings()?.zoom, size: this.size };
    try { out.viewport = globalThis.window.viewport_size(); } catch (e) { out.vpErr = String(e); }
    try {
      const pid = (await exec("sh", ["-c", "echo $PPID"])).stdout.trim();
      out.pid = pid;
      const clients = JSON.parse((await exec("hyprctl", ["clients", "-j"])).stdout);
      const mons = JSON.parse((await exec("hyprctl", ["monitors", "-j"])).stdout);
      const me = clients.find((c) => String(c.pid) === pid);
      out.client = me ? { monitor: me.monitor, size: me.size, at: me.at, workspace: me.workspace?.id } : null;
      const mon = mons.find((m) => m.id === me?.monitor);
      out.hypr = mon ? { name: mon.name, scale: mon.scale, width: mon.width, height: mon.height } : null;
    } catch (e) { out.hyprErr = String(e); }
    try {
      const file = `${appHome()}/${DATA}/detect-shot.png`;
      const t0 = Date.now();
      await exec("herdr-app", ["shot", file]);
      out.shotMs = Date.now() - t0;
      const png = await fs.readFile(file);
      out.shot = pngSize(png);
      if (out.viewport) out.shotRatio = out.shot.width / out.viewport.width;
    } catch (e) { out.shotErr = String(e); }
    this.detect = out;
    this.note("detect", out);
    await this.dump();
  }

  async dump() {
    const sc = SCENES[this.cfg.scene];
    const out = {
      t: Date.now(), cfg: this.cfg, renders: this.renders, renderMs: this.renderMs, size: this.size,
      zoom: settings()?.zoom, scale: this.scale, win: hwin(), detect: this.detect, loadedAt: this.loadedAt,
      scene: sc?.dump ? sc.dump(this) : null, log: this.log,
    };
    try { out.viewport = globalThis.window.viewport_size(); } catch {}
    await fs.writeFile(`${DATA}/state.json`, JSON.stringify(out));
  }

  render(cx) {
    const t0 = Date.now();
    this.renders++;
    const u = this.units();
    const sc = SCENES[this.cfg.scene];
    const body = sc?.render ? sc.render(this, u, cx) : div().size_full().bg("#101010");
    const el = div().id("root").relative().size_full().overflow_hidden().bg(this.cfg.bg || "#101010")
      .on_size_change((size, cx) => { this.size = size; this.note("size", { size }); cx.notify(); })
      .child(body);
    this.renderMs += Date.now() - t0;
    return el;
  }
}
