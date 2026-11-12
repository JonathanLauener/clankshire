"""Raw lookup of prop_batch / bg_batch: an id must not pick up the raw images of a longer id."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'tools'))
import bg_batch  # noqa: E402
import prop_batch  # noqa: E402


class RawsTest(unittest.TestCase):
    def test_exact_id(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ('forge_shed_4002.png', 'forge_4019.png', 'forge_4019.json', 'crate_stack_1_4031.png'):
                open(os.path.join(d, n), 'w').close()
            for mod in (prop_batch, bg_batch):
                self.assertEqual([os.path.basename(p) for p in mod.raws(d, 'forge')], ['forge_4019.png'])
                self.assertEqual([os.path.basename(p) for p in mod.raws(d, 'forge_shed')], ['forge_shed_4002.png'])
                self.assertEqual(mod.raws(d, 'crate'), [])


if __name__ == '__main__':
    unittest.main()
