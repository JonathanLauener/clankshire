"""clankshire install enters the chords of keys/clankshire.json into <home>/keys.json (Spec 03 section 11, package A4) and
keeps the chords the settings menu changed (package T3: the menu's rule, pure/keys.js applyChordsText, run by node)."""
import contextlib
import io
import json
import os
import types
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts tools/ and tools/clankshirelib/ on sys.path)
from helpers import ROOT, Tmp, write

import cmd_install
import keystext

KEYS = os.path.join(ROOT, 'keys', 'clankshire.json')
SPIKE_KEYS = os.path.join(ROOT, 'spike', 's2', 'keys.clankshire.json')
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
            self.assertEqual(k['layout:clankshire'][chord], 'clankshire.close-terminal')

    def test_only_chords_outside_mod_clankshire(self):
        """Single letters only in mod:clankshire, never global (Spec 03 section 11); never ctrl-shift-u (fcitx5)."""
        for section, entries in load(KEYS).items():
            for key in entries:
                self.assertNotEqual(key, 'ctrl-shift-u')
                if section != 'mod:clankshire':
                    self.assertIn('-', key, '%s in %s is not a chord' % (key, section))

    def test_spec_table(self):
        k = load(KEYS)
        # Chords chosen by the user at G2 (plan/STATUS.md), classic on ctrl-escape since K1; ctrl-shift-w/x stay
        # so no agent tab closes in the world.
        self.assertEqual(k['layout:clankshire']['ctrl-space'], 'clankshire.focus')
        self.assertEqual(k['layout:clankshire']['ctrl-q'], 'clankshire.close-terminal')
        self.assertEqual(k['layout:clankshire']['ctrl-shift-w'], 'clankshire.close-terminal')
        self.assertEqual(k['layout:clankshire']['ctrl-shift-x'], 'clankshire.close-terminal')
        self.assertEqual(k['layout:clankshire']['ctrl-escape'], {'command': 'layout.switch', 'args': {'name': 'main'}})
        self.assertEqual(k['global']['ctrl-escape'], {'command': 'layout.switch', 'args': {'name': 'clankshire'}})
        self.assertEqual(k['mod:clankshire'], {'tab': 'clankshire.tab', 'shift-tab': 'clankshire.tab'})


