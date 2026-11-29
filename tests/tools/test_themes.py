"""Theme packages (Spec 01 section 0, package T1): inheritance, base theme, understandable messages for missing
parts, languages, the parts of the dialog view (dialog_bg, areas, closeup, frames, title) and the build per theme."""
import json
import math
import os
import struct
import subprocess
import sys
import unittest
import wave

import helpers
from helpers import Tmp, grid_sheet, wj, write, CLANKSHIRE
from px import Img
import bake
import check
import formats
import manifest


def rewrite(path, fn):
    with open(path, encoding='utf-8') as f:
        d = json.load(f)
    fn(d)
    wj(path, d)


SPRITE = {'sheet': 'sheet.png', 'cell': [8, 8], 'anchor': [4, 7], 'anims': {'idle': {'row': 0, 'frames': 1, 'dirs': ['down']}}}


class Inheritance(Tmp):
    def child(self, **over):
        self.base()
        return self.theme('k', extends='t', **over)

    def test_child_with_only_name_is_valid_and_inherits_everything(self):
        self.child()
        self.assertEqual(self.issues(), [])
        v = self.view('k')
        self.assertEqual(v.chain, ['k', 't'])
        self.assertEqual(sorted(v.characters), ['a', 'pf'])
        self.assertEqual(sorted(v.maps), ['m'])
        self.assertEqual((v.data['cast'], v.data['map_template'], v.data['extends']), (['a'], 'm', 't'))
        self.assertEqual(v.origin['cast'], 't')
        self.assertEqual(v.origin['name'], 'k')
        self.assertEqual(v.origin['characters.pf'], 't')
        self.assertEqual(v.data['dialog']['bg'], 't/dialog/bg.png')          # the file stays in the base's folder

    def test_objects_merge_lists_replace_null_means_none(self):
        self.base()
        self.theme(sounds={'door': 'sounds/d.wav', 'step': 'sounds/s.wav'}, music={'day': ['music/a.mp3'], 'volume': 0.5})
        self.theme('k', extends='t', ui={'colors': {'accent': '#ff0000'}}, cast=['pf'], sounds={'step': None},
                   music={'day': []})
        for f in ('sounds/d.wav', 'sounds/s.wav', 'music/a.mp3'):
            os.makedirs(os.path.dirname(self.tdir('t', f)), exist_ok=True)
            write(self.tdir('t', f), 'x')
        v = self.view('k')
        self.assertEqual(v.data['ui']['colors']['accent'], '#ff0000')
        self.assertEqual(v.data['ui']['colors']['panel'], helpers.BASE_COLORS['panel'])
        self.assertEqual(v.data['cast'], ['pf'])
        self.assertEqual(v.data['sounds'], {'door': 't/sounds/d.wav', 'step': None})
        self.assertEqual(v.data['music'], {'day': [], 'volume': 0.5})
        self.assertEqual(v.origin['ui'], 'k')

    def test_own_character_and_map_replace_the_parents(self):
        self.child(cast=['a'])
        self.map('i', parent='m', portals=[{'at': [1, 1], 'kind': 'door', 'to': 'm', 'spawn': 'default'}])
        self.char('a', theme='k', role='Eigen')
        self.map('m', theme='k', size=(5, 5))
        v = self.view('k')
        self.assertEqual(v.characters['a']['theme'], 'k')
        self.assertEqual(v.characters['pf']['theme'], 't')
        self.assertEqual(sorted(v.maps), ['m'])                   # the parent's interior m/i goes with its map
        self.assertEqual(v.maps['m']['theme'], 'k')
        self.assertEqual(sorted(self.view('t').maps), ['m', 'm/i'])
        self.assertEqual(self.issues(), [])

    def test_use_can_point_to_an_inherited_figure(self):
        self.child()
        self.char('z', {'use': 'pf'}, theme='k')
        self.assertEqual(self.view('k').sprite_owner('z')['theme'], 't')
        self.assertEqual(self.issues(), [])

    def test_problem_of_an_inherited_part_is_reported_once(self):
        self.base()
        self.theme(leader='niemand')
        self.theme('k', extends='t')
        msgs = [m for m in self.issues() if 'leader' in m]
        self.assertEqual(len(msgs), 1, msgs)
        self.assertIn('content/themes/t/theme.json', msgs[0])

    def test_child_breaks_the_fallback(self):
        self.base()
        self.theme('k', extends='t')
        self.char('pf', theme='k')                                  # overrides pf without a sprite
        self.assertIssue('content/themes/k/theme.json: fallback_character: Figur "pf" hat kein Sprite')

    def test_one_activity_table_for_all_languages_is_inherited_per_language(self):
        self.base()
        rewrite(self.tdir('t', 'theme.json'), lambda d: d.update(activity_words={
            'en': {a: a for a in check.ACTIVITIES}, 'de': {a: a.upper() for a in check.ACTIVITIES}}))
        self.theme('k', extends='t', activity_words={'code': 'Hacken'})
        aw = self.view('k').data['activity_words']
        self.assertEqual(sorted(aw), ['de', 'en'])
        self.assertEqual((aw['en']['code'], aw['de']['code'], aw['de']['read'], aw['en']['read']), ('Hacken', 'Hacken', 'READ', 'read'))
        self.assertFalse([m for m in self.issues('warn') if 'activity_words' in m], self.issues('warn'))

    def test_origin_of_merged_keys(self):
        self.base()
        rewrite(self.tdir('t', 'theme.json'), lambda d: (d.update(sounds={}), d['ui'].update(border_px=1)))
        self.theme('k', extends='t', ui={'colors': {'panel': '#000000'}}, sounds={})
        o = self.view('k').origin
        self.assertEqual((o['ui'], o['ui.colors.dim'], o['ui.border_px']), ('k', 't', 't'))
        self.assertNotIn('ui.colors.panel', o)                      # same as the part: not named again
        self.assertEqual(o['sounds'], 't')                          # an empty object adds nothing: not own

    def test_chain_of_three(self):
        self.base()
        self.theme('k', extends='t', cast=['b'], leader='b')
        self.char('b', theme='k')
        self.theme('g', extends='k')
        v = self.view('g')
        self.assertEqual(v.chain, ['g', 'k', 't'])
        self.assertEqual((v.data['cast'], v.origin['cast'], v.origin['map_template']), (['b'], 'k', 't'))
        self.assertEqual(self.issues(), [])


