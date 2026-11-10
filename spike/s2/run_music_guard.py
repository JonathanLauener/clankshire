#!/usr/bin/env python3
"""S2 D16 (guard): music in mpv under a detached guard shell (s2lab MUSIC_SH). Stops on music:stop,
on a layout switch (close()), on window close (close()) and when the app is killed (-9, no close())."""
import json
import os
import subprocess
import time

import lab

SND = os.path.join(lab.ROOT, "spike", "s2", "sounds")


def mpv():
    out = []
    for pid in subprocess.run(["pgrep", "-x", "mpv"], capture_output=True, text=True).stdout.split():
        try:
            if b"loop-file=inf" in open(f"/proc/{pid}/cmdline", "rb").read():
                out.append(int(pid))
        except OSError:
            pass
    return out


def start_app():
    if not subprocess.run([lab.DEV, "pid"], env=lab.ENV, capture_output=True).stdout.strip():
        subprocess.run([lab.DEV, "start"], env=dict(lab.ENV, FOCUS="1", SOUND="1"), check=True, capture_output=True)
        time.sleep(3)
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.5)


def play():
    lab.do(f"s2lab.music:start:{SND}/long20.ogg:20")
    time.sleep(1.0)
    return mpv()


def gone_after(seconds):
    t0 = time.time()
    while time.time() - t0 < seconds:
        if not mpv():
            return round(time.time() - t0, 2)
        time.sleep(0.05)
    return None


def main():
    res = {}
    start_app()
    res["stop_command"] = {"running": play()}
    t = time.time(); lab.do("s2lab.music:stop")
    res["stop_command"]["gone_after_s"] = gone_after(3)
    res["layout_switch"] = {"running": play()}
    lab.do("layout.switch", {"name": "s2world"})
    res["layout_switch"]["gone_after_s"] = gone_after(3)
    start_app()
    res["window_close"] = {"running": play()}
    lab.dev("stop")
    res["window_close"]["gone_after_s"] = gone_after(3)
    start_app()
    res["app_sigkill"] = {"running": play()}
    os.kill(lab.app_pid(), 9)
    res["app_sigkill"]["gone_after_s"] = gone_after(4)
    for p in mpv():
        os.kill(p, 15)
    start_app()
    print(json.dumps(res))
    d = lab.read_json(f"{lab.RESULTS}/d15_sound.json")
    d["music"]["guard"] = res
    lab.save("d15_sound.json", d)


if __name__ == "__main__":
    main()
