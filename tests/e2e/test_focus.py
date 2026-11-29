"""A4 acceptance: the map keeps and gets back the keyboard (Spec 02 §10, plan/facts/S2.md "Festlegungen").

Palette, settings, help, the test overlay (no bar: only the "lost" path brings the keyboard back), real keys and the
other window need the test window to be active (Spec 02 §12): the test window is focused first (hl.dsp.focus on its
pid) and checked like lab.guard() before every real key; otherwise the test is skipped. The app restart is the last
test of this file.
"""
import json
import os
import subprocess
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEV = os.path.join(ROOT, 'tools', 'dev.sh')
HOLD_MS = 800          # real key held this long; the other window becomes active after 400 ms


# ---- helpers -------------------------------------------------------------------------------------
def anchor(tile, t):
    return [t[0] * tile + tile // 2, t[1] * tile + tile - 1]


def on_anchor(e, d):
    p = d['player']
    T = e.manifest()['maps'][p['map']]['tile']
    return [round(v, 3) for v in p['pos']] == anchor(T, p['tile'])


def resting(e, timeout=6.0):
    return e.wait(lambda: (lambda d: d if not d['player']['moving'] and not d['input']['held'] else None)(e.dump()),
                  timeout, interval=0.05, what='player at rest')


def active_window(e):
    """The test window must be active for real keys: focus it (hl.dsp.focus on the pid) and check, else skip."""
    if not e.window_active():
        e.focus_window()
    e.guard()


def world(e, tile=(10, 4)):
    """A fresh world on testfeld; the map holds the keyboard after the start (focus() in init and after 300 ms: on a
    layout switch the first one alone does not hold, S2 Nr. 2)."""
    e.fresh('testfeld', client={'format': 1, 'movement': 'grid'})   # key_moves(): a tap is one tile (grid)
    e.clankshire('debug:tp:%d,%d' % tile)
    resting(e)
    d = e.wait(lambda: (lambda x: x if x and x['focused'] is True else None)(e.try_dump(0.5)), 1.5, interval=0.05,
               what='focused after the start')
    return d


def focused_false(e, timeout=2.0):
    """An overlay took the keyboard (the first terminal overlay of a launch can keep the app busy for a moment)."""
    seen = []

    def check():
        try:
            d = e.dump(1.0)
        except (RuntimeError, TimeoutError) as ex:
            seen.append(str(ex)[:200])
            return None
        seen.append('focused %r' % d['focused'])
        return d if d['focused'] is False else None
    try:
        return e.wait(check, timeout, interval=0.05, what='focused false')
    except AssertionError:
        raise AssertionError('focused never false within %.1f s: %r; overlays %r' % (timeout, seen[-3:], overlays(e)))


def esc(e):
    """A real Esc (guarded); returns the time before the key in ms."""
    e.guard()
    t = time.time() * 1000
    e.key('Escape')
    return t


def back_in_time(e, t_esc):
    """After Esc on palette, settings or help: focused true within 0.5 s, measured in the mod (the refocus entry of
    its log) and, with the way of the dump, from outside (Spec 02 §12)."""
    d = e.wait_focused()
    took = time.time() - t_esc / 1000
    assert took <= e.WAIT_FOCUS + 0.25, 'keyboard back after %.2f s (with the dump)' % took
    back = [x['t'] for x in d['input']['log'] if x['type'] == 'refocus' and x['t'] >= t_esc]
    assert back, 'no refocus after Esc: %r' % d['input']['log'][-4:]
    ms = back[0] - t_esc
    assert ms <= 500, 'refocus %d ms after Esc' % ms
    return d, ms / 1000


def key_moves(e, via='command'):
    """One tap moves the player exactly one tile (command or a real key)."""
    d0 = resting(e)
    x = d0['player']['tile'][0]
    key = 'a' if x > 5 else 'd'
    if via == 'command':
        e.clankshire('key:down:' + key)
        e.clankshire('key:up:' + key)
    else:
        e.guard()
        e.key(key)
    d = resting(e)
    want = [x - 1 if key == 'a' else x + 1, d0['player']['tile'][1]]
    assert d['player']['tile'] == want and on_anchor(e, d), (via, d0['player']['tile'], d['player']['tile'])
    return d


def shell_terminal(e, name='clankshire-e2e-shell'):
    """A running bash in the instance's core without tab (spike/s2/lab.py shell_terminal): the overlay's terminal."""
    for t in json.loads(e.dev('hc', 'ls', '--json').stdout).get('terminals', []):
        if t.get('name') == name and t.get('state') in ('live', 'running', None):
            return t['address']
    out = e.dev('hc', 'run', '--bg', '--json', '--name', name, '--no-parent', '--', 'bash', '--norc', '--noprofile',
                '-i').stdout
    time.sleep(1.0)            # the app learns of a new terminal with a delay; an overlay opened before shows nothing
    return json.loads(out)['address']


def ensure_space(e):
    if not json.loads(e.dev('ls').stdout).get('spaces'):
        r = e.do('space.new', {'name': 'a4'})
        assert r.get('terminal'), r
        time.sleep(0.5)


def overlays(e):
    return e.status().get('overlays', [])


def close_overlays(e):
    for _ in range(3):
        if not overlays(e):
            return
        e.do('overlay.close')
        time.sleep(0.3)


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


# ---- tests ---------------------------------------------------------------------------------------
def test_focus_start_and_tab(e):
    """After a start the map has the keyboard; clankshire.tab does nothing; a real Tab keeps the keyboard on the map."""
    d = world(e)
    assert d['window_active'] in (True, False)
    e.clankshire('tab')
    d = e.dump()
    assert d['focused'] is True and d['input']['tabs'] >= 1 and not d['player']['moving'], d['input']
    e.clankshire('closed:o-not-ours')                    # a stale message of a terminal bar: ignored
    d = e.dump()
    assert d['input']['log'][-1]['type'] == 'overlay-gone-stale' and d['focused'] is True, d['input']['log'][-2:]
    key_moves(e)
    active_window(e)
    tabs = e.dump()['input']['tabs']
    e.key('Tab')
    time.sleep(0.3)
    d = e.dump()
    assert d['focused'] is True and d['input']['tabs'] == tabs + 1, (d['focused'], d['input']['tabs'])
    key_moves(e, 'real')
    no_errors(e, d)


def test_focus_test_overlay(e):
    """A test overlay with a terminal (no bar) takes the keyboard; after it closes, focused is true again (path
    "lost" or focused()) and key:down moves the figure. The same after tab.new."""
    world(e)
    active_window(e)
    term = shell_terminal(e)
    try:
        e.clankshire('debug:overlay:' + term)
        d = focused_false(e)
        assert 'layout' in overlays(e), overlays(e)
        time.sleep(0.5)                              # the overlay keeps it: no blind watchdog
        d = e.dump()
        assert d['focused'] is False, 'the map took the keyboard from the overlay'
        e.do('overlay.close')
        d = e.wait(lambda: (lambda x: x if x and x['focused'] is True else None)(e.try_dump(0.5)), 1.0, interval=0.02,
                   what='focused after the overlay')
        key_moves(e)
        key_moves(e, 'real')
        # The emergency chord (keys.json layout:clankshire ctrl-space -> clankshire.focus) takes the keyboard back
        # while the overlay's terminal has it (the window root is on every focus path, S2 Nr. 5).
        e.clankshire('debug:overlay:' + term)
        focused_false(e)
        e.guard()
        subprocess.run(['wtype', '-M', 'ctrl', '-k', 'space', '-m', 'ctrl'], env=e.env, check=True)
        d = e.wait(lambda: (lambda x: x if x and x['focused'] is True else None)(e.try_dump(0.5)), 1.0, interval=0.02,
                   what='focused after ctrl-space')
        assert any(x['type'] == 'refocus' and x['why'] == 'command' for x in d['input']['log']), d['input']['log'][-4:]
    finally:
        close_overlays(e)
    # tab.new takes the keyboard (focused() changes): it comes back.
    ensure_space(e)
    e.clankshire('focus')
    time.sleep(0.2)
    r = e.do('tab.new', {})
    assert r.get('terminal'), r
    d = e.wait(lambda: (lambda x: x if x and x['focused'] is True and x['input']['app_focused'] and
                        x['input']['app_focused'].get('terminal') == r['terminal'] else None)(e.try_dump(0.5)),
               1.5, interval=0.02, what='focused after tab.new')
    key_moves(e)
    key_moves(e, 'real')
    e.dev('hc', 'kill', r['terminal'], check=False)
    no_errors(e, d)


def test_focus_palette_settings_help(e):
    """Palette, settings and help keep the keyboard while open (focused false, Esc closes them); after Esc the
    map has it again within 0.5 s and a real key moves the figure."""
    world(e)
    active_window(e)
    times = {}
    for cmd, name in [('app.palette', 'frame-palette'), ('app.settings', 'frame-settings'), ('app.help', 'help')]:
        try:
            e.do(cmd)
            d = focused_false(e)
            assert name in overlays(e), (cmd, overlays(e))
            time.sleep(0.5)
            d = e.dump()
            assert d['focused'] is False and name in overlays(e), '%s lost the keyboard to the map' % cmd
            d, took = back_in_time(e, esc(e))
            times[cmd] = round(took, 2)
            assert name not in overlays(e), '%s still open after Esc' % cmd
            key_moves(e, 'real')
        finally:
            close_overlays(e)
    print('      zurück nach Esc: %r' % times)
    no_errors(e, e.dump())


APP_OVERLAYS = [('app.palette', 'frame-palette'), ('app.settings', 'frame-settings'), ('app.help', 'help')]


def test_focus_mod_panels_under_overlays(e):
    """Pause menu and help of the mod stay open under the palette, the settings and the app's help; after Esc on that
    overlay the map has the keyboard again within 0.5 s and the panel reacts to keys."""
    world(e)
    active_window(e)
    times = {}
    try:
        for cmd, name in APP_OVERLAYS:
            # Pause menu: Esc in the world opens it.
            e.guard()
            e.key('Escape')
            d = e.wait(lambda: (lambda x: x if x['panel'] and x['panel']['id'] == 'pause' else None)(e.dump()), 1,
                       what='pause open')
            assert d['focused'] is True and d['panel']['sel'] == 0, d['panel']
            e.do(cmd)
            focused_false(e)
            assert name in overlays(e), (cmd, overlays(e))
            d, took = back_in_time(e, esc(e))        # Esc closes the overlay, not the pause menu
            times['pause/' + cmd] = round(took, 2)
            assert d['panel'] and d['panel']['id'] == 'pause', (cmd, d['panel'])
            assert name not in overlays(e), (cmd, overlays(e))
            e.guard()
            e.key('s')
            e.wait(lambda: (lambda x: x if x['panel'] and x['panel']['sel'] == 1 else None)(e.dump()), 1,
                   what='pause menu reacts to S after %s' % cmd)
            e.guard()
            e.key('Escape')
            e.wait(lambda: (lambda x: x if x['panel'] is None else None)(e.dump()), 1, what='pause closed by Esc')
            # Help of the mod: H opens it, H closes it.
            e.guard()
            e.key('h')
            d = e.wait(lambda: (lambda x: x if x['panel'] and x['panel']['id'] == 'help' else None)(e.dump()), 1,
                       what='help open')
            assert d['panel']['rows'] >= 10, d['panel']
            e.do(cmd)
            focused_false(e)
            assert name in overlays(e), (cmd, overlays(e))
            d, took = back_in_time(e, esc(e))
            times['help/' + cmd] = round(took, 2)
            assert d['panel'] and d['panel']['id'] == 'help', (cmd, d['panel'])
            e.guard()
            e.key('h')
            e.wait(lambda: (lambda x: x if x['panel'] is None else None)(e.dump()), 1,
                   what='help closed by H after %s' % cmd)
        key_moves(e, 'real')
    finally:
        close_overlays(e)
        e.clankshire('debug:close')
    print('      zurück nach Esc: %r' % times)
    no_errors(e, e.dump())


def test_focus_settings_survive_a_new_copy(e):
    """Settings left open while a new copy of the map starts (layout switch back to the world): they keep the
    keyboard (focus() in init and after 300 ms only without an overlay); Esc closes them, then the map has it."""
    world(e)
    active_window(e)
    try:
        e.do('layout.switch', {'name': 'main'})
        e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main')
        e.do('app.settings')
        e.wait(lambda: 'frame-settings' in overlays(e), 2, interval=0.05, what='settings open')
        e.do('layout.switch', {'name': 'clankshire'})
        e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.5)), 5,
               interval=0.02, what='first ready dump')
        time.sleep(0.7)                              # past both focus() of the new copy and some "lost" rounds
        d = e.dump()
        assert d['focused'] is False and 'frame-settings' in overlays(e), (d['focused'], overlays(e),
                                                                           d['input']['log'][-4:])
        d, took = back_in_time(e, esc(e))
        assert 'frame-settings' not in overlays(e), overlays(e)
        print('      Einstellungen behalten die Tastatur, zurück nach Esc: %.2f s' % took)
        key_moves(e, 'real')
    finally:
        close_overlays(e)
    no_errors(e, e.dump())


