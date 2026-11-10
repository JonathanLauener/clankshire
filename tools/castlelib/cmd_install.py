"""castle install [--home <pfad>] [--real]: copies mod/, layouts/ and build/ into an app home (Spec 01 section 8).

Without --home the dev instance is meant (HERDR_APP_HOME, else .dev/$INST/home). The real home
(~/.config/herdr-app) is only touched with --real. Files are copied, never linked (plan/FACTS.md).
"""
import os
import shutil
import sys

import cli
from castlelib import ROOT
from manifest import BuildError, build

REAL_HOME = os.path.join(os.path.expanduser('~'), '.config', 'herdr-app')


def same_file(a, b):
    try:
        if os.path.getsize(a) != os.path.getsize(b):
            return False
        with open(a, 'rb') as fa, open(b, 'rb') as fb:
            return fa.read() == fb.read()
    except OSError:
        return False


def sync_tree(src, dst, keep=(), stats=None):
    """Make dst equal to src: copy new or changed files, delete what src does not have.
    Top-level names in `keep` are left alone; names starting with '.' in src are not copied."""
    stats = stats if stats is not None else {'copied': 0, 'deleted': 0}
    os.makedirs(dst, exist_ok=True)
    want = set()
    for name in sorted(os.listdir(src)):
        if name.startswith('.') or name == '__pycache__':
            continue
        want.add(name)
        s, d = os.path.join(src, name), os.path.join(dst, name)
        if os.path.isdir(s):
            if os.path.isfile(d) or os.path.islink(d):
                os.remove(d)
            sync_tree(s, d, (), stats)
        else:
            if os.path.isdir(d) and not os.path.islink(d):
                shutil.rmtree(d)
            elif os.path.islink(d):
                os.remove(d)
            if not same_file(s, d):
                shutil.copyfile(s, d)
                stats['copied'] += 1
    for name in os.listdir(dst):
        if name in want or name in keep:
            continue
        p = os.path.join(dst, name)
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
        else:
            os.remove(p)
        stats['deleted'] += 1
    return stats


def resolve_home(home, real):
    if real:
        return REAL_HOME
    if home:
        h = os.path.abspath(home)
    elif os.environ.get('HERDR_APP_HOME'):
        h = os.path.abspath(os.environ['HERDR_APP_HOME'])
    else:
        h = os.path.join(ROOT, '.dev', os.environ.get('INST', 'main'), 'home')
    if os.path.realpath(h) == os.path.realpath(REAL_HOME):
        raise SystemExit('Das ist das echte App-Home. Dafür --real angeben (nur mit Freigabe des Nutzers).')
    return h


def install(home, build_dir=None, mod_dir=None, layouts_dir=None, log=print):
    """Copy everything into `home`. Returns {'copied': n, 'deleted': n}."""
    build_dir = build_dir or cli.build_dir()
    mod_dir = mod_dir or os.path.join(ROOT, 'mod')
    layouts_dir = layouts_dir or os.path.join(ROOT, 'layouts')
    stats = {'copied': 0, 'deleted': 0}
    if not os.path.isfile(os.path.join(build_dir, 'manifest.json')):
        raise SystemExit('build/manifest.json fehlt: erst "tools/castle build" ausführen.')
    os.makedirs(home, exist_ok=True)
    mods = os.path.join(home, 'mods')
    has_castle_mod = False
    if os.path.isdir(mod_dir):
        for name in sorted(os.listdir(mod_dir)):
            if os.path.isdir(os.path.join(mod_dir, name)) and not name.startswith('.'):
                sync_tree(os.path.join(mod_dir, name), os.path.join(mods, name), keep=('fonts',) if name == 'castle' else (), stats=stats)
                has_castle_mod = has_castle_mod or name == 'castle'
    if os.path.isdir(layouts_dir):
        os.makedirs(os.path.join(home, 'layouts'), exist_ok=True)
        for fn in sorted(os.listdir(layouts_dir)):
            if fn.endswith('.json'):
                d = os.path.join(home, 'layouts', fn)
                if not same_file(os.path.join(layouts_dir, fn), d):
                    shutil.copyfile(os.path.join(layouts_dir, fn), d)
                    stats['copied'] += 1
    sync_tree(build_dir, os.path.join(home, 'data', 'castle', 'build'), stats=stats)
    fonts = os.path.join(build_dir, 'fonts')
    if has_castle_mod and os.path.isdir(fonts):
        sync_tree(fonts, os.path.join(mods, 'castle', 'fonts'), stats=stats)
    elif os.path.isdir(fonts):
        log('Hinweis: mod/castle fehlt, Schriften wurden nicht nach mods/castle/fonts/ kopiert.')
    return stats


def run(args):
    home = resolve_home(args.home, args.real)
    try:
        build(cli.content_dir(), cli.build_dir(), cli.parse_scales(args.scales))
    except BuildError as e:
        for i in e.issues:
            print(i)
        print('Install abgebrochen: Inhalte haben Fehler')
        return 1
    stats = install(home)
    print('Installiert in %s (%d Dateien kopiert, %d entfernt)' % (home, stats['copied'], stats['deleted']))
    return 0


def register(sub):
    p = sub.add_parser('install', help='kopiert mod/, layouts/ und build/ ins App-Home')
    p.add_argument('--home', help='App-Home (Standard: das der Dev-Instanz)')
    p.add_argument('--real', action='store_true', help='das echte ~/.config/herdr-app (nur mit Freigabe des Nutzers)')
    p.add_argument('--scales', default='2,3', help='Vergrößerungsstufen (Standard 2,3)')
    p.set_defaults(func=run)