class Structure(Tmp):
    def test_no_base_theme(self):
        self.base()
        rewrite(self.tdir('t', 'theme.json'), lambda d: d.update(extends='t'))
        self.assertIssue('Kreis aus extends-Verweisen')
        self.assertIssue('kein Basis-Theme')

    def test_two_bases(self):
        self.base()
        self.theme('k', extends='t')
        self.theme('z')                                              # a second theme without extends
        self.assertIssue('content/themes/z/theme.json: extends: fehlt (nur das Basis-Theme "t" erbt von niemandem')
        self.assertIssue('→ "extends": "t" eintragen')
        # the forgotten extends is the one error: no "fehlt im Basis-Theme" or "cast fehlt" that would follow from it
        self.assertEqual(len(self.issues()), 1, self.issues())

    def test_broken_chain_gives_one_error(self):
        self.base()
        self.theme('k', extends='nirgends')
        self.assertEqual(len(self.issues()), 1, self.issues())
        self.assertIssue('die Kennung eines vorhandenen Themes eintragen ("t")')
        self.theme('k', extends='z')
        self.theme('z', extends='k')                                  # a loop
        errs = self.issues()
        self.assertEqual(len(errs), 2, errs)
        self.assertTrue(all('extends: Kreis aus extends-Verweisen' in m for m in errs), errs)

    def test_extends_unknown(self):
        self.base()
        self.theme('k', extends='nirgends')
        self.assertIssue('content/themes/k/theme.json: extends: Theme "nirgends" gibt es nicht')

    def test_credits_required(self):
        self.base()
        os.remove(self.tdir('t', 'CREDITS.md'))
        self.assertIssue('content/themes/t/CREDITS.md: Datei fehlt')
        self.assertIssue('CREDITS.md anlegen')

    def test_credits_names_every_asset(self):
        self.base()
        write(self.tdir('t', 'CREDITS.md'), '# nur `characters/`\n')
        msgs = self.issues('warn')
        self.assertTrue(any('nennt diese Dateien nicht' in m and 'dialog/bg.png' in m and 'maps/m/ground.png' in m for m in msgs), msgs)
        self.assertFalse(any('characters/pf/sheet.png' in m for m in msgs), msgs)

    def test_credits_folder_counts_only_as_an_entry_of_its_own(self):
        self.base()
        d = self.tdir('t', 'characters', 'pf')
        Img(4, 4, '#fff').save(os.path.join(d, 'closeup.png'))
        os.makedirs(self.tdir('t', 'characters', 'qq'))
        Img(4, 4, '#fff').save(self.tdir('t', 'characters', 'qq', 'sheet.png'))
        rest = '`dialog/` `maps/`\n'

        def missing(text):
            write(self.tdir('t', 'CREDITS.md'), rest + text)
            m = [x for x in self.issues('warn') if 'nennt diese Dateien nicht' in x]
            return m[0].split('nicht: ')[1].split(' →')[0].split(', ') if m else []
        # a folder that only starts another path, or a folder in a sentence, does not count
        self.assertEqual(missing('| `characters/qq/sheet.png` | selbst |\n'), ['characters/pf/closeup.png', 'characters/pf/sheet.png'])
        self.assertEqual(len(missing('Die Figuren in characters/ kommen später.\n')), 3)
        # a file name that is the end of another path does not count either; on its own it does
        self.assertEqual(missing('`characters/qq/sheet.png`, `characters/pf/closeup.png`\n'), ['characters/pf/sheet.png'])
        self.assertEqual(missing('sheet.png und closeup.png: selbst gezeichnet\n'), [])
        # a folder as an entry of its own: in backticks or as a whole table cell, also with content/themes/<id>/
        self.assertEqual(missing('`characters/`\n'), [])
        self.assertEqual(missing('| characters/pf | selbst |\n`content/themes/t/characters/qq/`\n'), [])
        self.assertEqual(missing('`characters/*/sheet.png` `characters/pf/closeup.png`\n'), [])
        self.assertEqual(missing('- characters/: selbst gezeichnet\n'), [])         # first word of a list item

    def test_legacy_layout(self):
        self.base()
        os.makedirs(os.path.join(self.content, 'characters', 'x'))
        self.assertIssue('content/characters: alte Ordnerstruktur')

    def test_defaults_names_a_theme(self):
        self.base()
        wj(os.path.join(self.content, 'defaults.json'), {'format': 1, 'theme': 'nirgends'})
        self.assertIssue('content/defaults.json: theme: Theme "nirgends" gibt es nicht')
        wj(os.path.join(self.content, 'defaults.json'), {'format': 1, 'theme': 't'})
        self.assertEqual(self.issues(), [])
        self.assertEqual(formats.Content(self.content).default_theme(), 't')

    def test_base_must_be_complete(self):
        self.base()
        rewrite(self.tdir('t', 'theme.json'), lambda d: (d.pop('dialog'), d['ui']['colors'].pop('warn')))
        self.assertIssue('dialog: fehlt im Basis-Theme')
        self.assertIssue('ui.colors: fehlen im Basis-Theme: warn')

    def test_theme_name_required(self):
        self.base()
        self.theme('k', extends='t', name=None)
        self.assertIssue('content/themes/k/theme.json: name: Pflichtfeld fehlt')

    def test_validate_path_filter(self):
        self.base()
        self.theme('k', extends='t', leader='niemand')
        import cmd_validate
        root = self.content
        import cli
        old = cli.content_dir
        cli.content_dir = lambda: root
        try:
            from io import StringIO
            from contextlib import redirect_stdout
            buf = StringIO()
            with redirect_stdout(buf):
                rc = cmd_validate.run(type('A', (), {'path': self.tdir('t')})())
            # the error of k is not shown for t, but counted: build would stop on it
            self.assertEqual(rc, 1, buf.getvalue())
            self.assertNotIn('leader', buf.getvalue())
            self.assertIn('dazu 1 Fehler außerhalb von', buf.getvalue())
            buf = StringIO()
            with redirect_stdout(buf):
                rc = cmd_validate.run(type('A', (), {'path': self.tdir('k')})())
            self.assertEqual(rc, 1)
            self.assertIn('leader', buf.getvalue())
            rewrite(self.tdir('k', 'theme.json'), lambda d: d.pop('leader'))
            buf = StringIO()
            with redirect_stdout(buf):
                rc = cmd_validate.run(type('A', (), {'path': self.tdir('t')})())
            self.assertEqual(rc, 0, buf.getvalue())
            self.assertIn('Inhalte in Ordnung', buf.getvalue())
            # a path that does not exist or is not inside content/: an error, not "in Ordnung"
            for p in (self.tdir('gibtsnicht'), self.tmp):
                buf = StringIO()
                with redirect_stdout(buf):
                    rc = cmd_validate.run(type('A', (), {'path': p})())
                self.assertEqual(rc, 1, buf.getvalue())
                self.assertIn('FEHLER', buf.getvalue())
                self.assertNotIn('in Ordnung', buf.getvalue())
        finally:
            cli.content_dir = old


