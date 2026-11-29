"""The start menu (package M2, mod/clankshire/src/ui/start.js; Spec 04 §11, §14).

Shown at the first start of the world after the app start (client.json "start_menu", default on; tools/e2e.py fresh()
writes start_menu false unless a test sets it). A module flag remembers that the app run had its start, so a layout
switch (Ctrl+G there and back) goes straight on. debug:start:arm makes the next copy of the world (fresh(): layout main
-> clankshire) show the menu as after an app start; test_start_after_launch restarts the app for real.
Keys from outside (clankshire.key:down|up, like test_settings.py); Enter after the real app start as a real key when the
test window is active.
"""
import json
import os
import subprocess
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EMPTY_WORLD = {'format': 1, 'projects': {}}

PROBE = r'''
const out = {};
for (const lang of ["en", "de"]) {
  const S = (await import("./mod/clankshire/src/strings/" + lang + ".js")).default;
  out[lang] = { join: S.start.joinLocked, locked: S.start.lockedItem(S.start.items.join), classic: S.pauseItems.classic,
                title: S.title, newProject: S.start.newProjectHint, project: S.start.projectHint, setup: S.start.setupHint,
                map: S.start.mapHint };
}
console.log(JSON.stringify(out));
'''
_texts = None


def texts():
    global _texts
    if _texts is None:
        r = subprocess.run(['node', '--input-type=module', '-e', PROBE], cwd=ROOT, capture_output=True, text=True, check=True)
        _texts = json.loads(r.stdout)
    return _texts


# ---- helpers ------------------------------------------------------------------------------------------------
def tap(e, key):
    e.clankshire('key:down:' + key)
    e.clankshire('key:up:' + key)


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def start_panel(d):
    p = d.get('panel') if d else None
    return p if p and p.get('id') == 'start' and p.get('kind') == 'start' else None


def wait_menu(e, timeout=5):
    return e.wait(lambda: (lambda d: d if start_panel(d) else None)(e.try_dump(0.5)), timeout, what='start menu open')


def client(e):
    return e.read_json(e.state_path('client.json')) or {}


def open_menu(e, map='testfeld', client=None, positions=None):
    """The world as after an app start with the start menu on: arm, then a new copy of the world (fresh())."""
    e.fresh(map)                                     # the world is shown (no menu), so clankshire.debug:start:arm arrives
    e.clankshire('debug:start:arm')
    c = {'format': 1, 'start_menu': True}
    c.update(client or {})
    e.fresh(map, client=c, positions=positions)
    d = wait_menu(e)
    assert d['start']['reason'] == 'armed' and d['start']['active'], d['start']
    return d


def select(e, item):
    p = start_panel(e.dump())
    for _ in range(len(p['items'])):
        if p['item'] == item:
            return p
        tap(e, 'down')
        p = start_panel(e.dump())
    raise AssertionError('item %s not reached: %r' % (item, p))


def choose_row(e, row_id):
    p = start_panel(e.dump())
    assert p['view'] == 'choose', p
    for _ in range(len(p['rows'])):
        if p['row_id'] == row_id:
            return p
        tap(e, 'down')
        p = start_panel(e.dump())
    raise AssertionError('row %s not reached: %r' % (row_id, [r['id'] for r in p['rows']]))


def quiet(d):
    """Nothing runs behind the open menu: no logic timer, no job timer, no animation timer, no system tick."""
    st = d['start']
    assert st['open'] and st['timers'] == {'logic': False, 'anim': False, 'jobs_armed': False}, st
    assert d['systems']['agents']['syncs'] == 0, d['systems']['agents']
    assert d['world_hidden'] is True and d['timers']['anim'] is False, (d['world_hidden'], d['timers'])


def wait_fake(e, name):
    return e.wait(lambda: (lambda d: d if d and d['systems']['agents'].get('source') == 'fake'
                           and not d['systems']['agents'].get('loading') else None)(e.try_dump(0.5)), 3,
                  what='fake source %s' % name)


def spawn(e, theme, map):
    """Where travel puts the player without a saved position there (Spec 04 §11): spawn "tor", else "default"."""
    s = e.manifest(theme)['maps'][map]['spawns']
    return s.get('tor') or s['default']


