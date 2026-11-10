# Der Castle-Hook

Claude Code meldet Herdr, ob es arbeitet oder wartet, aber nicht, welches Werkzeug gerade läuft. Das liefert
`hooks/castle-hook.sh`: Claude Code ruft ihn bei `PreToolUse`, `UserPromptSubmit`, `Stop` und `SessionEnd` auf,
und er schreibt Labels an das Terminal des Agenten. Danach richtet sich, an welchen Ort die Figur geht
(Spec 03 §5).

Der Hook läuft bei jedem Werkzeugaufruf, deshalb ist er schnell (im Test etwa 4 ms, auch bei sehr langen
Antworten), still (nie Ausgabe) und gibt immer 0 zurück. Er liest die Eingabe mit einem einzigen `jq`-Aufruf und
schreibt nur, wenn sich die Tätigkeit ändert; `hc label` läuft im Hintergrund, Claude wartet nie darauf. Ohne
`HC_TERMINAL_ID` (Sitzung läuft nicht in Herdr), ohne `jq` oder ohne Standardeingabe tut er nichts. Fehlt `hc`,
bleibt es still; ein hängendes `hc` wird nach 5 s beendet (`CASTLE_HC_TIMEOUT`).

## Labels
| Label | Inhalt |
|---|---|
| `castle.act` | Tätigkeit: `code`, `read`, `research`, `plan`, `delegate`, `test`, `shell` oder `rest` |
| `castle.tool` | Werkzeug, das die Tätigkeit ausgelöst hat (auch bei einem Unter-Agenten der echte Name, die Tätigkeit ist dann `delegate`); leer nach neuer Eingabe und bei `Stop` |
| `castle.last` | Anfang der letzten Antwort als Klartext, Leerraum zusammengezogen, höchstens 300 Zeichen; nur bei `Stop` |

`SessionEnd` entfernt alle drei. `ToolSearch` (Claude lädt Werkzeuge nach) ändert nichts, auch nicht in einem
Unter-Agenten. Der gewünschte Stand liegt unter `$XDG_RUNTIME_DIR/castle/<HC_SESSION>/<terminal>.<sitzung>.act`
(`<tätigkeit>/<werkzeug>`, nach `SessionEnd` `end/`; ohne `XDG_RUNTIME_DIR` unter `/tmp`, dort nur in eigenen
Ordnern). Weil `hc`-Aufrufe sich überholen können, liest der Schreiber im Hintergrund nach jedem Aufruf diesen
Stand und schreibt nach, wenn ein neuerer Aufruf ihn geändert hat. Jedes Ereignis steht zusätzlich als Zeile
in `~/.local/state/castle/events.jsonl` (umlenken mit `CASTLE_STATE_DIR`), zum Beispiel
`{"ts":1794310037506,"terminal":"t12","event":"tool","act":"read","tool":"Read"}`; `event` ist `prompt`,
`tool`, `stop` oder `end`.

## Einbauen und ausbauen
    tools/castle hooks install      # trägt in hooks/settings.castle.json ein (Datei im Projekt)
    claude --settings hooks/settings.castle.json
    tools/castle hooks status       # zeigt, in welcher Datei der Hook eingetragen ist
    tools/castle hooks uninstall    # entfernt genau die eigenen Einträge

Mit `--file <datei>` gilt eine andere Einstellungsdatei, mit `--real` die eigene `~/.claude/settings.json`
(nur nach ausdrücklicher Freigabe). Jede vorhandene Datei außer der Projektdatei wird vor einer Änderung mit
Zeitstempel gesichert (`<datei>.castle-backup-<datum>-<zeit>`). Mehrfaches `install` ändert nichts, auch über
einen anderen Pfad zum selben Projekt. Eigene Einträge sind nur die, deren Befehl genau diesen Hook startet
(gleicher echter Pfad); ein `castle-hook.sh` an anderem Ort (alter Projektort, zweiter Checkout) gilt als fremd,
bleibt stehen und wird von `status` genannt. `install` und `uninstall` ändern nur den Text an den eigenen
Einträgen, der Rest der Datei bleibt Byte für Byte. `uninstall` stellt den Stand vor `install` her: Ist die Datei
seit `install` unverändert, kommt die Sicherung zurück; sonst verschwinden die eigenen Einträge und die
Ereignislisten und das `"hooks"`, die nur sie enthielten. Gelöscht wird nur die Projektdatei, wenn nichts mehr
darin steht, und eine Datei, die `install` selbst angelegt hat. Eine schon laufende Claude-Sitzung merkt die
Änderung nicht; erst eine neue Sitzung benutzt den Hook.

## Auf jedem Rechner nötig
Der Hook muss auf jedem Rechner eingebaut sein, auf dem Agenten laufen, auch auf entfernten Maschinen; dort
müssen `jq` und `hc` im `PATH` liegen. Ohne Hook bleibt die Figur ohne Tätigkeit.
