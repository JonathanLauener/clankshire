# B2 Hook für Tätigkeit

**Modell:** Sonnet · **Braucht:** G2 (vorgezogen nach G1 Teil 1, hängt nur an S3) · **Instanz:** `INST=b2` (nur für den Live-Test) · **Gleichzeitig erlaubt mit:** B1

## Auftrag
In Clankshire gehen Figuren an den Ort, der zur Tätigkeit ihres KI-Agenten passt (Code schreiben = Schmiede
und so weiter). Claude Code meldet zwar, ob es arbeitet oder wartet, aber nicht, welches Werkzeug gerade läuft.
Du baust den Claude-Code-Hook, der das liefert, und den Befehl, der ihn einbaut. Der Hook läuft bei jedem
Werkzeugaufruf jedes Agenten: Er muss schnell, still und unzerstörbar sein. Ein Hook, der Claude bremst oder
Ausgabe erzeugt, macht das ganze Werkzeug unbrauchbar.

## Lies zuerst
- `plan/specs/03-herdr.md` §3, §5. `plan/facts/S3.md` (Abschnitt „Festlegungen“, Nummern 2 und 3).
- `spike/s3/hook.sh`, `spike/s3/hook-inputs/*.json` (echte Eingaben), `spike/s3/settings.json`.
- `plan/specs/01-inhalte.md` §8 (Unterbefehle von `tools/clankshire`).

## Dir gehören
`hooks/`, `tools/clankshirelib/cmd_hooks.py`, `tests/tools/test_hooks*.py`, `docs/hook.md`.

## Was zu bauen ist
1. **`hooks/clankshire-hook.sh`** (POSIX-Shell) genau nach Spec 03 §5: Abbruch ohne `HC_TERMINAL_ID`, Klassen-Tabelle,
   Schreiben nur bei Änderung, `hc label` im Hintergrund, `clankshire.last` bei `Stop` als Klartext (Spec 03 §3),
   `SessionEnd` entfernt die eigenen Labels, Ereigniszeile nach `${CLANKSHIRE_STATE_DIR:-~/.local/state/clankshire}/events.jsonl`,
   nie Ausgabe, Rückgabe immer 0. Tests lenken `CLANKSHIRE_STATE_DIR` und `XDG_RUNTIME_DIR` ins Projekt um.
   JSON-Felder mit `jq` lesen; fehlt `jq`, still beenden.
2. **`tools/clankshire hooks install|uninstall|status`** `[--file <einstellungsdatei>] [--real]`:
   trägt die vier Ereignisse (`PreToolUse`, `Stop`, `UserPromptSubmit`, `SessionEnd`) mit absolutem Pfad zum Hook ein.
   Ohne `--file` ist das Ziel `hooks/settings.clankshire.json` im Projekt. `--real` zielt auf
   `~/.claude/settings.json`: vorher Sicherung mit Zeitstempel, vorhandene Einträge bleiben, mehrfaches
   Ausführen ändert nichts, `uninstall` entfernt genau die eigenen Einträge. `status` zeigt, wo der Hook
   eingetragen ist.
3. **`docs/hook.md`** (Deutsch, kurz): was der Hook tut, welche Labels er schreibt, wie man ihn ein- und
   ausbaut, dass er auf jedem Rechner nötig ist, auf dem Agenten laufen.

## Abnahme
- `python3 -m unittest discover -s tests/tools -p 'test_hooks*'` grün. Die Tests rufen den Hook mit den echten
  Eingaben aus `spike/s3/hook-inputs/` auf, mit einem Schein-`hc` vorn im `PATH`, das seine Argumente protokolliert:
  - jede Zeile der Klassen-Tabelle, auch jedes Test-Kommando-Muster und ein unbekanntes Werkzeug;
  - gleiche Klasse zweimal: nur ein Schreibvorgang; Wechsel: zwei;
  - `Stop` schreibt `clankshire.act=rest` und `clankshire.last`; `Stop` mit `background_tasks` schreibt `delegate`;
  - `PreToolUse` mit `agent_id` zählt als `delegate`, `ToolSearch` schreibt nichts, `SessionEnd` entfernt die Labels;
  - ohne `HC_TERMINAL_ID`: kein Aufruf, keine Datei;
  - kaputte Eingabe, fehlendes `hc`, fehlendes `jq`: Rückgabe 0, keine Ausgabe;
  - mittlere Laufzeit über 100 Aufrufe unter 30 ms.
  - `install` zweimal: Datei unverändert nach dem zweiten Mal; `uninstall` stellt den Ausgangszustand her;
    fremde Hook-Einträge bleiben erhalten (Test mit einer Kopie der echten Datei des Nutzers, nur gelesen).
- Live-Test im Bericht: Claude-Sitzung (kleinstes Modell) in der Instanz mit
  `claude --settings hooks/settings.clankshire.json`, eine Datei lesen und eine schreiben lassen:
  `tools/dev.sh hc get <t> --json` zeigt nacheinander `clankshire.act=read`, `code`, `rest`.
- `~/.claude/settings.json` unverändert (Prüfsumme vorher und nachher).

## Stolperfallen
- Der Hook läuft sehr oft. Kein Python, kein Node im Hook. Ein `jq`-Aufruf, ein Dateivergleich.
- `hc label` nicht abwarten (`&`), sonst hängt Claude an jedem Werkzeug.
- Sonderzeichen in Befehlen und Antworten: nichts ungeprüft in die Shell einsetzen.
- Auf dem Rechner liegt ein fremder Hook (`~/.claude/hooks/herdr-agent-state.sh`): nicht anfassen.
- `--real` führst du nie aus. Das macht der Orchestrator nach Freigabe.
