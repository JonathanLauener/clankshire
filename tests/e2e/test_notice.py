"""B4 acceptance in the app: the "needs you" notices, quick answers, teleport and waypoint (Spec 04 §4, §2, §1;
Spec 03 §6, §7, §10) with the fake source.

Scenarios are loaded paused (debug:fake:<name>:paused, the fake clock moves only with debug:step): tests/fixtures/
blocked.json and interior.json, and scenarios written at run time into the instance folder (.dev/<INST>/notice-*.json:
six blocked agents, a swinging agent, two confirmations, a real terminal). Checks go through the dump (systems.notices:
list, shown, more, top, keys, answers, sounds, teleports, waypoint; fake_log for the hc calls; events). Keys come as
commands (key:down:<key>, the same way as a real key); the key repeat and the release of 3 need real keys and the
active test window (otherwise skipped and reported). Theme lager (the content's default), map lager.
"""
import json
import os
import subprocess
import time

LAGER = 'lager'
LAGER_WORLD = {'format': 1, 'projects': {'local:sp1': {'map': LAGER}, 'local:sp2': {'map': LAGER}}}
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FIXTURES = os.path.join(ROOT, 'tests', 'fixtures')
FRESH = 0.7                 # pure/notices.js FRESH_MS (600 ms) plus the dump's way
TOP = 0.45                  # TOP_MS (400 ms)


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
    # N1: lager2 is the theme's start map for new projects; the fake spaces' projects stay on lager (world.json)
    e.write_state('world.json', LAGER_WORLD)
    d, _ = e.fresh(LAGER, client={'format': 1, 'sit_after_s': 0, 'free_drift_after_s': 0})
    assert d['theme'] == LAGER and d['map'] == LAGER, (d['theme'], d['map'])
    e.clankshire('debug:tp:40,20')
    return d


def nsys(d):
    return d['systems']['notices']


def load(e, name, n_agents):
    e.clankshire('debug:fake:%s:paused' % name)

    def ok(d):
        s = d['systems']['agents']
        return (s.get('fake') and s['fake']['name'] == name and s['fake']['t'] == 0 and not s['pending_build']
                and len(d['agents']) == n_agents and s['figures'])
    return e.wait(lambda: (lambda d: d if ok(d) else None)(e.dump()), 6, interval=0.1, what='scenario %s' % name)


def fixture(name):
    with open(os.path.join(FIXTURES, name + '.json')) as f:
        return json.load(f)


def write_scenario(e, name, sc):
    path = os.path.join(e.dev_dir, 'notice-%s.json' % name)
    with open(path, 'w') as f:
        json.dump(sc, f)
    return path


def terminal(addr, task, created, status='working', report=None, char=None):
    labels = {'herdr.space': 'sp1', 'herdr.tab': 'tb' + addr[1:], 'herdr.seen': '0', 'clankshire.task': task,
              'clankshire.act': 'code'}
    if char:
        labels['clankshire.char'] = char
    return {'address': addr, 'created_ms': created, 'labels': labels, 'status': status, 'turn': 0,
            'report': report or {'app': 'claude-code', 'state': 'working', 'msg': 'x'}}


def blocked_set(msg='approve Bash: npm test', kind='permission'):
    return {'status': 'blocked', 'turn': 1, 'report': {'app': 'claude-code', 'state': 'blocked', 'kind': kind, 'msg': msg}}


def working_set():
    return {'status': 'working', 'report': {'app': 'claude-code', 'state': 'working', 'msg': 'go on'}}


SPACES = [{'id': 'sp1', 'name': 'Teichner', 'machine': None, 'tabs': []}]


def step(e, ms):
    e.clankshire('debug:step:%d' % ms)


def wait_n(e, cond, timeout=3.0, what=''):
    return e.wait(lambda: (lambda d: d if cond(nsys(d), d) else None)(e.dump()), timeout, interval=0.05, what=what)


def by_agent(s):
    return {n['agent']: n for n in s['list'] if n['agent']}


def keys_sent(d, n0, term=None):
    return [(x['terminal'], x['args']) for x in (d['fake_log'] or [])[n0:]
            if x['verb'] == 'keys' and (term is None or x['terminal'] == term)]


def fake_n(e):
    return len(e.dump()['fake_log'] or [])


def last_key(d):
    k = nsys(d)['keys']
    return k[-1] if k else None


def names(d):
    return {f['agent']: f['tag'][0] for f in d['figures'] if f['agent']}


def active_window(e):
    if not e.window_active():
        e.focus_window()
    return e.window_active()


