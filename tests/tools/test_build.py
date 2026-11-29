import filecmp
import json
import os
import subprocess
import sys
import unittest

import helpers
from helpers import Tmp, grid_sheet, CLANKSHIRE, ROOT
from px import Img
import bake
import formats
import manifest


def tree(root):
    out = {}
    for base, _, files in os.walk(root):
        for fn in files:
            p = os.path.join(base, fn)
            with open(p, 'rb') as f:
                out[os.path.relpath(p, root)] = f.read()
    return out


class Build(Tmp):
    def setUp(self):
        super().setUp()
        os.environ['SOURCE_DATE_EPOCH'] = '1700000000'
        self.addCleanup(os.environ.pop, 'SOURCE_DATE_EPOCH', None)

    def project(self):
        self.base()
        self.char('walker', {'sheet': 'sheet.png', 'cell': [8, 8], 'anchor': [4, 7], 'mirror': {'left': 'right'},
                             'anims': {'idle': {'row': 0, 'frames': 2}, 'walk': {'row': 3, 'frames': 3}}},
                  grid_sheet(3, 6, 8, 8), role='Test', greeting='Hallo', tag_color='#112233', persona='persona.md')
        self.char('twin', {'use': 'walker'})
        self.char('mit_portrait', portrait='portrait.png', files={'portrait.png': Img(6, 6, '#abcdef')})
        with open(os.path.join(self.content, 'themes', 't', 'characters', 'walker', 'persona.md'), 'w') as f:
            f.write('# Walker\n')

    def read(self, out=None):
        return manifest.load_built(out or self.out)

    def raw(self, rel, out=None):
        with open(os.path.join(out or self.out, rel), 'rb') as f:
            return f.read()

    def two_themes(self):
        """project() plus a theme k that extends t with an own figure (two theme files of different size)."""
        self.project()
        self.theme('k', extends='t', name='K')
        self.char('kf', theme='k', role='K-Rolle')

    def test_manifest_compact_and_within_the_mod_read_limit(self):
        """T4: the mod reads manifest.json with readTextFile (at most 1 MiB): written compact, and a build whose
        index would be bigger stops with a clear message instead of a world that never loads."""
        self.project()
        manifest.build(self.content, self.out)
        data = self.raw('manifest.json')
        self.assertEqual(data, manifest.manifest_bytes(json.loads(data)))
        self.assertNotIn(b'\n ', data)
        old = manifest.MOD_READ_LIMIT
        manifest.MOD_READ_LIMIT = len(data) - 1
        try:
            with self.assertRaises(manifest.BuildError) as cm:
                manifest.build(self.content, self.out, force=True)
        finally:
            manifest.MOD_READ_LIMIT = old
        self.assertIn('readTextFile', str(cm.exception))
        self.assertIn('build/manifest.json wäre %d Bytes' % len(data), str(cm.exception))
        self.assertIn(str(len(data) - 1), str(cm.exception))

    def test_split_index_and_one_file_per_theme(self):
        """T5: manifest.json is an index without "themes"; theme_files names one compact file per theme with the
        hash of its bytes in the name; put together it is the object built before the split, byte for byte."""
        self.two_themes()
        r = manifest.build(self.content, self.out)
        index = json.loads(self.raw('manifest.json'))
        self.assertNotIn('themes', index)
        self.assertEqual(list(index), ['format', 'built', 'scales', 'base_theme', 'default_theme', 'fonts', 'theme_files'])
        self.assertEqual(sorted(index['theme_files']), ['k', 't'])
        whole = r['manifest']
        for tid, rel in index['theme_files'].items():
            data = self.raw(rel)
            self.assertEqual(rel, 'manifest/%s.%s.json' % (tid, bake.digest(data)))
            self.assertEqual(data, manifest.manifest_bytes(whole['themes'][tid]))   # exactly today's entry, compact
        self.assertEqual(sorted(os.listdir(os.path.join(self.out, 'manifest'))),
                         sorted(os.path.basename(p) for p in index['theme_files'].values()))
        got = self.read()
        self.assertEqual(got, whole)
        self.assertEqual(manifest.manifest_bytes(got), manifest.manifest_bytes(whole))      # same key order too
        self.assertEqual(list(got), ['format', 'built', 'scales', 'base_theme', 'default_theme', 'fonts', 'themes'])
        self.assertEqual([rel for rel, _ in r['files']], ['manifest.json'] + sorted(index['theme_files'].values()))
        self.assertEqual(dict(r['files'])['manifest.json'], len(self.raw('manifest.json')))
        self.assertEqual(r['warnings'], [])

    def test_too_big_theme_file_stops_the_build(self):
        """T5: the limit holds per file; the message names the file and its size."""
        self.two_themes()
        r = manifest.build(self.content, self.out)
        sizes = dict(r['files'])
        rel = max((p for p in sizes if p != 'manifest.json'), key=lambda p: sizes[p])
        self.assertLess(sizes['manifest.json'], sizes[rel])
        before = tree(self.out)
        with self.assertRaises(manifest.BuildError) as cm:
            manifest.build(self.content, self.out, limit=sizes[rel] - 1)
        msg = str(cm.exception)
        self.assertIn('build/%s wäre %d Bytes' % (rel, sizes[rel]), msg)
        self.assertIn(str(sizes[rel] - 1), msg)
        self.assertNotIn('manifest.json wäre', msg)
        self.assertEqual(tree(self.out), before)                              # nothing written

    def test_warning_from_three_quarters_of_the_limit(self):
        self.two_themes()
        r = manifest.build(self.content, self.out)
        sizes = dict(r['files'])
        rel = max((p for p in sizes if p != 'manifest.json'), key=lambda p: sizes[p])
        limit = sizes[rel] * 4 // 3                                           # the file has >= 75 % of it
        r2 = manifest.build(self.content, self.out, limit=limit)
        warned = [w for w in r2['warnings'] if 'build/%s ' % rel in w]
        self.assertEqual(len(warned), 1, r2['warnings'])
        self.assertIn('%d Bytes' % sizes[rel], warned[0])
        for w in manifest.build(self.content, self.out, limit=sizes[rel] * 4 // 3 + 8)['warnings']:
            self.assertNotIn('build/%s ' % rel, w)                            # just below 75 %: no warning for it

    def test_cli_names_every_manifest_file_and_warns(self):
        self.two_themes()
        import cmd_build
        import contextlib
        import io
        import types
        old = manifest.WARN_SHARE
        manifest.WARN_SHARE = 0.0                                             # every file is "big"
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
                cmd_build.run(types.SimpleNamespace(out=self.out, scales='2,3', force=False))
        finally:
            manifest.WARN_SHARE = old
        out = buf.getvalue()
        index = json.loads(self.raw('manifest.json'))
        for rel in ['manifest.json'] + list(index['theme_files'].values()):
            self.assertIn(rel, out)
            self.assertIn('Warnung: build/%s' % rel, out)
        self.assertIn('Build fertig', out)

    def test_gc_removes_the_old_theme_file(self):
        self.two_themes()
        manifest.build(self.content, self.out)
        old = json.loads(self.raw('manifest.json'))['theme_files']
        self.char('kf', theme='k', role='Andere Rolle')                      # only theme k changes
        manifest.build(self.content, self.out)
        new = json.loads(self.raw('manifest.json'))['theme_files']
        self.assertEqual(new['t'], old['t'])
        self.assertNotEqual(new['k'], old['k'])
        self.assertFalse(os.path.exists(os.path.join(self.out, old['k'])))
        self.assertTrue(os.path.isfile(os.path.join(self.out, new['k'])))
        self.assertEqual(self.read()['themes']['k']['characters']['kf']['role'], 'Andere Rolle')

    def test_load_built_reads_the_old_single_file(self):
        """A bake from before T5 (every theme in manifest.json) is read unchanged; the next build splits it."""
        self.two_themes()
        whole = manifest.build(self.content, self.out)['manifest']
        old_dir = os.path.join(self.tmp, 'old')
        os.makedirs(old_dir)
        with open(os.path.join(old_dir, 'manifest.json'), 'wb') as f:
            f.write(manifest.manifest_bytes(whole))
        self.assertEqual(manifest.load_built(old_dir), whole)
        for p in os.listdir(os.path.join(self.out, 'manifest')):            # the old layout in build/ itself
            os.remove(os.path.join(self.out, 'manifest', p))
        with open(os.path.join(self.out, 'manifest.json'), 'wb') as f:
            f.write(manifest.manifest_bytes(whole))
        r = manifest.build(self.content, self.out)
        self.assertEqual(r['manifest']['built'], whole['built'])
        self.assertNotIn('themes', json.loads(self.raw('manifest.json')))
        self.assertEqual(self.read(), whole)

    def test_load_built_names_a_missing_or_broken_theme_file(self):
        self.two_themes()
        manifest.build(self.content, self.out)
        rel = json.loads(self.raw('manifest.json'))['theme_files']['k']
        with open(os.path.join(self.out, rel), 'w') as f:
            f.write('{"id":')
        with self.assertRaises(manifest.ManifestError) as cm:
            self.read()
        self.assertIn('build/%s ist kaputt' % rel, str(cm.exception))
        with open(os.path.join(self.out, rel), 'wb') as f:
            f.write(b'{"id":"\xc3')  # a copy cut inside a multibyte character
        with self.assertRaises(manifest.ManifestError) as cm:
            self.read()
        self.assertIn('build/%s ist kaputt' % rel, str(cm.exception))
        os.remove(os.path.join(self.out, rel))
        with self.assertRaises(manifest.ManifestError) as cm:
            self.read()
        self.assertIn('build/%s fehlt' % rel, str(cm.exception))
        self.assertIsInstance(cm.exception, ValueError)
        with self.assertRaises(OSError):
            manifest.load_built(os.path.join(self.tmp, 'nirgends'))

    def test_manifest_shape(self):
        self.project()
        r = manifest.build(self.content, self.out)
        m = self.read()
        self.assertEqual(m['format'], 1)
        self.assertEqual(m['scales'], [2, 3])
        self.assertEqual(m['built'], '2023-11-14T22:13:20Z')
        w = m['themes']['t']['characters']['walker']
        self.assertEqual((w['name'], w['role'], w['greeting'], w['tag_color']), ('Walker', 'Test', 'Hallo', '#112233'))
        sp = w['sprite']
        self.assertEqual((sp['cell'], sp['anchor']), ([8, 8], [4, 7]))
        self.assertEqual(sorted(sp['sheets']), ['2', '3'])
        self.assertRegex(sp['sheets']['2'], r'^themes/t/characters/walker/sheet@2x\.[0-9a-f]{8}\.png$')
        self.assertEqual(sp['cols'], 3)
        self.assertEqual(sp['rows'], 8)                       # idle x4 directions (mirror included), walk x4
        for slot, dirs in sp['anims'].items():
            for d, a in dirs.items():
                self.assertEqual(set(a), {'row', 'frames', 'fps', 'loop'})
        self.assertEqual(sp['anims']['walk']['left']['frames'], 3)
        self.assertIn('persona', w)
        self.assertTrue(os.path.isfile(os.path.join(self.out, w['persona'])))
        # picture sizes: the sheet is cols*cell*N by rows*cell*N
        for n in (2, 3):
            im = Img.load(os.path.join(self.out, sp['sheets'][str(n)]))
            self.assertEqual((im.w, im.h), (3 * 8 * n, 8 * 8 * n))
        self.assertEqual(m['themes']['t']['characters']['mit_portrait']['portrait']['size'], [6, 6])
        self.assertEqual(r['manifest']['themes']['t']['fonts'], [])
        self.assertEqual((m['base_theme'], m['default_theme']), ('t', 't'))
        self.assertEqual(w['from'], 't')

    def test_use_bakes_once(self):
        self.project()
        r = manifest.build(self.content, self.out)
        m = self.read()
        chars = m['themes']['t']['characters']
        self.assertEqual(chars['twin']['sprite'], chars['walker']['sprite'])
        self.assertEqual(sum(1 for k in r['baked'] if k.startswith('characters/')), 2)    # walker and pf, not twin
        sheets = [f for f in tree(self.out) if '@2x' in f and 'sheet' in f]
        self.assertEqual(len(sheets), 2)

    def test_mirrored_rows_are_flipped_in_the_sheet(self):
        self.project()
        manifest.build(self.content, self.out)
        sp = self.read()['themes']['t']['characters']['walker']['sprite']
        sheet = Img.load(os.path.join(self.out, sp['sheets']['2']))
        # source colours differ per cell; the mirrored row must equal the flipped source row
        r, l = sp['anims']['walk']['right']['row'], sp['anims']['walk']['left']['row']
        cw = 16
        for x in range(cw):
            self.assertEqual(sheet.get(x, r * cw + 3), sheet.get(cw - 1 - x, l * cw + 3))
        self.assertEqual(sheet.get(0, r * cw), helpers.cell_colour(0, 4))

    def test_map_entry_and_coordinates(self):
        self.project()
        self.map(size=(8, 6), props=[{'id': 'k', 'image': 'props/k.png', 'at_px': [20, 30], 'anchor': [4, 7], 'frames': 2, 'fps': 5,
                                      'light': {'radius': 2, 'color': '#ff9a2e'}}],
                 lights=[{'at': [1, 1], 'radius': 1, 'color': '#ffffff'}], places=[])
        os.makedirs(os.path.join(self.content, 'themes', 't', 'maps', 'm', 'props'))
        Img(16, 8, '#ff00ff').save(os.path.join(self.content, 'themes', 't', 'maps', 'm', 'props', 'k.png'))
        manifest.build(self.content, self.out)
        mp = self.read()['themes']['t']['maps']['m']
        self.assertEqual((mp['tile'], mp['size']), (8, [8, 6]))
        self.assertEqual(len(mp['collision']), 6)
        p = mp['props'][0]
        self.assertEqual((p['at_px'], p['anchor'], p['size'], p['frames'], p['fps']), ([20, 30], [4, 7], [8, 8], 2, 5))
        self.assertEqual(Img.load(os.path.join(self.out, p['files']['3'])).w, 16 * 3)
        g = mp['chunks']['2']['ground'][0]
        self.assertEqual((g['x'], g['y'], g['w'], g['h']), (0, 0, 64, 48))                # drawing pixels
        im = Img.load(os.path.join(self.out, g['file']))
        self.assertEqual((im.w, im.h), (128, 96))
        self.assertEqual(sorted(mp['glows']), ['1', '2'])
        self.assertEqual(sorted(mp['glows']['2']), ['2', '3'])
        self.assertEqual(Img.load(os.path.join(self.out, mp['glows']['2']['3'])).w, 2 * 2 * 8 * 3)
        self.assertEqual(mp['mini']['scale'], 1.0)

    def test_chunks_at_most_1024_device_pixels(self):
        self.project()
        self.map('big', tile=32, size=(40, 33), places=[])
        manifest.build(self.content, self.out)
        mp = self.read()['themes']['t']['maps']['big']
        for n in ('2', '3'):
            for c in mp['chunks'][n]['ground']:
                self.assertLessEqual(c['w'] * int(n), 1024)
                self.assertLessEqual(c['h'] * int(n), 1024)
                im = Img.load(os.path.join(self.out, c['file']))
                self.assertEqual((im.w, im.h), (c['w'] * int(n), c['h'] * int(n)))
            self.assertEqual(sum(c['w'] * c['h'] for c in mp['chunks'][n]['ground']), 40 * 32 * 33 * 32)
        self.assertAlmostEqual(mp['mini']['scale'], 1 / 3)
        mini = Img.load(os.path.join(self.out, mp['mini']['file']))
        self.assertLessEqual(max(mini.w, mini.h), 480)

    def test_map_without_front(self):
        self.project()
        manifest.build(self.content, self.out)
        c = self.read()['themes']['t']['maps']['m']['chunks']['2']
        self.assertEqual((c['front'], c['night_front']), ([], []))
        self.assertTrue(c['ground'] and c['night_ground'])

    def test_front_layer_and_night(self):
        self.project()
        self.map(front=True, places=[])
        manifest.build(self.content, self.out)
        c = self.read()['themes']['t']['maps']['m']['chunks']['2']
        self.assertEqual(len(c['front']), 1)
        day = Img.load(os.path.join(self.out, c['ground'][0]['file']))
        night = Img.load(os.path.join(self.out, c['night_ground'][0]['file']))
        d, n = day.get(5, 5), night.get(5, 5)
        # multiplied with the theme tint #8090ff, never plain black
        self.assertEqual(n[:3], (d[0] * 0x80 // 255, d[1] * 0x90 // 255, d[2] * 255 // 255))
        self.assertGreater(sum(n[:3]), 0)

    def test_night_brightens_at_lights(self):
        self.project()
        self.map(size=(8, 6), places=[], lights=[{'at': [4, 3], 'radius': 2, 'color': '#ffffff'}])
        manifest.build(self.content, self.out)
        c = self.read()['themes']['t']['maps']['m']['chunks']['2']
        night = Img.load(os.path.join(self.out, c['night_ground'][0]['file']))
        near, far = night.get(4 * 2 * 8 + 8, 3 * 2 * 8 + 8), night.get(2, 2)
        self.assertGreater(sum(near[:3]), sum(far[:3]))

    def test_own_night_images_are_used(self):
        self.project()
        folder = self.map(places=[], layers={'ground': 'ground.png', 'night_ground': 'n.png'})
        Img(64, 48, '#010203').save(os.path.join(folder, 'n.png'))
        manifest.build(self.content, self.out)
        c = self.read()['themes']['t']['maps']['m']['chunks']['2']
        self.assertEqual(Img.load(os.path.join(self.out, c['night_ground'][0]['file'])).get(1, 1)[:3], (1, 2, 3))

    def test_deterministic_and_incremental(self):
        self.project()
        r1 = manifest.build(self.content, self.out)
        self.assertTrue(r1['baked'] and not r1['reused'])
        first = tree(self.out)
        r2 = manifest.build(self.content, self.out)                        # same folder: nothing is baked again
        self.assertEqual(r2['baked'], [])
        self.assertEqual(sorted(r2['reused']), sorted(r1['baked']))
        self.assertEqual(tree(self.out), first)
        other = os.path.join(self.tmp, 'build2')                           # clean folder: byte-identical output
        manifest.build(self.content, other)
        self.assertEqual(tree(other), first)

    def test_built_stamp_is_stable_without_source_date(self):
        self.project()
        del os.environ['SOURCE_DATE_EPOCH']
        manifest.build(self.content, self.out)
        a = tree(self.out)
        manifest.build(self.content, self.out)
        self.assertEqual(tree(self.out), a)

    def test_change_rebakes_only_that_package(self):
        self.project()
        manifest.build(self.content, self.out)
        Img(64, 48, '#123456').save(os.path.join(self.content, 'themes', 't', 'maps', 'm', 'ground.png'))
        r = manifest.build(self.content, self.out)
        self.assertEqual(r['baked'], ['maps/t/m'])
        self.assertIn('characters/t/walker', r['reused'])

    def test_orphans_are_removed(self):
        self.project()
        manifest.build(self.content, self.out)
        old = self.read()['themes']['t']['maps']['m']['chunks']['2']['ground'][0]['file']
        Img(64, 48, '#123456').save(os.path.join(self.content, 'themes', 't', 'maps', 'm', 'ground.png'))
        manifest.build(self.content, self.out)
        self.assertFalse(os.path.exists(os.path.join(self.out, old)))

    def test_scales_option(self):
        self.project()
        manifest.build(self.content, self.out, scales=(4,))
        m = self.read()
        self.assertEqual(m['scales'], [4])
        self.assertEqual(list(m['themes']['t']['characters']['walker']['sprite']['sheets']), ['4'])

    def test_errors_stop_the_build(self):
        self.project()
        self.theme(leader='niemand')
        with self.assertRaises(manifest.BuildError):
            manifest.build(self.content, self.out)

    def test_theme_assets(self):
        self.project()
        d = os.path.join(self.content, 'themes', 't')
        os.makedirs(os.path.join(d, 'fonts'))
        os.makedirs(os.path.join(d, 'sounds'))
        with open(os.path.join(d, 'fonts', 'f.ttf'), 'wb') as f:
            f.write(b'font')
        with open(os.path.join(d, 'sounds', 'a.wav'), 'wb') as f:
            f.write(b'wav')
        self.theme(sounds={'notify.done': 'sounds/a.wav'})
        manifest.build(self.content, self.out)
        t = self.read()['themes']['t']
        self.assertEqual(t['fonts'], ['fonts/f.%s.ttf' % bake.digest(b'font')])        # flat folder, hashed name
        self.assertEqual(self.read()['fonts'], t['fonts'])
        self.assertEqual(t['sounds']['notify.done'], 'themes/t/sounds/a.wav')
        self.assertTrue(os.path.isfile(os.path.join(self.out, 'themes/t/sounds/a.wav')))


class CloseupSlots(Build):
    """Package T3: only the slots the dialog view uses are baked (formats.DIALOG_SLOTS), up to closeup_factors."""

    def test_only_used_slots_are_baked(self):
        self.base()
        files = {'c/idle.png': Img(10, 12, '#111'), 'c/think.png': Img(10, 12, '#222'), 'c/happy.png': Img(10, 12, '#333'),
                 'c/sad.png': Img(10, 12, '#444')}
        self.char('b', closeup={'images': {'dialog.idle': 'c/idle.png', 'dialog.think': 'c/think.png',
                                           'dialog.happy': 'c/happy.png', 'dialog.sad': 'c/sad.png'}}, files=files)
        manifest.build(self.content, self.out)
        cu = self.read()['themes']['t']['characters']['b']['closeup']
        self.assertEqual(sorted(cu['anims']), ['dialog.idle', 'dialog.think'])
        self.assertEqual(cu['unbaked'], ['dialog.happy', 'dialog.sad'])
        self.assertEqual(sorted(cu['anims']['dialog.idle']['files'], key=int), [str(n) for n in range(1, 17)])
        names = [f for f in tree(self.out) if '/characters/b/' in f]
        self.assertTrue(names and not [f for f in names if 'happy' in f or 'sad' in f], names)
        self.assertEqual(len([f for f in names if 'closeup.dialog.think@' in f]), 16)

    def test_check_is_skipped_when_nothing_changed(self):
        """The slow check runs once; again only when content or checking code changed or the last build failed."""
        from unittest import mock
        self.project()
        calls = []
        real = manifest.validate

        def counting(content):
            calls.append(1)
            return real(content)
        with mock.patch.object(manifest, 'validate', counting):
            manifest.build(self.content, self.out)
            manifest.build(self.content, self.out)
            self.assertEqual(len(calls), 1)
            with open(os.path.join(self.content, 'themes', 't', 'characters', 'walker', 'persona.md'), 'a') as f:
                f.write('more\n')
            manifest.build(self.content, self.out)
            self.assertEqual(len(calls), 2)
            manifest.build(self.content, self.out, force=True)
            self.assertEqual(len(calls), 3)
            os.remove(os.path.join(self.content, 'themes', 't', 'characters', 'walker', 'sheet.png'))
            with self.assertRaises(manifest.BuildError):
                manifest.build(self.content, self.out)
            with self.assertRaises(manifest.BuildError):
                manifest.build(self.content, self.out)
            self.assertEqual(len(calls), 5)


class SingleImageFigure(Tmp):
    def test_one_picture_figure_builds_and_previews(self):
        self.base()
        self.char('solo', {'sheet': 'sheet.png', 'cell': [24, 40], 'anims': {'idle': {'cells': {'down': [[0, 0]]}}}},
                  grid_sheet(1, 1, 24, 40))
        r = manifest.build(self.content, self.out)
        sp = r['manifest']['themes']['t']['characters']['solo']['sprite']
        self.assertEqual((sp['cell'], sp['cols'], sp['rows']), ([24, 40], 1, 1))
        self.assertEqual(sp['head_top'], 0)


class Spritemaker(unittest.TestCase):
    def test_retro_make(self):
        import tempfile
        d = tempfile.mkdtemp()
        look = os.path.join(d, 'look.json')
        with open(look, 'w') as f:
            json.dump({'skin': 'tan', 'hair_style': 'bob', 'top': 'tunic', 'unbekannt': 1, 'notes': 'x'}, f)
        out = subprocess.run([sys.executable, os.path.join(ROOT, 'tools/spritemakers/retro/make.py'), '--look', look, '--out', d],
                             capture_output=True, text=True, check=True).stdout
        sp = json.loads(out)
        im = Img.load(os.path.join(d, 'sheet.png'))
        self.assertEqual(sp['cell'], [32, 48])
        self.assertEqual((im.w, im.h), (32 * 4, 48 * 16))
        self.assertIn('idle', sp['anims'])
        self.assertIn('work.forge', sp['anims'])


class Cli(Tmp):
    def run_clankshire(self, *a):
        return subprocess.run([sys.executable, CLANKSHIRE] + list(a), capture_output=True, text=True)

    def test_commands_are_discovered(self):
        out = self.run_clankshire('--help').stdout
        for c in ('validate', 'build', 'install', 'preview', 'doctor'):
            self.assertIn(c, out)

    def test_validate_and_build_real_content(self):
        r = self.run_clankshire('validate')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = os.path.join(self.tmp, 'b')
        r = self.run_clankshire('build', '--out', out)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m = manifest.load_built(out)
        with open(os.path.join(out, 'manifest.json'), encoding='utf-8') as f:
            files = ['manifest.json'] + sorted(json.load(f)['theme_files'].values())
        for rel in files:
            self.assertIn(rel, r.stdout)                                     # T5: every manifest file with its size
            self.assertLess(os.path.getsize(os.path.join(out, rel)), manifest.WARN_SHARE * manifest.MOD_READ_LIMIT, rel)
        self.assertEqual((m['base_theme'], m['default_theme']), ('platzhalter', 'lager'))
        self.assertEqual(sorted(m['themes']), ['buero', 'lager', 'platzhalter'])
        # T4: buero extends lager, own map and five own figures, the lager cast inherited (same bake)
        bu = m['themes']['buero']
        self.assertEqual((bu['leader'], bu['chain'], bu['map_template']), ('ethan', ['buero', 'lager', 'platzhalter'], 'buero'))
        self.assertEqual((bu['maps']['buero']['from'], bu['maps']['buero']['collision_px']), ('buero', 8))
        self.assertTrue({'maya', 'ethan', 'jade', 'nina', 'noah'} <= set(bu['characters']))
        self.assertEqual(bu['characters']['edda'], m['themes']['lager']['characters']['edda'])
        self.assertEqual(bu['view'], m['themes']['lager']['view'])                               # inherited min_tiles
        base, lager = m['themes']['platzhalter'], m['themes']['lager']
        self.assertEqual(sorted(base['characters']), ['platzhalter'])
        self.assertEqual(sorted(base['maps']), ['testfeld', 'testfeld/haus', 'testfeld/kollision'])   # W1: test room
        self.assertEqual(sorted(m for m in lager['maps'] if not m.startswith('lager2/')),
                         ['lager', 'lager/zelt_kommando', 'lager/zelt_schlaf', 'lager2', 'testfeld', 'testfeld/haus',
                          'testfeld/kollision'])
        self.assertEqual(len([m for m in lager['maps'] if m.startswith('lager2/')]), 22)     # T2: interiors of lager2
        self.assertEqual((lager['maps']['testfeld']['from'], lager['maps']['lager']['from']), ('platzhalter', 'lager'))
        self.assertEqual(lager['maps']['testfeld'], dict(base['maps']['testfeld']))       # inherited: the same bake
        mp = lager['maps']['lager']
        self.assertEqual((mp['size'], mp['tile']), ([60, 34], 32))
        kinds = {p['kind'] for p in mp['places']}
        self.assertEqual(kinds, {'forge', 'table', 'training', 'lookout', 'supply', 'command', 'campfire', 'bed'})
        self.assertEqual(sorted(base['maps']['testfeld']['size']), [12, 20])
        self.assertEqual((lager['leader'], lager['chain']), ('edda', ['lager', 'platzhalter']))
        self.assertEqual(lager['characters']['anselm']['sprite'], base['characters']['platzhalter']['sprite'])
        self.assertEqual(lager['characters']['edda']['sprite']['cell'], [32, 32])            # T2: own walk sheet
        self.assertEqual(sorted(lager['characters']), ['anselm', 'bruno', 'du', 'edda', 'freya', 'gerold', 'henrike', 'ilse',
                                                       'jun', 'kaja', 'kofi', 'lars', 'liv', 'mei', 'mira', 'nadia',
                                                       'ottilie', 'platzhalter', 'rafael', 'runa', 'selma', 'till'])
        self.assertEqual(lager['from']['dialog.bg'], 'platzhalter')
        self.assertEqual([a['id'] for a in mp['areas']], ['feuer'])
        self.assertTrue(mp['dialog_bg'] and lager['maps']['lager/zelt_kommando']['dialog_bg'])
        self.assertIsNone(lager['maps']['lager/zelt_schlaf']['dialog_bg'])
        self.assertEqual({c: lager['characters'][c]['closeup']['source'] for c in ('edda', 'bruno', 'mira', 'till', 'anselm')},
                         {'edda': 'closeup', 'bruno': 'closeup', 'mira': 'closeup', 'till': 'closeup', 'anselm': 'sprite'})
        self.assertEqual(lager['characters']['edda']['closeup']['size'], [512, 672])         # T2: one picture per slot
        for c in ('edda', 'bruno', 'mira', 'till'):                     # T3: only the slots the view uses, up to 4
            cu = lager['characters'][c]['closeup']
            self.assertEqual(set(cu['anims']), set(formats.DIALOG_SLOTS), c)
            self.assertEqual(len(cu['unbaked']), 26, c)                   # the feelings
            self.assertFalse(set(cu['unbaked']) & set(formats.DIALOG_SLOTS), c)
            self.assertEqual(sorted(cu['anims']['dialog.idle']['files'], key=int), ['1', '2', '3', '4'], c)
        self.assertTrue(lager['fonts'] and all(f.startswith('fonts/') for f in lager['fonts']))

    def test_preview_character_and_map(self):
        a, b = os.path.join(self.tmp, 'p.png'), os.path.join(self.tmp, 'm.png')
        self.assertEqual(self.run_clankshire('preview', 'character', 'platzhalter', '-o', a).returncode, 0)
        r = self.run_clankshire('preview', 'map', 'testfeld', '-o', b, '--figures', '--collision', '--night', '--areas')
        self.assertEqual(r.returncode, 0, r.stderr)
        im = Img.load(b)
        self.assertEqual((im.w, im.h), (640, 384))
        self.assertGreater(Img.load(a).h, 48 * 3)

    def test_unknown_id(self):
        r = self.run_clankshire('preview', 'map', 'nirgends', '-o', os.path.join(self.tmp, 'x.png'))
        self.assertEqual(r.returncode, 1)

    def test_install_syncs_and_removes_orphans(self):
        import cmd_install
        build = os.path.join(self.tmp, 'build')
        os.makedirs(os.path.join(build, 'fonts'))
        for p in ('manifest.json', 'fonts/f.ttf', 'a.png'):
            helpers.write(os.path.join(build, p), 'x')
        mod = os.path.join(self.tmp, 'mod', 'clankshire')
        os.makedirs(mod)
        helpers.write(os.path.join(mod, 'main.lua'), '1')
        lay = os.path.join(self.tmp, 'layouts')
        os.makedirs(lay)
        helpers.write(os.path.join(lay, 'clankshire.json'), '{}')
        home = os.path.join(self.tmp, 'home')
        cmd_install.install(home, build, os.path.join(self.tmp, 'mod'), lay)
        for p in ('mods/clankshire/main.lua', 'mods/clankshire/fonts/f.ttf', 'layouts/clankshire.json', 'data/clankshire/build/a.png', 'data/clankshire/build/manifest.json'):
            self.assertTrue(os.path.isfile(os.path.join(home, p)), p)
        self.assertFalse(os.path.islink(os.path.join(home, 'mods', 'clankshire')))
        os.remove(os.path.join(build, 'a.png'))                          # an old build file disappears
        helpers.write(os.path.join(home, 'mods', 'clankshire', 'stale.lua'), 'x')
        st = cmd_install.install(home, build, os.path.join(self.tmp, 'mod'), lay)
        self.assertFalse(os.path.exists(os.path.join(home, 'data/clankshire/build/a.png')))
        self.assertFalse(os.path.exists(os.path.join(home, 'mods/clankshire/stale.lua')))
        self.assertTrue(os.path.isfile(os.path.join(home, 'mods/clankshire/fonts/f.ttf')))
        self.assertEqual(st['copied'], 0)

    def test_install_carries_theme_files_and_removes_old_ones(self):
        """T5: build/manifest/ comes along; a theme file of an older build disappears from the instance."""
        import cmd_install
        build = os.path.join(self.tmp, 'build')
        os.makedirs(os.path.join(build, 'manifest'))
        helpers.write(os.path.join(build, 'manifest.json'), '{"theme_files":{"t":"manifest/t.aaaaaaaa.json"}}')
        helpers.write(os.path.join(build, 'manifest', 't.aaaaaaaa.json'), '{}')
        home = os.path.join(self.tmp, 'home')
        empty = os.path.join(self.tmp, 'none')
        cmd_install.install(home, build, empty, empty, keys=False)
        inst = os.path.join(home, 'data', 'clankshire', 'build')
        self.assertTrue(os.path.isfile(os.path.join(inst, 'manifest', 't.aaaaaaaa.json')))
        os.rename(os.path.join(build, 'manifest', 't.aaaaaaaa.json'), os.path.join(build, 'manifest', 't.bbbbbbbb.json'))
        helpers.write(os.path.join(build, 'manifest.json'), '{"theme_files":{"t":"manifest/t.bbbbbbbb.json"}}')
        st = cmd_install.install(home, build, empty, empty, keys=False)
        self.assertEqual(sorted(os.listdir(os.path.join(inst, 'manifest'))), ['t.bbbbbbbb.json'])
        self.assertGreaterEqual(st['deleted'], 1)

    def test_install_refuses_the_real_home(self):
        import cmd_install
        with self.assertRaises(SystemExit):
            cmd_install.resolve_home(cmd_install.REAL_HOME, False)
        self.assertEqual(cmd_install.resolve_home(None, True), cmd_install.REAL_HOME)


if __name__ == '__main__':
    unittest.main()