class Lights(Tmp):
    def test_light_needs_radius(self):
        self.base()
        folder = self.map(places=[], lights=[{'at': [2, 2]}, {'radius': 2}, {'at': [1, 1], 'radius': 'gross', 'color': 'rot'}],
                          props=[{'id': 'p', 'image': 'p.png', 'at_px': [10, 10], 'light': {'color': '#ffcc00', 'dx': 'x'}}])
        Img(4, 4, '#fff').save(os.path.join(folder, 'p.png'))
        self.assertIssue('lights[0].radius: Pflichtfeld fehlt (Radius des Lichtscheins in Kacheln) → "radius": 3 eintragen')
        self.assertIssue('lights[1].at: Pflichtfeld fehlt')
        self.assertIssue('lights[2].radius: muss eine Zahl größer als 0 sein')
        self.assertIssue('lights[2].color: keine Farbe')
        self.assertIssue('props[0].light.radius: Pflichtfeld fehlt')
        self.assertIssue('props[0].light.dx: muss eine Zahl sein')
        rewrite(os.path.join(folder, 'map.json'), lambda d: (d.update(lights=[{'at': [2, 2], 'radius': 2}]),
                                                             d['props'][0]['light'].update(radius=1.5, dx=0)))
        self.assertEqual(self.issues(), [])


