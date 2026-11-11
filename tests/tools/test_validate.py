import json
import os
import unittest

import helpers
from helpers import Tmp, grid_sheet, wj
from px import Img


def rewrite(path, fn):
    with open(path, encoding='utf-8') as f:
        d = json.load(f)
    fn(d)
    wj(path, d)


class Valid(Tmp):
    def test_base_project_is_clean(self):
        self.base()
        self.assertEqual(self.issues(), [])

    def test_real_content_is_clean(self):
        _, iss = helpers.check.validate(os.path.join(helpers.ROOT, 'content'))
        self.assertEqual([str(i) for i in iss if i.level == 'error'], [])


class Common(Tmp):
    def test_json_unreadable(self):
        self.base()
        with open(os.path.join(self.content, 'themes', 't', 'characters', 'a', 'character.json'), 'w') as f:
            f.write('{kaputt')
        self.assertIssue('JSON nicht lesbar')

    def test_format(self):
        self.base()
        rewrite(os.path.join(self.content, 'themes', 't', 'characters', 'a', 'character.json'), lambda d: d.update(format=2))
        self.assertIssue('character.json: format')

    def test_id_equals_folder(self):
        self.base()
        rewrite(os.path.join(self.content, 'themes', 't', 'characters', 'a', 'character.json'), lambda d: d.update(id='b'))
        self.assertIssue('weicht vom Ordnernamen')

    def test_id_pattern(self):
        self.base()
        rewrite(os.path.join(self.content, 'themes', 't', 'characters', 'a', 'character.json'), lambda d: d.update(id='a'))
        os.rename(os.path.join(self.content, 'themes', 't', 'characters', 'a'), os.path.join(self.content, 'themes', 't', 'characters', 'Böse Id'))
        rewrite(os.path.join(self.content, 'themes', 't', 'characters', 'Böse Id', 'character.json'), lambda d: d.update(id='Böse Id'))
        self.assertIssue('ungültig')

    def test_required_fields(self):
        self.base()
        rewrite(os.path.join(self.content, 'themes', 't', 'characters', 'a', 'character.json'), lambda d: d.pop('name'))
        self.assertIssue('name: Pflichtfeld fehlt')


class Characters(Tmp):
    def sprite_char(self, sprite, sheet=None):
        self.base()
        self.char('x', sprite, sheet if sheet is not None else grid_sheet(2, 2, 8, 8))

    def test_sheet_missing(self):
        self.base()
        self.char('x', {'sheet': 'fehlt.png', 'cell': [8, 8], 'anims': {'idle': {'row': 0}}})
        self.assertIssue('Datei "fehlt.png" fehlt')

    def test_cell_outside_image(self):
        self.sprite_char({'sheet': 'sheet.png', 'cell': [8, 8], 'anims': {'idle': {'cells': {'down': [[5, 0]]}}}})
        self.assertIssue('liegt außerhalb des Bildes')

    def test_short_form_rows_outside(self):
        self.sprite_char({'sheet': 'sheet.png', 'cell': [8, 8], 'anims': {'idle': {'row': 1, 'frames': 1}, 'walk': {'row': 1, 'frames': 4}}})
        self.assertIssue('außerhalb des Bildes')

    def test_cell_too_big(self):
        self.sprite_char({'sheet': 'sheet.png', 'cell': [300, 8], 'anims': {'idle': {'row': 0}}}, grid_sheet(1, 1, 300, 8))
        self.assertIssue('größer als 256')

    def test_anchor_outside_cell(self):
        self.sprite_char({'sheet': 'sheet.png', 'cell': [8, 8], 'anchor': [9, 3], 'anims': {'idle': {'row': 0}}})
        self.assertIssue('Ankerpunkt')

    def test_idle_required(self):
        self.sprite_char({'sheet': 'sheet.png', 'cell': [8, 8], 'anims': {'walk': {'row': 0}}})
        self.assertIssue('"idle" fehlt')

    def test_persona_missing(self):
        self.base()
        self.char('x', persona='persona.md')
        self.assertIssue('persona: Datei "persona.md" fehlt')

    def test_portrait_missing(self):
        self.base()
        self.char('x', portrait='portrait.png')
        self.assertIssue('portrait: Bild "portrait.png" fehlt')

    def test_bad_tag_color(self):
        self.base()
        self.char('x', tag_color='rot')
        self.assertIssue('tag_color')

    def test_missing_slots_only_warn(self):
        self.base()
        self.assertEqual(self.issues(), [])
        warns = self.issues('warn')
        self.assertTrue(any('fehlende Slots' in w and 'walk (ersetzt durch idle)' in w for w in warns), warns)

    def test_unknown_slot_warns(self):
        self.sprite_char({'sheet': 'sheet.png', 'cell': [8, 8], 'anims': {'idle': {'row': 0, 'dirs': ['down']}, 'tanzen': {'row': 1, 'dirs': ['down']}}})
        self.assertEqual(self.issues(), [])
        self.assertTrue(any('unbekannter Slot' in w for w in self.issues('warn')))

    def test_bad_fps_and_durations(self):
        self.sprite_char({'sheet': 'sheet.png', 'cell': [8, 8], 'anims': {'idle': {'row': 0, 'fps': 0}}})
        self.assertIssue('fps')
        self.sprite_char({'sheet': 'sheet.png', 'cell': [8, 8], 'anims': {'idle': {'row': 0, 'frames': 2, 'durations': [100]}}})
        self.assertIssue('durations')

    def test_unknown_direction(self):
        self.sprite_char({'sheet': 'sheet.png', 'cell': [8, 8], 'anims': {'idle': {'cells': {'oben': [[0, 0]]}}}})
        self.assertIssue('unbekannte Richtung')


