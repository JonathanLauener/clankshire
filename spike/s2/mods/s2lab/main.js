// s2lab: spike S2 experiment bar (sound, music, file writes, notifications, overlays over the world).
// A 22 px block at the bottom of the S2 layouts. Commands (herdr-app do s2lab.<command>):
//   sound:<abs path>                playSound once, logs the call time
//   sound3:<p1>|<p2>|<p3>           three playSound calls 40 ms apart
//   music:start:<abs path>:<vol>    detached mpv under a guard shell (setsid, IPC socket), logs the guard pid
//   music:vol:<0-100>               volume through mpv's IPC socket (python3 stdlib client)
//   music:stop                      SIGTERM to the guard (it ends mpv)
//   write:<n>                       times n dump-sized writes (fs.writeFile, writeTextFile, exec sh)
//   notify:<level>:<title>          notify() with an action, for the toast sink
//   overlay:<dialog|window>:<addr>  terminal overlay over the shown layout; overlay:close closes it
//   dump                            writes data/s2lab/log.json
// close(): stops the music and leaves data/s2lab/closed-<ms>.txt behind.
// A hot reload (any write to a file of the mod) replaces the copy without close(): the guard pid is
// kept in data/s2lab/music.pid, and init and music:start end a guard left from an older copy.

import { View, div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { playSound, exec, nextCommand, notify, openOverlay, closeOverlay, readTextFile, writeTextFile, appHome, settings } from "herdr";
import * as fs from "fs/promises";

const dir = () => `${appHome()}/data/s2lab`;
const IPC = () => `${dir()}/mpv.sock`;
const PIDFILE = () => `${dir()}/music.pid`;
// Ends the guard named in the pid file, only if it is still a music guard of this mod (its command
// line holds our IPC socket path; guards pass it as an argument), then removes the file.
const KILL_OLD_SH = 'p=$(cat "$1" 2>/dev/null) && [ -n "$p" ] && tr "\\0" " " < /proc/$p/cmdline 2>/dev/null | grep -qF "$2" && kill "$p" && echo "$p"; rm -f "$1"';
const MUSIC_SH = `app=$PPID; rm -f "$3"
setsid sh -c '
  mpv --no-video --no-terminal --loop-file=inf --volume="$2" --input-ipc-server="$3" "$1" >/dev/null 2>&1 </dev/null &
  m=$!
  trap "kill $m 2>/dev/null; exit 0" TERM INT HUP
  while kill -0 "$4" 2>/dev/null && kill -0 "$m" 2>/dev/null; do sleep 1 & wait $!; done
  kill "$m" 2>/dev/null
' sh "$1" "$2" "$3" "$app" >/dev/null 2>&1 </dev/null &
echo $!`;
const IPC_PY = "import socket,sys\ns=socket.socket(socket.AF_UNIX)\ns.settimeout(1)\ns.connect(sys.argv[1])\ns.sendall(sys.argv[2].encode()+b'\\n')\nprint(s.recv(4096).decode().strip())";

export default class S2Lab extends View {
  init(_p, cx) {
    this.events = [];
    this.last = "bereit";
    this.music = null;
    this.overlay = null;
    cx.spawn(async () => {
      await fs.mkdir(dir(), { recursive: true }).catch(() => {});
      await this.killOldGuard("init");
    });
    cx.spawn(async (cx) => {
      for (;;) {
        const c = await nextCommand();
        this.last = c;
        try { await this.command(c, cx); } catch (e) { this.log("error", { c, e: String(e) }); }
        cx.notify();
      }
    });
  }

  log(type, data = {}) {
    this.events.push({ t: Date.now(), type, ...data });
    if (this.events.length > 400) this.events.shift();
  }

  async command(c, cx) {
    const [verb, ...rest] = c.split(":");
    const arg = rest.join(":");
    if (verb === "sound") {
      const t0 = Date.now();
      const r = playSound(arg);
      this.log("sound", { file: arg, t0, call_ms: Date.now() - t0, ret: r === undefined ? "undefined" : r, sounds: settings()?.sounds ?? null });
    } else if (verb === "sound3") {
      const files = arg.split("|");
      for (let i = 0; i < files.length; i++) {
        const t0 = Date.now();
        playSound(files[i]);
        this.log("sound", { file: files[i], t0, call_ms: Date.now() - t0, n: i });
        if (i < files.length - 1) await cx.sleep(40);
      }
    } else if (verb === "music") {
      await this.musicCmd(rest[0], rest.slice(1), cx);
    } else if (verb === "write") {
      await this.writeBench(Number(arg) || 20);
    } else if (verb === "notify") {
      const [level, ...title] = rest;
      const id = notify({ title: title.join(":") || "Testhinweis", body: "Inhalt des Hinweises", level: level || "info", timeout: 8000,
        action: { name: "agent.focus", args: { terminal: "t1" } } });
      this.log("notify", { id, level });
    } else if (verb === "overlay") {
      if (rest[0] === "close") { if (this.overlay) closeOverlay(this.overlay); this.overlay = null; return; }
      this.overlay = openOverlay({ kind: rest[0], width: 0.9, height: 0.85, layout: { type: "column", children: [
        { type: "block", size: { px: 34 }, content: { mod: "focuslab", props: { role: "termbar", owner: "s2lab", terminal: rest[1] } } },
        { type: "block", content: { terminal: rest[1] } } ] } });
      this.log("overlay", { id: this.overlay, kind: rest[0], terminal: rest[1] });
    } else if (verb === "dump") {
      await fs.writeFile(`${dir()}/log.json`, JSON.stringify({ t: Date.now(), music: this.music, events: this.events }, null, 1));
    } else {
      this.log("unknown", { c });
    }
  }

  async musicCmd(what, args, cx) {
    if (what === "start") {
      if (this.music) await this.stopMusic("restart");
      await this.killOldGuard("start");
      const [file, vol] = [args.slice(0, -1).join(":"), args[args.length - 1] || "30"];
      const t0 = Date.now();
      // A detached guard shell owns mpv: it ends mpv when it gets TERM (stop, close()) and when the
      // app process is gone (crash, kill -9), polling the app pid once a second.
      const r = await exec("sh", ["-c", MUSIC_SH, "sh", file, vol, IPC()]);
      this.music = { pid: Number(r.stdout.trim()), file, vol: Number(vol), started: t0, exec_ms: Date.now() - t0 };
      await fs.writeFile(PIDFILE(), String(this.music.pid));
      this.log("music-start", this.music);
    } else if (what === "vol") {
      const t0 = Date.now();
      const r = await exec("python3", ["-c", IPC_PY, IPC(), JSON.stringify({ command: ["set_property", "volume", Number(args[0])] })]);
      const g = await exec("python3", ["-c", IPC_PY, IPC(), JSON.stringify({ command: ["get_property", "volume"] })]);
      this.log("music-vol", { want: Number(args[0]), set: r.stdout.trim(), get: g.stdout.trim(), err: r.stderr.trim(), ms: Date.now() - t0 });
    } else if (what === "stop") {
      await this.stopMusic("command");
    }
  }

  async stopMusic(why) {
    if (!this.music) return;
    const pid = this.music.pid;
    this.music = null;
    const r = await exec("kill", [String(pid)]).catch((e) => ({ code: -1, stderr: String(e) }));
    await fs.unlink(PIDFILE()).catch(() => {});
    this.log("music-stop", { pid, why, code: r.code });
  }

  /** A guard from an older copy of this mod (hot reload: no close()) would keep its mpv running. */
  async killOldGuard(why) {
    const r = await exec("sh", ["-c", KILL_OLD_SH, "sh", PIDFILE(), IPC()]).catch((e) => ({ stdout: "", stderr: String(e) }));
    if (r.stdout.trim()) this.log("music-old-guard-killed", { pid: Number(r.stdout.trim()), why });
  }

  async writeBench(n) {
    const body = JSON.stringify({ figures: Array.from({ length: 20 }, (_, i) => ({ id: `f${i}`, tile: [i, i], state: "working", tag: ["Name", "Aufgabe"] })), events: Array.from({ length: 100 }, (_, i) => ({ t: i, type: "down", key: "w" })) });
    const path = `${dir()}/bench.json`;
    const res = { bytes: body.length, n };
    let t = Date.now();
    for (let i = 0; i < n; i++) await fs.writeFile(path, body + i);
    res.fs_writeFile_ms = (Date.now() - t) / n;
    t = Date.now();
    for (let i = 0; i < n; i++) { const old = await readTextFile(path); await writeTextFile(path, body + "w" + i, old); }
    res.read_writeTextFile_ms = (Date.now() - t) / n;
    t = Date.now();
    let prev = await readTextFile(path);
    for (let i = 0; i < n; i++) { const next = body + "x" + i; await writeTextFile(path, next, prev); prev = next; }
    res.writeTextFile_known_ms = (Date.now() - t) / n;
    t = Date.now();
    for (let i = 0; i < n; i++) await exec("sh", ["-c", 'printf "%s" "$1" > "$2"', "sh", body, path]);
    res.exec_sh_ms = (Date.now() - t) / n;
    this.log("write-bench", res);
  }

  async close() {
    const t = Date.now();
    const pid = this.music?.pid;
    if (pid) await exec("kill", [String(pid)]).catch(() => null);
    if (pid) await fs.unlink(PIDFILE()).catch(() => {});
    await fs.writeFile(`${dir()}/closed-${t}.txt`, JSON.stringify({ t, music_pid: pid ?? null, took_ms: Date.now() - t }));
  }

  render() {
    return h_flex().id("s2lab").size_full().px(8).gap(12).items_center().text_size(11).bg("#202020").text_color("#c0c0c0")
      .child(div().child("s2lab"))
      .child(div().child(this.music ? `Musik pid ${this.music.pid}` : "keine Musik"))
      .child(div().flex_1().truncate().child(this.last));
  }
}
