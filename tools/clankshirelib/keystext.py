"""keystext: clankshire's chord entries in the text of a keys.json, the same rule as the settings menu (package M1).

A port of mod/clankshire/src/pure/keys.js (parseJson, serializeJson, ownEntry, clankshireEntries, applyChordsText) so that
`tools/clankshire install` writes the bytes the menu writes (tests/tools/test_install_keys.py runs both). Only clankshire's
chord entries change (clankshire.focus and clankshire.close-terminal in layout:clankshire, the layout switches of the classic
view: global -> clankshire, layout:clankshire -> main); every other byte stays as written (foreign entries, other clankshire.*
entries, formatting, numbers). A key a foreign entry holds is never written over.

    norm_keystroke(ks)            -> "ctrl-shift-x" (one spelling, like keys.js normKeystroke)
    CHORDS, clankshire_chords(data)   -> the default chords: those of keys/clankshire.json (keys.js CHORDS, the same keys)
    own_entry_plain(section, v)   -> whether a plain keys.json value is one of clankshire's chord entries
    apply_chords_text(text, chords) -> keys.json text with clankshire's entries for these chords
                                     ({"focus": [..], "close_terminal": [..], "classic": [..]}, missing: defaults)
"""
import json
import os
import re

from clankshirelib import ROOT

MOD_ORDER = ('ctrl', 'alt', 'shift', 'super')
MOD_ALIAS = {'ctrl': 'ctrl', 'control': 'ctrl', 'alt': 'alt', 'option': 'alt', 'shift': 'shift', 'super': 'super',
             'cmd': 'super', 'win': 'super', 'platform': 'super', 'meta': 'super', 'fn': 'fn'}
KEY_ALIAS = {'esc': 'escape', 'return': 'enter', ' ': 'space', 'del': 'delete', 'pgup': 'pageup', 'pgdn': 'pagedown'}
CHORD_IDS = ('focus', 'close_terminal', 'classic')
GUARD = ('ctrl-shift-w', 'ctrl-shift-x')
TAB = ('tab', 'shift-tab')
CLANKSHIRE_SECTIONS = ('global', 'layout:clankshire', 'mod:clankshire')
SWITCH_TO = {'global': 'clankshire', 'layout:clankshire': 'main'}
NUMBER_RE = re.compile(r'-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?|true|false|null')
WS = ' \n\r\t'


def norm_keystroke(ks):
    s = ('' if ks is None else str(ks)).strip().lower()
    held = set()
    while True:
        i = s.find('-')
        if i <= 0 or i == len(s) - 1:
            break
        m = MOD_ALIAS.get(s[:i])
        if not m:
            break
        held.add(m)
        s = s[i + 1:]
    key = KEY_ALIAS.get(s, s)
    if not key:
        return ''
    mods = [m for m in MOD_ORDER if m in held]
    if 'fn' in held:
        mods.insert(0, 'fn')
    return '-'.join(mods + [key])


def clankshire_chords(clankshire):
    """The chords a keys/clankshire.json gives, read like pure/keys.js chordsOf (keys.js CHORDS are the same keys)."""
    lc = clankshire.get('layout:clankshire') if isinstance(clankshire, dict) else None
    lc = lc if isinstance(lc, dict) else {}
    return {
        'focus': [norm_keystroke(k) for k, v in lc.items() if v == 'clankshire.focus'],
        'close_terminal': [norm_keystroke(k) for k, v in lc.items()
                           if v == 'clankshire.close-terminal' and norm_keystroke(k) not in GUARD],
        'classic': [norm_keystroke(k) for k, v in lc.items() if isinstance(v, dict) and own_entry_plain('layout:clankshire', v)],
    }


def _default_chords():
    try:
        with open(os.path.join(ROOT, 'keys', 'clankshire.json'), encoding='utf-8') as f:
            return clankshire_chords(json.load(f))
    except (OSError, ValueError):
        return {'focus': ['ctrl-space'], 'close_terminal': ['ctrl-q'], 'classic': ['ctrl-escape']}


