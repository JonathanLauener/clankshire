"""C1 acceptance in the app: the command menu (Spec 04 §10) and the escort of the figures, with the fake source
(tests/fixtures/dispatch.json): t1 bruno works in sp1; mira, anselm, till and edda (the leader) are at home; a start
(hc run tab.new from the menu) brings t9 as mira.

The menu opens with debug:open:dispatch[:<figure>] (or O in the world); the form is filled with debug:dispatch:set and
sent with debug:dispatch:go (or Enter on "Send off"). Checks go through the dump: panel (form, choices), fake_log
(what actions.startAgent recorded), systems.dispatch (via events, follow, escort), figures.
"""
import json
import os
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUILD = os.path.join(ROOT, 'build')
sys.path.insert(0, os.path.join(ROOT, 'tools', 'clankshirelib'))
from manifest import load_built  # noqa: E402  (index and theme files as one object, T5)
LAGER = 'lager'
LAGER_WORLD = {'format': 1, 'projects': {'local:sp1': {'map': LAGER}, 'local:sp2': {'map': LAGER}}}


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def start(e):
    e.ensure_running()
    e.write_state('world.json', LAGER_WORLD)
    d, _ = e.fresh(LAGER, client={'format': 1, 'sit_after_s': 0, 'free_drift_after_s': 0})
    assert d['theme'] == LAGER and d['map'] == LAGER, (d['theme'], d['map'])
    return d


def load(e, name='dispatch', n_agents=1):
    e.clankshire('debug:fake:%s:paused' % name)

    def ok(d):
        s = d['systems']['agents']
        return (s.get('fake') and s['fake']['name'] == name and not s['pending_build'] and len(d['agents']) == n_agents
                and s['figures'])
    return e.wait(lambda: (lambda d: d if ok(d) else None)(e.dump()), 6, interval=0.1, what='scenario %s' % name)


def theme():
    return load_built(BUILD)['themes'][LAGER]


def panel(d, pid='dispatch'):
    p = d.get('panel')
    return p if p and p.get('id') == pid and p.get('open') else None


def esc(d):
    return d['systems']['dispatch']


def fig(d, fid):
    return next((f for f in d['figures'] if f['id'] == fid), None)


def enc(s):
    return urllib.parse.quote(s, safe='')


def cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def open_menu(e, arg=None):
    e.clankshire('debug:open:dispatch' + (':' + arg if arg else ''))
    return e.wait(lambda: (lambda d: d if panel(d) else None)(e.dump()), 2, what='command menu open')