def chosen(e):
    return e.wait(lambda: (lambda x: x if x and not start_panel(x) and x['start']['chosen'] else None)(e.try_dump(0.5)), 3,
                  what='menu closed')


def to_display_row(e, row_id):
    """In the settings (opened from the start menu): section Display, then the row row_id."""
    d = e.wait(lambda: (lambda x: x if sp(x) and sp(x)['view'] == 'sections' else None)(e.dump()), 2, what='settings')
    p = sp(d)
    for _ in range(len(p['sections'])):
        if sp(e.dump())['sel'] == p['sections'].index('display'):
            break
        tap(e, 'down')
    tap(e, 'enter')
    p = sp(e.dump())
    assert p['view'] == 'display', p
    ids = [r['id'] for r in p['rows']]
    assert row_id in ids, ids
    for _ in range(ids.index(row_id) - p['sel']):
        tap(e, 'down')
    assert sp(e.dump())['item'] == row_id
    return sp(e.dump())


def agent_figures(d):
    return [f for f in d['figures'] if f.get('agent')]


def sp(d):
    p = d.get('panel')
    return p if p and p.get('id') == 'settings' and p.get('open') else None


# ---- tests --------------------------------------------------------------------------------------------------
def test_start_after_launch(e):
    """After the app start the menu is there, the world waits (no timer, no tick, about 0 draws/s, counted once the
    app's own start-up redraws are over); Enter continues at the last position; the classic view and back shows no
    menu."""
    e.fresh('testfeld')
    e.clankshire('debug:tp:12,4')
    d = e.wait(lambda: (lambda x: x if x and x['player']['tile'] == [12, 4] else None)(e.try_dump(0.5)), 2, what='tile 12,4')
    e.wait(lambda: (lambda p: p if p and p.get('last') == 'testfeld' and (p.get('maps') or {}).get('testfeld', [0, 0])[:2] == [12, 4]
                    else None)(e.read_json(e.state_path('positions.json'))), 3, what='positions.json at 12,4')
    e.dev('stop')
    e.write_state('client.json', {'format': 1, 'start_menu': True})
    e.start()
    d = wait_menu(e, 10)
    p = start_panel(d)
    print('      Startmenü nach App-Start: %s, Titel %r / %r, Hintergrund %s' % (
        p['labels'], p['title'], p['subtitle'], (d['start']['background'] or {}).get('source')))
    assert d['start']['reason'] == 'start' and p['view'] == 'main' and p['item'] == 'continue', (d['start'], p)
    assert p['items'] == ['continue', 'choose', 'join', 'settings', 'classic'], p['items']
    assert p['title'] == e.manifest()['themes'][e.manifest()['default_theme']]['name']['en'], p['title']
    assert p['subtitle'] == texts()['en']['title'], p['subtitle']
    bg = d['start']['background']
    assert bg and (bg['file'] or bg['color']), bg
    assert d['map'] == 'testfeld' and d['player']['tile'] == [12, 4], (d['map'], d['player']['tile'])
    quiet(d)
    time.sleep(0.7)                                  # longer than a logic tick: still nothing ticked
    quiet(e.dump())
    # Measure once the app's own start-up redraws are over (its update check redraws once 10-11 s after the start,
    # tools/e2e.py LAUNCH_SETTLED_S): a draw then is the menu's or the world's, not the app's. The limit stays.
    off = e.bench_offset()
    age = e.wait_launch_settled()
    quiet(e.dump())                                  # the menu waited all along: still no timer, no tick
    m = e.measure(3)
    late = [x.get('window', 0) for x in e.bench_since(off)]
    print('      Leistung bei offenem Startmenü (%.1f s nach dem App-Start): %s Zeichnungen/s, CPU %s %%; '
          'Zeichnungen je Sekunde seit dem Menü: %s' % (age, m['draws_per_s'], m['cpu_pct'], late))
    assert m['draws_per_s'] <= 0.5, m
    if e.window_active():
        e.key('Return')
        how = 'echte Taste'
    else:
        tap(e, 'enter')
        how = 'Befehl (Fenster nicht aktiv)'
    d = e.wait(lambda: (lambda x: x if x and not start_panel(x) and x['start']['chosen'] else None)(e.try_dump(0.5)), 3,
               what='menu closed')
    assert d['start']['chosen']['how'] == 'continue' and d['panel'] is None, (d['start'], d['panel'])
    assert d['map'] == 'testfeld' and d['player']['tile'] == [12, 4], (d['map'], d['player']['tile'])
    d = e.wait(lambda: (lambda x: x if x and x['systems']['agents']['syncs'] > 0 else None)(e.try_dump(0.5)), 3,
               what='systems tick after the choice')
    assert d['start']['timers']['logic'] is True and d['world_hidden'] is False, d['start']
    print('      Enter (%s): weiter auf testfeld 12,4, Logik-Takt läuft' % how)
    e.do('layout.switch', {'name': 'main'})
    e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main')
    time.sleep(0.3)
    e.do('layout.switch', {'name': 'clankshire'})
    d = e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.5)), 5, what='world back')
    assert d['start']['reason'] == 'again' and not d['start']['active'] and d['panel'] is None, (d['start'], d['panel'])
    assert d['map'] == 'testfeld' and d['player']['tile'] == [12, 4], (d['map'], d['player']['tile'])
    no_errors(e, d)


