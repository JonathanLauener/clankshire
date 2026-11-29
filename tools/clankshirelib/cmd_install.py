"""clankshire install [--home <pfad>] [--real]: copies mod/, layouts/ and build/ into an app home (Spec 01 section 8).

Without --home the dev instance is meant (HERDR_APP_HOME, else .dev/$INST/home). The real home
(~/.config/herdr-app) is only touched with --real. Files are copied, never linked (plan/FACTS.md).
Also enters the chords of keys/clankshire.json into <home>/keys.json (Spec 03 section 11, package A4): the base is the
home's keys.json, else the app's default research/herdr-app-0.1.14/keys.json; only the entries of keys/clankshire.json
are set, everything else stays; a second install changes nothing (the file is only written when its content
changes).
--real (package C4, only after the user agreed): the real ~/.config/herdr-app; every file it replaces or deletes is
copied to <home>/clankshire-backup/<date>-<time>/ first, the keys go in through tools/clankshire keys (with a backup of
keys.json), ~/.local/bin/clankshire links to tools/clankshire, and a line names the hook step (tools/clankshire hooks). Nothing
else outside the home. --dry-run lists every write (and backup) without doing it (install_plan).
Chords the settings menu changed (package M1) stay: when <home>/data/clankshire/state/client.json "keys" names a chord
(focus, close_terminal, classic), install applies the menu's rule (keystext.apply_chords_text, the port of
pure/keys.js applyChordsText): only clankshire's chord entries change, every other byte stays. Without chords there the
result is what it always was (merge_keys + json.dump), except that clankshire's own chord entries keys/clankshire.json no
longer names (an older install, e.g. a chord moved in keys/clankshire.json) are removed.
Only new or changed files are copied (size and modification time, the bytes when only the time differs).
An install made before the rename to Clankshire (mod id "castle") is migrated first (legacy_plan): data/castle/ becomes
data/clankshire/ (state and settings stay), mods/castle/, layouts/castle.json, the castle entries of keys.json and,
with --real, the start script ~/.local/bin/castle are removed.
"""
import json
import os
import shutil
import sys

import cli
import keystext
from clankshirelib import ROOT
from manifest import BuildError, build

REAL_HOME = os.path.join(os.path.expanduser('~'), '.config', 'herdr-app')
KEYS_FILE = os.path.join(ROOT, 'keys', 'clankshire.json')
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
    """The chords the settings menu saved in <home>/data/clankshire/state/client.json "keys" (only those that differ
    from the defaults; each a list of keystrokes), or None when it names none."""
    path = os.path.join(home, 'data', 'clankshire', 'state', 'client.json')
    if not os.path.exists(path):
        path = os.path.join(legacy_paths(home)[2], 'state', 'client.json')
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    keys = data.get('keys') if isinstance(data, dict) else None
    if not isinstance(keys, dict):
        return None
    out = {k: list(keys[k]) for k in keystext.CHORD_IDS
           if isinstance(keys.get(k), list) and all(isinstance(x, str) for x in keys[k])}
    return out or None


def without_chords(clankshire):
    """keys/clankshire.json without clankshire's chord entries (those the menu owns: keystext.own_entry_plain)."""
    return {sec: {k: v for k, v in entries.items() if not keystext.own_entry_plain(sec, v)} for sec, entries in clankshire.items()}


def merge_keys_keep_foreign(base, clankshire):
    """merge_keys, but clankshire's chord entries (keystext.own_entry_plain) never go on a key a foreign entry of base
    holds (keys compared as keystext.norm_keystroke spells them): the menu's rule leaves such a key alone, so the
    merge must not first make it clankshire's own."""
    out = {k: dict(v) for k, v in base.items()}
    for section, entries in clankshire.items():
        sec = out.setdefault(section, {})
        held = {keystext.norm_keystroke(k) for k, v in sec.items() if not keystext.own_entry_plain(section, v)}
        for key, action in entries.items():
            if keystext.own_entry_plain(section, action) and keystext.norm_keystroke(key) in held:
                continue
            sec[key] = action
    return out


