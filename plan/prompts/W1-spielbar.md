# W1 Welt spielbar: feine Kollision, näherer Blick, kleinere Dialogschrift (G3, 2026-11-12)

**Modell:** Opus · **Braucht:** K1 · **Instanz:** `INST=w1` (Arbeitsbereich 10: `WS=10`) · **Issue:** #63

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Erster Spieltest G3 (Nutzer, 2026-11-12):
„I can barely walk around on the map because the hitboxes of some items are way too big. The text in the dialog view
is also way too big. The walking view is too big. We need to zoom in a little because the characters and map are
smaller now.“ Kein Mehrspieler, nichts Neues: nur diese drei Mängel.

Ursachen (vom Orchestrator geprüft):
1. **Kollision:** nur ganze Kacheln (32 zp). Ein Huhn (12 × 12) oder Fass (20 × 24) sperrt eine ganze Kachel.
2. **Blick:** `chooseN` (`src/host/units.js`, `MIN_TILES = 24`) wählt auf 1920 Gerätepixeln N = 2 (30 Kacheln breit).
   Figuren in `lager` sind nur 32 × 32 (≈ 26 zp hoch). Gebaut sind N = 2 und 3.
3. **Dialogschrift:** `ui/dialog.js` rechnet `text_px` (lager: 14) mit `px = v * N` in Gerätepixel um: 28 Gerätepixel
   bei N = 2, und mit Punkt 2 würden es 42.

## Was zu bauen ist

### A. Feine Kollision (Format, Engine, Werkzeuge)
- **Format (Spec 01 §4):** neuer Schlüssel `collision_px` in `map.json` (und Innenräumen): Zeichenpixel je
  Kollisionszelle, ganze Zahl ≥ 1, teilt `tile`; fehlt er, gilt `tile` (heutiges Verhalten, alle Karten bleiben gültig).
  Mit k = tile / collision_px hat `collision` `size[1]·k` Zeilen zu je `size[0]·k` Zeichen (PNG: 1 Pixel je Zelle).
- **Gitter (`pure/grid.js`):** `makeGrid(rows, k = 1)` liefert wie bisher das Kachelgitter `free(x, y)` für
  Wegsuche, Plätze, Grid-/Ecken-Modus und Agenten, dazu die feinen Zellen (`cell`, `cellFree(cx, cy)` o. ä.).
  **Regel:** eine Kachel ist frei, wenn der Fußkasten (`freemove.footBox(tile)`) einer Figur auf dem Anker dieser
  Kachel (unten Mitte, Spec 02 §3) keine gesperrte Zelle überlappt. Bei k = 1 ist das genau die heutige Regel
  (Kachel frei ⇔ Zeichen `.`); prüfe das mit einem Test über alle vorhandenen Karten.
- **Freie Bewegung (`pure/freemove.js`):** Der Fußkasten stößt an feine Zellen, nicht an Kacheln. Kachelbezogene
  Teile (nächster Anker, Fußkachel, Portale, `settleTarget`, `driftTarget`, `nudge` auf Ankerlinien) bleiben auf
  Kacheln. Gleiten an Wänden, Ecken-Korrektur und Ruhepunkt müssen an Zellkanten genauso funktionieren wie heute an
  Kachelkanten. Bei k = 1 unverändertes Verhalten (alle bestehenden Unit- und e2e-Tests grün, keiner abgeschwächt).
- **Zustand (`state.js`, `pure/spots.js`):** Gitter mit k aus `collision_px` bauen.
- **Werkzeuge (`tools/clankshirelib`):** `validate` prüft Maße von `collision` gegen `collision_px`, Teiler-Regel, und
  alle bestehenden Regeln (Spawns, Plätze, Portale frei und erreichbar) auf dem abgeleiteten Kachelgitter mit
  derselben Fußkasten-Regel wie die Engine. `build` trägt `collision_px` ins Manifest (Spec 01 §7). `preview map
  --collision` zeichnet die feinen Zellen. Python- und JS-Regel müssen gleich rechnen (gemeinsamer Test mit einer
  kleinen Fixture-Karte, deren erwartetes Kachelgitter im Test steht).
- **Tests:** Unit (grid, freemove mit k = 4: Figur gleitet an einem 8-zp-Hindernis vorbei, steht direkt daneben,
  bleibt an Zellkante hängen wie an Kachelkante), Werkzeug-Tests, e2e mit einer kleinen Testkarte im Theme
  `platzhalter` (oder einem Fixture-Theme der Tests) mit `collision_px: 8`: die Figur läuft im freien Modus bis auf
  wenige Pixel an ein kleines Hindernis heran, das bei Kachel-Kollision eine ganze Kachel gesperrt hätte.