def test_start_project(e):
    """Choose a project of the session (fake spaces): a new one asks for theme and map, writes world.json, the world
    shows its theme and map with the player on the spawn; one with an entry goes there at once; after a restart
    Continue goes back there."""
    before = e.read_json(e.state_path('world.json'))
    e.write_state('world.json', EMPTY_WORLD)
    try:
        d = open_menu(e, 'lager', positions={'format': 1, 'last': 'lager', 'maps': {}})
        e.fake('two-projects')
        d = wait_fake(e, 'two-projects')
        quiet(d)
        p = start_panel(d)
        assert [(x['key'], x['name'], x['entry']) for x in p['projects']] == [('local:sp1', 'Teichner', False),
                                                                             ('local:sp2', 'Werkstatt', False)], p['projects']
        assert {'theme': 'lager', 'map': 'lager2'} in p['maps'] and {'theme': 'platzhalter', 'map': 'testfeld'} in p['maps'], p['maps']
        print('      Projekte: %s; Karten: %s' % ([(x['name'], x['agents'], x['theme'], x['map']) for x in p['projects']],
                                                 ['%s/%s' % (m['theme'], m['map']) for m in p['maps']]))
        select(e, 'choose')
        tap(e, 'enter')
        p = choose_row(e, 'project:local:sp1')
        assert p['hint'] == texts()['en']['newProject'], p['hint']     # the hint shown in this view (not the main one)
        tap(e, 'enter')
        p = start_panel(e.dump())
        # N1: the theme's start map (map_template) is lager2
        assert p['view'] == 'setup' and p['setup']['theme'] == 'lager' and p['setup']['map'] == 'lager2', p.get('setup')
        assert p['setup']['row'] == 'go', p['setup']
        assert p['hint'] == texts()['en']['setup'], p['hint']
        tap(e, 'up')
        tap(e, 'up')                                 # theme row
        tap(e, 'right')                              # next theme: platzhalter, its start map testfeld
        p = start_panel(e.dump())
        assert p['setup']['theme'] == 'platzhalter' and p['setup']['map'] == 'testfeld', p['setup']
        tap(e, 'escape')                             # back to the list, then in again: defaults again
        p = start_panel(e.dump())
        assert p['view'] == 'choose' and p['row_id'] == 'project:local:sp1', p
        tap(e, 'enter')
        tap(e, 'up')
        tap(e, 'up')
        tap(e, 'right')
        tap(e, 'down')
        tap(e, 'down')                               # "Start here"
        assert quiet(e.dump()) is None
        tap(e, 'enter')
        d = e.wait(lambda: (lambda x: x if x and not start_panel(x) and x['start']['chosen'] else None)(e.try_dump(0.5)), 3,
                   what='menu closed')
        sp_ = spawn(e, 'platzhalter', 'testfeld')
        ch = d['start']['chosen']
        assert ch['how'] == 'project' and ch['key'] == 'local:sp1' and ch['theme'] == 'platzhalter' and ch['map'] == 'testfeld', ch
        assert d['theme'] == 'platzhalter' and d['map'] == 'testfeld' and d['project'] == 'local:sp1', (d['theme'], d['map'], d['project'])
        assert d['player']['tile'] == sp_[:2], (d['player']['tile'], sp_)
        wf = e.wait(lambda: (lambda w: w if w and 'local:sp1' in (w.get('projects') or {}) else None)(
            e.read_json(e.state_path('world.json'))), 2, what='world.json written')
        assert wf['projects']['local:sp1'] == {'name': 'Teichner', 'map': 'testfeld', 'theme': 'platzhalter', 'residents': None}, wf
        assert client(e).get('last_project') == 'local:sp1', client(e)
        d = e.wait(lambda: (lambda x: x if x and x['systems']['agents']['project'] == 'local:sp1' else None)(e.try_dump(0.5)), 3,
                   what='agents of project sp1')
        print('      Neues Projekt Teichner: Theme platzhalter, Karte testfeld, Spawn %s, world.json %s' % (sp_[:2], wf['projects']))
        no_errors(e, d)

        # a project with an entry goes there at once (world.json from the step above)
        d = open_menu(e, 'lager', client={'last_project': 'local:sp1'}, positions={'format': 1, 'last': 'lager', 'maps': {}})
        assert d['theme'] == 'platzhalter' and d['map'] == 'testfeld', (d['theme'], d['map'])   # Continue: last project
        e.fake('two-projects')
        wait_fake(e, 'two-projects')
        p = start_panel(e.dump())
        assert [x['entry'] for x in p['projects']] == [True, False], p['projects']
        select(e, 'choose')
        tap(e, 'enter')
        choose_row(e, 'project:local:sp2')
        tap(e, 'enter')                              # no entry: setup with the defaults
        p = start_panel(e.dump())
        assert p['view'] == 'setup' and p['setup']['theme'] == 'lager' and p['setup']['map'] == 'lager2', p.get('setup')
        tap(e, 'up')                                 # map row
        tap(e, 'right')
        p = start_panel(e.dump())
        assert p['setup']['map'] not in ('lager2', None), p['setup']       # another map of the theme
        tap(e, 'left')
        p = start_panel(e.dump())
        assert p['setup']['map'] == 'lager2', p['setup']
        tap(e, 'down')
        tap(e, 'enter')
        d = e.wait(lambda: (lambda x: x if x and not start_panel(x) and x['start']['chosen'] else None)(e.try_dump(0.5)), 3,
                   what='menu closed')
        assert d['theme'] == 'lager' and d['map'] == 'lager2' and d['project'] == 'local:sp2', (d['theme'], d['map'], d['project'])
        assert d['player']['tile'] == spawn(e, 'lager', 'lager2')[:2], d['player']['tile']

        d = open_menu(e, 'lager', positions={'format': 1, 'last': 'lager', 'maps': {'testfeld': [12, 4, 'left']}})
        e.fake('two-projects')
        wait_fake(e, 'two-projects')
        select(e, 'choose')
        tap(e, 'enter')
        p = choose_row(e, 'project:local:sp1')
        assert p['hint'] == texts()['en']['project'], p['hint']
        tap(e, 'enter')                              # with an entry: there at once
        d = chosen(e)
        assert d['start']['chosen']['how'] == 'project' and d['theme'] == 'platzhalter' and d['map'] == 'testfeld', d['start']
        # Spec 04 §11: the last position on that map (positions.json), not a spawn
        assert d['player']['tile'] == [12, 4] and d['start']['placed'] == {'map': 'testfeld', 'by': 'tile'}, (
            d['player']['tile'], d['start']['placed'])
        print('      Projekt mit Eintrag: sofort hin (platzhalter/testfeld, letzte Position 12,4); Werkstatt neu: lager/lager2')

        # after a restart Continue goes back there (the project's theme, its map, the position there)
        e.clankshire('debug:tp:12,4')
        e.wait(lambda: (lambda x: x if x and x['player']['tile'] == [12, 4] else None)(e.try_dump(0.5)), 2, what='tile 12,4')
        e.dev('stop')
        e.start()
        d = wait_menu(e, 10)
        assert d['start']['reason'] == 'start' and d['start']['restored'] == 'local:sp1', d['start']
        assert d['theme'] == 'platzhalter' and d['map'] == 'testfeld' and d['player']['tile'] == [12, 4], (d['theme'], d['map'])
        e.fake('two-projects')
        wait_fake(e, 'two-projects')
        tap(e, 'enter')
        d = e.wait(lambda: (lambda x: x if x and not start_panel(x) and x['start']['chosen'] else None)(e.try_dump(0.5)), 3,
                   what='menu closed')
        assert d['start']['chosen']['how'] == 'continue' and d['project'] == 'local:sp1', (d['start'], d['project'])
        assert d['theme'] == 'platzhalter' and d['map'] == 'testfeld' and d['player']['tile'] == [12, 4], (d['theme'], d['map'])
        print('      Neustart, Fortsetzen: platzhalter/testfeld 12,4, Projekt local:sp1')
        no_errors(e, d)
    finally:
        e.write_state('world.json', before if isinstance(before, dict) else EMPTY_WORLD)


