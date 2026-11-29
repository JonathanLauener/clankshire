# E3 Stufen und Chronik

**Modell:** Sonnet · **Braucht:** G4, B2 · **Instanz:** `INST=e3` · **Gleichzeitig erlaubt mit:** E1, E2

## Stand 2026-11-13 (vom Orchestrator, geht dem Rest vor, wo er widerspricht)
Seit dieser Auftrag geschrieben wurde, sind abgenommen: I1, T1–T5, W1/W2, B1–B4, K1, M1, M2, N1, C1–C4, F1.
- **Themes:** `lager`, `buero` (`extends: lager`, nur Wetter `clear`), `platzhalter`. Werte über `pure/theme.js` lesen
  (Vererbung), nie ein Theme fest annehmen. Das Manifest ist seit T5 ein Index plus je Theme eine Datei: im Mod über
  `host/assets.js loadManifest` (`pure/manifest.js assemble`), in Python über `manifest.load_built`, nie
  `build/manifest.json` selbst lesen.
- **Einstellungen gibt es schon (C4, `ui/settings.js`, Spec 04 §14):** Abschnitt World mit `daynight` (client.json,
  Standard an), `weather` (`real`/`random`/`off`, Standard `random`), `weather_place` (Text), `life` (Standard an);
  Abschnitt Sound mit `sounds_on`, `sounds_volume` (80), `music_on`, `music_volume` (60). Die Tabelle `LATER` in
  `ui/settings.js` zeigt „wirkt mit einem späteren Paket“: dein Paket nimmt dort nur seine eigenen Schlüssel heraus.
  Neue Schalter (z. B. Stufen anzeigen) kommen in denselben Abschnitt, Texte in `strings/en.js` und `de.js`.
- **Andere Figuren:** Mitspieler aus F1 (`fig.remote`, `fig.peer`, `fig.away`) und Testfiguren (`fig.test`,
  `debug:spawn`, `systems/wander.js`) gehören nicht dir: überspringen. „Folge mir“ (C1) und das Geleit nach dem
  Losschicken laufen über `world.goalOverride` (`systems/agents.js`, Kopfzeilen); eine Figur mit Override nicht
  umlenken. Mehrere Projekte (C2): jede Karte hat eigene Figuren und Plätze; die Übersicht (C3, `M`) hält die Welt an.
- **Meldungen:** lesbare Störungen über `alerts.js` (`raise`/`clear`, C4), nicht nur `world.errors`.
- **Tests:** App-Tests nur über den gesperrten Runner, den dir der Orchestrator nennt (er wählt den Arbeitsbereich,
  `WS` setzt er). Nie `FOCUS=1`, nie Fenster des Nutzers anfassen. Leistung immer mit inaktivem Testfenster messen
  (ein aktives zeichnet 60 statt etwa 26 Bilder/s, C4): Muster `inactive_window` in `tests/e2e/test_settings_c4.py`,
  Spieler-Nachgleiten mit `free_drift_after_s: 0` aus. Szenarien in `tests/fixtures/` (`crowd`, `residents`, `done`…).
- **E3 im Besonderen:** Das Protokoll liegt unter `CLANKSHIRE_STATE_DIR` (Standard `~/.local/state/clankshire`, siehe
  `hooks/clankshire-hook.sh`). In Tests und in der Dev-Instanz immer einen Ordner unter `.dev/<inst>/` oder einem
  Temp-Ordner setzen; das echte `~/.local/state/clankshire` nie lesen oder schreiben. `pure/stats.js` gibt es schon:
  zuerst lesen und darauf aufbauen. Der Hook ist B2; eine Änderung dort klein halten, `tests/tools/test_hook*.py`
  anpassen und melden. Mitspieler (F1) zählen nicht doppelt: Blockade-Ereignisse schreibt nur der Client mit
  `shared_core` gleich `self` oder im lokalen Realm.

## Auftrag
In Clankshire sammeln Figuren Erfahrung für erledigte Arbeit, steigen Stufen auf, und eine Chronik zeigt, was
jede Figur und jedes Projekt geleistet hat, auch wie lange Figuren auf den Nutzer warten mussten. Du baust die
Auswertung des Ereignisprotokolls, das der Hook schreibt, den Stufenaufstieg in der Welt und das Chronik-Panel.

