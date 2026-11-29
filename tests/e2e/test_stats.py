"""E3 acceptance in the app (plan/prompts/E3-stufen-chronik.md): levels from a prepared event log, exactly one
level-up notice for one more round, the chronicle's rows, no notice again after a restart, the blockades written to
the log, the "show levels" switch.

The state folder is the instance's own .dev/<INST>/state (tools/dev.sh sets CLANKSHIRE_STATE_DIR for the window, its core
and its agents; never ~/.local/state/clankshire). The log is prepared here; the assignment terminal -> character is made
once with tools/clankshire stats --update --terms (as the mod hands it over), then the world reads the statistics through
its own runs of tools/clankshire stats (systems/stats.js; tools.json from tools/clankshire install). Checks go through the dump
(systems.stats, panel) and the log file. Every test removes the files it wrote.
"""
import importlib.util
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('e2e_stats_settings_helpers', os.path.join(HERE, 'test_settings.py'))
_S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_S)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CLANKSHIRE = os.path.join(ROOT, 'tools', 'clankshire')
LAGER = 'lager'
LAGER_WORLD = {'format': 1, 'projects': {'local:sp1': {'map': LAGER, 'name': 'Teichner'}}}
MIN = 60000
SPACES = [{'id': 'sp1', 'name': 'Teichner', 'machine': None, 'tabs': []}]
TERMS = {'t1': {'char': 'bruno', 'project': 'local:sp1', 'name': 'Teichner'},
         't2': {'char': 'freya', 'project': 'local:sp1', 'name': 'Teichner'}}


def state_dir(e):
    return os.path.join(e.dev_dir, 'state')


def hcs(e):
    return 'clankshire-%s' % e.inst


def clean(e):
    for n in ('events.jsonl', 'stats.json'):
        try:
            os.remove(os.path.join(state_dir(e), n))
        except OSError:
            pass


def line(e, ts, what, term, tool=''):
    return {'ts': ts, 'terminal': term, 'event': what, 'act': '', 'tool': tool, 'hcs': hcs(e)}


def append(e, lines):
    os.makedirs(state_dir(e), exist_ok=True)
    with open(os.path.join(state_dir(e), 'events.jsonl'), 'a') as f:
        for l in lines:
            f.write(json.dumps(l) + '\n')


def read_log(e):
    out = []
    try:
        with open(os.path.join(state_dir(e), 'events.jsonl')) as f:
            for l in f:
                try:
                    out.append(json.loads(l))
                except ValueError:
                    pass                # the prepared broken line
    except OSError:
        pass
    return out


def clankshire_stats(e, *args):
    env = dict(os.environ, CLANKSHIRE_STATE_DIR=state_dir(e), HC_SESSION=hcs(e))
    p = subprocess.run([sys.executable, CLANKSHIRE, 'stats'] + list(args), capture_output=True, text=True, env=env,
                       timeout=30)
    assert p.returncode == 0, p.stderr
    return p.stdout


def prepared_log(e):
    """freya (t2): 30 rounds of 50 s = 300 + 2 x 5 points, level 2. bruno (t1): 10 rounds of 10 minutes with one tool
    each = 10 x 11 + 50 = 160 points, level 1 (level 2 needs 283)."""
    t = int(time.time() * 1000) - 6 * 3600 * 1000
    lines = []
    for i in range(30):
        lines += [line(e, t + i * MIN, 'prompt', 't2'), line(e, t + i * MIN + 50000, 'stop', 't2')]
    t += 40 * MIN
    for i in range(10):
        s = t + i * 11 * MIN
        lines += [line(e, s, 'prompt', 't1'), line(e, s + 1000, 'tool', 't1', 'Read'), line(e, s + 10 * MIN, 'stop', 't1')]
    lines.append('broken line')
    return lines


def write_prepared(e):
    clean(e)
    os.makedirs(state_dir(e), exist_ok=True)
    with open(os.path.join(state_dir(e), 'events.jsonl'), 'w') as f:
        for l in prepared_log(e):
            f.write((json.dumps(l) if isinstance(l, dict) else l) + '\n')
    out = json.loads(clankshire_stats(e, '--update', '--json', '--range', 'all', '--terms', json.dumps(TERMS)))
    assert {c: v['level'] for c, v in out['levels'].items()} == {'bruno': 1, 'freya': 2}, out['levels']
    assert out['bad'] == 1, out


