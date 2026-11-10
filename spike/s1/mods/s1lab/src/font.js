// Q11: pixel fonts from the mod's fonts/ folder. Every sample is one row (device px):
// cfg: { rows: [{ family, size (device px), x, y, mode: "plate" | "center", boxW }], text }
// "plate": shrink-wrapped black plate at (x, y). "center": text centred in a box of boxW device px.
import { div } from "gpui-kit";
import { h_flex } from "gpui-base";

export function render(lab, u) {
  const c = lab.cfg;
  const text = c.text || "Hallo Mira 0123";
  return div().size_full().relative().children((c.rows || []).map((r, i) => {
    const t = div().font_family(r.family).text_size(u.dp(r.size)).text_color("#ffffff").child(text);
    if (r.mode === "center") {
      return h_flex().id(`font-${i}`).absolute().left(u.dp(r.x)).top(u.dp(r.y)).w(u.dp(r.boxW)).h(u.dp(r.boxH || r.size * 2))
        .justify_center().items_center().bg("#000000").child(t);
    }
    return div().id(`font-${i}`).absolute().left(u.dp(r.x)).top(u.dp(r.y)).bg("#000000").child(t);
  }));
}
