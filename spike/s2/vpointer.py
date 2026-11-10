#!/usr/bin/env python3
"""Minimal Wayland client (stdlib only) for zwlr_virtual_pointer_v1: move the pointer to a point in
global logical coordinates and click. Spike S2 uses it for the click tests; lab.click() guards it so
that it only presses inside the test window while that window is active.

  python3 vpointer.py move X Y
  python3 vpointer.py click X Y [button]     (button: left | right, default left)
"""
import json
import os
import socket
import struct
import subprocess
import sys
import time

BTN = {"left": 0x110, "right": 0x111}


class Wayland:
    def __init__(self):
        rt = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
        disp = os.environ.get("WAYLAND_DISPLAY", "wayland-1")
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.connect(os.path.join(rt, disp))
        self.next_id = 2
        self.buf = b""
        self.globals = {}

    def new_id(self):
        i = self.next_id
        self.next_id += 1
        return i

    def send(self, obj, op, payload=b""):
        self.s.sendall(struct.pack("<II", obj, ((8 + len(payload)) << 16) | op) + payload)

    @staticmethod
    def string(text):
        b = text.encode() + b"\0"
        return struct.pack("<I", len(b)) + b + b"\0" * ((4 - len(b) % 4) % 4)

    def read_until_done(self, cb):
        """Reads events until wl_callback cb sends done; collects registry globals."""
        while True:
            while len(self.buf) < 8:
                self.buf += self.s.recv(65536)
            obj, sz_op = struct.unpack("<II", self.buf[:8])
            size, op = sz_op >> 16, sz_op & 0xFFFF
            while len(self.buf) < size:
                self.buf += self.s.recv(65536)
            msg, self.buf = self.buf[8:size], self.buf[size:]
            if obj == 1 and op == 0:
                raise RuntimeError(f"wayland error: {msg!r}")
            if obj == self.registry and op == 0:
                name = struct.unpack("<I", msg[:4])[0]
                ln = struct.unpack("<I", msg[4:8])[0]
                iface = msg[8:8 + ln - 1].decode()
                off = 8 + ln + ((4 - ln % 4) % 4)
                ver = struct.unpack("<I", msg[off:off + 4])[0]
                self.globals[iface] = (name, ver)
            if obj == cb and op == 0:
                return

    def roundtrip(self):
        cb = self.new_id()
        self.send(1, 0, struct.pack("<I", cb))           # wl_display.sync
        self.read_until_done(cb)

    def setup(self):
        self.registry = self.new_id()
        self.send(1, 1, struct.pack("<I", self.registry))  # wl_display.get_registry
        self.roundtrip()
        seat = self.bind("wl_seat", 1)
        mgr = self.bind("zwlr_virtual_pointer_manager_v1", 1)
        self.ptr = self.new_id()
        self.send(mgr, 0, struct.pack("<II", seat, self.ptr))  # create_virtual_pointer(seat, id)
        self.roundtrip()

    def bind(self, iface, version):
        name, ver = self.globals[iface]
        oid = self.new_id()
        self.send(self.registry, 0, struct.pack("<I", name) + self.string(iface) + struct.pack("<II", min(version, ver), oid))
        return oid

    @staticmethod
    def ms():
        return int(time.monotonic() * 1000) & 0xFFFFFFFF

    def move(self, x, y, extent):
        self.send(self.ptr, 1, struct.pack("<IIIII", self.ms(), int(x), int(y), int(extent[0]), int(extent[1])))
        self.send(self.ptr, 4)                              # frame
        self.roundtrip()

    def button(self, btn, pressed):
        self.send(self.ptr, 2, struct.pack("<III", self.ms(), btn, 1 if pressed else 0))
        self.send(self.ptr, 4)
        self.roundtrip()


def layout_extent():
    mons = json.loads(subprocess.run(["hyprctl", "monitors", "-j"], capture_output=True, text=True).stdout)
    w = max(m["x"] + m["width"] / m["scale"] for m in mons)
    h = max(m["y"] + m["height"] / m["scale"] for m in mons)
    return round(w), round(h)


def main(argv):
    w = Wayland()
    w.setup()
    ext = layout_extent()
    x, y = float(argv[2]), float(argv[3])
    w.move(x, y, ext)
    if argv[1] == "click":
        time.sleep(0.05)
        b = BTN[argv[4] if len(argv) > 4 else "left"]
        w.button(b, True)
        time.sleep(0.06)
        w.button(b, False)
    time.sleep(0.05)


if __name__ == "__main__":
    main(sys.argv)
