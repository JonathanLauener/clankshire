"""C2 projects and travel (mod/clankshire/src/systems/projects.js, ui/projects.js, travel.js; Spec 04 §11, Spec 05 §2).

world.json gets an entry per space (auto entries for spaces nobody set up), travel switches map, theme and figures and
restores the position, a gate opens the list (cancel: one tile back), G to an agent of another project travels and
stands next to its figure, keys follow Spec 05 §2, residents of world.json take effect without a restart, a restart
keeps project and position. The fake source (debug:fake) gives the spaces, except in test_project_restart (a real space
of the instance, closed again at the end).
"""
import json
import time

EMPTY = {'format': 1, 'projects': {}}
TWO = {'format': 1, 'projects': {
    'local:sp1': {'name': 'Teichner', 'theme': 'platzhalter', 'map': 'testfeld', 'residents': None},
    'local:sp2': {'name': 'Werkstatt', 'theme': 'lager', 'map': 'lager', 'residents': None},
}}


# ---- helpers ------------------------------------------------------------------------------------------------
def tap(e, key):
    e.clankshire('key:down:' + key)
    e.clankshire('key:up:' + key)


def world(e):
    return e.read_json(e.state_path('world.json')) or {}


def reset_world(e, obj):
    """world.json while no world runs (the old one would write its entries over ours)."""
    if e.status().get('layout') == 'clankshire':
        e.do('layout.switch', {'name': 'main'})
        e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main')
        time.sleep(0.3)
    e.write_state('world.json', obj)


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')
    pj = d['systems']['projects']
    assert pj.get('error') is None, pj.get('error')


def pj(d):
    return d['systems']['projects']


def panel(d):
    p = d.get('panel') if d else None
    return p if p and p.get('id') == 'projects' and p.get('open') else None


def fake(e, name):
    e.clankshire('debug:fake:%s:paused' % name)
    return e.wait(lambda: (lambda d: d if d and (d['systems']['agents'].get('fake') or {}).get('name') == name
                           and not d['systems']['agents'].get('loading') else None)(e.try_dump(0.5)), 4,
                  what='fake source %s' % name)


def settled(e, key, timeout=4):
    """The travel is over: the project is key, no fade, the figures are those of the project."""
    return e.wait(lambda: (lambda d: d if d and d['project'] == key and pj(d)['travel']['phase'] is None
                           and d['systems']['agents']['project'] == key else None)(e.try_dump(0.5)), timeout,
                  what='travel to %s over' % key)


def travel(e, key):
    e.clankshire('debug:projects:travel:' + key)
    return settled(e, key)


def agents_of(d):
    return sorted(f['agent'] for f in d['figures'] if f.get('agent'))


def theme_tpl(e, theme):
    return e.manifest_raw()['themes'][theme]['map_template']


def spawn(e, theme, map):
    s = e.manifest(theme)['maps'][map]['spawns']
    return s.get('tor') or s['default']


def wait_pos(e, map, tile):
    return e.wait(lambda: (lambda p: p if p and (p.get('maps') or {}).get(map, [None, None])[:2] == tile else None)(
        e.read_json(e.state_path('positions.json'))), 3, what='positions.json %s %s' % (map, tile))


def tp(e, tile, map=None):
    e.clankshire('debug:tp:%d,%d%s' % (tile[0], tile[1], (',' + map) if map else ''))
    return e.wait(lambda: (lambda d: d if d and d['player']['tile'] == tile else None)(e.try_dump(0.5)), 2,
                  what='player on %s' % tile)


def fake_runs(d, what):
    return [x for x in (d.get('fake_log') or []) if x.get('verb') == 'run' and x.get('terminal') == what]


