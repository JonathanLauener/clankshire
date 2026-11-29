"""Tests for `clankshire dispatch`, `clankshire roster` and `clankshire leader` (package C1, Spec 03 sections 3, 4, 9).

A fake `hc` and a fake `herdr-app` first in PATH record their arguments (one JSON line per call) and answer from a
state file (terminals as `hc ls --json` gives them, spaces as `herdr-app ls --json`). The app home is a temporary folder
with a small bake (manifest, personas) and state files; nothing of a real instance is read or written.
"""
import json
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

from helpers import ROOT, CLANKSHIRE

FAKE = r'''#!/usr/bin/env python3
import json, os, sys
name = os.path.basename(sys.argv[0])
args = sys.argv[1:]
with open(os.environ['FAKE_LOG'], 'a', encoding='utf-8') as f:
    f.write(json.dumps({'prog': name, 'args': args, 'hc_terminal': os.environ.get('HC_TERMINAL_ID')}) + '\n')
with open(os.environ['FAKE_STATE'], encoding='utf-8') as f:
    st = json.load(f)
def save():
    tmp = os.environ['FAKE_STATE'] + '.%d' % os.getpid()
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(st, f)
    os.replace(tmp, os.environ['FAKE_STATE'])
if name == 'hc':
    cmd = args[0] if args else ''
    if cmd == 'ls':
        # like hc: only address, program, folder, state, turn (no labels); --label filters
        want = [args[i + 1] for i in range(len(args) - 1) if args[i] == '--label']
        rows = []
        for t in st['terminals']:
            if any(t.get('labels', {}).get(w.split('=', 1)[0]) != w.split('=', 1)[1] for w in want):
                continue
            rows.append({'address': t['address'], 'agent': (t.get('foreground') or {}).get('name', 'bash'),
                         'cwd': t.get('cwd'), 'state': t.get('state', 'live'), 'turn': t.get('turn', 0)})
        print(json.dumps({'hidden_finished': 0, 'terminals': rows}))
    elif cmd == 'get':
        t = next((t for t in st['terminals'] if t['address'] == args[1]), None)
        if t is None:
            print(json.dumps({'error': {'kind': 'not_found', 'message': 'no terminal %s' % args[1]}}), file=sys.stderr)
            sys.exit(1)
        t = dict(t)
        t.pop('foreground', None)                 # hc get has no foreground; ls names the program ("agent")
        if isinstance(t.get('status'), str):      # hc get: the report as { app, state }
            t['status'] = {'app': 'claude-code', 'state': t['status']}
        print(json.dumps(t))
    elif cmd == 'run':
        if st.get('run_fail'):
            print(json.dumps({'error': {'kind': 'x', 'message': st['run_fail']}}), file=sys.stderr)
            sys.exit(1)
        n = st.get('next', 50)
        st['next'] = n + 1
        labels = {}
        i = 0
        while i < len(args) and args[i] != '--':
            if args[i] == '--label':
                k, v = args[i + 1].split('=', 1)
                labels[k] = v
                i += 1
            i += 1
        st['terminals'].append({'address': 't%d' % n, 'labels': labels, 'state': 'live', 'status': None,
                                'foreground': {'name': 'claude'}, 'turn': 0, 'cwd': '/x'})
        save()
        print(json.dumps({'address': 't%d' % n, 'parent': None, 'state': 'live'}))
    elif cmd == 'send':
        if st.get('send_fail'):
            print(json.dumps({'error': {'kind': 'blocked', 'message': st['send_fail']}}), file=sys.stderr)
            sys.exit(9)
        print('{}')
    elif cmd in ('kill', 'label'):
        print('{}')
    else:
        print('unknown', file=sys.stderr)
        sys.exit(2)
elif name == 'herdr-app':
    if args and args[0] == 'ls':
        if st.get('app_down'):
            print('no window', file=sys.stderr)
            sys.exit(1)
        print(json.dumps(st['spaces']))
    elif args[:2] == ['do', 'tab.rename']:
        n = st.get('rename_misses', 0)            # the app adopts a new tab a moment after hc run
        if n > 0:
            st['rename_misses'] = n - 1
            save()
            print(json.dumps({'error': 'no tab "x"'}), file=sys.stdout)
            sys.exit(1)
        print('{}')
    else:
        sys.exit(2)
'''


