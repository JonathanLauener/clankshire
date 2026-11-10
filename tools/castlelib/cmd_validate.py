"""castle validate [pfad]: checks all content (Spec 01 section 9). One line per finding, exit code 1 on errors."""
import os

import cli
from check import validate


def run(args):
    root = cli.content_dir()
    _, issues = validate(root)
    sel = os.path.abspath(args.path) if args.path else None
    if sel and sel != root:
        rels = os.path.relpath(sel, os.path.dirname(root))
        issues = [i for i in issues if os.path.normpath(i.where).startswith(os.path.normpath(rels))]
    errors = [i for i in issues if i.level == 'error']
    for i in issues:
        print(i)
    if errors:
        print('%d Fehler, %d Warnungen' % (len(errors), len(issues) - len(errors)))
        return 1
    print('Inhalte in Ordnung (%d Warnungen)' % len(issues))
    return 0


def register(sub):
    p = sub.add_parser('validate', help='prüft alle Inhalte')
    p.add_argument('path', nargs='?', help='nur Meldungen für diesen Ordner anzeigen (Standard: alles)')
    p.set_defaults(func=run)
