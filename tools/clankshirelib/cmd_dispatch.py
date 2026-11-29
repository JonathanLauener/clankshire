"""clankshire dispatch: starts an agent as one of the project's characters (Spec 03 section 9, package C1).

    clankshire dispatch --char <id|next> --task "<text>" [--title "<short>"] [--space <id|name>] [--cwd <folder>]
                    [--mode normal|plan|accept-edits] [--model <name>] [--outlive-parent] [--json] [--dry-run]

Runs `hc run --bg --json --label herdr.space=<sp> --label herdr.tab=<new id> --label herdr.seen=0
--label clankshire.char=<id> --label clankshire.task=<title> --cwd <folder> [--outlive-parent] -- claude
--append-system-prompt-file <persona> -n <Name> [--permission-mode …] [--model …] -- <task>`, then
`herdr-app do tab.rename {"id": <new id>, "name": <title>}`, and prints the terminal's address. The task is one
element of the argument list, never part of a shell string.

This module also holds what roster and leader share (Context, spaces, characters, the assignment rule of
Spec 03 section 4 as pure/assign.js has it): cmd_roster and cmd_leader import it.

Where things come from:
  - hc and herdr-app from PATH; the environment is passed on (HC_SESSION, HERDR_APP_HOME of the instance).
    Terminals: `hc ls --json [--label herdr.space=<id>]` (address, program, folder, state, turn: no labels), then
    `hc get <t> --json` for each (labels; status as { app, state }, read as the word; checked live 2026-11-13).
    Spaces: `herdr-app ls` ({ spaces: [{ id, name, folder, machine, tabs }] }).
  - tab.rename is retried up to RENAME_WAIT_S while the app answers "no tab" (it adopts the new tab a moment later).
  - The app home: HERDR_APP_HOME, else ~/.config/herdr-app. The bake in <home>/data/clankshire/build/manifest.json
    (characters, personas, maps and residents), state in <home>/data/clankshire/state/{client,world}.json.
  - Space without --space: the space of the calling terminal (HC_TERMINAL_ID, its herdr.space label). A --space the
    app does not list is accepted only when hc knows terminals of that id (never a guess while the app is silent).
  - Folder without --cwd: the leader's own folder when she calls, else the space's folder (herdr-app ls), else the
    folder of a terminal in that space, else the caller's working directory.
Exit codes: 0 done, 1 hc or the app refused, 2 wrong input (unknown space or character, no free resident).
"""
import json
import os
import re
import secrets
import shlex
import subprocess
import sys
import time

from clankshirelib import ROOT
from manifest import ManifestError, load_built

TASK_MAX = 40                     # clankshire.task: a short name for the tag (Spec 03 section 3)
EXIT_GRACE_MS = 15000             # pure/model.js: a shell that ran claude is "ended" after this
MODES = {'normal': None, 'plan': 'plan', 'accept-edits': 'acceptEdits'}
CLANKSHIRE = os.path.join(ROOT, 'tools', 'clankshire')
RENAME_WAIT_S = 6                 # tab.rename is retried this long while the app has not adopted the tab yet


class Fail(Exception):
    """A message for the user and an exit code."""

    def __init__(self, msg, code=2):
        super().__init__(msg)
        self.code = code


# ---- small pure helpers ---------------------------------------------------------------------------------------
def strip_machine(s):
    s = '' if s is None else str(s)
    return s.split('/', 1)[1] if '/' in s else s


def machine_of(s):
    s = '' if s is None else str(s)
    return s.split('/', 1)[0] or None if '/' in s else None


def terminal_number(tid):
    m = re.search(r'(\d+)$', strip_machine(tid))
    return int(m.group(1)) if m else float('inf')


def task_name(prompt):
    """The short task name: the first non-empty line, white space joined, cut to TASK_MAX characters with "…"
    (host/actions.js taskName)."""
    first = next((l for l in str(prompt or '').split('\n') if l.strip()), '')
    t = re.sub(r'\s+', ' ', first.strip())
    return t[:TASK_MAX - 1] + '…' if len(t) > TASK_MAX else t


