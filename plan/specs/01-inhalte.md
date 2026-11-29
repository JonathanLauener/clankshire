# Spec 01: Inhalte (Figuren, Karten, Themen) und Build

## §0 Theme-Pakete (Entscheidung des Nutzers bei G2, 2026-11-10; Umsetzung T1)
Ein **Theme** ist ein selbsttragender Ordner `content/themes/<id>/` mit **allem Sichtbaren und Hörbaren und der
Besetzung**: Karten samt Innenräumen, Dialog-Hintergründe je Karte und Bereich, Figuren (Sprites, Nahansicht,
Animationen für die Dialogansicht, Porträts), Namen, Rollen, Persona-Texte, Begrüßungen und Bestätigungs-Sätze
(`lines.ack`, je Sprache), Requisiten, Farben und Schriften der Oberfläche, Töne, Musik. Ziel: Ein Agent baut ein
neues Theme, ohne Code anzufassen, nur nach `docs/themes.md` und dem Projekt-Skill `.claude/skills/clankshire-theme/`.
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
- **Prüfen:** `tools/clankshire validate` prüft jedes Theme vollständig (fehlende Pflichtteile, Größen, Slots,
  Sprachen) und nennt je Fehler, was zu tun ist. Kein eigener Gerüst-Befehl: Vorlage ist das Platzhalter-Theme.
- **Dialogansicht** (Spec 04 §5): Hintergrund aus `maps/<mid>/map.json` `dialog_bg` oder einem `areas`-Eintrag
  (Rechteck in Kacheln mit eigenem `dialog_bg`, z. B. „am Feuer“), sonst `dialog/` des Themes, sonst Themenfarbe.
  Nahansicht aus `closeup` der Figur (Bild oder eigene Animations-Slots `dialog.idle`, `dialog.talk`,
  `dialog.think`), sonst ihr Sprite ganzzahlig vergrößert.
- Bis T1 umgesetzt ist, gelten §1–§11 mit den bisherigen Pfaden.

## §1 Grundsatz und Ordner (umgesetzt mit T1)
Die Engine enthält keine Grafik und keine Stil-Annahme. Alles Sichtbare, Hörbare und die Besetzung kommen aus
Theme-Paketen in `content/themes/`. Wer andere Sprites, Karten oder Figuren will, legt ein Theme an oder tauscht
Dateien darin und ruft `tools/clankshire build` und `tools/clankshire install` auf. Code ändert sich dabei nie. Quellen
liegen in Zeichengröße vor (1 Bildpunkt der Zeichnung = 1 Pixel der Datei, „Zeichenpixel“, zp). Der Build vergrößert
ganzzahlig. Anleitung für Menschen: `docs/themes.md`; für Agenten der Projekt-Skill `.claude/skills/clankshire-theme/`.

```
content/
  defaults.json        { "format": 1, "theme": "lager" }: Standard-Theme der Inhalte (gilt, solange client.json
                       kein "theme" hat); fehlt die Datei, gilt das Basis-Theme
  themes/<id>/
    theme.json         Name, extends, Besetzung, Anführerin, Spielerfigur, Startkarte, Tätigkeiten, Texte,
                       Farben, Schriften, Dialog-Teile, Töne, Musik, Tag und Nacht (§5)
    CREDITS.md         Herkunft jeder Bild-, Ton- und Schriftdatei (Pflicht)
    characters/<cid>/  character.json, persona.md, sheet.png oder frames/, closeup…, portrait.png (§2)
    maps/<mid>/        map.json, ground.png, front.png, props/, Dialog-Hintergründe, interiors/<iid>/ (§4)
    dialog/            Ersatz-Hintergrund der Dialogansicht, Rahmen von Box und Sprechblase (§5 "dialog")
    fonts/ sounds/ music/ ui/
  _referenzen/         Stil-Vorlagen des Nutzers (wird vom Build ignoriert)
```
- **Basis-Theme:** genau ein Theme ohne `extends` (im Repo `platzhalter`). Es muss jedes Teil haben, das ein Theme
  braucht (§5 „Basis-Theme“), und füllt damit jede Lücke. Jedes andere Theme nennt mit `extends` sein Eltern-Theme
  (Kette bis zum Basis-Theme). Ein Theme mit nur `format`, `id`, `name`, `extends` und `CREDITS.md` lädt schon.
- **Vererbung:** Figuren und Karten gelten je Kennung, das nächste Theme der Kette gewinnt, und zwar als **ganzer
  Ordner** (eine eigene Karte `lager` ersetzt die geerbte samt ihren Innenräumen). `theme.json` wird Schlüssel für
  Schlüssel gemischt: Objekte mischen sich (eigene Schlüssel gewinnen, z. B. einzelne Farben in `ui.colors`), Listen,
  einfache Werte und `null` ersetzen (`null` heißt „keins“, z. B. `"sounds": { "door": null }`). Dateinamen in
  `theme.json` gelten relativ zu dem Theme, das sie nennt.
- **Texte je Sprache:** Felder, die der Nutzer liest (Namen, Rollen, Karten-, Orts- und Bereichsnamen, Theme-Name,
  `extra_name`), sind entweder ein Text `"…"` (gilt für jede Sprache) oder `{ "en": "…", "de": "…" }`. Sprachen:
  `en` (Standard und Ersatz) und `de`. Fehlt eine Sprache, gilt Englisch.
- Kennungen (`id`): `[a-z0-9_-]{1,32}`, gleich dem Ordnernamen. Koordinaten: `[x, y]` in Kacheln, Ursprung oben
  links, wenn nicht anders gesagt. Richtungen: `down`, `left`, `right`, `up`. Jede JSON-Datei trägt `"format": 1`.

