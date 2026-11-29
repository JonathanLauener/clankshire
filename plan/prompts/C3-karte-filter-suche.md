# C3 Übersichtskarte, Filter, Schnellsuche

**Modell:** Opus · **Braucht:** C2 (in main seit #75) · **Instanz:** `INST=c3` · **Issue:** #76

## Auftrag
In Clankshire arbeitet der Nutzer mit vielen KI-Agenten in mehreren Projekten. Er braucht drei Werkzeuge, um
einen bestimmten Agenten schnell zu finden: eine aufklappbare Übersichtskarte, auf der alle Figuren in Echtzeit
zu sehen sind, Filter (nur bestimmte Projekte, Zustände, Tätigkeiten, Figuren) und eine Schnellsuche per Text.
Von überall führt ein Tastendruck zum Teleport, zum Wegweiser oder direkt ins Terminal. Du baust diese drei.

## Stand 2026-11-13 (geht dem Rest dieses Auftrags vor)
- **In main:** C1 (Befehle `O`, `ui/dispatch.js`, „Folge mir“ mit Zustand `follow`), C2 (Projektliste `P`,
  `systems/projects.js`, `travel.js` mit `enter`/`place`, Ereignisse `project.travel`/`project.updated`),
  W1 (feine Kollision `collision_px`: Marker stehen auf Kacheln, Figuren laufen frei), Themes `lager` und `buero`.
  Reisen zu einem anderen Projekt geht über `travel.js` bzw. `project.travel`, nicht neu bauen.
- **Tasten** aus Spec 04 §1 (Übersicht `M`, Filter `F`, Suche `-` oder `/`; K1), Belegung über
  `keys/clankshire.json`/Tastenmenü, keine Kollision (Unit-Test aus K1).
- **Mehrspieler (F1) läuft parallel** (Branch `pkg/f1-mitspieler`): Mitspieler-Marker nur vorbereiten (leere Liste aus
  `world.players`, wenn vorhanden). Gemeinsame Dateien (`registry.js`, `strings/*.js`, `ui/hud.js`, `ui/notices.js`)
  nur an deinen Stellen ändern.
- **Rundgang nach Dringlichkeit** (Punkt 5): `setAgentOrder` ändert Herdrs Agentenliste für alle Fenster am Core;
  das ist gewollt. Reihenfolge stabil halten (nicht bei jedem Takt neu setzen, nur bei Änderung).
- Die Minikarte steht im Manifest je Karte (`mini`), Faktor ganzzahlig.
- App-Tests nur hinter der Sperre über
  `/tmp/claude-1000/-home-deep-clankshire/fc87ba1c-b630-42ef-8e11-7cb979d1c326/scratchpad/e2e_log.sh <worktree> c3 <log> <muster>`
  (ohne FOCUS). Echte Agenten nur mit `--model haiku`.

## Lies zuerst
- `plan/specs/04-bedienung.md` §7, §8, §9, §3 (abgedunkelte Figuren), §4 (Filter und Hinweise).
- `plan/specs/02-engine.md` §9. `plan/specs/01-inhalte.md` §7 (Minikarte im Manifest).
- `mod/clankshire/src/pure/filters.js`, `fuzzy.js`, `src/teleport.js`, `src/ui/waypoint.js`, `src/travel.js`,
  `src/terminal.js`, `src/ui/skin.js` (Kopfzeilen).

## Dir gehören
`mod/clankshire/src/ui/overview.js`, `ui/filterpanel.js`, `ui/finder.js`, `mod/clankshire/src/systems/filter.js`,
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
