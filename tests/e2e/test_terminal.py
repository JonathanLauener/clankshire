"""B3 acceptance in the app: the real terminal over the map (Spec 03 §8, Spec 04 §6, Spec 02 §10).

The agent's terminal is a real shell of the instance's core (hc run bash); a scenario written at run time (in the
instance folder, .dev/<INST>/) makes it the terminal of mira's agent for the fake source. Opened from the dialog view
(Ctrl+T) and from the world (T, C), closed over every way that needs no click: clankshire.close-terminal (Ctrl+Q's
command), overlay.close, the emergency command clankshire.focus, the agent's end, and with the active test window the real
chords Ctrl+Q, Ctrl+Shift+W, Ctrl+Shift+X and the palette over the terminal. Checks go through the dump (overlay,
mode, panel, focus) and `herdr-app status`.
"""
import json
import os
import subprocess
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LAGER = 'lager'
LAGER_WORLD = {'format': 1, 'projects': {'local:sp1': {'map': LAGER}, 'local:sp2': {'map': LAGER}}}


# ---- helpers ------------------------------------------------------------------------------------------------
def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def overlays(e):
    return e.status().get('overlays', [])


def close_overlays(e):
    for _ in range(3):
        if not [o for o in overlays(e) if o != 'toast']:
            return
        e.do('overlay.close')
        time.sleep(0.3)


def real_shell(e, name='clankshire-b3-shell'):
    """A running bash in the instance's core without tab (as test_focus.py): the agent's terminal."""
    for t in json.loads(e.dev('hc', 'ls', '--json').stdout).get('terminals', []):
        if t.get('name') == name and t.get('state') in ('live', 'running', None):
            return t['address']
    out = e.dev('hc', 'run', '--bg', '--json', '--name', name, '--no-parent', '--', 'bash', '--norc', '--noprofile',
                '-i').stdout
    time.sleep(1.0)            # the app learns of a new terminal with a delay
    return json.loads(out)['address']


def ensure_space(e):
    if not json.loads(e.dev('ls').stdout).get('spaces'):
        r = e.do('space.new', {'name': 'b3'})
        assert r.get('terminal'), r
        time.sleep(0.5)


def scenario_with(e, addr):
    """The fake source with one agent whose terminal is the real shell `addr` (mira, idle, a short history)."""
    sc = {
        'about': 'B3 terminal tests: mira\'s agent is the real shell %s of the instance' % addr,
        'spaces': [{'id': 'sp1', 'name': 'Teichner', 'machine': None, 'tabs': []}],
        'terminals': [{
            'address': addr, 'created_ms': -60000,
            'labels': {'herdr.space': 'sp1', 'herdr.tab': 'tb1', 'herdr.seen': '1', 'clankshire.char': 'mira',
                       'clankshire.task': 'Shell'},
            'status': 'idle', 'turn': 1, 'report': {'app': 'claude-code', 'state': 'idle'},
            'history': [{'ts': 1, 'session': 's', 'role': 'user', 'text': 'Hallo'},
                        {'ts': 2, 'session': 's', 'role': 'agent', 'text': 'Hallo zurück.'}],
        }],
    }
    path = os.path.join(e.dev_dir, 'dialog-term.json')
    with open(path, 'w') as f:
        json.dump(sc, f)
    return path


def cat_shell(e, name='clankshire-b3-cat'):
    """A terminal that shows every key it gets (cat -v after READY>, no echo, no signals): the agent's terminal of
    test_terminal_held_key. A new one each time; the caller kills it."""
    for t in json.loads(e.dev('hc', 'ls', '--json').stdout).get('terminals', []):
        if t.get('name') == name and t.get('state') in ('live', 'running', None):
            e.dev('hc', 'kill', t['address'], check=False)
    out = e.dev('hc', 'run', '--bg', '--json', '--name', name, '--no-parent', '--', 'sh', '-c',
                'stty -ixon -icanon -isig -echo -iexten -icrnl; printf "READY>"; exec cat -v').stdout
    time.sleep(1.0)
    return json.loads(out)['address']


