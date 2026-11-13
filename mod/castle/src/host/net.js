// net.js - the connection to the relay (Spec 05 §3, §4; plan/facts/F0.md): JSON lines over TCP with the app's module
// "net" (import { connect } from "net"; no WebSocket). One long task of the world's copy (main.js init) runs every
// session: connect, challenge -> hello with auth = hex HMAC-SHA256(secret, nonce) (createHmac of "crypto" when it gives
// the same answer as pure/hmac.js, else pure/hmac.js), then every line to the handlers. Rules from F0:
//   - bytes are buffered and split at 0x0A, only whole lines are decoded (a character may span two read() calls)
//   - read() throws "os error 11" after 30 s without bytes; the socket stays usable: read on
//   - the relay sends {"t":"ka"} every 15 s; nothing for DEAD_MS (45 s) -> the socket is closed and built again
//   - a session that ends (relay gone, socket closed, auth refused) is tried again every RETRY_MS (5 s)
//   - no welcome WELCOME_MS after connecting (a refused or unreadable welcome; the relay's ka would keep the dead dog
//     quiet): the socket is closed and built again
//   - no setTimeout (throws in a mod): timers are cx.timer / cx.sleep of the task
//   - written lines are ASCII only (non-ASCII escaped as ü, Spec 05 §4)
// The connection is wanted only while configure() got a config (systems/presence.js: shared_core set, the current
// project in realm "shared", client.json "relay" complete); configure(null) closes it.
//
//   createNet({ settle }) -> net         settle(cx): main.js settle (events, jobs, redraw) after the handlers ran
//     net.init(cx)                     main.js init: starts the one task (it waits while nothing is configured)
//     net.configure(cfg | null)        cfg = { host, port, secret, hello: { name, char, cid } }; a changed host,
//                                      port, secret or cid closes the running session and starts a new one at once;
//                                      a changed name or char only replaces net.cfg (the next hello uses it;
//                                      systems/presence.js sends {"t":"me"} meanwhile)
//     net.helloKey                     JSON [name, char] of the hello the running session logged in with
//     net.on(fn)                       fn(msg, cx) for every message but "ka", also { t: "_down", why } when a
//                                      session that had its welcome ends
//     net.send(obj) -> bool            only after the welcome (false otherwise, nothing queued)
//     net.connected                    the welcome came and the session runs
//     net.close()                      main.js close(): ends the session and the task (layout switch, window closed)
//     net.dump()                       { want, connected, host, port, id, connects, last: { t, at }, rx, tx, error,
//                                        hmac: "crypto" | "js" | null, sessions }
// Pure helpers (tests/unit/net.test.mjs):
//   splitLines(rest, chunk) -> { rest, lines }   rest and chunk Uint8Array; lines Uint8Array without the newline
//   asciiLine(obj)          -> JSON text with every non-ASCII character escaped, no newline
//   parseLine(bytes)        -> object or null (not JSON, not an object)
import { hmacSha256Hex, utf8Text } from "../pure/hmac.js";

export const RETRY_MS = 5000;
export const DEAD_MS = 45000;
export const DOG_MS = 5000;
export const WELCOME_MS = 15000;
export const MAX_LINE = 64 * 1024;
const KEEP_ERRORS = 10;

export function splitLines(rest, chunk) {
  const all = new Uint8Array(rest.length + chunk.length);
  all.set(rest, 0);
  all.set(chunk, rest.length);
  const lines = [];
  let start = 0;
  for (let i = 0; i < all.length; i++) {
    if (all[i] === 10) {
      lines.push(all.subarray(start, i));
      start = i + 1;
    }
  }
  let left = all.slice(start);
  if (left.length > MAX_LINE) left = new Uint8Array(0);      // an endless line: dropped (the relay never sends one)
  return { rest: left, lines };
}

export function asciiLine(obj) {
  return JSON.stringify(obj).replace(/[\u007f-￿]/g, (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));
}

export function parseLine(bytes) {
  try {
    const m = JSON.parse(utf8Text(bytes));
    return m && typeof m === "object" && !Array.isArray(m) ? m : null;
  } catch {
    return null;
  }
}

/** The HMAC implementation: crypto.createHmac when present and right (RFC 4231 case 2), else pure/hmac.js. */
async function pickHmac() {
  const want = "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843";
  try {
    const C = await import("crypto");
    const make = C.createHmac || (C.default && C.default.createHmac);
    if (typeof make === "function") {
      const f = (key, msg) => String(make("sha256", key).update(msg).digest("hex"));
      if (f("Jefe", "what do ya want for nothing?") === want) return { how: "crypto", f };
    }
  } catch {}
  return { how: "js", f: hmacSha256Hex };
}