def test_start_map_settings_join_off(e):
    """A map of the list (another theme), the settings there and back, the locked "Join session", the switch off."""
    before = e.read_json(e.state_path('world.json'))
    e.write_state('world.json', EMPTY_WORLD)
    try:
        open_menu(e, 'lager', positions={'format': 1, 'last': 'lager', 'maps': {}})
        # Join: locked, with the hint
        p = select(e, 'join')
        t = texts()['en']
        assert p['labels'][2] == t['locked'] and p['hint'] == t['join'] and 'join' in p['locked'], p
        tap(e, 'enter')
        p = start_panel(e.dump())
        assert p['view'] == 'main' and p['msg'] == 'joinLocked' and p['hint'] == t['join'], p
        tap(e, 'escape')                             # Esc: no effect in the main list
        d = e.dump()
        assert start_panel(d) and start_panel(d)['view'] == 'main' and d['start']['active'], d['panel']
        # Settings there and back
        select(e, 'settings')
        tap(e, 'enter')
        d = e.dump()
        assert sp(d) and sp(d)['from'] == 'start', d['panel']
        assert d['start']['active'] and d['systems']['agents']['syncs'] == 0, d['start']
        tap(e, 'escape')
        d = e.wait(lambda: (lambda x: x if start_panel(x) else None)(e.dump()), 2, what='back in the start menu')
        assert start_panel(d)['item'] == 'settings', start_panel(d)
        print('      Beitreten gesperrt (%r); Einstellungen hin und zurück' % t['join'])
        # a map of another theme
        select(e, 'choose')
        tap(e, 'enter')
        choose_row(e, 'map:platzhalter:testfeld')
        tap(e, 'enter')
        d = e.wait(lambda: (lambda x: x if x and not start_panel(x) and x['start']['chosen'] else None)(e.try_dump(0.5)), 3,
                   what='menu closed')
        ch = d['start']['chosen']
        assert ch['how'] == 'map' and ch['theme'] == 'platzhalter' and ch['map'] == 'testfeld', ch
        assert d['theme'] == 'platzhalter' and d['map'] == 'testfeld', (d['theme'], d['map'])
        assert d['player']['tile'] == spawn(e, 'platzhalter', 'testfeld')[:2], d['player']['tile']
        c = client(e)
        assert c.get('last_theme') == 'platzhalter' and c.get('last_project') is None and 'theme' not in c, c
        print('      Freie Karte platzhalter/testfeld: Spawn %s, client.json last_theme' % d['player']['tile'])
        no_errors(e, d)
        # the next start after that map: last_theme is no default theme (title, presets: client.json "theme" or the
        # content's default, Spec 01 §6); the switch in the settings (Display): off -> no start menu
        dflt = e.manifest()['default_theme']
        d = open_menu(e, 'lager', client={'last_project': None, 'last_theme': 'platzhalter'},
                      positions={'format': 1, 'last': 'lager', 'maps': {}})
        p = start_panel(d)
        assert d['start']['run_theme'] == 'platzhalter' and d['start']['default_theme'] == dflt, d['start']
        assert p['title'] == e.manifest()['themes'][dflt]['name']['en'] and d['theme'] == dflt, (p['title'], d['theme'])
        print('      Nach freier Karte: Titel %r (Standard-Theme), last_theme erst mit Fortsetzen' % p['title'])
        select(e, 'settings')
        tap(e, 'enter')
        to_display_row(e, 'start_menu')
        tap(e, 'enter')
        e.wait(lambda: client(e).get('start_menu') is False, 2, what='client.json start_menu false')
        tap(e, 'escape')
        tap(e, 'escape')
        d = e.wait(lambda: (lambda x: x if start_panel(x) else None)(e.dump()), 2, what='back in the start menu')
        select(e, 'continue')
        tap(e, 'enter')
        e.clankshire('debug:start:arm')
        d, _ = e.fresh('lager', client=client(e), positions={'format': 1, 'last': 'lager', 'maps': {}})
        time.sleep(0.3)
        d = e.dump()
        assert d['start']['reason'] == 'off' and d['panel'] is None and not d['start']['active'], (d['start'], d['panel'])
        print('      Schalter aus: kein Startmenü')
        no_errors(e, d)
    finally:
        e.write_state('world.json', before if isinstance(before, dict) else EMPTY_WORLD)


