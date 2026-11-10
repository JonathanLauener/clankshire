"""Shared fixtures for the tool tests: builds small content trees in a temp folder."""
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
for p in (os.path.join(ROOT, 'tools'), os.path.join(ROOT, 'tools', 'castlelib')):
    if p not in sys.path:
        sys.path.insert(0, p)

from px import Img  # noqa: E402
import check  # noqa: E402
import formats  # noqa: E402
import manifest  # noqa: E402

CASTLE = os.path.join(ROOT, 'tools', 'castle')


def wj(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f)


def write(path, text):
    with open(path, 'w') as f:
        f.write(text)


def grid_sheet(cols, rows, cw, ch, offset=(0, 0), gap=(0, 0)):
    """Sheet whose cell (c, r) is filled with the colour (c*30+10, r*30+10, 99)."""
    w = offset[0] + cols * cw + (cols - 1) * gap[0]
    h = offset[1] + rows * ch + (rows - 1) * gap[1]
    im = Img(w, h)
    for r in range(rows):
        for c in range(cols):
            im.rect(offset[0] + c * (cw + gap[0]), offset[1] + r * (ch + gap[1]), cw, ch, (c * 30 + 10, r * 30 + 10, 99, 255))
    return im


def cell_colour(c, r):
    return (c * 30 + 10, r * 30 + 10, 99, 255)


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='castle-test-')
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.content = os.path.join(self.tmp, 'content')
        self.out = os.path.join(self.tmp, 'build')

    # ----- writers
    def char(self, cid, sprite=None, sheet=None, files=None, **extra):
        d = os.path.join(self.content, 'characters', cid)
        os.makedirs(d, exist_ok=True)
        data = {'format': 1, 'id': cid, 'name': cid.title()}
        data.update(extra)
        if sprite is not None:
            data['sprite'] = sprite
        wj(os.path.join(d, 'character.json'), data)
        if sheet is not None:
            sheet.save(os.path.join(d, sprite.get('sheet', 'sheet.png')))
        for name, im in (files or {}).items():
            os.makedirs(os.path.dirname(os.path.join(d, name)), exist_ok=True)
            im.save(os.path.join(d, name))
        return d

    def theme(self, tid='t', **over):
        d = {'format': 1, 'id': tid, 'name': 'T', 'cast': ['a'], 'leader': 'a', 'fallback_character': 'pf',
             'player_character': 'a', 'map_template': 'm',
             'activity_places': {k: 'table' for k in check.ACTIVITIES},
             'daynight': {'night_tint': '#8090ff'}}
        d.update(over)
        wj(os.path.join(self.content, 'themes', tid, 'theme.json'), d)

    def map(self, mid='m', tile=8, size=(8, 6), collision=None, front=False, parent=None, **over):
        d = {'format': 1, 'id': mid, 'name': 'M', 'tile': tile, 'size': list(size),
             'layers': {'ground': 'ground.png', 'front': 'front.png' if front else None},
             'collision': collision or ['.' * size[0]] * size[1],
             'spawns': {'default': [1, 1, 'down']}, 'places': [], 'portals': [], 'props': []}
        d.update(over)
        folder = os.path.join(self.content, 'maps', mid) if parent is None else os.path.join(self.content, 'maps', parent, 'interiors', mid)
        os.makedirs(folder, exist_ok=True)
        wj(os.path.join(folder, 'map.json'), d)
        Img(size[0] * tile, size[1] * tile, '#557744').save(os.path.join(folder, 'ground.png'))
        if front:
            Img(size[0] * tile, size[1] * tile).rect(0, 0, 8, 8, '#aa2222').save(os.path.join(folder, 'front.png'))
        return folder

    def base(self):
        """Smallest valid project: figure pf (one picture) and a (no sprite), theme t, map m."""
        self.char('pf', {'sheet': 'sheet.png', 'cell': [8, 8], 'anchor': [4, 7], 'anims': {'idle': {'row': 0, 'frames': 1, 'dirs': ['down']}}},
                  grid_sheet(1, 1, 8, 8))
        self.char('a')
        self.theme()
        self.map(places=[{'id': 'p', 'kind': 'table', 'name': 'P', 'sign': [2, 1],
                          'spots': [{'at': [3, 3], 'face': 'up'}]}])

    def issues(self, level='error'):
        _, iss = check.validate(self.content)
        return [str(i) for i in iss if i.level == level]

    def assertIssue(self, text):
        msgs = self.issues()
        self.assertTrue(any(text in m for m in msgs), 'erwartet "%s" in %s' % (text, msgs))

    def sprite(self, cid):
        return formats.Content(self.content).sprite(cid)
