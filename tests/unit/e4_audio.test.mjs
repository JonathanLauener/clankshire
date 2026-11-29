// E4 (host/audio.js, systems/audio.js): limits of the sounds (same key 150 ms, four at once), the switches, the
// volume path, the music commands to the guard shell and mpv's socket, and the system's choice of sound and list.
import { test } from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";

// host/audio.js imports the app's "herdr", which does not exist in node: a stand-in (the tests pass their own deps).
registerHooks({
  resolve(spec, ctx, next) {
    if (spec === "herdr") {
      const src = "export const playSound = () => null, exec = async () => ({ code: 0, stdout: '' }), appHome = () => '/h', settings = () => ({});";
      return { url: "data:text/javascript," + encodeURIComponent(src), shortCircuit: true };
    }
    return next(spec, ctx);
  },
});

const SRC = new URL("../../mod/clankshire/src/", import.meta.url).href;
const H = await import(SRC + "host/audio.js");
const S = await import(SRC + "systems/audio.js");

function fakeHost(over) {
  const calls = { play: [], exec: [] };
  let t = 1000;
  const deps = Object.assign({
    now: () => t,
    playSound: (f) => { calls.play.push(f); return null; },
    exec: async (cmd, args) => {
      calls.exec.push([cmd, ...args]);
      if (cmd === "sh" && args[1] === H.MUSIC_SH) return { code: 0, stdout: "4242\n", stderr: "" };
      if (cmd === "sh" && args[1] === H.KILL_OLD_SH) return { code: 0, stdout: "", stderr: "" };
      if (cmd === "sh") return { code: 0, stdout: over && over.muted === false ? "" : "1", stderr: "" };
      if (cmd === "python3") return { code: 0, stdout: '{"data":null,"error":"success"}\n', stderr: "" };
      return { code: 0, stdout: "", stderr: "" };
    },
    appHome: () => "/home/user/app",
    appSettings: () => ({ sounds: { enabled: !(over && over.appOff) } }),
  }, over && over.deps);
  const a = H.createAudio(deps);
  return { a, calls, step: (ms) => { t += ms; } };
}

test("admit: the same key at most every 150 ms, at most four at once", () => {
  const st = { recent: new Map(), active: [] };
  assert.equal(H.admit(st, "a", 0), null);
  st.recent.set("a", 0);
  st.active.push({ until: 1500 });
  assert.equal(H.admit(st, "a", 100), "again");
  assert.equal(H.admit(st, "a", 150), null);
  for (const k of ["b", "c", "d"]) st.active.push({ until: 1500 });
  assert.equal(H.admit(st, "e", 200), "busy");
  assert.equal(H.admit(st, "e", 1501), null, "the held sounds are over");
  assert.equal(st.active.length, 0);
});

test("ten fast triggers give at most four sounds; one key ten times gives one", async () => {
  const { a, calls } = fakeHost();
  await a.init();
  const keys = ["k0", "k1", "k2", "k3", "k4", "k5", "k6", "k7", "k8", "k9"];
  for (const k of keys) a.play(k, `/f/${k}.mp3`, { on: true, volume: 100 });
  assert.equal(calls.play.length, 4);
  assert.equal(a.dump().skipped, 6);
  assert.ok(a.dump().last.slice(-6).every((e) => e.skip === "busy"));
  const b = fakeHost();
  for (let i = 0; i < 10; i++) b.a.play("x", "/f/x.mp3", { volume: 100 });
  assert.equal(b.calls.play.length, 1);
});

test("switches: app off, own switch off, volume 0, missing file: nothing plays, the reason is in the log", async () => {
  const off = fakeHost({ appOff: true });
  assert.equal(off.a.play("ui.open", "/f.mp3", {}).skip, "app_off");
  const { a, calls } = fakeHost();
  assert.equal(a.play("ui.open", "/f.mp3", { on: false }).skip, "off");
  assert.equal(a.play("ui.open", "/f.mp3", { volume: 0 }).skip, "volume0");
  assert.equal(a.play("ui.open", null, {}).skip, "missing");
  assert.equal(a.play("step", "/s.mp3", { skip: "step_off" }).skip, "step_off");
  assert.equal(calls.play.length, 0);
});

