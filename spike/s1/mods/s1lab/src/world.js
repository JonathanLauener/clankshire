// The world scene: map, figures, tags, walkers, camera, avatar. Used for cost, walking, y-sort, map size, tags.
// cfg (art px unless noted):
//   N, map: "chunks" | "single" | "big" | "bigchunks" | "none", cam: [x, y] (top-left)
//   camMode: "static" | "pan" | "follow", panTo: [x, y], panDur, follow: "lock" | "spring", spring: { response, damping }
//   figs, figKind: "sheet" | "stack" | "gif" | "mark", stand: "walk" | "idle", animHz (0 = no timer)
//   tags, tagMode: "layer" | "child", tagStyle: "text" | "block"
//   walkers, walk: "random" | "lanes", walkSpeed (tiles/s), area: [x0, y0, x1, y1], resortHz, ysort, noid
//   avatar: { mode: "chain" | "long", from: [tx, ty], tiles, speed, releaseAfter, kind }
import { div, image } from "gpui-kit";
import { legPos, rng } from "./pure/units.js";

const TILE = 32;
const CW = 32, CH = 48, AX = 16, AY = 46;
const DIRS = ["down", "left", "right", "up"];
const MARKS = ["m", "c", "y", "g", "o", "b", "r", "w"];

export function start(lab, cx) {
  const c = lab.cfg;
  const N = c.N || 2;
  const big = c.map === "big" || c.map === "bigchunks";
  const st = (lab.state = {
    tick: 0, sig: "", figs: [], walkLegs: 0, notifies: 0, lateness: [], ticks: 0,
    mapW: big ? 4096 / 2 : 1280, mapH: big ? 3072 / 2 : 768,
    cam: { x: c.cam?.[0] ?? 0, y: c.cam?.[1] ?? 0, leg: null }, avatar: null,
  });
  const rand = rng(c.seed ?? 1);
  const area = c.area || [st.cam.x + 32, st.cam.y + 64, st.cam.x + 900, st.cam.y + 480];
  const n = c.figs ?? 0;
  const cols = Math.max(1, Math.ceil(Math.sqrt((n * (area[2] - area[0])) / (area[3] - area[1]))));
  const rows = Math.max(1, Math.ceil(n / cols));
  for (let i = 0; i < n; i++) {
    let x = Math.round(area[0] + ((i % cols) + 0.5) * ((area[2] - area[0]) / cols));
    let y = Math.round(area[1] + (Math.floor(i / cols) + 0.5) * ((area[3] - area[1]) / rows));
    if (c.walk === "lanes") { x = Math.round(area[0] + (i + 0.5) * ((area[2] - area[0]) / n)); y = i % 2 ? area[3] : area[1]; }
    st.figs.push({ i, pos: [x, y], leg: null, dir: 0, phase: Math.floor(rand() * 4), mark: MARKS[i % MARKS.length], walker: i < (c.walkers ?? 0) });
  }
  // walkers
  const speed = (c.walkSpeed ?? 3) * TILE / 1000; // art px per ms
  const nextLeg = (f, cx) => {
    const now = Date.now();
    const from = f.leg ? f.leg.to : f.pos;
    let to;
    if (c.walk === "lanes") {
      to = [from[0], from[1] <= area[1] + 1 ? area[3] : area[1]];
    } else {
      const horiz = (f.legs = (f.legs || 0) + 1) % 2 === 0;
      const tx = Math.floor(area[0] / TILE + rand() * ((area[2] - area[0]) / TILE)) * TILE + 16;
      const ty = Math.floor(area[1] / TILE + rand() * ((area[3] - area[1]) / TILE)) * TILE + 16;
      to = horiz ? [tx, from[1]] : [from[0], ty];
      if (to[0] === from[0] && to[1] === from[1]) to = horiz ? [from[0] + TILE, from[1]] : [from[0], from[1] + TILE];
    }
    const dist = Math.abs(to[0] - from[0]) + Math.abs(to[1] - from[1]);
    const sp = c.walk === "lanes" ? speed * (1 + (f.i % 4) * 0.35) : speed;
    const dur = Math.max(16, Math.round(dist / sp));
    f.pos = from;
    f.leg = { from, to, t0: now, dur };
    f.dir = to[1] > from[1] ? 0 : to[0] < from[0] ? 1 : to[0] > from[0] ? 2 : 3;
    st.walkLegs++;
    lab.after(cx, dur, (cx) => { nextLeg(f, cx); cx.notify(); });
  };
  for (const f of st.figs) if (f.walker) nextLeg(f, cx);

  // the shared animation timer: advances frames, notifies only when a visible frame changes
  if (c.animHz > 0) {
    lab.every(cx, Math.round(1000 / c.animHz), (cx) => {
      st.ticks++;
      st.tick++;
      const sig = String(st.tick);
      if (sig !== st.sig) { st.sig = sig; st.notifies++; cx.notify(); }
    });
  }
  // re-render only (forces depth re-sorting while transitions run)
  if (c.resortHz > 0) lab.every(cx, Math.round(1000 / c.resortHz), (cx) => { st.notifies++; cx.notify(); });

  // camera pan back and forth
  if (c.camMode === "pan") {
    const a = [st.cam.x, st.cam.y], b = c.panTo || [st.cam.x + 300, st.cam.y];
    let toB = true;
    const pan = (cx) => {
      const from = toB ? a : b, to = toB ? b : a;
      st.cam.leg = { from, to, t0: Date.now(), dur: c.panDur || 3000 };
      st.cam.x = to[0]; st.cam.y = to[1];
      toB = !toB;
      lab.after(cx, c.panDur || 3000, (cx) => { pan(cx); cx.notify(); });
    };
    lab.after(cx, c.panDelay ?? 300, (cx) => { pan(cx); cx.notify(); });
  }
  if (c.avatar) {
    const av = c.avatar;
    const p = [av.from[0] * TILE + 16, av.from[1] * TILE + 16];
    st.avatar = { pos: p, leg: null, legs: [], mode: av.mode, speed: (av.speed ?? 4.5) * TILE / 1000, done: false };
  }
}

