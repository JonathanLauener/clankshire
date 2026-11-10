"""check: the validation rules of Spec 01 section 9. Messages are German and name file and field."""
import os
from collections import deque

import px
from formats import (CHAINS, ContentError, DIRECTIONS, ID_RE, MAX_CELL, Content, is_known_slot, load_sprite, slot_chain)

ACTIVITIES = ('code', 'read', 'plan', 'test', 'research', 'shell', 'delegate', 'rest')   # Spec 01 section 5


class Issue:
    def __init__(self, level, where, field, message):
        self.level, self.where, self.field, self.message = level, where, field, message

    def __str__(self):
        head = 'FEHLER' if self.level == 'error' else 'Warnung'
        loc = '%s: %s' % (self.where, self.field) if self.field else self.where
        return '%s %s: %s' % (head, loc, self.message)

    def __repr__(self):
        return 'Issue(%r)' % str(self)


class Checker:
    def __init__(self, content):
        self.c = content
        self.issues = []

    def err(self, where, field, msg):
        self.issues.append(Issue('error', where, field, msg))

    def warn(self, where, field, msg):
        self.issues.append(Issue('warn', where, field, msg))

    def rel(self, path):
        return os.path.relpath(path, os.path.dirname(self.c.root)) if os.path.isabs(path) else path

    # ----------------------------------------------------------------- common
    def head(self, pkg, key, fname):
        """format, id, folder name. Returns the data dict or None when unusable."""
        where = self.rel(pkg['file'])
        d = pkg['data']
        if d is None:
            return None
        if d.get('format') != 1:
            self.err(where, 'format', 'muss 1 sein (ist %r)' % (d.get('format'),))
        folder = os.path.basename(pkg['dir'])
        if 'id' not in d:
            self.err(where, 'id', 'Pflichtfeld fehlt')
        elif d['id'] != folder:
            self.err(where, 'id', 'Kennung "%s" weicht vom Ordnernamen "%s" ab' % (d['id'], folder))
        elif not ID_RE.match(str(d['id'])):
            self.err(where, 'id', 'Kennung "%s" ist ungültig (erlaubt: a-z, 0-9, _ und -, 1 bis 32 Zeichen)' % d['id'])
        return d

    # ----------------------------------------------------------------- characters
    def character(self, cid, pkg):
        where = self.rel(pkg['file'])
        d = self.head(pkg, cid, 'character.json')
        if d is None:
            return
        if not d.get('name'):
            self.err(where, 'name', 'Pflichtfeld fehlt')
        tc = d.get('tag_color')
        if tc is not None:
            try:
                px.col(tc)
            except (ValueError, IndexError, TypeError):
                self.err(where, 'tag_color', 'keine Farbe "#rrggbb": %r' % (tc,))
        for field in ('persona', 'portrait'):
            if d.get(field) and not os.path.isfile(os.path.join(pkg['dir'], d[field])):
                self.err(where, field, 'Datei "%s" fehlt' % d[field])
        sp = d.get('sprite')
        if sp is None:
            return
        if not isinstance(sp, dict):
            self.err(where, 'sprite', 'erwartet ein Objekt')
            return
        if 'use' in sp:
            if sp['use'] not in self.c.characters:
                self.err(where, 'sprite.use', 'Figur "%s" existiert nicht' % sp['use'])
                return
            try:
                self.c.sprite_owner(cid)
            except ContentError as e:
                self.err(where, e.field, e.message)
            return
        self.sprite(where, sp, pkg)

    def sprite(self, where, sp, pkg):
        try:
            s = load_sprite(sp, pkg['dir'], where)
        except ContentError as e:
            self.err(e.where, e.field, e.message)
            return
        if s.cell[0] > MAX_CELL or s.cell[1] > MAX_CELL:
            self.err(where, 'sprite.cell', 'Zelle größer als %d Pixel' % MAX_CELL)
        ax, ay = s.anchor
        if not (0 <= ax < s.cell[0] and 0 <= ay < s.cell[1]):
            self.err(where, 'sprite.anchor', 'Ankerpunkt [%d, %d] liegt außerhalb der Zelle %dx%d' % (ax, ay, s.cell[0], s.cell[1]))
        for slot, dirs in s.anims.items():
            if not is_known_slot(slot):
                self.warn(where, 'sprite.anims.' + slot, 'unbekannter Slot, die Engine fragt nie danach')
            msg = self.anim_error(where, s, slot, dirs)
            if msg:
                self.err(msg[0], msg[1], msg[2])
        if 'idle' not in s.anims or not s.anims['idle']:
            self.err(where, 'sprite.anims', 'Pflicht-Slot "idle" fehlt')
        missing = []
        for slot in CHAINS:
            if slot not in s.anims:
                repl = next((n for n in slot_chain(slot)[1:] if n in s.anims), 'idle')
                missing.append('%s (ersetzt durch %s)' % (slot, repl))
        if missing and 'idle' in s.anims:
            self.warn(where, 'sprite.anims', 'fehlende Slots: ' + ', '.join(missing))

    def anim_error(self, where, s, slot, dirs):
        """First problem of one animation as (file, field, message), or None."""
        for d, a in dirs.items():
            f = 'sprite.anims.%s.%s' % (slot, d)
            if not a['cells']:
                return (where, f, 'keine Frames')
            if not isinstance(a['fps'], (int, float)) or isinstance(a['fps'], bool) or a['fps'] <= 0:
                return (where, 'sprite.anims.%s.fps' % slot, 'fps muss größer als 0 sein')
            if a.get('durations') and len(a['durations']) != len(a['cells']):
                return (where, 'sprite.anims.%s.durations' % slot, 'Anzahl der Werte passt nicht zur Zahl der Frames')
            for i in range(len(a['cells'])):
                try:
                    s.frame(slot, d, i)
                except ContentError as e:
                    return (e.where, e.field, e.message)
                except KeyError:
                    return (where, f, 'Frame %d fehlt' % i)
        return None

    # ----------------------------------------------------------------- maps
    def collision(self, key, pkg):
        """-> list of strings or None (error reported)."""
        where = self.rel(pkg['file'])
        d = pkg['data']
        col = d.get('collision')
        size = d.get('size')
        if isinstance(col, str):
            path = os.path.join(pkg['dir'], col)
            try:
                im = px.Img.load(path)
            except (OSError, AssertionError, ValueError, KeyError) as e:
                self.err(where, 'collision', 'Bilddatei "%s" nicht lesbar (%s)' % (col, e))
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
            self.err(where, field, 'Kachel [%d, %d] ist nicht begehbar (außerhalb oder gesperrt)' % (p[0], p[1]))
            return False
        return True

    def map(self, key, pkg):
        where = self.rel(pkg['file'])
        d = self.head(pkg, key, 'map.json')
        if d is None:
            return
        for f in ('name', 'tile', 'size', 'layers', 'collision', 'spawns'):
            if f not in d:
                self.err(where, f, 'Pflichtfeld fehlt')
        tile, size = d.get('tile'), d.get('size')
        if 'tile' in d and not (isinstance(tile, int) and tile > 0):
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
            self.err(where, 'layers.ground', 'Pflichtfeld fehlt')
        for lname in ('ground', 'front', 'night_ground', 'night_front'):
            fn = layers.get(lname)
            if not fn:
                continue
            path = os.path.join(pkg['dir'], fn)
            if not os.path.isfile(path):
                self.err(where, 'layers.' + lname, 'Bild "%s" fehlt' % fn)
                continue
            try:
                im = px.Img.load(path)
            except (OSError, AssertionError, ValueError, KeyError) as e:
                self.err(where, 'layers.' + lname, 'Bild "%s" nicht lesbar (%s)' % (fn, e))
                continue
            if size and tile and (im.w, im.h) != (size[0] * tile, size[1] * tile):
                self.err(where, 'layers.' + lname, 'Bild ist %dx%d, erwartet %dx%d (size x tile)' % (im.w, im.h, size[0] * tile, size[1] * tile))
        grid = self.collision(key, pkg)
        if grid is not None and size:
            if len(grid) != size[1]:
                self.err(where, 'collision', '%d Zeilen, erwartet %d (size[1])' % (len(grid), size[1]))
            for y, row in enumerate(grid):
                if len(row) != size[0]:
                    self.err(where, 'collision', 'Zeile %d hat %d Zeichen, erwartet %d (size[0])' % (y, len(row), size[0]))
                    break
        spawns = d.get('spawns') if isinstance(d.get('spawns'), dict) else {}
        if 'spawns' in d and 'default' not in spawns:
            self.err(where, 'spawns.default', 'Pflichtfeld fehlt')
        usable = grid is not None and size is not None and len(grid) == size[1] and all(len(r) == size[0] for r in grid)
        reach = set()
        if usable:
            for name, sp in spawns.items():
                self.tile_ok(where, 'spawns.' + name, grid, sp)
            if 'default' in spawns and self.walkable(grid, *spawns['default'][:2]):
                reach = self.flood(grid, spawns['default'][0], spawns['default'][1])
        places = d.get('places') or []
        for i, pl in enumerate(places):
            f = 'places[%d]' % i
            if not isinstance(pl, dict) or 'kind' not in pl or 'id' not in pl:
                self.err(where, f, 'braucht "id" und "kind"')
                continue
            spots = pl.get('spots') or []
            if not spots:
                self.warn(where, f + '.spots', 'Ort "%s" hat keine Arbeitsplätze' % pl['id'])
            for k, s in enumerate(spots):
                at = s.get('at') if isinstance(s, dict) else None
                if at is None:
                    self.err(where, '%s.spots[%d]' % (f, k), '"at" fehlt')
                    continue
                if s.get('face') not in DIRECTIONS:
                    self.err(where, '%s.spots[%d].face' % (f, k), 'Blickrichtung fehlt oder unbekannt')
                if usable and self.tile_ok(where, '%s.spots[%d].at' % (f, k), grid, at) and tuple(at[:2]) not in reach:
                    self.err(where, '%s.spots[%d].at' % (f, k), 'Arbeitsplatz [%d, %d] ist von spawns.default aus nicht erreichbar' % (at[0], at[1]))
            if pl.get('sign') is not None and not (isinstance(pl['sign'], list) and len(pl['sign']) == 2):
                self.err(where, f + '.sign', 'erwartet [x, y]')
        if usable:
            for name, p in (d.get('homes') or {}).items():
                self.tile_ok(where, 'homes.' + name, grid, p)
            for name, pts in (d.get('points') or {}).items():
                for k, p in enumerate(pts or []):
                    self.tile_ok(where, 'points.%s[%d]' % (name, k), grid, p)
        for name in d.get('residents') or []:
            if name not in self.c.characters:
                self.err(where, 'residents', 'Bewohner "%s" ist keine Figur in content/characters/' % name)
        for name in (d.get('homes') or {}):
            if name not in self.c.characters:
                self.err(where, 'homes', 'Stammplatz für unbekannte Figur "%s"' % name)
        for i, pr in enumerate(d.get('props') or []):
            self.prop(where, pkg, i, pr)
        self.portals(key, pkg, d, grid if usable else None)

    def prop(self, where, pkg, i, pr):
        f = 'props[%d]' % i
        if not isinstance(pr, dict) or 'image' not in pr or 'at_px' not in pr:
            self.err(where, f, 'braucht "image" und "at_px"')
            return
        path = os.path.join(pkg['dir'], pr['image'])
        if not os.path.isfile(path):
            self.err(where, f + '.image', 'Bild "%s" fehlt' % pr['image'])
            return
        try:
            im = px.Img.load(path)
        except (OSError, AssertionError, ValueError, KeyError) as e:
            self.err(where, f + '.image', 'Bild "%s" nicht lesbar (%s)' % (pr['image'], e))
            return
        n = pr.get('frames', 1)
        if not isinstance(n, int) or n < 1 or im.w % n:
            self.err(where, f + '.frames', 'Bildbreite %d lässt sich nicht in %r gleich breite Frames teilen' % (im.w, n))
            return
        a = pr.get('anchor')
        if a is not None and not (0 <= a[0] < im.w // n and 0 <= a[1] < im.h):
            self.err(where, f + '.anchor', 'Ankerpunkt liegt außerhalb des Bildes')

    def portals(self, key, pkg, d, grid):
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
                tgt = self.c.maps.get(to)
                if tgt is None:
                    self.err(where, f + '.to', 'Karte "%s" existiert nicht' % to)
                    continue
                spawn = p.get('spawn', 'default')
                tspawns = (tgt['data'] or {}).get('spawns') or {}
                if spawn not in tspawns:
                    self.err(where, f + '.spawn', 'Karte "%s" hat keinen Spawn "%s"' % (to, spawn))
                if pkg['parent'] is not None and to == pkg['parent']:
                    back = True
        if pkg['parent'] is not None and not back:
            self.err(where, 'portals', 'Innenraum hat kein Portal zurück zur Karte "%s"' % pkg['parent'])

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
    def theme(self, tid, pkg):
        where = self.rel(pkg['file'])
        d = self.head(pkg, tid, 'theme.json')
        if d is None:
            return
        if not d.get('name'):
            self.err(where, 'name', 'Pflichtfeld fehlt')
        chars = self.c.characters
        for f in ('leader', 'fallback_character', 'player_character'):
            v = d.get(f)
            if not v:
                self.err(where, f, 'Pflichtfeld fehlt')
            elif v not in chars:
                self.err(where, f, 'Figur "%s" existiert nicht' % v)
        for name in d.get('cast') or []:
            if name not in chars:
                self.err(where, 'cast', 'Figur "%s" existiert nicht' % name)
        if not d.get('cast'):
            self.err(where, 'cast', 'Besetzung fehlt oder ist leer')
        fb = d.get('fallback_character')
        if fb in chars and chars[fb]['data'] is not None and not (chars[fb]['data'].get('sprite')):
            self.err(where, 'fallback_character', 'Figur "%s" hat kein Sprite, ist aber die Platzhalter-Figur' % fb)
        mt = d.get('map_template')
        if not mt:
            self.err(where, 'map_template', 'Pflichtfeld fehlt')
        elif mt not in self.c.maps:
            self.err(where, 'map_template', 'Karte "%s" existiert nicht' % mt)
        ap = d.get('activity_places') or {}
        for a in ACTIVITIES:
            if a not in ap:
                self.err(where, 'activity_places.' + a, 'Tätigkeit "%s" hat keine Ortsart' % a)
        for a, v in (d.get('sounds') or {}).items():
            if v and not os.path.isfile(os.path.join(pkg['dir'], v)):
                self.err(where, 'sounds.' + a, 'Datei "%s" fehlt' % v)

    # ----------------------------------------------------------------- run
    def run(self):
        for e in self.c.errors:
            self.err(self.rel(e.where), e.field, e.message)
        for cid, pkg in self.c.characters.items():
            self.character(cid, pkg)
        for key, pkg in self.c.maps.items():
            self.map(key, pkg)
        for tid, pkg in self.c.themes.items():
            self.theme(tid, pkg)
        return self.issues


def validate(content_root):
    """-> (Content, [Issue])"""
    c = content_root if isinstance(content_root, Content) else Content(content_root)
    return c, Checker(c).run()