export function createNet(opts) {
  const N = {
    cfg: null, key: null, helloKey: null, gen: 0, closed: false, connected: false, open: false, sock: null, id: null,
    connects: 0, sessions: 0, rx: 0, tx: 0, last: null, lastRx: 0, errors: [], hmac: null, handlers: [], wake: null,
  };
  const settle = (opts && opts.settle) || (() => {});

  const note = (what, e) => {
    N.errors.push({ t: Date.now(), what, msg: e && e.message ? e.message : String(e ?? "") });
    if (N.errors.length > KEEP_ERRORS) N.errors.shift();
  };

  const dispatch = (msg, cx) => {
    for (const fn of N.handlers) {
      try {
        fn(msg, cx);
      } catch (e) {
        note(`handler ${msg && msg.t}`, e);
      }
    }
    try {
      settle(cx);
    } catch (e) {
      note("settle", e);
    }
  };

  const write = (s, obj) => {
    N.tx++;
    Promise.resolve(s.write(asciiLine(obj) + "\n")).catch((e) => note("write", e));
  };

  const poke = () => {
    const w = N.wake;
    N.wake = null;
    if (w) w();
  };

  /** One session: connect, log in, read until the end. */
  async function session(cx, cfg, gen) {
    if (!N.hmac) N.hmac = await pickHmac();
    const net = await import("net");
    const connect = net.connect || (net.default && net.default.connect);
    const s = await connect(cfg.host, cfg.port);
    if (gen !== N.gen || N.closed) {
      s.close();
      return;
    }
    N.sock = s;
    N.open = true;
    N.sessions++;
    N.lastRx = Date.now();
    const opened = N.lastRx;
    const dog = cx.timer.every(DOG_MS, () => {
      if (N.sock !== s) return;
      const now = Date.now();
      if (now - N.lastRx > DEAD_MS) {
        note("dead", `nothing for ${now - N.lastRx} ms`);
        try { s.close(); } catch {}
      } else if (!N.connected && now - opened > WELCOME_MS) {
        note("dead", `no welcome ${now - opened} ms after connecting`);
        try { s.close(); } catch {}
      }
    });
    let rest = new Uint8Array(0);
    try {
      for (;;) {
        let chunk;
        try {
          chunk = await s.read();
        } catch (e) {
          if (gen !== N.gen || N.closed) return;
          if (String(e).includes("os error 11")) continue;     // 30 s without bytes (F0 3b): read on
          throw e;
        }
        if (chunk === null || chunk === undefined || gen !== N.gen || N.closed) return;
        N.lastRx = Date.now();
        const sp = splitLines(rest, chunk);
        rest = sp.rest;
        for (const line of sp.lines) {
          if (!line.length) continue;
          const m = parseLine(line);
          if (!m || typeof m.t !== "string") continue;
          N.rx++;
          N.last = { t: m.t, at: N.lastRx };
          if (m.t === "ka") continue;                        // keepalive: nothing to draw
          if (!N.connected) {
            if (m.t === "challenge" && typeof m.nonce === "string") {
              const auth = N.hmac.f(cfg.secret, m.nonce);
              const hello = gen === N.gen && N.cfg ? N.cfg.hello : cfg.hello;     // the newest name and char
              N.helloKey = JSON.stringify([(hello && hello.name) || null, (hello && hello.char) || null]);
              write(s, Object.assign({ t: "hello", v: 1 }, hello, { auth }));
              continue;
            }
            if (m.t === "error") {
              note("relay", m.reason);
              continue;
            }
            if (m.t !== "welcome") continue;
            N.connected = true;
            N.id = m.id;
            N.connects++;
          }
          dispatch(m, cx);
        }
      }
    } finally {
      dog.cancel();
      if (N.sock === s) N.sock = null;
      N.open = false;
      try { s.close(); } catch {}
    }
  }

  N.init = (cx) => {
    cx.spawn(async (cx) => {
      while (!N.closed) {
        const cfg = N.cfg;
        if (!cfg) {
          await new Promise((r) => { N.wake = r; });
          continue;
        }
        const gen = N.gen;
        let why = "end";
        try {
          await session(cx, cfg, gen);
        } catch (e) {
          why = "error";
          note("session", e);
        }
        const was = N.connected;
        N.connected = false;
        N.id = null;
        if (was) dispatch({ t: "_down", why }, cx);
        if (N.closed) break;
        if (gen === N.gen) await Promise.race([cx.sleep(RETRY_MS), new Promise((r) => { N.wake = r; })]);
        N.wake = null;
      }
    });
  };

  N.configure = (cfg) => {
    const key = cfg ? JSON.stringify([cfg.host, cfg.port, cfg.secret, cfg.hello ? cfg.hello.cid : null]) : null;
    if (key === N.key) {
      if (cfg) N.cfg = JSON.parse(JSON.stringify(cfg));        // name or char only: no new login
      return;
    }
    N.key = key;
    N.cfg = cfg ? JSON.parse(JSON.stringify(cfg)) : null;
    N.gen++;
    const s = N.sock;
    if (s) {
      N.sock = null;
      try { s.close(); } catch {}
    }
    poke();
  };

  N.on = (fn) => {
    N.handlers.push(fn);
    return () => { N.handlers = N.handlers.filter((f) => f !== fn); };
  };

  N.send = (obj) => {
    if (!N.connected || !N.sock) return false;
    write(N.sock, obj);
    return true;
  };

  N.close = () => {
    N.closed = true;
    N.cfg = null;
    N.key = null;
    N.gen++;
    const s = N.sock;
    N.sock = null;
    if (s) {
      try { s.close(); } catch {}
    }
    N.connected = false;
    poke();
  };

  N.dump = () => ({
    want: !!N.cfg, connected: N.connected, open: N.open, host: N.cfg ? N.cfg.host : null, port: N.cfg ? N.cfg.port : null,
    id: N.id, connects: N.connects, sessions: N.sessions, last: N.last, rx: N.rx, tx: N.tx,
    error: N.errors.length ? N.errors[N.errors.length - 1] : null, errors: N.errors.slice(),
    hmac: N.hmac ? N.hmac.how : null,
  });

  return N;
}