class PackageFiles(Tmp):
    def test_missing_package_file_has_a_hint(self):
        self.base()
        os.makedirs(self.tdir('w'))
        self.assertIssue('content/themes/w/theme.json: Datei fehlt → theme.json anlegen: {"format": 1')
        os.makedirs(self.tdir('t', 'characters', 'x'))
        self.assertIssue('characters/x/character.json: Datei fehlt → character.json anlegen')
        write(self.tdir('t', 'characters', 'x', 'character.json'), '{"format": 1,}')
        self.assertIssue('JSON nicht lesbar')
        self.assertIssue('→ Syntax prüfen')


class Languages(Tmp):
    def test_names_per_language(self):
        self.base()
        self.char('b', name={'en': 'Bea', 'de': 'Bea'}, role={'en': 'Scout', 'de': 'Späherin'})
        self.assertEqual(self.issues(), [])
        self.char('b', name={'de': 'Bea'})
        self.assertIssue('characters/b/character.json: name: Englisch fehlt (Englisch ist der Ersatz für jede Sprache) → "en": "…" ergänzen')
        self.char('b', name={'en': 'Bea', 'fr': 'Béa'})
        self.assertIssue('name.fr: unbekannte Sprache "fr"', 'warn')
        self.assertIssue('name: Sprache "de" fehlt, dort erscheint Englisch', 'warn')
        self.char('b', name={'en': 'Bea'}, role=['x'])
        self.assertIssue('role: erwartet einen Rollennamen')

    def test_lines(self):
        self.base()
        self.char('b', lines={'en': {'greeting': 'Hi.', 'ack': ['On it.', 'Sure.']}, 'de': {'greeting': 'Hallo.', 'ack': ['Bin dran.']}})
        self.assertEqual(self.issues(), [])
        self.char('b', lines={'de': {'ack': ['Bin dran.']}})
        self.assertIssue('lines: Englisch fehlt')
        self.char('b', lines={'en': {'ack': 'On it.'}})
        self.assertIssue('lines.en.ack: erwartet eine Liste kurzer Sätze')
        self.assertIssue('lines: Sprache "de" fehlt, dort erscheinen die englischen Sätze', 'warn')
        self.char('b', greeting='Hallo')
        self.assertIssue('greeting: veraltet', 'warn')

    def test_theme_texts(self):
        self.base()
        self.theme(name={'en': 'Test', 'de': 'Test'}, extra_name={'en': 'Mercenary', 'de': 'Söldner {n}'},
                   activity_words={'en': {'code': 'Code'}, 'de': {'code': 'Code'}})
        self.assertIssue('extra_name: ohne "{n}" heißen alle überzähligen Agenten gleich', 'warn')
        self.assertIssue('activity_words.en: Wörter fehlen für: read', 'warn')
        # one table for every language: no language warnings, the missing words per language
        self.theme(activity_words={a: a.title() for a in check.ACTIVITIES})
        self.assertFalse([m for m in self.issues('warn') if 'activity_words' in m])
        self.theme(activity_words={'code': 'Code'})
        msgs = [m for m in self.issues('warn') if 'activity_words' in m]
        self.assertFalse([m for m in msgs if 'Sprache' in m], msgs)
        self.assertIssue('activity_words.de: Wörter fehlen für: read', 'warn')
        self.theme(activity_words={'en': {a: a for a in check.ACTIVITIES}, 'de': {'code': 'Code'}})
        self.assertIssue('activity_words.de: Wörter fehlen für: read, plan', 'warn')
        self.theme(activity_words={'en': {a: a for a in check.ACTIVITIES}, 'de': {'kochen': 'Kochen'}})
        self.assertIssue('activity_words.de.kochen: unbekannte Tätigkeit "kochen"', 'warn')
        self.theme(lines={'en': {'ack': []}})
        self.assertIssue('content/themes/t/theme.json: lines.en.ack')

    def test_text_of(self):
        self.assertEqual(formats.text_of({'en': 'A', 'de': 'B'}, 'de'), 'B')
        self.assertEqual(formats.text_of({'en': 'A'}, 'de'), 'A')
        self.assertEqual(formats.text_of('Plain', 'de'), 'Plain')
        self.assertEqual(formats.text_of({'de': 'B'}, 'en'), 'B')
        self.assertEqual(formats.text_of(None), '')

    def test_persona_rule(self):
        self.base()
        d = self.char('b', persona='persona.md')
        write(os.path.join(d, 'persona.md'), '# B\n## Regeln\n- Die Rolle färbt nur den Ton.\n')
        self.assertIssue('persona: die feste Regel zur Bestätigung fehlt', 'warn')


