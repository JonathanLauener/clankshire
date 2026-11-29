"""W1 fine collision (Spec 01 section 4 collision_px, section 9): tools/clankshirelib/collision.py computes the tile grid
like mod/clankshire/src/pure/grid.js; validate, build, preview and mapkit use it."""
import glob
import json
import os
import sys
import tempfile
import unittest

import helpers
from helpers import Tmp, wj
from px import Img

sys.path.insert(0, os.path.join(helpers.ROOT, 'tools', 'clankshirelib'))
import collision  # noqa: E402
import manifest  # noqa: E402
import mapkit  # noqa: E402
import preview  # noqa: E402
import formats  # noqa: E402

FIXTURE = os.path.join(helpers.ROOT, 'tests', 'fixtures', 'collision_k4.json')


def expand(rows, k):
    out = []
    for r in rows:
        line = ''.join(c * k for c in r)
        out.extend([line] * k)
    return out


class Rule(unittest.TestCase):
    def test_fixture_same_as_engine(self):
        """The case tests/unit/grid_fine.test.mjs checks against pure/grid.js."""
        with open(FIXTURE, encoding='utf-8') as f:
            fx = json.load(f)
        k = collision.cells_per_tile(fx['tile'], fx['collision_px'])
        self.assertEqual(k, 4)
        self.assertEqual(collision.tile_rows(fx['collision'], k, fx['tile']), fx['tiles'])

    def test_k1_is_the_old_rule_for_every_map_in_content(self):
        files = glob.glob(os.path.join(helpers.ROOT, 'content', 'themes', '**', 'map.json'), recursive=True)
        self.assertGreaterEqual(len(files), 10)
        for fn in files:
            with open(fn, encoding='utf-8') as f:
                d = json.load(f)
            if not isinstance(d['collision'], list) or d.get('collision_px', d['tile']) != d['tile']:
                continue
            old = [''.join('.' if c == '.' else '#' for c in r) for r in d['collision']]
            self.assertEqual(collision.tile_rows(d['collision'], 1, d['tile']), old, fn)
            self.assertEqual(collision.tile_rows(d['collision']), old, fn)

    def test_box_cells(self):
        for t in (2, 8, 16, 32, 48):
            self.assertEqual(collision.tile_box_cells(1, t), (0, 0, 0, 0))
        self.assertEqual(collision.tile_box_cells(4, 32), (1, 2, 1, 3))
        self.assertEqual(collision.tile_box_cells(32, 32), (8, 23, 15, 31))

    def test_cells_per_tile(self):
        self.assertEqual(collision.cells_per_tile(32, None), 1)
        self.assertEqual(collision.cells_per_tile(32, 8), 4)
        self.assertEqual(collision.cells_per_tile(32, 32), 1)
        for bad in (12, 0, -8, True, 8.0, '8'):
            self.assertIsNone(collision.cells_per_tile(32, bad), bad)

    def test_tile_aligned_cells_give_the_same_tiles(self):
        rows = ['#####', '#.#.#', '#...#', '#####']
        self.assertEqual(collision.tile_rows(expand(rows, 4), 4, 32), rows)
        self.assertEqual(collision.thin_walls(expand(rows, 4), 4, 32), [])

    def test_thin_wall_between_free_tiles(self):
        rows = [list(r) for r in expand(['....', '....'], 4)]
        for y in range(8):
            rows[y][7] = '#'                   # the last cell column of tile 1: outside every anchor's box
        cells = [''.join(r) for r in rows]
        self.assertEqual(collision.tile_rows(cells, 4, 32), ['....', '....'])
        self.assertEqual(collision.thin_walls(cells, 4, 32), [((1, 0), (2, 0)), ((1, 1), (2, 1))])


