# Spec 03: Anbindung an Herdr und Claude Code

Grundlage: `research/tech-input-data-multiplayer.md` Abschnitte 2, 3, 5, 6, 7. Geprüfte Werte: `plan/facts/S3.md`
und `plan/facts/S2.md`. Bei Widerspruch gelten die geprüften Werte.

## §1 Datenquellen
| Quelle | Wofür |
|---|---|
| `terminals()` | einzige Quelle für Agenten: Zustand, Bericht (`report`: `state`, `kind`, `progress`, `title`, `msg`), `labels`, `parent`, `turn`, `status_ms`, `cwd`. Höchstens 500 ms alt |
| `spaces()` | Projekte, mit `machine` (null = dieser Rechner) und Tabs |
| `focused()` | Auslöser für das Zurückholen des Fokus |
| `settings()` | `zoom`, `sounds.enabled` |
| `window()` | `active` (Animationen anhalten) |
`agents()` und `panes()` werden nicht benutzt (keine Labels, kein Bericht). Nur `src/host/herdr.js` ruft diese
Funktionen auf. Es liefert dem Rest einen einzigen Schnappschuss `{ terminals, spaces, focused, settings, window }`
aus der echten Quelle oder aus der Fake-Quelle (§12).

## §2 Agent-Datensatz (Ergebnis von `pure/model.js`)
```
Agent = {
  id,            // Adresse ohne Rechner-Präfix: "t7"
  address,       // volle Adresse für hc: "burg/t7" oder "t7"
  machine,       // "burg" oder null
  project,       // Projektschlüssel (Spec 05 §2)
  spaceName, tab, tabName,
  char,          // Label castle.char oder null
  role,          // Label castle.role ("orchestrator") oder null
  task,          // Label castle.task, sonst tabName, sonst report.title
  activity,      // Label castle.act, eine der acht Tätigkeiten, oder null
  status,        // "idle" | "working" | "blocked" | "done" | "error"
  kind,          // "permission" | "question" | "auth" | null (nur bei blocked)
  msg, progress, // aus report
  last,          // Label castle.last (entschlüsselt) oder null
  turn, statusMs, parent, cwd, program
}
```
Ein Terminal wird zum Agenten, wenn es läuft, einem Space zugeordnet ist (`labels["herdr.space"]`) und entweder
je einen Zustand gemeldet hat (`reported`) oder das Label `castle.char` trägt. Normale Shells erscheinen nicht.

## §3 Labels (Namensraum `castle.`)
Labels liegen am Terminal, sind für alle verbundenen Clients sichtbar und verschwinden mit dem Terminal.
| Label | Schreibt | Inhalt |
|---|---|---|
| `castle.char` | Mod bei der Zuteilung, `castle dispatch` | Kennung der Figur |
| `castle.task` | `castle dispatch`, Befehlsmenü | kurzer Aufgabenname für das Namensschild (höchstens 40 Zeichen) |
| `castle.role` | `castle leader` | `orchestrator` |
| `castle.act` | Hook | Tätigkeit |
| `castle.tool` | Hook | Name des letzten Werkzeugs |
| `castle.last` | Hook bei `Stop` | Anfang der letzten Antwort, Kodierung und Höchstlänge laut `plan/facts/S3.md` (erwartet: base64, 300 Zeichen Klartext) |
Schreiben aus dem Mod: `hc(["label", address, "castle.char=mira"])`.

## §4 Zuteilung von Figuren
1. Trägt der Agent `castle.char` und gibt es die Figur: Sie gilt. Tragen zwei Agenten desselben Projekts dieselbe
   Figur, behält der mit der kleineren Terminal-Nummer sie, der andere wird wie unbeschriftet behandelt.
2. Unbeschriftete Agenten eines Projekts, nach Erstellzeit sortiert, bekommen der Reihe nach den nächsten freien
   Bewohner der Projektkarte (`residents` aus `world.json`, sonst aus der Karte). Die Anführerin (`theme.leader`)
   wird nur an Agenten mit `castle.role=orchestrator` vergeben.
3. Sind alle Bewohner vergeben: Figur `theme.fallback_character` mit Namen „Söldner 1“, „Söldner 2“ und so weiter
   (Kennung `extra-<terminal-id>`), kein Label.
4. Der Mod schreibt die Zuteilung aus 2 als Label. Weil alle Clients dieselbe Regel anwenden, kommen sie zum
   selben Ergebnis; nach dem Schreiben gilt 1.
Ein Bewohner ohne Agent bleibt als Figur im Zustand `home` auf der Karte.

