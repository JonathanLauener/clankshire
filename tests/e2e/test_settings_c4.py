"""C4 acceptance in the app (plan/prompts/C4-alltag.md): settings of the section World, N/U of the project list in the
key menu, the help's pages, the classic view and back, and every disturbance of point 8 (broken client.json, a missing
project map, an unknown character, hc missing, the core not answering, a missing or broken manifest.json) gives a
message instead of an empty window.

Keys come from outside (clankshire.key:down|up) like in test_settings.py; checks go through the dump (panel, settings,
alerts, banner, safe) and the state files of the instance. Every test puts back what it changed (client.json,
world.json, the installed manifest.json).
"""
import importlib.util
import json
import os
import shutil
import time

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('e2e_settings_helpers', os.path.join(HERE, 'test_settings.py'))
_S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_S)
tap, sp, client, section, row, rowof, capture, restart_world = (_S.tap, _S.sp, _S.client, _S.section, _S.row,
                                                                 _S.rowof, _S.capture, _S.restart_world)

EMPTY = {'format': 1, 'projects': {}}
TWO = {'format': 1, 'projects': {
    'local:sp1': {'name': 'Teichner', 'theme': 'platzhalter', 'map': 'testfeld', 'residents': None},
    'local:sp2': {'name': 'Werkstatt', 'theme': 'lager', 'map': 'gibtsnicht', 'residents': None},
}}


def open_settings(e):
    e.clankshire('debug:open:settings')
    return e.wait(lambda: sp(e.dump()), 3, what='settings open')


def change(e, rid, key='enter'):
    row(e, rid)
    tap(e, key)
    return rowof(sp(e.dump()), rid)


def alerts(d, code=None):
    return [a for a in (d.get('alerts') or []) if code is None or a['code'] == code]


def wait_alert(e, code, timeout=3.0):
    return e.wait(lambda: (lambda d: d if d and alerts(d, code) else None)(e.try_dump(0.5)), timeout,
                  what='alert %s' % code)


def leave_world(e):
    if e.status().get('layout') == 'clankshire':
        e.do('layout.switch', {'name': 'main'})
        e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main')
        time.sleep(0.3)


def back_to_world(e, timeout=5.0):
    e.do('layout.switch', {'name': 'clankshire'})
    return e.wait(lambda: (lambda x: x if x and x.get('renders') and (x.get('ready') or x.get('boot_error')) else None)(
        e.try_dump(0.5)), timeout, interval=0.05, what='world back')


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']