class Maps(Tmp):
    def tweak(self, fn, mid='m'):
        self.base()
        rewrite(os.path.join(self.content, 'themes', 't', 'maps', mid, 'map.json'), fn)

    def test_ground_size(self):
        self.base()
        Img(10, 10).save(os.path.join(self.content, 'themes', 't', 'maps', 'm', 'ground.png'))
        self.assertIssue('Bild ist 10x10, erwartet 64x48')

    def test_front_size(self):
        self.base()
        self.map(front=True, places=[])
        Img(10, 10).save(os.path.join(self.content, 'themes', 't', 'maps', 'm', 'front.png'))
        self.assertIssue('layers.front')

    def test_ground_file_missing(self):
        self.base()
        os.remove(os.path.join(self.content, 'themes', 't', 'maps', 'm', 'ground.png'))
        self.assertIssue('Bild "ground.png" fehlt')

    def test_collision_row_count(self):
        self.tweak(lambda d: d.update(collision=['.' * 8] * 5))
        self.assertIssue('5 Zeilen, erwartet 6')

    def test_collision_row_length(self):
        self.tweak(lambda d: d['collision'].__setitem__(2, '...'))
        self.assertIssue('Zeile 2 hat 3 Zeichen')

    def test_collision_png(self):
        self.base()
        im = Img(8, 6)
        im.set(5, 5, (0, 0, 0, 255))
        im.save(os.path.join(self.content, 'themes', 't', 'maps', 'm', 'coll.png'))
        rewrite(os.path.join(self.content, 'themes', 't', 'maps', 'm', 'map.json'), lambda d: d.update(collision='coll.png'))
        self.assertEqual(self.issues(), [])
        rewrite(os.path.join(self.content, 'themes', 't', 'maps', 'm', 'map.json'), lambda d: d['spawns'].update(default=[5, 5, 'down']))
        self.assertIssue('nicht begehbar')

    def test_spawn_blocked(self):
        self.tweak(lambda d: d['collision'].__setitem__(1, '.#......'))
        self.assertIssue('spawns.default: Kachel [1, 1] ist nicht begehbar')

    def test_spawn_outside(self):
        self.tweak(lambda d: d['spawns'].update(tor=[99, 1, 'down']))
        self.assertIssue('spawns.tor')

    def test_spawn_default_required(self):
        self.tweak(lambda d: d['spawns'].pop('default'))
        self.assertIssue('spawns.default: Pflichtfeld')

    def test_spot_blocked(self):
        self.tweak(lambda d: d['collision'].__setitem__(3, '...#....'))
        self.assertIssue('spots[0].at: Kachel [3, 3] ist nicht begehbar')

    def test_spot_face_required(self):
        self.tweak(lambda d: d['places'][0]['spots'][0].pop('face'))
        self.assertIssue('face')

    def test_home_and_stroll_blocked(self):
        def f(d):
            d['collision'][2] = '##......'
            d['homes'] = {'a': [0, 2]}
            d['points'] = {'stroll': [[1, 2]]}
        self.tweak(f)
        self.assertIssue('homes.a')
        self.assertIssue('points.stroll[0]')

    def test_spot_unreachable(self):
        # a wall column at x=4 splits the map; the spot lies behind it
        def f(d):
            d['collision'] = ['....#...'] * 6
            d['places'][0]['spots'][0]['at'] = [6, 3]
        self.tweak(f)
        self.assertIssue('von spawns.default aus nicht erreichbar')

    def test_spot_reachable_around_wall(self):
        def f(d):
            d['collision'] = ['....#...'] * 5 + ['........']
            d['places'][0]['spots'][0]['at'] = [6, 3]
        self.tweak(f)
        self.assertEqual(self.issues(), [])

    def test_portal_target_map_missing(self):
        self.tweak(lambda d: d['portals'].append({'at': [2, 2], 'kind': 'door', 'to': 'nirgends', 'spawn': 'x'}))
        self.assertIssue('Karte "nirgends" existiert nicht')

    def test_portal_spawn_missing(self):
        self.base()
        self.map('i', parent='m', portals=[{'at': [1, 1], 'kind': 'door', 'to': 'm', 'spawn': 'default'}])
        rewrite(os.path.join(self.content, 'themes', 't', 'maps', 'm', 'map.json'),
                lambda d: d['portals'].append({'at': [2, 2], 'kind': 'door', 'to': 'm/i', 'spawn': 'tuer'}))
        self.assertIssue('hat keinen Spawn "tuer"')

    def test_portal_kind(self):
        self.tweak(lambda d: d['portals'].append({'at': [2, 2], 'kind': 'loch'}))
        self.assertIssue('portals[0]')

    def test_portal_tile_blocked(self):
        self.tweak(lambda d: (d['collision'].__setitem__(2, '..#.....'), d['portals'].append({'at': [2, 2], 'kind': 'gate'})))
        self.assertIssue('portals[0].at')

    def test_interior_needs_way_back(self):
        self.base()
        self.map('i', parent='m')
        self.assertIssue('Innenraum hat kein Portal zurück zur Karte "m"')
        self.map('i', parent='m', portals=[{'at': [1, 1], 'kind': 'door', 'to': 'm', 'spawn': 'default'}])
        self.assertEqual(self.issues(), [])

    def test_resident_must_exist(self):
        self.tweak(lambda d: d.update(residents=['geist']))
        self.assertIssue('Bewohner "geist"')

    def test_prop_image_missing_and_frames(self):
        self.tweak(lambda d: d['props'].append({'id': 'q', 'image': 'props/q.png', 'at_px': [8, 8]}))
        self.assertIssue('Bild "props/q.png" fehlt')
        folder = os.path.join(self.content, 'themes', 't', 'maps', 'm', 'props')
        os.makedirs(folder, exist_ok=True)
        Img(10, 8, '#fff').save(os.path.join(folder, 'q.png'))
        rewrite(os.path.join(self.content, 'themes', 't', 'maps', 'm', 'map.json'), lambda d: d['props'][0].update(frames=4))
        self.assertIssue('gleich breite Frames')

    def test_required_map_fields(self):
        self.tweak(lambda d: (d.pop('tile'), d.pop('size')))
        self.assertIssue('tile: Pflichtfeld')
        self.assertIssue('size: Pflichtfeld')

    def test_map_without_front_is_valid(self):
        self.base()
        self.assertEqual(self.issues(), [])


class Themes(Tmp):
    def th(self, **over):
        self.base()
        self.theme(**over)

    def test_cast(self):
        self.th(cast=['a', 'niemand'])
        self.assertIssue('cast: Figur "niemand" existiert nicht')

    def test_leader(self):
        self.th(leader='niemand')
        self.assertIssue('leader: Figur "niemand"')

    def test_fallback(self):
        self.th(fallback_character='niemand')
        self.assertIssue('fallback_character: Figur "niemand"')

    def test_fallback_needs_sprite(self):
        self.th(fallback_character='a')
        self.assertIssue('hat kein Sprite')

    def test_player(self):
        self.th(player_character='niemand')
        self.assertIssue('player_character')

    def test_map_template(self):
        self.th(map_template='nirgends')
        self.assertIssue('map_template: Karte "nirgends"')

    def test_every_activity_has_a_place_kind(self):
        ap = {k: 'table' for k in helpers.check.ACTIVITIES}
        ap.pop('research')
        self.th(activity_places=ap)
        self.assertIssue('activity_places.research')

    def test_sound_file(self):
        self.th(sounds={'notify.done': 'sounds/x.wav'})
        self.assertIssue('sounds.notify.done')


if __name__ == '__main__':
    unittest.main()
