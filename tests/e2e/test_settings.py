"""M1 acceptance in the app: the settings (Spec 04 §14, §1, Spec 03 §11, package M1).

Opened from the pause menu (Esc, "Settings"), driven by keys from outside (clankshire.key:down|up, the same way as a
real key) and, with the active test window, by real keys (wtype). Checks go through the dump (panel "settings":
view, rows, keys, message, keys_file; input.keys, input.chords; settings), client.json and keys.json of the
instance's home. keys.json is saved before every test that changes it and written back afterwards byte for byte,
so later tests find the chords of keys/clankshire.json again.
"""
import importlib.util
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from px import Img, col  # noqa: E402

_spec = importlib.util.spec_from_file_location('e2e_terminal_helpers', os.path.join(HERE, 'test_terminal.py'))
_T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_T)

LAGER = 'lager'
GRID = {'format': 1, 'movement': 'grid', 'sit_after_s': 0, 'free_drift_after_s': 0}
CLANKSHIRE_CHORDS = {'focus': ['ctrl-space'], 'close_terminal': ['ctrl-q'], 'classic': ['ctrl-escape']}


# ---- helpers ------------------------------------------------------------------------------------------------
def tap(e, key):
    e.clankshire('key:down:' + key)
    e.clankshire('key:up:' + key)


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def sp(d):
    p = d.get('panel')
    return p if p and p.get('id') == 'settings' and p.get('open') else None


def keys_path(e):
    return os.path.join(e.home, 'keys.json')


def read_text(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def write_text(path, text):
    tmp = path + '.e2e'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text)
    os.replace(tmp, path)


def client(e):
    return e.read_json(e.state_path('client.json')) or {}


def open_settings(e):
    """Opens the settings without the pause menu and waits until keys.json and Hyprland's bindings are read."""
    e.clankshire('debug:open:settings')
    return sp(e.wait(lambda: (lambda d: d if sp(d) and sp(d)['keys_file']['state'] != 'loading'
                              and sp(d)['hypr']['state'] != 'loading' else None)(e.dump()), 3, what='settings read'))


def section(e, name):
    """From the list of sections into one (arrows and Enter)."""
    d = e.dump()
    p = sp(d)
    assert p and p['view'] == 'sections', p
    want = p['sections'].index(name)
    for _ in range(len(p['sections'])):
        if sp(e.dump())['sel'] == want:
            break
        tap(e, 'down')
    tap(e, 'enter')
    p = sp(e.dump())
    assert p['view'] == name, p
    return p


def row(e, rid):
    """Moves the selection to the row `rid` of the open section (arrows)."""
    p = sp(e.dump())
    ids = [r['id'] for r in p['rows']]
    want = ids.index(rid)
    cur = p['sel']
    key = 'down' if want >= cur else 'up'
    for _ in range(abs(want - cur)):
        tap(e, key)
    p = sp(e.dump())
    assert p['item'] == rid, (rid, p['item'])
    return p


def rowof(p, rid):
    return next(r for r in p['rows'] if r['id'] == rid)


def capture(e, rid, key, slot=0):
    """Rebinds slot `slot` of action `rid`: row, slot (right), Enter, the key. Returns the panel after it."""
    p = row(e, rid)
    n = len(rowof(p, rid)['keys']) + 2                 # keys, "+", "↺"
    for _ in range((slot - p['slot']) % n):
        tap(e, 'right')
    assert sp(e.dump())['slot'] == slot
    tap(e, 'enter')
    p = sp(e.dump())
    assert p['capture'] == {'id': rid, 'slot': slot} and p['capture_flag'], p['capture']
    tap(e, key)
    return sp(e.dump())


def wait_file(e, cond, what):
    return e.wait(lambda: (lambda p: p if p and cond(p) else None)(sp(e.dump())), 3, what=what)


def restart_world(e):
    """The world starts again from the saved state files (layout main and back), without writing them."""
    e.do('layout.switch', {'name': 'main'})
    e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main')
    time.sleep(0.3)
    e.do('layout.switch', {'name': 'clankshire'})
    return e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.5)), 5,
                  interval=0.02, what='first ready dump')


def resting(e, timeout=6.0):
    return e.wait(lambda: (lambda d: d if not d['player']['moving'] and not d['input']['held'] else None)(e.dump()),
                  timeout, interval=0.05, what='player at rest')


def wtype_chord(e, mods, key):
    e.guard()
    args = []
    for m in mods:
        args += ['-M', m]
    args += ['-k', key]
    for m in reversed(mods):
        args += ['-m', m]
    subprocess.run(['wtype', *args], env=e.env, check=True)


def clankshire_entries(doc):
    """The entries of keys.json that are clankshire's (as host/keysfile.js counts them)."""
    out = {}
    for sec in ('global', 'layout:clankshire', 'mod:clankshire'):
        for k, v in (doc.get(sec) or {}).items():
            if (isinstance(v, str) and v.startswith('clankshire.')) or (
                    isinstance(v, dict) and v.get('command') == 'layout.switch'
                    and (v.get('args') or {}).get('name') == {'global': 'clankshire', 'layout:clankshire': 'main'}.get(sec)):
                out.setdefault(sec, {})[k] = v
    return out


def foreign(doc):
    c = clankshire_entries(doc)
    return {s: {k: v for k, v in entries.items() if k not in c.get(s, {})} for s, entries in doc.items()}


