"""clankshire roster [--space <id|name>] [--json]: the project's characters with their state (package C1).

One row per resident of the project map (the leader first), then every other character an agent of the space wears
and the extra figures (agents beyond the residents): state free | working | waiting | done | starting, the agent's
task (clankshire.task), activity (clankshire.act) and terminal. The assignment follows Spec 03 section 4 like the mod
(cmd_dispatch.assign), so "free" here is free in the world too. The basis for the leader (clankshire dispatch --char next).
`free` (JSON) lists the free residents in the order --char next takes them (cmd_dispatch.free_residents: reserved
ones, the clankshire.char of a shell whose claude ended, last). The text form prints the states in German (frei, arbeitet,
wartet, fertig, startet), the JSON the English keys. Like dispatch and leader it writes <home>/data/clankshire/tools.json
(Context.remember_tool), so the mod finds tools/clankshire.
"""
import json
import sys

from cmd_dispatch import Context, Fail, Project, free_residents, resolve_space

WORDS = {'free': 'frei', 'working': 'arbeitet', 'waiting': 'wartet', 'done': 'fertig', 'starting': 'startet'}


def roster(ctx, space_arg):
    space = resolve_space(ctx, space_arg)
    pr = Project(ctx, space)
    rows = pr.roster()
    holders = {r['char']: r['terminal'] for r in rows if r['char'] and r['terminal']}
    reserved = {r['char'] for r in rows if r['reserved']}
    # the order `clankshire dispatch --char next` takes them: reserved residents (a shell with their name) last
    free = [c for c in free_residents(pr.residents, pr.leader, holders, reserved) if c in pr.chars]
    return {'space': space['id'], 'space_name': space.get('name'), 'project': pr.key, 'theme': pr.theme_id,
            'map': pr.map, 'leader': pr.leader, 'free': free, 'characters': rows}


def text(info):
    out = ['Projekt %s (%s), Theme %s, Karte %s: %d frei' % (info['space_name'] or info['space'], info['space'],
                                                            info['theme'], info['map'], len(info['free']))]
    for r in info['characters']:
        who = r['name'] or '(Zusatzfigur)'
        mark = ' [Leitung]' if r['leader'] else ('' if r['resident'] else ' [Gast]')
        line = '  %-10s %-12s %-9s' % (r['char'] or '-', who + mark, WORDS.get(r['state'], r['state']))
        if r['terminal']:
            line += ' %s' % r['terminal']
        if r['task']:
            line += '  %s' % r['task']
        if r['reserved']:
            line += '  (reserviert: Shell mit ihrem Namen)'
        out.append(line.rstrip())
    return '\n'.join(out)


def cmd(args):
    ctx = Context()
    try:
        info = roster(ctx, args.space)
        ctx.remember_tool()
    except Fail as e:
        print('clankshire roster: %s' % e, file=sys.stderr)
        return e.code
    print(json.dumps(info, ensure_ascii=False) if args.json else text(info))
    return 0


def register(sub):
    p = sub.add_parser('roster', help='Bewohner des Projekts mit Zustand, Aufgabe und Terminal')
    p.add_argument('--space', help='Kennung oder Name des Spaces (Standard: der Space des aufrufenden Terminals)')
    p.add_argument('--json', action='store_true', help='Ergebnis als JSON')
    p.set_defaults(func=cmd)
