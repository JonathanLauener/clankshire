"""clankshire hooks install|uninstall|status: wires hooks/clankshire-hook.sh into a Claude Code settings file (Spec 03 section 5).

Without --file the target is hooks/settings.clankshire.json in the project (used with `claude --settings <file>`).
--real targets ~/.claude/settings.json and is run only after the user agreed. Every existing file except the
project's own default file is backed up with a time stamp before it changes.

Our entries are hook commands that run exactly this hook (same real path). Everything else stays as it is, other
hooks with the same script name included: changes are text edits at the place of our entries, so formatting,
escapes, number spellings and duplicate keys of the rest of the file are kept byte for byte. uninstall brings back
the backup made by install when the file has not changed since (exact, also for an empty "hooks" or event list);
otherwise it removes our entries, and the event lists and "hooks" that only they filled.
Entries of the hook's path before the rename to Clankshire (hooks/castle-hook.sh of this checkout, LEGACY) are
replaced by install and removed by uninstall; status names them.
"""
import json
import os
import re
import shlex
import shutil
import sys
import time
from json.decoder import scanstring

from clankshirelib import ROOT

HOOK = os.path.realpath(os.path.join(ROOT, 'hooks', 'clankshire-hook.sh'))
DEFAULT_FILE = os.path.join(ROOT, 'hooks', 'settings.clankshire.json')
REAL_FILE = os.path.join(os.path.expanduser('~'), '.claude', 'settings.json')
EVENTS = ['PreToolUse', 'Stop', 'UserPromptSubmit', 'SessionEnd']
NAME = os.path.basename(HOOK)
LEGACY = os.path.realpath(os.path.join(ROOT, 'hooks', 'castle-hook.sh'))


class SettingsError(Exception):
    pass


# ----- entries in parsed data (status, checks)

def command_path(entry):
    """The program of a hook entry whose command is a single word, else None."""
    if not isinstance(entry, dict) or not isinstance(entry.get('command'), str):
        return None
    try:
        words = shlex.split(entry['command'])
    except ValueError:
        return None
    return os.path.expanduser(words[0]) if len(words) == 1 else None


def _is_hook(path):
    return os.path.isabs(path) and os.path.realpath(path) == HOOK


def is_own(entry):
    p = command_path(entry)
    return bool(p) and _is_hook(p)


def is_legacy(entry):
    """An entry of the hook's path before the rename to Clankshire."""
    p = command_path(entry)
    return bool(p) and os.path.isabs(p) and os.path.realpath(p) == LEGACY


def own_or_legacy(entry):
    return is_own(entry) or is_legacy(entry)


def _groups(data, event):
    if 'hooks' not in data:
        return []
    hooks = data['hooks']
    if not isinstance(hooks, dict):
        raise SettingsError('"hooks" ist kein Objekt')
    groups = hooks.get(event, [])
    if not isinstance(groups, list):
        raise SettingsError('"hooks.%s" ist keine Liste' % event)
    return groups


def _entries(data, event):
    for g in _groups(data, event):
        if isinstance(g, dict) and isinstance(g.get('hooks'), list):
            yield from g['hooks']


def found(data, event):
    """Paths of our hook registered for this event, as written in the file."""
    return [command_path(h) for h in _entries(data, event) if is_own(h)]


def same_name(data, event):
    """Paths of other hooks with our script name (left alone, but shown by status)."""
    return [p for p in (command_path(h) for h in _entries(data, event))
            if p and os.path.basename(p) == NAME and not _is_hook(p)]


# ----- settings text with positions

class Node:
    """A JSON value with its span in the text. Objects: items are (key, key_start, key_end, node); arrays: nodes."""
    __slots__ = ('kind', 'start', 'end', 'items')

    def __init__(self, kind, start, end, items=None):
        self.kind, self.start, self.end, self.items = kind, start, end, items


_WS = re.compile(r'[ \t\n\r]*')
_SCALAR = re.compile(r'-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][-+]?\d+)?|true|false|null|NaN|-?Infinity')