# ---- settings --------------------------------------------------------------------------------------------------
def test_settings_c4_world_section(e):
    """Day/night, weather, life take effect at once (world.settings, settings.changed for the systems) and survive
    a restart; a filter template is cleared and saved from the settings."""
    e.write_state('world.json', EMPTY)
    # E2: tools/e2e.py fresh() writes "life": false unless asked; None leaves the key out of client.json, so the switch
    # starts from its default (on) for a client.json without it. E1: fresh() writes daynight false and weather off
    # unless asked: start from the app's defaults (weather_url stays the harness's address where nothing answers,
    # so "real" below never asks the real service)
    d, _ = e.fresh('testfeld', client={'format': 1, 'life': None, 'daynight': True, 'weather': 'random'})
    assert 'life' not in client(e), client(e)
    assert d['settings'].get('life') is not False and d['systems']['life']['on'], (d['settings'], d['systems']['life'])
    open_settings(e)
    p = section(e, 'world')
    ids = [r['id'] for r in p['rows']]
    assert ids[:5] == ['daynight', 'weather', 'weather_place', 'life', 'levels'], ids     # E3: levels
    assert ids[5:] == ['filter_tpl1', 'filter_tpl2', 'filter_tpl3'], ids
    r = change(e, 'daynight')
    assert r['value'] is False and e.dump()['settings']['daynight'] is False, r
    r = change(e, 'weather')
    assert r['value'] == 'off', r
    r = change(e, 'weather', 'left')
    assert r['value'] == 'random', r
    r = change(e, 'weather', 'left')
    assert r['value'] == 'real', r
    r = change(e, 'life')
    assert r['value'] is False, r
    d = e.dump()
    ev = [x['data'] for x in d['events'] if x['type'] == 'settings.changed']
    assert {'key': 'daynight', 'value': False} in ev and {'key': 'life', 'value': False} in ev, ev
    assert {'key': 'weather', 'value': 'real'} in ev, ev
    # the place: a text field; Esc leaves it unchanged, Enter saves the typed place (debug:type, no real keys)
    row(e, 'weather_place')
    tap(e, 'enter')
    assert sp(e.dump())['editing'] and sp(e.dump())['edit_id'] == 'weather_place', sp(e.dump())
    tap(e, 'escape')
    assert not sp(e.dump())['editing']
    assert not client(e).get('weather_place'), client(e).get('weather_place')
    tap(e, 'enter')
    assert sp(e.dump())['editing'] and sp(e.dump())['edit_id'] == 'weather_place', sp(e.dump())
    time.sleep(0.35)                     # Enter right after opening the field is the opening one (settings.js)
    e.clankshire('debug:type:%s' % 'Z%C3%BCrich%20%20Altstadt')
    tap(e, 'enter')
    p = e.wait(lambda: (lambda p: p if not p['editing'] else None)(sp(e.dump())), 2, what='place saved')
    assert rowof(p, 'weather_place')['value'] == 'Zürich Altstadt', rowof(p, 'weather_place')
    assert e.wait(lambda: client(e).get('weather_place') == 'Zürich Altstadt', 2, what='client.json weather_place')
    assert e.dump()['settings'].get('weather_place') == 'Zürich Altstadt', e.dump()['settings'].get('weather_place')
    # templates: empty one without a filter says so; with a filter the template is saved, then cleared
    r = change(e, 'filter_tpl2')
    assert r['value'] is None and sp(e.dump())['message']['code'] == 'tpl_nofilter', sp(e.dump())['message']
    c = client(e)
    assert (c.get('daynight'), c.get('weather'), c.get('life')) == (False, 'real', False), c
    tap(e, 'escape')
    tap(e, 'escape')
    e.clankshire('debug:close')
    d = restart_world(e)
    assert (d['settings'].get('daynight'), d['settings'].get('weather'), d['settings'].get('life')) == (False, 'real', False), d['settings']
    assert d['settings'].get('weather_place') == 'Zürich Altstadt', d['settings'].get('weather_place')
    no_errors(e, d)
    print('      daynight off, weather off -> random -> real, place typed, life off: at once and after a restart')


def test_settings_c4_template_rows(e):
    """A filter set in the filter system shows as a template once saved from the settings, and is cleared again."""
    e.write_state('world.json', EMPTY)
    e.fresh('testfeld', client={'format': 1, 'filter': {'states': ['blocked']}, 'filter_templates': [None, None, None]})
    open_settings(e)
    section(e, 'world')
    r = change(e, 'filter_tpl1')
    assert r['value'] == 1 and sp(e.dump())['message']['code'] == 'tpl_saved', (r, sp(e.dump())['message'])
    assert e.wait(lambda: (client(e).get('filter_templates') or [None])[0], 2, what='template in client.json')
    r = change(e, 'filter_tpl1')
    assert r['value'] is None and sp(e.dump())['message']['code'] == 'tpl_cleared', r
    assert e.wait(lambda: (client(e).get('filter_templates') or [1])[0] is None, 2, what='template cleared')
    assert e.dump()['systems']['filter']['templates'][0] is None
    e.clankshire('debug:close')


