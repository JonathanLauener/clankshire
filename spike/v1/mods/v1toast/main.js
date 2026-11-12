// v1toast: V1 toast sink for 0.1.15. Named by the layout root ("toast": "v1toast"). Hands its props to
// v1probe as a command and closes its own overlay at once (nothing async after closeOverlay).
import { View, div } from "gpui-kit";
import { props, closeOverlay, run } from "herdr";

export default class V1Toast extends View {
  init(p) {
    const pr = props() ?? p ?? {};
    if (!pr.overlay) return;
    run(`v1probe.notice:${encodeURIComponent(JSON.stringify({ ...pr, sink_t: Date.now() }))}`);
    closeOverlay(pr.overlay);
  }

  render() {
    return div().id("v1toast").size_full().child(`v1toast: ${props()?.title ?? ""}`);
  }
}
