"""clankshire stats [--range today|7d|all] [--json] [--update]: the statistics of the characters and projects (Spec 04
section 13, package E3).

    clankshire stats [--range today|7d|all] [--json] [--update] [--state-dir <dir>] [--terms <json>]
                 [--log block|unblock --terminal <t> [--char <id>] [--project <key>] [--kind <kind>]]

The state folder is --state-dir, else CLANKSHIRE_STATE_DIR, else ~/.local/state/clankshire (the hook's). Without --update the
table comes from stats.json as it is; --update first reads the new lines of events.jsonl (statslib.update) and writes
stats.json. Who a terminal belongs to: --terms {"<terminal>": {"char", "project", "name"?}} (the mod hands over its
assignment), else - only with HC_SESSION set, never against a core nobody named - the clankshire.char and herdr.space
labels of the live terminals from hc (project key as the mod builds it, Spec 05 section 2, from client.json
shared_core of HERDR_APP_HOME). --log appends one blockade line (block or unblock, systems/stats.js) to events.jsonl
first; the mod writes its blockades only through this. --json prints {"range", "today", "updated", "chars",
"projects", "levels", "names", "bad", "lines"}; the text form a German table (Figur, Stufe, Punkte, Runden,
Arbeitszeit, Wartezeit; then the projects). Exit codes: 0 done, 1 the log line or stats.json could not be written
(the message on stderr; the mod shows it), 2 wrong input. The assignment from hc carries "since" = the terminal's
created_ms (statslib: an event counts for the character the terminal had then).
"""
import json
import os
import sys
import time

import statslib

RANGE_WORDS = {'today': 'heute', '7d': '7 Tage', 'all': 'gesamt'}


def hc_terms(env=None):
    """{terminal: {char, project, name}} of the live terminals with clankshire.char, from hc; {} when hc is not there or
    no HC_SESSION is set."""
    e = os.environ if env is None else env
    if not e.get('HC_SESSION'):
        return {}
    try:
        from cmd_dispatch import Context, Fail, labels_of, live, project_key, strip_machine
    except ImportError:
        return {}
    ctx = Context(e)
    try:
        terms = ctx.terminals()
        spaces = {strip_machine(s['id']): s for s in ctx.spaces()}
    except Fail:
        return {}
    client = ctx.state('client.json')
    out = {}
    for t in terms:
        lb = labels_of(t)
        sp = lb.get('herdr.space')
        if not live(t) or not lb.get('clankshire.char') or not sp or t.get('address') is None:
            continue
        space = spaces.get(strip_machine(sp)) or {'id': sp}
        info = {'char': lb['clankshire.char'], 'project': project_key(space, client), 'name': space.get('name')}
        if statslib.is_int(t.get('created_ms')):
            info['since'] = t['created_ms']
        out[strip_machine(t['address'])] = info
    return out


