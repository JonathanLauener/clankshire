"""C3 filter (mod/clankshire/src/systems/filter.js, ui/filterpanel.js; Spec 04 §8, §3, §4, §2) with the fake source.

two-projects: Teichner (t1 working, t2 blocked, t3 done) and Werkstatt (t4, t5 working, t6 error). "Only Teichner": the
overview's list, the markers, the HUD counters and badge (systems.filter.hud: what ui/hud.js drew) and the notices show only
Teichner; the error of Werkstatt stays while "show blocked always" is on and goes when it is off. One case each for
state, activity, character and text; non-matches in the world have dim. A template saved, the instance restarted,
the template loaded: the same filter. Theme lager, map lager; keys as commands (key:down:<key>).
"""
import json
import time
import urllib.parse

LAGER = 'lager'
WORLD = {'format': 1, 'projects': {'local:sp1': {'map': LAGER}, 'local:sp2': {'map': LAGER}}}
ROWS = ['projects', 'states', 'activities', 'chars', 'text', 'keepBlocked', 'template']


# ---- helpers ------------------------------------------------------------------------------------------------
def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def start(e):
    e.ensure_running()
    for _ in range(3):
        if not [o for o in e.status().get('overlays', []) if o != 'toast']:
            break
        e.do('overlay.close')
        time.sleep(0.3)
    if e.status().get('layout') == 'clankshire':
        e.do('layout.switch', {'name': 'main'})
        e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main')
        time.sleep(0.3)
    e.write_state('world.json', WORLD)
    d, _ = e.fresh(LAGER, client={'format': 1, 'sit_after_s': 0, 'free_drift_after_s': 0})
    assert d['theme'] == LAGER and d['map'] == LAGER, (d['theme'], d['map'])
    e.clankshire('debug:tp:40,20')
    return d


def load(e, name, n_agents):
    e.clankshire('debug:fake:%s:paused' % name)

    def ok(d):
        s = d['systems']['agents']
        return (s.get('fake') and s['fake']['name'] == name and not s['pending_build'] and len(d['agents']) == n_agents
                and s['figures'])
    return e.wait(lambda: (lambda d: d if ok(d) else None)(e.dump()), 6, interval=0.1, what='scenario %s' % name)


def here(e, key='local:sp1'):
    d = e.dump()
    if d['project'] != key:
        e.clankshire('debug:projects:travel:' + key)
        d = e.wait(lambda: (lambda d: d if d['project'] == key and d['systems']['projects']['travel']['phase'] is None
                            and d['systems']['agents']['project'] == key else None)(e.dump()), 5, what='project %s' % key)
    return d


def tap(e, key):
    e.clankshire('key:down:' + key)
    e.clankshire('key:up:' + key)


def panel(d, pid):
    p = d.get('panel') if d else None
    return p if p and p.get('id') == pid and p.get('open') else None


def fsys(d):
    return d['systems']['filter']


def set_filter(e, f):
    e.clankshire('debug:filter:set:' + urllib.parse.quote(json.dumps(f), safe=''))
    want = dict({'projects': [], 'states': [], 'activities': [], 'chars': [], 'text': '', 'keepBlocked': True}, **f)
    return e.wait(lambda: (lambda d: d if fsys(d)['filter'] == want else None)(e.dump()), 3, what='filter %r' % f)


def open_filter(e):
    tap(e, 'f')
    return e.wait(lambda: (lambda d: d if panel(d, 'filter') else None)(e.dump()), 3, what='filter panel')


def to_row(e, row):
    for _ in range(len(ROWS)):
        d = e.dump()
        if panel(d, 'filter')['row'] == row:
            return d
        tap(e, 's')
    raise AssertionError('row %s not reached' % row)


def close_panel(e):
    tap(e, 'escape')
    return e.wait(lambda: (lambda d: d if not d.get('panel') else None)(e.dump()), 3, what='panel closed')


def overview_rows(e):
    tap(e, 'm')
    d = e.wait(lambda: (lambda d: d if panel(d, 'overview') else None)(e.dump()), 3, what='overview open')
    p = panel(d, 'overview')
    rows = sorted(r['agent'] for r in p['rows'] if r['kind'] == 'agent')
    marks = sorted(m['agent'] for m in p['markers'] if m['kind'] == 'figure' and m['agent'])
    close_panel(e)
    return rows, marks, d


def notices_shown(d):
    return sorted(i for i in d['systems']['notices']['shown'] if not str(i).startswith('msg-'))


def dims(d):
    """dim per agent of a figure (t1 ...)."""
    return {f['agent']: f['dim'] for f in d['figures'] if not f.get('test') and f['agent']}


