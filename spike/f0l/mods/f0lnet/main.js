// f0lnet: F0L probe for local multiplayer (two app windows on one shared core).
// - probe: which network APIs a mod really has (globals, modules "websocket" and "net", fetch).
// - a relay client (spike/f0l/relay.py) over WebSocket or plain TCP JSON lines, with automatic reconnect;
//   remote players are boxes that move with a native linear transition per received "move" leg (Spec 05 §4).
// - latency: every sent move carries ts (Date.now()); the receiver logs recv time and the time of the first
//   render after it (both windows run on one machine, so one clock).
// - label watch: polls terminals() every 50 ms for castle.char changes (label latency between clients).
// - keys/guardkeys: answers a prompt the way the castle quick answer would (hc keys), guard = refuse unless blocked.
// - term: opens a terminal dialog (size fight between two clients).
// - settle stage: byte-level line splitting (decode:line) vs per-chunk decoding (decode:chunk), {"t":"ka"} keepalive
//   (no redraw), a silence watchdog (dead:<ms>), a stable client id in hello, an API probe (apiprobe:<tr>:<port>),
//   and a guard tied to the prompt the person saw (seen:<term>, guardkeys2:<term>:<key>).
// Commands: herdr-app do f0lnet.<verb>:<args>; dump:<token> writes <appHome>/data/f0lnet/dump.json (tmp + mv).
import { View, div } from "gpui-kit";
import * as H from "herdr";
import * as fs from "fs/promises";
import * as NET from "net";
import * as WSM from "websocket";

const dir = () => `${H.appHome()}/data/f0lnet`;
const instName = () => { const p = H.appHome().split("/"); return p[p.length - 2] || "?"; };
const MAXLOG = 3000;

// Complete lines only: split the byte stream at 0x0A, then decode each line (a character may span two reads).
function splitLines(state, u8) {
  const all = new Uint8Array(state.length + u8.length);
  all.set(state, 0);
  all.set(u8, state.length);
  const lines = [];
  let start = 0;
  for (let i = 0; i < all.length; i++) {
    if (all[i] === 10) { lines.push(all.subarray(start, i)); start = i + 1; }
  }
  return { rest: all.slice(start), lines };
}

function describe(v) {
  if (v === null || v === undefined) return { value: v === null ? "null" : "undefined" };
  const d = { typeof: typeof v, ctor: v && v.constructor ? v.constructor.name : null, tag: Object.prototype.toString.call(v) };
  if (typeof v === "string") { d.len = v.length; d.preview = v.slice(0, 60); }
  else if (v && typeof v.length === "number") { d.len = v.length; d.preview = utf8(v.slice ? v.slice(0, 60) : v); }
  return d;
}

function hashText(t) { // djb2 over the screen without trailing blanks
  const s = String(t).split("\n").map((l) => l.replace(/\s+$/, "")).join("\n").replace(/\n+$/, "");
  let h = 5381;
  for (let i = 0; i < s.length; i++) h = ((h * 33) ^ s.charCodeAt(i)) >>> 0;
  return h.toString(16);
}

// The prompt dialog only: from the last box line (starts with U+2500) above the last "Esc to cancel" line down to
// it. Claude Code's footer (effort hint, token meter) changes while a prompt waits, so a whole-screen hash does not
// identify the prompt. Falls back to the whole screen when no such dialog is found.
function promptRegion(t) {
  const ls = String(t).split("\n").map((l) => l.replace(/\s+$/, ""));
  let end = -1;
  for (let i = ls.length - 1; i >= 0; i--) if (ls[i].includes("Esc to cancel")) { end = i; break; }
  if (end < 0) return t;
  let start = 0;
  for (let i = end; i >= 0; i--) if (ls[i].startsWith("\u2500")) { start = i; break; }
  return ls.slice(start, end + 1).join("\n");
}

// setTimeout exists as a global but throws in a mod ("not available in the shell"); cx.sleep is the timer.
function settle(cx, p, ms) {
  return Promise.race([
    Promise.resolve(p).then((v) => ({ ok: true, v: describe(v) }), (e) => ({ ok: false, e: String(e) })),
    cx.sleep(ms).then(() => ({ pending: true, after_ms: ms })),
  ]);
}

