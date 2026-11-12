# E2 Eigenleben der Figuren

**Modell:** Sonnet · **Braucht:** G4 · **Instanz:** `INST=e2` · **Gleichzeitig erlaubt mit:** E1, E3

## Auftrag
In Herdr Castle stehen Bewohner ohne Auftrag bisher still an ihrem Platz. Du gibst ihnen ein eigenes Leben: Sie
sitzen am Feuer, schlendern, besuchen einander, schlafen nachts, und drehen sich zum Nutzer, wenn er
vorbeikommt. Das macht die Welt lebendig, darf aber nie mit der Arbeit kollidieren: Sobald ein Agent Arbeit
hat, zählt nur die Arbeit.

## Lies zuerst
- `plan/specs/04-bedienung.md` §16, §3. `plan/specs/02-engine.md` §5, §7, §8.
- `plan/specs/01-inhalte.md` §3 (Slots), §4 (`points.stroll`, `homes`, Ortsart `bed`, `campfire`).
- `mod/castle/src/systems/agents.js` (wie Ziele gesetzt und Plätze belegt werden), `src/pure/spots.js` (Kopfzeilen).

## Dir gehören
`mod/castle/src/systems/life.js`, `mod/castle/src/pure/life.js` (Entscheidungslogik, rein), `tests/unit/life.test.mjs`,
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
