# Spec 01: Inhalte (Figuren, Karten, Themen) und Build

## §0 Theme-Pakete (Entscheidung des Nutzers bei G2, 2026-11-10; Umsetzung T1)
Ein **Theme** ist ein selbsttragender Ordner `content/themes/<id>/` mit **allem Sichtbaren und Hörbaren und der
Besetzung**: Karten samt Innenräumen, Dialog-Hintergründe je Karte und Bereich, Figuren (Sprites, Nahansicht,
Animationen für die Dialogansicht, Porträts), Namen, Rollen, Persona-Texte, Begrüßungen und Bestätigungs-Sätze
(`lines.ack`, je Sprache), Requisiten, Farben und Schriften der Oberfläche, Töne, Musik. Ziel: Ein Agent baut ein
neues Theme, ohne Code anzufassen, nur nach `docs/themes.md` und dem Projekt-Skill `.claude/skills/castle-theme/`.
- Ordner (Vorgabe für T1; Einzelheiten legt T1 fest und trägt sie in §1–§11 ein):
  ```
  content/themes/<id>/
    theme.json          Name, Besetzung, Anführerin, Spielerfigur, Startkarte, Tätigkeit → Ortsart, Farben, Töne …
    characters/<cid>/   character.json (inkl. lines je Sprache), persona.md, sheet.png, closeup.png (optional) …
    maps/<mid>/         map.json (inkl. dialog_bg, areas), ground.png, front.png, props/, interiors/<iid>/…
    dialog/             Dialog-Hintergründe (Ersatz für Karten ohne eigenen), Rahmen der Box und Blase
    fonts/ sounds/ music/ ui/
    CREDITS.md          Herkunft jeder Datei (Pflicht, CLAUDE.md „Eigene Inhalte“)
  ```
- **Vererbung:** Ein Theme darf `"extends": "<id>"` nennen; fehlende Teile kommen aus diesem Theme. Das
  mitgelieferte Platzhalter-Theme füllt jede Lücke, sodass jedes Theme sofort lädt.
- **Auswahl:** Standard-Theme in den Einstellungen (`client.json theme`), je Projekt eigenes Theme
  (`world.json projects.<key>.theme`), wählbar im Startmenü und in der Projektliste.
- **Prüfen:** `tools/castle validate` prüft jedes Theme vollständig (fehlende Pflichtteile, Größen, Slots,
  Sprachen) und nennt je Fehler, was zu tun ist. Kein eigener Gerüst-Befehl: Vorlage ist das Platzhalter-Theme.
- **Dialogansicht** (Spec 04 §5): Hintergrund aus `maps/<mid>/map.json` `dialog_bg` oder einem `areas`-Eintrag
  (Rechteck in Kacheln mit eigenem `dialog_bg`, z. B. „am Feuer“), sonst `dialog/` des Themes, sonst Themenfarbe.
  Nahansicht aus `closeup` der Figur (Bild oder eigene Animations-Slots `dialog.idle`, `dialog.talk`,
  `dialog.think`), sonst ihr Sprite ganzzahlig vergrößert.
- Bis T1 umgesetzt ist, gelten §1–§11 mit den bisherigen Pfaden.

## §1 Grundsatz und Ordner
Die Engine enthält keine Grafik und keine Stil-Annahme. Alles Sichtbare kommt aus Paketen in `content/`.
Wer andere Sprites oder Karten will, tauscht Dateien in `content/` und ruft `tools/castle build` und
`tools/castle install` auf. Code ändert sich dabei nie. Quellen liegen in Zeichengröße vor (1 Bildpunkt der
Zeichnung = 1 Pixel der Datei, „Zeichenpixel“). Der Build vergrößert ganzzahlig.

```
content/
  characters/<id>/   character.json, persona.md, sheet.png oder frames/, portrait.png (optional)
  maps/<id>/         map.json, ground.png, front.png (optional), props/*.png, interiors/<iid>/…
  themes/<id>/       theme.json, fonts/, sounds/, music/, ui/
  _referenzen/       Stil-Vorlagen des Nutzers (wird vom Build ignoriert)
```
Kennungen (`id`): `[a-z0-9_-]{1,32}`. Koordinaten: `[x, y]` in Kacheln, Ursprung oben links, wenn nicht anders gesagt.
Richtungen: `down`, `left`, `right`, `up`. Jede JSON-Datei trägt `"format": 1`.