def realm_of(space, client):
    core = (client or {}).get('shared_core')
    if core in (None, ''):
        return 'local'
    machine = (space or {}).get('machine') or machine_of((space or {}).get('id'))
    if machine is None:
        return 'shared' if core == 'self' else 'local'
    return 'shared' if machine == core else 'local'


def project_key(space, client):
    return realm_of(space, client) + ':' + strip_machine((space or {}).get('id'))


def labels_of(t):
    lb = t.get('labels') if isinstance(t, dict) else None
    return lb if isinstance(lb, dict) else {}


def live(t):
    return isinstance(t, dict) and t.get('state') in (None, 'live')


def is_agent(t, now_ms=None):
    """pure/model.js isAgentTerminal: running, herdr.space, and a status or clankshire.char (not back at its shell)."""
    if not live(t):
        return False
    lb = labels_of(t)
    if not lb.get('herdr.space'):
        return False
    if t.get('status') is not None:
        return True
    if not lb.get('clankshire.char'):
        return False
    fg = t.get('foreground') if isinstance(t.get('foreground'), dict) else {}
    if fg.get('name') == 'claude':
        return True
    if isinstance(t.get('turn'), (int, float)) and t['turn'] > 0:
        return False
    if now_ms is not None and isinstance(t.get('created_ms'), (int, float)) and now_ms - t['created_ms'] > EXIT_GRACE_MS:
        return False
    return True


def agent_state(t):
    """frei/arbeitet/wartet/fertig of the roster: working, waiting (blocked, error), done (done, idle), starting."""
    st = t.get('status')
    if st == 'working':
        return 'working'
    if st in ('blocked', 'error'):
        return 'waiting'
    if st in ('done', 'idle'):
        return 'done'
    return 'starting'


def in_space(t, space_id):
    return strip_machine(labels_of(t).get('herdr.space')) == strip_machine(space_id)


def assign(agents, residents, leader, known, reserved):
    """Spec 03 section 4 for one project (pure/assign.js assignCharacters): -> { address: char or None }.
    agents: [{ address, char, role, created }]; None = an extra figure (no resident left)."""
    holders, chosen = {}, {}
    for a in sorted(agents, key=lambda a: (terminal_number(a['address']), a['address'])):
        c = a.get('char')
        if c and c in known and c not in holders:
            holders[c] = a['address']
            chosen[a['address']] = c
    rest = [a for a in agents if a['address'] not in chosen]
    rest.sort(key=lambda a: (a.get('created') if isinstance(a.get('created'), (int, float)) else float('inf'),
                             terminal_number(a['address']), a['address']))
    for a in rest:
        cand = []
        if a.get('role') == 'orchestrator' and leader and leader in known:
            cand.append(leader)
        cand += [r for r in residents if isinstance(r, str) and r and r != leader and r in known]
        pick = next((r for r in cand if r not in holders and r not in reserved), None)
        if pick is None:
            pick = next((r for r in cand if r not in holders), None)
        if pick:
            holders[pick] = a['address']
        chosen[a['address']] = pick
    return chosen


def free_residents(residents, leader, holders, reserved):
    """The residents nobody holds, in resident order, the leader left out; the reserved ones (clankshire.char of an
    ended terminal) after the others (Spec 03 section 4 rule 2)."""
    free = [r for r in residents if r and r != leader and r not in holders]
    return [r for r in free if r not in reserved] + [r for r in free if r in reserved]


