import unittest

import helpers
from helpers import Tmp, grid_sheet, cell_colour
import formats


def px0(im):
    return im.p[0]


class ShortForm(Tmp):
    def test_short_form_rows_follow_direction_order(self):
        # 4 directions, left mirrored from right: rows down, right, up (the target "left" gets no row)
        sheet = grid_sheet(4, 6, 8, 8)
        self.char('x', {'sheet': 'sheet.png', 'cell': [8, 8], 'mirror': {'left': 'right'},
                        'anims': {'idle': {'row': 0, 'frames': 2}, 'walk': {'row': 3, 'frames': 4, 'col': 0}}}, sheet)
        s = self.sprite('x')
        self.assertEqual(s.anims['walk']['down']['cells'], [(0, 3), (1, 3), (2, 3), (3, 3)])
        self.assertEqual(s.anims['walk']['right']['cells'][0], (0, 4))
        self.assertEqual(s.anims['walk']['up']['cells'][0], (0, 5))
        self.assertEqual(s.anims['walk']['left']['mirror_of'], 'right')
        self.assertEqual(px0(s.frame('walk', 'right', 1)), cell_colour(1, 4))

    def test_dirs_and_col(self):
        sheet = grid_sheet(4, 4, 8, 8)
        self.char('x', {'sheet': 'sheet.png', 'cell': [8, 8], 'anims': {
            'idle': {'row': 0, 'frames': 1}, 'need': {'row': 2, 'col': 1, 'frames': 2, 'dirs': ['down']}}}, sheet)
        s = self.sprite('x')
        self.assertEqual(list(s.anims['need']), ['down'])
        self.assertEqual(s.anims['need']['down']['cells'], [(1, 2), (2, 2)])
        self.assertEqual(s.anims['idle']['up']['cells'], [(0, 3)])

    def test_defaults_fps_loop(self):
        self.char('x', {'sheet': 'sheet.png', 'cell': [8, 8], 'anims': {'idle': {'row': 0}}}, grid_sheet(1, 4, 8, 8))
        a = self.sprite('x').anims['idle']['down']
        self.assertEqual((a['fps'], a['loop']), (8, True))


class Cells(Tmp):
    def test_cells_form_any_arrangement(self):
        sheet = grid_sheet(3, 3, 8, 8)
        self.char('x', {'sheet': 'sheet.png', 'cell': [8, 8], 'anims': {
            'idle': {'cells': {'down': [[2, 2]]}},
            'cheer': {'cells': {'down': [[0, 1], [2, 0]], 'up': [[1, 1]]}, 'fps': 4, 'loop': False}}}, sheet)
        s = self.sprite('x')
        self.assertEqual(px0(s.frame('cheer', 'down', 1)), cell_colour(2, 0))
        self.assertEqual(px0(s.frame('cheer', 'up', 0)), cell_colour(1, 1))
        self.assertEqual(s.anims['cheer']['down']['loop'], False)
        self.assertEqual(s.anims['cheer']['down']['fps'], 4)


class ForeignGrid(Tmp):
    def test_offset_and_gap(self):
        sheet = grid_sheet(3, 2, 10, 12, offset=(5, 7), gap=(2, 3))
        self.char('x', {'sheet': 'sheet.png', 'cell': [10, 12], 'offset': [5, 7], 'gap': [2, 3],
                        'anims': {'idle': {'cells': {'down': [[2, 1]]}}, 'walk': {'cells': {'down': [[0, 0], [1, 0]]}}}}, sheet)
        s = self.sprite('x')
        f = s.frame('idle', 'down', 0)
        self.assertEqual((f.w, f.h), (10, 12))
        self.assertTrue(all(c == cell_colour(2, 1) for c in f.p))   # no bleed from the gap or the neighbours
        self.assertTrue(all(c == cell_colour(1, 0) for c in s.frame('walk', 'down', 1).p))

    def test_cell_48_by_64(self):
        self.base()
        sheet = grid_sheet(2, 2, 48, 64)
        self.char('x', {'sheet': 'sheet.png', 'cell': [48, 64], 'anchor': [24, 62],
                        'anims': {'idle': {'cells': {'down': [[1, 1]]}}}}, sheet)
        s = self.sprite('x')
        self.assertEqual(s.cell, [48, 64])
        f = s.frame('idle', 'down', 0)
        self.assertEqual((f.w, f.h), (48, 64))
        self.assertTrue(all(c == cell_colour(1, 1) for c in f.p))
        self.assertEqual(self.issues(), [])