# ---- JSON with key order and positions ------------------------------------------------------------------------
class Node:
    """t: 'obj' (e: [[key, node, (ks, ke)]]), 'arr' (a: [node]), 'str' (v: str), 'raw' (v: text as written).
    s, end: where the value's text starts and ends; dup: an object with a repeated key."""
    __slots__ = ('t', 'v', 'e', 'a', 's', 'end', 'dup')

    def __init__(self, t, v=None, e=None, a=None):
        self.t, self.v, self.e, self.a, self.s, self.end, self.dup = t, v, e, a, None, None, False


def jstr(s):
    """A string as JavaScript's JSON.stringify writes it (= Python's json.dumps with ensure_ascii=False)."""
    return json.dumps(s, ensure_ascii=False)


def parse_json(text):
    s = str(text)
    n = len(s)
    pos = [0]

    def ws():
        i = pos[0]
        while i < n and s[i] in WS:
            i += 1
        pos[0] = i

    def fail(what):
        raise ValueError('JSON: %s at %d' % (what, pos[0]))

    def string():
        start = i = pos[0]
        i += 1
        while i < n and s[i] != '"':
            i += 2 if s[i] == '\\' else 1
        if i >= n:
            pos[0] = i
            fail('unterminated string')
        i += 1
        pos[0] = i
        return json.loads(s[start:i])

    def value():
        ws()
        at0 = pos[0]
        nd = node()
        nd.s, nd.end = at0, pos[0]
        return nd

    def node():
        c = s[pos[0]] if pos[0] < n else ''
        if c == '{':
            pos[0] += 1
            e = []
            dup = False
            ws()
            if pos[0] < n and s[pos[0]] == '}':
                pos[0] += 1
                return Node('obj', e=e)
            while True:
                ws()
                if pos[0] >= n or s[pos[0]] != '"':
                    fail('expected a key')
                ks = pos[0]
                k = string()
                m = (ks, pos[0])
                ws()
                if pos[0] >= n or s[pos[0]] != ':':
                    fail('expected :')
                pos[0] += 1
                v = value()
                at = next((j for j, x in enumerate(e) if x[0] == k), -1)
                if at >= 0:                       # a repeated key: the last one wins in place (like Python)
                    e[at][1] = v
                    dup = True
                else:
                    e.append([k, v, m])
                ws()
                if pos[0] < n and s[pos[0]] == ',':
                    pos[0] += 1
                    continue
                if pos[0] < n and s[pos[0]] == '}':
                    pos[0] += 1
                    o = Node('obj', e=e)
                    o.dup = dup
                    return o
                fail('expected , or }')
        if c == '[':
            pos[0] += 1
            a = []
            ws()
            if pos[0] < n and s[pos[0]] == ']':
                pos[0] += 1
                return Node('arr', a=a)
            while True:
                a.append(value())
                ws()
                if pos[0] < n and s[pos[0]] == ',':
                    pos[0] += 1
                    continue
                if pos[0] < n and s[pos[0]] == ']':
                    pos[0] += 1
                    return Node('arr', a=a)
                fail('expected , or ]')
        if c == '"':
            return Node('str', v=string())
        m = NUMBER_RE.match(s, pos[0])
        if not m:
            fail('unexpected character')
        pos[0] = m.end()
        return Node('raw', v=m.group(0))

    root = value()
    ws()
    if pos[0] != n:
        fail('trailing text')
    return root


def to_plain(nd):
    if nd is None:
        return None
    if nd.t == 'obj':
        return {k: to_plain(v) for k, v, *_ in nd.e}
    if nd.t == 'arr':
        return [to_plain(x) for x in nd.a]
    if nd.t == 'str':
        return nd.v
    return json.loads(nd.v)