## §5 Tätigkeit: der Hook
Claude Code meldet Zustände selbst (OSC 7501). Welches Werkzeug gerade läuft, meldet nichts. Das liefert
`hooks/castle-hook.sh` als Claude-Code-Hook für `PreToolUse`, `Stop` und `UserPromptSubmit`:
- Sofort beenden, wenn `HC_TERMINAL_ID` fehlt (Sitzung läuft nicht in Herdr).
- Eingabe ist JSON auf der Standardeingabe (`tool_name`, `tool_input`; bei `Stop` `last_assistant_message`).
- Klassen:
  | Tätigkeit | Werkzeuge |
  |---|---|
  | `code` | `Edit`, `Write`, `MultiEdit`, `NotebookEdit` |
  | `read` | `Read`, `Grep`, `Glob`, `LS` |
  | `research` | `WebSearch`, `WebFetch` |
  | `plan` | `TodoWrite`, `EnterPlanMode`, `ExitPlanMode`, `AskUserQuestion`; Ereignis `UserPromptSubmit` |
  | `delegate` | `Agent`, `Task`, `SendMessage`, `Workflow` |
  | `test` | `Bash`, wenn der Befehl auf `\b(pytest|unittest|node --test|npm (run )?test|pnpm test|yarn test|vitest|jest|cargo test|go test|make (test|check)|ctest|phpunit|rspec|tox)\b` passt |
  | `shell` | jedes andere `Bash`, alle `mcp__…`, alles Unbekannte |
  | `rest` | Ereignis `Stop` |
- Nur schreiben, wenn sich die Klasse geändert hat: letzte Klasse in `${XDG_RUNTIME_DIR:-/tmp}/castle/<terminal>.act`.
- Schreiben im Hintergrund, damit Claude nicht wartet: `hc label "$HC_TERMINAL_ID" castle.act=… castle.tool=… &`.
- Bei `Stop` zusätzlich `castle.last`.
- Jedes Ereignis als Zeile an `~/.local/state/castle/events.jsonl`:
  `{"ts":<unix ms>,"terminal":"t7","event":"tool"|"stop"|"prompt","act":"code","tool":"Edit"}` (Grundlage der Statistik).
- Laufzeit des Hooks unter 30 ms, keine Ausgabe, Rückgabe immer 0. Er darf Claude nie stören.
Einbau: `tools/castle hooks install` trägt den Hook in eine Einstellungsdatei ein (Sicherung, mehrfaches
Ausführen ändert nichts, `uninstall` entfernt genau diese Einträge). Ziel ist standardmäßig eine Datei im
Projekt (`hooks/settings.castle.json`), benutzt mit `claude --settings <datei>`. `~/.claude/settings.json` nur
mit `--real` nach Freigabe. Der Hook muss auf jedem Rechner eingebaut sein, auf dem Agenten laufen.

## §6 Aktionen (`src/host/actions.js`)
| Aktion | Aufruf | Hinweis |
|---|---|---|
| `answerKeys(agent, keys)` | `hc(["keys", address, …keys])` | geht auch bei `blocked` |
| `send(agent, text)` | `hc(["send", address, text])` | verweigert bei `blocked`; dann `--force` nur auf ausdrückliche Wahl |
| `interrupt(agent)` | `hc(["interrupt", address])` | |
| `openTerminal(agent)` | §8 | |
| `markSeen(agent)` | laut `plan/facts/S3.md` | „fertig“ als gesehen markieren, ohne das Terminal zu öffnen |
| `startAgent(opts)` | §9 | |
| `label(agent, pairs)` | `hc(["label", address, …])` | |
| `endAgent(agent)` | laut `plan/facts/S3.md` (erwartet `hc kill`) | nur nach Rückfrage |
Nach dem eigenen Tippen in einem Terminal wartet `hc` etwa 3 s, bevor es sendet. Die Oberfläche zeigt
„gesendet …“, bis sich der Zustand ändert. Jede Aktion gibt `{ ok, error }` zurück; Fehler erscheinen als Hinweis.

## §7 Schnellantworten
- Angeboten nur bei `status = blocked`, `kind = permission` und `msg` mit bekanntem Anfang (`approve `,
  `allow network: `). Alles andere bekommt nur „Terminal öffnen“.
- `pure/notices.js: parsePrompt(report)` liefert `{ kind, title, detail, options }`:
  `approve Bash: rm -rf x` → Titel „Bash ausführen?“, Detail der Befehl. `answer: <Frage> (<A> · <B>)` →
  Frage als Detail, Optionen als Liste zum Lesen.
- Tasten für „Ja“ und „Nein“ laut `plan/facts/S3.md` (erwartet: `enter` und `esc`). „Ja, immer“ wird nie
  angeboten. Nichts wird je automatisch bestätigt.
- Bleibt der Agent 5 s nach dem Senden blockiert: Meldung „Hat nicht geklappt“ mit „Terminal öffnen“.
- Empfiehlt `plan/facts/S3.md` den Weg über einen `PermissionRequest`-Hook, ersetzt dieser die Tasten; die
  Oberfläche bleibt gleich.

