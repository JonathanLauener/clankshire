#!/usr/bin/env python3
"""F0L: local multiplayer checks (plan/prompts/F0L-mehrspieler-lokal.md). Run only while holding the app lock.

  WS=10 python3 spike/f0l/run_f0l.py <step> [<step>...]
Steps: start probe share labels tabs relay-up ws tcp kill load agent answer resize local relay-down stop
Settle stage (2026-11-13, reviewer findings): tabs (fresh space, unique tags) resize-main resize (overlays + shots)
answer2 answer3 labels-machine apiprobe utf8 tcp-idle freeze latency-hidden load2
Instances: f0a, f0b (CORE=f0, shared core castle-f0), f0c (own core castle-f0c, step local).
Results: spike/f0l/results/<step>.json. The relay binds 127.0.0.1 only; its pid is in .dev/f0l-relay.pid.
"""
import json
import os
import random
import signal
import socket
import subprocess
import sys
import threading
import time

import lab

RELAY_PID = os.path.join(lab.ROOT, ".dev", "f0l-relay.pid")
RELAY_LOG = os.path.join(lab.RESULTS, "relay-events.jsonl")
WSPORT, TCPPORT = 47801, 47802
WORK = os.path.join(lab.HERE, "work")
AB = ("f0a", "f0b")


def start_inst(inst):
    print(lab.dev(inst, "start").strip())
    print(subprocess.run([os.path.join(lab.HERE, "install.sh"), inst], capture_output=True, text=True).stdout.strip())
    time.sleep(1.0)
    lab.do(inst, "layout.switch", {"name": "f0lnet"})
    time.sleep(1.0)


def step_start():
    for i in AB:
        start_inst(i)
    out = {i: {"env": lab.dev(i, "env"), "status": lab.status(i)} for i in AB}
    lab.save("start.json", out)


def step_probe():
    out = {}
    for i in AB:
        lab.cmd(i, "probe")
        time.sleep(0.5)
        out[i] = lab.dump(i)["probe"]
    lab.save("probe.json", out)


def term_view(d):
    return sorted((t["address"], t.get("name"), json.dumps(t.get("status")), t.get("cols"), t.get("rows")) for t in d["terminals"])


def step_share():
    """One space with a shell tab made from f0a: same spaces, tabs, terminals, ids on both?"""
    sp = lab.do("f0a", "space.new", {"name": "shared", "tab": "sh1", "folder": WORK})
    time.sleep(2.0)
    out = {"space_new": sp, "ls": {i: lab.ls(i) for i in AB}, "hc_ls": {i: lab.hcj(i, "ls") for i in AB}}
    dumps = {i: lab.dump(i) for i in AB}
    out["mod_spaces"] = {i: dumps[i]["spaces"] for i in AB}
    out["mod_terminals"] = {i: dumps[i]["terminals"] for i in AB}
    out["mod_machines"] = {i: dumps[i]["machines"] for i in AB}
    out["same_ls"] = out["ls"]["f0a"] == out["ls"]["f0b"]
    out["same_terminals"] = term_view(dumps["f0a"]) == term_view(dumps["f0b"])
    lab.save(f"share{os.environ.get('F0L_TAG', '')}.json", out)
    print("same ls:", out["same_ls"], "same terminals:", out["same_terminals"])


def shell_term():
    for t in lab.dump("f0a")["terminals"]:  # hc ls --json carries no labels; terminals() does
        if (t.get("labels") or {}).get("herdr.tab") and t.get("program") == "shell":
            return t["address"]
    raise RuntimeError("no tab terminal")


def step_labels(n=20):
    """castle.char set from f0a's mod (hc label); when does each client's terminals() show it?"""
    term = shell_term()
    for i in AB:
        lab.cmd(i, "clear")
        lab.cmd(i, "watch:on")
    time.sleep(1.0)
    for k in range(n):
        lab.cmd("f0a", f"label:{term}:v{k}")
        time.sleep(1.3)
    time.sleep(1.5)
    d = {i: lab.dump(i) for i in AB}
    for i in AB:
        lab.cmd(i, "watch:off")
    sets = {e["value"]: e for e in d["f0a"]["labelLog"] if e["kind"] == "set"}
    res = {"terminal": term, "n": n}
    for i in AB:
        seen = {e["value"]: e["t"] for e in d[i]["labelLog"] if e["kind"] == "seen" and e["term"] == term}
        res[f"lag_{i}_ms"] = lab.stats([seen[v] - s["t"] for v, s in sets.items() if v in seen])
        res[f"missing_{i}"] = [v for v in sets if v not in seen]
    res["hc_label_ms"] = lab.stats([s["done"] - s["t"] for s in sets.values()])
    res["raw"] = {i: d[i]["labelLog"] for i in AB}
    lab.save("labels.json", {k: v for k, v in res.items()})
    print({k: v for k, v in res.items() if k != "raw"})


def tab_index(l):
    """(tab id -> name, terminal -> (tab id, tab name)) from herdr-app ls."""
    tabs, terms = {}, {}
    for sp in l.get("spaces", []):
        for t in sp.get("tabs", []):
            tabs[t["id"]] = t.get("name")
            for x in t.get("terminals", []):
                terms[x["terminal"]] = (t["id"], t.get("name"))
    return tabs, terms


def step_tabs():
    """Both clients make a tab in a fresh space shortly after each other (gap ms). Names are unique per run
    (run id in every tag); a name counts as lost when the made terminal no longer sits in a tab of that name."""
    run = os.environ.get("F0L_RUN") or time.strftime("r%H%M%S")
    sp = lab.do("f0a", "space.new", {"name": f"tabs-{run}", "tab": f"base-{run}", "folder": WORK})
    space = sp.get("space")
    time.sleep(2.0)
    gaps = [int(g) for g in os.environ.get("F0L_GAPS", "0,0,0,0,0,50,50,200,200,500,500,1000,1000,1000,1000").split(",")]
    rounds = []
    for k, gap in enumerate(gaps):
        for i in AB:
            lab.cmd(i, "clear")
        res = {}
        tag = f"{run}-{k}-g{gap}"

        def mk(inst, name, delay):
            time.sleep(delay)
            res[inst] = {"t": lab.now_ms(), "name": name,
                         "r": lab.do(inst, "tab.new", {"name": name, "space": space, "folder": WORK})}

        th = [threading.Thread(target=mk, args=("f0a", f"a-{tag}", 0)),
              threading.Thread(target=mk, args=("f0b", f"b-{tag}", gap / 1000))]
        for t in th:
            t.start()
        for t in th:
            t.join()
        time.sleep(3.0)
        after = {i: lab.ls(i) for i in AB}
        dd = {i: lab.dump(i) for i in AB}
        toasts = {i: [{"t": e["t"], "title": e.get("title"), "level": e.get("level")} for e in dd[i]["events"]
                      if e["type"] == "toast"] for i in AB}
        idx = {i: tab_index(after[i]) for i in AB}
        made = {}
        for inst in AB:
            r = res[inst]["r"]
            now_tab, now_name = idx["f0a"][1].get(r.get("terminal"), (None, None))
            made[inst] = {"name": res[inst]["name"], "t": res[inst]["t"], "tab": r.get("tab"), "terminal": r.get("terminal"),
                          "tab_still_there": r.get("tab") in idx["f0a"][0], "now_tab": now_tab, "now_name": now_name,
                          "name_kept": now_name == res[inst]["name"]}
        space_tabs = {i: sorted(t.get("name") or "" for s2 in after[i].get("spaces", []) if s2["id"] == space
                                for t in s2.get("tabs", [])) for i in AB}
        rounds.append({"k": k, "gap_ms": gap, "real_gap_ms": round(res["f0b"]["t"] - res["f0a"]["t"], 1), "made": made,
                       "lost_names": [m["name"] for m in made.values() if not m["name_kept"]],
                       "toasts": toasts, "toast_any": any(toasts[i] for i in AB),
                       "same_tab_view": idx["f0a"][0] == idx["f0b"][0], "space_tabs": space_tabs,
                       "terminals": len(dd["f0a"]["terminals"]), "source": "herdr-app ls (both), toasts via f0ltoast"})
        print(k, gap, "lost", rounds[-1]["lost_names"], "toasts", {i: len(toasts[i]) for i in AB},
              "same", rounds[-1]["same_tab_view"])
    lab.save("tabs3.json", {"run": run, "space": space, "space_new": sp, "rounds": rounds,
                            "final_ls": {i: lab.ls(i) for i in AB}})