class DialogParts(Tmp):
    def test_map_dialog_bg_and_areas(self):
        self.base()
        folder = self.map(places=[], dialog_bg='bg.png', areas=[{'id': 'feuer', 'name': {'en': 'Fire', 'de': 'Feuer'},
                                                               'rect': [1, 1, 3, 2], 'dialog_bg': 'feuer.png'}])
        self.assertIssue('dialog_bg: Bild "bg.png" fehlt → Datei anlegen')
        self.assertIssue('areas[0].dialog_bg: Bild "feuer.png" fehlt')
        Img(32, 18, '#123456').save(os.path.join(folder, 'bg.png'))
        Img(32, 18, '#654321').save(os.path.join(folder, 'feuer.png'))
        self.assertEqual(self.issues(), [])

    def test_area_rules(self):
        self.base()
        folder = self.map(places=[], areas=[{'id': 'a', 'rect': [6, 4, 4, 4], 'dialog_bg': 'x.png'},
                                            {'id': 'a', 'rect': [0, 0, 0, 1]},
                                            {'rect': 'falsch', 'dialog_bg': 'x.png'}])
        Img(4, 4, '#fff').save(os.path.join(folder, 'x.png'))
        self.assertIssue('areas[0].rect: Rechteck [6, 4, 4, 4] ragt über die Karte (8x6 Kacheln)')
        self.assertIssue('areas[1].id: Kennung "a" kommt zweimal vor')
        self.assertIssue('areas[1].rect: erwartet [x, y, breite, höhe]')
        self.assertIssue('areas[1].dialog_bg: Pflichtfeld fehlt')
        self.assertIssue('areas[2].id: Kennung fehlt')

    def test_closeup_still(self):
        self.base()
        self.char('b', closeup='closeup.png')
        self.assertIssue('closeup: Bild "closeup.png" fehlt → Datei anlegen')
        self.char('b', closeup='closeup.png', files={'closeup.png': Img(20, 30, '#abcdef')})
        self.assertEqual(self.issues(), [])
        cu = formats.load_closeup('closeup.png', self.tdir('t', 'characters', 'b'), 'x')
        self.assertEqual((cu.cell, list(cu.anims), cu.form), ([20, 30], ['dialog.idle'], 'still'))

    def test_closeup_sheet(self):
        self.base()
        spec = {'sheet': 'c.png', 'cell': [8, 8], 'anims': {'dialog.idle': {'row': 0, 'frames': 2, 'fps': 2},
                                                            'dialog.talk': {'cells': [[0, 1], [1, 1]], 'fps': 6},
                                                            'dialog.think': {'row': 2, 'frames': 1}}}
        self.char('b', closeup=spec, files={'c.png': grid_sheet(2, 3, 8, 8)})
        self.assertEqual(self.issues(), [])
        cu = formats.load_closeup(spec, self.tdir('t', 'characters', 'b'), 'x')
        self.assertEqual({s: a['n'] for s, a in cu.anims.items()}, {'dialog.idle': 2, 'dialog.talk': 2, 'dialog.think': 1})
        self.assertEqual(cu.frame('dialog.talk', 1).p[0], helpers.cell_colour(1, 1))
        spec['anims']['dialog.think'] = {'row': 5, 'frames': 1}
        self.char('b', closeup=spec, files={'c.png': grid_sheet(2, 3, 8, 8)})
        self.assertIssue('closeup.anims.dialog.think: Zelle [0, 5] liegt außerhalb des Bildes')   # no direction

    def test_closeup_images(self):
        self.base()
        files = {'c/neutral.png': Img(10, 12, '#111'), 'c/t0.png': Img(10, 12, '#222'), 'c/t1.png': Img(10, 12, '#333')}
        spec = {'images': {'dialog.idle': 'c/neutral.png', 'dialog.talk': ['c/t0.png', 'c/t1.png'], 'dialog.happy': 'c/neutral.png'}}
        self.char('b', closeup=spec, files=files)
        self.assertEqual(self.issues(), [])
        self.assertFalse([m for m in self.issues('warn') if 'closeup' in m])
        files['c/t1.png'] = Img(11, 12, '#333')
        self.char('b', closeup=spec, files=files)
        self.assertIssue('alle Bilder einer Nahansicht gleich groß machen')

    def test_closeup_needs_idle_and_known_slots(self):
        self.base()
        self.char('b', closeup={'images': {'dialog.talk': 'x.png', 'dialog.neutral': 'x.png', 'dialog.tanzen': 'x.png'}},
                  files={'x.png': Img(4, 4, '#fff')})
        self.assertIssue('closeup.images: Slot "dialog.idle" fehlt')
        self.assertIssue('closeup.images.dialog.neutral: unbekannter Slot der Nahansicht, die Engine fragt nie danach → für das Ruhebild "dialog.idle" nehmen', 'warn')
        self.assertIssue('closeup.images.dialog.tanzen: unbekannter Slot', 'warn')

    def test_closeup_chain(self):
        self.assertEqual(formats.closeup_chain('dialog.talk'), ('dialog.talk', 'dialog.idle'))
        self.assertEqual(formats.closeup_chain('dialog.idle'), ('dialog.idle',))
        self.assertTrue(formats.is_known_closeup_slot('dialog.scared'))
        self.assertFalse(formats.is_known_closeup_slot('dialog.neutral'))

    def test_frames_and_title(self):
        self.base()
        self.theme(dialog={'bg': 'dialog/bg.png', 'box': {'image': 'dialog/box.png', 'border': [4, 4, 4, 4]},
                           'bubble': {'image': 'dialog/bubble.png', 'border': [3, 3]}}, title='ui/title.png')
        self.assertIssue('dialog.box.image: Bild "dialog/box.png" fehlt → Datei anlegen')
        self.assertEqual(len([m for m in self.issues() if 'dialog/box.png' in m]), 1, self.issues())   # once
        self.assertIssue('title: Datei "ui/title.png" fehlt')
        self.assertIssue('dialog.bubble.border: erwartet [links, oben, rechts, unten]')
        Img(8, 8, '#fff').save(self.tdir('t', 'dialog', 'box.png'))
        Img(12, 12, '#fff').save(self.tdir('t', 'dialog', 'bubble.png'))
        os.makedirs(self.tdir('t', 'ui'))
        Img(32, 18, '#fff').save(self.tdir('t', 'ui', 'title.png'))
        self.assertIssue('dialog.box.border: Ränder [4, 4, 4, 4] lassen in 8x8 keine Mitte übrig')
        rewrite(self.tdir('t', 'theme.json'), lambda d: (d['dialog']['box'].update(border=[3, 3, 3, 3]),
                                                       d['dialog']['bubble'].update(border=[4, 4, 4, 4])))
        self.assertEqual(self.issues(), [])

    def test_dialog_factors(self):
        self.assertEqual(formats.dialog_factors(320, 180), list(range(1, 13)))       # 12 x 320 = 3840
        self.assertEqual(formats.dialog_factors(512, 672), [1, 2, 3])
        self.assertEqual(formats.dialog_factors(32, 48), list(range(1, 17)))          # capped at 16
        self.assertEqual(formats.dialog_factors(4000, 3000), [1, 2, 3])               # at least the world steps
        self.assertEqual(formats.dialog_factors(4000, 3000, (4,)), [1, 2, 3, 4])

    def test_closeup_factors(self):
        """A close-up up to the factor at which it covers 2160 (cut at the bottom), never wider than 3840 (T3)."""
        self.assertEqual(formats.closeup_factors(512, 672), [1, 2, 3, 4])            # 4 x 672 = 2688 >= 2160
        self.assertEqual(formats.closeup_factors(96, 128), list(range(1, 17)))        # 17 capped at 16
        self.assertEqual(formats.closeup_factors(32, 48), list(range(1, 17)))
        self.assertEqual(formats.closeup_factors(540, 1080), [1, 2, 3])               # 2 covers, at least the steps
        self.assertEqual(formats.closeup_factors(2000, 200), [1, 2, 3])               # wider than the screen at 2
        self.assertEqual(formats.closeup_factors(960, 216, (2,)), [1, 2, 3, 4])       # 10 covers, 4 x 960 = 3840 fits
        self.assertEqual(formats.DIALOG_SLOTS, ('dialog.idle', 'dialog.talk', 'dialog.think'))