def scenario(e):
    terms = []
    for i, (addr, char) in enumerate((('t1', 'bruno'), ('t2', 'freya'))):
        terms.append({'address': addr, 'created_ms': -60000 + i, 'status': 'working', 'turn': 0,
                      'labels': {'herdr.space': 'sp1', 'herdr.tab': 'tb%d' % (i + 1), 'herdr.seen': '0',
                                 'clankshire.task': 'Task %d' % (i + 1), 'clankshire.act': 'code', 'clankshire.char': char},
                      'report': {'app': 'claude-code', 'state': 'working', 'msg': 'x'}})
    tl = [{'at': 10000, 'terminal': 't1', 'set': {'status': 'blocked', 'turn': 1, 'report': {
              'app': 'claude-code', 'state': 'blocked', 'kind': 'permission', 'msg': 'approve Bash: ls'}}},
          {'at': 20000, 'terminal': 't1', 'set': {'status': 'working', 'report': {
              'app': 'claude-code', 'state': 'working', 'msg': 'go on'}}}]
    path = os.path.join(e.dev_dir, 'stats-scenario.json')
    with open(path, 'w') as f:
        json.dump({'spaces': SPACES, 'terminals': terms, 'timeline': tl}, f)
    return path


def ss(d):
    return d['systems']['stats']


def wait_s(e, cond, timeout=8.0, what=''):
    # a dump of a world still starting (layout switch) has no systems yet
    return e.wait(lambda: (lambda d: d if d and (d.get('systems') or {}).get('stats') and cond(ss(d), d) else None)(
        e.try_dump(1.0)), timeout, interval=0.1,
                  what=what)


def start_world(e):
    """The window with CLANKSHIRE_STATE_DIR of tools/dev.sh (a window started before E3 lacks it: started again)."""
    for attempt in range(2):
        e.ensure_running()
        e.write_state('world.json', LAGER_WORLD)
        e.fresh(LAGER, client={'format': 1, 'sit_after_s': 0, 'free_drift_after_s': 0})
        d = wait_s(e, lambda s, d: s.get('dir'), 4, 'state folder')
        if ss(d)['dir'] == state_dir(e):
            return d
        e.stop()
    raise AssertionError('the window does not use %s' % state_dir(e))