# ---- tests ----------------------------------------------------------------------------------------------------
def test_notice_kinds(e):
    """blocked.json at 20 s: a confirmation, a question, a login and an error. Each with its title, detail and keys;
    the confirmation first. Titles are looked up when drawn: a language switch changes them, rev and updated stay."""
    start(e)
    load(e, 'blocked', 4)
    step(e, 20000)
    d = wait_n(e, lambda s, d: len(s['list']) == 4, what='four notices')
    s = nsys(d)
    nm = names(d)
    assert [n['agent'] for n in s['list']] == ['t1', 't2', 't3', 't4'], [n['agent'] for n in s['list']]
    assert [n['kind'] for n in s['list']] == ['permission', 'question', 'auth', 'error']
    assert s['top'] == 't1' and s['shown'] == ['t1', 't2', 't3', 't4'] and s['more'] == 0, s
    n = by_agent(s)
    assert n['t1']['title'] == '%s needs you' % nm['t1'], n['t1']
    assert n['t1']['prompt_title'] == 'Run Bash?' and n['t1']['detail'] == 'npm test', n['t1']
    assert n['t1']['line'] == 'Run Bash? npm test', n['t1']['line']
    assert n['t1']['keys'] == ['answer1', 'answer2', 'answer3', 'teleport'] and n['t1']['quick'] is True
    assert n['t2']['title'] == '%s needs you' % nm['t2']
    assert n['t2']['detail'] == 'Welche Farbe magst du?' and n['t2']['options'] == ['Rot', 'Grün', 'Blau'], n['t2']
    assert n['t2']['line'] == 'Question: Welche Farbe magst du? (Rot · Grün · Blau)', n['t2']['line']
    assert n['t3']['title'] == '%s needs you' % nm['t3'] and n['t3']['line'] == 'Login needed: auth: please log in', n['t3']
    assert n['t4']['title'] == '%s has a problem' % nm['t4'] and n['t4']['line'] == 'API Error: overloaded', n['t4']
    for a in ('t2', 't3', 't4'):
        assert n[a]['keys'] == ['answer3', 'teleport', 'waypoint'] and n[a]['quick'] is False, n[a]
    assert all(x['state'] == 'open' for x in s['list'])
    snd = [x for x in s['sounds'] if x['why'] == 'new']
    assert len(snd) == 1 and snd[0]['key'] == 'notify.permission', s['sounds']
    ev = [x for x in d['events'] if x['type'] == 'notice.new']
    assert sorted(x['data']['agent'] for x in ev) == ['t1', 't2', 't3', 't4'], ev
    assert s['shared'] == '4/4', s['shared']
    # language: German titles at once, the notices themselves unchanged
    revs = {a: (x['rev'], x['updated']) for a, x in n.items()}
    e.clankshire('debug:set:lang:de')
    d = wait_n(e, lambda s, d: by_agent(s)['t1']['title'].endswith('braucht dich'), what='German titles')
    n = by_agent(nsys(d))
    assert n['t1']['line'] == 'Bash ausführen? npm test' and n['t4']['title'] == '%s hat ein Problem' % nm['t4'], n
    assert {a: (x['rev'], x['updated']) for a, x in n.items()} == revs, 'rev/updated changed with the language'
    e.clankshire('debug:set:lang:en')
    step(e, 20000)                                         # 40 s: everything goes on
    d = wait_n(e, lambda s, d: s['list'] == [], what='all gone')
    assert nsys(d)['shared'] == '0/0'
    # notice.resolved once each, after FLAP_MS (5 s: a return within that time would be the same notice)
    d = e.wait(lambda: (lambda d: d if len([x for x in d['events'] if x['type'] == 'notice.resolved']) >= 4 else None)(
        e.dump()), 8, interval=0.2, what='notice.resolved')
    assert sorted(x['data']['agent'] for x in d['events'] if x['type'] == 'notice.resolved') == ['t1', 't2', 't3', 't4']
    no_errors(e, d)


def test_notice_yes_and_no(e):
    """1 sends the Yes key (enter) to the agent of the top notice, the notice says "sent" and goes once the agent works;
    a second 1 while the answer is on its way sends nothing; 1 at a question does nothing. 2 sends esc; once the agent
    is no longer blocked it is marked seen (Spec 03 §7) and no "done" notice comes."""
    start(e)
    load(e, 'blocked', 4)
    step(e, 20000)
    wait_n(e, lambda s, d: len(s['list']) == 4, what='four notices')
    time.sleep(FRESH)
    n0 = fake_n(e)
    e.clankshire('key:down:1')
    e.clankshire('key:down:1')
    d = wait_n(e, lambda s, d: by_agent(s)['t1']['state'] == 'sent', what='sent')
    assert keys_sent(d, n0) == [('t1', ['enter'])], keys_sent(d, n0)
    assert [k['what'] for k in nsys(d)['keys'][-2:]] == ['sent:yes', 'blocked:pending'], nsys(d)['keys'][-2:]
    step(e, 600)                                           # the reaction: t1 works
    d = wait_n(e, lambda s, d: 't1' not in by_agent(s), what='t1 resolved')
    s = nsys(d)
    assert s['top'] == 't2', s['top']
    time.sleep(TOP)
    n1 = fake_n(e)
    e.clankshire('key:down:1')                                 # a question: nothing
    e.clankshire('key:down:2')
    d = e.dump()
    assert keys_sent(d, n1) == [], keys_sent(d, n1)
    assert [k['what'] for k in nsys(d)['keys'][-2:]] == ['blocked:not_quick', 'blocked:not_quick'], nsys(d)['keys']
    # No: a fresh scenario
    load(e, 'blocked', 4)
    step(e, 20000)
    wait_n(e, lambda s, d: len(s['list']) == 4, what='four notices again')
    time.sleep(FRESH)
    n0 = fake_n(e)
    e.clankshire('key:down:2')
    d = e.wait(lambda: (lambda d: d if ('label', 't1', ['herdr.seen=2']) in
                        [(x['verb'], x['terminal'], x['args']) for x in d['fake_log']] else None)(e.dump()), 3,
               what='markSeen after No')
    assert keys_sent(d, n0) == [('t1', ['esc'])], keys_sent(d, n0)
    for _ in range(4):
        d = e.dump()
        assert 't1' not in by_agent(nsys(d)), ('a done notice after No', by_agent(nsys(d)).get('t1'))
        time.sleep(0.3)
    assert not [x for x in d['fake_log'] if x['verb'] == 'send'], 'never hc send at a prompt'
    no_errors(e, d)