function avatarGo(lab, cx) {
  const c = lab.cfg, st = lab.state, av = st.avatar, A = c.avatar;
  const dir = A.dir || [1, 0];
  const tileDur = Math.round(TILE / av.speed);
  const start = av.leg ? av.leg.to : av.pos;
  av.legs = [];
  const setLeg = (from, to, dur) => {
    const now = Date.now();
    av.leg = { from, to, t0: now, dur };
    av.legs.push({ t0: now, from, to, dur });
  };
  if (A.mode === "chain") {
    let k = 0;
    const step = (cx, planned) => {
      const now = Date.now();
      if (planned) st.lateness.push(now - planned);
      if (k >= A.tiles) { av.done = true; return; }
      const from = av.leg ? av.leg.to : start;
      const to = [from[0] + dir[0] * TILE, from[1] + dir[1] * TILE];
      setLeg(from, to, tileDur);
      k++;
      const plannedEnd = now + tileDur;
      lab.after(cx, tileDur, (cx) => { step(cx, plannedEnd); cx.notify(); });
    };
    step(cx, 0);
  } else {
    const to = [start[0] + dir[0] * TILE * A.tiles, start[1] + dir[1] * TILE * A.tiles];
    setLeg(start, to, tileDur * A.tiles);
    if (A.releaseAfter) {
      lab.after(cx, A.releaseAfter, (cx) => {
        const now = Date.now();
        const p = legPos(av.leg, now);
        // next tile centre ahead in the walking direction
        const axis = dir[0] !== 0 ? 0 : 1, sgn = dir[axis];
        const rel = (p[axis] - 16) / TILE;
        const nextT = sgn > 0 ? Math.ceil(rel + 1e-6) : Math.floor(rel - 1e-6);
        const to2 = [...p];
        to2[axis] = nextT * TILE + 16;
        to2[1 - axis] = av.leg.to[1 - axis];
        const dist = Math.abs(to2[axis] - p[axis]);
        setLeg(p, to2, Math.max(16, Math.round(dist / av.speed)));
        av.release = { at: now, pos: p, to: to2 };
        cx.notify();
      });
    }
  }
}