def keys_text(base_text, base, clankshire, chords):
    """The keys.json text install writes, then clankshire's chord entries set by the menu's rule
    (keystext.apply_chords_text) for the chords of keys/clankshire.json with the menu's chords from client.json over them.
    Without menu chords: merge_keys + json.dump as always (base text when nothing is missing); the rule then only
    removes clankshire's own chord entries keys/clankshire.json no longer has (an older install). With menu chords: the base
    text where nothing but clankshire's chord entries would change, else the merge without writing clankshire's chord entries
    over a foreign entry (merge_keys_keep_foreign; on a file install wrote: the bytes the menu writes)."""
    merged = merge_keys(base, clankshire)
    want = keystext.clankshire_chords(clankshire)
    if not chords:
        text = base_text if merged == base else dump_keys(merged)
        try:
            return keystext.apply_chords_text(text, want)
        except ValueError:                  # JSON Python reads but the strict parser does not (NaN): as always
            return text
    want.update(chords)
    merged = merge_keys_keep_foreign(base, clankshire)
    if merged == base or merge_keys(base, without_chords(clankshire)) == base:
        text = base_text
    else:
        text = dump_keys(merged)
    return keystext.apply_chords_text(text, want)


def keys_plan(home, keys_file=None, default_keys=None, keep_foreign=False):
    """What install_keys would do: (exists, old text or None, new text). Raises OSError/ValueError for a keys.json
    (or keys/clankshire.json) that cannot be read. Package C4: tools/clankshire keys builds on it (backup, --dry-run) with
    keep_foreign: the menu's rule even without menu chords (the defaults as chords), so a foreign entry on a chord
    key is never written over (the chord is left out there, like the menu does)."""
    keys_file = keys_file or KEYS_FILE
    default_keys = default_keys or DEFAULT_KEYS
    target = os.path.join(home, 'keys.json')
    exists = os.path.exists(target)
    clankshire = read_keys(keys_file)
    base_path = target if exists else default_keys
    base = read_keys(base_path)
    with open(base_path, encoding='utf-8', newline='') as f:
        old_text = base_text = f.read()
    if without_legacy(base) != base:
        base = without_legacy(base)
        base_text = dump_keys(base)
    chords = client_chords(home)
    if keep_foreign and not chords:
        chords = {k: list(v) for k, v in keystext.clankshire_chords(clankshire).items()}
    return exists, (old_text if exists else None), keys_text(base_text, base, clankshire, chords)


def install_keys(home, keys_file=None, default_keys=None):
    """Enters keys/clankshire.json into <home>/keys.json. Returns 'written', 'unchanged' or 'error: <text>'.
    A keys.json that cannot be read stays untouched (never overwritten with the defaults). Chords the settings menu
    saved in client.json are kept (client_chords, keys_text)."""
    target = os.path.join(home, 'keys.json')
    try:
        exists, base_text, text = keys_plan(home, keys_file, default_keys)
    except (OSError, ValueError) as e:
        return 'error: %s' % e
    if exists and text == base_text:
        return 'unchanged'
    os.makedirs(home, exist_ok=True)
    tmp = target + '.clankshire-tmp'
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


def app_file(name):
    """Whether the app itself writes a file of this name into every mod folder at each start (jsconfig.json,
    gpui-kit.d.ts, herdr.d.ts: plan/facts/V1.md): never a difference, never deleted by install --real."""
    return name == 'jsconfig.json' or name.endswith('.d.ts')


def sync_tree(src, dst, keep=(), stats=None, spare=None):
    """Make dst equal to src: copy new or changed files, delete what src does not have.
    Top-level names in `keep` are left alone; names starting with '.' in src are not copied; a dst-only name for
    which spare(name) is true is left alone at any depth (install --real: app_file)."""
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
            sync_tree(s, d, (), stats, spare)
        else:
            if os.path.isdir(d) and not os.path.islink(d):
                shutil.rmtree(d)
            elif os.path.islink(d):
                os.remove(d)
            if not same_file(s, d):
                copy(s, d)
                stats['copied'] += 1
    for name in os.listdir(dst):
        if name in want or name in keep or (spare and spare(name)):
            continue
        p = os.path.join(dst, name)
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.rmtree(p)
        else:
            os.remove(p)
        stats['deleted'] += 1
    return stats


def resolve_home(home, real):
    if real and home:
        raise SystemExit('--real und --home schließen sich aus: --real meint immer das echte ~/.config/herdr-app.')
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


# ---- Rename to Clankshire: what an install made under the old name (Herdr Castle, mod id "castle") left behind ----
LEGACY = 'castle'