def test_notice_new_takes_no_key(e):
    """A notice that just appeared takes no quick answer for 600 ms (nothing confirmed that the user could not read)."""
    start(e)
    load(e, 'blocked', 4)
    n0 = fake_n(e)
    step(e, 20000)
    e.clankshire('key:down:1')
    d = wait_n(e, lambda s, d: len(s['list']) == 4 and s['keys'], what='notices and the key')
    assert keys_sent(d, n0) == [], keys_sent(d, n0)
    assert last_key(d)['what'] == 'blocked:fresh', last_key(d)
    time.sleep(FRESH)
    e.clankshire('key:down:1')
    d = wait_n(e, lambda s, d: by_agent(s)['t1']['state'] == 'sent', what='sent after 600 ms')
    assert keys_sent(d, n0) == [('t1', ['enter'])]
    no_errors(e, d)


def test_notice_six(e):
    """Six blocked agents: four in view, "+ 2 more", N goes through all six (and around)."""
    terms = [terminal('t%d' % i, 'Aufgabe %d' % i, -60000 + i * 1000) for i in range(1, 7)]
    tl = [{'at': 1000 * i, 'terminal': 't%d' % i, 'set': blocked_set('approve Bash: make step%d' % i)} for i in range(1, 7)]
    path = write_scenario(e, 'six', {'spaces': SPACES, 'terminals': terms, 'timeline': tl})
    start(e)
    load(e, path, 6)
    for _ in range(6):
        step(e, 1000)
    d = wait_n(e, lambda s, d: len(s['list']) == 6, what='six notices')
    s = nsys(d)
    assert len(s['shown']) == 4 and s['more'] == 2, (s['shown'], s['more'])
    tops = [s['top']]
    for _ in range(6):
        e.clankshire('key:down:n')
        d = e.dump()
        tops.append(nsys(d)['top'])
        assert len(nsys(d)['shown']) == 4 and nsys(d)['more'] == 2
    print('      N: %s' % ' -> '.join(tops))
    assert sorted(set(tops[:6])) == ['t%d' % i for i in range(1, 7)] and tops[6] == tops[0], tops
    no_errors(e, d)


def test_notice_top_changed(e):
    """The top notice changes just before the key (the agent of the top notice goes on, the next one moves up): the key
    is dropped, nothing goes to the new top agent. After 400 ms the same key answers it."""
    terms = [terminal('t1', 'Erster', -60000), terminal('t2', 'Zweiter', -59000)]
    tl = [{'at': 1000, 'terminal': 't1', 'set': blocked_set('approve Bash: rm -rf build')},
          {'at': 2000, 'terminal': 't2', 'set': blocked_set('approve Write: /tmp/x.txt')},
          {'at': 5000, 'terminal': 't1', 'set': working_set()}]
    path = write_scenario(e, 'top', {'spaces': SPACES, 'terminals': terms, 'timeline': tl})
    start(e)
    load(e, path, 2)
    step(e, 1000)
    step(e, 1000)
    d = wait_n(e, lambda s, d: len(s['list']) == 2, what='two confirmations')
    assert nsys(d)['top'] == 't1'
    time.sleep(FRESH)
    n0 = fake_n(e)
    step(e, 3000)                                          # t1 goes on: t2 is the top notice now
    e.clankshire('key:down:1')
    d = wait_n(e, lambda s, d: s['top'] == 't2' and s['keys'] and s['keys'][-1]['what'].startswith('blocked'),
               what='key dropped')
    assert keys_sent(d, n0) == [], keys_sent(d, n0)
    assert last_key(d)['what'] == 'blocked:top_changed' and last_key(d)['top'] == 't2', last_key(d)
    time.sleep(TOP)
    e.clankshire('key:down:1')
    d = wait_n(e, lambda s, d: by_agent(s)['t2']['state'] == 'sent', what='sent to t2')
    assert keys_sent(d, n0) == [('t2', ['enter'])], keys_sent(d, n0)
    no_errors(e, d)


def test_notice_swinging_agent(e):
    """An agent swinging between blocked and working (same prompt, every second): never two notices, one notice.new,
    one sound; the returns count as flaps."""
    tl = []
    for k in range(6):
        tl.append({'at': 1000 + 2000 * k, 'terminal': 't1', 'set': blocked_set('approve Bash: npm test')})
        tl.append({'at': 2000 + 2000 * k, 'terminal': 't1', 'set': working_set()})
    path = write_scenario(e, 'swing', {'spaces': SPACES, 'terminals': [terminal('t1', 'Pendel', -60000)], 'timeline': tl})
    start(e)
    load(e, path, 1)
    seen = []
    for _ in range(24):
        step(e, 500)
        d = e.dump()
        seen.append(len([n for n in nsys(d)['list'] if n['agent'] == 't1']))
    s = nsys(d)
    new = [x for x in d['events'] if x['type'] == 'notice.new' and x['data']['agent'] == 't1']
    print('      Hinweise je Schritt: %s; notice.new %d, Flaps %d, Töne %d'
          % (''.join(map(str, seen)), len(new), s['events']['flaps'], len(s['sounds'])))
    assert max(seen) == 1 and 1 in seen and 0 in seen, seen
    assert s['events']['new'] == 1 and len(new) == 1, (s['events'], new)
    assert s['events']['flaps'] >= 4, s['events']
    assert len([x for x in s['sounds'] if x['why'] == 'new']) == 1, s['sounds']
    no_errors(e, d)


