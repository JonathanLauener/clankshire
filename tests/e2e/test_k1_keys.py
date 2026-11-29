"""K1 acceptance in the app: the default keys for the user's split keyboard (plan/prompts/K1-tasten.md, Spec 04 §1,
§5). With the defaults the settings menu shows no warning for any key (keys.json of the instance as `tools/clankshire
install` wrote it, Hyprland's bindings read live), the warnings themselves stay visible; the new keys work: Z and U
answer a notice like 1 and 2, Ctrl+W/Ctrl+S choose in the dialog view, Ctrl+R/Ctrl+F page, Ctrl+G is its help; with the
active test window the real Ctrl+Esc switches to the classic view and back and Ctrl+G no longer does.
Alt+Enter is a second new line in the dialog view; the dialog's Ctrl keys also come through the map handle (key:down:ctrl-x
carries Ctrl like a real press there); the help names both keys of an action with "or".
Dump fields: panel (settings: rows, keys_file, hypr; dialog: box, bubble; help: labels, keys), input.keys, input.chords,
systems.notices, fake_log."""
import importlib.util
import json
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    spec = importlib.util.spec_from_file_location('e2e_k1_' + name, os.path.join(HERE, name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_S = _load('test_settings')
_D = _load('test_dialog')
_N = _load('test_notice')

GRID = {'format': 1, 'movement': 'grid', 'sit_after_s': 0, 'free_drift_after_s': 0}
CHORDS = {'focus': ['ctrl-space'], 'close_terminal': ['ctrl-q'], 'classic': ['ctrl-escape']}
PANEL = {'project_new': ['n'], 'project_change': ['u']}     # C4: N/U of the project list (pure/keys.js PANEL_KEYS)
# Spec 04 §1/§5 after K1: every default (world and menus, dialog view)
WORLD = {
    'up': ['w', 'up'], 'down': ['s', 'down'], 'left': ['a', 'left'], 'right': ['d', 'right'], 'run': ['shift'],
    'interact': ['e', 'enter'], 'terminal': ['t'], 'teleport': ['g'],
    'answer1': ['1', 'z'], 'answer2': ['2', 'u'], 'answer3': ['3', 'i'], 'next_notice': ['n'], 'waypoint': ['r'],
    'mark_read': ['x'], 'overview': ['m'], 'filter': ['f'], 'search': ['-', '/'], 'commands': ['o'],
    'projects': ['p'], 'chronicle': ['k'], 'shell': ['c'], 'help': ['h'], 'back': ['escape'],
}
DIALOG = {
    'dialog_send': ['enter'], 'dialog_newline': ['shift-enter', 'alt-enter'], 'dialog_page_up': ['ctrl-r'],
    'dialog_page_down': ['ctrl-f'], 'dialog_up': ['up', 'ctrl-w'], 'dialog_down': ['down', 'ctrl-s'],
    'dialog_terminal': ['ctrl-t'], 'dialog_help': ['ctrl-g'], 'dialog_menu': ['tab'],
}


def test_k1_defaults_without_warnings(e):
    """Every default of the key list: as Spec 04 §1/§5 says, and not one warning in the settings menu (Claude Code
    and the shell, the dialog's text field, Herdr's keys.json, Hyprland). keys.json holds the new chords and none of the
    old Ctrl+G; a chord on a key Claude Code needs still warns (the warnings stay)."""
    kp = _S.keys_path(e)
    original = _S.read_text(kp)
    try:
        d, _ = e.fresh('testfeld', client=dict(GRID))
        assert {a: d['input']['keys'][a] for a in WORLD} == WORLD, d['input']['keys']
        assert d['input']['chords'] == CHORDS, d['input']['chords']
        doc = json.loads(original)
        clankshire = _S.clankshire_entries(doc)
        assert sorted(clankshire['global']) == ['ctrl-escape'], clankshire
        assert 'ctrl-g' not in clankshire['layout:clankshire'] and 'ctrl-escape' in clankshire['layout:clankshire'], clankshire
        p = _S.open_settings(e)
        assert p['keys_file']['state'] == 'ok' and p['keys_file']['chords'] == CHORDS, p['keys_file']
        assert p['hypr']['state'] == 'ok' and p['hypr']['count'] > 0, p['hypr']
        _S.section(e, 'keys')
        p = _S.sp(e.dump())
        rows = [r for r in p['rows'] if r['id'] != 'reset_all']
        want = dict(WORLD, **PANEL, **DIALOG, **CHORDS)
        assert {r['id']: r['keys'] for r in rows} == want, {r['id']: r['keys'] for r in rows}
        warned = {r['id']: r['warn'] for r in rows if r['warn']}
        assert warned == {}, 'defaults with a warning: %r' % warned
        # the warnings are still shown: classic on Ctrl+O warns (Claude Code's transcript); then reset
        q = _S.capture(e, 'classic', 'ctrl-o')
        assert _S.rowof(q, 'classic')['keys'] == ['ctrl-o'] and 'claude' in _S.rowof(q, 'classic')['warn'], _S.rowof(q, 'classic')
        assert q['message']['kind'] == 'warn', q['message']
        _S.reset_row(e, 'classic')
        q = _S.wait_file(e, lambda p: _S.rowof(p, 'classic')['keys'] == ['ctrl-escape'] and p['keys_file']['writes'] >= 2,
                         'classic reset')
        assert _S.read_text(kp) == original, 'keys.json not byte-equal after the reset'
        print('      %d Aktionen, keine Warnung; Hyprland %d Bindungen gelesen' % (len(rows), p['hypr']['count']))
        e.clankshire('debug:close')
        _S.no_errors(e, e.dump())
    finally:
        if _S.read_text(kp) != original:
            _S.write_text(kp, original)
        e.clankshire('debug:close')


def test_k1_answers_on_the_base_layer(e):
    """Z answers Yes like 1 (enter to the top agent), U answers No like 2 (esc), without the digit layer."""
    _N.start(e)
    _N.load(e, 'blocked', 4)
    _N.step(e, 20000)
    _N.wait_n(e, lambda s, d: len(s['list']) == 4, what='four notices')
    time.sleep(_N.FRESH)
    n0 = _N.fake_n(e)
    e.clankshire('key:down:z')
    e.clankshire('key:up:z')
    d = _N.wait_n(e, lambda s, d: _N.by_agent(s)['t1']['state'] == 'sent', what='sent with Z')
    assert _N.keys_sent(d, n0) == [('t1', ['enter'])], _N.keys_sent(d, n0)
    _N.load(e, 'blocked', 4)
    _N.step(e, 20000)
    _N.wait_n(e, lambda s, d: len(s['list']) == 4, what='four notices again')
    time.sleep(_N.FRESH)
    n0 = _N.fake_n(e)
    e.clankshire('key:down:u')
    e.clankshire('key:up:u')
    d = e.wait(lambda: (lambda d: d if _N.keys_sent(d, n0) else None)(e.dump()), 3, what='No with U')
    assert _N.keys_sent(d, n0) == [('t1', ['esc'])], _N.keys_sent(d, n0)
    _N.no_errors(e, d)


def test_k1_dialog_keys(e):
    """Dialog view: Ctrl+S/Ctrl+W move the menu's selection like the arrows, Ctrl+F/Ctrl+R page on and back, Ctrl+G
    shows the help (it names the new keys, no F1, no PgUp/PgDn); the old PgDn and F1 do nothing."""
    _D.start(e)
    d = _D.load(e, 'dialog-states', 5)
    mira = _D.fig_of(d, 't1')['id']
    _D.open_dialog(e, mira)
    e.clankshire('tab')
    p = _D.panel(e.dump())
    assert p['box']['mode'] == 'menu' and p['box']['sel'] == 0, p['box']
    e.clankshire('key:down:ctrl-s')
    assert _D.panel(e.dump())['box']['sel'] == 1, _D.panel(e.dump())['box']
    e.clankshire('key:down:ctrl-w')
    assert _D.panel(e.dump())['box']['sel'] == 0, _D.panel(e.dump())['box']
    e.clankshire('tab')
    e.clankshire('key:down:pagedown')
    e.clankshire('key:down:f1')
    p = _D.panel(e.dump())
    assert p['box']['mode'] == 'text' and p['bubble']['mode'] != 'help', (p['box'], p['bubble']['mode'])
    e.clankshire('key:down:ctrl-g')
    p = _D.panel(e.dump())
    assert p['bubble']['mode'] == 'help', p['bubble']
    lines = p['bubble']['lines']
    for k in ('Ctrl+R Ctrl+F', '↑ ↓ / Ctrl+W Ctrl+S', 'Ctrl+T', 'Ctrl+G', 'Ctrl+Q'):
        assert any(k in l for l in lines), (k, lines)
    assert not any(x in l for l in lines for x in ('F1', 'PgUp', 'PgDn')), lines
    e.clankshire('key:down:ctrl-g')
    _D.close_dialog(e)
    # paging: Till's long reply
    d = e.dump()
    till = _D.fig_of(d, 't4')['id']
    p = _D.panel(_D.open_dialog(e, till))
    assert p['bubble']['pages'] > 1, p['bubble']
    page0, entry0 = p['bubble']['page'], p['bubble']['entry']
    e.clankshire('key:down:ctrl-r')
    p = _D.panel(e.dump())
    assert (p['bubble']['entry'], p['bubble']['page']) != (entry0, page0), ('Ctrl+R pages back', p['bubble'])
    e.clankshire('key:down:ctrl-f')
    p = _D.panel(e.dump())
    assert (p['bubble']['entry'], p['bubble']['page']) == (entry0, page0), ('Ctrl+F pages on', p['bubble'])
    _D.close_dialog(e)
    _D.no_errors(e, e.dump())


def test_k1_help_rows(e):
    """The help (H) names both keys of an action, apart by a word, not by " / " (the search's second key is "/"):
    search "- or /", answers "1 2 3 or Z U I", in German with "oder"."""
    e.fresh('testfeld', client=dict(GRID))
    e.clankshire('key:down:h')
    e.clankshire('key:up:h')
    p = e.wait(lambda: (lambda d: d['panel'] if d['panel'] and d['panel']['id'] == 'help' else None)(e.dump()), 2,
               what='help open')
    rows = dict(zip(p['labels'], p['keys']))
    assert rows['Quick search'] == '- or /', rows
    assert rows['Answer a notice'] == '1 2 3 or Z U I', rows
    assert rows['Walk'] == 'W A S D or ↑ ← ↓ →', rows
    assert not any(' / ' in k for k in p['keys']), p['keys']
    e.clankshire('debug:close')
    d, _ = e.fresh('testfeld', client=dict(GRID, lang='de'))
    e.clankshire('key:down:h')
    e.clankshire('key:up:h')
    p = e.wait(lambda: (lambda d: d['panel'] if d['panel'] and d['panel']['id'] == 'help' else None)(e.dump()), 2,
               what='Hilfe offen')
    assert '- oder /' in p['keys'], p['keys']
    e.clankshire('debug:close')
    _S.no_errors(e, e.dump())


def test_k1_dialog_newline_real_keys(e):
    """Real keys (only with the active test window): Alt+Enter starts a new line in the dialog view like
    Shift+Enter (Shift and Enter lie both under the right thumb), and nothing of it reaches the text field."""
    _D.start(e)
    d = _D.load(e, 'dialog-states', 5)
    till = _D.fig_of(d, 't4')['id']
    _D.open_dialog(e, till)
    if not _D.active_window(e):
        _D.close_dialog(e)
        e.skip('test window not active: Alt+Enter not checked with real keys')
    e.wait(lambda: (lambda d: d if _D.panel(d)['input_focused'] else None)(e.dump()), 1.5, what='text field focused')
    _D.wtype(e, 'eins')
    _D.wtype(e, '-M', 'alt', '-k', 'Return', '-m', 'alt')
    _D.wtype(e, 'zwei')
    p = _D.panel(e.wait(lambda: (lambda d: d if _D.panel(d)['box']['text'] == 'zwei' else None)(e.dump()), 2,
                        what='typed after Alt+Enter'))
    assert p['box']['lines'] == ['eins'], p['box']
    _D.wtype(e, '-M', 'shift', '-k', 'Return', '-m', 'shift')
    _D.wtype(e, 'drei')
    p = _D.panel(e.wait(lambda: (lambda d: d if _D.panel(d)['box']['text'] == 'drei' else None)(e.dump()), 2,
                        what='typed after Shift+Enter'))
    assert p['box']['lines'] == ['eins', 'zwei'], p['box']
    d = e.dump()
    assert not [x for x in d['fake_log'] or [] if x['verb'] == 'send'], 'a new line sent something'
    _D.close_dialog(e)
    _D.no_errors(e, e.dump())


def _layout(e):
    return e.status().get('layout')


def test_k1_classic_chord_real_keys(e):
    """Real keys (only with the active test window): Ctrl+Esc switches the world to the classic view (layout:clankshire)
    and back (global), without opening the pause menu; Ctrl+G no longer switches."""
    e.fresh('testfeld', client=dict(GRID))
    if not _D.active_window(e):
        e.skip('test window not active: the classic chord is not checked with real keys')
    e.wait_focused()
    _S.wtype_chord(e, ['ctrl'], 'g')
    time.sleep(0.4)
    assert _layout(e) == 'clankshire', 'Ctrl+G still switches: %s' % _layout(e)
    d = e.dump()
    assert d['panel'] is None, d['panel']
    e.wait(lambda: _D.active_window(e), 1)
    _S.wtype_chord(e, ['ctrl'], 'Escape')
    e.wait(lambda: _layout(e) == 'main', 3, what='Ctrl+Esc: classic view')
    time.sleep(0.3)
    e.wait(lambda: _D.active_window(e), 1)
    _S.wtype_chord(e, ['ctrl'], 'Escape')
    e.wait(lambda: _layout(e) == 'clankshire', 3, what='Ctrl+Esc: back to the world')
    d = e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.5)), 5,
               interval=0.05, what='world ready')
    time.sleep(0.5)
    d = e.dump()
    assert d['panel'] is None, ('the Esc of the chord opened a panel', d['panel'])
    print('      Ctrl+Esc hin und zurück, Ctrl+G ohne Wirkung')
    _S.no_errors(e, d)