def term(addr, space, char=None, status='working', role=None, task=None, fg='claude', turn=1, created=None, act=None):
    lb = {'herdr.space': space, 'herdr.tab': 'tb' + addr}
    if char:
        lb['clankshire.char'] = char
    if role:
        lb['clankshire.role'] = role
    if task:
        lb['clankshire.task'] = task
    if act:
        lb['clankshire.act'] = act
    t = {'address': addr, 'labels': lb, 'state': 'live', 'status': status, 'foreground': {'name': fg},
         'turn': turn, 'cwd': '/proj/%s' % space}
    if created is not None:
        t['created_ms'] = created
    return t


def rd(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


RESIDENTS = ['edda', 'bruno', 'mira', 'anselm', 'till']
NAMES = {'edda': 'Edda', 'bruno': 'Bruno', 'mira': 'Mira', 'anselm': 'Anselm', 'till': 'Till', 'gast': 'Gast'}


class DispatchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='clankshire-dispatch-')
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin = os.path.join(self.tmp, 'bin')
        os.makedirs(self.bin)
        for n in ('hc', 'herdr-app'):
            p = os.path.join(self.bin, n)
            with open(p, 'w') as f:
                f.write(FAKE)
            os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
        self.home = os.path.join(self.tmp, 'home')
        build = os.path.join(self.home, 'data', 'clankshire', 'build')
        chars = {}
        for cid, name in NAMES.items():
            rel = 'themes/lager/characters/%s/persona.md' % cid
            os.makedirs(os.path.join(build, os.path.dirname(rel)), exist_ok=True)
            with open(os.path.join(build, rel), 'w') as f:
                f.write('# %s\nPERSONA-%s\n' % (name, cid.upper()))
            chars[cid] = {'name': name, 'persona': rel, 'role': {'en': 'Captain', 'de': 'Hauptfrau'} if cid == 'edda' else None}
        manifest = {'default_theme': 'lager', 'base_theme': 'lager', 'themes': {'lager': {
            'id': 'lager', 'leader': 'edda', 'map_template': 'lager', 'chain': ['lager'], 'characters': chars,
            'maps': {'lager': {'residents': RESIDENTS}, 'klein': {'residents': ['edda', 'mira']}}}}}
        with open(os.path.join(build, 'manifest.json'), 'w') as f:
            json.dump(manifest, f)
        os.makedirs(os.path.join(self.home, 'data', 'clankshire', 'state'))
        self.state_file = os.path.join(self.tmp, 'state.json')
        self.log = os.path.join(self.tmp, 'log.jsonl')
        self.set_state([])

    def set_state(self, terminals, spaces=None, **extra):
        st = {'terminals': terminals, 'spaces': spaces if spaces is not None else [
            {'id': 'sp1', 'name': 'Teichner', 'folder': '/proj/teichner'},
            {'id': 'sp2', 'name': 'Andere', 'folder': '/proj/andere'}]}
        st.update(extra)
        with open(self.state_file, 'w') as f:
            json.dump(st, f)

    def run_clankshire(self, *args, env=None):
        e = {'PATH': self.bin + os.pathsep + os.environ.get('PATH', ''), 'HERDR_APP_HOME': self.home,
             'FAKE_STATE': self.state_file, 'FAKE_LOG': self.log, 'HOME': self.tmp, 'LANG': 'C.UTF-8'}
        e.update(env or {})
        return subprocess.run([CLANKSHIRE] + list(args), env=e, capture_output=True, text=True, timeout=60)

    def calls(self, prog=None, cmd=None):
        out = []
        if os.path.exists(self.log):
            with open(self.log) as f:
                out = [json.loads(l) for l in f if l.strip()]
        if prog:
            out = [c for c in out if c['prog'] == prog]
        if cmd:
            out = [c for c in out if c['args'][:1] == [cmd]]
        return out

    def run_call(self):
        runs = self.calls('hc', 'run')
        self.assertEqual(len(runs), 1, runs)
        return runs[0]['args']

    @staticmethod
    def claude_part(argv):
        return argv[argv.index('--') + 1:]

    @staticmethod
    def labels(argv):
        out = {}
        head = argv[:argv.index('--')]
        for i, a in enumerate(head):
            if a == '--label':
                k, v = head[i + 1].split('=', 1)
                out[k] = v
        return out

    # ---- dispatch ----------------------------------------------------------------------------------------------
    def test_command_for_each_option(self):
        r = self.run_clankshire('dispatch', '--char', 'mira', '--task', 'Lies README.md', '--title', 'Lesen',
                            '--space', 'Teichner', '--cwd', '/proj/teichner/sub', '--mode', 'plan',
                            '--model', 'haiku', '--outlive-parent', '--json')
        self.assertEqual(r.returncode, 0, r.stderr)
        info = json.loads(r.stdout)
        a = self.run_call()
        self.assertEqual(a[:3], ['run', '--bg', '--json'])
        lb = self.labels(a)
        self.assertEqual(lb['herdr.space'], 'sp1')
        self.assertEqual(lb['herdr.seen'], '0')
        self.assertEqual(lb['clankshire.char'], 'mira')
        self.assertEqual(lb['clankshire.task'], 'Lesen')
        self.assertNotIn('clankshire.role', lb)
        self.assertTrue(lb['herdr.tab'].startswith('clankshire-mira-'), lb)
        head = a[:a.index('--')]
        self.assertEqual(head[head.index('--cwd') + 1], '/proj/teichner/sub')
        self.assertIn('--outlive-parent', head)
        self.assertNotIn('--keep', head)
        persona = os.path.join(self.home, 'data', 'clankshire', 'build', 'themes/lager/characters/mira/persona.md')
        self.assertEqual(self.claude_part(a), ['claude', '--append-system-prompt-file', persona, '-n', 'Mira',
                                               '--permission-mode', 'plan', '--model', 'haiku', '--',
                                               'Lies README.md'])
        ren = self.calls('herdr-app', 'do')
        self.assertEqual(len(ren), 1)
        self.assertEqual(ren[0]['args'][:2], ['do', 'tab.rename'])
        self.assertEqual(json.loads(ren[0]['args'][2]), {'id': lb['herdr.tab'], 'name': 'Lesen'})
        self.assertEqual((info['address'], info['char'], info['name'], info['title'], info['space']),
                         ('t50', 'mira', 'Mira', 'Lesen', 'sp1'))

    def test_defaults_mode_accept_edits_and_plain_output(self):
        r = self.run_clankshire('dispatch', '--char', 'bruno', '--task', 'Erste Zeile\nzweite', '--space', 'sp2',
                            '--mode', 'accept-edits')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), 't50')
        a = self.run_call()
        head = a[:a.index('--')]
        self.assertEqual(head[head.index('--cwd') + 1], '/proj/andere')      # the space's folder
        self.assertNotIn('--outlive-parent', head)
        c = self.claude_part(a)
        self.assertEqual(c[c.index('--permission-mode') + 1], 'acceptEdits')
        self.assertNotIn('--model', c)
        self.assertEqual(self.labels(a)['clankshire.task'], 'Erste Zeile')       # the title: the task's first line

    def test_long_title_is_cut(self):
        long = 'A' * 60
        r = self.run_clankshire('dispatch', '--char', 'bruno', '--task', long, '--space', 'sp1', '--json')
        self.assertEqual(r.returncode, 0, r.stderr)
        t = self.labels(self.run_call())['clankshire.task']
        self.assertEqual(len(t), 40)
        self.assertTrue(t.endswith('…'))

    def test_task_with_quotes_and_newline_stays_whole(self):
        task = 'Sag "hallo" und \'tschüss\';\nzweite Zeile $(rm -rf /) `x` \\ ende'
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', task, '--space', 'sp1')
        self.assertEqual(r.returncode, 0, r.stderr)
        a = self.run_call()
        self.assertEqual(a[-1], task)
        self.assertEqual(self.claude_part(a).count(task), 1)

    def test_task_starting_with_a_dash_is_the_prompt(self):
        # '--' before the task: claude's option parser never reads '- Goal' or '--x' as an option
        for task in ('- Goal: fix login\n- Folder: src', '--verbose please', '-v'):
            if os.path.exists(self.log):
                os.remove(self.log)
            self.set_state([])
            r = self.run_clankshire('dispatch', '--char', 'mira', '--task=' + task, '--space', 'sp1')
            self.assertEqual(r.returncode, 0, r.stderr)
            c = self.claude_part(self.run_call())
            self.assertEqual(c[-2:], ['--', task])
        os.remove(self.log)
        self.set_state([])
        r = self.run_clankshire('leader', 'start', '--space', 'sp1', '--task=-x first')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.claude_part(self.run_call())[-2:], ['--', '-x first'])

    def test_dry_run_only_shows(self):
        r = self.run_clankshire('dispatch', '--char', 'mira', '--task', 'x "y"\nz', '--space', 'sp1', '--dry-run')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.calls('hc', 'run'), [])
        self.assertEqual(self.calls('herdr-app', 'do'), [])
        lines = r.stdout.strip().split('\n')
        self.assertTrue(lines[0].startswith('hc run --bg --json '), lines)
        self.assertIn('tab.rename', r.stdout)
        import shlex
        argv = shlex.split(r.stdout[:r.stdout.index('herdr-app do')])
        self.assertEqual(argv[-1], 'x "y"\nz')

    def test_next_follows_the_assignment_rule(self):
        # t1 holds bruno; t2 is unlabelled (rule 2 gives it mira); t3 is a shell that ran claude as anselm (reserved)
        ts = [term('t1', 'sp1', 'bruno', created=1000), term('t2', 'sp1', None, created=2000),
              term('t3', 'sp1', 'anselm', status=None, fg='bash', turn=2),
              term('t4', 'sp2', 'till')]                       # another project: does not hold till here
        self.set_state(ts)
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', '--space', 'sp1', '--json')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)['char'], 'till')
        # till taken too: the reserved resident is the last one left
        os.remove(self.log)
        self.set_state(ts + [term('t5', 'sp1', 'till')])
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', '--space', 'sp1', '--json')
        self.assertEqual(json.loads(r.stdout)['char'], 'anselm', r.stderr)
        # every resident works: refused with a clear message, nothing started
        os.remove(self.log)
        self.set_state([term('t%d' % i, 'sp1', c) for i, c in enumerate(['bruno', 'mira', 'anselm', 'till'], 1)])
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', '--space', 'sp1')
        self.assertEqual(r.returncode, 2)
        self.assertIn('kein freier Bewohner', r.stderr)
        self.assertEqual(self.calls('hc', 'run'), [])

    def test_next_never_takes_the_leader_and_uses_world_json_residents(self):
        with open(os.path.join(self.home, 'data', 'clankshire', 'state', 'world.json'), 'w') as f:
            json.dump({'format': 1, 'projects': {'local:sp1': {'map': 'klein'}}}, f)
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', '--space', 'sp1', '--json')
        self.assertEqual(json.loads(r.stdout)['char'], 'mira', r.stderr)
        os.remove(self.log)
        self.set_state([term('t1', 'sp1', 'mira')])
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', '--space', 'sp1')
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('kein freier Bewohner', r.stderr)

    def test_busy_character_leader_and_unknown_are_refused(self):
        self.set_state([term('t1', 'sp1', 'mira')])
        r = self.run_clankshire('dispatch', '--char', 'mira', '--task', 'x', '--space', 'sp1')
        self.assertEqual(r.returncode, 2)
        self.assertIn('arbeitet schon', r.stderr)
        self.assertIn('t1', r.stderr)
        r = self.run_clankshire('dispatch', '--char', 'edda', '--task', 'x', '--space', 'sp1')
        self.assertEqual(r.returncode, 2)
        self.assertIn('leader start', r.stderr)
        r = self.run_clankshire('dispatch', '--char', 'nobody', '--task', 'x', '--space', 'sp1')
        self.assertEqual(r.returncode, 2)
        self.assertIn('keine Figur', r.stderr)
        r = self.run_clankshire('dispatch', '--char', 'bruno', '--task', '  ', '--space', 'sp1')
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.calls('hc', 'run'), [])

    def test_missing_space_gives_a_clear_message(self):
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x')
        self.assertEqual(r.returncode, 2)
        self.assertIn('kein Space', r.stderr)
        self.assertIn('--space', r.stderr)
        self.assertEqual(self.calls('hc', 'run'), [])
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', '--space', 'gibtsnicht')
        self.assertEqual(r.returncode, 2)
        self.assertIn('gibtsnicht', r.stderr)
        self.assertIn('sp1 (Teichner)', r.stderr)

    def test_unknown_space_while_the_app_is_silent_is_refused(self):
        # herdr-app ls fails and hc knows no terminal of that id: never guessed (the app would make a new space)
        self.set_state([term('t1', 'sp1', 'bruno')], app_down=True)
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', '--space', 'Live')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('nicht prüfbar', r.stderr)
        self.assertEqual(self.calls('hc', 'run'), [])

    def test_space_of_the_calling_terminal(self):
        self.set_state([term('t7', 'sp2', None, status=None, fg='bash', turn=0)])
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', '--json', env={'HC_TERMINAL_ID': 't7'})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)['space'], 'sp2')
        self.assertEqual(self.labels(self.run_call())['herdr.space'], 'sp2')

    def test_machine_prefix_is_stripped_and_app_down_still_works(self):
        self.set_state([term('t1', 'sp1', 'bruno')], app_down=True)
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', '--space', 'burg/sp1', '--json')
        self.assertEqual(r.returncode, 0, r.stderr)
        a = self.run_call()
        self.assertEqual(self.labels(a)['herdr.space'], 'sp1')
        self.assertEqual(json.loads(r.stdout)['char'], 'mira')
        head = a[:a.index('--')]
        self.assertEqual(head[head.index('--cwd') + 1], '/proj/sp1')        # a terminal's folder in that space

    def test_from_the_leader_children_outlive_her(self):
        self.set_state([term('t3', 'sp1', 'edda', role='orchestrator')])
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', env={'HC_TERMINAL_ID': 't3'})
        self.assertEqual(r.returncode, 0, r.stderr)
        a = self.run_call()
        self.assertIn('--outlive-parent', a[:a.index('--')])
        self.assertEqual(self.labels(a)['clankshire.char'], 'bruno')

    def test_from_the_leader_her_folder_is_the_default(self):
        t = term('t3', 'sp1', 'edda', role='orchestrator')
        t['cwd'] = '/proj/hier'
        self.set_state([t])
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', '--space', 'sp1', env={'HC_TERMINAL_ID': 't3'})
        self.assertEqual(r.returncode, 0, r.stderr)
        head = self.run_call()[:self.run_call().index('--')]
        self.assertEqual(head[head.index('--cwd') + 1], '/proj/hier')

    def test_leader_dispatch_model(self):
        r = self.run_clankshire('leader', 'start', '--space', 'sp1', '--dispatch-model', 'haiku')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.labels(self.run_call())['clankshire.dispatch_model'], 'haiku')
        os.remove(self.log)
        t = term('t3', 'sp1', 'edda', role='orchestrator')
        t['labels']['clankshire.dispatch_model'] = 'haiku'
        self.set_state([t])
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', '--space', 'sp1', env={'HC_TERMINAL_ID': 't3'})
        self.assertEqual(r.returncode, 0, r.stderr)
        c = self.claude_part(self.run_call())
        self.assertEqual(c[c.index('--model') + 1], 'haiku')
        os.remove(self.log)
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', '--space', 'sp1', '--model', 'sonnet',
                            env={'HC_TERMINAL_ID': 't3'})
        c = self.claude_part(self.run_call())
        self.assertEqual(c[c.index('--model') + 1], 'sonnet')

    def test_rename_waits_for_the_tab(self):
        self.set_state([], rename_misses=2)
        r = self.run_clankshire('dispatch', '--char', 'mira', '--task', 'x', '--space', 'sp1', '--json')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len(self.calls('herdr-app', 'do')), 3)
        self.assertNotIn('rename_error', json.loads(r.stdout))

    def test_hc_failure_is_reported(self):
        self.set_state([], run_fail='core down')
        r = self.run_clankshire('dispatch', '--char', 'mira', '--task', 'x', '--space', 'sp1')
        self.assertEqual(r.returncode, 1)
        self.assertIn('core down', r.stderr)

    # ---- roster ------------------------------------------------------------------------------------------------
    def test_roster_states(self):
        self.set_state([term('t1', 'sp1', 'bruno', status='working', task='Karte', act='code'),
                        term('t2', 'sp1', 'mira', status='blocked'),
                        term('t3', 'sp1', 'anselm', status='done', task='Bericht'),
                        term('t4', 'sp1', 'edda', status='idle', role='orchestrator'),
                        term('t5', 'sp1', 'gast', status='working'),
                        term('t6', 'sp2', 'till', status='working')])
        r = self.run_clankshire('roster', '--space', 'sp1', '--json')
        self.assertEqual(r.returncode, 0, r.stderr)
        info = json.loads(r.stdout)
        rows = {x['char']: x for x in info['characters']}
        self.assertEqual(info['free'], ['till'])
        self.assertEqual((rows['bruno']['state'], rows['bruno']['task'], rows['bruno']['terminal'], rows['bruno']['activity']),
                         ('working', 'Karte', 't1', 'code'))
        self.assertEqual(rows['mira']['state'], 'waiting')
        self.assertEqual(rows['anselm']['state'], 'done')
        self.assertEqual((rows['edda']['state'], rows['edda']['leader'], rows['edda']['role']), ('done', True, 'orchestrator'))
        self.assertEqual((rows['till']['state'], rows['till']['terminal']), ('free', None))
        self.assertEqual((rows['gast']['resident'], rows['gast']['state']), (False, 'working'))
        r = self.run_clankshire('roster', '--space', 'Teichner')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('arbeitet', r.stdout)
        self.assertIn('frei', r.stdout)
        self.assertIn('[Leitung]', r.stdout)
        tools = json.loads(rd(os.path.join(self.home, 'data', 'clankshire', 'tools.json')))   # roster writes it too
        self.assertEqual(tools['clankshire'], CLANKSHIRE)

    def test_roster_free_in_the_order_of_next(self):
        # bruno works; anselm is reserved (a shell that ran claude as anselm): free = mira, till, then anselm
        self.set_state([term('t1', 'sp1', 'bruno'), term('t3', 'sp1', 'anselm', status=None, fg='bash', turn=2)])
        r = self.run_clankshire('roster', '--space', 'sp1', '--json')
        self.assertEqual(r.returncode, 0, r.stderr)
        info = json.loads(r.stdout)
        self.assertEqual(info['free'], ['mira', 'till', 'anselm'])
        self.assertTrue({x['char']: x for x in info['characters']}['anselm']['reserved'])
        r = self.run_clankshire('dispatch', '--char', 'next', '--task', 'x', '--space', 'sp1', '--json')
        self.assertEqual(json.loads(r.stdout)['char'], info['free'][0], r.stderr)

    # ---- leader ------------------------------------------------------------------------------------------------
    def test_leader_start_command_and_prompt(self):
        r = self.run_clankshire('leader', 'start', '--space', 'sp1', '--model', 'haiku', '--json')
        self.assertEqual(r.returncode, 0, r.stderr)
        info = json.loads(r.stdout)
        a = self.run_call()
        head = a[:a.index('--')]
        self.assertIn('--keep', head)
        self.assertIn('--no-parent', head)
        lb = self.labels(a)
        self.assertEqual((lb['clankshire.char'], lb['clankshire.role'], lb['clankshire.task'], lb['herdr.space']),
                         ('edda', 'orchestrator', 'Captain', 'sp1'))
        self.assertEqual(head[head.index('--cwd') + 1], '/proj/teichner')
        c = self.claude_part(a)
        prompt = c[c.index('--append-system-prompt-file') + 1]
        self.assertEqual(prompt, info['prompt'])
        self.assertTrue(prompt.startswith(os.path.join(self.home, 'data', 'clankshire', 'leader')), prompt)
        allowed = c[c.index('--allowedTools') + 1]
        self.assertIn('Bash(%s roster:*)' % CLANKSHIRE, allowed)
        self.assertIn('Bash(%s dispatch:*)' % CLANKSHIRE, allowed)
        self.assertLess(c.index('--allowedTools'), c.index('-n'))          # the variadic option ends before -n
        self.assertEqual(c[c.index('-n') + 1], 'Edda')
        self.assertEqual(c[c.index('--model') + 1], 'haiku')
        text = rd(prompt)
        self.assertIn('PERSONA-EDDA', text)                               # her persona
        self.assertIn('Leitung des Projekts', text)                       # content/themes/lager/orchestrator.md
        self.assertIn('leader of this project', text)                     # the engine's role text
        self.assertIn('%s dispatch --space "sp1"' % CLANKSHIRE, text)       # the skill with path and space
        self.assertNotIn('$CLANKSHIRE', text)
        tools = json.loads(rd(os.path.join(self.home, 'data', 'clankshire', 'tools.json')))
        self.assertEqual(tools['clankshire'], CLANKSHIRE)

    def test_second_leader_is_refused(self):
        self.set_state([term('t3', 'sp1', 'edda', role='orchestrator', status='idle')])
        r = self.run_clankshire('leader', 'start', '--space', 'sp1')
        self.assertEqual(r.returncode, 1)
        self.assertIn('läuft schon', r.stderr)
        self.assertIn('t3', r.stderr)
        self.assertEqual(self.calls('hc', 'run'), [])
        r = self.run_clankshire('leader', 'start', '--space', 'sp1', '--ensure', '--json')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((json.loads(r.stdout)['address'], json.loads(r.stdout)['already']), ('t3', True))
        self.assertEqual(self.calls('hc', 'run'), [])
        # another project has its own leader
        r = self.run_clankshire('leader', 'start', '--space', 'sp2', '--json')
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_ensure_with_a_task_sends_it_to_the_running_leader(self):
        self.set_state([term('t3', 'sp1', 'edda', role='orchestrator', status='idle')])
        r = self.run_clankshire('leader', 'start', '--space', 'sp1', '--ensure', '--json', '--task=- two figures, one line each')
        self.assertEqual(r.returncode, 0, r.stderr)
        info = json.loads(r.stdout)
        self.assertEqual((info['already'], info['sent']), (True, True))
        self.assertEqual([c['args'] for c in self.calls('hc', 'send')], [['send', 't3', '- two figures, one line each']])
        self.assertEqual(self.calls('hc', 'run'), [])
        # she waits for a decision: hc refuses, the caller hears it
        self.set_state([term('t3', 'sp1', 'edda', role='orchestrator', status='blocked')], send_fail='agent is blocked')
        r = self.run_clankshire('leader', 'start', '--space', 'sp1', '--ensure', '--task', 'x')
        self.assertEqual(r.returncode, 1)
        self.assertIn('agent is blocked', r.stderr)

    def test_overlapping_starts_make_one_leader(self):
        e = {'PATH': self.bin + os.pathsep + os.environ.get('PATH', ''), 'HERDR_APP_HOME': self.home,
             'FAKE_STATE': self.state_file, 'FAKE_LOG': self.log, 'HOME': self.tmp, 'LANG': 'C.UTF-8'}
        procs = [subprocess.Popen([CLANKSHIRE, 'leader', 'start', '--space', 'sp1', '--ensure', '--json'], env=e,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(3)]
        outs = [p.communicate(timeout=60) for p in procs]
        self.assertTrue(all(p.returncode == 0 for p in procs), outs)
        self.assertEqual(len(self.calls('hc', 'run')), 1, outs)
        addrs = {json.loads(o[0])['address'] for o in outs}
        self.assertEqual(addrs, {'t50'})

    def test_leader_start_then_second_start_refused(self):
        r = self.run_clankshire('leader', 'start', '--space', 'sp1')
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_clankshire('leader', 'start', '--space', 'sp1')
        self.assertEqual(r.returncode, 1)
        self.assertIn('höchstens eine', r.stderr)

    def test_leader_status_and_stop(self):
        r = self.run_clankshire('leader', 'status', '--space', 'sp1', '--json')
        self.assertEqual(json.loads(r.stdout)['running'], False)
        r = self.run_clankshire('leader', 'stop', '--space', 'sp1')
        self.assertEqual(r.returncode, 1)
        self.set_state([term('t3', 'sp1', 'edda', role='orchestrator', status='working')])
        r = self.run_clankshire('leader', 'status', '--space', 'sp1', '--json')
        info = json.loads(r.stdout)
        self.assertEqual((info['running'], info['address'], info['status']), (True, 't3', 'working'))
        r = self.run_clankshire('leader', 'stop', '--space', 'sp1')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([c['args'] for c in self.calls('hc', 'kill')], [['kill', 't3']])

    def test_leader_dry_run(self):
        r = self.run_clankshire('leader', 'start', '--space', 'sp1', '--dry-run')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.calls('hc', 'run'), [])
        self.assertIn('clankshire.role=orchestrator', r.stdout)


