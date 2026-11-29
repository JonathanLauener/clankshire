// termbar.js - the bar over the terminal dialog (role "termbar", Spec 03 §8, Spec 04 §6; package B3): a second copy of
// this mod in the dialog's first block (34 px). Portrait, name, task, state, the number of waiting notices
// (shared("clankshire.notices"), written by the notices of package B4; without it nothing is shown), the key that closes
// and a close button.
//   - The key that closes is the one the world's hints name (ui/dialog.js leaveKey, W2): the first chord of
//     clankshire.close-terminal in client.json "keys" (the settings' copy of keys.json, M1; read once at the start, the
//     menu cannot be open while the dialog is), else keys/clankshire.json's Ctrl+Q; an emptied list: the fixed
//     Ctrl+Shift+W (pure/keys.js GUARD).
//   - It announces itself at its start and on the command "hello" with run("clankshire.termbar:<overlay>:<terminal>"),
//     so a new map can close a dialog it does not know (hot reload). Every other command is the world's (each shown
//     copy gets every command, Spec 02 §11).
//   - close() (every way the dialog closes) reports run("clankshire.closed:<overlay>"), but only while the map is in the
//     shown layout (after a layout switch the command would fail with an error toast of the app).
//   - F1 (Spec 05 §5): "also open by Lau" while another player talks to this agent (shared("clankshire.presence"),
//     written by systems/presence.js: { talk: { <terminal address as the world sees it>: [names] } }, only agents of
//     the shared realm, so a laptop's local "t3" never shows the players of the shared core's "burg/t3").
//   - The state comes from terminals() every 500 ms (pure/model.js agentStatus), the texts in the language the
//     world handed over (props.lang), the colours and the portrait from the theme (build/manifest.json).
//   - The portrait is drawn 1:1 in device pixels (Spec 02 §2): of the factors the build baked it at, the largest whose
//     height fits the bar (BAR_PX less a small margin, through zoom and display scale, host/units.js); none fits:
//     the smallest, top aligned in a clip window of the bar's height.
//
//   initTermbar(view, cx) / renderTermbar(view) / closeTermbar(view)   main.js, role "termbar"
//   hasWorld(layoutTree)  -> whether the layout shows this mod as the world
//   closeKey(keys)        -> the keystroke that closes ("ctrl-q") from client.json "keys"
//   closeKeyLabel(k, S)   -> its name as the dialog view writes it ("Ctrl+Q", "Strg+Q")
import { div, image } from "gpui-kit";
import { h_flex } from "gpui-base";
import { props, run, nextCommand, closeOverlay, layout, terminals, shared } from "herdr";
import S, { setLang, keyName } from "../strings.js";
import { loadManifest, makeAssets } from "../host/assets.js";
import { agentStatus } from "../pure/model.js";
import { detectScale, readZoom } from "../host/units.js";
import { makeStore } from "../host/store.js";
import { CHORDS, GUARD, keystrokeLabel } from "../pure/keys.js";

const MOD = "clankshire";
const POLL_MS = 500;
const BAR_PX = 34;           // the bar's block (terminal.js BAR_PX), logical pixels
const PORTRAIT_PAD = 4;      // logical pixels above and below the portrait
const FALLBACK = { panel: "#000000", panel_border: "#ffffff", text: "#ffffff", dim: "#a0a0a0", accent: "#ffffff", warn: "#ffffff", ok: "#ffffff" };

export function closeKey(keys) {
  const v = keys && typeof keys === "object" ? keys.close_terminal : undefined;
  const list = Array.isArray(v) ? v.filter((k) => typeof k === "string" && k).map((k) => k.toLowerCase()) : CHORDS.close_terminal;
  return list[0] || GUARD[0];
}

export function closeKeyLabel(k, T = S) {
  const n = T.dialog && T.dialog.keyNames ? T.dialog.keyNames[k] : null;
  return n || keystrokeLabel(k, T.settings && T.settings.mods, (x) => keyName(x, T));
}

export function hasWorld(node) {
  if (!node || typeof node !== "object") return false;
  const c = node.content;
  if (c && c.mod === MOD && (c.props?.role ?? "world") === "world") return true;
  return (Array.isArray(node.children) ? node.children : []).some(hasWorld);
}

function waitingCount() {
  let v = null;
  try {
    v = shared("clankshire.notices");
  } catch {
    v = null;
  }
  if (Array.isArray(v)) return v.filter((n) => n && n.kind && n.kind !== "done").length;
  if (v && typeof v === "object" && Number.isFinite(v.waiting)) return v.waiting;
  return null;
}

function alsoOpen(terminal) {
  let v = null;
  try {
    v = shared("clankshire.presence");
  } catch {
    v = null;
  }
  const t = terminal == null ? "" : String(terminal);
  const names = v && v.talk && typeof v.talk === "object" ? v.talk[t] : null;
  return Array.isArray(names) ? names.filter((x) => typeof x === "string" && x).map((x) => x.slice(0, 32)) : [];
}

function readState(terminal) {
  let list = [];
  try {
    list = terminals();
  } catch {
    list = [];
  }
  const t = (Array.isArray(list) ? list : []).find((x) => x && x.address === terminal) || null;
  if (!t) return { status: null, msg: null };
  return { status: t.status == null && !t.report ? null : agentStatus(t), msg: t.report && t.report.msg ? String(t.report.msg) : null };
}

