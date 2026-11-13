"""castle install [--home <pfad>] [--real]: copies mod/, layouts/ and build/ into an app home (Spec 01 section 8).

Without --home the dev instance is meant (HERDR_APP_HOME, else .dev/$INST/home). The real home
(~/.config/herdr-app) is only touched with --real. Files are copied, never linked (plan/FACTS.md).
Also enters the chords of keys/castle.json into <home>/keys.json (Spec 03 section 11, package A4): the base is the
home's keys.json, else the app's default research/herdr-app-0.1.14/keys.json; only the entries of keys/castle.json
are set, everything else stays; a second install changes nothing (the file is only written when its content
changes). Not with --real: package C4 builds that with a backup.
Chords the settings menu changed (package M1) stay: when <home>/data/castle/state/client.json "keys" names a chord
(focus, close_terminal, classic), install applies the menu's rule (keystext.apply_chords_text, the port of
pure/keys.js applyChordsText): only castle's chord entries change, every other byte stays. Without chords there the
result is what it always was (merge_keys + json.dump), except that castle's own chord entries keys/castle.json no
longer names (an older install, e.g. a chord moved in keys/castle.json) are removed.
Only new or changed files are copied (size and modification time, the bytes when only the time differs).
"""
import json
import os
import shutil
import sys

import cli
import keystext
from castlelib import ROOT
from manifest import BuildError, build

REAL_HOME = os.path.join(os.path.expanduser('~'), '.config', 'herdr-app')
KEYS_FILE = os.path.join(ROOT, 'keys', 'castle.json')
DEFAULT_KEYS = os.path.join(ROOT, 'research', 'herdr-app-0.1.14', 'keys.json')


def read_keys(path):
    """A keys.json as a dict of sections; raises ValueError for anything that is not one."""
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    if not isinstance(data, dict) or not all(isinstance(v, dict) for v in data.values()):
        raise ValueError('%s: erwartet ein Objekt aus Abschnitten (Objekte)' % path)
    return data


def merge_keys(base, chords):
    """base with every entry of chords set (section by section); a new dict, base is not changed."""
    out = {k: dict(v) for k, v in base.items()}
    for section, entries in chords.items():
        sec = out.setdefault(section, {})
        for key, action in entries.items():
            sec[key] = action
    return out


def dump_keys(data):
    """The text install writes for a keys.json (json.dump, indent 2; the menu writes new entries the same way)."""
    return json.dumps(data, indent=2, ensure_ascii=False) + '\n'


