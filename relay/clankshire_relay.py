#!/usr/bin/env python3
"""Clankshire relay (plan/specs/05-mehrspieler.md §3, §4): shares what Herdr does not share between the players of
one world: positions, who talks to which agent, who answers a prompt first, world.json and the statistics.
Standard library only (asyncio). It never runs a command; it only checks, stores and forwards JSON lines.

usage: python3 relay/clankshire_relay.py --port 47810 [--state-dir ~/.local/state/clankshire] [--config <relay.json>]
                                     [--ka 15] [--away 1800] [--idle 90] [--log <events.jsonl>]

Listening: 127.0.0.1:<port>, and when relay.json names a "lan" address also exactly that address (never 0.0.0.0 or
::). relay.json (default <state-dir>/relay.json, mode 0600): {"secret": "<at least 32 hex digits>", "lan": null}.
Without a secret the relay does not start. --port 0 picks a free port; the first line on stdout names the ports:
"clankshire-relay: listening on 127.0.0.1:47810[, <lan>:47810]".

Protocol: one JSON object per line (UTF-8, at most 64 KB per line; the relay writes ASCII only, json.dumps escapes
"ü"). Messages (Spec 05 §4):
  relay -> client  {"t":"challenge","nonce":"<32 hex>","v":1}                  first line after connecting
  client -> relay  {"t":"hello","name":..,"char":..,"v":1,"cid":..,"auth":"<hex HMAC-SHA256(secret, nonce)>"}
                   (key = the secret's UTF-8 bytes, message = the nonce's ASCII bytes)
                   wrong auth (also anything but 64 hex digits): {"t":"error","reason":"auth"} and closed; 5 wrong
                   ones from one address within a minute lock that address for 60 s ({"t":"error","reason":"locked"}:
                   new connections and hellos of connections already open, which are closed); a fifth player:
                   {"t":"error","reason":"full"} and closed. At most PREAUTH_PER_IP connections per address and
                   PREAUTH_MAX in all wait for their hello (HELLO_S each); one more: {"t":"error","reason":"busy"}
  relay -> client  {"t":"welcome","id":"p1","players":[{id,name,char,project,map,pos,dir,talk,away}],
                    "world":{..},"world_v":7}
  client -> relay  move {project,map,from,to,dur,dir} / at {project,map,pos,dir} / talk {agent|null}
  relay -> others  the same with "id"
  client -> relay  {"t":"answer","agent":"t7","prompt":"<hash>"} -> {"t":"answer.ok","agent","prompt"} for the first
                   per (agent, prompt), {"t":"answer.taken","agent","prompt","id":<first player>} for every later one
                   within ANSWER_KEEP_S (the relay only settles answers given at the same moment; a late one is
                   stopped by the client's guard; the client sends prompt = "<turn>-<dialog hash>", one per prompt)
  client -> relay  {"t":"me","name":..,"char":..} (name or character changed) -> others: the same with "id"
  client -> relay  {"t":"world.set","v":7,"world":{..}} -> all: {"t":"world","v":8,"world":{..}}; a stale v: only
                   the sender gets {"t":"world","v":<current>,"world":{current},"stale":true}
  client -> relay  {"t":"stats.get","range":"today"|"7d"|"all"} -> {"t":"stats","range":..,"stats":{stats.json}}
  relay -> all     {"t":"join",id,name,char,project,map,pos,dir}, {"t":"away","id"}, {"t":"leave","id"},
                   {"t":"ka"} every --ka seconds
A broken line: {"t":"error","reason":"bad line"} (or "too long"), the connection stays; NaN, Infinity and numbers
beyond the float range are a broken line too (JSON.parse in the mod refuses them), and the relay never writes them. Unknown messages and fields
are dropped. A hello with the "cid" of a registered player takes over that player's id: an old connection still open
is closed (no leave), an away player is back (join with the same id). A connection that ends after its welcome
makes its player "away" for --away seconds (figure, map and last position stay), then "leave". A logged-in
connection that sends nothing for --idle seconds (a client sends "at" every 5 s; a laptop gone to sleep sends
nothing and its socket would live on for minutes) is closed: away (Spec 05 §4 "Netz weg").
State (<state-dir>): world.json {"format":1,"v":<n>,"world":{..}} (written through a temporary file), stats.json
(read only, written by the statistics; missing: {}).
"""
import argparse
import asyncio
import hashlib
import hmac
import ipaddress
import json
import math
import os
import re
import secrets
import stat
import sys
import time