# ---- tests --------------------------------------------------------------------------------------------------
def test_project_entries(e):
    """Two spaces in the fake: two entries in world.json with the right keys (auto: the default theme and its start
    map, not set up yet); the project list shows both as new."""
    before = world(e)
    try:
        reset_world(e, EMPTY)
        e.fresh('testfeld')
        fake(e, 'two-projects')
        wf = e.wait(lambda: (lambda w: w if {'local:sp1', 'local:sp2'} <= set(w.get('projects') or {}) else None)(world(e)), 4,
                    what='world.json entries of both spaces')
        dflt = e.manifest_raw()['default_theme']
        tpl = theme_tpl(e, dflt)
        for key, name in (('local:sp1', 'Teichner'), ('local:sp2', 'Werkstatt')):
            assert wf['projects'][key] == {'name': name, 'map': tpl, 'theme': dflt, 'residents': None, 'auto': True}, wf['projects'][key]
        d = e.dump()
        rows = pj(d)['rows']
        assert [(r['key'], r['name'], r['entry'], r['auto'], r['realm']) for r in rows] == [
            ('local:sp1', 'Teichner', False, True, 'local'), ('local:sp2', 'Werkstatt', False, True, 'local')], rows
        assert [(r['counts']['working'], r['counts']['waiting'], r['counts']['done']) for r in rows] == [(1, 1, 1), (2, 1, 0)], rows
        print('      world.json: %s' % {k: wf['projects'][k] for k in ('local:sp1', 'local:sp2')})
        no_errors(e, d)
    finally:
        reset_world(e, before or EMPTY)


def test_project_keys(e):
    """Project keys (Spec 05 §2) for shared_core self, a machine name and null; spaces with machine null and with a
    machine (id with prefix)."""
    before = world(e)
    try:
        for core, want in (('self', ['shared:sp1', 'local:sp3']), ('burg', ['local:sp1', 'shared:sp3']),
                           (None, ['local:sp1', 'local:sp3']), ('absent', ['local:sp1', 'local:sp3'])):
            reset_world(e, EMPTY)
            c = {'format': 1}
            if core != 'absent':
                c['shared_core'] = core
            e.fresh('testfeld', client=c)
            fake(e, 'two-projects-machines')
            d = e.wait(lambda: (lambda x: x if x and [r['key'] for r in pj(x)['rows']] == want else None)(e.try_dump(0.5)), 3,
                       what='rows %s' % want)
            wf = e.wait(lambda: (lambda w: w if set(want) <= set(w.get('projects') or {}) else None)(world(e)), 3,
                        what='world.json %s' % want)
            realms = [r['realm'] for r in pj(d)['rows']]
            print('      shared_core %r: %s (%s)' % (core, want, realms))
            assert realms == [k.split(':')[0] for k in want], realms
            assert wf['projects'][want[1]]['name'] == 'Burgprojekt', wf['projects']
            no_errors(e, d)
    finally:
        reset_world(e, before or EMPTY)


def test_project_travel(e):
    """Travel switches theme, map and figures (testfeld of platzhalter, lager of lager), selects the space in the app
    (fake: recorded), and travelling back restores the position."""
    before = world(e)
    try:
        reset_world(e, TWO)
        e.fresh('testfeld')
        fake(e, 'two-projects')
        d = travel(e, 'local:sp1')
        assert (d['theme'], d['map']) == ('platzhalter', 'testfeld'), (d['theme'], d['map'])
        assert agents_of(d) == ['t1', 't2', 't3'], agents_of(d)
        tp(e, [12, 4])
        wait_pos(e, 'testfeld', [12, 4])
        e.clankshire('debug:projects:travel:local:sp2')
        time.sleep(0.05)
        mid = e.dump()
        assert pj(mid)['travel']['phase'] in ('out', 'in', None), pj(mid)['travel']
        d = settled(e, 'local:sp2')
        sp = spawn(e, 'lager', 'lager')
        assert (d['theme'], d['map'], d['player']['tile']) == ('lager', 'lager', sp[:2]), (d['theme'], d['map'], d['player']['tile'])
        assert agents_of(d) == ['t4', 't5', 't6'], agents_of(d)
        last = pj(d)['travel']['last']
        assert last['key'] == 'local:sp2' and last['from'] == 'local:sp1' and last['by'] == 'tor', last
        sel = e.wait(lambda: (lambda x: x if x and fake_runs(x, 'space.select') else None)(e.try_dump(0.5)), 2, what='space.select')
        runs = fake_runs(sel, 'space.select')
        assert json.loads(runs[-1]['args'][0]) == {'id': 'sp2'}, runs
        c = e.read_json(e.state_path('client.json')) or {}
        assert c.get('last_project') == 'local:sp2', c
        print('      sp1 platzhalter/testfeld %s -> sp2 lager/lager am Tor %s, space.select %s' % (
            agents_of(d), sp[:2], runs[-1]['args']))
        d = travel(e, 'local:sp1')
        assert (d['theme'], d['map'], d['player']['tile']) == ('platzhalter', 'testfeld', [12, 4]), (d['theme'], d['map'], d['player']['tile'])
        assert pj(d)['travel']['last']['by'] in ('pos', 'tile'), pj(d)['travel']['last']
        assert agents_of(d) == ['t1', 't2', 't3'], agents_of(d)
        print('      zurück nach sp1: testfeld 12,4 wiederhergestellt')
        no_errors(e, d)
    finally:
        reset_world(e, before or EMPTY)