def relay_running():
    try:
        p = int(open(RELAY_PID).read())
        os.kill(p, 0)
        return p
    except (OSError, ValueError):
        return None


def step_relay_up(ping="20", ka="0", split="0"):
    if relay_running():
        print("relay already running", relay_running())
        return
    os.makedirs(lab.RESULTS, exist_ok=True)
    p = subprocess.Popen([sys.executable, os.path.join(lab.HERE, "relay.py"), "--port", str(WSPORT), "--tcp-port",
                          str(TCPPORT), "--ping", ping, "--ka", ka, "--split-ms", split, "--log", RELAY_LOG],
                         stdout=subprocess.DEVNULL,
                         stderr=open(os.path.join(lab.ROOT, ".dev", "f0l-relay.err"), "a"), start_new_session=True)
    open(RELAY_PID, "w").write(str(p.pid))
    time.sleep(0.5)
    print("relay pid", p.pid, subprocess.run(["ss", "-ltnp"], capture_output=True, text=True).stdout.count("4780"))


def step_relay_down():
    p = relay_running()
    if p:
        os.kill(p, signal.SIGTERM)
        time.sleep(0.5)
        print("relay stopped", p)
    try:
        os.remove(RELAY_PID)
    except OSError:
        pass


def wait_players(n=1, timeout=12):
    t0 = time.time()
    while time.time() - t0 < timeout:
        d = {i: lab.dump(i) for i in AB}
        if all(d[i]["connected"] and len(d[i]["players"]) >= n for i in AB):
            return d
        time.sleep(0.3)
    return d


def latency(transport, port, n=150, every=100, shots=True):
    for i in AB:
        lab.cmd(i, "clear")
        lab.cmd(i, f"connect:{transport}:{port}:5000")
    d = wait_players()
    joined = {i: (d[i]["connected"], list(d[i]["players"])) for i in AB}
    out = {"transport": transport, "joined": joined, "n_per_direction": n, "every_ms": every}
    for src, dst in (("f0a", "f0b"), ("f0b", "f0a")):
        lab.cmd(dst, "clear")
        lab.cmd(src, f"burst:{n}:{every}")
        time.sleep(n * every / 1000 + 2.0)
        r = lab.dump(dst)["recv"]
        out[f"{src}->{dst}"] = {
            "received": len(r),
            "recv_ms": lab.stats([x["recv"] - x["ts"] for x in r]),
            "drawn_ms": lab.stats([x["drawn"] - x["ts"] for x in r if x["drawn"]]),
            "to_relay_ms": lab.stats([x["rt"] - x["ts"] for x in r if x.get("rt")]),
            "relay_to_recv_ms": lab.stats([x["recv"] - x["rt"] for x in r if x.get("rt")]),
            "seq_in_order": [x["seq"] for x in r] == sorted(x["seq"] for x in r),
            "raw": r,
        }
        print(transport, src, "->", dst, {k: v for k, v in out[f"{src}->{dst}"].items() if k != "raw"})
    os.makedirs(os.path.join(lab.RESULTS, "shots"), exist_ok=True)
    for i in (AB if shots else ()):  # evidence: the other player's box is drawn in each window
        lab.dev(i, "shot", os.path.join(lab.RESULTS, "shots", f"{transport}-{i}.png"), check=False)
    out["players_after"] = {i: lab.dump(i)["players"] for i in AB}
    return out


def step_ws():
    lab.save("ws.json", latency("ws", WSPORT))


def step_tcp():
    out = latency("tcp", TCPPORT)
    lab.save("tcp.json", out)
    for i in AB:  # back to WebSocket for the next steps
        lab.cmd(i, f"connect:ws:{WSPORT}:5000")


def step_kill():
    """Relay killed while both are connected; restarted after 12 s; when are both back?"""
    tr = os.environ.get("F0L_T", "ws")
    port = WSPORT if tr == "ws" else TCPPORT
    for i in AB:
        lab.cmd(i, "clear")
        lab.cmd(i, "tcpretry:on")
        lab.cmd(i, f"connect:{tr}:{port}:5000")
    wait_players()
    t_kill = lab.now_ms()
    step_relay_down()
    time.sleep(2.0)
    during = {i: lab.dump(i) for i in AB}
    lab.cmd("f0a", "move:999")  # a send while offline
    time.sleep(10.0)
    t_up = lab.now_ms()
    step_relay_up()
    d = wait_players(timeout=15)
    t_back = lab.now_ms()
    lab.cmd("f0a", "move:1000")
    time.sleep(1.0)
    after = {i: lab.dump(i) for i in AB}
    res = {"transport": tr, "t_kill": t_kill, "t_up": t_up}
    for i in AB:
        ev = after[i]["events"]
        res[i] = {
            "drop_detect_ms": next((e["t"] - t_kill for e in ev if e["type"] in ("conn_error", "conn_end") and e["t"] >= t_kill), None),
            "drop_event": next((e for e in ev if e["type"] in ("conn_error", "conn_end") and e["t"] >= t_kill), None),
            "players_during": during[i]["players"], "connected_during": during[i]["connected"],
            "reconnect_after_up_ms": next((e["t"] - t_up for e in ev if e["type"] == "open" and e["t"] >= t_up), None),
            "retry_errors": [e for e in ev if e["type"] == "conn_error" and t_kill <= e["t"] <= t_up + 6000],
            "connects": after[i]["connects"], "players_after": after[i]["players"],
            "offline_sends": [e for e in ev if e["type"] in ("send_offline", "write_error")],
        }
    res["move_after_reconnect_seen_by_f0b"] = [r for r in after["f0b"]["recv"] if r["seq"] == 1000]
    res["wait_players_ms"] = t_back - t_up
    lab.save("kill.json" if tr == "ws" else f"kill-{tr}.json", res)
    print(json.dumps({i: {k: v for k, v in res[i].items() if k not in ("retry_errors",)} for i in AB}, indent=1)[:3000])


