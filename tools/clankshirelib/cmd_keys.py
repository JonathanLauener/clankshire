"""clankshire keys install|uninstall|status [--home <pfad>] [--real] [--dry-run]: clankshire's chords in an app home's keys.json
(Spec 03 section 11, package C4).

install enters keys/clankshire.json into <home>/keys.json with the merge package A4 built in cmd_install.py (keys_plan
with keep_foreign: the menu's chords from client.json stay, foreign entries stay, also one on a chord key: that chord
is left out like the menu does; a second run changes nothing). uninstall removes
clankshire's entries (the chords of the classic view, clankshire.focus, clankshire.close-terminal with its guards, clankshire.tab)
and keeps every foreign entry; when the file is still exactly what install made of the newest backup, that backup
comes back byte for byte (the hooks command does the same, cmd_hooks.py). Every change of an existing file first
makes a backup <home>/keys.json.clankshire-backup-<date>-<time> (cmd_hooks.backup). A keys.json that cannot be read is
never written. Without --home the dev instance is meant (like install); the real ~/.config/herdr-app only with
--real (only after the user agreed; --real with --home is refused). --dry-run says what would happen and writes nothing.
status says whether every entry of keys/clankshire.json (or the menu's chords) is in the file.
"""
import json
import os
import sys

import cmd_hooks
import cmd_install
import keystext

CLANKSHIRE_SECTIONS = keystext.CLANKSHIRE_SECTIONS
OWN_ONLY = ('layout:clankshire', 'mod:clankshire')     # sections only clankshire fills: removed when uninstall empties them


def own(section, value):
    """Whether a plain keys.json entry is clankshire's: a chord of the menu (keystext.own_entry_plain) or any clankshire.*
    command in clankshire's sections (clankshire.tab, the guards)."""
    if section not in CLANKSHIRE_SECTIONS:
        return False
    if isinstance(value, str) and value.startswith('clankshire.'):
        return True
    return keystext.own_entry_plain(section, value)


def uninstall_text(text):
    """keys.json text without clankshire's entries; the same text when there are none. Raises ValueError for a file
    that is not an object of sections."""
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError('keys.json: kein Objekt')
    changed = False
    out = {}
    for sec, entries in data.items():
        if sec in CLANKSHIRE_SECTIONS and isinstance(entries, dict):
            keep = {k: v for k, v in entries.items() if not own(sec, v)}
            if len(keep) != len(entries):
                changed = True
                if not keep and sec in OWN_ONLY:
                    continue
            out[sec] = keep
        else:
            out[sec] = entries
    return cmd_install.dump_keys(out) if changed else text


def installed(home):
    """'ok' (every wanted entry there), 'partial', 'missing' (no clankshire entry) or 'error: <text>'."""
    try:
        exists, old, new = cmd_install.keys_plan(home, keep_foreign=True)
    except (OSError, ValueError, cmd_hooks.SettingsError) as e:
        return 'error: %s' % e
    if not exists:
        return 'missing'
    if old == new:
        return 'ok'
    try:
        return 'missing' if uninstall_text(old) == old else 'partial'
    except ValueError as e:
        return 'error: %s' % e


def before_install(path, text, home):
    """Text of the newest backup that install turned into exactly `text`, else None."""
    for b in cmd_hooks.backups(path)[:20]:
        try:
            with open(b, encoding='utf-8', newline='') as f:
                old = f.read()
            base = json.loads(old)
            clankshire = cmd_install.read_keys(cmd_install.KEYS_FILE)
            chords = cmd_install.client_chords(home) or {k: list(v) for k, v in keystext.clankshire_chords(clankshire).items()}
            if uninstall_text(old) == old and cmd_install.keys_text(old, base, clankshire, chords) == text:
                return old
        except (OSError, ValueError):
            continue
    return None


def plan(action, home):
    """-> (path, old text or None, new text or None (remove the file)). Raises OSError/ValueError/SettingsError."""
    path = os.path.join(home, 'keys.json')
    if action == 'install':
        exists, old, new = cmd_install.keys_plan(home, keep_foreign=True)
        return path, old, new
    old = cmd_hooks.read_text(path)
    if old is None:
        return path, None, None
    new = uninstall_text(old)
    if new != old:
        back = before_install(path, old, home)
        if back is not None:
            new = back
    return path, old, new


def run(args):
    home = cmd_install.resolve_home(args.home, args.real)
    show = cmd_hooks.show
    if args.action == 'status':
        st = installed(home)
        text = {'ok': 'eingetragen', 'partial': 'unvollständig (tools/clankshire keys install)',
                'missing': 'nicht eingetragen'}.get(st, st)
        print('Tasten in %s: %s' % (show(os.path.join(home, 'keys.json')), text))
        return 0 if st == 'ok' else 1
    try:
        path, old, new = plan(args.action, home)
    except (OSError, ValueError, cmd_hooks.SettingsError) as e:
        print('keys.json nicht lesbar, bleibt unverändert: %s' % e, file=sys.stderr)
        return 1
    if old is None and args.action == 'uninstall':
        print('Keine keys.json, nichts zu entfernen: %s' % show(path))
        return 0
    if old == new:
        print('Unverändert: %s' % show(path))
        return 0
    dry = '(nur Anzeige) ' if args.dry_run else ''
    if old is not None:
        if args.dry_run:
            print('%sSicherung: %s.clankshire-backup-<Datum>-<Zeit>' % (dry, show(path)))
        else:
            print('Sicherung: %s' % show(cmd_hooks.backup(path)))
    if not args.dry_run:
        cmd_hooks.save(path, new)
    print('%s%s: %s' % (dry, 'Eingetragen in' if args.action == 'install' else 'Entfernt aus', show(path)))
    return 0


def register(sub):
    p = sub.add_parser('keys', help='Akkorde aus keys/clankshire.json in keys.json ein- oder austragen (mit Sicherung)')
    p.add_argument('action', choices=['install', 'uninstall', 'status'])
    p.add_argument('--home', help='App-Home (Standard: das der Dev-Instanz)')
    p.add_argument('--real', action='store_true', help='das echte ~/.config/herdr-app (nur mit Freigabe des Nutzers)')
    p.add_argument('--dry-run', action='store_true', help='nur zeigen, was geschähe; nichts schreiben')
    p.set_defaults(func=run)
