"""spike/v1/run_v1.py: which shipped files go to research/, and stale step errors in the raw data."""
import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, 'spike', 'v1', 'run_v1.py')


def load_script():
    # run_v1 imports spike/s2/lab.py, which talks to Hyprland on import: stand in a stub.
    stub = types.ModuleType('lab')
    stub.ROOT = ROOT
    stub.HOME = os.path.join(ROOT, '.dev', 'v1', 'home')
    saved = sys.modules.get('lab')
    sys.modules['lab'] = stub
    try:
        spec = importlib.util.spec_from_file_location('run_v1_under_test', SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        if saved is None:
            del sys.modules['lab']
        else:
            sys.modules['lab'] = saved
    return mod


class DocWanted(unittest.TestCase):
    def setUp(self):
        self.v1 = load_script()

    def test_generated_kit_in_mod_folders_left_out(self):
        for m in ('agents', 'help', 'pane', 'toast', 'v1probe'):
            self.assertFalse(self.v1.doc_wanted('mods', os.path.join(m, 'gpui-kit.d.ts')))

    def test_text_files_kept(self):
        self.assertTrue(self.v1.doc_wanted('mods', 'agents/main.js'))
        self.assertTrue(self.v1.doc_wanted('mods', 'agents/mod.json'))
        self.assertTrue(self.v1.doc_wanted('mods', 'agents/README.md'))
        self.assertTrue(self.v1.doc_wanted('mods', 'agents/types.d.ts'))
        self.assertTrue(self.v1.doc_wanted('layouts', 'main.json'))

    def test_media_left_out(self):
        for f in ('agents/icon.png', 'toast/ping.ogg', 'menu/font.ttf'):
            self.assertFalse(self.v1.doc_wanted('mods', f))

    def test_research_copy_has_no_generated_kit(self):
        docs = os.path.join(ROOT, 'research', 'herdr-app-0.1.15', 'mods')
        found = [b for b, _, fs in os.walk(docs) if 'gpui-kit.d.ts' in fs]
        self.assertEqual(found, [])


class SaveClearsStaleError(unittest.TestCase):
    def setUp(self):
        self.v1 = load_script()
        self.tmp = tempfile.TemporaryDirectory()
        self.v1.OUT = os.path.join(self.tmp.name, 'results', 'v1.json')

    def tearDown(self):
        self.tmp.cleanup()

    def read(self):
        with open(self.v1.OUT) as f:
            return json.load(f)

    def test_success_removes_earlier_error(self):
        self.v1.save('claude_error', "TypeError('x')")
        self.v1.save('hc_error', "TypeError('y')")
        self.v1.save('claude', {'ok': True})
        self.assertEqual(self.read(), {'claude': {'ok': True}, 'hc_error': "TypeError('y')"})

    def test_error_after_success_kept_beside_result(self):
        self.v1.save('chords', {'partial': 1})
        self.v1.save('chords_error', "TimeoutError()")
        self.assertEqual(set(self.read()), {'chords', 'chords_error'})


if __name__ == '__main__':
    unittest.main()