def step_load():
    """Idle cost: no connection / open connection (relay pings 20 s) / open + 'at' heartbeat every 5 s.
    Then a 90 s idle connection with relay pings off: does an idle read time out?"""
    rows = []
    for i in AB:
        lab.cmd(i, "disconnect")
    time.sleep(2)
    rows.append(lab.measure("f0a", "f0lnet, keine Verbindung"))
    for i in AB:
        lab.cmd(i, f"connect:ws:{WSPORT}:5000")
    wait_players()
    time.sleep(2)
    rows.append(lab.measure("f0a", "f0lnet, WebSocket offen, Ruhe"))
    for i in AB:
        lab.cmd(i, "hb:on")
    time.sleep(1)
    rows.append(lab.measure("f0a", "f0lnet, WebSocket offen, at alle 5 s von beiden", seconds=20))
    for i in AB:
        lab.cmd(i, "hb:off")
    lab.do("f0a", "layout.switch", {"name": "main"})
    time.sleep(2)
    rows.append(lab.measure("f0a", "Layout main (Vergleich, Mod nicht gezeigt)"))
    lab.do("f0a", "layout.switch", {"name": "f0lnet"})
    time.sleep(2)
    # idle read without any traffic: relay restarted with pings off
    step_relay_down()
    step_relay_up(ping="0")
    for i in AB:
        lab.cmd(i, "clear")
        lab.cmd(i, f"connect:ws:{WSPORT}:5000")
    wait_players()
    t0 = lab.now_ms()
    time.sleep(95)
    d = {i: lab.dump(i) for i in AB}
    idle = {i: {"connected": d[i]["connected"], "connects": d[i]["connects"],
                "errors": [e for e in d[i]["events"] if e["type"] in ("conn_error", "conn_end") and e["t"] >= t0]} for i in AB}
    lab.cmd("f0a", "move:5000")
    time.sleep(1)
    idle["move_after_idle_seen_by_f0b"] = [r for r in lab.dump("f0b")["recv"] if r["seq"] == 5000]
    step_relay_down()
    step_relay_up()
    lab.save("load.json", {"rows": rows, "idle_95s_no_ping": idle, "active": lab.dev("f0a", "pid").strip()})
    print(json.dumps(idle, indent=1)[:1500])


def agent_term():
    for t in lab.dump("f0a")["terminals"]:
        if t.get("program") == "claude" and t.get("state") == "live":
            return t["address"]
    return None


def status_of(term):
    return lab.hcj("f0a", "get", term).get("status")