def wav(path, seconds, channels=1, rate=44100):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, 'wb') as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        n = int(seconds * rate)
        w.writeframes(b''.join(struct.pack('<h', int(3000 * math.sin(i / 10))) * channels for i in range(n)))


class Files(Tmp):
    def test_sound_length_and_format(self):
        self.base()
        wav(self.tdir('t', 'sounds', 'kurz.wav'), 0.2)
        wav(self.tdir('t', 'sounds', 'lang.wav'), 3, channels=2, rate=22050)
        self.theme(sounds={'door': 'sounds/kurz.wav', 'notify.done': 'sounds/lang.wav'})
        self.assertEqual(self.issues(), [])
        self.assertIssue('sounds.notify.done: Ton "sounds/lang.wav" ist 3.0 s lang (Spec: unter 2 s)', 'warn')
        self.assertIssue('hat 2 Kanäle, 22050 Hz (Spec: mono, 44,1 kHz)', 'warn')
        self.assertFalse([m for m in self.issues('warn') if 'kurz.wav' in m])

    def test_mp3_frames(self):
        # MPEG-1 layer III, 128 kbit/s, 44.1 kHz, mono: 417-byte frames of 1152 samples
        hdr = bytes([0xff, 0xfb, 0x90, 0xc4])
        data = (hdr + bytes(413)) * 100
        path = os.path.join(self.tmp, 'x.mp3')
        with open(path, 'wb') as f:
            f.write(b'ID3\x03\x00\x00\x00\x00\x00\x00' + data)
        secs, ch, rate = helpers.check.sound_info(path)
        self.assertAlmostEqual(secs, 100 * 1152 / 44100, places=3)
        self.assertEqual((ch, rate), (1, 44100))

    def test_font_family_must_exist(self):
        self.base()
        self.theme(ui={'font': 'Gibt Es Nicht', 'colors': dict(helpers.BASE_COLORS)})
        self.assertIssue('ui.font: Schrift "Gibt Es Nicht" liegt in keinem fonts/', 'warn')
        real = os.path.join(helpers.ROOT, 'content', 'themes', 'lager', 'fonts', 'Silkscreen-Regular.ttf')
        self.assertEqual(helpers.check.font_families(real), {'Silkscreen'})