## §2 Figur: `content/themes/<id>/characters/<cid>/character.json`
```json
{
  "format": 1,
  "id": "mira",
  "name": "Mira",
  "role": { "en": "Scout", "de": "Späherin" },
  "tag_color": "#6fae5a",
  "persona": "persona.md",
  "portrait": "portrait.png",
  "lines": {
    "en": { "greeting": "What is it?", "ack": ["Alright, I'll look into that.", "I'll scout it out."] },
    "de": { "greeting": "Was gibt es?", "ack": ["Gut, ich sehe mir das an.", "Ich kundschafte das aus."] }
  },
  "closeup": "closeup.png",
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
- Pflicht: `id`, `name` (Text je Sprache, §1). Alles andere ist optional.
- **`sprite` fehlt:** Die Figur benutzt das Sprite der Platzhalter-Figur des Themes (`theme.fallback_character`).
  `"sprite": { "use": "<andere id>" }` teilt das Sprite einer anderen Figur desselben Themes (auch einer geerbten).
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
- `portrait`: Bild für Hinweise und Leiste (nicht für die Dialogansicht). Fehlt es, nimmt der Build das erste
  `idle`-Bild Richtung `down`.
- **`lines`** je Sprache: `greeting` (Begrüßung beim Ansprechen) und `ack` (mehrere kurze Bestätigungs-Sätze, die
  die Figur sofort nach dem Senden in der Dialogansicht sagt, Spec 04 §5). Ersatz je Schlüssel: Sprache der
  Oberfläche, dann Englisch, dann `lines` des Themes (§5) in der Sprache, dann dessen Englisch. Das ältere Feld
  `greeting` (ein Satz für alle Sprachen) gilt, wenn die eigenen `lines` keine Begrüßung haben, vor der des Themes
  (Warnung: veraltet).
- **`closeup`** (Nahansicht in der Dialogansicht, Spec 04 §5), drei Formen; Seitenverhältnis und Größe frei:
  - `"closeup": "closeup.png"`: ein Standbild (Slot `dialog.idle`).
  - Raster wie ein Sprite, eine Richtung: `{ "sheet": "closeup.png", "cell": [96, 128], "anims":
    { "dialog.idle": { "row": 0, "frames": 2, "fps": 2 }, "dialog.talk": { "row": 1, "frames": 2, "fps": 6 },
    "dialog.think": { "row": 2, "frames": 1 } } }` (`cells` ohne Richtung: `[[spalte, zeile], …]`).
  - Ein Bild oder eine Bildliste je Slot: `{ "images": { "dialog.idle": "closeup/neutral.png",
    "dialog.think": "closeup/thinking.png", "dialog.talk": ["t0.png", "t1.png"] }, "fps": 6 }`; je Slot auch
    `{ "files": […], "fps": n, "loop": b, "durations": […] }`. Alle Bilder einer Nahansicht gleich groß.
  `dialog.idle` ist Pflicht in jeder Nahansicht. Fehlt `closeup`, zeigt die Dialogansicht die `idle`-Bilder (Richtung
  `down`) des Sprites ganzzahlig vergrößert.
- `persona.md`: Text, der an den System-Prompt des Agenten angehängt wird (eine Datei je Figur; der Agent antwortet
  in der Sprache des Nutzers). Vorlage in §10.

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
| `talk` | zwei Figuren unterhalten sich in der Welt (Spec 04 §16) | `idle` |

Fehlende Richtung: `down`, sonst die erste vorhandene. Das Hüpfen, das Ausrufezeichen und andere Hinweise
zeichnet die Engine selbst. Sie hängen nie vom Sprite ab.

**Slots der Nahansicht** (nur in `closeup`, eine Richtung): `dialog.idle` (wartet; Pflicht in jeder Nahansicht),
`dialog.talk` (die Blase zeigt einen neuen Satz, z. B. `lines.ack` oder eine neue Antwort), `dialog.think` (der Agent
arbeitet). Ersatz: `dialog.talk` und `dialog.think` → `dialog.idle` → Sprite-Ersatz (§2). Vorgemerkt für spätere
Pakete (die Engine fragt heute nicht danach, `validate` warnt nicht): `dialog.<gefühl>` mit den Gefühlen des
Bildgenerators (`happy`, `proud`, `thinking`, `focused`, `curious`, `flustered`, `worried`, `scared`, `surprised`,
`confused`, `sad`, `annoyed`, `tired`, `determined`, `laughing`, `smug`, `relieved`, `excited`, `sleepy`, `shy`,
`crying`, `skeptical`, `bored`, `dizzy`, `apologetic`, `flirty`), Ersatz `dialog.idle`. Das neutrale Bild ist
`dialog.idle`.

## §4 Karte: `content/themes/<id>/maps/<mid>/map.json`
```json
{
  "format": 1, "id": "lager", "name": { "en": "Mercenary camp", "de": "Söldnerlager" },
  "tile": 32, "size": [60, 34], "collision_px": 32,
  "layers": { "ground": "ground.png", "front": "front.png", "night_ground": null, "night_front": null },
  "collision": ["############", "#..........#", "…"],
  "spawns": { "default": [30, 20, "down"], "tor": [2, 17, "right"] },
  "places": [
    { "id": "schmiede", "kind": "forge", "name": { "en": "Forge", "de": "Schmiede" }, "sign": [12, 6],
      "spots": [ { "at": [12, 8], "face": "up" }, { "at": [14, 8], "face": "up" } ] }
  ],
  "portals": [
    { "at": [20, 10], "kind": "door", "to": "lager/zelt_kommando", "spawn": "tuer" },
    { "at": [1, 17], "kind": "gate" }
  ],
  "props": [
    { "id": "feuer", "image": "props/feuer.png", "at_px": [960, 590], "anchor": [16, 30],
      "frames": 4, "fps": 6, "light": { "radius": 4, "color": "#ff9a2e", "dx": 0, "dy": -14 } }
  ],
  "lights": [ { "at": [12, 7], "radius": 3, "color": "#ff9a2e" } ],
  "points": { "stroll": [[25, 20], [34, 22]] },
  "residents": ["edda", "bruno", "mira", "anselm", "till"],
  "homes": { "edda": [31, 12] },
  "dialog_bg": "dialog_bg.png",
  "areas": [ { "id": "feuer", "name": { "en": "At the fire", "de": "Am Feuer" }, "rect": [28, 11, 7, 5],
               "dialog_bg": "dialog_feuer.png" } ]
}
```
- `name`, `places[].name`, `areas[].name`: Texte je Sprache (§1).
- `ground.png` und `front.png` haben genau `size × tile` Pixel. `ground` liegt unter den Figuren, `front`
  (durchsichtig bis auf Dächer, Baumkronen, Zeltfronten) über ihnen. Beide sind fertig gemalte Bilder: Wie sie
  entstehen (von Hand, per Skript, per Editor), ist dem Format gleich.
- `night_*`: eigene Nachtbilder. Fehlen sie, erzeugt der Build sie aus den Tagbildern (§7).
- `collision`: Zeilen aus Zeichen, eine pro Zeile von Kollisionszellen. `.` ist begehbar, alles andere gesperrt.
  Alternativ ein Dateiname: PNG mit 1 Pixel pro Zelle, Deckkraft ab 128 = gesperrt.
- `collision_px` (W1, G3: „the hitboxes of some items are way too big“; optional): Zeichenpixel je Kollisionszelle,
  ganze Zahl ≥ 1, die `tile` teilt. Fehlt er, gilt `tile` (eine Zelle je Kachel, das Verhalten vor W1; alle älteren
  Karten bleiben gültig). Mit k = `tile / collision_px` hat `collision` `size[1]·k` Zeilen zu je `size[0]·k` Zeichen
  (PNG: `size[0]·k × size[1]·k` Pixel). Beispiel: `tile` 32, `collision_px` 8: ein Fass von 20 × 24 zp sperrt 3 × 3
  Zellen statt einer ganzen Kachel. Die Figur des Spielers stößt in `free` an Zellen; Wegsuche, Spawns, Plätze,
  Portale und Figuren bleiben auf Kacheln: Eine Kachel ist begehbar, wenn der Fußkasten einer Figur auf ihrem
  Ankerpunkt keine gesperrte Zelle berührt (Spec 02 §6, dieselbe Regel in `validate`, `tools/clankshirelib/collision.py`).
  Erzeugen: `mapkit.MapKit(…, collision_px=8)` mit `block` (Kacheln) und `block_px` (Rechteck in zp);
  ansehen: `clankshire preview map <id> --collision` (eine Marke je gesperrter Zelle).
- `places`: Orte mit `kind` (Ortsart). `spots` sind Arbeitsplätze, je einer pro Figur, mit Blickrichtung `face`
  und optional `anim` (sonst `work.<kind>`). Ortsarten der Engine: `forge`, `table`, `training`, `lookout`,
  `supply`, `command`, `campfire`, `bed`. Themen dürfen eigene hinzufügen. `sign`: Kachel für das Ortsschild.
- `portals`: `door` führt zu einer anderen Karte (`to`, `spawn`) und löst beim Betreten der Kachel aus.
  `gate` öffnet die Projektliste. Innenräume liegen in `interiors/<iid>/` mit eigener `map.json`, ihre Kennung
  ist `<karte>/<iid>`, und sie haben ein Portal zurück. Ziele von Türen dürfen geerbte Karten sein.
- `props`: frei stehende Dinge, die mit den Figuren nach Tiefe sortiert werden. `at_px` ist der Ankerpunkt auf
  der Karte in Zeichenpixeln, `anchor` der Ankerpunkt im Bild. `frames` > 1: waagerechter Streifen gleich
  breiter Frames. `light` (`radius` in Kacheln, `color`, `dx`/`dy`: Versatz der Lichtmitte vom Anker in zp) und
  `lights`: Lichtquellen für die Nacht.
- `points.stroll`: Ziele für umherlaufende Figuren. `residents`: feste Bewohner in Reihenfolge der Zuteilung.
  `homes`: Stammplatz je Bewohner (sonst ein Platz am `campfire`).
- **Dialogansicht:** `dialog_bg` ist das Bild hinter der Nahansicht für die ganze Karte (oder den Innenraum), Datei
  im Kartenordner. `areas` sind Rechtecke `rect` = [x, y, Breite, Höhe] in Kacheln mit eigenem `dialog_bg` (Pflicht)
  und Kennung `id` (Pflicht, eindeutig je Karte). Welcher Hintergrund gilt, entscheidet die Kachel unter dem
  Fußpunkt des Spielers: der erste Bereich der Liste, der sie enthält, sonst `dialog_bg` der Karte, sonst
  `dialog.bg` des Themes (§5, auch geerbt), sonst die Themenfarbe `ui.colors.backdrop`. Ein Innenraum ohne eigenen
  Hintergrund nimmt nicht den der Außenkarte, sondern den des Themes. Seitenverhältnis und Größe frei (Empfehlung
  16:9 in **derselben Pixeldichte wie die Nahansichten**, beim Bildgenerator 960 × 540 zp zu Nahansichten von
  512 × 672 zp); eingepasst wird ganzzahlig, ohne Verzerrung, und die Nahansicht davor im selben Faktor (§7, #39).
- Vorgemerkt, nicht Teil des Plans: Import aus dem Editor Tiled (`.tmj`) in dieses Format.

## §5 Theme: `content/themes/<id>/theme.json`
```json
{
  "format": 1, "id": "lager", "name": { "en": "Mercenary camp", "de": "Söldnerlager" },
  "extends": "platzhalter",
  "cast": ["edda", "bruno", "mira", "anselm", "till"], "leader": "edda", "messenger": "platzhalter",
  "fallback_character": "platzhalter", "player_character": "du",
  "map_template": "lager",
  "activity_places": { "code": "forge", "read": "table", "plan": "table", "test": "training",
                       "research": "lookout", "shell": "supply", "delegate": "command", "rest": "campfire" },
  "activity_words": { "en": { "code": "Code", "read": "reading", "plan": "planning", "test": "Tests",
                              "research": "Research", "shell": "Commands", "delegate": "delegating", "rest": "Break" },
                      "de": { "code": "Code", "read": "liest", "plan": "plant", "test": "Tests",
                              "research": "Recherche", "shell": "Befehle", "delegate": "verteilt", "rest": "Pause" } },
  "extra_name": { "en": "Mercenary {n}", "de": "Söldner {n}" },
  "lines": { "en": { "greeting": "Hello.", "ack": ["Alright, I'll look into that."] }, "de": { … } },
  "ui": { "font": "Pixelify Sans", "font_px": 8, "title_font": "Jacquard 24",
          "colors": { "panel": "#1a1620", "panel_border": "#d9b98a", "text": "#eee8e6", "dim": "#a2b0ce",
                      "accent": "#c8161d", "ok": "#6fae5a", "warn": "#ff9a2e", "backdrop": "#000000" },
          "border_px": 2 },
  "dialog": { "bg": "dialog/bg.png",
              "box": { "image": "dialog/box.png", "border": [6, 6, 6, 6] },
              "bubble": { "image": "dialog/bubble.png", "border": [4, 4, 4, 4] } },
  "title": "ui/title.png",
  "sounds": { "notify.permission": "sounds/horn.mp3", "notify.done": "sounds/done.mp3" },
  "music": { "day": [], "night": [], "volume": 0.4 },
  "daynight": { "hours": { "dawn": 6, "day": 8, "dusk": 19, "night": 21 },
                "night_tint": "#2a3358", "dusk_tint": "#a2603c" },
  "weather": { "kinds": ["clear", "rain", "fog", "snow"],
               "layers": { "rain": { "image": "weather/rain.png", "frames": 4, "fps": 8 },
                           "fog": { "image": "weather/fog.png", "frames": 2, "fps": 2, "drift": [[4, 0], [-3, 1]] } } },
  "view": { "min_tiles": 19 },
  "spritemaker": "retro", "proplib": "camp"
}
```
- Pflicht in jedem Theme: `format`, `id`, `name`; dazu `extends` in jedem Theme außer dem Basis-Theme. Alles andere
  erbt (§1).
- **Basis-Theme** (kein `extends`) muss selbst haben: `cast`, `leader`, `fallback_character` (mit Sprite),
  `player_character`, `map_template`, `activity_places` (alle acht), `ui.colors` (die sieben Farben `panel`,
  `panel_border`, `text`, `dim`, `accent`, `ok`, `warn`) und `dialog.bg`.
- Tätigkeiten der Engine (fest): `code`, `read`, `plan`, `test`, `research`, `shell`, `delegate`, `rest`.
  `activity_places` ordnet jeder eine Ortsart zu. Hat die Karte keinen Ort dieser Art: `campfire`, dann der
  Stammplatz, dann `spawns.default`. `activity_words`: Wort je Tätigkeit für das Namensschild, je Sprache
  (`{ "en": {…}, "de": {…} }`, Ersatz Englisch) oder eine Tabelle für alle Sprachen (ohne Sprach-Schlüssel; sie gilt
  beim Mischen mit dem Eltern-Theme als dieselbe Tabelle für jede Sprache).
- `leader` und `orchestrator.md` (C1, 2026-11-13): `leader` ist die Figur der Leitung (Anführer oder Anführerin, je
  nach Theme), des Orchestrator-Agenten
  eines Projekts (`tools/clankshire leader start`, Label `clankshire.role=orchestrator`). Ihr angehängter System-Prompt
  besteht aus drei Teilen: der `persona.md` der Figur `leader`, dann `orchestrator.md` des Themes (optional, eine Datei
  neben `theme.json`; erbt über `extends`, die eigene vor geerbten, eine leere Datei beendet das Erben), dann dem
  theme-neutralen Rollentext der Engine mit den Befehlen (`tools/clankshirelib/cmd_leader.py` `ROLE` und
  `skills/clankshire-orchestrator/SKILL.md`, Englisch, mit dem absoluten Pfad von `tools/clankshire` und der Space-Kennung).
  `orchestrator.md` gibt nur den Ton der Rolle in diesem Theme und nennt **keinen Namen, kein Geschlecht und keinen
  Schauplatz** (Name, Eigenart und Umgebung kommen aus der Persona der Figur), damit ein erbendes Theme mit anderer
  Anführer-Figur (`buero`, `leader: ethan`) sie übernehmen kann; wer das nicht will, legt eine eigene (oder leere)
  Datei an. Wie jede Persona färbt sie nur den Ton, nie Gründlichkeit oder Arbeitsregeln. Fehlt sie in der
  ganzen Kette, gelten Persona und Rollentext allein. Der Prompt liegt nach dem Start in
  `<App-Home>/data/clankshire/leader/<Projektschlüssel>.md`, jedes Zeichen außer `[A-Za-z0-9_.-]` als `_`
  (`local:sp1` → `local_sp1.md`).
- `messenger` (E2, 2026-11-13; optional, erbt über `extends`): die Figur des Boten „Erbauer von Herdr“, der ein
  bereitliegendes Herdr-Update ins Lager bringt (Spec 04 §16). Muss eine Figur des Themes oder seiner Kette sein
  (`validate`: Fehler sonst); fehlt der Slot in der ganzen Kette, nimmt die Engine `fallback_character`. Im
  Platzhalter-Theme `platzhalter` (die Platzhalter-Figur, keine eigene Grafik); `lager` und `buero` erben ihn. Keine
  echte Person (Name, Aussehen) ohne deren Einverständnis; der angezeigte Name kommt aus den Texten der Oberfläche,
  nicht von der Figur. Der Build trägt ihn ins Manifest (Theme-Eintrag).
- `extra_name`: Name überzähliger Agenten (mehr Agenten als Bewohner, Spec 03 §4) je Sprache, `{n}` zählt je
  Projekt; Standard „Agent {n}“ (`pure/assign.js` nimmt ihn als Argument, `assets.extraName(n)`).
- `lines`: Begrüßung und Bestätigungs-Sätze für Figuren ohne eigene (§2), je Sprache.
- Oberfläche: Panels werden aus Flächen und Rändern gezeichnet (`colors`, `border_px`). `font_px` ist die
  Entwurfsgröße der Pixelschrift. `backdrop`: Farbe hinter der Welt und hinter ganzzahlig eingepassten Bildern
  der Dialogansicht, letzter Ersatz des Dialog-Hintergrunds (Standard Schwarz). Schriften (TTF/OTF) liegen in
  `fonts/`; der Build kopiert die Schriften aller Themes in einen Ordner (`build/fonts/<name>.<hash>.<endung>`, also
  keine Kollision gleichnamiger Dateien) und von dort in den Mod. `ui.font`/`ui.title_font` sind Familiennamen wie
  in der Datei.
- `dialog`: `bg` Ersatz-Hintergrund der Dialogansicht (§4); `box` und `bubble` optional ein Rahmen für Eingabebox und
  Sprechblase: Bild mit festen Ecken und Rändern `border` = [links, oben, rechts, unten] in zp (neun Teile; Ränder
  und Mitte werden wiederholt). Ohne Rahmen zeichnet die Engine Box und Blase aus `ui.colors` und `border_px`.
- `title`: optional ein Titelbild für das Startmenü (M2). Ersatz: ein Dialog-Hintergrund aus dem nächsten Theme der
  Kette, das eins hat: je Theme `title`, dann `dialog.bg`, dann `dialog_bg` der Startkarte (eigene vor geerbten,
  `pure/theme.js titleOf`); ohne jedes Bild `backdrop`.
- Töne: Schlüssel siehe Spec 04 §17 (MP3 mono 44,1 kHz, unter 2 s). Fehlende Schlüssel bleiben stumm, `null` schaltet
  einen geerbten Ton ab. Musik: Wiedergabelisten `day`, `night` (Pfade relativ zum Theme), `volume` 0 bis 1.
  E4: `lager` liefert alle Schlüssel als `sounds/<schlüssel mit _ statt .>.mp3`, selbst erzeugt mit
  `tools/clankshirelib/mksfx.py` (`python3 tools/clankshirelib/mksfx.py` erzeugt sie neu, byte-gleich); `buero` erbt sie.
  `day` spielt in den Phasen Morgen, Tag und Abend, `night` in der Nacht; mehrere Stücke laufen der Reihe nach und
  wiederholen sich; eine leere Liste heißt Stille. Musik läuft in einem eigenen `mpv`, also jedes Format und jede
  Länge, die `mpv` kann. `volume` multipliziert die Einstellung „Lautstärke Musik“. Musiklisten sind leer; eigene
  Stücke legt der Nutzer ab (`content/themes/lager/music/LIESMICH.md`), mit Eintrag in `CREDITS.md`.
- `spritemaker`, `proplib`: Erzeuger-Skripte des Themes (§11), für Werkzeuge, nicht für die Engine.
- `daynight` (E1, Spec 04 §15): `hours` (Beginn der Phasen Morgen, Tag, Abend, Nacht in Stunden, Bruchteile erlaubt),
  `night_tint` (Nachtfarbe: Nachtfassung der Karten beim Build, §7, und die dunkle Fläche über der Welt), `dusk_tint`
  (Fläche der Abendfärbung). Optional, mit Standard der Engine: `night_dim` (Deckkraft der dunklen Fläche bei voller
  Nacht, 0,25), `dusk_alpha` (Deckkraft der Abendfläche auf ihrem Höhepunkt, 0,22), `glow_alpha` (Deckkraft der
  Lichtschein-Bilder bei voller Nacht, 0,55). Objekt, mischt Schlüssel für Schlüssel über `extends`.
- `weather` (E1): `kinds` die Wetterarten, die das Theme zeigt (`clear`, `rain`, `fog`, `snow`; `clear` zeichnet
  nichts); `layers` je Art ein Bild (Pfad relativ zum Theme, erbt über `extends` samt Ordner wie `title`): ein
  waagerechter Streifen aus `frames` quadratischen, nahtlos kachelbaren Zellen (Breite = `frames` × Höhe). Ohne
  `drift` wechseln die Bilder mit `fps` (höchstens 8, der Animations-Takt; Regen, Schnee); mit `drift` (je Bild ein
  Paar `[dx, dy]` in zp je Sekunde) ist jedes Bild eine eigene Fläche, alle liegen übereinander und wandern in Schritten
  von 1/`fps` s (Nebel). Durchsichtigkeit steckt im Bild. `lager` liefert schlichte Striche und Punkte aus
  `tools/clankshirelib/weatherart.py` (`content/themes/lager/weather/`), `buero` erbt sie und zeigt nur `clear`.
  `validate`: Datei vorhanden und lesbar, Breite = `frames` × Höhe, `frames` ganze Zahl ab 1, `fps` über 0 bis 8,
  `drift` so viele Paare wie `frames`, `kinds` nur bekannte Arten (Fehler); unbekannte Art in `layers`: Warnung.
- `view.min_tiles` (W1, G3-Spieltest 2026-11-12): wie nah der Laufblick kommt. So viele Kacheln müssen mindestens in die
  Fensterbreite passen; die Engine nimmt die größte gebaute Stufe N, bei der das noch gilt (Spec 02 §2). Ganze Zahl
  ab 8, Standard 24, erbt über `extends` (Objekt, mischt Schlüssel für Schlüssel). Kleiner = näher (größere Figuren).
  Es zählt das Theme, das die Welt zeigt (auch auf geerbten Karten). `client.json` `"n"` und das Einstellungsmenü gehen
  vor. `lager` setzt 19: das Fenster des Nutzers ist 1895 Gerätepixel breit (Kachel 32 zp), 1895 / (32 · 3) = 19,7,
  also N = 3; mit 20 bliebe es bei N = 2. `validate` meldet einen Wert unter 8 oder keine ganze Zahl als Fehler,
  unbekannte Schlüssel in `view` als Warnung; der Build trägt `view` ins Manifest (§7, Theme-Eintrag).

## §6 Zustandsdateien (keine Quellen, vom Mod geschrieben)
Liegen in `<App-Home>/data/clankshire/state/`. Der Mod darf nur unter dem App-Home schreiben. Geschrieben wird über
`<name>.tmp` und `mv`; fehlt eine Datei oder ist sie kaputt, gelten die Standardwerte (`host/store.js`).
| Datei | Inhalt | Geteilt mit Mitspielern |
|---|---|---|
| `client.json` | Spielername, eigene Figur (`char`), **Standard-Theme (`theme`)**, Sprache (`lang`: `en` Standard, `de`), Vergrößerung (`n`: `"auto"`, 2, 3), `animations` (`"on"` immer, `"hidden"` Standard: anhalten nur, wenn das Fenster nicht sichtbar ist und seit 30 s nichts geschah, `false` aus; `true` oder fehlend = `"hidden"`, das frühere `false` bleibt „aus“; Spec 02 §5, N1), `sit_after_s` (Standard 10, 0 = nie), `movement` (`free` Standard, `corner`, `snap`, `grid`), `free_drift_after_s` (Standard 5, 0 = kein Hingleiten) und `free_drift_s` (Standard 10): Hingleiten in `free` (Spec 02 §6), Lautstärke, Tasten, Filter-Vorlagen, Tag/Nacht (`daynight`, Standard an), Wetter (`weather`: `real`, `random` Standard, `off`) mit Ort (`weather_place`), `shared_core`, Startmenü beim Start (`start_menu`, Standard an), zuletzt gewähltes Projekt (`last_project`) und Theme einer zuletzt gewählten freien Karte (`last_theme`, gilt nur für den Lauf, ist nicht das Standard-Theme) für „Continue“ (M2); zum Testen `scale` und `scale_via` (`shot`\|`client`) und `weather_url` (E1: Adresse für beide Anfragen des echten Wetters statt Open-Meteo; `tools/e2e.py` setzt eine Adresse, an der nichts antwortet, damit kein Test den echten Dienst fragt) | nein |
| `world.json` | je Projekt: Karte, Theme, Bewohner | später über den Dienst (Spec 05) |
| `positions.json` | `{ "format": 1, "last": <karte> \| null, "maps": { <karte>: [x, y, dir] \| [x, y, dir, px, py] } }`: letzte Position je Karte, `last` = Karte beim Start; in `free` zusätzlich die freie Stelle `px, py` in Zeichenpixeln (`x, y` = Kachel unter dem Fußpunkt) | nein |
| `dump.json` | Zustands-Dump für Tests (Spec 02 §11) | nein |

`world.json`:
```json
{ "format": 1,
  "projects": { "shared:sp3": { "name": "Teichner", "map": "lager", "theme": "lager", "residents": null } } }
