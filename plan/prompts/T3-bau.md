# T3 Bau schlanker, Installation behält Akkorde

**Modell:** Opus · **Braucht:** M2 · **Instanz:** `INST=t3` (Arbeitsbereich 10: `WS=10`) · **Issue:** #50

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. `build/` ist mit den Nahansichten des Themes
`lager` von 8,6 MB auf 237 MB gewachsen (19 Figuren × 28 Slots × Faktor 1–3); ein frischer Bau dauert etwa 3 min,
die Werkzeug-Tests etwa 7,5 min. Der Nutzer hat entschieden (2026-11-12): **nur die Slots backen, die die
Dialogansicht benutzt, dafür bis Faktor 4** (4K-Bildschirme ohne Rand). Dazu zwei Punkte an `tools/clankshire install`.

## Lies zuerst
- `plan/specs/01-inhalte.md` §0, §10, §12 (Nahansicht, Slots, Faktoren), `docs/themes.md` (Abschnitt Nahansicht).
- `tools/clankshirelib/manifest.py` (`bake_closeup`, `pic_files`), `tools/clankshirelib/formats.py` (`dialog_factors`,
  `DIALOG_MAX_FACTOR`, `DIALOG_MAX_DEVICE`, `load_closeup`), `tools/clankshirelib/cmd_install.py` (`merge_keys`, Kopieren).
- `mod/clankshire/src/ui/dialog.js` um Zeile 870–885 (welche Slots die Ansicht wählt: `dialog.idle`, `dialog.talk`,
  `dialog.think`), `mod/clankshire/src/host/assets.js` (wie die Nahansicht und ihre Faktoren gelesen werden).
- `mod/clankshire/src/pure/keys.js` (`applyChordsText`, `ownEntry`: die Regel, nach der das Einstellungsmenü M1 Akkorde
  in `keys.json` ändert) und `mod/clankshire/src/host/keysfile.js`.

## Dir gehören
`tools/clankshirelib/*.py`, `tools/clankshire`, `tests/tools/*`, Erwartungen in `tests/e2e/test_theme.py` und
`tests/unit/theme.test.mjs` zur Zahl der gebackenen Slots und Faktoren, `plan/specs/01-inhalte.md` §10/§12,
`docs/themes.md`. Im Mod nur, falls die Engine einen nicht gebackenen Slot heute nicht sauber auf `dialog.idle`
zurückführt (`host/assets.js`): dann genau diese Rückfallregel.

## Was zu bauen ist
1. **Nur benutzte Slots backen:** Eine Liste der Slots, die die Engine für die Nahansicht braucht, steht an einer
   Stelle (heute `dialog.idle`, `dialog.talk`, `dialog.think`; Spec 01 §12). Der Bau schreibt nur diese Slots ins
   Manifest und nach `build/`. Alle übrigen Slots (die Gefühle) bleiben als Quellbilder im Theme, werden weiter von
   `tools/clankshire validate` geprüft und tauchen im Manifest als Liste „nicht gebacken“ auf, damit ein späteres Paket
   sie zuschalten kann. Fehlt ein benutzter Slot (z. B. `dialog.talk`: die neuen Figuren haben ihn noch nicht), gilt
   wie bisher die Rückfallregel der Spec (Ersatz durch `dialog.idle`).
2. **Faktor bis 4:** `DIALOG_MAX_FACTOR` und `DIALOG_MAX_DEVICE` so, dass eine Nahansicht 512 × 672 bei 4K
   (3840 × 2160 Gerätepixel) ohne Rand im Faktor des Hintergrunds steht. Gilt auch für die Dialog-Hintergründe, falls
   die Ansicht dort denselben Faktor braucht (#39: Nahansicht im Faktor des Hintergrunds). Die Engine wählt weiter nur
   Faktoren, die es gibt.
3. **Messen und berichten:** Größe von `build/` vorher/nachher, Dauer eines frischen Baus, Dauer der Werkzeug-Tests.
4. **`tools/clankshire install` behält Akkorde aus dem Menü:** Heute setzt install nur Einträge; ändert der Nutzer im
   Einstellungsmenü einen Akkord (z. B. Terminal schließen von Ctrl+Q auf Ctrl+W), fügt ein späteres install Ctrl+Q
   wieder hinzu. Neu: install liest die Akkorde aus `client.json keys` des Ziel-Homes (`focus`, `close_terminal`,
   `classic`) und wendet dieselbe Regel wie `pure/keys.js applyChordsText` an (nur clankshires Akkord-Einträge ändern,
   alles andere Byte für Byte). Ohne Akkorde in `client.json`: Ergebnis byte-gleich wie heute. Ein Tool-Test prüft,
   dass Menü (über node, wie `tests/unit/keys.test.mjs` es schon für den umgekehrten Fall tut) und install dieselben
   Bytes schreiben.
5. **install schneller:** Ein unverändertes install dauert heute etwa 48 s, weil alles kopiert wird. Vergleiche Größe
   und Änderungszeit (oder Inhalt bei gleicher Größe) und kopiere nur Geändertes; entfernte Dateien werden weiter
   entfernt. Ziel: ein zweites install ohne Änderung unter 5 s. Die Ausgabe „N Dateien kopiert, M entfernt“ bleibt.

## Abnahme
- `python3 -m unittest discover -s tests/tools` grün, `node --test tests/unit/` grün, `tools/clankshire validate` und
  `tools/clankshire build` grün (frisch: `build/` vorher wegräumen, Zeit messen).
- `WS=10 INST=t3 python3 tools/e2e.py theme dialog` grün, danach die ganze Suite einmal grün.
- Zahlen aus Punkt 3 und die Dauer von install (erstes und zweites Mal) im Bericht.

## Stolperfallen
- Die Bilder der Figuren und Nahansichten nie verändern, neu erzeugen oder umrechnen (Regel des Nutzers); es geht nur
  darum, welche davon gebacken werden.
- `.dev/g2` ist die Instanz des Nutzers: nie anfassen. Teste install nur gegen das Home deiner eigenen Instanz.
- App-Tests nur hinter der Sperre `.dev/applock.py` und mit `WS=10`.
- Fremde Dateien im Arbeitsbaum (Bildgenerator-Werkzeuge einer anderen Sitzung) nicht anfassen.
