# E2 Eigenleben der Figuren

**Modell:** Sonnet · **Braucht:** G4 · **Instanz:** `INST=e2` · **Gleichzeitig erlaubt mit:** E1, E3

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
- **E2 im Besonderen:** Den Einhängepunkt für Ziele gibt es seit C1: `world.goalOverride(world, fig, goal, env)`.
  Nutze ihn (oder einen gleichwertigen zweiten), statt `systems/agents.js` umzubauen; jede Änderung dort melden.
  `systems/wander.js` sind Testfiguren, nicht Eigenleben. Ein Agent mit Arbeit, im Dialog, im Geleit oder „folgt“
  hat Vorrang. „Willkommen am Tor“: Tore kennt C2 (`travel.js`, Torbereich der Karte). Der Bote braucht einen neuen
  Theme-Slot (Spec 01 §5 ergänzen und melden); im Theme nur eine Platzhalter-Figur aus `platzhalter`, keine neue
  Grafik, keine echte Person. Updates über `host/herdr.js` (`updates()`, C4 `version.js` nutzt es schon);
  `run("app.update")` nie im Test auslösen (Test nur mit Fake/Stub).

## Auftrag
In Clankshire stehen Bewohner ohne Auftrag bisher still an ihrem Platz. Du gibst ihnen ein eigenes Leben: Sie
sitzen am Feuer, schlendern, besuchen einander, schlafen nachts, und drehen sich zum Nutzer, wenn er
vorbeikommt. Das macht die Welt lebendig, darf aber nie mit der Arbeit kollidieren: Sobald ein Agent Arbeit
hat, zählt nur die Arbeit.

## Lies zuerst
- `plan/specs/04-bedienung.md` §16, §3. `plan/specs/02-engine.md` §5, §7, §8.
- `plan/specs/01-inhalte.md` §3 (Slots), §4 (`points.stroll`, `homes`, Ortsart `bed`, `campfire`).
- `mod/clankshire/src/systems/agents.js` (wie Ziele gesetzt und Plätze belegt werden), `src/pure/spots.js` (Kopfzeilen).

## Dir gehören
`mod/clankshire/src/systems/life.js`, `mod/clankshire/src/pure/life.js` (Entscheidungslogik, rein), `tests/unit/life.test.mjs`,
`tests/e2e/test_life*.py`. In `registry.js` der Eintrag. Braucht `systems/agents.js` einen Einhängepunkt, damit
ein anderes System Ziele für freie Figuren setzen darf: als kleinste mögliche Änderung dort ergänzen und melden.

## Was zu bauen ist
1. **`pure/life.js`:** `nextIdle(fig, env)` wählt für eine freie Figur die nächste Beschäftigung aus: am Feuer
   sitzen (Slot `sit`), zu einem Spazierpunkt gehen, eine andere freie Figur besuchen (beide Slot `talk`,
   Blase `…`, 6 bis 15 s), nachts Bett aufsuchen und schlafen (Slot `sleep`, Blase `z`), Anführerin: Runde über
   drei Orte. Gewichte hängen von Tagesphase und Figur ab, mit festem Startwert je Figur wiederholbar. Jede
   Figur entscheidet höchstens alle 8 bis 20 s, gestaffelt.
2. **System `life`:** wendet das im Logik-Takt auf Figuren im Zustand `home` und auf Agenten-Figuren in `rest`
   an, rechnet Wege, belegt Plätze über dieselbe Platzverwaltung wie die Arbeit. Blickwendung zum Spieler bei
   Abstand unter 2 Kacheln (Ereignis `player.moved`). Kurzer Jubel aller Figuren in Sichtweite, wenn eine Figur
   fertig wird (Ereignis `agent.status`), höchstens einmal je 30 s.
3. **Vorrang:** Bekommt eine Figur Arbeit oder wird sie angesprochen, bricht das Eigenleben sofort ab und gibt
   seinen Platz frei. Ein Besuch endet, wenn einer der beiden gebraucht wird.
4. Schalter „Eigenleben“ in den Einstellungen: aus = Figuren stehen am Stammplatz.
5. Dump: je Figur `life` (Beschäftigung, bis wann).

6. **Willkommen am Tor (Wunsch des Nutzers, PLAN §13):** nach mindestens 10 min Abwesenheit (Fenster inaktiv) warten
   die in der Zeit fertig gewordenen Figuren (`done`, nicht gesehen) am Tor; Begrüßung mit Zahl (en/de); Ansprechen
   schickt sie ans Feuer.
7. **Bote mit Neuigkeiten von Herdr (Wunsch des Nutzers, PLAN §13):** bei bereitliegendem Update (`updates()`) kommt
   die Figur aus dem neuen Theme-Slot „Erbauer von Herdr“ (Platzhalter erlaubt) ins Lager, erzählt die Überschriften
   der Release Notes und bietet Neustart ins Update an (`run("app.update")`, erst nach Bestätigung). Keine echte
   Person (Name, Aussehen) ohne deren Einverständnis.

## Abnahme
- `node --test tests/unit/` grün: Wahl ist bei gleichem Startwert gleich; nachts überwiegt Schlafen; kein
  Besuch bei nur einer freien Figur; Anführerin geht ihre Runde; Mindestabstand zwischen Entscheidungen.
- `INST=e2 python3 tools/e2e.py life` grün:
  - Fünf freie Bewohner, 3 Minuten Fake-Zeit: Jede Figur hat mindestens zwei verschiedene Beschäftigungen
    gehabt, keine steht auf gesperrter Kachel, kein Platz doppelt belegt.
  - `debug:time:23:30`: Nach 2 Minuten Fake-Zeit schlafen mindestens drei Figuren an `bed`-Plätzen.
  - Figur im Besuch bekommt Arbeit: geht innerhalb von 3 s los, der Besuch endet.
  - Spieler tritt neben eine sitzende Figur: Sie blickt zu ihm.
  - Schalter aus: alle stehen am Stammplatz.
- Leistung: fünf freie Figuren mit Eigenleben halten Spec 02 §13 („5 arbeitende Figuren“).

## Stolperfallen
- Entscheidungen nur im Logik-Takt, nie im Render.
- Fehlt der Karte eine Ortsart (`bed`, `campfire`): Ersatzkette nutzen, nie abbrechen.
- Figuren ohne Slot `sit` oder `sleep` zeigen den Ersatz: Das ist richtig so, nicht reparieren.
- Zwei Figuren enden nie auf derselben Kachel.
