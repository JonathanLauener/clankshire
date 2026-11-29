"""Package C4: tools/clankshire keys install|uninstall (backup, foreign entries stay, idempotent) and
tools/clankshire install --real --dry-run (every write listed, nothing outside the home and ~/.local/bin/clankshire)."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import types
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts tools/ and tools/clankshirelib/ on sys.path)
from helpers import ROOT

import cmd_hooks
import cmd_install
import cmd_keys

FOREIGN = '{\n  "global": {\n    "ctrl-k": "palette.open",\n    "ctrl-escape": "foo.bar"\n  },\n  "terminal": {\n    "ctrl-c": "copy"\n  }\n}\n'


def read(path):
    with open(path, encoding='utf-8', newline='') as f:
        return f.read()


def snapshot(root):
    out = {}
    for d, dirs, files in os.walk(root):
        for n in files + [x for x in dirs if os.path.islink(os.path.join(d, x))]:
            p = os.path.join(d, n)
            out[os.path.relpath(p, root)] = os.readlink(p) if os.path.islink(p) else read(p) if p.endswith('.json') else os.path.getsize(p)
    return out


def keys_cli(action, home, *extra):
    args = types.SimpleNamespace(action=action, home=home, real='--real' in extra, dry_run='--dry-run' in extra)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        rc = cmd_keys.run(args)
    return rc, buf.getvalue()


class Keys(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='clankshire-keys-')
        self.home = os.path.join(self.tmp, 'home')
        os.makedirs(self.home)
        self.addCleanup(shutil.rmtree, self.tmp)

    def keys(self):
        return os.path.join(self.home, 'keys.json')

    def test_install_twice_keeps_foreign_and_backs_up_once(self):
        with open(self.keys(), 'w') as f:
            f.write(FOREIGN)
        rc, out = keys_cli('install', self.home)
        self.assertEqual(rc, 0, out)
        data = json.loads(read(self.keys()))
        self.assertEqual(data['global']['ctrl-k'], 'palette.open')
        self.assertEqual(data['terminal'], {'ctrl-c': 'copy'})
        self.assertEqual(data['global']['ctrl-escape'], 'foo.bar', 'a foreign entry on a chord key stays')
        self.assertEqual(data['layout:clankshire']['ctrl-space'], 'clankshire.focus')
        self.assertEqual(data['mod:clankshire']['tab'], 'clankshire.tab')
        self.assertEqual(len(cmd_hooks.backups(self.keys())), 1)
        self.assertEqual(read(cmd_hooks.backups(self.keys())[0]), FOREIGN)
        text = read(self.keys())
        rc, out = keys_cli('install', self.home)
        self.assertIn('Unverändert', out)
        self.assertEqual(read(self.keys()), text)
        self.assertEqual(len(cmd_hooks.backups(self.keys())), 1, 'no second backup for nothing')
        self.assertEqual(keys_cli('status', self.home)[0], 0)

    def test_uninstall_brings_back_the_bytes(self):
        with open(self.keys(), 'w') as f:
            f.write(FOREIGN)
        keys_cli('install', self.home)
        rc, out = keys_cli('uninstall', self.home)
        self.assertEqual(rc, 0, out)
        self.assertEqual(read(self.keys()), FOREIGN)
        rc, out = keys_cli('uninstall', self.home)
        self.assertIn('Unverändert', out)
        self.assertEqual(keys_cli('status', self.home)[0], 1)

    def test_uninstall_after_a_foreign_edit_removes_only_clankshire(self):
        with open(self.keys(), 'w') as f:
            f.write(FOREIGN)
        keys_cli('install', self.home)
        data = json.loads(read(self.keys()))
        data['global']['alt-x'] = 'mine.thing'                    # edited after install: no exact backup any more
        data['layout:clankshire']['alt-y'] = 'mine.other'
        with open(self.keys(), 'w') as f:
            json.dump(data, f, indent=2)
        keys_cli('uninstall', self.home)
        after = json.loads(read(self.keys()))
        self.assertEqual(after['global'], {'ctrl-k': 'palette.open', 'ctrl-escape': 'foo.bar', 'alt-x': 'mine.thing'})
        self.assertEqual(after['layout:clankshire'], {'alt-y': 'mine.other'})
        self.assertNotIn('mod:clankshire', after)
        self.assertEqual(after['terminal'], {'ctrl-c': 'copy'})

    def test_fresh_home_and_dry_run(self):
        rc, out = keys_cli('install', self.home, '--dry-run')
        self.assertEqual(rc, 0)
        self.assertFalse(os.path.exists(self.keys()))
        self.assertIn('nur Anzeige', out)
        keys_cli('install', self.home)
        self.assertTrue(os.path.exists(self.keys()))
        self.assertEqual(cmd_hooks.backups(self.keys()), [], 'nothing to back up in a fresh home')
        before = read(self.keys())
        rc, out = keys_cli('uninstall', self.home, '--dry-run')
        self.assertEqual(read(self.keys()), before)
        keys_cli('uninstall', self.home)
        data = json.loads(read(self.keys()))
        for sec in ('layout:clankshire', 'mod:clankshire'):
            self.assertNotIn(sec, data)
        self.assertFalse(any(isinstance(v, str) and v.startswith('clankshire.') for s in data.values() for v in s.values()))

    def test_broken_file_stays(self):
        with open(self.keys(), 'w') as f:
            f.write('{ nope')
        for action in ('install', 'uninstall'):
            rc, out = keys_cli(action, self.home)
            self.assertEqual(rc, 1, out)
            self.assertEqual(read(self.keys()), '{ nope')

    def test_real_means_the_real_home(self):
        fake_real = os.path.join(self.tmp, 'real')
        os.makedirs(fake_real)
        with mock.patch.object(cmd_install, 'REAL_HOME', fake_real):
            keys_cli('install', None, '--real', '--dry-run')
            self.assertFalse(os.path.exists(os.path.join(fake_real, 'keys.json')))
            keys_cli('install', None, '--real')
            self.assertTrue(os.path.exists(os.path.join(fake_real, 'keys.json')))

    def test_real_with_home_is_refused(self):
        """--real always means the real home: together with --home it is refused, nothing is written anywhere."""
        fake_real = os.path.join(self.tmp, 'real')
        os.makedirs(fake_real)
        with mock.patch.object(cmd_install, 'REAL_HOME', fake_real):
            for action in ('install', 'uninstall', 'status'):
                with self.assertRaises(SystemExit) as cm:
                    keys_cli(action, self.home, '--real')
                self.assertIn('--home', str(cm.exception.code))
            with self.assertRaises(SystemExit):
                cmd_install.resolve_home(self.home, True)
            import cmd_doctor
            with self.assertRaises(SystemExit):
                cmd_doctor.app_home(types.SimpleNamespace(home=self.home, real=True))
        self.assertEqual(os.listdir(fake_real), [])
        self.assertFalse(os.path.exists(self.keys()))

    def test_not_utf8_gives_a_message_not_a_traceback(self):
        with open(self.keys(), 'wb') as f:
            f.write(b'{"global": {"a": "\xff"}}')
        for action in ('install', 'uninstall'):
            rc, out = keys_cli(action, self.home)
            self.assertEqual(rc, 1, out)
            self.assertIn('nicht lesbar', out)
        self.assertTrue(cmd_keys.installed(self.home).startswith('error'))


class InstallReal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='clankshire-real-')
        self.addCleanup(shutil.rmtree, self.tmp)
        self.home = os.path.join(self.tmp, 'cfg', 'herdr-app')
        self.bin = os.path.join(self.tmp, 'bin', 'clankshire')
        self.src = os.path.join(self.tmp, 'src')
        for p, t in {'build/manifest.json': '{"format": 1}', 'build/fonts/a.ttf': 'font',
                     'mod/clankshire/main.js': '// main', 'mod/clankshire/src/x.js': '// x', 'layouts/clankshire.json': '{}'}.items():
            p = os.path.join(self.src, p)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'w') as f:
                f.write(t)
        self.kw = dict(build_dir=os.path.join(self.src, 'build'), mod_dir=os.path.join(self.src, 'mod'),
                       layouts_dir=os.path.join(self.src, 'layouts'))

    def real(self, dry):
        buf = io.StringIO()
        with mock.patch.object(cmd_install, 'REAL_HOME', self.home):
            plan = cmd_install.install_real(self.home, dry_run=dry, bin_path=self.bin, log=lambda s: buf.write(s + '\n'), **self.kw)
        return plan, buf.getvalue()

    def test_dry_run_lists_every_write_and_writes_nothing(self):
        os.makedirs(os.path.join(self.home, 'mods', 'clankshire'))
        with open(os.path.join(self.home, 'mods', 'clankshire', 'main.js'), 'w') as f:
            f.write('// old')
        with open(os.path.join(self.home, 'mods', 'clankshire', 'gone.js'), 'w') as f:
            f.write('// gone')
        before = snapshot(self.tmp)
        plan, out = self.real(True)
        self.assertEqual(snapshot(self.tmp), before, 'dry run wrote something')
        paths = [p for _, p, _ in plan]
        for p in paths:
            self.assertTrue(p.startswith(self.home + os.sep) or p == self.bin, p)
        for want in ('mods/clankshire/main.js', 'mods/clankshire/src/x.js', 'mods/clankshire/fonts/a.ttf', 'layouts/clankshire.json',
                     'data/clankshire/build/manifest.json', 'keys.json', 'data/clankshire/tools.json'):
            self.assertIn(os.path.join(self.home, want), paths)
        self.assertIn(('delete', os.path.join(self.home, 'mods', 'clankshire', 'gone.js'), None), plan)
        self.assertIn(self.bin, paths)
        self.assertIn('sichern', out)
        self.assertIn('hooks install --real', out)
        for line in out.splitlines():
            self.assertIn('nur Anzeige', line)

    def test_real_backs_up_links_and_is_idempotent(self):
        os.makedirs(os.path.join(self.home, 'mods', 'clankshire'))
        with open(os.path.join(self.home, 'mods', 'clankshire', 'main.js'), 'w') as f:
            f.write('// old')
        with open(os.path.join(self.home, 'keys.json'), 'w') as f:
            f.write(FOREIGN)
        self.real(False)
        self.assertEqual(read(os.path.join(self.home, 'mods', 'clankshire', 'main.js')), '// main')
        backs = [os.path.join(d, n) for d, _, fs in os.walk(os.path.join(self.home, cmd_install.BACKUP_DIR)) for n in fs]
        self.assertEqual([read(b) for b in backs], ['// old'])
        self.assertFalse(os.path.islink(self.bin), 'a start script, not a symlink')
        self.assertEqual(read(self.bin), cmd_install.bin_text())
        self.assertEqual(json.loads(read(os.path.join(self.home, 'keys.json')))['global']['ctrl-k'], 'palette.open')
        self.assertEqual(len(cmd_hooks.backups(os.path.join(self.home, 'keys.json'))), 1)
        plan, _ = self.real(True)
        self.assertEqual(plan, [], 'a second install writes nothing')
        everything = [os.path.join(d, n) for d, _, fs in os.walk(self.tmp) for n in fs]
        for p in everything:
            self.assertTrue(p.startswith(self.home + os.sep) or p.startswith(self.src + os.sep) or p == self.bin, p)


    def test_linked_clankshire_runs(self):
        """~/.local/bin/clankshire as install --real writes it runs tools/clankshire with every sub command."""
        self.real(False)
        out = subprocess.run([self.bin, '--help'], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        for cmd in ('doctor', 'install', 'keys', 'build'):
            self.assertIn(cmd, out.stdout)

    def test_broken_keys_json_does_not_stop_the_install(self):
        """An unreadable keys.json: the dry run warns and plans keys-error, the real run copies, links, leaves
        keys.json alone and reports keys-error (no traceback)."""
        os.makedirs(self.home)
        for text in ('{ nope', '{"global": [1, 2]}'):
            with open(os.path.join(self.home, 'keys.json'), 'w') as f:
                f.write(text)
            plan, out = self.real(True)
            self.assertIn('keys-error', [op for op, _, _ in plan])
            self.assertIn('bleibt unverändert', out)
            plan, out = self.real(False)
            self.assertIn('keys-error', [op for op, _, _ in plan])
            self.assertEqual(read(os.path.join(self.home, 'keys.json')), text)
            self.assertEqual(read(os.path.join(self.home, 'mods', 'clankshire', 'main.js')), '// main')
            self.assertEqual(read(self.bin), cmd_install.bin_text())
            self.assertIn('Installiert in', out)
            self.assertEqual(cmd_hooks.backups(os.path.join(self.home, 'keys.json')), [])

    def test_run_returns_1_on_keys_error(self):
        os.makedirs(self.home)
        with open(os.path.join(self.home, 'keys.json'), 'w') as f:
            f.write('{ nope')
        args = types.SimpleNamespace(home=None, real=True, dry_run=True, scales='2')
        buf = io.StringIO()
        with mock.patch.object(cmd_install, 'REAL_HOME', self.home), \
                mock.patch.object(cmd_install, 'build', lambda *a, **k: None), \
                mock.patch.object(cmd_install, 'BIN', self.bin), \
                mock.patch.object(cmd_install.cli, 'build_dir', lambda: self.kw['build_dir']), \
                mock.patch.object(cmd_install, 'ROOT', self.src), \
                contextlib.redirect_stdout(buf):
            rc = cmd_install.run(args)
        self.assertEqual(rc, 1, buf.getvalue())
        self.assertIn('Tasten FEHLER', buf.getvalue())

    def test_app_written_files_stay_and_a_second_run_plans_nothing(self):
        """jsconfig.json and the .d.ts files the app writes into mods/clankshire at each start: neither deleted nor
        backed up by install --real."""
        app = ['mods/clankshire/jsconfig.json', 'mods/clankshire/gpui-kit.d.ts', 'mods/clankshire/src/gpui-kit.d.ts']
        self.real(False)
        for p in app:
            with open(os.path.join(self.home, p), 'w') as f:
                f.write('// app')
        plan, _ = self.real(True)
        self.assertEqual(plan, [])
        self.real(False)
        for p in app:
            self.assertEqual(read(os.path.join(self.home, p)), '// app')
        self.assertFalse(os.path.exists(os.path.join(self.home, cmd_install.BACKUP_DIR)))

    def test_dry_run_lists_the_keys_json_backup(self):
        os.makedirs(self.home)
        with open(os.path.join(self.home, 'keys.json'), 'w') as f:
            f.write(FOREIGN)
        _, out = self.real(True)
        self.assertRegex(out, r'sichern +\S*keys\.json -> \S*keys\.json\.clankshire-backup-\d{8}-\d{6}')


class Doctor(unittest.TestCase):
    def test_versions(self):
        import cmd_doctor
        self.assertEqual(cmd_doctor.compare_version('0.1.15', '0.1.15')[0], cmd_doctor.OK)
        level, text = cmd_doctor.compare_version('0.1.16', '0.1.15')
        self.assertEqual(level, cmd_doctor.WARN)
        self.assertIn('neuer', text)
        self.assertEqual(cmd_doctor.facts_version('herdr-app'), '0.1.15')

    def test_install_points(self):
        """A home without anything: errors (exit 1); after install into it: no error line."""
        import cmd_doctor
        tmp = tempfile.mkdtemp(prefix='clankshire-doctor-')
        self.addCleanup(shutil.rmtree, tmp)
        home = os.path.join(tmp, 'home')
        self.assertEqual([lv for lv, _ in cmd_doctor.install_points(home)], [cmd_doctor.ERR])
        os.makedirs(os.path.join(home, 'data', 'clankshire', 'state'))
        with open(os.path.join(home, 'data', 'clankshire', 'state', 'client.json'), 'w') as f:
            f.write('{ broken')
        pts = cmd_doctor.install_points(home)
        self.assertTrue(any(lv == cmd_doctor.ERR and t.startswith('Mod') for lv, t in pts), pts)
        self.assertTrue(any(lv == cmd_doctor.ERR and t.startswith('client.json') for lv, t in pts), pts)

    def test_app_written_files_are_no_difference(self):
        """jsconfig.json and the .d.ts files the app writes into the mod folder are not counted as a difference."""
        import cmd_doctor
        self.assertTrue(cmd_doctor.app_written(('delete', '/h/mods/clankshire/jsconfig.json')))
        self.assertTrue(cmd_doctor.app_written(('delete', '/h/mods/clankshire/src/ui/gpui-kit.d.ts')))
        self.assertFalse(cmd_doctor.app_written(('delete', '/h/mods/clankshire/src/old.js')))
        self.assertFalse(cmd_doctor.app_written(('copy', '/r/mod/clankshire/x.d.ts', '/h/mods/clankshire/x.d.ts')))


if __name__ == '__main__':
    unittest.main()