def wait_status(term, word, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = status_of(term)
        if word in json.dumps(s):
            return s, round(time.time() - t0, 1)
        time.sleep(0.5)
    return status_of(term), None


def step_agent():
    """One real Claude session (haiku) in a tab made by f0a; both clients see the same agent and status?"""
    os.makedirs(WORK, exist_ok=True)
    t = agent_term()
    if not t:
        r = lab.do("f0a", "tab.new", {"name": "haiku", "folder": WORK, "argv": ["claude", "--model", "haiku", "--permission-mode", "default"]})
        print("tab.new", r)
        time.sleep(3)
        t = agent_term() or r.get("terminal")
    s, secs = wait_status(t, "idle", 60)
    time.sleep(1.0)
    d = {i: lab.dump(i) for i in AB}
    pick = lambda i: next((x for x in d[i]["terminals"] if x["address"] == t), None)
    out = {"terminal": t, "status_hc": s, "idle_after_s": secs, "f0a": pick("f0a"), "f0b": pick("f0b"),
           "same": json.dumps(pick("f0a"), sort_keys=True) == json.dumps(pick("f0b"), sort_keys=True)}
    lab.save(f"agent{os.environ.get('F0L_TAG', '')}.json", out)
    print(json.dumps(out, indent=1)[:2000])


def ask(term, k):
    lab.hc("f0a", "send", term, f"Run exactly this one bash command and nothing else: touch f0l-answer-{k}.txt")
    return wait_status(term, "blocked", 60)


def blocked_window(term, timeout=5.0):
    """ms until hc get no longer says blocked (polled every 20 ms)."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        if "blocked" not in json.dumps(status_of(term)):
            return round((time.time() - t0) * 1000)
        time.sleep(0.02)
    return None


def answer_round(term, k, first, second, gap_ms, verb="keys"):
    s, secs = ask(term, k)
    if "blocked" not in json.dumps(s):
        return {"k": k, "error": "not blocked", "status": s}
    for i in AB:
        lab.cmd(i, "clear")
    time.sleep(1.5)  # both terminals() views catch up with the prompt
    pre = {i: next((x["status"] for x in lab.dump(i)["terminals"] if x["address"] == term), None) for i in AB}
    t0 = lab.now_ms()
    lab.cmd("f0a", f"{verb}:{term}:{first}")
    win = None
    if gap_ms:
        time.sleep(gap_ms / 1000)
    lab.cmd("f0b", f"{verb}:{term}:{second}")
    win = blocked_window(term)
    time.sleep(8.0)
    screen = lab.hcj("f0a", "read", term, "--lines", "25").get("text", "")
    ev = {i: [e for e in lab.dump(i)["events"] if e["type"] in ("keys", "guard_ok")] for i in AB}
    res = {"k": k, "verb": verb, "first": first, "second": second, "gap_ms": gap_ms, "blocked_after_s": secs,
           "status_before": pre, "unblocked_after_ms_from_second": win, "events": ev,
           "status_after": status_of(term), "file_made": os.path.exists(os.path.join(WORK, f"f0l-answer-{k}.txt")),
           "screen_tail": screen[-1200:]}
    print(json.dumps({k2: v for k2, v in res.items() if k2 != "screen_tail"})[:900])
    s2, _ = wait_status(term, "idle", 40)
    if "idle" not in json.dumps(s2) and "done" not in json.dumps(s2):
        lab.hc("f0a", "keys", term, "esc")
        time.sleep(2)
    return res


def step_answer():
    term = agent_term()
    rounds = [
        answer_round(term, 1, "enter", "enter", 300),
        answer_round(term, 2, "enter", "enter", 1500),
        answer_round(term, 3, "enter", "esc", 300),
        answer_round(term, 4, "enter", "enter", 300, verb="guardkeys"),
        answer_round(term, 5, "enter", "esc", 50, verb="guardkeys"),
    ]
    lab.save("answer.json", {"terminal": term, "rounds": rounds})


def shot_stats(path, base=None):
    """Numbers instead of looking: mean brightness, and pixels that differ from a base shot."""
    out = {"file": os.path.relpath(path, lab.ROOT)}
    r = subprocess.run(["magick", path, "-format", "%[fx:mean] %w %h", "info:"], capture_output=True, text=True)
    out["mean_size"] = r.stdout.strip()
    if base:
        c = subprocess.run(["magick", "compare", "-metric", "AE", "-fuzz", "2%", base, path, "null:"],
                           capture_output=True, text=True)
        out["diff_pixels_vs_base"] = (c.stderr or c.stdout).strip().split(" ")[0]
    return out


def step_resize():
    """Same terminal in a terminal dialog in both windows (both unfocused): does the dialog open and draw, who sets
    cols/rows? Records status().overlays and a shot (numbers only) after every step."""
    term = agent_term() or shell_term()
    shots = os.path.join(lab.RESULTS, "shots")
    os.makedirs(shots, exist_ok=True)
    base = {}
    for i in AB:
        base[i] = os.path.join(shots, f"resize-base-{i}.png")
        lab.dev(i, "shot", base[i], check=False)
    seq = []

    def snap(label):
        time.sleep(1.5)
        g = lab.hcj("f0a", "get", term)
        st = {i: lab.status(i) for i in AB}
        d = {i: lab.dump(i) for i in AB}
        row = {"t": lab.now_ms(), "label": label, "hc_get": [g.get("cols"), g.get("rows")],
               "mods": {i: next(([x.get("cols"), x.get("rows")] for x in d[i]["terminals"] if x["address"] == term), None)
                        for i in AB},
               "overlays": {i: st[i].get("overlays") for i in AB}, "focused_pane": {i: st[i].get("focused_pane") for i in AB},
               "term_events": {i: [e for e in d[i]["events"] if e["type"].startswith("term")] for i in AB},
               "mod_focused": {i: d[i].get("focused") for i in AB}, "shots": {}}
        for i in AB:
            f = os.path.join(shots, f"resize-{len(seq)}-{i}.png")
            lab.dev(i, "shot", f, check=False)
            row["shots"][i] = shot_stats(f, base[i])
        seq.append(row)
        print(json.dumps({k: row[k] for k in ("label", "hc_get", "mods", "overlays")}))

    snap("vorher (kein Fenster zeigt es)")
    lab.cmd("f0a", f"term:open:{term}:0.95:0.95")
    snap("f0a öffnet groß (0.95)")
    lab.cmd("f0b", f"term:open:{term}:0.5:0.5")
    snap("f0b öffnet klein (0.5)")
    lab.hc("f0a", "keys", term, "a")  # a key from outside (no window)
    snap("Taste über hc")
    lab.cmd("f0a", f"term:open:{term}:0.95:0.95")
    snap("f0a öffnet erneut groß")
    lab.cmd("f0b", "term:close")
    snap("f0b schließt")
    lab.cmd("f0a", "term:close")
    snap("f0a schließt")
    lab.hc("f0a", "keys", term, "backspace")
    lab.save("resize.json", {"terminal": term, "focus": "kein Fenster fokussiert (Nutzer am Rechner)", "seq": seq,
                             "source": "hc get --json, terminals() beider Mods, herdr-app status, herdr-app shot"})


def tab_of(term):
    return tab_index(lab.ls("f0a"))[1].get(term, (None, None))[0]


def step_resize_main():
    """Same terminal shown as a pane of the main layout in both windows: cols/rows after every step (hc get)."""
    term = agent_term() or shell_term()
    tab = tab_of(term)
    seq = []

    def snap(label, actor=None, sent=None):
        time.sleep(1.5)
        g = lab.hcj("f0a", "get", term)
        st = {i: lab.status(i) for i in AB}
        seq.append({"t": lab.now_ms(), "label": label, "actor": actor, "sent": sent, "cols": g.get("cols"), "rows": g.get("rows"),
                    "source": "hc get --json",
                    "status": {i: {k: st[i].get(k) for k in ("layout", "tab", "zoom", "font_size", "focused_pane")} for i in AB}})
        print(seq[-1]["label"], seq[-1]["cols"], seq[-1]["rows"])

    def do(inst, c, a=None):
        return {"cmd": c, "args": a, "result": lab.do(inst, c, a)}

    snap("vorher")
    for i in AB:
        sent = [do(i, "layout.switch", {"name": "main"}), do(i, "tab.select", {"id": tab})]
        snap(f"{i}: Layout main, Tab gewählt", i, sent)
    snap("f0a: zoom.in (kein Befehl der App)", "f0a", [do("f0a", "zoom.in")])
    lab.hc("f0a", "keys", term, "a")
    snap("Taste über hc", "hc")
    snap("f0a: app.zoom_in", "f0a", [do("f0a", "app.zoom_in")])
    snap("f0b: app.zoom_in", "f0b", [do("f0b", "app.zoom_in")])
    snap("f0a: app.zoom_reset", "f0a", [do("f0a", "app.zoom_reset")])
    snap("f0b: app.zoom_reset", "f0b", [do("f0b", "app.zoom_reset")])
    snap("f0b: zurück auf f0lnet (zeigt es nicht mehr)", "f0b", [do("f0b", "layout.switch", {"name": "f0lnet"})])
    snap("f0a: zurück auf f0lnet (keiner zeigt es)", "f0a", [do("f0a", "layout.switch", {"name": "f0lnet"})])
    lab.hc("f0a", "keys", term, "backspace")
    lab.save("resize_main.json", {"terminal": term, "tab": tab, "seq": seq})


def step_local():
    """f0c with its own core: its space stays invisible to f0a/f0b. Then f0c's core adds the shared core as a
    machine through `--via 'sh -c'` (no ssh): prefixes as on a laptop."""
    start_inst("f0c")
    lab.do("f0c", "space.new", {"name": "local-only", "tab": "l1", "folder": WORK})
    time.sleep(2)
    out = {"ls": {i: lab.ls(i) for i in ("f0a", "f0b", "f0c")}}
    names = lambda l: [s.get("name") for s in l.get("spaces", [])]
    out["space_names"] = {i: names(out["ls"][i]) for i in out["ls"]}
    out["hc_terms"] = {i: [t["address"] for t in lab.hcj(i, "ls")["terminals"]] for i in ("f0a", "f0c")}
    r = subprocess.run([lab.DEV, "hc", "machine", "add", "--via", "sh -c", "--name", "burg", "--session", "castle-f0", "--json"],
                       env=lab.env("f0c"), capture_output=True, text=True, timeout=60)
    out["machine_add"] = {"code": r.returncode, "out": r.stdout[-2000:], "err": r.stderr[-2000:]}
    time.sleep(4)
    out["machine_ls"] = lab.dev("f0c", "hc", "machine", "ls", check=False)
    out["after_add"] = {"ls_f0c": lab.ls("f0c"), "hc_ls_f0c": [(t["address"], t.get("labels", {}).get("herdr.space"))
                                                             for t in lab.hcj("f0c", "ls")["terminals"]]}
    d = lab.dump("f0c")
    out["after_add"]["mod_spaces_f0c"] = d["spaces"]
    out["after_add"]["mod_terminals_f0c"] = [(t["address"], t.get("status")) for t in d["terminals"]]
    out["after_add"]["machines_f0c"] = d["machines"]
    out["shared_view_f0a"] = {"spaces": lab.dump("f0a")["spaces"]}
    rm = subprocess.run([lab.DEV, "hc", "machine", "rm", "burg"], env=lab.env("f0c"), capture_output=True, text=True, timeout=30)
    out["machine_rm"] = {"code": rm.returncode, "out": rm.stdout[-500:], "err": rm.stderr[-500:]}
    lab.save("local.json", out)
    print(json.dumps(out["space_names"]), out["machine_add"]["code"])


# ---- settle stage (2026-11-13) ------------------------------------------------------------------------------

def state_of(term):
    return (status_of(term) or {}).get("state")


def poll_states(term, seconds, every=0.2):
    t0 = time.time()
    out = []
    while time.time() - t0 < seconds:
        st = state_of(term)
        if not out or out[-1][1] != st:
            out.append([round((time.time() - t0) * 1000), st])
        time.sleep(every)
    return out


def wait_state(term, states, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        st = state_of(term)
        if st in states:
            return st, round(time.time() - t0, 2)
        time.sleep(0.2)
    return state_of(term), None


def tail(term, n=14):
    return lab.hcj("f0a", "read", term, "--lines", str(n)).get("text", "")


def settle_idle(term):
    st, _ = wait_state(term, ("idle", "done"), 40)
    if st == "blocked":
        lab.hc("f0a", "keys", term, "esc")
        wait_state(term, ("idle", "done"), 20)


def after_done_round(term, k):
    """f0a answers Enter; f0b's Enter comes only after hc get says the turn is over. Does it start a new turn?"""
    s, _ = ask(term, k)
    if "blocked" not in json.dumps(s):
        return {"k": k, "error": "not blocked", "status": s}
    time.sleep(1.0)
    lab.cmd("f0a", f"keys:{term}:enter")
    first = wait_state(term, ("idle", "done"), 60)
    time.sleep(1.0)
    before = {"state": state_of(term), "screen": tail(term), "files": sorted(os.listdir(WORK))}
    t_second = lab.now_ms()
    lab.cmd("f0b", f"keys:{term}:enter")
    states = poll_states(term, 15)
    after = {"state": state_of(term), "screen": tail(term), "files": sorted(os.listdir(WORK))}
    res = {"k": k, "first_done": first, "before_second": before, "t_second": t_second, "states_after_second": states,
           "after": after, "new_turn": any(st in ("working", "blocked") for _, st in states),
           "new_files": sorted(set(after["files"]) - set(before["files"]))}
    print(json.dumps({x: res[x] for x in ("k", "states_after_second", "new_turn", "new_files")}))
    settle_idle(term)
    return res


def race_round(term, k, gap_ms, verb="guardkeys2", first="enter", second="esc"):
    """Both answer the same prompt, f0b gap_ms after f0a (threads aim at the same start time)."""
    s, secs = ask(term, k)
    if "blocked" not in json.dumps(s):
        return {"k": k, "error": "not blocked", "status": s}
    for i in AB:
        lab.cmd(i, "clear")
    time.sleep(1.5)
    for i in AB:
        lab.cmd(i, f"seen:{term}")  # both open the dialog and see this prompt
    at = time.time() + 0.3

    def fire(inst, key, when):
        while time.time() < when:
            time.sleep(0.0005)
        lab.cmd(inst, f"{verb}:{term}:{key}")

    th = [threading.Thread(target=fire, args=("f0a", first, at)),
          threading.Thread(target=fire, args=("f0b", second, at + gap_ms / 1000))]
    for t in th:
        t.start()
    for t in th:
        t.join()
    states = poll_states(term, 8)
    ev = {i: [e for e in lab.dump(i)["events"] if e["type"] in ("keys", "guard_ok", "seen")] for i in AB}
    went = {i: [e for e in ev[i] if e["type"] == "keys" and "guard" not in e] for i in AB}
    t0s = {i: next((e.get("t0") for e in ev[i] if e["type"] in ("guard_ok", "keys") and e.get("t0")), None) for i in AB}
    res = {"k": k, "verb": verb, "first": first, "second": second, "gap_ms": gap_ms,
           "real_gap_ms": (t0s["f0b"] - t0s["f0a"]) if None not in t0s.values() else None,
           "through": {i: bool(went[i]) for i in AB}, "both_through": all(went[i] for i in AB),
           "refusals": {i: [e.get("guard") for e in ev[i] if e.get("guard")] for i in AB},
           "events": ev, "states": states, "file_made": os.path.exists(os.path.join(WORK, f"f0l-answer-{k}.txt")),
           "screen_tail": tail(term)[-900:]}
    print(json.dumps({x: res[x] for x in ("k", "gap_ms", "real_gap_ms", "through", "refusals", "file_made")}))
    settle_idle(term)
    return res


def stale_round(term, k, verb):
    """f0b saw prompt 1; f0a answers it; the agent blocks on prompt 2; then f0b's late Esc with guard `verb`."""
    lab.hc("f0a", "send", term, "Run these two bash commands one after the other, as two separate Bash tool calls, "
           f"and nothing else: first touch f0l-stale-{k}a.txt then touch f0l-stale-{k}b.txt")
    s, _ = wait_state(term, ("blocked",), 60)
    if s != "blocked":
        return {"k": k, "error": "not blocked", "state": s}
    for i in AB:
        lab.cmd(i, "clear")
    time.sleep(1.5)
    screen1 = tail(term)
    lab.cmd("f0b", f"seen:{term}")
    lab.cmd("f0a", f"keys:{term}:enter")
    states = poll_states(term, 1.5, 0.05)
    s2, secs = wait_state(term, ("blocked", "idle", "done"), 40)
    time.sleep(1.0)
    screen2 = tail(term)
    lab.cmd("f0b", f"{verb}:{term}:esc")
    time.sleep(3.0)
    ev = [e for e in lab.dump("f0b")["events"] if e["type"] in ("keys", "guard_ok", "seen")]
    res = {"k": k, "verb": verb, "state_before_late": s2, "states_after_first": states, "screen1": screen1[-700:],
           "screen2": screen2[-700:], "f0b_events": ev,
           "late_answer_went_through": any(e["type"] == "keys" and "guard" not in e for e in ev),
           "state_after": state_of(term), "files": sorted(f for f in os.listdir(WORK) if f.startswith(f"f0l-stale-{k}"))}
    print(json.dumps({x: res[x] for x in ("k", "verb", "state_before_late", "late_answer_went_through", "files")}))
    settle_idle(term)
    return res


def step_answer2():
    term = agent_term()
    settle_idle(term)
    out = {"terminal": term, "after_done": [], "race": [], "stale": []}
    for k in (11, 12):
        out["after_done"].append(after_done_round(term, k))
    for n, gap in enumerate([0, 20] * 6):
        out["race"].append(race_round(term, 20 + n, gap))
    out["stale"].append(stale_round(term, 40, "guardkeys"))
    out["stale"].append(stale_round(term, 41, "guardkeys2"))
    r = [x for x in out["race"] if "error" not in x]
    out["summary"] = {"race_rounds": len(r), "both_through": sum(x["both_through"] for x in r),
                      "f0a_through": sum(x["through"]["f0a"] for x in r),
                      "f0a_false_refusals": sum(1 for x in r if x["refusals"]["f0a"]),
                      "real_gaps_ms": [x["real_gap_ms"] for x in r]}
    print(out["summary"])
    lab.save("answer2.json", out)


def region(text):
    """Same as promptRegion() in the mod."""
    ls = [l.rstrip() for l in text.split("\n")]
    end = max((i for i, l in enumerate(ls) if "Esc to cancel" in l), default=-1)
    if end < 0:
        return text
    start = max((i for i in range(end + 1) if ls[i].startswith("\u2500")), default=0)
    return "\n".join(ls[start:end + 1])


def step_answer3():
    """(a) Which screen lines change while one prompt waits? (b) region-hash guard at 0/20 ms (6 rounds).
    (c) f0b's Enter after the turn is done AND Claude Code's suggested prompt is in the input line."""
    term = agent_term()
    settle_idle(term)
    out = {"terminal": term}
    s, _ = ask(term, 50)
    time.sleep(1.5)
    shots = []
    t0 = time.time()
    while time.time() - t0 < 4:
        shots.append(lab.hcj("f0a", "read", term, "--lines", "30").get("text", ""))
        time.sleep(0.1)
    variants = sorted(set(shots), key=shots.index)
    diff = []
    if len(variants) > 1:
        a, b = variants[0].split("\n"), variants[1].split("\n")
        diff = [[i, x, y] for i, (x, y) in enumerate(zip(a, b)) if x != y]
    out["screens"] = {"state": state_of(term), "reads": len(shots), "full_variants": len(variants),
                      "region_variants": len(set(region(x) for x in shots)), "first_diff_lines": diff[:8],
                      "region_example": region(shots[0])}
    print(json.dumps({k: v for k, v in out["screens"].items() if k != "region_example"})[:900])
    lab.cmd("f0a", f"keys:{term}:enter")
    settle_idle(term)
    for i in AB:
        lab.cmd(i, "hashmode:region")
    out["race_region"] = [race_round(term, 51 + n, gap) for n, gap in enumerate([0, 20] * 3)]
    for i in AB:
        lab.cmd(i, "hashmode:full")
    s, _ = ask(term, 60)
    lab.cmd("f0a", f"keys:{term}:enter")
    first = wait_state(term, ("idle", "done"), 60)
    t1 = time.time()
    sugg = None
    while time.time() - t1 < 20:
        last = [l for l in tail(term, 8).split("\n") if l.startswith("\u276f")]
        if last and last[-1].strip() not in ("\u276f", ""):
            sugg = last[-1]
            break
        time.sleep(0.3)
    before = {"state": state_of(term), "suggestion": sugg, "after_done_s": round(time.time() - t1, 1),
              "files": sorted(os.listdir(WORK))}
    lab.cmd("f0b", f"keys:{term}:enter")
    states = poll_states(term, 15)
    after = {"state": state_of(term), "screen": tail(term, 20), "files": sorted(os.listdir(WORK))}
    out["late_enter"] = {"first_done": first, "before": before, "states_after_second": states, "after": after,
                         "new_turn": any(st in ("working", "blocked") for _, st in states)}
    print(json.dumps({k: out["late_enter"][k] for k in ("before", "states_after_second", "new_turn")})[:900])
    settle_idle(term)
    r = [x for x in out["race_region"] if "error" not in x]
    out["summary"] = {"race_rounds": len(r), "both_through": sum(x["both_through"] for x in r),
                      "f0a_through": sum(x["through"]["f0a"] for x in r),
                      "f0a_false_refusals": sum(1 for x in r if x["refusals"]["f0a"]),
                      "real_gaps_ms": [x["real_gap_ms"] for x in r]}
    print(out["summary"])
    lab.save("answer3.json", out)


def running(inst):
    try:
        lab.pid(inst)
        return True
    except Exception:
        return False


def step_labels_machine(n=15):
    """castle.char set from f0a's mod; seen in f0a, f0b (same core) and f0c (own core, shared core as machine burg)."""
    if not running("f0c"):
        start_inst("f0c")
    r = subprocess.run([lab.DEV, "hc", "machine", "add", "--via", "sh -c", "--name", "burg", "--session", "castle-f0", "--json"],
                       env=lab.env("f0c"), capture_output=True, text=True, timeout=60)
    time.sleep(4)
    term = shell_term()
    insts = ("f0a", "f0b", "f0c")
    for i in insts:
        lab.cmd(i, "clear")
        lab.cmd(i, "watch:on")
    time.sleep(1.0)
    t0 = lab.now_ms()
    for k in range(n):
        lab.cmd("f0a", f"label:{term}:m{k}")
        time.sleep(1.3)
    time.sleep(1.5)
    d = {i: lab.dump(i) for i in insts}
    for i in insts:
        lab.cmd(i, "watch:off")
    sets = {e["value"]: e for e in d["f0a"]["labelLog"] if e["kind"] == "set"}
    res = {"t0": t0, "t_end": lab.now_ms(), "n": n, "terminal": term, "machine_add": {"code": r.returncode, "err": r.stderr[-500:]},
           "source": "f0lnet: hc label aus f0a; terminals() je Mod alle 50 ms abgefragt", "lag_ms": {}, "missing": {}}
    for i in insts:
        addr = f"burg/{term}" if i == "f0c" else term
        seen = {e["value"]: e["t"] for e in d[i]["labelLog"] if e["kind"] == "seen" and e["term"] == addr}
        res["lag_ms"][i] = {"term": addr, **lab.stats([seen[v] - s2["t"] for v, s2 in sets.items() if v in seen])}
        res["missing"][i] = [v for v in sets if v not in seen]
    res["raw"] = {i: d[i]["labelLog"] for i in insts}
    rm = subprocess.run([lab.DEV, "hc", "machine", "rm", "burg"], env=lab.env("f0c"), capture_output=True, text=True, timeout=30)
    res["machine_rm"] = rm.returncode
    lab.save("labels_machine.json", res)
    print(res["lag_ms"], res["missing"])
    print(lab.dev("f0c", "stop-core", check=False).strip())


def step_apiprobe():
    if not relay_running():
        step_relay_up()
    out = {}
    for tr, port in (("tcp", TCPPORT), ("ws", WSPORT)):
        lab.cmd("f0a", "clear")
        lab.cmd("f0a", f"apiprobe:{tr}:{port}")
        t0 = time.time()
        while time.time() - t0 < 45:  # all waits inside the probe are bounded (settle timeouts, about 16 s)
            time.sleep(2)
            d = lab.dump("f0a")
            out[tr] = (d.get("apiprobe") or {}).get(tr)
            if out[tr]:
                break
        out[f"{tr}_events"] = [e for e in d["events"] if e["type"] in ("error", "apiprobe", "unknown")]
        print(tr, json.dumps(out[tr])[:1500])
    lab.save("apiprobe.json", out)


def restart_relay(**kw):
    step_relay_down()
    step_relay_up(**kw)


def step_utf8():
    """Relay writes raw UTF-8 and splits each line inside its first multibyte character (40 ms apart).
    f0b is called "Jürg"; f0a decodes once per chunk (old) and once per complete line (new)."""
    restart_relay(ping="0", split="40")
    out = {"relay": "--split-ms 40 (rohes UTF-8)"}
    lab.cmd("f0b", "name:J%C3%BCrg")
    for mode in ("chunk", "line"):
        for i in AB:
            lab.cmd(i, "disconnect")
        time.sleep(0.5)
        lab.cmd("f0a", f"decode:{mode}")
        lab.cmd("f0a", "chunklog:on")
        lab.cmd("f0a", "clear")
        lab.cmd("f0a", f"connect:tcp:{TCPPORT}:5000")
        time.sleep(1.0)
        lab.cmd("f0b", f"connect:tcp:{TCPPORT}:5000")
        d = wait_players()
        time.sleep(1.0)
        d = lab.dump("f0a")
        out[mode] = {"names_seen_by_f0a": [p.get("name") for p in d["players"].values()],
                     "chunks": [e for e in d["events"] if e["type"] == "chunk"],
                     "joins": [e for e in d["events"] if e["type"] in ("join", "bad_text")]}
        print(mode, out[mode]["names_seen_by_f0a"])
    lab.cmd("f0a", "chunklog:off")
    lab.cmd("f0a", "decode:line")
    lab.cmd("f0b", "name:f0b")
    for i in AB:
        lab.cmd(i, "disconnect")
    out["ok"] = out["line"]["names_seen_by_f0a"] == ["Jürg"]
    lab.save("utf8.json", out)
    restart_relay()


def idle_phase(ka, seconds=70):
    restart_relay(ping="0", ka=str(ka))
    for i in AB:
        lab.cmd(i, "clear")
        lab.cmd(i, "tcpretry:on")
        lab.cmd(i, "dead:0")
        lab.cmd(i, f"connect:tcp:{TCPPORT}:5000")
    wait_players()
    time.sleep(0.5)
    t0 = lab.now_ms()
    time.sleep(seconds)
    t_end = lab.now_ms()
    d = {i: lab.dump(i) for i in AB}
    res = {"relay_ka_s": ka, "t0": t0, "t_end": t_end, "idle_s": round((t_end - t0) / 1000, 1)}
    for i in AB:
        ev = d[i]["events"]
        res[i] = {"connected": d[i]["connected"], "connects": d[i]["connects"], "ka_received": d[i]["kaCount"],
                  "tcp_timeout_at_s": [round((e["t"] - t0) / 1000, 1) for e in ev if e["type"] == "tcp_timeout"],
                  "errors": [e for e in ev if e["type"] in ("conn_error", "conn_end", "tcp_eof")]}
    lab.cmd("f0a", f"move:{7000 + int(ka)}")
    time.sleep(1.0)
    res["move_after_idle_seen_by_f0b"] = [r["recv"] - t0 for r in lab.dump("f0b")["recv"] if r["seq"] == 7000 + int(ka)]
    print(json.dumps({k: v for k, v in res.items()}, default=str)[:900])
    return res


def step_tcp_idle():
    """TCP (net) idle: without relay traffic read() throws os error 11 about every 30 s; with ka every 15 s never?"""
    out = {"source": "f0lnet events (tcp_timeout = read() threw os error 11; Leseschleife liest weiter)",
           "no_ka": idle_phase(0), "ka_15s": idle_phase(15)}
    lab.save("tcp_idle.json", out)
    restart_relay()


def step_freeze():
    """Relay frozen with SIGSTOP (no FIN, kernel keeps the sockets): when does each client notice (ka 15 s, watchdog
    45 s)? Then SIGCONT: stale peers vs. new connections with the same cid."""
    restart_relay(ping="0", ka="15")
    for i in AB:
        lab.cmd(i, "clear")
        lab.cmd(i, "tcpretry:on")
        lab.cmd(i, "dead:45000")
        lab.cmd(i, f"connect:tcp:{TCPPORT}:5000")
    wait_players()
    time.sleep(random.uniform(3, 15))  # stop at a random point of the ka cycle
    p = relay_running()
    t_stop = lab.now_ms()
    os.kill(p, signal.SIGSTOP)
    time.sleep(62)
    during = {i: lab.dump(i) for i in AB}
    t_cont = lab.now_ms()
    os.kill(p, signal.SIGCONT)
    wait_players(timeout=20)
    time.sleep(2.0)
    lab.cmd("f0a", "move:8001")
    time.sleep(1.0)
    after = {i: lab.dump(i) for i in AB}
    res = {"t_stop": t_stop, "t_cont": t_cont, "relay_ka_s": 15, "client_dead_ms": 45000}
    for i in AB:
        ev = after[i]["events"]
        res[i] = {
            "dead_events_ms_after_stop": [[e["t"] - t_stop, e.get("quiet")] for e in ev if e["type"] == "dead"],
            "tcp_timeouts_ms_after_stop": [e["t"] - t_stop for e in ev if e["type"] == "tcp_timeout" and e["t"] >= t_stop],
            "old_reads": [e for e in ev if e["type"] in ("read_after_replace", "old_loop_end")],
            "opens_ms_after_stop": [[e["t"] - t_stop, e.get("n")] for e in ev if e["type"] == "open" and e["t"] >= t_stop],
            "errors": [e for e in ev if e["type"] in ("conn_error", "conn_end", "tcp_eof", "close_error") and e["t"] >= t_stop],
            "connected_during": during[i]["connected"], "players_during": list(during[i]["players"]),
            "players_after": list(after[i]["players"]), "connects": after[i]["connects"],
        }
    res["move_after_seen_by_f0b"] = [r["recv"] - t_cont for r in after["f0b"]["recv"] if r["seq"] == 8001]
    rel = []
    with open(RELAY_LOG) as f:
        for line in f:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e["t"] >= t_stop - 20000 and e["ev"] != "pong":
                rel.append(e)
    res["relay_events"] = rel
    res["last_ka_before_stop_ms"] = max((t_stop - e["t"] for e in rel if e["ev"] == "ka" and e["t"] < t_stop), default=None)
    lab.save("freeze.json", res)
    print(json.dumps({i: {k: v for k, v in res[i].items() if k not in ("errors", "old_reads")} for i in AB}, indent=1)[:2500])
    restart_relay()


HYPR = None


def hypr_env():
    global HYPR
    if HYPR is None:
        e = dict(os.environ)
        if not e.get("HYPRLAND_INSTANCE_SIGNATURE"):
            d = f"/run/user/{os.getuid()}/hypr"
            for sig in sorted(os.listdir(d), key=lambda x: -os.path.getmtime(os.path.join(d, x))):
                if subprocess.run(["hyprctl", "version"], env=dict(e, HYPRLAND_INSTANCE_SIGNATURE=sig),
                                  capture_output=True).returncode == 0:
                    e["HYPRLAND_INSTANCE_SIGNATURE"] = sig
                    break
        HYPR = e
    return HYPR


def win_ws(inst):
    cl = json.loads(subprocess.run(["hyprctl", "-j", "clients"], env=hypr_env(), capture_output=True, text=True).stdout)
    p = lab.pid(inst)
    return next((c["workspace"]["id"] for c in cl if c.get("pid") == p), None)


def shown_ws():
    mons = json.loads(subprocess.run(["hyprctl", "-j", "monitors"], env=hypr_env(), capture_output=True, text=True).stdout)
    return [m["activeWorkspace"]["id"] for m in mons]


def win_move(inst, ws):
    """Move the instance window to workspace ws without following it (no focus change)."""
    p = lab.pid(inst)
    subprocess.run(["hyprctl", "dispatch", f'hl.dsp.window.move({{ workspace = "{ws}", follow = false, window = "pid:{p}" }})'],
                   env=hypr_env(), capture_output=True)
    time.sleep(1.0)
    return {"ws": win_ws(inst), "shown": shown_ws()}


HIDDEN_WS = 19


def step_latency_hidden():
    """TCP latency with f0a's window hidden (workspace 19, not shown on any monitor), f0b visible."""
    if not relay_running():
        step_relay_up()
    placed = win_move("f0a", HIDDEN_WS)
    assert placed["ws"] not in placed["shown"], placed
    r0 = lab.dump("f0a")["renders"]
    out = latency("tcp", TCPPORT, n=100, every=100, shots=False)
    out["f0a_window"] = placed
    out["f0a_renders_during"] = lab.dump("f0a")["renders"] - r0
    out["f0a_window_back"] = win_move("f0a", lab.WS)
    lab.save("latency_hidden.json", out)


class FakePlayer(threading.Thread):
    """A relay player without app: hello, then "at" every 5 s; reads and drops everything."""

    def __init__(self, n):
        super().__init__(daemon=True)
        self.n, self.stop = n, threading.Event()

    def run(self):
        s = socket.create_connection(("127.0.0.1", TCPPORT), timeout=1)
        s.sendall((json.dumps({"t": "hello", "name": f"fake{self.n}", "char": "x", "v": 1, "cid": f"fake{self.n}"}) + "\n").encode())
        nxt = time.time() + random.uniform(0, 5)
        while not self.stop.is_set():
            try:
                s.recv(65536)
            except socket.timeout:
                pass
            if time.time() >= nxt:
                s.sendall((json.dumps({"t": "at", "project": "shared:sp1", "map": "f0l", "pos": [30 * self.n, 40], "dir": "down"}) + "\n").encode())
                nxt += 5
        s.close()


def step_load2():
    """Idle cost with HERDR_APP_BENCH, f0a visible and hidden, 3 samples x 20 s per case, interleaved. Traffic as in
    the Festlegungen: relay ka every 15 s, "at" every 5 s from 3 other players and from f0a itself."""
    restart_relay(ping="0", ka="15")
    lab.cmd("f0b", "disconnect")
    fakes = [FakePlayer(n) for n in (1, 2, 3)]
    for f in fakes:
        f.start()

    def none():
        lab.cmd("f0a", "hb:off")
        lab.cmd("f0a", "disconnect")

    def tcp():
        lab.cmd("f0a", f"connect:tcp:{TCPPORT}:5000")
        lab.cmd("f0a", "hb:on")

    def ws():
        lab.cmd("f0a", f"connect:ws:{WSPORT}:5000")
        lab.cmd("f0a", "hb:on")

    cases = [("keine Verbindung", none), ("TCP offen, ka 15 s, at alle 5 s von 3 anderen und selbst", tcp),
             ("WebSocket offen, ka 15 s, at alle 5 s von 3 anderen und selbst", ws)]
    rows, placed = [], {}
    for vis, ws_id in (("sichtbar", lab.WS), ("verborgen", HIDDEN_WS)):
        placed[vis] = win_move("f0a", ws_id)
        if vis == "verborgen":
            assert placed[vis]["ws"] not in placed[vis]["shown"], placed[vis]
            none()
            time.sleep(30)  # N1: hidden and 30 s quiet
        for k in range(3):
            for name, setup in cases:
                setup()
                time.sleep(3)
                d0 = lab.dump("f0a")
                row = lab.measure("f0a", f"{vis}: {name}", seconds=20)
                d1 = lab.dump("f0a")
                row.update({"sample": k + 1, "vis": vis, "case": name, "connected": d1["connected"],
                            "renders": d1["renders"] - d0["renders"] - 1, "notifies": d1["notifies"] - d0["notifies"],
                            "ka": d1["kaCount"] - d0["kaCount"]})
                rows.append(row)
    none()
    placed["zurück"] = win_move("f0a", lab.WS)
    for f in fakes:
        f.stop.set()
    summary = []
    for vis in ("sichtbar", "verborgen"):
        for name, _ in cases:
            rs = [r for r in rows if r["vis"] == vis and r["case"] == name]
            cpu = [r["cpu_percent"] for r in rs]
            dr = [r["draws_per_s"] for r in rs]
            summary.append({"vis": vis, "case": name, "n": len(rs), "cpu": cpu, "cpu_mean": round(sum(cpu) / len(cpu), 2),
                            "cpu_min": min(cpu), "cpu_max": max(cpu), "draws_per_s": dr, "renders": [r["renders"] for r in rs]})
    lab.save("load2.json", {"tick_percent": round(100 / lab.HZ / 20, 2), "placed": placed, "summary": summary, "rows": rows})
    for x in summary:
        print(x["vis"], x["case"][:20], x["cpu"], x["draws_per_s"])
    restart_relay()


def step_stop():
    for i in AB:
        try:
            lab.cmd(i, "disconnect")
        except Exception:
            pass
    step_relay_down()
    for i in ("f0c", "f0b", "f0a"):
        print(lab.dev(i, "stop-core", check=False).strip())


STEPS = {n[5:].replace("_", "-"): f for n, f in globals().items() if n.startswith("step_")}

if __name__ == "__main__":
    for s in sys.argv[1:]:
        print("==", s)
        STEPS[s]()