def free_keys(used, pool):
    return [k for k in pool if k not in used]


# ---- tests ----------------------------------------------------------------------------------------------------
def test_settings_from_pause_menu(e):
    """Esc opens the pause menu, its line "Settings" the settings; Esc goes back from a section to the sections and
    from there to the pause menu (with "Settings" chosen); Esc there closes it. Every section opens."""
    d, _ = e.fresh('testfeld', client=dict(GRID))
    tap(e, 'escape')
    p = e.dump()['panel']
    assert p['id'] == 'pause' and 'settings' in p['items'], p
    for _ in range(p['items'].index('settings')):
        tap(e, 's')
    assert e.dump()['panel']['item'] == 'settings'
    tap(e, 'enter')
    d = e.dump()
    p = sp(d)
    assert p and p['from'] == 'pause' and p['view'] == 'sections', d['panel']
    assert p['sections'] == ['keys', 'language', 'movement', 'display', 'world', 'sound'], p['sections']   # C4: world
    for name in p['sections']:
        q = section(e, name)
        assert q['rows'], (name, q)
        tap(e, 'escape')
        assert sp(e.dump())['view'] == 'sections'
    tap(e, 'escape')
    p = e.dump()['panel']
    assert p and p['id'] == 'pause' and p['item'] == 'settings', p
    tap(e, 'escape')
    d = e.dump()
    assert d['panel'] is None and d['mode'] == 'walk', d['panel']
    no_errors(e, d)


def test_settings_rebind_every_action(e):
    """Every action of the key list (world and menus, dialog view, chords) gets a new key on its first slot: the
    list comes from the engine's tables (every action of the dump's input.keys is in it). The new key takes effect at
    once and the old one no longer (walking, the pause menu, the help, the dialog view's help), client.json holds the
    world and dialog keys, keys.json the chords; after a restart of the world the keys stay. Reset all gives every
    default back and keys.json byte for byte."""
    kp = keys_path(e)
    original = read_text(kp)
    try:
        d, _ = e.fresh('testfeld', client=dict(GRID))
        p = open_settings(e)
        assert p['keys_file']['state'] == 'ok' and p['keys_file']['chords'] == CLANKSHIRE_CHORDS, p['keys_file']
        ids = [a['id'] for a in p['actions']]
        for a in d['input']['keys']:
            assert a in ids, 'action %s of the key map is missing in the settings' % a
        section(e, 'keys')
        p = sp(e.dump())
        world_used = set(k for r in p['rows'] if r.get('scope') == 'world' for k in r['keys'])
        world_pool = free_keys(world_used, list('bijlquvyz') + list('4567890') + ['f%d' % i for i in range(3, 13)]
                               + [',', '.', ';', "'", '[', ']', '='])
        dialog_pool = ['f5', 'f6', 'f7', 'f8', 'f9', 'f10', 'f11', 'f12', 'home', 'end', 'insert', 'ctrl-y', 'ctrl-b']
        chord_pool = {'focus': 'ctrl-alt-f', 'close_terminal': 'ctrl-alt-q', 'classic': 'ctrl-alt-g'}
        panel_pool = ['x', 'r']           # C4: N/U of the project list; they only clash with the menu actions
        new = {}
        defaults = {a['id']: a['defaults'] for a in p['actions']}
        for r in p['rows']:
            if r['id'] == 'reset_all':
                continue
            if r['scope'] == 'world':
                k = world_pool.pop(0)
            elif r['scope'] == 'dialog':
                k = dialog_pool.pop(0)
            elif r['scope'] == 'panel':
                k = panel_pool.pop(0)
            else:
                k = chord_pool[r['id']]
            q = capture(e, r['id'], k)
            assert q['capture'] is None and q['pending'] is None, (r['id'], q['message'])
            assert rowof(q, r['id'])['keys'][0] == k, (r['id'], rowof(q, r['id']), q['message'])
            new[r['id']] = k
        p = wait_file(e, lambda p: p['keys_file']['last'] in ('written', 'error'), 'keys.json written')
        assert p['keys_file']['last'] == 'written', p['keys_file']
        # client.json: every world and dialog action with its new first key; the chords as a copy
        c = client(e)
        for a, k in new.items():
            assert c['keys'][a][0] == k and c['keys'][a][1:] == defaults[a][1:], (a, c['keys'].get(a))
        doc = json.loads(read_text(kp))
        assert doc['layout:clankshire']['ctrl-alt-q'] == 'clankshire.close-terminal' and 'ctrl-q' not in doc['layout:clankshire']
        assert doc['layout:clankshire']['ctrl-alt-f'] == 'clankshire.focus' and 'ctrl-space' not in doc['layout:clankshire']
        assert doc['global']['ctrl-alt-g'] == {'command': 'layout.switch', 'args': {'name': 'clankshire'}}
        assert 'ctrl-escape' not in doc['global'], doc['global'].get('ctrl-escape')
        assert foreign(doc) == foreign(json.loads(original)), 'foreign entries changed'
        d = e.dump()
        for a, k in new.items():
            if a in d['input']['keys']:
                assert d['input']['keys'][a][0] == k, (a, d['input']['keys'][a])
        assert d['input']['chords']['close_terminal'] == ['ctrl-alt-q'], d['input']['chords']
        # in force at once: back (its new key) closes the settings; walking, pause and help on the new keys
        tap(e, new['back'])
        assert sp(e.dump())['view'] == 'sections'
        tap(e, new['back'])
        d = e.dump()
        assert d['panel'] is None, d['panel']
        e.clankshire('debug:tp:8,4')
        d = resting(e)
        tile = d['player']['tile']
        assert tile == [8, 4], tile
        tap(e, 'w')                                   # old key: nothing
        d = resting(e)
        assert d['player']['tile'] == tile, ('w still walks', d['player']['tile'])
        tap(e, new['up'])
        d = resting(e)
        assert d['player']['tile'] == [tile[0], tile[1] - 1], ('new up key', d['player']['tile'], tile)
        tap(e, 'escape')                              # old back key: no pause menu
        assert e.dump()['panel'] is None
        tap(e, new['back'])
        assert e.dump()['panel']['id'] == 'pause'
        tap(e, new['back'])
        tap(e, 'h')                                   # old help key
        assert e.dump()['panel'] is None
        tap(e, new['help'])
        assert e.dump()['panel']['id'] == 'help'
        tap(e, new['back'])
        assert e.dump()['panel'] is None
        # dialog view: the help on the new key, Ctrl+G no longer; the leave key named from the chord
        e.clankshire('debug:spawn:1:stand:10,4')
        fid = e.wait(lambda: next((f['id'] for f in e.dump()['figures'] if f.get('test')), None), 2, what='test figure')
        e.clankshire('debug:open:dialog:' + fid)
        e.wait(lambda: (lambda d: d if d['panel'] and d['panel'].get('phase') == 'shown' else None)(e.dump()), 3,
               what='dialog shown')
        tap(e, 'ctrl-g')
        assert e.dump()['panel']['box']['help'] is False, 'Ctrl+G still opens the dialog help'
        tap(e, new['dialog_help'])
        assert e.dump()['panel']['box']['help'] is True, 'the new dialog help key does not work'
        tap(e, new['dialog_help'])
        e.clankshire('debug:close')
        e.clankshire('debug:spawn:0')
        e.wait(lambda: (lambda d: d if d['panel'] is None else None)(e.dump()), 2, what='dialog closed')
        # a restart of the world keeps everything
        d = restart_world(e)
        for a, k in new.items():
            if a in d['input']['keys']:
                assert d['input']['keys'][a][0] == k, ('after restart', a, d['input']['keys'][a])
        assert d['input']['chords']['classic'] == ['ctrl-alt-g'], d['input']['chords']
        # reset all: defaults, keys.json as before
        p = open_settings(e)
        assert p['keys_file']['chords'] == {'focus': ['ctrl-alt-f'], 'close_terminal': ['ctrl-alt-q'],
                                            'classic': ['ctrl-alt-g']}, p['keys_file']
        section(e, 'keys')
        row(e, 'reset_all')
        tap(e, 'enter')
        p = wait_file(e, lambda p: p['keys_file']['writes'] >= 1 and p['keys_file']['last'] == 'written', 'reset written')
        assert read_text(kp) == original, 'keys.json differs from before after reset all'
        c = client(e)
        assert 'keys' not in c, c.get('keys')
        d = e.dump()
        assert d['input']['keys']['up'] == ['w', 'up'] and d['input']['chords'] == CLANKSHIRE_CHORDS, d['input']['chords']
        print('      %d Aktionen umbelegt (%d Welt, %d Dialog, 3 Akkorde), zurückgesetzt' % (
            len(new), sum(1 for r in p['rows'] if r.get('scope') == 'world'),
            sum(1 for r in p['rows'] if r.get('scope') == 'dialog')))
        e.clankshire('debug:close')
        no_errors(e, e.dump())
    finally:
        if read_text(kp) != original:
            write_text(kp, original)
        e.clankshire('debug:close')


