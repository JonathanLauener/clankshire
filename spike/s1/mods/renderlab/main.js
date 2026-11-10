// renderlab: the smallest mod that shows the drawing technique S1 measured (template for package A3).
// - crisp pixels: art pre-scaled by a whole N, every length through dp()/a() (1 texel = 1 device px)
// - display scale from hyprctl (monitor of this window), fallback: screenshot width / viewport width
// - map in chunks of at most 1024 device px; figure = route A (sheet behind a clip window)
// - walking = one linear transition per straight leg (left/top), next leg from cx.timer.after
// - camera = the world layer with the same linear transition as the walker (lockstep)
// - one shared animation timer (125 ms) that notifies only when the shown frame changes,
//   and only while the window is active
import { View, div, image } from "gpui-kit";
import { exec, settings, window as hwin, appHome } from "herdr";
import * as fs from "fs/promises";
import { makeUnits, chooseN, legPos, chunks, cameraFor } from "./src/pure/units.js";

const ART = "mods/renderlab/a";
const MAP = { w: 1280, h: 768 };                 // art px (drafts/v2/camp_own/terrain-demo.png)
const SCALES = [2, 3];                           // N for which files exist
const TILE = 32;
const CELL = { w: 32, h: 48, ax: 16, ay: 46 };   // figure frame and anchor (feet)
const SHEET = { w: 128, h: 384 };                // 4 columns x 8 rows
const ANIMS = { idle: { row: 0, frames: 2, fps: 2 }, walk: { row: 4, frames: 4, fps: 8 } };  // + direction index
const DIRS = { down: 0, left: 1, right: 2, up: 3 };
const SPEED = 3 * TILE / 1000;                   // art px per ms (3 tiles per second)
const PATROL = [[12, 10], [22, 10], [22, 13], [12, 13]];
const TICK = 125;

async function detectScale() {
  try {
    const pid = (await exec("sh", ["-c", "echo $PPID"])).stdout.trim();
    const clients = JSON.parse((await exec("hyprctl", ["clients", "-j"])).stdout);
    const me = clients.find((c) => String(c.pid) === pid);
    const mons = JSON.parse((await exec("hyprctl", ["monitors", "-j"])).stdout);
    const mon = mons.find((m) => m.id === me?.monitor);
    if (mon?.scale) return { scale: mon.scale, how: "hyprctl" };
  } catch {}
  try {
    const file = `${appHome()}/data/renderlab/scale.png`;
    await fs.mkdir("data/renderlab", { recursive: true });
    await exec("herdr-app", ["shot", file]);
    const png = await fs.readFile(file);
    const width = new DataView(png.buffer, png.byteOffset).getUint32(16);
    const vp = globalThis.window.viewport_size();
    return { scale: Math.round((width / vp.width) * 100) / 100, how: "shot" };
  } catch {}
  return { scale: 1, how: "default" };
}

export default class RenderLab extends View {
  init(_props, cx) {
    this.scale = null;
    this.size = null;
    this.leg = null;
    this.pos = [PATROL[0][0] * TILE + 16, PATROL[0][1] * TILE + 16];
    this.dir = "down";
    this.next = 1;
    this.frameKey = "";
    this.timer = null;
    this.redetect(cx);
    cx.timer.after(800, (cx) => this.walk(cx));
  }

  redetect(cx) {
    cx.spawn(async (cx) => {
      const r = await detectScale();
      this.scale = r.scale;
      this.scaleHow = r.how;
      cx.notify();
    });
  }

