#!/usr/bin/env python3
"""F0L test relay for Herdr Castle multiplayer (Spec 05 §3/§4), standard library only (asyncio).

Two listeners on 127.0.0.1 share one player table:
  --port      WebSocket (RFC 6455 subset: handshake, text frames, continuation, ping/pong, close)
  --tcp-port  JSON lines over plain TCP (for mods that use `net.connect`), optional

Protocol (one JSON object per WebSocket text message or per TCP line):
  client -> relay  {"t":"hello","name":"Lau","char":"du","v":1,"cid":"<stable client id>"}
  relay -> client  {"t":"welcome","id":"p1","players":[...],"world":{},"world_v":0}
  client -> relay  {"t":"move",...} / {"t":"at",...} / {"t":"talk",...}
  relay -> others  the same object plus "id" (sender) and "rt" (relay receive time, ms since epoch, diagnostics)
  relay -> others  {"t":"join","id":..,"name":..,"char":..} / {"t":"leave","id":..}
  relay -> client  {"t":"error","reason":"full"|"hello first"|"bad json"} (full: then closed)
  relay -> client  {"t":"ka"} every --ka seconds (keepalive for TCP and WebSocket peers; 0: none)
A hello whose "cid" matches a registered peer replaces that (stale) peer: the old connection is closed, the new one
takes its id and slot (a laptop back from sleep before its old half-open connection dropped).
At most four players. The relay never runs commands; it only forwards positions.
Lines are pure ASCII (json.dumps escapes non-ASCII as \\u00fc). --split-ms N (test only): lines carry raw UTF-8,
and every TCP line with a non-ASCII byte is written in two parts split inside its first multibyte character, N ms
apart (UTF-8 decoding across read() calls).

usage: python3 spike/f0l/relay.py --port 47801 [--tcp-port 47802] [--ping 20] [--ka 15] [--log events.jsonl]
"""
import argparse
import asyncio
import base64
import hashlib
import json
import struct
import sys
import time

HOST = "127.0.0.1"  # F0L: loopback only. LAN binding is a later decision (plan/facts/F0.md, item 6).
GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_PLAYERS = 4
MAX_FRAME = 64 * 1024
FORWARD = {"move", "at", "talk"}


def now_ms():
    return time.time() * 1000.0


def accept_key(key):
    return base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()


def encode_frame(opcode, payload=b""):
    """A server frame: FIN set, never masked (RFC 6455 §5.1)."""
    n = len(payload)
    head = bytes([0x80 | opcode])
    if n < 126:
        head += bytes([n])
    elif n < 65536:
        head += bytes([126]) + struct.pack("!H", n)
    else:
        head += bytes([127]) + struct.pack("!Q", n)
    return head + payload


class Closed(Exception):
    pass


async def read_frame(reader):
    """One frame: (fin, opcode, payload). Client frames must be masked."""
    b0, b1 = await reader.readexactly(2)
    fin, opcode, masked, n = b0 & 0x80, b0 & 0x0F, b1 & 0x80, b1 & 0x7F
    if b0 & 0x70:
        raise Closed("reserved bits set")
    if n == 126:
        n = struct.unpack("!H", await reader.readexactly(2))[0]
    elif n == 127:
        n = struct.unpack("!Q", await reader.readexactly(8))[0]
    if n > MAX_FRAME:
        raise Closed("frame too big")
    if not masked:
        raise Closed("unmasked client frame")
    mask = await reader.readexactly(4)
    data = bytearray(await reader.readexactly(n))
    for i in range(n):
        data[i] ^= mask[i & 3]
    return bool(fin), opcode, bytes(data)