def test_start_classic(e):
    """"Classic view" in the start menu and in the pause menu: layout.switch main; back in the world no start menu."""
    open_menu(e, 'testfeld')
    tap(e, 'up')                                     # wraps to the last line
    p = start_panel(e.dump())
    assert p['item'] == 'classic', p
    e.clankshire('key:down:enter')                       # the world goes with it: no key-up
    e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main from the start menu')
    time.sleep(0.3)
    e.do('layout.switch', {'name': 'clankshire'})
    d = e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.5)), 5, what='world back')
    assert d['panel'] is None and not d['start']['active'] and d['start']['reason'] == 'again', (d['panel'], d['start'])
    # the pause menu's line (Spec 04 §14)
    e.clankshire('debug:open:pause')
    tap(e, 'up')
    p = e.dump()['panel']
    assert p['id'] == 'pause' and p['item'] == 'classic' and p['labels'][-1] == texts()['en']['classic'], p
    e.clankshire('key:down:enter')
    e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main from the pause menu')
    time.sleep(0.3)
    e.do('layout.switch', {'name': 'clankshire'})
    d = e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.5)), 5, what='world back')
    assert d['panel'] is None and d['map'] == 'testfeld', d['panel']
    print('      Klassische Ansicht aus Startmenü und Pausenmenü, zurück ohne Startmenü')
    no_errors(e, d)


