// Q2: crispness. Items (x, y in device px):
//   { kind: "img1x" }   fig@1x.png at its art size in script px (what happens if you do nothing)
//   { kind: "imgN" }    fig@Nx.png sized in device px through dp()
//   { kind: "svg", k }  fig.svg (rect pixels) at k device px per art px
//   { kind: "move", x1, y1, dur, what: "imgN" | "sheet" }  starts at (x, y), goes to (x1, y1) on `go` (linear)
import { div, image } from "gpui-kit";

export function start(lab) {
  lab.state = { moved: false, goAt: 0 };
}

export function command(lab, c) {
  if (c === "go") { lab.state.moved = !lab.state.moved; lab.state.goAt = Date.now(); lab.note("go", { moved: lab.state.moved }); }
}

export function dump(lab) { return lab.state; }

function sprite(what, u, id) {
  if (what === "sheet") {
    // route A: clip window over the sheet, frame (1, 4) = walk down frame 1
    return div().absolute().left(0).top(0).w(u.a(32)).h(u.a(48)).overflow_hidden()
      .child(image(`mods/s1lab/a/sheet@${u.N}x.png`).id(`${id}-sheet`).absolute().left(u.a(-32)).top(u.a(-4 * 48)).w(u.a(128)).h(u.a(384)));
  }
  return image(`mods/s1lab/a/fig@${u.N}x.png`).id(`${id}-img`).absolute().left(0).top(0).w(u.a(32)).h(u.a(48));
}

export function render(lab, u) {
  const c = lab.cfg;
  const st = lab.state;
  return div().size_full().relative().children((c.items || []).map((it, i) => {
    const id = `crisp-${i}`;
    switch (it.kind) {
      case "img1x":
        return image("mods/s1lab/a/fig@1x.png").id(id).absolute().left(u.dp(it.x)).top(u.dp(it.y)).w(32).h(48);
      case "imgN":
        return image(`mods/s1lab/a/fig@${u.N}x.png`).id(id).absolute().left(u.dp(it.x)).top(u.dp(it.y)).w(u.a(32)).h(u.a(48));
      case "svg":
        return image("mods/s1lab/a/fig.svg").id(id).absolute().left(u.dp(it.x)).top(u.dp(it.y)).w(u.dp(32 * it.k)).h(u.dp(48 * it.k));
      case "move": {
        const x = st.moved ? it.x1 : it.x, y = st.moved ? it.y1 : it.y;
        return div().id(id).absolute().left(u.dp(x)).top(u.dp(y)).w(u.a(32)).h(u.a(48))
          .transition("left", { duration: it.dur, easing: "linear" }).transition("top", { duration: it.dur, easing: "linear" })
          .child(sprite(it.what || "imgN", u, id));
      }
      default:
        return div();
    }
  }));
}