function utf8(u8) {
  if (typeof TextDecoder !== "undefined") return new TextDecoder().decode(u8);
  let s = "";
  for (let i = 0; i < u8.length; i++) s += String.fromCharCode(u8[i]);
  try { return decodeURIComponent(escape(s)); } catch (_e) { return s; }
}

export default class F0lNet extends View {
  init(_p, cx) {
    this.name = instName();
    this.renders = 0;
    this.seq = 0;
    this.events = [];
    this.recv = [];          // received moves: {seq, from, ts, rt, recv, drawn}
    this.pendingDraw = [];
    this.players = {};       // id -> {name, char, to, dur, dir, t}
    this.me = { id: null, pos: [40, 60], n: 0 };
    this.want = false;
    this.gen = 0;
    this.sock = null;
    this.connected = false;
    this.connects = 0;
    this.retryMs = 5000;
    this.transport = "ws";
    this.port = 47801;
    this.labelSeen = {};
    this.labelLog = [];
    this.watchTask = null;
    this.hbTask = null;
    this.probe = null;
    this.tcpRetry = false;
    this.decode = "line";     // "line": bytes split at 0x0A, then decoded; "chunk": old per-read decoding
    this.chunkLog = false;
    this.cid = `cid-${this.name}`;
    this.lastRx = 0;
    this.kaCount = 0;
    this.deadMs = 0;          // silence watchdog (0: off)
    this.seen = {};           // term -> {hash, t}: the prompt this person saw
    this.hashMode = "full";   // "full": whole screen; "region": the prompt dialog only
    this.notifies = 0;
    this.dogTask = cx.timer.every(1000, (cx) => {
      if (!this.deadMs || !this.connected || !this.lastRx) return;
      const quiet = Date.now() - this.lastRx;
      if (quiet > this.deadMs) { this.log("dead", { quiet }); this.startConn(cx); }
    });
    cx.spawn(async (cx) => {
      await fs.mkdir(dir(), { recursive: true }).catch(() => {});
      for (;;) {
        const c = await H.nextCommand();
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
    if (verb === "dump") return this.writeDump(rest.join(":") || null);
    if (verb === "probe") return this.runProbe();
    if (verb === "connect") { // connect:ws|tcp:<port>[:<retryMs>]
      this.transport = rest[0] || "ws";
      this.port = Number(rest[1] || 47801);
      if (rest[2]) this.retryMs = Number(rest[2]);
      return this.startConn(cx);
    }
    if (verb === "tcpretry") { this.tcpRetry = rest[0] === "on"; return; }
    if (verb === "decode") { this.decode = rest[0] === "chunk" ? "chunk" : "line"; return; }
    if (verb === "chunklog") { this.chunkLog = rest[0] === "on"; return; }
    if (verb === "name") { this.name = decodeURIComponent(rest.join(":")); return; }
    if (verb === "hashmode") { this.hashMode = rest[0] === "region" ? "region" : "full"; return; }
    if (verb === "dead") { this.deadMs = Number(rest[0] || 0); return; }
    if (verb === "apiprobe") { // runs beside the command loop (it waits up to ~16 s; dumps must still answer)
      cx.spawn(async (cx) => {
        try { await this.apiProbe(cx, rest[0] || "tcp", Number(rest[1] || 47802)); } catch (e) { this.log("error", { c, e: String(e) }); }
      });
      return;
    }
    if (verb === "seen") { // seen:<terminal>: the prompt as this person sees it now (dialog opened)
      const r = await H.hc(["read", rest[0], "--lines", "30"]);
      this.seen[rest[0]] = { hash: this.screenHash(r.stdout), t: Date.now(), mode: this.hashMode };
      this.log("seen", { term: rest[0], hash: this.seen[rest[0]].hash });
      return;
    }
    if (verb === "disconnect") { this.want = false; this.gen++; await this.closeSock(); return; }
    if (verb === "move") return this.sendMove(Number(rest[0] || 0));
    if (verb === "burst") return this.burst(cx, Number(rest[0] || 100), Number(rest[1] || 100));
    if (verb === "clear") { this.recv = []; this.labelLog = []; this.events = []; return; }
    if (verb === "notice") { // from f0ltoast: an app toast
      let n = null;
      try { n = JSON.parse(decodeURIComponent(rest.join(":"))); } catch (_e) { n = { raw: rest.join(":") }; }
      this.log("toast", { title: n.title, body: n.body, level: n.level, sink_t: n.sink_t });
      return;
    }
    if (verb === "hb") return this.heartbeat(cx, rest[0] === "on");
    if (verb === "watch") return this.watch(cx, rest[0] === "on");
    if (verb === "label") { // label:<terminal>:<value>
      const t0 = Date.now();
      const r = await H.hc(["label", rest[0], `castle.char=${rest.slice(1).join(":")}`]);
      this.labelLog.push({ kind: "set", t: t0, done: Date.now(), term: rest[0], value: rest.slice(1).join(":"), code: r.code });
      return;
    }
    if (verb === "guardkeys2") { // guardkeys2:<terminal>:<key>: blocked AND still the prompt this person saw
      const [term, key] = rest;
      const t0 = Date.now();
      const [g, rd] = await Promise.all([H.hc(["get", term, "--json"]), H.hc(["read", term, "--lines", "30"])]);
      let st = null;
      try { st = JSON.parse(g.stdout).status; } catch (_e) { st = null; }
      const blocked = String(JSON.stringify(st)).includes("blocked");
      const hash = this.screenHash(rd.stdout);
      const same = !!this.seen[term] && this.seen[term].hash === hash;
      if (!blocked || !same) {
        this.log("keys", { term, key, guard: !blocked ? "already answered" : "other prompt", status: st, hash,
          seen: this.seen[term] && this.seen[term].hash, t0, ms: Date.now() - t0 });
        return;
      }
      this.log("guard_ok", { term, status: "blocked", hash, t0, ms: Date.now() - t0 });
      const r = await H.hc(["keys", term, key]);
      this.log("keys", { term, key, t0, done: Date.now(), code: r.code, err: r.stderr });
      return;
    }
    if (verb === "keys" || verb === "guardkeys") { // keys:<terminal>:<key>
      const [term, key] = rest;
      const t0 = Date.now();
      if (verb === "guardkeys") {
        const g = await H.hc(["get", term, "--json"]);
        let st = null;
        try { st = JSON.parse(g.stdout).status; } catch (_e) { st = null; }
        const word = typeof st === "string" ? st : (st && (st.state || st.kind)) || JSON.stringify(st);
        if (!String(JSON.stringify(st)).includes("blocked")) {
          this.log("keys", { term, key, guard: "already answered", status: st, t0, ms: Date.now() - t0 });
          return;
        }
        this.log("guard_ok", { term, status: word, t0, ms: Date.now() - t0 });
      }
      const r = await H.hc(["keys", term, key]);
      this.log("keys", { term, key, t0, done: Date.now(), code: r.code, err: r.stderr });
      return;
    }
    if (verb === "term") { // term:open:<terminal>:<w>:<h> | term:close
      if (rest[0] === "open") {
        if (this.overlay) H.closeOverlay(this.overlay);
        this.overlay = H.openOverlay({ layout: { terminal: rest[1] }, kind: "dialog", width: Number(rest[2] || 0.9), height: Number(rest[3] || 0.9) });
        this.log("term_open", { id: this.overlay, term: rest[1], w: rest[2], h: rest[3] });
      } else if (this.overlay) { H.closeOverlay(this.overlay); this.overlay = null; }
      return;
    }
    this.log("unknown", { c });
  }

  async runProbe() {
    const p = { globals: {}, modules: {} };
    for (const g of ["WebSocket", "net", "fetch", "TextDecoder", "TextEncoder", "setTimeout", "XMLHttpRequest", "EventSource"]) {
      p.globals[g] = typeof globalThis[g];
    }
    for (const m of ["websocket", "net", "buffer", "process", "crypto", "url", "os"]) {
      try {
        const mod = await import(m);
        p.modules[m] = { ok: true, keys: Object.keys(mod).sort(), def: mod.default ? Object.keys(mod.default).sort() : null };
        if (m === "websocket" && mod.WebSocket) p.modules[m].ws_keys = Object.keys(mod.WebSocket);
      } catch (e) { p.modules[m] = { ok: false, e: String(e) }; }
    }
    p.static_imports = { net_connect: typeof NET.connect, websocket_connect: typeof (WSM.WebSocket && WSM.WebSocket.connect) };
    this.probe = p;
    this.log("probe", p);
  }

  screenHash(text) { return hashText(this.hashMode === "region" ? promptRegion(text) : text); }

  // Exact API shape: what read() returns, what close() returns, a second read() while one is open,
  // and what a read() pending during close() does. Uses its own connection (cid probe-<tr>).
  async apiProbe(cx, tr, port) {
    const res = { transport: tr, port };
    let s;
    try {
      if (tr === "ws") { const { WebSocket } = await import("websocket"); s = await WebSocket.connect(`ws://127.0.0.1:${port}/`); }
      else { const net = await import("net"); s = await net.connect("127.0.0.1", port); }
    } catch (e) { res.connect_error = String(e); this.log("apiprobe", res); return; }
    res.socket = { ctor: s && s.constructor ? s.constructor.name : null, keys: Object.keys(s || {}),
      proto: s ? Object.getOwnPropertyNames(Object.getPrototypeOf(s) || {}) : null };
    const nl = tr === "tcp" ? "\n" : "";
    let r1, r2;
    try { r1 = s.read(); res.read_returns = describe(r1); } catch (e) { res.read_sync_error = String(e); }
    try { r2 = s.read(); res.second_read_call = "no sync error"; } catch (e) { res.second_read_call = "sync error: " + String(e); }
    try {
      const w = s.write(JSON.stringify({ t: "hello", name: `probe-${tr}`, char: "x", v: 1, cid: `probe-${tr}-${this.name}` }) + nl);
      res.write_returns = describe(w);
      await w;
      await s.write(JSON.stringify({ t: "ping", ts: Date.now() }) + nl);
    } catch (e) { res.write_error = String(e); }
    res.first_read = await settle(cx, r1, 3000);
    res.second_read = r2 ? await settle(cx, r2, 3000) : null;
    let r3;
    try { r3 = s.read(); } catch (e) { res.third_read_sync_error = String(e); }
    res.third_read = r3 ? await settle(cx, r3, 1500) : null; // pong, unless already consumed
    let r4;
    try { r4 = s.read(); } catch (e) { res.pending_read_sync_error = String(e); }
    const t0 = Date.now();
    let cr;
    try { cr = s.close(); res.close_returns = describe(cr); res.close_is_thenable = !!(cr && typeof cr.then === "function"); }
    catch (e) { res.close_sync_error = String(e); }
    if (res.close_is_thenable) res.close_settled = await settle(cx, cr, 3000);
    res.close_ms = Date.now() - t0;
    res.read_pending_during_close = r4 ? await settle(cx, r4, 3000) : null;
    let r5;
    try { r5 = s.read(); res.read_after_close = await settle(cx, r5, 2000); } catch (e) { res.read_after_close = { sync_error: String(e) }; }
    this.apiprobe = this.apiprobe || {};
    this.apiprobe[tr] = res;
    this.log("apiprobe", { tr });
  }

  async startConn(cx) {
    this.want = true;
    const gen = ++this.gen;
    await this.closeSock();
    cx.spawn(async (cx) => {
      while (this.want && gen === this.gen) {
        const t0 = Date.now();
        try {
          if (this.transport === "ws") await this.sessionWs(cx, gen);
          else await this.sessionTcp(cx, gen);
          this.log("conn_end", { ms: Date.now() - t0 });
        } catch (e) {
          this.log("conn_error", { e: String(e), ms: Date.now() - t0 });
        }
        if (gen !== this.gen) { this.log("old_loop_end", { gen }); break; } // replaced (watchdog, reconnect)
        this.connected = false;
        this.sock = null;
        this.players = {};
        cx.notify();
        if (!this.want) break;
        await cx.sleep(this.retryMs);
      }
    });
  }

  async closeSock() {
    const s = this.sock;
    this.sock = null;
    this.connected = false;
    if (s) { try { await s.close(); } catch (e) { this.log("close_error", { e: String(e) }); } }
  }

  async sessionWs(cx, gen) {
    const { WebSocket } = await import("websocket");
    const t0 = Date.now();
    const s = await WebSocket.connect(`ws://127.0.0.1:${this.port}/`);
    if (gen !== this.gen) { await s.close(); return; }
    this.sock = { kind: "ws", raw: s, write: (txt) => s.write(txt), close: () => s.close() };
    this.onOpen(cx, Date.now() - t0);
    for (;;) {
      const m = await s.read();
      if (gen !== this.gen) { this.log("read_after_replace", { what: describe(m) }); return; }
      this.lastRx = Date.now();
      this.onText(cx, typeof m === "string" ? m : utf8(m));
    }
  }

  async sessionTcp(cx, gen) {
    const net = await import("net");
    const connect = net.connect || (net.default && net.default.connect);
    const t0 = Date.now();
    const s = await connect("127.0.0.1", this.port);
    if (gen !== this.gen) { s.close(); return; }
    this.sock = { kind: "tcp", raw: s, write: (txt) => s.write(txt + "\n"), close: async () => s.close() };
    this.onOpen(cx, Date.now() - t0);
    let buf = "";
    let rest = new Uint8Array(0);
    for (;;) {
      let chunk;
      try {
        chunk = await s.read();
      } catch (e) {
        if (gen !== this.gen) { this.log("read_after_replace", { e: String(e) }); return; }
        // net's read gives up after about 30 s without bytes (EAGAIN, os error 11); the socket stays usable
        if (this.tcpRetry && String(e).includes("os error 11")) { this.log("tcp_timeout"); continue; }
        throw e;
      }
      if (gen !== this.gen) { this.log("read_after_replace", { what: describe(chunk) }); return; }
      if (chunk === null) { this.log("tcp_eof"); return; }
      this.lastRx = Date.now();
      if (this.chunkLog) this.log("chunk", { len: chunk.length, tail: Array.from(chunk.slice(-6)) });
      if (this.decode === "chunk") { // old way: decode each read on its own (breaks a character split across reads)
        buf += utf8(chunk);
        let i;
        while ((i = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, i);
          buf = buf.slice(i + 1);
          if (line.trim()) this.onText(cx, line);
        }
        continue;
      }
      const sp = splitLines(rest, chunk);
      rest = sp.rest;
      for (const l of sp.lines) {
        const line = utf8(l);
        if (line.trim()) this.onText(cx, line);
      }
    }
  }

  onOpen(cx, ms) {
    this.connected = true;
    this.connects++;
    this.log("open", { transport: this.transport, port: this.port, ms, n: this.connects });
    this.lastRx = Date.now();
    this.send({ t: "hello", name: this.name, char: "platzhalter", v: 1, cid: this.cid });
    cx.notify();
  }

  send(obj) {
    if (!this.sock) { this.log("send_offline", { t: obj.t }); return false; }
    const s = this.sock;
    s.write(JSON.stringify(obj)).catch((e) => this.log("write_error", { e: String(e) }));
    return true;
  }

  onText(cx, text) {
    const now = Date.now();
    let m;
    try { m = JSON.parse(text); } catch (_e) { this.log("bad_text", { text: text.slice(0, 80) }); return; }
    if (m.t === "ka") { this.kaCount++; return; } // keepalive: nothing to draw
    if (m.t === "welcome") {
      this.me.id = m.id;
      for (const p of m.players || []) this.players[p.id] = { name: p.name, char: p.char, to: p.pos || p.to || null, dur: 0 };
      this.log("welcome", { id: m.id, players: (m.players || []).map((p) => p.id) });
    } else if (m.t === "join") {
      this.players[m.id] = { name: m.name, char: m.char, to: (this.players[m.id] || {}).to || null, dur: 0 };
      this.log("join", { id: m.id, name: m.name });
    } else if (m.t === "leave") {
      delete this.players[m.id];
      this.log("leave", { id: m.id });
    } else if (m.t === "move" || m.t === "at") {
      const p = this.players[m.id] || (this.players[m.id] = { name: m.id });
      p.to = m.t === "move" ? m.to : m.pos;
      p.dur = m.t === "move" ? (m.dur || 0) : 0;
      p.dir = m.dir;
      p.t = now;
      if (m.t === "move" && m.ts) {
        const r = { seq: m.seq, from: m.id, ts: m.ts, rt: m.rt, recv: now, drawn: null };
        this.recv.push(r);
        this.pendingDraw.push(r);
        if (this.recv.length > MAXLOG) this.recv.shift();
      } else if (m.t === "at") {
        this.log("at", { id: m.id });
      }
    } else {
      this.log("msg", { m });
      return; // unknown or diagnostic messages change nothing on screen
    }
    this.notifies++;
    cx.notify();
  }

  sendMove(n) {
    const a = (this.me.n++ % 16) / 16 * Math.PI * 2;
    const from = this.me.pos;
    const to = [Math.round(120 + 70 * Math.cos(a)), Math.round(110 + 50 * Math.sin(a))];
    this.me.pos = to;
    return this.send({ t: "move", project: "shared:sp1", map: "f0l", from, to, dur: 420, dir: "left", seq: n, ts: Date.now() });
  }

  burst(cx, n, ms) {
    let i = 0;
    const tStart = Date.now();
    this.log("burst_start", { n, ms });
    const task = cx.timer.every(ms, (cx) => {
      if (i >= n) { task.cancel(); this.log("burst_end", { n, ms: Date.now() - tStart }); cx.notify(); return; }
      this.sendMove(i++);
      cx.notify();
    });
  }

  heartbeat(cx, on) {
    if (this.hbTask) { this.hbTask.cancel(); this.hbTask = null; }
    if (on) this.hbTask = cx.timer.every(5000, () => {
      if (this.connected) this.send({ t: "at", project: "shared:sp1", map: "f0l", pos: this.me.pos, dir: "down" });
    });
  }

  watch(cx, on) {
    if (this.watchTask) { this.watchTask.cancel(); this.watchTask = null; }
    if (!on) return;
    this.labelSeen = {};
    for (const t of H.terminals()) this.labelSeen[t.address] = (t.labels || {})["castle.char"];
    this.watchTask = cx.timer.every(50, () => {
      const now = Date.now();
      for (const t of H.terminals()) {
        const v = (t.labels || {})["castle.char"];
        if (v !== this.labelSeen[t.address]) {
          this.labelSeen[t.address] = v;
          this.labelLog.push({ kind: "seen", t: now, term: t.address, value: v });
        }
      }
    });
  }

  async writeDump(req) {
    let terms = [];
    try {
      terms = H.terminals().map((t) => ({ address: t.address, name: t.name, status: t.status, cols: t.cols, rows: t.rows,
        labels: t.labels, program: t.program && t.program.key, state: t.state }));
    } catch (e) { terms = [{ error: String(e) }]; }
    let sp = [];
    try { sp = H.spaces(); } catch (e) { sp = [{ error: String(e) }]; }
    let mach = null;
    try { mach = H.machines(); } catch (e) { mach = String(e); }
    const d = {
      req, t: Date.now(), name: this.name, renders: this.renders, connected: this.connected, connects: this.connects,
      transport: this.transport, port: this.port, me: this.me, players: this.players, probe: this.probe,
      recv: this.recv, labelLog: this.labelLog, events: this.events, terminals: terms, spaces: sp, machines: mach,
      decode: this.decode, cid: this.cid, kaCount: this.kaCount, lastRx: this.lastRx, deadMs: this.deadMs,
      notifies: this.notifies, apiprobe: this.apiprobe || null, seen: this.seen,
      focused: H.focused(), window: H.window(),
    };
    const tmp = `${dir()}/dump.json.tmp`;
    await fs.writeFile(tmp, JSON.stringify(d));
    await H.exec("mv", ["-f", tmp, `${dir()}/dump.json`]);
  }

  render() {
    this.renders++;
    if (this.pendingDraw.length) {
      const now = Date.now();
      for (const r of this.pendingDraw) r.drawn = now;
      this.pendingDraw = [];
    }
    const box = (id, pos, dur, color, label) => {
      const lin = { duration: dur || 0, easing: "linear" };
      return div().id(`p-${id}`).absolute().left(pos ? pos[0] : 0).top(pos ? pos[1] : 0).w(14).h(14).bg(color)
        .transition("left", lin).transition("top", lin)
        .child(div().absolute().left(16).top(-2).text_size(11).child(label));
    };
    const field = div().id("field").relative().w(260).h(200).bg("#1e2230").border_1().border_color("#3a4058")
      .child(box("me", this.me.pos, 420, "#4caf50", `${this.name} (me)`));
    for (const [id, p] of Object.entries(this.players)) {
      if (p.to) field.child(box(id, p.to, p.dur, "#e0a030", `${p.name || id}`));
    }
    return div().id("f0lnet").size_full().bg("#14161c").text_color("#d0d4dc").p(8).flex().flex_col().gap(6)
      .child(`f0lnet ${this.name} id ${this.me.id || "-"} ${this.transport}:${this.port} `
        + `${this.connected ? "connected" : "offline"} (#${this.connects}) players ${Object.keys(this.players).length} `
        + `recv ${this.recv.length} renders ${this.renders}`)
      .child(field);
  }

  async close() {
    this.want = false;
    this.gen++;
    await this.closeSock();
  }
}