```
Der Projektschlüssel ist in Spec 05 §2 festgelegt (`<realm>:<space-id ohne Rechner-Präfix>`).
Seit C2 trägt das System `projects` jeden Space selbst ein: `"auto": true` heißt „nie eingerichtet“ (Thema und Karte
gelten nicht, `residents` schon; Spec 04 §11), `"gone": <ms>` heißt „Space verschwunden seit“, nach 30 Tagen fällt der
Eintrag weg. Geschrieben wird `world.json` nur über `store.updateWorld(fn)` (`host/store.js`), das Änderungen
nacheinander auf den Stand der Datei anwendet; danach wird `world.worldFile` erneuert.
**Welches Theme die Welt zeigt** (`src/themes.js`, `pure/theme.js pickTheme`): `world.json projects.<key>.theme`,
sonst `client.json theme`, sonst `world.json default_theme` (nur ältere Dateien), sonst das Standard-Theme der Inhalte
(`content/defaults.json`, im Manifest `default_theme`), sonst das Basis-Theme. Eine unbekannte Kennung wird
übersprungen und als Fehler im Dump gezeigt. Kartenkennungen bleiben über Themes gleich: `positions.json` lädt
weiter; nennt `last` eine Karte, die das Theme nicht hat, startet die Welt auf dessen `map_template`.

## §7 Build-Ergebnis: `build/`
`tools/clankshire build` schreibt alles nach `build/` und `tools/clankshire install` kopiert es nach
`<App-Home>/data/clankshire/build/` (Schriften zusätzlich nach `mods/clankshire/fonts/`, alte Dateien in der Instanz
entfernt, Unterordner wie `manifest/` eingeschlossen). Der Mod liest nur `build/manifest.json`, die dort genannten
Theme-Dateien und die in ihnen genannten Dateien.
- **Manifest in Teilen (T5):** `build/manifest.json` ist ein **Index**: alle Felder des Manifests außer `themes`,
  an dessen Stelle `"theme_files": { "<id>": "manifest/<id>.<hash8>.json" }`. Jede Theme-Datei enthält genau den
  Eintrag `themes.<id>` (kompakt, UTF-8, eine Zeile mit Zeilenende); der Hash im Namen ist der Inhalts-Hash wie bei
  den Bildern, so heißt „Index byte-gleich“ weiter „Bau gleich“ (`tools/e2e.py` `install_current` vergleicht nur
  `manifest.json`). Alte Theme-Dateien räumt der Build weg. Alle Leser bekommen das zusammengesetzte Objekt (wie im
  Beispiel unten, `themes` an der Stelle von `theme_files`): Python `clankshirelib/manifest.py load_built(build_dir)`,
  Mod `pure/manifest.js assemble(index, readTheme)` über `host/assets.js loadManifest()`. Fehlt eine Theme-Datei
  oder ist sie kaputt, nennt die Fehlermeldung die Datei. **Übergang:** ein altes Manifest mit `themes` (ohne
  `theme_files`, Bau vor T5) lesen beide Lader unverändert.
- **Größe je Datei:** Der Mod liest jede Datei mit `readTextFile`, das höchstens 1 MiB liefert und Größeres still
  abschneidet (`herdr.d.ts`, App 0.1.15; T4). Der Build bricht deshalb ab, wenn der Index oder eine Theme-Datei
  größer als 1 MiB würde (`MOD_READ_LIMIT`; Meldung mit Datei und Größe), und warnt ab 75 % der Grenze je Datei.
  `tools/clankshire build` nennt jede Manifest-Datei mit Größe und Anteil an der Grenze. Stand T5: Index 610 Bytes,
  `buero` 386 KB, `lager` 332 KB, `platzhalter` 13 KB.
- **Vergrößerung:** jede Bilddatei der Welt für jede Stufe N aus `--scales` (Standard `2,3`), Punktabtastung.
  Dateinamen tragen einen Inhalts-Hash: `sheet@2x.ab12cd34.png`.
- **Bilder der Dialogansicht** (Dialog-Hintergründe, Rahmen, Titelbild): je Faktor k von 1 bis K, K = der Faktor,
  mit dem das Bild 3840 × 2160 Gerätepixel füllt, mindestens die größte Stufe N, höchstens 16. **Nahansichten** samt
  Sprite-Ersatz (T3, Entscheidung des Nutzers 2026-11-12): K = der kleinste Faktor, mit dem sie die Höhe 2160 deckt
  (sie wird unten abgeschnitten), höchstens so breit wie 3840, mindestens N, höchstens 16 (512 × 672: 1 bis 4, damit
  sie auf 4K im Faktor 4 eines 960 × 540-Hintergrunds steht; `formats.closeup_factors`). Gebacken werden nur die
  Slots, die die Dialogansicht benutzt (§12); die übrigen Slots einer Nahansicht prüft `validate` weiter, im Manifest
  stehen sie als Liste `unbaked`. Die Dialogansicht zeichnet **Hintergrund und Nahansicht im selben Faktor k** (Wunsch des Nutzers,
  #39; `pure/theme.js`): k bestimmt der Hintergrund, der größte Faktor, bei dem er je Achse höchstens 12,5 %
  über die Fläche hinausragt (dann mittig beschnitten; sonst passt er ganz hinein, mittig, Rand `backdrop`). Grund für
  die Toleranz: das Fenster ist kleiner als der Monitor (Leiste, App-Rahmen; bei 1920 × 1080 etwa 1895 × 1023
  Gerätepixel), ein 960 × 540-Hintergrund fiele sonst auf k = 1. Die Nahansicht mit demselben k, oben ausgerichtet
  (kleiner Rand über dem Kopf), unten von der Fläche bzw. hinter der Eingabebox abgeschnitten, waagerecht nach dem
  Layout. Ohne Hintergrundbild (nur `backdrop`) bestimmt die Nahansicht k: größter Faktor, mit dem sie ganz
  hineinpasst; reicht nicht einmal 1, wird mittig beschnitten. Nie ein nicht ganzzahliger Faktor, nie Glättung.
- **Figur:** ein kanonisches Sheet: gleichmäßiges Raster, eine Zeile je vorhandener Kombination aus Slot und
  Richtung (gespiegelte eingeschlossen), Spalten = Frames. Dazu Porträt und Nahansicht (je Slot ein Streifen der
  Frames). Gezeichnet wird über ein Clip-Fenster (Weg A, S1 bestätigt); Einzelbilder je Frame braucht es nicht.
- **Karte:** `ground`, `front` und die Nachtfassungen in Kacheln von höchstens 1024 Gerätepixeln Kantenlänge (S1).
  Nachtfassung ohne eigene Bilder: Tagbild mit `night_tint` des Themes multipliziert, aus dem die Karte stammt, an
  Lichtquellen aufgehellt. Dazu Lichtschein-Bilder je Radius, eine Minikarte (ein Bild, Faktor so, dass die längere
  Seite höchstens 480 Zeichenpixel hat), Props vergrößert, Dialog-Hintergründe der Karte und ihrer Bereiche.
- **Wetter (E1):** jedes Bild aus `weather.layers` einmal unter seinem Theme gebacken (`build/themes/<theme>/weather/`)
  und für jede Stufe N vergrößert wie Props; im Manifest steht `weather.layers.<art>` als `{ size: [zelle, zelle],
  frames, fps, drift?, files: { N: Pfad } }`, `kinds` unverändert. Arten ohne Bild fehlen in `layers`.
- Jedes Paket wird einmal gebacken, unter dem Theme, aus dem es stammt (`build/themes/<theme>/characters/<cid>/…`,
  `…/maps/<mid>/…`, `…/dialog/…`); erbende Themes verweisen auf dieselben Dateien.
- **Das zusammengesetzte Manifest** (so liefern es die Lader; auf der Platte steht `themes` in den Theme-Dateien
  und der Index trägt statt dessen `"theme_files": { "lager": "manifest/lager.25fd264e.json", … }`):
```json
{ "format": 1, "built": "2026-11-11T12:00:00Z", "scales": [2, 3],
  "base_theme": "platzhalter", "default_theme": "lager",
  "fonts": ["fonts/PixelifySans-Variable.9ba86cd0.ttf"],
  "themes": { "lager": {
      "id": "lager", "name": { "en": "…", "de": "…" }, "extends": "platzhalter", "chain": ["lager", "platzhalter"],
      "cast": [], "leader": "edda", "messenger": "platzhalter", "fallback_character": "platzhalter", "player_character": "du",
      "map_template": "lager", "activity_places": {}, "activity_words": {}, "extra_name": {}, "lines": {}, "ui": {},
      "daynight": {}, "weather": { "kinds": [], "layers": { "rain": { "size": [128, 128], "frames": 4, "fps": 8,
                                                              "files": { "2": "themes/lager/weather/rain@2x.….png" } } } },
      "view": { "min_tiles": 19 },
      "dialog": { "bg": { "size": [320, 180], "files": { "1": "themes/platzhalter/dialog/bg@1x.e8b180f4.png", "2": "…" } },
                  "box": null, "bubble": null },
      "title": null, "sounds": {}, "music": {}, "fonts": ["fonts/…"],
      "from": { "cast": "lager", "dialog.bg": "platzhalter", "characters.platzhalter": "platzhalter", "maps.testfeld": "platzhalter" },
      "characters": { "mira": {
          "name": "Mira", "role": { "en": "Scout", "de": "Späherin" }, "tag_color": "#6fae5a", "lines": {},
          "from": "lager", "persona": "themes/lager/characters/mira/persona.md",
          "sprite": { "cell": [32, 48], "anchor": [16, 46], "head_top": 5, "cols": 4, "rows": 9,
                      "sheets": { "2": "themes/platzhalter/characters/platzhalter/sheet@2x.ab12cd34.png", "3": "…" },
                      "anims": { "walk": { "down": { "row": 3, "frames": 4, "fps": 8, "loop": true } } } },
          "sprite_from": "platzhalter/platzhalter", "fallback": true,
          "portrait": { "size": [32, 48], "files": { "2": "…", "3": "…" } },
          "closeup": { "size": [96, 128], "source": "closeup", "form": "images", "from": "lager",
                       "anims": { "dialog.idle": { "frames": 1, "fps": 1, "loop": true, "files": { "1": "…", "2": "…" } } },
                       "unbaked": ["dialog.happy", "…"] } } },
      "maps": { "lager": { "name": {}, "from": "lager", "tile": 32, "size": [60, 34], "collision": ["…"], "collision_px": 32,
          "spawns": {}, "places": [], "portals": [], "points": {}, "residents": [], "homes": {}, "lights": [],
          "chunks": { "2": { "ground": [ { "file": "…", "x": 0, "y": 0, "w": 512, "h": 512 } ],
                             "front": [], "night_ground": [], "night_front": [] } },
          "props": [ { "id": "feuer", "at_px": [960, 590], "anchor": [16, 30], "size": [32, 32], "frames": 4, "fps": 6,
                       "files": { "2": "…" }, "light": {} } ],
          "mini": { "file": "…", "scale": 0.25 }, "glows": { "4": { "2": "…" } },
          "dialog_bg": { "size": [320, 180], "files": {} },
          "areas": [ { "id": "feuer", "name": {}, "rect": [28, 11, 7, 5], "dialog_bg": { "size": [320, 180], "files": {} } } ] } } } } }