def test_notice_label_change_keeps_answer(e):
    """A label of the agent changes (clankshire.task) while its Yes is on its way and it still waits at the same prompt:
    the answer stays pending ("sent"), a second 1 sends nothing."""
    tl = [{'at': 1000, 'terminal': 't1', 'set': blocked_set('approve Bash: rm -rf build')},
          {'at': 2000, 'terminal': 't1', 'set': {'labels.clankshire.task': 'Umbenannt'}}]
    path = write_scenario(e, 'label', {'spaces': SPACES, 'terminals': [terminal('t1', 'Erster', -60000)], 'timeline': tl})
    start(e)
    load(e, path, 1)
    step(e, 1000)
    d = wait_n(e, lambda s, d: len(s['list']) == 1, what='one confirmation')
    rev0 = nsys(d)['list'][0]['rev']
    time.sleep(FRESH)
    n0 = fake_n(e)
    e.clankshire('key:down:1')
    e.clankshire('key:up:1')
    wait_n(e, lambda s, d: by_agent(s)['t1']['state'] == 'sent', what='sent')
    step(e, 1000)                                          # the label lands, t1 still blocked at the same prompt
    d = wait_n(e, lambda s, d: by_agent(s)['t1']['rev'] > rev0, what='label change')
    time.sleep(1.0)                                        # past FRESH_MS and TOP_MS, a new series
    e.clankshire('key:down:1')
    e.clankshire('key:up:1')
    d = e.dump()
    assert keys_sent(d, n0) == [('t1', ['enter'])], keys_sent(d, n0)
    assert last_key(d)['what'] == 'blocked:pending', last_key(d)
    assert by_agent(nsys(d))['t1']['state'] == 'sent', by_agent(nsys(d))['t1']
    no_errors(e, d)


def test_notice_same_prompt_after_answer(e):
    """Yes, the agent works, then waits at the same command again: a new confirmation (notice.new, sound), no flap;
    notice.new and notice.resolved stay in pairs."""
    tl = [{'at': 1000, 'terminal': 't1', 'set': blocked_set('approve Bash: npm test')},
          {'at': 3000, 'terminal': 't1', 'set': blocked_set('approve Bash: npm test')}]
    react = [{'on': 'keys:enter', 'terminal': 't1', 'after': 0, 'set': working_set()}]
    path = write_scenario(e, 'again', {'spaces': SPACES, 'terminals': [terminal('t1', 'Wieder', -60000)],
                                       'timeline': tl, 'react': react})
    start(e)
    load(e, path, 1)
    step(e, 1000)
    wait_n(e, lambda s, d: len(s['list']) == 1, what='first confirmation')
    time.sleep(FRESH)
    e.clankshire('key:down:1')
    e.clankshire('key:up:1')
    step(e, 100)                                           # the reaction: t1 works
    d = wait_n(e, lambda s, d: s['list'] == [], what='answered')
    step(e, 1900)                                          # 3 s: the same command again
    d = wait_n(e, lambda s, d: len(s['list']) == 1, what='second confirmation')
    s = nsys(d)
    new = [x for x in d['events'] if x['type'] == 'notice.new' and x['data']['agent'] == 't1']
    res = [x for x in d['events'] if x['type'] == 'notice.resolved' and x['data']['agent'] == 't1']
    snd = [x for x in s['sounds'] if x['why'] == 'new']
    print('      gleiche Rückfrage nach Antwort: notice.new %d, resolved %d, Töne %d, Flaps %d'
          % (len(new), len(res), len(snd), s['events']['flaps']))
    assert len(new) == 2 and len(res) == 1 and len(snd) == 2 and s['events']['flaps'] == 0, (new, res, snd, s['events'])
    assert by_agent(s)['t1']['state'] == 'open'
    no_errors(e, d)


def test_notice_rapid_presses(e):
    """1 pressed again and again (150 ms apart) while the top agent goes on: only that agent gets Yes, never the one
    that moved up meanwhile; after a pause 1 answers it."""
    terms = [terminal('t1', 'Erster', -60000), terminal('t2', 'Zweiter', -59000)]
    tl = [{'at': 1000, 'terminal': 't1', 'set': blocked_set('approve Bash: rm -rf build')},
          {'at': 1000, 'terminal': 't2', 'set': blocked_set('approve Write: /tmp/x.txt')}]
    react = [{'on': 'keys:enter', 'terminal': 't1', 'after': 0, 'set': working_set()}]
    path = write_scenario(e, 'rapid', {'spaces': SPACES, 'terminals': terms, 'timeline': tl, 'react': react})
    start(e)
    load(e, path, 2)
    step(e, 1000)
    wait_n(e, lambda s, d: len(s['list']) == 2, what='two confirmations')
    time.sleep(1.0)
    n0 = fake_n(e)
    for _ in range(12):
        e.clankshire('key:down:1')
        e.clankshire('key:up:1')
        time.sleep(0.15)
    d = e.dump()
    what = [k['what'] for k in nsys(d)['keys'][-12:]]
    print('      1 schnell wiederholt: gesendet %r, Tasten %s' % (keys_sent(d, n0), {w: what.count(w) for w in set(what)}))
    assert keys_sent(d, n0) == [('t1', ['enter'])], keys_sent(d, n0)
    assert nsys(d)['top'] == 't2' and 'blocked:series' in what, what
    time.sleep(0.9)                                        # a pause: a new series
    e.clankshire('key:down:1')
    e.clankshire('key:up:1')
    d = wait_n(e, lambda s, d: by_agent(s)['t2']['state'] == 'sent', what='sent to t2 after a pause')
    assert keys_sent(d, n0) == [('t1', ['enter']), ('t2', ['enter'])], keys_sent(d, n0)
    no_errors(e, d)


