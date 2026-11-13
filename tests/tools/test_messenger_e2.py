"""E2: the theme slot "messenger" (Spec 01 section 5, the messenger from Herdr): validated, inherited via extends
(formats.THEME_PARTS) and copied into the built manifest's theme entry (manifest.THEME_COPY)."""
import os
import unittest

from helpers import Tmp
import manifest


class MessengerSlot(Tmp):
    def setUp(self):
        super().setUp()
        os.environ['SOURCE_DATE_EPOCH'] = '1700000000'
        self.addCleanup(os.environ.pop, 'SOURCE_DATE_EPOCH', None)

    def test_missing_figure_is_an_error(self):
        self.base()
        self.theme(messenger='nobody')
        self.assertIssue('content/themes/t/theme.json: messenger: Figur "nobody" existiert nicht')

    def test_optional_and_valid(self):
        self.base()
        self.assertEqual(self.issues(), [])
        self.theme(messenger='pf')
        self.assertEqual(self.issues(), [])

    def test_child_inherits_the_parents_messenger(self):
        self.base()
        self.theme(messenger='pf')
        self.theme('k', extends='t')
        self.assertEqual(self.issues(), [])
        v = self.view('k')
        self.assertEqual((v.data.get('messenger'), v.origin.get('messenger')), ('pf', 't'))
        m = manifest.build(self.content, self.out)['manifest']
        self.assertEqual(m['themes']['k']['messenger'], 'pf')
        self.assertEqual(m['themes']['t']['messenger'], 'pf')

    def test_child_overrides_it(self):
        self.base()
        self.theme(messenger='pf')
        self.theme('k', extends='t', messenger='a')
        self.assertEqual(self.issues(), [])
        m = manifest.build(self.content, self.out)['manifest']
        self.assertEqual((m['themes']['k']['messenger'], m['themes']['t']['messenger']), ('a', 'pf'))


if __name__ == '__main__':
    unittest.main()
