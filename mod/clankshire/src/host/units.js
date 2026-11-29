// units.js - lengths, display scale and the scale step N (Spec 02 §2; plan/FACTS.md "N und Skalierung").
// The only module that converts lengths. Technique from spike/s1/mods/renderlab/.
//
//   makeUnits()                 -> u: one object for the whole mod; set(zoom, scale, N) in every render.
//     u.dp(n)    n device pixels as a script length = n / (zoom * scale)
//     u.a(n)     n drawing pixels (Zeichenpixel)   = dp(n * N)
//     u.aLoop(n) the same for .loop() values, which skip the zoom: n * N / scale
//     u.devToArt(n) device pixels -> drawing pixels (n / N)
//   deviceSize(size, scale) -> [w, h] device pixels of a size from on_size_change (logical, without zoom)
//   chooseN(deviceWidth, available, tile, minTiles, override)
//       largest N in `available` that still shows at least `minTiles` tiles across the window (none: the smallest);
//       `override` (client.json "n", the settings menu) wins when the build has files for it. minTiles comes from
//       the theme (theme.json view.min_tiles, pure/theme.js minTilesOf; default MIN_TILES = 24).
//   detectScale(client) -> { scale, how }   hyprctl (this window's monitor), else screenshot width /
//       viewport width, else client.json "scale", else 1. client.json "scale_via": "shot" or "client" skips
//       the earlier ways (to test the fallbacks).
//   readZoom() -> settings().zoom (read it in every render: a zoom change sends no size event).
// Sizes from on_size_change are logical pixels without the zoom (plan/facts/S1.md Q3):
// device pixels = size * scale.
import { exec, settings, appHome } from "herdr";
import * as fs from "fs/promises";
import { MIN_TILES } from "../pure/theme.js";

export { MIN_TILES };

export function makeUnits() {
  const u = { zoom: 1, scale: 1, N: 1 };
  u.set = (zoom, scale, N) => {
    u.zoom = zoom > 0 ? zoom : 1;
    u.scale = scale > 0 ? scale : 1;
    u.N = N >= 1 ? N : 1;
    return u;
  };
  u.dp = (n) => n / (u.zoom * u.scale);
  u.a = (n) => u.dp(n * u.N);
  u.aLoop = (n) => (n * u.N) / u.scale;
  u.devToArt = (n) => n / u.N;
  return u;
}

export function deviceSize(size, scale) {
  return [size.width * scale, size.height * scale];
}

export function readZoom() {
  const z = Number(settings()?.zoom);
  return z > 0 ? z : 1;
}

export function chooseN(deviceWidth, available, tile, minTiles = MIN_TILES, override = null) {
  const have = (available || []).map(Number).filter((n) => n >= 1).sort((x, y) => x - y);
  if (!have.length) return 1;
  const want = Number(override);
  if (want >= 1 && have.includes(want)) return want;
  const min = Number(minTiles) > 0 ? Number(minTiles) : MIN_TILES;
  const ok = have.filter((n) => deviceWidth / (tile * n) >= min);
  return ok.length ? ok[ok.length - 1] : have[0];
}

/** Display scale of the monitor that shows this window (S1 Q3). Never throws. */
export async function detectScale(client) {
  const via = client?.scale_via;
  if (via !== "shot" && via !== "client") try {
    const pid = (await exec("sh", ["-c", "echo $PPID"])).stdout.trim();
    const clients = JSON.parse((await exec("hyprctl", ["clients", "-j"])).stdout);
    const me = clients.find((c) => String(c.pid) === pid);
    const mons = JSON.parse((await exec("hyprctl", ["monitors", "-j"])).stdout);
    const mon = mons.find((m) => m.id === me?.monitor);
    if (mon?.scale > 0) return { scale: mon.scale, how: "hyprctl" };
  } catch {}
  if (via !== "client") try {
    const dir = `${appHome()}/data/clankshire`;
    await fs.mkdir(dir, { recursive: true });
    const file = `${dir}/scale.png`;
    await exec("herdr-app", ["shot", file]);
    const png = await fs.readFile(file);
    const b = new Uint8Array(png.buffer, png.byteOffset + 16, 4);         // IHDR width, big endian
    const width = ((b[0] << 24) | (b[1] << 16) | (b[2] << 8) | b[3]) >>> 0;
    const vp = globalThis.window.viewport_size();
    if (width > 0 && vp?.width > 0) return { scale: Math.round((width / vp.width) * 100) / 100, how: "shot" };
  } catch {}
  const s = Number(client?.scale);
  if (s > 0) return { scale: s, how: "client" };
  return { scale: 1, how: "default" };
}