def test_settings_c4_project_keys(e):
    """N and U of the project list are in the key menu: rebinding N to J works in the list at once, a key the panel
    already uses (E: interact) is offered as a swap and cancelled, a world key (M) does not clash."""
    before = client(e)
    e.write_state('world.json', EMPTY)
    e.fresh('testfeld', client={'format': 1})
    try:
        open_settings(e)
        p = section(e, 'keys')
        acts = {a['id']: a for a in p['actions']}
        assert acts['project_new']['scope'] == 'panel' and acts['project_new']['defaults'] == ['n'], acts.get('project_new')
        assert acts['project_change']['defaults'] == ['u'], acts.get('project_change')
        p = capture(e, 'project_new', 'e')
        assert p['pending'] and p['pending']['other'] == 'interact', p['pending']
        tap(e, 'escape')
        assert sp(e.dump())['keys']['project_new'] == ['n']
        p = capture(e, 'project_change', 'm')
        assert p['pending'] is None and p['keys']['project_change'] == ['m'], (p['pending'], p['keys']['project_change'])
        # W (walk up) swapped: up would get N back, but N is next notice in the world: up only gives W up
        p = capture(e, 'project_new', 'w')
        assert p['pending'] and p['pending']['others'] == ['up'], p['pending']
        tap(e, 'enter')
        p = sp(e.dump())
        assert p['message']['code'] == 'swapped', p['message']
        assert p['keys']['project_new'] == ['w'] and 'n' not in p['keys']['up'] and 'w' not in p['keys']['up'], p['keys']
        assert p['keys']['next_notice'] == ['n'], p['keys']['next_notice']
        p = capture(e, 'project_new', 'j')
        assert p['keys']['project_new'] == ['j'], p['keys']['project_new']
        assert e.wait(lambda: (client(e).get('keys') or {}).get('project_new') == ['j'], 2, what='client.json keys')
        e.clankshire('debug:close')
        e.clankshire('debug:open:projects')
        e.wait(lambda: (lambda d: d if d['panel'] and d['panel'].get('id') == 'projects' else None)(e.dump()), 2,
               what='project list')
        tap(e, 'n')
        assert e.dump()['panel']['view'] == 'list', 'N still opens the form'
        tap(e, 'j')
        assert e.dump()['panel']['view'] == 'new', e.dump()['panel']['view']
        e.clankshire('debug:close')
    finally:
        e.clankshire('debug:close')
        leave_world(e)
        e.write_state('client.json', dict(before or {'format': 1}, start_menu=False))
    print('      N -> J in the list at once; E offered as a swap (cancelled); M for U without a clash')


def test_settings_c4_help_pages(e):
    """The help: keys (with the project list's keys and the chords), signs, versions and problems."""
    e.write_state('world.json', EMPTY)
    e.fresh('testfeld', client={'format': 1})
    tap(e, 'h')
    d = e.wait(lambda: (lambda d: d if d['panel'] and d['panel'].get('id') == 'help' else None)(e.dump()), 2, what='help')
    p = d['panel']
    assert p['page'] == 'keys' and p['labels'][0] == 'Walk', p
    keys = dict(zip(p['labels'], p['keys']))
    assert keys.get('Classic view and back') == 'Ctrl+Esc', keys
    assert keys.get('Project list: new project') == 'N', keys
    assert any('Ctrl+G' in l for l in p['lines']), p['lines'][-2:]
    tap(e, 'right')
    p = e.dump()['panel']
    assert p['page'] == 'signs' and any(l.startswith('!') for l in p['lines']), p['lines']
    tap(e, 'right')
    p = e.dump()['panel']
    assert p['page'] == 'about', p
    v = p['versions']
    assert v['app'] and v['mod'] and v['build'], v
    assert any('Herdr app' in l and v['app'] in l for l in p['lines']), p['lines']
    tap(e, 'h')
    assert not e.dump()['panel']
    print('      versions %s' % v)