def test_dispatch_form_start_and_via_leader(e):
    """The form: free residents only (bruno works, edda leads), next free first; Send off records startAgent with
    character, project, title, task and mode; the figure walks to the leader, waits there, then goes to work."""
    start(e)
    d = load(e)
    th = theme()
    leader = th['leader']
    assert leader == 'edda'
    p = panel(open_menu(e))
    assert p['tab'] == 'orders' and p['space'] == 'sp1' and p['project'] == 'local:sp1', p
    assert p['choices']['char'] == ['next', 'mira', 'anselm', 'till'], p['choices']
    assert 'bruno' not in p['choices']['char'] and leader not in p['choices']['char']
    assert p['char'] == 'mira' and p['labels']['char'] == 'next free (Mira)', p['labels']
    assert p['choices']['space'] == ['sp1', 'sp2'] and p['choices']['mode'] == ['normal', 'plan', 'accept-edits']
    # O in the world opens the same menu (input.js action "commands")
    e.clankshire('debug:close')
    e.clankshire('key:down:o')
    e.clankshire('key:up:o')
    p = panel(e.wait(lambda: (lambda d: d if panel(d) else None)(e.dump()), 2, what='O opens the menu'))
    # an empty task is refused in the form
    e.clankshire('debug:dispatch:go')
    d = e.dump()
    assert panel(d) and panel(d)['msg'] == 'Write a task first.', panel(d)
    task = 'Prüfe die Karte "lager" auf Lücken\nund melde dich.'
    e.clankshire('debug:dispatch:set:' + enc(json.dumps({'task': task, 'title': 'Karte prüfen', 'mode': 'plan'})))
    p = panel(e.dump())
    assert p['form']['task'] == task and p['labels']['title'] == 'Karte prüfen' and p['labels']['mode'] == 'plan', p
    n0 = len(e.dump()['fake_log'] or [])
    e.clankshire('debug:dispatch:go')
    d = e.wait(lambda: (lambda d: d if any(x['verb'] == 'run' for x in (d['fake_log'] or [])[n0:]) else None)(e.dump()), 3,
               what='startAgent recorded')
    assert d['panel'] is None, d['panel']
    runs = [x for x in d['fake_log'][n0:] if x['verb'] == 'run']
    assert len(runs) == 1 and runs[0]['terminal'] == 'tab.new', runs
    spec = json.loads(runs[0]['args'][0])
    assert spec['space'] == 'sp1' and spec['folder'] == '/home/user/sp1', spec
    assert spec['name'] == 'Karte prüfen' and spec['task'] == task, spec
    persona = th['characters']['mira']['persona']
    assert spec['argv'] == ['claude', '--append-system-prompt-file', spec['argv'][2], '-n', 'Mira', '--permission-mode', 'plan'], spec['argv']
    assert spec['argv'][2].endswith('/data/clankshire/build/' + persona), spec['argv']
    assert 'clankshire.char=mira' in spec['labels'] and 'clankshire.task=Karte prüfen' in spec['labels'], spec['labels']
    assert not any(l.startswith('clankshire.role') for l in spec['labels'])
    ls = esc(d)['last_start']
    assert (ls['char'], ls['space'], ls['title'], ls['task'], ls['mode']) == ('mira', 'sp1', 'Karte prüfen', task, 'plan'), ls
    # the escort: first to the leader
    d = e.wait(lambda: (lambda d: d if any(v['fig'] == 'mira' for v in esc(d)['via']) or
                        any(x['type'] == 'dispatch.via' and x['fig'] == 'mira' for x in esc(d)['events']) else None)(e.dump()),
               2, what='escort to the leader started')
    starts = [x for x in esc(d)['events'] if x['type'] == 'dispatch.via' and x['fig'] == 'mira']
    assert starts and starts[0]['phase'] == 'start' and starts[0]['leader'] == leader, starts
    e.clankshire('debug:step:100')                         # the reaction: t9 arrives as mira
    d = e.wait(lambda: (lambda d: d if fig(d, 'mira') and fig(d, 'mira')['agent'] == 't9' else None)(e.dump()), 3,
               what='mira has her agent')
    seen = {}

    def briefed():
        d = e.dump()
        f, l = fig(d, 'mira'), fig(d, leader)
        for x in esc(d)['events']:
            if x['type'] == 'dispatch.via' and x['fig'] == 'mira':
                seen.setdefault(x['phase'], (f['tile'], l['tile'], f['map'], l['map']))
        return d if 'briefed' in seen else None
    d = e.wait(briefed, 40, interval=0.2, what='mira at the leader')
    ft, lt, fm, lm = seen['briefed']
    assert fm == lm and cheb(ft, lt) <= 1 and ft != lt, seen['briefed']
    d = e.wait(lambda: (lambda d: d if any(x['type'] == 'dispatch.via' and x['fig'] == 'mira' and x['phase'] == 'done'
                                           for x in esc(d)['events']) else None)(e.dump()), 4, what='briefing over')
    br = next(x for x in esc(d)['events'] if x['fig'] == 'mira' and x['phase'] == 'briefed')
    dn = next(x for x in esc(d)['events'] if x['fig'] == 'mira' and x['phase'] == 'done')
    assert 900 <= dn['t'] - br['t'] <= 2600, (br, dn)  # about a second at the leader (logic tick 500 ms)
    # then to work: the director's goal again (activity code -> forge)
    d = e.wait(lambda: (lambda d: d if 'mira' not in esc(d)['escort'] and fig(d, 'mira')['goal'] in ('schmiede', 'forge') else None)(e.dump()),
               4, interval=0.1, what='mira goes to work')
    no_errors(e, d)