  /** Next patrol leg: one linear transition, the following leg starts when this one ends. */
  walk(cx) {
    const to = [PATROL[this.next][0] * TILE + 16, PATROL[this.next][1] * TILE + 16];
    const from = this.leg ? this.leg.to : this.pos;
    const dx = to[0] - from[0], dy = to[1] - from[1];
    this.dir = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "right" : "left") : (dy > 0 ? "down" : "up");
    const dur = Math.round((Math.abs(dx) + Math.abs(dy)) / SPEED);
    this.leg = { from, to, t0: Date.now(), dur };
    this.next = (this.next + 1) % PATROL.length;
    cx.notify();
    cx.timer.after(dur, (cx) => {
      this.pos = to;
      this.leg = null;
      cx.notify();
      cx.timer.after(1500, (cx) => this.walk(cx));  // stand a moment (idle animation)
    });
  }

  anim() { return this.leg ? ANIMS.walk : ANIMS.idle; }

  frame(now) { const a = this.anim(); return Math.floor(now / (1000 / a.fps)) % a.frames; }

  /** One shared timer while the window is active: notify only when the shown frame changes. */
  syncTimer(cx) {
    const want = hwin().active;
    if (want && !this.timer) {
      this.timer = cx.timer.every(TICK, (cx) => {
        const key = `${this.anim().row}:${this.dir}:${this.frame(Date.now())}`;
        if (key !== this.frameKey) { this.frameKey = key; cx.notify(); }
      });
    } else if (!want && this.timer) {
      this.timer.cancel();
      this.timer = null;
    }
  }

  render(cx) {
    const root = div().id("root").relative().size_full().overflow_hidden().bg("#000000")
      .on_size_change((size, cx) => { this.size = size; this.redetect(cx); cx.notify(); });
    if (!this.scale || !this.size) return root;
    this.syncTimer(cx);
    const zoom = Number(settings()?.zoom) || 1;
    const devW = this.size.width * this.scale, devH = this.size.height * this.scale;  // on_size_change: logical px
    const N = chooseN(devW, SCALES);
    const u = makeUnits(zoom, this.scale, N);
    const view = [devW / N, devH / N];  // visible area in art px
    const now = Date.now();
    const target = this.leg ? this.leg.to : this.pos;
    const dur = this.leg ? this.leg.dur : 16;   // declared on every render, also while standing
    const lin = { duration: dur, easing: "linear" };
    const cam = cameraFor(target, view[0], view[1], MAP.w, MAP.h);

    const a = this.anim();
    const row = a.row + DIRS[this.dir];
    const col = this.timer ? this.frame(now) : 0;
    const figure = div().id("hero").absolute()
      .left(u.a(target[0] - CELL.ax)).top(u.a(target[1] - CELL.ay)).w(u.a(CELL.w)).h(u.a(CELL.h))
      .transition("left", lin).transition("top", lin)
      .child(div().absolute().left(0).top(0).w(u.a(CELL.w)).h(u.a(CELL.h)).overflow_hidden()
        .child(image(`${ART}/sheet@${N}x.png`).id("hero-sheet").absolute()
          .left(u.a(-col * CELL.w)).top(u.a(-row * CELL.h)).w(u.a(SHEET.w)).h(u.a(SHEET.h))))
      .child(div().absolute().left(u.a(-4)).top(u.a(-12)).bg("#000000b0").px(u.a(2))
        .font_family("Silkscreen").text_size(u.a(8)).text_color("#ffffff").child("Mira"));

    const world = div().id("world").absolute().left(u.a(-cam[0])).top(u.a(-cam[1])).w(u.a(MAP.w)).h(u.a(MAP.h))
      .transition("left", lin).transition("top", lin)
      .children(chunks(MAP.w, MAP.h, N).map((c) => image(`${ART}/map${N}x-${c.cx}-${c.cy}.png`).id(`chunk-${c.cx}-${c.cy}`)
        .absolute().left(u.dp(c.x)).top(u.dp(c.y)).w(u.dp(c.w)).h(u.dp(c.h))))
      .child(figure);
    return root.child(world)
      .child(div().absolute().left(u.dp(8)).top(u.dp(8)).text_size(u.dp(13)).text_color("#ffffff80")
        .child(`renderlab · Skalierung ${this.scale} (${this.scaleHow}) · Zoom ${zoom} · N ${N}`));
  }
}
