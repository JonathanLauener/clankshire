#!/usr/bin/env python3
"""S2 B9: a text field (InputState + Input from gpui-base) inside the map mod: open with a real key,
type, submit with Enter, the keyboard goes back to the map. Also Esc cancels. Needs the window active."""
import time

import lab


def main():
    lab.do("layout.switch", {"name": "s2f-both"})
    time.sleep(1.2)
    lab.do("focuslab.debug:paths:start,command,overlay,click,focused,lost,terminal")
    lab.do("focuslab.focus")
    time.sleep(0.3)
    out = {}
    before = lab.dump()["player"]["tile"]
    t0 = lab.now_ms()
    lab.wtype("-k", "i")                         # opens the panel (map key)
    time.sleep(0.3)
    d = lab.dump()
    out["after_i"] = {"mode": d["mode"], "map_handle_focused": d["focused"]}
    lab.wtype("hallo welt äöü wasd")             # letters a map would walk on
    time.sleep(0.2)
    lab.wtype("-k", "Return")
    time.sleep(0.3)
    d = lab.dump()
    out["after_enter"] = {"mode": d["mode"], "input": d["input"], "map_focused": d["focused"], "player_moved": d["player"]["tile"] != before}
    t1 = lab.now_ms()
    lab.wtype("-k", "d")
    time.sleep(0.25)
    d = lab.dump()
    out["key_after_submit_reaches_map"] = bool(lab.events_since(d, t1, {"step"}))
    lab.wtype("-k", "i")
    time.sleep(0.3)
    lab.wtype("verwerfen")
    lab.wtype("-k", "Escape")
    time.sleep(0.3)
    d = lab.dump()
    out["after_escape"] = {"mode": d["mode"], "input": d["input"], "map_focused": d["focused"]}
    out["events"] = [{k: e.get(k) for k in ("type", "key", "text", "focused")} for e in lab.events_since(d, t0, {"panel-open", "panel-close", "input-submit", "step"})]
    print(out)
    lab.save("b9_input.json", out)


if __name__ == "__main__":
    main()
