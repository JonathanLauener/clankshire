"""castle preview character|map <id> -o <png> [--night] [--figures] [--collision]: pictures for humans.
Agents check content with `castle validate`, not with these pictures. View with: imv <png>"""
import os

import cli
from formats import Content


def run(args):
    import preview
    c = Content(cli.content_dir())
    if args.what == 'character':
        if args.id not in c.characters:
            print('Figur "%s" gibt es nicht (content/characters/)' % args.id)
            return 1
        img = preview.character_sheet(c, args.id, args.scale or 3)
    else:
        if args.id not in c.maps:
            print('Karte "%s" gibt es nicht (content/maps/)' % args.id)
            return 1
        img = preview.map_picture(c, args.id, args.night, args.figures, args.collision, args.scale or 1)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    img.save(args.out)
    print('%s (%dx%d)' % (args.out, img.w, img.h))
    return 0


def register(sub):
    p = sub.add_parser('preview', help='Vorschau-PNG einer Figur oder Karte')
    p.add_argument('what', choices=['character', 'map'])
    p.add_argument('id')
    p.add_argument('-o', '--out', required=True)
    p.add_argument('--night', action='store_true', help='Karte: Nachtfassung')
    p.add_argument('--figures', action='store_true', help='Karte: Figuren an den Arbeitsplätzen')
    p.add_argument('--collision', action='store_true', help='Karte: gesperrte Kacheln halb durchsichtig rot')
    p.add_argument('--scale', type=int, help='Vergrößerung (Standard: Figur 3, Karte 1)')
    p.set_defaults(func=run)