## §2 Figur: `content/characters/<id>/character.json`
```json
{
  "format": 1,
  "id": "mira",
  "name": "Mira",
  "role": "Späherin",
  "greeting": "Was gibt es?",
  "tag_color": "#6fae5a",
  "persona": "persona.md",
  "portrait": "portrait.png",
  "sprite": {
    "sheet": "sheet.png",
    "cell": [32, 48], "offset": [0, 0], "gap": [0, 0],
    "anchor": [16, 46],
    "directions": ["down", "left", "right", "up"],
    "mirror": { "left": "right" },
    "anims": {
      "idle": { "row": 0, "frames": 2, "fps": 2 },
      "walk": { "row": 3, "frames": 4, "fps": 8 },
      "need": { "row": 6, "frames": 4, "fps": 8, "dirs": ["down"] },
      "cheer": { "cells": { "down": [[0, 7], [1, 7]] }, "fps": 4, "loop": true }
    }
  }
}
```
- Pflicht: `id`, `name`. Alles andere ist optional.
- **`sprite` fehlt:** Die Figur benutzt die Platzhalter-Figur des Themas (`theme.fallback_character`).
  `"sprite": { "use": "<andere id>" }` teilt das Sprite einer anderen Figur.
- **Raster:** `sheet` ist ein gleichmäßiges Raster aus Zellen der Größe `cell`, ab `offset`, mit Abstand `gap`.
  `cell` ist frei wählbar (bis 256 je Seite). `anchor` ist der Bodenkontakt (Mitte zwischen den Füßen) in der Zelle.
- **Animation, Kurzform:** `row` ist die erste Zeile. Die Richtungen der Animation (`dirs`, sonst `directions`
  ohne die Ziele von `mirror`) belegen aufeinanderfolgende Zeilen in dieser Reihenfolge. `col` ist die erste
  Spalte (Standard 0), `frames` die Anzahl.
- **Animation, ausführlich:** `cells` nennt je Richtung die Zellen `[spalte, zeile]` in Abspielreihenfolge.
  Damit lässt sich jede fremde Anordnung abbilden, ohne Pixel umzusortieren.
- `fps` (Standard 8), `loop` (Standard true), `durations` (Millisekunden je Frame, schlägt `fps`).
- **`mirror`:** Ziel-Richtung wird beim Build aus der Quell-Richtung gespiegelt.
- **Einzelbilder statt Raster:** statt `sheet` der Schlüssel `"frames_dir": "frames/"` mit Dateien
  `<anim>.<richtung>.<nr>.png` (zum Beispiel `walk.down.0.png`). Alle gleich groß; die Größe ist `cell`.
- **Voreinstellung:** `"preset": "rpgmaker"` erzeugt `anims` für ein Sheet mit 3 Spalten und 4 Zeilen
  (Zeilen down, left, right, up; `idle` = mittlere Spalte, `walk` = Spalten 0, 1, 2, 1). Weitere Voreinstellungen
  sind erlaubt, wenn sie getestet sind.
- `portrait`: Bild für Dialogbox und Hinweise. Fehlt es, nimmt der Build das erste `idle`-Bild Richtung `down`.
- `persona.md`: Text, der an den System-Prompt des Agenten angehängt wird. Vorlage in §10.

## §3 Animations-Slots und Ersatzketten
Die Engine fragt nur nach diesen Namen. Was eine Figur nicht hat, wird ersetzt. Pflicht ist nur `idle`.

| Slot | Wann | Ersatz |
|---|---|---|
| `idle` | steht | Pflicht (eine Richtung, ein Frame genügt) |
| `walk` | geht | `idle` |
| `work.<ortsart>` | arbeitet an einem Ort dieser Art | `work`, dann `idle` |
| `sit` | ruht | `idle` |
| `sleep` | schläft | `sit`, dann `idle` |
| `need` | braucht den Nutzer (Bestätigung) | `idle` |
| `wonder` | braucht den Nutzer (Frage) | `need`, dann `idle` |
| `cheer` | ist fertig | `idle` |
| `talk` | Dialogbox offen | `idle` |