def _node(s, i):
    i = _WS.match(s, i).end()
    c = s[i]
    if c in '{[':
        close = '}' if c == '{' else ']'
        items, j = [], _WS.match(s, i + 1).end()
        while s[j] != close:
            if c == '{':
                key, kend = scanstring(s, j + 1)
                colon = _WS.match(s, kend).end()
                value, end = _node(s, colon + 1)
                items.append((key, j, kend, value))
                j = end
            else:
                value, j = _node(s, j)
                items.append(value)
            j = _WS.match(s, j).end()
            if s[j] == ',':
                j = _WS.match(s, j + 1).end()
        return Node('obj' if c == '{' else 'arr', i, j + 1, items), j + 1
    if c == '"':
        end = scanstring(s, i + 1)[1]
        return Node('str', i, end), end
    m = _SCALAR.match(s, i)
    return Node('val', i, m.end()), m.end()


def parse(text):
    """(data, tree) of settings text. Empty text counts as {}."""
    if not text.strip():
        return {}, None
    try:
        data = json.loads(text)
    except ValueError as e:
        raise SettingsError('kein gültiges JSON (%s)' % e)
    except RecursionError:
        raise SettingsError('zu tief verschachtelt')
    if not isinstance(data, dict):
        raise SettingsError('kein JSON-Objekt')
    try:
        return data, _node(text, 0)[0]
    except RecursionError:
        raise SettingsError('zu tief verschachtelt')


def _member(node, key):
    """Value of the last member `key` (the one JSON readers use), or None."""
    if node is None or node.kind != 'obj':
        return None
    hits = [m[3] for m in node.items if m[0] == key]
    return hits[-1] if hits else None


def _own_node(s, h, pred=is_own):
    cmd = _member(h, 'command')
    return cmd is not None and cmd.kind == 'str' and pred({'command': json.loads(s[cmd.start:cmd.end])})


def _own_sites(s, root, pred=is_own):
    """(event, hooks index, event index, group index, entry index) of each of our entries, in file order."""
    sites = []
    for ri, (key, _, _, hooks) in enumerate(root.items):
        if key != 'hooks' or hooks.kind != 'obj':
            continue
        for ei, (ev, _, _, arr) in enumerate(hooks.items):
            if arr.kind != 'arr':
                continue
            for gi, g in enumerate(arr.items):
                inner = _member(g, 'hooks')
                if inner is None or inner.kind != 'arr':
                    continue
                sites += [(ev, ri, ei, gi, hi) for hi, h in enumerate(inner.items) if _own_node(s, h, pred)]
    return sites


def _spans(c):
    return [(m[1], m[3].end) if c.kind == 'obj' else (m.start, m.end) for m in c.items]


def _delete(s, c, idx):
    """Text without element idx of container c. Undoes _append exactly."""
    spans = _spans(c)
    a, b = spans[idx]
    if len(spans) == 1:
        a, b = c.start + 1, c.end - 1
    elif idx > 0:
        a = spans[idx - 1][1]
    else:
        b = spans[1][0]
    return s[:a] + s[b:]


def _cut(s, root, site):
    """Removes one of our entries; a group, event list or "hooks" that it alone filled goes with it."""
    _, ri, ei, gi, hi = site
    hooks = root.items[ri][3]
    arr = hooks.items[ei][3]
    inner = _member(arr.items[gi], 'hooks')
    if len(inner.items) > 1:
        return _delete(s, inner, hi)
    if len(arr.items) > 1:
        return _delete(s, arr, gi)
    if len(hooks.items) > 1:
        return _delete(s, hooks, ei)
    return _delete(s, root, ri)


class Style:
    """Formatting of a settings text, used for the text we add."""

    def __init__(self, s, root):
        self.nl = '\r\n' if '\r\n' in s else '\n'
        self.unit, self.colon = '  ', ': '
        self.ascii = s.isascii()
        if root.items:
            _, kstart, kend, value = root.items[0]
            between = s[root.start + 1:kstart]
            self.unit = between.rsplit('\n', 1)[1] if '\n' in between else None
            self.colon = ': ' if s[kend:value.start].strip(':') else ':'

    def render(self, value, indent, inline):
        if inline or self.unit is None:
            sep = ', ' if self.colon == ': ' else ','
            return json.dumps(value, separators=(sep, self.colon), ensure_ascii=self.ascii)
        text = json.dumps(value, indent=self.unit, separators=(',', self.colon), ensure_ascii=self.ascii)
        return text.replace('\n', self.nl + indent)


