// news.js - the messenger's panel (package E2, PLAN §13 "Bote mit Neuigkeiten von Herdr"; Spec 04 §16). Opened by
// systems/life.js when the player talks to the messenger figure (E). Shows that a Herdr update is ready, the headlines
// of its release notes (herdr updates().notes) and two choices: "Restart into the update" and "Later". The restart asks
// once more (Yes / No, No chosen first: nothing is confirmed by accident); only Yes runs it (world.life.apply():
// run("app.update"), a test stub only counts). "Later" stores the version (client.json news_seen) and the messenger
// leaves. W/S or the arrows choose, E/Enter confirms, Esc goes back from the question, else closes.
// Dump: { version, headlines, items, sel, item, confirm, result }.
import { div } from "gpui-kit";
import { menuKey } from "./settings.js";

export const PANEL_W = 300;          // drawing pixels
const MAIN = ["restart", "later"];
const CONFIRM = ["yes", "no"];

function items(p) {
  return p.confirm ? CONFIRM : MAIN;
}

export default {
  id: "news",
  init(ctx) {
    this.ctx = ctx;
  },
  open(world) {
    const p = world.panel;
    p.sel = 0;
    p.confirm = false;
    p.result = null;
  },
  key(e, world) {
    const p = world.panel;
    const list = items(p);
    if (e.action === "up") p.sel = (p.sel + list.length - 1) % list.length;
    else if (e.action === "down") p.sel = (p.sel + 1) % list.length;
    else if (e.action === "interact" && !e.held) this.choose(world, list[p.sel]);
    else if (e.action === "back" && p.confirm) {
      p.confirm = false;
      p.sel = 0;
    } else return e.action !== "back";
    return true;
  },
  choose(world, item) {
    const p = world.panel;
    const api = world.life;
    if (item === "restart") {
      p.confirm = true;
      p.sel = CONFIRM.indexOf("no");
    } else if (item === "no") {
      p.confirm = false;
      p.sel = 0;
    } else if (item === "yes") {
      p.result = api ? api.apply() : { ok: false, error: "no life system" };
      p.confirm = false;
      p.sel = 0;
      if (p.result && p.result.ok) this.ctx.closePanel();
    } else if (item === "later") {
      if (api) api.dismiss();
      this.ctx.closePanel();
    }
  },
  texts(world, S) {
    const p = world.panel;
    const T = S.life.news;
    const info = world.life ? world.life.news() : { version: null, headlines: [] };
    const labels = items(p).map((id) => T[id]);
    return { info, labels, T };
  },
  render(world, r) {
    const s = r.skin, S = r.strings;
    const p = world.panel;
    const { info, labels, T } = this.texts(world, S);
    const w = s.panelWidth(r.viewArt, PANEL_W);
    const kids = [s.text(T.ready(info.version || "?"), { wrap: true })];
    if (info.headlines.length) for (const h of info.headlines) kids.push(s.text(`• ${h}`, { dim: true, wrap: true }));
    else kids.push(s.text(T.none, { dim: true, wrap: true }));
    if (p.confirm) kids.push(s.text(T.confirm, { color: s.colors.warn, wrap: true }));
    if (p.result && !p.result.ok) kids.push(s.text(T.failed(p.result.error || "?"), { color: s.colors.warn, wrap: true }));
    kids.push(s.list(labels, p.sel || 0, { id: "news-list" }));
    kids.push(s.keyHints([
      s.keyHint(menuKey(world, S, "updown"), S.keySelect),
      s.keyHint(menuKey(world, S, "interact"), S.keyConfirm),
      s.keyHint(menuKey(world, S, "back"), S.keyBack),
    ]));
    const box = s.panel(kids, { id: "panel-news", title: T.title, w });
    return div().id("panel-news-box").absolute().left(0).top(0).size_full().flex().items_center().justify_center().child(box);
  },
  dump(world) {
    const p = world.panel;
    const { info, labels } = this.texts(world, this.ctx.strings);
    return { version: info.version, headlines: info.headlines.slice(), items: items(p).slice(), labels, sel: p.sel,
      item: items(p)[p.sel], confirm: !!p.confirm, result: p.result || null };
  },
};