## Lies zuerst
- `plan/specs/04-bedienung.md` §13, §3 (Stufe im Schild). `plan/specs/03-herdr.md` §5 (Ereignisprotokoll).
- `plan/specs/02-engine.md` §8, §9. `plan/specs/05-mehrspieler.md` §3, §6 (wo die Statistik später liegt).
- `mod/clankshire/src/pure/stats.js` (Kopfzeile), `hooks/clankshire-hook.sh`, `docs/hook.md`.

## Dir gehören
`tools/clankshirelib/cmd_stats.py`, `tools/clankshirelib/statslib.py`, `mod/clankshire/src/systems/stats.js`,
`mod/clankshire/src/ui/chronicle.js`, `tests/tools/test_stats*.py`, `tests/unit/stats.test.mjs`,
`tests/e2e/test_stats*.py`. In `registry.js`, `ui/tag.js` (Stufe), `strings/en.js` und `strings/de.js` (gleiche Schlüssel) die Einträge. Braucht der
Hook ein zusätzliches Feld im Protokoll (Figur, Projekt): als kleinste Änderung in `hooks/clankshire-hook.sh`
ergänzen, Tests dort anpassen und melden.

## Was zu bauen ist
1. **Auswertung `statslib.py`:** liest `~/.local/state/clankshire/events.jsonl` fortlaufend (merkt sich die
   Leseposition), ordnet Ereignisse Figuren und Projekten zu (Label `clankshire.char` und Space des Terminals zum
   Zeitpunkt des Ereignisses; die Zuordnung Terminal zu Figur hält sie in einer kleinen Tabelle fest), rechnet
   Punkte nach Spec 04 §13, Runden, Arbeitszeit (Zeit zwischen `prompt`/`tool` und `stop`), Wartezeit auf den
   Nutzer. Ergebnis: `stats.json` in `~/.local/state/clankshire/` mit Summen je Figur und Projekt für heute,
   7 Tage, gesamt. Verträgt kaputte Zeilen und ein gekürztes Protokoll.
   Wartezeit braucht den Zustand `blocked`: Der Mod schreibt dafür Beginn und Ende jeder Blockade als Ereignis
   in dasselbe Protokoll (nur der Client mit `shared_core` gleich `self` oder im lokalen Realm, damit nichts
   doppelt gezählt wird).
2. **`tools/clankshire stats [--range today|7d|all] [--json] [--update]`:** aktualisiert und zeigt die Tabelle.
3. **System `stats`:** ruft die Auswertung regelmäßig auf (höchstens alle 30 s und nach jedem `agent.turn`),
   liest `stats.json`, hält Stufe je Figur in `world`, erkennt Aufstiege: Hinweis „Mira ist jetzt Stufe 4“,
   Ton `levelup`, 3 s Slot `cheer`. Stufe klein neben dem Namen im Schild.
4. **Chronik** als Panel nach Spec 04 §13 mit beiden Reitern und Zeitraumwahl.
5. Schalter in den Einstellungen: Stufen anzeigen an/aus.

## Abnahme
- `python3 -m unittest discover -s tests/tools -p 'test_stats*'` grün: Punkte je Regel, Deckel von 20
  Werkzeugwechseln je Runde, Arbeitszeit über Mitternacht, Zeiträume, kaputte Zeile, zweimaliges Einlesen zählt
  nichts doppelt, Stufenformel an den Grenzen (gleich wie `pure/stats.js`).
- `node --test tests/unit/` grün.
- `INST=e3 python3 tools/e2e.py stats` grün: vorbereitetes Protokoll ergibt erwartete Stufen im Dump; ein
  weiteres Ereignis löst genau einen Aufstiegs-Hinweis aus; Chronik zeigt die erwarteten Zeilen; Neustart löst
  keinen erneuten Hinweis aus.
- Live-Test im Bericht: echte Claude-Sitzung mit Hook, eine Runde: `tools/clankshire stats --update` zeigt eine
  Runde und Punkte für die zugeteilte Figur.

## Stolperfallen
- Ein Schreiber: Das Protokoll schreiben der Hook und genau ein Client. Die Auswertung schreibt nur `stats.json`.
- Der Mod darf nur unter dem App-Home schreiben; die Auswertung läuft deshalb als `tools/clankshire stats` über `exec`.
- Im Mehrspieler liegt die Statistik später beim Dienst auf dem Server: Lies sie nur über eine Funktion in
  `host/store.js`, damit Paket F1 die Quelle tauschen kann.
- Aufstieg nie rückwirkend melden: beim Start die vorhandenen Stufen still übernehmen.