def resident_dims(d):
    """dim per figure without an agent (free residents)."""
    return {f['id']: f['dim'] for f in d['figures'] if not f.get('test') and not f['agent']}


def hud_is(d, counts, badge):
    """What ui/hud.js last drew (systems.filter.hud): the counters, and a badge while a filter is active."""
    h = fsys(d).get('hud')
    return bool(h) and h['counts'] == counts and bool(h['badge']) == badge and fsys(d)['counts'] == counts


def settle(e, cond, what):
    return e.wait(lambda: (lambda d: d if cond(d) else None)(e.dump()), 3, interval=0.1, what=what)


# ---- tests --------------------------------------------------------------------------------------------------
def test_filter_project_keep_blocked(e):
    """"Only Teichner" through the panel: list, markers, counters, notices show only Teichner plus the error of
    Werkstatt (show blocked always); switched off, the error goes too; the HUD badge names one project."""
    start(e)
    load(e, 'two-projects', 6)
    here(e)
    d = settle(e, lambda d: notices_shown(d) == ['t2', 't3', 't6'] and hud_is(d, {'working': 3, 'waiting': 2, 'done': 1}, False),
               'three notices, HUD counters of both projects, no badge')
    d = open_filter(e)
    p = panel(d, 'filter')
    assert p['row'] == 'projects' and [o['id'] for o in p['options']['projects']] == ['local:sp1', 'local:sp2'], p['options']
    tap(e, 'e')                                             # the option under the cursor: Teichner
    d = settle(e, lambda d: fsys(d)['filter']['projects'] == ['local:sp1'], 'filter Teichner')
    assert fsys(d)['active'] and fsys(d)['parts']['projects'] == 1, fsys(d)
    c = e.read_json(e.state_path('client.json')) or {}
    assert (c.get('filter') or {}).get('projects') == ['local:sp1'], c.get('filter')
    close_panel(e)
    d = settle(e, lambda d: notices_shown(d) == ['t2', 't3', 't6'] and hud_is(d, {'working': 1, 'waiting': 2, 'done': 1}, True),
               'notices of Teichner and the error of Werkstatt, HUD counters and badge')
    assert '1' in fsys(d)['hud']['badge'], fsys(d)['hud']
    rows, marks, _ = overview_rows(e)
    assert rows == ['t1', 't2', 't3', 't6'] and marks == ['t1', 't2', 't3'], (rows, marks)
    print('      nur Teichner, Blockierte an: Liste %s, HUD %s, Hinweise %s' % (rows, fsys(d)['hud'], notices_shown(d)))
    open_filter(e)
    to_row(e, 'keepBlocked')
    tap(e, 'e')
    d = settle(e, lambda d: fsys(d)['filter']['keepBlocked'] is False, 'keepBlocked off')
    close_panel(e)
    d = settle(e, lambda d: notices_shown(d) == ['t2', 't3'] and hud_is(d, {'working': 1, 'waiting': 1, 'done': 1}, True),
               'notices of Teichner only, HUD counters')
    rows, marks, _ = overview_rows(e)
    assert rows == ['t1', 't2', 't3'] and marks == ['t1', 't2', 't3'], (rows, marks)
    print('      Blockierte aus: Liste %s, HUD %s, Hinweise %s' % (rows, fsys(d)['hud'], notices_shown(d)))
    # only Werkstatt: the figures of Teichner are dimmed, but the blocked t2 while keepBlocked is on
    set_filter(e, {'projects': ['local:sp2']})
    d = settle(e, lambda d: dims(d).get('t1') is True, 'dims')
    dm = dims(d)
    assert dm['t1'] and dm['t3'] and not dm['t2'], dm
    rd = resident_dims(d)
    assert rd and all(rd.values()), 'free residents of Teichner: %r' % rd
    rows, marks, _ = overview_rows(e)
    assert rows == ['t2', 't4', 't5', 't6'] and marks == ['t2'], (rows, marks)
    tap(e, 'f')
    e.wait(lambda: (lambda d: d if panel(d, 'filter') else None)(e.dump()), 3, what='filter panel')
    tap(e, '0')
    d = settle(e, lambda d: not fsys(d)['active'], 'cleared')
    close_panel(e)
    d = settle(e, lambda d: hud_is(d, {'working': 3, 'waiting': 2, 'done': 1}, False), 'HUD: every agent, no badge')
    assert not any(dims(d).values()) and not any(resident_dims(d).values()), (dims(d), resident_dims(d))
    no_errors(e, e.dump())


