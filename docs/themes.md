# Themes bauen

Ein **Theme** ist alles, was man in Clankshire sieht und hört, und wer darin mitspielt: Karten und Innenräume,
Hintergründe der Dialogansicht, Figuren mit Sprites, Nahansichten und Porträts, Namen, Rollen, Persona-Texte,
Begrüßungen und Bestätigungs-Sätze, Farben und Schriften der Oberfläche, Töne und Musik. Ein Theme ist ein Ordner
`content/themes/<id>/`. Wer ein neues Theme baut, legt nur Dateien an; am Programm (`mod/`, `tools/`) ändert sich
nichts.

Genauer Vertrag: `plan/specs/01-inhalte.md` (§1 bis §11). Für Agenten gibt es den Projekt-Skill
`.claude/skills/clankshire-theme/` mit derselben Anleitung in Arbeitsschritten.

## Wie Themes zusammenhängen
- Das **Basis-Theme** `platzhalter` hat jedes Teil in schlichter Form: die Platzhalter-Figur, die Testkarte
  `testfeld`, neutrale Farben, einen Dialog-Hintergrund, Sätze auf Englisch und Deutsch. Es ist das einzige Theme
  ohne `extends`.
- Jedes andere Theme nennt mit `"extends": "<id>"` sein Eltern-Theme. Was es nicht selbst hat, kommt von dort (und
  von dessen Eltern bis zum Basis-Theme). Darum lädt ein neues Theme schon mit einer einzigen Datei, und man liefert
  Teil für Teil.
- **Figuren und Karten** gelten je Kennung, als ganzer Ordner: Hat dein Theme `characters/edda/`, gilt deine Edda;
  sonst die geerbte. Eine eigene Karte `lager` ersetzt die geerbte samt ihren Innenräumen.
- **`theme.json`** wird Schlüssel für Schlüssel gemischt: Objekte mischen sich (schreibst du nur
  `"ui": { "colors": { "accent": "#ff0000" } }`, bleiben die übrigen Farben geerbt), Listen und einfache Werte
  ersetzen, `null` heißt „keins“ (`"sounds": { "door": null }` schaltet einen geerbten Ton ab).
- Mitgeliefert: `platzhalter` (Basis) und `lager` (Söldnerlager, erbt von `platzhalter`).

**Welches Theme die Welt zeigt:** ein Projekt mit eigenem Theme (`world.json projects.<key>.theme`), sonst die
Einstellung `theme` in `client.json`, sonst das Standard-Theme der Inhalte (`content/defaults.json`, heute `lager`),
sonst das Basis-Theme. Zum Ausprobieren: `clankshire.debug:set:theme:<id>` (gilt bis zum Neustart der Welt).

## Ordner
```
content/themes/<id>/
  theme.json            Pflicht: format, id, name, extends; der Rest nach Wunsch
  CREDITS.md            Pflicht: Herkunft jeder Bild-, Ton- und Schriftdatei
  characters/<cid>/     character.json, persona.md, sheet.png (oder frames/), closeup.png …, portrait.png
  maps/<mid>/           map.json, ground.png, front.png, props/*.png, dialog_bg.png …, interiors/<iid>/
  dialog/               Ersatz-Hintergrund der Dialogansicht, Rahmen der Panels (Antwort, Eingabe)
  fonts/                TTF- oder OTF-Schriften (frei lizenziert)
  sounds/ music/        Töne (MP3), Musikstücke
  ui/                   z. B. das Titelbild fürs Startmenü
```
Kennungen (`id`, Ordnernamen) bestehen aus `a-z`, `0-9`, `_` und `-` (bis 32 Zeichen). Jede JSON-Datei trägt
`"format": 1`. Erzeuger-Skripte (`make.py`, `placeholders.py`, `look.json`) dürfen im Theme liegen.

**Bilder:** PNG, 8 Bit je Kanal (sicher: `magick in.png PNG32:out.png`), **in Zeichengröße**: 1 Bildpunkt der
Zeichnung = 1 Pixel der Datei. Nie vorvergrößern; der Build vergrößert ganzzahlig und scharf. Harte Kanten,
Transparenz nur ganz oder gar nicht.

**Texte je Sprache:** Was der Nutzer liest (Namen, Rollen, Karten- und Ortsnamen, Theme-Name, Tätigkeitswörter,
Sätze), gibt es auf Englisch und Deutsch: entweder ein Text `"Edda"` (gilt für jede Sprache) oder
`{ "en": "Captain", "de": "Hauptfrau" }`. Englisch ist Standard und Ersatz: Fehlt Deutsch, erscheint Englisch.

## Pflicht und optional
| Stufe | Teile |
|---|---|
| Das Theme lädt | `theme.json` mit `format`, `id` (= Ordnername), `name`, `extends`; `CREDITS.md` |
| Ein eigenes Theme (sonst sieht man das Platzhalter-Theme) | Hauptkarte mit Kollision, Spawns, Orten und Tor; Figuren mit mindestens `idle`; Besetzung (`cast`, `leader`, `player_character`); Namen, Rollen, Persona und `lines` auf Englisch und Deutsch; `activity_words`; Farben |
| Optional | `front.png`, Requisiten, Lichter, Innenräume, weitere Animationen, Nahansicht, Porträts, Dialog-Hintergründe und Bereiche, Rahmen, Titelbild, Schriften, Nachtbilder, Töne, Musik, Tag und Nacht, Wetter, `extra_name` |

