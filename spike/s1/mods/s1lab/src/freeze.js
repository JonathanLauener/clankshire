// Q9: what keeps running when the window is inactive. Five things side by side (device px):
//   mover   marker going 100 <-> 700 (x) at y 40, linear transitions of 2000 ms chained by cx.timer.after
//   timer   64x64 block at (40, 200) whose colour a 250 ms script timer changes (cx.notify each tick)
//   gif     blink.gif (4 colours, 250 ms) at (140, 200), 64x64
//   loop    white 64x64 block at (240, 200) with .loop("opacity", 0..1, 1000 ms) on black
//   frames  text at (340, 200), .frames(["A", "B", "C", "D"], 250)
import { div, image } from "gpui-kit";

const COLS = ["#ff0000", "#00ff00", "#0000ff", "#ffff00"];

export function start(lab, cx) {
  const st = (lab.state = { right: false, ticks: 0, legs: 0, tickLog: [] });
  const leg = (cx) => {
    st.right = !st.right;
    st.legs++;
    lab.after(cx, 2000, (cx) => { leg(cx); cx.notify(); });
  };
  lab.after(cx, 300, (cx) => { leg(cx); cx.notify(); });
  lab.every(cx, 250, (cx) => {
    st.ticks++;
    st.tickLog.push(Date.now());
    if (st.tickLog.length > 400) st.tickLog.shift();
    cx.notify();
  });
}

export function dump(lab) { return { ticks: lab.state.ticks, legs: lab.state.legs, tickLog: lab.state.tickLog.slice(-80) }; }

export function render(lab, u) {
  const st = lab.state;
  const dp = u.dp;
  return div().size_full().relative().bg("#000000")
    .child(div().id("mover").absolute().left(dp(st.right ? 700 : 100)).top(dp(40)).w(u.a(32)).h(u.a(48))
      .transition("left", { duration: 2000, easing: "linear" })
      .child(image(`mods/s1lab/a/mark_m@${u.N}x.png`).id("mover-img").absolute().left(0).top(0).w(u.a(32)).h(u.a(48))))
    .child(div().id("timer").absolute().left(dp(40)).top(dp(200)).w(dp(64)).h(dp(64)).bg(COLS[st.ticks % 4]))
    .child(image("mods/s1lab/a/blink.gif").id("gif").absolute().left(dp(140)).top(dp(200)).w(dp(64)).h(dp(64)))
    .child(div().id("loop").absolute().left(dp(240)).top(dp(200)).w(dp(64)).h(dp(64)).bg("#ffffff").loop("opacity", { from: 0, to: 1, period: 1000 }))
    .child(div().id("frames").absolute().left(dp(340)).top(dp(200)).w(dp(64)).h(dp(64)).text_size(dp(48)).text_color("#ffffff")
      .frames(["A", "B", "C", "D"], 250));
}