```
  Alle Pfade sind relativ zu `build/`. Jedes Theme steht vollständig aufgelöst im Manifest (eigene und geerbte
  Teile); `from` nennt je Teil das Theme, aus dem es kommt (Dump `theme_info.parts`): das nächste Theme der Kette, das
  den Schlüssel hat (ein leeres Objekt zählt nicht); bei Objekten, die sich mischen, zusätzlich jeder Schlüssel darin,
  der aus einem anderen Theme kommt (`"ui.colors.dim": "platzhalter"`). Jede Datei, die das Manifest nennt, liegt nach
  jedem Build in `build/`, auch wenn Teile aus dem Cache kommen. Texte stehen wie in den
  Quellen (Text oder je Sprache); der Mod wählt die Sprache. `anims` enthält nur vorhandene Slots; die Ersatzkette
  (§3) wendet der Mod an. `collision` steht immer als Zeilen (ein PNG wird umgesetzt), `collision_px` immer
  (ohne den Schlüssel in `map.json`: `tile`). `head_top` ist die oberste deckende Pixelzeile des ersten `idle`-Bildes (für Schild und
  Blase). `x, y, w, h` der Kacheln sind Zeichenpixel. Eine Figur ohne eigenes Sprite trägt das Sprite der
  Platzhalter-Figur des Themes (`fallback: true`, `sprite_from`) und deren Nahansicht-Ersatz.
- **Laden im Mod** (`host/assets.js`): `useTheme(id)` stellt um; `map`, `character`, `lines`, `ack`, `extraName`,
  `activityWord`, `dialogBackground(map, tile)`, `closeup(char)`, `closeupSlot`, `dialogFrame`, `title`, `parts`
  antworten für dieses Theme in der Sprache der Oberfläche.

## §8 Befehle von `tools/clankshire`
Ein Python-Einstieg ohne Abhängigkeiten. Jeder Unterbefehl ist ein Modul `tools/clankshirelib/cmd_<name>.py` mit
`register(subparsers)` und wird automatisch gefunden. So können Pakete Befehle ergänzen, ohne dieselbe Datei zu ändern.
| Befehl | Wirkung | Paket |
|---|---|---|
| `validate [pfad]` | prüft alle Themes (§9), Ausgabe eine Zeile je Meldung mit Datei, Feld, Fehler und Abhilfe (nach „→“), Rückgabe 1 bei Fehlern; mit Pfad (z. B. `content/themes/<id>`) nur Meldungen zu diesem Ordner, Fehler anderswo werden gezählt und geben ebenfalls Rückgabe 1; ein Pfad, den es nicht gibt oder der nicht unter `content/` liegt, ist ein Fehler | A1, T1 |
| `build [--scales 2,3] [--frames] [--out build] [--force]` | backt alle Themes (§7) | A1, T1 |
| `install [--home <pfad> \| --real] [--dry-run]` | kopiert `mod/`, `layouts/`, `build/` ins App-Home und trägt `keys/clankshire.json` in dessen `keys.json` ein. Ohne `--home` das der Dev-Instanz. Das echte Home nur mit `--real` (nur mit Freigabe des Nutzers): sichert jede ersetzte oder entfernte Datei vorher nach `<home>/clankshire-backup/<Datum>-<Zeit>/`, `keys.json` nach `keys.json.clankshire-backup-<Datum>-<Zeit>`, und legt `~/.local/bin/clankshire` an (Startskript für `tools/clankshire`); vom Programm erzeugte `jsconfig.json`/`*.d.ts` im Mod-Ordner bleiben. Eine unlesbare `keys.json` bleibt unverändert (Warnung, Rückgabe 1). `--dry-run` listet jede Schreibung samt Sicherungen und schreibt nichts. `--real` und `--home` zusammen werden abgewiesen. Eine Installation von vor der Umbenennung (Mod-ID `castle`) wird vorher umgezogen: `data/castle/` wird `data/clankshire/`, `mods/castle/`, `layouts/castle.json`, die `castle`-Einträge der `keys.json` und mit `--real` `~/.local/bin/castle` (nur das alte Startskript) werden entfernt | A1, A4, C4 |
| `preview character\|map <id> -o <png> [--theme <id>] [--night] [--figures] [--collision] [--areas]` | Vorschau-PNG für Menschen (Figur mit Nahansicht-Slots; Karte mit Bereichen der Dialogansicht); ohne `--theme` das Standard-Theme, sonst das erste Theme mit dieser Kennung | A1, T1 |
| `doctor [--home <pfad> \| --real]` | prüft Werkzeuge, App-Version gegen `plan/FACTS.md`, Installation, Tasten, Hook und Inhalte, eine Zeile je Punkt, Rückgabe 1 bei Fehlern; `--real` liest das echte Home nur | A1, C4 |
| `hooks install\|uninstall\|status` | Claude-Code-Hook | B2 |
| `dispatch --char <id\|next> --task <text> [--title] [--space] [--cwd] [--mode normal\|plan\|accept-edits] [--model] [--outlive-parent] [--json] [--dry-run]`, `roster [--space] [--json]`, `leader start\|status\|stop [--space] [--cwd] [--model] [--dispatch-model] [--task] [--ensure] [--json] [--dry-run]` | Agenten als Figur starten (Spec 03 §9), Besetzung mit Zustand auflisten (`free` in der Reihenfolge von `--char next`), Leitung des Projekts (höchstens eine) starten, prüfen, beenden; schreiben `<App-Home>/data/clankshire/tools.json` (`{ clankshire, python }`, nicht bei `--dry-run`), damit der Mod die Leitung über `leader start --ensure` startet | C1 |
| `keys install\|uninstall\|status [--home <pfad> \| --real] [--dry-run]` | Tasten aus `keys/clankshire.json` in `keys.json` ein- oder austragen (Spec 03 §11), fremde Einträge bleiben, jede Änderung mit Sicherung `keys.json.clankshire-backup-<Datum>-<Zeit>`, zweiter Lauf ändert nichts; `uninstall` stellt die Sicherung byte-gleich wieder her, wenn die Datei seit `install` unverändert ist; `status` Rückgabe 0 nur bei vollständigem Eintrag | C4 |
| `character new\|import\|inspect\|list\|remove\|assign` | Figuren verwalten | D1 |
| `map new\|list\|assign\|check` | Karten verwalten | D2 |
| `stats` | Statistik aus dem Ereignisprotokoll | E3 |
| `remote setup\|up\|down\|status\|serve\|local` | Mehrspieler-Verbindung, Dienst, Nur-lokal | F2 |

Kein Gerüst-Befehl für Themes: Vorlage ist das Platzhalter-Theme, Anleitung `docs/themes.md`.

## §9 Prüfregeln (`validate`)
Jede Meldung nennt Datei und Feld, was fehlt oder falsch ist, und wo es hilft, wie man es behebt (nach „→“). Ein
Problem eines geerbten Teils wird einmal gemeldet, beim Theme, aus dem es kommt.
- Alle Dateien: JSON lesbar, `format` = 1, Kennung gleich Ordnername, Pflichtfelder vorhanden. Texte je Sprache:
  Objekt nur mit `en`/`de` (andere Sprachen: Warnung), `en` Pflicht (Fehler), fehlendes `de`: Warnung. Alte
  Ordner `content/characters/`, `content/maps/`: Fehler mit Hinweis auf die Theme-Ordner.
- Themes: genau ein Basis-Theme; `extends` zeigt auf ein vorhandenes Theme ohne Kreis (ist die Kette kaputt, steht
  nur dieser Fehler da, keine Folgefehler der aufgelösten Prüfung); `CREDITS.md` vorhanden (Fehler), jede Bild-, Ton-
  und Schriftdatei darin genannt (sonst Warnung): Pfad oder Dateiname als eigenes Wort (nicht als Ende eines anderen
  Pfads) oder ein Ordner darüber als eigener Eintrag (in Backticks, als ganze Tabellenzelle oder als erstes Wort einer
  Zeile oder eines Listenpunkts; ein Ordner am Anfang eines anderen Pfads oder mitten in einem Satz zählt nicht; in Backticks mit `*` ein Muster); Basis-Theme vollständig (§5);
  `content/defaults.json` nennt ein vorhandenes Theme.
- Theme, aufgelöst über die Kette: Besetzung, Anführerin, Platzhalter-Figur (mit Sprite), Spielerfigur und Startkarte
  existieren; jede Tätigkeit hat eine Ortsart; `activity_words` je Sprache (fehlende Wörter je Sprache und unbekannte
  Tätigkeiten: Warnung);
  `extra_name` mit `{n}` (sonst Warnung); `lines` (wie bei Figuren); Farben; `font_px`, `border_px`; Schriften:
  Familienname aus `ui.font`/`ui.title_font` steht in einer Datei in `fonts/` des Themes oder seiner Eltern (sonst
  Warnung). Eigene Dateien aus `theme.json` vorhanden und lesbar; Rahmen mit vier Rändern, die eine Mitte lassen;
  Töne: MP3/WAV lesbar, Länge über 2 s Warnung, ab 15 s Fehler, nicht mono 44,1 kHz Warnung.
- Figur: `name`; `tag_color` ist eine Farbe; `persona`, `portrait` vorhanden wenn genannt; `persona.md` enthält die
  feste Bestätigungs-Regel (sonst Warnung); `lines` je Sprache mit `greeting` (Satz) und `ack` (Liste kurzer Sätze),
  `en` Pflicht; `closeup` lesbar, alle Bilder gleich groß, Zellen im Bild, `dialog.idle` vorhanden, unbekannte
  Slots Warnung; Sprite: Sheet vorhanden, jede genannte Zelle liegt im Bild, `anchor` in der Zelle, `idle`
  vorhanden, `use` ohne Kreis. Warnung (kein Fehler) für fehlende Slots und für das alte `greeting`.
- Karte: Bildgrößen = `size × tile`; `collision_px` (wenn da) ist eine ganze Zahl ≥ 1, die `tile` teilt;
  `collision` hat `size[1]·k` Zeilen mit je `size[0]·k` Zeichen (k = `tile / collision_px`, ohne den Schlüssel 1);
  jeder Spawn, Arbeitsplatz, Stammplatz, Spazierpunkt und jedes Portal ist begehbar und jeder Arbeitsplatz von
  `spawns.default` aus erreichbar, beides auf dem Kachelgitter, das die Engine aus den Zellen ableitet (Fußkasten
  auf dem Ankerpunkt, Spec 02 §6); Warnung bei k > 1, wenn zwischen zwei benachbarten freien Kacheln gesperrte Zellen
  im Weg des Fußkastens liegen (eine dünne Wand nahe der Kachelgrenze: Figuren auf dem Gitter liefen hindurch); Portale zeigen auf vorhandene Karten (auch geerbte) und Spawns; jeder Innenraum hat ein Portal zurück;
  Bewohner existieren als Figuren des Themes; `dialog_bg` lesbar; `areas` mit eindeutiger `id`, `rect` innerhalb
  der Karte und lesbarem `dialog_bg`; `lights[]` mit `at` und `radius` > 0, `props[].light` mit `radius` > 0, `dx`/`dy`
  Zahlen, `color` eine Farbe; `props[].at_px` ist [x, y].

## §10 Entwicklungs-Inhalte (A1, umgebaut mit T1)
- **`content/themes/platzhalter`** (Basis-Theme): Figur `platzhalter` (einzige Figur mit Sprite, erzeugt vom
  Spritemaker `retro` (§11) mit dem neutralen Aussehen der früheren Figur `du`; Slots `idle`, `walk` (vier
  Richtungen), `work`, `work.forge`, `work.table`, `sit`, `need`, `wonder`, `cheer`), Karte `testfeld` (20 × 12,
  schlichte Farbflächen, per Skript: je ein Ort jeder Art, ein Innenraum `haus`, ein Tor), neutrale Farben,
  Dialog-Hintergrund `dialog/bg.png` (`placeholders.py`), Sätze (`lines`) und Tätigkeitswörter auf Englisch und
  Deutsch, `extra_name` „Agent {n}“.
- **`content/themes/lager`** (`extends: platzhalter`): Figuren mit verschiedenen `tag_color`, Rollen und `persona.md`
  nach der Vorlage unten; die aus `cast` mit `lines` auf Englisch und Deutsch, `du` (Spielerfigur, nicht in `cast`,
  spricht nicht) ohne eigene `lines` (Ersatz: die des Themes). `anselm` ohne `sprite` (Platzhalter-Figur, Nahansicht
  aus dem vergrößerten Sprite). Seit T2 (2026-11-12) erzeugte Bilder der Bildgenerator-Sitzung (Herkunft in
  `CREDITS.md`): 19 Figuren (`edda freya henrike ilse kaja liv mei mira nadia ottilie runa selma bruno till gerold jun
  kofi lars rafael`) mit eigenem Laufblatt (Zellen 32 × 32) und Nahansicht in der Form „ein Bild je Slot“ (512 × 672:
  `dialog.idle`, `dialog.think`, seit P2 `dialog.talk` (Mund offen und `neutral.png` im Wechsel, 6 Bilder/s) und die 26
  vorgemerkten Gefühle aus §3; gebacken nur `dialog.idle`, `dialog.talk` und `dialog.think`, T3); `du` mit eigenem
  Laufblatt (32 × 32, seit P2 mit Slot `sit` in Zeile 4), ohne
  Nahansicht. Standbild und Raster kommen in echten Inhalten nicht mehr vor; beide Formen prüfen die Werkzeug- und
  Unit-Tests (`tests/tools/test_themes.py`, `tests/unit/theme.test.mjs`). Karte `lager` (60 × 34 Kacheln,
  `maps/lager/make.py` aus der Bibliothek `camp`): alle acht Ortsarten, ein Tor, zwei betretbare Zelte
  (`zelt_kommando` mit `command` und eigenem Dialog-Hintergrund, `zelt_schlaf` mit `bed` ohne), `dialog_bg` draußen,
  Bereich `feuer` um das Lagerfeuer. Karte `lager2` (T2, 64 × 36, erzeugt, 22 Innenräume, Dialog-Hintergründe je
  Bereich, alle 19 Figuren als `residents` mit `homes`). Standardkarte (`map_template`) ist seit N1 (Nutzer,
  2026-11-12) `lager2`; Tests, die Koordinaten von `lager` brauchen, wählen die Karte ausdrücklich (`positions.json`,
  für die Bewohner eines Projekts `world.json projects.<key>.map`). Schriften, Farben,
  `extra_name` „Mercenary {n}“/„Söldner {n}“, Tag und Nacht. Dialog-Hintergrund für Orte ohne eigenen und die
  Platzhalter-Figur erbt es vom Basis-Theme. Töne bringt E4 (`sounds`, `music` leer).
- `content/defaults.json`: Standard-Theme `lager`.
- **Persona-Vorlage** (`persona.md`): „Wer du bist“ (zwei Sätze), „Ton“ (drei Stichpunkte), „Regeln“ mit zwei festen
  Sätzen: „Die Rolle färbt nur den Ton der Antworten. Code, Commits, Dateien und Gründlichkeit bleiben davon
  unberührt.“ und „Jede Antwort beginnt mit einem kurzen Satz, der den Auftrag bestätigt, in der Sprache des
  Nutzers.“

## §11 Spritemaker und Requisiten-Bibliotheken (austauschbarer Stil)
- **Spritemaker:** `tools/spritemakers/<name>/make.py --look <look.json> --out <figurenordner>` schreibt
  `sheet.png` und gibt das `sprite`-Objekt (§2) als JSON aus. `tools/spritemakers/<name>/LOOK.md` beschreibt,
  welche Felder er versteht. `look.json` ist stil-neutral: `skin`, `build`, `hair_style`, `hair_color`,
  `facial_hair`, `glasses`, `eye_color`, `top`, `top_color`, `bottom`, `bottom_color`, `shoes_color`, `cape`,
  `hood`, `hat`, `notes` (freier Text). Unbekannte Felder werden ignoriert. Erster Spritemaker: `retro`
  (der vorhandene Generator `tools/chibi_retro/chibi.py`).
- **Requisiten-Bibliothek:** `tools/proplibs/<name>/` stellt Bodenmaler und benannte Requisiten bereit
  (Vertrag wie in `drafts/v2/BRIEF.md`, Abschnitt „Prop contract“). Erste Bibliothek: `camp` (aus `tools/camp_own/`).
  Karten-Skripte (`content/themes/<id>/maps/<mid>/make.py`) setzen Requisiten mit `tools/clankshirelib/mapkit.py`.
- Welche Bibliotheken gelten, steht im Theme: `"spritemaker": "retro"`, `"proplib": "camp"`.

## §12 Oberfläche der Dialogansicht (`ui.dialog` in `theme.json`; B3, Mockup des Nutzers 2026-11-11)
Die Dialogansicht (Spec 04 §5) zeichnet zwei Panels im Stil eines Terminal-Panels: das Antwort-Panel links oben (Titel
im oberen Rahmen: Name des Agenten) und das Eingabe-Panel unten über die ganze Breite (Titel aus den Texten der
Oberfläche, „Reply“/„Antwort“). Ihr Aussehen kommt aus dem optionalen Block `ui.dialog`; er mischt sich wie `ui`
Schlüssel für Schlüssel mit dem Eltern-Theme (§1). Ohne ihn sehen die Panels aus wie die übrige Oberfläche.
```json
"ui": { "dialog": {
  "font": "JetBrainsMono Nerd Font", "text_px": 14, "title_px": 11, "hint_px": 10,
  "line_px": 1, "radius_px": 4, "fill_alpha": 0.95,
  "shadow_px": 5, "shadow_alpha": 0.6, "float_px": 1, "float_ms": 2000,
  "colors": { "panel": "#0a0b0e", "panel_border": "#eee8e6", "text": "#eee8e6", "dim": "#6e6466", "accent": "#d94f57" } } }