def legacy_paths(home):
    """(mod folder, layout, data folder) of an install made before the rename."""
    return (os.path.join(home, 'mods', LEGACY), os.path.join(home, 'layouts', LEGACY + '.json'),
            os.path.join(home, 'data', LEGACY))


def legacy_entry(section, action):
    """Whether a keys.json entry belongs to the old name: its sections, castle.* commands, the switch to its layout."""
    if section in ('layout:' + LEGACY, 'mod:' + LEGACY):
        return True
    cmd = action.get('command') if isinstance(action, dict) else action
    if isinstance(cmd, str) and cmd.startswith(LEGACY + '.'):
        return True
    args = action.get('args') if isinstance(action, dict) else None
    return cmd == 'layout.switch' and isinstance(args, dict) and args.get('name') == LEGACY


def without_legacy(keys):
    """keys.json sections without the entries of the old name (sections only it filled go)."""
    out = {}
    for sec, entries in keys.items():
        keep = {k: v for k, v in entries.items() if not legacy_entry(sec, v)}
        if keep or not entries or len(keep) == len(entries):
            out[sec] = keep
    return out


def legacy_plan(home):
    """[(op, path, detail)] that migrate_legacy would do: move the data folder (state, settings), delete the old mod
    folder and layout."""
    mod, layout, data = legacy_paths(home)
    new_data = os.path.join(home, 'data', 'clankshire')
    ops = []
    if os.path.isdir(data) and not os.path.lexists(new_data):
        ops.append(('move', data, new_data))
    ops += [('delete', p, None) for p in (mod, layout) if os.path.lexists(p)]
    return ops


def migrate_legacy(home):
    for op, path, detail in legacy_plan(home):
        if op == 'move':
            os.rename(path, detail)
        elif os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.remove(path)


def install(home, build_dir=None, mod_dir=None, layouts_dir=None, log=print, keys=True, keys_file=None, spare=None):
    """Copy everything into `home`. Returns {'copied': n, 'deleted': n, 'keys': 'written'|'unchanged'|'off'|'error: …'}.
    keys=False leaves <home>/keys.json alone (--real); spare: names never deleted in the mod folders (--real:
    app_file)."""
    build_dir = build_dir or cli.build_dir()
    mod_dir = mod_dir or os.path.join(ROOT, 'mod')
    layouts_dir = layouts_dir or os.path.join(ROOT, 'layouts')
    stats = {'copied': 0, 'deleted': 0}
    if not os.path.isfile(os.path.join(build_dir, 'manifest.json')):
        raise SystemExit('build/manifest.json fehlt: erst "tools/clankshire build" ausführen.')
    os.makedirs(home, exist_ok=True)
    migrate_legacy(home)
    mods = os.path.join(home, 'mods')
    has_clankshire_mod = False
    if os.path.isdir(mod_dir):
        for name in sorted(os.listdir(mod_dir)):
            if os.path.isdir(os.path.join(mod_dir, name)) and not name.startswith('.'):
                sync_tree(os.path.join(mod_dir, name), os.path.join(mods, name), keep=('fonts',) if name == 'clankshire' else (),
                          stats=stats, spare=spare)
                has_clankshire_mod = has_clankshire_mod or name == 'clankshire'
    if os.path.isdir(layouts_dir):
        os.makedirs(os.path.join(home, 'layouts'), exist_ok=True)
        for fn in sorted(os.listdir(layouts_dir)):
            if fn.endswith('.json'):
                d = os.path.join(home, 'layouts', fn)
                if not same_file(os.path.join(layouts_dir, fn), d):
                    copy(os.path.join(layouts_dir, fn), d)
                    stats['copied'] += 1
    sync_tree(build_dir, os.path.join(home, 'data', 'clankshire', 'build'), stats=stats)
    fonts = os.path.join(build_dir, 'fonts')
    if has_clankshire_mod and os.path.isdir(fonts):
        sync_tree(fonts, os.path.join(mods, 'clankshire', 'fonts'), stats=stats)
    elif os.path.isdir(fonts):
        log('Hinweis: mod/clankshire fehlt, Schriften wurden nicht nach mods/clankshire/fonts/ kopiert.')
    stats['keys'] = install_keys(home, keys_file) if keys else 'off'
    # C1: tools.json names tools/clankshire, so the mod can start the leader through it right after an install
    # ("talk to the leader"); without it the mod only shows a notice (reason no_tool).
    import cmd_dispatch
    cmd_dispatch.Context(dict(os.environ, HERDR_APP_HOME=home)).remember_tool()
    if stats['keys'].startswith('error'):
        log('Warnung: Tasten nicht eingetragen (%s); keys.json bleibt unverändert.' % stats['keys'][7:])
    return stats


