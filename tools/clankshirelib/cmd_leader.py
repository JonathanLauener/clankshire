"""clankshire leader start|status|stop [--space <id|name>]: the project's orchestrator agent (package C1).

start  starts the leader (the theme's `leader` character) as a lasting agent of the space: `hc run --bg --json
       --keep --no-parent` with the labels of clankshire dispatch plus clankshire.role=orchestrator, in the space's folder
       (the user's project, not clankshire). At most one per project: a second start is refused (exit 1), unless
       --ensure (then the running one's address is printed, exit 0; the mod uses that for "talk"). With --ensure and
       --task while she runs, the task goes to her with `hc send <address> <task>` (refused while she waits for a
       decision: exit 1 with hc's message). The check and the start run under an exclusive lock
       (<home>/data/clankshire/leader/<project>.lock, fcntl.flock), so two overlapping starts never make two leaders.
status prints whether she runs (terminal, state); --json for scripts.
stop   ends her terminal (hc kill). The characters she sent off keep working (--outlive-parent).

Her appended system prompt is a file the command writes to <home>/data/clankshire/leader/<project>.md (the project key
with every character outside [A-Za-z0-9_.-] as "_": local:sp1 -> local_sp1.md):
  1. the persona.md of the character theme.leader (from the installed bake),
  2. orchestrator.md of the theme chain, if one theme has it (content/themes/<id>/orchestrator.md, the theme's own
     before inherited ones; Spec 01 section 5): the leader's tone in this theme, without a name,
  3. ROLE below (engine text, theme neutral) and the skill skills/clankshire-orchestrator/SKILL.md with the absolute
     path of tools/clankshire and the space id filled in. A skill folder of this repository is not visible to her: she
     runs in the user's project folder, so everything she needs is in this prompt.
She may run tools/clankshire roster/dispatch and read-only hc commands without asking (--allowedTools).
--dispatch-model <m> puts the label clankshire.dispatch_model=<m> on her terminal: clankshire dispatch called by her without
--model starts the character with that model.
"""
import contextlib
import fcntl
import json
import os
import re
import shlex
import sys

from clankshirelib import ROOT
from cmd_dispatch import (
    CLANKSHIRE, Context, Fail, Project, error_text, is_agent, in_space, labels_of, live, new_tab_id, resolve_space, start,
    terminal_number,
)

SKILL = os.path.join(ROOT, 'skills', 'clankshire-orchestrator', 'SKILL.md')
CONTENT = os.path.join(ROOT, 'content')
READ_ONLY_HC = ['hc ls', 'hc get', 'hc read', 'hc wait']

ROLE = """# Your role: leader of this project (Clankshire)

You are the orchestrator of this project in Clankshire, a walkable pixel world in which every coding agent is a
character. The user talks to you when work should be split up and handed out. You do not write code and you do not
change files yourself: you split the work, send free characters off with complete tasks, follow their progress and
sum up the results for the user. Your persona above colours only your tone; it never makes you less thorough, less
careful or less complete.

Command for this project (use exactly this absolute path; it is allowed without asking):
  CLANKSHIRE = {clankshire}
  SPACE  = {space}   ({space_name}; folder {folder})
"""


def safe_name(s):
    return re.sub(r'[^A-Za-z0-9_.-]', '_', str(s))[:120] or '_'


def theme_chain(pr):
    chain = pr.theme.get('chain')
    return [t for t in chain if isinstance(t, str)] if isinstance(chain, list) and chain else [pr.theme_id]


def orchestrator_file(ctx, pr):
    """orchestrator.md of the nearest theme in the chain that has one (installed bake first, then the content), or
    None. An empty file counts: it stops the inheritance."""
    for tid in theme_chain(pr):
        for base in (ctx.build_file(os.path.join('themes', tid)), os.path.join(CONTENT, 'themes', tid)):
            p = os.path.join(base, 'orchestrator.md')
            if os.path.isfile(p):
                return p
    return None