### B. Näherer Blick (Theme-Schlüssel)
- **Format (Spec 01 §5):** `view.min_tiles` in `theme.json` (ganze Zahl ≥ 8, Standard 24, erbt über `extends`): so
  viele Kacheln müssen mindestens in die Fensterbreite passen. `lager` setzt 20 (1920 Gerätepixel → N = 3, 20 Kacheln).
  Spec 02 §2 nachziehen. `chooseN` bekommt den Wert aus dem Theme der aktuellen Karte; die Überschreibung in
  `client.json` (`n`) und im Einstellungsmenü bleibt vorrangig.
- **Tests:** Unit für `chooseN` mit min_tiles; Werkzeug-Test für validate/build des Schlüssels; e2e: Theme `lager`
  auf 1920 breitem Fenster → N = 3 (oder über einen Test-Wert, falls das Testfenster schmaler ist: rechne N aus
  Fensterbreite und Theme-Wert nach).

### C. Dialogschrift unabhängig von N
- Schriftgrößen der Dialogansicht (`text_px`, `title_px`, `hint_px`) sind **logische Pixel** wie eine
  Terminal-Schrift: Gerätepixel = Wert × Anzeige-Skalierung × App-Zoom, also Skript-Länge = Wert. Sie hängen nicht
  mehr an N. Linien, Radius, Schatten, Schweben und Ränder bleiben Zeichenpixel × N. Spec 01 §12 nachziehen.
- `lager` behält seine Werte (14 / 11 / 10 → bei Skalierung 1,25: 17,5 / 13,75 / 12,5 Gerätepixel statt 28 / 22 / 20).
  Prüfe, dass die Seiten- und Zeilenumbruch-Rechnung des Antwort-Panels (Seiten, Verlauf, Optionen) mit der neuen
  Größe stimmt: mehr Text je Seite, nichts abgeschnitten, nichts überlappt.
- Die übrige Oberfläche (Hinweise, Namensschilder, Menüs) bleibt in Zeichenpixeln × N (Pixelschrift).
- **Tests:** e2e Dialog: Schriftgröße im Dump (oder gemessen) = Wert × Skalierung, unabhängig von `n` 2 und 3;
  bestehende Dialog-Tests grün.

## Lies zuerst
- `plan/specs/01-inhalte.md` §4 (Karte), §5 (Theme), §7 (Build), §9 (Prüfregeln), §12 (`ui.dialog`);
  `plan/specs/02-engine.md` §2 (Einheiten, N), §3, §6 (Gitter), §14.
- `mod/clankshire/src/pure/grid.js`, `pure/freemove.js` (Kopf lesen, dann gezielt), `src/player.js` (Kopf),
  `src/state.js`, `pure/spots.js`, `src/host/units.js`, `mod/clankshire/main.js` um Zeile 565, `src/ui/dialog.js`
  `dialogStyle` und um Zeile 770.
- `tools/clankshirelib/check.py`, `manifest.py`, `mapkit.py`, `preview.py` (nur die Kollisionsstellen).

## Dir gehören
Teil A: `pure/grid.js`, `pure/freemove.js`, `state.js`, `pure/spots.js`, `player.js` und `walk.js` nur soweit
die feinen Zellen es verlangen, `tools/clankshirelib/{check,manifest,mapkit,preview,cmd_preview}.py`, Spec 01 §4/§7/§9,
Spec 02 §6, neue Tests (`tests/unit/*`, `tests/tools/*`, `tests/e2e/test_w1_collision.py`, Fixture-Karte).
Teil B und C: `src/host/units.js`, `mod/clankshire/main.js` (nur die N-Wahl), `src/themes.js`/`pure/theme.js` (Schlüssel
lesen und erben), `src/ui/dialog.js` (nur Schriftgrößen), `content/themes/lager/theme.json` (nur `view`),
`content/themes/platzhalter/theme.json` falls nötig, Spec 01 §5/§12, Spec 02 §2, `docs/themes.md`,
neue Tests (`tests/e2e/test_w1_view.py`, Unit).
Nicht anfassen: Karten- und Bilddateien in `content/` (die Kollision von `lager2` liefert die Bildgenerator-Sitzung),
Figuren, Nahansichten.

## Abnahme
- `node --test tests/unit/` grün; `python3 -m unittest discover -s tests/tools` grün; `tools/clankshire validate` und
  `tools/clankshire build` grün.
- App-Tests hinter der Sperre (`.dev/applock.py`): `WS=10 INST=w1 FOCUS=1 python3 tools/e2e.py w1 walk dialog
  theme`, danach die ganze Suite.
