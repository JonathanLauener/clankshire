"""T4 (#66): the second theme buero (start-up loft, extends lager) in the app. With client.json "theme": "buero" the
world starts on the map buero (map_template), with its fine collision (collision_px 8), its own leader and figures,
the lager cast inherited; the dialog background follows the areas; with one space the residents of buero stand at
their homes; back to lager without errors."""
LAGER, BUERO = 'lager', 'buero'
GRID = {'format': 1, 'movement': 'grid'}


def info(d):
    ti = d.get('theme_info')
    assert ti, 'no theme_info in the dump'
    return ti


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def tp(e, x, y, map_id):
    e.clankshire('debug:tp:%d,%d,%s' % (x, y, map_id))
    return e.wait(lambda: (lambda d: d if d['player']['map'] == map_id and d['player']['tile'] == [x, y]
                           and not d['player']['moving'] else None)(e.dump()), 3, what='player on %s %d,%d' % (map_id, x, y))


def test_buero_start_and_map(e):
    """Theme buero: chain buero -> lager -> platzhalter, leader ethan, map buero with collision_px 8 drawn, its five own
    figures and the inherited lager figures in the bake, the dialog background of an area and of the map."""
    th = e.manifest(BUERO)
    mp = th['maps'][BUERO]
    assert mp['collision_px'] == 8 and len(mp['collision']) == mp['size'][1] * mp['tile'] // 8, mp['size']
    s = mp['spawns']['default']
    d, _ = e.fresh(BUERO, client=dict(GRID, theme=BUERO))
    ti = info(d)
    assert ti['id'] == BUERO and ti['chain'] == [BUERO, LAGER, 'platzhalter'], ti
    assert d['map'] == BUERO, d['map']
    raw = e.manifest_raw()['themes'][BUERO]
    assert raw['leader'] == 'ethan' and raw['map_template'] == BUERO, (raw['leader'], raw['map_template'])
    assert {'maya', 'ethan', 'jade', 'nina', 'noah', 'edda'} <= set(th['characters']), sorted(th['characters'])
    d = tp(e, s[0], s[1], BUERO)
    d = e.wait(lambda: (lambda x: x if x['renders'] > 0 and x.get('depth') else None)(e.dump()), 3, what='buero drawn')
    rows = e.tile_rows(mp)
    area = next((a for a in mp['areas'] for y in range(a['rect'][1], a['rect'][1] + a['rect'][3])
                 for x in range(a['rect'][0], a['rect'][0] + a['rect'][2]) if rows[y][x] == '.'), None)
    assert area, 'no walkable tile in any area of buero'
    ax, ay = next((x, y) for y in range(area['rect'][1], area['rect'][1] + area['rect'][3])
                  for x in range(area['rect'][0], area['rect'][0] + area['rect'][2]) if rows[y][x] == '.')
    bg = info(tp(e, ax, ay, BUERO))['dialog_bg']
    first = next(a for a in mp['areas'] if a['rect'][0] <= ax < a['rect'][0] + a['rect'][2]
                 and a['rect'][1] <= ay < a['rect'][1] + a['rect'][3])
    assert (bg['map'], bg['source'], bg['area'], bg['from']) == (BUERO, 'area', first['id'], BUERO), bg
    no_errors(e, e.dump())


def test_buero_residents_at_home(e):
    """With one space on buero (fake scenario residents) the residents with a home stand there."""
    mp = e.manifest(BUERO)['maps'][BUERO]
    homes = mp['homes']
    try:
        e.write_state('world.json', {'format': 1, 'projects': {'local:sp1': {'map': BUERO, 'theme': BUERO}}})
        d, _ = e.fresh(BUERO, client=dict(GRID, theme=BUERO))
        if 'agents' not in (d.get('systems') or {}):
            e.skip('no system "agents" in this tree')
        e.clankshire('debug:fake:residents:paused')

        def ok():
            x = e.dump()
            if x['project'] != 'local:sp1':
                return None
            figs = {f['id']: f for f in x['figures'] if not f.get('test')}
            for r, at in homes.items():
                f = figs.get(r)
                if not f or f['moving'] or f['map'] != BUERO or f['tile'] != at:
                    return None
            return x
        d = e.wait(ok, 6, interval=0.2, what='the residents of buero at their homes %r' % homes)
        no_errors(e, d)
    finally:
        e.write_state('world.json', {'format': 1, 'projects': {}})


def test_buero_back_to_lager(e):
    """Switching from buero back to lager loads lager's map template without errors."""
    e.fresh(BUERO, client=dict(GRID, theme=BUERO))
    d, _ = e.fresh('lager2', client=dict(GRID, theme=LAGER))
    assert info(d)['id'] == LAGER and d['map'] == 'lager2', (info(d)['id'], d['map'])
    no_errors(e, d)