def test_dispatch_from_the_dialog_and_troop(e):
    """Dialog "Give a task" opens the menu with the figure chosen; the leader's menu has "Talk to the leader" and "Commands";
    the tab Troop lists the project's figures with their state; a failed start becomes a notice."""
    start(e)
    load(e)
    e.clankshire('debug:open:dialog:anselm')
    e.wait(lambda: (lambda d: d if panel(d, 'dialog') and panel(d, 'dialog')['phase'] == 'shown' else None)(e.dump()), 3,
           what='dialog with anselm')
    e.clankshire('tab')
    p = panel(e.dump(), 'dialog')
    assert p['box']['mode'] == 'menu' and p['box']['options'] == ['order', 'follow'], p['box']
    e.clankshire('key:down:enter')                         # "Give a task"
    p = panel(e.wait(lambda: (lambda d: d if panel(d) else None)(e.dump()), 2, what='menu from the dialog'))
    assert p['form']['char'] == 'anselm' and p['char'] == 'anselm' and p['row'] == 'task', p
    e.clankshire('debug:close')
    # the leader: talk, commands
    e.clankshire('debug:open:dialog:edda')
    e.wait(lambda: (lambda d: d if panel(d, 'dialog') and panel(d, 'dialog')['phase'] == 'shown' else None)(e.dump()), 3,
           what='dialog with edda')
    e.clankshire('tab')
    p = panel(e.dump(), 'dialog')
    assert p['box']['options'] == ['talk', 'commands', 'follow'], p['box']
    e.clankshire('key:down:down')
    e.clankshire('key:down:enter')                         # "Commands"
    p = panel(e.wait(lambda: (lambda d: d if panel(d) else None)(e.dump()), 2, what='commands from the leader'))
    assert p['form']['char'] == 'next', p['form']
    # Troop
    e.clankshire('debug:dispatch:tab:troop')
    p = panel(e.dump())
    rows = {r['fig']: r for r in p['troop']}
    assert rows['bruno']['state'] == 'working' and rows['bruno']['agent'] == 't1', rows['bruno']
    assert rows['edda']['leader'] and rows['mira']['state'] == 'free', rows
    assert p['troop'][0]['fig'] == 'edda'               # the leader first
    e.clankshire('debug:close')
    no_errors(e, e.dump())


def test_dispatch_start_failure_is_a_notice(e):
    """A start that fails is a notice with the error text (top right), the escort to the leader ends; without any
    space the form says so and starts nothing."""
    start(e)
    load(e)
    open_menu(e, 'till')
    e.clankshire('debug:dispatch:set:' + enc(json.dumps({'task': 'Zähle die Zelte.'})))
    e.clankshire('debug:dispatch:fail:' + enc('core is down'))
    e.clankshire('debug:dispatch:go')
    d = e.wait(lambda: (lambda d: d if any(n['kind'] == 'message' for n in (d['notices'] or [])) else None)(e.dump()), 3,
               what='a notice')
    n = next(n for n in d['notices'] if n['kind'] == 'message')
    assert n['detail'] == 'Till could not start: core is down', n
    d = e.wait(lambda: (lambda d: d if not any(v['fig'] == 'till' for v in esc(d)['via']) else None)(e.dump()), 2,
               what='escort ended')
    assert any(x['fig'] == 'till' and x.get('phase') == 'cancel' for x in esc(d)['events']), esc(d)['events']
    assert esc(d)['last_start']['ok'] is False and esc(d)['last_start']['error'] == 'core is down', esc(d)['last_start']
    no_errors(e, d)
    # no space at all: the form refuses
    e.clankshire('debug:fake:empty:paused')
    e.wait(lambda: (lambda d: d if d['systems']['agents'].get('fake') and d['systems']['agents']['fake']['name'] == 'empty'
                    else None)(e.dump()), 6, what='empty scenario')
    open_menu(e)
    e.clankshire('debug:dispatch:set:' + enc(json.dumps({'task': 'x'})))
    n0 = len(e.dump()['fake_log'] or [])
    e.clankshire('debug:dispatch:go')
    d = e.dump()
    assert panel(d) and panel(d)['msg'] == 'No project yet: open a space first.', panel(d)
    assert len(d['fake_log'] or []) == n0
    e.clankshire('debug:close')