def test_notice_done_in_place(e):
    """Yes, and the agent is done at once (no working snapshot in between): the "done" notice is a new notice (created
    now, notice.new of kind done), in view at once."""
    tl = [{'at': 1000, 'terminal': 't1', 'set': blocked_set('approve Bash: ls')}]
    react = [{'on': 'keys:enter', 'terminal': 't1', 'after': 0,
              'set': {'status': 'done', 'turn': 2, 'report': {'app': 'claude-code', 'state': 'done'}}}]
    path = write_scenario(e, 'dip', {'spaces': SPACES, 'terminals': [terminal('t1', 'Schnell', -60000)],
                                     'timeline': tl, 'react': react})
    start(e)
    load(e, path, 1)
    step(e, 1000)
    d = wait_n(e, lambda s, d: len(s['list']) == 1, what='confirmation')
    c0 = nsys(d)['list'][0]['created']
    time.sleep(FRESH)
    e.clankshire('key:down:1')
    e.clankshire('key:up:1')
    step(e, 100)
    d = wait_n(e, lambda s, d: s['list'] and s['list'][0]['kind'] == 'done', what='done notice')
    s = nsys(d)
    n = s['list'][0]
    assert n['created'] > c0 and s['shown'] == ['t1'], (n, c0, s['shown'])
    kinds = [(x['type'], x['data']['kind']) for x in d['events'] if x['type'].startswith('notice.')]
    assert kinds == [('notice.new', 'permission'), ('notice.resolved', 'permission'), ('notice.new', 'done')], kinds
    no_errors(e, d)


def test_notice_failed_still_reminds(e):
    """A quick answer without effect: after 5 s "did not work" (only the terminal offered); the confirmation is still
    open, so the reminder stays scheduled."""
    start(e)
    load(e, 'blocked', 4)
    step(e, 20000)
    wait_n(e, lambda s, d: len(s['list']) == 4, what='four notices')
    time.sleep(FRESH)
    e.clankshire('key:down:1')
    e.clankshire('key:up:1')
    wait_n(e, lambda s, d: by_agent(s)['t1']['state'] == 'sent', what='sent')
    d = wait_n(e, lambda s, d: by_agent(s)['t1']['state'] == 'failed', 7, what='did not work')
    n = by_agent(nsys(d))['t1']
    assert n['keys'] == ['answer3', 'teleport'] and n['error_key'] == 'stillBlocked', n
    assert n['error'] == 'Did not work: open the terminal.', n['error']
    assert nsys(d)['remind_at'] is not None, 'no reminder for an open confirmation'
    e.clankshire('debug:set:lang:de')                          # the error is looked up when drawn
    d = wait_n(e, lambda s, d: by_agent(s)['t1']['error'].startswith('Hat nicht'), what='German error line')
    e.clankshire('debug:set:lang:en')
    no_errors(e, d)


def test_notice_teleport(e):
    """G: the player stands on a free tile next to the figure, facing it; also when the figure is inside an interior
    (interior.json: the third agent walks into the command tent)."""
    start(e)
    load(e, 'blocked', 4)
    step(e, 20000)
    d = wait_n(e, lambda s, d: len(s['list']) == 4, what='four notices')
    e.wait(lambda: (lambda d: d if not any(f['moving'] for f in d['figures'] if f['agent']) else None)(e.dump()), 15,
           interval=0.2, what='figures standing')
    e.clankshire('key:down:g')
    d = e.wait(lambda: (lambda d: d if nsys(d)['teleports'] and not d['player']['moving'] and _beside(d, 't1') else None)(e.dump()),
               3, what='player next to t1')
    tp = nsys(d)['teleports'][-1]
    assert tp['ok'] and tp['agent'] == 't1', tp
    check_free(e, d, 't1')
    # inside the command tent
    sc = fixture('interior')
    tent = 'lager/zelt_kommando'
    sc['timeline'] = sc['timeline'] + [{'at': 25000, 'terminal': t['address'], 'set': blocked_set()} for t in sc['terminals']]
    path = write_scenario(e, 'inside', sc)
    load(e, path, 3)
    step(e, 10000)
    d = e.wait(lambda: (lambda d: d if any(f['map'] == tent and not f['moving'] for f in d['figures']) else None)(e.dump()),
               40, interval=0.2, what='a figure inside the tent')
    inside = next(f for f in d['figures'] if f['map'] == tent)['agent']
    time.sleep(6.2)                                        # the least stay at a place (Spec 02 §7)
    step(e, 15000)                                         # 25 s: all three blocked
    d = wait_n(e, lambda s, d: len(s['list']) == 3, what='three notices')
    for _ in range(3):
        if nsys(e.dump())['top'] == inside:
            break
        e.clankshire('key:down:n')
    assert nsys(e.dump())['top'] == inside
    e.clankshire('key:down:g')
    d = e.wait(lambda: (lambda d: d if d['player']['map'] == tent and _beside(d, inside) else None)(e.dump()), 3,
               what='player in the tent next to %s' % inside)
    check_free(e, d, inside)
    print('      Teleport ins Zelt: Spieler %r blickt %s, Figur %r' % (d['player']['tile'], d['player']['dir'],
                                                                      _fig(d, inside)['tile']))
    e.clankshire('debug:tp:40,20,%s' % LAGER)
    no_errors(e, e.dump())