class Peer:
    """One connected client (WebSocket or TCP line)."""

    def __init__(self, relay, reader, writer, kind):
        self.relay, self.reader, self.writer, self.kind = relay, reader, writer, kind
        self.id = None
        self.cid = ""
        self.info = {}
        self.lock = asyncio.Lock()
        addr = writer.get_extra_info("peername")
        self.addr = f"{addr[0]}:{addr[1]}" if addr else "?"

    async def send_raw(self, data):
        async with self.lock:
            self.writer.write(data)
            await self.writer.drain()

    async def send(self, obj):
        # json.dumps escapes non-ASCII (\u00fc), so normal lines are pure ASCII; the split test sends raw UTF-8
        text = json.dumps(obj, separators=(",", ":"), ensure_ascii=not self.relay.split_ms)
        if self.kind == "ws":
            await self.send_raw(encode_frame(0x1, text.encode()))
            return
        data = (text + "\n").encode()
        cut = next((i for i, b in enumerate(data) if b >= 0xC0), None) if self.relay.split_ms else None
        if cut is None:
            await self.send_raw(data)
            return
        async with self.lock:  # test only: split inside the multibyte character starting at `cut`
            self.writer.write(data[:cut + 1])
            await self.writer.drain()
            await asyncio.sleep(self.relay.split_ms / 1000)
            self.writer.write(data[cut + 1:])
            await self.writer.drain()
        self.relay.log("split", id=self.id, at=cut + 1, n=len(data))

    async def messages(self):
        """Yields text messages until the peer closes."""
        if self.kind == "tcp":
            while True:
                line = await self.reader.readline()
                if not line:
                    return
                line = line.strip()
                if line:
                    yield line.decode("utf-8", "replace")
            return
        parts, first_op = [], None
        while True:
            fin, op, data = await read_frame(self.reader)
            if op == 0x8:  # close: echo the status code, then stop
                code = data[:2] if len(data) >= 2 else b"\x03\xe8"
                try:
                    await self.send_raw(encode_frame(0x8, code))
                except (ConnectionError, OSError):
                    pass
                return
            if op == 0x9:
                await self.send_raw(encode_frame(0xA, data))
                continue
            if op == 0xA:
                self.relay.log("pong", id=self.id)
                continue
            if op in (0x1, 0x2):
                parts, first_op = [data], op
            elif op == 0x0 and first_op is not None:
                parts.append(data)
            else:
                raise Closed(f"unexpected opcode {op}")
            if fin:
                msg, op_done = b"".join(parts), first_op
                parts, first_op = [], None
                if op_done == 0x1:
                    yield msg.decode("utf-8", "replace")


