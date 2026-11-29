"""T1 theme packages in the app: the theme the world shows (world.json per project, client.json "theme", world.json
of older files, the content's default), switching with debug:set:theme:<id>, where every part comes from (own or inherited, dump
theme_info.parts), the dialog background for a tile (outside, tent, the area at the fire, inherited), the close-up
of every character and the lines in the chosen language (Spec 01 §0, Spec 04 §5)."""
import time

BASE, LAGER = 'platzhalter', 'lager'


def info(d):
    ti = d.get('theme_info')
    assert ti, 'no theme_info in the dump'
    return ti


def clean_world(e):
    e.write_state('world.json', {'format': 1, 'projects': {}})


def tp(e, x, y, map_id):
    e.clankshire('debug:tp:%d,%d,%s' % (x, y, map_id))
    return e.wait(lambda: (lambda d: d if d['player']['map'] == map_id and d['player']['tile'] == [x, y] else None)(e.dump()),
                  3, what='player on %s %d,%d' % (map_id, x, y))


def no_errors(d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']


def test_theme_default_and_parts(e):
    """Without a choice the content's default theme (lager) shows; the dump names the chain and where each part
    comes from: the map testfeld, the placeholder figure, the lines and the dialog background from platzhalter."""
    clean_world(e)
    d, _ = e.fresh('testfeld', client={'format': 1})
    ti = info(d)
    assert d['theme'] == LAGER and ti['id'] == LAGER, (d['theme'], ti['id'])
    assert ti['by'] == 'default' and ti['chain'] == [LAGER, BASE], ti
    assert sorted(ti['available']) == sorted(e.manifest_raw()['themes']) and {LAGER, BASE} <= set(ti['available']) and (ti['default'], ti['base']) == (LAGER, BASE), ti
    p = ti['parts']
    want = {'maps.testfeld': BASE, 'maps.testfeld/haus': BASE, 'maps.lager': LAGER, 'maps.lager/zelt_kommando': LAGER,
            'characters.edda': LAGER, 'characters.platzhalter': BASE, 'ui': LAGER, 'cast': LAGER, 'lines': BASE,
            'dialog.bg': BASE, 'fallback_character': BASE, 'extra_name': LAGER,
            'ui.colors.backdrop': BASE,           # ui is lager's, its backdrop colour still comes from platzhalter
            'sounds': LAGER}                      # E4: lager's own sounds (mksfx.py), inherited by buero
    assert {k: p.get(k) for k in want} == want, {k: p.get(k) for k in want}
    assert ti['name'] == 'Mercenary camp', ti['name']
    assert d['player']['char'] == 'du' and d['map'] == 'testfeld', (d['player']['char'], d['map'])
    bg = ti['dialog_bg']
    assert (bg['map'], bg['source'], bg['from']) == ('testfeld', 'theme', BASE), bg
    # the start menu: lager has no title and no own dialog.bg, but its start map has a dialog_bg: that one, not the
    # placeholder's background
    assert (ti['title']['source'], ti['title']['from']) == ('map', LAGER), ti['title']
    no_errors(d)


def test_theme_dialog_background_per_tile(e):
    """Dialog background at the player's tile: the camp outside (map), the area "feuer" (own picture), the command
    tent (own picture), the sleeping tent (none: the theme's, inherited from platzhalter)."""
    clean_world(e)
    e.fresh(LAGER, client={'format': 1})
    cases = [((45, 19, LAGER), ('map', None, LAGER)), ((31, 14, LAGER), ('area', 'feuer', LAGER)),
             ((33, 15, LAGER), ('area', 'feuer', LAGER)), ((6, 6, 'lager/zelt_kommando'), ('map', None, LAGER)),
             ((6, 6, 'lager/zelt_schlaf'), ('theme', None, BASE)), ((10, 4, 'testfeld'), ('theme', None, BASE))]
    for (x, y, m), (source, area, frm) in cases:
        bg = info(tp(e, x, y, m))['dialog_bg']
        assert (bg['map'], bg['tile'], bg['source'], bg['area'], bg['from']) == (m, [x, y], source, area, frm), bg
        assert bg['size'] == [320, 180] and bg['file'] and bg['file'].startswith('data/clankshire/build/themes/'), bg
    d = e.dump()
    no_errors(d)


def test_theme_closeups_and_lines(e):
    """Close-up of every character: one picture per slot (edda, mira, bruno, till: dialog.idle, dialog.think and
    the 26 reserved feelings, 512 x 672, package T2; baked are only the slots the view uses, at 1 .. 4, package T3),
    else the sprite enlarged (du: its own walk sheet of 32 x 32,
    anselm and platzhalter: the placeholder figure). Lines and theme texts follow the language (debug:set:lang)."""
    clean_world(e)
    d, _ = e.fresh(LAGER, client={'format': 1})
    cu = info(d)['closeups']
    for c in ('edda', 'mira', 'bruno', 'till'):
        assert (cu[c]['source'], cu[c]['from'], cu[c]['size']) == ('closeup', LAGER, [512, 672]), cu[c]
        # baked: exactly the slots the view uses (T3), never a feeling
        assert set(cu[c]['slots']) == {'dialog.idle', 'dialog.talk', 'dialog.think'} and cu[c]['factors'] == 4, cu[c]
    for c, frm, size in (('anselm', BASE, [32, 48]), ('platzhalter', BASE, [32, 48]), ('du', LAGER, [32, 32])):
        assert (cu[c]['source'], cu[c]['from'], cu[c]['size'], cu[c]['slots']) == ('sprite', frm, size, ['dialog.idle']), cu[c]
        assert cu[c]['factors'] >= 3, cu[c]
    ti = info(d)
    assert ti['lines']['edda']['greeting'] == 'Speak. Time is running.', ti['lines']['edda']
    assert len(ti['lines']['bruno']['ack']) == 3 and ti['lines']['bruno']['ack'][0] == "Alright, I'll hammer that out."
    assert ti['lines']['du'] == {'greeting': 'Hello.', 'ack': ["Alright, I'll look into that.", 'On it.', 'Understood, starting now.']}, \
        'a character without lines speaks the theme lines (inherited from platzhalter)'
    assert ti['extra_name'] == 'Mercenary 1', ti['extra_name']
    try:
        e.clankshire('debug:set:lang:de')
        d = e.wait(lambda: (lambda x: x if x['lang'] == 'de' else None)(e.dump()), 3, what='lang de')
        ti = info(d)
        assert ti['lines']['edda']['greeting'] == 'Sprich. Die Zeit läuft.', ti['lines']['edda']
        assert ti['lines']['mira']['ack'][0] == 'Gut, ich sehe mir das an.', ti['lines']['mira']
        assert (ti['extra_name'], ti['name']) == ('Söldner 1', 'Söldnerlager'), (ti['extra_name'], ti['name'])
    finally:
        e.clankshire('debug:set:lang:en')
    no_errors(e.dump())


def test_theme_switch(e):
    """debug:set:theme switches at once: to the base theme (its map, its figure; figures on maps it lacks go away),
    back to lager on the same map and tile; an unknown theme leaves the theme as it is and shows an error."""
    clean_world(e)
    e.fresh(LAGER, client={'format': 1})
    e.clankshire('debug:spawn:2:stand')
    d = e.dump()
    # Only the test figures: the residents of the instance's space stand on lager too (agents system, Spec 03 §4).
    assert len([f for f in d['figures'] if f['map'] == LAGER and f.get('test')]) == 2, d['figures']
    e.clankshire('debug:set:theme:%s' % BASE)
    d = e.wait(lambda: (lambda x: x if x['theme'] == BASE else None)(e.dump()), 3, what='theme platzhalter')
    ti = info(d)
    assert ti['by'] == 'client' and ti['chain'] == [BASE] and ti['switches'] == 1, ti
    assert d['map'] == 'testfeld' and d['player']['map'] == 'testfeld' and d['player']['tile'] == [10, 4], (d['map'], d['player'])
    assert d['player']['char'] == BASE, d['player']['char']
    assert d['figures'] == [], 'figures of the lager map must go: %r' % d['figures']
    assert set(ti['parts'].values()) == {BASE}, ti['parts']
    assert sorted(ti['closeups']) == [BASE] and ti['closeups'][BASE]['source'] == 'sprite', ti['closeups']
    assert (ti['dialog_bg']['source'], ti['dialog_bg']['from']) == ('theme', BASE), ti['dialog_bg']
    assert (ti['name'], ti['extra_name']) == ('Placeholder', 'Agent 1'), (ti['name'], ti['extra_name'])
    no_errors(d)
    tp(e, 3, 8, 'testfeld')
    e.clankshire('debug:set:theme:%s' % LAGER)
    d = e.wait(lambda: (lambda x: x if x['theme'] == LAGER else None)(e.dump()), 3, what='theme lager')
    ti = info(d)
    assert d['map'] == 'testfeld' and d['player']['tile'] == [3, 8], 'same map and tile: %r' % d['player']
    assert d['player']['char'] == 'du' and ti['switches'] == 2, (d['player']['char'], ti['switches'])
    assert ti['parts']['maps.testfeld'] == BASE and ti['parts']['maps.lager'] == LAGER, ti['parts']
    assert any(ev['type'] == 'theme.changed' and ev['data']['theme'] == LAGER for ev in d['events']), 'no theme.changed event'
    no_errors(d)
    e.clankshire('debug:set:theme:gibts-nicht')
    time.sleep(0.2)
    d = e.wait(lambda: (lambda x: x if x['errors'] else None)(e.dump()), 3, what='error for the unknown theme')
    ti = info(d)
    assert d['theme'] == LAGER and ti['unknown'] == ['gibts-nicht'] and ti['switches'] == 2, ti
    assert any('unknown theme gibts-nicht' in x['msg'] for x in d['errors']), d['errors']
    # chosen again after the errors were cleared and another pick: the error shows again
    e.clankshire('debug:clear:errors')
    e.clankshire('debug:set:theme:%s' % LAGER)
    e.wait(lambda: (lambda x: x if x['errors'] == [] and info(x)['unknown'] is None else None)(e.dump()), 3, what='errors cleared')
    e.clankshire('debug:set:theme:gibts-nicht')
    d = e.wait(lambda: (lambda x: x if x['errors'] else None)(e.dump()), 3, what='error for the unknown theme again')
    assert any('unknown theme gibts-nicht' in x['msg'] for x in d['errors']), d['errors']
    e.clankshire('debug:set:theme:%s' % LAGER)
    e.clankshire('debug:clear:errors')


def no_spaces(e):
    """A world without any space (fake scenario empty, package B1): no project is chosen on its own, whatever spaces
    the instance has (the agents system picks a space even without agents, Spec 03 §4)."""
    e.clankshire('debug:fake:empty')
    return e.wait(lambda: (lambda x: x if (x['systems']['agents'].get('fake') or {}).get('name') == 'empty'
                           and not x['systems']['agents']['pending_build'] and x['project'] is None else None)(e.dump()),
                  5, interval=0.1, what='fake scenario empty, no project')


def test_theme_per_project(e):
    """world.json projects.<key>.theme wins over the setting client.json "theme" for the current project
    (debug:set:project:<key> sets it for the run); without a project the setting applies again."""
    try:
        e.write_state('world.json', {'format': 1, 'projects': {'local:sp1': {'map': 'testfeld', 'theme': BASE},
                                                               'local:sp2': {'map': 'testfeld'}}})
        e.fresh(LAGER, client={'format': 1, 'theme': LAGER})
        d = no_spaces(e)
        assert (d['theme'], info(d)['by'], d['project']) == (LAGER, 'client', None), (d['theme'], info(d)['by'], d['project'])
        e.clankshire('debug:set:project:local:sp1')
        d = e.wait(lambda: (lambda x: x if x['theme'] == BASE else None)(e.dump()), 3, what='theme of the project')
        ti = info(d)
        assert (d['project'], ti['by'], ti['requested'], ti['chain']) == ('local:sp1', 'project', BASE, [BASE]), (d['project'], ti)
        assert d['map'] == 'testfeld', d['map']
        e.clankshire('debug:set:project:local:sp2')            # a project without its own theme: the setting
        d = e.wait(lambda: (lambda x: x if x['theme'] == LAGER else None)(e.dump()), 3, what='setting for sp2')
        assert (d['project'], info(d)['by']) == ('local:sp2', 'client'), (d['project'], info(d)['by'])
        e.clankshire('debug:set:project:local:sp1')
        e.wait(lambda: (lambda x: x if x['theme'] == BASE else None)(e.dump()), 3, what='theme of sp1 again')
        e.clankshire('debug:set:project:null')
        d = e.wait(lambda: (lambda x: x if x['theme'] == LAGER else None)(e.dump()), 3, what='no project: the setting')
        assert (d['project'], info(d)['by']) == (None, 'client'), (d['project'], info(d)['by'])
        no_errors(d)
    finally:
        clean_world(e)


def test_theme_from_state_files(e):
    """Older state files keep loading: world.json "default_theme" picks the theme when client.json has none; the
    setting client.json "theme" wins over it; positions.json with a map the theme lacks starts on its start map."""
    try:
        e.write_state('world.json', {'format': 1, 'default_theme': BASE, 'projects': {}})
        d, _ = e.fresh(LAGER, client={'format': 1})
        ti = info(d)
        assert (d['theme'], ti['by']) == (BASE, 'world'), (d['theme'], ti['by'])
        assert d['map'] == 'testfeld', 'positions.json names lager, the base theme has no lager: start map %r' % d['map']
        no_errors(d)
        d, _ = e.fresh(LAGER, client={'format': 1, 'theme': LAGER})
        ti = info(d)
        assert (d['theme'], ti['by'], d['map']) == (LAGER, 'client', LAGER), (d['theme'], ti['by'], d['map'])
        no_errors(d)
    finally:
        clean_world(e)