export function initTermbar(view, cx) {
  const p = props() || {};
  view.bar = { assets: null, state: readState(p.terminal), waiting: waitingCount(), others: alsoOpen(p.terminal), key: "",
    scale: 1, close: closeKey(null) };
  setLang(p.lang);
  if (p.owner !== MOD) return;
  cx.spawn(async (cx) => {
    try {
      const client = await makeStore().load("client.json");
      const k = closeKey(client && client.keys);
      if (k !== view.bar.close) {
        view.bar.close = k;
        cx.notify();
      }
    } catch {}
  });
  const announce = () => {
    const q = props() || {};
    if (q.overlay) run(`${MOD}.termbar:${q.overlay}:${q.terminal ?? ""}`);
  };
  cx.timer.after(0, announce);
  cx.spawn(async () => {
    for (;;) {
      const c = await nextCommand();
      if (c === "hello") announce();               // every other command is the world's
    }
  });
  cx.spawn(async (cx) => {
    try {
      const sc = await detectScale({});
      if (sc && sc.scale > 0 && sc.scale !== view.bar.scale) {
        view.bar.scale = sc.scale;
        cx.notify();
      }
    } catch {}
  });
  cx.spawn(async (cx) => {
    try {
      const A = makeAssets(await loadManifest());
      if (p.theme) A.useTheme(p.theme);
      view.bar.assets = A;
      cx.notify();
    } catch {}
  });
  cx.timer.every(POLL_MS, (cx) => {
    const q = props() || {};
    const st = q.type === "shell" ? { status: null, msg: null } : readState(q.terminal);
    const waiting = waitingCount();
    const others = q.type === "shell" ? [] : alsoOpen(q.terminal);
    const key = JSON.stringify([st, waiting, others]);
    if (key === view.bar.key) return;
    view.bar.key = key;
    view.bar.state = st;
    view.bar.waiting = waiting;
    view.bar.others = others;
    cx.notify();
  });
}

export function renderTermbar(view) {
  const p = props() || {};
  const bar = view.bar || {};
  const A = bar.assets;
  const theme = A ? A.theme() : null;
  const c = Object.assign({}, FALLBACK, (theme && theme.ui && theme.ui.colors) || {});
  const font = theme && theme.ui ? theme.ui.font : null;
  const D = S.dialog;
  const ch = A && p.char ? A.character(p.char, theme) : null;
  const name = p.name || (ch ? ch.name : null) || (p.type === "shell" ? S.ownTent : p.terminal);
  let row = h_flex().id("termbar").size_full().px(10).gap(10).items_center().bg(c.panel).text_color(c.text).text_size(13)
    .border_b_1().border_color(c.panel_border);
  if (font) row = row.font_family(font);
  const pic = ch && ch.portrait && ch.portrait.files ? ch.portrait : null;
  if (pic) {
    const per = readZoom() * (bar.scale || 1);            // device pixels per logical pixel
    const f = portraitFactor(pic, (BAR_PX - 2 * PORTRAIT_PAD) * per);
    const file = f ? A.file(pic.files[String(f.k)]) : null;
    if (file) {
      const dp = (n) => n / per;
      row = row.child(div().id("termbar-portrait").relative().w(dp(f.clipW)).h(dp(f.clipH)).overflow_hidden()
        .child(image(file).absolute().left(dp(-Math.floor((f.w - f.clipW) / 2))).top(0).w(dp(f.w)).h(dp(f.h))));
    }
  }
  row = row.child(div().id("termbar-name").child(String(name ?? "")));
  if (p.task) row = row.child(div().text_color(c.dim).child(String(p.task)));
  const st = bar.state || {};
  if (p.type !== "shell" && st.status) {
    const col = st.status === "blocked" || st.status === "error" ? c.warn : st.status === "done" ? c.ok : c.dim;
    row = row.child(div().text_color(col).child(D.states[st.status] || st.status));
  }
  if (Array.isArray(bar.others) && bar.others.length && S.presence) {
    row = row.child(div().id("termbar-others").text_color(c.warn).child(S.presence.alsoOpen(bar.others.join(", "))));
  }
  row = row.child(div().flex_1());
  if (Number.isFinite(bar.waiting) && bar.waiting > 0) row = row.child(div().text_color(c.warn).child(D.waiting(bar.waiting)));
  row = row.child(div().text_color(c.dim).child(D.closeHint(closeKeyLabel(bar.close || closeKey(null)))));
  row = row.child(div().id("termbar-close").px(8).py(2).cursor_pointer().border_1().border_color(c.panel_border)
    .on_mouse_down("left", (_e, cx) => cx.stop_propagation())
    .on_click(() => {
      const q = props() || {};
      if (q.overlay) closeOverlay(q.overlay);
    })
    .child("✕"));
  return row;
}

/** The portrait's factor for a bar of `maxH` device pixels: the largest baked factor whose height fits, else the
 *  smallest, clipped to maxH (top aligned, centred across) and as wide as high at most. -> { k, w, h, clipW, clipH } or null. */
export function portraitFactor(pic, maxH) {
  if (!pic || !pic.files || !Array.isArray(pic.size)) return null;
  const ks = Object.keys(pic.files).map(Number).filter((k) => Number.isInteger(k) && k >= 1).sort((a, b) => a - b);
  if (!ks.length) return null;
  const fits = ks.filter((k) => pic.size[1] * k <= maxH);
  const k = fits.length ? fits[fits.length - 1] : ks[0];
  const w = pic.size[0] * k, h = pic.size[1] * k;
  const clipH = Math.min(h, Math.max(1, Math.floor(maxH)));
  return { k, w, h, clipW: fits.length ? w : Math.min(w, clipH), clipH };
}

export function closeTermbar() {
  const p = props() || {};
  if (p.owner !== MOD || !p.overlay) return;
  let tree = null;
  try {
    tree = layout();
  } catch {
    tree = null;
  }
  if (hasWorld(tree)) run(`${MOD}.closed:${p.overlay}`);
}