```
| Schlüssel | Bedeutung | Ersatz |
|---|---|---|
| `font` | Familienname der Schrift der Panels wie in der Datei (in `fonts/` eines Themes der Kette) | `ui.font` |
| `text_px` | Textgröße in logischen Pixeln (wie eine Terminal-Schrift, unabhängig von N) | `ui.font_px` in Zeichenpixeln × N |
| `title_px` | Titel im oberen Rahmen (fett), logische Pixel | `ui.font_px` in Zeichenpixeln × N |
| `hint_px` | Hinweise: „▼ weiter“, Zustand der letzten Aktion, „Enter senden · Strg+Q zurück“; logische Pixel | `ui.font_px` in Zeichenpixeln × N |
| `line_px` | Breite der Linie, 0 = keine | `ui.border_px` |
| `radius_px` | Eckenradius | 0 |
| `fill_alpha` | Deckung der Fläche, 0 bis 1 | 1 |
| `shadow_px` | harter Schatten ohne Weichzeichnung: Versatz nach rechts und unten, 0 = keiner | 0 |
| `shadow_alpha` | Deckung des Schattens, 0 bis 1 | 0,6 |
| `float_px` | sanftes Schweben: höchste Auslenkung nach oben, 0 = keines | 0 |
| `float_ms` | Dauer eines Auf und Ab in ms (ab 100) | 2000 |
| `colors` | `#rrggbb` über `ui.colors`: `panel` (Fläche, Titelplatte), `panel_border` (Linie), `text`, `dim`, `accent` (Prompt `❯`, Auswahl), `shadow` | `ui.colors`, `shadow` Schwarz |
- **Schriftgrößen** (`text_px`, `title_px`, `hint_px`) sind logische Pixel wie eine Terminal-Schrift (W1, G3-Spieltest
  2026-11-12: „the text in the dialog view is way too big“): Gerätepixel = Wert × Anzeige-Skalierung × App-Zoom, die
  Skript-Länge ist also der Wert selbst; nicht gerundet, unabhängig von N. Was am Text hängt, folgt aus der Textgröße:
  Zeilenhöhe, Innenabstände, Spalten und Zeilen der Seiten des Antwort-Panels, Breite des Prompts. Bei Skalierung
  1,25 ergeben 14 / 11 / 10 also 17,5 / 13,75 / 12,5 Gerätepixel (vorher × N: 28 / 22 / 20 bei N = 2).
  Fehlt ein Schlüssel (oder der ganze Block), gilt `ui.font_px` in seiner eigenen Einheit, also Zeichenpixel × N wie die
  Pixelschrift von Hinweisen, Namensschildern und Menüs (`platzhalter`, `font_px` 8: 16 Gerätepixel bei N = 2, 24 bei
  N = 3); so sehen die Panels ohne `ui.dialog` aus wie die übrige Oberfläche (Review W1).