test("volume: muted or unknown env -> playSound; not muted and below 100 % -> paplay with its volume", async () => {
  const m = fakeHost();
  assert.equal(m.a.play("a", "/a.mp3", { volume: 50 }).via, "playSound", "env not read yet counts as muted");
  const { a, calls } = fakeHost({ muted: false });
  await a.init();
  assert.equal(a.muted, false);
  assert.equal(a.play("a", "/a.mp3", { volume: 50 }).via, "paplay");
  assert.ok(calls.exec.some((c) => c[0] === "paplay" && c[1] === "--volume=32768" && c[2] === "/a.mp3"), calls.exec);
  assert.equal(a.play("b", "/b.mp3", { volume: 100 }).via, "playSound");
  assert.equal(H.paVolume(80), 52429);
  assert.equal(H.musicLevel(60, 0.4), 24);
  assert.equal(H.musicLevel(null, null), 60);
});

test("music: start through the guard shell with socket and pid file, volume and pause over the socket, stop", async () => {
  const { a, calls } = fakeHost();
  await a.init();
  assert.ok(calls.exec.some((c) => c[0] === "sh" && c[2] === H.KILL_OLD_SH && c[4] === "/home/user/app/data/clankshire/music.pid"
    && c[5] === "/home/user/app/data/clankshire/music.sock"), "init ends a guard left from an older copy");
  a.musicStart(["/m/a.mp3", "/m/b.mp3"], 24, false);
  a.musicVolume(30);
  a.musicPause(true);
  await a.settled();
  const start = calls.exec.find((c) => c[2] === H.MUSIC_SH);
  assert.deepEqual(start.slice(4), ["/home/user/app/data/clankshire/music.sock", "24", "no", "/home/user/app/data/clankshire/music.pid", "/m/a.mp3", "/m/b.mp3"]);
  const ipc = calls.exec.filter((c) => c[0] === "python3").map((c) => JSON.parse(c[4]).command);
  assert.deepEqual(ipc, [["set_property", "volume", 30], ["set_property", "pause", true]]);
  let m = a.dump().music;
  assert.equal(m.state, "paused");
  assert.equal(m.pid, 4242);
  assert.equal(m.volume, 30);
  a.musicStop("test");
  await a.settled();
  m = a.dump().music;
  assert.equal(m.state, "off");
  assert.equal(m.pid, null);
  assert.equal(m.stops, 1);
  a.musicStart([], 20, false);
  await a.settled();
  assert.equal(calls.exec.filter((c) => c[2] === H.MUSIC_SH).length, 1, "an empty list starts nothing");
});

test("music: close() ends the guard at once and nothing starts afterwards", async () => {
  const { a, calls } = fakeHost();
  a.musicStart(["/m/a.mp3"], 24, false);
  await a.settled();
  const n = calls.exec.length;
  await a.close();
  await a.settled();
  assert.equal(calls.exec.length, n + 2, "one kill at once, one after the chain");
  assert.equal(calls.exec[n][2], H.KILL_OLD_SH);
  assert.equal(calls.exec[n + 1][2], H.KILL_OLD_SH);
  a.musicStart(["/m/a.mp3"], 24, false);
  await a.settled();
  assert.equal(calls.exec.filter((c) => c[2] === H.MUSIC_SH).length, 1);
  assert.equal(a.play("ui.open", "/f.mp3", {}).skip, "closed");
});

test("the guard shell follows plan/facts/S2.md: setsid, TERM trap, watches the app, pid file, kill only with our socket", () => {
  for (const part of ["app=$PPID", "setsid sh -c", "--input-ipc-server=\"$sock\"", 'trap "kill $m', 'kill -0 "$app"',
    'sleep 1 & wait $!', '> "$pidf"', "--ao=null", "HERDR_APP_NO_SOUND"]) assert.ok(H.MUSIC_SH.includes(part), part);
  assert.ok(H.KILL_OLD_SH.includes('grep -qF "$2"') && H.KILL_OLD_SH.includes("/proc/$p/cmdline") && H.KILL_OLD_SH.includes('rm -f "$1"'));
});