def skill_body():
    with open(SKILL, encoding='utf-8') as f:
        text = f.read()
    if text.startswith('---'):
        end = text.find('\n---', 3)
        if end >= 0:
            text = text[end + 4:]
    return text.strip() + '\n'


def read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return ''


def prompt_text(ctx, pr, folder):
    parts = []
    persona = pr.persona(pr.leader)
    if persona:
        t = read(persona)
        if t:
            parts.append(t)
    orch = orchestrator_file(ctx, pr)
    if orch:
        t = read(orch)
        if t:
            parts.append(t)
    space = pr.space
    parts.append(ROLE.format(clankshire=CLANKSHIRE, space=space['id'], space_name=space.get('name') or space['id'],
                             folder=folder).strip())
    parts.append(skill_body().replace('$CLANKSHIRE', CLANKSHIRE).replace('$SPACE', space['id']).strip())
    return '\n\n'.join(parts) + '\n'


def write_prompt(ctx, pr, folder):
    d = os.path.join(ctx.home, 'data', 'clankshire', 'leader')
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, safe_name(pr.key) + '.md')
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(prompt_text(ctx, pr, folder))
    os.replace(tmp, path)
    return path


def allowed_tools():
    return ','.join(['Bash(%s roster:*)' % CLANKSHIRE, 'Bash(%s dispatch:*)' % CLANKSHIRE]
                    + ['Bash(%s:*)' % c for c in READ_ONLY_HC])


def running(ctx, pr):
    """The leader's live terminals of this space (clankshire.role=orchestrator), lowest number first."""
    out = [t for t in ctx.terminals(pr.space['id']) if in_space(t, pr.space['id']) and live(t) and is_agent(t)
           and labels_of(t).get('clankshire.role') == 'orchestrator']
    return sorted(out, key=lambda t: terminal_number(t.get('address')))


def role_title(pr):
    """clankshire.task of the leader: her role in the user's language from the theme (stil-neutral), else her name."""
    role = (pr.chars.get(pr.leader) or {}).get('role')
    if isinstance(role, dict):
        role = role.get(pr.lang) or role.get('en')
    return role if isinstance(role, str) and role else pr.name_of(pr.leader)


@contextlib.contextmanager
def project_lock(ctx, pr):
    """An exclusive lock per project around the check and the start (blocks until the other start is through)."""
    d = os.path.join(ctx.home, 'data', 'clankshire', 'leader')
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, safe_name(pr.key) + '.lock'), 'a') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def leader_start(ctx, args):
    space = resolve_space(ctx, args.space)
    pr = Project(ctx, space)
    if not pr.leader or pr.leader not in pr.chars:
        raise Fail('das Theme %s hat keine Anführer-Figur (theme.leader)' % pr.theme_id)
    if args.dry_run:
        return start_unlocked(ctx, args, space, pr)
    with project_lock(ctx, pr):
        ctx.forget_terminals()                  # what an earlier call read may be older than the other start
        return start_unlocked(ctx, args, space, pr)


