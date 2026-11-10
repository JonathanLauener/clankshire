"""castle install enters the chords of keys/castle.json into <home>/keys.json (Spec 03 section 11, package A4)."""
import contextlib
import io
import json
import os
import types
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts tools/ and tools/castlelib/ on sys.path)
from helpers import ROOT, Tmp, write

import cmd_install

KEYS = os.path.join(ROOT, 'keys', 'castle.json')
SPIKE_KEYS = os.path.join(ROOT, 'spike', 's2', 'keys.castle.json')
DEFAULT_KEYS = os.path.join(ROOT, 'research', 'herdr-app-0.1.14', 'keys.json')


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def raw(path):
    with open(path, 'rb') as f:
        return f.read()


class KeysFile(unittest.TestCase):
    def test_spike_proposal_layout_still_covered(self):
        """The user chose other chords at G2; the S2 proposal keeps its sections, and ctrl-shift-w/x stay guarded."""
        k, spike = load(KEYS), load(SPIKE_KEYS)
        self.assertEqual(sorted(k), sorted(spike))
        for chord in ('ctrl-shift-w', 'ctrl-shift-x'):
            self.assertEqual(k['layout:castle'][chord], 'castle.close-terminal')

    def test_only_chords_outside_mod_castle(self):
        """Single letters only in mod:castle, never global (Spec 03 section 11); never ctrl-shift-u (fcitx5)."""
        for section, entries in load(KEYS).items():
            for key in entries:
                self.assertNotEqual(key, 'ctrl-shift-u')
                if section != 'mod:castle':
                    self.assertIn('-', key, '%s in %s is not a chord' % (key, section))

    def test_spec_table(self):
        k = load(KEYS)
        # Chords chosen by the user at G2 (plan/STATUS.md); ctrl-shift-w/x stay so no agent tab closes in the world.
        self.assertEqual(k['layout:castle']['ctrl-space'], 'castle.focus')
        self.assertEqual(k['layout:castle']['ctrl-q'], 'castle.close-terminal')
        self.assertEqual(k['layout:castle']['ctrl-shift-w'], 'castle.close-terminal')
        self.assertEqual(k['layout:castle']['ctrl-shift-x'], 'castle.close-terminal')
        self.assertEqual(k['layout:castle']['ctrl-g'], {'command': 'layout.switch', 'args': {'name': 'main'}})
        self.assertEqual(k['global']['ctrl-g'], {'command': 'layout.switch', 'args': {'name': 'castle'}})
        self.assertEqual(k['mod:castle'], {'tab': 'castle.tab', 'shift-tab': 'castle.tab'})


