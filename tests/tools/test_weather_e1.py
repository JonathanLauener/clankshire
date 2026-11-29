"""E1: weather pictures (tools/clankshirelib/weatherart.py), their check (validate) and their bake (manifest)."""
import os
import unittest

from helpers import Tmp, ROOT
from px import Img
import manifest
import weatherart


class WeatherArt(unittest.TestCase):
    def test_strips_frames_and_determinism(self):
        for name, fn in (('rain', weatherart.rain), ('snow', weatherart.snow), ('fog', weatherart.fog)):
            a, b = fn(32, 3), fn(32, 3)
            n = weatherart.FRAMES[name]
            self.assertEqual((a.w, a.h), (32 * n, 32), name)
            self.assertEqual(a.p, b.p, name + ': same seed, same picture')
            self.assertNotEqual(a.p, fn(32, 4).p, name + ': other seed, other picture')
            self.assertTrue(any(p[3] for p in a.p), name + ' draws something')
            self.assertTrue(all(p[3] < 255 for p in a.p), name + ': see-through everywhere')

    def test_rain_loops_over_four_frames(self):
        """Frame k is frame 0 moved down by k * cell / 4 (wrapped): the cycle 3 -> 0 goes on seamlessly."""
        im = weatherart.rain(32, 1)
        cell = 32

        def frame(k):
            return [[im.p[y * im.w + k * cell + x][3] for x in range(cell)] for y in range(cell)]
        f0 = frame(0)
        for k in range(1, 4):
            fk = frame(k)
            shifted = [f0[(y - k * cell // 4) % cell] for y in range(cell)]
            self.assertEqual(fk, shifted, 'frame %d' % k)

    def test_theme_files_are_the_script_output(self):
        """content/themes/lager/weather/ holds exactly what weatherart.py writes (default cell and seed)."""
        folder = os.path.join(ROOT, 'content', 'themes', 'lager', 'weather')
        for name, fn in (('rain', weatherart.rain), ('snow', weatherart.snow), ('fog', weatherart.fog)):
            im = Img.load(os.path.join(folder, name + '.png'))
            self.assertEqual(im.p, fn(weatherart.CELL, 1).p, name)


class WeatherTheme(Tmp):
    def setUp(self):
        super().setUp()
        self.base()

    def layers(self, **spec):
        os.makedirs(self.tdir('t', 'weather'), exist_ok=True)
        weatherart.rain(16, 1).save(self.tdir('t', 'weather', 'rain.png'))
        weatherart.fog(16, 1).save(self.tdir('t', 'weather', 'fog.png'))
        lay = {'rain': {'image': 'weather/rain.png', 'frames': 4, 'fps': 8},
               'fog': {'image': 'weather/fog.png', 'frames': 2, 'fps': 2, 'drift': [[4, 0], [-3, 1]]}}
        lay.update(spec)
        self.theme(weather={'kinds': ['clear', 'rain', 'fog'], 'layers': lay})
        with open(self.tdir('t', 'CREDITS.md'), 'a') as f:
            f.write('\n- `weather/` selbst erzeugt\n')

    def test_valid_layers(self):
        self.layers()
        self.assertEqual(self.issues(), [])
        self.assertFalse(any('weather' in m for m in self.issues('warn')), self.issues('warn'))

    def test_errors(self):
        self.layers(rain={'image': 'weather/rain.png', 'frames': 3, 'fps': 12})
        self.assertIssue('weather.layers.rain.fps')
        self.assertIssue('3 quadratische Kacheln')
        self.layers(rain={'image': 'weather/missing.png', 'frames': 4})
        self.assertIssue('Datei "weather/missing.png" fehlt')
        self.layers(fog={'image': 'weather/fog.png', 'frames': 2, 'drift': [[1, 2]]})
        self.assertIssue('weather.layers.fog.drift')
        self.theme(weather={'kinds': ['clear', 'hail']})
        self.assertIssue('weather.kinds')

    def test_layer_key_with_dot(self):
        """A layer key with a dot is reported (unknown kind), not a crash of validate."""
        self.layers(**{'rain.v2': {'image': 'weather/rain.png', 'frames': 4}})
        self.issues()                                      # raised KeyError before
        self.assertTrue(any('rain.v2' in m for m in self.issues('warn') + self.issues()),
                        self.issues('warn') + self.issues())
        self.layers(**{'rain.v2': {'image': 'weather/rain.png', 'frames': 3}})
        self.assertIssue('3 quadratische Kacheln')

    def test_bake_and_inherit(self):
        self.layers()
        self.theme('u', extends='t', weather={'kinds': ['clear']})
        r = manifest.build(self.content, self.out, scales=(2, 3))
        th = r['manifest']['themes']
        w = th['t']['weather']
        self.assertEqual(w['kinds'], ['clear', 'rain', 'fog'])
        self.assertEqual(set(w['layers']), {'rain', 'fog'})
        rain = w['layers']['rain']
        self.assertEqual((rain['size'], rain['frames'], rain['fps']), ([16, 16], 4, 8))
        self.assertNotIn('drift', rain)
        self.assertEqual(w['layers']['fog']['drift'], [[4, 0], [-3, 1]])
        for n in ('2', '3'):
            f = rain['files'][n]
            self.assertTrue(f.startswith('themes/t/weather/rain@%sx.' % n), f)
            im = Img.load(os.path.join(self.out, f))
            self.assertEqual((im.w, im.h), (64 * int(n), 16 * int(n)))
        u = th['u']['weather']
        self.assertEqual(u['kinds'], ['clear'])
        self.assertEqual(u['layers'], w['layers'], 'the child shares the parent\'s baked files')


if __name__ == '__main__':
    unittest.main()
