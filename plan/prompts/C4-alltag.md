# C4 Alltagstauglichkeit

**Modell:** Opus · **Braucht:** C1, C3 · **Instanz:** `INST=c4`

## Auftrag
Herdr Castle soll das tägliche Werkzeug des Nutzers werden, nicht eine Vorführung. Alle Kernfunktionen stehen.
Du machst sie alltagstauglich: Einstellungen, Hilfe, Wechsel in die klassische Herdr-Ansicht und zurück,
Tastendatei, Installation ins echte Programm, Prüfbefehl, Leistung nach Plan und Robustheit bei Fehlern. Nach
diesem Paket arbeitet der Nutzer einige Tage damit. Was ihn dann stört, sind Kleinigkeiten wie eine Sekunde
Verzögerung oder eine Taste, die einmal nicht reagiert. Such gezielt danach.

## Lies zuerst
- `plan/specs/04-bedienung.md` §14, §1, §2. `plan/specs/02-engine.md` §5, §13. `plan/specs/03-herdr.md` §11.
- `plan/specs/01-inhalte.md` §6, §8. `plan/FACTS.md` (Akkorde, Layoutwechsel, Kopie oder Symlink).
- `mod/castle/src/ui/pause.js`, `ui/help.js`, `src/input.js`, `src/host/store.js` (Kopfzeilen).

## Dir gehören
`mod/castle/src/ui/settings.js`, `ui/pause.js`, `ui/help.js`, `tools/castlelib/cmd_keys.py`,
`tools/castlelib/cmd_doctor.py`, `tools/castlelib/cmd_install.py` (Teil `--real`), `README.md`,
`docs/bedienung.md`, `tests/e2e/test_settings*.py`, `tests/tools/test_keys*.py`.
Für Leistungs- und Robustheitsmängel darfst du in jeder Datei unter `mod/castle/src/` gezielt korrigieren;
nenne jede solche Änderung in der Rückmeldung.

## Was zu bauen ist
1. **Einstellungen** als Panel nach Spec 04 §14, alles wirkt sofort und steht in `client.json`. Tastenbelegung
   änderbar mit Schutz vor doppelter Belegung. Schalter für Systeme, die es noch nicht gibt (Tag/Nacht, Wetter,
   Eigenleben, Ton), sind vorbereitet und wirken, sobald das System registriert ist (`settings.changed`).
2. **Pausenmenü und Hilfe** vollständig: Tastenübersicht aus der tatsächlichen Belegung, Zeichenerklärung,
   Versionen (App, Core, Mod, Build), Fehlerliste aus `world.errors`.
3. **Klassische Ansicht:** Wechsel auf das normale Herdr-Layout und zurück mit demselben Akkord. Beim Verlassen
   Zeitgeber und Musik anhalten, beim Zurückkehren Zustand unverändert.
4. **`tools/castle keys install|uninstall [--home …] [--real]`:** trägt die Akkorde aus `keys/castle.json` in
   `keys.json` ein und nutzt dafür die Zusammenführung, die A4 in `cmd_install.py` gebaut hat (nicht neu bauen).
   Neu sind Sicherung, `uninstall` und `--real`; mehrfaches Ausführen ändert nichts, fremde Einträge bleiben.
5. **`tools/castle install --real`:** Installation nach `~/.config/herdr-app` mit Sicherung vorhandener
   gleichnamiger Dateien, Verknüpfung `~/.local/bin/castle`, Tasten, Hinweis auf den Hook. Mit `--dry-run`
   zeigt es nur, was es täte. Du führst `--real` nie aus.
6. **`tools/castle doctor`:** prüft Werkzeuge, Versionen gegen `plan/FACTS.md` (warnt bei neuerer App),
   Installation (Mod, Layout, Build, Schriften, Tasten, Hook auf diesem Rechner), `client.json`, Build aktuell
   zu `content/`. Eine Zeile je Punkt, Rückgabe 1 bei Fehlern.
7. **Leistung:** Messung aller Lagen aus Spec 02 §13 mit dem Szenario `crowd`. Jede Überschreitung beheben
   oder mit Messwert und Grund melden. Schalter „Animationen aus“ muss die Dauerlast auf etwa null bringen.
8. **Robustheit:** fehlendes oder kaputtes `manifest.json`, fehlende Karte eines Projekts, fehlende Figur,
   kaputte `client.json`, `hc` nicht gefunden, Core nicht erreichbar: Die Welt startet mit verständlicher
   deutscher Meldung und bleibt bedienbar (mindestens Hilfe und klassische Ansicht).
9. **Start:** letztes Projekt, letzte Position, unter 1,5 s bis die Welt steht.
10. **`README.md` und `docs/bedienung.md`** (Deutsch): was das ist, Installation, erste Schritte, alle Tasten,
    Fehlersuche (Notfall-Akkord der App, `castle doctor`), Deinstallation.

## Abnahme
- `INST=c4 python3 tools/e2e.py` (alle Tests aller Pakete) grün.
- Neue Tests: jede Einstellung ändert das Verhalten sofort und übersteht einen Neustart; Taste umbelegen wirkt;
  doppelte Belegung wird abgelehnt; klassische Ansicht und zurück lässt Projekt, Position, offene Hinweise
  unverändert; jede Störung aus Punkt 8 führt zu einer Meldung statt zu einem leeren Fenster.
- `python3 -m unittest discover -s tests/tools` grün (Tastendatei: Einbau, Ausbau, fremde Einträge bleiben).
- `tools/castle install --real --dry-run` listet jede Datei, die es schreiben würde, und nichts außerhalb von
  `~/.config/herdr-app` und `~/.local/bin/castle`.
- Messtabelle zu Spec 02 §13 im Bericht, jede Zeile mit Wert.
- `tools/castle doctor` in der Instanz ohne Fehler.

## Stolperfallen
- Zeitgeber laufen weiter, wenn der Mod versteckt ist: beim Wechsel in die klassische Ansicht selbst anhalten.
- Nach sehr vielen Hot Reloads läuft der Speicher des Mods voll. Für Messungen die Instanz frisch starten.
- Einzelne Buchstaben nie global binden.
- Das echte `~/.config/herdr-app` und `~/.claude` fasst du nicht an.