## Die Teile im Einzelnen

### theme.json
Wo im Spiel: Name im Startmenü und in der Projektliste; der Rest steuert Besetzung, Orte, Oberfläche, Töne und
Tageszeiten.
```json
{
  "format": 1, "id": "hafen", "name": { "en": "Harbour", "de": "Hafen" },
  "extends": "platzhalter",
  "cast": ["kapitaenin", "lotse"], "leader": "kapitaenin", "player_character": "gast",
  "map_template": "hafen",
  "activity_places": { "code": "forge", "read": "table", "plan": "table", "test": "training",
                       "research": "lookout", "shell": "supply", "delegate": "command", "rest": "campfire" },
  "activity_words": { "en": { "code": "Code", "read": "reading", "plan": "planning", "test": "Tests",
                              "research": "Research", "shell": "Commands", "delegate": "delegating", "rest": "Break" },
                      "de": { "code": "Code", "read": "liest", "plan": "plant", "test": "Tests",
                              "research": "Recherche", "shell": "Befehle", "delegate": "verteilt", "rest": "Pause" } },
  "extra_name": { "en": "Deckhand {n}", "de": "Matrose {n}" },
  "ui": { "colors": { "panel": "#10202a", "panel_border": "#c8b070", "text": "#f0ece0", "dim": "#90a8b8",
                      "accent": "#d04030", "ok": "#60a060", "warn": "#e09030", "backdrop": "#000000" } }
}
```
| Feld | Bedeutung | Wo im Spiel |
|---|---|---|
| `name` | Name des Themes (Text je Sprache), Pflicht | Startmenü, Projektliste |
| `extends` | Eltern-Theme, Pflicht außer im Basis-Theme | – |
| `cast` | Figuren der Besetzung | wer Agenten bekommt |
| `leader` | Anführerin | bekommt nur den Orchestrator-Agenten |
| `fallback_character` | Figur **mit Sprite** | zeigt jede Figur ohne eigenes Sprite und überzählige Agenten |
| `player_character` | Figur des Nutzers | die eigene Figur (`client.json char` geht vor) |
| `map_template` | Startkarte | Karte neuer Projekte, Start nach einem Theme-Wechsel |
| `activity_places` | jede der acht Tätigkeiten → Ortsart | wohin ein Agent zum Arbeiten geht |
| `activity_words` | Wort je Tätigkeit, je Sprache (`{ "en": {…}, "de": {…} }`) oder eine Tabelle `{ "code": "…", … }` für alle Sprachen (gilt auch beim Erben für jede Sprache) | zweite Zeile des Namensschilds („Sortierbot: Recherche“) |
| `extra_name` | Name überzähliger Agenten, `{n}` zählt | „Deckhand 1“, „Deckhand 2“ (Standard „Agent {n}“) |
| `lines` | Begrüßung und Bestätigungen für Figuren ohne eigene | Dialogansicht |
| `ui` | Farben, Schriften, Randbreite | jedes Panel, Schild, HUD |
| `dialog` | `bg` (Ersatz-Hintergrund), `box`, `bubble` (Rahmen) | Dialogansicht |
| `title` | Titelbild | Startmenü |
| `sounds`, `music`, `daynight`, `weather` | unten | Töne, Musik, Tageszeiten, Wetter |
| `view` | `{ "min_tiles": 24 }`: so viele Kacheln passen mindestens in die Fensterbreite (ganze Zahl ab 8, Standard 24) | wie nah der Laufblick kommt |

**Blick (`view.min_tiles`):** Die Engine vergrößert die Welt in ganzen Stufen N (1 Bildpixel = N × N Gerätepixel) und
nimmt die größte gebaute Stufe, bei der noch `min_tiles` Kacheln nebeneinander ins Fenster passen. Kleiner = näher:
kleine Figuren (z. B. 32 × 32) brauchen einen kleineren Wert. Rechnung: Fensterbreite in Gerätepixeln / (Kachel × N)
≥ `min_tiles`. Beispiel `lager` (Kachel 32, Fenster 1895 Gerätepixel): `"view": { "min_tiles": 19 }` ergibt N = 3
(19,7 Kacheln); mit 20 bliebe N = 2. Erbt über `extends`; wer selbst N wählt (`client.json` `"n"`, Einstellungsmenü),
geht vor.

Tätigkeiten der Engine (fest): `code`, `read`, `plan`, `test`, `research`, `shell`, `delegate`, `rest`. Ortsarten der
Engine: `forge`, `table`, `training`, `lookout`, `supply`, `command`, `campfire`, `bed`; eigene sind erlaubt (dann
auch einen Slot `work.<art>` liefern). Hat die Karte keinen Ort der zugeordneten Art, geht die Figur ans
`campfire`, dann an ihren Stammplatz.