# ---- the environment: hc, herdr-app, the app home -------------------------------------------------------------
class Context:
    def __init__(self, env=None):
        self.env = dict(os.environ if env is None else env)
        self.home = self.env.get('HERDR_APP_HOME') or os.path.join(os.path.expanduser('~'), '.config', 'herdr-app')
        self._terms = {}
        self._got = {}
        self._spaces = None
        self._manifest = None

    # processes
    def run(self, argv, check=True):
        try:
            p = subprocess.run(argv, env=self.env, capture_output=True, text=True, timeout=30)
        except FileNotFoundError:
            raise Fail('%s nicht gefunden (PATH)' % argv[0], 1)
        except subprocess.TimeoutExpired:
            raise Fail('%s antwortet nicht (30 s)' % ' '.join(argv[:2]), 1)
        if check and p.returncode != 0:
            raise Fail('%s: %s' % (' '.join(argv[:2]), error_text(p)), 1)
        return p

    def hc(self, args, check=True):
        return self.run(['hc'] + list(args), check)

    def app(self, args, check=True):
        return self.run(['herdr-app'] + list(args), check)

    # data
    def get(self, addr):
        """One terminal as `hc get <t> --json` gives it (labels, status, parent, …), status normalised to the word
        (normalise); None when hc does not know it."""
        key = str(addr)
        if key not in self._got:
            p = self.hc(['get', key, '--json'], check=False)
            data = parse_json(p.stdout) if p.returncode == 0 else None
            if isinstance(data, dict) and isinstance(data.get('terminal'), dict):
                data = data['terminal']
            self._got[key] = normalise(data) if isinstance(data, dict) else None
        return self._got[key]

    def terminals(self, space=None):
        """The live terminals (of one space: hc ls --label herdr.space=<id>) in full: `hc ls --json` lists only
        address, program, folder, state and turn, so every one is read with `hc get` (labels, status)."""
        key = strip_machine(space) if space else ''
        if key not in self._terms:
            args = ['ls', '--json'] + (['--label', 'herdr.space=%s' % key] if key else [])
            data = parse_json(self.hc(args).stdout)
            if isinstance(data, dict):
                data = data.get('terminals', [])
            out = []
            for row in data or []:
                if not isinstance(row, dict) or row.get('address') is None:
                    continue
                full = self.get(row['address']) or normalise(dict(row))
                for k, v in row.items():
                    full.setdefault(k, v)
                if not isinstance(full.get('foreground'), dict) and isinstance(row.get('agent'), str):
                    full['foreground'] = {'name': row['agent']}
                out.append(full)
            self._terms[key] = out
        return self._terms[key]

    def spaces(self):
        """The window's spaces from `herdr-app ls` ([] when the app does not answer): [{ id, name, folder, machine }]."""
        if self._spaces is None:
            self._spaces = []
            try:
                p = self.app(['ls'], check=False)
            except Fail:
                return self._spaces
            if p.returncode == 0:
                self._spaces = parse_spaces(p.stdout)
        return self._spaces

    def manifest(self):
        if self._manifest is None:
            path = os.path.join(self.home, 'data', 'clankshire', 'build', 'manifest.json')
            try:
                self._manifest = load_built(os.path.dirname(path))
            except ManifestError as e:
                raise Fail('%s (in %s)' % (e, os.path.dirname(path)))
            except (OSError, ValueError):
                raise Fail('kein Build in %s: zuerst tools/clankshire build und install' % path)
        return self._manifest

    def state(self, name):
        try:
            with open(os.path.join(self.home, 'data', 'clankshire', 'state', name), encoding='utf-8') as f:
                v = json.load(f)
            return v if isinstance(v, dict) else {}
        except (OSError, ValueError):
            return {}

    def lang(self):
        return 'de' if self.state('client.json').get('lang') == 'de' else 'en'

    def build_file(self, rel):
        return os.path.join(self.home, 'data', 'clankshire', 'build', rel)

    def forget_terminals(self):
        """Drop what hc ls and hc get gave so far (the next read asks again)."""
        self._terms, self._got = {}, {}

    def remember_tool(self):
        """<home>/data/clankshire/tools.json names this tool, so the mod can start the leader through it (dialog
        "talk to her", ui/dispatch.js). Written only when it changes; a failure is not fatal."""
        d = os.path.join(self.home, 'data', 'clankshire')
        path = os.path.join(d, 'tools.json')
        want = {'format': 1, 'clankshire': CLANKSHIRE, 'python': sys.executable or 'python3'}
        try:
            with open(path, encoding='utf-8') as f:
                if json.load(f) == want:
                    return
        except (OSError, ValueError):
            pass
        try:
            if os.path.isdir(d):
                tmp = path + '.tmp'
                with open(tmp, 'w', encoding='utf-8') as f:
                    json.dump(want, f)
                os.replace(tmp, path)
        except OSError:
            pass