# ---- classic view ----------------------------------------------------------------------------------------------
def test_settings_c4_classic_keeps_state(e):
    """Classic view and back: project, map, position and the open notices stay; the world is a new one (close() ran,
    so its timers are gone) and draws again."""
    e.write_state('world.json', EMPTY)
    e.fresh('testfeld', client={'format': 1, 'movement': 'grid'})
    e.clankshire('debug:fake:blocked:paused:carry')
    e.wait(lambda: (lambda d: d if (d['systems']['agents'].get('fake') or {}).get('name') == 'blocked'
                    and not d['systems']['agents'].get('loading') else None)(e.dump()), 4, what='fake')
    e.clankshire('debug:step:25000')
    d = e.wait(lambda: (lambda d: d if len(d['systems']['notices']['list']) >= 3 else None)(e.dump()), 4, what='notices')
    e.clankshire('debug:tp:12,4')
    d = e.wait(lambda: (lambda d: d if d['player']['tile'] == [12, 4] else None)(e.dump()), 2, what='tp')
    before = (d['project'], d['map'], d['player']['tile'],
              sorted((n['agent'], n['kind']) for n in d['systems']['notices']['list']))
    renders = d['renders']
    e.clankshire('debug:open:pause')
    e.wait(lambda: (lambda d: d if d['panel'] and d['panel'].get('id') == 'pause' else None)(e.dump()), 2, what='pause')
    for _ in range(6):
        if e.dump()['panel']['item'] == 'classic':
            break
        tap(e, 'down')
    e.clankshire('key:down:enter')            # the world goes away with this key: no key-up can reach it
    e.wait(lambda: e.status().get('layout') == 'main', 3, what='classic view (layout main)')
    time.sleep(0.5)
    d = back_to_world(e)
    d = e.wait(lambda: (lambda x: x if x and len(x['systems']['notices']['list']) >= 3 else None)(e.try_dump(0.5)), 4,
               what='notices again')
    after = (d['project'], d['map'], d['player']['tile'],
             sorted((n['agent'], n['kind']) for n in d['systems']['notices']['list']))
    assert after == before, (before, after)
    assert d['renders'] < renders or d['seq'] < 50, 'not a new world (renders %s -> %s)' % (renders, d['renders'])
    e.clankshire('debug:fake:off')
    print('      %s %s %s, notices %s: unchanged after classic view and back' % before)


# ---- robustness (point 8) --------------------------------------------------------------------------------------
def test_settings_c4_broken_client_json(e):
    """A broken client.json: the world starts with the defaults, says so (banner, help) and keeps the text."""
    e.write_state('world.json', EMPTY)
    e.fresh('testfeld', client={'format': 1})
    leave_world(e)
    path = e.state_path('client.json')
    with open(path, 'w') as f:
        f.write('{"lang": "de", oops')
    try:
        d = back_to_world(e)
        d = wait_alert(e, 'file_broken')
        assert d['ready'] and d['map'] and not d['boot_error'], (d['ready'], d['map'], d['boot_error'])
        assert d['banner'] == 'file_broken' and 'client.json' in alerts(d, 'file_broken')[0]['text'], d['alerts']
        assert e.wait(lambda: os.path.exists(path + '.broken'), 2, what='client.json.broken')
        with open(path + '.broken') as f:
            assert f.read() == '{"lang": "de", oops'
        tap(e, 'h')
        tap(e, 'right')
        tap(e, 'right')
        p = e.dump()['panel']
        assert p['page'] == 'about' and any('client.json' in a for a in p['alerts']), p
        tap(e, 'escape')
        print('      %s' % alerts(d, 'file_broken')[0]['text'])
    finally:
        leave_world(e)
        e.write_state('client.json', {'format': 1, 'start_menu': False})
        if os.path.exists(path + '.broken'):
            os.remove(path + '.broken')