HOST = "127.0.0.1"
MAX_PLAYERS = 4
MAX_LINE = 64 * 1024
KA_S = 15.0
AWAY_S = 30 * 60.0
HELLO_S = 10.0
FAIL_MAX = 5              # wrong auths per address ...
FAIL_WINDOW_S = 60.0      # ... within this window
LOCK_S = 60.0             # lock the address that long
ANSWER_KEEP_S = 30.0      # (agent, prompt) decisions are kept this long (the race lasts milliseconds)
ANSWER_MAX = 512
IDLE_S = 90.0             # a logged-in connection silent this long is closed (clients send "at" every 5 s)
PREAUTH_PER_IP = 8        # connections of one address waiting for their hello
PREAUTH_MAX = 64          # all connections waiting for their hello
AUTH_RE = re.compile(r"^[0-9a-fA-F]{64}$")
MAX_COORD = 1e6
MAX_DUR = 60000
DIRS = ("up", "down", "left", "right")
RANGES = ("today", "7d", "all")
ID_RE = re.compile(r"^[A-Za-z0-9_.:/-]{1,64}$")     # project keys, map ids, agent addresses, character ids
CID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
HASH_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def now_s():
    return time.monotonic()


def dumps(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _no_constant(name):
    raise ValueError("%s is not JSON" % name)


def _finite_float(text):
    v = float(text)
    if not math.isfinite(v):
        raise ValueError("number out of range: %s" % text)
    return v


def loads(text):
    """json.loads without NaN, Infinity or overflowing numbers (ValueError): what JSON.parse accepts."""
    return json.loads(text, parse_constant=_no_constant, parse_float=_finite_float)


def auth_of(secret, nonce):
    return hmac.new(secret.encode("utf-8"), nonce.encode("ascii"), hashlib.sha256).hexdigest()


# ---- input checks: every value from a client goes through one of these ----------------------------------------------
def text(v, n):
    """A display text from outside: str, control characters removed, at most n characters; else None."""
    if not isinstance(v, str):
        return None
    t = "".join(c for c in v if c >= " " and c != "\x7f")[:n].strip()
    return t or None


def ident(v):
    return v if isinstance(v, str) and ID_RE.match(v) else None


def point(v):
    if not isinstance(v, list) or len(v) != 2:
        return None
    out = []
    for x in v:
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or abs(x) > MAX_COORD:
            return None
        out.append(round(x, 2) if isinstance(x, float) else x)
    return out


def clean(msg):
    """The checked copy of a forwardable message (move, at, talk) without its unknown fields, or None."""
    t = msg.get("t")
    if t == "talk":
        a = msg.get("agent")
        if a is None:
            return {"t": "talk", "agent": None}
        a = ident(a)
        return {"t": "talk", "agent": a} if a else None
    project, mp = ident(msg.get("project")), ident(msg.get("map"))
    d = msg.get("dir")
    d = d if d in DIRS else None
    if not project or not mp:
        return None
    if t == "move":
        a, b, dur = point(msg.get("from")), point(msg.get("to")), msg.get("dur")
        if not a or not b or isinstance(dur, bool) or not isinstance(dur, (int, float)) or not 0 <= dur <= MAX_DUR:
            return None
        return {"t": "move", "project": project, "map": mp, "from": a, "to": b, "dur": round(dur, 1), "dir": d}
    if t == "at":
        p = point(msg.get("pos"))
        return {"t": "at", "project": project, "map": mp, "pos": p, "dir": d} if p else None
    return None


def check_lan(addr):
    """The LAN address of relay.json: a single host address, never a wildcard."""
    if addr in (None, ""):
        return None
    ip = ipaddress.ip_address(str(addr))
    if ip.is_unspecified or ip.is_multicast:
        raise ValueError("lan must be one host address, not %s" % addr)
    return str(ip)


def load_config(path):
    with open(path) as f:
        cfg = json.load(f)
    if not isinstance(cfg, dict):
        raise ValueError("%s: not a JSON object" % path)
    secret = cfg.get("secret")
    if not isinstance(secret, str) or len(secret) < 32:
        raise ValueError("%s: \"secret\" missing or shorter than 32 characters (tools/clankshire remote serve --install "
                         "makes one with secrets.token_hex(16))" % path)
    mode = stat.S_IMODE(os.stat(path).st_mode)
    if mode & 0o077:
        print("clankshire-relay: warning: %s is readable by others (mode %o), it should be 0600" % (path, mode),
              file=sys.stderr, flush=True)
    return {"secret": secret, "lan": check_lan(cfg.get("lan"))}


class Player:
    def __init__(self, pid, cid):
        self.id = pid
        self.cid = cid
        self.name = None
        self.char = None
        self.project = None
        self.map = None
        self.pos = None
        self.dir = None
        self.talk = None
        self.conn = None          # the Conn while connected, else None (away)
        self.leave_task = None

    def public(self):
        return {"id": self.id, "name": self.name, "char": self.char, "project": self.project, "map": self.map,
                "pos": self.pos, "dir": self.dir, "talk": self.talk, "away": self.conn is None}


class Conn:
    def __init__(self, reader, writer, idle_s=IDLE_S):
        self.reader, self.writer = reader, writer
        self.idle_s = idle_s
        peer = writer.get_extra_info("peername")
        self.ip = peer[0] if peer else "?"
        self.player = None
        self.nonce = secrets.token_hex(16)
        self.closed = False

    def send(self, obj):
        if self.closed:
            return
        try:
            self.writer.write((dumps(obj) + "\n").encode("ascii"))
        except (ConnectionError, OSError, RuntimeError):
            self.closed = True

    def close(self):
        self.closed = True
        try:
            self.writer.close()
        except (ConnectionError, OSError, RuntimeError):
            pass

    async def lines(self):
        """Complete lines (bytes, without the newline) until the peer closes. A line longer than MAX_LINE yields
        None once and is skipped up to its end."""
        buf = b""
        skipping = False
        while True:
            if self.player is not None and self.idle_s and self.idle_s > 0:
                try:
                    chunk = await asyncio.wait_for(self.reader.read(16384), self.idle_s)
                except (asyncio.TimeoutError, TimeoutError):
                    return                       # silent too long: gone (the caller marks the player away)
            else:
                chunk = await self.reader.read(16384)
            if not chunk:
                return
            buf += chunk
            while True:
                i = buf.find(b"\n")
                if i < 0:
                    break
                line, buf = buf[:i], buf[i + 1:]
                if skipping:
                    skipping = False
                    continue
                yield None if len(line) > MAX_LINE else line
            if len(buf) > MAX_LINE:
                if not skipping:
                    yield None
                skipping = True
                buf = b""


class Relay:
    def __init__(self, secret, state_dir, ka_s=KA_S, away_s=AWAY_S, log_path=None, idle_s=IDLE_S):
        self.secret = secret
        self.idle_s = idle_s
        self.state_dir = state_dir
        self.ka_s = ka_s
        self.away_s = away_s
        self.players = {}            # id -> Player (connected and away)
        self.conns = set()
        self.fails = {}              # ip -> [monotonic times of wrong auths]
        self.locked = {}             # ip -> monotonic end of the lock
        self.answers = {}            # (agent, prompt) -> (player id, monotonic time)
        self.log_file = open(log_path, "a") if log_path else None
        self.world, self.world_v = self.load_world()

    # ---- state files --------------------------------------------------------------------------------------------
    def path(self, name):
        return os.path.join(self.state_dir, name)

    def load_world(self):
        try:
            with open(self.path("world.json")) as f:
                d = loads(f.read())
            if isinstance(d, dict) and isinstance(d.get("world"), dict) and isinstance(d.get("v"), int):
                return d["world"], d["v"]
        except (OSError, ValueError):
            pass
        return {"format": 1, "projects": {}}, 0

    def save_world(self):
        os.makedirs(self.state_dir, exist_ok=True)
        tmp = self.path("world.json.tmp")
        with open(tmp, "w") as f:
            json.dump({"format": 1, "v": self.world_v, "world": self.world}, f, indent=1, allow_nan=False)
        os.replace(tmp, self.path("world.json"))

    def load_stats(self):
        try:
            with open(self.path("stats.json")) as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def log(self, ev, **kw):
        if self.log_file:
            self.log_file.write(dumps({"t": round(time.time() * 1000), "ev": ev, **kw}) + "\n")
            self.log_file.flush()

    # ---- sending ------------------------------------------------------------------------------------------------
    def broadcast(self, obj, skip=None):
        for p in list(self.players.values()):
            if p.conn is not None and p.conn is not skip:
                p.conn.send(obj)

    async def keepalive(self):
        while True:
            await asyncio.sleep(self.ka_s)
            self.broadcast({"t": "ka"})

    # ---- authentication -----------------------------------------------------------------------------------------
    def is_locked(self, ip):
        end = self.locked.get(ip)
        if end is None:
            return False
        if now_s() >= end:
            del self.locked[ip]
            return False
        return True

    def fail(self, ip, skip=None):
        t = now_s()
        lst = [x for x in self.fails.get(ip, []) if t - x < FAIL_WINDOW_S] + [t]
        self.fails[ip] = lst
        if len(lst) >= FAIL_MAX:
            self.locked[ip] = t + LOCK_S
            self.fails[ip] = []
            self.log("lock", ip=ip)
            for c in [c for c in self.conns if c.ip == ip and c.player is None and not c.closed and c is not skip]:
                c.send({"t": "error", "reason": "locked"})      # no more guesses on connections opened before
                c.close()

    def preauth_full(self, conn):
        waiting = [c for c in self.conns if c is not conn and c.player is None and not c.closed]
        return len(waiting) >= PREAUTH_MAX or sum(1 for c in waiting if c.ip == conn.ip) >= PREAUTH_PER_IP

    def hello(self, conn, msg):
        """-> True when the connection may stay (a welcome went out)."""
        if self.is_locked(conn.ip):
            conn.send({"t": "error", "reason": "locked"})
            return False
        auth = msg.get("auth")
        want = auth_of(self.secret, conn.nonce)
        good = isinstance(auth, str) and AUTH_RE.match(auth) is not None
        if not good or not hmac.compare_digest(auth.lower().encode("ascii"), want.encode("ascii")):
            conn.send({"t": "error", "reason": "auth"})
            self.log("auth", ip=conn.ip)
            self.fail(conn.ip, skip=conn)
            return False
        cid = msg.get("cid")
        cid = cid if isinstance(cid, str) and CID_RE.match(cid) else None
        p = next((x for x in self.players.values() if cid and x.cid == cid), None)
        if p is not None:
            old = p.conn
            if old is not None:          # the same device again: its old connection is stale (no leave)
                old.player = None
                old.close()
                self.log("replace", id=p.id, cid=cid)
            if p.leave_task:
                p.leave_task.cancel()
                p.leave_task = None
        else:
            pid = next((f"p{i}" for i in range(1, MAX_PLAYERS + 1) if f"p{i}" not in self.players), None)
            if pid is None:
                conn.send({"t": "error", "reason": "full"})
                self.log("full", ip=conn.ip)
                return False
            p = Player(pid, cid)
            self.players[pid] = p
        p.conn = conn
        conn.player = p
        p.name = text(msg.get("name"), 32) or p.id
        ch = ident(msg.get("char"))
        p.char = ch if ch and "/" not in ch else None
        others = [x.public() for x in self.players.values() if x is not p]
        conn.send({"t": "welcome", "id": p.id, "players": others, "world": self.world, "world_v": self.world_v})
        j = p.public()
        j.pop("away")
        j["t"] = "join"
        self.broadcast(j, skip=conn)
        self.log("hello", id=p.id, cid=cid, name=p.name)
        return True

    # ---- messages after the welcome -----------------------------------------------------------------------------
    def message(self, conn, msg):
        p = conn.player
        t = msg.get("t")
        if t in ("move", "at", "talk"):
            m = clean(msg)
            if m is None:
                return
            if t == "talk":
                p.talk = m["agent"]
            else:
                p.project, p.map, p.dir = m["project"], m["map"], m["dir"] or p.dir
                p.pos = m["to"] if t == "move" else m["pos"]
            m["id"] = p.id
            self.broadcast(m, skip=conn)
        elif t == "me":
            p.name = text(msg.get("name"), 32) or p.name
            ch = ident(msg.get("char"))
            p.char = ch if ch and "/" not in ch else p.char
            self.broadcast({"t": "me", "id": p.id, "name": p.name, "char": p.char}, skip=conn)
        elif t == "answer":
            agent, prompt = ident(msg.get("agent")), msg.get("prompt")
            prompt = prompt if isinstance(prompt, str) and HASH_RE.match(prompt) else None
            if not agent or not prompt:
                return
            self.prune_answers()
            first = self.answers.get((agent, prompt))
            if first is None:
                self.answers[(agent, prompt)] = (p.id, now_s())
                conn.send({"t": "answer.ok", "agent": agent, "prompt": prompt})
            elif first[0] == p.id:        # the same player asks again (a retry): still its own
                conn.send({"t": "answer.ok", "agent": agent, "prompt": prompt})
            else:
                conn.send({"t": "answer.taken", "agent": agent, "prompt": prompt, "id": first[0]})
            self.log("answer", id=p.id, agent=agent, first=(first or (p.id,))[0])
        elif t == "world.set":
            v, w = msg.get("v"), msg.get("world")
            if isinstance(v, bool) or not isinstance(v, int) or not isinstance(w, dict):
                return
            if v != self.world_v:
                conn.send({"t": "world", "v": self.world_v, "world": self.world, "stale": True})
                self.log("world_stale", id=p.id, v=v, cur=self.world_v)
                return
            self.world = w
            self.world_v += 1
            self.save_world()
            self.broadcast({"t": "world", "v": self.world_v, "world": self.world})
            self.log("world", id=p.id, v=self.world_v)
        elif t == "stats.get":
            r = msg.get("range")
            r = r if r in RANGES else "all"
            conn.send({"t": "stats", "range": r, "stats": self.load_stats()})
        # anything else: dropped

    def prune_answers(self):
        t = now_s()
        for k in [k for k, v in self.answers.items() if t - v[1] > ANSWER_KEEP_S]:
            del self.answers[k]
        while len(self.answers) >= ANSWER_MAX:
            del self.answers[min(self.answers, key=lambda k: self.answers[k][1])]

    # ---- one connection -----------------------------------------------------------------------------------------
    async def handle(self, reader, writer):
        conn = Conn(reader, writer, self.idle_s)
        try:
            if self.is_locked(conn.ip):
                conn.send({"t": "error", "reason": "locked"})
                await writer.drain()
                return
            if self.preauth_full(conn):
                conn.send({"t": "error", "reason": "busy"})
                self.log("busy", ip=conn.ip)
                await writer.drain()
                return
            self.conns.add(conn)
            conn.send({"t": "challenge", "nonce": conn.nonce, "v": 1})
            await self.serve(conn)
        except (ConnectionError, OSError, asyncio.IncompleteReadError):
            pass
        except Exception as e:           # one broken connection never takes the relay down
            self.log("crash", ip=conn.ip, msg="%s: %s" % (type(e).__name__, e))
        finally:
            self.conns.discard(conn)
            self.gone(conn)
            conn.close()

    async def serve(self, conn):
        timer = asyncio.get_running_loop().call_later(HELLO_S, lambda: conn.player is None and conn.close())
        try:
            async for line in conn.lines():
                if conn.closed:
                    return
                if line is None:
                    conn.send({"t": "error", "reason": "too long"})
                    continue
                try:
                    msg = loads(line.decode("utf-8"))
                    if not isinstance(msg, dict):
                        raise ValueError
                except (ValueError, UnicodeDecodeError):
                    conn.send({"t": "error", "reason": "bad line"})
                    continue
                if conn.player is None:
                    if msg.get("t") != "hello":
                        continue
                    if not self.hello(conn, msg):
                        if not conn.closed:
                            await conn.writer.drain()
                        return
                    continue
                self.message(conn, msg)
                await conn.writer.drain()
        finally:
            timer.cancel()

    def gone(self, conn):
        """The connection ended: its player is away (the slot, figure and position stay), "leave" after away_s."""
        p = conn.player
        conn.player = None
        if p is None or p.conn is not conn:
            return
        p.conn = None
        p.talk = None
        self.broadcast({"t": "away", "id": p.id})
        self.log("away", id=p.id)
        p.leave_task = asyncio.get_running_loop().create_task(self.leave_later(p))

    async def leave_later(self, p):
        try:
            await asyncio.sleep(self.away_s)
        except asyncio.CancelledError:
            return
        if self.players.get(p.id) is p and p.conn is None:
            del self.players[p.id]
            self.broadcast({"t": "leave", "id": p.id})
            self.log("leave", id=p.id)


async def serve(port, cfg, state_dir, ka_s=KA_S, away_s=AWAY_S, log_path=None, ready=None, idle_s=IDLE_S):
    relay = Relay(cfg["secret"], state_dir, ka_s, away_s, log_path, idle_s)
    hosts = [HOST] + ([cfg["lan"]] if cfg.get("lan") and cfg["lan"] != HOST else [])
    first = await asyncio.start_server(relay.handle, HOST, port, limit=MAX_LINE * 2)
    port = first.sockets[0].getsockname()[1]
    servers = [first]
    for h in hosts[1:]:
        servers.append(await asyncio.start_server(relay.handle, h, port, limit=MAX_LINE * 2))
    relay.ka_task = asyncio.get_running_loop().create_task(relay.keepalive()) if ka_s > 0 else None
    where = ", ".join("%s:%d" % (h, port) for h in hosts)
    relay.log("listen", at=where)
    print("clankshire-relay: listening on %s" % where, flush=True)
    if ready:
        ready(relay, port)
    await asyncio.gather(*(s.serve_forever() for s in servers))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--state-dir", default=os.path.join(os.path.expanduser("~"), ".local", "state", "clankshire"))
    ap.add_argument("--config", default=None, help="relay.json (default <state-dir>/relay.json)")
    ap.add_argument("--ka", type=float, default=KA_S, help='seconds between {"t":"ka"} lines (0: none)')
    ap.add_argument("--away", type=float, default=AWAY_S, help="seconds an away player stays before leave")
    ap.add_argument("--idle", type=float, default=IDLE_S, help="seconds of silence before a logged-in connection is "
                    "closed (0: never)")
    ap.add_argument("--log", default=None, help="events as JSON lines (diagnostics)")
    a = ap.parse_args(argv)
    try:
        cfg = load_config(a.config or os.path.join(a.state_dir, "relay.json"))
    except (OSError, ValueError) as e:
        print("clankshire-relay: %s" % e, file=sys.stderr)
        return 2
    try:
        asyncio.run(serve(a.port, cfg, a.state_dir, a.ka, a.away, a.log, idle_s=a.idle))
    except KeyboardInterrupt:
        pass
    except OSError as e:
        print("clankshire-relay: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