def normalise(t):
    """hc's form of a terminal -> the one of terminals() the rules expect: status the word ("working", "blocked",
    "done", "idle", "error"; hc get gives { app, state }), labels a dict."""
    st = t.get('status')
    if isinstance(st, dict):
        t['report'] = st
        t['status'] = st.get('state') if isinstance(st.get('state'), str) else None
    if not isinstance(t.get('labels'), dict):
        t['labels'] = {}
    return t


def parse_json(text):
    try:
        return json.loads(text) if text and text.strip() else None
    except ValueError:
        return None


def error_text(p):
    raw = (p.stderr or p.stdout or '').strip()
    o = parse_json(raw)
    if isinstance(o, dict):
        e = o.get('error')
        if isinstance(e, dict) and e.get('message'):
            return str(e['message'])
        if isinstance(e, str):
            return e
    return raw.split('\n')[0][:300] or 'Exit %d' % p.returncode


def parse_spaces(text):
    """`herdr-app ls` as a list of spaces. JSON (a list, or { spaces: [...] }) is read as it is."""
    data = parse_json(text)
    if isinstance(data, dict):
        data = data.get('spaces')
    out = []
    for sp in data if isinstance(data, list) else []:
        if isinstance(sp, dict) and sp.get('id') is not None:
            out.append({'id': str(sp['id']), 'name': sp.get('name'), 'folder': sp.get('folder') or sp.get('cwd'),
                        'machine': sp.get('machine')})
    return out


# ---- project: space, theme, map, residents --------------------------------------------------------------------
def caller_terminal(ctx):
    tid = ctx.env.get('HC_TERMINAL_ID') or ''
    return ctx.get(tid) if tid else None


def resolve_space(ctx, arg):
    """The space as { id, name, folder, machine }: --space (id or name), else the calling terminal's."""
    spaces = ctx.spaces()
    if arg:
        for sp in spaces:
            if strip_machine(sp['id']) == strip_machine(arg):
                return sp
        low = str(arg).lower()
        named = [sp for sp in spaces if isinstance(sp.get('name'), str) and sp['name'].lower() == low]
        if len(named) == 1:
            return named[0]
        if len(named) > 1:
            raise Fail('--space %s: mehrere Spaces heißen so, bitte die Kennung angeben (%s)'
                       % (arg, ', '.join(sp['id'] for sp in named)))
        if ctx.terminals(arg):
            return {'id': strip_machine(arg), 'name': None, 'folder': None, 'machine': machine_of(arg)}
        if not spaces:
            # an unknown id would make the app create a new space or tab when it adopts the terminal
            raise Fail('--space %s: die App antwortet nicht (herdr-app ls), der Space ist nicht prüfbar, und hc kennt '
                       'keine Terminals mit dieser Kennung' % arg, 1)
        raise Fail('--space %s: kein Space mit dieser Kennung oder diesem Namen (bekannt: %s)'
                   % (arg, ', '.join('%s (%s)' % (sp['id'], sp.get('name') or '-') for sp in spaces) or 'keine'))
    t = caller_terminal(ctx)
    sid = labels_of(t).get('herdr.space') if t else None
    if not sid:
        raise Fail('kein Space: --space <kennung|name> angeben oder den Befehl aus einem Terminal von Herdr aufrufen '
                   '(HC_TERMINAL_ID%s)' % (' = %s ohne herdr.space' % ctx.env['HC_TERMINAL_ID']
                                           if ctx.env.get('HC_TERMINAL_ID') else ' fehlt'))
    for sp in spaces:
        if strip_machine(sp['id']) == strip_machine(sid):
            return sp
    return {'id': strip_machine(sid), 'name': None, 'folder': None, 'machine': machine_of(sid)}