def test_settings_c4_missing_project_map(e):
    """A project whose map the content lacks: the travel lands on the theme's start map with an alert."""
    try:
        leave_world(e)
        e.write_state('world.json', TWO)
        e.fresh('testfeld', client={'format': 1})
        e.clankshire('debug:fake:two-projects:paused')
        e.wait(lambda: (lambda d: d if (d['systems']['agents'].get('fake') or {}).get('name') == 'two-projects'
                        and not d['systems']['agents'].get('loading') else None)(e.dump()), 4, what='fake')
        e.clankshire('debug:projects:travel:local:sp2')
        d = e.wait(lambda: (lambda x: x if x and x['project'] == 'local:sp2'
                            and x['systems']['projects']['travel']['phase'] is None else None)(e.try_dump(0.5)), 5,
                   what='travel over')
        d = wait_alert(e, 'map_missing')
        assert d['theme'] == 'lager' and d['map'] == e.manifest_raw()['themes']['lager']['map_template'], (d['theme'], d['map'])
        assert 'gibtsnicht' in alerts(d, 'map_missing')[0]['text'], d['alerts']
        assert d['banner'] == 'map_missing'
        print('      %s' % alerts(d, 'map_missing')[0]['text'])
    finally:
        e.clankshire('debug:fake:off')
        leave_world(e)
        e.write_state('world.json', EMPTY)


def test_settings_c4_missing_map_at_start(e):
    """The last position's map and the restored project's map are gone (start menu off): the world starts on the
    theme's start map and names both maps in an alert, with the keys of the user's own key map."""
    try:
        leave_world(e)
        e.write_state('world.json', TWO)
        d, _ = e.fresh('gibtsnicht-last', client={'format': 1, 'last_project': 'local:sp2',
                                                    'keys': {'projects': ['y'], 'project_change': ['b']}})
        d = wait_alert(e, 'map_missing')
        texts = [a['text'] for a in alerts(d, 'map_missing')]
        assert any('gibtsnicht-last' in t for t in texts) and any('"gibtsnicht"' in t for t in texts), texts
        assert all('Y, then B' in t for t in texts), texts
        assert d['map'] and d['banner'] == 'map_missing', (d['map'], d['banner'])
        print('      %s' % texts[0])
    finally:
        leave_world(e)
        e.write_state('world.json', EMPTY)
        e.write_state('client.json', {'format': 1, 'start_menu': False})


def test_settings_c4_unknown_character(e):
    """A character no theme has (client.json char): the stand-in walks, an alert names it."""
    e.write_state('world.json', EMPTY)
    try:
        e.fresh('testfeld', client={'format': 1, 'char': 'niemand-xyz'})
        d = wait_alert(e, 'char_missing')
        assert d['player']['char'] == 'niemand-xyz' and d['player']['fallback'] is True, d['player']
        assert 'niemand-xyz' in alerts(d, 'char_missing')[0]['text']
        no_errors(e, d)
    finally:
        leave_world(e)
        e.write_state('client.json', {'format': 1, 'start_menu': False})


def test_settings_c4_hc_and_core(e):
    """hc not found and the core not answering: an alert each, gone again once it works."""
    e.write_state('world.json', EMPTY)
    e.fresh('testfeld', client={'format': 1})
    d = e.dump()
    assert not alerts(d, 'hc_missing'), 'hc of the instance should be found: %r' % d['alerts']
    try:
        e.clankshire('debug:fault:hc')
        d = wait_alert(e, 'hc_missing')
        assert 'hc' in alerts(d, 'hc_missing')[0]['text']
        e.clankshire('debug:fault:core')
        d = wait_alert(e, 'core_down')
        assert d['ready'] and d['map'], 'the world goes on'
        tap(e, 'h')
        assert e.dump()['panel']['id'] == 'help', 'help works'
        tap(e, 'escape')
        e.clankshire('debug:fault:off')
        d = e.wait(lambda: (lambda x: x if x and not alerts(x, 'core_down') and not alerts(x, 'hc_missing') else None)(
            e.try_dump(0.5)), 3, what='alerts gone')
        print('      hc and core alerts shown and cleared')
    finally:
        e.clankshire('debug:fault:off')