class Mirror(Tmp):
    def test_mirror_flips_the_source(self):
        sheet = grid_sheet(1, 1, 8, 8)
        sheet.set(0, 0, '#ff0000')          # marker in the left column
        self.char('x', {'sheet': 'sheet.png', 'cell': [8, 8], 'mirror': {'left': 'right'},
                        'anims': {'idle': {'cells': {'right': [[0, 0]], 'down': [[0, 0]]}}}}, sheet)
        s = self.sprite('x')
        r, l = s.frame('idle', 'right', 0), s.frame('idle', 'left', 0)
        self.assertEqual(r.get(0, 0)[:3], (255, 0, 0))
        self.assertEqual(l.get(7, 0)[:3], (255, 0, 0))
        self.assertNotEqual(l.get(0, 0)[:3], (255, 0, 0))

    def test_explicit_target_wins_over_mirror(self):
        sheet = grid_sheet(2, 1, 8, 8)
        self.char('x', {'sheet': 'sheet.png', 'cell': [8, 8], 'mirror': {'left': 'right'},
                        'anims': {'idle': {'cells': {'right': [[0, 0]], 'left': [[1, 0]]}}}}, sheet)
        s = self.sprite('x')
        self.assertIsNone(s.anims['idle']['left']['mirror_of'])
        self.assertEqual(px0(s.frame('idle', 'left', 0)), cell_colour(1, 0))


class Preset(Tmp):
    def test_rpgmaker(self):
        self.base()
        sheet = grid_sheet(3, 4, 16, 24)
        self.char('x', {'sheet': 'sheet.png', 'preset': 'rpgmaker'}, sheet)
        s = self.sprite('x')
        self.assertEqual(s.cell, [16, 24])                         # derived from the picture
        self.assertEqual(s.anims['idle']['left']['cells'], [(1, 1)])
        self.assertEqual(s.anims['walk']['up']['cells'], [(0, 3), (1, 3), (2, 3), (1, 3)])
        self.assertEqual(sorted(s.anims['walk']), ['down', 'left', 'right', 'up'])
        self.assertEqual(self.issues(), [])

    def test_unknown_preset(self):
        self.char('x', {'sheet': 'sheet.png', 'preset': 'nope', 'cell': [8, 8]}, grid_sheet(1, 1, 8, 8))
        self.assertIssue('unbekannte Voreinstellung')

    def test_preset_can_be_extended(self):
        sheet = grid_sheet(3, 5, 8, 8)
        self.char('x', {'sheet': 'sheet.png', 'preset': 'rpgmaker', 'cell': [8, 8],
                        'anims': {'cheer': {'cells': {'down': [[0, 4]]}}}}, sheet)
        s = self.sprite('x')
        self.assertIn('cheer', s.anims)
        self.assertIn('walk', s.anims)


class FramesDir(Tmp):
    def test_frames_dir(self):
        self.base()
        files = {}
        for name, colour in (('idle.down.0', '#112233'), ('walk.down.0', '#aa0000'), ('walk.down.1', '#00aa00'), ('work.forge.down.0', '#0000aa')):
            im = helpers.Img(12, 20, colour)
            files['frames/%s.png' % name] = im
        self.char('x', {'frames_dir': 'frames/', 'anchor': [6, 18]}, files=files)
        s = self.sprite('x')
        self.assertEqual(s.cell, [12, 20])
        self.assertEqual(len(s.anims['walk']['down']['cells']), 2)
        self.assertEqual(px0(s.frame('walk', 'down', 1))[:3], (0, 170, 0))
        self.assertEqual(px0(s.frame('work.forge', 'down', 0))[:3], (0, 0, 170))
        self.assertEqual(self.issues(), [])

    def test_sizes_must_match(self):
        self.char('x', {'frames_dir': 'frames/'}, files={'frames/idle.down.0.png': helpers.Img(8, 8, '#fff'),
                                                          'frames/walk.down.0.png': helpers.Img(9, 8, '#fff')})
        self.assertIssue('alle gleich groß')

    def test_numbers_gapless(self):
        self.char('x', {'frames_dir': 'frames/'}, files={'frames/idle.down.0.png': helpers.Img(8, 8, '#fff'),
                                                          'frames/idle.down.2.png': helpers.Img(8, 8, '#fff')})
        self.assertIssue('lückenlos')