### Figur: `characters/<cid>/character.json`
Wo im Spiel: als Figur auf der Karte mit Namensschild in `tag_color`; groß in der Dialogansicht (Nahansicht);
klein in den Hinweisen (Porträt).
```json
{
  "format": 1, "id": "lotse", "name": "Jonas", "role": { "en": "Navigator", "de": "Lotse" },
  "tag_color": "#6fae5a", "persona": "persona.md",
  "lines": { "en": { "greeting": "Where to?", "ack": ["Alright, I'll look into that.", "Plotting a course."] },
             "de": { "greeting": "Wohin?", "ack": ["Gut, ich sehe mir das an.", "Ich setze den Kurs."] } },
  "closeup": "closeup.png",
  "sprite": { "sheet": "sheet.png", "cell": [32, 48], "anchor": [16, 46],
              "directions": ["down", "left", "right", "up"], "mirror": { "left": "right" },
              "anims": { "idle": { "row": 0, "frames": 2, "fps": 2 }, "walk": { "row": 3, "frames": 4, "fps": 8 } } }
}
```
- Pflicht: `id`, `name`. Ohne `sprite` zeigt die Figur die Platzhalter-Figur des Themes.
- **Sprite** (`sprite`): ein Raster aus gleich großen Zellen (`cell` = Breite, Höhe in Zeichenpixeln, bis 256);
  `anchor` = Bodenkontakt (Mitte zwischen den Füßen) in der Zelle, in allen Frames auf demselben Pixel. Kurzform
  `row`/`frames`, ausführlich `cells`, Einzelbilder `frames_dir`, Voreinstellung `"preset": "rpgmaker"`, Teilen mit
  `"use": "<cid>"`: alles in `docs/inhalte.md` („Eine eigene Figur einsetzen“). Größe passend zur Kachel (heute
  Kachel 32, Zelle 32 × 48). Keine Blasen, Ausrufezeichen oder Schilder ins Sprite malen: das zeichnet die Engine.
- **Animations-Slots** (Pflicht nur `idle`, ein Bild genügt; fehlende werden ersetzt):

  | Slot | wann | Ersatz |
  |---|---|---|
  | `idle` | steht | Pflicht |
  | `walk` | geht | `idle` |
  | `work.<ortsart>`, `work` | arbeitet | `work`, dann `idle` |
  | `sit` | ruht (auch die eigene Figur nach 10 s Stillstand) | `idle` |
  | `sleep` | schläft nachts | `sit`, dann `idle` |
  | `need` | braucht eine Bestätigung | `idle` |
  | `wonder` | hat eine Frage | `need`, dann `idle` |
  | `cheer` | ist fertig | `idle` |
  | `talk` | zwei Figuren unterhalten sich in der Welt | `idle` |
- **Name und Rolle** je Sprache (Text oder `{ "en", "de" }`). `tag_color`: `#rrggbb`.
- **Sätze** (`lines`, je Sprache): `greeting` (Begrüßung beim Ansprechen) und `ack`: drei bis sechs kurze
  Bestätigungen (eine Zeile, im Ton der Rolle, ohne Versprechen über das Ergebnis). Eine davon sagt die Figur sofort,
  wenn der Nutzer in der Dialogansicht etwas abschickt; so weiß er, dass er gehen kann. Fehlt etwas, gilt Englisch,
  dann die `lines` des Themes.
- **Porträt** (`portrait`, optional, Größe frei): kleines Bild für Hinweise und Leiste. Fehlt es, nimmt der Build das
  erste `idle`-Bild.
- **Persona** (`persona.md`): wird an den System-Prompt des Agenten angehängt und färbt nur den Ton. Vorlage:
  ```markdown
  # <Name>

  ## Wer du bist
  <Zwei Sätze: wer die Figur ist und was sie in der Gruppe tut.>

  ## Ton
  - <Stichpunkt 1>
  - <Stichpunkt 2>
  - <Stichpunkt 3>

  ## Regeln
  - Die Rolle färbt nur den Ton der Antworten. Code, Commits, Dateien und Gründlichkeit bleiben davon unberührt.
  - Jede Antwort beginnt mit einem kurzen Satz, der den Auftrag bestätigt, in der Sprache des Nutzers.
  ```
  Die beiden Regeln stehen wörtlich in jeder Persona. `validate` prüft nur die Bestätigungs-Regel (Warnung, wenn sie
  fehlt); die Ton-Regel prüft es nicht, sie gehört trotzdem hinein. Eine Datei je Figur; der Agent antwortet in der
  Sprache des Nutzers.