class OrchestratorPersonaTest(unittest.TestCase):
    """orchestrator.md: optional, inherited along the theme chain, no name of a character (Spec 01 section 5)."""

    def test_lager_orchestrator_names_nobody(self):
        text = rd(os.path.join(ROOT, 'content', 'themes', 'lager', 'orchestrator.md'))
        with open(os.path.join(ROOT, 'content', 'themes', 'lager', 'theme.json'), encoding='utf-8') as f:
            cast = json.load(f)['cast']
        for cid in cast:
            self.assertNotIn(cid.capitalize(), text, cid)
        self.assertIn('Gründlichkeit', text.replace('gründlich', 'Gründlichkeit'))
        # inherited by themes with another leader (buero: ethan): no gender, no camp setting
        for word in ('Anführerin', 'Lager', 'Schar', 'Kartentisch', ' sie ', ' ihr '):
            self.assertNotIn(word, text, word)

    def test_chain_lookup(self):
        import cmd_leader

        class P:
            theme = {'chain': ['kind', 'lager', 'platzhalter']}
            theme_id = 'kind'

        class C:
            def build_file(self, rel):
                return os.path.join('/nonexistent', rel)
        self.assertEqual(cmd_leader.orchestrator_file(C(), P()),
                         os.path.join(cmd_leader.CONTENT, 'themes', 'lager', 'orchestrator.md'))
        P.theme = {'chain': ['platzhalter']}
        self.assertIsNone(cmd_leader.orchestrator_file(C(), P()))


if __name__ == '__main__':
    unittest.main()