## §8 Terminal über der Karte
```js
openOverlay({ kind: "dialog", width: 0.92, height: 0.9, key: "castle-terminal", layout: { type: "column", children: [
  { type: "block", size: { px: 34 }, content: { mod: "castle", props: { role: "termbar", terminal: address } } },
  { type: "block", content: { terminal: address } } ] } });
```
- Ein `dialog` gibt seinem Terminal die Tastatur von selbst. `Esc` geht an das Programm im Terminal.
- Schließen: mitgelieferte Tasten `ctrl-shift-w` und `ctrl-shift-x`, eigene Taste laut `plan/facts/S2.md` auf
  `castle.close-terminal`, Knopf in der Leiste, Klick neben das Fenster.
- Rolle `termbar` (34 px hohe Leiste): Porträt, Name, Aufgabe, Zustand, Zahl wartender Hinweise (aus
  `shared("castle.notices")`), Tastenhinweis zum Schließen, Schließen-Knopf. Ihr `close()` ruft
  `run("castle.focus")`.
- Solange das Terminal offen ist: `world.mode = "terminal"`, Animations-Takt aus, gedrückte Tasten gelöscht.
- Ausweichweg (R3): Stapel im Layout `[karte, { "agent": "focused" }]` mit `layout.select` und `agent.focus`.

## §9 Agenten starten
- **Aus dem Mod (Befehlsmenü):**
  `exec("herdr-app", ["do", "tab.new", JSON.stringify({ space, name, folder, argv, task })])` liefert
  `{ space, tab, terminal }`, danach `hc label <terminal> castle.char=… castle.task=…`.
  `argv` = `["claude", "--append-system-prompt-file", <persona>, "-n", <Name>, …optionen]`.
  `tab.new` nimmt der Karte den Fokus: danach neu fokussieren.
- **Von der Befehlszeile und vom Orchestrator-Agenten:** `tools/castle dispatch` ruft
  `hc run --bg --keep --json --label herdr.space=<id> --label herdr.tab=<id oder neu> --label castle.char=<id>
  --label castle.task=<name> --cwd <ordner> [--outlive-parent] -- claude --append-system-prompt-file <persona> -n <Name> "<aufgabe>"`.
  Kennungen in Labels ohne Rechner-Präfix. Ob `claude` ohne interaktive Shell gefunden wird: `plan/facts/S3.md`.
- Persona-Datei: der installierte Pfad `<App-Home>/data/castle/build/characters/<id>/persona.md`.
- Die App meldet Kinder eines Agenten nicht selbst („braucht dich“ bleibt aus). Der Mod erzeugt seine Hinweise
  immer selbst aus `terminals()`.

## §10 Toasts
Die App zeigt eigene Toasts unten rechts. Die Welt zeichnet ihre Hinweise selbst oben rechts. Das Layout nennt
als Toast-Mod `castle-toast`: Er schließt seine Überlagerung sofort und reicht den Text als Befehl
`castle.notice` an die Welt weiter (genaue Form laut `plan/facts/S2.md`). Meldungen der App wie
„Layout changed elsewhere“ erscheinen so als normaler Hinweis.

## §11 Tasten in `keys.json`
Nur Akkorde, nie einzelne Buchstaben außerhalb von `mod:castle`. Vorgesehen:
| Abschnitt | Zweck |
|---|---|
| `layout:castle` | Notfall „Fokus auf die Karte“ → `castle.focus` |
| `global` | Terminal über der Karte schließen → `castle.close-terminal`; Wechsel klassische Ansicht ↔ Welt |
Die konkreten Akkorde wählt S2 nach Prüfung von `research/src/herdr-app/defaults/keys.json` und trägt sie in
`plan/facts/S2.md` ein. `tools/castle keys install` schreibt sie (Paket C4).

## §12 Fake-Quelle (`src/host/fake.js`)
Für Entwicklung und Tests ohne echte Sitzungen. Ein Szenario ist eine Datei `tests/fixtures/<name>.json`:
```json
{ "spaces": [ { "id": "sp1", "name": "Teichner", "machine": null } ],
  "terminals": [ { "address": "t1", "labels": { "herdr.space": "sp1", "herdr.tab": "tb1", "castle.task": "Sortierbot" },
                   "status": "working", "report": { "state": "working", "msg": "…" }, "reported": true } ],
  "timeline": [ { "at": 2000, "terminal": "t1", "set": { "labels.castle.act": "code" } },
                { "at": 9000, "terminal": "t1", "set": { "status": "blocked",
                  "report": { "state": "blocked", "kind": "permission", "msg": "approve Bash: npm test" } } } ] }
```
Die Form der Einträge entspricht den echten Dumps aus `spike/s3/dumps/`. Im Fake-Modus werden Aktionen nicht
ausgeführt, sondern in `world.fakeLog` aufgezeichnet (im Dump unter `fake_log`) und können per `react` im
Szenario eine Zustandsänderung auslösen: `{ "on": "keys:enter", "terminal": "t1", "set": { "status": "working" } }`.
Pflicht-Szenarien: `basic` (drei Agenten, alle Tätigkeiten nacheinander), `blocked` (Bestätigung, Frage,
Anmeldung, Fehler), `done`, `crowd` (zwölf Agenten, mehr als Bewohner), `two-projects`.