def duration(ms):
    m = int(ms) // 60000
    return '%d:%02d' % (m // 60, m % 60)


def text(res, rng):
    part = (res.get('ranges') or {}).get(rng) or {'chars': {}, 'projects': {}}
    levels = res.get('levels') or {}
    names = (res.get('names') or {}).get('projects') or {}
    out = ['Chronik (%s), Stand %s' % (RANGE_WORDS.get(rng, rng),
                                       time.strftime('%Y-%m-%d %H:%M', time.localtime((res.get('updated') or 0) / 1000)))]
    head = '  %-14s %5s %6s %6s %11s %10s' % ('Figur', 'Stufe', 'Punkte', 'Runden', 'Arbeitszeit', 'Wartezeit')
    out.append(head)
    chars = part.get('chars') or {}
    if not chars:
        out.append('  (noch nichts)')
    for c in sorted(chars, key=lambda k: (-chars[k]['xp'], k)):
        r = chars[c]
        lv = (levels.get(c) or {}).get('level', 0)
        out.append('  %-14s %5d %6d %6d %11s %10s' % (c, lv, r['xp'], r['rounds'], duration(r['work_ms']),
                                                    duration(r['wait_ms'])))
    out.append('  %-30s %6s %6s %11s %10s' % ('Projekt', 'Punkte', 'Runden', 'Arbeitszeit', 'Wartezeit'))
    projects = part.get('projects') or {}
    if not projects:
        out.append('  (noch nichts)')
    for p in sorted(projects, key=lambda k: (-projects[k]['xp'], k)):
        r = projects[p]
        label = ('%s (%s)' % (names[p], p)) if names.get(p) else p
        out.append('  %-30s %6d %6d %11s %10s' % (label[:30], r['xp'], r['rounds'], duration(r['work_ms']),
                                                  duration(r['wait_ms'])))
    if res.get('bad'):
        out.append('  %d kaputte Zeilen im Protokoll übersprungen' % res['bad'])
    return '\n'.join(out)


def cmd(args):
    folder = args.state_dir or statslib.state_dir()
    terms = None
    if args.terms:
        try:
            terms = json.loads(args.terms)
        except ValueError:
            terms = None
        if not isinstance(terms, dict):
            print('clankshire stats: --terms erwartet ein JSON-Objekt {"<terminal>": {"char", "project"}}', file=sys.stderr)
            return 2
    failed = False
    if args.log:
        if not args.terminal:
            print('clankshire stats: --log braucht --terminal', file=sys.stderr)
            return 2
        line = {'ts': int(time.time() * 1000), 'terminal': args.terminal, 'event': args.log,
                'hcs': statslib.clean_hcs(os.environ.get('HC_SESSION') or 'default')}
        for k in ('char', 'project', 'kind'):
            v = getattr(args, k)
            if v:
                line[k] = v
        try:
            if not statslib.append_event(folder, line):
                print('clankshire stats: %s ist keine gewöhnliche Datei' % os.path.join(folder, 'events.jsonl'),
                      file=sys.stderr)
                failed = True
        except OSError as e:
            print('clankshire stats: %s' % e, file=sys.stderr)
            failed = True
    if args.update:
        if terms is None and not args.log:
            terms = hc_terms()
        try:
            res = statslib.update(folder, terms)
        except OSError as e:
            print('clankshire stats: %s' % e, file=sys.stderr)
            failed = True
            res = statslib.read_result(folder)
    else:
        res = statslib.read_result(folder)
    if args.quiet:
        return 1 if failed else 0
    if args.json:
        part = (res.get('ranges') or {}).get(args.range) or {'chars': {}, 'projects': {}}
        print(json.dumps({'range': args.range, 'today': res.get('today'), 'updated': res.get('updated'),
                          'chars': part.get('chars') or {}, 'projects': part.get('projects') or {},
                          'levels': res.get('levels') or {}, 'names': res.get('names') or {},
                          'bad': res.get('bad', 0), 'lines': res.get('lines', 0)}, ensure_ascii=False))
    else:
        print(text(res, args.range))
    return 1 if failed else 0


def register(sub):
    p = sub.add_parser('stats', help='Chronik: Stufen, Runden, Arbeits- und Wartezeit je Figur und Projekt')
    p.add_argument('--range', choices=statslib.RANGES, default='today', help='Zeitraum (Standard: today)')
    p.add_argument('--json', action='store_true', help='Ergebnis als JSON')
    p.add_argument('--update', action='store_true', help='zuerst neue Zeilen des Protokolls einlesen')
    p.add_argument('--state-dir', help='Zustandsordner (Standard: CLANKSHIRE_STATE_DIR, sonst ~/.local/state/clankshire)')
    p.add_argument('--terms', help='Zuordnung Terminal -> Figur und Projekt als JSON (vom Mod)')
    p.add_argument('--log', choices=('block', 'unblock'), help='eine Blockade-Zeile ins Protokoll schreiben')
    p.add_argument('--terminal', help='Terminal der Blockade-Zeile')
    p.add_argument('--char', help='Figur der Blockade-Zeile')
    p.add_argument('--project', help='Projekt der Blockade-Zeile')
    p.add_argument('--kind', help='Art der Blockade (permission, question, auth)')
    p.add_argument('--quiet', action='store_true', help='nichts ausgeben')
    p.set_defaults(func=cmd)