Fehlende Richtung: `down`, sonst die erste vorhandene. Das Hüpfen, das Ausrufezeichen und andere Hinweise
zeichnet die Engine selbst. Sie hängen nie vom Sprite ab.

## §4 Karte: `content/maps/<id>/map.json`
```json
{
  "format": 1, "id": "lager", "name": "Söldnerlager",
  "tile": 32, "size": [60, 34],
  "layers": { "ground": "ground.png", "front": "front.png", "night_ground": null, "night_front": null },
  "collision": ["############", "#..........#", "…"],
  "spawns": { "default": [30, 20, "down"], "tor": [2, 17, "right"] },
  "places": [
    { "id": "schmiede", "kind": "forge", "name": "Schmiede", "sign": [12, 6],
      "spots": [ { "at": [12, 8], "face": "up" }, { "at": [14, 8], "face": "up" } ] }
  ],
  "portals": [
    { "at": [20, 10], "kind": "door", "to": "lager/zelt_kommando", "spawn": "tuer" },
    { "at": [1, 17], "kind": "gate" }
  ],
  "props": [
    { "id": "feuer", "image": "props/feuer.png", "at_px": [960, 590], "anchor": [16, 30],
      "frames": 4, "fps": 6, "light": { "radius": 4, "color": "#ff9a2e" } }
  ],
  "lights": [ { "at": [12, 7], "radius": 3, "color": "#ff9a2e" } ],
  "points": { "stroll": [[25, 20], [34, 22]] },
  "residents": ["edda", "bruno", "mira", "anselm", "till"],
  "homes": { "edda": [31, 12] }
}
```
- `ground.png` und `front.png` haben genau `size × tile` Pixel. `ground` liegt unter den Figuren, `front`
  (durchsichtig bis auf Dächer, Baumkronen, Zeltfronten) über ihnen. Beide sind fertig gemalte Bilder: Wie sie
  entstehen (von Hand, per Skript, per Editor), ist dem Format gleich.
- `night_*`: eigene Nachtbilder. Fehlen sie, erzeugt der Build sie aus den Tagbildern (§7).
- `collision`: Zeilen aus Zeichen, eine pro Kachelzeile. `.` ist begehbar, alles andere gesperrt. Alternativ ein
  Dateiname: PNG mit 1 Pixel pro Kachel, Deckkraft ab 128 = gesperrt.
- `places`: Orte mit `kind` (Ortsart). `spots` sind Arbeitsplätze, je einer pro Figur, mit Blickrichtung `face`
  und optional `anim` (sonst `work.<kind>`). Ortsarten der Engine: `forge`, `table`, `training`, `lookout`,
  `supply`, `command`, `campfire`, `bed`. Themen dürfen eigene hinzufügen. `sign`: Kachel für das Ortsschild.
- `portals`: `door` führt zu einer anderen Karte (`to`, `spawn`) und löst beim Betreten der Kachel aus.
  `gate` öffnet die Projektliste. Innenräume liegen in `interiors/<iid>/` mit eigener `map.json`, ihre Kennung
  ist `<karte>/<iid>`, und sie haben ein Portal zurück.
- `props`: frei stehende Dinge, die mit den Figuren nach Tiefe sortiert werden. `at_px` ist der Ankerpunkt auf
  der Karte in Zeichenpixeln, `anchor` der Ankerpunkt im Bild. `frames` > 1: waagerechter Streifen gleich
  breiter Frames. `light` und `lights`: Lichtquellen für die Nacht.
- `points.stroll`: Ziele für umherlaufende Figuren. `residents`: feste Bewohner in Reihenfolge der Zuteilung.
  `homes`: Stammplatz je Bewohner (sonst ein Platz am `campfire`).
- Vorgemerkt, nicht Teil des Plans: Import aus dem Editor Tiled (`.tmj`) in dieses Format.