class BuildPerTheme(Tmp):
    def setUp(self):
        super().setUp()
        os.environ['SOURCE_DATE_EPOCH'] = '1700000000'
        self.addCleanup(os.environ.pop, 'SOURCE_DATE_EPOCH', None)

    def project(self):
        self.base()
        self.theme('k', extends='t', cast=['b'], leader='b', player_character='b')
        self.char('b', theme='k', name={'en': 'Bea', 'de': 'Bea'}, closeup='c.png', files={'c.png': Img(10, 14, '#abcdef')},
                  lines={'en': {'ack': ['On it.']}})
        os.makedirs(self.tdir('k', 'fonts'))
        os.makedirs(self.tdir('t', 'fonts'))
        for t, data in (('t', b'same'), ('k', b'same')):
            with open(self.tdir(t, 'fonts', 'F.ttf'), 'wb') as f:
                f.write(data)
        with open(self.tdir('k', 'fonts', 'G.ttf'), 'wb') as f:
            f.write(b'other')
        folder = self.map('w', theme='k', places=[], dialog_bg='bg.png',
                          areas=[{'id': 'feuer', 'rect': [1, 1, 2, 2], 'dialog_bg': 'feuer.png'}])
        Img(32, 18, '#123456').save(os.path.join(folder, 'bg.png'))
        Img(32, 18, '#654321').save(os.path.join(folder, 'feuer.png'))
        rewrite(self.tdir('k', 'theme.json'), lambda d: d.update(map_template='w'))

    def test_manifest_per_theme(self):
        self.project()
        r = manifest.build(self.content, self.out)
        m = r['manifest']
        self.assertEqual((m['base_theme'], m['default_theme']), ('t', 't'))
        k, t = m['themes']['k'], m['themes']['t']
        self.assertEqual((k['chain'], k['extends'], t['extends']), (['k', 't'], 't', None))
        self.assertEqual(sorted(k['characters']), ['a', 'b', 'pf'])
        self.assertEqual(sorted(k['maps']), ['m', 'w'])
        self.assertEqual(k['maps']['m'], t['maps']['m'])                   # inherited: the same entry, baked once
        self.assertEqual((k['maps']['m']['from'], k['maps']['w']['from']), ('t', 'k'))
        self.assertEqual(k['from']['cast'], 'k')
        self.assertEqual(k['from']['dialog.bg'], 't')
        self.assertEqual(k['dialog']['bg'], t['dialog']['bg'])
        self.assertTrue(k['dialog']['bg']['files']['1'].startswith('themes/t/dialog/bg@1x.'))
        self.assertEqual(sum(1 for x in r['baked'] if x.startswith('maps/')), 2)
        # fonts: one flat folder, identical files once, both themes list what they can use
        self.assertEqual(len(m['fonts']), 2)
        self.assertEqual(t['fonts'], ['fonts/F.%s.ttf' % bake.digest(b'same')])
        self.assertEqual(sorted(k['fonts']), sorted(m['fonts']))
        self.assertTrue(all(f.count('/') == 1 for f in m['fonts']))

    def test_dialog_parts_in_the_manifest(self):
        self.project()
        m = manifest.build(self.content, self.out)['manifest']
        k = m['themes']['k']
        w = k['maps']['w']
        self.assertEqual(w['dialog_bg']['size'], [32, 18])
        self.assertEqual(sorted(w['dialog_bg']['files'], key=int), [str(n) for n in formats.dialog_factors(32, 18)])
        for n, rel in w['dialog_bg']['files'].items():
            im = Img.load(os.path.join(self.out, rel))
            self.assertEqual((im.w, im.h), (32 * int(n), 18 * int(n)))
        self.assertEqual(w['areas'][0]['id'], 'feuer')
        self.assertEqual(w['areas'][0]['rect'], [1, 1, 2, 2])
        self.assertIsNone(k['maps']['m']['dialog_bg'])
        b = k['characters']['b']
        self.assertEqual((b['closeup']['source'], b['closeup']['from'], b['closeup']['size']), ('closeup', 'k', [10, 14]))
        idle = b['closeup']['anims']['dialog.idle']
        self.assertEqual(idle['frames'], 1)
        self.assertEqual(Img.load(os.path.join(self.out, idle['files']['3'])).w, 30)
        a = k['characters']['a']                                             # no closeup: the sprite, enlarged
        self.assertEqual((a['closeup']['source'], a['closeup']['from'], a['closeup']['size']), ('sprite', 't', [8, 8]))
        self.assertEqual(len(a['closeup']['anims']['dialog.idle']['files']), 16)
        self.assertEqual(b['lines'], {'en': {'ack': ['On it.']}})
        self.assertEqual(b['name'], {'en': 'Bea', 'de': 'Bea'})

    def test_frames_title_sounds_inherited(self):
        self.project()
        wav(self.tdir('t', 'sounds', 'door.wav'), 0.1)
        Img(9, 9, '#fff').save(self.tdir('t', 'dialog', 'box.png'))
        rewrite(self.tdir('t', 'theme.json'), lambda d: (d.update(sounds={'door': 'sounds/door.wav'}),
                                                       d['dialog'].update(box={'image': 'dialog/box.png', 'border': [2, 2, 2, 2]})))
        m = manifest.build(self.content, self.out)['manifest']
        k = m['themes']['k']
        self.assertEqual(k['sounds'], {'door': 'themes/t/sounds/door.wav'})
        self.assertEqual(k['dialog']['box']['border'], [2, 2, 2, 2])
        self.assertEqual(k['dialog']['box']['size'], [9, 9])
        self.assertIsNone(k['dialog']['bubble'])
        self.assertIsNone(k['title'])
        self.assertEqual(k['from']['dialog.box'], 't')

    def test_second_build_keeps_every_file_the_manifest_names(self):
        self.project()
        rewrite(self.tdir('k', 'maps', 'w', 'map.json'), lambda d: d.update(lights=[{'at': [2, 2], 'radius': 2}]))

        def tree(root):
            out = {}
            for base, _, files in os.walk(root):
                for fn in files:
                    p = os.path.join(base, fn)
                    out[os.path.relpath(p, root)] = open(p, 'rb').read()
            return out

        def named(m):
            got = set()

            def walk(v):
                if isinstance(v, dict):
                    for x in v.values():
                        walk(x)
                elif isinstance(v, list):
                    for x in v:
                        walk(x)
                elif isinstance(v, str) and v.endswith(('.png', '.md', '.ttf', '.wav', '.mp3')) and '/' in v:
                    got.add(v)
            walk(m)
            return got
        r1 = manifest.build(self.content, self.out)
        glows = r1['manifest']['themes']['k']['maps']['w']['glows']
        self.assertEqual(sorted(glows), ['2'])
        first = tree(self.out)
        r2 = manifest.build(self.content, self.out)
        self.assertEqual(r2['baked'], [])
        self.assertEqual(tree(self.out), first)                      # byte for byte, nothing removed
        for rel in named(r2['manifest']):
            self.assertTrue(os.path.isfile(os.path.join(self.out, rel)), rel)

    def test_deterministic_and_incremental(self):
        self.project()
        r1 = manifest.build(self.content, self.out)
        r2 = manifest.build(self.content, self.out)
        self.assertEqual(r2['baked'], [])
        self.assertEqual(sorted(r2['reused']), sorted(r1['baked']))
        other = os.path.join(self.tmp, 'b2')
        manifest.build(self.content, other)
        a = {p: open(os.path.join(self.out, p), 'rb').read() for p in os.listdir(self.out) if os.path.isfile(os.path.join(self.out, p))}
        b = {p: open(os.path.join(other, p), 'rb').read() for p in os.listdir(other) if os.path.isfile(os.path.join(other, p))}
        self.assertEqual(a['manifest.json'], b['manifest.json'])