### Nahansicht (`closeup`)
Wo im Spiel: In der Dialogansicht (Taste `E` bei einer Figur) steht nur der Agent groß vor dem Hintergrund, links oben
das Antwort-Panel, unten über die ganze Breite das Eingabe-Panel. Größe und Seitenverhältnis sind frei. Gezeigt wird
die Nahansicht im **selben ganzzahligen Faktor wie der Dialog-Hintergrund** (ein Pixel der Nahansicht ist so groß wie
ein Pixel des Hintergrunds, Issue #39): oben ausgerichtet mit kleinem Rand über dem Kopf, **rechts** mit Abstand zum
Rand, unten abgeschnitten (am Fensterrand, das Eingabe-Panel liegt davor). Links von ihr steht das Antwort-Panel (36 bis
50 % der Breite). Eine sehr breite Nahansicht rückt nach rechts bis an den Rand (und wird dort beschnitten), damit
links mindestens gut ein Drittel des Fensters für das Antwort-Panel bleibt.
Zeichne Nahansichten darum in **derselben Pixeldichte wie die Hintergründe** (Empfehlung 512 × 672 Zeichenpixel zu
Hintergründen von 960 × 540) und den wichtigen Teil (Kopf, Oberkörper) nach oben. Nur ohne Hintergrundbild bestimmt
die Nahansicht den Faktor selbst (größter, mit dem sie ganz hineinpasst). Ohne Hintergrund (durchsichtig), mit der
Palette des Sprites.

Drei Formen:
```json
"closeup": "closeup.png"
```
Ein Standbild.
```json
"closeup": { "sheet": "closeup.png", "cell": [96, 128],
             "anims": { "dialog.idle":  { "row": 0, "frames": 2, "fps": 2 },
                        "dialog.talk":  { "row": 1, "frames": 2, "fps": 6 },
                        "dialog.think": { "row": 2, "frames": 1 } } }
```
Ein Raster wie ein Sprite, nur eine Richtung (`cells` als `[[spalte, zeile], …]`).
```json
"closeup": { "images": { "dialog.idle": "closeup/neutral.png", "dialog.think": "closeup/thinking.png",
                         "dialog.talk": ["closeup/talk0.png", "closeup/talk1.png"] }, "fps": 6 }
```
Ein Bild oder eine Bildliste je Slot (alle gleich groß), passend für Bildsätze aus dem Bildgenerator.

| Slot | wann | Ersatz |
|---|---|---|
| `dialog.idle` | wartet (Pflicht in jeder Nahansicht; das neutrale Bild) | – |
| `dialog.talk` | die Blase zeigt einen neuen Satz (Bestätigung, neue Antwort) | `dialog.idle` |
| `dialog.think` | der Agent arbeitet | `dialog.idle` |
| `dialog.<gefühl>` | vorgemerkt (`happy`, `proud`, `thinking`, `scared` …, Liste in Spec 01 §3), die Engine fragt noch nicht danach; `validate` prüft die Bilder, der Build backt sie nicht (im Manifest unter `unbaked`) | `dialog.idle` |

Ohne `closeup` zeigt die Dialogansicht die `idle`-Bilder des Sprites im selben Faktor (bei einem Hintergrund von
320 × 180 auf 1080p also sechsfach). Große Nahansichten (z. B. 512 × 672) sind erlaubt. Der Build backt nur die Slots,
die die Ansicht benutzt (`dialog.idle`, `dialog.talk`, `dialog.think`), jeden für die Faktoren 1 bis K: K ist der
kleinste Faktor, mit dem die Nahansicht die Höhe von 3840 × 2160 deckt (unten wird sie ohnehin abgeschnitten), nie
breiter als 3840, mindestens 3, höchstens 16; bei 512 × 672 also 1 bis 4 (2048 × 2688). Den Faktor bestimmt allein
der Hintergrund. Fehlt der Nahansicht die Datei für diesen Faktor (ein Hintergrund von 960 × 540 auf 4K braucht 4 und
bekommt ihn, einer von 320 × 180 auf 1080p braucht schon 6), zeigt die Ansicht sie im größten Faktor darunter und
meldet den Widerspruch (Dump `k_mismatch`): Nahansicht und Hintergrund gehören darum in **dieselbe Pixeldichte**.

### Karte: `maps/<mid>/map.json`
Wo im Spiel: die begehbare Welt eines Projekts; Innenräume betritt man über Türen.
```json
{
  "format": 1, "id": "hafen", "name": { "en": "Harbour", "de": "Hafen" },
  "tile": 32, "size": [40, 24],
  "layers": { "ground": "ground.png", "front": "front.png" },
  "collision": ["########################################", "#......................................#", "…"],
  "spawns": { "default": [20, 12, "down"], "tor": [1, 12, "right"] },
  "places": [ { "id": "werkbank", "kind": "forge", "name": { "en": "Workbench", "de": "Werkbank" }, "sign": [8, 5],
                "spots": [ { "at": [8, 6], "face": "up" } ] } ],
  "portals": [ { "at": [0, 12], "kind": "gate" } ],
  "residents": ["kapitaenin", "lotse"],
  "dialog_bg": "dialog_bg.png",
  "areas": [ { "id": "kai", "name": { "en": "On the quay", "de": "Am Kai" }, "rect": [30, 2, 8, 6], "dialog_bg": "dialog_kai.png" } ]
}
```
- `ground.png` (Pflicht) und `front.png` haben **genau** `size[0]·tile × size[1]·tile` Pixel (40 × 24 bei 32 =
  1280 × 768). `front` liegt über den Figuren (Dächer, Baumkronen), sonst durchsichtig.
- `collision`: eine Zeile je Kachelzeile, `.` begehbar, alles andere gesperrt (oder ein PNG mit 1 Pixel je Kachel).
- `spawns`: `default` (Pflicht; Start), `tor` (Ankunft nach einer Reise), weitere für die Rückkehr aus Innenräumen.
- `places`: Orte mit `kind` (Ortsart), `name`, `sign` (Kachel des Ortsschilds) und `spots` (Arbeitsplätze mit
  Blickrichtung `face`, erreichbar von `spawns.default`).
- `portals`: `door` (Tür zu `to` = `<karte>` oder `<karte>/<innenraum>`, Spawn `spawn`), `gate` (öffnet die
  Projektliste).
- `props` (Requisiten, nach Tiefe mit den Figuren sortiert), `lights` und `props[].light` (Licht nachts; `dx`/`dy`
  verschieben die Lichtmitte vom Anker), `points.stroll`, `residents` (wer hier wohnt und Agenten bekommt, in
  Reihenfolge), `homes`: alles in `docs/inhalte.md` („Eine eigene Karte einsetzen“).
- **Innenräume**: `maps/<mid>/interiors/<iid>/map.json`, eigene Bilder und Kollision, Kennung `<mid>/<iid>`, mit einem
  Tür-Portal zurück zur Karte. Eine gehaltene Taste läuft nach jeder Tür weiter: Der Rückkehr-Spawn steht direkt vor
  der Tür, ohne dass die Taste, mit der man den Innenraum verlässt, wieder auf sie führt, und der Spawn im Innenraum
  so, dass die Taste, mit der man die Tür betreten hat, nicht gleich wieder zum Ausgang führt.
- Karten-Skripte setzen Requisiten mit `tools/clankshirelib/mapkit.py` (Beispiel `content/themes/lager/maps/lager/make.py`).

### Dialog-Hintergründe
Wo im Spiel: ganzflächig hinter der Nahansicht in der Dialogansicht, je nachdem, **wo der Spieler steht**.
Reihenfolge:
1. der erste Bereich in `areas` der Karte, dessen Rechteck `rect` = [x, y, Breite, Höhe] (Kacheln) die Kachel des
   Spielers enthält, mit seinem `dialog_bg` (z. B. „am Feuer“);
2. `dialog_bg` der Karte oder des Innenraums (ein Innenraum ohne eigenen nimmt **nicht** den der Außenkarte);
3. `dialog.bg` des Themes (auch geerbt; das Basis-Theme hat immer einen);
4. die Themenfarbe `ui.colors.backdrop`.

Bilder liegen im Ordner der Karte (bzw. `dialog/` für den Theme-Ersatz). Größe frei, Empfehlung **16:9 in derselben
Pixeldichte wie die Nahansichten**: beim Bildgenerator **960 × 540 Zeichenpixel** zu Nahansichten von 512 × 672
(kleinere Sätze wie 320 × 180 zu 96 × 128 gehen genauso). Der Hintergrund bestimmt den Faktor der ganzen Ansicht: der
größte ganzzahlige Faktor, mit dem er je Achse höchstens 12,5 % über das Fenster hinausragt; dann wird er mittig
beschnitten, sonst steht er mittig, der Rand bekommt `backdrop`. Die Toleranz gibt es, weil das Fenster etwas kleiner
als der Bildschirm ist (bei 1920 × 1080 etwa 1895 × 1023 Gerätepixel): 960 × 540 wird dort zweifach gezeigt
(1920 × 1080, ringsum ein schmaler Streifen abgeschnitten). Halte darum die äußeren Ränder (etwa 6 % je Seite) frei von
Wichtigem. Keine Figuren ins Bild, rechte Hälfte ruhig (dort steht der Agent), linke Hälfte ruhig (oben das
Antwort-Panel), unteres Fünftel ruhig (dort liegt das Eingabe-Panel über die ganze Breite).

### Rahmen der Panels (optional)
```json
"dialog": { "box": { "image": "dialog/box.png", "border": [6, 6, 6, 6] },
            "bubble": { "image": "dialog/bubble.png", "border": [4, 4, 4, 4] } }
```
Ein Bild mit festen Ecken; `border` = Breite der Ränder links, oben, rechts, unten in Zeichenpixeln (neun Teile: Ecken
bleiben, Ränder und Mitte werden wiederholt; ein Teil schmaler als 8 Gerätepixel wird gestreckt statt wiederholt).
`bubble` rahmt das Antwort-Panel, `box` das Eingabe-Panel (die Namen stammen aus der ersten Fassung mit Sprechblase).
Gezeigt wird er im Faktor der Dialogansicht (sonst im nächstkleineren gebackenen) und ersetzt Fläche und Linie. Ohne
Rahmen zeichnet die Engine die Panels aus `ui.dialog` (siehe „Oberfläche“). Titel im oberen Rahmen, Schatten und
Schweben kommen in beiden Fällen aus `ui.dialog`; ein Rahmenbild sollte darum zu dessen Farben passen.

### Titelbild (optional)
`"title": "ui/title.png"`: Hintergrund des Startmenüs. Ohne eigenes Titelbild nimmt das Startmenü einen
Dialog-Hintergrund, und zwar aus dem nächsten Theme der Kette: erst die eigenen Bilder (`title`, dann `dialog.bg`, dann
`dialog_bg` der eigenen Startkarte), erst danach geerbte in derselben Reihenfolge; ganz ohne Bild die Farbe `backdrop`.
Ein Theme mit eigener Startkarte und deren `dialog_bg` zeigt also dieses Bild, nicht das des Platzhalter-Themes.

### Oberfläche
| `ui.colors` | wofür |
|---|---|
| `panel` | Fläche der Panels; Platte der Namensschilder und Blasen |
| `panel_border` | Rand der Panels und Knöpfe |
| `text`, `dim` | Haupttext, Nebentext |
| `accent` | Auswahl, Blase `×`, Schild-Streifen ohne `tag_color` |
| `ok`, `warn` | Fortschritt und Blase `✓`; Blase `!` |
| `backdrop` | hinter der Welt und hinter eingepassten Dialog-Bildern |

`ui.font`, `ui.title_font`: Familienname der Schrift wie in der Datei (z. B. `"Pixelify Sans"`), Datei in `fonts/`
(nur frei lizenziert, z. B. SIL OFL). Gleichnamige Dateien verschiedener Themes stören sich nicht.
`ui.font_px`: Entwurfsgröße der Pixelschrift (Schriftgrößen sind Vielfache davon), `ui.border_px`: Randbreite.

**Dialogansicht (`ui.dialog`, optional, Spec 01 §12):** die beiden Panels im Stil eines Terminal-Panels (Titel im
oberen Rahmen wie `╭─ Freya ─╮`). Schriftgrößen (`text_px`, `title_px`, `hint_px`) in logischen Pixeln wie eine
Terminal-Schrift: Sie hängen nicht an N, nur an Anzeige-Skalierung und App-Zoom (`14` bei Skalierung 1,25 sind 17,5
Gerätepixel, bei N = 2 wie bei N = 3). Die übrigen Längen in Zeichenpixeln: Sie wachsen mit der Vergrößerung N wie die
übrige Oberfläche (bei N = 2 ist `"line_px": 1` eine Linie von 2 Gerätepixeln).
```json
"ui": { "dialog": {
  "font": "JetBrainsMono Nerd Font", "text_px": 14, "title_px": 11, "hint_px": 10,
  "line_px": 1, "radius_px": 4, "fill_alpha": 0.95,
  "shadow_px": 5, "shadow_alpha": 0.6, "float_px": 1, "float_ms": 2000,
  "colors": { "panel": "#0a0b0e", "panel_border": "#eee8e6", "text": "#eee8e6", "dim": "#6e6466", "accent": "#d94f57" } } }
```
| Schlüssel | wofür | ohne Angabe |
|---|---|---|
| `font` | Schrift der Panels (Datei in `fonts/`; eine Festbreitenschrift passt am besten) | `ui.font` |
| `text_px`, `title_px`, `hint_px` | Textgröße, Titel im Rahmen, Hinweise („▼ weiter“, „Enter senden · Strg+Q zurück“), logische Pixel | `ui.font_px` in Zeichenpixeln × N, so groß wie die übrige Oberfläche |
| `line_px` | Breite der Linie (0: keine) | `ui.border_px` |
| `radius_px` | Eckenradius | 0 |
| `fill_alpha` | Deckung der Fläche (0 bis 1) | 1 |
| `shadow_px`, `shadow_alpha` | harter Schatten ohne Weichzeichnung: Versatz nach rechts unten (0: keiner), Deckung | 0, 0,6 |
| `float_px`, `float_ms` | sanftes Schweben: Höhe und Dauer eines Auf und Ab (0: keines; mit „Animationen aus“ steht es) | 0, 2000 |
| `colors` | `panel` (Fläche und Titelplatte), `panel_border` (Linie), `text`, `dim` (Hinweise), `accent` (Prompt `❯`, Auswahl), `shadow` (Standard Schwarz) | `ui.colors` |

Das Schweben verschiebt die Panels um ganze Gerätepixel (höchstens `float_px` × N), der Schatten bleibt stehen.

### Töne und Musik
`"sounds": { "<schlüssel>": "sounds/<datei>.mp3" }`, MP3 mono 44,1 kHz, unter 2 s (ab 15 s bricht die App ab).
Schlüssel: `notify.permission`, `notify.question`, `notify.done`, `notify.error`, `ui.open`, `ui.close`, `ui.move`,
`ui.confirm`, `ui.deny`, `door`, `travel`, `levelup`, `dispatch`, `step`. Fehlende Schlüssel bleiben stumm.
WAV wandeln: `mpv x.wav --o=x.mp3 --oac=libmp3lame`.
`"music": { "day": ["music/<datei>"], "night": [], "volume": 0.4 }`: Wiedergabelisten, nahtlos wiederholbar.

### Tag, Nacht, Wetter
`daynight.hours` (Beginn von `dawn`, `day`, `dusk`, `night`), `night_tint`, `dusk_tint`. Ohne eigene Nachtbilder
(`layers.night_ground`, `night_front`) färbt der Build die Tagbilder mit `night_tint` und hellt sie an Lichtern auf.
Optional `night_dim`, `dusk_alpha`, `glow_alpha` (Deckkraft der dunklen Fläche, der Abendfläche, des Lichtscheins;
Spec 01 §5). `weather.kinds`: aus `clear`, `rain`, `fog`, `snow`. `weather.layers`: je Art ein Bild, ein waagerechter
Streifen aus `frames` quadratischen, nahtlos kachelbaren Zellen, mit `fps` (höchstens 8) und für wandernde Flächen
`drift` (je Bild `[dx, dy]` zp je Sekunde), z. B.
`"rain": { "image": "weather/rain.png", "frames": 4, "fps": 8 }`. Schlichte Vorlagen schreibt
`python3 tools/clankshirelib/weatherart.py --out content/themes/<id>/weather`.

### CREDITS.md
Pflicht, eine Datei je Theme. Jede Bild-, Ton- und Schriftdatei kommt vor: Herkunft, Werkzeug oder Modell (mit
Prompt-Kurzform), Lizenz. Nur selbst Erzeugtes oder frei Lizenziertes, nichts aus bestehenden Werken (`CLAUDE.md`
„Eigene Inhalte“). Als genannt gilt eine Datei, wenn
- ihr Pfad (`characters/kapitaenin/closeup.png`) oder ihr Dateiname als eigenes Wort dasteht (nicht als Ende eines
  anderen Pfads: `characters/lotse/closeup.png` nennt nicht `characters/kapitaenin/closeup.png`), oder
- ein Ordner über ihr als **eigener Eintrag** dasteht: in Backticks (`` `maps/hafen/` ``), als ganze Tabellenzelle oder
  als erstes Wort einer Zeile oder eines Listenpunkts.
  Ein Ordner, der nur der Anfang eines anderen Pfads ist oder in einem Satz steht („die Figuren in characters/ …“),
  zählt nicht. Ein Eintrag in Backticks mit `*` ist ein Muster (`` `sounds/*.mp3` ``).
`tools/clankshire validate` warnt für jede Datei, die so nicht genannt ist.

## Beispiel: ein kleines Theme in fünf Schritten
1. Ordner und Kopf:
   ```sh
   mkdir -p content/themes/hafen
   ```
   `content/themes/hafen/theme.json`:
   ```json
   { "format": 1, "id": "hafen", "name": { "en": "Harbour", "de": "Hafen" }, "extends": "platzhalter" }
   ```
   `content/themes/hafen/CREDITS.md`: `# Quellen: Theme hafen` und eine Zeile je Datei. `tools/clankshire validate`
   ist sofort ohne Fehler: alles andere kommt vom Platzhalter-Theme.
2. Farben: `"ui": { "colors": { "panel": "#10202a", "accent": "#d04030" } }` (die übrigen erbt es).
3. Figuren: `characters/kapitaenin/character.json` mit `name`, `role`, `tag_color`, `persona`, `lines`; dazu
   `persona.md` nach der Vorlage. Ohne `sprite` zeigt sie die Platzhalter-Figur; später `sheet.png` und `sprite`.
   Im Theme: `"cast": ["kapitaenin"], "leader": "kapitaenin"`.
4. Karte: `maps/hafen/` mit `map.json` und `ground.png` (genau `size × tile`), in `theme.json`
   `"map_template": "hafen"`. Bis dahin startet das Theme auf `testfeld`.
5. Dialogansicht: `maps/hafen/dialog_bg.png` (16:9) und `"dialog_bg": "dialog_bg.png"` in `map.json`; eine
   Nahansicht `characters/kapitaenin/closeup.png` und `"closeup": "closeup.png"`.

Nach jedem Schritt prüfen (nächster Abschnitt). Vorbild für alles: `content/themes/lager/`.

## Prüfen und ausprobieren
```sh
tools/clankshire validate                               # alle Themes; jede Meldung: Datei, Feld, Fehler → Abhilfe
tools/clankshire validate content/themes/hafen          # nur Meldungen zu diesem Theme (Fehler anderswo: gezählt, Rückgabe 1)
tools/clankshire preview character kapitaenin --theme hafen -o /tmp/k.png   # Slots und Nahansicht
tools/clankshire preview map hafen --theme hafen -o /tmp/h.png --figures --collision --areas
tools/clankshire build                                  # backt alle Themes nach build/
```
In einer eigenen Dev-Instanz ansehen (nie das echte App-Home):
```sh
INST=theme-hafen tools/dev.sh install               # baut und kopiert in .dev/theme-hafen/home
INST=theme-hafen tools/dev.sh start                 # WS=<n> davor: eigener Arbeitsbereich für das Testfenster
INST=theme-hafen tools/dev.sh layout clankshire         # nach erneutem install: erst "layout main", dann "layout clankshire"
INST=theme-hafen tools/dev.sh do clankshire.debug:set:theme:hafen       # Theme umschalten (nach jedem Layoutwechsel neu)
INST=theme-hafen tools/dev.sh do clankshire.debug:set:lang:de           # Texte auf Deutsch (ebenso)
INST=theme-hafen tools/dev.sh do clankshire.debug:tp:20,12,hafen        # Spieler auf Kachel und Karte (erst nach set:theme)
D=.dev/theme-hafen/home/data/clankshire/state/dump.json
INST=theme-hafen tools/dev.sh do clankshire.debug:dump:r1               # r1: frei gewähltes Zeichen, steht im Dump als "req"
until jq -e '.req == "r1"' "$D" >/dev/null 2>&1; do sleep 0.2; done   # der Dump wird kurz nach der Antwort geschrieben
jq '.theme_info, .errors' "$D"
INST=theme-hafen tools/dev.sh stop
```
Zu beachten:
- Jeder Layoutwechsel startet die Welt neu, auch `layout main` → `layout clankshire` nach einem `install`. Was
  `debug:set:…` gesetzt hat (Theme, Sprache), gilt nur für den Lauf: danach wieder setzen, sonst zeigt die Welt das
  Standard-Theme, und ein `tp` auf eine Karte deines Themes scheitert.
- `tools/dev.sh do` antwortet `{"ok": true}`, sobald die App den Befehl angenommen hat, auch wenn er scheitert. Ob er
  gewirkt hat, zeigt erst der Dump: Fehler stehen in `errors` (z. B. `unknown map hafen`, `unknown theme …`).
- Der Dump wird kurz nach der Antwort geschrieben: mit eigenem Zeichen (`debug:dump:<zeichen>`) auf `req` warten
  wie oben, sonst liest man den vorigen Stand.
- Theme je Projekt (`world.json projects.<key>.theme`) ausprobieren: `clankshire.debug:set:project:<key>` setzt das
  aktuelle Projekt für den Lauf (`<key>` wie `local:<space>`), `clankshire.debug:set:project:null` nimmt es wieder weg.
Im Dump zeigt `theme_info`:
- `id`, `chain` (z. B. `["hafen", "platzhalter"]`), `by` (warum dieses Theme: `client`, `project`, `default` …);
- `parts`: woher jedes Teil kommt, z. B. `"characters.kapitaenin": "hafen"` (eigen) oder
  `"maps.testfeld": "platzhalter"` (geerbt). Ein Teil gehört dem nächsten Theme, das den Schlüssel hat (ein leeres
  Objekt wie `"sounds": {}` zählt nicht). Bei Objekten, die sich mischen (`ui`, `activity_words`, `daynight`, `music`
  …), steht zusätzlich jeder Schlüssel darin, der aus einem anderen Theme kommt, z. B. `"ui": "hafen"` und
  `"ui.colors.dim": "platzhalter"`: dann sind nur Teile der Oberfläche eigen;
- `dialog_bg`: welcher Hintergrund an der Kachel des Spielers gilt (`source`: `area`, `map`, `theme` oder `color`,
  dazu `area` und `from`);
- `closeups`: je Figur `source` (`closeup` oder `sprite`), `from`, Größe und Slots;
- `lines`: Begrüßung und Bestätigungen je Figur in der eingestellten Sprache; `extra_name`, `title` (welches Bild das
  Startmenü zeigt und aus welchem Theme).

## Checkliste
- [ ] `theme.json` mit `format`, `id` = Ordnername, `name` (en, de), `extends`; `CREDITS.md`
- [ ] `tools/clankshire validate` ohne Fehler, Warnungen gelesen
- [ ] Farben (`ui.colors`), `text` gut lesbar auf `panel`
- [ ] Hauptkarte: `ground.png` in genau `size × tile`, `collision`, `spawns.default` und `tor`, ein Ort für jede
      Ortsart aus `activity_places`, ein `campfire`, ein `gate`, `points.stroll`; in `map_template` eingetragen
- [ ] jede Figur aus `cast`, `leader`, `player_character` existiert; `fallback_character` hat ein Sprite
- [ ] eigene Figuren: Sprite mit mindestens `idle`, Anker am Fußpunkt; Namen und Rollen auf Englisch und Deutsch
- [ ] jede Figur, die Agenten bekommen soll, in `residents` der Hauptkarte
- [ ] je Figur `persona.md` mit beiden festen Regeln; `lines` auf Englisch und Deutsch (`greeting`, 3–6 `ack`)
- [ ] `activity_words` für alle acht Tätigkeiten, je Sprache; `extra_name` mit `{n}`
- [ ] Orts-, Karten- und Bereichsnamen je Sprache
- [ ] Dialogansicht: `dialog_bg` je Karte und Innenraum, `areas` für besondere Bereiche, Nahansicht je Figur
- [ ] optional: Innenräume, Requisiten, Lichter, Porträts, Rahmen, Titelbild, Schriften, Töne, Musik, Nacht
- [ ] jede Bild-, Ton- und Schriftdatei in `CREDITS.md`; nichts aus bestehenden Werken
- [ ] in einer eigenen Instanz angesehen: `debug:set:theme:<id>`, Dump `theme_info.parts`