class Project:
    """Theme, main map, residents and leader of one space, as the mod sees them (systems/agents.js)."""

    def __init__(self, ctx, space):
        self.ctx, self.space = ctx, space
        m = ctx.manifest()
        client, world = ctx.state('client.json'), ctx.state('world.json')
        self.key = project_key(space, client)
        themes = m.get('themes') or {}
        projects = world.get('projects') if isinstance(world.get('projects'), dict) else {}
        p = projects.get(self.key) if isinstance(projects.get(self.key), dict) else {}
        tid = None
        for cand in (p.get('theme'), client.get('theme'), world.get('default_theme'), m.get('default_theme'),
                     m.get('base_theme')) + tuple(themes.keys()):
            if isinstance(cand, str) and cand in themes:
                tid = cand
                break
        if tid is None:
            raise Fail('kein Theme im Build')
        self.theme_id = tid
        self.theme = themes[tid]
        self.chars = self.theme.get('characters') or {}
        maps = self.theme.get('maps') or {}
        main = p.get('map') if p.get('map') in maps else None
        if main is None:
            main = self.theme.get('map_template') if self.theme.get('map_template') in maps else next(iter(maps), None)
        self.map = main
        if isinstance(p.get('residents'), list):
            self.residents = [r for r in p['residents'] if isinstance(r, str)]
        else:
            res = (maps.get(main) or {}).get('residents') if main else None
            self.residents = [r for r in res if isinstance(r, str)] if isinstance(res, list) else []
        self.leader = self.theme.get('leader')
        self.lang = ctx.lang()

    def name_of(self, cid):
        c = self.chars.get(cid) or {}
        n = c.get('name')
        if isinstance(n, dict):
            n = n.get(self.lang) or n.get('en') or next(iter(n.values()), None)
        return n if isinstance(n, str) and n else cid

    def persona(self, cid):
        rel = (self.chars.get(cid) or {}).get('persona')
        return self.ctx.build_file(rel) if isinstance(rel, str) and rel else None

    def cast(self):
        """The project's agents with their characters: (rows, holders, reserved). rows: [{ address, char, role,
        task, state, terminal }] of the live agents; holders: char -> address; reserved: clankshire.char of ended
        terminals (back at their shell)."""
        now = int(time.time() * 1000)
        agents, ended = [], set()
        for t in self.ctx.terminals(self.space['id']):
            if not in_space(t, self.space['id']) or not live(t):
                continue
            lb = labels_of(t)
            if is_agent(t, now):
                agents.append({'address': str(t.get('address')), 'char': lb.get('clankshire.char') or None,
                               'role': lb.get('clankshire.role') or None, 'created': t.get('created_ms'), 't': t})
            elif lb.get('clankshire.char'):
                ended.add(lb['clankshire.char'])
        chosen = assign(agents, self.residents, self.leader, set(self.chars), ended)
        holders = {}
        for a in agents:
            c = chosen.get(a['address'])
            if c:
                holders[c] = a['address']
            a['char'] = c
        return agents, holders, ended

    def roster(self):
        """Every resident (and every other character an agent wears, and the extras) with its state."""
        agents, holders, ended = self.cast()
        by = {a['char']: a for a in agents if a['char']}
        rows = []
        order = list(self.residents)
        if self.leader and self.leader not in order:
            order.insert(0, self.leader)
        for a in agents:
            if a['char'] and a['char'] not in order:
                order.append(a['char'])
        for cid in order:
            a = by.get(cid)
            t = a['t'] if a else None
            lb = labels_of(t) if t else {}
            rows.append({
                'char': cid, 'name': self.name_of(cid), 'resident': cid in self.residents,
                'leader': cid == self.leader, 'role': lb.get('clankshire.role') if t else None,
                'state': agent_state(t) if t else 'free', 'status': t.get('status') if t else None,
                'task': lb.get('clankshire.task') if t else None, 'activity': lb.get('clankshire.act') if t else None,
                'terminal': a['address'] if a else None, 'reserved': cid in ended and not t,
            })
        for a in agents:
            if a['char'] is None:
                t = a['t']
                lb = labels_of(t)
                rows.append({'char': None, 'name': None, 'resident': False, 'leader': False,
                             'role': lb.get('clankshire.role'), 'state': agent_state(t), 'status': t.get('status'),
                             'task': lb.get('clankshire.task'), 'activity': lb.get('clankshire.act'),
                             'terminal': a['address'], 'reserved': False})
        return rows

    def folder(self):
        if self.space.get('folder'):
            return self.space['folder']
        for t in sorted((t for t in self.ctx.terminals(self.space['id']) if in_space(t, self.space['id']) and live(t)),
                        key=lambda t: terminal_number(t.get('address'))):
            if t.get('cwd'):
                return t['cwd']
        return os.getcwd()


