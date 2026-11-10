# Eigene Inhalte einsetzen

Alles, was in Herdr Castle zu sehen ist, liegt als Dateien in `content/`. Wer andere Figuren, Karten oder
Farben will, tauscht Dateien aus. Am Programm ändert sich dabei nichts. Bilder liegen in Zeichengröße vor
(1 Bildpunkt = 1 Pixel der Datei); die Vergrößerung macht der Build.

```
content/characters/<id>/   character.json, persona.md, sheet.png oder frames/, portrait.png (optional)
content/maps/<id>/         map.json, ground.png, front.png (optional), props/*.png, interiors/<id>/
content/themes/<id>/       theme.json, fonts/, sounds/, music/
```

Kennungen (`id`) bestehen aus `a-z`, `0-9`, `_` und `-` (bis 32 Zeichen) und müssen dem Ordnernamen gleichen.

## Prüfen, bauen, installieren
```
tools/castle validate                 # prüft alles, eine Zeile je Fehler, Warnungen ohne Abbruch
tools/castle build                    # backt nach build/ (Standard stufen 2 und 3, nur Geändertes wird neu gebacken)
tools/castle install                  # kopiert in die Dev-Instanz (oder: INST=<name> tools/dev.sh install)
tools/castle preview character mira -o /tmp/mira.png && imv /tmp/mira.png
tools/castle preview map lager -o /tmp/lager.png --figures --collision && imv /tmp/lager.png
tools/castle doctor                   # Werkzeuge, App-Version, Installation
```
Schalter der Kartenvorschau: `--night` (Nachtfassung), `--figures` (Platzhalter-Figur an jedem Arbeitsplatz),
`--collision` (gesperrte Kacheln halb durchsichtig rot), `--scale 2`. Das echte App-Home fasst nur
`tools/castle install --real` an, und das nur mit Freigabe.

## Eine eigene Figur einsetzen
Neuer Ordner `content/characters/<id>/` mit `character.json`. Pflicht sind nur `id` und `name`. Ohne `sprite`
zeigt die Figur die Platzhalter-Figur. Pflicht für ein Sprite ist nur die Animation `idle`; ein einziges Bild genügt.

**Weg 1: Raster mit Zuordnung.** Ein Sheet aus gleich großen Zellen. Die Zellgröße ist frei (bis 256 je Seite).
```json
"sprite": { "sheet": "sheet.png", "cell": [48, 64], "offset": [0, 0], "gap": [0, 0], "anchor": [24, 62],
  "directions": ["down", "left", "right", "up"], "mirror": { "left": "right" },
  "anims": {
    "idle": { "row": 0, "frames": 2, "fps": 2 },
    "walk": { "row": 3, "frames": 4, "fps": 8 },
    "cheer": { "cells": { "down": [[0, 7], [1, 7]] }, "fps": 4 } } }
```
- `anchor` ist der Bodenkontakt (zwischen den Füßen) in der Zelle.
- Kurzform `row`: Die Richtungen der Animation belegen aufeinanderfolgende Zeilen, in der Reihenfolge von
  `directions`, ohne die Ziele von `mirror`. `col` ist die erste Spalte, `dirs` nennt nur einzelne Richtungen.
- Ausführlich `cells`: je Richtung die Zellen `[spalte, zeile]` in Abspielreihenfolge. Damit passt jede fremde
  Anordnung, ohne Pixel umzusortieren. `offset` und `gap` beschreiben Rand und Abstand zwischen den Zellen.
- `mirror`: `"left": "right"` heißt, links wird beim Build aus rechts gespiegelt.
- Optional je Animation: `fps` (Standard 8), `loop` (Standard true), `durations` (Millisekunden je Frame).

**Weg 2: Einzelbilder.** Statt `sheet`: `"frames_dir": "frames/"` mit Dateien `<anim>.<richtung>.<nr>.png`,
zum Beispiel `walk.down.0.png`, `work.forge.left.2.png`. Alle gleich groß (das ist die Zelle), Nummern ab 0
ohne Lücke. Zeiten bei Bedarf unter `anims` (`"walk": { "fps": 8 }`).

