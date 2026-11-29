"""C3 quick search (mod/clankshire/src/ui/finder.js, systems/filter.js rankHits; Spec 04 §9) with the fake source.

two-projects: part of a name, a task and a project finds; a typo (two neighbouring letters swapped) still finds; at most
eight hits; Enter teleports next to the figure (another project: travel first), the keyboard is back on the map
afterwards; ↓ hands the keyboard to the list, R and T act there, Esc closes. The text comes through
debug:filter:type (a real key would type into the field natively; the field itself is the app's InputState). Theme
lager, map lager; keys as commands (key:down:<key>).
"""
import time
import urllib.parse

LAGER = 'lager'
WORLD = {'format': 1, 'projects': {'local:sp1': {'map': LAGER}, 'local:sp2': {'map': LAGER}}}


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


def fd(d):
    p = d.get('panel') if d else None
    return p if p and p.get('id') == 'finder' and p.get('open') else None


def open_finder(e, key='-'):
    tap(e, key)
    return e.wait(lambda: (lambda d: d if fd(d) and fd(d)['mode'] == 'typing' else None)(e.dump()), 3, what='finder open')


def search(e, text):
    e.clankshire('debug:filter:type:' + urllib.parse.quote(text, safe=''))
    return e.wait(lambda: (lambda d: d if fd(d) and fd(d)['query'] == text else None)(e.dump()), 3, what='query %r' % text)


def hits(d):
    return [h['agent'] for h in fd(d)['hits']]


def beside(d, addr):
    f = next(x for x in d['figures'] if x['agent'] == addr)
    p = d['player']
    return p['map'] == f['map'] and abs(p['tile'][0] - f['tile'][0]) + abs(p['tile'][1] - f['tile'][1]) == 1


def fsys(d):
    return d['systems']['filter']


# ---- tests --------------------------------------------------------------------------------------------------
def test_finder_finds(e):
    """Part of a name, a task, a project; a typo; at most eight hits; the field has the keyboard while typing."""
    start(e)
    load(e, 'two-projects', 6)
    here(e)
    d = open_finder(e)
    assert len(fd(d)['hits']) == 6 and hits(d)[0] in ('t2', 't6'), fd(d)['hits']      # empty: the tour order
    if e.window_active():                                    # the field reports its focus only in the active window
        d = e.wait(lambda: (lambda d: d if fd(d)['focused'] else None)(e.dump()), 2, what='the field has the keyboard')
    else:
        print('      Fenster nicht aktiv: Fokus des Textfelds nicht geprüft')
    p0 = e.dump()['player']['tile']
    tap(e, 'w')                                              # a letter goes into the field, the player stays
    time.sleep(0.4)
    d1 = e.dump()
    assert fd(d1) and fd(d1)['mode'] == 'typing' and d1['player']['tile'] == p0 and not d1['player']['moving'], \
        (fd(d1), d1['player'])
    # a name: the first letters of t1's name as the overview knows it
    name = next(h['name'] for h in fd(d)['hits'] if h['agent'] == 't1')
    d = search(e, name[:3].lower())
    assert 't1' in hits(d), (name, fd(d)['hits'])
    d = search(e, 'sortier')                                 # task
    assert hits(d)[0] == 't1', fd(d)['hits']
    d = search(e, 'Werkst')                                  # project
    assert set(hits(d)) >= {'t4', 't5', 't6'} and hits(d)[0] in ('t4', 't5', 't6'), fd(d)['hits']
    d = search(e, 'Wettredienst')                            # typo: e and r swapped
    assert hits(d) == ['t2'], fd(d)['hits']
    d = search(e, 'Hboel')                                   # typo in a task of the other project
    assert 't4' in hits(d), fd(d)['hits']
    assert all(len(fd(x)['hits']) <= 8 for x in [d])
    assert e.dump()['player']['tile'] == p0
    print('      Name %r, Aufgabe, Projekt, Tippfehler "Wettredienst" -> t2, "Hboel" -> %s' % (name[:3], hits(d)))
    tap(e, 'escape')
    d = e.wait(lambda: (lambda d: d if not d.get('panel') else None)(e.dump()), 3, what='closed')
    d = e.wait(lambda: (lambda d: d if d['focused'] else None)(e.dump()), 2, what='keyboard on the map')
    no_errors(e, d)


def test_finder_enter_teleports(e):
    """Enter teleports next to the hit (focus on the map afterwards); a hit of the other project travels first; ↓ hands
    the keyboard to the list, R sets the waypoint there, / goes back into the field."""
    start(e)
    load(e, 'two-projects', 6)
    here(e)
    open_finder(e)
    d = search(e, 'Sortierbot')
    assert hits(d)[0] == 't1'
    tap(e, 'enter')
    d = e.wait(lambda: (lambda d: d if not d.get('panel') and beside(d, 't1') else None)(e.dump()), 3, what='next to t1')
    d = e.wait(lambda: (lambda d: d if d['focused'] else None)(e.dump()), 2, what='keyboard on the map')
    j = fsys(d)['jumps'][-1]
    assert j['what'] == 'teleport' and j['via'] == 'finder' and j['agent'] == 't1', j
    # the list part: ↓ moves the keyboard to the map, R acts on the selected hit
    open_finder(e, '/')
    d = search(e, 'Teichner')
    assert set(hits(d)) >= {'t1', 't2', 't3'}, fd(d)['hits']
    tap(e, 'down')
    d = e.wait(lambda: (lambda d: d if fd(d)['mode'] == 'list' and fd(d)['focused'] is False else None)(e.dump()), 2,
               what='list mode, the field gave the keyboard away')
    assert d['focused'], 'the map has the keyboard in the list'
    sel = fd(d)['hits'][fd(d)['sel']]['agent']
    tap(e, '-')
    e.wait(lambda: (lambda d: d if fd(d)['mode'] == 'typing' else None)(e.dump()), 2, what='back into the field')
    tap(e, 'down')
    tap(e, 'up')
    tap(e, 'r')
    d = e.wait(lambda: (lambda d: d if not d.get('panel') and fsys(d)['jumps'][-1]['what'] == 'waypoint' else None)(e.dump()),
               3, what='waypoint from the list')
    print('      Liste: Auswahl %s, R -> %s' % (sel, fsys(d)['jumps'][-1]))
    # another project
    open_finder(e)
    d = search(e, 'Hobel')
    assert hits(d)[0] == 't4', fd(d)['hits']
    tap(e, 'enter')
    d = e.wait(lambda: (lambda d: d if d['project'] == 'local:sp2' and d['systems']['projects']['travel']['phase'] is None
                        and any(f['agent'] == 't4' for f in d['figures']) and beside(d, 't4') else None)(e.dump()),
               6, what='travel to sp2, next to t4')
    d = e.wait(lambda: (lambda d: d if d['focused'] else None)(e.dump()), 2, what='keyboard on the map')
    print('      Enter "Hobel": Reise nach sp2, Spieler %s neben t4' % d['player']['tile'])
    no_errors(e, d)