def test_settings_chord_close_terminal(e):
    # K1: Ctrl+O (a key Claude Code needs: the warning) instead of Ctrl+W, which is a key of the dialog view now
    """Close terminal on Ctrl+O: keys.json holds it (clankshire's other entries and every foreign entry unchanged, even a
    foreign entry in layout:clankshire), the real Ctrl+O closes the terminal over the map, Ctrl+Q no longer; Tab still
    reaches the map after the app reloaded keys.json (the map's own binding, Spec 02 §10); resetting the action
    brings Ctrl+Q back and keys.json byte for byte. With the active test window the new chord is captured with the
    real keys too."""
    kp = keys_path(e)
    original = read_text(kp)
    try:
        # a foreign entry in a clankshire section, written as tools/clankshire install writes the file
        base = json.loads(original)
        base['layout:clankshire']['f9'] = 'app.help'
        base.setdefault('mod:other', {})['ctrl-y'] = 'other.go'
        start_text = json.dumps(base, indent=2, ensure_ascii=False) + '\n'
        write_text(kp, start_text)
        addr, fig = _T.start(e)
        real = _T.active_window(e)
        p = open_settings(e)
        section(e, 'keys')
        row(e, 'close_terminal')
        tap(e, 'enter')
        if real:
            e.wait(lambda: _T.active_window(e), 1)
            wtype_chord(e, ['ctrl'], 'o')                 # through on_key_down (input.js hands it to the capture)
            p = e.wait(lambda: (lambda p: p if p['capture'] is None else None)(sp(e.dump())), 2, what='real Ctrl+O captured')
        else:
            tap(e, 'ctrl-o')
            p = sp(e.dump())
        assert rowof(p, 'close_terminal')['keys'] == ['ctrl-o'], (rowof(p, 'close_terminal'), p['message'])
        assert 'claude' in rowof(p, 'close_terminal')['warn'], rowof(p, 'close_terminal')
        p = wait_file(e, lambda p: p['keys_file']['last'] in ('written', 'error'), 'keys.json written')
        assert p['keys_file']['last'] == 'written', p['keys_file']
        doc = json.loads(read_text(kp))
        lc = doc['layout:clankshire']
        assert lc['ctrl-o'] == 'clankshire.close-terminal' and 'ctrl-q' not in lc, lc
        assert lc['ctrl-shift-w'] == lc['ctrl-shift-x'] == 'clankshire.close-terminal', lc
        assert lc['ctrl-space'] == 'clankshire.focus' and lc['f9'] == 'app.help', lc
        assert doc['mod:other'] == {'ctrl-y': 'other.go'} and doc['mod:clankshire'] == base['mod:clankshire']
        assert foreign(doc) == foreign(base), 'foreign entries changed'
        assert list(lc).index('ctrl-o') == list(base['layout:clankshire']).index('ctrl-q'), list(lc)
        tabs0 = e.dump()['input']['tabs']
        e.clankshire('debug:close')
        _T.back_in_world(e)
        # Tab after the reload of keys.json: clankshire.tab, the map keeps the keyboard (the binding is made again 400
        # and 1500 ms after the write)
        e.wait(lambda: (lambda d: d if d['input']['tab_binds'] >= 3 else None)(e.dump()), 4, what='Tab bound again')
        e.key('Tab')
        d = e.wait(lambda: (lambda d: d if d['input']['tabs'] > tabs0 else None)(e.dump()), 2, what='Tab reached the map')
        time.sleep(0.3)
        d = e.dump()
        assert d['focused'] is True and d['mode'] == 'walk', (d['focused'], d['mode'])
        # the dialog view names the new leave key
        e.clankshire('debug:open:dialog:' + fig)
        e.wait(lambda: (lambda d: d if d['panel'] and d['panel'].get('phase') == 'shown' else None)(e.dump()), 3,
               what='dialog shown')
        e.clankshire('debug:close')
        _T.back_in_world(e)
        if real:
            e.clankshire('key:down:t')
            e.clankshire('key:up:t')
            _T.wait_terminal(e, addr, 'world')
            e.wait(lambda: _T.active_window(e), 1)
            time.sleep(e.WAIT_TERMINAL)
            wtype_chord(e, ['ctrl'], 'q')                 # old chord: goes to the shell now, the terminal stays
            time.sleep(0.4)
            d = e.dump()
            assert d['mode'] == 'terminal' and d['overlay'], ('ctrl-q still closes', d['mode'])
            wtype_chord(e, ['ctrl'], 'o')
            _T.back_in_world(e)
        # reset the action: Ctrl+Q again, keys.json as it was
        open_settings(e)
        section(e, 'keys')
        row(e, 'close_terminal')
        q = sp(e.dump())
        for _ in range(len(rowof(q, 'close_terminal')['keys']) + 1):
            tap(e, 'right')                               # the "↺" slot
        tap(e, 'enter')
        p = wait_file(e, lambda p: p['keys_file']['last'] == 'written' and rowof(p, 'close_terminal')['keys'] == ['ctrl-q'],
                      'reset written')
        assert read_text(kp) == start_text, 'keys.json not byte-equal after the reset'
        e.clankshire('debug:close')
        if real:
            _T.back_in_world(e)
            e.clankshire('key:down:t')
            e.clankshire('key:up:t')
            _T.wait_terminal(e, addr, 'world')
            e.wait(lambda: _T.active_window(e), 1)
            _T.close_by(e, 'ctrl-q')
            _T.back_in_world(e)
        print('      Ctrl+O in keys.json%s, Tab nach dem Neuladen: tabs %d, zurückgesetzt byte-gleich' % (
            ' und echt wirksam' if real else ' (echte Tasten übersprungen: Fenster nicht aktiv)', d['input']['tabs']))
        no_errors(e, e.dump())
    finally:
        _T.close_overlays(e)
        write_text(kp, original)
        e.clankshire('debug:close')