def client_chords(home):
    """The chords the settings menu saved in <home>/data/castle/state/client.json "keys" (only those that differ
    from the defaults; each a list of keystrokes), or None when it names none."""
    try:
        with open(os.path.join(home, 'data', 'castle', 'state', 'client.json'), encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    keys = data.get('keys') if isinstance(data, dict) else None
    if not isinstance(keys, dict):
        return None
    out = {k: list(keys[k]) for k in keystext.CHORD_IDS
           if isinstance(keys.get(k), list) and all(isinstance(x, str) for x in keys[k])}
    return out or None


def without_chords(castle):
    """keys/castle.json without castle's chord entries (those the menu owns: keystext.own_entry_plain)."""
    return {sec: {k: v for k, v in entries.items() if not keystext.own_entry_plain(sec, v)} for sec, entries in castle.items()}


def merge_keys_keep_foreign(base, castle):
    """merge_keys, but castle's chord entries (keystext.own_entry_plain) never go on a key a foreign entry of base
    holds (keys compared as keystext.norm_keystroke spells them): the menu's rule leaves such a key alone, so the
    merge must not first make it castle's own."""
    out = {k: dict(v) for k, v in base.items()}
    for section, entries in castle.items():
        sec = out.setdefault(section, {})
        held = {keystext.norm_keystroke(k) for k, v in sec.items() if not keystext.own_entry_plain(section, v)}
        for key, action in entries.items():
            if keystext.own_entry_plain(section, action) and keystext.norm_keystroke(key) in held:
                continue
            sec[key] = action
    return out


def keys_text(base_text, base, castle, chords):
    """The keys.json text install writes, then castle's chord entries set by the menu's rule
    (keystext.apply_chords_text) for the chords of keys/castle.json with the menu's chords from client.json over them.
    Without menu chords: merge_keys + json.dump as always (base text when nothing is missing); the rule then only
    removes castle's own chord entries keys/castle.json no longer has (an older install). With menu chords: the base
    text where nothing but castle's chord entries would change, else the merge without writing castle's chord entries
    over a foreign entry (merge_keys_keep_foreign; on a file install wrote: the bytes the menu writes)."""
    merged = merge_keys(base, castle)
    want = keystext.castle_chords(castle)
    if not chords:
        text = base_text if merged == base else dump_keys(merged)
        try:
            return keystext.apply_chords_text(text, want)
        except ValueError:                  # JSON Python reads but the strict parser does not (NaN): as always
            return text
    want.update(chords)
    merged = merge_keys_keep_foreign(base, castle)
    if merged == base or merge_keys(base, without_chords(castle)) == base:
        text = base_text
    else:
        text = dump_keys(merged)
    return keystext.apply_chords_text(text, want)


def install_keys(home, keys_file=None, default_keys=None):
    """Enters keys/castle.json into <home>/keys.json. Returns 'written', 'unchanged' or 'error: <text>'.
    A keys.json that cannot be read stays untouched (never overwritten with the defaults). Chords the settings menu
    saved in client.json are kept (client_chords, keys_text)."""
    keys_file = keys_file or KEYS_FILE
    default_keys = default_keys or DEFAULT_KEYS
    target = os.path.join(home, 'keys.json')
    exists = os.path.exists(target)
    try:
        castle = read_keys(keys_file)
        base_path = target if exists else default_keys
        base = read_keys(base_path)
        with open(base_path, encoding='utf-8', newline='') as f:
            base_text = f.read()
        text = keys_text(base_text, base, castle, client_chords(home))
    except (OSError, ValueError) as e:
        return 'error: %s' % e
    if exists and text == base_text:
        return 'unchanged'
    os.makedirs(home, exist_ok=True)
    tmp = target + '.castle-tmp'
    with open(tmp, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    os.replace(tmp, target)
    return 'written'


def same_file(a, b):
    """Whether b already is a copy of a. Same size and modification time: yes without reading (copy() keeps the
    time). Same size, other time: the bytes decide; when they are equal, b takes a's time (the next check is quick)."""
    try:
        sa, sb = os.stat(a), os.stat(b)
        if sa.st_size != sb.st_size:
            return False
        if sa.st_mtime_ns == sb.st_mtime_ns:
            return True
        with open(a, 'rb') as fa, open(b, 'rb') as fb:
            while True:
                x, y = fa.read(1 << 20), fb.read(1 << 20)
                if x != y:
                    return False
                if not x:
                    break
        os.utime(b, ns=(sb.st_atime_ns, sa.st_mtime_ns))
        return True
    except OSError:
        return False


def copy(a, b):
    """Copy the bytes and the modification time (same_file compares it)."""
    shutil.copyfile(a, b)
    st = os.stat(a)
    os.utime(b, ns=(st.st_atime_ns, st.st_mtime_ns))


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
                copy(s, d)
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


def install(home, build_dir=None, mod_dir=None, layouts_dir=None, log=print, keys=True, keys_file=None):
    """Copy everything into `home`. Returns {'copied': n, 'deleted': n, 'keys': 'written'|'unchanged'|'off'|'error: …'}.
    keys=False leaves <home>/keys.json alone (--real)."""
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
                    copy(os.path.join(layouts_dir, fn), d)
                    stats['copied'] += 1
    sync_tree(build_dir, os.path.join(home, 'data', 'castle', 'build'), stats=stats)
    fonts = os.path.join(build_dir, 'fonts')
    if has_castle_mod and os.path.isdir(fonts):
        sync_tree(fonts, os.path.join(mods, 'castle', 'fonts'), stats=stats)
    elif os.path.isdir(fonts):
        log('Hinweis: mod/castle fehlt, Schriften wurden nicht nach mods/castle/fonts/ kopiert.')
    stats['keys'] = install_keys(home, keys_file) if keys else 'off'
    # C1: tools.json names tools/castle, so the mod can start the leader through it right after an install
    # ("talk to the leader"); without it the mod only shows a notice (reason no_tool).
    import cmd_dispatch
    cmd_dispatch.Context(dict(os.environ, HERDR_APP_HOME=home)).remember_tool()
    if stats['keys'].startswith('error'):
        log('Warnung: Tasten nicht eingetragen (%s); keys.json bleibt unverändert.' % stats['keys'][7:])
    return stats


KEYS_TEXT = {'written': 'Tasten eingetragen', 'unchanged': 'Tasten unverändert',
             'off': 'Tasten nicht angefasst (--real: tools/castle keys, Paket C4)'}


def run(args):
    home = resolve_home(args.home, args.real)
    try:
        build(cli.content_dir(), cli.build_dir(), cli.parse_scales(args.scales))
    except BuildError as e:
        for i in e.issues:
            print(i)
        print('Install abgebrochen: Inhalte haben Fehler')
        return 1
    stats = install(home, keys=not args.real)
    print('Installiert in %s (%d Dateien kopiert, %d entfernt; %s)'
          % (home, stats['copied'], stats['deleted'], KEYS_TEXT.get(stats['keys'], stats['keys'])))
    return 0


def register(sub):
    p = sub.add_parser('install', help='kopiert mod/, layouts/ und build/ ins App-Home')
    p.add_argument('--home', help='App-Home (Standard: das der Dev-Instanz)')
    p.add_argument('--real', action='store_true', help='das echte ~/.config/herdr-app (nur mit Freigabe des Nutzers)')
    p.add_argument('--scales', default='2,3', help='Vergrößerungsstufen (Standard 2,3)')
    p.set_defaults(func=run)