class Relay:
    def __init__(self, ping_s=20.0, log_path=None, ka_s=0.0, split_ms=0):
        self.peers = {}  # id -> Peer
        self.ping_s = ping_s
        self.ka_s = ka_s
        self.split_ms = split_ms
        self.log_file = open(log_path, "a") if log_path else None
        self.counts = {"in": 0, "out": 0}

    def log(self, ev, **kw):
        if self.log_file:
            self.log_file.write(json.dumps({"t": round(now_ms(), 1), "ev": ev, **kw}) + "\n")
            self.log_file.flush()

    def free_id(self):
        for i in range(1, MAX_PLAYERS + 1):
            if f"p{i}" not in self.peers:
                return f"p{i}"
        return None

    async def broadcast(self, obj, skip=None):
        for pid, p in list(self.peers.items()):
            if p is skip:
                continue
            try:
                await p.send(obj)
                self.counts["out"] += 1
            except (ConnectionError, OSError):
                pass

    async def handle(self, peer):
        self.log("connect", kind=peer.kind, addr=peer.addr)
        try:
            async for text in peer.messages():
                rt = now_ms()
                self.counts["in"] += 1
                try:
                    msg = json.loads(text)
                    if not isinstance(msg, dict):
                        raise ValueError
                except ValueError:
                    await peer.send({"t": "error", "reason": "bad json"})
                    continue
                t = msg.get("t")
                if t == "hello":
                    cid = str(msg.get("cid", ""))[:64]
                    old = next((p for p in self.peers.values() if cid and p is not peer and p.cid == cid), None)
                    if peer.id is None and old is not None:  # same client again: the old connection is stale
                        del self.peers[old.id]
                        peer.id = old.id
                        self.peers[peer.id] = peer
                        self.log("replace", id=peer.id, cid=cid, old_addr=old.addr, addr=peer.addr)
                        try:
                            old.writer.close()
                        except (ConnectionError, OSError):
                            pass
                    peer.cid = cid
                    if peer.id is None:
                        pid = self.free_id()
                        if pid is None:
                            await peer.send({"t": "error", "reason": "full"})
                            self.log("full", addr=peer.addr)
                            return
                        peer.id = pid
                        self.peers[pid] = peer
                    peer.info = {"name": str(msg.get("name", ""))[:32], "char": str(msg.get("char", ""))[:32]}
                    others = [{"id": i, **p.info} for i, p in self.peers.items() if p is not peer]
                    await peer.send({"t": "welcome", "id": peer.id, "players": others, "world": {}, "world_v": 0})
                    await self.broadcast({"t": "join", "id": peer.id, **peer.info}, skip=peer)
                    self.log("hello", id=peer.id, kind=peer.kind, cid=peer.cid, **peer.info)
                elif peer.id is None:
                    await peer.send({"t": "error", "reason": "hello first"})
                elif t in FORWARD:
                    msg["id"] = peer.id
                    msg["rt"] = round(rt, 2)
                    for k in ("project", "map", "pos", "to", "dir"):
                        if k in msg:
                            peer.info[k] = msg[k]
                    await self.broadcast(msg, skip=peer)
                elif t == "ping":  # application-level echo for round-trip checks
                    await peer.send({"t": "pong", "ts": msg.get("ts"), "rt": round(rt, 2)})
        except (asyncio.IncompleteReadError, ConnectionError, OSError, Closed) as e:
            self.log("drop", id=peer.id, reason=type(e).__name__ + ":" + str(e))
        finally:
            if peer.id and self.peers.get(peer.id) is peer:
                del self.peers[peer.id]
                await self.broadcast({"t": "leave", "id": peer.id})
                self.log("leave", id=peer.id)
            try:
                peer.writer.close()
            except (ConnectionError, OSError):
                pass

    async def on_ws(self, reader, writer):
        try:
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 5)
        except (asyncio.TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, ConnectionError):
            writer.close()
            return
        lines = head.decode("latin-1").split("\r\n")
        hdr = {}
        for ln in lines[1:]:
            if ":" in ln:
                k, v = ln.split(":", 1)
                hdr[k.strip().lower()] = v.strip()
        key = hdr.get("sec-websocket-key")
        if not lines[0].startswith("GET ") or "websocket" not in hdr.get("upgrade", "").lower() or not key:
            writer.write(b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            await writer.drain()
            writer.close()
            return
        writer.write(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                      f"Sec-WebSocket-Accept: {accept_key(key)}\r\n\r\n").encode())
        await writer.drain()
        peer = Peer(self, reader, writer, "ws")
        pinger = asyncio.create_task(self.pinger(peer)) if self.ping_s > 0 else None
        try:
            await self.handle(peer)
        finally:
            if pinger:
                pinger.cancel()

    async def on_tcp(self, reader, writer):
        await self.handle(Peer(self, reader, writer, "tcp"))

    async def pinger(self, peer):
        while True:
            await asyncio.sleep(self.ping_s)
            try:
                await peer.send_raw(encode_frame(0x9, b"k"))
                self.log("ping", id=peer.id)
            except (ConnectionError, OSError):
                return


    async def keepalive(self):
        while True:
            await asyncio.sleep(self.ka_s)
            await self.broadcast({"t": "ka"})
            self.log("ka", n=len(self.peers))


async def serve(port, tcp_port=None, ping_s=20.0, log_path=None, ready=None, ka_s=0.0, split_ms=0):
    relay = Relay(ping_s, log_path, ka_s, split_ms)
    servers = [await asyncio.start_server(relay.on_ws, HOST, port)]
    if tcp_port is not None:
        servers.append(await asyncio.start_server(relay.on_tcp, HOST, tcp_port))
    ports = [s.sockets[0].getsockname()[1] for s in servers]
    relay.log("listen", host=HOST, ports=ports, ka=ka_s, split_ms=split_ms)
    if ka_s > 0:
        relay.ka_task = asyncio.create_task(relay.keepalive())  # kept referenced: asyncio holds tasks weakly
    if ready:
        ready(relay, ports)
    else:
        print(f"relay: listening on {HOST} ports {ports}", flush=True)
    await asyncio.gather(*(s.serve_forever() for s in servers))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=47801)
    ap.add_argument("--tcp-port", type=int, default=None)
    ap.add_argument("--ping", type=float, default=20.0, help="seconds between WebSocket pings (0: none)")
    ap.add_argument("--ka", type=float, default=0.0, help='seconds between {"t":"ka"} to every player (0: none)')
    ap.add_argument("--split-ms", type=int, default=0, help="test only: split non-ASCII TCP lines, N ms apart")
    ap.add_argument("--log", default=None)
    a = ap.parse_args()
    try:
        asyncio.run(serve(a.port, a.tcp_port, a.ping, a.log, ka_s=a.ka, split_ms=a.split_ms))
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
