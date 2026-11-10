// Pure helpers for renderlab (no herdr / gpui import, testable with node).

/** Length units. zoom = settings().zoom, scale = display scale, N = device px per art px (whole number). */
export function makeUnits(zoom, scale, N) {
  const k = zoom * scale;
  const dp = (n) => n / k;               // n device px as script px
  const a = (n) => dp(n * N);            // n art px as script px
  const aLoop = (n) => (n * N) / scale;  // .loop() values are not multiplied by the zoom
  return { zoom, scale, N, dp, a, aLoop };
}

/** Largest N from `available` that still shows at least `minTiles` tiles across `deviceWidth`. */
export function chooseN(deviceWidth, available, tile = 32, minTiles = 24) {
  const ok = available.filter((n) => deviceWidth / (tile * n) >= minTiles).sort((x, y) => y - x);
  return ok[0] ?? Math.min(...available);
}

/** Position on a straight leg { from:[x,y], to:[x,y], t0, dur } at time t. */
export function legPos(leg, t) {
  const k = leg.dur <= 0 ? 1 : Math.max(0, Math.min(1, (t - leg.t0) / leg.dur));
  return [leg.from[0] + (leg.to[0] - leg.from[0]) * k, leg.from[1] + (leg.to[1] - leg.from[1]) * k];
}

/** Map chunks of at most `size` device px for an art map of w x h at scale N. */
export function chunks(w, h, N, size = 1024) {
  const out = [];
  for (let y = 0; y < h * N; y += size) {
    for (let x = 0; x < w * N; x += size) {
      out.push({ x, y, w: Math.min(size, w * N - x), h: Math.min(size, h * N - y), cx: x / size, cy: y / size });
    }
  }
  return out;
}

/** Camera top-left (art px) that centres `p` in a view of `vw` x `vh`, clamped to the map. */
export function cameraFor(p, vw, vh, mw, mh) {
  const cx = mw <= vw ? (mw - vw) / 2 : Math.max(0, Math.min(mw - vw, p[0] - vw / 2));
  const cy = mh <= vh ? (mh - vh) / 2 : Math.max(0, Math.min(mh - vh, p[1] - vh / 2));
  return [Math.round(cx), Math.round(cy)];
}