def start(e, shell=None):
    """Every test makes its own preconditions: a space in the instance (a new instance has none; without one the
    terminal t1 of a fresh core does not get the keyboard in time), no overlay, a fresh world, the scenario."""
    e.ensure_running()
    close_overlays(e)
    ensure_space(e)
    # N1: lager2 is the theme's start map for new projects; the fake spaces' projects stay on lager (world.json)
    e.write_state('world.json', LAGER_WORLD)
    d, _ = e.fresh(LAGER, client={'format': 1, 'sit_after_s': 0, 'free_drift_after_s': 0})
    addr = shell(e) if shell else real_shell(e)
    path = scenario_with(e, addr)
    e.clankshire('debug:fake:%s:paused' % path)

    def ok(d):
        s = d['systems']['agents']
        return s.get('fake') and s['fake']['name'] == path and len(d['agents']) == 1 and not s['pending_build'] \
            and any(f['agent'] == addr for f in d['figures'])
    d = e.wait(lambda: (lambda d: d if ok(d) else None)(e.dump()), 6, interval=0.1, what='scenario with the shell')
    e.clankshire('debug:tp:40,20')
    return addr, next(f for f in d['figures'] if f['agent'] == addr)['id']


def panel(d):
    p = d.get('panel')
    return p if p and p.get('id') == 'dialog' and p.get('open') else None


def open_dialog(e, fig):
    e.clankshire('debug:open:dialog:' + fig)
    return e.wait(lambda: (lambda d: d if panel(d) and panel(d)['phase'] == 'shown' and panel(d)['input_focused'] else None)(e.dump()),
                  3, interval=0.05, what='dialog shown with the field focused')


def has_terminal(d, addr):
    f = d['input']['app_focused']
    return bool(f) and f.get('pane') is None and f.get('terminal') == addr


def wait_terminal(e, addr, frm):
    d = e.wait(lambda: (lambda d: d if d['overlay'] and d['mode'] == 'terminal' and has_terminal(d, addr) else None)(e.dump()),
               3, interval=0.03, what='terminal %s open with the keyboard' % addr)
    assert d['overlay']['terminal'] == addr and d['overlay']['from'] == frm and d['overlay']['kind'] == 'dialog', d['overlay']
    assert 'layout' in overlays(e)
    return d


def back_in_dialog(e):
    return e.wait(lambda: (lambda d: d if d['overlay'] is None and d['mode'] == 'dialog' and panel(d)
                           and panel(d)['input_focused'] else None)(e.dump()), 3, interval=0.03,
                  what='back in the dialog view, keyboard in the text field')


def back_in_world(e):
    return e.wait(lambda: (lambda d: d if d['overlay'] is None and d['mode'] == 'walk' and d['panel'] is None
                           and d['focused'] is True else None)(e.dump()), 3, interval=0.03, what='back in the world, map focused')


def active_window(e):
    if not e.window_active():
        e.focus_window()
    return e.window_active()


def close_by(e, way):
    """Closes the open terminal one way."""
    if way == 'command':
        e.clankshire('close-terminal')
    elif way == 'overlay.close':
        e.do('overlay.close')
    elif way == 'focus':
        e.clankshire('focus')
    else:
        e.guard()
        keys = {'ctrl-q': ['-M', 'ctrl', '-k', 'q', '-m', 'ctrl'],
                'ctrl-shift-w': ['-M', 'ctrl', '-M', 'shift', '-k', 'w', '-m', 'shift', '-m', 'ctrl'],
                'ctrl-shift-x': ['-M', 'ctrl', '-M', 'shift', '-k', 'x', '-m', 'shift', '-m', 'ctrl']}[way]
        subprocess.run(['wtype', *keys], env=e.env, check=True)