class RealContent(unittest.TestCase):
    def test_every_theme_is_clean(self):
        c, iss = helpers.check.validate(os.path.join(helpers.ROOT, 'content'))
        self.assertEqual([str(i) for i in iss if i.level == 'error'], [])
        self.assertEqual(c.base_theme(), 'platzhalter')
        self.assertEqual(c.default_theme(), 'lager')
        v = c.view('lager')
        self.assertEqual(v.chain, ['lager', 'platzhalter'])
        for cid in v.data['cast']:
            d = v.characters[cid]['data']
            self.assertEqual(sorted(d['lines']), ['de', 'en'], cid)
            self.assertTrue(len(d['lines']['en']['ack']) >= 3, cid)
        self.assertEqual(v.data['extra_name'], {'en': 'Mercenary {n}', 'de': 'Söldner {n}'})

    def test_preview_with_theme(self):
        import tempfile
        d = tempfile.mkdtemp()
        r = subprocess.run([sys.executable, CLANKSHIRE, 'preview', 'character', 'bruno', '--theme', 'lager', '-o', os.path.join(d, 'b.png')],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = subprocess.run([sys.executable, CLANKSHIRE, 'preview', 'map', 'lager', '--theme', 'platzhalter', '-o', os.path.join(d, 'x.png')],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn('content/themes/platzhalter/maps/', r.stdout)


if __name__ == '__main__':
    unittest.main()
