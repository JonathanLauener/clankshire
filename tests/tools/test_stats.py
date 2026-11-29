"""E3: the statistics (tools/clankshirelib/statslib.py, tools/clankshire stats; Spec 04 section 13).

Every test works in a temporary folder inside the project (never ~/.local/state/clankshire) and in the time zone
Europe/Zurich, so midnight is where the tests expect it.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import helpers  # noqa: E402,F401  (puts tools/ and tools/clankshirelib/ on sys.path)
import statslib  # noqa: E402
from statslib import Stats, level_for, xp_for_level, update  # noqa: E402

ROOT = helpers.ROOT
TEST_TMP = os.path.join(ROOT, '.dev', 'test-tmp')
MIN = 60000
HCS = 'clankshire-test'
_TZ = None


def setUpModule():
    global _TZ
    _TZ = os.environ.get('TZ')
    os.environ['TZ'] = 'Europe/Zurich'
    time.tzset()


def tearDownModule():
    if _TZ is None:
        os.environ.pop('TZ', None)
    else:
        os.environ['TZ'] = _TZ
    time.tzset()


def at(y, mo, d, h=12, mi=0):
    return int(time.mktime((y, mo, d, h, mi, 0, 0, 0, -1)) * 1000)


NOW = None


def ev(ts, what, term='t7', tool='', **kw):
    e = {'ts': ts, 'terminal': term, 'event': what, 'act': '', 'tool': tool, 'hcs': HCS}
    e.update(kw)
    return e


class Base(unittest.TestCase):
    def setUp(self):
        os.makedirs(TEST_TMP, exist_ok=True)
        self.dir = tempfile.mkdtemp(prefix='stats-', dir=TEST_TMP)
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.now = at(2026, 11, 13, 15)
        self.terms = {'t7': {'char': 'mira', 'project': 'local:sp1', 'name': 'Teichner'}}

    def log(self, *events, raw=None):
        with open(os.path.join(self.dir, 'events.jsonl'), 'a', encoding='utf-8') as f:
            for e in events:
                f.write(json.dumps(e) + '\n')
            if raw is not None:
                f.write(raw)

    def up(self, terms='default', now=None):
        return update(self.dir, self.terms if terms == 'default' else terms, now or self.now, HCS)

    def char(self, res, rng='all', c='mira'):
        return res['ranges'][rng]['chars'].get(c)


class TestPoints(Base):
    def test_points_per_rule(self):
        t = self.now - 30 * MIN
        self.log(ev(t, 'prompt'), ev(t + 1000, 'tool', tool='Read'), ev(t + 2000, 'tool', tool='Read'),
                 ev(t + 3000, 'tool', tool='Edit'), ev(t + 4000, 'tool', tool='Read'), ev(t + 25 * MIN, 'stop'))
        r = self.char(self.up())
        self.assertEqual((r['rounds'], r['tools'], r['work_ms']), (1, 3, 25 * MIN))
        self.assertEqual(r['xp'], 10 + 3 + 2 * 5)          # round, three changes, two full 10 minutes
        self.assertEqual(r['projects'], ['local:sp1'])
        p = self.up()['ranges']['all']['projects']['local:sp1']
        self.assertEqual((p['xp'], p['chars']), (23, ['mira']))

    def test_tool_cap_per_round(self):
        t = self.now - 60 * MIN
        self.log(ev(t, 'prompt'), *[ev(t + i + 1, 'tool', tool='Read' if i % 2 else 'Bash') for i in range(30)],
                 ev(t + 100, 'stop'))
        r = self.char(self.up())
        self.assertEqual((r['tools'], r['xp']), (30, 10 + 20))
        self.log(ev(t + 200, 'prompt'), ev(t + 201, 'tool', tool='Read'), ev(t + 300, 'stop'))
        r = self.char(self.up())
        self.assertEqual(r['xp'], 30 + 10 + 1, 'a new round counts tool changes again')
        self.assertEqual(r['rounds'], 2)

    def test_round_without_prompt_starts_at_first_tool(self):
        t = self.now - 30 * MIN
        self.log(ev(t, 'tool', tool='Read'), ev(t + 20 * MIN, 'stop'))
        self.assertEqual(self.char(self.up())['work_ms'], 20 * MIN)

    def test_end_drops_round_and_new_prompt_restarts(self):
        t = self.now - 60 * MIN
        self.log(ev(t, 'prompt'), ev(t + MIN, 'end'), ev(t + 2 * MIN, 'stop'))
        r = self.char(self.up())
        self.assertEqual((r['rounds'], r['work_ms']), (1, 0))
        self.log(ev(t + 10 * MIN, 'prompt'), ev(t + 20 * MIN, 'prompt'), ev(t + 25 * MIN, 'stop'))
        self.assertEqual(self.char(self.up())['work_ms'], 5 * MIN)

    def test_work_over_midnight(self):
        self.log(ev(at(2026, 11, 12, 23, 50), 'prompt'), ev(at(2026, 11, 13, 0, 20), 'stop'))
        res = self.up()
        self.assertEqual(self.char(res, 'today')['work_ms'], 20 * MIN)
        self.assertEqual(self.char(res, 'today')['rounds'], 1, 'the round counts on the day it ended')
        self.assertEqual(self.char(res, '7d')['work_ms'], 30 * MIN)
        self.assertEqual(self.char(res, 'all')['xp'], 10 + 3 * 5)
        days = res['state']['days']
        self.assertEqual(days['2026-11-12']['mira\tlocal:sp1']['work_ms'], 10 * MIN)

    def test_ranges_and_roll(self):
        for d in (2, 10, 13):           # 11 days ago, 3 days ago, today
            t = at(2026, 11, d, 10)
            self.log(ev(t, 'prompt'), ev(t + MIN, 'stop'))
        res = self.up()
        self.assertEqual([self.char(res, r)['rounds'] for r in ('today', '7d', 'all')], [1, 2, 3])
        self.assertNotIn('2026-11-02', res['state']['days'], 'older days are folded into "older"')
        self.assertEqual(res['state']['older']['mira\tlocal:sp1']['rounds'], 1)
        res = self.up(now=at(2026, 11, 20, 9))      # a week later: only all time is left
        self.assertIsNone(self.char(res, 'today'))
        self.assertIsNone(self.char(res, '7d'))
        self.assertEqual(self.char(res, 'all')['rounds'], 3)


class TestLog(Base):
    def test_broken_lines(self):
        t = self.now - 10 * MIN
        self.log(ev(t, 'prompt'), raw='not json\n[1, 2]\n{"ts": "x", "event": "stop"}\n\n')
        self.log(ev(t + MIN, 'stop'), raw='{"ts": %d, "terminal": "t7", "event": "pro' % (t + 2 * MIN))
        res = self.up()
        self.assertEqual(res['bad'], 3)
        self.assertEqual(self.char(res)['rounds'], 1)
        # the line still being written is taken once it is complete
        self.log(raw='mpt", "tool": ""}\n')
        self.log(ev(t + 3 * MIN, 'stop'))
        res = self.up()
        self.assertEqual((res['bad'], self.char(res)['rounds'], self.char(res)['work_ms']), (3, 2, 2 * MIN))

    def test_reading_twice_counts_nothing_twice(self):
        t = self.now - 30 * MIN
        self.log(ev(t, 'prompt'), ev(t + 1, 'tool', tool='Read'), ev(t + 10 * MIN, 'stop'))
        a = self.up()
        b = self.up()
        self.assertEqual(a['ranges'], b['ranges'])
        self.assertEqual(b['lines'], 0)
        self.log(ev(t + 11 * MIN, 'prompt'), ev(t + 12 * MIN, 'stop'))
        c = self.up()
        self.assertEqual(self.char(c)['rounds'], 2)
        self.assertEqual(c['lines'], 2)

    def test_cut_log(self):
        t = self.now - 60 * MIN
        first = [ev(t + i * MIN, 'prompt' if i % 2 == 0 else 'stop') for i in range(6)]
        self.log(*first)
        self.assertEqual(self.char(self.up())['rounds'], 3)
        # someone cut the oldest lines and the hook wrote on: only the new lines count
        os.remove(os.path.join(self.dir, 'events.jsonl'))
        self.log(*first[4:], ev(t + 10 * MIN, 'prompt'), ev(t + 11 * MIN, 'stop'))
        self.assertEqual(self.char(self.up())['rounds'], 4)
        # cut to nothing
        open(os.path.join(self.dir, 'events.jsonl'), 'w').close()
        self.assertEqual(self.char(self.up())['rounds'], 4)
        self.log(ev(t + 20 * MIN, 'prompt'), ev(t + 21 * MIN, 'stop'))
        self.assertEqual(self.char(self.up())['rounds'], 5)

    def test_hook_registered_twice_counts_once(self):
        t = self.now - 30 * MIN
        old = lambda e: {k: v for k, v in e.items() if k != 'hcs'}       # an older hook copy writes no hcs
        for e in (ev(t, 'prompt'), ev(t + MIN, 'tool', tool='Read'), ev(t + 2 * MIN, 'stop')):
            self.log(old(e), e)
        res = self.up()
        r = self.char(res)
        self.assertEqual((r['rounds'], r['tools'], r['xp']), (1, 1, 11))
        self.assertEqual(res['state']['dupes'], 3)
        self.log(ev(t + 2 * MIN, 'stop'))                       # also across two runs
        self.assertEqual(self.char(self.up())['rounds'], 1)

    def test_near_copies_count_once_parallel_tools_count(self):
        t = self.now - 30 * MIN
        # the hook registered twice: every copy reads its own clock, a few ms apart
        self.log(ev(t, 'prompt'), ev(t + 3, 'prompt'), ev(t + MIN, 'tool', tool='Read'), ev(t + MIN + 2, 'tool', tool='Read'),
                 ev(t + 2 * MIN, 'stop'), ev(t + 2 * MIN + 2, 'stop'))
        res = self.up()
        r = self.char(res)
        self.assertEqual((r['rounds'], r['tools'], r['xp']), (1, 1, 11))
        self.assertEqual(res['state']['dupes'], 3)
        # tools used in parallel a few ms apart are real changes; two rounds seconds apart are two rounds
        u = t + 10 * MIN
        self.log(ev(u, 'prompt'), ev(u + 1, 'tool', tool='Bash'), ev(u + 2, 'tool', tool='Read'),
                 ev(u + 3, 'tool', tool='Bash'), ev(u + 5000, 'stop'), ev(u + 9000, 'prompt'), ev(u + 15000, 'stop'))
        r = self.char(self.up())
        self.assertEqual((r['rounds'], r['tools']), (3, 4))

    def test_damaged_stats_json_is_made_again(self):
        t = self.now - 30 * MIN
        self.log(ev(t, 'prompt'), ev(t + MIN, 'stop'))
        path = os.path.join(self.dir, 'stats.json')
        for bad in ({'format': 1, 'state': {'rounds': [1]}}, {'format': 1, 'state': {'days': {'2026-11-13': {'a\tb': 5}}}},
                    {'format': 1, 'terminals': {'%s|t7' % HCS: [5]}},
                    {'format': 1, 'state': {'days': {'2026-11-13': {'mira\tlocal:sp1': {'rounds': 'x'}}}, 'pos': 'x'}},
                    {'format': 2, 'state': {'pos': 10 ** 6}}):
            with open(path, 'w') as f:
                json.dump(bad, f)
            res = self.up()
            self.assertEqual(self.char(res)['rounds'], 1, bad)
            self.assertEqual(self.char(self.up())['rounds'], 1, 'and the next run goes on from there')

    def test_no_log_and_unknown_events(self):
        res = self.up()
        self.assertEqual(res['ranges']['all'], {'chars': {}, 'projects': {}})
        self.log(ev(self.now - MIN, 'later-kind'))
        self.assertEqual(self.up()['bad'], 0, 'an event of a later version is no broken line')


class TestOwners(Base):
    def test_pending_until_named(self):
        t = self.now - 30 * MIN
        self.log(ev(t, 'prompt', term='t9'), ev(t + 5 * MIN, 'stop', term='t9'))
        res = self.up(terms=None)
        self.assertEqual(res['ranges']['all']['chars'], {})
        self.assertIn('%s|t9' % HCS, res['state']['pending'])
        res = self.up(terms={'t9': {'char': 'bruno', 'project': 'local:sp2'}})
        self.assertEqual(self.char(res, 'all', 'bruno')['rounds'], 1)
        self.assertEqual(res['state']['pending'], {})

    def test_owner_changes_over_time(self):
        t = self.now - 60 * MIN
        self.log(ev(t, 'prompt'), ev(t + MIN, 'stop'))
        self.up()
        later = self.now + 10 * MIN
        self.log(ev(later + MIN, 'prompt'), ev(later + 2 * MIN, 'stop'))
        res = update(self.dir, {'t7': {'char': 'bruno', 'project': 'local:sp1'}}, later, HCS)
        self.assertEqual(self.char(res, 'all', 'mira')['rounds'], 1)
        self.assertEqual(self.char(res, 'all', 'bruno')['rounds'], 1)

    def test_owner_at_the_time_of_the_event(self):
        # t7 was mira; the core restarts and gives t7 to bruno (created at T), who finishes 5 rounds while no run
        # happens (clankshire hidden, app closed). The next run names bruno with since=T: the rounds are his.
        t = self.now - 60 * MIN
        self.log(ev(t, 'prompt'), ev(t + MIN, 'stop'))
        self.up()
        T = self.now - 30 * MIN
        for i in range(5):
            self.log(ev(T + 1000 + i * 9000, 'prompt'), ev(T + 5000 + i * 9000, 'stop'))
        res = self.up(terms={'t7': {'char': 'bruno', 'project': 'local:sp1', 'since': T}})
        self.assertEqual(self.char(res, 'all', 'mira')['rounds'], 1)
        self.assertEqual(self.char(res, 'all', 'bruno')['rounds'], 5)

    def test_end_closes_the_owner(self):
        # without since: mira's session ends; what follows waits and goes to the owner the mod names next
        t = self.now - 60 * MIN
        self.log(ev(t, 'prompt'), ev(t + MIN, 'stop'))
        self.up()
        self.log(ev(t + 2 * MIN, 'end'), ev(t + 10 * MIN, 'prompt'), ev(t + 11 * MIN, 'stop'))
        res = self.up(terms=None)
        self.assertEqual(self.char(res, 'all', 'mira')['rounds'], 1)
        self.assertTrue(res['state']['pending'], 'after the end the round waits')
        res = self.up(terms={'t7': {'char': 'bruno', 'project': 'local:sp1'}})
        self.assertEqual(self.char(res, 'all', 'mira')['rounds'], 1)
        self.assertEqual(self.char(res, 'all', 'bruno')['rounds'], 1)
        self.assertEqual(res['state']['pending'], {})

    def test_end_and_same_owner_in_one_run(self):
        # /clear: the session ends and a new one starts in the same terminal with the same character
        t = self.now - 60 * MIN
        self.log(ev(t, 'prompt'), ev(t + MIN, 'stop'), ev(t + 2 * MIN, 'end'), ev(t + 3 * MIN, 'prompt'),
                 ev(t + 4 * MIN, 'stop'))
        res = self.up()
        self.assertEqual(self.char(res)['rounds'], 2)
        self.assertEqual(res['state']['pending'], {})

    def test_points_older_than_the_terminal_stay_unowned(self):
        # t9 was used by agents nobody named (clankshire closed for days); the first owner named with since gets only
        # what happened in its own terminal
        old = self.now - 2 * 86400 * 1000
        self.log(ev(old, 'prompt', term='t9'), ev(old + MIN, 'stop', term='t9'))
        self.up(terms=None)
        T = self.now - 30 * MIN
        self.log(ev(T + MIN, 'prompt', term='t9'), ev(T + 2 * MIN, 'stop', term='t9'))
        res = self.up(terms={'t9': {'char': 'bruno', 'project': 'local:sp2', 'since': T}})
        self.assertEqual(self.char(res, 'all', 'bruno')['rounds'], 1)
        held = res['state']['pending']['%s|t9' % HCS]
        self.assertEqual(sorted(i[1] for i in held), ['rounds', 'work_ms'], 'the old round keeps waiting')
        res = self.up(terms=None, now=self.now + 8 * 86400 * 1000)
        self.assertEqual(res['state']['pending'], {})
        self.assertEqual(res['state']['lost'], 2)

    def test_core_session_cleaned_as_the_hook_does(self):
        self.assertEqual(statslib.clean_hcs('my session/x'), 'my_session_x')
        self.assertEqual(statslib.clean_hcs('a' * 250), 'a' * 200)
        self.assertEqual(statslib.clean_hcs('..'), '_')
        t = self.now - 30 * MIN
        self.log(dict(ev(t, 'prompt'), hcs='my_session'), dict(ev(t + MIN, 'stop'), hcs='my_session'))
        res = update(self.dir, self.terms, self.now, 'my session')
        self.assertEqual(self.char(res)['rounds'], 1)

    def test_other_core_is_not_mixed_in(self):
        t = self.now - 30 * MIN
        self.log(ev(t, 'prompt', hcs='clankshire-other'), ev(t + MIN, 'stop', hcs='clankshire-other'))
        res = self.up()
        self.assertEqual(res['ranges']['all']['chars'], {})

    def test_extra_figure_counts_for_the_project(self):
        t = self.now - 30 * MIN
        self.log(ev(t, 'prompt'), ev(t + MIN, 'stop'))
        res = self.up(terms={'t7': {'char': None, 'project': 'local:sp1'}})
        self.assertEqual(res['ranges']['all']['chars'], {})
        self.assertEqual(res['ranges']['all']['projects']['local:sp1']['rounds'], 1)
        self.assertEqual(res['names']['projects'], {})

    def test_waiting_time(self):
        t = self.now - 60 * MIN
        own = {'char': 'mira', 'project': 'local:sp1'}
        self.log(ev(t, 'prompt'), ev(t + MIN, 'block', kind='permission', **own),
                 ev(t + 2 * MIN, 'block', **own),                       # the client restarted: first start holds
                 ev(t + 4 * MIN, 'unblock', **own),
                 ev(t + 5 * MIN, 'block', **own), ev(t + 7 * MIN, 'tool', tool='Bash'),   # a hook event ends it
                 ev(t + 9 * MIN, 'unblock', **own), ev(t + 10 * MIN, 'stop'))
        r = self.char(self.up(terms=None))
        self.assertEqual(r['wait_ms'], 3 * MIN + 2 * MIN)
        self.assertEqual(r['work_ms'], 10 * MIN)

    def test_block_is_capped_and_closed_when_old(self):
        t = self.now - 20 * 3600 * 1000
        self.log(ev(t, 'block', char='mira', project='local:sp1'))
        r = self.char(self.up(terms=None))
        self.assertEqual(r['wait_ms'], statslib.BLOCK_MAX_MS)


class TestLevels(unittest.TestCase):
    XPS = [0, 1, 99, 100, 101, 282, 283, 284, 519, 520, 799, 800, 801, 1117, 1118, 3161, 3162, 3163, 10000, 123456]

    def test_boundaries(self):
        self.assertEqual([xp_for_level(n) for n in (1, 2, 3, 4, 5, 10)], [100, 283, 520, 800, 1118, 3162])
        self.assertEqual(level_for(99), {'level': 0, 'into': 99, 'need': 100})
        self.assertEqual(level_for(100), {'level': 1, 'into': 0, 'need': 183})
        self.assertEqual(level_for(800), {'level': 4, 'into': 0, 'need': 318})
        self.assertEqual(level_for(-5)['level'], 0)
        for x in range(0, 20000, 37):
            lv = level_for(x)
            self.assertTrue(xp_for_level(lv['level']) <= x < xp_for_level(lv['level'] + 1), x)

    def test_same_as_pure_stats_js(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node missing')
        mod = os.path.join(ROOT, 'mod', 'clankshire', 'src', 'pure', 'stats.js')
        xs = self.XPS + list(range(0, 5000, 13))
        code = ('import { levelFor } from %s; console.log(JSON.stringify(%s.map((x) => levelFor(x))));'
                % (json.dumps('file://' + mod), json.dumps(xs)))
        p = subprocess.run([node, '--input-type=module', '-e', code], capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), [level_for(x) for x in xs])

    def test_levels_in_result(self):
        s = Stats(None, HCS)
        s.set_terms({'t7': {'char': 'mira', 'project': 'local:sp1'}}, 0)
        now = at(2026, 11, 13)
        for i in range(10):
            s.apply(ev(now - 10 * MIN + i, 'prompt'))
            s.apply(ev(now - 10 * MIN + i, 'stop'))
        res = s.result(now)
        self.assertEqual(res['levels']['mira'], {'level': 1, 'into': 0, 'need': 183, 'xp': 100})


class TestCli(Base):
    def run_clankshire(self, *args, env=None):
        e = dict(os.environ, CLANKSHIRE_STATE_DIR=self.dir)
        e.pop('HC_SESSION', None)       # never ask a real core
        e.update(env or {})
        return subprocess.run([sys.executable, helpers.CLANKSHIRE, 'stats'] + list(args), capture_output=True,
                              text=True, env=e, timeout=30)

    def test_update_json_and_text(self):
        t = int(time.time() * 1000) - 20 * MIN
        self.log(ev(t, 'prompt', hcs='default'), ev(t + 1, 'tool', tool='Read', hcs='default'),
                 ev(t + 2 * MIN, 'stop', hcs='default'))
        terms = json.dumps({'t7': {'char': 'mira', 'project': 'local:sp1', 'name': 'Teichner'}})
        p = self.run_clankshire('--update', '--json', '--range', 'all', '--terms', terms)
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout)
        self.assertEqual(out['chars']['mira']['rounds'], 1)
        self.assertEqual(out['chars']['mira']['xp'], 11)
        self.assertEqual(out['levels']['mira']['level'], 0)
        self.assertEqual(out['names']['projects'], {'local:sp1': 'Teichner'})
        p = self.run_clankshire('--range', 'all')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('mira', p.stdout)
        self.assertIn('Teichner (local:sp1)', p.stdout)
        self.assertTrue(os.path.isfile(os.path.join(self.dir, 'stats.json')))

    def test_log_block_lines(self):
        p = self.run_clankshire('--log', 'block', '--terminal', 't7', '--char', 'mira', '--project', 'local:sp1',
                            '--kind', 'permission', '--quiet', env={'HC_SESSION': 'clankshire-x'})
        self.assertEqual((p.returncode, p.stdout), (0, ''), p.stderr)
        p = self.run_clankshire('--log', 'unblock', '--terminal', 't7', '--char', 'mira', '--project', 'local:sp1',
                            '--update', '--json', '--range', 'all', env={'HC_SESSION': 'clankshire-x'})
        self.assertEqual(p.returncode, 0, p.stderr)
        with open(os.path.join(self.dir, 'events.jsonl')) as f:
            lines = [json.loads(l) for l in f]
        self.assertEqual([(l['event'], l['hcs'], l['terminal']) for l in lines],
                         [('block', 'clankshire-x', 't7'), ('unblock', 'clankshire-x', 't7')])
        self.assertEqual(lines[0]['kind'], 'permission')
        self.assertIn('mira', json.loads(p.stdout)['chars'])

    def test_never_into_a_link(self):
        target = os.path.join(self.dir, 'elsewhere')
        open(target, 'w').close()
        os.symlink(target, os.path.join(self.dir, 'events.jsonl'))
        self.run_clankshire('--log', 'block', '--terminal', 't7', '--quiet')
        self.assertEqual(os.path.getsize(target), 0)

    def test_log_hcs_cleaned(self):
        p = self.run_clankshire('--log', 'block', '--terminal', 't7', '--quiet', env={'HC_SESSION': 'my session'})
        self.assertEqual(p.returncode, 0, p.stderr)
        with open(os.path.join(self.dir, 'events.jsonl')) as f:
            self.assertEqual(json.loads(f.readline())['hcs'], 'my_session')

    @unittest.skipIf(os.geteuid() == 0, 'root writes anywhere')
    def test_failed_update_exits_1(self):
        os.chmod(self.dir, 0o500)
        self.addCleanup(os.chmod, self.dir, 0o700)
        p = self.run_clankshire('--update', '--quiet')
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertIn('clankshire stats', p.stderr)

    def test_bad_input(self):
        self.assertEqual(self.run_clankshire('--update', '--terms', '[1]').returncode, 2)
        self.assertEqual(self.run_clankshire('--log', 'block').returncode, 2)


if __name__ == '__main__':
    unittest.main()
