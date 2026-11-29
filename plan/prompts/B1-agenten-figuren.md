# B1 Agenten als Figuren

**Modell:** Opus · **Braucht:** T1 · **Instanz:** `INST=b1` (Arbeitsbereich 10: `WS=10`) · **Gleichzeitig erlaubt mit:** B2

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Die Welt ist spielbar, aber noch leer. Du
verbindest sie mit den echten KI-Agenten: Jeder Agent bekommt eine Figur, die Figur geht je nach Tätigkeit an
den passenden Ort, trägt ein Namensschild mit Aufgabe und Tätigkeit und macht auf sich aufmerksam, wenn der
Agent den Nutzer braucht. Dazu gehört eine Fake-Quelle, mit der alle folgenden Pakete ohne echte
Claude-Sitzungen entwickeln und testen.

## Lies zuerst
- `plan/specs/03-herdr.md` §1–§4, §12. `plan/specs/02-engine.md` §3, §7, §8, §11.
- `plan/specs/04-bedienung.md` §3 (Schild, Blasen), §2 (Zähler).
- `plan/FACTS.md`, `plan/facts/S3.md` Abschnitt „Festlegungen“, `spike/s3/dumps/` (echte Datenform).
- `plan/specs/01-inhalte.md` §0 und die von T1 angeglichenen Abschnitte (Besetzung, `extra_name`, Theme je Projekt).
- Tests mit echter App auf Arbeitsbereich 10 (`WS=10`); Arbeitsbereich 9 kann eine Instanz des Nutzers belegen.
- `mod/clankshire/src/pure/model.js`, `assign.js`, `director.js`, `spots.js` (Kopfzeilen), `mod/clankshire/main.js`.

## Dir gehören
`mod/clankshire/src/host/herdr.js`, `host/fake.js`, `mod/clankshire/src/systems/agents.js` (neu), `tests/fixtures/*.json`
(Agenten-Szenarien), `tests/e2e/test_agents*.py`. Als Nacharbeit an A2: in `mod/clankshire/src/pure/model.js` und
`tests/unit/model*.test.mjs` nur die Regel „beendet“ aus Spec 03 §2 (mit Unit-Test aus
`spike/s3/dumps/exited-to-shell.json`). In `ui/tag.js`, `ui/hud.js`, `debug.js`, `registry.js` nur
ergänzen, was dieser Auftrag verlangt.

## Was zu bauen ist
1. **`host/herdr.js`:** ein Schnappschuss je Logik-Takt aus der echten Quelle oder der Fake-Quelle (Spec 03 §1).
   Der Mod liest Herdr-Daten so, dass er bei Änderungen neu gezeichnet wird (siehe Fakten).
2. **`host/fake.js`** nach Spec 03 §12 mit Zeitleiste, `react`, Aufzeichnung der Aktionen, Befehlen
   `debug:fake:<name>`, `debug:fake:off`, `debug:step:<ms>`. Fünf Pflicht-Szenarien als Fixtures, in der Form der
   echten Schnappschüsse.
3. **System `agents`:** normalisiert (`model.js`), teilt Figuren zu (`assign.js`) und schreibt die Labels,
   hält `world.agents` und `world.figures` aktuell (Bewohner ohne Agent bleiben als `home`-Figuren), ruft die
   Regie auf, rechnet Wege und setzt Wegstücke, belegt und gibt Arbeitsplätze frei, sendet die Ereignisse
   `agent.new`, `agent.gone`, `agent.status`, `agent.activity`, `agent.turn`, `figure.arrived`.
   Figuren anderer Projekte werden nicht gezeichnet, ihre Agenten bleiben in `world.agents`.
   Figuren, deren Ziel auf einer anderen Karte des Projekts liegt (Innenraum), gehen durch die Tür (Spec 02 §6).
4. **Schild und Blasen** vollständig nach Spec 04 §3, Hüpfen bei `needs_you`, Feld `dim` für spätere Filter.
5. **Zähler im HUD** (arbeiten, warten, fertig) über alle Projekte.
6. Der Dump enthält `agents` und je Figur `tag`, `bubble`, `state`, `goal`.

## Abnahme
- `INST=b1 python3 tools/e2e.py agents` grün, mit Fake-Szenarien:
  - `basic`: Jede Figur erreicht für jede Tätigkeit den Ort der richtigen Art und zeigt den passenden Slot;
    Schildtext stimmt mit Aufgabe und Tätigkeitswort; Wechsel im Sekundentakt lösen keine Wanderung aus.
  - `blocked`: Figur bleibt sofort stehen, Zustand `needs_you`, richtige Blase je Art; nach Auflösung geht sie weiter.
  - `done`: Jubel, Blase `✓`, danach Weg zum Ruheort.
  - `crowd`: zwölf Agenten, fünf Bewohner: Zusatzfiguren mit dem Namen aus `extra_name` des Themes (T1; im Theme `lager` „Mercenary n“/„Söldner n“); kein Arbeitsplatz doppelt belegt; die
    Anführerin wird nur dem Orchestrator zugeteilt.
  - `two-projects`: nur Figuren des aktuellen Projekts in der Welt, Zähler über beide.
  - Zuteilung schreibt genau einmal je Agent das Label `clankshire.char` (im Fake-Protokoll sichtbar).
  - Verschwindet ein Agent, wird seine Figur wieder zum freien Bewohner.
- Ein Live-Test, einmalig, im Bericht beschrieben: echte Claude-Sitzung (kleinstes Modell) in der Instanz
  starten, Hook über `claude --settings` aus `spike/s3/` oder aus Paket B2, Figur erscheint, wechselt bei
  Dateiänderung zur Schmiede, Label `clankshire.char` ist gesetzt (`tools/dev.sh hc get <t> --json`).
- Leistung: Szenario `crowd` hält die Werte aus Spec 02 §13.

## Stolperfallen
- Nur `terminals()` trägt Labels und den vollen Bericht. `agents()` nicht benutzen.
- Labels schreiben ist ein Prozessaufruf: nie im Render, nie wiederholt für denselben Wert.
- Zuteilung muss auf allen Clients gleich ausfallen: keine Zufallswahl, keine Abhängigkeit von der Reihenfolge.
- Das Schild zeigt eine neue Tätigkeit sofort, die Figur wandert erst nach der Trägheit.
- Keine Dialoge, keine Hinweise oben rechts: Das sind B3 und B4.
