import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import helpers  # noqa: F401  (puts tools/ on sys.path)
from px import Img
import pixelize

BG, RED, WHITE = (255, 0, 255, 255), (200, 20, 30, 255), (255, 255, 255, 255)


def fake_generator_image(k=8):
    """A 6x8 figure drawn with k x k pseudo pixels on magenta, with a soft 1px seam on every block edge."""
    small = Img(6, 8, BG)
    small.rect(1, 1, 4, 6, RED)
    small.set(2, 3, WHITE)          # an inner "eye" on a figure; must survive keying
    big = small.scale(k)
    for y in range(big.h):
        for x in range(big.w):
            if x % k == 0 or y % k == 0:
                c = big.p[y * big.w + x]
                big.p[y * big.w + x] = ((c[0] + 128) // 2, (c[1] + 128) // 2, (c[2] + 128) // 2, 255)
    return big


class Pixelize(unittest.TestCase):
    def run_cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            pixelize.main(list(args))
        return buf.getvalue()

    def test_block_downsample_key_and_hard_alpha(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, 'raw.png'), os.path.join(d, 'out.png')
            fake_generator_image().save(src)
            text = self.run_cli(src, out, '--block', '8', '--preview', '4')
            im = Img.load(out)
            self.assertEqual((im.w, im.h), (6, 8))
            self.assertEqual(im.get(0, 0)[3], 0)              # background keyed out
            self.assertEqual(im.get(1, 1), RED)               # seams ignored, exact colour kept
            self.assertEqual(im.get(2, 3), WHITE)             # inner colour not connected to the border stays
            self.assertTrue(all(c[3] in (0, 255) for c in im.p))
            self.assertIn('0 semi-transparent', text)
            self.assertTrue(os.path.exists(os.path.join(d, 'out.preview.png')))

    def test_colors_and_anchor(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, 'raw.png'), os.path.join(d, 'out.png')
            sheet = Img(16, 12, BG)
            sheet.rect(1, 1, 4, 6, RED)                        # cell 0: feet at y 6, centre x 3
            sheet.rect(10, 3, 4, 6, (190, 30, 40, 255))        # cell 1: feet at y 8, centre x 12 -> 4 in cell
            sheet.scale(4).save(src)
            text = self.run_cli(src, out, '--block', '4', '--colors', '1', '--cell', '8x12', '--anchor', '4,10')
            im = Img.load(out)
            self.assertEqual(len({c[:3] for c in im.p if c[3]}), 1)
            self.assertIn('row  0: y5-10 y5-10', text)         # both frames now stand on row 10

    def test_fit_single_motif_into_cell(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = os.path.join(d, 'raw.png'), os.path.join(d, 'out.png')
            big = Img(300, 300, BG)
            big.rect(100, 40, 60, 220, RED)                    # 60x220 motif somewhere on the canvas
            big.save(src)
            text = self.run_cli(src, out, '--fit', '32x48', '--anchor', '16,46', '--fig-h', '44')
            im = Img.load(out)
            self.assertEqual((im.w, im.h), (32, 48))
            self.assertEqual(im.bbox()[1:4:2], (3, 46))        # 44 rows tall, feet on row 46
            self.assertIn('row  0: y3-46', text)
