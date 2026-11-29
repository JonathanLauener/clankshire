"""Tests for hooks/clankshire-hook.sh and `clankshire hooks` (B2, Spec 03 section 5).

The hook runs with the real inputs from spike/s3/hook-inputs/ and a fake `hc` first in PATH that records its
arguments. CLANKSHIRE_STATE_DIR, XDG_RUNTIME_DIR and HOME point into a temporary folder inside the project
(.dev/tests/, Spec 03 section 5), so nothing of the user's state is read or written. ~/.claude/settings.json is
only read (copied), and its checksum is compared.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import tempfile
import time
import unittest

from helpers import ROOT, CLANKSHIRE
import cmd_hooks

HOOK = os.path.join(ROOT, 'hooks', 'clankshire-hook.sh')
INPUTS = os.path.join(ROOT, 'spike', 's3', 'hook-inputs')
USER_SETTINGS = os.path.expanduser('~/.claude/settings.json')
US = '\x1f'
TEST_TMP = os.path.join(ROOT, '.dev', 'tests')
INSTALLED = cmd_hooks.HOOK  # path written into settings files (the real path of HOOK)
TEST_PATTERNS = ['pytest -q', 'python3 -m unittest discover -s tests/tools', 'node --test tests/unit/', 'npm test',
                 'npm run test', 'pnpm test', 'yarn test', 'npx vitest run', 'jest --ci', 'cargo test',
                 'go test ./...', 'make test', 'make check', 'ctest --output-on-failure', 'phpunit', 'rspec', 'tox -e py3',
                 'cd sub && pytest']
NOT_TESTS = ['ls -la', 'date', 'echo "a\tb\nc"', "echo 'x' && git status", 'cat pytestfile', 'make build',
             'echo attest', 'jester', 'toxic', 'git log --oneline']


def last_text(s):
    """What the hook must put into clankshire.last (Spec 03 section 3)."""
    return re.sub(r'[\s\x00-\x1f\x7f]+', ' ', s)[:300]


def sha(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def project_tmp(test, prefix):
    """Temporary folder inside the project, removed after the test."""
    os.makedirs(TEST_TMP, exist_ok=True)
    d = tempfile.mkdtemp(prefix=prefix, dir=TEST_TMP)
    test.addCleanup(shutil.rmtree, d, True)
    return d


def alive(pid):
    """True while the process runs (a zombie counts as ended)."""
    try:
        with open('/proc/%d/stat' % pid) as f:
            return f.read().rsplit(')', 1)[1].split()[0] != 'Z'
    except OSError:
        return False


class HookBase(unittest.TestCase):
    def setUp(self):
        self.tmp = project_tmp(self, 'hooktest-')
        self.bin = os.path.join(self.tmp, 'bin')
        os.makedirs(self.bin)
        self.log = os.path.join(self.tmp, 'hc.log')
        self.fake_hc()
        self.state = os.path.join(self.tmp, 'state')
        self.run_dir = os.path.join(self.tmp, 'run')

    def fake_hc(self, delay=0):
        """hc that appends one line per call: its arguments separated by \\x1f."""
        path = os.path.join(self.bin, 'hc')
        with open(path, 'w') as f:
            f.write('#!/bin/sh\n%sprintf \'%%s\\037\' "$@" >> "%s"\nprintf \'\\n\' >> "%s"\n'
                    % ('sleep %s\n' % delay if delay else '', self.log, self.log))
        os.chmod(path, 0o755)

    def env(self, **kw):
        e = {'PATH': self.bin + ':' + os.environ['PATH'], 'HOME': self.tmp, 'HC_TERMINAL_ID': 't7',
             'HC_SESSION': 'clankshire-test', 'CLANKSHIRE_STATE_DIR': self.state, 'XDG_RUNTIME_DIR': self.run_dir}
        e.update(kw)
        return {k: v for k, v in e.items() if v is not None}

    def call(self, data, env=None):
        if isinstance(data, dict):
            data = json.dumps(data)
        if isinstance(data, str):
            data = data.encode('utf-8')
        return subprocess.run(['sh', HOOK], input=data, capture_output=True, env=env or self.env(), timeout=10)

    def quiet(self, data, env=None):
        p = self.call(data, env)
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b'', b''))
        return p

    def inp(self, name, **over):
        with open(os.path.join(INPUTS, name + '.json'), encoding='utf-8') as f:
            d = json.load(f)
        d.update(over)
        return d

    def tool(self, name, session='s1', **tool_input):
        return {'hook_event_name': 'PreToolUse', 'tool_name': name, 'tool_input': tool_input, 'session_id': session}

    def calls(self, n=None, wait=0.4):
        """hc calls so far, each as its argument list. Waits up to `wait` s for n calls (background writes)."""
        end = time.time() + wait
        while time.time() < end and (n is None or len(self.read_log()) < n):
            time.sleep(0.02)
        time.sleep(0.05)
        return self.read_log()

    def read_log(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, encoding='utf-8') as f:
            return [l.rstrip(US).split(US) for l in f.read().splitlines()]

    def events(self):
        path = os.path.join(self.state, 'events.jsonl')
        if not os.path.exists(path):
            return []
        with open(path, encoding='utf-8') as f:
            return [json.loads(l) for l in f]

    def label(self, act, tool):
        return ['label', 't7', 'clankshire.act=' + act, 'clankshire.tool=' + tool]

    def system_path(self, without=()):
        """PATH with only the programs the hook may use, minus `without`, plus the fake hc unless excluded."""
        d = os.path.join(self.tmp, 'sysbin')
        os.makedirs(d, exist_ok=True)
        for n in ['sh', 'jq', 'mkdir', 'rm', 'cat', 'date', 'tr', 'sleep']:
            src = shutil.which(n)
            if src and n not in without:
                os.symlink(src, os.path.join(d, n))
        if 'hc' not in without:
            os.symlink(os.path.join(self.bin, 'hc'), os.path.join(d, 'hc'))
        return d


class TestClasses(HookBase):
    def check(self, data, act, tool):
        self.quiet(data)
        self.assertEqual(self.calls(1), [self.label(act, tool)])
        self.reset()

    def reset(self):
        for p in (self.log, self.state, self.run_dir):
            if os.path.isdir(p):
                shutil.rmtree(p)
            elif os.path.exists(p):
                os.remove(p)

    def test_table(self):
        table = {'code': ['Edit', 'Write', 'MultiEdit', 'NotebookEdit'], 'read': ['Read', 'Grep', 'Glob', 'LS'],
                 'research': ['WebSearch', 'WebFetch'],
                 'plan': ['TodoWrite', 'EnterPlanMode', 'ExitPlanMode', 'AskUserQuestion'],
                 'delegate': ['Agent', 'Task', 'SendMessage', 'Workflow'],
                 'shell': ['mcp__claude_ai_Claude_Docs__read', 'mcp__x__y', 'SomethingNew', 'Monitor']}
        for act, tools in table.items():
            for tool in tools:
                with self.subTest(tool=tool):
                    self.check(self.tool(tool), act, tool)

    def test_bash_test_patterns(self):
        for cmd in TEST_PATTERNS:
            with self.subTest(cmd=cmd):
                self.check(self.tool('Bash', command=cmd, description='x'), 'test', 'Bash')

    def test_bash_other(self):
        for cmd in NOT_TESTS:
            with self.subTest(cmd=cmd):
                self.check(self.tool('Bash', command=cmd), 'shell', 'Bash')

    def test_real_inputs(self):
        for name, act, tool in [('PreToolUse-Edit', 'code', 'Edit'), ('PreToolUse-Write', 'code', 'Write'),
                                ('PreToolUse-Read', 'read', 'Read'), ('PreToolUse-Bash', 'shell', 'Bash'),
                                ('PreToolUse-AskUserQuestion', 'plan', 'AskUserQuestion'),
                                ('PreToolUse-ExitPlanMode', 'plan', 'ExitPlanMode'),
                                ('PreToolUse-Agent', 'delegate', 'Agent'), ('UserPromptSubmit', 'plan', '')]:
            with self.subTest(input=name):
                self.check(self.inp(name), act, tool)

    def test_real_bash_input_with_test_command(self):
        d = self.inp('PreToolUse-Bash')
        d['tool_input']['command'] = 'python3 -m unittest discover -s tests/tools -p "test_hooks*"'
        self.check(d, 'test', 'Bash')

    def test_subagent_tool_is_delegate(self):
        """Class delegate, but clankshire.tool is the name of the tool (Spec 03 section 3)."""
        d = self.inp('PreToolUse-Bash-in-subagent')
        self.assertTrue(d.get('agent_id'))
        self.check(d, 'delegate', 'Bash')
        d['tool_name'], d['tool_input'] = 'Edit', {'file_path': '/x'}
        self.check(d, 'delegate', 'Edit')

    def test_toolsearch_changes_nothing(self):
        self.quiet(self.inp('PreToolUse-ToolSearch'))
        self.assertEqual(self.calls(wait=0.3), [])
        self.assertEqual(self.events(), [])
        # Between two calls of one class it does not count as a change either.
        self.quiet(self.tool('Read'))
        self.quiet(self.tool('ToolSearch'))
        self.quiet(self.tool('Grep'))
        self.assertEqual(self.calls(1), [self.label('read', 'Read')])

    def test_toolsearch_in_subagent_changes_nothing(self):
        d = self.inp('PreToolUse-ToolSearch', agent_id='a4c623fb0630999e0', agent_type='general-purpose')
        self.quiet(self.tool('Edit'))
        self.quiet(d)
        self.assertEqual(self.calls(1, wait=0.3), [self.label('code', 'Edit')])
        self.assertEqual([e['act'] for e in self.events()], ['code'])

    def test_other_events_ignored(self):
        for n in ['Notification-idle_prompt', 'Notification-permission_prompt', 'PostToolUse-Bash',
                  'PostToolUse-Agent', 'SessionStart', 'SubagentStop', 'PermissionRequest-Bash']:
            self.quiet(self.inp(n))
        self.assertEqual(self.calls(wait=0.3), [])
        self.assertEqual(self.events(), [])


class TestWrites(HookBase):
    def test_same_class_once_change_twice(self):
        self.quiet(self.inp('PreToolUse-Edit'))
        self.quiet(self.inp('PreToolUse-Write'))
        self.assertEqual(self.calls(2, wait=0.4), [self.label('code', 'Edit')])
        self.quiet(self.inp('PreToolUse-Read'))
        self.assertEqual(self.calls(2), [self.label('code', 'Edit'), self.label('read', 'Read')])

    def test_cache_per_core_terminal_and_session(self):
        self.quiet(self.tool('Edit', session='a'))
        self.quiet(self.tool('Edit', session='b'))
        self.quiet(self.tool('Edit', session='b'), env=self.env(HC_SESSION='clankshire-other'))
        self.quiet(self.tool('Edit', session='b'), env=self.env(HC_TERMINAL_ID='t8'))
        self.assertEqual(len(self.calls(4)), 4)
        with open(os.path.join(self.run_dir, 'clankshire', 'clankshire-test', 't7.a.act')) as f:
            self.assertEqual(f.read(), 'code/Edit\n')
        self.assertTrue(os.path.exists(os.path.join(self.run_dir, 'clankshire', 'clankshire-other', 't7.b.act')))
        self.assertTrue(os.path.exists(os.path.join(self.run_dir, 'clankshire', 'clankshire-test', 't8.b.act')))

    def test_prompt_then_tools(self):
        self.quiet(self.inp('UserPromptSubmit'))
        self.quiet(self.inp('PreToolUse-Bash'))
        self.quiet(self.inp('PreToolUse-Bash'))
        self.assertEqual(self.calls(2), [self.label('plan', ''), self.label('shell', 'Bash')])

    def test_stop(self):
        d = self.inp('Stop')
        self.quiet(self.tool('Edit', session=d['session_id']))
        self.quiet(d)
        self.assertEqual(self.calls(2)[1], ['label', 't7', 'clankshire.act=rest', 'clankshire.tool=',
                                            'clankshire.last=' + last_text(d['last_assistant_message'])])

    def test_stop_always_writes_last(self):
        self.quiet({'hook_event_name': 'Stop', 'session_id': 's1', 'last_assistant_message': 'eins'})
        self.quiet({'hook_event_name': 'Stop', 'session_id': 's1', 'last_assistant_message': 'zwei'})
        log = self.calls(2)
        self.assertEqual([c[-1] for c in log], ['clankshire.last=eins', 'clankshire.last=zwei'])

    def test_stop_with_background_task_is_delegate(self):
        d = self.inp('Stop-with-background-task')
        self.assertTrue(d['background_tasks'])
        self.quiet(d)
        self.assertEqual(self.calls(1), [['label', 't7', 'clankshire.act=delegate', 'clankshire.tool=',
                                          'clankshire.last=' + last_text(d['last_assistant_message'])]])

    def test_stop_last_is_plain_text(self):
        text = ('\n\n  Zeile eins\n\n\tZeile "zwei" $HOME `id` $(id) ; a=b \\n \'q\' ü Ä ß \U0001F600'
                ' \x1f\x00\x07 Ende ' + 'x' * 400)
        self.quiet({'hook_event_name': 'Stop', 'session_id': 's1', 'last_assistant_message': text})
        log = self.calls(1)
        self.assertEqual(log, [['label', 't7', 'clankshire.act=rest', 'clankshire.tool=', 'clankshire.last=' + last_text(text)]])
        self.assertEqual(len(log[0][-1]) - len('clankshire.last='), 300)
        self.assertIn('$HOME `id` $(id) ; a=b', log[0][-1])

    def test_stop_without_message(self):
        self.quiet({'hook_event_name': 'Stop', 'session_id': 's1'})
        self.assertEqual(self.calls(1), [['label', 't7', 'clankshire.act=rest', 'clankshire.tool=', 'clankshire.last=']])

    def test_session_end_removes_labels(self):
        sid = self.inp('SessionEnd')['session_id']
        self.quiet(self.tool('Edit', session=sid))
        cache = os.path.join(self.run_dir, 'clankshire', 'clankshire-test', 't7.%s.act' % sid)
        self.assertTrue(os.path.exists(cache))
        self.quiet(self.inp('SessionEnd'))
        log = self.calls(2)
        self.assertEqual(log[1], ['label', 't7', 'clankshire.act=', 'clankshire.tool=', 'clankshire.last='])
        with open(cache) as f:
            self.assertEqual(f.readline(), 'end/\n')  # wanted state: no labels
        self.quiet(self.tool('Edit', session=sid))  # after the end: written again
        self.assertEqual(len(self.calls(3)), 3)

    def test_events_file(self):
        before = time.time() * 1000
        self.quiet(self.inp('UserPromptSubmit'))
        self.quiet(self.inp('PreToolUse-Edit'))
        self.quiet(self.inp('PreToolUse-Write'))
        self.quiet(self.inp('PreToolUse-Bash-in-subagent'))
        self.quiet(self.inp('Stop'))
        self.quiet(self.inp('SessionEnd'))
        ev = self.events()
        self.assertEqual([(e['event'], e['act'], e['tool']) for e in ev],
                         [('prompt', 'plan', ''), ('tool', 'code', 'Edit'), ('tool', 'code', 'Write'),
                          ('tool', 'delegate', 'Bash'), ('stop', 'rest', ''), ('end', '', '')])
        for e in ev:
            self.assertEqual(sorted(e), ['act', 'event', 'hcs', 'terminal', 'tool', 'ts'])
            self.assertEqual(e['terminal'], 't7')
            self.assertEqual(e['hcs'], 'clankshire-test')        # E3: the core session (statistics, terminal ids repeat)
            self.assertIsInstance(e['ts'], int)
            self.assertTrue(before - 1000 <= e['ts'] <= time.time() * 1000 + 1000, e['ts'])

    def test_odd_ids_stay_contained(self):
        e = self.env(HC_TERMINAL_ID='t"7/../x', HC_SESSION='../../evil')
        self.quiet({'hook_event_name': 'PreToolUse', 'tool_name': 'mcp__a"b\\c/d', 'tool_input': {},
                    'session_id': '../../../s"1'}, env=e)
        ev = self.events()
        self.assertEqual(len(ev), 1)  # still valid JSON
        self.assertEqual(ev[0]['act'], 'shell')
        self.assertEqual(ev[0]['hcs'], '.._.._evil')  # E3: the core session as a plain id
        files = []
        for base, _, names in os.walk(self.tmp):
            files += [os.path.join(base, n) for n in names]
        caches = [f for f in files if f.endswith('.act')]
        self.assertEqual(len(caches), 1)
        self.assertTrue(caches[0].startswith(os.path.join(self.run_dir, 'clankshire') + os.sep))
        self.assertEqual(self.calls(1)[0][1], 't"7/../x')  # hc gets the real terminal id

    def test_does_not_wait_for_hc(self):
        self.fake_hc(delay=2)
        t = time.time()
        self.quiet(self.inp('PreToolUse-Edit'))
        self.quiet(self.inp('Stop'))
        self.assertLess(time.time() - t, 1.0)


class TestRobust(HookBase):
    def test_no_terminal(self):
        self.quiet(self.inp('PreToolUse-Edit'), env=self.env(HC_TERMINAL_ID=None))
        self.quiet(self.inp('Stop'), env=self.env(HC_TERMINAL_ID=''))
        self.assertEqual(self.calls(wait=0.3), [])
        self.assertFalse(os.path.exists(self.state))
        self.assertFalse(os.path.exists(self.run_dir))

    def test_broken_input(self):
        bad = [b'', b'not json', b'{"tool_name":', b'[1,2]', b'"text"', b'null', b'\x00\xff\xfe',
               b'{"hook_event_name":"PreToolUse","tool_name":{"a":1},"tool_input":"x"}',
               b'{"hook_event_name":"Stop","last_assistant_message":{"a":[1]},"background_tasks":"x"}',
               b'{"hook_event_name":42}', b'{}{}', b'{"hook_event_name":"PreToolUse"} trailing']
        for data in bad:
            with self.subTest(data=data):
                self.quiet(data)

    def test_missing_hc(self):
        e = self.env(PATH=self.system_path(without=('hc',)))
        self.quiet(self.inp('PreToolUse-Edit'), env=e)
        self.quiet(self.inp('SessionEnd'), env=e)
        self.assertEqual(self.calls(wait=0.3), [])
        self.assertEqual([e['act'] for e in self.events()], ['code', ''])

    def test_missing_jq(self):
        self.quiet(self.inp('PreToolUse-Edit'), env=self.env(PATH=self.system_path(without=('jq',))))
        self.assertEqual(self.calls(wait=0.3), [])
        self.assertFalse(os.path.exists(self.state))
        self.assertFalse(os.path.exists(self.run_dir))

    def test_only_allowed_programs(self):
        """With nothing but sh, jq, mkdir, rm and hc in PATH the hook still does its whole job."""
        d = os.path.join(self.tmp, 'minbin')
        os.makedirs(d)
        for n in ['sh', 'jq', 'mkdir', 'rm']:
            os.symlink(shutil.which(n), os.path.join(d, n))
        os.symlink(os.path.join(self.bin, 'hc'), os.path.join(d, 'hc'))
        e = self.env(PATH=d)
        self.quiet(self.inp('PreToolUse-Read'), env=e)
        self.quiet(self.inp('Stop'), env=e)
        self.quiet(self.inp('SessionEnd'), env=e)
        self.assertEqual(len(self.calls(3)), 3)
        self.assertEqual(len(self.events()), 3)

    def test_unwritable_places(self):
        e = self.env(CLANKSHIRE_STATE_DIR='/proc/nope/x', XDG_RUNTIME_DIR='/proc/nope/y')
        self.quiet(self.inp('PreToolUse-Edit'), env=e)
        self.assertEqual(len(self.calls(1)), 1)

    def test_speed(self):
        names = ['UserPromptSubmit', 'PreToolUse-Read', 'PreToolUse-Read', 'PreToolUse-Edit', 'PreToolUse-Bash',
                 'PreToolUse-Bash', 'PreToolUse-Write', 'PreToolUse-ToolSearch', 'PreToolUse-Bash-in-subagent', 'Stop']
        inputs = []
        for n in names:
            with open(os.path.join(INPUTS, n + '.json'), 'rb') as f:
                inputs.append(f.read())
        env = self.env()
        total = 0.0
        for i in range(100):
            t = time.perf_counter()
            subprocess.run(['sh', HOOK], input=inputs[i % len(inputs)], capture_output=True, env=env)
            total += time.perf_counter() - t
        mean_ms = total * 10
        print('\n  clankshire-hook.sh: mean %.1f ms over 100 calls' % mean_ms, end=' ')
        self.assertLess(mean_ms, 30, 'mean %.1f ms' % mean_ms)


class TestRobustMore(HookBase):
    def test_temp_dirs_inside_project(self):
        root = os.path.realpath(ROOT) + os.sep
        for p in (self.tmp, self.env()['CLANKSHIRE_STATE_DIR'], self.env()['XDG_RUNTIME_DIR'], self.env()['HOME']):
            self.assertTrue(os.path.realpath(p).startswith(root), p)

    def test_long_reply_exact(self):
        """clankshire.last only looks at a growing prefix of the reply; the result equals that of the whole reply."""
        cases = ['wort ' * 40000, ' ' * 5000 + 'a b ' * 400, '\n' * 100000 + 'x', 'ab' * 100000,
                 'ä \U0001F600 ' + '\t\n x' * 50000, ' \x00 ' * 3000 + 'Ende ' * 100, 'kurz']
        for text in cases:
            with self.subTest(length=len(text), start=text[:8]):
                if os.path.exists(self.log):
                    os.remove(self.log)
                self.quiet({'hook_event_name': 'Stop', 'session_id': 's1', 'last_assistant_message': text})
                self.assertEqual(self.calls(1)[0][-1], 'clankshire.last=' + last_text(text))

    def test_long_reply_fast(self):
        """Runtime does not grow with the length of the reply (Spec 03 section 5: under 30 ms)."""
        report = ('## Ergebnis\n\n- Punkt mit `code` und Leerraum   am Ende  \n```\n  eingerückt\n```\n' * 4000)
        for text in ('wort ' * 40000, report):
            data = json.dumps({'hook_event_name': 'Stop', 'session_id': 's1', 'last_assistant_message': text}).encode()
            env = self.env()
            total = 0.0
            for _ in range(10):
                t = time.perf_counter()
                p = subprocess.run(['sh', HOOK], input=data, capture_output=True, env=env, timeout=10)
                total += time.perf_counter() - t
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b'', b''))
            self.assertLess(total * 100, 30, 'mean %.1f ms for %d characters' % (total * 100, len(text)))

    def test_closed_stdin(self):
        t = time.time()
        p = subprocess.run(['sh', '-c', 'exec sh "$0" 0<&-', HOOK], capture_output=True, env=self.env(), timeout=10)
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b'', b''))
        self.assertLess(time.time() - t, 2)

    def test_fifo_or_link_at_cache(self):
        d = os.path.join(self.run_dir, 'clankshire', 'clankshire-test')
        os.makedirs(d)
        cache = os.path.join(d, 't7.s1.act')
        os.mkfifo(cache)
        t = time.time()
        self.quiet(self.tool('Edit'))
        self.assertLess(time.time() - t, 2)
        self.assertEqual(self.calls(1), [self.label('code', 'Edit')])
        self.assertTrue(os.path.isfile(cache) and not os.path.islink(cache))
        os.remove(cache)
        canary = os.path.join(self.tmp, 'canary')
        with open(canary, 'w') as f:
            f.write('wichtige Daten\n')
        os.symlink(canary, cache)
        self.quiet(self.tool('Read'))
        with open(canary) as f:
            self.assertEqual(f.read(), 'wichtige Daten\n')
        self.assertTrue(os.path.isfile(cache) and not os.path.islink(cache))
        self.assertEqual(len(self.calls(2)), 2)

    def test_linked_cache_dir_not_used(self):
        """A cache folder that is a link (planted in a shared /tmp, say) is not used; every call writes then."""
        other = os.path.join(self.tmp, 'other')
        os.makedirs(other)
        os.makedirs(self.run_dir)
        os.symlink(other, os.path.join(self.run_dir, 'clankshire'))
        self.quiet(self.tool('Edit'))
        self.quiet(self.tool('Write'))
        self.assertEqual(os.listdir(other), [])
        self.assertEqual(len(self.calls(2)), 2)

    def test_fifo_events_file(self):
        os.makedirs(self.state)
        os.mkfifo(os.path.join(self.state, 'events.jsonl'))
        t = time.time()
        self.quiet(self.tool('Edit'))
        self.assertLess(time.time() - t, 2)


class TestOrder(HookBase):
    """hc runs in the background, so calls can land out of order; the label must end at the newest state."""

    def state_hc(self, slow_on=None, delay=1):
        """hc that keeps clankshire.act like a core does (file replaced atomically); slow when an argument matches."""
        self.labels = os.path.join(self.tmp, 'labels')
        path = os.path.join(self.bin, 'hc')
        with open(path, 'w') as f:
            f.write('#!/bin/sh\n')
            if slow_on:
                f.write('case " $* " in *" %s "*) sleep %s ;; esac\n' % (slow_on, delay))
            f.write('for a in "$@"; do case $a in clankshire.act=*) printf "%%s\\n" "${a#clankshire.act=}" > "%s.$$";'
                    ' mv -f "%s.$$" "%s" ;; esac; done\n' % (self.labels, self.labels, self.labels))
        os.chmod(path, 0o755)

    def act(self):
        with open(self.labels) as f:
            return f.read().strip()

    def wanted(self, session):
        with open(os.path.join(self.run_dir, 'clankshire', 'clankshire-test', 't7.%s.act' % session)) as f:
            return f.readline().strip().split('/')[0]

    def test_slow_write_overtaken(self):
        self.state_hc(slow_on='clankshire.act=code')
        self.quiet(self.tool('Edit'))
        self.quiet(self.tool('Read'))
        time.sleep(1.6)
        self.assertEqual(self.act(), 'read')
        self.assertEqual(self.wanted('s1'), 'read')

    def test_late_stop_after_session_end(self):
        self.state_hc(slow_on='clankshire.act=rest')
        self.quiet(self.inp('Stop', session_id='s1'))
        self.quiet(self.inp('SessionEnd', session_id='s1'))
        time.sleep(1.6)
        self.assertEqual(self.act(), '')

    def test_parallel_calls_converge(self):
        self.state_hc()
        tools = ['Edit', 'Read', 'WebFetch', 'Bash']
        bad = []
        for i in range(15):
            sid = 'p%d' % i
            procs = [subprocess.Popen(['sh', HOOK], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, env=self.env()) for _ in tools]
            for p, t in zip(procs, tools):
                p.stdin.write(json.dumps(self.tool(t, session=sid)).encode())
            for p in procs:
                p.stdin.close()
            for p in procs:
                p.wait(10)
            time.sleep(0.3)
            if self.act() != self.wanted(sid):
                bad.append((i, self.act(), self.wanted(sid)))
        self.assertEqual(bad, [])

    def test_hanging_hc_is_ended(self):
        pids = os.path.join(self.tmp, 'pids')
        path = os.path.join(self.bin, 'hc')
        with open(path, 'w') as f:
            f.write('#!/bin/sh\necho $$ >> "%s"\nexec sleep 30\n' % pids)
        os.chmod(path, 0o755)
        env = self.env(CLANKSHIRE_HC_TIMEOUT='0.5')
        t = time.time()
        for i in range(10):
            self.quiet(self.tool(['Edit', 'Read'][i % 2]), env=env)
        self.assertLess(time.time() - t, 2)
        time.sleep(0.3)
        with open(pids) as f:
            started = [int(l) for l in f]
        self.addCleanup(lambda: [os.kill(p, signal.SIGKILL) for p in started if alive(p)])
        self.assertEqual(len(started), 10)
        end = time.time() + 3
        while time.time() < end and any(alive(p) for p in started):
            time.sleep(0.1)
        self.assertEqual([p for p in started if alive(p)], [])


class TestHistory(HookBase):
    """History for the dialog view (Spec 03 section 5, package B3): every input and every whole reply as one JSON line
    of $CLANKSHIRE_STATE_DIR/history/<HC_SESSION>/<terminal>.jsonl, at most 200 entries or 1 MB (the oldest go)."""

    def hfile(self, term='t7', session='clankshire-test'):
        return os.path.join(self.state, 'history', session, term + '.jsonl')

    def entries(self, term='t7', session='clankshire-test'):
        path = self.hfile(term, session)
        if not os.path.exists(path):
            return []
        with open(path, encoding='utf-8') as f:
            return [json.loads(l) for l in f.read().splitlines()]

    def prompt(self, text, session='s1'):
        return {'hook_event_name': 'UserPromptSubmit', 'session_id': session, 'prompt': text}

    def stop(self, text, session='s1'):
        return {'hook_event_name': 'Stop', 'session_id': session, 'last_assistant_message': text}

    def test_input_and_whole_reply(self):
        """The input and the whole reply exactly as given: quotes, line breaks, umlauts, emoji, tabs, control
        characters, Markdown; in order, with session, role and time."""
        ask = 'Sag "Hallo"\nund prüfe \\ die Zeile\t2 \U0001F3F0'
        reply = '## Ergebnis\n\n```sh\n  echo "x"\n```\n' + 'Satz mit Leerraum   und \x01 Steuerzeichen. ' * 200
        t0 = time.time() * 1000
        self.quiet(self.prompt(ask))
        self.quiet(self.tool('Read'))
        self.quiet(self.stop(reply))
        e = self.entries()
        self.assertEqual([(x['role'], x['text'], x['session']) for x in e], [('user', ask, 's1'), ('agent', reply, 's1')])
        for x in e:
            self.assertGreaterEqual(x['ts'], t0 - 1000)
        self.assertEqual([sorted(x.keys()) for x in e], [['role', 'session', 'text', 'ts']] * 2)
        # the label still gets only the first 300 code points as plain text
        self.assertEqual(self.calls()[-1][-1], 'clankshire.last=' + last_text(reply))

    def test_only_inputs_and_replies(self):
        """Tool calls, the end of a session, empty or missing texts and texts that are not strings add nothing."""
        self.quiet(self.tool('Edit'))
        self.quiet(self.inp('SessionEnd'))
        self.quiet(self.prompt(''))
        self.quiet(self.stop(''))
        self.quiet({'hook_event_name': 'Stop', 'session_id': 's1'})
        self.quiet({'hook_event_name': 'Stop', 'session_id': 's1', 'last_assistant_message': {'a': 1}})
        self.quiet({'hook_event_name': 'UserPromptSubmit', 'session_id': 's1', 'prompt': ['x']})
        self.assertEqual(self.entries(), [])

    def test_real_inputs(self):
        self.quiet(self.inp('UserPromptSubmit'))
        self.quiet(self.inp('Stop'))
        with open(os.path.join(INPUTS, 'UserPromptSubmit.json'), encoding='utf-8') as f:
            ask = json.load(f)
        with open(os.path.join(INPUTS, 'Stop.json'), encoding='utf-8') as f:
            stop = json.load(f)
        self.assertEqual([(x['role'], x['text'], x['session']) for x in self.entries()],
                         [('user', ask['prompt'], ask['session_id']), ('agent', stop['last_assistant_message'], stop['session_id'])])

    def test_per_core_and_terminal(self):
        self.quiet(self.prompt('eins'))
        self.quiet(self.prompt('zwei'), env=self.env(HC_TERMINAL_ID='t8'))
        self.quiet(self.prompt('drei'), env=self.env(HC_SESSION='clankshire-other'))
        self.quiet(self.prompt('vier'), env=self.env(HC_SESSION=None))
        self.assertEqual([x['text'] for x in self.entries()], ['eins'])
        self.assertEqual([x['text'] for x in self.entries('t8')], ['zwei'])
        self.assertEqual([x['text'] for x in self.entries(session='clankshire-other')], ['drei'])
        self.assertEqual([x['text'] for x in self.entries(session='default')], ['vier'])

    def test_limit_200_entries(self):
        """Past 200 entries the oldest go; the file never holds more than 200, the newest is always there."""
        most = 0
        for i in range(230):
            self.quiet(self.prompt('frage %d' % i) if i % 2 else self.stop('antwort %d' % i))
            n = len(self.entries())
            most = max(most, n)
        e = self.entries()
        self.assertLessEqual(most, 200)
        self.assertEqual(e[-1]['text'], 'frage 229')
        self.assertEqual([x['text'] for x in e], [('frage %d' if i % 2 else 'antwort %d') % i for i in range(230 - len(e), 230)])
        with open(self.hfile() + '.n') as f:
            n, b = map(int, f.read().split())
        self.assertEqual((n, b), (len(e), os.path.getsize(self.hfile())))

    def test_limit_one_megabyte(self):
        """Past 1 MB the oldest entries go; the newest reply always stays, one above 1 MB cut to the limit."""
        sizes = []
        for i in range(12):
            self.quiet(self.stop(('%02d ' % i) + 'ä' * 60000 + ' Ende'))          # about 120 KB each
            sizes.append(os.path.getsize(self.hfile()))
        self.assertLessEqual(max(sizes), 1048576)
        e = self.entries()
        self.assertTrue(e[-1]['text'].startswith('11 ') and e[-1]['text'].endswith(' Ende'))
        self.assertEqual([x['text'][:2] for x in e], ['%02d' % i for i in range(12 - len(e), 12)])
        # a single reply above the limit stays alone, cut at its end ("…") so that the file keeps the limit
        for huge in ('x' * 1200000, '\u0001' * 1000000):
            self.quiet(self.stop(huge))
            self.assertLessEqual(os.path.getsize(self.hfile()), 1048576)
            e = self.entries()
            self.assertEqual(len(e), 1, 'the newest reply alone')
            self.assertTrue(e[0]['text'].endswith('…') and huge.startswith(e[0]['text'][:-1]), e[0]['text'][-20:])
            self.assertGreater(len(e[0]['text']), 100000)
            with open(self.hfile() + '.n') as f:
                self.assertEqual(list(map(int, f.read().split())), [1, os.path.getsize(self.hfile())])

    def test_side_file_lost(self):
        """Without the side file the hook counts the file again (an older file, a copy without it)."""
        for i in range(5):
            self.quiet(self.prompt('p%d' % i))
        os.remove(self.hfile() + '.n')
        self.quiet(self.prompt('p5'))
        with open(self.hfile() + '.n') as f:
            self.assertEqual(list(map(int, f.read().split())), [6, os.path.getsize(self.hfile())])
        with open(self.hfile() + '.n', 'w') as f:
            f.write('kaputt\n')
        self.quiet(self.prompt('p6'))
        with open(self.hfile() + '.n') as f:
            self.assertEqual(list(map(int, f.read().split())), [7, os.path.getsize(self.hfile())])

    def test_odd_names_no_history(self):
        """Names outside [A-Za-z0-9_.:-] get no history (and nothing outside the state folder); the labels still come."""
        for env in (self.env(HC_SESSION='../../x'), self.env(HC_TERMINAL_ID='t7/../../y'), self.env(HC_TERMINAL_ID='..')):
            self.quiet(self.prompt('frage'), env=env)
        self.assertFalse(os.path.exists(os.path.join(self.state, 'history', '..', '..', 'x')))
        hist = os.path.join(self.state, 'history')
        found = [os.path.join(r, f) for r, _, fs in os.walk(hist) for f in fs] if os.path.exists(hist) else []
        self.assertEqual(found, [])
        self.assertEqual(len(self.calls(3)), 3)

    def test_link_or_fifo_not_written(self):
        """A link or a FIFO at the history file or its side file is never written through, and nothing hangs."""
        d = os.path.dirname(self.hfile())
        os.makedirs(d)
        canary = os.path.join(self.tmp, 'canary')
        with open(canary, 'w') as f:
            f.write('wichtige Daten\n')
        os.symlink(canary, self.hfile())
        self.quiet(self.prompt('frage'))
        os.remove(self.hfile())
        os.symlink(canary, self.hfile() + '.n')
        self.quiet(self.prompt('frage'))
        os.remove(self.hfile() + '.n')
        os.mkfifo(self.hfile())
        t = time.time()
        self.quiet(self.stop('antwort'))
        self.assertLess(time.time() - t, 2)
        with open(canary) as f:
            self.assertEqual(f.read(), 'wichtige Daten\n')
        self.assertTrue(stat.S_ISFIFO(os.stat(self.hfile()).st_mode))
        self.assertEqual(len(self.calls(2)), 2)              # plan (the second input is no change), rest

    def test_unwritable_state(self):
        e = self.env(CLANKSHIRE_STATE_DIR='/proc/nope/x')
        self.quiet(self.prompt('frage'), env=e)
        self.quiet(self.stop('antwort'), env=e)
        self.assertEqual(len(self.calls(2)), 2)

    def test_speed_with_history(self):
        """Runtime stays under 30 ms on average with the history: long replies, inputs and tool calls mixed, also
        while the file is cut at its limits."""
        report = ('## Ergebnis\n\n- Punkt mit `code` und Leerraum   am Ende  \n```\n  eingerückt\n```\n' * 4000)
        inputs = [json.dumps(self.prompt('Bitte prüfe das: ' + 'x' * 2000)).encode(),
                  json.dumps(self.tool('Read')).encode(), json.dumps(self.tool('Edit')).encode(),
                  json.dumps(self.stop(report)).encode()]
        env = self.env()
        total = 0.0
        for i in range(60):
            t = time.perf_counter()
            p = subprocess.run(['sh', HOOK], input=inputs[i % len(inputs)], capture_output=True, env=env, timeout=10)
            total += time.perf_counter() - t
            self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b'', b''))
        mean_ms = total / 60 * 1000
        print('\n  clankshire-hook.sh with history: mean %.1f ms over 60 calls' % mean_ms, end=' ')
        self.assertLess(mean_ms, 30, 'mean %.1f ms' % mean_ms)
        self.assertLessEqual(os.path.getsize(self.hfile()), 1048576)


class TestInstall(unittest.TestCase):
    def setUp(self):
        self.tmp = project_tmp(self, 'hookinst-')
        self.file = os.path.join(self.tmp, 'settings.json')

    def clankshire(self, *a, file=None):
        return subprocess.run([CLANKSHIRE, 'hooks', *a, '--file', file or self.file], capture_output=True, text=True,
                              timeout=30)

    def read(self, path=None):
        with open(path or self.file, encoding='utf-8', newline='') as f:
            return f.read()

    def write(self, obj, path=None):
        with open(path or self.file, 'w', encoding='utf-8', newline='') as f:
            f.write(obj if isinstance(obj, str) else json.dumps(obj, indent=2) + '\n')

    def backups(self):
        return sorted(n for n in os.listdir(self.tmp) if '.clankshire-backup-' in n)

    def drop_backups(self):
        for n in self.backups():
            os.remove(os.path.join(self.tmp, n))

    def test_targets(self):
        ns = argparse.Namespace
        self.assertEqual(cmd_hooks.target(ns(file=None, real=False)), os.path.join(ROOT, 'hooks', 'settings.clankshire.json'))
        self.assertEqual(cmd_hooks.target(ns(file=None, real=True)), USER_SETTINGS)
        self.assertEqual(cmd_hooks.target(ns(file='x.json', real=False)), os.path.abspath('x.json'))
        self.assertTrue(os.path.isabs(cmd_hooks.HOOK))
        self.assertEqual(cmd_hooks.HOOK, os.path.realpath(HOOK))
        self.assertTrue(os.access(cmd_hooks.HOOK, os.X_OK))

    def test_new_file_roundtrip(self):
        self.assertEqual(self.clankshire('status').returncode, 1)
        p = self.clankshire('install')
        self.assertEqual(p.returncode, 0, p.stderr)
        d = json.loads(self.read())
        self.assertEqual(list(d), ['hooks'])
        self.assertEqual(sorted(d['hooks']), ['PreToolUse', 'SessionEnd', 'Stop', 'UserPromptSubmit'])
        for ev, groups in d['hooks'].items():
            self.assertEqual(len(groups), 1)
            self.assertEqual(groups[0]['hooks'], [{'type': 'command', 'command': INSTALLED}])
        self.assertEqual(d['hooks']['PreToolUse'][0]['matcher'], '*')
        self.assertEqual(self.backups(), [])  # nothing to back up for a new file
        st = self.clankshire('status')
        self.assertEqual(st.returncode, 0)
        self.assertIn('eingetragen (PreToolUse, Stop, UserPromptSubmit, SessionEnd)', st.stdout)
        self.assertEqual(self.clankshire('uninstall').returncode, 0)
        self.assertFalse(os.path.exists(self.file))

    def test_idempotent_foreign_kept_and_restored(self):
        foreign = {'model': 'x', 'hooks': {
            'Stop': [{'hooks': [{'type': 'command', 'command': '/other/herdr-agent-state.sh stop'}]}],
            'PreToolUse': [{'matcher': 'Bash', 'hooks': [{'type': 'command', 'command': '/other/guard.sh'}]}],
            'Notification': [{'hooks': [{'type': 'command', 'command': '/other/n.sh'}]}]}}
        self.write(foreign)
        orig = self.read()
        self.assertEqual(self.clankshire('install').returncode, 0)
        first = self.read()
        self.assertEqual(len(self.backups()), 1)
        self.assertEqual(self.read(os.path.join(self.tmp, self.backups()[0])), orig)
        p = self.clankshire('install')
        self.assertIn('Unverändert', p.stdout)
        self.assertEqual(self.read(), first)
        self.assertEqual(len(self.backups()), 1)
        d = json.loads(first)
        self.assertEqual(d['hooks']['Stop'][0], foreign['hooks']['Stop'][0])
        self.assertEqual(d['hooks']['PreToolUse'][0], foreign['hooks']['PreToolUse'][0])
        self.assertEqual(d['hooks']['Notification'], foreign['hooks']['Notification'])
        self.assertEqual(self.clankshire('uninstall').returncode, 0)
        self.assertEqual(self.read(), orig)
        self.assertIn('Unverändert', self.clankshire('uninstall').stdout)
        self.assertEqual(self.read(), orig)

    def test_user_settings_copy(self):
        if not os.path.exists(USER_SETTINGS):
            self.skipTest('no ~/.claude/settings.json')
        before = sha(USER_SETTINGS)
        shutil.copyfile(USER_SETTINGS, self.file)
        orig = self.read()
        o = json.loads(orig)
        self.assertEqual(self.clankshire('install').returncode, 0)
        first = self.read()
        self.assertEqual(self.clankshire('install').returncode, 0)
        self.assertEqual(self.read(), first)
        new = json.loads(first)
        self.assertEqual(list(new), list(o))
        for k, v in o.items():
            if k != 'hooks':
                self.assertEqual(new[k], v)
        for ev, groups in o.get('hooks', {}).items():
            self.assertEqual(new['hooks'][ev][:len(groups)], groups)  # foreign entries kept, in order
        for ev in cmd_hooks.EVENTS:
            self.assertEqual(cmd_hooks.found(new, ev), [INSTALLED])
        self.assertEqual(self.clankshire('uninstall').returncode, 0)
        self.assertEqual(self.read(), orig)  # byte for byte
        self.assertEqual(sha(USER_SETTINGS), before)

    def test_same_name_elsewhere_is_foreign(self):
        """Only entries that run this very hook are ours. Another clankshire-hook.sh stays; status names it."""
        self.write({'hooks': {
            'Stop': [{'hooks': [{'type': 'command', 'command': '/opt/other-tool/clankshire-hook.sh'},
                                {'type': 'command', 'command': '/x/keep.sh'}]}],
            'SessionEnd': [{'hooks': [{'type': 'command', 'command': "'/old place/hooks/clankshire-hook.sh'"}]}]}})
        orig = self.read()
        p = self.clankshire('uninstall')
        self.assertIn('Unverändert', p.stdout)
        self.assertEqual(self.read(), orig)
        self.assertEqual(self.clankshire('install').returncode, 0)
        d = json.loads(self.read())
        for ev in cmd_hooks.EVENTS:
            self.assertEqual(cmd_hooks.found(d, ev), [INSTALLED])
        self.assertEqual(d['hooks']['Stop'][0], json.loads(orig)['hooks']['Stop'][0])
        st = self.clankshire('status')
        self.assertEqual(st.returncode, 0)
        self.assertIn('fremder Eintrag mit gleichem Namen (bleibt unberührt): /opt/other-tool/clankshire-hook.sh '
                      '(existiert nicht)', st.stdout)
        self.assertEqual(self.clankshire('uninstall').returncode, 0)
        self.assertEqual(self.read(), orig)

    def test_symlink_and_mode_kept(self):
        real = os.path.join(self.tmp, 'dotfiles-settings.json')
        with open(real, 'w') as f:
            f.write('{"model": "x"}\n')
        os.chmod(real, 0o600)
        link = os.path.join(self.tmp, 'link.json')
        os.symlink(real, link)
        self.assertEqual(self.clankshire('install', file=link).returncode, 0)
        self.assertTrue(os.path.islink(link))
        self.assertEqual(stat.S_IMODE(os.stat(real).st_mode), 0o600)
        self.assertEqual(cmd_hooks.found(json.loads(self.read(real)), 'Stop'), [INSTALLED])
        self.clankshire('uninstall', file=link)
        self.assertTrue(os.path.islink(link))
        self.assertEqual(self.read(real), '{"model": "x"}\n')
        # A link to a file that is just {}: the link and the file stay, the entries are gone.
        self.write('{}\n', real)
        self.assertEqual(self.clankshire('install', file=link).returncode, 0)
        p = self.clankshire('uninstall', file=link)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(os.path.islink(link))
        self.assertEqual(self.read(real), '{}\n')
        self.drop_backups()
        self.clankshire('install', file=link)
        self.clankshire('uninstall', file=link)  # without a backup: still no deleted link
        self.assertTrue(os.path.islink(link))
        self.assertEqual(cmd_hooks.found(json.loads(self.read(real)), 'Stop'), [])

    def test_broken_files_untouched(self):
        for text in ['{oops', '[1, 2]', '{"hooks": []}', '{"hooks": {"Stop": {"a": 1}}}']:
            with self.subTest(text=text):
                self.write(text)
                for action in ('install', 'uninstall'):
                    p = self.clankshire(action)
                    if action == 'uninstall' and text == '{"hooks": {"Stop": {"a": 1}}}':
                        self.assertIn(p.returncode, (0, 1))
                    else:
                        self.assertEqual(p.returncode, 1, (action, p.stdout))
                    self.assertEqual(self.read(), text)

    def test_empty_file(self):
        self.write('')
        self.assertEqual(self.clankshire('install').returncode, 0)
        self.assertEqual(cmd_hooks.found(json.loads(self.read()), 'PreToolUse'), [INSTALLED])

    CASES = {
        'indent4': '{\n    "model": "x"\n}\n',
        'compact': '{"model":"x"}\n',
        'one_line': '{"model": "x", "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "/x"}]}]}}',
        'escapes': '{\n  "s": "Gr\\u00fc\\u00dfe \\ud800 \\/"\n}\n',
        'crlf': '{\r\n  "model": "x"\r\n}\r\n',
        'numbers': '{\n  "n": 1e3,\n  "m": 1e400,\n  "f": 1.50\n}\n',
        'duplicates': '{"model":"a","model":"b"}\n',
        'tabs': '{\n\t"hooks": {\n\t\t"Notification": [\n\t\t\t{\n\t\t\t\t"hooks": []\n\t\t\t}\n\t\t]\n\t}\n}\n',
        'foreign_hooks': '{\n  "hooks": {\n    "Stop": [\n      {\n        "hooks": [\n          {\n            "type": '
                         '"command",\n            "command": "/x/stop.sh"\n          }\n        ]\n      }\n    ]\n  }\n}',
        'empty_hooks': '{\n  "model": "x",\n  "hooks": {}\n}\n',
        'empty_lists': '{\n  "hooks": {\n    "Stop": [],\n    "Notification": []\n  }\n}\n',
        'empty_object': '{}\n',
        'empty_object_spaced': '{ }',
        'empty_file': '',
        'blank_file': '\n',
    }
    # Exact by text edits alone, without the backup (the others hold an empty container that install fills).
    WITHOUT_BACKUP = ['indent4', 'compact', 'one_line', 'escapes', 'crlf', 'numbers', 'duplicates', 'tabs',
                      'foreign_hooks']

    def test_roundtrip_exact(self):
        """install then uninstall gives the file back byte for byte, whatever its formatting."""
        for name, text in self.CASES.items():
            with self.subTest(case=name):
                self.write(text)
                p = self.clankshire('install')
                self.assertEqual(p.returncode, 0, p.stderr)
                installed = self.read()
                for ev in cmd_hooks.EVENTS:
                    self.assertEqual(cmd_hooks.found(json.loads(installed), ev), [INSTALLED])
                self.assertIn('Unverändert', self.clankshire('install').stdout)
                self.assertEqual(self.clankshire('uninstall').returncode, 0)
                self.assertEqual(self.read(), text)
                self.drop_backups()

    def test_roundtrip_exact_without_backup(self):
        for name in self.WITHOUT_BACKUP:
            with self.subTest(case=name):
                text = self.CASES[name]
                self.write(text)
                self.clankshire('install')
                self.drop_backups()
                self.assertEqual(self.clankshire('uninstall').returncode, 0)
                self.assertEqual(self.read(), text)
                self.drop_backups()

    def test_valid_json_stays_valid(self):
        """1e400 must not turn into Infinity, which Claude Code (JSON.parse) rejects."""
        self.write('{"n": 1e400}\n')
        self.clankshire('install')
        self.assertNotIn('Infinity', self.read())
        self.assertIn('1e400', self.read())

    def test_changed_since_install(self):
        """Without a matching backup uninstall removes only our text; a change made meanwhile stays."""
        orig = self.CASES['indent4'].replace('"model": "x"', '"model": "x",\n    "hooks": {\n        "Notification": []\n    }')
        self.write(orig)
        self.clankshire('install')
        changed = self.read().replace('"model": "x",', '"model": "x",\n    "permissions": {"allow": ["Bash(ls)"]},')
        self.write(changed)
        self.assertEqual(self.clankshire('uninstall').returncode, 0)
        self.assertEqual(self.read(), orig.replace('"model": "x",', '"model": "x",\n    "permissions": {"allow": ["Bash(ls)"]},'))

    def test_existing_small_files_kept(self):
        for text in ['{}\n', '', '{"hooks": {"Stop": []}}']:
            with self.subTest(text=text):
                self.write(text)
                self.clankshire('install')
                p = self.clankshire('uninstall')
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertNotIn('gelöscht', p.stdout)
                self.assertEqual(self.read(), text)
                self.drop_backups()

    def test_uninstall_without_own_entries(self):
        for text in [self.CASES['empty_hooks'], self.CASES['empty_lists'], '{"model": "x"}']:
            with self.subTest(text=text):
                self.write(text)
                p = self.clankshire('uninstall')
                self.assertIn('Unverändert', p.stdout)
                self.assertEqual(self.read(), text)
                self.assertEqual(self.backups(), [])

    def test_hooks_null(self):
        self.write('{"hooks": null}\n')
        for action in ('install', 'uninstall', 'status'):
            with self.subTest(action=action):
                p = self.clankshire(action)
                self.assertEqual(p.returncode, 1)
                self.assertNotIn('Traceback', p.stderr)
                self.assertIn('"hooks" ist kein Objekt', p.stdout + p.stderr)
                self.assertEqual(self.read(), '{"hooks": null}\n')

    def test_not_utf8(self):
        with open(self.file, 'wb') as f:
            f.write(b'{"model": "\xff"}\n')
        for action in ('install', 'uninstall', 'status'):
            with self.subTest(action=action):
                p = self.clankshire(action)
                self.assertEqual(p.returncode, 1)
                self.assertNotIn('Traceback', p.stderr)
                self.assertIn('kein UTF-8', p.stdout + p.stderr)
        with open(self.file, 'rb') as f:
            self.assertEqual(f.read(), b'{"model": "\xff"}\n')
        self.assertEqual(self.backups(), [])
        self.assertFalse([n for n in os.listdir(self.tmp) if n.endswith('.clankshire-tmp')])

    def test_empty_file_argument(self):
        """--file "" (an unset variable, say) is an error, not the project file."""
        default = cmd_hooks.DEFAULT_FILE
        before = sha(default) if os.path.exists(default) else None
        for action in ('install', 'uninstall', 'status'):
            with self.subTest(action=action):
                p = subprocess.run([CLANKSHIRE, 'hooks', action, '--file', ''], capture_output=True, text=True, timeout=30)
                self.assertEqual(p.returncode, 2)
                self.assertIn('--file braucht einen Dateinamen', p.stderr)
        self.assertEqual(sha(default) if os.path.exists(default) else None, before)

    def test_project_reached_through_link(self):
        """Run through another path to the same project: same hook, nothing to change."""
        link = os.path.join(self.tmp, 'proj')
        os.symlink(ROOT, link)
        self.assertEqual(self.clankshire('install').returncode, 0)
        first = self.read()
        p = subprocess.run([os.path.join(link, 'tools', 'clankshire'), 'hooks', 'install', '--file', self.file],
                           capture_output=True, text=True, timeout=30)
        self.assertIn('Unverändert', p.stdout)
        self.assertEqual(self.read(), first)
        # An entry written with the linked path counts as ours too.
        self.write(first.replace(INSTALLED, os.path.join(link, 'hooks', 'clankshire-hook.sh')))
        st = self.clankshire('status')
        self.assertEqual(st.returncode, 0, st.stdout)
        self.assertIn('Unverändert', self.clankshire('install').stdout)
        self.assertEqual(self.clankshire('uninstall').returncode, 0)
        self.assertEqual(cmd_hooks.found(json.loads(self.read() or '{}'), 'Stop'), [])


if __name__ == '__main__':
    unittest.main()