KEYS_TEXT = {'written': 'Tasten eingetragen', 'unchanged': 'Tasten unverändert',
             'off': 'Tasten nicht angefasst'}


# ---- --real and --dry-run (package C4) -----------------------------------------------------------------------
BIN = os.path.join(os.path.expanduser('~'), '.local', 'bin', 'clankshire')
CLANKSHIRE_TOOL = os.path.join(ROOT, 'tools', 'clankshire')
BACKUP_DIR = 'clankshire-backup'          # <home>/clankshire-backup/<date>-<time>/<path in home>: files install replaced


def bin_text():
    """~/.local/bin/clankshire: a start script, not a symlink (tools/clankshire finds clankshirelib/ next to the path it was
    called by, so a symlink in ~/.local/bin would find no sub commands)."""
    import shlex
    return ('#!/bin/sh\n# Clankshire (tools/clankshire install --real): the clankshire tool of this checkout.\n'
            'exec %s "$@"\n' % shlex.quote(CLANKSHIRE_TOOL))


def bin_current(bin_path):
    """Whether bin_path already is the start script bin_text()."""
    if os.path.islink(bin_path) or not os.path.isfile(bin_path):
        return False
    try:
        with open(bin_path, encoding='utf-8') as f:
            return f.read() == bin_text() and os.access(bin_path, os.X_OK)
    except (OSError, UnicodeDecodeError):
        return False


def sync_plan(src, dst, keep=(), spare=None):
    """What sync_tree(src, dst, keep, spare=spare) would do, without writing: [('copy', s, d) | ('delete', p)]."""
    ops = []
    want = set()
    for name in sorted(os.listdir(src)):
        if name.startswith('.') or name == '__pycache__':
            continue
        want.add(name)
        s, d = os.path.join(src, name), os.path.join(dst, name)
        if os.path.isdir(s):
            if os.path.isfile(d) or os.path.islink(d):
                ops.append(('delete', d))
            ops += sync_plan(s, d, (), spare)
        else:
            if os.path.lexists(d) and (os.path.isdir(d) or os.path.islink(d)):
                ops.append(('delete', d))
                ops.append(('copy', s, d))
            elif not same_file_ro(s, d):
                ops.append(('copy', s, d))
    if os.path.isdir(dst) and not os.path.islink(dst):
        for name in sorted(os.listdir(dst)):
            if name not in want and name not in keep and not (spare and spare(name)):
                ops.append(('delete', os.path.join(dst, name)))
    return ops


def same_file_ro(a, b):
    """same_file without touching b's time (the plan never writes)."""
    try:
        sa, sb = os.stat(a), os.stat(b)
        if sa.st_size != sb.st_size:
            return False
        if sa.st_mtime_ns == sb.st_mtime_ns:
            return True
        with open(a, 'rb') as fa, open(b, 'rb') as fb:
            return fa.read() == fb.read()
    except OSError:
        return False


