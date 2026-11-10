#!/usr/bin/env python3
"""Measure hc's quiet wait after a person typed into a terminal.

Usage: HC_SESSION=castle-s3 python3 spike/s3/quiet.py <terminal> <mode>
  mode "keys": person presses x + backspace through `hc attach`, then `hc keys <t> right` at once
  mode "send": same, then `hc send <t> "<text>"` at once
  mode "none": no typing, just time the command (baseline)
Prints the elapsed milliseconds of the hc command.
"""
import fcntl
import os
import pty
import struct
import subprocess
import sys
import termios
import time

term, mode = sys.argv[1], sys.argv[2]
text = sys.argv[3] if len(sys.argv) > 3 else "Antworte nur mit OK."

pid, fd = (None, None)
if mode != "none":
    pid, fd = pty.fork()
    if pid == 0:
        os.execvp("hc", ["hc", "attach", term])
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
    deadline = time.time() + 2.0
    while time.time() < deadline:  # drain the first screen
        try:
            os.set_blocking(fd, False)
            os.read(fd, 65536)
        except (BlockingIOError, OSError):
            time.sleep(0.05)
    os.write(fd, b"x")
    time.sleep(0.05)
    os.write(fd, b"\x7f")
    time.sleep(0.05)

cmd = ["hc", "keys", term, "right"] if mode in ("keys", "none") else ["hc", "send", term, text]
t0 = time.time()
subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
elapsed = int((time.time() - t0) * 1000)
print(f"{mode}: {' '.join(cmd[:3])} took {elapsed} ms")

if pid:
    os.write(fd, b"\x1c")  # ctrl+\ detaches
    time.sleep(0.3)
    try:
        os.kill(pid, 15)
    except ProcessLookupError:
        pass
    os.waitpid(pid, 0)