def test_settings_conflicts_and_rules(e):
    """A key another action has: a warning with the other action and a swap on Enter (Esc cancels); Esc for an
    action of the dialog view is rejected, so are single letters for the dialog view and chords, and Ctrl for the
    world; removing a key and resetting an action."""
    kp = keys_path(e)
    original = read_text(kp)
    try:
        e.fresh('testfeld', client=dict(GRID))
        open_settings(e)
        section(e, 'keys')
        # interact on W (walk up has it): conflict, Esc cancels
        p = capture(e, 'interact', 'w')
        assert p['pending'] and p['pending']['other'] == 'up' and p['message']['code'] == 'conflict', p['message']
        tap(e, 'escape')
        p = sp(e.dump())
        assert p['pending'] is None and rowof(p, 'interact')['keys'] == ['e', 'enter'], rowof(p, 'interact')
        # again, Enter swaps: interact W, up E
        p = capture(e, 'interact', 'w')
        tap(e, 'enter')
        p = sp(e.dump())
        assert rowof(p, 'interact')['keys'] == ['w', 'enter'] and rowof(p, 'up')['keys'] == ['e', 'up'], p['rows'][:6]
        assert p['message']['code'] == 'swapped', p['message']
        c = client(e)
        assert c['keys']['interact'] == ['w', 'enter'] and c['keys']['up'] == ['e', 'up'], c.get('keys')
        assert e.dump()['input']['keys']['up'] == ['e', 'up']
        # dialog view: Esc rejected, a letter rejected, Ctrl+F of another dialog action: swap offered
        for key, code in (('escape', 'esc_dialog'), ('q', 'letter'), ('shift-q', 'letter')):
            p = capture(e, 'dialog_send', key)
            assert p['message']['code'] == code and rowof(p, 'dialog_send')['keys'] == ['enter'], (key, p['message'])
        p = capture(e, 'dialog_send', 'ctrl-f')
        assert p['pending'] and p['pending']['other'] == 'dialog_page_down', p['pending']
        tap(e, 'escape')
        # a chord on a single letter or without a modifier, a world key with Ctrl: rejected
        for rid, key, code in (('focus', 'q', 'letter'), ('focus', 'f5', 'needs_mod'), ('chronicle', 'ctrl-y', 'no_mods'),
                               ('focus', 'ctrl-shift-w', 'fixed')):
            p = capture(e, rid, key)
            assert p['message']['code'] == code, (rid, key, p['message'])
        assert rowof(p, 'focus')['keys'] == ['ctrl-space'], rowof(p, 'focus')
        # a chord Hyprland binds (hyprctl binds -j, read on opening): set, with a warning; then reset
        assert p['hypr']['state'] == 'ok' and p['hypr']['count'] > 0, p['hypr']
        hk = next((k for k in p['hypr']['keys'] if k.startswith('super-') and len(k.split('-')) == 2), None)
        if hk:
            p = capture(e, 'focus', hk)
            assert rowof(p, 'focus')['keys'] == [hk] and 'hypr' in rowof(p, 'focus')['warn'], (hk, rowof(p, 'focus'))
            assert p['message']['kind'] == 'warn', p['message']
            q = sp(e.dump())
            for _ in range(len(rowof(q, 'focus')['keys']) + 1):
                tap(e, 'right')
            tap(e, 'enter')
            p = wait_file(e, lambda p: rowof(p, 'focus')['keys'] == ['ctrl-space'] and p['keys_file']['last'] == 'written',
                          'focus reset')
        # a chord on a key of the dialog view: swap offered (keys.json would eat it)
        p = capture(e, 'focus', 'ctrl-t')
        assert p['pending'] and p['pending']['other'] == 'dialog_terminal', p['pending']
        tap(e, 'escape')
        # add a second key to chronicle (slot after the keys), remove it with Del, reset interact and up
        p = capture(e, 'chronicle', 'j', slot=1)
        assert rowof(p, 'chronicle')['keys'] == ['k', 'j'], rowof(p, 'chronicle')
        assert sp(e.dump())['slot'] == 1
        tap(e, 'delete')
        assert rowof(sp(e.dump()), 'chronicle')['keys'] == ['k']
        for rid in ('interact', 'up'):
            row(e, rid)
            q = sp(e.dump())
            for _ in range(len(rowof(q, rid)['keys']) + 1):
                tap(e, 'right')
            tap(e, 'enter')
        p = sp(e.dump())
        assert rowof(p, 'interact')['keys'] == ['e', 'enter'] and rowof(p, 'up')['keys'] == ['w', 'up'], p['rows'][:6]
        time.sleep(0.3)
        c = client(e)
        assert not c.get('keys'), c.get('keys')
        assert read_text(kp) == original, 'keys.json changed without a chord change'
        e.clankshire('debug:close')
        no_errors(e, e.dump())
    finally:
        if read_text(kp) != original:
            write_text(kp, original)
        e.clankshire('debug:close')