class Validate(Tmp):
    """Maps with collision_px: tile 8, collision_px 2 (k 4, 32 x 24 cells for 8 x 6 tiles)."""

    def fine(self, cells=None, **over):
        self.base()
        cells = cells or expand(['.' * 8] * 6, 4)
        over.setdefault('collision_px', 2)
        self.map(collision=cells, places=[{'id': 'p', 'kind': 'table', 'name': 'P', 'sign': [2, 1],
                                                           'spots': [{'at': [3, 3], 'face': 'up'}]}], **over)

    def block(self, cells, *xy):
        rows = [list(r) for r in cells]
        for x, y in xy:
            rows[y][x] = '#'
        return [''.join(r) for r in rows]

    def test_fine_map_is_clean(self):
        self.fine()
        self.assertEqual(self.issues(), [])
        self.assertEqual([m for m in self.issues('warn') if 'maps/' in m], [])

    def test_collision_px_must_divide_tile(self):
        self.fine(collision_px=3)
        self.assertIssue('collision_px: muss eine ganze Zahl ab 1 sein, die tile (8) teilt, ist 3')
        self.fine(collision_px=0)
        self.assertIssue('collision_px')
        self.fine(collision_px=True)
        self.assertIssue('collision_px')
        self.fine(collision_px=None)                               # an explicit null is no value (review of W1)
        self.assertIssue('collision_px: muss eine ganze Zahl ab 1 sein, die tile (8) teilt, ist None')

    def test_fine_sizes(self):
        self.fine(cells=['.' * 32] * 6)
        self.assertIssue('6 Zeilen, erwartet 24 (size[1] × tile / collision_px)')
        self.fine(cells=['.' * 8] * 24)
        self.assertIssue('Zeile 0 hat 8 Zeichen, erwartet 32 (size[0] × tile / collision_px)')

    def test_spawn_on_a_tile_the_box_cannot_stand_on(self):
        """One blocked cell inside the foot box on the spawn's anchor (tile (1, 1): cells x 5..6, y 5..7) blocks the
        tile; one in the tile's corner (cell (4, 4)) does not."""
        base = expand(['.' * 8] * 6, 4)
        self.fine(cells=self.block(base, (4, 4)))
        self.assertEqual(self.issues(), [])
        self.fine(cells=self.block(base, (6, 7)))
        self.assertIssue('spawns.default: Kachel [1, 1] ist nicht begehbar')
        self.assertIssue('Fußkasten')

    def test_reachability_on_the_derived_grid(self):
        # a column of cells through tile column 4 inside the anchor box (cell x 17): the spot at [6, 3] is cut off
        cells = self.block(expand(['.' * 8] * 6, 4), *[(17, y) for y in range(24)])
        self.fine(cells=cells)
        self.assertEqual(self.issues(), [])
        self.tweak_spot([6, 3])
        self.assertIssue('von spawns.default aus nicht erreichbar')

    def tweak_spot(self, at):
        fn = os.path.join(self.content, 'themes', 't', 'maps', 'm', 'map.json')
        with open(fn, encoding='utf-8') as f:
            d = json.load(f)
        d['places'][0]['spots'][0]['at'] = at
        wj(fn, d)

    def test_thin_wall_warning(self):
        # cell column 19 (the last cell of tile 4) from top to bottom: outside every anchor box, figures on the grid
        # would cross it
        cells = self.block(expand(['.' * 8] * 6, 4), *[(19, y) for y in range(24)])
        self.fine(cells=cells)
        self.assertEqual(self.issues(), [])
        self.assertIssue('benachbarter freier Kacheln mit gesperrten Zellen', 'warn')

    def test_png_collision_with_collision_px(self):
        self.base()
        folder = self.map(collision='coll.png', collision_px=2, places=[])
        im = Img(32, 24)
        im.set(6, 7, (0, 0, 0, 255))
        im.save(os.path.join(folder, 'coll.png'))
        self.assertIssue('spawns.default: Kachel [1, 1] ist nicht begehbar')


class Build(Tmp):
    def test_manifest_has_collision_px(self):
        self.base()
        self.map('i', parent='m', collision=expand(['.' * 8] * 6, 4), collision_px=2,
                 portals=[{'at': [1, 1], 'kind': 'door', 'to': 'm', 'spawn': 'default'}])
        r = manifest.build(self.content, self.out, (2,))
        maps = r['manifest']['themes']['t']['maps']
        self.assertEqual(maps['m']['collision_px'], 8)           # without the key: the tile
        self.assertEqual(maps['m/i']['collision_px'], 2)
        self.assertEqual(len(maps['m/i']['collision']), 24)
        self.assertEqual(len(maps['m/i']['collision'][0]), 32)

    def test_manifest_null_collision_px_is_rejected(self):
        # build validates first: an explicit null stops it (never collision_px: null in the manifest, review of W1)
        self.base()
        self.map(collision_px=None)
        with self.assertRaises(manifest.BuildError) as cm:
            manifest.build(self.content, self.out, (2,))
        self.assertIn('collision_px', str(cm.exception))


class Tools(Tmp):
    def test_mapkit_fine(self):
        kit = mapkit.MapKit(4, 3, {}, 32, collision_px=8)
        kit.block(0, 0, 4, 1)
        kit.block_px(40, 70, 12, 4)                 # cells x 5..6, y 8
        lines = kit.lines()
        self.assertEqual((len(lines), len(lines[0])), (12, 16))
        self.assertEqual(lines[0], '#' * 16)
        self.assertEqual(lines[8], '.....##.........')
        self.assertEqual(lines[4], '.' * 16)
        out = tempfile.mkdtemp(prefix='clankshire-test-')
        self.addCleanup(__import__('shutil').rmtree, out, True)
        d = kit.write(out, Img(128, 96), id='x', name='X')
        self.assertEqual(d['collision_px'], 8)
        with self.assertRaises(ValueError):
            mapkit.MapKit(4, 3, {}, 32, collision_px=12)

    def test_mapkit_without_collision_px_unchanged(self):
        kit = mapkit.MapKit(4, 3, {}, 32)
        kit.block(1, 1)
        self.assertEqual(kit.lines(), ['....', '.#..', '....'])
        out = tempfile.mkdtemp(prefix='clankshire-test-')
        self.addCleanup(__import__('shutil').rmtree, out, True)
        self.assertNotIn('collision_px', kit.write(out, Img(128, 96), id='x', name='X'))

    def test_preview_marks_cells(self):
        self.base()
        cells = expand(['.' * 8] * 6, 4)
        rows = [list(r) for r in cells]
        rows[10][13] = '#'
        self.map(collision=[''.join(r) for r in rows], collision_px=2, places=[])
        view = formats.Content(self.content).view('t')
        img = preview.map_picture(view, 'm', collision=True)
        plain = preview.map_picture(view, 'm')
        changed = {(x, y) for y in range(img.h) for x in range(img.w) if img.p[y * img.w + x] != plain.p[y * plain.w + x]}
        self.assertEqual(changed, {(26, 20), (27, 20), (26, 21), (27, 21)})     # one cell of 2 x 2 drawing pixels


if __name__ == '__main__':
    unittest.main()
