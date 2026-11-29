"""formats: load theme packages (Spec 01) and resolve the short forms into one uniform description.

Content is a set of themes, one folder each: content/themes/<id>/ with theme.json, characters/<cid>/,
maps/<mid>/ (interiors in maps/<mid>/interiors/<iid>/), dialog/, fonts/, sounds/, music/, ui/ and CREDITS.md.
A theme names its parent with "extends"; the one theme without "extends" is the base theme and fills every gap.
`Content.view(tid)` resolves a theme against its chain: characters and maps by id (the nearest theme wins, whole
folders), theme.json key by key (objects merge, lists and plain values replace, null means "none").

A figure's sprite resolves to a `Sprite`: a cell size, an anchor and, for every (slot, direction), a list of
cells plus timing. `Sprite.frame(slot, dir, i)` returns the picture of one frame (an px.Img of cell size);
mirrored directions are produced by flipping the source direction. A close-up resolves to a `Closeup` with the
same `frame(slot, i)` access (one direction).
"""
import json
import os
import re

import px

DIRECTIONS = ('down', 'left', 'right', 'up')
ID_RE = re.compile(r'^[a-z0-9_-]{1,32}$')
MAX_CELL = 256
DEFAULT_FPS = 8

LANGS = ('en', 'de')            # languages of the texts of a theme; English is the default and the substitute
DEFAULT_LANG = 'en'
# Close-up slots (Spec 04 section 5, Spec 01 section 12): the engine asks for these three, and only these are baked
# (the one list of what the dialog view uses: ui/dialog.js slotOf). The emotion slots are reserved names
# (dialog.<emotion>, the set of the image generator, assets-with-tools.md): validate checks their pictures, the build
# leaves them out and names them under "unbaked" of the close-up, so a later package can switch them on here.
DIALOG_SLOTS = ('dialog.idle', 'dialog.talk', 'dialog.think')
EMOTIONS = ('happy', 'proud', 'thinking', 'focused', 'curious', 'flustered', 'worried', 'scared', 'surprised',
            'confused', 'sad', 'annoyed', 'tired', 'determined', 'laughing', 'smug', 'relieved', 'excited', 'sleepy',
            'shy', 'crying', 'skeptical', 'bored', 'dizzy', 'apologetic', 'flirty')
# Pictures of the dialog view (backgrounds, close-ups, title, frames) are fitted by whole factors (centred, never
# distorted). The build writes every factor from 1 up to the one that fills this screen (device pixels), at least
# the largest world step and at most DIALOG_MAX_FACTOR. A close-up is drawn at the factor of the background, top
# aligned and cut at the bottom, so it goes up to the factor at which it covers the screen's height (512 x 672: 4,
# 2048 x 2688 on 3840 x 2160) and never wider than the screen (closeup_factors).
DIALOG_MAX_DEVICE = (3840, 2160)
DIALOG_MAX_FACTOR = 16
ACTIVITIES = ('code', 'read', 'plan', 'test', 'research', 'shell', 'delegate', 'rest')   # Spec 01 section 5
ASSET_EXT = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.mp3', '.ogg', '.wav', '.flac', '.ttf', '.otf', '.ttc')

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


def _expand_anim(name, spec, directions, mirror, where, prefix='sprite'):
    """One animation (short or long form) -> {dir: {...}} for the stored directions (mirrors added later)."""
    field = prefix + '.anims.' + name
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