def change(e, rid, key='enter'):
    row(e, rid)
    tap(e, key)
    return rowof(sp(e.dump()), rid)


def test_settings_take_effect_and_stay(e):
    """Language, movement mode, rest spot (and its times), sitting, zoom, animations, default theme, own character,
    sound and music take effect at once (dump) and are in client.json; a restart of the world keeps them."""
    e.write_state('world.json', {'format': 1, 'projects': {}})
    d, _ = e.fresh(LAGER, client={'format': 1, 'music_on': None})   # E4: the default (on) is toggled below; no theme music: no player
    assert d['lang'] == 'en' and d['player']['movement'] == 'free', (d['lang'], d['player']['movement'])
    open_settings(e)
    section(e, 'language')
    r = change(e, 'lang')
    d = e.dump()
    assert r['value'] == 'de' and d['lang'] == 'de', (r, d['lang'])
    assert sp(d)['title'] == 'Einstellungen', sp(d)['title']
    tap(e, 'escape')
    section(e, 'movement')
    r = change(e, 'movement')
    assert r['value'] == 'corner' and e.dump()['player']['movement'] == 'corner', r
    r = change(e, 'rest')
    assert r['value'] == 'free' and e.dump()['player']['drift']['after_s'] == 0, r
    r = change(e, 'rest')
    assert r['value'] == 'tile' and e.dump()['player']['drift']['after_s'] == 5, r
    r = change(e, 'drift_after', 'right')
    assert r['value'] == 6 and e.dump()['player']['drift']['after_s'] == 6, r
    r = change(e, 'drift_s', 'left')
    assert r['value'] == 8, r
    r = change(e, 'sit_after', 'left')
    assert r['value'] == 5, r
    r = change(e, 'movement', 'left')
    assert r['value'] == 'free', r
    r = change(e, 'movement', 'right')
    assert r['value'] == 'corner', r
    tap(e, 'escape')
    section(e, 'display')
    r = change(e, 'n')
    assert r['value'] == 2 and e.dump()['n'] == 2, (r, e.dump()['n'])
    r = change(e, 'n')
    assert r['value'] == 3 and e.dump()['n'] == 3, (r, e.dump()['n'])
    r = change(e, 'animations')
    d = e.wait(lambda: (lambda d: d if d['timers']['anim'] is False else None)(e.dump()), 2, what='animation timer off')
    # N1: On / Pause when hidden (default) / Off; one step from the default is Off, saved as false
    assert r['value'] == 'off' and d['settings']['animations'] is False, r
    r = change(e, 'char')
    d = e.dump()
    assert r['value'] and d['player']['char'] == r['value'], (r, d['player']['char'])
    char = r['value']
    named = False
    if e.window_active() or e.focus_window():
        # the player name in the text field (real keys: the field takes them, they do not move the menu)
        r = change(e, 'name')
        p = sp(e.dump())
        assert p['editing'], p
        time.sleep(0.1)
        e.guard()
        subprocess.run(['wtype', 'Lau Ü'], env=e.env, check=True)
        e.key('Return')
        p = e.wait(lambda: (lambda p: p if not p['editing'] else None)(sp(e.dump())), 2, what='name saved')
        assert rowof(p, 'name')['value'] == 'Lau Ü' and p['item'] == 'name', (rowof(p, 'name'), p['item'])
        assert e.wait(lambda: client(e).get('name') == 'Lau Ü', 2, what='client.json name')
        named = True
    r = change(e, 'theme')
    d = e.wait(lambda: (lambda d: d if d['theme'] == r['value'] else None)(e.dump()), 2, what='theme switched')
    theme = r['value']
    assert theme != LAGER, r
    tap(e, 'escape')
    section(e, 'sound')
    for rid in ('sounds_on', 'music_on', 'notice_reminder'):
        r = change(e, rid)
        assert r['value'] is False, r
    r = change(e, 'sounds_volume', 'left')
    assert r['value'] == 70, r
    r = change(e, 'music_volume', 'right')
    assert r['value'] == 70, r
    time.sleep(0.3)
    c = client(e)
    want = {'lang': 'de', 'movement': 'corner', 'free_drift_after_s': 6, 'free_drift_s': 8, 'sit_after_s': 5, 'n': 3,
            'animations': False, 'char': char, 'theme': theme, 'sounds_on': False, 'music_on': False,
            'sounds_volume': 70, 'music_volume': 70, 'notice_reminder': False}
    assert {k: c.get(k) for k in want} == want, c
    e.clankshire('debug:close')
    d = restart_world(e)
    assert d['lang'] == 'de' and d['player']['movement'] == 'corner' and d['n'] == 3, (d['lang'], d['n'])
    assert d['player']['drift']['after_s'] == 6 and d['settings']['animations'] is False and d['theme'] == theme, d['player']['drift']
    assert d['timers']['anim'] is False, d['timers']
    print('      sofort und nach Neustart: de, corner, Hingleiten 6 s, n 3, Animationen aus, Theme %s, Figur %s, %s' % (
        theme, char, 'Name per echter Tastatur' if named else 'Name übersprungen (Fenster nicht aktiv)'))
    no_errors(e, d)


