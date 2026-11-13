"""check: the validation rules of Spec 01 section 9 for theme packages. Messages are German, name file and field,
say what is wrong and, where it helps, how to fix it (after the arrow).

Themes are checked one by one: each theme's own files, then the theme resolved against its chain (extends) for
everything that can be inherited. A problem of an inherited part is reported once, at the theme it comes from.
"""
import fnmatch
import os
import re
import struct
import wave
from collections import deque

import px
from collision import cells_per_tile, thin_walls, tile_rows
from formats import (ACTIVITIES, ASSET_EXT, CHAINS, ContentError, DIALOG_SLOTS, DIRECTIONS, EMOTIONS, ID_RE, LANGS,
                     MAX_CELL, Content, DEFAULT_LANG, is_known_closeup_slot, is_known_slot, load_closeup, load_image,
                     load_sprite, slot_chain, theme_files)

WEATHER_KINDS = ('clear', 'rain', 'fog', 'snow')     # E1, Spec 04 §15

COLOR_KEYS = ('panel', 'panel_border', 'text', 'dim', 'accent', 'ok', 'warn')     # Spec 01 section 5 "ui.colors"
# hint for a package file that is missing or unreadable (Content.errors), by file name
FILE_HINTS = {
    'theme.json': 'theme.json anlegen: {"format": 1, "id": "<ordnername>", "name": {"en": "…", "de": "…"}, "extends": "platzhalter"}',
    'character.json': 'character.json anlegen: {"format": 1, "id": "<ordnername>", "name": "…"} oder den Ordner entfernen',
    'map.json': 'map.json anlegen (Vorlage: maps/testfeld/map.json im Platzhalter-Theme) oder den Ordner entfernen',
    'defaults.json': '{"format": 1, "theme": "<theme-id>"} eintragen oder die Datei entfernen',
}
ACK_RULE = 'Jede Antwort beginnt mit einem kurzen Satz, der den Auftrag bestätigt'
DOCS = 'docs/themes.md'


class Issue:
    def __init__(self, level, where, field, message, hint=None):
        self.level, self.where, self.field, self.message, self.hint = level, where, field, message, hint

    def __str__(self):
        head = 'FEHLER' if self.level == 'error' else 'Warnung'
        loc = '%s: %s' % (self.where, self.field) if self.field else self.where
        return '%s %s: %s%s' % (head, loc, self.message, ' → %s' % self.hint if self.hint else '')

    def __repr__(self):
        return 'Issue(%r)' % str(self)


# ----------------------------------------------------------------------------- file formats
def font_families(path):
    """Family names (name ids 1 and 16) of a TTF, OTF or TTC file; empty set if it cannot be read."""
    try:
        with open(path, 'rb') as f:
            data = f.read()
        offsets = [0]
        if data[:4] == b'ttcf':
            n = struct.unpack('>I', data[8:12])[0]
            offsets = list(struct.unpack('>%dI' % n, data[12:12 + 4 * n]))
        names = set()
        for off in offsets:
            count = struct.unpack('>H', data[off + 4:off + 6])[0]
            for i in range(count):
                tag, _, toff, _ = struct.unpack('>4sIII', data[off + 12 + 16 * i:off + 28 + 16 * i])
                if tag != b'name':
                    continue
                _, n, stroff = struct.unpack('>HHH', data[toff:toff + 6])
                for j in range(n):
                    pid, _, _, nid, ln, noff = struct.unpack('>HHHHHH', data[toff + 6 + 12 * j:toff + 18 + 12 * j])
                    if nid in (1, 16):
                        raw = data[toff + stroff + noff:toff + stroff + noff + ln]
                        names.add(raw.decode('utf-16-be', 'ignore') if pid in (0, 3) else raw.decode('latin-1', 'ignore'))
        return {s.strip() for s in names if s.strip()}
    except (OSError, struct.error, IndexError):
        return set()


_BR1 = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
_BR2 = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
_SR = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}


def sound_info(path):
    """(seconds, channels, rate) of an MP3 (layer III frames) or WAV file; None for other or unreadable files."""
    try:
        if path.lower().endswith('.wav'):
            with wave.open(path) as w:
                return w.getnframes() / float(w.getframerate()), w.getnchannels(), w.getframerate()
        if not path.lower().endswith('.mp3'):
            return None
        with open(path, 'rb') as f:
            data = f.read()
    except (OSError, wave.Error, EOFError):
        return None
    i = 0
    if data[:3] == b'ID3' and len(data) >= 10:
        i = 10 + ((data[6] & 0x7f) << 21 | (data[7] & 0x7f) << 14 | (data[8] & 0x7f) << 7 | (data[9] & 0x7f))
    samples, rate, channels, frames = 0, None, None, 0
    while i + 4 <= len(data):
        h = int.from_bytes(data[i:i + 4], 'big')
        ver, layer, bri, sri = (h >> 19) & 3, (h >> 17) & 3, (h >> 12) & 15, (h >> 10) & 3
        if (h >> 21) & 0x7ff != 0x7ff or ver == 1 or layer != 1 or bri in (0, 15) or sri == 3:
            if frames:
                break
            i += 1
            continue
        sr = _SR[ver][sri]
        br = (_BR1 if ver == 3 else _BR2)[bri] * 1000
        per = 1152 if ver == 3 else 576
        length = (144 if ver == 3 else 72) * br // sr + ((h >> 9) & 1)
        if length < 4:
            break
        rate, channels = sr, (1 if (h >> 6) & 3 == 3 else 2)
        samples += per
        frames += 1
        i += length
    return (samples / float(rate), channels, rate) if frames else None