def load_sprite(sprite, char_dir, where, prefix='sprite'):
    """Resolve a `sprite` object (without `use`) into a Sprite. Raises ContentError. prefix names the field in
    messages ("sprite", or "closeup" for the raster form of a close-up)."""
    if not isinstance(sprite, dict):
        raise ContentError(where, prefix, 'erwartet ein Objekt')
    directions = list(sprite.get('directions') or DIRECTIONS)
    for d in directions:
        if d not in DIRECTIONS:
            raise ContentError(where, prefix + '.directions', 'unbekannte Richtung "%s"' % d)
    mirror = dict(sprite.get('mirror') or {})
    for t, s in mirror.items():
        if t not in DIRECTIONS or s not in DIRECTIONS or t == s:
            raise ContentError(where, prefix + '.mirror', 'ungültiger Eintrag "%s": "%s"' % (t, s))
    if 'frames_dir' in sprite and prefix == 'sprite':
        return _load_frames_dir(sprite, char_dir, where, directions, mirror)
    if 'sheet' not in sprite:
        raise ContentError(where, prefix, 'braucht "sheet", "frames_dir" oder "use"' if prefix == 'sprite' else 'braucht "sheet"')
    sheet_path = os.path.join(char_dir, sprite['sheet'])
    try:
        img = px.Img.load(sheet_path)
    except FileNotFoundError:
        raise ContentError(where, prefix + '.sheet', 'Datei "%s" fehlt' % sprite['sheet'])
    except (AssertionError, ValueError, KeyError, OSError) as e:
        raise ContentError(where, prefix + '.sheet', 'Bild nicht lesbar (%s)' % e)
    preset = sprite.get('preset')
    offset = _pair(sprite.get('offset', [0, 0]), prefix + '.offset', where)
    gap = _pair(sprite.get('gap', [0, 0]), prefix + '.gap', where)
    if 'cell' in sprite:
        cell = _pair(sprite['cell'], prefix + '.cell', where, 1)
    elif preset:
        p = PRESETS.get(preset)
        if p is None:
            raise ContentError(where, prefix + '.preset', 'unbekannte Voreinstellung "%s"' % preset)
        cell = [(img.w - offset[0]) // p['cols'], (img.h - offset[1]) // p['rows']]
    else:
        raise ContentError(where, prefix + '.cell', 'fehlt (Zellgröße [breite, höhe])')
    if prefix == 'sprite' and (cell[0] > MAX_CELL or cell[1] > MAX_CELL):
        raise ContentError(where, 'sprite.cell', 'Zelle größer als %d Pixel' % MAX_CELL)
    anchor = _pair(sprite['anchor'], prefix + '.anchor', where) if 'anchor' in sprite else [cell[0] // 2, cell[1] - 2]
    raw = {}
    if preset:
        raw.update(preset_anims(preset, where))
    raw.update(sprite.get('anims') or {})
    anims = {name: _expand_anim(name, spec, directions, mirror, where, prefix) for name, spec in raw.items()}
    _apply_mirror(anims, directions, mirror)

    def source(slot, d, i, cell_rc):
        c, r = cell_rc
        x = offset[0] + c * (cell[0] + gap[0])
        y = offset[1] + r * (cell[1] + gap[1])
        if x < 0 or y < 0 or x + cell[0] > img.w or y + cell[1] > img.h:
            at = '' if prefix == 'closeup' else ' (%s)' % d          # a close-up has one direction: not named
            raise ContentError(where, prefix + '.anims.' + slot, 'Zelle [%d, %d]%s liegt außerhalb des Bildes (%dx%d)' % (c, r, at, img.w, img.h))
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


# ----------------------------------------------------------------------------- texts in several languages
def is_text(v):
    """A text of a theme: a plain string (every language) or {"en": "…", "de": "…"}."""
    if isinstance(v, str):
        return bool(v)
    return isinstance(v, dict) and bool(v) and all(isinstance(x, str) for x in v.values())


def text_of(v, lang=DEFAULT_LANG):
    """The text in `lang`, else English, else the first one; '' for anything else."""
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        for k in (lang, DEFAULT_LANG):
            if isinstance(v.get(k), str) and v[k]:
                return v[k]
        for x in v.values():
            if isinstance(x, str) and x:
                return x
    return ''


def dialog_factors(w, h, scales=(2, 3)):
    """Whole factors a picture of the dialog view is written at: 1 .. K, K = the factor that fills
    DIALOG_MAX_DEVICE, at least the largest world step, at most DIALOG_MAX_FACTOR."""
    k = min(DIALOG_MAX_DEVICE[0] // max(1, w), DIALOG_MAX_DEVICE[1] // max(1, h))
    k = max(k, max(scales) if scales else 1, 1)
    return list(range(1, min(k, DIALOG_MAX_FACTOR) + 1))


def closeup_factors(w, h, scales=(2, 3)):
    """Whole factors a close-up is written at: 1 .. K, K = the smallest factor at which it covers the height of
    DIALOG_MAX_DEVICE (the view cuts it at the bottom), not wider than DIALOG_MAX_DEVICE, at least the largest world
    step, at most DIALOG_MAX_FACTOR."""
    k = min(-(-DIALOG_MAX_DEVICE[1] // max(1, h)), DIALOG_MAX_DEVICE[0] // max(1, w))
    k = max(k, max(scales) if scales else 1, 1)
    return list(range(1, min(k, DIALOG_MAX_FACTOR) + 1))


def load_image(folder, rel, where, field):
    """px.Img of folder/rel or ContentError naming the field."""
    if not isinstance(rel, str) or not rel:
        raise ContentError(where, field, 'erwartet einen Dateinamen')
    try:
        return px.Img.load(os.path.join(folder, rel))
    except FileNotFoundError:
        raise ContentError(where, field, 'Bild "%s" fehlt' % rel)
    except (AssertionError, ValueError, KeyError, OSError, IndexError) as e:
        raise ContentError(where, field, 'Bild "%s" nicht lesbar (%s)' % (rel, e))


# ----------------------------------------------------------------------------- close-ups
def closeup_chain(slot):
    """Close-up slots tried for `slot`: dialog.talk, dialog.think and dialog.<emotion> fall back to dialog.idle."""
    return (slot,) if slot == 'dialog.idle' else (slot, 'dialog.idle')


def is_known_closeup_slot(slot):
    return slot in DIALOG_SLOTS or (slot.startswith('dialog.') and slot[7:] in EMOTIONS)


class Closeup:
    """Resolved close-up. anims: {slot: {'n': frames, 'fps', 'loop'[, 'durations']}}; frame(slot, i) -> Img."""

    def __init__(self, cell, anims, source, form):
        self.cell, self.anims, self._source, self.form = cell, anims, source, form

    def frame(self, slot, i):
        return self._source(slot, i)


def load_closeup(spec, char_dir, where, slots=None):
    """`closeup` of a character.json: a file name (still picture = dialog.idle), a raster like a sprite
    ({"sheet", "cell", "anims": {"dialog.idle": {"row": 0, "frames": 2}}}), or one picture or list of pictures per
    slot ({"images": {"dialog.idle": "closeup/neutral.png", "dialog.talk": ["t0.png", "t1.png"]}}).
    slots: in the form "images" only the pictures of these slots are read (the build; anims still names every
    slot); None reads and checks all of them (validate)."""
    if isinstance(spec, str):
        img = load_image(char_dir, spec, where, 'closeup')
        return Closeup([img.w, img.h], {'dialog.idle': {'n': 1, 'fps': 1, 'loop': True}}, lambda s, i: img, 'still')
    if not isinstance(spec, dict):
        raise ContentError(where, 'closeup', 'erwartet einen Dateinamen oder ein Objekt mit "sheet" oder "images"')
    if 'sheet' in spec:
        sp = {k: v for k, v in spec.items() if k not in ('directions', 'mirror', 'preset', 'anims')}
        sp['directions'] = ['down']
        anims = {}
        for name, a in (spec.get('anims') or {}).items():
            if isinstance(a, dict):
                a = dict(a)
                if 'row' in a:
                    a['dirs'] = ['down']
                if isinstance(a.get('cells'), list):
                    a['cells'] = {'down': a['cells']}
            anims[name] = a
        sp['anims'] = anims
        s = load_sprite(sp, char_dir, where, prefix='closeup')
        out = {}
        for slot, dirs in s.anims.items():
            a = dirs.get('down')
            if not a:
                continue
            e = {'n': len(a['cells']), 'fps': a['fps'], 'loop': a['loop']}
            if a.get('durations'):
                e['durations'] = a['durations']
            out[slot] = e
        return Closeup(list(s.cell), out, lambda slot, i: s.frame(slot, 'down', i), 'sheet')
    if 'images' in spec:
        imgs = spec['images']
        if not isinstance(imgs, dict) or not imgs:
            raise ContentError(where, 'closeup.images', 'erwartet ein Objekt { "<slot>": "<bild>" oder [Bilder] }')
        frames, anims, size = {}, {}, None
        for slot, v in imgs.items():
            f = 'closeup.images.' + slot
            meta = {}
            if isinstance(v, dict):
                meta = v
                v = v.get('files')
            files = [v] if isinstance(v, str) else v
            if not isinstance(files, list) or not files:
                raise ContentError(where, f, 'erwartet einen Dateinamen, eine Liste von Dateinamen oder { "files": [...], "fps": n }')
            lst = []
            for k, rel in enumerate(files):
                if slots is not None and slot not in slots:
                    lst.append(None)
                    continue
                im = load_image(char_dir, rel, where, f if len(files) == 1 else '%s[%d]' % (f, k))
                if size is None:
                    size = (im.w, im.h)
                elif (im.w, im.h) != size:
                    raise ContentError(where, f, 'Bild "%s" ist %dx%d, die anderen %dx%d: alle Bilder einer Nahansicht gleich groß machen'
                                       % (rel, im.w, im.h, size[0], size[1]))
                lst.append(im)
            frames[slot] = lst
            e = {'n': len(lst), 'fps': meta.get('fps', spec.get('fps', 1 if len(lst) == 1 else DEFAULT_FPS)),
                 'loop': bool(meta.get('loop', True))}
            if meta.get('durations') is not None:
                e['durations'] = list(meta['durations'])
            anims[slot] = e
        return Closeup(list(size), anims, lambda slot, i: frames[slot][i], 'images')
    raise ContentError(where, 'closeup', 'braucht "sheet" (Raster) oder "images" (Bild je Slot), oder ist ein Dateiname')


# ----------------------------------------------------------------------------- theme.json: merge and file fields
THEME_PARTS = ('name', 'cast', 'leader', 'messenger', 'fallback_character', 'player_character', 'map_template', 'activity_places',
               'activity_words', 'extra_name', 'lines', 'ui', 'dialog.bg', 'dialog.box', 'dialog.bubble', 'title',
               'sounds', 'music', 'daynight', 'weather', 'view')


def merge(base, over):
    """Objects merge key by key; lists, plain values and null replace."""
    if isinstance(base, dict) and isinstance(over, dict):
        out = dict(base)
        for k, v in over.items():
            out[k] = merge(base[k], v) if k in base else v
        return out
    return over


def theme_files(data):
    """[(field, rel)] of every file a theme.json names (relative to its folder)."""
    out = []
    dg = data.get('dialog') if isinstance(data.get('dialog'), dict) else {}
    if isinstance(dg.get('bg'), str):
        out.append(('dialog.bg', dg['bg']))
    for k in ('box', 'bubble'):
        if isinstance(dg.get(k), dict) and isinstance(dg[k].get('image'), str):
            out.append(('dialog.%s.image' % k, dg[k]['image']))
    if isinstance(data.get('title'), str):
        out.append(('title', data['title']))
    for k, v in (data.get('sounds') or {}).items() if isinstance(data.get('sounds'), dict) else ():
        if isinstance(v, str) and v:
            out.append(('sounds.' + k, v))
    mu = data.get('music') if isinstance(data.get('music'), dict) else {}
    for k in ('day', 'night'):
        for i, v in enumerate(mu.get(k) or [] if isinstance(mu.get(k), list) else []):
            if isinstance(v, str):
                out.append(('music.%s[%d]' % (k, i), v))
    for k, v in weather_layers(data):
        if isinstance(v.get('image'), str) and v['image']:
            out.append(('weather.layers.%s.image' % k, v['image']))
    return out


def weather_layers(data):
    """[(kind, spec)] of the theme's weather pictures (E1: "weather": {"layers": {"rain": {"image", "frames", ...}}}),
    only entries that are objects."""
    w = data.get('weather') if isinstance(data.get('weather'), dict) else {}
    ly = w.get('layers') if isinstance(w.get('layers'), dict) else {}
    return [(k, v) for k, v in sorted(ly.items()) if isinstance(v, dict)]


def _localize(data, tid):
    """Copy of a theme.json whose file fields read "<tid>/<rel>" (relative to content/themes/), so that a merged
    theme still knows which folder each file is in. One activity_words table for all languages (no language key)
    becomes the same table for every language, so that it merges with a parent's tables per language."""
    d = json.loads(json.dumps(data))
    aw = d.get('activity_words')
    if isinstance(aw, dict) and aw and not any(k in LANGS for k in aw):
        d['activity_words'] = {lang: dict(aw) for lang in LANGS}

    def loc(v):
        return '%s/%s' % (tid, v) if isinstance(v, str) and v else v

    dg = d.get('dialog')
    if isinstance(dg, dict):
        if 'bg' in dg:
            dg['bg'] = loc(dg['bg'])
        for k in ('box', 'bubble'):
            if isinstance(dg.get(k), dict) and 'image' in dg[k]:
                dg[k]['image'] = loc(dg[k]['image'])
    if 'title' in d:
        d['title'] = loc(d['title'])
    if isinstance(d.get('sounds'), dict):
        d['sounds'] = {k: loc(v) for k, v in d['sounds'].items()}
    mu = d.get('music')
    if isinstance(mu, dict):
        for k in ('day', 'night'):
            if isinstance(mu.get(k), list):
                mu[k] = [loc(v) for v in mu[k]]
    for _, v in weather_layers(d):
        if 'image' in v:
            v['image'] = loc(v['image'])
    return d


_MISSING = object()


def _get(data, path):
    """Value at path (list of keys) or _MISSING."""
    cur = data
    for p in path:
        if not isinstance(cur, dict) or p not in cur:
            return _MISSING
        cur = cur[p]
    return cur


def _leaves(v, path=()):
    """Key paths (tuples) of every value below an object that is not itself a non-empty object."""
    if isinstance(v, dict) and v:
        for k in sorted(v):
            for p in _leaves(v[k], path + (k,)):
                yield p
    elif path:
        yield path


# ----------------------------------------------------------------------------- content tree
def _subdirs(base):
    if not os.path.isdir(base):
        return []
    return sorted(d for d in os.listdir(base) if not d.startswith(('.', '_')) and os.path.isdir(os.path.join(base, d)))


class Content:
    """All theme packages under a content/ folder, loaded without checking (validate does that)."""

    def __init__(self, root):
        self.root = root
        self.themes = {}       # tid -> {'id', 'dir', 'file', 'data', 'characters': {cid: pkg}, 'maps': {key: pkg}}
        self.defaults = None   # content/defaults.json
        self.defaults_file = os.path.join(root, 'defaults.json')
        self.errors = []       # ContentError raised while loading
        self.legacy = [d for d in ('characters', 'maps') if os.path.isdir(os.path.join(root, d))]
        self._views = {}
        self._scan()

    def _pkg(self, d, fname, tid, key, parent=None):
        path = os.path.join(d, fname)
        try:
            data = load_json(path)
        except ContentError as e:
            self.errors.append(e)
            data = None
        return {'dir': d, 'data': data, 'file': path, 'parent': parent, 'theme': tid, 'key': key}

    def _scan(self):
        if os.path.isfile(self.defaults_file):
            try:
                self.defaults = load_json(self.defaults_file)
            except ContentError as e:
                self.errors.append(e)
        for tid in _subdirs(os.path.join(self.root, 'themes')):
            d = os.path.join(self.root, 'themes', tid)
            t = self._pkg(d, 'theme.json', tid, tid)
            t.update(id=tid, characters={}, maps={})
            for cid in _subdirs(os.path.join(d, 'characters')):
                t['characters'][cid] = self._pkg(os.path.join(d, 'characters', cid), 'character.json', tid, cid)
            for mid in _subdirs(os.path.join(d, 'maps')):
                md = os.path.join(d, 'maps', mid)
                t['maps'][mid] = self._pkg(md, 'map.json', tid, mid)
                for iid in _subdirs(os.path.join(md, 'interiors')):
                    t['maps'][mid + '/' + iid] = self._pkg(os.path.join(md, 'interiors', iid), 'map.json', tid,
                                                           mid + '/' + iid, parent=mid)
            self.themes[tid] = t

    def bases(self):
        """Themes without "extends" (exactly one is right: the base theme)."""
        return [tid for tid, t in sorted(self.themes.items()) if t['data'] is not None and not t['data'].get('extends')]

    def base_theme(self):
        b = self.bases()
        return b[0] if len(b) == 1 else None

    def default_theme(self):
        """content/defaults.json "theme" if it exists, else the base theme."""
        d = (self.defaults or {}).get('theme')
        return d if d in self.themes else self.base_theme()

    def chain(self, tid):
        """[tid, parent, …, base]; stops at a missing parent or a loop (chain_error names it)."""
        out, cur = [], tid
        while cur and cur in self.themes and cur not in out:
            out.append(cur)
            cur = (self.themes[cur]['data'] or {}).get('extends')
        return out

    def chain_error(self, tid):
        out, cur = [], tid
        while cur:
            if cur in out:
                return 'Kreis aus extends-Verweisen (%s)' % ' -> '.join(out + [cur])
            if cur not in self.themes:
                return 'Theme "%s" gibt es nicht (content/themes/%s/ fehlt)' % (cur, cur)
            out.append(cur)
            cur = (self.themes[cur]['data'] or {}).get('extends')
        return None

    def view(self, tid):
        if tid not in self._views:
            self._views[tid] = ThemeView(self, tid)
        return self._views[tid]

    def packages(self):
        """(kind, pkg) of every character and map package of every theme."""
        for tid, t in sorted(self.themes.items()):
            for cid, pkg in sorted(t['characters'].items()):
                yield 'character', pkg
            for key, pkg in sorted(t['maps'].items()):
                yield 'map', pkg

    def theme_file(self, ref):
        """Absolute path of a localized file field ("<tid>/<rel>")."""
        return os.path.join(self.root, 'themes', ref)

    # -- helpers for one theme (the default theme when tid is None)
    def find(self, kind, key, tid=None):
        """(view, pkg) of a character or map: in theme tid (or the default theme), else in the first theme that
        has it; (None, None) when no theme has it."""
        order = [tid] if tid else []
        order += [t for t in [self.default_theme()] + sorted(self.themes) if t and t not in order]
        for t in order:
            if t not in self.themes:
                continue
            v = self.view(t)
            pool = v.characters if kind == 'character' else v.maps
            if key in pool:
                return v, pool[key]
        return None, None


class ThemeView:
    """One theme resolved against its chain. characters/maps: {id: pkg} (pkg['theme'] = the theme it comes from);
    data: merged theme.json (file fields "<tid>/<rel>"); origin: {part: theme id} for THEME_PARTS (and the keys of
    merged objects that come from another theme, "ui.colors.dim"), characters.<id> and maps.<id>."""

    def __init__(self, content, tid):
        self.content, self.tid = content, tid
        self.chain = content.chain(tid)
        self.characters, self.maps = {}, {}
        for t in reversed(self.chain):
            th = content.themes[t]
            self.characters.update(th['characters'])
            for mid in [k for k in th['maps'] if '/' not in k]:
                for k in [k for k in self.maps if k == mid or k.startswith(mid + '/')]:
                    del self.maps[k]              # a map replaces the parent's map of that id with its interiors
            self.maps.update(th['maps'])
        loc = {t: _localize(content.themes[t]['data'] or {}, t) for t in self.chain}
        data = {}
        for t in reversed(self.chain):
            data = merge(data, loc[t])
        own = (content.themes[tid]['data'] or {}) if tid in content.themes else {}
        data.pop('format', None)
        data['id'] = tid
        data['extends'] = own.get('extends') or None
        self.data = data
        # where each part comes from: the nearest theme that has it (an empty object adds nothing and does not
        # count); for objects that merge, every key that comes from another theme than the part is named as well
        # ("ui.colors.dim": "platzhalter")
        self.origin = {}
        for part in THEME_PARTS:
            path = part.split('.')
            has = [t for t in self.chain if _get(loc[t], path) is not _MISSING]
            if not has:
                continue
            full = [t for t in has if _get(loc[t], path) != {}]
            self.origin[part] = full[0] if full else has[-1]
            merged = _get(data, path)
            if isinstance(merged, dict):
                for leaf in _leaves(merged):
                    src = next((t for t in self.chain if _get(loc[t], path + list(leaf)) is not _MISSING), None)
                    if src is not None and src != self.origin[part]:
                        self.origin['.'.join([part] + list(leaf))] = src
        for cid, pkg in sorted(self.characters.items()):
            self.origin['characters.' + cid] = pkg['theme']
        for key, pkg in sorted(self.maps.items()):
            self.origin['maps.' + key] = pkg['theme']

    def file(self, ref):
        return self.content.theme_file(ref)

    def sprite_owner(self, cid, _seen=None):
        """Follow `use` links inside this theme. -> the pkg that owns the picture data, None (no sprite), or raises."""
        _seen = _seen or []
        pkg = self.characters.get(cid)
        if pkg is None or pkg['data'] is None:
            raise ContentError('characters/%s' % cid, 'sprite.use', 'Figur "%s" fehlt' % cid)
        sp = pkg['data'].get('sprite')
        if sp is None:
            return None
        if isinstance(sp, dict) and 'use' in sp:
            if cid in _seen:
                raise ContentError(pkg['file'], 'sprite.use', 'Kreis aus use-Verweisen (%s)' % ' -> '.join(_seen + [cid]))
            return self.sprite_owner(sp['use'], _seen + [cid])
        return pkg

    def sprite(self, cid):
        """Resolved Sprite of the owner of `cid`'s picture data, or None. sprite.owner = (theme, character id)."""
        pkg = self.sprite_owner(cid)
        if pkg is None:
            return None
        sp = load_sprite(pkg['data']['sprite'], pkg['dir'], pkg['file'])
        sp.owner = (pkg['theme'], pkg['key'])
        return sp

    def fallback_character(self):
        fb = self.data.get('fallback_character')
        return fb if isinstance(fb, str) and fb in self.characters else None

    def fallback_sprite_owner(self):
        fb = self.fallback_character()
        try:
            return self.sprite_owner(fb) if fb else None
        except ContentError:
            return None