def _fig(d, addr):
    return next(f for f in d['figures'] if f['agent'] == addr)


def _beside(d, addr):
    f = _fig(d, addr)
    p = d['player']
    return p['map'] == f['map'] and abs(p['tile'][0] - f['tile'][0]) + abs(p['tile'][1] - f['tile'][1]) == 1


def far_tile(m, frm):
    """A free tile (no wall, no portal) far from `frm` on map m."""
    portals = {tuple(p['at']) for p in m.get('portals', []) if p.get('at')}
    best = None
    for y, row in enumerate(m['collision']):
        for x, c in enumerate(row):
            if c == '#' or (x, y) in portals or x < 2 or y < 2 or x > len(row) - 3 or y > len(m['collision']) - 3:
                continue
            dd = abs(x - frm[0]) + abs(y - frm[1])
            if best is None or dd > best[0]:
                best = (dd, (x, y))
    return best[1]


def check_free(e, d, addr):
    f = _fig(d, addr)
    p = d['player']
    m = e.manifest(LAGER)['maps'][p['map']]
    x, y = p['tile']
    assert m['collision'][y][x] != '#', ('a wall', p['tile'])
    assert not any(pt.get('at') == [x, y] for pt in m.get('portals', [])), ('a portal', p['tile'])
    assert not any(g['map'] == p['map'] and g['tile'] == [x, y] for g in d['figures']), ('a figure there', p['tile'])
    dx, dy = f['tile'][0] - x, f['tile'][1] - y
    want = ('right' if dx > 0 else 'left') if abs(dx) > abs(dy) else ('down' if dy > 0 else 'up')
    assert p['dir'] == want, ('facing', p['dir'], want)


def test_notice_waypoint(e):
    """R at a question: the waypoint (ring under the figure, the arrow at the edge while the figure is out of view) ends
    on arrival; R again ends it as well. Esc is not the waypoint's."""
    start(e)
    load(e, 'blocked', 4)
    step(e, 20000)
    wait_n(e, lambda s, d: len(s['list']) == 4, what='four notices')
    e.wait(lambda: (lambda d: d if not any(f['moving'] for f in d['figures'] if f['agent']) else None)(e.dump()), 15,
           interval=0.2, what='figures standing')
    e.clankshire('key:down:r')                                 # top is the confirmation with quick answer: R not offered
    d = e.dump()
    assert nsys(d)['waypoint'] is None and last_key(d)['what'] == 'not_offered', last_key(d)
    e.clankshire('key:down:n')                                 # the question
    assert nsys(e.dump())['top'] == 't2'
    f = _fig(e.dump(), 't2')
    far = far_tile(e.manifest(LAGER)['maps'][LAGER], f['tile'])
    e.clankshire('debug:tp:%d,%d' % far)
    time.sleep(0.3)
    e.clankshire('key:down:r')
    d = wait_n(e, lambda s, d: s['waypoint'] and s['waypoint']['drawn'], what='waypoint drawn')
    wp = nsys(d)['waypoint']
    assert wp['agent'] == 't2' and wp['target']['via'] == 'figure' and wp['target']['dist'] > 5, wp
    assert wp['drawn']['ring'] is True and wp['drawn']['edge'] in ('left', 'right', 'top', 'bottom'), wp
    print('      Wegweiser: %s, %d Kacheln, Pfeil am Rand %s' % (wp['target']['name'], wp['target']['dist'], wp['drawn']['edge']))
    e.clankshire('key:down:escape')                            # the pause menu opens, the waypoint stays
    d = e.dump()
    assert d['panel'] and d['panel']['id'] == 'pause' and nsys(d)['waypoint'], (d['panel'], nsys(d)['waypoint'])
    e.clankshire('debug:close')
    # arrival: onto a free tile next to the figure
    f = _fig(e.dump(), 't2')
    m = e.manifest(LAGER)['maps'][LAGER]
    spot = next((x, y) for x, y in ((f['tile'][0], f['tile'][1] + 1), (f['tile'][0] - 1, f['tile'][1]),
                                     (f['tile'][0] + 1, f['tile'][1]), (f['tile'][0], f['tile'][1] - 1))
                if m['collision'][y][x] != '#')
    e.clankshire('debug:tp:%d,%d' % spot)
    d = wait_n(e, lambda s, d: s['waypoint'] is None, what='waypoint ends on arrival')
    assert nsys(d)['waypoints'][-1]['why'] == 'arrived', nsys(d)['waypoints']
    # R twice: on and off
    e.clankshire('debug:tp:%d,%d' % far)
    time.sleep(0.3)
    e.clankshire('key:down:r')
    assert nsys(e.dump())['waypoint']
    e.clankshire('key:down:r')
    d = e.dump()
    assert nsys(d)['waypoint'] is None and nsys(d)['waypoints'][-1]['why'] == 'key', nsys(d)['waypoints']
    no_errors(e, d)