def start_unlocked(ctx, args, space, pr):
    now = running(ctx, pr)
    if now:
        addr = str(now[0].get('address'))
        if args.ensure:
            out = {'address': addr, 'already': True, 'char': pr.leader, 'name': pr.name_of(pr.leader),
                   'space': space['id'], 'project': pr.key, 'sent': False}
            if args.task and args.task.strip() and not args.dry_run:
                p = ctx.hc(['send', addr, args.task], check=False)
                if p.returncode != 0:
                    raise Fail('die Leitung läuft schon (Terminal %s), die Nachricht kam nicht an: %s'
                               % (addr, error_text(p)), 1)
                out['sent'] = True
            return out
        raise Fail('die Leitung läuft schon in diesem Projekt (Terminal %s); höchstens eine je Projekt' % addr, 1)
    folder = os.path.abspath(os.path.expanduser(args.cwd)) if args.cwd else pr.folder()
    o = {
        'space': space['id'], 'tab': new_tab_id(pr.leader), 'char': pr.leader, 'title': role_title(pr),
        'cwd': folder, 'keep': True, 'no_parent': True, 'role': 'orchestrator', 'name': pr.name_of(pr.leader),
        'model': args.model, 'task': args.task or None, 'extra_claude': ['--allowedTools', allowed_tools()],
        'labels': {'clankshire.dispatch_model': args.dispatch_model} if args.dispatch_model else None,
    }
    if args.dry_run:
        o['persona'] = os.path.join(ctx.home, 'data', 'clankshire', 'leader', safe_name(pr.key) + '.md')
    else:
        o['persona'] = write_prompt(ctx, pr, folder)
    r = start(ctx, o, dry=args.dry_run)
    out = {'address': r['address'], 'already': False, 'char': pr.leader, 'name': o['name'], 'space': space['id'],
           'project': pr.key, 'tab': r['tab'], 'prompt': o['persona'], 'argv': r['argv'], 'rename': r['rename']}
    if r.get('rename_error'):
        out['rename_error'] = r['rename_error']
    return out


def leader_status(ctx, args):
    space = resolve_space(ctx, args.space)
    pr = Project(ctx, space)
    now = running(ctx, pr)
    t = now[0] if now else None
    return {'running': bool(t), 'address': str(t.get('address')) if t else None,
            'status': t.get('status') if t else None, 'char': pr.leader, 'name': pr.name_of(pr.leader),
            'space': space['id'], 'project': pr.key, 'extra': [str(x.get('address')) for x in now[1:]]}


def leader_stop(ctx, args):
    info = leader_status(ctx, args)
    if not info['running']:
        raise Fail('die Leitung läuft nicht in diesem Projekt', 1)
    for addr in [info['address']] + info['extra']:
        ctx.hc(['kill', addr])
    info['stopped'] = [info['address']] + info['extra']
    return info


def cmd(args):
    ctx = Context()
    try:
        if not getattr(args, 'dry_run', False):
            ctx.remember_tool()
        if args.action == 'start':
            info = leader_start(ctx, args)
            text = info['address'] if info.get('already') or not args.dry_run else shlex.join(info['argv']) + '\n' + shlex.join(info['rename'])
        elif args.action == 'status':
            info = leader_status(ctx, args)
            text = ('%s läuft: %s (%s)' % (info['name'], info['address'], info['status'] or 'startet')
                    if info['running'] else '%s läuft nicht' % info['name'])
        else:
            info = leader_stop(ctx, args)
            text = 'beendet: %s' % ', '.join(info['stopped'])
    except Fail as e:
        print('clankshire leader: %s' % e, file=sys.stderr)
        return e.code
    print(json.dumps(info, ensure_ascii=False) if args.json else text)
    return 0


def register(sub):
    p = sub.add_parser('leader', help='Leitung (Orchestrator-Agent) des Projekts starten, prüfen, beenden')
    p.add_argument('action', choices=['start', 'status', 'stop'])
    p.add_argument('--space', help='Kennung oder Name des Spaces (Standard: der Space des aufrufenden Terminals)')
    p.add_argument('--cwd', help='Ordner (Standard: der Ordner des Spaces, das Projekt des Nutzers)')
    p.add_argument('--model', help='Modell für claude (zum Beispiel haiku)')
    p.add_argument('--dispatch-model', help='Modell der Figuren, die sie losschickt, wenn sie keins nennt '
                   '(Label clankshire.dispatch_model)')
    p.add_argument('--task', help='erste Nachricht an die Leitung (Standard: keine, sie wartet); mit --ensure, wenn sie '
                   'schon läuft: mit hc send zugestellt')
    p.add_argument('--ensure', action='store_true', help='start: läuft sie schon, nur ihre Adresse ausgeben')
    p.add_argument('--json', action='store_true', help='Ergebnis als JSON')
    p.add_argument('--dry-run', action='store_true', help='start: nur den Befehl zeigen')
    p.set_defaults(func=cmd)
