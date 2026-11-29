"""An install made before the rename to Clankshire (mod id "castle") is migrated: data folder moved, old mod folder,
layout and keys.json entries removed (cmd_install.legacy_plan), old hook entries replaced (cmd_hooks.LEGACY)."""
import json
import os
import unittest

import helpers  # noqa: F401  (puts tools/ and tools/clankshirelib/ on sys.path)
from helpers import ROOT, Tmp, write, wj

import cmd_hooks
import cmd_install

DEFAULT_KEYS = os.path.join(ROOT, 'research', 'herdr-app-0.1.14', 'keys.json')


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


class Install(Tmp):
    def tree(self):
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

    def old_home(self):
        home = os.path.join(self.tmp, 'home')
        write_dir = lambda *p: os.makedirs(os.path.join(home, *p), exist_ok=True)
        write_dir('mods', 'castle')
        write(os.path.join(home, 'mods', 'castle', 'main.js'), 'old')
        write_dir('layouts')
        write(os.path.join(home, 'layouts', 'castle.json'), '{}')
        wj(os.path.join(home, 'data', 'castle', 'state', 'client.json'), {'format': 1, 'lang': 'de'})
        keys = load(DEFAULT_KEYS)
        keys.setdefault('global', {})['ctrl-escape'] = {'command': 'layout.switch', 'args': {'name': 'castle'}}
        keys['global']['ctrl-k'] = 'mine.thing'
        keys['layout:castle'] = {'ctrl-space': 'castle.focus'}
        keys['mod:castle'] = {'tab': 'castle.tab'}
        wj(os.path.join(home, 'keys.json'), keys)
        return home

    def test_old_install_is_migrated(self):
        home = self.old_home()
        build, mod, lay = self.tree()
        plan = cmd_install.legacy_plan(home)
        self.assertEqual([op for op, _, _ in plan], ['move', 'delete', 'delete'])
        st = cmd_install.install(home, build, mod, lay, log=lambda *_: None)
        self.assertEqual(st['keys'], 'written')
        self.assertFalse(os.path.exists(os.path.join(home, 'mods', 'castle')))
        self.assertFalse(os.path.exists(os.path.join(home, 'layouts', 'castle.json')))
        self.assertFalse(os.path.exists(os.path.join(home, 'data', 'castle')))
        self.assertEqual(load(os.path.join(home, 'data', 'clankshire', 'state', 'client.json'))['lang'], 'de')
        keys = load(os.path.join(home, 'keys.json'))
        self.assertNotIn('layout:castle', keys)
        self.assertNotIn('mod:castle', keys)
        self.assertEqual(keys['global']['ctrl-escape'], {'command': 'layout.switch', 'args': {'name': 'clankshire'}})
        self.assertEqual(keys['global']['ctrl-k'], 'mine.thing')
        self.assertEqual(keys['layout:clankshire']['ctrl-space'], 'clankshire.focus')
        self.assertEqual(cmd_install.legacy_plan(home), [])
        self.assertEqual(cmd_install.install(home, build, mod, lay, log=lambda *_: None)['keys'], 'unchanged')

    def test_existing_new_data_folder_is_kept(self):
        home = self.old_home()
        wj(os.path.join(home, 'data', 'clankshire', 'state', 'client.json'), {'format': 1, 'lang': 'en'})
        self.assertNotIn('move', [op for op, _, _ in cmd_install.legacy_plan(home)])

    def test_legacy_bin_only_our_start_script(self):
        bindir = os.path.join(self.tmp, 'bin')
        os.makedirs(bindir)
        bin_path = os.path.join(bindir, 'clankshire')
        self.assertIsNone(cmd_install.legacy_bin(bin_path))
        write(os.path.join(bindir, 'castle'), '#!/bin/sh\nexec something-else "$@"\n')
        self.assertIsNone(cmd_install.legacy_bin(bin_path))
        write(os.path.join(bindir, 'castle'), '#!/bin/sh\n# Herdr Castle (tools/castle install --real): the castle '
              'tool of this checkout.\nexec /x/tools/castle "$@"\n')
        self.assertEqual(cmd_install.legacy_bin(bin_path), os.path.join(bindir, 'castle'))


class Hooks(unittest.TestCase):
    def test_old_hook_entry_is_replaced(self):
        old = os.path.join(ROOT, 'hooks', 'castle-hook.sh')
        text = json.dumps({'model': 'x', 'hooks': {ev: [{'hooks': [{'type': 'command', 'command': old}]}]
                                                    for ev in cmd_hooks.EVENTS}}, indent=2) + '\n'
        new = cmd_hooks.install_text(text)
        data = json.loads(new)
        self.assertEqual(data['model'], 'x')
        for ev in cmd_hooks.EVENTS:
            self.assertEqual(len(cmd_hooks.found(data, ev)), 1)
            self.assertFalse(any(cmd_hooks.is_legacy(h) for g in data['hooks'][ev] for h in g['hooks']))
        self.assertEqual(cmd_hooks.install_text(new), new)
        self.assertEqual(json.loads(cmd_hooks.uninstall_text(text)), {'model': 'x'})

    def test_old_path_still_runs_the_hook(self):
        self.assertTrue(os.access(os.path.join(ROOT, 'hooks', 'castle-hook.sh'), os.X_OK))


if __name__ == '__main__':
    unittest.main()