def panel_box(e, color, path):
    """The panel's frame [x0, y0, x1, y1] in a screenshot (device pixels): the longest horizontal run of pixels in the
    border colour is its top edge (the map has no run that long), the run down from its left end its left edge."""
    e.shot(path)
    im = Img.load(path)
    want = col(color)[:3]
    px = lambda x, y: tuple(im.p[y * im.w + x][:3]) == want
    best = (0, 0, 0)                                   # length, x, y
    for y in range(im.h):
        x = 0
        while x < im.w:
            if px(x, y):
                x0 = x
                while x < im.w and px(x, y):
                    x += 1
                if x - x0 > best[0]:
                    best = (x - x0, x0, y)
            else:
                x += 1
    n, x0, y0 = best
    assert n > 50, 'no frame in %s (longest run %d)' % (color, n)
    y1 = y0
    while y1 + 1 < im.h and px(x0, y1 + 1):
        y1 += 1
    return [x0, y0, x0 + n - 1, y1], im.w, im.h


def test_settings_width_and_wrap(e):
    """The pause menu (long line below the list: Rest spot with Movement not Free, both languages) and the settings
    have a fixed width at most their maximum and never wider than the window; the long line wraps inside: the panel's
    border is exactly that wide and inside the window."""
    out = os.path.join(e.dev_dir, 'm1-shots')
    os.makedirs(out, exist_ok=True)
    seen = []
    for lang in ('en', 'de'):
        d, _ = e.fresh(LAGER, client={'format': 1, 'lang': lang, 'movement': 'grid', 'free_drift_after_s': 5})
        theme = e.manifest_raw()['themes'][d['theme']]
        border = theme['ui']['colors']['panel_border']
        tap(e, 'escape')
        tap(e, 'down')
        tap(e, 'down')
        d = e.dump()
        p = d['panel']
        assert p['id'] == 'pause' and p['item'] == 'rest' and len(p['hint']) > 80, p
        N = d['n']
        time.sleep(0.3)
        box, w, h = panel_box(e, border, os.path.join(out, 'pause-%s.png' % lang))
        width = box[2] - box[0] + 1
        assert abs(width - p['width'] * N) <= N, ('pause width', width, p['width'], N)
        assert box[0] > 0 and box[2] < w - 1 and box[1] > 0 and box[3] < h - 1, ('pause outside the window', box, w, h)
        assert p['width'] <= 240, p['width']
        seen.append('%s Pause %d zp (%d px)' % (lang, p['width'], width))
        # the settings from the pause menu, keys section with a long line (warning of close_terminal)
        tap(e, 'down')
        tap(e, 'enter')
        section(e, 'keys')
        row(e, 'close_terminal')
        time.sleep(0.3)
        p = sp(e.dump())
        box, w, h = panel_box(e, border, os.path.join(out, 'settings-%s.png' % lang))
        width = box[2] - box[0] + 1
        assert abs(width - p['width'] * N) <= N, ('settings width', width, p['width'], N)
        assert box[0] > 0 and box[2] < w - 1 and box[1] > 0 and box[3] < h - 1, ('settings outside the window', box, w, h)
        seen.append('%s Einstellungen %d zp' % (lang, p['width']))
        e.clankshire('debug:close')
    print('      ' + ', '.join(seen))
    no_errors(e, e.dump())