class Checker:
    def __init__(self, content):
        self.c = content
        self.issues = []

    def err(self, where, field, msg, hint=None):
        self.issues.append(Issue('error', where, field, msg, hint))

    def warn(self, where, field, msg, hint=None):
        self.issues.append(Issue('warn', where, field, msg, hint))

    def rel(self, path):
        """Path relative to the folder that holds content/ ("content/themes/…"); other strings stay as they are."""
        if not path or not (os.path.isabs(path) or os.path.exists(path)):
            return path
        return os.path.relpath(os.path.abspath(path), os.path.dirname(os.path.abspath(self.c.root)))

    def theme_rel(self, tid, name='theme.json'):
        return self.rel(os.path.join(self.c.root, 'themes', tid, name))

    # ----------------------------------------------------------------- common
    def head(self, pkg):
        """format, id, folder name. Returns the data dict or None when unusable."""
        where = self.rel(pkg['file'])
        d = pkg['data']
        if d is None:
            return None
        if d.get('format') != 1:
            self.err(where, 'format', 'muss 1 sein (ist %r)' % (d.get('format'),), '"format": 1 eintragen')
        folder = os.path.basename(pkg['dir'])
        if 'id' not in d:
            self.err(where, 'id', 'Pflichtfeld fehlt', '"id": "%s" eintragen (gleich dem Ordnernamen)' % folder)
        elif d['id'] != folder:
            self.err(where, 'id', 'Kennung "%s" weicht vom Ordnernamen "%s" ab' % (d['id'], folder),
                     'Ordner umbenennen oder "id": "%s" eintragen' % folder)
        elif not ID_RE.match(str(d['id'])):
            self.err(where, 'id', 'Kennung "%s" ist ungültig (erlaubt: a-z, 0-9, _ und -, 1 bis 32 Zeichen)' % d['id'])
        return d

    def text(self, where, field, v, required=False, what='Text'):
        """A text of a theme: "…" or {"en": "…", "de": "…"} (English is the substitute for every language)."""
        if v is None or v == '':
            if required:
                self.err(where, field, 'Pflichtfeld fehlt', '"%s": "…" oder {"en": "…", "de": "…"} eintragen' % field.split('.')[-1])
            return
        if isinstance(v, str):
            return
        if not isinstance(v, dict) or not v or not all(isinstance(x, str) and x for x in v.values()):
            self.err(where, field, 'erwartet einen %s ("…") oder je Sprache {"en": "…", "de": "…"}' % what)
            return
        for k in v:
            if k not in LANGS:
                self.warn(where, '%s.%s' % (field, k), 'unbekannte Sprache "%s"' % k, 'bekannt: %s' % ', '.join(LANGS))
        if DEFAULT_LANG not in v:
            self.err(where, field, 'Englisch fehlt (Englisch ist der Ersatz für jede Sprache)', '"en": "…" ergänzen')
        for lang in LANGS:
            if lang not in v and lang != DEFAULT_LANG:
                self.warn(where, field, 'Sprache "%s" fehlt, dort erscheint Englisch' % lang, '"%s": "…" ergänzen' % lang)

    def lines(self, where, field, v):
        """lines: {"en": {"greeting": "…", "ack": ["…", …]}, "de": {…}}"""
        if v is None:
            return
        if not isinstance(v, dict) or not v:
            self.err(where, field, 'erwartet {"en": {"greeting": "…", "ack": ["…"]}, "de": {…}}')
            return
        for lang, e in v.items():
            f = '%s.%s' % (field, lang)
            if lang not in LANGS:
                self.warn(where, f, 'unbekannte Sprache "%s"' % lang, 'bekannt: %s' % ', '.join(LANGS))
            if not isinstance(e, dict):
                self.err(where, f, 'erwartet {"greeting": "…", "ack": ["…", …]}')
                continue
            for k in e:
                if k not in ('greeting', 'ack'):
                    self.warn(where, '%s.%s' % (f, k), 'unbekannter Schlüssel, die Engine fragt nie danach', 'bekannt: greeting, ack')
            if 'greeting' in e and not (isinstance(e['greeting'], str) and e['greeting']):
                self.err(where, f + '.greeting', 'erwartet einen Satz ("…")')
            if 'ack' in e:
                a = e['ack']
                if not isinstance(a, list) or not a or not all(isinstance(s, str) and s for s in a):
                    self.err(where, f + '.ack', 'erwartet eine Liste kurzer Sätze ["…", "…"]',
                             'mehrere Bestätigungen wie "Alright, I\'ll look into that." eintragen')
                elif any(len(s) > 80 for s in a):
                    self.warn(where, f + '.ack', 'ein Satz ist länger als 80 Zeichen', 'Bestätigungen kurz halten (eine Zeile)')
        if DEFAULT_LANG not in v:
            self.err(where, field, 'Englisch fehlt (Englisch ist der Ersatz für jede Sprache)',
                     '"%s": {"greeting": "…", "ack": ["…"]} ergänzen' % DEFAULT_LANG)
        for lang in LANGS:
            if lang not in v and lang != DEFAULT_LANG:
                self.warn(where, field, 'Sprache "%s" fehlt, dort erscheinen die englischen Sätze' % lang,
                          '"%s": {"greeting": "…", "ack": ["…"]} ergänzen' % lang)

    @staticmethod
    def file_hint(message):
        """Hint for a missing or unreadable picture, None for other messages."""
        if 'fehlt' in message and ('Bild' in message or 'Datei' in message):
            return 'Datei anlegen (PNG in Zeichengröße) oder den Eintrag entfernen'
        if 'nicht lesbar' in message:
            return 'als PNG mit 8 Bit je Kanal speichern (magick in.png PNG32:out.png)'
        return None

    def content_err(self, e, hint=None):
        """Report a ContentError of a loader, with the hint for missing or unreadable pictures."""
        self.err(e.where, e.field, e.message, hint or self.file_hint(e.message))

    def image(self, where, field, folder, rel):
        """px.Img or None (error reported)."""
        try:
            return load_image(folder, rel, where, field)
        except ContentError as e:
            self.content_err(e)
            return None

    # ----------------------------------------------------------------- characters
    def character(self, view, pkg):
        where = self.rel(pkg['file'])
        d = self.head(pkg)
        if d is None:
            return
        self.text(where, 'name', d.get('name'), required=True, what='Namen')
        self.text(where, 'role', d.get('role'), what='Rollennamen')
        tc = d.get('tag_color')
        if tc is not None:
            try:
                px.col(tc)
            except (ValueError, IndexError, TypeError, AttributeError):
                self.err(where, 'tag_color', 'keine Farbe "#rrggbb": %r' % (tc,))
        if d.get('persona'):
            path = os.path.join(pkg['dir'], d['persona'])
            if not os.path.isfile(path):
                self.err(where, 'persona', 'Datei "%s" fehlt' % d['persona'], 'persona.md nach der Vorlage in %s anlegen' % DOCS)
            else:
                with open(path, encoding='utf-8', errors='replace') as f:
                    if ACK_RULE not in f.read():
                        self.warn(where, 'persona', 'die feste Regel zur Bestätigung fehlt in "%s"' % d['persona'],
                                  'unter "## Regeln" ergänzen: "- %s, in der Sprache des Nutzers."' % ACK_RULE)
        if d.get('portrait'):
            self.image(where, 'portrait', pkg['dir'], d['portrait'])
        if 'greeting' in d:
            self.warn(where, 'greeting', 'veraltet: eine Begrüßung für alle Sprachen (erscheint weiter, wenn "lines" '
                      'keine Begrüßung hat, vor der des Themes)',
                      'in "lines": {"en": {"greeting": "…"}, "de": {"greeting": "…"}} verschieben')
        self.lines(where, 'lines', d.get('lines'))
        if d.get('closeup') is not None:
            self.closeup(where, d['closeup'], pkg)
        sp = d.get('sprite')
        if sp is None:
            return
        if not isinstance(sp, dict):
            self.err(where, 'sprite', 'erwartet ein Objekt')
            return
        if 'use' in sp:
            if sp['use'] not in view.characters:
                self.err(where, 'sprite.use', 'Figur "%s" existiert nicht (auch nicht in den Themes, von denen "%s" erbt)'
                         % (sp['use'], view.tid))
                return
            try:
                view.sprite_owner(pkg['key'])
            except ContentError as e:
                self.err(where, e.field, e.message)
            return
        self.sprite(where, sp, pkg)

    def sprite(self, where, sp, pkg):
        try:
            s = load_sprite(sp, pkg['dir'], where)
        except ContentError as e:
            self.content_err(e)
            return
        ax, ay = s.anchor
        if not (0 <= ax < s.cell[0] and 0 <= ay < s.cell[1]):
            self.err(where, 'sprite.anchor', 'Ankerpunkt [%d, %d] liegt außerhalb der Zelle %dx%d' % (ax, ay, s.cell[0], s.cell[1]),
                     'Bodenkontakt (Mitte zwischen den Füßen) in Zellkoordinaten angeben')
        for slot, dirs in s.anims.items():
            if not is_known_slot(slot):
                self.warn(where, 'sprite.anims.' + slot, 'unbekannter Slot, die Engine fragt nie danach',
                          'bekannt: %s, work.<ortsart>' % ', '.join(CHAINS))
            msg = self.anim_error(where, s, slot, dirs)
            if msg:
                self.err(msg[0], msg[1], msg[2], 'Zeile und Spalte in "anims" an das Bild anpassen oder das Bild erweitern'
                         if 'außerhalb des Bildes' in msg[2] else None)
        if 'idle' not in s.anims or not s.anims['idle']:
            self.err(where, 'sprite.anims', 'Pflicht-Slot "idle" fehlt', '"idle": {"row": 0, "frames": 1} eintragen (ein Bild genügt)')
        missing = []
        for slot in CHAINS:
            if slot not in s.anims:
                repl = next((n for n in slot_chain(slot)[1:] if n in s.anims), 'idle')
                missing.append('%s (ersetzt durch %s)' % (slot, repl))
        if missing and 'idle' in s.anims:
            self.warn(where, 'sprite.anims', 'fehlende Slots: ' + ', '.join(missing))

    def anim_error(self, where, s, slot, dirs, prefix='sprite'):
        """First problem of one animation as (file, field, message), or None."""
        for d, a in dirs.items():
            f = '%s.anims.%s.%s' % (prefix, slot, d)
            if not a['cells']:
                return (where, f, 'keine Frames')
            if not isinstance(a['fps'], (int, float)) or isinstance(a['fps'], bool) or a['fps'] <= 0:
                return (where, '%s.anims.%s.fps' % (prefix, slot), 'fps muss größer als 0 sein')
            if a.get('durations') and len(a['durations']) != len(a['cells']):
                return (where, '%s.anims.%s.durations' % (prefix, slot), 'Anzahl der Werte passt nicht zur Zahl der Frames')
            for i in range(len(a['cells'])):
                try:
                    s.frame(slot, d, i)
                except ContentError as e:
                    return (e.where, e.field, e.message)
                except KeyError:
                    return (where, f, 'Frame %d fehlt' % i)
        return None

    def closeup(self, where, spec, pkg):
        try:
            cu = load_closeup(spec, pkg['dir'], where)
        except ContentError as e:
            hint = None
            if 'gleich groß' in e.message:
                hint = 'alle Bilder der Nahansicht auf dieselbe Größe bringen (Leinwand erweitern, nicht skalieren)'
            elif 'fehlt' in e.message and ('Bild' in e.message or 'Datei' in e.message):
                hint = 'Datei anlegen (PNG in Zeichengröße, Nahansicht der Figur) oder den Eintrag "closeup" entfernen ' \
                       '(dann zeigt die Dialogansicht das Sprite vergrößert)'
            self.content_err(e, hint)
            return
        field = 'closeup' if cu.form == 'still' else ('closeup.anims' if cu.form == 'sheet' else 'closeup.images')
        for slot, a in cu.anims.items():
            if not is_known_closeup_slot(slot):
                hint = 'für das Ruhebild "dialog.idle" nehmen' if slot == 'dialog.neutral' else \
                    'bekannt: %s und dialog.<gefühl> (%s …)' % (', '.join(DIALOG_SLOTS), ', '.join(EMOTIONS[:4]))
                self.warn(where, '%s.%s' % (field, slot), 'unbekannter Slot der Nahansicht, die Engine fragt nie danach', hint)
            if not isinstance(a['fps'], (int, float)) or isinstance(a['fps'], bool) or a['fps'] <= 0:
                self.err(where, '%s.%s.fps' % (field, slot), 'fps muss größer als 0 sein')
            if a.get('durations') and len(a['durations']) != a['n']:
                self.err(where, '%s.%s.durations' % (field, slot), 'Anzahl der Werte passt nicht zur Zahl der Frames')
            for i in range(a['n']):
                try:
                    cu.frame(slot, i)
                except ContentError as e:
                    self.err(e.where, e.field, e.message, 'Zeile und Spalte in "anims" an das Bild anpassen oder das Bild erweitern'
                             if 'außerhalb des Bildes' in e.message else None)
                    break
        if 'dialog.idle' not in cu.anims:
            self.err(where, field, 'Slot "dialog.idle" fehlt (das Ruhebild der Nahansicht, Ersatz für alle anderen)',
                     '"dialog.idle" ergänzen' + (' (zum Beispiel das neutrale Bild)' if cu.form == 'images' else ''))

    # ----------------------------------------------------------------- maps
    def collision(self, pkg):
        """-> list of strings or None (error reported)."""
        where = self.rel(pkg['file'])
        col = pkg['data'].get('collision')
        if isinstance(col, str):
            im = self.image(where, 'collision', pkg['dir'], col)
            if im is None:
                return None
            return [''.join('#' if im.p[y * im.w + x][3] >= 128 else '.' for x in range(im.w)) for y in range(im.h)]
        if not isinstance(col, list) or not all(isinstance(r, str) for r in col):
            self.err(where, 'collision', 'erwartet eine Liste von Zeilen oder einen Dateinamen')
            return None
        return col

    def in_grid(self, grid, x, y):
        return 0 <= y < len(grid) and 0 <= x < len(grid[y])

    def walkable(self, grid, x, y):
        return self.in_grid(grid, x, y) and grid[y][x] == '.'

    def tile_ok(self, where, field, grid, p):
        if not (isinstance(p, (list, tuple)) and len(p) >= 2 and all(isinstance(n, int) for n in p[:2])):
            self.err(where, field, 'erwartet [x, y] in Kacheln')
            return False
        if not self.walkable(grid, p[0], p[1]):
            self.err(where, field, 'Kachel [%d, %d] ist nicht begehbar (außerhalb oder gesperrt)' % (p[0], p[1]),
                     'eine Kachel wählen, auf deren Ankerpunkt der Fußkasten keine gesperrte Zelle von collision '
                     'berührt (collision_px)' if getattr(self, 'fine', False) else 'eine Kachel mit "." in collision wählen')
            return False
        return True

    def map(self, view, pkg):
        where = self.rel(pkg['file'])
        d = self.head(pkg)
        if d is None:
            return
        for f in ('tile', 'size', 'layers', 'collision', 'spawns'):
            if f not in d:
                self.err(where, f, 'Pflichtfeld fehlt')
        self.text(where, 'name', d.get('name'), required=True, what='Kartennamen')
        tile, size = d.get('tile'), d.get('size')
        if 'tile' in d and not (isinstance(tile, int) and not isinstance(tile, bool) and tile > 0):
            self.err(where, 'tile', 'muss eine positive ganze Zahl sein')
            tile = None
        if 'size' in d and not (isinstance(size, list) and len(size) == 2 and all(isinstance(n, int) and n > 0 for n in size)):
            self.err(where, 'size', 'erwartet [breite, höhe] in Kacheln')
            size = None
        layers = d.get('layers') or {}
        if not isinstance(layers, dict):
            self.err(where, 'layers', 'erwartet ein Objekt')
            layers = {}
        if layers.get('ground') is None and 'layers' in d:
            self.err(where, 'layers.ground', 'Pflichtfeld fehlt', '"ground": "ground.png" eintragen')
        for lname in ('ground', 'front', 'night_ground', 'night_front'):
            fn = layers.get(lname)
            if not fn:
                continue
            im = self.image(where, 'layers.' + lname, pkg['dir'], fn)
            if im is not None and size and tile and (im.w, im.h) != (size[0] * tile, size[1] * tile):
                self.err(where, 'layers.' + lname, 'Bild ist %dx%d, erwartet %dx%d (size x tile)' % (im.w, im.h, size[0] * tile, size[1] * tile),
                         'Bild auf genau %dx%d Pixel bringen oder size/tile anpassen' % (size[0] * tile, size[1] * tile))
        grid = self.collision(pkg)
        # collision_px (W1, Spec 01 section 4): drawing pixels per collision cell, divides tile; k cells per tile side
        k = cells_per_tile(tile, d.get('collision_px')) if tile else 1
        if 'collision_px' in d and (d['collision_px'] is None or k is None):    # null is no value either
            self.err(where, 'collision_px', 'muss eine ganze Zahl ab 1 sein, die tile (%r) teilt, ist %r' % (tile, d['collision_px']),
                     'weglassen (eine Zelle je Kachel) oder einen Teiler von tile eintragen (bei tile 32 zum Beispiel 8)')
        self.fine = bool(k and k > 1)
        if grid is not None and size and k:
            rows, cols = size[1] * k, size[0] * k
            why = ('size[1]', 'size[0]') if k == 1 else ('size[1] × tile / collision_px', 'size[0] × tile / collision_px')
            if len(grid) != rows:
                self.err(where, 'collision', '%d Zeilen, erwartet %d (%s)' % (len(grid), rows, why[0]))
            for y, row in enumerate(grid):
                if len(row) != cols:
                    self.err(where, 'collision', 'Zeile %d hat %d Zeichen, erwartet %d (%s)' % (y, len(row), cols, why[1]))
                    break
        spawns = d.get('spawns') if isinstance(d.get('spawns'), dict) else {}
        if 'spawns' in d and 'default' not in spawns:
            self.err(where, 'spawns.default', 'Pflichtfeld fehlt', '"default": [x, y, "down"] auf einer begehbaren Kachel eintragen')
        usable = grid is not None and size is not None and bool(k) and len(grid) == size[1] * k \
            and all(len(r) == size[0] * k for r in grid)
        if usable:
            walls = thin_walls(grid, k, tile) if k > 1 else []
            if walls:
                self.warn(where, 'collision', '%d Paar(e) benachbarter freier Kacheln mit gesperrten Zellen zwischen den '
                          'Ankerpunkten, Figuren auf dem Kachelgitter liefen hindurch: %s' % (len(walls), ', '.join(
                              '%r-%r' % (list(a), list(b)) for a, b in walls[:5]) + (' …' if len(walls) > 5 else '')),
                          'die Zellen zwischen den beiden Kacheln freimachen oder eine der Kacheln sperren')
            grid = tile_rows(grid, k, tile)        # the tile grid with the engine's foot box rule (collision.py)
        reach = set()
        if usable:
            for name, sp in spawns.items():
                self.tile_ok(where, 'spawns.' + name, grid, sp)
            if 'default' in spawns and isinstance(spawns['default'], list) and len(spawns['default']) >= 2 \
                    and self.walkable(grid, *spawns['default'][:2]):
                reach = self.flood(grid, spawns['default'][0], spawns['default'][1])
        for i, pl in enumerate(d.get('places') or []):
            f = 'places[%d]' % i
            if not isinstance(pl, dict) or 'kind' not in pl or 'id' not in pl:
                self.err(where, f, 'braucht "id" und "kind"')
                continue
            if 'name' in pl:
                self.text(where, f + '.name', pl.get('name'), what='Ortsnamen')
            spots = pl.get('spots') or []
            if not spots:
                self.warn(where, f + '.spots', 'Ort "%s" hat keine Arbeitsplätze' % pl['id'])
            for k, s in enumerate(spots):
                at = s.get('at') if isinstance(s, dict) else None
                if at is None:
                    self.err(where, '%s.spots[%d]' % (f, k), '"at" fehlt')
                    continue
                if s.get('face') not in DIRECTIONS:
                    self.err(where, '%s.spots[%d].face' % (f, k), 'Blickrichtung fehlt oder unbekannt', 'eine von: %s' % ', '.join(DIRECTIONS))
                if usable and self.tile_ok(where, '%s.spots[%d].at' % (f, k), grid, at) and tuple(at[:2]) not in reach:
                    self.err(where, '%s.spots[%d].at' % (f, k), 'Arbeitsplatz [%d, %d] ist von spawns.default aus nicht erreichbar' % (at[0], at[1]),
                             'einen Weg in collision freimachen oder den Platz verlegen')
            if pl.get('sign') is not None and not (isinstance(pl['sign'], list) and len(pl['sign']) == 2):
                self.err(where, f + '.sign', 'erwartet [x, y]')
        if usable:
            for name, p in (d.get('homes') or {}).items():
                self.tile_ok(where, 'homes.' + name, grid, p)
            for name, pts in (d.get('points') or {}).items():
                for k, p in enumerate(pts or []):
                    self.tile_ok(where, 'points.%s[%d]' % (name, k), grid, p)
        for name in d.get('residents') or []:
            if name not in view.characters:
                self.err(where, 'residents', 'Bewohner "%s" ist keine Figur des Themes "%s"' % (name, view.tid),
                         'characters/%s/character.json anlegen oder den Namen streichen' % name)
        for name in (d.get('homes') or {}):
            if name not in view.characters:
                self.err(where, 'homes', 'Stammplatz für unbekannte Figur "%s"' % name)
        for i, pr in enumerate(d.get('props') or []):
            self.prop(where, pkg, i, pr)
        lights = d.get('lights')
        if lights is not None and not isinstance(lights, list):
            self.err(where, 'lights', 'erwartet eine Liste [{"at": [x, y], "radius": 3, "color": "#ffc94e"}]')
        for i, l in enumerate(lights if isinstance(lights, list) else []):
            self.light(where, 'lights[%d]' % i, l, need_at=True)
        if d.get('dialog_bg') is not None:
            self.image(where, 'dialog_bg', pkg['dir'], d['dialog_bg'])
        self.areas(where, pkg, d, size)
        self.portals(view, pkg, d, grid if usable else None)

    def areas(self, where, pkg, d, size):
        areas = d.get('areas')
        if areas is None:
            return
        if not isinstance(areas, list):
            self.err(where, 'areas', 'erwartet eine Liste [{"id": "…", "rect": [x, y, breite, höhe], "dialog_bg": "…"}]')
            return
        seen = set()
        for i, a in enumerate(areas):
            f = 'areas[%d]' % i
            if not isinstance(a, dict):
                self.err(where, f, 'erwartet ein Objekt mit "id", "rect" und "dialog_bg"')
                continue
            aid = a.get('id')
            if not (isinstance(aid, str) and ID_RE.match(aid)):
                self.err(where, f + '.id', 'Kennung fehlt oder ist ungültig (a-z, 0-9, _ und -)', '"id": "feuer" (zum Beispiel)')
            elif aid in seen:
                self.err(where, f + '.id', 'Kennung "%s" kommt zweimal vor' % aid)
            seen.add(aid)
            r = a.get('rect')
            if not (isinstance(r, list) and len(r) == 4 and all(isinstance(n, int) and not isinstance(n, bool) for n in r)
                    and r[2] > 0 and r[3] > 0 and r[0] >= 0 and r[1] >= 0):
                self.err(where, f + '.rect', 'erwartet [x, y, breite, höhe] in Kacheln (ganze Zahlen, Breite und Höhe > 0)')
            elif size and (r[0] + r[2] > size[0] or r[1] + r[3] > size[1]):
                self.err(where, f + '.rect', 'Rechteck %r ragt über die Karte (%dx%d Kacheln)' % (r, size[0], size[1]))
            if 'name' in a:
                self.text(where, f + '.name', a.get('name'), what='Bereichsnamen')
            if a.get('dialog_bg') is None:
                self.err(where, f + '.dialog_bg', 'Pflichtfeld fehlt (ein Bereich ist nur für einen eigenen Hintergrund da)',
                         '"dialog_bg": "<bild>.png" (Datei im Kartenordner) eintragen')
            else:
                self.image(where, f + '.dialog_bg', pkg['dir'], a['dialog_bg'])

    def light(self, where, field, l, need_at=False):
        """A light: {"radius": tiles, "color": "#rrggbb"} plus "at": [x, y] (tiles, map lights) or "dx", "dy"
        (pixels from at_px, the light of a prop)."""
        form = '{"at": [x, y], "radius": 3, "color": "#ffc94e"}' if need_at else '{"radius": 3, "color": "#ffc94e", "dx": 0, "dy": -20}'
        if not isinstance(l, dict):
            self.err(where, field, 'erwartet ein Objekt %s' % form)
            return
        r = l.get('radius')
        if r is None:
            self.err(where, field + '.radius', 'Pflichtfeld fehlt (Radius des Lichtscheins in Kacheln)', '"radius": 3 eintragen')
        elif not (isinstance(r, (int, float)) and not isinstance(r, bool) and r > 0):
            self.err(where, field + '.radius', 'muss eine Zahl größer als 0 sein (Kacheln), ist %r' % (r,), '"radius": 3 eintragen')
        if need_at:
            at = l.get('at')
            if at is None:
                self.err(where, field + '.at', 'Pflichtfeld fehlt (Kachel des Lichts)', '"at": [x, y] in Kacheln eintragen')
            elif not (isinstance(at, list) and len(at) == 2 and all(isinstance(n, int) and not isinstance(n, bool) for n in at)):
                self.err(where, field + '.at', 'erwartet [x, y] in Kacheln (ganze Zahlen), ist %r' % (at,))
        for k in ('dx', 'dy'):
            if k in l and not (isinstance(l[k], (int, float)) and not isinstance(l[k], bool)):
                self.err(where, '%s.%s' % (field, k), 'muss eine Zahl sein (Zeichenpixel), ist %r' % (l[k],))
        if l.get('color') is not None:
            try:
                px.col(l['color'])
            except (ValueError, IndexError, TypeError, AttributeError):
                self.err(where, field + '.color', 'keine Farbe "#rrggbb": %r' % (l['color'],), 'weglassen (Standard "#ffc94e") oder "#rrggbb" eintragen')

    def prop(self, where, pkg, i, pr):
        f = 'props[%d]' % i
        if not isinstance(pr, dict) or 'image' not in pr or 'at_px' not in pr:
            self.err(where, f, 'braucht "image" und "at_px"')
            return
        ap = pr['at_px']
        if not (isinstance(ap, list) and len(ap) == 2 and all(isinstance(n, int) and not isinstance(n, bool) for n in ap)):
            self.err(where, f + '.at_px', 'erwartet [x, y] in Zeichenpixeln (ganze Zahlen), ist %r' % (ap,))
        if pr.get('light') is not None:
            self.light(where, f + '.light', pr['light'])
        im = self.image(where, f + '.image', pkg['dir'], pr['image'])
        if im is None:
            return
        n = pr.get('frames', 1)
        if not isinstance(n, int) or n < 1 or im.w % n:
            self.err(where, f + '.frames', 'Bildbreite %d lässt sich nicht in %r gleich breite Frames teilen' % (im.w, n))
            return
        a = pr.get('anchor')
        if a is not None and not (0 <= a[0] < im.w // n and 0 <= a[1] < im.h):
            self.err(where, f + '.anchor', 'Ankerpunkt liegt außerhalb des Bildes')

    def portals(self, view, pkg, d, grid):
        where = self.rel(pkg['file'])
        back = False
        for i, p in enumerate(d.get('portals') or []):
            f = 'portals[%d]' % i
            if not isinstance(p, dict) or 'at' not in p or p.get('kind') not in ('door', 'gate'):
                self.err(where, f, 'braucht "at" und "kind" ("door" oder "gate")')
                continue
            if grid is not None:
                self.tile_ok(where, f + '.at', grid, p['at'])
            if p['kind'] == 'door':
                to = p.get('to')
                tgt = view.maps.get(to)
                if tgt is None:
                    self.err(where, f + '.to', 'Karte "%s" existiert nicht im Theme "%s"' % (to, view.tid),
                             '"<karte>" oder "<karte>/<innenraum>" eines Ordners in maps/ eintragen')
                    continue
                spawn = p.get('spawn', 'default')
                tspawns = (tgt['data'] or {}).get('spawns') or {}
                if spawn not in tspawns:
                    self.err(where, f + '.spawn', 'Karte "%s" hat keinen Spawn "%s"' % (to, spawn),
                             'dort in spawns "%s": [x, y, "down"] eintragen' % spawn)
                if pkg['parent'] is not None and to == pkg['parent']:
                    back = True
        if pkg['parent'] is not None and not back:
            self.err(where, 'portals', 'Innenraum hat kein Portal zurück zur Karte "%s"' % pkg['parent'],
                     '{"at": [x, y], "kind": "door", "to": "%s", "spawn": "<spawn vor der Tür>"} eintragen' % pkg['parent'])

    @staticmethod
    def flood(grid, sx, sy):
        seen = {(sx, sy)}
        q = deque([(sx, sy)])
        while q:
            x, y = q.popleft()
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if (nx, ny) not in seen and 0 <= ny < len(grid) and 0 <= nx < len(grid[ny]) and grid[ny][nx] == '.':
                    seen.add((nx, ny))
                    q.append((nx, ny))
        return seen

    # ----------------------------------------------------------------- themes
    def theme_structure(self):
        """content/defaults.json, the one base theme, extends of every theme. Remembers in self.broken the themes
        whose chain does not end at the base theme (extends missing, unknown or in a loop): for them only the one
        extends error is reported, not the parts that would come from a working chain."""
        self.broken = set()
        if self.c.legacy:
            for d in self.c.legacy:
                self.err('content/%s' % d, '', 'alte Ordnerstruktur: Figuren und Karten gehören jetzt in ein Theme',
                         'nach content/themes/<theme>/%s/ verschieben (%s)' % (d, DOCS))
        if not self.c.themes:
            self.err('content/themes', '', 'kein Theme gefunden', 'content/themes/<id>/theme.json anlegen (Vorlage: %s)' % DOCS)
            return
        bases = self.c.bases()
        if not bases:
            self.err('content/themes', '', 'kein Basis-Theme (ein Theme ohne "extends")',
                     'beim Platzhalter-Theme "extends" weglassen; es füllt jede Lücke')
        elif len(bases) > 1:
            count = {b: sum(1 for t in self.c.themes if self.c.chain(t)[-1:] == [b]) for b in bases}
            base = sorted(bases, key=lambda b: (-count[b], b))[0]
            for b in bases:
                if b != base:
                    self.err(self.theme_rel(b), 'extends', 'fehlt (nur das Basis-Theme "%s" erbt von niemandem; '
                             'alles, was dieses Theme nicht selbst hat, erbt es von dort)' % base,
                             '"extends": "%s" eintragen' % base)
            self.broken |= {t for t in self.c.themes if self.c.chain(t)[-1:] != [base] and not self.c.chain_error(t)}
        for tid, t in sorted(self.c.themes.items()):
            if t['data'] is None:
                continue
            e = self.c.chain_error(tid)
            if e:
                self.broken.add(tid)
                known = ', '.join('"%s"' % x for x in sorted(self.c.themes) if x != tid)
                self.err(self.theme_rel(tid), 'extends', e, 'die Kennung eines vorhandenen Themes eintragen (%s)' % known
                         if known else 'die Kennung eines Ordners aus content/themes/ eintragen')
        if self.c.defaults is not None:
            where = self.rel(self.c.defaults_file)
            if self.c.defaults.get('format') != 1:
                self.err(where, 'format', 'muss 1 sein', '"format": 1 eintragen')
            th = self.c.defaults.get('theme')
            if th is not None and th not in self.c.themes:
                self.err(where, 'theme', 'Theme "%s" gibt es nicht' % th, 'die Kennung eines Ordners aus content/themes/ eintragen')

    def theme(self, tid):
        t = self.c.themes[tid]
        where = self.rel(t['file'])
        d = self.head(t)
        if d is None:
            return
        base = not d.get('extends')
        self.text(where, 'name', d.get('name'), required=True, what='Theme-Namen')
        # own files (relative to this theme's folder)
        for field, rel in theme_files(d):
            if field.startswith(('dialog.box.', 'dialog.bubble.')):
                continue                                   # frame() below checks these pictures
            path = os.path.join(t['dir'], rel)
            if not os.path.isfile(path):
                self.err(where, field, 'Datei "%s" fehlt' % rel, 'Datei anlegen oder den Eintrag entfernen (null = keine)')
            elif field.startswith('sounds.'):
                self.sound(where, field, path, rel)
            elif field.startswith('weather.layers.'):
                self.weather_layer(where, field[len('weather.layers.'):-len('.image')], d, t['dir'], rel)
            elif not field.startswith('music.'):
                self.image(where, field, t['dir'], rel)
        self.weather_specs(where, d)
        dg = d.get('dialog')
        if dg is not None and not isinstance(dg, dict):
            self.err(where, 'dialog', 'erwartet {"bg": "dialog/bg.png", "box": {…}, "bubble": {…}}')
        elif isinstance(dg, dict):
            for k in dg:
                if k not in ('bg', 'box', 'bubble'):
                    self.warn(where, 'dialog.' + k, 'unbekannter Schlüssel', 'bekannt: bg, box, bubble')
            for k in ('box', 'bubble'):
                if dg.get(k) is not None:
                    self.frame(where, 'dialog.' + k, dg[k], t['dir'])
        if base and tid not in self.broken:
            self.base_complete(where, d)
        if not os.path.isfile(os.path.join(t['dir'], 'CREDITS.md')):
            self.err(self.theme_rel(tid, 'CREDITS.md'), '', 'Datei fehlt (Herkunft jeder Datei ist Pflicht, CLAUDE.md "Eigene Inhalte")',
                     'CREDITS.md anlegen: je Bild, Ton und Schrift Herkunft, Werkzeug, Lizenz (%s)' % DOCS)
        else:
            self.credits(tid, t)
        # the theme resolved against its chain; a problem the parent theme has as well is reported there. A theme
        # whose chain is broken gets only the extends error (theme_structure): the rest would follow from it.
        if tid in self.broken:
            return
        own = self.resolved_problems(tid)
        parent = d.get('extends')
        inherited = set(self.resolved_problems(parent)) if parent in self.c.themes and not self.c.chain_error(tid) else set()
        for level, field, msg, hint in own:
            if (level, field, msg, hint) in inherited:
                continue
            (self.err if level == 'error' else self.warn)(where, field, msg, hint)

    def base_complete(self, where, d):
        """The base theme fills every gap: it must have every part a theme needs."""
        need = {'cast': '["<figur>"]', 'leader': '"<figur>"', 'fallback_character': '"<figur mit Sprite>"',
                'player_character': '"<figur>"', 'map_template': '"<karte>"', 'activity_places': '{…}',
                'ui': '{"colors": {…}}', 'dialog': '{"bg": "dialog/bg.png"}'}
        for k, ex in need.items():
            if k not in d:
                self.err(where, k, 'fehlt im Basis-Theme (es füllt jede Lücke der anderen Themes)', '"%s": %s eintragen' % (k, ex))
        cols = (d.get('ui') or {}).get('colors') if isinstance(d.get('ui'), dict) else None
        if isinstance(cols, dict):
            miss = [k for k in COLOR_KEYS if k not in cols]
            if miss:
                self.err(where, 'ui.colors', 'fehlen im Basis-Theme: %s' % ', '.join(miss),
                         'die sieben Pflichtfarben eintragen: %s (backdrop ist freiwillig, Standard Schwarz)' % ', '.join(COLOR_KEYS))
        if isinstance(d.get('dialog'), dict) and not d['dialog'].get('bg'):
            self.err(where, 'dialog.bg', 'fehlt im Basis-Theme (Ersatz-Hintergrund der Dialogansicht)', '"bg": "dialog/bg.png" eintragen')

    def frame(self, where, field, spec, folder):
        """Frame of the box or the bubble: {"image": "dialog/box.png", "border": [links, oben, rechts, unten]}."""
        if not isinstance(spec, dict) or 'image' not in spec:
            self.err(where, field, 'erwartet {"image": "dialog/<datei>.png", "border": [links, oben, rechts, unten]}')
            return
        im = self.image(where, field + '.image', folder, spec['image']) if isinstance(spec.get('image'), str) else None
        b = spec.get('border')
        if not (isinstance(b, list) and len(b) == 4 and all(isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in b)):
            self.err(where, field + '.border', 'erwartet [links, oben, rechts, unten] in Zeichenpixeln (ganze Zahlen)',
                     'Breite der festen Ecken und Ränder des Rahmenbilds angeben')
        elif im is not None and (b[0] + b[2] >= im.w or b[1] + b[3] >= im.h):
            self.err(where, field + '.border', 'Ränder %r lassen in %dx%d keine Mitte übrig' % (b, im.w, im.h),
                     'Ränder kleiner wählen (links + rechts < Breite, oben + unten < Höhe)')

    def sound(self, where, field, path, rel):
        info = sound_info(path)
        if info is None:
            if not rel.lower().endswith(('.mp3', '.wav')):
                self.warn(where, field, '"%s" ist kein MP3 (Spec: MP3, mono, 44,1 kHz)' % rel, 'nach MP3 wandeln: mpv x.wav --o=x.mp3 --oac=libmp3lame')
            else:
                self.warn(where, field, 'Ton "%s" ließ sich nicht prüfen (kein lesbares MP3 oder WAV)' % rel,
                          'als MP3 mono 44,1 kHz neu schreiben: mpv x.wav --o=x.mp3 --oac=libmp3lame')
            return
        secs, ch, rate = info
        if secs >= 15:
            self.err(where, field, 'Ton "%s" ist %.1f s lang; ab 15 s bricht die App ihn ab' % (rel, secs), 'kürzen (unter 2 s)')
        elif secs > 2:
            self.warn(where, field, 'Ton "%s" ist %.1f s lang (Spec: unter 2 s)' % (rel, secs), 'kürzen')
        if ch != 1 or rate != 44100:
            self.warn(where, field, 'Ton "%s" hat %d Kanäle, %d Hz (Spec: mono, 44,1 kHz)' % (rel, ch, rate))

    def weather_specs(self, where, d):
        """E1: "weather": {"kinds": [...], "layers": {"<kind>": {"image", "frames", "fps", "drift"}}} (Spec 01 §5)."""
        w = d.get('weather')
        if w is None:
            return
        if not isinstance(w, dict):
            self.err(where, 'weather', 'erwartet ein Objekt', '{"kinds": ["clear", "rain"], "layers": {…}}')
            return
        kinds = w.get('kinds')
        if kinds is not None and (not isinstance(kinds, list) or any(k not in WEATHER_KINDS for k in kinds)):
            self.err(where, 'weather.kinds', 'erwartet eine Liste aus %s' % ', '.join(WEATHER_KINDS),
                     'z. B. ["clear", "rain", "fog", "snow"]')
        ly = w.get('layers')
        if ly is None:
            return
        if not isinstance(ly, dict):
            self.err(where, 'weather.layers', 'erwartet ein Objekt je Wetterart', '{"rain": {"image": "weather/rain.png", "frames": 4}}')
            return
        for k, v in ly.items():
            f = 'weather.layers.' + k
            if k not in WEATHER_KINDS or k == 'clear':
                self.warn(where, f, 'unbekannte Wetterart', 'bekannt: rain, fog, snow')
            if not isinstance(v, dict) or not isinstance(v.get('image'), str) or not v['image']:
                self.err(where, f, 'erwartet {"image": "<datei>", "frames": n, "fps": n}', 'Bild eintragen oder den Eintrag entfernen')
                continue
            fr = v.get('frames', 1)
            if not isinstance(fr, int) or isinstance(fr, bool) or fr < 1:
                self.err(where, f + '.frames', 'erwartet eine ganze Zahl ab 1', 'Zahl der Bilder im Streifen eintragen')
            fps = v.get('fps', 4)
            if not isinstance(fps, (int, float)) or isinstance(fps, bool) or not 0 < fps <= 8:
                self.err(where, f + '.fps', 'erwartet eine Zahl über 0 bis 8 (Animations-Takt, Spec 02 §5)', 'z. B. 4')
            dr = v.get('drift')
            if dr is not None and (not isinstance(dr, list) or len(dr) != (fr if isinstance(fr, int) else -1) or not all(
                    isinstance(p, list) and len(p) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in p)
                    for p in dr)):
                self.err(where, f + '.drift', 'erwartet je Bild ein Paar [dx, dy] in Zeichenpixeln je Sekunde',
                         'so viele Paare wie "frames", z. B. [[4, 0], [-3, 1]]')

    def weather_layer(self, where, kind, d, folder, rel):
        """The picture of one weather layer `kind` (a key of weather.layers, dots allowed): a strip of `frames` square
        cells."""
        field = 'weather.layers.' + kind
        im = self.image(where, field + '.image', folder, rel)
        spec = d['weather']['layers'][kind]
        fr = spec.get('frames', 1) if isinstance(spec, dict) else 1
        if im is None or not isinstance(fr, int) or isinstance(fr, bool) or fr < 1:
            return
        if im.w % fr or im.w // fr != im.h:
            self.err(where, field + '.image', 'Bild "%s" ist %dx%d: erwartet %d quadratische Kacheln nebeneinander' % (rel, im.w, im.h, fr),
                     'Breite = frames x Höhe')

    def credits(self, tid, t):
        """Every picture, sound and font file is named in CREDITS.md: its path or its file name as a word of its own
        (not as the end of another path), or a folder above it as an entry of its own: in backticks (`maps/hafen/`), as
        a whole table cell or as the first word of a line or list item. A folder that only starts another path or
        stands inside a sentence does not count. Paths may
        start with content/themes/<id>/; an entry in backticks with * or ? is a pattern (`sounds/*.mp3`)."""
        with open(os.path.join(t['dir'], 'CREDITS.md'), encoding='utf-8', errors='replace') as f:
            text = f.read().replace('content/themes/%s/' % tid, '')
        entries = set()
        for x in re.findall(r'`([^`\n]+)`', text):
            entries.add(x.strip())
        for line in text.splitlines():
            line = line.strip()
            if line.startswith('|'):
                entries.update(c.strip().strip('`').strip() for c in line.strip('|').split('|'))
            words = re.sub(r'^(?:[-*+]|\d+\.)\s+', '', line).split()
            if words:                                      # the first word of a line or list item
                entries.add(words[0].strip('`').rstrip(':,;'))
        entries = {e[2:] if e.startswith('./') else e for e in entries if e}
        folders = {e.rstrip('/') for e in entries if '*' not in e and '?' not in e}
        patterns = [e for e in entries if '*' in e or '?' in e]

        def word(name):
            return re.search(r'(?<![\w./-])%s(?![\w/-]|\.\w)' % re.escape(name), text) is not None

        missing = []
        for base, dirs, files in os.walk(t['dir']):
            dirs[:] = sorted(x for x in dirs if not x.startswith(('.', '_')))
            for fn in sorted(files):
                if not fn.lower().endswith(ASSET_EXT):
                    continue
                rel = os.path.relpath(os.path.join(base, fn), t['dir']).replace(os.sep, '/')
                parts = rel.split('/')
                above = ['/'.join(parts[:k]) for k in range(1, len(parts))]
                if not (word(rel) or word(fn) or any(a in folders for a in above)
                        or any(fnmatch.fnmatchcase(rel, p) for p in patterns)):
                    missing.append(rel)
        if missing:
            more = ' (+%d weitere)' % (len(missing) - 8) if len(missing) > 8 else ''
            self.warn(self.theme_rel(tid, 'CREDITS.md'), '', 'nennt diese Dateien nicht: %s%s' % (', '.join(missing[:8]), more),
                      'je Datei eine Zeile mit Pfad, Herkunft, Werkzeug und Lizenz eintragen (ein Ordner als eigener Eintrag, '
                      'in Backticks wie `characters/<figur>/` oder am Zeilenanfang, deckt alles darin)')

    def resolved_problems(self, tid):
        """Problems of the theme resolved against its chain: [(level, field, message, hint)]."""
        if tid not in self.c.themes or self.c.themes[tid]['data'] is None:
            return []
        if not hasattr(self, '_resolved'):
            self._resolved = {}
        if tid in self._resolved:
            return self._resolved[tid]
        out = []

        def e(field, msg, hint=None):
            out.append(('error', field, msg, hint))

        def w(field, msg, hint=None):
            out.append(('warn', field, msg, hint))

        v = self.c.view(tid)
        d = v.data
        chars = v.characters
        cast = d.get('cast')
        if not isinstance(cast, list) or not cast:
            e('cast', 'Besetzung fehlt oder ist leer', '"cast": ["<figur>", …] eintragen')
        else:
            for name in cast:
                if name not in chars:
                    e('cast', 'Figur "%s" existiert nicht' % name, 'characters/%s/character.json anlegen oder aus cast streichen' % name)
        for f in ('leader', 'fallback_character', 'player_character'):
            val = d.get(f)
            if not val:
                e(f, 'Pflichtfeld fehlt', '"%s": "<figur>" eintragen' % f)
            elif val not in chars:
                e(f, 'Figur "%s" existiert nicht' % val, 'characters/%s/character.json anlegen oder eine vorhandene Figur nennen' % val)
        msg = d.get('messenger')               # E2: optional, the messenger from Herdr (Spec 01 §5)
        if msg is not None and (not isinstance(msg, str) or msg not in chars):
            e('messenger', 'Figur "%s" existiert nicht' % msg,
              'eine vorhandene Figur nennen (im Platzhalter-Theme "platzhalter") oder den Eintrag weglassen')
        fb = d.get('fallback_character')
        if fb in chars and chars[fb]['data'] is not None:
            try:
                owner = v.sprite_owner(fb)
            except ContentError:
                owner = None
            if owner is None:
                e('fallback_character', 'Figur "%s" hat kein Sprite, ist aber die Platzhalter-Figur' % fb,
                  'eine Figur mit "sprite" nennen (sie zeigt jede Figur ohne eigenes Sprite)')
        mt = d.get('map_template')
        if not mt:
            e('map_template', 'Pflichtfeld fehlt', '"map_template": "<karte>" eintragen')
        elif mt not in v.maps or '/' in mt:
            e('map_template', 'Karte "%s" existiert nicht' % mt, 'maps/%s/map.json anlegen oder eine vorhandene Karte nennen' % mt)
        ap = d.get('activity_places') if isinstance(d.get('activity_places'), dict) else {}
        for a in ACTIVITIES:
            if a not in ap:
                e('activity_places.' + a, 'Tätigkeit "%s" hat keine Ortsart' % a, '"%s": "<ortsart>" eintragen (z. B. "campfire")' % a)
        aw = d.get('activity_words')          # one table for all languages is already one table per language here
        if aw is not None:
            if not isinstance(aw, dict):
                e('activity_words', 'erwartet {"en": {"code": "…", …}, "de": {…}} oder eine Tabelle {"code": "…", …} für alle Sprachen')
            else:
                for lang, table in aw.items():
                    if lang not in LANGS:
                        w('activity_words.' + lang, 'unbekannte Sprache "%s"' % lang,
                          'bekannt: %s; eine Tabelle für alle Sprachen hat keine Sprach-Schlüssel, nur Tätigkeiten' % ', '.join(LANGS))
                    elif not isinstance(table, dict):
                        e('activity_words.' + lang, 'erwartet {"code": "…", "read": "…", …}')
                    else:
                        for k, word in table.items():
                            if k not in ACTIVITIES:
                                w('activity_words.%s.%s' % (lang, k), 'unbekannte Tätigkeit "%s"' % k, 'bekannt: %s' % ', '.join(ACTIVITIES))
                            elif not (isinstance(word, str) and word):
                                e('activity_words.%s.%s' % (lang, k), 'erwartet ein Wort ("…"), ist %r' % (word,))
                for lang in LANGS:
                    table = aw.get(lang)
                    if not isinstance(table, dict):
                        if lang != DEFAULT_LANG:
                            w('activity_words', 'Sprache "%s" fehlt, dort erscheint Englisch' % lang, '"%s": {"code": "…", …} ergänzen' % lang)
                        continue
                    miss = [a for a in ACTIVITIES if a not in table]
                    if miss:
                        w('activity_words.' + lang, 'Wörter fehlen für: %s (dort steht %s)' % (
                            ', '.join(miss), 'der Name der Tätigkeit' if lang == DEFAULT_LANG else 'das englische Wort'),
                          '"%s": "…" ergänzen' % miss[0])
                if not isinstance(aw.get(DEFAULT_LANG), dict):
                    w('activity_words', 'Englisch fehlt, dort steht der Name der Tätigkeit', '"en": {"code": "…", …} ergänzen')
        en = d.get('extra_name')
        if en is not None:
            self._collect_text(out, 'extra_name', en)
            if isinstance(en, (str, dict)) and not all('{n}' in s for s in ([en] if isinstance(en, str) else en.values()) if isinstance(s, str)):
                w('extra_name', 'ohne "{n}" heißen alle überzähligen Agenten gleich', '"Mercenary {n}" (n zählt je Projekt)')
        self._collect_lines(out, 'lines', d.get('lines'))
        ui = d.get('ui') if isinstance(d.get('ui'), dict) else {}
        for k, val in (ui.get('colors') or {}).items() if isinstance(ui.get('colors'), dict) else ():
            try:
                px.col(val)
            except (ValueError, IndexError, TypeError, AttributeError):
                e('ui.colors.' + k, 'keine Farbe "#rrggbb": %r' % (val,))
        for k in ('font_px', 'border_px'):
            if k in ui and not (isinstance(ui[k], int) and not isinstance(ui[k], bool) and ui[k] >= (1 if k == 'font_px' else 0)):
                e('ui.' + k, 'muss eine ganze Zahl sein (font_px ab 1, border_px ab 0)')
        # view (Spec 01 §5): how close the walking view comes (min_tiles: tiles across the window at least)
        vw = d.get('view')
        if vw is not None and not isinstance(vw, dict):
            e('view', 'erwartet {"min_tiles": 24}')
        elif isinstance(vw, dict):
            for k in vw:
                if k != 'min_tiles':
                    w('view.' + k, 'unbekannter Schlüssel', 'bekannt: min_tiles')
            mt = vw.get('min_tiles')
            if 'min_tiles' in vw and not (isinstance(mt, int) and not isinstance(mt, bool) and mt >= 8):
                e('view.min_tiles', 'muss eine ganze Zahl ab 8 sein, ist %r' % (mt,),
                  'so viele Kacheln müssen mindestens in die Fensterbreite passen (Standard 24; kleiner = näherer Blick)')
        families = None
        for k in ('font', 'title_font'):
            fam = ui.get(k)
            if not fam:
                continue
            if families is None:
                families = set()
                for t in v.chain:
                    fdir = os.path.join(self.c.themes[t]['dir'], 'fonts')
                    if os.path.isdir(fdir):
                        for fn in sorted(os.listdir(fdir)):
                            if fn.lower().endswith(('.ttf', '.otf', '.ttc')):
                                families |= {x.lower() for x in font_families(os.path.join(fdir, fn))}
            if str(fam).lower() not in families:
                w('ui.' + k, 'Schrift "%s" liegt in keinem fonts/ dieses Themes oder seiner Eltern' % fam,
                  'TTF-Datei nach fonts/ legen (Familienname wie in der Datei) oder den Namen einer installierten Schrift prüfen')
        self._resolved[tid] = out
        return out

    def _collect_text(self, out, field, v):
        mark = len(self.issues)
        self.text('', field, v)
        for i in self.issues[mark:]:
            out.append((i.level, i.field, i.message, i.hint))
        del self.issues[mark:]

    def _collect_lines(self, out, field, v):
        mark = len(self.issues)
        self.lines('', field, v)
        for i in self.issues[mark:]:
            out.append((i.level, i.field, i.message, i.hint))
        del self.issues[mark:]

    # ----------------------------------------------------------------- run
    def run(self):
        for e in self.c.errors:
            name = os.path.basename(e.where)
            hint = FILE_HINTS.get(name) if e.message == 'Datei fehlt' else None
            if hint is None and 'JSON' in e.message:
                hint = 'Syntax prüfen (jq . %s zeigt die Stelle; kein Komma nach dem letzten Eintrag)' % self.rel(e.where)
            self.err(self.rel(e.where), e.field, e.message, hint)
        self.theme_structure()
        for tid in sorted(self.c.themes):
            self.theme(tid)
        for kind, pkg in self.c.packages():
            view = self.c.view(pkg['theme'])
            if kind == 'character':
                self.character(view, pkg)
            else:
                self.map(view, pkg)
        return self.issues


def validate(content_root):
    """-> (Content, [Issue])"""
    c = content_root if isinstance(content_root, Content) else Content(content_root)
    return c, Checker(c).run()
