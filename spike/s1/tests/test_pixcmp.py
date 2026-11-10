"""Self-test of spike/s1/pixcmp.py on synthetic screenshots built with tools/px.py (no app needed).
    python3 -m unittest discover -s spike/s1/tests
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
import pixcmp  # noqa: E402
import px  # noqa: E402

A = os.path.join(HERE, '..', 'mods', 's1lab', 'a')


class PixcmpTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        sheet = px.Img.load(os.path.join(A, 'testsheet@2x.png'))
        self.cell = sheet.crop(3 * 64, 5 * 96, 64, 96)
        shot = px.Img(400, 300, '#101010')
        shot.blit(self.cell, 123, 45)
        self.shot = os.path.join(self.tmp, 'shot.png')
        shot.save(self.shot)
        blurred = shot.copy()
        blurred.set(130, 60, (1, 2, 3, 255))
        self.blur = os.path.join(self.tmp, 'blur.png')
        blurred.save(self.blur)
        self.ref = os.path.join(self.tmp, 'ref.png')
        self.cell.save(self.ref)

    def test_exact_at(self):
        s, r = pixcmp.load(self.shot), pixcmp.load(self.ref)
        self.assertEqual(pixcmp.diff_at(s, r, 123, 45), 0)
        self.assertGreater(pixcmp.diff_at(s, r, 124, 45), 0)

    def test_find(self):
        f = pixcmp.find(pixcmp.load(self.shot), pixcmp.load(self.ref))
        self.assertEqual((f['x'], f['y'], f['diff']), (123, 45, 0))

    def test_one_pixel_detected(self):
        self.assertEqual(pixcmp.diff_at(pixcmp.load(self.blur), pixcmp.load(self.ref), 123, 45), 1)

    def test_bbox(self):
        im = px.Img(50, 40, '#000000')
        im.rect(7, 9, 5, 3, '#ff00ff')
        p = os.path.join(self.tmp, 'b.png')
        im.save(p)
        self.assertEqual(pixcmp.bbox(pixcmp.load(p), '#ff00ff'), {'x': 7, 'y': 9, 'w': 5, 'h': 3})


if __name__ == '__main__':
    unittest.main()