def reset_row(e, rid):
    row(e, rid)
    q = sp(e.dump())
    for _ in range(len(rowof(q, rid)['keys']) + 1 - q['slot']):
        tap(e, 'right')                                   # the "↺" slot
    tap(e, 'enter')
    return sp(e.dump())


def test_settings_menu_keeps_its_ways_out(e):
    """The menu never takes away its own ways out: the last key of back, interact, up and down cannot be removed or
    swapped away; Enter, Esc and the arrows always work in the settings; the hints of the pause menu and the
    settings name the current keys (back on Q: "Q")."""
    kp = keys_path(e)
    original = read_text(kp)
    try:
        e.fresh('testfeld', client=dict(GRID))
        open_settings(e)
        section(e, 'keys')
        # back has one key: Del rejected
        row(e, 'back')
        tap(e, 'delete')
        p = sp(e.dump())
        assert p['message']['code'] == 'required' and rowof(p, 'back')['keys'] == ['escape'], (p['message'], rowof(p, 'back'))
        # interact: the first of two keys may go, the last not
        row(e, 'interact')
        tap(e, 'delete')
        tap(e, 'delete')
        p = sp(e.dump())
        assert rowof(p, 'interact')['keys'] == ['enter'] and p['message']['code'] == 'required', (rowof(p, 'interact'), p['message'])
        # back on Q (slot 0 replaced): Q and the raw Esc both go back to the sections; the hint says Q
        p = capture(e, 'back', 'q')
        assert rowof(p, 'back')['keys'] == ['q'], (rowof(p, 'back'), p['message'])
        assert p['hint_keys']['back'] == 'Q', p['hint_keys']
        tap(e, 'escape')
        assert sp(e.dump())['view'] == 'sections', 'raw Esc does not go back'
        section(e, 'keys')
        tap(e, 'q')
        assert sp(e.dump())['view'] == 'sections', 'Q does not go back'
        section(e, 'keys')
        # interact: a third key Q taken from back by a swap would leave back without a key: rejected
        p = capture(e, 'interact', 'q', slot=1)
        assert p['pending'] and p['pending']['other'] == 'back', p['pending']
        tap(e, 'enter')
        p = sp(e.dump())
        assert p['message']['code'] == 'required' and rowof(p, 'back')['keys'] == ['q'], (p['message'], rowof(p, 'back'))
        assert rowof(p, 'interact')['keys'] == ['enter'], rowof(p, 'interact')
        # up and down without arrows: the hint names W/S; the raw arrows still move in the menu
        row(e, 'up')
        tap(e, 'right')
        tap(e, 'delete')
        p = sp(e.dump())
        assert rowof(p, 'up')['keys'] == ['w'], rowof(p, 'up')
        assert p['hint_keys']['updown'] == 'W/↓', p['hint_keys']
        assert e.dump()['input']['keys']['up'] == ['w']
        sel = p['sel']
        tap(e, 'up')
        assert sp(e.dump())['sel'] == sel - 1, 'raw arrow up does not move'
        # the pause menu names Q for back, the world opens it with Q, not with Esc
        e.clankshire('debug:close')
        tap(e, 'escape')
        assert e.dump()['panel'] is None, e.dump()['panel']
        tap(e, 'q')
        d = e.dump()
        assert d['panel'] and d['panel']['id'] == 'pause', d['panel']
        assert d['panel']['hint_keys'] == {'updown': 'W/↓', 'interact': 'Enter', 'back': 'Q'}, d['panel']['hint_keys']
        e.clankshire('debug:close')
        # reset all: through the raw keys even though back is Q (Enter on the first row)
        open_settings(e)
        section(e, 'keys')
        row(e, 'reset_all')
        tap(e, 'enter')
        p = sp(e.dump())
        assert rowof(p, 'back')['keys'] == ['escape'] and rowof(p, 'interact')['keys'] == ['e', 'enter'], p['rows'][:8]
        assert p['hint_keys'] == {'updown': '↑↓', 'interact': 'Enter', 'back': 'Esc'}, p['hint_keys']
        p = wait_file(e, lambda p: p['keys_file']['last'] in ('written', 'unchanged', 'error'), 'reset all written')
        assert p['keys_file']['last'] in ('written', 'unchanged'), p['keys_file']
        time.sleep(0.3)
        assert not client(e).get('keys'), client(e).get('keys')
        assert read_text(kp) == original, 'keys.json changed by reset all'
        e.clankshire('debug:close')
        no_errors(e, e.dump())
    finally:
        if read_text(kp) != original:
            write_text(kp, original)
        e.clankshire('debug:close')


