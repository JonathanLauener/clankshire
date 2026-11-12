// help.js - the help panel (Spec 04 §14), simple version of package A4: the key list from the current key map
// (input.js keeps it in world.keys, client.json "keys" overrides it) and the number of errors with the last ones.
// H opens it (everywhere but over a text field; the help key as mapped), Esc closes it.
import { div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { keyName } from "../strings.js";

// Order of the list; actions without a text in the strings table "actions" (strings.js) are left out.
const ORDER = ["walk", "run", "interact", "terminal", "teleport", "answer", "next_notice", "waypoint", "mark_read",
  "overview", "filter",
  "search", "commands", "projects", "chronicle", "shell", "help", "back"];
const GROUPS = { walk: ["up", "left", "down", "right"], answer: ["answer1", "answer2", "answer3"] };
const SHOW_ERRORS = 3;

/** [[label, "W A S D or ↑ ← ↓ →"], …] from world.keys. Not " / " between the keys: "/" is a key (search). */
export function keyRows(world, S) {
  const keys = world.keys || {};
  const or = (S && S.helpKeysOr) || " / ";
  const rows = [];
  for (const id of ORDER) {
    const label = S.actions && S.actions[id];
    if (!label) continue;
    let text;
    if (GROUPS[id]) {
      const lists = GROUPS[id].map((a) => keys[a] || []);
      const n = Math.max(0, ...lists.map((l) => l.length));
      const alts = [];
      for (let i = 0; i < n; i++) {
        const one = lists.map((l) => (l[i] ? keyName(l[i], S) : null)).filter(Boolean);
        if (one.length) alts.push(one.join(" "));
      }
      text = alts.join(or);
    } else {
      text = (keys[id] || []).map((k) => keyName(k, S)).join(or);
    }
    if (text) rows.push([label, text]);
  }
  return rows;
}

export default {
  id: "help",
  init(ctx) {
    this.ctx = ctx;
  },
  key(e) {
    if (e.action === "back") return false;    // the engine closes the panel
    if (e.action === "help" && !e.held) this.ctx.closePanel();   // the help key again: closed
    return true;
  },
  render(world, r) {
    const s = r.skin, S = r.strings, a = r.u.a;
    const rows = keyRows(world, S);
    const table = h_flex().gap(a(s.fontPx))
      .child(v_flex().children(rows.map(([l]) => s.text(l, { dim: true }))))
      .child(v_flex().children(rows.map(([, k]) => s.text(k))));
    const errs = world.errors || [];
    const errBlock = errs.length
      ? v_flex().children([s.text(S.errorsCount(errs.length), { color: s.colors.warn })]
        .concat(errs.slice(-SHOW_ERRORS).map((e) => s.text(`${e.where}: ${e.msg}`, { dim: true }))))
      : s.text(S.helpNoErrors, { dim: true });
    const box = s.panel([
      s.text(S.helpKeys),
      table,
      errBlock,
      s.keyHint(S.keyNames.escape, S.keyClose),
    ], { id: "panel-help", title: S.helpTitle });
    return div().id("panel-help-box").absolute().left(0).top(0).size_full().flex().items_center().justify_center().child(box);
  },
  dump(world) {
    const S = this.ctx.strings, rows = keyRows(world, S);
    return { rows: rows.length, title: S.helpTitle, labels: rows.map(([l]) => l), keys: rows.map(([, k]) => k) };
  },
};
