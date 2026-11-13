#!/usr/bin/env python3
"""Unit tests for spike/f0l/relay.py:  python3 -m unittest discover -s spike/f0l -p 'test_*.py'"""
import asyncio
import json
import socket
import struct
import threading
import time
import unittest

import relay
from wsclient import WSClient


class RelayCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        started = threading.Event()
        cls.ports = None

        def ready(_r, ports):
            cls.ports = ports
            started.set()

        def run():
            cls.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(cls.loop)
            cls.task = cls.loop.create_task(relay.serve(0, 0, ping_s=0.3, ready=ready))
            try:
                cls.loop.run_until_complete(cls.task)
            except asyncio.CancelledError:
                pass

        cls.thread = threading.Thread(target=run, daemon=True)
        cls.thread.start()
        started.wait(5)

    @classmethod
    def tearDownClass(cls):
        cls.loop.call_soon_threadsafe(cls.task.cancel)
        cls.thread.join(5)

    def ws(self, name):
        c = WSClient("127.0.0.1", self.ports[0])
        c.send({"t": "hello", "name": name, "char": "platzhalter", "v": 1})
        w = c.recv()
        self.assertEqual(w["t"], "welcome")
        return c, w

    def test_accept_key_rfc_example(self):
        self.assertEqual(relay.accept_key("dGhlIHNhbXBsZSBub25jZQ=="), "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=")

    def test_join_move_leave(self):
        a, wa = self.ws("A")
        b, wb = self.ws("B")
        self.assertEqual([p["id"] for p in wb["players"]], [wa["id"]])
        j = a.recv()
        self.assertEqual((j["t"], j["id"], j["name"]), ("join", wb["id"], "B"))
        mv = {"t": "move", "project": "shared:sp1", "map": "lager", "from": [1, 2], "to": [3, 4], "dur": 420, "dir": "left"}
        a.send(mv)
        got = b.recv()
        self.assertEqual(got["id"], wa["id"])
        self.assertEqual(got["to"], [3, 4])
        self.assertIn("rt", got)
        b.close()
        lv = a.recv()
        while lv["t"] != "leave":
            lv = a.recv()
        self.assertEqual(lv["id"], wb["id"])
        a.close()

    def test_fragmented_text_and_ping(self):
        a, _ = self.ws("F")
        b, wb = self.ws("G")
        a.recv()  # join of G
        body = json.dumps({"t": "at", "map": "m", "pos": [5, 6], "dir": "down"}).encode()
        a.send_frame(0x1, body[:5], fin=False)
        a.send_frame(0x9, b"hi")  # control frame between fragments
        a.send_frame(0x0, body[5:], fin=True)
        op, data = a.frame()
        self.assertEqual((op, data), (0xA, b"hi"))
        self.assertEqual(b.recv()["pos"], [5, 6])
        # relay pings every 0.3 s; recv() answers them and still returns the next message
        a.send({"t": "talk", "agent": "t7"})
        self.assertEqual(b.recv()["agent"], "t7")
        a.close()
        b.close()

    def test_tcp_and_ws_share_players(self):
        a, wa = self.ws("W")
        s = socket.create_connection(("127.0.0.1", self.ports[1]), timeout=5)
        f = s.makefile("rwb")
        f.write(b'{"t":"hello","name":"T","char":"x","v":1}\n')
        f.flush()
        w = json.loads(f.readline())
        self.assertEqual(w["t"], "welcome")
        self.assertIn(wa["id"], [p["id"] for p in w["players"]])
        self.assertEqual(a.recv()["t"], "join")
        f.write(b'{"t":"move","to":[9,9]}\n')
        f.flush()
        self.assertEqual(a.recv()["to"], [9, 9])
        a.send({"t": "move", "to": [1, 1]})
        self.assertEqual(json.loads(f.readline())["to"], [1, 1])
        s.close()
        a.close()

    def test_full_after_four(self):
        cs = [self.ws(f"P{i}")[0] for i in range(4)]
        extra = WSClient("127.0.0.1", self.ports[0])
        extra.send({"t": "hello", "name": "X"})
        msg = extra.recv()
        while msg["t"] != "error":
            msg = extra.recv()
        self.assertEqual(msg["reason"], "full")
        extra.close()
        for c in cs:
            c.close()

    def test_hello_first_and_bad_json(self):
        c = WSClient("127.0.0.1", self.ports[0])
        c.send({"t": "move", "to": [1, 1]})
        self.assertEqual(c.recv()["reason"], "hello first")
        c.send_frame(0x1, b"{nope")
        self.assertEqual(c.recv()["reason"], "bad json")
        c.close()

    def test_unmasked_frame_drops(self):
        c = WSClient("127.0.0.1", self.ports[0])
        c.sock.sendall(bytes([0x81, 2]) + b"{}")
        c.sock.settimeout(2)
        self.assertEqual(c.sock.recv(10), b"")
        c.sock.close()

    def test_close_echo(self):
        c = WSClient("127.0.0.1", self.ports[0])
        c.send_frame(0x8, struct.pack("!H", 1000))
        op, data = c.frame()
        self.assertEqual((op, data), (0x8, struct.pack("!H", 1000)))
        c.sock.close()