def test_focus_chord_over_overlays(e):
    """The emergency chord (keys.json ctrl-space -> clankshire.focus) over the settings, the palette or the app's
    help closes that overlay and puts the keyboard on the map: no visible overlay is left without the keyboard."""
    world(e)
    active_window(e)
    try:
        for cmd, name in APP_OVERLAYS:
            e.do(cmd)
            focused_false(e)
            assert name in overlays(e), (cmd, overlays(e))
            e.guard()
            subprocess.run(['wtype', '-M', 'ctrl', '-k', 'space', '-m', 'ctrl'],
                           env=e.env, check=True)
            e.wait(lambda: (lambda x: x if x and x['focused'] is True and name not in overlays(e) else None)(
                e.try_dump(0.5)), 1.5, interval=0.02, what='%s closed and the map focused after the chord' % cmd)
            time.sleep(0.3)
            d = e.dump()
            assert d['focused'] is True and name not in overlays(e), (cmd, d['focused'], overlays(e))
            assert any(x['type'] == 'focus-closes' for x in d['input']['log']), d['input']['log'][-4:]
            key_moves(e, 'real')
    finally:
        close_overlays(e)
    no_errors(e, e.dump())


def test_focus_palette_keeps_keyboard_when_a_terminal_ends(e):
    """The terminal of a tab ends while the palette is open: the palette keeps the keyboard (the focused() path
    checks the overlays first); Esc closes it and the map gets the keyboard back."""
    world(e)
    active_window(e)
    ensure_space(e)
    r = e.do('tab.new', {})
    term = r.get('terminal')
    assert term, r
    e.wait(lambda: (lambda x: x if x and x['focused'] is True else None)(e.try_dump(0.5)), 1.5, what='focused after tab.new')
    try:
        e.do('app.palette')
        focused_false(e)
        e.dev('hc', 'kill', term)
        time.sleep(0.8)
        d = e.dump()
        assert d['focused'] is False and 'frame-palette' in overlays(e), (d['focused'], overlays(e))
        d, _ = back_in_time(e, esc(e))
        assert 'frame-palette' not in overlays(e)
        key_moves(e, 'real')
    finally:
        close_overlays(e)
    no_errors(e, d)