def test_settings_chords_leave_foreign_entries(e):
    """keys.json: a chord on a key a foreign entry holds in its section is rejected (classic on Ctrl+Shift+T: Herdr's
    tab.new); other clankshire.* entries (a user's own) and the file's formatting stay byte for byte through a change and
    a reset; with no chord left for close_terminal the dialog view names the fixed Ctrl+Shift+W."""
    kp = keys_path(e)
    original = read_text(kp)
    try:
        base = json.loads(original)
        base['global']['f8'] = 'clankshire.focus'
        base['layout:clankshire']['ctrl-y'] = 'app.user'
        base['mod:other'] = {'ctrl-y': 'other.go'}
        # hand-formatted: one line per section
        start_text = '{' + ',\n '.join('%s: %s' % (json.dumps(k), json.dumps(v, ensure_ascii=False))
                                       for k, v in base.items()) + '}\n'
        write_text(kp, start_text)
        e.fresh('testfeld', client=dict(GRID))
        p = open_settings(e)
        assert p['keys_file']['state'] == 'ok', p['keys_file']
        section(e, 'keys')
        for rid, key, holder in (('classic', 'ctrl-shift-t', 'tab.new'), ('close_terminal', 'ctrl-y', 'app.user')):
            p = capture(e, rid, key)
            assert p['message']['code'] == 'taken' and holder in p['message']['text'], (rid, p['message'])
        assert rowof(p, 'classic')['keys'] == ['ctrl-escape'] and rowof(p, 'close_terminal')['keys'] == ['ctrl-q']
        assert read_text(kp) == start_text, 'keys.json changed by a rejected chord'
        # close_terminal on Ctrl+O: only that entry changes in the text
        p = capture(e, 'close_terminal', 'ctrl-o')
        p = wait_file(e, lambda p: p['keys_file']['last'] in ('written', 'error'), 'keys.json written')
        assert p['keys_file']['last'] == 'written', p['keys_file']
        text = read_text(kp)
        assert text == start_text.replace('"ctrl-q": "clankshire.close-terminal"', '"ctrl-o": "clankshire.close-terminal"'), text
        # reset: the file byte for byte as it was
        reset_row(e, 'close_terminal')
        wait_file(e, lambda p: rowof(p, 'close_terminal')['keys'] == ['ctrl-q'] and p['keys_file']['writes'] >= 2,
                  'reset written')
        assert read_text(kp) == start_text, 'keys.json not byte-equal after the reset'
        # no chord left: written, the dialog view names Ctrl+Shift+W
        row(e, 'close_terminal')
        for _ in range(3):
            if sp(e.dump())['slot'] == 0:
                break
            tap(e, 'right')                               # from "↺" round to the key
        tap(e, 'delete')
        p = wait_file(e, lambda p: rowof(p, 'close_terminal')['keys'] == [] and p['keys_file']['writes'] >= 3, 'removed')
        doc = json.loads(read_text(kp))
        assert 'ctrl-q' not in doc['layout:clankshire'] and doc['layout:clankshire']['ctrl-shift-w'] == 'clankshire.close-terminal'
        assert doc['global']['f8'] == 'clankshire.focus' and doc['layout:clankshire']['ctrl-y'] == 'app.user'
        e.clankshire('debug:close')
        e.clankshire('debug:spawn:1:stand:10,4')
        fid = e.wait(lambda: next((f['id'] for f in e.dump()['figures'] if f.get('test')), None), 2, what='test figure')
        e.clankshire('debug:open:dialog:' + fid)
        d = e.wait(lambda: (lambda d: d if d['panel'] and d['panel'].get('phase') == 'shown' else None)(e.dump()), 3,
                   what='dialog shown')
        assert d['input']['chords']['close_terminal'] == [], d['input']['chords']
        hint = (d['panel'].get('layout') or {}).get('hint') or ''
        assert 'Ctrl+Shift+W' in hint and 'Ctrl+Q' not in hint, hint
        e.clankshire('debug:close')
        e.clankshire('debug:spawn:0')
        # reset again: Ctrl+Q back (at the end of its section now), every other entry as it was
        open_settings(e)
        section(e, 'keys')
        reset_row(e, 'close_terminal')
        wait_file(e, lambda p: rowof(p, 'close_terminal')['keys'] == ['ctrl-q'] and p['keys_file']['last'] == 'written',
                  'reset written')
        assert json.loads(read_text(kp)) == json.loads(start_text), 'keys.json content differs after the reset'
        print('      abgewiesen: Ctrl+Shift+T (tab.new), Ctrl+Y (app.user); Text byte-gleich nach Zurücksetzen; '
              'Hinweis ohne Akkord: %s' % hint)
        e.clankshire('debug:close')
        no_errors(e, e.dump())
    finally:
        e.clankshire('debug:close')
        e.clankshire('debug:spawn:0')
        write_text(kp, original)
