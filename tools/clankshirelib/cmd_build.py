"""clankshire build [--scales 2,3] [--frames] [--out build]: bakes the content (Spec 01 section 7)."""
import os
import sys

import cli
from manifest import BuildError, MOD_READ_LIMIT, build


def run(args):
    out = os.path.abspath(args.out) if args.out else cli.build_dir()
    try:
        r = build(cli.content_dir(), out, cli.parse_scales(args.scales), force=args.force, log=lambda s: print(s, file=sys.stderr))
    except BuildError as e:
        for i in e.issues:
            print(i)
        print('Build abgebrochen: %d Fehler' % len(e.issues))
        return 1
    for rel, size in r['files']:
        print('  %-40s %8d Bytes (%2d %% der Lesegrenze)' % (rel, size, size * 100 // MOD_READ_LIMIT))
    for w in r['warnings']:
        print(w)
    print('Build fertig: %d neu gebacken, %d unverändert -> %s' % (len(r['baked']), len(r['reused']), os.path.join(out, 'manifest.json')))
    return 0


def register(sub):
    p = sub.add_parser('build', help='backt die Inhalte nach build/')
    p.add_argument('--scales', default='2,3', help='Vergrößerungsstufen (Standard 2,3)')
    p.add_argument('--frames', action='store_true', help='ohne Wirkung (Einzelbilder je Frame entfallen, plan/FACTS.md)')
    p.add_argument('--out', help='Ausgabeordner (Standard build/)')
    p.add_argument('--force', action='store_true', help='alles neu backen')
    p.set_defaults(func=run)