def test_project_gate(e):
    """Walking into the gate opens the list; cancelling puts the player one tile back, in front of the gate; E on the
    gate opens it too; Enter in the list travels."""
    before = world(e)
    try:
        reset_world(e, TWO)
        e.fresh('testfeld')
        fake(e, 'two-projects-far')                   # one agent in sp1: no figure walks between the gate and E
        travel(e, 'local:sp1')
        gate = [p for p in e.manifest('platzhalter')['maps']['testfeld']['portals'] if p['kind'] == 'gate'][0]['at']
        tor = spawn(e, 'platzhalter', 'testfeld')[:2]
        tp(e, tor)
        e.clankshire('key:down:left')
        d = e.wait(lambda: (lambda x: x if panel(x) else None)(e.try_dump(0.5)), 3, what='projects panel from the gate')
        e.clankshire('key:up:left')
        p = panel(d)
        assert p['gate'] == gate and p['view'] == 'list', p
        assert d['player']['tile'] == gate, ('the player stands on the gate', d['player']['tile'])
        assert p['row_id'] == 'project:local:sp1', p
        tap(e, 'escape')
        d = e.wait(lambda: (lambda x: x if x and not panel(x) else None)(e.try_dump(0.5)), 2, what='panel closed')
        assert d['player']['tile'] == tor and d['player']['tile'] != gate, d['player']['tile']
        print('      Tor %s betreten: Liste offen; Abbrechen: Spieler auf %s (Blick %s)' % (gate, d['player']['tile'], d['player']['dir']))
        assert d['player']['dir'] == 'left', d['player']['dir']
        # E in front of the gate: the list, cancel leaves the player where it is
        tap(e, 'e')
        d = e.wait(lambda: (lambda x: x if panel(x) else None)(e.try_dump(0.5)), 2, what='panel by E')
        assert panel(d)['how'] == 'interact', panel(d)
        tap(e, 'escape')
        d = e.wait(lambda: (lambda x: x if x and not panel(x) else None)(e.try_dump(0.5)), 2, what='panel closed')
        assert d['player']['tile'] == tor, d['player']['tile']
        # through the gate to the other project
        tap(e, 'e')
        e.wait(lambda: (lambda x: x if panel(x) else None)(e.try_dump(0.5)), 2, what='panel by E')
        tap(e, 'down')
        assert panel(e.dump())['row_id'] == 'project:local:sp2', panel(e.dump())
        tap(e, 'enter')
        d = settled(e, 'local:sp2')
        assert d['map'] == 'lager' and d['panel'] is None and pj(d)['travel']['last']['via'] == 'gate', (d['map'], pj(d)['travel']['last'])
        print('      E am Tor, Enter auf Werkstatt: Reise nach lager')
        # walking into the gate and travelling: the position saved for testfeld is in front of the gate, not in it,
        # so the way back does not put the player into the gate
        travel(e, 'local:sp1')
        tp(e, tor)
        e.clankshire('key:down:left')
        e.wait(lambda: (lambda x: x if panel(x) else None)(e.try_dump(0.5)), 3, what='projects panel from the gate')
        e.clankshire('key:up:left')
        tap(e, 'down')
        tap(e, 'enter')
        settled(e, 'local:sp2')
        wait_pos(e, 'testfeld', tor)
        d = travel(e, 'local:sp1')
        assert d['map'] == 'testfeld' and d['player']['tile'] == tor and d['player']['tile'] != gate, d['player']['tile']
        print('      Durchs Tor gereist und zurück: Spieler auf %s, nicht im Tor %s' % (d['player']['tile'], gate))
        no_errors(e, d)
    finally:
        reset_world(e, before or EMPTY)