## §5 Thema: `content/themes/<id>/theme.json`
```json
{
  "format": 1, "id": "lager", "name": "Söldnerlager",
  "cast": ["edda", "bruno", "mira", "anselm", "till"], "leader": "edda",
  "fallback_character": "platzhalter", "player_character": "du",
  "map_template": "lager",
  "activity_places": { "code": "forge", "read": "table", "plan": "table", "test": "training",
                       "research": "lookout", "shell": "supply", "delegate": "command", "rest": "campfire" },
  "activity_words": { "code": "Code", "read": "liest", "plan": "plant", "test": "Tests",
                      "research": "Recherche", "shell": "Befehle", "delegate": "verteilt", "rest": "Pause" },
  "ui": { "font": "Pixelify Sans", "font_px": 8, "title_font": "Jacquard 24",
          "colors": { "panel": "#1a1620", "panel_border": "#d9b98a", "text": "#eee8e6", "dim": "#a2b0ce",
                      "accent": "#c8161d", "ok": "#6fae5a", "warn": "#ff9a2e" },
          "border_px": 2 },
  "sounds": { "notify.permission": "sounds/horn.mp3", "notify.done": "sounds/done.mp3" },
  "music": { "day": [], "night": [], "volume": 0.4 },
  "daynight": { "hours": { "dawn": 6, "day": 8, "dusk": 19, "night": 21 },
                "night_tint": "#2a3358", "dusk_tint": "#a2603c" },
  "weather": { "kinds": ["clear", "rain", "fog", "snow"] }
}
```
- Tätigkeiten der Engine (fest): `code`, `read`, `plan`, `test`, `research`, `shell`, `delegate`, `rest`.
  `activity_places` ordnet jeder eine Ortsart zu. Hat die Karte keinen Ort dieser Art: `campfire`, dann der
  Stammplatz, dann `spawns.default`.
- Oberfläche: Panels werden aus Flächen und Rändern gezeichnet (`colors`, `border_px`). `font_px` ist die
  Entwurfsgröße der Pixelschrift. Schriften liegen in `fonts/` und werden vom Build in den Mod kopiert.
- Töne: Schlüssel siehe Spec 04 §17. Fehlende Schlüssel bleiben stumm.

## §6 Zustandsdateien (keine Quellen, vom Mod geschrieben)
Liegen in `<App-Home>/data/castle/state/`. Der Mod darf nur unter dem App-Home schreiben. Geschrieben wird über
`<name>.tmp` und `mv`; fehlt eine Datei oder ist sie kaputt, gelten die Standardwerte (`host/store.js`).
| Datei | Inhalt | Geteilt mit Mitspielern |
|---|---|---|
| `client.json` | Spielername, eigene Figur (`char`), Vergrößerung (`n`: `"auto"`, 2, 3), `animations`, `sit_after_s` (Standard 10, 0 = nie), `movement` (`free` Standard, `corner`, `snap`, `grid`), `free_drift_after_s` (Standard 5, 0 = kein Hingleiten) und `free_drift_s` (Standard 10): Hingleiten in `free` (Spec 02 §6), Lautstärke, Tasten, Filter-Vorlagen, Ort für Wetter, `shared_core`; zum Testen `scale` und `scale_via` (`shot`\|`client`) | nein |
| `world.json` | je Projekt: Karte, Thema, Bewohner; Standard-Thema | später über den Dienst (Spec 05) |
| `positions.json` | `{ "format": 1, "last": <karte> \| null, "maps": { <karte>: [x, y, dir] \| [x, y, dir, px, py] } }`: letzte Position je Karte, `last` = Karte beim Start; in `free` zusätzlich die freie Stelle `px, py` in Zeichenpixeln (`x, y` = Kachel unter dem Fußpunkt) | nein |
| `dump.json` | Zustands-Dump für Tests (Spec 02 §11) | nein |

`world.json`:
```json
{ "format": 1, "default_theme": "lager",
  "projects": { "shared:sp3": { "name": "Teichner", "map": "lager", "theme": "lager", "residents": null } } }
```
Der Projektschlüssel ist in Spec 05 §2 festgelegt (`<realm>:<space-id ohne Rechner-Präfix>`).

## §7 Build-Ergebnis: `build/`
`tools/castle build` schreibt alles nach `build/` und `tools/castle install` kopiert es nach
`<App-Home>/data/castle/build/`. Der Mod liest nur `build/manifest.json` und die dort genannten Dateien.
- **Vergrößerung:** jede Bilddatei für jede Stufe N aus `--scales` (Standard `2,3`), Punktabtastung.
  Dateinamen tragen einen Inhalts-Hash: `sheet@2x.ab12cd34.png`.