export function command(lab, c, cx) {
  if (c === "go" && lab.state.avatar) avatarGo(lab, cx);
}

export function dump(lab) {
  const st = lab.state;
  return {
    tick: st.tick, ticks: st.ticks, notifies: st.notifies, walkLegs: st.walkLegs, lateness: st.lateness,
    avatar: st.avatar && { legs: st.avatar.legs, release: st.avatar.release, done: st.avatar.done },
    cam: st.cam, figs: st.figs.slice(0, 12).map((f) => ({ i: f.i, pos: f.pos, leg: f.leg })),
  };
}

function mapLayer(c, u, st) {
  const N = u.N;
  if (c.map === "none") return [];
  if (c.map === "single") return [image(`mods/s1lab/a/map@${N}x.png`).id("map").absolute().left(0).top(0).w(u.a(st.mapW)).h(u.a(st.mapH))];
  if (c.map === "big") return [image("mods/s1lab/a/big4096.png").id("map").absolute().left(0).top(0).w(u.dp(4096)).h(u.dp(3072))];
  const out = [];
  const W = c.map === "bigchunks" ? 4096 : st.mapW * N, H = c.map === "bigchunks" ? 3072 : st.mapH * N;
  const name = c.map === "bigchunks" ? "big" : `map${N}x`;
  for (let y = 0; y < H; y += 1024) {
    for (let x = 0; x < W; x += 1024) {
      const w = Math.min(1024, W - x), h = Math.min(1024, H - y);
      out.push(image(`mods/s1lab/a/${name}-${x / 1024}-${y / 1024}.png`).id(`chunk-${x}-${y}`).absolute()
        .left(u.dp(x)).top(u.dp(y)).w(u.dp(w)).h(u.dp(h)));
    }
  }
  return out;
}

function frameOf(c, st, f) {
  const n = f.walker || c.stand === "walk" ? 4 : 2;
  return c.animHz > 0 ? (st.tick + f.phase) % n : 0;
}

function body(c, u, st, f, id) {
  const kind = c.figKind || "sheet";
  const frame = frameOf(c, st, f);
  const ids = !c.noid;
  if (kind === "mark") {
    let im = image(`mods/s1lab/a/mark_${f.mark}@${u.N}x.png`);
    if (ids) im = im.id(`${id}-m`);
    return im.absolute().left(0).top(0).w(u.a(CW)).h(u.a(CH));
  }
  if (kind === "gif") return image(`mods/s1lab/a/walk@${u.N}x.gif`).id(`${id}-g`).absolute().left(0).top(0).w(u.a(CW)).h(u.a(CH));
  if (kind === "stack") {
    return div().absolute().left(0).top(0).w(u.a(CW)).h(u.a(CH)).children([0, 1, 2, 3].map((k) =>
      image(`mods/s1lab/a/walkdown${k}@${u.N}x.png`).id(`${id}-f${k}`).absolute().left(0).top(0).w(u.a(CW)).h(u.a(CH)).opacity(k === frame ? 1 : 0)));
  }
  const row = f.walker || c.stand === "walk" ? 4 + f.dir : f.dir;
  const sheet = `mods/s1lab/a/p${String(f.i % 20).padStart(2, "0")}@${u.N}x.png`;
  return div().absolute().left(0).top(0).w(u.a(CW)).h(u.a(CH)).overflow_hidden()
    .child(image(sheet).id(`${id}-s`).absolute().left(u.a(-frame * CW)).top(u.a(-row * CH)).w(u.a(128)).h(u.a(384)));
}

function tagEl(c, u, f) {
  if (c.tagStyle === "block") return div().w(u.a(20)).h(u.a(6)).bg("#00ffff");
  return div().bg("#000000b0").px(u.a(2)).font_family("Silkscreen").text_size(u.a(8)).text_color("#ffffff").child(`Figur ${f.i}`);
}