**Weg 3: Voreinstellung.** `"sprite": { "sheet": "sheet.png", "preset": "rpgmaker" }` für ein Sheet mit 3 Spalten
und 4 Zeilen (down, left, right, up). `idle` ist die mittlere Spalte, `walk` Spalte 0, 1, 2, 1. Weitere Animationen
lassen sich unter `anims` ergänzen. Die Zellgröße folgt aus der Bildgröße.

**Sprite teilen:** `"sprite": { "use": "<andere id>" }`. Das Sheet wird nur einmal gebacken.
Wer ein Sprite per Skript erzeugen will: `tools/spritemakers/retro/make.py --look look.json --out <ordner>`
(Felder in `tools/spritemakers/retro/LOOK.md`).

Weitere Felder: `role`, `greeting`, `tag_color` (`#rrggbb`), `persona` (Textdatei, wird an den System-Prompt des
Agenten angehängt), `portrait` (sonst nimmt der Build das erste `idle`-Bild nach unten).

## Was die Ersatzketten tun
Die Engine fragt nur nach diesen Namen. Was eine Figur nicht hat, ersetzt sie selbst:

| Slot | Ersatz |
|---|---|
| `walk`, `sit`, `need`, `cheer`, `talk` | `idle` |
| `work.<ortsart>` (zum Beispiel `work.forge`) | `work`, dann `idle` |
| `sleep` | `sit`, dann `idle` |
| `wonder` | `need`, dann `idle` |

Fehlt die Richtung, nimmt sie `down`, sonst die erste vorhandene. Hüpfen, Ausrufezeichen und Hinweise zeichnet
die Engine selbst. `validate` meldet fehlende Slots nur als Warnung.

## Eine eigene Karte einsetzen
Ordner `content/maps/<id>/` mit `map.json`, `ground.png` (genau `size` mal `tile` Pixel) und optional `front.png`
(über den Figuren: Dächer, Baumkronen; durchsichtig sonst). Wie die Bilder entstehen, ist gleich: von Hand, per Skript
oder aus einem Editor. Beispiel für ein Skript: `content/maps/lager/make.py` (Requisiten aus `tools/proplibs/camp`).
- `collision`: eine Zeile je Kachelzeile, `.` ist begehbar, alles andere gesperrt. Oder der Name eines PNG mit
  1 Pixel je Kachel (Deckkraft ab 128 = gesperrt).
- `spawns` (Pflicht: `default`), `places` mit `kind` und `spots` (Arbeitsplatz und Blickrichtung), `portals`
  (`door` zu `<karte>` oder `<karte>/<innenraum>` mit `spawn`; `gate` öffnet die Projektliste), `props`
  (`image`, `at_px`, `anchor`, `frames`, `fps`, `light`), `lights`, `points.stroll`, `residents`, `homes`.
- Ortsarten der Engine: `forge`, `table`, `training`, `lookout`, `supply`, `command`, `campfire`, `bed`.
- Innenräume liegen in `interiors/<id>/map.json` und brauchen ein Portal zurück.
- Nacht: ohne eigene `night_ground`/`night_front` multipliziert der Build die Tagbilder mit `night_tint` des Themas
  und hellt sie an Lichtquellen auf.
`validate` prüft Bildgrößen, Kollision, dass Spawns, Arbeitsplätze, Stammplätze und Spazierpunkte begehbar sind,
dass jeder Arbeitsplatz vom Standard-Spawn erreichbar ist, und die Portale.

## Thema
`content/themes/<id>/theme.json`: Besetzung (`cast`), Anführerin (`leader`), `fallback_character`,
`player_character`, `map_template`, `activity_places` (jede der acht Tätigkeiten braucht eine Ortsart), Farben,
Schriften (aus `fonts/`), Töne, Tag und Nacht. Fehlende Töne bleiben stumm.

## Quellenangabe
Nur selbst Erzeugtes oder frei Lizenziertes gehört in `content/`. Die Quelle steht in `content/**/CREDITS.md`.