# ---- dispatch -------------------------------------------------------------------------------------------------
def new_tab_id(char):
    return 'clankshire-%s-%s' % (re.sub(r'[^a-z0-9]', '', str(char).lower())[:12] or 'agent', secrets.token_hex(3))


def run_argv(o):
    """The hc run command (Spec 03 section 9). o: { space, tab, char, title, cwd, outlive, persona, name, mode, model,
    task, keep, role, no_parent, extra_claude, labels }."""
    a = ['hc', 'run', '--bg', '--json']
    if o.get('keep'):
        a.append('--keep')
    if o.get('no_parent'):
        a.append('--no-parent')
    a += ['--label', 'herdr.space=%s' % strip_machine(o['space']), '--label', 'herdr.tab=%s' % o['tab'],
          '--label', 'herdr.seen=0', '--label', 'clankshire.char=%s' % o['char'], '--label', 'clankshire.task=%s' % o['title']]
    if o.get('role'):
        a += ['--label', 'clankshire.role=%s' % o['role']]
    for k, v in (o.get('labels') or {}).items():
        a += ['--label', '%s=%s' % (k, v)]
    a += ['--cwd', o['cwd']]
    if o.get('outlive'):
        a.append('--outlive-parent')
    a += ['--', 'claude']
    if o.get('persona'):
        a += ['--append-system-prompt-file', o['persona']]
    a += list(o.get('extra_claude') or [])        # before -n: a variadic option (--allowedTools) ends at the next one
    a += ['-n', o['name']]
    if o.get('mode'):
        a += ['--permission-mode', o['mode']]
    if o.get('model'):
        a += ['--model', o['model']]
    if o.get('task'):
        a += ['--', o['task']]                  # '--': a task starting with '-' is the prompt, never an option
    return a


def rename_argv(tab, title):
    return ['herdr-app', 'do', 'tab.rename', json.dumps({'id': tab, 'name': title}, ensure_ascii=False)]


def start(ctx, o, dry=False):
    """Runs hc run and the tab name: -> { address, tab, argv, rename } (address None on a dry run)."""
    argv, ren = run_argv(o), rename_argv(o['tab'], o['title'])
    out = {'address': None, 'tab': o['tab'], 'argv': argv, 'rename': ren}
    if dry:
        return out
    p = ctx.run(argv)
    data = parse_json(p.stdout) or {}
    addr = data.get('address') or data.get('terminal')
    if not addr:
        raise Fail('hc run gab keine Adresse zurück: %s' % (p.stdout.strip()[:200] or '(leer)'), 1)
    out['address'] = str(addr)
    # the app adopts the new terminal (and its tab) a moment later: "no tab" until then
    deadline = time.time() + RENAME_WAIT_S
    while True:
        r = ctx.run(ren, check=False)
        if r.returncode == 0 or 'no tab' not in error_text(r) or time.time() >= deadline:
            break
        time.sleep(0.25)
    out['renamed'] = r.returncode == 0
    if r.returncode != 0:
        out['rename_error'] = error_text(r)
    return out


def default_folder(ctx, pr):
    """Without --cwd: the leader's own folder when she calls (she was started in the user's project), else the
    space's folder."""
    t = caller_terminal(ctx)
    if t and labels_of(t).get('clankshire.role') == 'orchestrator' and in_space(t, pr.space['id']) and t.get('cwd'):
        return t['cwd']
    return pr.folder()


def leader_model(ctx):
    """The model the leader gives her characters (label clankshire.dispatch_model, clankshire leader start --dispatch-model),
    when she calls without --model; else None."""
    t = caller_terminal(ctx)
    lb = labels_of(t) if t else {}
    return lb.get('clankshire.dispatch_model') or None if lb.get('clankshire.role') == 'orchestrator' else None


def caller_is_orchestrator(ctx):
    t = caller_terminal(ctx)
    return bool(t and labels_of(t).get('clankshire.role') == 'orchestrator')


def cmd(args):
    ctx = Context()
    try:
        return dispatch(ctx, args)
    except Fail as e:
        print('clankshire dispatch: %s' % e, file=sys.stderr)
        return e.code