def from_plain(v):
    if isinstance(v, list):
        return Node('arr', a=[from_plain(x) for x in v])
    if isinstance(v, dict):
        return Node('obj', e=[[k, from_plain(x), None] for k, x in v.items()])
    if isinstance(v, str):
        return Node('str', v=v)
    return Node('raw', v=json.dumps(v))


def serialize(nd, level=0):
    """Text as Python's json.dump(indent=2, ensure_ascii=False) writes it (keys.js serializeJson)."""
    def pad(k):
        return '\n' + '  ' * k
    if nd.t == 'obj':
        if not nd.e:
            return '{}'
        return '{' + ','.join(pad(level + 1) + jstr(k) + ': ' + serialize(v, level + 1) for k, v, *_ in nd.e) + pad(level) + '}'
    if nd.t == 'arr':
        if not nd.a:
            return '[]'
        return '[' + ','.join(pad(level + 1) + serialize(v, level + 1) for v in nd.a) + pad(level) + ']'
    if nd.t == 'str':
        return jstr(nd.v)
    return nd.v


def compact(nd):
    if nd.t == 'obj':
        return '{' + ', '.join(jstr(k) + ': ' + compact(v) for k, v, *_ in nd.e) + '}'
    if nd.t == 'arr':
        return '[' + ', '.join(compact(x) for x in nd.a) + ']'
    return serialize(nd)


def plain_key(nd):
    """A comparable text of a node's plain value (keys.js JSON.stringify(toPlain(v)))."""
    return json.dumps(to_plain(nd), ensure_ascii=False, separators=(',', ':'))


# ---- clankshire's entries ----------------------------------------------------------------------------------------
def own_entry_plain(section, v):
    """keys.js ownEntry on a plain value: clankshire.focus / clankshire.close-terminal in layout:clankshire, or the layout switch
    of the classic view (global -> clankshire, layout:clankshire -> main)."""
    if section not in SWITCH_TO or v is None:
        return False
    if isinstance(v, str):
        return section == 'layout:clankshire' and v in ('clankshire.focus', 'clankshire.close-terminal')
    if not isinstance(v, dict):
        return False
    args = v.get('args')
    return v.get('command') == 'layout.switch' and isinstance(args, dict) and args.get('name') == SWITCH_TO[section]


CHORDS = _default_chords()                # the defaults: keys/clankshire.json (= keys.js CHORDS)


def own_entry(section, nd):
    if nd is None or section not in SWITCH_TO or nd.t not in ('str', 'obj'):
        return False
    return own_entry_plain(section, nd.v if nd.t == 'str' else to_plain(nd))


def section_of(doc, name):
    for k, v, *_ in (doc.e if doc is not None and doc.t == 'obj' else []):
        if k == name:
            return v if v.t == 'obj' else None
    return None


def switch_to(name):
    return from_plain({'command': 'layout.switch', 'args': {'name': name}})


def clankshire_entries(chords):
    """The clankshire entries keys.json must hold for these chords, section by section (keys.js clankshireEntries)."""
    c = dict(CHORDS)
    c.update(chords or {})

    def lst(v):
        return [k for k in (norm_keystroke(x) for x in (v if isinstance(v, list) else [])) if k]
    return {
        'global': [[k, switch_to('clankshire')] for k in lst(c.get('classic'))],
        'layout:clankshire': [[k, Node('str', v='clankshire.focus')] for k in lst(c.get('focus'))]
        + [[k, Node('str', v='clankshire.close-terminal')] for k in lst(c.get('close_terminal'))]
        + [[k, Node('str', v='clankshire.close-terminal')] for k in GUARD]
        + [[k, switch_to('main')] for k in lst(c.get('classic'))],
        'mod:clankshire': [[k, Node('str', v='clankshire.tab')] for k in TAB],
    }


