// skin.js - building blocks for the user interface from the theme's colours (Spec 02 §9, Spec 01 §5 "ui").
// Panels are drawn from fills and borders only; every length goes through units.a() (drawing pixels),
// font sizes are whole multiples of the theme's design size font_px (plan/facts/S1.md Q11).
//
//   makeSkin(theme, units, assets) -> skin
//     skin.colors, skin.font, skin.fontPx
//     panel(children, { id, w, title })   framed panel (fill "panel", border "panel_border", border_px); w (drawing
//                                         pixels, e.g. from panelWidth) fixes its width, so long lines wrap inside
//     panelWidth(viewArt, max)            width of a centred panel in drawing pixels: at most `max`, and never wider
//                                         than the window less a margin of font_px on each side (M1: the pause menu
//                                         ran over the edge of a half wide window)
//     title(text)                         title line in the theme's title font, 2 x font_px
//     text(text, { dim, color, size, wrap })   one text line (size in multiples of font_px, default 1); wrap: as wide
//                                         as its panel and broken into lines there (whitespace normal)
//     keyHints(children)                  a row of keyHint()s that wraps onto a second line when the panel is narrow
//     button(label, { id, selected, onClick })
//     list(items, selected, { id, render })   rows, the selected one marked with the accent colour
//     bar(value, { w, color })            thin progress bar, value 0..1
//     portrait(charId)                    the character's portrait image (manifest), or null
//     keyHint(key, label)                 "[E] ansprechen"
//     chip(text, { color })               small label on a tinted plate
//     input(state)                        text field (gpui-base Input, pattern: shipped mod "prompt")
//     plate(child, { alpha })             dark, half transparent plate for HUD texts
//     alpha(colour, a)                    "#rrggbb" + alpha byte (a 0..1)
import { div, image } from "gpui-kit";
import { v_flex, h_flex, Input } from "gpui-base";

const FALLBACK_COLORS = {
  panel: "#000000", panel_border: "#ffffff", text: "#ffffff", dim: "#a0a0a0",
  accent: "#ffffff", ok: "#ffffff", warn: "#ffffff",
};

export function alpha(colour, a) {
  const c = typeof colour === "string" ? colour : "#000000";
  const hex = c.length === 4 ? "#" + c[1] + c[1] + c[2] + c[2] + c[3] + c[3] : c.slice(0, 7);
  const v = Math.max(0, Math.min(255, Math.round(a * 255)));
  return hex + v.toString(16).padStart(2, "0");
}

export function makeSkin(theme, units, assets) {
  const ui = (theme && theme.ui) || {};
  const colors = Object.assign({}, FALLBACK_COLORS, ui.colors || {});
  const fontPx = ui.font_px > 0 ? ui.font_px : 8;
  const borderPx = ui.border_px > 0 ? ui.border_px : 1;
  const font = ui.font || null;
  const titleFont = ui.title_font || font;
  const a = (n) => units.a(n);
  const fs = (k = 1) => a(fontPx * Math.max(1, Math.round(k)));

  const withFont = (el, f) => (f ? el.font_family(f) : el);

  const skin = { colors, font, titleFont, fontPx, borderPx, alpha };

  skin.textBase = (el) => withFont(el.text_color(colors.text).text_size(fs(1)), font);

  skin.panel = (children, opts = {}) => {
    let p = v_flex().bg(colors.panel).border(a(borderPx)).border_color(colors.panel_border)
      .p(a(fontPx / 2)).gap(a(fontPx / 4)).text_color(colors.text).text_size(fs(1));
    p = withFont(p, font);
    if (opts.id) p = p.id(opts.id);
    if (opts.w) p = p.w(a(opts.w));
    if (opts.title) p = p.child(skin.title(opts.title));
    return p.children((children || []).filter(Boolean));
  };

  skin.panelWidth = (viewArt, max) => {
    const view = Array.isArray(viewArt) && viewArt[0] > 0 ? viewArt[0] : max;
    return Math.max(fontPx * 8, Math.floor(Math.min(max, view - 2 * fontPx)));
  };

  skin.title = (text) => withFont(div().text_size(fs(2)).text_color(colors.text), titleFont).child(String(text ?? ""));

  skin.text = (text, opts = {}) => {
    const color = opts.color || (opts.dim ? colors.dim : colors.text);
    let t = withFont(div().text_color(color).text_size(fs(opts.size || 1)), font);
    if (opts.wrap) t = t.w_full().whitespace_normal();
    return t.child(String(text ?? ""));
  };

  skin.keyHints = (children) => h_flex().flex_wrap().gap(a(fontPx)).children((children || []).filter(Boolean));

  skin.button = (label, opts = {}) => {
    const sel = !!opts.selected;
    let b = div().px(a(fontPx / 2)).py(a(fontPx / 8)).border(a(1))
      .border_color(sel ? colors.accent : colors.panel_border)
      .bg(sel ? alpha(colors.accent, 0.25) : alpha(colors.panel, 0))
      .text_color(colors.text).child(String(label ?? ""));
    if (opts.id) b = b.id(opts.id);
    if (opts.id && opts.onClick) b = b.cursor_pointer().on_click(opts.onClick);
    return b;
  };

  skin.list = (items, selected, opts = {}) => {
    const render = opts.render || ((it) => String(it));
    let l = v_flex().gap(a(fontPx / 8));
    if (opts.id) l = l.id(opts.id);
    return l.children((items || []).map((it, i) => {
      const sel = i === selected;
      return div().px(a(fontPx / 4)).bg(sel ? alpha(colors.accent, 0.3) : alpha(colors.panel, 0))
        .text_color(sel ? colors.text : colors.dim).child(render(it, i, sel));
    }));
  };

  skin.bar = (value, opts = {}) => {
    const w = opts.w || fontPx * 8;
    const v = Math.max(0, Math.min(1, Number(value) || 0));
    return div().relative().w(a(w)).h(a(Math.max(1, borderPx))).bg(alpha(colors.dim, 0.4))
      .child(div().absolute().left(0).top(0).h_full().w(a(w * v)).bg(opts.color || colors.ok));
  };

  skin.portrait = (charId, theme2) => {
    const c = assets.character(charId, theme2 || theme);
    const p = c && c.portrait;
    const file = p && p.files && assets.file(p.files[String(units.N)]);
    if (!file || !Array.isArray(p.size)) return null;
    return image(file).w(a(p.size[0])).h(a(p.size[1]));
  };

  skin.chip = (text, opts = {}) =>
    div().px(a(fontPx / 4)).bg(alpha(opts.color || colors.accent, 0.35)).text_color(colors.text).child(String(text ?? ""));

  skin.keyHint = (key, label) =>
    h_flex().gap(a(fontPx / 4)).items_center()
      .child(div().px(a(fontPx / 4)).border(a(1)).border_color(colors.panel_border).text_color(colors.text).child(String(key)))
      .child(div().text_color(colors.dim).child(String(label ?? "")));

  skin.input = (state, opts = {}) => {
    return Input.new(state).h(a(fontPx * 2)).px(a(fontPx / 2)).border(a(1)).border_color(colors.accent)
      .bg(colors.panel).text_color(colors.text).text_size(fs(1));
  };

  skin.plate = (child, opts = {}) =>
    withFont(div().bg(alpha(colors.panel, opts.alpha ?? 0.75)).px(a(fontPx / 4)).text_color(colors.text).text_size(fs(1)), font)
      .child(child);

  return skin;
}