# ---- tests ----------------------------------------------------------------------------------------------------
def test_terminal_from_dialog_and_world(e):
    """Ctrl+T in the dialog view opens the agent's real terminal over the world (mode terminal, the terminal has the
    keyboard); every way of closing leads back into the dialog view with the keyboard in the text field. From the
    world (T) it leads back to the world with the map focused. Two keys from the world into the terminal: E, Ctrl+T."""
    addr, fig = start(e)
    ways = ['command', 'overlay.close', 'focus']
    real = active_window(e)
    if real:
        ways += ['ctrl-q', 'ctrl-shift-w', 'ctrl-shift-x']
    times = {}
    try:
        for way in ways:
            open_dialog(e, fig)
            e.clankshire('key:down:ctrl-t')
            d = wait_terminal(e, addr, 'dialog')
            assert d['timers']['anim'] is False, 'animation timer runs under the terminal'
            if real and way.startswith('ctrl'):
                e.wait(lambda: active_window(e), 1)
            t0 = time.time()
            close_by(e, way)
            back_in_dialog(e)
            times['dialog/' + way] = round(time.time() - t0, 2)
            e.clankshire('debug:close')
            back_in_world(e)
            # from the world: T opens the nearest agent's terminal
            e.clankshire('key:down:t')
            e.clankshire('key:up:t')
            wait_terminal(e, addr, 'world')
            t0 = time.time()
            close_by(e, way)
            back_in_world(e)
            times['world/' + way] = round(time.time() - t0, 2)
    finally:
        close_overlays(e)
        e.clankshire('debug:close')
    print('      zurück nach (s): %r%s' % (times, '' if real else ' (echte Akkorde übersprungen: Fenster nicht aktiv)'))
    if real:
        # E, then Ctrl+T: two real keys from the world into the terminal
        d = e.dump()
        f = next(x for x in d['figures'] if x['id'] == fig)
        T = e.manifest(LAGER)['maps'][LAGER]['tile']
        tx, ty = f['tile']
        e.clankshire('debug:pos:%d,%d,%s,up' % (tx * T + T // 2, (ty + 1) * T + T - 1, LAGER))
        e.wait(lambda: (lambda d: d if d['player']['tile'] == [tx, ty + 1] else None)(e.dump()), 2, what='below mira')
        e.guard()
        e.key('e')
        e.wait(lambda: (lambda d: d if panel(d) and panel(d)['input_focused'] else None)(e.dump()), 2, what='E: dialog')
        e.guard()
        subprocess.run(['wtype', '-M', 'ctrl', '-k', 't', '-m', 'ctrl'], env=e.env, check=True)
        wait_terminal(e, addr, 'dialog')
        close_by(e, 'ctrl-q')
        back_in_dialog(e)
        close_by(e, 'ctrl-q')                        # Ctrl+Q again: leaves the dialog view
        back_in_world(e)
    no_errors(e, e.dump())


def screen(e, addr):
    """What the cat terminal got after READY> (cat -v: ^T for Ctrl+T, ^M for Enter)."""
    out = e.dev('hc', 'read', addr, check=False).stdout or ''
    i = out.rfind('READY>')
    return out[i + 6:].strip() if i >= 0 else '?' + out[-200:]


def test_terminal_held_key(e):
    """The key that opens the terminal types nothing into the program: held for a second (the app repeats it after
    250 ms), T in the world and Ctrl+T in the dialog view open the terminal only once let go, and its screen gets none
    of the repeats (only with the active test window)."""
    addr, fig = start(e, cat_shell)
    marks = {}
    try:
        if not active_window(e):
            e.skip('test window not active: real key repeat not checked')
        assert screen(e, addr) == '', repr(screen(e, addr))
        # T held in the world: nothing opens while it is held, the terminal opens when it is let go
        e.guard()
        p = subprocess.Popen(['wtype', '-P', 't', '-s', '1000', '-p', 't'], env=e.env)
        time.sleep(0.6)
        marks['open_while_held'] = e.dump()['overlay'] is not None
        p.wait()
        wait_terminal(e, addr, 'world')
        time.sleep(0.4)
        marks['world_t'] = screen(e, addr)
        close_by(e, 'command')
        back_in_world(e)
        # Ctrl+T held in the dialog view
        open_dialog(e, fig)
        e.guard()
        subprocess.run(['wtype', '-M', 'ctrl', '-P', 't', '-s', '1000', '-p', 't', '-m', 'ctrl'], env=e.env, check=True)
        wait_terminal(e, addr, 'dialog')
        time.sleep(0.4)
        marks['dialog_ctrl_t'] = screen(e, addr)
        close_by(e, 'command')
        back_in_dialog(e)
    finally:
        close_overlays(e)
        e.clankshire('debug:close')
        e.dev('hc', 'kill', addr, check=False)
    print('      gehaltene Taste, Bildschirm des Programms: %r' % marks)
    assert not marks['open_while_held'], 'the terminal opened while T was still held'
    assert marks['world_t'] == '' and marks['dialog_ctrl_t'] == '', ('repeats reached the program', marks)
    no_errors(e, e.dump())


def test_terminal_twenty_times(e):
    """Open and close twenty times in a row, from the dialog view and from the world in turn: never a lost keyboard."""
    addr, fig = start(e)
    real = active_window(e)
    try:
        for i in range(20):
            way = 'ctrl-q' if real and i % 2 else 'command'
            if i % 2 == 0:
                open_dialog(e, fig)
                e.clankshire('key:down:ctrl-t')
                wait_terminal(e, addr, 'dialog')
                close_by(e, way)
                back_in_dialog(e)
                e.clankshire('close-terminal')           # Ctrl+Q in the dialog view leaves it
                back_in_world(e)
            else:
                e.clankshire('key:down:t')
                e.clankshire('key:up:t')
                wait_terminal(e, addr, 'world')
                close_by(e, way)
                back_in_world(e)
    finally:
        close_overlays(e)
        e.clankshire('debug:close')
    d = e.dump()
    assert d['terminal']['opened'] >= 20, d['terminal']
    no_errors(e, d)


def test_terminal_agent_ends(e):
    """The agent ends while its terminal is open (from the world, and over the dialog view): the terminal and the view
    close, the map has the keyboard, the world says "<Name> is gone"."""
    addr, fig = start(e)
    try:
        e.clankshire('key:down:t')
        e.clankshire('key:up:t')
        wait_terminal(e, addr, 'world')
        e.clankshire('debug:act:kill:%s' % addr)        # the fake source: the agent's terminal is gone
        d = back_in_world(e)
        assert d['terminal']['notice'] and d['terminal']['notice']['text'] == 'Mira is gone', d['terminal']
        assert 'layout' not in overlays(e)
        # again, with the dialog view under the terminal
        start(e)
        open_dialog(e, fig)
        e.clankshire('key:down:ctrl-t')
        wait_terminal(e, addr, 'dialog')
        e.clankshire('debug:act:kill:%s' % addr)
        d = back_in_world(e)
        assert 'layout' not in overlays(e)
    finally:
        close_overlays(e)
        e.clankshire('debug:close')
    # the shell itself goes on (no hc kill)
    names = [t.get('address') for t in json.loads(e.dev('hc', 'ls', '--json').stdout).get('terminals', [])]
    assert addr in names, (addr, names)
    no_errors(e, e.dump())


def test_terminal_palette(e):
    """The palette over the dialog view and over the terminal, Esc on the palette: the keyboard is back in the text
    field (path "lost") or in the terminal (path "terminal" opens the dialog again). Only with the active window."""
    addr, fig = start(e)
    if not active_window(e):
        e.skip('test window not active: palette and Esc need real keys')
    try:
        open_dialog(e, fig)
        e.do('app.palette')
        e.wait(lambda: (lambda d: d if not panel(d)['input_focused'] and 'frame-palette' in overlays(e) else None)(e.dump()),
               2, what='palette has the keyboard')
        time.sleep(0.4)
        assert not panel(e.dump())['input_focused'], 'the view took the keyboard from the palette'
        e.guard()
        t0 = time.time()
        e.key('Escape')
        d = e.wait(lambda: (lambda d: d if panel(d) and panel(d)['input_focused'] else None)(e.dump()), 1.5, interval=0.02,
                   what='text field focused after Esc on the palette')
        took_dialog = time.time() - t0
        assert panel(d)['esc_ignored'] == 0, 'the Esc for the palette reached the view'
        e.clankshire('key:down:ctrl-t')
        wait_terminal(e, addr, 'dialog')
        reopened = e.dump()['terminal']['reopened']
        e.do('app.palette')
        e.wait(lambda: (lambda d: d if not has_terminal(d, addr) and 'frame-palette' in overlays(e) else None)(e.dump()),
               2, what='palette over the terminal')
        e.guard()
        t0 = time.time()
        e.key('Escape')
        d = e.wait(lambda: (lambda d: d if d['overlay'] and has_terminal(d, addr) and 'frame-palette' not in overlays(e) else None)(e.dump()),
                   2, interval=0.03, what='terminal has the keyboard again')
        took_term = time.time() - t0
        assert d['terminal']['reopened'] == reopened + 1, d['terminal']
        close_by(e, 'command')
        back_in_dialog(e)
        print('      nach Esc auf der Palette: Textfeld %.2f s, Terminal %.2f s' % (took_dialog, took_term))
    finally:
        close_overlays(e)
        e.clankshire('debug:close')
    no_errors(e, e.dump())


def test_terminal_own_shell(e):
    """C: a shell in the project folder as the tab "My tent", made once per project and then used again (the second
    C comes at once, before terminals() lists the new terminal)."""
    ensure_space(e)
    for t in json.loads(e.dev('hc', 'ls', '--json').stdout).get('terminals', []):
        if str(t.get('where') or '').endswith('/ My tent'):          # left over from an earlier run
            e.dev('hc', 'kill', t['address'])
    addr, fig = start(e)
    tents = lambda: [tb for sp in json.loads(e.dev('ls').stdout).get('spaces', []) for tb in sp.get('tabs', [])
                     if tb.get('name') == 'My tent']
    e.wait(lambda: not tents(), 3, what='no tab "My tent" before the test')
    try:
        e.clankshire('key:down:c')
        e.clankshire('key:up:c')
        d = e.wait(lambda: (lambda d: d if d['overlay'] and d['overlay']['type'] == 'shell' else None)(e.dump()), 4,
                   what='own shell open')
        term = d['overlay']['terminal']
        e.wait(lambda: (lambda d: d if has_terminal(d, term) else None)(e.dump()), 2, what='shell has the keyboard')
        tabs = [tb for sp in json.loads(e.dev('ls').stdout).get('spaces', []) for tb in sp.get('tabs', [])]
        assert [tb for tb in tabs if tb.get('name') == 'My tent'], tabs
        close_by(e, 'command')
        back_in_world(e)
        e.clankshire('key:down:c')
        e.clankshire('key:up:c')
        d = e.wait(lambda: (lambda d: d if d['overlay'] and d['overlay']['type'] == 'shell' else None)(e.dump()), 4,
                   what='own shell again')
        assert d['overlay']['terminal'] == term, (d['overlay'], term)
        assert len(tents()) == 1, tents()
        close_by(e, 'command')
        back_in_world(e)
    finally:
        close_overlays(e)
    no_errors(e, e.dump())


def test_terminal_orphan_after_reload(e):
    """A hot reload replaces the map without close(): the new map sends hello, the old dialog's bar answers, the map
    closes that dialog (no overlay left over a map that knows nothing of it) and has the keyboard."""
    addr, fig = start(e)
    try:
        e.clankshire('key:down:t')
        e.clankshire('key:up:t')
        wait_terminal(e, addr, 'world')
        # a hot reload: every write into a file of the mod, the same content too (plan/facts/S2.md 16); install
        # writes nothing when the instance is current
        main = os.path.join(e.home, 'mods', 'clankshire', 'main.js')
        with open(main, 'rb') as f:
            data = f.read()
        with open(main, 'wb') as f:
            f.write(data)
        d = e.wait(lambda: (lambda d: d if d and 'layout' not in overlays(e) and d['overlay'] is None and d['focused'] is True
                            else None)(e.try_dump(0.5)), 6, interval=0.1, what='orphan closed after the reload')
        assert d['terminal']['orphans'] >= 1, d['terminal']
    finally:
        close_overlays(e)
    no_errors(e, e.dump())


def test_terminal_bar_close_key(e):
    """W2: the bar over the terminal names the key that closes it as the settings saved it (client.json "keys",
    close_terminal: the first chord; none saved: Ctrl+Q; an emptied list: Ctrl+Shift+W), not a fixed Ctrl+Q. The dump
    does not carry the bar's text, so this compares screenshots (the texts themselves: tests/unit/w2_hints.test.mjs):
    Ctrl+Q given explicitly draws the same bar as no setting; another chord changes the right part of the bar (where
    the key stands), the same first chord with a second one draws the same bar again."""
    addr, fig = start(e)
    before = e.read_json(e.state_path('client.json'))
    shots = {}

    def shot(name, chords):
        c = dict(e.read_json(e.state_path('client.json')) or {})
        keys = {k: v for k, v in (c.get('keys') or {}).items() if k != 'close_terminal'}
        if chords is not None:
            keys['close_terminal'] = chords
        c['keys'] = keys
        e.write_state('client.json', c)              # the bar reads it when it starts
        e.clankshire('key:down:t')
        e.clankshire('key:up:t')
        wait_terminal(e, addr, 'world')
        time.sleep(0.6)                              # the bar's first frames (theme, portrait, client.json)
        shots[name] = e.shot(os.path.join(e.dev_dir, 'termbar-%s.png' % name))
        close_by(e, 'command')
        back_in_world(e)
        return shots[name]

    try:
        default = shot('default', None)
        explicit = shot('ctrl-q', ['ctrl-q'])
        other = shot('alt-shift-k', ['alt-shift-k'])
        other2 = shot('alt-shift-k+ctrl-q', ['alt-shift-k', 'ctrl-q'])
        guard = shot('empty', [])
    finally:
        close_overlays(e)
        if before is not None:
            e.write_state('client.json', before)
    d = e.dump()
    W, H = d['view_dev']
    bar_top = H * 0.05                               # the dialog: 0.9 of the window's height, centred (terminal.js)
    bar_bottom = bar_top + 34 * d['scale'] * (d['zoom'] or 1)  # its first block, 34 logical px (terminal.js BAR_PX)
    # Only the bar: around the dialog the map and its HUD go on (a clock may change between two shots).
    band = (0, int(bar_top), int(W), int(bar_bottom - bar_top) + 1)
    d_explicit, d_other = e.diff_box(default, explicit, band), e.diff_box(default, other, band)
    d_other2, d_guard = e.diff_box(other, other2, band), e.diff_box(default, guard, band)
    print('      Unterschiede zu Ctrl+Q (x, y, w, h): Ctrl+Q gesetzt %s, Alt+Shift+K %s, Alt+Shift+K/Ctrl+Q zu '
          'Alt+Shift+K %s, leer (Ctrl+Shift+W) %s; Leiste y %.0f-%.0f' % (d_explicit, d_other, d_other2, d_guard,
                                                                        bar_top, bar_bottom))
    assert d_explicit is None and d_other2 is None, ('the same first chord drew another bar', d_explicit, d_other2)
    for box in (d_other, d_guard):
        assert box, 'the bar did not change with the chord'
        x, y, w, h = box
        assert x >= W // 2 and h < bar_bottom - bar_top, ('not the key at the right of the bar', box)
    no_errors(e, e.dump())
