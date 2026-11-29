# C4 Alltagstauglichkeit

**Modell:** Opus · **Braucht:** C1, C3 · **Instanz:** `INST=c4` · **Issue:** #80

## Auftrag
Clankshire soll das tägliche Werkzeug des Nutzers werden, nicht eine Vorführung. Alle Kernfunktionen stehen.
Du machst sie alltagstauglich: Einstellungen, Hilfe, Wechsel in die klassische Herdr-Ansicht und zurück,
Tastendatei, Installation ins echte Programm, Prüfbefehl, Leistung nach Plan und Robustheit bei Fehlern. Nach
diesem Paket arbeitet der Nutzer einige Tage damit. Was ihn dann stört, sind Kleinigkeiten wie eine Sekunde
Verzögerung oder eine Taste, die einmal nicht reagiert. Such gezielt danach.

## Stand 2026-11-13 (geht dem Rest dieses Auftrags vor)
- **Schon da, nicht neu bauen, nur vervollständigen:** Einstellungen (M1: jede Aktion umbelegbar, Doppelbelegung mit
  Tausch, Akkorde in `keys.json` der Instanz, Sprache, Bewegung, Anzeige, Ton), Pausenmenü und Hilfe (A4/K1), Akkord
  Welt ↔ klassisch `Strg+Esc` (K1, `pure/keys.js CHORDS`), `tools/clankshire install` (ohne `--real`, Tasten-Einbau
  `install_keys`), `tools/clankshire doctor` (Grundgerüst), README englisch/deutsch mit `docs/INSTALL.md` und
  `docs/HERDR-INTEGRATION.md` (R1). Erst lesen, was fehlt, dann nur das bauen.
- **Neu seit dem Auftrag:** C1 (Befehle `O`, Leitung, „Folge mir“), C2 (Projekte `P`, Tore, Reisen, `N`/`U` in der
  Liste), C3 (Übersicht `M`, Filter `F`, Suche `-`), F1 (Mitspieler über `relay/`), T4 (Theme `buero`), W1/W2
  (feine Kollision, Sicht). Hilfe, Tastenübersicht, README und `docs/bedienung.md` müssen all das abdecken.
- **Lücke aus C2:** Die Tasten `N`/`U` der Projektliste stehen nicht im Tastenmenü und sind nicht umbelegbar. Ins
  Tastenmenü aufnehmen (Panel-Aktionen wie `answer1`–`3`), ohne Kollision (Unit-Test aus K1).
- **README-Bilder:** Die Bildschirmfotos in `docs/screenshots/` zeigen noch den Stand vor K1/W1 (alte Tasten, alte
  Sicht). Neu aufnehmen über `INST=c4 tools/dev.sh shot` (Fake-Szenario, kein echter Nutzername oder Pfad im Bild),
  gleiche Dateinamen.
- **Leistungs-Spur aus C3/F1:** `test_presence_three_walking_players_performance` misst allein 25 Zeichnungen/s und
  6,6 % CPU, in der ganzen Suite aber 60 Zeichnungen/s und 10–12 % (über der Grenze 10 %). Ein früherer Test lässt
  das Fenster schneller zeichnen (Vermutung: aktives Fenster, laufende Animation oder ein nicht beendeter Zustand).
  Ursache finden; entweder beheben (falls die Welt wirklich unnötig schneller zeichnet) oder den Test vor der
  Messung in einen definierten Zustand bringen.
- **Start:** Messung „unter 1,5 s bis die Welt steht“ mit dem aufgeteilten Manifest, falls T5 schon in main ist.
- **Klassische Ansicht:** F1 hält die Verbindung zum Dienst nur, solange die Welt gezeigt wird (`away`); beim
  Wechsel nichts daran ändern, nur Zeitgeber und Musik der Welt anhalten.
- `tools/clankshire install --real` und `keys install --real` führst du **nie** aus (nur `--dry-run`); das echte
  `~/.config/herdr-app`, `~/.local/bin` und `~/.claude` fasst du nicht an.
- App-Tests nur hinter der Sperre über
  `/tmp/claude-1000/-home-deep-clankshire/fc87ba1c-b630-42ef-8e11-7cb979d1c326/scratchpad/e2e_log.sh <worktree> c4 <log> <muster>`
  (ohne FOCUS; zeigt Arbeitsbereich 10 auf DP-1 und stellt zurück). Tests, die ein aktives Fenster brauchen, werden
  übersprungen; das ist in Ordnung.

## Lies zuerst
- `plan/specs/04-bedienung.md` §14, §1, §2. `plan/specs/02-engine.md` §5, §13. `plan/specs/03-herdr.md` §11.
- `plan/specs/01-inhalte.md` §6, §8. `plan/FACTS.md` (Akkorde, Layoutwechsel, Kopie oder Symlink).
- `mod/clankshire/src/ui/pause.js`, `ui/help.js`, `src/input.js`, `src/host/store.js` (Kopfzeilen).

