"""clankshire validate [pfad]: checks every theme (Spec 01 section 9). One line per finding (file, field, problem and, after
the arrow, how to fix it), exit code 1 on errors. With a path only the findings inside that folder are shown; errors
elsewhere are counted in the last line and still give exit code 1 (build would stop on them). A path that does not
exist or is not inside content/ is an error."""
import os

import cli
from check import validate


def run(args):
    root = cli.content_dir()
    sel = os.path.abspath(args.path) if args.path else None
    if sel and sel != root:
        inside = os.path.commonpath([sel, root]) == root
        if not os.path.exists(sel) or not inside:
            what = 'gibt es nicht' if not os.path.exists(sel) else 'liegt nicht unter %s' % os.path.relpath(root)
            print('FEHLER %s: Pfad %s → einen Ordner unter content/ nennen, z. B. content/themes/<id> '
                  '(ohne Pfad prüft validate alles)' % (args.path, what))
            return 1
    _, issues = validate(root)
    shown, hidden = issues, []
    if sel and sel != root:
        rels = os.path.normpath(os.path.relpath(sel, os.path.dirname(root)))

        def mine(i):
            w = os.path.normpath(i.where)
            return w == rels or w.startswith(rels + os.sep)
        shown = [i for i in issues if mine(i)]
        hidden = [i for i in issues if not mine(i) and i.level == 'error']
    errors = [i for i in shown if i.level == 'error']
    for i in shown:
        print(i)
    if hidden:
        print('dazu %d Fehler außerhalb von %s (tools/clankshire validate ohne Pfad zeigt sie; build bricht daran ab)'
              % (len(hidden), args.path))
    if errors or hidden:
        print('%d Fehler, %d Warnungen' % (len(errors) + len(hidden), len(shown) - len(errors)))
        return 1
    print('Inhalte in Ordnung (%d Warnungen)' % len(shown))
    return 0


def register(sub):
    p = sub.add_parser('validate', help='prüft alle Themes')
    p.add_argument('path', nargs='?', help='nur Meldungen für diesen Ordner anzeigen, z. B. content/themes/<id> (Standard: alles)')
    p.set_defaults(func=run)
