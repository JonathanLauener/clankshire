"""formats: load content packages (Spec 01) and resolve the short forms into one uniform description.

A figure's sprite resolves to a `Sprite`: a cell size, an anchor and, for every (slot, direction), a list of
cells plus timing. `Sprite.frame(slot, dir, i)` returns the picture of one frame (an px.Img of cell size);
mirrored directions are produced by flipping the source direction.
"""
import json
import os
import re

import px

DIRECTIONS = ('down', 'left', 'right', 'up')
ID_RE = re.compile(r'^[a-z0-9_-]{1,32}$')
MAX_CELL = 256
DEFAULT_FPS = 8

# Spec 01 section 3: slot -> substitutes in order. "work.<kind>" falls back to "work", then "idle".
CHAINS = {
    'idle': ('idle',),
    'walk': ('walk', 'idle'),
    'work': ('work', 'idle'),
    'sit': ('sit', 'idle'),
    'sleep': ('sleep', 'sit', 'idle'),
    'need': ('need', 'idle'),
    'wonder': ('wonder', 'need', 'idle'),
    'cheer': ('cheer', 'idle'),
    'talk': ('talk', 'idle'),
}
CORE_SLOTS = tuple(CHAINS)

PRESETS = {
    # RPG-Maker style sheet: 3 columns x 4 rows, rows down, left, right, up; idle = middle column
    'rpgmaker': {'cols': 3, 'rows': 4, 'directions': ['down', 'left', 'right', 'up'],
                 'idle': [1], 'walk': [0, 1, 2, 1], 'idle_fps': 1, 'walk_fps': 6},
}


class ContentError(Exception):
    """A package is unusable. `where` names the file, `field` the key inside it."""

    def __init__(self, where, field, message):
        super().__init__('%s: %s: %s' % (where, field, message) if field else '%s: %s' % (where, message))
        self.where, self.field, self.message = where, field, message


def load_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        raise ContentError(path, '', 'Datei fehlt')
    except (ValueError, OSError) as e:
        raise ContentError(path, '', 'JSON nicht lesbar (%s)' % e)
    if not isinstance(data, dict):
        raise ContentError(path, '', 'JSON-Wurzel muss ein Objekt sein')
    return data


def slot_chain(slot):
    """Names tried for `slot`, in order (Spec 01 section 3)."""
    if slot in CHAINS:
        return CHAINS[slot]
    if slot.startswith('work.'):
        return (slot, 'work', 'idle')
    return (slot, 'idle')


def is_known_slot(slot):
    return slot in CHAINS or (slot.startswith('work.') and len(slot) > 5)


def resolve_slot(anims, slot, direction='down'):
    """Apply the substitute chain. anims: {slot: {dir: ...}}. Returns (slot, direction, value) or None.
    Missing direction: 'down', otherwise the first one present."""
    for name in slot_chain(slot):
        dirs = anims.get(name)
        if not dirs:
            continue
        for d in (direction, 'down'):
            if d in dirs:
                return name, d, dirs[d]
        d = next(iter(dirs))
        return name, d, dirs[d]
    return None


def _pair(v, field, where, lo=0):
    if not (isinstance(v, (list, tuple)) and len(v) == 2 and all(isinstance(n, int) and not isinstance(n, bool) for n in v)):
        raise ContentError(where, field, 'erwartet [x, y] mit ganzen Zahlen')
    if v[0] < lo or v[1] < lo:
        raise ContentError(where, field, 'darf nicht negativ sein')
    return [v[0], v[1]]


class Sprite:
    """Resolved sprite. anims: {slot: {dir: {'cells': [(col, row)], 'mirror_of': dir or None, fps, loop, durations}}}"""

    def __init__(self, cell, anchor, anims, directions, mirror, source):
        self.cell, self.anchor, self.anims, self.directions, self.mirror = cell, anchor, anims, directions, mirror
        self._source = source            # callable (col, row) -> Img or None, or dict {(slot, dir, i): Img}
        self.owner = None                # id of the figure that owns the picture data (use)

    def frame(self, slot, direction, i):
        a = self.anims[slot][direction]
        src_dir = a['mirror_of'] or direction
        base = self.anims[slot][src_dir] if a['mirror_of'] else a
        cells = base['cells']
        im = self._source(slot, src_dir, i, cells[i])
        return im.flip_h() if a['mirror_of'] else im

    def rows(self):
        """Canonical sheet order: [(slot, dir)] for every present combination, mirrored ones included."""
        out = []
        for slot, dirs in self.anims.items():
            for d in self.directions:
                if d in dirs:
                    out.append((slot, d))
        return out


