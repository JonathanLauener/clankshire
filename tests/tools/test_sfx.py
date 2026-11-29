"""E4 (#89): tools/clankshirelib/mksfx.py makes every sound key of Spec 04 §17 from the standard library only: MP3 mono
44.1 kHz under 1.5 s, the WAV stage byte-identical on a second run; the test tune; the theme lager names every key and
holds no audio file that mksfx.py did not make (CREDITS.md says so), except music the user put into a theme's
music/ folder and credited."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

from helpers import ROOT  # noqa: F401  (puts tools/ and tools/clankshirelib/ on sys.path)
import check  # noqa: E402
import mksfx  # noqa: E402

LAGER = os.path.join(ROOT, 'content', 'themes', 'lager')
SPIKE = os.path.join('spike', 's2', 'sounds') + os.sep
AUDIO_EXT = ('.mp3', '.wav', '.ogg', '.oga', '.flac', '.opus', '.m4a', '.aac', '.mid', '.midi', '.mod', '.xm')


def read(path):
    with open(path, 'rb') as f:
        return f.read()


@unittest.skipUnless(shutil.which('mpv'), 'mpv fehlt')
class TestSfx(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='test-sfx-')
        cls.out1 = os.path.join(cls.tmp, 'mp3a')
        cls.wav1 = os.path.join(cls.tmp, 'wava')
        cls.res1 = mksfx.make(cls.out1, cls.wav1)
        cls.out2 = os.path.join(cls.tmp, 'mp3b')
        cls.wav2 = os.path.join(cls.tmp, 'wavb')
        cls.res2 = mksfx.make(cls.out2, cls.wav2)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_every_key_of_spec_04(self):
        spec = open(os.path.join(ROOT, 'plan', 'specs', '04-bedienung.md'), encoding='utf-8').read()
        part = spec[spec.index('## §17'):spec.index('## §18')]
        for k in mksfx.KEYS:
            self.assertIn('`%s`' % k, part, k)
        self.assertEqual(sorted(self.res1), sorted(mksfx.KEYS))

    def test_mp3_mono_44k_short(self):
        for key, (wav, mp3) in sorted(self.res1.items()):
            self.assertTrue(os.path.isfile(mp3), mp3)
            self.assertEqual(os.path.basename(mp3), mksfx.file_name(key))
            info = check.sound_info(mp3)
            self.assertIsNotNone(info, mp3)
            secs, ch, rate = info
            self.assertEqual((ch, rate), (1, 44100), key)
            self.assertLess(secs, 1.5, key)
            self.assertGreater(secs, 0.03, key)
            w = check.sound_info(wav)
            self.assertEqual((w[1], w[2]), (1, 44100), key)
            self.assertLess(w[0], 1.5, key)

    def test_wav_stage_byte_identical(self):
        for key in mksfx.KEYS:
            self.assertEqual(read(self.res1[key][0]), read(self.res2[key][0]), key)

    def test_theme_files_are_these_sounds(self):
        """The MP3s in content/themes/lager/sounds/ are what mksfx.py makes now (mpv's encoder is deterministic too)."""
        for key in mksfx.KEYS:
            mine = os.path.join(LAGER, 'sounds', mksfx.file_name(key))
            self.assertTrue(os.path.isfile(mine), mine)
            self.assertEqual(read(mine), read(self.res1[key][1]), '%s: neu erzeugen mit python3 tools/clankshirelib/mksfx.py' % key)

    def test_test_tune(self):
        p = mksfx.make_tune(5, os.path.join(self.tmp, 'tune.mp3'))
        secs, ch, rate = check.sound_info(p)
        self.assertTrue(4.9 < secs < 5.3, secs)
        self.assertEqual((ch, rate), (1, 44100))
        w1 = mksfx.make_tune(5, os.path.join(self.tmp, 't1.wav'))
        w2 = mksfx.make_tune(5, os.path.join(self.tmp, 't2.wav'))
        self.assertEqual(read(w1), read(w2))


SKIP = {'.git', '.dev', '.claude', '.worktrees', 'build', 'node_modules', '__pycache__'}


def project_files():
    """The project's files relative to ROOT: tracked and untracked-but-not-ignored ones (git), so other checkouts
    inside this one (.claude/worktrees/, .worktrees/) and ignored folders do not count; os.walk without git."""
    try:
        out = subprocess.run(['git', '-C', ROOT, 'ls-files', '-z', '--cached', '--others', '--exclude-standard'],
                             capture_output=True, check=True).stdout.decode('utf-8', 'replace')
        rels = [r for r in out.split('\0') if r and not r.endswith('/')]
    except (OSError, subprocess.CalledProcessError):
        rels = []
        for base, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in SKIP]
            rels += [os.path.relpath(os.path.join(base, fn), ROOT) for fn in files]
    return sorted({r.replace(os.sep, '/') for r in rels if not set(r.split('/')[:-1]) & SKIP and os.path.isfile(os.path.join(ROOT, r))})


def credited(theme_dir, rel):
    """CREDITS.md of the theme names the file (its path relative to the theme or its file name as a word of its own)."""
    p = os.path.join(theme_dir, 'CREDITS.md')
    text = open(p, encoding='utf-8').read() if os.path.isfile(p) else ''
    return any(re.search(r'(?<![\w./-])%s(?![\w/-]|\.\w)' % re.escape(n), text) for n in (rel, rel.rsplit('/', 1)[-1]))


class TestNoForeignAudio(unittest.TestCase):
    def test_only_mksfx_audio_in_the_project(self):
        """Every audio file of the project is a sound of mksfx.py in lager's sounds/ folder, or a piece of music the user
        put into a theme's music/ folder and named in that theme's CREDITS.md (music/LIESMICH.md); the one other
        exception are the quiet test beeps of spike S2 (spike/s2/sounds/, made with Python's wave module and mpv,
        spike/s2/run_sound.py; never shipped, no theme names them). CREDITS.md of lager names mksfx.py; every entry of a
        theme's music lists is such a credited file of that theme."""
        made = {mksfx.file_name(k) for k in mksfx.KEYS}
        themes = os.path.join(ROOT, 'content', 'themes')
        found, foreign = [], []
        for rel in project_files():
            if not rel.lower().endswith(AUDIO_EXT) or rel.startswith(SPIKE.replace(os.sep, '/')):
                continue
            parts = rel.split('/')
            if parts[:2] == ['content', 'themes'] and len(parts) > 4 and parts[3] == 'music':
                if not credited(os.path.join(themes, parts[2]), '/'.join(parts[3:])):
                    foreign.append(rel)
                continue
            found.append(rel)
        self.assertEqual(foreign, [], 'Musik ohne Eintrag in CREDITS.md des Themes')
        self.assertEqual(sorted(found), sorted('content/themes/lager/sounds/' + f for f in made), found)
        credits = open(os.path.join(LAGER, 'CREDITS.md'), encoding='utf-8').read()
        self.assertIn('Alle Töne mit `mksfx.py` selbst erzeugt', credits)
        for tid in os.listdir(themes):
            p = os.path.join(themes, tid, 'theme.json')
            mu = (json.load(open(p, encoding='utf-8')).get('music') or {}) if os.path.isfile(p) else {}
            for rel in (mu.get('day') or []) + (mu.get('night') or []):
                self.assertTrue(os.path.isfile(os.path.join(themes, tid, rel)), '%s: %s fehlt' % (tid, rel))
                self.assertTrue(credited(os.path.join(themes, tid), rel), '%s: %s nicht in CREDITS.md' % (tid, rel))


if __name__ == '__main__':
    unittest.main()