## Dir gehören
`mod/clankshire/src/ui/settings.js`, `ui/pause.js`, `ui/help.js`, `tools/clankshirelib/cmd_keys.py`,
`tools/clankshirelib/cmd_doctor.py`, `tools/clankshirelib/cmd_install.py` (Teil `--real`), `README.md`, `README.de.md`,
`docs/bedienung.md`, `docs/INSTALL.md`, `docs/screenshots/`, Tastenmenü-Einträge für `N`/`U` (`ui/settings.js`, `pure/keys.js`, `ui/projects.js` nur die Tastenabfrage), `tests/e2e/test_settings*.py`, `tests/tools/test_keys*.py`.
Für Leistungs- und Robustheitsmängel darfst du in jeder Datei unter `mod/clankshire/src/` gezielt korrigieren;
nenne jede solche Änderung in der Rückmeldung.

## Was zu bauen ist
1. **Einstellungen** als Panel nach Spec 04 §14, alles wirkt sofort und steht in `client.json`. Tastenbelegung
   änderbar mit Schutz vor doppelter Belegung. Schalter für Systeme, die es noch nicht gibt (Tag/Nacht, Wetter,
   Eigenleben, Ton), sind vorbereitet und wirken, sobald das System registriert ist (`settings.changed`).
2. **Pausenmenü und Hilfe** vollständig: Tastenübersicht aus der tatsächlichen Belegung, Zeichenerklärung,
   Versionen (App, Core, Mod, Build), Fehlerliste aus `world.errors`.
3. **Klassische Ansicht:** Wechsel auf das normale Herdr-Layout und zurück mit demselben Akkord. Beim Verlassen
   Zeitgeber und Musik anhalten, beim Zurückkehren Zustand unverändert.
4. **`tools/clankshire keys install|uninstall [--home …] [--real]`:** trägt die Akkorde aus `keys/clankshire.json` in
   `keys.json` ein und nutzt dafür die Zusammenführung, die A4 in `cmd_install.py` gebaut hat (nicht neu bauen).
   Neu sind Sicherung, `uninstall` und `--real`; mehrfaches Ausführen ändert nichts, fremde Einträge bleiben.
5. **`tools/clankshire install --real`:** Installation nach `~/.config/herdr-app` mit Sicherung vorhandener
   gleichnamiger Dateien, Verknüpfung `~/.local/bin/clankshire`, Tasten, Hinweis auf den Hook. Mit `--dry-run`
   zeigt es nur, was es täte. Du führst `--real` nie aus.
6. **`tools/clankshire doctor`:** prüft Werkzeuge, Versionen gegen `plan/FACTS.md` (warnt bei neuerer App),
   Installation (Mod, Layout, Build, Schriften, Tasten, Hook auf diesem Rechner), `client.json`, Build aktuell
   zu `content/`. Eine Zeile je Punkt, Rückgabe 1 bei Fehlern.
7. **Leistung:** Messung aller Lagen aus Spec 02 §13 mit dem Szenario `crowd`. Jede Überschreitung beheben
   oder mit Messwert und Grund melden. Schalter „Animationen aus“ muss die Dauerlast auf etwa null bringen.
8. **Robustheit:** fehlendes oder kaputtes `manifest.json`, fehlende Karte eines Projekts, fehlende Figur,
   kaputte `client.json`, `hc` nicht gefunden, Core nicht erreichbar: Die Welt startet mit verständlicher
   deutscher Meldung und bleibt bedienbar (mindestens Hilfe und klassische Ansicht).
9. **Start:** letztes Projekt, letzte Position, unter 1,5 s bis die Welt steht.
10. **`README.md` und `docs/bedienung.md`** (Deutsch): was das ist, Installation, erste Schritte, alle Tasten,
    Fehlersuche (Notfall-Akkord der App, `clankshire doctor`), Deinstallation.

## Abnahme
- `INST=c4 python3 tools/e2e.py` (alle Tests aller Pakete) grün.
- Neue Tests: jede Einstellung ändert das Verhalten sofort und übersteht einen Neustart; Taste umbelegen wirkt;
  doppelte Belegung wird abgelehnt; klassische Ansicht und zurück lässt Projekt, Position, offene Hinweise
  unverändert; jede Störung aus Punkt 8 führt zu einer Meldung statt zu einem leeren Fenster.
- `python3 -m unittest discover -s tests/tools` grün (Tastendatei: Einbau, Ausbau, fremde Einträge bleiben).
- `tools/clankshire install --real --dry-run` listet jede Datei, die es schreiben würde, und nichts außerhalb von
  `~/.config/herdr-app` und `~/.local/bin/clankshire`.
- Messtabelle zu Spec 02 §13 im Bericht, jede Zeile mit Wert.
- `tools/clankshire doctor` in der Instanz ohne Fehler.

## Stolperfallen
- Zeitgeber laufen weiter, wenn der Mod versteckt ist: beim Wechsel in die klassische Ansicht selbst anhalten.
- Nach sehr vielen Hot Reloads läuft der Speicher des Mods voll. Für Messungen die Instanz frisch starten.
- Einzelne Buchstaben nie global binden.
- Das echte `~/.config/herdr-app` und `~/.claude` fasst du nicht an.
