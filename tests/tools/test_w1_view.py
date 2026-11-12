"""W1 part B: theme.json view.min_tiles (Spec 01 §5): checked by validate, inherited over extends, baked into the
manifest."""
import unittest

from helpers import Tmp
import manifest


class ViewMinTiles(Tmp):
    def test_valid_value_inherits_and_is_baked(self):
        self.base()
        self.theme(view={'min_tiles': 24})
        self.theme('k', extends='t', view={'min_tiles': 20})
        self.theme('j', extends='t')
        self.assertEqual(self.issues(), [])
        self.assertEqual([m for m in self.issues('warn') if 'view' in m], [])
        self.assertEqual(self.view('k').data['view'], {'min_tiles': 20})
        self.assertEqual(self.view('k').origin['view'], 'k')
        self.assertEqual(self.view('j').data['view'], {'min_tiles': 24})
        self.assertEqual(self.view('j').origin['view'], 't')
        m = manifest.build(self.content, self.out)['manifest']
        self.assertEqual(m['themes']['k']['view'], {'min_tiles': 20})
        self.assertEqual(m['themes']['j']['view'], {'min_tiles': 24})
        self.assertEqual(m['themes']['t']['view'], {'min_tiles': 24})

    def test_missing_key_is_valid_and_not_baked(self):
        self.base()
        self.assertEqual(self.issues(), [])
        m = manifest.build(self.content, self.out)['manifest']
        self.assertNotIn('view', m['themes']['t'])

    def test_bad_values(self):
        for bad in (7, 0, 20.5, '20', True, None):
            with self.subTest(bad=bad):
                self.setUp()
                self.base()
                self.theme('k', extends='t', view={'min_tiles': bad})
                self.assertIssue('view.min_tiles')

    def test_view_must_be_an_object(self):
        self.base()
        self.theme('k', extends='t', view=20)
        self.assertIssue('view')

    def test_unknown_key_warns(self):
        self.base()
        self.theme('k', extends='t', view={'min_tiles': 20, 'zoom': 3})
        self.assertEqual(self.issues(), [])
        self.assertIssue('view.zoom', level='warn')


if __name__ == '__main__':
    unittest.main()
