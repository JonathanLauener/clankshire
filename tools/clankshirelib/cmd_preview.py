"""clankshire preview character|map <id> -o <png> [--theme <id>] [--night] [--figures] [--collision] [--areas]:
pictures for humans. A character sheet shows every slot and direction and, below, the close-up slots; a map shows
ground, props and front, optionally the dialog areas. Without --theme the default theme (content/defaults.json) is
used, else the first theme that has the id. Agents check content with `clankshire validate`, not with these pictures.
View with: imv -u nearest_neighbour <png>"""
import os

import cli
from formats import Content


def run(args):
    import preview
    c = Content(cli.content_dir())
    if args.theme and args.theme not in c.themes:
        print('Theme "%s" gibt es nicht (content/themes/)' % args.theme)
        return 1
    view, pkg = c.find(args.what, args.id, args.theme)
    if pkg is not None and args.theme and view.tid != args.theme:
        view, pkg = None, None                       # asked for one theme: only that theme (with what it inherits)
    if pkg is None:
        where = 'content/themes/%s/%s/' % (args.theme or '*', 'characters' if args.what == 'character' else 'maps')
        print('%s "%s" gibt es nicht (%s)' % ('Figur' if args.what == 'character' else 'Karte', args.id, where))
        return 1
    if args.what == 'character':
        img = preview.character_sheet(view, args.id, args.scale or 3)
    else:
        img = preview.map_picture(view, args.id, args.night, args.figures, args.collision, args.scale or 1, args.areas)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    img.save(args.out)
    print('%s (%dx%d, Theme %s, aus %s)' % (args.out, img.w, img.h, view.tid, pkg['theme']))
    return 0


def register(sub):
    p = sub.add_parser('preview', help='Vorschau-PNG einer Figur oder Karte')
    p.add_argument('what', choices=['character', 'map'])
    p.add_argument('id')
    p.add_argument('-o', '--out', required=True)
    p.add_argument('--theme', help='Theme (Standard: content/defaults.json, sonst das erste Theme mit dieser Kennung)')
    p.add_argument('--night', action='store_true', help='Karte: Nachtfassung')
    p.add_argument('--figures', action='store_true', help='Karte: Figuren an den Arbeitsplätzen')
    p.add_argument('--collision', action='store_true', help='Karte: gesperrte Kollisionszellen (collision_px, sonst Kacheln) halb durchsichtig rot')
    p.add_argument('--areas', action='store_true', help='Karte: Bereiche (areas) der Dialogansicht als Rahmen')
    p.add_argument('--scale', type=int, help='Vergrößerung (Standard: Figur 3, Karte 1)')
    p.set_defaults(func=run)
