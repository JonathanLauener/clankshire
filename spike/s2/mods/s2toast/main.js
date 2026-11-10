// s2toast: spike S2 toast sink. Named by the layout root ("toast": "s2toast") or copied over the
// shipped `toast` folder. It closes its own overlay at once and hands the notification to the map
// as a command: focuslab.notice:<encodeURIComponent(JSON of its props)>. Its tasks end with the
// overlay, so nothing async (no file write) may come after closeOverlay.

import { View, div } from "gpui-kit";
import { props, closeOverlay, run } from "herdr";

export default class S2Toast extends View {
  init(p, cx) {
    const pr = props() ?? p ?? {};
    const t = Date.now();
    if (!pr.overlay) return;                        // `herdr-app check` renders it without one
    run(`focuslab.notice:${encodeURIComponent(JSON.stringify({ ...pr, sink_t: t }))}`);
    closeOverlay(pr.overlay);
  }

  render() {
    const p = props() ?? {};
    return div().id("s2toast").size_full().p(8).bg("#402020").text_color("#ffffff").child(`s2toast: ${p.title ?? ""}`);
  }
}
