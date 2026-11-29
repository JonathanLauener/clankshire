# N1 Nacharbeit nach den Antworten des Nutzers (2026-11-12)

**Modell:** Opus · **Braucht:** M2 · **Instanz:** `INST=n1` (Arbeitsbereich 10: `WS=10`) · **Issue:** #49

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Der Nutzer hat am Morgen nach dem MVP-Lauf
mehrere offene Fragen beantwortet. Du setzt vier kleine Punkte um.

## Lies zuerst
- `plan/specs/01-inhalte.md` §6 (Zeile `client.json`, `positions.json`), §10 (Theme `lager`), §12 (`ui.dialog`);
  `plan/specs/02-engine.md` §5 (Fenster verborgen/inaktiv), §13 (Leistung); `plan/specs/04-bedienung.md` §5
  (Dialogansicht), §14 (Einstellungen).
- `content/themes/lager/theme.json` (`map_template`), `mod/clankshire/main.js` (Animations-Takt, `appWindow()`),
  `mod/clankshire/src/ui/dialog.js` (Aufteilung Antwort-Panel / Nahansicht, um Zeile 790), `src/ui/settings.js` (Zeile
  „Animations“), `src/player.js` (Sprung beim Kartenwechsel, `markJump`).
- Bild ansehen ist hier erlaubt: `drafts/dialog-mockup/dialog_mockup.png` (vom Nutzer freigegebenes Mockup) und
  deine eigenen Bildschirmfotos der Dialogansicht.

## Dir gehören
`content/themes/lager/theme.json` (nur `map_template`), `mod/clankshire/main.js` (Animations-Takt), `src/ui/dialog.js`
(nur die Aufteilung der Breite), `src/ui/settings.js` (nur die Zeile der Animationen), `src/player.js` (nur der
Sprung), `src/strings/en.js` und `de.js` (neue Texte), Tests, die wegen der neuen Standardkarte angepasst werden
müssen, neue Tests `tests/e2e/test_n1*.py`, `plan/specs/01-inhalte.md` §10, `plan/specs/02-engine.md` §13,
`docs/themes.md` falls betroffen.

## Was zu bauen ist
1. **Standardkarte `lager2`:** Im Theme `lager` wird `map_template` zu `lager2`. Tests, die heute stillschweigend auf
   `lager` stehen und Koordinaten dieser Karte voraussetzen, wählen ihre Karte ausdrücklich (`e.fresh(map=...)`
   oder `positions.json`), statt sich auf die Standardkarte zu verlassen. Danach sind alle Tests grün; kein Test wird
   abgeschwächt. Spec 01 §10 nachziehen.
2. **Antwort-Panel 50 % wie im Mockup:** Das Antwort-Panel oben links nimmt heute etwa 40 % der Fensterbreite ein,
   weil es vor der Nahansicht endet. Im Mockup ist es etwa halb so breit wie das Fenster. Stell es auf 50 % der Breite
   (Rand und Abstände wie bisher); die Nahansicht bleibt rechts, ganzzahlig im Faktor des Hintergrunds, oben bündig,
   unten abgeschnitten (#39). Überlappen Panel und Nahansicht, liegt das Panel vorne (wie im Mockup). Prüfe mit
   Bildschirmfotos auf `lager2` bei voller und halber Fensterbreite; alle Tests von B3 bleiben grün.
3. **Animierte Requisiten pausieren nur, wenn das Fenster nicht sichtbar ist und nichts passiert:** Wortlaut des
   Nutzers: „Pause only if not visible on screen + idle, otherwise keep alive“, dazu ein Schalter im Menü.
   - Sichtbar und unfokussiert (z. B. auf dem zweiten Bildschirm, während der Nutzer im Terminal tippt): die
     Animationen laufen weiter. Heute halten sie an, sobald das Fenster nicht aktiv ist (`appWindow()?.active`);
     das ändert sich.
   - Nicht sichtbar (anderer Arbeitsbereich, minimiert, Layout nicht gezeigt) **und** seit 30 s keine Eingabe und
     keine Änderung an Agenten: der Animations-Takt hält an (0 Zeichnungen/s). Jede Eingabe, jede Agenten-Änderung
     oder wieder sichtbar: läuft sofort weiter.
   - Finde heraus, was die App über die Sichtbarkeit des Fensters verrät (`research/herdr-app-0.1.14/`, mit `grep`
     in `gpui-kit.d.ts` und `AGENTS.md`; installiert ist 0.1.15). Gibt es kein verlässliches Signal: anhalten, wenn
     das Layout nicht gezeigt wird oder das Fenster minimiert ist, und den Rest als offene Frage melden. Nie raten.
   - Einstellungen: Die Zeile der Animationen bekommt drei Werte „On / Pause when hidden (default) / Off“ (Texte in
     en und de), gespeichert in `client.json` (Feld und Werte in Spec 01 §6 eintragen; der bisherige Wert
     `animations: false` bleibt gültig und bedeutet „Off“).
   - Zeichnungen/s messen und berichten: `lager2` sichtbar und unfokussiert, verborgen und ruhig, verborgen mit
     arbeitendem Agenten. Spec 02 §13 bekommt eine Zeile, dass animierte Karten mit ihrem Animations-Takt zeichnen.
4. **Spielersprung um 1 px (Nacharbeit G2):** Ein Prüfer fand im freien Modus: Taste gehalten in eine Tür, deren
   Ausgang im Innenraum direkt unter dem Spawn liegt; das erste Bild nach dem Kartenwechsel steht 1 px unter dem
   Anker des Spawns (8 von 10 Versuchen). Auf `lager2` ist die Tür inzwischen repariert. Bau die Lage mit einer
   Test-Karte unter `tests/fixtures/` nach. Lässt sie sich nachstellen: beheben und mit einem Test absichern. Sonst
   den Versuch beschreiben und nichts ändern.

## Abnahme
- `WS=10 INST=n1 python3 tools/e2e.py n1` grün (Standardkarte, Panel-Breite, Animations-Takt in allen drei Lagen,
  Schalter in en und de, Sprung falls nachgestellt).
- Danach die ganze Suite zweimal grün (`WS=10 INST=n1 python3 tools/e2e.py`).
- `node --test tests/unit/`, `node --test tests/e2e/*.mjs`, `tools/clankshire validate`, `tools/clankshire build`,
  `python3 -m unittest discover -s tests/tools` grün.

## Stolperfallen
- Die Nahansichten und Figuren selbst nie verändern (Regel des Nutzers): Es geht nur um Anordnung und Takt.
- App-Tests nur hinter der Sperre `.dev/applock.py` und mit `WS=10`; echte Tasten nur bei aktivem Testfenster.
- Fremde Dateien im Arbeitsbaum (Bildgenerator-Werkzeuge einer anderen Sitzung) nicht anfassen.
