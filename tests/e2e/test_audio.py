"""E4 (#89): sounds and music (Spec 04 §17, Spec 02 §8, §11; plan/facts/S2.md Nr. 15, 16 and "Musik").

The app runs muted (tools/dev.sh: HERDR_APP_NO_SOUND): sounds go to playSound, which stays silent, and the music
player runs with --ao=null. Every check reads the dump (audio: last sounds and music state, systems.audio) and the
process list (pgrep for our socket path), never the speakers. Music uses a 5-s tune that tools/clankshirelib/mksfx.py
writes into the instance folder (.dev/<inst>/e4-tune.mp3); no theme has music. Every test that starts mpv ends it in a
finally block and checks that no player is left."""
import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'clankshirelib'))
import mksfx  # noqa: E402

LAGER = 'lager'
LAGER_WORLD = {'format': 1, 'projects': {'local:sp1': {'map': LAGER}, 'local:sp2': {'map': LAGER}}}
CLIENT = {'format': 1, 'sit_after_s': 0, 'free_drift_after_s': 0, 'sounds_volume': 100}


def _load(name):
    spec = importlib.util.spec_from_file_location('e4_' + name, os.path.join(ROOT, 'tests', 'e2e', name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---- helpers ------------------------------------------------------------------------------------------------
def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')
    assert d['systems']['audio']['errors'] == 0, d['systems']['audio']


def tap(e, key):
    e.clankshire('key:down:' + key)
    e.clankshire('key:up:' + key)


def au(d):
    a = d.get('audio')
    assert a and 'music' in a, 'no audio in the dump: %r' % sorted(d)
    return a


def sock(e):
    return os.path.join(e.home, 'data', 'clankshire', 'music.sock')


def pidfile(e):
    return os.path.join(e.home, 'data', 'clankshire', 'music.pid')


def players(e):
    """Processes whose command line holds our socket path: the guard shell and its mpv."""
    r = subprocess.run(['pgrep', '-af', sock(e)], capture_output=True, text=True)
    out = []
    for line in r.stdout.splitlines():
        pid, _, cmd = line.partition(' ')
        if int(pid) != os.getpid():
            out.append((int(pid), cmd))
    return out


def mpvs(e):
    return [p for p in players(e) if p[1].startswith('mpv ')]


def kill_players(e):
    """Ends every guard and mpv of this instance's socket (only ours: the path is the instance's own)."""
    for pid, _ in players(e):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    deadline = time.time() + 3
    while players(e) and time.time() < deadline:
        time.sleep(0.1)


def no_player(e, timeout=3.0, what='no music player'):
    e.wait(lambda: not players(e), timeout, interval=0.1, what=what)


def tune(e):
    p = os.path.join(e.dev_dir, 'e4-tune.mp3')
    if not os.path.isfile(p):
        mksfx.make_tune(5, p)
    return p


def last(d, key, why=None):
    return [x for x in au(d)['last'] if x['key'] == key and (why is None or (x['why'] or '').startswith(why))]


def quiet(e):
    """Waits until no sound counts as playing (at most four at once: a fast series of events would hit the limit)."""
    e.wait(lambda: au(e.dump())['playing'] == 0, 3, interval=0.1, what='no sound playing')


def heard(e, key, why=None, timeout=3.0, what=None):
    """Waits for a played entry of `key` in the dump."""
    return e.wait(lambda: (lambda d: d if any(x['played'] for x in last(d, key, why)) else None)(e.dump()), timeout,
                  interval=0.05, what=what or 'sound %s' % key)


def music(e, cond, what, timeout=4.0):
    return e.wait(lambda: (lambda d: d if cond(au(d)['music']) else None)(e.dump()), timeout, interval=0.1, what=what)


def probe(e, cond, what, timeout=4.0):
    def get():
        e.clankshire('debug:music:probe')
        time.sleep(0.15)
        p = au(e.dump())['music']['probe']
        return p if p and cond(p) else None
    return e.wait(get, timeout, interval=0.1, what=what)


def start_music(e, path):
    e.clankshire('debug:music:file:' + urllib.parse.quote(path, safe=''))
    d = music(e, lambda m: m['state'] == 'playing' and m['pid'], 'music playing')
    e.wait(lambda: len(mpvs(e)) == 1, 3, interval=0.1, what='one mpv with our socket')
    return d


# ---- tests ----------------------------------------------------------------------------------------------------
def test_audio_sounds_follow_events(e):
    """Theme lager has every key of Spec 04 §17 (buero inherits them). Events give their keys in the dump: a notice
    (notify.permission), a panel (ui.open, ui.move, ui.confirm, ui.close), a door (door), a send-off (dispatch),
    a travel (travel), debug:sfx (levelup); all through playSound, muted."""
    th = e.manifest_raw()['themes']
    want = set(mksfx.KEYS)
    assert set(th[LAGER]['sounds']) == want, sorted(th[LAGER]['sounds'])
    assert set(th['buero']['sounds']) == want, 'buero does not inherit the sounds: %r' % sorted(th['buero']['sounds'])
    e.write_state('world.json', LAGER_WORLD)
    d, _ = e.fresh(LAGER, client=CLIENT)
    a = au(d)
    assert a['muted'] is True, 'the app is not muted in the test (HERDR_APP_NO_SOUND): %r' % a['muted']
    assert a['music']['state'] == 'off' and not players(e), (a['music'], players(e))
    e.clankshire('debug:tp:40,20')
    # a notice: blocked.json at 20 s (systems/notices.js calls ctx.sfx with the kind's key)
    e.clankshire('debug:fake:blocked:paused')
    e.wait(lambda: (lambda d: d if (d['systems']['agents'].get('fake') or {}).get('name') == 'blocked'
                    and len(d['agents']) == 4 else None)(e.dump()), 6, interval=0.1, what='scenario blocked')
    e.clankshire('debug:step:20000')
    d = heard(e, 'notify.permission', what='notify.permission for the confirmation')
    x = last(d, 'notify.permission')[-1]
    assert x['via'] == 'playSound' and x['vol'] == 100, x
    # a panel: open, move, confirm, close
    quiet(e)
    e.clankshire('debug:open:settings')
    heard(e, 'ui.open', 'ui.open:settings')
    quiet(e)
    tap(e, 'down')
    heard(e, 'ui.move', 'key:settings')
    quiet(e)
    tap(e, 'enter')
    d = heard(e, 'ui.confirm', 'key:settings')
    assert d['panel'] and d['panel']['id'] == 'settings', d['panel']
    quiet(e)
    e.clankshire('debug:close')
    heard(e, 'ui.close', 'ui.close:settings')
    # a door: into an interior and back
    inner = next(k for k in e.manifest(LAGER)['maps'] if k.startswith(LAGER + '/'))
    sx, sy = next(iter(e.manifest(LAGER)['maps'][inner]['spawns'].values()))[:2]
    n0 = len(last(e.dump(), 'door'))
    quiet(e)
    e.clankshire('debug:tp:%d,%d,%s' % (sx, sy, inner))
    d = e.wait(lambda: (lambda d: d if len(last(d, 'door')) > n0 else None)(e.dump()), 3, what='door')
    assert last(d, 'door')[-1]['played'] and last(d, 'door')[-1]['why'] == 'map:' + inner, last(d, 'door')
    e.clankshire('debug:tp:40,20,' + LAGER)
    # a send-off (C1): dispatch.via start
    e.clankshire('debug:fake:dispatch:paused')
    e.wait(lambda: (lambda d: d if (d['systems']['agents'].get('fake') or {}).get('name') == 'dispatch'
                    and not d['systems']['agents']['pending_build'] and d['systems']['agents']['figures'] else None)(e.dump()),
           6, interval=0.1, what='scenario dispatch')
    e.clankshire('debug:open:dispatch:till')
    e.clankshire('debug:dispatch:set:' + urllib.parse.quote(json.dumps({'task': 'Zähle die Zelte.'}), safe=''))
    quiet(e)
    e.clankshire('debug:dispatch:go')
    heard(e, 'dispatch', 'send:')
    # a travel (C2): travel.js plays "travel" at its start
    quiet(e)
    e.clankshire('debug:projects:travel:local:sp2')
    heard(e, 'travel', timeout=4)
    e.wait(lambda: (lambda d: d if d['systems']['projects']['travel']['phase'] is None else None)(e.dump()), 4,
           what='travel over')
    quiet(e)
    e.clankshire('debug:sfx:levelup')
    d = heard(e, 'levelup', 'debug')
    s = d['systems']['audio']
    assert s['counts'].get('ui.open', 0) >= 1 and s['keys'] >= 2, s
    no_errors(e, d)


def test_audio_limits_and_switches(e):
    """Ten different keys at once: at most four sound; one key ten times: one; the own switch off, volume 0, the
    app's switch off (settings.json sounds.enabled): nothing plays, the reason is in the dump; step only when on."""
    d, _ = e.fresh(LAGER, client=CLIENT)
    keys = list(mksfx.KEYS[:10])
    n0 = len(au(d)['last'])
    e.clankshire('debug:sfx:' + ','.join(keys))
    d = e.dump()
    got = au(d)['last'][-10:]
    assert [x['key'] for x in got] == keys, got
    played = [x for x in got if x['played']]
    assert 1 <= len(played) <= 4 and all(x['skip'] == 'busy' for x in got if not x['played']), got
    assert au(d)['playing'] <= 4, au(d)
    time.sleep(1.7)                                  # HOLD_MS: the four are over
    e.clankshire('debug:sfx:' + ','.join(['ui.open'] * 10))
    got = au(e.dump())['last'][-10:]
    assert sum(1 for x in got if x['played']) == 1 and all(x['skip'] == 'again' for x in got[1:]), got
    time.sleep(0.2)
    e.clankshire('debug:set:sounds_on:false')
    e.clankshire('debug:sfx:ui.close')
    assert au(e.dump())['last'][-1]['skip'] == 'off'
    e.clankshire('debug:set:sounds_on:true')
    e.clankshire('debug:set:sounds_volume:0')
    e.clankshire('debug:sfx:ui.close')
    assert au(e.dump())['last'][-1]['skip'] == 'volume0'
    e.clankshire('debug:set:sounds_volume:100')
    e.clankshire('debug:sfx:step')
    assert au(e.dump())['last'][-1]['skip'] == 'step_off'
    e.clankshire('debug:set:sound_steps:true')
    e.clankshire('debug:sfx:step')
    assert au(e.dump())['last'][-1]['played'] is True
    # the app's switch (settings.json of the instance, read live by settings())
    path = os.path.join(e.home, 'settings.json')
    old = open(path).read() if os.path.isfile(path) else None
    try:
        cfg = json.loads(old) if old else {}
        cfg['sounds'] = dict(cfg.get('sounds') or {}, enabled=False)
        with open(path, 'w') as f:
            json.dump(cfg, f)

        def app_off():
            time.sleep(0.2)
            e.clankshire('debug:sfx:door')
            return au(e.dump())['last'][-1]['skip'] == 'app_off'
        e.wait(app_off, 4, interval=0.1, what='the app switch off holds every sound')
    finally:
        if old is None:
            os.remove(path)
        else:
            with open(path, 'w') as f:
                f.write(old)
    d = e.dump()
    assert len(au(d)['last']) > n0 - 1
    no_errors(e, d)


def test_audio_music_start_volume_pause_stop(e):
    """Music with the 5-s tune: start (guard shell + one mpv with our socket, pid file), volume over the socket,
    pause while a terminal is open over the map and on again after it, stop on close() (layout switch): no player
    left. Theme lists empty: music on alone starts nothing."""
    TT = _load('test_terminal')
    path = tune(e)
    kill_players(e)
    try:
        TT.close_overlays(e)
        TT.ensure_space(e)
        e.write_state('world.json', TT.LAGER_WORLD)
        d, _ = e.fresh(LAGER, client=dict(CLIENT, music_on=True, music_volume=50))
        time.sleep(0.8)
        d = e.dump()
        assert au(d)['music']['state'] == 'off' and not players(e), ('empty theme lists play nothing', au(d)['music'])
        d = start_music(e, path)
        m = au(d)['music']
        assert m['files'] == [path] and m['volume'] == 20, m            # 50 % x theme volume 0.4
        assert open(pidfile(e)).read().strip() == str(m['pid']), 'pid file'
        assert any(pid == m['pid'] for pid, _ in players(e)), (m['pid'], players(e))
        p = probe(e, lambda p: p['volume'] is not None, 'mpv answers')
        assert round(p['volume']) == 20 and p['pause'] is False and p['path'] == path, p
        # volume
        e.clankshire('debug:set:music_volume:80')
        music(e, lambda m: m['volume'] == 32, 'volume 32')
        probe(e, lambda p: round(p['volume']) == 32, 'mpv volume 32')
        # pause over an open terminal (the agent's real shell, T from the world)
        addr = TT.real_shell(e)
        sc = TT.scenario_with(e, addr)
        e.clankshire('debug:fake:%s:paused' % sc)
        e.wait(lambda: (lambda d: d if any(f['agent'] == addr for f in d['figures']) else None)(e.dump()), 6,
               interval=0.1, what='scenario with the shell')
        e.clankshire('debug:tp:40,20')
        tap(e, 't')
        e.wait(lambda: (lambda d: d if d['mode'] == 'terminal' else None)(e.dump()), 3, what='terminal open')
        music(e, lambda m: m['paused'] and m['state'] == 'paused', 'music paused over the terminal')
        probe(e, lambda p: p['pause'] is True, 'mpv paused')
        e.clankshire('close-terminal')
        e.wait(lambda: (lambda d: d if d['mode'] != 'terminal' else None)(e.dump()), 3, what='terminal closed')
        music(e, lambda m: not m['paused'] and m['state'] == 'playing', 'music on again')
        probe(e, lambda p: p['pause'] is False, 'mpv playing')
        # the switch: no pause over a terminal
        e.clankshire('debug:set:music_terminal_pause:false')
        tap(e, 't')
        e.wait(lambda: (lambda d: d if d['mode'] == 'terminal' else None)(e.dump()), 3, what='terminal open again')
        time.sleep(1.2)
        assert au(e.dump())['music']['paused'] is False
        e.clankshire('close-terminal')
        TT.close_overlays(e)
        assert len(mpvs(e)) == 1, players(e)
        # close(): the layout switch ends the world and its music
        e.do('layout.switch', {'name': 'main'})
        e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main')
        no_player(e, 2.0, 'no player after close()')
        assert not os.path.exists(pidfile(e)), 'pid file left after close()'
    finally:
        left = players(e)
        kill_players(e)
        e.clankshire('debug:fake:off') if e.status().get('layout') == 'clankshire' else None
    assert not left, 'players left: %r' % left
    assert not players(e)


def test_audio_music_hard_kill_and_hot_reload(e):
    """kill -9 of the app: the guard ends mpv within about a second; after a restart the world starts no player and
    clears the pid file. A hot reload (a write to a file of the mod, no close()): the new copy ends the old guard
    (its pid in killed_old) and no second track runs."""
    path = tune(e)
    kill_players(e)
    try:
        d, _ = e.fresh(LAGER, client=dict(CLIENT, music_on=True))
        start_music(e, path)
        pid = e.pid()
        assert pid, 'no app pid'
        os.kill(int(pid), signal.SIGKILL)
        t0 = time.time()
        no_player(e, 3.0, 'no player after kill -9 of the app')
        print('      kill -9: Abspieler nach %.2f s weg' % (time.time() - t0))
        e.start()
        d, _ = e.fresh(LAGER, client=dict(CLIENT, music_on=True))
        e.wait(lambda: not os.path.exists(pidfile(e)), 3, interval=0.1, what='old pid file cleared at init')
        assert not players(e) and au(e.dump())['music']['state'] == 'off'
        # hot reload
        d = start_music(e, path)
        old = au(d)['music']['pid']
        main = os.path.join(e.home, 'mods', 'clankshire', 'main.js')
        with open(main, 'rb') as f:
            src = f.read()
        with open(main, 'wb') as f:
            f.write(src)
        d = e.wait(lambda: (lambda d: d if d and any(k['pid'] == old and k['why'] == 'init'
                                                     for k in au(d)['music']['killed_old']) else None)(e.try_dump(0.5)),
                   8, interval=0.2, what='the new copy ends the old guard')
        no_player(e, 3.0, 'no player after the hot reload')
        start_music(e, path)
        assert len(mpvs(e)) == 1, players(e)
        e.clankshire('debug:music:theme')
        music(e, lambda m: m['state'] == 'off', 'music off with the theme lists (empty)')
        no_player(e, 3.0, 'no player after an empty list')
        no_errors(e, e.dump())
    finally:
        left = players(e)
        kill_players(e)
    assert not left, 'players left: %r' % left
    assert not players(e)