class Use(Tmp):
    def test_use_shares_the_sprite(self):
        self.char('x', {'sheet': 'sheet.png', 'cell': [8, 8], 'anims': {'idle': {'row': 0}}}, grid_sheet(1, 4, 8, 8))
        self.char('y', {'use': 'x'})
        v = self.view()
        self.assertEqual(v.sprite_owner('y')['key'], 'x')
        self.assertEqual(v.sprite('y').owner, ('t', 'x'))
        self.assertIs(v.sprite_owner('y'), v.sprite_owner('x'))

    def test_use_chain_and_cycle(self):
        self.char('x', {'sheet': 'sheet.png', 'cell': [8, 8], 'anims': {'idle': {'row': 0}}}, grid_sheet(1, 4, 8, 8))
        self.char('y', {'use': 'x'})
        self.char('z', {'use': 'y'})
        self.assertEqual(self.view().sprite_owner('z')['key'], 'x')
        self.char('p', {'use': 'q'})
        self.char('q', {'use': 'p'})
        self.assertIssue('Kreis')

    def test_use_missing_target(self):
        self.char('y', {'use': 'gibtsnicht'})
        self.assertIssue('existiert nicht')


class Chain(Tmp):
    """A figure with exactly one picture: every slot resolves through the substitute chain."""

    def test_single_picture_resolves_every_slot(self):
        self.base()
        self.char('x', {'sheet': 'sheet.png', 'cell': [8, 8], 'anims': {'idle': {'cells': {'down': [[0, 0]]}}}}, grid_sheet(1, 1, 8, 8))
        s = self.sprite('x')
        for slot in ('idle', 'walk', 'work', 'work.forge', 'work.irgendwas', 'sit', 'sleep', 'need', 'wonder', 'cheer', 'talk'):
            for d in formats.DIRECTIONS:
                r = formats.resolve_slot(s.anims, slot, d)
                self.assertIsNotNone(r, slot)
                self.assertEqual((r[0], r[1]), ('idle', 'down'))
        self.assertEqual(self.issues(), [])

    def test_chain_order(self):
        a = {'idle': {'down': 1}, 'sit': {'down': 2}, 'need': {'down': 3}, 'work': {'down': 4}}
        self.assertEqual(formats.resolve_slot(a, 'sleep')[0], 'sit')
        self.assertEqual(formats.resolve_slot(a, 'wonder')[0], 'need')
        self.assertEqual(formats.resolve_slot(a, 'work.forge')[0], 'work')
        self.assertEqual(formats.resolve_slot({'idle': {'down': 1}, 'work.forge': {'down': 5}}, 'work.forge')[0], 'work.forge')
        self.assertEqual(formats.resolve_slot({'idle': {'down': 1}}, 'work.forge')[0], 'idle')

    def test_missing_direction(self):
        a = {'idle': {'left': 1, 'up': 2}}
        self.assertEqual(formats.resolve_slot(a, 'idle', 'right')[1], 'left')          # no down: first present
        a = {'idle': {'up': 2, 'down': 9}}
        self.assertEqual(formats.resolve_slot(a, 'idle', 'left')[1], 'down')

    def test_single_picture_builds(self):
        self.base()
        r = manifest.build(self.content, self.out)
        chars = r['manifest']['themes']['t']['characters']
        sp = chars['pf']['sprite']
        self.assertEqual((sp['cols'], sp['rows']), (1, 1))
        self.assertEqual(list(sp['anims']), ['idle'])
        # a figure without sprite uses the fallback figure's sprite
        self.assertEqual(chars['a']['sprite'], sp)
        self.assertEqual((chars['a']['fallback'], chars['a']['sprite_from']), (True, 't/pf'))
        self.assertEqual(chars['pf']['fallback'], False)


manifest = helpers.manifest

if __name__ == '__main__':
    unittest.main()