test("keySound: a used move key in a panel -> ui.move, interact -> ui.confirm; not typing, not a panel change", () => {
  assert.equal(S.keySound({ action: "down" }, "pause", "pause", true, false), "ui.move");
  assert.equal(S.keySound({ action: "interact" }, "pause", "pause", true, false), "ui.confirm");
  assert.equal(S.keySound({ key: "enter" }, "settings", "settings", true, false), "ui.confirm");
  assert.equal(S.keySound({ action: "down" }, "pause", "pause", false, false), null, "not used");
  assert.equal(S.keySound({ action: "down" }, "dialog", "dialog", true, true), null, "a text field has the keys");
  assert.equal(S.keySound({ action: "interact" }, "pause", "settings", true, false), null, "opened another panel");
  assert.equal(S.keySound({ action: "down" }, null, null, true, false), null, "no panel");
  assert.equal(S.keySound({ action: "down", chord: true }, "dialog", "dialog", true, false), null);
});

test("musicWant: night list at night, day list otherwise, volume x theme volume, pause over a terminal, off, empty", () => {
  const music = { day: ["d.mp3"], night: ["n.mp3"], volume: 0.5 };
  const toFile = (f) => `/b/${f}`;
  assert.deepEqual(S.musicWant({ settings: {}, music, phase: "dusk", toFile }), { files: ["/b/d.mp3"], volume: 30, paused: false, list: "day" });
  assert.deepEqual(S.musicWant({ settings: { music_volume: 80 }, music, phase: "night", toFile, terminal: true }),
    { files: ["/b/n.mp3"], volume: 40, paused: true, list: "night" });
  assert.equal(S.musicWant({ settings: { music_terminal_pause: false }, music, phase: "day", terminal: true }).paused, false);
  assert.equal(S.musicWant({ settings: { music_on: false }, music, phase: "day" }), null);
  assert.equal(S.musicWant({ settings: {}, music: { day: [], night: [] }, phase: "day" }), null);
  assert.deepEqual(S.musicWant({ settings: {}, music: { day: [] }, phase: "day", override: ["/t.mp3"] }).files, ["/t.mp3"]);
});

function fakeWorld(host, sounds) {
  const world = { settings: { sounds_volume: 100 }, theme: { id: "t", sounds, music: { day: [], night: [] }, daynight: null },
    actions: { log: [] }, panel: null, mode: "walk", overlay: null, travel: { phase: null } };
  const jobs = [];
  const ctx = { world, assets: { file: (rel) => `data/clankshire/build/${rel}` }, after: (ms, fn) => jobs.push(fn) };
  world.audio = host;
  const sys = Object.create(S.default);
  sys.init(ctx);
  return { world, sys, jobs };
}

test("system: ctx.sfx resolves the theme's file; events and a failed action pick their keys; step only when on", () => {
  const { a, calls } = fakeHost();
  const sounds = { "ui.open": "themes/t/sounds/ui_open.mp3", door: "themes/t/sounds/door.mp3", dispatch: "themes/t/sounds/d.mp3",
    "ui.deny": "themes/t/sounds/deny.mp3", step: "themes/t/sounds/step.mp3" };
  const { world, sys } = fakeWorld(a, sounds);
  world.sfx("ui.open", "test");
  assert.deepEqual(calls.play, ["/home/user/app/data/clankshire/build/themes/t/sounds/ui_open.mp3"]);
  world.sfx("levelup");
  assert.equal(a.dump().last.at(-1).skip, "missing", "a key the theme lacks stays silent");
  sys.onEvent({ type: "player.map", data: { map: "x" } }, world);
  world.travel.phase = "out";
  sys.onEvent({ type: "player.map", data: { map: "y" } }, world);
  sys.onEvent({ type: "dispatch.via", data: { fig: "f", phase: "start" } }, world);
  sys.onEvent({ type: "dispatch.via", data: { fig: "f", phase: "briefed" } }, world);
  sys.onEvent({ type: "player.moved", data: { tile: [1, 1] } }, world);
  world.actions.log.push({ ok: true }, { ok: false });
  sys.tick(world, Date.now());
  const keys = a.dump().last.map((e) => `${e.key}:${e.played ? "ok" : e.skip}`);
  assert.deepEqual(keys, ["ui.open:ok", "levelup:missing", "door:ok", "dispatch:ok", "ui.deny:ok"]);
  world.settings.sound_steps = true;
  sys.onEvent({ type: "player.moved", data: { tile: [1, 2] } }, world);
  assert.equal(a.dump().last.at(-1).key, "step");
});