def test_focus_held_key_other_window(e):
    """A real key is held, another window becomes active (second instance on the same workspace), the key is let
    go there: the figure stands on a tile anchor within 0.5 s and does not walk on after the return."""
    world(e, (2, 4))
    other = dict(e.env, INST=e.inst + 'b')
    other.pop('FOCUS', None)
    subprocess.run([DEV, 'start'], env=other, capture_output=True, text=True, check=True)
    try:
        opid = int(subprocess.run([DEV, 'pid'], env=other, capture_output=True, text=True).stdout.strip())
        time.sleep(0.5)
        e.clankshire('debug:tp:2,4')
        resting(e)
        active_window(e)
        # One wtype process presses d, waits and lets go (plan: spike/s2/run_held.py): the key-up goes to whatever
        # window is active then, here the other one. Started only while the test window is active.
        e.guard()
        t_press = time.time() * 1000
        p = subprocess.Popen(['wtype', '-P', 'd', '-s', str(HOLD_MS), '-p', 'd'], env=e.env)
        time.sleep(0.4)
        d = e.dump()
        assert d['player']['moving'] and d['input']['held'], ('not walking', d['input'])
        t_switch = time.time() * 1000
        e.hypr('dispatch', 'hl.dsp.focus({ window = "pid:%d" })' % opid)
        p.wait(timeout=5)                            # the key-up went to the other window
        t_release = t_press + HOLD_MS                # not earlier than this (wtype sleeps HOLD_MS after starting)
        d = e.wait(lambda: (lambda x: x if not x['player']['moving'] else None)(e.dump()), 1.0, interval=0.02,
                   what='figure stops after the window change')
        assert on_anchor(e, d) and d['input']['held'] == [], d['player']
        assert d['window_active'] is False, 'test window still active: the other window did not take it'
        rested = d['player']['rested_at']            # the mod's clock: when the last leg ended
        log = [x for x in d['input']['log'] if x['t'] >= t_switch]
        cleared = [x for x in log if x['type'] == 'held-cleared']
        seen = min([x['t'] for x in log if x['type'] in ('held-cleared', 'window-active')] or [rested])
        print('      Fenster inaktiv gesehen nach %.2f s, losgelassen (%s) nach %.2f s, steht nach %.2f s (Loslassen der '
              'Taste bei %.2f s) auf %r' % ((seen - t_switch) / 1000, cleared[-1]['by'] if cleared else '-',
                                            ((cleared[-1]['t'] if cleared else rested) - t_switch) / 1000,
                                            (rested - t_switch) / 1000, (t_release - t_switch) / 1000, d['player']['tile']))
        assert rested - t_release <= 500, 'stood %.2f s after the key was let go' % ((rested - t_release) / 1000)
        assert rested - seen <= 500, 'stood %.2f s after the mod saw the inactive window' % ((rested - seen) / 1000)
        tile = d['player']['tile']
        e.focus_window()
        time.sleep(0.6)
        d = e.dump()
        assert d['window_active'] is True and not d['player']['moving'] and d['player']['tile'] == tile, d['player']
        log = [x for x in d['input']['log'] if x['type'] == 'held-cleared']
        assert log and log[-1]['why'] == 'window-inactive', log[-3:]
    finally:
        if 'p' in locals() and p.poll() is None:
            p.wait(timeout=5)
        subprocess.run([DEV, 'stop-core'], env=other, capture_output=True, text=True)
    no_errors(e, e.dump())


def test_focus_after_app_restart(e):
    """After an app restart: the position is restored (saved by close() when the window closes, right after the
    figure stood), a real Tab keeps the keyboard on the map (focused true) and a real key moves the figure.
    Restarts the app: last test of this file."""
    world(e, (12, 5))
    e.clankshire('key:down:a')
    e.clankshire('key:up:a')
    d = resting(e)
    tile = d['player']['tile']
    e.dev('stop')                                    # at once: close() saves (no wait for the save 400 ms later)
    e.start()
    d = e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.5)), 10,
               interval=0.05, what='first ready dump after the restart')
    assert d['map'] == 'testfeld' and d['player']['tile'] == tile, (d['map'], d['player']['tile'], tile)
    active_window(e)
    time.sleep(0.4)                                  # past the second focus() 300 ms after init
    tabs = e.dump()['input']['tabs']
    e.key('Tab')
    time.sleep(0.3)
    d = e.dump()
    assert d['focused'] is True and d['input']['tabs'] == tabs + 1, (d['focused'], d['input']['tabs'], d['input']['log'][-4:])
    key_moves(e, 'real')
    no_errors(e, e.dump())