def test_follow_me(e):
    """"Follow me" in the dialog's action menu: the figure walks after the player (also into an interior) and stands
    near him; several figures at once; "Stop following" gives it back to the director."""
    start(e)
    d = load(e)
    e.clankshire('debug:open:dialog:anselm')
    e.wait(lambda: (lambda d: d if panel(d, 'dialog') and panel(d, 'dialog')['phase'] == 'shown' else None)(e.dump()), 3,
           what='dialog with anselm')
    e.clankshire('tab')
    e.clankshire('key:down:down')
    e.clankshire('key:down:enter')                         # "Follow me"
    d = e.dump()
    assert esc(d)['follow'] == ['anselm'], esc(d)
    assert panel(d, 'dialog')['ack'] == 'Anselm follows you.', panel(d, 'dialog')['ack']
    e.clankshire('tab')
    p = panel(e.dump(), 'dialog')
    assert p['box']['options'] == ['order', 'unfollow'], p['box']
    e.clankshire('tab')
    e.clankshire('debug:close')
    e.clankshire('debug:dispatch:follow:mira')             # a second follower (also a figure with an agent works)
    e.clankshire('debug:dispatch:follow:bruno')
    d = e.dump()
    assert esc(d)['follow'] == ['anselm', 'bruno', 'mira'], esc(d)
    # the player goes elsewhere on the map: they come after him
    e.clankshire('debug:tp:33,15')

    def near(ids, at, mp):
        def ok():
            d = e.dump()
            for i in ids:
                f = fig(d, i)
                if f['map'] != mp or f['moving'] or cheb(f['tile'], at) > 3:
                    return None
            return d
        return ok
    d = e.wait(near(['anselm', 'mira', 'bruno'], (33, 15), LAGER), 40, interval=0.25, what='followers near the player')
    tiles = [tuple(fig(d, i)['tile']) for i in ('anselm', 'mira', 'bruno')]
    assert len(set(tiles)) == 3 and (33, 15) not in tiles, tiles
    assert fig(d, 'bruno')['agent'] == 't1' and d['agents'][0]['status'] == 'working'   # its agent works on
    # into an interior: they follow over the door
    e.clankshire('debug:dispatch:unfollow:mira')
    e.clankshire('debug:dispatch:unfollow:bruno')
    e.clankshire('debug:tp:6,6,lager/zelt_kommando')
    d = e.wait(near(['anselm'], (6, 6), 'lager/zelt_kommando'), 40, interval=0.25, what='anselm in the tent')
    assert fig(d, 'anselm')['tile'] != [6, 6], fig(d, 'anselm')['tile']
    # stop following: back to the director (home)
    e.clankshire('debug:dispatch:unfollow:anselm')
    d = e.wait(lambda: (lambda d: d if 'anselm' not in esc(d)['escort'] and not esc(d)['follow'] else None)(e.dump()), 3,
               what='anselm released')
    no_errors(e, d)


def test_dispatch_reserved_resident_comes_last(e):
    """A resident whose shell still carries its name (t2: clankshire.char mira, claude ended) is reserved: the menu offers
    it last, like clankshire dispatch --char next (Spec 03 section 4 rule 2), so "next free" is Anselm."""
    start(e)
    load(e, 'dispatch_reserved')
    p = panel(open_menu(e))
    assert p['choices']['char'] == ['next', 'anselm', 'till', 'mira'], p['choices']
    assert p['char'] == 'anselm' and p['labels']['char'] == 'next free (Anselm)', p['labels']
    e.clankshire('debug:close')
    no_errors(e, e.dump())


def test_talk_twice_starts_one_leader(e):
    """"Talk to the leader" without her agent starts her once; a second talk while that start is pending starts
    nothing more (Spec 03 section 9: at most one leader per project)."""
    start(e)
    load(e)
    e.clankshire('debug:open:dialog:edda')
    e.wait(lambda: (lambda d: d if panel(d, 'dialog') and panel(d, 'dialog')['phase'] == 'shown' else None)(e.dump()), 3,
           what='dialog with edda')
    n0 = len(e.dump()['fake_log'] or [])
    for _ in range(2):
        e.clankshire('tab')
        p = panel(e.dump(), 'dialog')
        assert p['box']['options'][0] == 'talk', p['box']
        e.clankshire('key:down:enter')                     # "Talk to the leader"
    d = e.wait(lambda: (lambda d: d if any(x['verb'] == 'run' for x in (d['fake_log'] or [])[n0:]) else None)(e.dump()), 3,
               what='leader start recorded')
    runs = [x for x in d['fake_log'][n0:] if x['verb'] == 'run']
    assert len(runs) == 1, runs
    spec = json.loads(runs[0]['args'][0])
    assert 'clankshire.role=orchestrator' in spec['labels'] and 'clankshire.char=edda' in spec['labels'], spec
    assert esc(d)['talk'] and esc(d)['talk']['fig'] == 'edda', esc(d)['talk']
    e.clankshire('debug:close')
    no_errors(e, e.dump())