- **Figur:** ein kanonisches Sheet: gleichmäßiges Raster, eine Zeile je vorhandener Kombination aus Slot und
  Richtung (gespiegelte eingeschlossen), Spalten = Frames. Dazu Porträt. Gezeichnet wird über ein Clip-Fenster
  (Weg A, S1 bestätigt); Einzelbilder je Frame braucht es nicht.
- **Karte:** `ground`, `front` und die Nachtfassungen in Kacheln von höchstens 1024 Gerätepixeln Kantenlänge (S1). Nachtfassung ohne eigene Bilder: Tagbild mit `night_tint` multipliziert, an Lichtquellen
  aufgehellt. Dazu Lichtschein-Bilder je Radius, eine Minikarte (ein Bild, Faktor so, dass die längere Seite
  höchstens 480 Zeichenpixel hat), Props vergrößert.
- **`manifest.json`:**
```json
{ "format": 1, "built": "2026-11-10T12:00:00Z", "scales": [2, 3],
  "characters": { "mira": {
      "name": "Mira", "role": "Späherin", "greeting": "…", "tag_color": "#6fae5a",
      "persona": "characters/mira/persona.md",
      "sprite": { "cell": [32, 48], "anchor": [16, 46], "head_top": 5, "cols": 4, "rows": 9,
                  "sheets": { "2": "characters/platzhalter/sheet@2x.ab12cd34.png", "3": "…" },
                  "anims": { "walk": { "down": { "row": 3, "frames": 4, "fps": 8, "loop": true } } } },
      "portrait": { "size": [32, 32], "files": { "2": "…", "3": "…" } } } },
  "maps": { "lager": { "name": "…", "tile": 32, "size": [60, 34], "collision": ["…"], "spawns": {}, "places": [],
      "portals": [], "points": {}, "residents": [], "homes": {}, "lights": [],
      "chunks": { "2": { "ground": [ { "file": "…", "x": 0, "y": 0, "w": 1024, "h": 1024 } ],
                         "front": [], "night_ground": [], "night_front": [] } },
      "props": [ { "id": "feuer", "at_px": [960, 590], "anchor": [16, 30], "size": [32, 32], "frames": 4, "fps": 6,
                   "files": { "2": "…" }, "light": {} } ],
      "mini": { "file": "…", "scale": 0.25 }, "glows": { "4": { "2": "…" } } } },
  "themes": { "lager": { } } }
```
  Alle Pfade sind relativ zu `build/`. `anims` enthält nur vorhandene Slots; die Ersatzkette (§3) wendet der Mod
  an. `head_top` ist die oberste deckende Pixelzeile des ersten `idle`-Bildes (für Schild und Blase).
  `x, y, w, h` der Kacheln sind Zeichenpixel.

## §8 Befehle von `tools/castle`
Ein Python-Einstieg ohne Abhängigkeiten. Jeder Unterbefehl ist ein Modul `tools/castlelib/cmd_<name>.py` mit
`register(subparsers)` und wird automatisch gefunden. So können Pakete Befehle ergänzen, ohne dieselbe Datei zu ändern.
| Befehl | Wirkung | Paket |
|---|---|---|
| `validate [pfad]` | prüft alle Inhalte (§9), Ausgabe eine Zeile je Fehler, Rückgabe 1 bei Fehlern | A1 |
| `build [--scales 2,3] [--frames] [--out build]` | backt Inhalte (§7) | A1 |
| `install [--home <pfad>] [--real]` | kopiert `mod/`, `layouts/`, `build/` ins App-Home und trägt `keys/castle.json` in dessen `keys.json` ein (nicht bei `--real`). Ohne `--home` das der Dev-Instanz. Das echte Home nur mit `--real` | A1, A4 |
| `preview character\|map <id> -o <png> [--night] [--figures]` | Vorschau-PNG für Menschen | A1 |
| `doctor` | prüft Werkzeuge, App-Version gegen `plan/FACTS.md`, Installation | A1, C4 |
| `hooks install\|uninstall\|status` | Claude-Code-Hook | B2 |
| `dispatch`, `roster`, `leader` | Agenten starten, Besetzung auflisten | C1 |
| `keys install\|uninstall` | Tasten aus `keys/castle.json` in `keys.json`, mit Sicherung, auch `--real` | C4 |
| `character new\|import\|inspect\|list\|remove\|assign` | Figuren verwalten | D1 |
| `map new\|list\|assign\|check` | Karten verwalten | D2 |
| `stats` | Statistik aus dem Ereignisprotokoll | E3 |
| `remote setup\|up\|down\|status\|serve\|local` | Mehrspieler-Verbindung, Dienst, Nur-lokal | F2 |