def test_notice_message(e):
    """notice:<text> from outside shows as a message and is gone after 8 s."""
    start(e)
    e.clankshire('debug:fake:empty:paused')
    text = 'Build fertig: 3 Tests grün'
    from urllib.parse import quote
    e.clankshire('notice:' + quote(text))
    d = wait_n(e, lambda s, d: any(n['kind'] == 'message' for n in s['list']), what='message')
    m = next(n for n in nsys(d)['list'] if n['kind'] == 'message')
    assert m['detail'] == text and m['title'] == 'Message' and nsys(d)['top'] == m['id'], m
    t0 = time.time()
    d = wait_n(e, lambda s, d: not any(n['kind'] == 'message' for n in s['list']), 10, what='message gone')
    gone = time.time() - t0
    print('      Meldung nach %.1f s weg' % gone)
    assert 6.5 <= gone <= 9.5, gone
    no_errors(e, d)


def real_shell(e, name='clankshire-b4-shell', cat=False):
    for t in json.loads(e.dev('hc', 'ls', '--json').stdout).get('terminals', []):
        if t.get('name') == name and t.get('state') in ('live', 'running', None):
            if not cat:
                return t['address']
            e.dev('hc', 'kill', t['address'], check=False)
    argv = (['sh', '-c', 'stty -ixon -icanon -isig -echo -iexten -icrnl; printf "READY>"; exec cat -v'] if cat
            else ['bash', '--norc', '--noprofile', '-i'])
    out = e.dev('hc', 'run', '--bg', '--json', '--name', name, '--no-parent', '--', *argv).stdout
    time.sleep(1.0)
    return json.loads(out)['address']


def ensure_space(e):
    if not json.loads(e.dev('ls').stdout).get('spaces'):
        r = e.do('space.new', {'name': 'b4'})
        assert r.get('terminal'), r
        time.sleep(0.5)


def term_scenario(e, addr, extra):
    terms = [terminal(addr, 'Shell', -60000, status='blocked', report=blocked_set('approve Bash: ls')['report'], char='mira')]
    terms[0]['turn'] = 1
    for i in range(extra):
        terms.append(terminal('t9%d' % i, 'Warten %d' % i, -50000 + i * 1000, status='blocked',
                              report=blocked_set('answer: Weiter? (Ja · Nein)', 'question')['report']))
        terms[-1]['turn'] = 1
    return write_scenario(e, 'term', {'spaces': SPACES, 'terminals': terms})


def shared_value(e):
    try:
        with open(os.path.join(e.home, 'shared.json')) as f:
            return json.load(f).get('clankshire.notices')
    except (OSError, ValueError):
        return None


def test_notice_terminal_bar_count(e):
    """3 opens the agent's terminal (a command opens at once); the bar over it reads the number of waiting notices from
    shared("clankshire.notices"): three waiting agents, the list is not drawn over the terminal."""
    e.ensure_running()
    ensure_space(e)
    start(e)
    addr = real_shell(e)
    path = term_scenario(e, addr, 2)
    load(e, path, 3)
    d = wait_n(e, lambda s, d: len(s['list']) == 3, what='three notices')
    assert nsys(d)['shared'] == '3/3' and nsys(d)['top'] == addr, (nsys(d)['shared'], nsys(d)['top'])
    e.clankshire('key:down:3')
    d = e.wait(lambda: (lambda d: d if d['overlay'] and d['mode'] == 'terminal' else None)(e.dump()), 3,
               what='terminal open')
    assert d['overlay']['terminal'] == addr and d['overlay']['from'] == 'world', d['overlay']
    v = e.wait(lambda: (lambda v: v if v and v.get('waiting') == 3 else None)(shared_value(e)), 5, interval=0.2,
               what='shared clankshire.notices')
    print('      shared clankshire.notices bei offenem Terminal: %r' % v)
    e.clankshire('close-terminal')
    e.wait(lambda: (lambda d: d if d['overlay'] is None and d['mode'] == 'walk' else None)(e.dump()), 3, what='closed')
    no_errors(e, e.dump())


def test_notice_held_one(e):
    """A held 1 (the app repeats it as up+down pairs) sends Yes once at most (only with the active test window)."""
    start(e)
    load(e, 'blocked', 4)
    step(e, 20000)
    wait_n(e, lambda s, d: len(s['list']) == 4, what='four notices')
    if not active_window(e):
        e.skip('test window not active: real key repeat not checked')
    e.wait(lambda: (lambda d: d if d['focused'] else None)(e.dump()), 2, what='map focused')
    time.sleep(FRESH)
    n0 = fake_n(e)
    e.guard()
    subprocess.run(['wtype', '-P', '1', '-s', '1000', '-p', '1'], env=e.env, check=True)
    time.sleep(0.3)
    d = e.dump()
    sent = keys_sent(d, n0)
    what = [k['what'] for k in nsys(d)['keys'] if k['key'] == '1']
    downs = [p for p in d['input']['presses'] if p['key'] == '1' and p['kind'] == 'down' and p['via'] == 'key']
    held = [x for x in d['input']['log'] if x.get('key') == '1' and x.get('held')]
    print('      1 gehalten: gesendet %r, Tasten %s, Drücke %d, Wiederholungen (is_held) %d'
          % (sent, {w: what.count(w) for w in set(what)}, len(downs), len(held)))
    assert sent == [('t1', ['enter'])], sent
    assert len(downs) + len(held) >= 5, ('no repeats seen: was the key held?', downs, held)
    no_errors(e, d)


