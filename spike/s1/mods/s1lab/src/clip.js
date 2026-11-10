// Q1: a sprite sheet shown through a clip window (overflow_hidden parent, sheet at negative left/top).
// cfg: { N, sheet: "testsheet", sheetSize: [256, 384] (art px), cell: [32, 48], items: [{ c, r, x, y }] (x, y in device px) }
import { div, image } from "gpui-kit";

export function render(lab, u) {
  const c = lab.cfg;
  const [cw, ch] = c.cell || [32, 48];
  const [sw, sh] = c.sheetSize || [256, 384];
  const sheet = `mods/s1lab/a/${c.sheet || "testsheet"}@${u.N}x.png`;
  return div().size_full().relative().children((c.items || []).map((it, i) =>
    div().id(`clip-${i}`).absolute().left(u.dp(it.x)).top(u.dp(it.y)).w(u.a(cw)).h(u.a(ch)).overflow_hidden()
      .child(image(sheet).id(`sheet-${i}`).absolute().left(u.a(-it.c * cw)).top(u.a(-it.r * ch)).w(u.a(sw)).h(u.a(sh)))));
}