def install_plan(home, build_dir=None, mod_dir=None, layouts_dir=None, bin_path=None, link=True):
    """Every write of `clankshire install --real` into `home` and bin_path: [(op, path, detail)], op one of 'copy'
    (detail: source), 'delete', 'keys' (detail: what), 'write' (tools.json), 'link' (detail: target), 'backup'
    (detail: the backup's path), in the order they happen. Reads only."""
    build_dir = build_dir or cli.build_dir()
    mod_dir = mod_dir or os.path.join(ROOT, 'mod')
    layouts_dir = layouts_dir or os.path.join(ROOT, 'layouts')
    bin_path = bin_path or BIN
    ops = []
    mods = os.path.join(home, 'mods')
    has_clankshire = False
    if os.path.isdir(mod_dir):
        for name in sorted(os.listdir(mod_dir)):
            if os.path.isdir(os.path.join(mod_dir, name)) and not name.startswith('.'):
                ops += sync_plan(os.path.join(mod_dir, name), os.path.join(mods, name),
                                 keep=('fonts',) if name == 'clankshire' else (), spare=app_file)
                has_clankshire = has_clankshire or name == 'clankshire'
    if os.path.isdir(layouts_dir):
        for fn in sorted(os.listdir(layouts_dir)):
            if fn.endswith('.json') and not same_file_ro(os.path.join(layouts_dir, fn), os.path.join(home, 'layouts', fn)):
                ops.append(('copy', os.path.join(layouts_dir, fn), os.path.join(home, 'layouts', fn)))
    ops += sync_plan(build_dir, os.path.join(home, 'data', 'clankshire', 'build'))
    if has_clankshire and os.path.isdir(os.path.join(build_dir, 'fonts')):
        ops += sync_plan(os.path.join(build_dir, 'fonts'), os.path.join(mods, 'clankshire', 'fonts'))
    out = legacy_plan(home) + [(op[0], op[2], op[1]) if op[0] == 'copy' else (op[0], op[1], None) for op in ops]
    import cmd_hooks
    try:
        exists, old, new = keys_plan(home, keep_foreign=True)
        if not exists or old != new:
            out.append(('keys', os.path.join(home, 'keys.json'), 'neu' if not exists else 'Akkorde eintragen'))
    except (OSError, ValueError, cmd_hooks.SettingsError) as e:
        out.append(('keys-error', os.path.join(home, 'keys.json'), str(e)))
    tools = os.path.join(home, 'data', 'clankshire', 'tools.json')
    import cmd_dispatch
    try:
        with open(tools, encoding='utf-8') as f:
            same = json.load(f) == {'format': 1, 'clankshire': cmd_dispatch.CLANKSHIRE, 'python': sys.executable or 'python3'}
    except (OSError, ValueError):
        same = False
    if not same:
        out.append(('write', tools, None))
    if link and not bin_current(bin_path):
        out.append(('link', bin_path, CLANKSHIRE_TOOL))
    if link and legacy_bin(bin_path):
        out.append(('delete', legacy_bin(bin_path), None))
    return out


def legacy_bin(bin_path):
    """The start script ~/.local/bin/castle of an install --real before the rename (next to bin_path), else None."""
    path = os.path.join(os.path.dirname(bin_path), LEGACY)
    try:
        with open(path, encoding='utf-8') as f:
            return path if '# Herdr Castle (tools/castle install --real)' in f.read(500) else None
    except (OSError, UnicodeDecodeError):
        return None


def backup_targets(home, plan, bin_path):
    """The existing paths the plan replaces or deletes (files and folders; keys.json backs up through cmd_keys)."""
    out = []
    for op, path, _ in plan:
        if op in ('copy', 'delete') and os.path.lexists(path):
            out.append(path)
        elif op == 'link' and os.path.lexists(path):
            out.append(path)
    return out


def backup_path(home, stamp, path, bin_path):
    if path == bin_path:
        return os.path.join(home, BACKUP_DIR, stamp, 'local-bin-clankshire')
    if os.path.dirname(path) == os.path.dirname(bin_path) and os.path.basename(path) == LEGACY:
        return os.path.join(home, BACKUP_DIR, stamp, 'local-bin-' + LEGACY)
    return os.path.join(home, BACKUP_DIR, stamp, os.path.relpath(path, home))