## §9 Prüfregeln (`validate`)
- JSON lesbar, `format` = 1, Kennung gleich Ordnername, Pflichtfelder vorhanden.
- Figur: Sheet vorhanden, jede genannte Zelle liegt im Bild, `anchor` in der Zelle, `idle` vorhanden,
  `persona` vorhanden wenn genannt. Warnung (kein Fehler) für fehlende Slots.
- Karte: Bildgrößen = `size × tile`; `collision` hat `size[1]` Zeilen mit je `size[0]` Zeichen; jeder Spawn,
  Arbeitsplatz, Stammplatz und Spazierpunkt ist begehbar; jeder Arbeitsplatz ist von `spawns.default` aus
  erreichbar; Portale zeigen auf vorhandene Karten und Spawns; jeder Innenraum hat ein Portal zurück;
  Bewohner existieren als Figuren.
- Thema: Besetzung, Anführerin, Platzhalter, Spielerfigur und Kartenvorlage existieren; jede Tätigkeit hat eine Ortsart.

## §10 Entwicklungs-Inhalte (liefert A1)
- `characters/platzhalter`: einzige Figur mit Sprite, erzeugt vom Spritemaker `retro` (§11) mit dem neutralen
  Aussehen der bisherigen Figur `du`. Slots: `idle`, `walk` (vier Richtungen), `work`, `work.forge`,
  `work.table`, `sit`, `need`, `wonder`, `cheer`.
- `characters/edda|bruno|mira|anselm|till|du`: nur `character.json` und `persona.md`, ohne `sprite`,
  mit verschiedenen `tag_color`. `persona.md` nach dieser Vorlage: „Wer du bist“ (zwei Sätze), „Ton“
  (drei Stichpunkte), „Regeln“ (fest: Die Rolle färbt nur den Ton der Antworten. Code, Commits, Dateien und
  Gründlichkeit bleiben davon unberührt.).
- `maps/lager` (60 × 34 Kacheln) aus den vorhandenen Bausteinen in `tools/camp_own/`: alle acht Ortsarten,
  ein Tor, zwei betretbare Zelte als Innenräume (`zelt_kommando` mit Ortsart `command`, `zelt_schlaf` mit `bed`).
- `maps/testfeld` (20 × 12, schlichte Farbflächen, per Skript): feste, kleine Karte für Tests, mit je einem Ort
  jeder Art, einem Innenraum und einem Tor.
- `themes/lager` wie in §5.

## §11 Spritemaker und Requisiten-Bibliotheken (austauschbarer Stil)
- **Spritemaker:** `tools/spritemakers/<name>/make.py --look <look.json> --out <figurenordner>` schreibt
  `sheet.png` und gibt das `sprite`-Objekt (§2) als JSON aus. `tools/spritemakers/<name>/LOOK.md` beschreibt,
  welche Felder er versteht. `look.json` ist stil-neutral: `skin`, `build`, `hair_style`, `hair_color`,
  `facial_hair`, `glasses`, `eye_color`, `top`, `top_color`, `bottom`, `bottom_color`, `shoes_color`, `cape`,
  `hood`, `hat`, `notes` (freier Text). Unbekannte Felder werden ignoriert. Erster Spritemaker: `retro`
  (der vorhandene Generator `tools/chibi_retro/chibi.py`).
- **Requisiten-Bibliothek:** `tools/proplibs/<name>/` stellt Bodenmaler und benannte Requisiten bereit
  (Vertrag wie in `drafts/v2/BRIEF.md`, Abschnitt „Prop contract“). Erste Bibliothek: `camp` (aus `tools/camp_own/`).
- Welche Bibliotheken gelten, steht im Thema: `"spritemaker": "retro"`, `"proplib": "camp"`.