def test_notice_three_on_release(e):
    """3 held for a second opens the terminal only once let go, and none of its repeats reach the program (only with
    the active test window)."""
    e.ensure_running()
    ensure_space(e)
    start(e)
    addr = real_shell(e, 'clankshire-b4-cat', cat=True)
    try:
        path = term_scenario(e, addr, 0)
        load(e, path, 1)
        wait_n(e, lambda s, d: s['top'] == addr, what='notice of the cat terminal')
        if not active_window(e):
            e.skip('test window not active: real key release not checked')
        e.wait(lambda: (lambda d: d if d['focused'] else None)(e.dump()), 2, what='map focused')
        e.guard()
        p = subprocess.Popen(['wtype', '-P', '3', '-s', '1000', '-p', '3'], env=e.env)
        time.sleep(0.6)
        open_while_held = e.dump()['overlay'] is not None
        p.wait()
        d = e.wait(lambda: (lambda d: d if d['overlay'] and d['mode'] == 'terminal' else None)(e.dump()), 3,
                   what='terminal open after release')
        assert d['overlay']['terminal'] == addr
        time.sleep(0.4)
        out = e.dev('hc', 'read', addr, check=False).stdout or ''
        i = out.rfind('READY>')
        got = out[i + 6:].strip() if i >= 0 else '?' + out[-200:]
        e.clankshire('close-terminal')
        e.wait(lambda: (lambda d: d if d['overlay'] is None else None)(e.dump()), 3, what='closed')
    finally:
        e.dev('hc', 'kill', addr, check=False)
    print('      3 gehalten: offen während gehalten %s, Programm bekam %r' % (open_while_held, got))
    assert not open_while_held, 'the terminal opened while 3 was held'
    assert got == '', ('repeats reached the program', got)
    no_errors(e, e.dump())


def test_notice_hint_keys(e):
    """W2: the top notice's hints name up to two keys per action, as the key map has them now ("1/Z Yes · 2/U No ·
    3/I Terminal" by default, K1). The dump does not carry the drawn text, so this compares screenshots with the
    animations off (the texts themselves: tests/unit/w2_hints.test.mjs): the same keys given explicitly draw the same
    pixels; one key per answer (the look before W2) changes only the hint row of the top card; another second key
    for one answer changes only that key's glyph. The diffs cover the right half of the window (the clock is top
    left)."""
    start(e)
    load(e, 'blocked', 4)
    step(e, 20000)
    wait_n(e, lambda s, d: len(s['list']) == 4 and s['top'] == 't1', what='four notices, the confirmation on top')
    e.clankshire('debug:set:animations:false')
    shots = {}

    def shot(name, keys):
        e.clankshire('debug:set:keys:' + json.dumps(keys))
        d = e.wait(lambda: (lambda d: d if (d['settings'].get('keys') or None) == (keys or None) else None)(e.dump()),
                   2, what='keys %r' % keys)
        assert nsys(d)['top'] == 't1' and by_agent(nsys(d))['t1']['keys'] == ['answer1', 'answer2', 'answer3', 'teleport']
        time.sleep(0.4)                               # the frame after the key map changed
        shots[name] = e.shot(os.path.join(e.dev_dir, 'notice-hint-%s.png' % name))
        return shots[name]

    try:
        default = shot('default', None)
        size = subprocess.run(['magick', 'identify', '-format', '%w %h', default], capture_output=True, text=True,
                              check=True).stdout.split()
        W, H = int(size[0]), int(size[1])
        same = shot('same', {'answer1': ['1', 'z'], 'answer2': ['2', 'u'], 'answer3': ['3', 'i']})
        single = shot('single', {'answer1': ['1'], 'answer2': ['2'], 'answer3': ['3']})
        other = shot('other', {'answer1': ['1', 'k']})
        back = shot('back', None)
    finally:
        e.clankshire('debug:set:keys:null')
        e.clankshire('debug:set:animations:true')
    # Only the right half: the HUD clock (top left, hud.js clockText) keeps ticking with the animations off, so a
    # minute boundary between two shots would otherwise land in every diff. The notice column sits top right.
    half = (W // 2, 0, W - W // 2, H)
    d_same, d_back = e.diff_box(default, same, half), e.diff_box(default, back, half)
    d_single, d_other = e.diff_box(default, single, half), e.diff_box(default, other, half)
    print('      Unterschiede zu 1/Z 2/U 3/I (x, y, w, h): gleich %s, zurück %s, je eine Taste %s, 1/K %s'
          % (d_same, d_back, d_single, d_other))
    assert d_same is None and d_back is None, ('the same keys drew other pixels', d_same, d_back)
    assert d_single and d_other, ('the hint did not change with the keys', d_single, d_other)
    x, y, w, h = d_single
    assert x >= W // 2 and y + h <= H // 2, ('the change is not in the notice column (top right)', d_single, (W, H))
    assert h < H // 10, ('more than the hint row changed', d_single)
    ox, oy, ow, oh = d_other
    assert ow * 4 < w and x <= ox and ox + ow <= x + w and y <= oy and oy + oh <= y + h, \
        ('1/K changes more than one key of the hint row', d_other, d_single)
    no_errors(e, e.dump())