def _expand_anim(name, spec, directions, mirror, where, ncols_hint=None):
    """One animation (short or long form) -> {dir: {...}} for the stored directions (mirrors added later)."""
    field = 'sprite.anims.' + name
    if not isinstance(spec, dict):
        raise ContentError(where, field, 'erwartet ein Objekt')
    fps = spec.get('fps', DEFAULT_FPS)
    loop = spec.get('loop', True)
    durations = spec.get('durations')
    out = {}
    if 'cells' in spec:
        for d, cells in spec['cells'].items():
            if d not in DIRECTIONS:
                raise ContentError(where, field + '.cells', 'unbekannte Richtung "%s"' % d)
            out[d] = {'cells': [tuple(_pair(c, field + '.cells.' + d, where)) for c in cells]}
    elif 'row' in spec:
        dirs = spec.get('dirs')
        if dirs is None:
            dirs = [d for d in directions if d not in mirror]
        row = spec['row']
        col0 = spec.get('col', 0)
        n = spec.get('frames', 1)
        if not isinstance(row, int) or not isinstance(col0, int) or not isinstance(n, int) or n < 1:
            raise ContentError(where, field, 'row, col und frames müssen ganze Zahlen sein (frames >= 1)')
        for k, d in enumerate(dirs):
            if d not in DIRECTIONS:
                raise ContentError(where, field + '.dirs', 'unbekannte Richtung "%s"' % d)
            out[d] = {'cells': [(col0 + c, row + k) for c in range(n)]}
    else:
        raise ContentError(where, field, 'braucht "row" (Kurzform) oder "cells" (ausführlich)')
    for d, a in out.items():
        a['mirror_of'] = None
        a['fps'] = fps
        a['loop'] = bool(loop)
        if durations is not None:
            a['durations'] = list(durations)
    return out


def _apply_mirror(anims, directions, mirror):
    for slot, dirs in anims.items():
        for target, source in mirror.items():
            if target not in dirs and source in dirs:
                src = dirs[source]
                e = {k: v for k, v in src.items() if k != 'cells'}
                e['cells'] = list(src['cells'])
                e['mirror_of'] = source
                dirs[target] = e


def preset_anims(name, where):
    p = PRESETS.get(name)
    if p is None:
        raise ContentError(where, 'sprite.preset', 'unbekannte Voreinstellung "%s" (bekannt: %s)' % (name, ', '.join(PRESETS)))
    anims = {'idle': {'cells': {}, 'fps': p['idle_fps']}, 'walk': {'cells': {}, 'fps': p['walk_fps']}}
    for r, d in enumerate(p['directions']):
        anims['idle']['cells'][d] = [[c, r] for c in p['idle']]
        anims['walk']['cells'][d] = [[c, r] for c in p['walk']]
    return anims


def frames_dir_files(folder):
    """{(anim, dir, nr): path} from files '<anim>.<dir>.<nr>.png' (anim may contain dots, e.g. work.forge)."""
    out = {}
    pat = re.compile(r'^(.+)\.(down|left|right|up)\.(\d+)\.png$')
    for fn in sorted(os.listdir(folder)):
        m = pat.match(fn)
        if m:
            out[(m.group(1), m.group(2), int(m.group(3)))] = os.path.join(folder, fn)
    return out


