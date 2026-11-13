#!/usr/bin/env python3
"""Minimal blocking WebSocket client (standard library) for testing spike/f0l/relay.py."""
import base64
import json
import os
import socket
import struct

from relay import accept_key


class WSClient:
    def __init__(self, host, port, timeout=5.0):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET / HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                           f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("handshake: closed")
            buf += chunk
        head, self.buf = buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0] or accept_key(key).encode() not in head:
            raise ConnectionError("handshake failed: " + head.decode("latin-1"))

    def _recv(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send_frame(self, opcode, payload, fin=True):
        mask = os.urandom(4)
        n = len(payload)
        head = bytes([(0x80 if fin else 0) | opcode])
        if n < 126:
            head += bytes([0x80 | n])
        elif n < 65536:
            head += bytes([0x80 | 126]) + struct.pack("!H", n)
        else:
            head += bytes([0x80 | 127]) + struct.pack("!Q", n)
        self.sock.sendall(head + mask + bytes(b ^ mask[i & 3] for i, b in enumerate(payload)))

    def send(self, obj):
        self.send_frame(0x1, json.dumps(obj).encode())

    def frame(self):
        b0, b1 = self._recv(2)
        n = b1 & 0x7F
        if n == 126:
            n = struct.unpack("!H", self._recv(2))[0]
        elif n == 127:
            n = struct.unpack("!Q", self._recv(8))[0]
        return b0 & 0x0F, self._recv(n)

    def recv(self):
        """Next text message as an object (answers pings on the way)."""
        while True:
            op, data = self.frame()
            if op == 0x9:
                self.send_frame(0xA, data)
            elif op == 0x1:
                return json.loads(data)
            elif op == 0x8:
                raise ConnectionError("closed by relay")

    def close(self):
        try:
            self.send_frame(0x8, struct.pack("!H", 1000))
            self.frame()
        except (OSError, ConnectionError):
            pass
        self.sock.close()