def dispatch(ctx, args):
    task = args.task
    if task is None or not task.strip():
        raise Fail('--task fehlt oder ist leer')
    space = resolve_space(ctx, args.space)
    pr = Project(ctx, space)
    agents, holders, ended = pr.cast()
    want = args.char
    if want == 'next':
        free = [c for c in free_residents(pr.residents, pr.leader, holders, ended) if c in pr.chars]
        if not free:
            raise Fail('kein freier Bewohner im Projekt %s (alle %d arbeiten); eine Figur mit --char wählen oder warten'
                       % (space.get('name') or space['id'], len([r for r in pr.residents if r != pr.leader])))
        char = free[0]
    else:
        char = want
        if char not in pr.chars:
            raise Fail('--char %s: keine Figur im Theme %s (Bewohner: %s)'
                       % (char, pr.theme_id, ', '.join(r for r in pr.residents if r != pr.leader) or 'keine'))
        if char == pr.leader:
            raise Fail('--char %s ist die Leitung des Projekts: clankshire leader start' % char)
        if char in holders:
            raise Fail('%s arbeitet schon (Terminal %s): eine freie Figur wählen (clankshire roster)'
                       % (pr.name_of(char), holders[char]))
    title = task_name(args.title if args.title and args.title.strip() else task)
    if args.mode not in MODES:
        raise Fail('--mode %s: erlaubt sind %s' % (args.mode, ', '.join(MODES)))
    o = {
        'space': space['id'], 'tab': new_tab_id(char), 'char': char, 'title': title,
        'cwd': os.path.abspath(os.path.expanduser(args.cwd)) if args.cwd else default_folder(ctx, pr),
        'outlive': bool(args.outlive_parent) or caller_is_orchestrator(ctx),
        'persona': pr.persona(char), 'name': pr.name_of(char), 'mode': MODES[args.mode],
        'model': args.model or leader_model(ctx),
        'task': task,
    }
    if not args.dry_run:
        ctx.remember_tool()
    r = start(ctx, o, dry=args.dry_run)
    info = {'address': r['address'], 'tab': r['tab'], 'space': space['id'], 'project': pr.key, 'char': char,
            'name': o['name'], 'title': title, 'cwd': o['cwd'], 'mode': args.mode, 'model': o['model'],
            'outlive_parent': o['outlive'], 'argv': r['argv'], 'rename': r['rename'], 'dry_run': bool(args.dry_run)}
    if r.get('rename_error'):
        info['rename_error'] = r['rename_error']
    if args.json:
        print(json.dumps(info, ensure_ascii=False))
    elif args.dry_run:
        print(shlex.join(r['argv']))
        print(shlex.join(r['rename']))
    else:
        print(r['address'])
        if r.get('rename_error'):
            print('clankshire dispatch: Tab nicht benannt: %s' % r['rename_error'], file=sys.stderr)
    return 0


def register(sub):
    p = sub.add_parser('dispatch', help='einen Agenten als Figur losschicken (Spec 03 §9)')
    p.add_argument('--char', required=True, help='Kennung der Figur oder "next" (nächster freier Bewohner)')
    p.add_argument('--task', required=True, help='der vollständige Auftrag (erste Nachricht an den Agenten)')
    p.add_argument('--title', help='kurzer Aufgabenname fürs Namensschild (Standard: erste Zeile der Aufgabe)')
    p.add_argument('--space', help='Kennung oder Name des Spaces (Standard: der Space des aufrufenden Terminals)')
    p.add_argument('--cwd', help='Ordner (Standard: der Ordner des Spaces)')
    p.add_argument('--mode', default='normal', choices=list(MODES), help='normal, plan oder accept-edits')
    p.add_argument('--model', help='Modell für claude (zum Beispiel haiku)')
    p.add_argument('--outlive-parent', action='store_true', help='weiterlaufen, wenn das aufrufende Programm endet')
    p.add_argument('--json', action='store_true', help='Ergebnis als JSON')
    p.add_argument('--dry-run', action='store_true', help='nur den Befehl zeigen')
    p.set_defaults(func=cmd)