def test_filter_fields(e):
    """One case each for state, activity, character and text (keepBlocked off); non-matches have dim."""
    start(e)
    load(e, 'two-projects', 6)
    d = here(e)
    char_t1 = next(f['char'] for f in d['figures'] if f['agent'] == 't1')
    # the same resident may work in both projects (the cast is per project): the character's agents of Werkstatt match too
    same_char = sorted(a for a, c in d['systems']['agents']['cast'].items() if c == char_t1) \
        if isinstance(d['systems']['agents'].get('cast'), dict) else None
    cases = [
        ({'states': ['done'], 'keepBlocked': False}, ['t3']),
        ({'states': ['needs_you'], 'keepBlocked': False}, ['t2', 't6']),
        ({'activities': ['code'], 'keepBlocked': False}, ['t1']),
        ({'chars': [char_t1], 'keepBlocked': False}, same_char),
    ]
    for f, want in cases:
        set_filter(e, f)
        rows, marks, d = overview_rows(e)
        if want is None:                                    # no cast in the dump: t1 and nobody else of Teichner
            assert 't1' in rows and 't2' not in rows and 't3' not in rows, (f, rows)
            want = [a for a in rows if a in ('t1', 't2', 't3')]
        else:
            assert rows == want, (f, rows)
        dm = dims(e.dump())
        for a in ('t1', 't2', 't3'):
            assert dm[a] == (a not in want), (f, a, dm)
        print('      %s -> %s' % (f, rows))
    # text through the panel's text line
    set_filter(e, {'keepBlocked': False})
    open_filter(e)
    to_row(e, 'text')
    e.clankshire('debug:filter:type:' + urllib.parse.quote('wetter'))
    d = settle(e, lambda d: fsys(d)['filter']['text'] == 'wetter', 'text wetter')
    assert not panel(d, 'filter')['editing']
    close_panel(e)
    rows, marks, d = overview_rows(e)
    assert rows == ['t2'] and marks == ['t2'], rows
    dm = dims(e.dump())
    assert dm['t1'] and dm['t3'] and not dm['t2'], dm
    print('      Text "wetter" -> %s' % rows)
    set_filter(e, {})
    no_errors(e, e.dump())


def test_filter_template_restart(e):
    """A template saved in the panel, the filter cleared (0), the instance restarted, 1 loads the same filter."""
    start(e)
    load(e, 'two-projects', 6)
    here(e)
    want = {'projects': ['local:sp2'], 'states': ['working'], 'activities': [], 'chars': [], 'text': '', 'keepBlocked': False}
    set_filter(e, want)
    open_filter(e)
    to_row(e, 'template')
    tap(e, 'e')                                             # slot 1
    d = settle(e, lambda d: fsys(d)['templates'][0] == want, 'template 1 saved')
    tap(e, '0')
    d = settle(e, lambda d: not fsys(d)['active'], 'cleared')
    # K1 (Spec 04 §1): the same without the digit layer: Z loads slot 1 (answer1), X clears (mark_read)
    tap(e, 'z')
    d = settle(e, lambda d: fsys(d)['filter'] == want, 'Z loads template 1')
    assert panel(d, 'filter')['msg'] == {'key': 'loaded', 'n': 1}, panel(d, 'filter')['msg']
    tap(e, 'x')
    d = settle(e, lambda d: not fsys(d)['active'], 'X clears')
    assert panel(d, 'filter')['msg'] == {'key': 'cleared'}, panel(d, 'filter')['msg']
    close_panel(e)
    c = e.wait(lambda: (lambda c: c if c and (c.get('filter_templates') or [None])[0] == want else None)(
        e.read_json(e.state_path('client.json'))), 3, what='client.json filter_templates')
    print('      client.json filter_templates[0]: %s' % json.dumps(c['filter_templates'][0]))
    e.dev('stop')
    e.start()
    e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.5)), 10, what='world after restart')
    load(e, 'two-projects', 6)
    d = e.dump()
    assert not fsys(d)['active'] and fsys(d)['templates'][0] == want, fsys(d)
    open_filter(e)
    tap(e, '1')
    d = settle(e, lambda d: fsys(d)['filter'] == want, 'template 1 loaded')
    assert panel(d, 'filter')['msg'] == {'key': 'loaded', 'n': 1}, panel(d, 'filter')['msg']
    close_panel(e)
    rows, marks, _ = overview_rows(e)
    assert rows == ['t4', 't5'], rows
    print('      nach Neustart Vorlage 1: %s -> %s' % (json.dumps(fsys(e.dump())['filter']), rows))
    set_filter(e, {})
    no_errors(e, e.dump())