def test_start_quiet_settings(e):
    """Nachtrag 3: while no choice is made (also in the settings opened from the menu) no timer runs and no system
    acts: a theme set there applies with the choice (no theme.changed before), debug:step waits for the choice; then
    the agents that are blocked already show up with their notices."""
    open_menu(e, 'lager', positions={'format': 1, 'last': 'lager', 'maps': {}})
    e.clankshire('debug:fake:blocked:paused')
    wait_fake(e, 'blocked')
    e.clankshire('debug:step:25000')                     # all four stopped (permission, question, auth, error)
    d = e.dump()
    quiet(d)
    assert d['start']['held'] == ['debug:step:25000'], d['start']
    assert agent_figures(d) == [] and d['systems']['notices']['list'] == [], (agent_figures(d), d['systems']['notices'])
    select(e, 'settings')
    tap(e, 'enter')
    p = to_display_row(e, 'theme')
    d = e.dump()
    assert d['start']['active'] and d['start']['timers'] == {'logic': False, 'anim': False, 'jobs_armed': False}, d['start']
    other = [t for t in sorted(e.manifest_raw()['themes']) if t != d['theme']][0]
    for _ in range(len(e.manifest_raw()['themes'])):
        if client(e).get('theme') == other:
            break
        tap(e, 'right')
    e.wait(lambda: client(e).get('theme') == other, 2, what='client.json theme %s' % other)
    time.sleep(0.7)                                  # longer than a logic tick
    d = e.dump()
    assert d['theme'] == 'lager' and d['systems']['agents']['syncs'] == 0, (d['theme'], d['systems']['agents'])
    assert agent_figures(d) == [] and d['systems']['notices']['list'] == [], (agent_figures(d), d['systems']['notices'])
    assert d['start']['timers'] == {'logic': False, 'anim': False, 'jobs_armed': False}, d['start']
    print('      Einstellungen aus dem Startmenü: Theme %s gesetzt, keine Figur, kein Hinweis, kein Zeitgeber' % other)
    tap(e, 'escape')
    tap(e, 'escape')
    d = e.wait(lambda: (lambda x: x if start_panel(x) else None)(e.dump()), 2, what='back in the start menu')
    assert start_panel(d)['title'] == e.manifest_raw()['themes'][other]['name']['en'], start_panel(d)['title']
    select(e, 'continue')
    tap(e, 'enter')
    d = chosen(e)
    assert d['start']['held'] == [], d['start']
    d = e.wait(lambda: (lambda x: x if x and x['theme'] == other and len(agent_figures(x)) == 4
                        and len(x['systems']['notices']['list']) == 4 else None)(e.try_dump(0.5)), 5,
               what='theme %s, four figures and notices after the choice' % other)
    kinds = sorted(n['kind'] for n in d['systems']['notices']['list'])
    print('      Nach der Wahl: Theme %s, %d Figuren, Hinweise %s' % (other, len(agent_figures(d)), kinds))
    no_errors(e, d)


