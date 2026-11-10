// Q10: images written at run time (ImageMagick through exec, pure JS through zlib) and shown with image().
// Commands: gen1 (red, first write), gen2 (green, same names), gen3 (blue, new names).
// Slots (device px, 64x64 each): 0 magick->data, 1 js->data, 2 magick->mods/s1lab-gen, 3 js->mods/s1lab-gen.
import { div, image } from "gpui-kit";
import { exec, appHome } from "herdr";
import * as fs from "fs/promises";
import * as zlib from "zlib";
import { encodePng } from "./pure/units.js";

const COLOURS = { gen1: [255, 0, 0], gen2: [0, 255, 0], gen3: [0, 0, 255] };

export function start(lab) {
  lab.state = { names: null, writes: [] };
}

export function dump(lab) { return lab.state; }

function solid(rgb) {
  const px = new Uint8Array(32 * 32 * 4);
  for (let i = 0; i < 32 * 32; i++) { px[i * 4] = rgb[0]; px[i * 4 + 1] = rgb[1]; px[i * 4 + 2] = rgb[2]; px[i * 4 + 3] = 255; }
  return encodePng(32, 32, px, (b) => zlib.deflateSync(b));
}

export async function command(lab, c) {
  if (c === "gen4") {
    // a file written into the mod's own folder: does it reload the mod?
    try { await fs.mkdir("mods/s1lab/gen", { recursive: true }); } catch {}
    await fs.writeFile("mods/s1lab/gen/own.png", solid([255, 255, 255]));
    lab.note("gen4", {});
    return;
  }
  const rgb = COLOURS[c];
  if (!rgb) return;
  const suffix = c === "gen3" ? "-3" : "";
  const names = [`data/s1lab/gen_m${suffix}.png`, `data/s1lab/gen_j${suffix}.png`, `mods/s1lab-gen/gen_m${suffix}.png`, `mods/s1lab-gen/gen_j${suffix}.png`];
  try { await fs.mkdir("mods/s1lab-gen", { recursive: true }); } catch {}
  const hex = "#" + rgb.map((v) => v.toString(16).padStart(2, "0")).join("");
  const t0 = Date.now();
  for (const i of [0, 2]) {
    const r = await exec("magick", ["-size", "32x32", `xc:${hex}`, `PNG32:${appHome()}/${names[i]}`]);
    lab.state.writes.push({ c, file: names[i], code: r.code, ms: Date.now() - t0 });
  }
  const png = solid(rgb);
  for (const i of [1, 3]) {
    const t1 = Date.now();
    await fs.writeFile(names[i], png);
    lab.state.writes.push({ c, file: names[i], bytes: png.length, ms: Date.now() - t1 });
  }
  lab.state.names = names;
  lab.note("gen", { c, names });
}

export function render(lab, u) {
  const names = lab.state.names;
  if (!names) return div();
  return div().size_full().relative().children(names.map((n, i) =>
    image(n).id(`gen-${i}`).absolute().left(u.dp(40 + i * 100)).top(u.dp(40)).w(u.dp(64)).h(u.dp(64))));
}