test("system: music follows the phase with a fade in two steps and stops on an empty list", async () => {
  const { a, calls } = fakeHost();
  const { world, sys, jobs } = fakeWorld(a, {});
  world.settings.music_volume = 80;
  world.theme.music = { day: ["themes/t/music/d.mp3"], night: ["themes/t/music/n.mp3"], volume: 1 };
  sys.phase = "day";
  sys.sync(world, Date.now(), "tick");
  await a.settled();
  assert.deepEqual(a.dump().music.files, ["/home/user/app/data/clankshire/build/themes/t/music/d.mp3"]);
  sys.onEvent({ type: "time.phase", data: { from: "dusk", to: "night" } }, world);
  await a.settled();
  assert.equal(a.dump().music.volume, 40, "first step: half");
  jobs.shift()();
  await a.settled();
  assert.deepEqual(a.dump().music.files, ["/home/user/app/data/clankshire/build/themes/t/music/n.mp3"]);
  assert.equal(a.dump().music.volume, 40);
  jobs.shift()();
  await a.settled();
  assert.equal(a.dump().music.volume, 80, "second step: full");
  world.mode = "terminal";
  sys.tick(world, Date.now());
  await a.settled();
  assert.equal(a.dump().music.state, "paused");
  world.mode = "walk";
  world.settings.music_on = false;
  sys.onEvent({ type: "settings.changed", data: { key: "music_on" } }, world);
  await a.settled();
  assert.equal(a.dump().music.state, "off");
  assert.equal(calls.exec.filter((c) => c[2] === H.MUSIC_SH).length, 2);
});

test("system: ui.deny still sounds once the action log is full (host/actions.js keeps its last 30)", () => {
  const { a } = fakeHost();
  const { world, sys } = fakeWorld(a, { "ui.deny": "themes/t/sounds/deny.mp3" });
  const log = world.actions.log;
  const push = (ok) => {
    log.push({ ok });
    if (log.length > 30) log.splice(0, log.length - 30);
  };
  for (let i = 0; i < 35; i++) {
    push(true);
    sys.tick(world, Date.now());
  }
  assert.equal(sys.denies, 0);
  push(false);
  sys.tick(world, Date.now());
  assert.equal(sys.denies, 1, "a failure after the cap is new");
  sys.tick(world, Date.now());
  assert.equal(sys.denies, 1, "seen once only");
  for (let i = 0; i < 40; i++) push(true);          // more than 30 at once: the seen entry was trimmed away
  push(false);
  sys.tick(world, Date.now());
  assert.equal(sys.denies, 2);
  assert.deepEqual(S.freshActions([{ ok: 1 }], null).length, 1);
  assert.deepEqual(S.freshActions(null, null), []);
});

test("host: close() during a running start ends the new guard; the dump never says playing", async () => {
  const order = [];
  let release;
  const gate = new Promise((r) => { release = r; });
  const { a } = fakeHost({ deps: { exec: async (cmd, args) => {
    const what = cmd === "sh" && args[1] === H.MUSIC_SH ? "MUSIC" : cmd === "sh" && args[1] === H.KILL_OLD_SH ? "KILL" : cmd;
    order.push(what);
    if (what === "MUSIC") {
      await gate;
      return { code: 0, stdout: "99\n", stderr: "" };
    }
    return { code: 0, stdout: "", stderr: "" };
  } } });
  a.musicStart(["/m.mp3"], 60, false);
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  assert.equal(order.at(-1), "MUSIC", "the start is in flight");
  a.close();
  release();
  await a.settled();
  const m = a.dump().music;
  assert.equal(m.state, "off");
  assert.equal(m.pid, null);
  assert.equal(m.why, "closed");
  assert.ok(order.lastIndexOf("KILL") > order.indexOf("MUSIC"), "a kill after the guard started: " + order.join(","));
});

test("host: a guard gone at once (mpv missing, files unplayable) leaves state off with an error", async () => {
  const { a } = fakeHost({ deps: { exec: async (cmd, args) => {
    if (cmd === "sh" && args[1] === H.MUSIC_SH) return { code: 3, stdout: "", stderr: "mpv not running (x)\n" };
    return { code: 0, stdout: "", stderr: "" };
  } } });
  await a.musicStart(["/gone.mp3"], 60, false);
  const m = a.dump().music;
  assert.equal(m.state, "off");
  assert.equal(m.pid, null);
  assert.equal(m.why, "start_failed");
  assert.match(m.error, /mpv not running/);
  assert.equal(m.starts, 0);
});