- **Übrige Längen** (`line_px`, `radius_px`, `shadow_px`, `float_px`, der Rand der Panels) sind Zeichenpixel wie überall
  in der Oberfläche (Spec 02 §2: `a(n)` = n × N Gerätepixel, ganzzahlig gerundet): bei N = 2 Linie 2, Radius 8,
  Schatten 10 und Schweben 2 Gerätepixel. Der Dump zeigt `layout.font_scale` (Skalierung × Zoom) und die Größen in
  Gerätepixeln (`ts`, `title_size`, `hint_size`).
- **Schweben** in ganzen Gerätepixeln: Auslenkung `round(float_px·N · (1 − cos 2πt/float_ms) / 2)`, über den
  gemeinsamen Animations-Takt (Spec 02 §5, ein Neuzeichnen je Pixelschritt, 2 · float_px · N je Periode), nicht über
  `.loop` (ein `.loop` zeichnet das Fenster in jedem Bild neu und risse die Ruhe, Spec 02 §13). Der Schatten bleibt
  stehen; mit „Animationen aus“ steht alles.
- Ein Rahmenbild (`dialog.bubble` für das Antwort-Panel, `dialog.box` für das Eingabe-Panel, §5) ersetzt Fläche und
  Linie; Titel, Schatten und Schweben kommen weiter aus `ui.dialog`.
- **Slots der Nahansicht, die die Ansicht benutzt** (eine Liste: `tools/clankshirelib/formats.py` `DIALOG_SLOTS`, gewählt
  in `ui/dialog.js` `slotOf`): `dialog.talk` (neuer Satz in der Blase), `dialog.think` (der Agent arbeitet), sonst
  `dialog.idle`. Nur diese backt der Build (§7); fehlt einer, gilt `dialog.idle` (`pure/theme.js` `closeupSlot`). Die
  vorgemerkten Gefühle `dialog.<gefühl>` bleiben Quellbilder im Theme und stehen im Manifest unter `unbaked`, bis ein
  Paket sie in die Liste aufnimmt.
- `validate` prüft die Schlüssel von `ui.dialog` noch nicht (offen, Werkzeug von T1); die Engine nimmt für fehlende oder
  ungültige Werte den Ersatz.
