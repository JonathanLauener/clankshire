// f0ltoast: toast sink for the F0L layout ("toast": "f0ltoast"). Hands every app toast (e.g. "Layout changed
// elsewhere") to f0lnet as a command and closes its own overlay at once (pattern of spike/v1/mods/v1toast).
import { View, div } from "gpui-kit";
import { props, closeOverlay, run } from "herdr";

export default class F0lToast extends View {
  init(p) {
    const pr = props() ?? p ?? {};
    if (!pr.overlay) return;
    run(`f0lnet.notice:${encodeURIComponent(JSON.stringify({ ...pr, sink_t: Date.now() }))}`);
    closeOverlay(pr.overlay);
  }

  render() {
    return div().id("f0ltoast").size_full().child(`f0ltoast: ${props()?.title ?? ""}`);
  }
}