def no_errors(d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']


def chron(d):
    p = d.get('panel')
    return p if p and p.get('id') == 'chronicle' and p.get('open') else None


# ---- tests ----------------------------------------------------------------------------------------------------
def test_stats_levels_levelup_chronicle(e):
    write_prepared(e)
    try:
        start_world(e)
        d = wait_s(e, lambda s, d: s['adopted'] and s['levels'] == {'bruno': 1, 'freya': 2}, what='levels taken over')
        s = ss(d)
        assert s['dir'] == state_dir(e), s['dir']
        assert s['tool'] and s['tool'].endswith('tools/clankshire'), s['tool']
        assert s['levelups'] == [] and s['banner'] == [], s
        assert s['last']['error'] is None, s['last']
        no_errors(d)
        # the fake agents with their characters: the world hands over the same assignment
        e.clankshire('debug:stats:fake:on')
        e.clankshire('debug:fake:%s:paused' % scenario(e))
        e.wait(lambda: (lambda d: d if len(d['agents']) == 2 and d['systems']['agents']['figures'] else None)(e.dump()),
               6, interval=0.1, what='scenario')
        # a blockade of t1: start and end land in the log with bruno and the project
        e.clankshire('debug:step:10000')
        wait_s(e, lambda s, d: s['blocked'] == ['t1'], 4, 'blocked t1')
        e.clankshire('debug:step:10000')
        wait_s(e, lambda s, d: s['blocked'] == [], 4, 'unblocked t1')
        log = e.wait(lambda: (lambda l: l if len([x for x in l if x['event'] in ('block', 'unblock')]) == 2 else None)(
            read_log(e)), 6, interval=0.1, what='block lines in the log')
        bl = [x for x in log if x['event'] in ('block', 'unblock')]
        assert [(x['event'], x['terminal'], x.get('char'), x.get('project'), x['hcs']) for x in bl] == [
            ('block', 't1', 'bruno', 'local:sp1', hcs(e)), ('unblock', 't1', 'bruno', 'local:sp1', hcs(e))], bl
        assert bl[0].get('kind') == 'permission', bl[0]
        e.clankshire('debug:stats:run')
        d = wait_s(e, lambda s, d: s['runs'] >= 2 and not s['busy'] and s['terms'] == 2, what='run with the assignment')
        assert ss(d)['levelups'] == [], ss(d)['levelups']
        # the hand-over says since when each terminal has its owner: the fake terminals' created_ms (start - 60 s)
        since = ss(d)['since']
        now = int(time.time() * 1000)
        assert set(since) == {'t1', 't2'} and since['t2'] - since['t1'] == 1, since
        assert now - 10 * MIN < since['t1'] < now - 50000, since
        # the poll of a hidden world (forced here: the world is shown) reads the same states and writes nothing new
        e.clankshire('debug:stats:poll')
        d = wait_s(e, lambda s, d: s['polls'] >= 1, 3, 'hidden poll')
        assert ss(d)['blocked'] == [] and len(ss(d)['logged']) == 2, ss(d)['logged']
        # one more round of bruno (4 hours of work): level 2, exactly one notice, cheer, the sound key
        now = int(time.time() * 1000)
        append(e, [line(e, now - 245 * MIN, 'prompt', 't1'), line(e, now - 5 * MIN, 'stop', 't1')])
        e.clankshire('debug:stats:run')
        d = wait_s(e, lambda s, d: s['levelups'], what='level-up')
        s = ss(d)
        assert [(u['char'], u['from'], u['to']) for u in s['levelups']] == [('bruno', 1, 2)], s['levelups']
        assert s['banner'] == [{'char': 'bruno', 'level': 2}], s['banner']
        assert 'bruno' in s['cheer'], s['cheer']
        assert s['levels'] == {'bruno': 2, 'freya': 2}, s['levels']
        e.clankshire('debug:stats:run')
        d = wait_s(e, lambda s, d: s['runs'] >= 4 and not s['busy'], what='another run')
        assert len(ss(d)['levelups']) == 1, ss(d)['levelups']
        # the chronicle: K opens it, troop of all time, then the projects tab
        e.clankshire('key:down:k')
        e.clankshire('key:up:k')
        d = e.wait(lambda: (lambda d: d if chron(d) else None)(e.dump()), 3, what='chronicle open')
        p = chron(d)
        assert (p['tab'], p['range']) == ('troop', 'today'), p
        e.clankshire('key:down:enter')
        e.clankshire('key:up:enter')
        e.clankshire('key:down:enter')
        e.clankshire('key:up:enter')
        p = chron(e.dump())
        assert p['range'] == 'all' and p['state'] == 'ok', p
        rows = {r['id']: r for r in p['rows']}
        assert set(rows) == {'bruno', 'freya'}, p['rows']
        assert (rows['freya']['level'], rows['freya']['xp'], rows['freya']['rounds']) == (2, 310, 30), rows['freya']
        assert (rows['bruno']['level'], rows['bruno']['rounds']) == (2, 11), rows['bruno']
        assert rows['bruno']['xp'] == 10 * 11 + 10 + 5 * 34, rows['bruno']
        assert rows['bruno']['wait_ms'] > 0, rows['bruno']
        assert [r['id'] for r in p['rows']] == ['freya', 'bruno'], 'most points first (310, 290)'
        assert p['lines'][0].startswith('Freya') and p['lines'][1].startswith('Bruno'), p['lines']
        e.clankshire('key:down:right')
        e.clankshire('key:up:right')
        p = chron(e.dump())
        assert p['tab'] == 'projects' and [r['id'] for r in p['rows']] == ['local:sp1'], p
        assert p['rows'][0]['name'] == 'Teichner' and p['rows'][0]['rounds'] == 41 and p['rows'][0]['chars'] == 2, p['rows']
        e.clankshire('debug:close')
        # a restart takes the levels over silently: no notice again
        e.clankshire('debug:fake:off')
        e.do('layout.switch', {'name': 'main'})
        e.wait(lambda: e.status().get('layout') == 'main', 5, what='layout main')
        time.sleep(0.3)
        e.do('layout.switch', {'name': 'clankshire'})
        d = wait_s(e, lambda s, d: s['adopted'], what='levels after the restart')
        assert ss(d)['levels'] == {'bruno': 2, 'freya': 2} and ss(d)['levelups'] == [], ss(d)
        no_errors(d)
        print('      levels 1/2 from the log, bruno 1 -> 2 once (banner, cheer), chronicle rows, silent after restart')
    finally:
        try:
            e.clankshire('debug:fake:off')
        except RuntimeError:
            pass
        clean(e)


def test_stats_failed_run_alert(e):
    """A run that cannot write stats.json: the error stays in world.stats (chronicle line) and as the alert "stats";
    the next good run clears it. An empty result after that announces no level-up."""
    write_prepared(e)
    path = os.path.join(state_dir(e), 'stats.json')
    try:
        start_world(e)
        wait_s(e, lambda s, d: s['adopted'] and s['levels'] == {'bruno': 1, 'freya': 2}, what='levels')
        os.remove(path)
        os.mkdir(path)                  # stats.json can no longer be written (nor read)
        e.clankshire('debug:stats:run')
        d = wait_s(e, lambda s, d: [a for a in d.get('alerts') or [] if a['code'] == 'stats'], what='alert stats')
        s = ss(d)
        assert s['last']['code'] == 1 and 'clankshire stats' in s['last']['error'], s['last']
        a = [x for x in d['alerts'] if x['code'] == 'stats'][0]
        assert 'chronicle could not be updated' in a['text'], a
        assert s['levels'] == {'bruno': 1, 'freya': 2} and s['levelups'] == [], 'an empty result keeps the levels'
        e.clankshire('key:down:k')
        e.clankshire('key:up:k')
        p = e.wait(lambda: chron(e.dump()), 3, what='chronicle open')
        assert p['error'] and 'clankshire stats' in p['error'], p
        e.clankshire('debug:close')
        os.rmdir(path)
        clankshire_stats(e, '--update', '--terms', json.dumps(TERMS))  # the table terminal -> character lived in it
        e.clankshire('debug:stats:run')
        d = wait_s(e, lambda s, d: s['last'] and s['last']['code'] == 0 and not s['busy'] and not [
            a for a in d.get('alerts') or [] if a['code'] == 'stats'], what='alert cleared')
        assert ss(d)['levelups'] == [], 'the statistics made again from the log: no level-up after the fact'
        assert ss(d)['levels'] == {'bruno': 1, 'freya': 2}, ss(d)['levels']
        print('      failed run: alert "stats", chronicle error line, levels kept; cleared by the next good run')
    finally:
        if os.path.isdir(path):
            os.rmdir(path)
        clean(e)


def test_stats_show_levels_switch(e):
    write_prepared(e)
    try:
        start_world(e)
        wait_s(e, lambda s, d: s['adopted'] and s['levels'] == {'bruno': 1, 'freya': 2}, what='levels')
        e.clankshire('debug:open:settings')
        e.wait(lambda: _S.sp(e.dump()), 3, what='settings')
        p = _S.section(e, 'world')
        assert _S.rowof(p, 'levels')['value'] is True, p['rows']
        _S.row(e, 'levels')
        _S.tap(e, 'enter')
        assert _S.rowof(_S.sp(e.dump()), 'levels')['value'] is False
        e.wait(lambda: (lambda d: d if d['settings'].get('levels') is False else None)(e.dump()), 3, what='levels off')
        e.wait(lambda: _S.client(e).get('levels') is False, 3, what='client.json levels')
        e.clankshire('debug:close')
        now = int(time.time() * 1000)
        append(e, [line(e, now - 245 * MIN, 'prompt', 't1'), line(e, now - 5 * MIN, 'stop', 't1')])
        e.clankshire('debug:stats:run')
        d = wait_s(e, lambda s, d: s['levelups'], what='level-up while off')
        s = ss(d)
        assert s['levels']['bruno'] == 2 and s['banner'] == [] and s['cheer'] == [], s
        assert s['levelups'][0]['shown'] is False, s['levelups']
        no_errors(d)
        print('      show levels off: the level-up is kept, no notice, no cheer')
    finally:
        clean(e)
        e.write_state('client.json', {'format': 1, 'start_menu': False})