def test_project_teleport(e):
    """G to the notice of an agent in another project: travel there, then next to its figure."""
    before = world(e)
    try:
        reset_world(e, TWO)
        e.fresh('testfeld')
        fake(e, 'two-projects-far')
        travel(e, 'local:sp1')
        e.wait(lambda: (lambda x: x if x and any(n.get('agent') == 't4' for n in x['systems']['notices']['list']) else None)(
            e.try_dump(0.5)), 3, what='notice of t4')
        tap(e, 'g')
        d = settled(e, 'local:sp2')
        d = e.wait(lambda: (lambda x: x if x and pj(x)['travel']['phase'] is None and (pj(x)['travel']['last'] or {}).get('teleport')
                            else None)(e.try_dump(0.5)), 3, what='teleport after travel')
        last = pj(d)['travel']['last']
        assert last['via'] == 'teleport' and last['agent'] == 't4' and last['teleport']['ok'], last
        fig = [f for f in d['figures'] if f.get('agent') == 't4'][0]
        pt = d['player']['tile']
        assert d['map'] == fig['map'] == 'lager', (d['map'], fig['map'])
        assert abs(pt[0] - fig['tile'][0]) + abs(pt[1] - fig['tile'][1]) <= 3, (pt, fig['tile'])
        print('      G aus sp1: Reise nach sp2, Spieler %s neben %s auf %s (%s)' % (pt, fig['id'], fig['tile'], last['teleport']['how']))
        no_errors(e, d)
    finally:
        reset_world(e, before or EMPTY)