def install_real(home, dry_run=False, bin_path=None, log=print, link=True, **kw):
    """clankshire install --real: the plan (install_plan), with --dry-run only listed. Otherwise every existing file it
    replaces or deletes is copied to <home>/clankshire-backup/<date>-<time>/ first, then install() copies, the keys go
    in through tools/clankshire keys (backup keys.json.clankshire-backup-…), ~/.local/bin/clankshire starts tools/clankshire
    (bin_text). A keys.json that cannot be read stays as it is (warning); everything else still happens.
    Nothing is written outside `home` and bin_path. Returns the plan; 'keys-error' in it: keys.json was not touched."""
    import time
    import cmd_hooks
    import cmd_keys
    bin_path = bin_path or BIN
    plan = install_plan(home, bin_path=bin_path, link=link, **kw)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    backs = [(p, backup_path(home, stamp, p, bin_path)) for p in backup_targets(home, plan, bin_path)]
    show = lambda p: '~' + p[len(os.path.expanduser('~')):] if p.startswith(os.path.expanduser('~') + os.sep) else p
    names = {'copy': 'kopieren', 'delete': 'entfernen', 'keys': 'Tasten', 'write': 'schreiben', 'link': 'Verknüpfung',
             'keys-error': 'Tasten FEHLER', 'move': 'umbenennen'}
    pre = '(nur Anzeige) ' if dry_run else ''
    for p, b in backs:
        log('%ssichern     %s -> %s' % (pre, show(p), show(b)))
    for op, path, detail in plan:
        if op == 'keys' and os.path.lexists(path):         # cmd_hooks.backup, next to keys.json
            log('%ssichern     %s -> %s.clankshire-backup-%s' % (pre, show(path), show(path), stamp))
        log('%s%-11s %s%s' % (pre, names[op], show(path), (' -> %s' % show(detail)) if op in ('link', 'move') else
                              (' (%s)' % detail) if op in ('keys', 'keys-error') else ''))
    if any(op == 'keys-error' for op, _, _ in plan):
        log('%sWarnung: keys.json nicht lesbar, bleibt unverändert; Akkorde später mit tools/clankshire keys install.' % pre)
    if link:
        log('%sHook: tools/clankshire hooks install --real trägt den Hook in ~/.claude/settings.json ein (eigener Schritt, '
        'tools/clankshire hooks status zeigt den Stand).' % pre)
    if dry_run:
        return plan
    for p, b in backs:
        os.makedirs(os.path.dirname(b), exist_ok=True)
        if os.path.isdir(p) and not os.path.islink(p):
            shutil.copytree(p, b, symlinks=True)
        else:
            shutil.copy2(p, b, follow_symlinks=False)
    stats = install(home, keys=False, log=log, spare=app_file, **kw)
    try:
        r = cmd_keys.plan('install', home)      # keep_foreign: a foreign entry on a chord key stays
        if r[1] != r[2]:
            if r[1] is not None:
                cmd_hooks.backup(r[0])
            cmd_hooks.save(r[0], r[2])
    except (OSError, ValueError, cmd_hooks.SettingsError) as e:
        if not any(op == 'keys-error' for op, _, _ in plan):
            plan.append(('keys-error', os.path.join(home, 'keys.json'), str(e)))
            log('Warnung: keys.json nicht lesbar, bleibt unverändert: %s' % e)
    if any(op == 'link' for op, _, _ in plan):
        os.makedirs(os.path.dirname(bin_path), exist_ok=True)
        if os.path.lexists(bin_path):
            os.remove(bin_path)
        tmp = bin_path + '.clankshire-tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(bin_text())
        os.chmod(tmp, 0o755)
        os.replace(tmp, bin_path)
    if link and legacy_bin(bin_path):
        os.remove(legacy_bin(bin_path))
    log('Installiert in %s (%d Dateien kopiert, %d entfernt)' % (show(home), stats['copied'], stats['deleted']))
    return plan


def run(args):
    home = resolve_home(args.home, args.real)
    try:
        build(cli.content_dir(), cli.build_dir(), cli.parse_scales(args.scales))
    except BuildError as e:
        for i in e.issues:
            print(i)
        print('Install abgebrochen: Inhalte haben Fehler')
        return 1
    if args.real or getattr(args, 'dry_run', False):
        plan = install_real(home, dry_run=getattr(args, 'dry_run', False), link=args.real)
        return 1 if any(op == 'keys-error' for op, _, _ in plan) else 0
    stats = install(home, keys=True)
    print('Installiert in %s (%d Dateien kopiert, %d entfernt; %s)'
          % (home, stats['copied'], stats['deleted'], KEYS_TEXT.get(stats['keys'], stats['keys'])))
    return 0


def register(sub):
    p = sub.add_parser('install', help='kopiert mod/, layouts/ und build/ ins App-Home')
    p.add_argument('--home', help='App-Home (Standard: das der Dev-Instanz)')
    p.add_argument('--real', action='store_true', help='das echte ~/.config/herdr-app (nur mit Freigabe des Nutzers)')
    p.add_argument('--scales', default='2,3', help='Vergrößerungsstufen (Standard 2,3)')
    p.add_argument('--dry-run', action='store_true', help='nur zeigen, was geschrieben würde (mit --real: Paket C4)')
    p.set_defaults(func=run)