def apply_chords_text(text, chords):
    """keys.json text with clankshire's entries for these chords (keys.js applyChordsText, byte for byte)."""
    src = str(text)
    doc = parse_json(src)
    if doc.t != 'obj':
        raise ValueError('keys.json: not an object')
    if any((section_of(doc, nm) or Node('obj', e=[])).dup for nm in CLANKSHIRE_SECTIONS) or doc.dup:
        return apply_chords_text(serialize(doc) + ('\n' if src.endswith('\n') else ''), chords)
    want = clankshire_entries(chords)
    edits = []

    def multi(nd):
        return '\n' in src[nd.s:nd.end]

    def sep_of(nd):
        if len(nd.e) >= 2:
            t = src[nd.e[0][1].end:nd.e[1][2][0]]
            return t[t.find(',') + 1:]
        t = src[nd.s + 1:nd.e[0][2][0]]
        return t or ' '

    root_multi = not doc.e or multi(doc)
    add_sections = []
    for name in CLANKSHIRE_SECTIONS:
        entries = want[name]
        re_ = next((x for x in doc.e if x[0] == name), None)
        if re_ is not None and re_[1].t != 'obj':
            continue                                  # not an object of entries: not clankshire's to fix
        sec = re_[1] if re_ is not None else None
        if sec is None:
            if entries:
                add_sections.append([name, Node('obj', e=entries)])
            continue

        def style(v, level, sec=sec):
            return serialize(v, level) if multi(sec) else compact(v)
        keep = [x[0] for x in entries]
        has = [norm_keystroke(x[0]) for x in sec.e]
        missing = [x for x in entries if x[0] not in has]
        items = []
        for k, v, m in sec.e:
            if not own_entry(name, v) or norm_keystroke(k) in keep:
                items.append({'k': norm_keystroke(k), 'v': v, 'm': m, 'live': True})
                continue
            same = plain_key(v)
            i = next((j for j, x in enumerate(missing) if plain_key(x[1]) == same), -1)
            if i < 0:
                items.append({'m': m, 'v': v, 'live': False})
                continue
            nw = missing.pop(i)
            edits.append((m[0], m[1], jstr(nw[0])))
            items.append({'k': nw[0], 'v': v, 'm': m, 'live': True})
        add = []
        for k, v in entries:
            it = next((x for x in items if x['live'] and x['k'] == k), None)
            if it is None:
                add.append([k, v])
            elif own_entry(name, it['v']) and plain_key(it['v']) != plain_key(v):
                edits.append((it['v'].s, it['v'].end, style(v, 2)))
            # a foreign entry on that key stays: the chord is left out
        live = [x for x in items if x['live']]
        if not live:
            if add:
                o = Node('obj', e=add)
                edits.append((sec.s, sec.end, serialize(o, 1) if root_multi else compact(o)))
            elif items:
                edits.append((sec.s + 1, sec.end - 1, ''))
            continue
        i = 0
        while i < len(items):
            if items[i]['live']:
                i += 1
                continue
            j = i
            while j + 1 < len(items) and not items[j + 1]['live']:
                j += 1
            if i > 0:
                edits.append((items[i - 1]['v'].end, items[j]['v'].end, ''))
            else:
                edits.append((items[0]['m'][0], items[j + 1]['m'][0], ''))
            i = j + 1
        if add:
            sep = sep_of(sec)
            end = live[-1]['v'].end
            edits.append((end, end, ''.join(',' + sep + jstr(k) + ': ' + style(v, 2) for k, v in add)))
    if add_sections:
        if not doc.e:
            return serialize(Node('obj', e=add_sections)) + ('\n' if src.endswith('\n') else '')
        sep = sep_of(doc)
        end = doc.e[-1][1].end
        edits.append((end, end, ''.join(',' + sep + jstr(k) + ': ' + (serialize(v, 1) if root_multi else compact(v))
                                        for k, v in add_sections)))
    edits.sort(key=lambda x: (-x[0], -(x[1] - x[0])))
    out = src
    for s, e, t in edits:
        out = out[:s] + t + out[e:]
    return out