def _append(s, c, key, value, style):
    """Text with a new last element in container c (a member `key` for an object)."""
    def element(indent, inline):
        text = style.render(value, indent, inline)
        return text if key is None else json.dumps(key, ensure_ascii=style.ascii) + style.colon + text
    spans = _spans(c)
    if spans:
        between = s[c.start + 1:spans[0][0]]
        if '\n' in between and style.unit is not None:
            indent = between.rsplit('\n', 1)[1]
            add = ',' + style.nl + indent + element(indent, False)
        else:
            add = ',' + between + element('', True)
        return s[:spans[-1][1]] + add + s[spans[-1][1]:]
    line = s.rfind('\n', 0, c.start) + 1
    base = re.match(r'[ \t]*', s[line:c.start]).group()
    if style.unit is None:
        inner = element('', True)
    else:
        indent = base + style.unit
        inner = style.nl + indent + element(indent, False) + style.nl + base
    return s[:c.start + 1] + inner + s[c.end - 1:]


def _group(event):
    group = {'hooks': [{'type': 'command', 'command': shlex.quote(HOOK)}]}
    return {'matcher': '*', **group} if event == 'PreToolUse' else group


def install_text(text):
    """Settings text with our hook exactly once per event. An entry already there stays where it is."""
    if text is None or not text.strip():
        return json.dumps({'hooks': {ev: [_group(ev)] for ev in EVENTS}}, indent=2) + '\n'
    data, _ = parse(text)
    for ev in EVENTS:
        _groups(data, ev)  # format check before anything changes
    s = uninstall_text(text, is_legacy)
    if not s.strip() or parse(s)[1] is None:
        return install_text(s)
    for ev in EVENTS:
        while True:
            root = parse(s)[1]
            sites = [x for x in _own_sites(s, root) if x[0] == ev]
            if len(sites) <= 1:
                break
            s = _cut(s, root, sites[-1])
        if sites:
            continue
        hooks = _member(root, 'hooks')
        style = Style(s, root)
        if hooks is None:
            s = _append(s, root, 'hooks', {ev: [_group(ev)]}, style)
        elif _member(hooks, ev) is None:
            s = _append(s, hooks, ev, [_group(ev)], style)
        else:
            s = _append(s, _member(hooks, ev), None, _group(ev), style)
    return s


def uninstall_text(text, pred=own_or_legacy):
    """Settings text without our entries (and those of the old path)."""
    data, root = parse(text)
    if 'hooks' in data and not isinstance(data['hooks'], dict):
        raise SettingsError('"hooks" ist kein Objekt')
    s = text
    while root is not None:
        sites = _own_sites(s, root, pred)
        if not sites:
            break
        s = _cut(s, root, sites[0])
        root = parse(s)[1]
    return s


# ----- files

def read_text(path):
    """Exact text of a settings file (line ends kept); None if it does not exist."""
    try:
        with open(path, encoding='utf-8', newline='') as f:
            return f.read()
    except FileNotFoundError:
        return None
    except UnicodeDecodeError as e:
        raise SettingsError('kein UTF-8 (Byte %d)' % e.start)


def backups(path):
    """Backups of this file, newest first."""
    folder, base = os.path.split(path)
    pat = re.compile(re.escape(base) + r'\.clankshire-backup-(\d{8}-\d{6})(?:-(\d+))?$')
    found_ = []
    for n in os.listdir(folder or '.'):
        m = pat.match(n)
        if m:
            found_.append(((m.group(1), int(m.group(2) or 0)), os.path.join(folder, n)))
    return [p for _, p in sorted(found_, reverse=True)]


def backup(path):
    base = '%s.clankshire-backup-%s' % (path, time.strftime('%Y%m%d-%H%M%S'))
    dest, n = base, 1
    while os.path.exists(dest):
        dest, n = '%s-%d' % (base, n), n + 1
    shutil.copy2(path, dest)
    return dest


def before_install(path, text):
    """Text of the newest backup that install turned into exactly `text`, else None."""
    for b in backups(path)[:20]:
        try:
            old = read_text(b)
            if old is not None and uninstall_text(old) == old and install_text(old) == text:
                return old
        except (OSError, SettingsError):
            continue
    return None