def test_project_panel(e):
    """P opens the list (groups, counters, here); U changes map or theme of another project (saved) and of the current
    one (saved at the black moment of a travel); N records space.new in the fake source."""
    before = world(e)
    try:
        reset_world(e, TWO)
        e.fresh('testfeld')
        fake(e, 'two-projects')
        travel(e, 'local:sp1')
        tap(e, 'p')
        d = e.wait(lambda: (lambda x: x if panel(x) else None)(e.try_dump(0.5)), 2, what='panel by P')
        p = panel(d)
        assert [r['id'] for r in p['rows']] == ['head:shared', 'none:shared', 'head:local', 'project:local:sp1', 'project:local:sp2'], p['rows']
        assert p['row_id'] == 'project:local:sp1', p
        print('      Liste: %s' % [r['text'] for r in p['rows']])
        # U on another project: saved
        tap(e, 'down')
        tap(e, 'u')
        p = panel(e.dump())
        assert p['view'] == 'change' and p['change']['key'] == 'local:sp2' and p['change']['map'] == 'lager', p
        tap(e, 'up')                                  # map line
        tap(e, 'right')
        p = panel(e.dump())
        new_map = p['change']['map']
        assert new_map != 'lager' and new_map in p['change']['maps'], p['change']
        tap(e, 'down')
        tap(e, 'enter')
        e.wait(lambda: world(e)['projects']['local:sp2'].get('map') == new_map, 2, what='world.json sp2 map %s' % new_map)
        p = panel(e.dump())
        assert p['view'] == 'list' and p['msg'] == {'key': 'saved'}, p
        assert world(e)['projects']['local:sp2'] == {'name': 'Werkstatt', 'theme': 'lager', 'map': new_map, 'residents': None}
        # N: the form, recorded in the fake source
        tap(e, 'n')
        p = panel(e.dump())
        assert p['view'] == 'new' and p['form']['row'] == 'name', p
        e.clankshire('debug:projects:type:Neues%20Lager')
        tap(e, 'down')
        e.clankshire('debug:projects:type:%2Ftmp')
        tap(e, 'down')
        p = panel(e.dump())
        assert p['form']['row'] == 'theme' and p['form']['name'] == 'Neues Lager' and p['form']['folder'] == '/tmp', p['form']
        tap(e, 'right')
        theme = panel(e.dump())['form']['theme']
        tap(e, 'down')
        tap(e, 'enter')
        d = e.wait(lambda: (lambda x: x if x and fake_runs(x, 'space.new') else None)(e.try_dump(0.5)), 2, what='space.new recorded')
        assert json.loads(fake_runs(d, 'space.new')[-1]['args'][0]) == {'name': 'Neues Lager', 'folder': '/tmp'}
        p = panel(d)
        assert p and p['view'] == 'list' and p['msg'] == {'key': 'fake'}, p
        print('      N: space.new %s aufgezeichnet (Thema %s)' % (fake_runs(d, 'space.new')[-1]['args'][0], theme))
        # U on the current project: theme lager, its start map; travel there
        tap(e, 'up')
        assert panel(e.dump())['row_id'] == 'project:local:sp1', panel(e.dump())
        tap(e, 'u')
        tap(e, 'up')
        tap(e, 'up')                                  # theme line
        p = panel(e.dump())
        assert p['change']['row'] == 'theme', p['change']
        for _ in range(len(p['change']['themes'])):
            if panel(e.dump())['change']['theme'] == 'lager':
                break
            tap(e, 'right')
        p = panel(e.dump())
        assert p['change']['theme'] == 'lager' and p['change']['map'] == 'testfeld', p['change']   # lager has testfeld too
        tap(e, 'down')                                # map line: on to lager's start map
        for _ in range(len(p['change']['maps'])):
            if panel(e.dump())['change']['map'] == theme_tpl(e, 'lager'):
                break
            tap(e, 'right')
        assert panel(e.dump())['change']['map'] == theme_tpl(e, 'lager'), panel(e.dump())['change']
        tap(e, 'down')
        tap(e, 'enter')
        d = e.wait(lambda: (lambda x: x if x and x['theme'] == 'lager' and x['map'] == theme_tpl(e, 'lager')
                            and pj(x)['travel']['phase'] is None else None)(e.try_dump(0.5)), 3, what='lager after U')
        assert d['project'] == 'local:sp1' and d['panel'] is None and pj(d)['travel']['last']['via'] == 'change', pj(d)['travel']['last']
        assert world(e)['projects']['local:sp1'] == {'name': 'Teichner', 'theme': 'lager', 'map': theme_tpl(e, 'lager'), 'residents': None}
        print('      U am aktuellen Projekt: lager/%s, Reise am Ort' % d['map'])
        no_errors(e, d)
    finally:
        reset_world(e, before or EMPTY)