def load_sprite(sprite, char_dir, where):
    """Resolve a `sprite` object (without `use`) into a Sprite. Raises ContentError."""
    if not isinstance(sprite, dict):
        raise ContentError(where, 'sprite', 'erwartet ein Objekt')
    directions = list(sprite.get('directions') or DIRECTIONS)
    for d in directions:
        if d not in DIRECTIONS:
            raise ContentError(where, 'sprite.directions', 'unbekannte Richtung "%s"' % d)
    mirror = dict(sprite.get('mirror') or {})
    for t, s in mirror.items():
        if t not in DIRECTIONS or s not in DIRECTIONS or t == s:
            raise ContentError(where, 'sprite.mirror', 'ungültiger Eintrag "%s": "%s"' % (t, s))
    if 'frames_dir' in sprite:
        return _load_frames_dir(sprite, char_dir, where, directions, mirror)
    if 'sheet' not in sprite:
        raise ContentError(where, 'sprite', 'braucht "sheet", "frames_dir" oder "use"')
    sheet_path = os.path.join(char_dir, sprite['sheet'])
    try:
        img = px.Img.load(sheet_path)
    except FileNotFoundError:
        raise ContentError(where, 'sprite.sheet', 'Datei "%s" fehlt' % sprite['sheet'])
    except (AssertionError, ValueError, KeyError, OSError) as e:
        raise ContentError(where, 'sprite.sheet', 'Bild nicht lesbar (%s)' % e)
    preset = sprite.get('preset')
    offset = _pair(sprite.get('offset', [0, 0]), 'sprite.offset', where)
    gap = _pair(sprite.get('gap', [0, 0]), 'sprite.gap', where)
    if 'cell' in sprite:
        cell = _pair(sprite['cell'], 'sprite.cell', where, 1)
    elif preset:
        p = PRESETS.get(preset)
        if p is None:
            raise ContentError(where, 'sprite.preset', 'unbekannte Voreinstellung "%s"' % preset)
        cell = [(img.w - offset[0]) // p['cols'], (img.h - offset[1]) // p['rows']]
    else:
        raise ContentError(where, 'sprite.cell', 'fehlt (Zellgröße [breite, höhe])')
    if cell[0] > MAX_CELL or cell[1] > MAX_CELL:
        raise ContentError(where, 'sprite.cell', 'Zelle größer als %d Pixel' % MAX_CELL)
    anchor = _pair(sprite['anchor'], 'sprite.anchor', where) if 'anchor' in sprite else [cell[0] // 2, cell[1] - 2]
    raw = {}
    if preset:
        raw.update(preset_anims(preset, where))
    raw.update(sprite.get('anims') or {})
    anims = {name: _expand_anim(name, spec, directions, mirror, where) for name, spec in raw.items()}
    _apply_mirror(anims, directions, mirror)

    def source(slot, d, i, cell_rc):
        c, r = cell_rc
        x = offset[0] + c * (cell[0] + gap[0])
        y = offset[1] + r * (cell[1] + gap[1])
        if x < 0 or y < 0 or x + cell[0] > img.w or y + cell[1] > img.h:
            raise ContentError(where, 'sprite.anims.' + slot, 'Zelle [%d, %d] (%s) liegt außerhalb des Bildes (%dx%d)' % (c, r, d, img.w, img.h))
        return img.crop(x, y, cell[0], cell[1])

    sp = Sprite(cell, anchor, anims, directions, mirror, source)
    sp.sheet_size = (img.w, img.h)
    sp.layout = {'offset': offset, 'gap': gap}
    return sp


def _load_frames_dir(sprite, char_dir, where, directions, mirror):
    folder = os.path.join(char_dir, sprite['frames_dir'])
    if not os.path.isdir(folder):
        raise ContentError(where, 'sprite.frames_dir', 'Ordner "%s" fehlt' % sprite['frames_dir'])
    files = frames_dir_files(folder)
    if not files:
        raise ContentError(where, 'sprite.frames_dir', 'keine Dateien nach dem Muster <anim>.<richtung>.<nr>.png')
    imgs = {}
    size = None
    for key, path in files.items():
        im = px.Img.load(path)
        if size is None:
            size = (im.w, im.h)
        elif (im.w, im.h) != size:
            raise ContentError(where, 'sprite.frames_dir', 'Bild %s hat %dx%d, erwartet %dx%d (alle gleich groß)' % (os.path.basename(path), im.w, im.h, size[0], size[1]))
        imgs[key] = im
    cell = list(size)
    if sprite.get('cell') and list(sprite['cell']) != cell:
        raise ContentError(where, 'sprite.cell', 'weicht von der Bildgröße %dx%d ab' % size)
    if cell[0] > MAX_CELL or cell[1] > MAX_CELL:
        raise ContentError(where, 'sprite.cell', 'Zelle größer als %d Pixel' % MAX_CELL)
    anchor = _pair(sprite['anchor'], 'sprite.anchor', where) if 'anchor' in sprite else [cell[0] // 2, cell[1] - 2]
    anims = {}
    for (name, d, nr) in sorted(files):
        a = anims.setdefault(name, {}).setdefault(d, {'cells': [], 'mirror_of': None})
        a['cells'].append((nr, 0))
    meta = sprite.get('anims') or {}
    for name, dirs in anims.items():
        m = meta.get(name, {})
        for d, a in dirs.items():
            nrs = [c for c, _ in a['cells']]
            if nrs != list(range(len(nrs))):
                raise ContentError(where, 'sprite.frames_dir', 'Nummern von %s.%s sind nicht lückenlos ab 0' % (name, d))
            a['fps'] = m.get('fps', DEFAULT_FPS)
            a['loop'] = bool(m.get('loop', True))
            if 'durations' in m:
                a['durations'] = list(m['durations'])
    _apply_mirror(anims, directions, mirror)

    def source(slot, d, i, cell_rc):
        return imgs[(slot, d, cell_rc[0])]

    sp = Sprite(cell, anchor, anims, directions, mirror, source)
    sp.sheet_size = None
    sp.layout = {}
    return sp


# ----------------------------------------------------------------------------- content tree
class Content:
    """All packages under a content/ folder, loaded without checking (validate does that)."""

    def __init__(self, root):
        self.root = root
        self.characters = {}   # id -> {'dir', 'data'}
        self.maps = {}         # key ('lager' or 'lager/zelt') -> {'dir', 'data', 'parent'}
        self.themes = {}       # id -> {'dir', 'data'}
        self.errors = []       # ContentError raised while loading
        self._scan()

    def _dirs(self, *parts):
        base = os.path.join(self.root, *parts)
        if not os.path.isdir(base):
            return []
        return sorted(d for d in os.listdir(base) if not d.startswith(('.', '_')) and os.path.isdir(os.path.join(base, d)))

    def _load(self, store, key, d, fname, parent=None):
        path = os.path.join(d, fname)
        try:
            data = load_json(path)
        except ContentError as e:
            self.errors.append(e)
            data = None
        store[key] = {'dir': d, 'data': data, 'file': path, 'parent': parent}

    def _scan(self):
        for cid in self._dirs('characters'):
            self._load(self.characters, cid, os.path.join(self.root, 'characters', cid), 'character.json')
        for mid in self._dirs('maps'):
            d = os.path.join(self.root, 'maps', mid)
            self._load(self.maps, mid, d, 'map.json')
            idir = os.path.join(d, 'interiors')
            if os.path.isdir(idir):
                for iid in sorted(os.listdir(idir)):
                    if os.path.isdir(os.path.join(idir, iid)):
                        self._load(self.maps, mid + '/' + iid, os.path.join(idir, iid), 'map.json', parent=mid)
        for tid in self._dirs('themes'):
            self._load(self.themes, tid, os.path.join(self.root, 'themes', tid), 'theme.json')

    # -- sprites
    def sprite_owner(self, cid, _seen=None):
        """Follow `use` links. Returns the id that owns picture data, or None (no sprite), or raises ContentError."""
        _seen = _seen or []
        pkg = self.characters.get(cid)
        if pkg is None or pkg['data'] is None:
            raise ContentError('characters/%s' % cid, 'sprite.use', 'Figur "%s" fehlt' % cid)
        sp = pkg['data'].get('sprite')
        if sp is None:
            return None
        if 'use' in sp:
            if cid in _seen:
                raise ContentError(pkg['file'], 'sprite.use', 'Kreis aus use-Verweisen (%s)' % ' -> '.join(_seen + [cid]))
            return self.sprite_owner(sp['use'], _seen + [cid])
        return cid

    def sprite(self, cid):
        """Resolved Sprite of the owner of `cid`'s picture data, or None."""
        owner = self.sprite_owner(cid)
        if owner is None:
            return None
        pkg = self.characters[owner]
        sp = load_sprite(pkg['data']['sprite'], pkg['dir'], pkg['file'])
        sp.owner = owner
        return sp

    def fallback_character(self):
        for t in self.themes.values():
            if t['data'] and t['data'].get('fallback_character'):
                return t['data']['fallback_character']
        return None