def save(path, text):
    """Writes the text as it is, through a symlink, keeping the file mode. Replaces the file atomically."""
    real = os.path.realpath(path)
    os.makedirs(os.path.dirname(real) or '.', exist_ok=True)
    tmp = real + '.clankshire-tmp'
    try:
        with open(tmp, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        if os.path.exists(real):
            shutil.copymode(real, tmp)
        os.replace(tmp, real)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def target(args):
    if args.real:
        return REAL_FILE
    return os.path.abspath(args.file) if args.file is not None else DEFAULT_FILE


def show(path):
    return '~' + path[len(os.path.expanduser('~')):] if path.startswith(os.path.expanduser('~') + os.sep) else path


def status_of(path):
    """Lines about one settings file; True if each of the four events runs this hook exactly once."""
    try:
        text = read_text(path)
        if text is None:
            print('%s: fehlt' % show(path))
            return False
        data, _ = parse(text)
    except (OSError, SettingsError) as e:
        print('%s: nicht lesbar (%s)' % (show(path), e))
        return False
    try:
        per = {ev: found(data, ev) for ev in EVENTS}
        other = sorted({p for ev in EVENTS for p in same_name(data, ev)})
    except SettingsError as e:
        print('%s: unerwartetes Format (%s)' % (show(path), e))
        return False
    have = [ev for ev in EVENTS if per[ev]]
    ok = all(len(per[ev]) == 1 for ev in EVENTS)
    if not have:
        print('%s: nicht eingetragen' % show(path))
    else:
        print('%s: %s (%s)' % (show(path), 'eingetragen' if ok else 'unvollständig', ', '.join(have)))
    missing = [ev for ev in EVENTS if have and not per[ev]]
    if missing:
        print('  fehlt: %s' % ', '.join(missing))
    dup = [ev for ev in EVENTS if len(per[ev]) > 1]
    if dup:
        print('  mehrfach: %s' % ', '.join(dup))
    old = sorted({command_path(h) for ev in EVENTS for h in _entries(data, ev) if is_legacy(h)})
    for p in old:
        print('  alter Eintrag von vor der Umbenennung (install ersetzt ihn): %s' % p)
    for p in other:
        print('  fremder Eintrag mit gleichem Namen (bleibt unberührt): %s%s'
              % (p, '' if os.path.exists(p) else ' (existiert nicht)'))
    return ok


def run(args):
    if args.file is not None and not args.file.strip():
        print('--file braucht einen Dateinamen', file=sys.stderr)
        return 2
    if args.action == 'status':
        paths = [target(args)] if (args.file is not None or args.real) else [DEFAULT_FILE, REAL_FILE]
        print('Hook: %s' % HOOK)
        results = [status_of(p) for p in paths]
        return 0 if any(results) else 1
    path = target(args)
    own_file = os.path.realpath(path) == os.path.realpath(DEFAULT_FILE)
    remove = False
    try:
        text = read_text(path)
        if args.action == 'install':
            if not os.access(HOOK, os.X_OK):
                print('Hook nicht ausführbar: %s' % HOOK, file=sys.stderr)
                return 1
            new = install_text(text)
        else:
            if text is None:
                print('Datei fehlt, nichts zu entfernen: %s' % show(path))
                return 0
            new = uninstall_text(text)
            if new != text:
                old = None if own_file else before_install(path, text)
                if old is not None:
                    new = old
                elif not os.path.islink(path) and not args.real:
                    # Our own file once nothing else is left in it; another file only if install created it.
                    remove = parse(new)[0] == {} if own_file else text == install_text(None)
    except (OSError, SettingsError) as e:
        print('Einstellungsdatei %s: %s' % (show(path), e), file=sys.stderr)
        return 1
    if text is not None and new == text:
        print('Unverändert: %s' % show(path))
        return 0
    try:
        if text is not None and not own_file:
            print('Sicherung: %s' % show(backup(path)))
        if remove:
            os.remove(path)
            print('Entfernt; die Datei enthielt nur den Hook und wurde gelöscht: %s' % show(path))
            return 0
        save(path, new)
    except (OSError, UnicodeError) as e:
        print('Schreiben fehlgeschlagen: %s (%s)' % (show(path), e), file=sys.stderr)
        return 1
    print('%s: %s' % ('Eingetragen in' if args.action == 'install' else 'Entfernt aus', show(path)))
    return 0


def register(sub):
    p = sub.add_parser('hooks', help='Claude-Code-Hook ein- und austragen, Stand zeigen')
    p.add_argument('action', choices=['install', 'uninstall', 'status'])
    where = p.add_mutually_exclusive_group()
    where.add_argument('--file', metavar='<einstellungsdatei>',
                       help='Einstellungsdatei (Standard: hooks/settings.clankshire.json im Projekt)')
    where.add_argument('--real', action='store_true', help='~/.claude/settings.json (nur nach Freigabe)')
    p.set_defaults(func=run)