function moving(el, dur) {
  return el.transition("left", { duration: dur, easing: "linear" }).transition("top", { duration: dur, easing: "linear" });
}

export function render(lab, u) {
  const c = lab.cfg, st = lab.state;
  if (!st.figs) return div();
  const now = Date.now();
  const vis = lab.size ? [lab.size.width * u.scale / u.N, lab.size.height * u.scale / u.N] : [947, 511];

  // camera target and its motion
  let camX = st.cam.x, camY = st.cam.y, camEl = (el) => moving(el, st.cam.leg ? st.cam.leg.dur : 16);
  const av = st.avatar;
  if (av && c.camMode === "follow") {
    const tgt = c.follow === "spring" && c.camTarget === "current" && av.leg ? legPos(av.leg, now) : (av.leg ? av.leg.to : av.pos);
    camX = Math.round(tgt[0] - vis[0] / 2); camY = Math.round(tgt[1] - vis[1] / 2);
    if (c.follow === "spring") {
      const sp = c.spring || { response: 250, damping: 1 };
      camEl = (el) => el.spring("left", sp).spring("top", sp);
    } else {
      camEl = (el) => moving(el, av.leg ? av.leg.dur : 16);
    }
    st.camTarget = [camX, camY];
  }

  const figs = st.figs.slice();
  if (c.ysort) figs.sort((p, q) => (legPos(p.leg, now) || p.pos)[1] - (legPos(q.leg, now) || q.pos)[1]);
  const depth = figs.map((f) => {
    const id = `fig-${f.i}`;
    const tgt = f.leg ? f.leg.to : f.pos;
    let el = div();
    if (!c.noid) el = el.id(id);
    el = moving(el.absolute().left(u.a(tgt[0] - AX)).top(u.a(tgt[1] - AY)).w(u.a(CW)).h(u.a(CH)), f.leg ? f.leg.dur : 16)
      .child(body(c, u, st, f, id));
    if (c.tags && c.tagMode === "child") el = el.child(div().absolute().left(u.a(-4)).top(u.a(-12)).child(tagEl(c, u, f)));
    return el;
  });
  if (av) {
    const tgt = av.leg ? av.leg.to : av.pos;
    const kind = c.avatar.kind || "mark";
    const inner = kind === "mark"
      ? image(`mods/s1lab/a/mark_m@${u.N}x.png`).id("avatar-m").absolute().left(0).top(0).w(u.a(CW)).h(u.a(CH))
      : body(c, u, st, { i: 2, dir: 2, walker: true, phase: 0 }, "avatar");
    depth.push(moving(div().id("avatar").absolute().left(u.a(tgt[0] - AX)).top(u.a(tgt[1] - AY)).w(u.a(CW)).h(u.a(CH)), av.leg ? av.leg.dur : 16).child(inner));
  }
  const tags = c.tags && c.tagMode !== "child" ? st.figs.map((f) => {
    const tgt = f.leg ? f.leg.to : f.pos;
    return moving(div().id(`tag-${f.i}`).absolute().left(u.a(tgt[0] - AX - 4)).top(u.a(tgt[1] - AY - 12)), f.leg ? f.leg.dur : 16).child(tagEl(c, u, f));
  }) : [];

  const W = c.map === "big" || c.map === "bigchunks" ? 2048 : st.mapW, H = c.map === "big" || c.map === "bigchunks" ? 1536 : st.mapH;
  // fixed landmarks in world coordinates (tracking the camera in screenshots)
  const marks = (c.landmarks || []).map((m, i) => image(`mods/s1lab/a/mark_${m.k}@${u.N}x.png`).id(`lm-${i}`).absolute()
    .left(u.a(m.x)).top(u.a(m.y)).w(u.a(CW)).h(u.a(CH)));
  const worldEl = camEl(div().id("world").absolute().left(u.a(-camX)).top(u.a(-camY)).w(u.a(W)).h(u.a(H)))
    .children(mapLayer(c, u, st)).children(marks).children(depth).children(tags);
  return div().size_full().relative().child(worldEl);
}
