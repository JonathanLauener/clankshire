# M2 Startmenü

**Modell:** Opus · **Braucht:** M1 · **Instanz:** `INST=m2` (Arbeitsbereich 10: `WS=10`)

## Auftrag
Herdr Castle ist eine begehbare Pixel-Welt als Mod der Herdr-App. Der Nutzer will beim Start ein Startmenü (Wortlaut
G2: „When starting herdr there should be a start menu as well where you can select maps / spawn into them if you
connect to an existing session.“; gewählt: „Continue · Choose project / map · Join a friend's session · Settings“).
Du baust es.

## Lies zuerst
- `plan/specs/04-bedienung.md` §11 (Projekte und Reisen), §14; `plan/specs/05-mehrspieler.md` §2 (Projektschlüssel),
  `plan/specs/01-inhalte.md` §0, §6 (`world.json`, `positions.json`, `client.json`); `plan/specs/03-herdr.md` §1.
- `mod/castle/main.js`, `src/host/store.js`, `src/host/assets.js` (Themes), `ui/settings.js` (M1), `ui/pause.js`.

## Dir gehören
`mod/castle/src/ui/start.js` (neu), Einhängepunkte in `main.js` und `registry.js`, `strings/en.js`, `strings/de.js`,
`tests/e2e/test_start*.py`.

## Was zu bauen ist
1. **Wann:** beim ersten Start der Welt nach dem App-Start (nicht bei jedem Wechsel mit `Strg+G` zurück in die
   Welt; dann geht es direkt weiter). Einstellung „Startmenü beim Start“ (Standard an) im Einstellungsmenü.
2. **Bild:** Titel (Name des Standard-Themes, darunter „Herdr Castle“), Hintergrund aus dem Theme (Titelbild, sonst
   ein Dialog-Hintergrund, sonst Themenfarbe), die Welt läuft dahinter nicht los (Takt aus, bis gewählt ist).
3. **Einträge** (Pfeile oder `W`/`S`, `Enter`; `Esc` hier ohne Wirkung außer im Untermenü zurück):
   - **Continue / Fortsetzen** (vorgewählt; `Enter` sofort): letztes Projekt, letzte Karte, letzte Position.
   - **Choose project / map:** Liste der Projekte der laufenden Herdr-Sitzung (jeder Space ein Projekt, mit Zahl der
     Agenten, Theme und Karte; Schlüssel nach Spec 05 §2) und darunter die freien Karten der Themes. Auswahl
     setzt `world.json` (Projekt → Theme, Karte) und lässt den Spieler am Spawn der Karte erscheinen (ohne
     Hereinfliegen). Für ein Projekt ohne Eintrag: Theme und Karte wählen (Standard: Standard-Theme, Startkarte).
   - **Join session / Sitzung beitreten:** sichtbar, aber gesperrt mit dem Hinweis, dass das Beitreten über das Netz
     mit dem Mehrspieler-Teil (F0–F2) kommt.
   - **Settings / Einstellungen:** öffnet das Menü aus M1, zurück ins Startmenü.
   - **Classic view / Klassische Ansicht:** `layout.switch main`.
4. Dump: `panel` mit Art `start`, Einträgen, Auswahl, Liste der Projekte.

## Abnahme
- `WS=10 INST=m2 python3 tools/e2e.py start` grün, danach die ganze Suite zweimal grün (bestehende Tests, die
  direkt in der Welt starten, schalten das Startmenü über `client.json` aus oder wählen „Continue“):
  - Nach App-Start erscheint das Startmenü; `Enter` setzt an letzter Stelle fort; nach `Strg+G` hin und zurück kein
    Startmenü.
  - Projekt wählen (Fake- oder echte Spaces): richtiges Theme, richtige Karte, Spieler am Spawn, `world.json`
    geschrieben; nach Neustart „Continue“ dorthin.
  - Freie Karte wählen; Einstellungen hin und zurück; „Join session“ gesperrt mit Hinweis; Schalter aus: kein
    Startmenü.
- `node --test tests/unit/` und `python3 -m unittest discover -s tests/tools` grün.

## Stolperfallen
- Kein Zeitgeber, solange das Startmenü offen ist (außer Animationen des Hintergrunds aus dem Theme).
- Fremde Dateien im Arbeitsbaum (Bildgenerator-Werkzeuge einer anderen Sitzung) nicht anfassen.
- Beim Wählen eines Projekts `world.projectKey` setzen (heute nur über `debug:set:project`, T1): erst dann wirkt
  `world.json projects.<key>.theme`. `w.worldFile` aktuell halten, `src/themes.js` liest das Theme daraus.