class InstallKeys(Tmp):
    def make_tree(self):
        build = os.path.join(self.tmp, 'build')
        os.makedirs(build)
        write(os.path.join(build, 'manifest.json'), '{}')
        mod = os.path.join(self.tmp, 'mod', 'castle')
        os.makedirs(mod)
        write(os.path.join(mod, 'main.js'), '1')
        lay = os.path.join(self.tmp, 'layouts')
        os.makedirs(lay)
        write(os.path.join(lay, 'castle.json'), '{}')
        return build, os.path.join(self.tmp, 'mod'), lay

    def install(self, home, **kw):
        build, mod, lay = self.make_tree() if not hasattr(self, '_tree') else self._tree
        self._tree = (build, mod, lay)
        return cmd_install.install(home, build, mod, lay, log=lambda *_: None, **kw)

    def test_twice_into_a_fresh_home(self):
        """No keys.json yet: the app's defaults plus the chords; the second install leaves the file alone."""
        home = os.path.join(self.tmp, 'home')
        st = self.install(home)
        self.assertEqual(st['keys'], 'written')
        path = os.path.join(home, 'keys.json')
        got = load(path)
        want = cmd_install.merge_keys(load(DEFAULT_KEYS), load(KEYS))
        self.assertEqual(got, want)
        for section, entries in load(KEYS).items():
            for key, action in entries.items():
                self.assertEqual(got[section][key], action)
        for section, entries in load(DEFAULT_KEYS).items():      # every default stays unless a chord replaces it
            for key, action in entries.items():
                if key not in load(KEYS).get(section, {}):
                    self.assertEqual(got[section][key], action, '%s %s' % (section, key))
        before = (raw(path), os.stat(path).st_mtime_ns)
        st = self.install(home)
        self.assertEqual(st['keys'], 'unchanged')
        self.assertEqual((raw(path), os.stat(path).st_mtime_ns), before)
        self.assertEqual(st['copied'], 0)

    def test_existing_file_keeps_everything_else(self):
        home = os.path.join(self.tmp, 'home')
        os.makedirs(home)
        own = {
            'global': {'ctrl-shift-t': 'tab.new', 'ctrl-g': 'app.palette'},
            'terminal': {'f1': 'terminal'},
            'mod:castle': {'ctrl-e': 'castle.chord', 'tab': 'something.else'},
            'mod:other': {'x': 'other.x'},
        }
        with open(os.path.join(home, 'keys.json'), 'w') as f:
            json.dump(own, f)
        self.assertEqual(self.install(home)['keys'], 'written')
        got = load(os.path.join(home, 'keys.json'))
        self.assertEqual(got['global']['ctrl-shift-t'], 'tab.new')
        self.assertEqual(got['global']['ctrl-g'], {'command': 'layout.switch', 'args': {'name': 'castle'}})
        self.assertEqual(got['terminal'], {'f1': 'terminal'})
        self.assertEqual(got['mod:other'], {'x': 'other.x'})
        self.assertEqual(got['mod:castle'], {'ctrl-e': 'castle.chord', 'tab': 'castle.tab', 'shift-tab': 'castle.tab'})
        self.assertEqual(got['layout:castle'], load(KEYS)['layout:castle'])
        self.assertNotIn('alt-1', got['global'])                # an existing file is the base, not the defaults
        self.assertEqual(self.install(home)['keys'], 'unchanged')

    def test_broken_file_is_not_overwritten(self):
        home = os.path.join(self.tmp, 'home')
        os.makedirs(home)
        path = os.path.join(home, 'keys.json')
        write(path, '{ "global": { ')
        st = self.install(home)
        self.assertTrue(st['keys'].startswith('error'), st['keys'])
        self.assertEqual(raw(path), b'{ "global": { ')
        write(path, '[1, 2]')
        self.assertTrue(self.install(home)['keys'].startswith('error'))
        self.assertEqual(raw(path), b'[1, 2]')

    def test_keys_off(self):
        home = os.path.join(self.tmp, 'home')
        st = self.install(home, keys=False)
        self.assertEqual(st['keys'], 'off')
        self.assertFalse(os.path.exists(os.path.join(home, 'keys.json')))

    def test_real_never_touches_keys(self):
        """--real installs without keys (C4 builds keys install with a backup); a dev home gets them."""
        calls = []
        fake_home = os.path.join(self.tmp, 'h')
        with mock.patch.object(cmd_install, 'build'), \
                mock.patch.object(cmd_install, 'resolve_home', lambda home, real: fake_home), \
                mock.patch.object(cmd_install, 'install', lambda home, **kw: calls.append(kw) or
                                  {'copied': 0, 'deleted': 0, 'keys': 'off' if kw.get('keys') is False else 'written'}):
            with contextlib.redirect_stdout(io.StringIO()):
                args = types.SimpleNamespace(home=None, real=True, scales='2,3')
                self.assertEqual(cmd_install.run(args), 0)
                args = types.SimpleNamespace(home=fake_home, real=False, scales='2,3')
                self.assertEqual(cmd_install.run(args), 0)
        self.assertEqual([c.get('keys') for c in calls], [False, True])

    def test_cli_twice_into_a_test_home(self):
        """The real command: tools/castle install --home <h> twice."""
        import subprocess
        import sys
        home = os.path.join(self.tmp, 'home')
        for i in range(2):
            r = subprocess.run([sys.executable, helpers.CASTLE, 'install', '--home', home], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            if i == 0:
                self.assertIn('Tasten eingetragen', r.stdout)
                first = raw(os.path.join(home, 'keys.json'))
            else:
                self.assertIn('Tasten unverändert', r.stdout)
                self.assertEqual(raw(os.path.join(home, 'keys.json')), first)
        got = load(os.path.join(home, 'keys.json'))
        self.assertEqual(got['mod:castle']['tab'], 'castle.tab')
        self.assertEqual(got['layout:castle']['ctrl-space'], 'castle.focus')


if __name__ == '__main__':
    unittest.main()