class InstallKeys(Tmp):
    def make_tree(self):
        build = os.path.join(self.tmp, 'build')
        os.makedirs(build)
        write(os.path.join(build, 'manifest.json'), '{}')
        mod = os.path.join(self.tmp, 'mod', 'clankshire')
        os.makedirs(mod)
        write(os.path.join(mod, 'main.js'), '1')
        lay = os.path.join(self.tmp, 'layouts')
        os.makedirs(lay)
        write(os.path.join(lay, 'clankshire.json'), '{}')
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
            'global': {'ctrl-shift-t': 'tab.new', 'ctrl-escape': 'app.palette'},
            'terminal': {'f1': 'terminal'},
            'mod:clankshire': {'ctrl-e': 'clankshire.chord', 'tab': 'something.else'},
            'mod:other': {'x': 'other.x'},
        }
        with open(os.path.join(home, 'keys.json'), 'w') as f:
            json.dump(own, f)
        self.assertEqual(self.install(home)['keys'], 'written')
        got = load(os.path.join(home, 'keys.json'))
        self.assertEqual(got['global']['ctrl-shift-t'], 'tab.new')
        self.assertEqual(got['global']['ctrl-escape'], {'command': 'layout.switch', 'args': {'name': 'clankshire'}})
        self.assertEqual(got['terminal'], {'f1': 'terminal'})
        self.assertEqual(got['mod:other'], {'x': 'other.x'})
        self.assertEqual(got['mod:clankshire'], {'ctrl-e': 'clankshire.chord', 'tab': 'clankshire.tab', 'shift-tab': 'clankshire.tab'})
        self.assertEqual(got['layout:clankshire'], load(KEYS)['layout:clankshire'])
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
        """--real goes through install_real (C4: keys through tools/clankshire keys with a backup, tests/tools/
        test_keys_c4.py); install() itself never writes keys there; a dev home gets them from install()."""
        calls, real = [], []
        fake_home = os.path.join(self.tmp, 'h')
        with mock.patch.object(cmd_install, 'build'), \
                mock.patch.object(cmd_install, 'resolve_home', lambda home, real: fake_home), \
                mock.patch.object(cmd_install, 'install_real', lambda home, **kw: real.append(kw) or []), \
                mock.patch.object(cmd_install, 'install', lambda home, **kw: calls.append(kw) or
                                  {'copied': 0, 'deleted': 0, 'keys': 'off' if kw.get('keys') is False else 'written'}):
            with contextlib.redirect_stdout(io.StringIO()):
                args = types.SimpleNamespace(home=None, real=True, scales='2,3', dry_run=False)
                self.assertEqual(cmd_install.run(args), 0)
                args = types.SimpleNamespace(home=fake_home, real=False, scales='2,3', dry_run=False)
                self.assertEqual(cmd_install.run(args), 0)
        self.assertEqual([c.get('keys') for c in calls], [True])
        self.assertEqual([r.get('link') for r in real], [True])

    def test_cli_twice_into_a_test_home(self):
        """The real command: tools/clankshire install --home <h> twice."""
        import subprocess
        import sys
        home = os.path.join(self.tmp, 'home')
        for i in range(2):
            r = subprocess.run([sys.executable, helpers.CLANKSHIRE, 'install', '--home', home], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            if i == 0:
                self.assertIn('Tasten eingetragen', r.stdout)
                first = raw(os.path.join(home, 'keys.json'))
            else:
                self.assertIn('Tasten unverändert', r.stdout)
                self.assertEqual(raw(os.path.join(home, 'keys.json')), first)
        got = load(os.path.join(home, 'keys.json'))
        self.assertEqual(got['mod:clankshire']['tab'], 'clankshire.tab')
        self.assertEqual(got['layout:clankshire']['ctrl-space'], 'clankshire.focus')


NODE_APPLY = """
import { readFileSync } from "node:fs";
import { applyChordsText } from %s;
const cases = JSON.parse(readFileSync(0, "utf8"));
const out = cases.map(([text, chords]) => { try { return applyChordsText(text, chords); } catch (e) { return { error: String(e.message) }; } });
process.stdout.write(JSON.stringify(out));
"""


def menu(cases):
    """What the settings menu writes (pure/keys.js applyChordsText in node) for each [text, chords]."""
    import subprocess
    url = 'file://' + os.path.join(ROOT, 'mod', 'clankshire', 'src', 'pure', 'keys.js')
    r = subprocess.run(['node', '--input-type=module', '-e', NODE_APPLY % json.dumps(url)],
                       input=json.dumps(cases), capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


def py_apply(text, chords):
    try:
        return keystext.apply_chords_text(text, chords)
    except ValueError as e:
        return {'error': str(e)}


def installed_text(base=None, clankshire=None):
    base = load(DEFAULT_KEYS) if base is None else base
    return cmd_install.dump_keys(cmd_install.merge_keys(base, load(KEYS) if clankshire is None else clankshire))


MOVES = [
    keystext.CHORDS,
    {'close_terminal': ['ctrl-w']},
    {'close_terminal': ['ctrl-w'], 'focus': ['ctrl-space'], 'classic': ['ctrl-b']},
    {'close_terminal': [], 'focus': ['ctrl-space', 'alt-f']},
    {'classic': []},
    {'classic': ['Ctrl-Shift-T'], 'close_terminal': ['control-W']},
    {'focus': ['super-return'], 'close_terminal': ['ctrl-q', 'alt-q'], 'classic': ['ctrl-g', 'ctrl-b']},
    {'focus': [], 'close_terminal': [], 'classic': []},
]


class MenuRule(unittest.TestCase):
    """keystext is the port of the menu's rule: for the same text and chords both give the same bytes."""

    def texts(self):
        inst = installed_text()
        b = load(KEYS)
        b = cmd_install.merge_keys(load(DEFAULT_KEYS), b)
        b['layout:clankshire']['f9'] = 'app.help'
        b['layout:clankshire']['ctrl-w'] = 'app.user'
        b['global']['f8'] = 'clankshire.focus'
        b['mod:other'] = {'ctrl-y': 'other.go'}
        compact = ('{"global": {"ctrl-shift-t": "tab.new", "ctrl-escape": {"command": "layout.switch", "args": {"name": "clankshire"}}},\n'
                   ' "layout:clankshire": {"ctrl-space": "clankshire.focus", "ctrl-q": "clankshire.close-terminal", "ctrl-shift-w": '
                   '"clankshire.close-terminal", "ctrl-shift-x": "clankshire.close-terminal", "ctrl-escape": {"command": "layout.switch", '
                   '"args": {"name": "main"}}},\n "mod:clankshire": {"tab": "clankshire.tab", "shift-tab": "clankshire.tab"},\n'
                   ' "x": {"n": 1.50, "e": 1E3, "s": "ä\\u00e9\\n"}}\n')
        with open(DEFAULT_KEYS, encoding='utf-8', newline='') as f:
            default = f.read()
        return [inst, cmd_install.dump_keys(b), compact, default, '{}', '{}\n', '{"global": {}}',
                '{\n  "global": {\n    "ctrl-g": {"command": "layout.switch", "args": {"name": "clankshire"}}\n  }\n}\n',
                '{"layout:clankshire": {"ctrl-q": "clankshire.close-terminal", "ctrl-q": "clankshire.close-terminal", "f1": "x"}}',
                '{"layout:clankshire": "nope", "global": {"ctrl-g": "app.palette"}}', '[1, 2]', '{"global": {']

    def test_same_bytes_as_the_menu(self):
        cases = [[t, c] for t in self.texts() for c in MOVES]
        want = menu(cases)
        for (t, c), w in zip(cases, want):
            got = py_apply(t, c)
            if isinstance(w, dict):
                self.assertIsInstance(got, dict, (t, c))
            else:
                self.assertEqual(got, w, 'text %r chords %r' % (t[:60], c))

    def test_menu_then_menu_again_from_python(self):
        """Python applied to the menu's own result changes nothing (both are the same rule)."""
        inst = installed_text()
        for c in MOVES:
            once = menu([[inst, c]])[0]
            self.assertEqual(py_apply(once, c), once, c)


class InstallKeepsChords(Tmp):
    """Package T3: a chord changed in the settings menu survives `tools/clankshire install` (client.json "keys")."""

    def setUp(self):
        super().setUp()
        self.home = os.path.join(self.tmp, 'home')
        self.path = os.path.join(self.home, 'keys.json')

    def client(self, keys):
        os.makedirs(os.path.join(self.home, 'data', 'clankshire', 'state'), exist_ok=True)
        d = {'format': 1, 'lang': 'en'}
        if keys is not None:
            d['keys'] = keys
        with open(os.path.join(self.home, 'data', 'clankshire', 'state', 'client.json'), 'w', encoding='utf-8') as f:
            json.dump(d, f)

    def test_without_chords_the_bytes_of_before(self):
        """No chords in client.json (none, other actions only, a broken file): merge_keys + json.dump as always."""
        for keys in (None, {'up': ['w'], 'menu': ['m']}, {'focus': 'ctrl-x'}):
            if os.path.exists(self.path):
                os.remove(self.path)
            self.client(keys)
            self.assertEqual(cmd_install.install_keys(self.home), 'written')
            self.assertEqual(raw(self.path), installed_text().encode('utf-8'), keys)
            self.assertEqual(cmd_install.install_keys(self.home), 'unchanged')
        write(os.path.join(self.home, 'data', 'clankshire', 'state', 'client.json'), '{ broken')
        os.remove(self.path)
        self.assertEqual(cmd_install.install_keys(self.home), 'written')
        self.assertEqual(raw(self.path), installed_text().encode('utf-8'))

    def test_menu_change_survives_install(self):
        """Install, the menu moves chords (node), install again: the file stays byte for byte as the menu wrote it."""
        self.assertEqual(cmd_install.install_keys(self.home), 'written')
        for c in MOVES[1:]:
            with open(self.path, encoding='utf-8', newline='') as f:
                before = f.read()
            changed = menu([[before, c]])[0]
            write(self.path, changed)
            self.client({k: v for k, v in c.items()})
            st = os.stat(self.path).st_mtime_ns
            self.assertEqual(cmd_install.install_keys(self.home), 'unchanged', c)
            self.assertEqual(raw(self.path).decode('utf-8'), changed, c)
            self.assertEqual(os.stat(self.path).st_mtime_ns, st)
        # the menu resets the chords: client.json names none, install leaves the menu's file as it is
        with open(self.path, encoding='utf-8', newline='') as f:
            reset = menu([[f.read(), keystext.CHORDS]])[0]
        write(self.path, reset)
        self.client({})
        self.assertEqual(cmd_install.install_keys(self.home), 'unchanged')
        self.assertEqual(raw(self.path).decode('utf-8'), reset)

    def test_fresh_home_with_chords(self):
        """No keys.json yet, client.json names chords: what install writes and the menu then applies."""
        for c in MOVES[1:]:
            if os.path.exists(self.path):
                os.remove(self.path)
            self.client(c)
            self.assertEqual(cmd_install.install_keys(self.home), 'written')
            self.assertEqual(raw(self.path).decode('utf-8'), menu([[installed_text(), c]])[0], c)
            self.assertEqual(cmd_install.install_keys(self.home), 'unchanged', c)

    def test_foreign_file_keeps_its_bytes(self):
        """A hand-written keys.json with every clankshire entry: only the moved chord changes, formatting stays."""
        os.makedirs(self.home, exist_ok=True)
        text = MenuRule.texts(self)[2]
        write(self.path, text)
        self.client({'close_terminal': ['ctrl-w']})
        self.assertEqual(cmd_install.install_keys(self.home), 'written')
        self.assertEqual(raw(self.path).decode('utf-8'), text.replace('"ctrl-q": "clankshire.close-terminal"',
                                                                     '"ctrl-w": "clankshire.close-terminal"'))
        self.assertEqual(raw(self.path).decode('utf-8'), menu([[text, {'close_terminal': ['ctrl-w']}]])[0])

    def test_missing_clankshire_entry_is_added_and_chord_kept(self):
        """A file without mod:clankshire (a clankshire entry the menu does not own): install adds it and keeps ctrl-w."""
        b = json.loads(menu([[installed_text(), {'close_terminal': ['ctrl-w']}]])[0])
        del b['mod:clankshire']
        os.makedirs(self.home, exist_ok=True)
        write(self.path, cmd_install.dump_keys(b))
        self.client({'close_terminal': ['ctrl-w']})
        self.assertEqual(cmd_install.install_keys(self.home), 'written')
        got = load(self.path)
        self.assertEqual(got['mod:clankshire'], {'tab': 'clankshire.tab', 'shift-tab': 'clankshire.tab'})
        self.assertEqual(got['layout:clankshire'].get('ctrl-w'), 'clankshire.close-terminal')
        self.assertNotIn('ctrl-q', got['layout:clankshire'])
        self.assertEqual(cmd_install.install_keys(self.home), 'unchanged')

    def test_foreign_entry_on_a_chord_key_stays(self):
        """A keys.json without clankshire's entries whose own entries hold clankshire's chord keys (global ctrl-g, ctrl-q in
        layout:clankshire): with menu chords install never writes over them, like the menu (review finding)."""
        base = {'global': {'ctrl-g': 'pane.zoom'}, 'terminal': {'ctrl-b': 'pane.split'}}
        base_text = cmd_install.dump_keys(base)
        os.makedirs(self.home, exist_ok=True)
        write(self.path, base_text)
        self.client({'classic': ['ctrl-escape']})
        self.assertEqual(cmd_install.install_keys(self.home), 'written')
        full = dict(keystext.CHORDS, classic=['ctrl-escape'])
        self.assertEqual(raw(self.path).decode('utf-8'), menu([[base_text, full]])[0])
        self.assertEqual(load(self.path)['global']['ctrl-g'], 'pane.zoom')
        self.assertEqual(cmd_install.install_keys(self.home), 'unchanged')
        for base in ({'global': {'Ctrl-G': 'pane.zoom'}},
                     {'global': {'ctrl-g': 'pane.zoom'}, 'layout:clankshire': {'ctrl-q': 'app.quit', 'f1': 'x'}}):
            for c in MOVES[1:]:
                write(self.path, cmd_install.dump_keys(base))
                self.client(c)
                self.assertEqual(cmd_install.install_keys(self.home), 'written', (base, c))
                got = load(self.path)
                for sec, entries in base.items():
                    for k, v in entries.items():
                        self.assertEqual(got[sec].get(k), v, (base, c, sec, k))
                self.assertEqual(cmd_install.install_keys(self.home), 'unchanged', (base, c))

    def test_chord_moved_in_keys_clankshire_json(self):
        """keys/clankshire.json moves a chord (K1: classic view ctrl-g -> ctrl-escape): an update install takes the old
        clankshire chord entries out instead of keeping them next to the new ones; without menu chords."""
        clankshire = load(KEYS)
        self.assertEqual(keystext.clankshire_chords(clankshire)['classic'], ['ctrl-escape'])
        old = json.loads(json.dumps(clankshire))                       # the file as it was before K1
        old['global'] = {'ctrl-g': old['global'].pop('ctrl-escape')}
        old['layout:clankshire']['ctrl-g'] = old['layout:clankshire'].pop('ctrl-escape')
        kf = os.path.join(self.tmp, 'clankshire-old.json')
        with open(kf, 'w', encoding='utf-8') as f:
            json.dump(old, f)
        self.assertEqual(cmd_install.install_keys(self.home, keys_file=kf), 'written')
        self.assertEqual(load(self.path)['layout:clankshire']['ctrl-g'], {'command': 'layout.switch', 'args': {'name': 'main'}})
        self.assertEqual(cmd_install.install_keys(self.home), 'written')    # update to the current keys/clankshire.json
        got = load(self.path)
        self.assertEqual(got['global']['ctrl-escape'], {'command': 'layout.switch', 'args': {'name': 'clankshire'}})
        self.assertEqual(got['layout:clankshire']['ctrl-escape'], {'command': 'layout.switch', 'args': {'name': 'main'}})
        self.assertNotIn('ctrl-g', got['layout:clankshire'])
        self.assertEqual(got['global'].get('ctrl-g'), load(DEFAULT_KEYS)['global'].get('ctrl-g'))
        self.assertEqual(cmd_install.install_keys(self.home), 'unchanged')
        # a fresh home: exactly merge_keys + json.dump (nothing stale to take out)
        os.remove(self.path)
        self.assertEqual(cmd_install.install_keys(self.home), 'written')
        self.assertEqual(raw(self.path).decode('utf-8'), installed_text())

class SyncIsQuick(Tmp):
    """Package T3: install copies only new or changed files (size and time, the bytes when only the time differs)."""

    def test_unchanged_files_are_not_read_again(self):
        src, dst = os.path.join(self.tmp, 's'), os.path.join(self.tmp, 'd')
        os.makedirs(os.path.join(src, 'a'))
        for i in range(5):
            write(os.path.join(src, 'a', 'f%d.txt' % i), 'x' * i)
        write(os.path.join(src, 'g.txt'), 'g')
        self.assertEqual(cmd_install.sync_tree(src, dst), {'copied': 6, 'deleted': 0})
        self.assertEqual(cmd_install.sync_tree(src, dst), {'copied': 0, 'deleted': 0})
        with mock.patch('builtins.open', side_effect=AssertionError('read')):
            self.assertEqual(cmd_install.sync_tree(src, dst), {'copied': 0, 'deleted': 0})
        # same size, new bytes, other time: copied; same bytes, other time: only the time is taken over
        write(os.path.join(src, 'g.txt'), 'h')
        os.utime(os.path.join(dst, 'a', 'f3.txt'), ns=(0, 10 ** 9))
        self.assertEqual(cmd_install.sync_tree(src, dst), {'copied': 1, 'deleted': 0})
        self.assertEqual(raw(os.path.join(dst, 'g.txt')), b'h')
        self.assertEqual(os.stat(os.path.join(dst, 'a', 'f3.txt')).st_mtime_ns, os.stat(os.path.join(src, 'a', 'f3.txt')).st_mtime_ns)
        os.remove(os.path.join(src, 'a', 'f0.txt'))
        self.assertEqual(cmd_install.sync_tree(src, dst), {'copied': 0, 'deleted': 1})


if __name__ == '__main__':
    unittest.main()
