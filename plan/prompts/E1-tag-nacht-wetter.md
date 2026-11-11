# E1 Tag, Nacht, Wetter

**Modell:** Sonnet · **Braucht:** G4 · **Instanz:** `INST=e1` · **Gleichzeitig erlaubt mit:** E2, E3

## Auftrag
Herdr Castle ist eine begehbare Pixel-Welt als Mod der Herdr-App. Du gibst ihr Tageszeiten nach der echten
Uhrzeit und Wetter: abends wird es dunkel, Feuer und Fackeln leuchten, es regnet, schneit oder ist neblig. Das
Ganze ist Stimmung und darf den Arbeitsalltag nie bremsen: keine Dauerlast, alles abschaltbar.

## Lies zuerst
- `plan/specs/04-bedienung.md` §15, §14. `plan/specs/02-engine.md` §4, §5, §8, §13.
- `plan/specs/01-inhalte.md` §5 (`daynight`, `weather`), §7 (Nachtfassungen, Lichtschein im Manifest).
- `plan/FACTS.md` (Kosten von Deckkraft-Übergängen, Verhalten bei inaktivem Fenster).
- `mod/castle/src/pure/daynight.js`, `src/systems/agents.js` als Muster für ein System (Kopfzeilen).

## Dir gehören
`mod/castle/src/systems/daynight.js`, `systems/weather.js`, `tools/castlelib/weatherart.py` (erzeugt
Wetter-Bilder), `content/themes/lager/weather/`, `tests/e2e/test_daynight*.py`, `test_weather*.py`,
`tests/unit/weather.test.mjs`. In `registry.js`, `ui/hud.js` (Zeichen), `strings/en.js` und `strings/de.js` (gleiche Schlüssel) die Einträge; in
`tools/castlelib/bake.py` nur, falls Wetter-Bilder ins Manifest müssen.

## Was zu bauen ist
1. **System `daynight`:** Phase und Mischwert aus `phaseAt` im Logik-Takt. Nachtfassung der Karten-Kacheln mit
   Deckkraft gleich Mischwert (Übergang über 60 s nativ), Lichtschein-Bilder an `lights` und an Props mit
   `light`, bei Nacht eingeblendet. Abendfärbung als halb durchsichtige Fläche in `dusk_tint`. Figuren nachts
   leicht abgedunkelt (dunkle Fläche in der Ebene über der Welt, nicht je Figur). Ereignis `time.phase` bei Wechsel.
   Innenräume: eigene, konstante Helligkeit. Debug-Befehl `debug:time:<HH:MM>` und `debug:time:real`.
2. **System `weather`:** Zustände `clear`, `rain`, `fog`, `snow` als Ebene über der Welt, bewegt im
   Animations-Takt mit wenigen Bildern (kein Dauer-Neuzeichnen in voller Bildrate). Regen und Schnee: vier
   Frames einer kachelbaren Fläche; Nebel: zwei langsam wandernde halb durchsichtige Flächen. Bilder erzeugt
   `weatherart.py` schlicht und stil-neutral (Striche, Punkte), austauschbar über den Themen-Ordner.
   Quelle laut `client.json`: `real` (freier Wetterdienst ohne Schlüssel, höchstens alle 30 Minuten, Ort aus
   den Einstellungen, bei Fehler stiller Rückfall auf `random`), `random` (Wechsel alle 20 bis 90 Minuten,
   gewichtet), `off`. HUD-Zeichen. Kein Wetter in Innenräumen. Debug-Befehl `debug:weather:<art>`.
3. Beide Systeme achten auf die Schalter in den Einstellungen und auf „Animationen aus“ (dann steht das Wetter
   still, die Helligkeit folgt weiter der Uhr).

## Abnahme
- `node --test tests/unit/` grün (Wetterwahl deterministisch bei festem Startwert, Übersetzung der Wetterdaten).
- `INST=e1 python3 tools/e2e.py daynight weather` grün:
  - `debug:time:23:00`: Dump zeigt Phase Nacht, Mischwert 1, Lichtschein aktiv; `12:00`: Tag, Mischwert 0;
    Grenzen Morgen und Abend mit Zwischenwerten.
  - Innenraum: keine Nacht-Abdunklung, kein Wetter.
  - `debug:weather:rain`: Ebene aktiv, Frame-Zähler steigt im Animations-Takt; mit „Animationen aus“ steht er.
  - Schalter aus: Systeme zeichnen nichts.
  - Wetterdienst nicht erreichbar (Test mit falscher Adresse): kein Fehler in `world.errors`, Rückfall aktiv.
- Leistung im Bericht: Regen bei Nacht mit Szenario `crowd` gegen Spec 02 §13; Nacht ohne Wetter erzeugt keine
  Dauerlast (Zähler `renders` steigt in 5 s Ruhe nicht).

## Stolperfallen
- Es gibt keine Mischmodi und keine runden Verläufe: Dunkelheit ist eine Nachtkopie oder eine halb
  durchsichtige Fläche, Lichtschein ein fertiges Bild.
- `.loop()` schwingt hin und her und taugt nicht für fallenden Regen. Frames im gemeinsamen Takt weiterschalten.
- Deckkraft auf einem Behälter wirkt je Kind einzeln: überlappende Kinder scheinen durch.
- Netzabfragen nie im Render und nie öfter als alle 30 Minuten.