def test_project_residents(e):
    """residents of world.json, else the map's; an edit of world.json takes effect without a restart."""
    before = world(e)
    try:
        reset_world(e, {'format': 1, 'projects': {'local:sp1': {'name': 'Lager', 'theme': 'lager', 'map': 'lager', 'residents': ['edda']}}})
        e.fresh('lager')
        fake(e, 'residents')
        d = travel(e, 'local:sp1')
        ids = lambda x: sorted(f['id'] for f in x['figures'] if not f.get('test'))
        assert ids(d) == ['edda'], ids(d)
        w = world(e)
        w['projects']['local:sp1']['residents'] = ['edda', 'bruno']
        e.write_state('world.json', w)
        d = e.wait(lambda: (lambda x: x if x and ids(x) == ['bruno', 'edda'] else None)(e.try_dump(0.5)), 5, what='residents edda, bruno')
        print('      residents [edda] -> [edda, bruno] ohne Neustart (Neuladungen %d)' % pj(d)['reloads'])
        w = world(e)
        w['projects']['local:sp1']['residents'] = None
        e.write_state('world.json', w)
        mp = e.manifest('lager')['maps']['lager']['residents']
        d = e.wait(lambda: (lambda x: x if x and ids(x) == sorted(mp) else None)(e.try_dump(0.5)), 5, what='the map residents')
        print('      residents null -> die der Karte %s' % sorted(mp))
        # an entry nobody set up ("auto", as the system writes for every space): its residents count too, and an edit
        # of them takes effect without a restart
        w = world(e)
        w['projects']['local:sp1'].update({'auto': True, 'residents': ['edda']})
        e.write_state('world.json', w)
        e.wait(lambda: (lambda x: x if x and ids(x) == ['edda'] else None)(e.try_dump(0.5)), 5, what='auto entry: edda')
        w = world(e)
        assert w['projects']['local:sp1'].get('auto') is True, w['projects']['local:sp1']
        w['projects']['local:sp1']['residents'] = ['bruno']
        e.write_state('world.json', w)
        d = e.wait(lambda: (lambda x: x if x and ids(x) == ['bruno'] else None)(e.try_dump(0.5)), 5, what='auto entry: bruno')
        print('      auto-Eintrag: residents [edda] -> [bruno] ohne Neustart')
        no_errors(e, d)
    finally:
        reset_world(e, before or EMPTY)


def test_project_restart(e):
    """A real space of the instance: travel there (space.select in the app), restart the instance: same project, same
    position."""
    before = world(e)
    sid = None
    try:
        reset_world(e, EMPTY)
        e.fresh('testfeld')
        r = e.do('space.new', {'name': 'C2 Reise'})
        sid = (r.get('result') or r).get('space') if isinstance(r, dict) else None
        assert sid, r
        key = 'local:' + sid.split('/')[-1]
        e.wait(lambda: (lambda x: x if x and key in [p['key'] for p in pj(x)['rows']] else None)(e.try_dump(0.5)), 4, what='row %s' % key)
        e.clankshire('focus')
        d = travel(e, key)
        dflt = e.manifest_raw()['default_theme']
        assert (d['theme'], d['map']) == (dflt, theme_tpl(e, dflt)), (d['theme'], d['map'])
        sel = e.wait(lambda: (lambda x: x if x and [s for s in pj(x)['travel']['selects'] if s['key'] == key] else None)(e.try_dump(0.5)),
                     3, what='space.select in the app')
        s = [s for s in pj(sel)['travel']['selects'] if s['key'] == key][-1]
        assert s['ok'] and s['via'] == 'app', s
        rows = e.tile_rows(e.manifest(dflt)['maps'][d['map']])
        sp = spawn(e, dflt, d['map'])
        cand = [[sp[0] + dx, sp[1] + dy] for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2), (3, 1), (-3, 1))]
        tile = next(t for t in cand if rows[t[1]][t[0]] == '.')
        tp(e, tile)
        wait_pos(e, d['map'], tile)
        print('      echter Space %s (%s): Reise, space.select ok, Spieler %s' % (sid, key, tile))
        e.dev('stop')
        e.start()
        d = e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.5)), 10, what='world after restart')
        d = e.wait(lambda: (lambda x: x if x and x['systems']['agents']['syncs'] > 0 else None)(e.try_dump(0.5)), 5, what='first sync')
        assert d['project'] == key and d['map'] == theme_tpl(e, dflt) and d['player']['tile'] == tile, (d['project'], d['map'], d['player']['tile'])
        print('      Neustart: Projekt %s, %s %s' % (d['project'], d['map'], d['player']['tile']))
        no_errors(e, d)
    finally:
        if sid:
            e.do('space.close', {'id': sid, 'confirmed': True})
        reset_world(e, before or EMPTY)