def _safe_screen(e, broken, keys=None):
    """keys: client.json "keys" for help and interact; the safe screen names and obeys those, not the defaults."""
    path = e.installed_manifest_path()
    keep = path + '.c4keep'
    leave_world(e)
    before = client(e)
    if keys:
        e.write_state('client.json', dict(before or {'format': 1}, keys=keys))
    shutil.copyfile(path, keep)
    help_key = (keys or {}).get('help', ['h'])[0]
    enter_key = (keys or {}).get('interact', ['enter'])[-1]
    try:
        if broken:
            with open(path, 'w') as f:
                f.write('{"format": 1, "themes": ')
        else:
            os.remove(path)
        d = back_to_world(e)
        assert d['boot_error'] and not d['map'], (d['boot_error'], d['map'])
        assert d['safe'] is not None and alerts(d, 'manifest'), (d['safe'], d['alerts'])
        assert d['renders'] > 0, 'the window drew nothing'
        st = e.status()
        assert st.get('layout') == 'clankshire', st.get('layout')
        hint = d['safe']['hint'] or {}
        if keys:
            assert hint == {'help': keys['help'][0].upper(), 'interact': '/'.join(k.upper() for k in keys['interact'])}, hint
        else:
            assert hint == {'help': 'H', 'interact': 'E/Enter'}, hint
        e.clankshire('key:down:%s' % help_key)
        e.clankshire('key:up:%s' % help_key)
        d = e.wait(lambda: (lambda x: x if x and x['safe'] and x['safe']['help'] else None)(e.try_dump(0.5)), 2,
                   what='safe help')
        shot = os.path.join(e.dev_dir, 'c4-safe.png')
        e.shot(shot)
        from px import Img
        im = Img.load(shot)
        lit = sum(1 for y in range(0, im.h, 4) for x in range(0, im.w, 4) if sum(im.get(x, y)[:3]) > 300)
        assert lit > 50, 'the safe screen looks empty (%d bright samples)' % lit
        e.clankshire('key:down:%s' % enter_key)   # the safe screen goes away with this key: no key-up
        e.wait(lambda: e.status().get('layout') == 'main', 3, what='classic view from the safe screen')
        return alerts(d, 'manifest')[0]['text'], lit
    finally:
        shutil.copyfile(keep, path)
        os.remove(keep)
        leave_world(e)
        if keys:
            e.write_state('client.json', before or {'format': 1})


def test_settings_c4_broken_manifest(e):
    """A broken manifest.json with help on J and interact on L (client.json): the safe screen says what to do and
    names J and L, J shows the help, L the classic view."""
    text, lit = _safe_screen(e, True, keys={'help': ['j'], 'interact': ['l']})
    d = back_to_world(e)
    assert d['ready'] and d['map'] and not d['boot_error'], 'the world starts again once the content is back'
    print('      %s (%d bright samples)' % (text[:90], lit))


def test_settings_c4_missing_manifest(e):
    """No manifest.json at all: the same safe screen."""
    text, _ = _safe_screen(e, False)
    d = back_to_world(e)
    assert d['ready'] and d['map'], 'the world starts again'
    print('      %s' % text[:90])


# ---- performance (point 7, Spec 02 §13) ------------------------------------------------------------------------
def inactive_window(e):
    """The measurement in a defined state: the test window visible but not active (as the runner shows it). An earlier
    test that focused it (e.focus_window: test_walk, test_dialog, ...) leaves it active, and an active window draws
    transitions at the display's rate (60 per second) instead of about 26 (plan/FACTS.md "Inaktives Fenster"). The
    keyboard goes to the other monitor. Returns whether the window was active."""
    if not e.window_active():
        return False
    try:
        mons = json.loads(e.hypr('monitors', '-j') or '[]')
        me = json.loads(e.hypr('activewindow', '-j') or '{}').get('workspace', {}).get('id')
        other = next((m['name'] for m in mons if (m.get('activeWorkspace') or {}).get('id') != me), None)
    except ValueError:
        other = None
    if other:
        e.hypr('dispatch', 'hl.dsp.focus({ monitor = "%s" })' % other)
        e.wait(lambda: not e.window_active(), 2, what='test window inactive')
        time.sleep(0.5)
    return True


