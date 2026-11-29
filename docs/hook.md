# Der Clankshire-Hook

Claude Code meldet Herdr, ob es arbeitet oder wartet, aber nicht, welches Werkzeug gerade läuft. Das liefert
`hooks/clankshire-hook.sh`: Claude Code ruft ihn bei `PreToolUse`, `UserPromptSubmit`, `Stop` und `SessionEnd` auf,
und er schreibt Labels an das Terminal des Agenten. Danach richtet sich, an welchen Ort die Figur geht
(Spec 03 §5). Außerdem schreibt er den Verlauf aus Eingaben und ganzen Antworten, den die Dialogansicht zeigt.

Der Hook läuft bei jedem Werkzeugaufruf, deshalb ist er schnell (im Test etwa 4 ms, auch bei sehr langen
Antworten), still (nie Ausgabe) und gibt immer 0 zurück. Er liest die Eingabe mit einem einzigen `jq`-Aufruf und
schreibt nur, wenn sich die Tätigkeit ändert; `hc label` läuft im Hintergrund, Claude wartet nie darauf. Ohne
`HC_TERMINAL_ID` (Sitzung läuft nicht in Herdr), ohne `jq` oder ohne Standardeingabe tut er nichts. Fehlt `hc`,
bleibt es still; ein hängendes `hc` wird nach 5 s beendet (`CLANKSHIRE_HC_TIMEOUT`).

## Labels
| Label | Inhalt |
|---|---|
| `clankshire.act` | Tätigkeit: `code`, `read`, `research`, `plan`, `delegate`, `test`, `shell` oder `rest` |
| `clankshire.tool` | Werkzeug, das die Tätigkeit ausgelöst hat (auch bei einem Unter-Agenten der echte Name, die Tätigkeit ist dann `delegate`); leer nach neuer Eingabe und bei `Stop` |
| `clankshire.last` | Anfang der letzten Antwort als Klartext, Leerraum zusammengezogen, höchstens 300 Zeichen; nur bei `Stop` |

`SessionEnd` entfernt alle drei. `ToolSearch` (Claude lädt Werkzeuge nach) ändert nichts, auch nicht in einem
Unter-Agenten. Der gewünschte Stand liegt unter `$XDG_RUNTIME_DIR/clankshire/<HC_SESSION>/<terminal>.<sitzung>.act`
(`<tätigkeit>/<werkzeug>`, nach `SessionEnd` `end/`; ohne `XDG_RUNTIME_DIR` unter `/tmp`, dort nur in eigenen
Ordnern). Weil `hc`-Aufrufe sich überholen können, liest der Schreiber im Hintergrund nach jedem Aufruf diesen
Stand und schreibt nach, wenn ein neuerer Aufruf ihn geändert hat. Jedes Ereignis steht zusätzlich als Zeile
in `~/.local/state/clankshire/events.jsonl` (umlenken mit `CLANKSHIRE_STATE_DIR`), zum Beispiel
`{"ts":1794310037506,"terminal":"t12","event":"tool","act":"read","tool":"Read","hcs":"default"}`; `event` ist
`prompt`, `tool`, `stop` oder `end`, `hcs` die Core-Sitzung (`HC_SESSION`). Daraus rechnet `tools/clankshire stats` die
Chronik (Stufen, Runden, Arbeits- und Wartezeit, Spec 04 §13); die Welt ergänzt die Blockaden ihrer Agenten
(`block`/`unblock`).

## Verlauf für die Dialogansicht
Jede Eingabe (`UserPromptSubmit`, Feld `prompt`) und jede ganze Antwort (`Stop`, `last_assistant_message`,
ungekürzt) steht als eine JSON-Zeile in
`$CLANKSHIRE_STATE_DIR/history/<HC_SESSION>/<terminal>.jsonl` (Standard `~/.local/state/clankshire/…`):
`{"ts":1794310037506,"session":"<session_id>","role":"user","text":"…"}` bzw. `"role":"agent"`. Zeilenumbrüche und
Steuerzeichen stehen maskiert in der Zeile (JSON), Umlaute und Emoji unverändert. Die Dialogansicht liest daraus die
ganze letzte Antwort und den Verlauf der laufenden Sitzung (Einträge mit der `session` des neuesten Eintrags).
Die ganze Antwort geht von `jq` direkt in die Datei, nie durch eine Shell-Variable: Die Laufzeit wächst nicht mit
der Länge der Antwort (im Test etwa 11 ms im Mittel mit Antworten von 300 KB, 5 ms ohne).

Grenzen: höchstens 200 Einträge oder 1 MB je Datei, die ältesten fallen weg, der neueste bleibt immer. Eine
einzelne Antwort über 1 MB wird am Ende gekürzt (Zeichen „…“), bis ihre Zeile in die Grenze passt. Eine Nebendatei
`<terminal>.jsonl.n` zählt Einträge und Bytes, damit ein Anhängen keinen Prozess kostet; wird eine Grenze überschritten, zählt der Hook die Datei neu und kürzt sie auf 150 Einträge bzw.
768 KB (so wird sie nur selten neu geschrieben, über `mv` in einem Schritt). Fehlt die Nebendatei, wird einmal neu
gezählt. Namen außerhalb von `[A-Za-z0-9_.:-]` (Herdrs Kennungen sind es nie) bekommen keinen Verlauf. Wie bei
`events.jsonl` werden nur gewöhnliche Dateien geschrieben (kein Link, keine FIFO). Der Verlauf bleibt auf dem Rechner,
auf dem der Agent läuft; über Rechner hinweg später über den Dienst (Spec 05).

## Einbauen und ausbauen
    tools/clankshire hooks install      # trägt in hooks/settings.clankshire.json ein (Datei im Projekt)
    claude --settings hooks/settings.clankshire.json
    tools/clankshire hooks status       # zeigt, in welcher Datei der Hook eingetragen ist
    tools/clankshire hooks uninstall    # entfernt genau die eigenen Einträge

Mit `--file <datei>` gilt eine andere Einstellungsdatei, mit `--real` die eigene `~/.claude/settings.json`
(nur nach ausdrücklicher Freigabe). Jede vorhandene Datei außer der Projektdatei wird vor einer Änderung mit
Zeitstempel gesichert (`<datei>.clankshire-backup-<datum>-<zeit>`). Mehrfaches `install` ändert nichts, auch über
einen anderen Pfad zum selben Projekt. Eigene Einträge sind nur die, deren Befehl genau diesen Hook startet
(gleicher echter Pfad); ein `clankshire-hook.sh` an anderem Ort (alter Projektort, zweiter Checkout) gilt als fremd,
bleibt stehen und wird von `status` genannt. `install` und `uninstall` ändern nur den Text an den eigenen
Einträgen, der Rest der Datei bleibt Byte für Byte. `uninstall` stellt den Stand vor `install` her: Ist die Datei
seit `install` unverändert, kommt die Sicherung zurück; sonst verschwinden die eigenen Einträge und die
Ereignislisten und das `"hooks"`, die nur sie enthielten. Gelöscht wird nur die Projektdatei, wenn nichts mehr
darin steht, und eine Datei, die `install` selbst angelegt hat. Eine schon laufende Claude-Sitzung merkt die
Änderung nicht; erst eine neue Sitzung benutzt den Hook.

## Auf jedem Rechner nötig
Der Hook muss auf jedem Rechner eingebaut sein, auf dem Agenten laufen, auch auf entfernten Maschinen; dort
müssen `jq` und `hc` im `PATH` liegen. Ohne Hook bleibt die Figur ohne Tätigkeit.