class KeepaliveCidSplitCase(unittest.TestCase):
    """Relay with {"t":"ka"} every 0.2 s, cid replacement and split UTF-8 writes (TCP lines)."""

    @classmethod
    def setUpClass(cls):
        started = threading.Event()

        def ready(_r, ports):
            cls.relay, cls.ports = _r, ports
            started.set()

        def run():
            cls.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(cls.loop)
            cls.task = cls.loop.create_task(relay.serve(0, 0, ping_s=0, ready=ready, ka_s=0.2, split_ms=40))
            try:
                cls.loop.run_until_complete(cls.task)
            except asyncio.CancelledError:
                pass

        cls.thread = threading.Thread(target=run, daemon=True)
        cls.thread.start()
        started.wait(5)

    @classmethod
    def tearDownClass(cls):
        cls.loop.call_soon_threadsafe(cls.task.cancel)
        cls.thread.join(5)

    def tcp(self, name, cid):
        s = socket.create_connection(("127.0.0.1", self.ports[1]), timeout=5)
        s.sendall((json.dumps({"t": "hello", "name": name, "char": "x", "v": 1, "cid": cid}) + "\n").encode())
        f = s.makefile("rb")
        return s, f, self.next(f)

    @staticmethod
    def next(f, skip=("ka",)):
        while True:
            line = f.readline()
            if not line:
                return None
            m = json.loads(line)
            if m.get("t") not in skip:
                return m

    def test_ka_reaches_tcp_peer(self):
        s, f, w = self.tcp("K", "cid-k")
        self.assertEqual(w["t"], "welcome")
        self.assertEqual(json.loads(f.readline())["t"], "ka")
        s.close()

    def test_same_cid_replaces_stale_peer(self):
        a1, fa1, wa1 = self.tcp("A", "cid-a")
        b, fb, wb = self.tcp("B", "cid-b")
        a2, fa2, wa2 = self.tcp("A", "cid-a")  # a1 is still open (half-open after sleep)
        self.assertEqual(wa2["id"], wa1["id"])
        self.assertEqual([p["id"] for p in wa2["players"]], [wb["id"]])
        self.assertIsNone(self.next(fa1, skip=("ka", "join")))  # the relay closed the stale connection
        j = self.next(fb)
        self.assertEqual((j["t"], j["id"]), ("join", wa1["id"]))
        self.assertEqual(sorted(self.relay.peers), sorted([wa1["id"], wb["id"]]))
        a2.sendall(b'{"t":"move","to":[2,2]}\n')
        self.assertEqual(self.next(fb)["to"], [2, 2])  # no leave came in between
        for s in (a1, a2, b):
            s.close()

    def test_split_inside_multibyte_character(self):
        a = socket.create_connection(("127.0.0.1", self.ports[1]), timeout=5)  # raw reads, no buffered file
        a.sendall(b'{"t":"hello","name":"A","char":"x","v":1,"cid":"cid-s1"}\n')
        b = socket.create_connection(("127.0.0.1", self.ports[1]), timeout=5)
        b.sendall('{"t":"hello","name":"Jürg","char":"x","v":1,"cid":"cid-s2"}\n'.encode())
        buf = b""
        first = None
        t0 = time.time()
        while b"J\xc3\xbcrg" not in buf and time.time() - t0 < 5:
            chunk = a.recv(4096)
            self.assertTrue(chunk)
            if b"J\xc3" in chunk and first is None:
                first = chunk
            buf += chunk
        self.assertTrue(first.endswith(b"J\xc3"), first)  # the write ended inside the "ü"
        a.close()
        b.close()


if __name__ == "__main__":
    unittest.main()