def test_settings_c4_perf_crowd(e):
    """Spec 02 §13 with the scenario crowd (twelve agents on lager): start, standing with working figures, walking
    with about 20 figures in view, animations off, nothing animated. Measured as the runner shows the window
    (visible, not active: transitions at about 26 per second, plan/FACTS.md); values in .dev/<inst>/perf-c4.json."""
    out = {}
    e.write_state('world.json', EMPTY)
    # free_drift_after_s 0: the player stays where the walk ended (no drift leg of up to 10 s into the later rows)
    d, secs = e.fresh('lager', client={'format': 1, 'movement': 'free', 'free_drift_after_s': 0})
    out['window_active_before'] = {'active': inactive_window(e)}
    out['start'] = {'start_ms': d['start_ms'], 'switch_to_ready_s': round(secs, 3)}
    e.clankshire('debug:fake:crowd')
    e.wait(lambda: (lambda x: x if len([f for f in x['figures'] if f.get('agent')]) >= 11 else None)(e.dump()), 15,
           what='crowd figures')
    time.sleep(12)                                       # the orchestrator came, everyone walked to their places
    d = e.dump()
    if len(d['figures']) < 20:                           # Spec 02 §13: 20 figures (test figures fill up)
        e.clankshire('debug:spawn:%d:stand' % (20 - len(d['figures'])))
        d = e.wait(lambda: (lambda x: x if len(x['figures']) >= 20 else None)(e.dump()), 3, what='20 figures')
    figs = len(d['figures'])
    m = e.measure(6)
    out['stand'] = dict(m, figures=figs)
    e.clankshire('debug:tp:%d,%d' % tuple(d['player']['tile']))
    walk = {}
    for k in ('d', 'a', 'd', 'a'):
        e.clankshire('key:down:' + k)
        walk.setdefault('ms', []).append(e.measure(2.5))
        e.clankshire('key:up:' + k)
    ms = walk['ms']
    out['walk'] = {'draws_per_s': round(sum(x['draws_per_s'] for x in ms) / len(ms), 2),
                   'frame_ms_avg': round(max(x['frame_ms_avg'] for x in ms), 3),
                   'frame_ms_max_s': round(max(x['frame_ms_max_s'] for x in ms), 3),
                   'cpu_pct': round(sum(x['cpu_pct'] for x in ms) / len(ms), 2), 'figures': figs}
    e.clankshire('debug:fake:pause')                         # no agent changes: what is left is the world's own load
    e.clankshire('debug:set:animations:false')
    e.wait(lambda: not any(f['moving'] for f in e.dump()['figures']), 15, what='every figure arrived')
    time.sleep(1.5)
    d = e.dump()
    out['anim_off'] = dict(e.measure(6), figures=len(d['figures']),
                           needs_you=len([f for f in d['figures'] if f['state'] == 'needs_you']),
                           bubbles=len([f for f in d['figures'] if f['bubble']]))
    e.clankshire('debug:set:animations:"hidden"')
    e.clankshire('debug:fake:off')
    d, _ = e.fresh('testfeld', client={'format': 1})
    now = time.localtime()
    if now.tm_sec > 50:
        time.sleep(62 - now.tm_sec)                      # the clock in the HUD redraws once a minute
    time.sleep(1)
    out['quiet'] = e.measure(6)
    path = os.path.join(e.dev_dir, 'perf-c4.json')
    with open(path, 'w') as f:
        json.dump(out, f, indent=1)
    for k, v in out.items():
        print('      %-9s %s' % (k, json.dumps({x: v[x] for x in ('start_ms', 'switch_to_ready_s', 'draws_per_s',
                                                                 'frame_ms_avg', 'frame_ms_max_s', 'cpu_pct', 'figures',
                                                                 'needs_you', 'bubbles', 'active') if x in v})))
    assert out['start']['start_ms'] < 1500, out['start']
    assert out['walk']['frame_ms_avg'] < 4.0, out['walk']
    assert out['stand']['cpu_pct'] < 10.0, out['stand']
    assert out['anim_off']['draws_per_s'] < 0.5 and out['anim_off']['cpu_pct'] < 2.0, out['anim_off']
    assert out['quiet']['draws_per_s'] < 0.5, out['quiet']