def test_start_run_theme_restart(e):
    """A map of another theme than client.json "theme": the next start shows the default theme (title, presets) and
    Continue goes back to that map and position (Spec 04 §14), the run theme applied only then."""
    before = e.read_json(e.state_path('world.json'))
    e.write_state('world.json', EMPTY_WORLD)
    try:
        d = open_menu(e, 'testfeld', client={'theme': 'platzhalter'}, positions={'format': 1, 'last': 'testfeld', 'maps': {}})
        name = e.manifest_raw()['themes']['platzhalter']['name']['en']
        assert start_panel(d)['title'] == name and d['start']['default_theme'] == 'platzhalter', start_panel(d)['title']
        select(e, 'choose')
        tap(e, 'enter')
        p = choose_row(e, 'map:lager:lager2')
        assert p['hint'] == texts()['en']['map'], p['hint']
        tap(e, 'enter')
        d = chosen(e)
        assert d['theme'] == 'lager' and d['map'] == 'lager2', (d['theme'], d['map'])
        assert d['player']['tile'] == spawn(e, 'lager', 'lager2')[:2], d['player']['tile']
        assert d['start']['placed']['by'] == ('tor' if 'tor' in e.manifest('lager')['maps']['lager2']['spawns'] else 'default'), d['start']
        e.clankshire('debug:tp:25,22')
        e.wait(lambda: (lambda x: x if x and x['player']['tile'] == [25, 22] else None)(e.try_dump(0.5)), 2, what='tile 25,22')
        e.wait(lambda: (lambda p: p if p and p.get('last') == 'lager2' and (p.get('maps') or {}).get('lager2', [0, 0])[:2] == [25, 22]
                        else None)(e.read_json(e.state_path('positions.json'))), 3, what='positions.json lager2 25,22')
        c = client(e)
        assert c.get('theme') == 'platzhalter' and c.get('last_theme') == 'lager' and c.get('last_project') is None, c
        e.dev('stop')
        e.start()
        d = wait_menu(e, 10)
        p = start_panel(d)
        assert d['start']['reason'] == 'start' and d['start']['run_theme'] == 'lager', d['start']
        assert p['title'] == name and d['start']['default_theme'] == 'platzhalter', (p['title'], d['start'])
        e.fake('two-projects')
        wait_fake(e, 'two-projects')
        p = start_panel(e.dump())
        assert [x['theme'] for x in p['projects']] == ['platzhalter', 'platzhalter'], p['projects']
        tap(e, 'enter')
        d = chosen(e)
        assert d['start']['chosen']['how'] == 'continue', d['start']
        assert d['theme'] == 'lager' and d['map'] == 'lager2' and d['player']['tile'] == [25, 22], (
            d['theme'], d['map'], d['player']['tile'])
        print('      Neustart nach lager/lager2 (client.json theme platzhalter): Titel %r, Fortsetzen -> lager2 25,22' % name)
        no_errors(e, d)
    finally:
        e.write_state('world.json', before if isinstance(before, dict) else EMPTY_WORLD)
