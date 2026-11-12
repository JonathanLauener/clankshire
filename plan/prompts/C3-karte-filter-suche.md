# C3 Übersichtskarte, Filter, Schnellsuche

**Modell:** Sonnet · **Braucht:** C2 · **Instanz:** `INST=c3`

## Auftrag
In Herdr Castle arbeitet der Nutzer mit vielen KI-Agenten in mehreren Projekten. Er braucht drei Werkzeuge, um
einen bestimmten Agenten schnell zu finden: eine aufklappbare Übersichtskarte, auf der alle Figuren in Echtzeit
zu sehen sind, Filter (nur bestimmte Projekte, Zustände, Tätigkeiten, Figuren) und eine Schnellsuche per Text.
Von überall führt ein Tastendruck zum Teleport, zum Wegweiser oder direkt ins Terminal. Du baust diese drei.

## Lies zuerst
- `plan/specs/04-bedienung.md` §7, §8, §9, §3 (abgedunkelte Figuren), §4 (Filter und Hinweise).
- `plan/specs/02-engine.md` §9. `plan/specs/01-inhalte.md` §7 (Minikarte im Manifest).
- `mod/castle/src/pure/filters.js`, `fuzzy.js`, `src/teleport.js`, `src/ui/waypoint.js`, `src/travel.js`,
  `src/terminal.js`, `src/ui/skin.js` (Kopfzeilen).

## Dir gehören
`mod/castle/src/ui/overview.js`, `ui/filterpanel.js`, `ui/finder.js`, `mod/castle/src/systems/filter.js`,
`tests/e2e/test_overview*.py`, `test_filter*.py`, `test_finder*.py`. In `registry.js`, `ui/hud.js`,
`strings/en.js` und `strings/de.js` (gleiche Schlüssel) die Einträge.

## Was zu bauen ist
1. **Übersichtskarte** nach Spec 04 §7: Minikarte in ganzzahliger Vergrößerung, Marker für Spieler, Figuren
   (Farbe, Zustandsrand, Blinken bei „braucht dich“), Mitspieler-Marker vorbereitet (leere Liste), Figuren in
   Innenräumen an der Tür, Ortsnamen, Türen. Rechts die Liste aller Agenten nach Projekt. Auswahl hebt den
   Marker hervor. Tasten: `Enter`, `R`, `T`, `F`, `Esc`. Aktualisierung im Logik-Takt, nicht öfter.
2. **Filter** nach Spec 04 §8: Panel mit allen Feldern, drei Vorlagen, `0` löscht. System `filter` setzt je
   Figur `dim`, filtert Hinweise und Zähler (mit „Blockierte immer zeigen“), zeigt die Marke im HUD, speichert in
   `client.json`.
3. **Schnellsuche** nach Spec 04 §9: Textfeld, höchstens acht Treffer, Tasten `Enter`, `T`, `R`, `Esc`.
   Danach hat die Karte den Fokus.
4. Dump: offenes Panel mit Liste, Auswahl, Markern (Kennung, Kachel, Zustand); `filter`; je Figur `dim`.

5. **Rundgang nach Dringlichkeit (Wunsch des Nutzers, PLAN §13):** „nächster Agent“ geht in der Reihenfolge wartet →
   fertig → folgt dir → zuletzt aktiv; dieselbe Reihenfolge über `setAgentOrder` in Herdrs Agentenliste.

## Abnahme
- `INST=c3 python3 tools/e2e.py overview filter finder` grün (Fake, Szenarien `crowd` und `two-projects`):
  - Übersichtskarte: ein Marker je Figur des aktuellen Projekts an der richtigen Kachel; die Liste enthält die
    Agenten aller Projekte; Marker wandern mit, wenn Figuren gehen; Figur im Innenraum steht an der Tür.
  - `Enter` auf einem Agenten desselben Projekts teleportiert; auf einem anderen Projekt reist und teleportiert.
  - Filter „nur Projekt A“: Liste, Marker, Zähler, Hinweise zeigen nur A; ein blockierter Agent aus B bleibt
    sichtbar, solange „Blockierte immer zeigen“ an ist, und verschwindet, wenn es aus ist.
  - Filter nach Zustand, Tätigkeit, Figur, Text: je ein Fall. Nicht-Treffer in der Welt haben `dim`.
  - Vorlage speichern, Instanz neu starten, Vorlage laden: gleicher Filter.
  - Schnellsuche: Teiltext von Name, Aufgabe, Projekt findet; Tippfehler mit einem vertauschten Buchstaben
    findet; `Enter` teleportiert; Fokus danach auf der Karte.
- Leistung: Übersichtskarte offen bei `crowd` hält Spec 02 §13 (kein Neuzeichnen öfter als im Logik-Takt, außer bei Eingabe).

## Stolperfallen
- Die Minikarte ist ein fertiges Bild aus dem Build. Nur ganzzahlig vergrößern, sonst wird sie unscharf.
- Marker sind kleine Flächen, keine Bilder: scharf in jeder Größe.
- Das Textfeld nimmt den Fokus. Nach Absenden und nach `Esc` zurück an die Karte geben.
- Leere Filterliste heißt „alles“, nicht „nichts“.
