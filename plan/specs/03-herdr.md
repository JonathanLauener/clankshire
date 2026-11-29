# Spec 03: Anbindung an Herdr und Claude Code

Grundlage: `research/tech-input-data-multiplayer.md` Abschnitte 2, 3, 5, 6, 7. Geprüfte Werte: `plan/facts/S3.md`
und `plan/facts/S2.md`. Bei Widerspruch gelten die geprüften Werte.

## §1 Datenquellen
| Quelle | Wofür |
|---|---|
| `terminals()` | einzige Quelle für Agenten: roher Zustand `status`, Bericht (`report`: `state`, `kind`, `progress`, `title`, `msg`), `labels`, `parent`, `turn`, `cwd`, `foreground`. Höchstens 500 ms alt. `status_ms` ist immer `null` (S3) |
| `spaces()` | Projekte, mit `machine` (null = dieser Rechner) und Tabs |
| `focused()` | Auslöser für das Zurückholen des Fokus |
| `settings()` | `zoom`, `sounds.enabled` |
| `window()` | `active` (Animationen anhalten) |
`agents()` und `panes()` werden nicht benutzt (keine Labels, kein Bericht). Nur `src/host/herdr.js` ruft diese
Funktionen auf. Es liefert dem Rest einen einzigen Schnappschuss `{ terminals, spaces, focused, settings, window }`
aus der echten Quelle oder aus der Fake-Quelle (§12).

Geprüft (S3): Der Mod sieht Label-Änderungen nur im 500-ms-Takt, Zwischenwerte gehen verloren (vom `hc label` bis
`terminals()` Median 330 ms, höchstens 565 ms). `render()` läuft nicht, solange das Fenster nicht gezeichnet wird
(verdeckt, anderer Arbeitsbereich, Sperre). Hinweise und Töne entstehen deshalb im Logik-Takt (Spec 02 §5), nie
im Render.

## §2 Agent-Datensatz (Ergebnis von `pure/model.js`)
```
Agent = {
  id,            // Adresse ohne Rechner-Präfix: "t7"
  address,       // volle Adresse für hc: "burg/t7" oder "t7"
  machine,       // "burg" oder null
  project,       // Projektschlüssel (Spec 05 §2)
  spaceName, tab, tabName,
  char,          // Label clankshire.char oder null
  role,          // Label clankshire.role ("orchestrator") oder null
  task,          // Label clankshire.task, sonst tabName, sonst report.title
  activity,      // Label clankshire.act, eine der acht Tätigkeiten, oder null
  status,        // "idle" | "working" | "blocked" | "done" | "error"
  kind,          // "permission" | "question" | "auth" | null (nur bei blocked)
  msg, progress, // aus report
  last,          // Label clankshire.last (Klartext) oder null
  starting,      // true: clankshire.char gesetzt, aber noch kein Zustand (Start, Vertrauens-Dialog)
  turn, statusMs, parent, cwd, program,   // program = program.key
  created        // created_ms des Terminals (Sortierung in §4 Regel 2)
}
```
Regeln (geprüft in S3):
- **Agent** ist ein Terminal, das läuft, `labels["herdr.space"]` trägt und entweder `status != null` hat oder das
  Label `clankshire.char`. `reported` taugt nicht (bleibt nach Claudes Ende wahr). Normale Shells erscheinen nicht.
  `clankshire.char` mit `status == null` und `foreground.name == "claude"` heißt `starting = true`: Die Figur bietet
  nur „Terminal öffnen“ an.
- **Beendet** (S2, S3): Ein Terminal aus `tab.new` lebt nach Claudes Ende als Shell weiter, `clankshire.*` bleibt
  stehen (`spike/s3/dumps/exited-to-shell.json`: `status: null`, `foreground.name: "bash"`,
  `program.agent: false`). Darum ist ein Terminal mit `status == null` und `foreground.name != "claude"` **kein
  Agent**, sobald `turn > 0` oder es älter als 15 s ist (`now - created_ms`; deckt die Zeit, bevor die Hülle
  `claude` startet). Das ergibt `agent.gone`. Startet der Nutzer in dieser Shell wieder `claude`, ist es mit
  derselben Figur wieder ein Agent. Umsetzung in `normalizeAgents` (hat `now`), Nacharbeit an `pure/model.js` in B1.
- **`status`** aus dem rohen `terminals()[i].status`: `blocked` → `blocked`; `error` → `error`; `working` →
  `working`; sonst `done`, wenn `turn > Number(labels["herdr.seen"])`, sonst `idle`. Fehlt `herdr.seen`, gilt
  `done` bei `turn > 0`.
- **`statusMs`**: Zeitpunkt, zu dem der Mod diesen Zustand zuerst gesehen hat (das Modell bekommt ihn als
  Argument), Ersatz `spaces()[].tabs[].changed_at`.
- **`task`**: `clankshire.task`, sonst der Tabname nur wenn der Tab `named` ist (Tabs aus `hc run` heißen nach ihrer
  Nummer), sonst `report.title`.
- **`activity`** nur bei `status = working`, sonst `null` (bei `error` steht noch der alte Wert, weil kein `Stop`
  kommt). **`last`** nur bei `done` und `idle`, sonst `null` (während des nächsten Zugs ist es veraltet).

## §3 Labels (Namensraum `clankshire.`)
Labels liegen am Terminal, sind für alle verbundenen Clients sichtbar und verschwinden mit dem Terminal.
| Label | Schreibt | Inhalt |
|---|---|---|
| `clankshire.char` | Mod bei der Zuteilung, `clankshire dispatch` | Kennung der Figur |
| `clankshire.task` | `clankshire dispatch`, Befehlsmenü | kurzer Aufgabenname für das Namensschild (höchstens 40 Zeichen) |
| `clankshire.role` | `clankshire leader` | `orchestrator` |
| `clankshire.dispatch_model` | `clankshire leader start --dispatch-model` (C1) | Modell der Figuren, die die Anführerin ohne `--model` losschickt |
| `clankshire.act` | Hook | Tätigkeit |
| `clankshire.tool` | Hook | Name des letzten Werkzeugs |
| `clankshire.last` | Hook bei `Stop` | Anfang der letzten Antwort als Klartext UTF-8 (kein base64), Leerraum zu einem Leerzeichen zusammengezogen, höchstens 300 Codepunkte. Bei `SessionEnd` entfernt |
| `clankshire.ask` | `PermissionRequest`-Hook (optional, nicht im MVP) | Werkzeug, solange der Hook auf eine Antwort wartet |
Schreiben aus dem Mod: `hc(["label", address, "clankshire.char=mira"])`. Label-Werte nehmen jedes UTF-8 an
(Umlaute, Zeilenumbruch, `=`, Emoji; S3).
Terminals mit Labels von vor der Umbenennung (`castle.<name>`): `pure/model.js` liest `castle.<name>`, solange
`clankshire.<name>` fehlt oder leer ist (Figur und Aufgabe laufender Agenten bleiben).

## §4 Zuteilung von Figuren
1. Trägt der Agent `clankshire.char` und gibt es die Figur: Sie gilt. Tragen zwei Agenten desselben Projekts dieselbe
   Figur, behält der mit der kleineren Terminal-Nummer sie, der andere wird wie unbeschriftet behandelt.
2. Unbeschriftete Agenten eines Projekts, nach Erstellzeit sortiert, bekommen der Reihe nach den nächsten freien
   Bewohner der Projektkarte (`residents` aus `world.json`, sonst aus der Karte). Die Anführerin (`theme.leader`)
   wird nur an Agenten mit `clankshire.role=orchestrator` vergeben.
   Ein Bewohner, dessen Name als `clankshire.char` an einem beendeten Terminal desselben Projekts steht (Agent zur Shell
   zurückgekehrt, §2), ist **reserviert**: Regel 2 vergibt ihn erst, wenn kein anderer Bewohner frei ist (B1
   Nacharbeit 1). So bekommt eine Shell, in der der Nutzer wieder `claude` startet, ihre Figur zurück; ein
   arbeitender Agent verliert seine Figur nur, wenn die Bewohner ausgegangen waren (dann gilt Regel 1 wie
   geschrieben). Tragen mehrere beendete Terminals denselben Namen (das entsteht, wenn ein reservierter Bewohner
   ausgegeben wurde, sonst nur von außen: Labels von Hand, eine Fassung vor dieser Regel), bekommt ihn das erste, das
   wieder startet; startet danach eines mit kleinerer Terminal-Nummer, gilt auch hier Regel 1 wie geschrieben.
   Die Regel hängt nur an Labels, die alle Clients sehen, und ist darum auf allen gleich.
3. Sind alle Bewohner vergeben: Figur `theme.fallback_character` mit Namen aus `extra_name` des Themes je Sprache (T1; im Theme `lager` „Mercenary 1“/„Söldner 1“ …, Standard „Agent 1“) und so weiter
   (Kennung `extra-<terminal-id>`), kein Label.
4. Der Mod schreibt die Zuteilung aus 2 als Label. Weil alle Clients dieselbe Regel anwenden, kommen sie zum
   selben Ergebnis; nach dem Schreiben gilt 1.
Ein Bewohner ohne Agent bleibt als Figur im Zustand `home` auf der Karte.

## §5 Tätigkeit: der Hook
Claude Code meldet Zustände selbst (OSC 7501). Welches Werkzeug gerade läuft, meldet nichts. Das liefert
`hooks/clankshire-hook.sh` als Claude-Code-Hook für `PreToolUse`, `Stop`, `UserPromptSubmit` und `SessionEnd`
(echte Eingaben: `spike/s3/hook-inputs/`):
- Alter Pfad `hooks/castle-hook.sh` (Einstellungen von vor der Umbenennung) startet den Hook weiter;
  `clankshire hooks install` ersetzt solche Einträge. Der Hook verschiebt `~/.local/state/castle` einmal nach
  `~/.local/state/clankshire`, wenn `CLANKSHIRE_STATE_DIR` nicht gesetzt ist und der neue Ordner fehlt.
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
  | `rest` | Ereignis `Stop` (mit nicht leerem `background_tasks`: `delegate`) |

  `PreToolUse` mit `agent_id` (Werkzeug eines Unter-Agenten) zählt als `delegate`. `ToolSearch` ändert nichts.
  `SessionEnd` entfernt `clankshire.act`, `clankshire.tool` und `clankshire.last`.
- Felder mit einem einzigen `jq`-Aufruf lesen, Trennzeichen `\037` (ein Tabulator fasst leere Felder zusammen).
- Nur schreiben, wenn sich die Klasse geändert hat: letzte Klasse in
  `${XDG_RUNTIME_DIR:-/tmp}/clankshire/<HC_SESSION>/<terminal>.<session_id>.act` (Terminal-Kennungen wiederholen sich
  nach einem Core-Neustart).
  Inhalt `<act>/<tool>`; nach `SessionEnd` bleibt `end/` stehen, damit ein verspätetes `hc` die Labels wieder
  entfernt. Der Schreiber im Hintergrund liest den Zwischenspeicher nach jedem `hc` erneut und schreibt nach, falls
  er sich geändert hat (sonst überschreibt ein spätes `hc` den neueren Stand). Jedes `hc` endet nach
  `CLANKSHIRE_HC_TIMEOUT` Sekunden (Standard 5). `clankshire.tool` trägt auch bei Unter-Agenten den echten Werkzeugnamen.
- Schreiben im Hintergrund, damit Claude nicht wartet: `hc label "$HC_TERMINAL_ID" clankshire.act=… clankshire.tool=… &`.
- Bei `Stop` zusätzlich `clankshire.last`.
- **Verlauf für die Dialogansicht** (G2, Umsetzung B3): Der Hook hängt jede Eingabe (`UserPromptSubmit`, Feld
  `prompt`) und jede ganze Antwort (`Stop`, `last_assistant_message`, ungekürzt) als Zeile an
  `${CLANKSHIRE_STATE_DIR:-~/.local/state/clankshire}/history/<HC_SESSION>/<terminal>.jsonl` an:
  `{"ts":…,"session":"<session_id>","role":"user"|"agent","text":"…"}`. Je Datei höchstens 200 Einträge oder
  1 MB (älteste fallen weg). Nur lokal; über Rechner hinweg später über den Dienst (Spec 05). Die Dialogansicht
  liest daraus die ganze letzte Antwort und den Verlauf der laufenden Sitzung.
- Jedes Ereignis als Zeile an `${CLANKSHIRE_STATE_DIR:-~/.local/state/clankshire}/events.jsonl` (Tests lenken
  `CLANKSHIRE_STATE_DIR` und `XDG_RUNTIME_DIR` ins Projekt um):
  `{"ts":<unix ms>,"terminal":"t7","event":"tool"|"stop"|"prompt"|"end","act":"code","tool":"Edit","hcs":"clankshire-x"}`
  (Grundlage der Statistik; `hcs` = `HC_SESSION` als einfache Kennung, seit E3, weil sich Terminal-Kennungen über
  Cores wiederholen). `ToolSearch` schreibt weder Label noch Zeile. In dieselbe Datei schreibt genau ein Client
  (Spec 04 §13, `systems/stats.js` über `tools/clankshire stats --log`) Beginn und Ende jeder Blockade seiner Agenten:
  `{"ts","terminal","event":"block"|"unblock","hcs","char","project","kind"}`; nur Agenten dieses Rechners im lokalen
  Realm oder, mit `shared_core: "self"`, alle Agenten dieses Rechners (Spec 05 §6). Die Auswertung
  (`tools/clankshire stats`) schreibt nur `stats.json`.
- Laufzeit des Hooks unter 30 ms, keine Ausgabe, Rückgabe immer 0. Er darf Claude nie stören.
Einbau: `tools/clankshire hooks install` trägt den Hook in eine Einstellungsdatei ein (Sicherung, mehrfaches
Ausführen ändert nichts, `uninstall` entfernt genau diese Einträge). Ziel ist standardmäßig eine Datei im
Projekt (`hooks/settings.clankshire.json`), benutzt mit `claude --settings <datei>`. `~/.claude/settings.json` nur
mit `--real` nach Freigabe. Der Hook muss auf jedem Rechner eingebaut sein, auf dem Agenten laufen.

## §6 Aktionen (`src/host/actions.js`)
| Aktion | Aufruf | Hinweis |
|---|---|---|
| `answerKeys(agent, keys)` | `hc(["keys", address, …keys])` | geht auch bei `blocked` |
| `send(agent, text)` | `hc(["send", address, text])` | verweigert bei `blocked` (Exit 9). `--force` nie bei `kind = permission`: Das Enter bestätigt dort den Befehl (S3). Bei `question` nur auf ausdrückliche Wahl |
| `interrupt(agent)` | `hc(["interrupt", address])` | |
| `openTerminal(agent)` | §8 | |
| `markSeen(agent)` | `hc(["label", address, "herdr.seen=" + turn])` | „fertig“ als gesehen markieren, ohne das Terminal zu öffnen; die App zeigt den Agenten sofort `idle` |
| `startAgent(opts)` | §9 | |
| `label(agent, pairs)` | `hc(["label", address, …])` | |
| `endAgent(agent)` | `hc(["kill", address])` (gleichwertig `run("terminal.kill", { terminal })`) | nur nach Rückfrage |
Nach dem eigenen Tippen in einem Terminal wartet `hc` etwa 3 s, bevor es sendet. Die Oberfläche zeigt
„gesendet …“, bis sich der Zustand ändert. Jede Aktion gibt `{ ok, error }` zurück; Fehler erscheinen als Hinweis.

## §7 Schnellantworten
- Bekannte Anfänge von `msg` (S3): `approve Bash: `, `approve Update: `, `approve Write: `, `approve plan`, `answer: `.
- Angeboten nur bei `status = blocked`, `kind = permission` und `msg` mit `approve Bash: `, `approve Update: ` oder
  `approve Write: `. `approve plan` (dort schaltet `enter` auf auto mode), Fragen und alles andere bekommen nur
  „Terminal öffnen“.
- `pure/notices.js: parsePrompt(report)` liefert `{ kind, title, detail, options }`:
  `approve Bash: rm -rf x` → Titel „Bash ausführen?“, Detail der Befehl. `answer: <Frage> (<A> · <B>)` →
  Frage als Detail, Optionen als Liste zum Lesen.
- Tasten (S3): „Ja“ = `enter`, „Nein“ = `esc`, gesendet mit `hc keys`. Nach `esc` ist der Agent `idle`, nicht
  `done`. „Ja, immer“ wird nie angeboten. Nichts wird je automatisch bestätigt.
- Bleibt der Agent 5 s nach dem Senden blockiert: Meldung „Hat nicht geklappt“ mit „Terminal öffnen“.
- Nach „Nein“ ist der Agent roh `idle`, die Zustandsregel (§2) ergibt aber `done` (`turn` ist gestiegen). Darum
  ruft die Oberfläche nach einer Schnellantwort „Nein“, sobald der Agent nicht mehr `blocked` ist, `markSeen`
  auf: Die Figur jubelt nicht, es kommt kein Hinweis „fertig“.
- Empfiehlt `plan/facts/S3.md` den Weg über einen `PermissionRequest`-Hook, ersetzt dieser die Tasten; die
  Oberfläche bleibt gleich.

## §8 Terminal über der Karte
```js
openOverlay({ kind: "dialog", width: 0.92, height: 0.9, key: "clankshire-terminal", layout: { type: "column", children: [
  { type: "block", size: { px: 34 }, content: { mod: "clankshire", props: { role: "termbar", terminal: address } } },
  { type: "block", content: { terminal: address } } ] } });
```
- Ein `dialog` gibt seinem Terminal die Tastatur von selbst (das erste Zeichen kommt erst ab etwa 5 ms nach dem
  Öffnen an). `Esc` geht an das Programm im Terminal.
- Schließen: `ctrl-shift-w` und `ctrl-shift-x` (in `layout:clankshire` auf `clankshire.close-terminal`, §11), Knopf in der
  Leiste, Klick neben das Fenster, `closeOverlay(id)`. Das Ende des Programms schließt den Dialog nur bei Terminals
  aus `hc run`: `tab.new`/`space.new` hüllen `argv` in `bash -ic "$@"; exec "$0" -i`, nach Claudes Ende läuft die
  Shell im selben Terminal weiter. Darum schließt die Welt bei `agent.gone` (Regel „beendet“, §2) den Dialog mit
  `closeOverlay` und meldet „<Name> ist gegangen“. Die Shell bleibt in ihrem Tab (kein `hc kill`).
- Rolle `termbar` (34 px hohe Leiste): Porträt, Name, Aufgabe, Zustand, Zahl wartender Hinweise (aus
  `shared("clankshire.notices")`), Tastenhinweis zum Schließen, Schließen-Knopf. Ihr `close()` ruft
  `run("clankshire.closed:" + props().overlay)`, aber nur, wenn die Karte im gezeigten Layout steht (`layout()`
  durchsuchen; sonst Fehler-Toast der App). Beim Start und auf den Befehl `hello` meldet sie sich mit
  `run("clankshire.termbar:<overlay-id>:<terminal>")`. Die Leiste liest `nextCommand()` nur für `hello` und ignoriert
  alle anderen Befehle (jede gezeigte Kopie bekommt jeden Befehl; Spec 02 §11).
- Der Dialog überlebt die Karte nicht: `close()` der Karte schließt ihren Dialog (ein Layoutwechsel ruft `close()`,
  schließt Dialoge aber nicht selbst). Ein Hot-Reload ruft `close()` nicht: Eine neue Karte schickt 150 ms nach
  `init` `hello` an die Leisten und schließt jeden Dialog, der nicht ihrer ist.
- Solange das Terminal offen ist: `world.mode = "terminal"`, Animations-Takt aus (spart etwa 2 Prozentpunkte CPU,
  solange der Agent schreibt), gedrückte Tasten gelöscht. Verliert das Terminal die Tastatur (Palette, Klick auf
  die Leiste), holt sie der Weg „terminal“ zurück (Spec 02 §10).
- `kind: "window"` nicht verwenden: nimmt die Tastatur erst nach einem Klick und ist nicht modal.
- Ausweichweg (R3): Stapel im Layout `[karte, { "agent": "focused" }]` mit `layout.select` und `agent.focus`, nur mit
  eigener Buchführung und ohne Weg „verloren“ (eine versteckte Karte bekommt keine Befehle, ihr Weg „verloren“
  nimmt dem Agent-Terminal die Tastatur).

## §9 Agenten starten
- **Aus dem Mod (Befehlsmenü):**
  `exec("herdr-app", ["do", "tab.new", JSON.stringify({ space, name, folder, argv, task })])` liefert
  `{ space, tab, terminal }`, danach `hc label <terminal> clankshire.char=… clankshire.task=…`.
  `argv` = `["claude", "--append-system-prompt-file", <persona>, "-n", <Name>, …optionen]`.
  `tab.new` nimmt der Karte den Fokus: danach neu fokussieren.
- **Von der Befehlszeile und vom Orchestrator-Agenten:** `tools/clankshire dispatch` ruft
  `hc run --bg --json --label herdr.space=<id> --label herdr.tab=<neue kennung> --label herdr.seen=0
  --label clankshire.char=<id> --label clankshire.task=<name> --cwd <ordner> [--outlive-parent] -- claude
  --append-system-prompt-file <persona> -n <Name> "<aufgabe>"`, danach
  `herdr-app do tab.rename '{"id":"<neue kennung>","name":"<name>"}'`. Kennungen in Labels ohne Rechner-Präfix.
- Unterschied (S3, S2): `tab.new` hält die Shell nach Claudes Ende offen (Hülle `bash -ic "$@"; exec "$0" -i`;
  Labels bleiben ohne `SessionEnd`-Hook stehen), `hc run` beendet das Terminal mit Claude. Aus einem Agenten gestartete Kinder tragen `parent` und sterben ohne
  `--outlive-parent` mit ihm.
- Optionen (C1): Modus `plan` → `--permission-mode plan`, `accept-edits` → `--permission-mode acceptEdits`; `--model
  <name>` an `claude`. `clankshire dispatch` ohne `--space` nimmt den Space des aufrufenden Terminals (`HC_TERMINAL_ID`,
  dessen `herdr.space`), sonst Fehler. Ein `--space`, den `herdr-app ls` nicht nennt, gilt nur, wenn `hc` Terminals
  mit dieser Kennung kennt; antwortet die App nicht und kennt `hc` keine, Fehler (Rückgabe 1), nie raten. Ordner ohne
  `--cwd`: ruft die Anführerin, ihr eigener Ordner; sonst der Ordner des Spaces (`herdr-app ls`), sonst der des
  Terminals mit der kleinsten Nummer im Space, sonst das Arbeitsverzeichnis des Aufrufers. Die Aufgabe steht nach
  `--` als letztes Element (eine Aufgabe, die mit `-` beginnt, ist nie eine Option). `--char next` wählt den ersten freien Bewohner nach §4 (die Anführerin nie, reservierte zuletzt).
  Ruft die Anführerin selbst (`clankshire.role=orchestrator` am aufrufenden Terminal), setzt `dispatch` `--outlive-parent`.
- Anführerin (C1): `clankshire leader start` = `hc run --bg --json --keep --no-parent` mit denselben Labels plus
  `clankshire.role=orchestrator`, `clankshire.task` = ihre Rolle aus dem Theme (mit `--dispatch-model <m>` auch
  `clankshire.dispatch_model=<m>`: das Modell ihrer Figuren, wenn sie keins nennt), im Ordner des Spaces, `claude
  --append-system-prompt-file <App-Home>/data/clankshire/leader/<projekt>.md --allowedTools "Bash(<clankshire> roster:*),
  Bash(<clankshire> dispatch:*),Bash(hc ls:*),Bash(hc get:*),Bash(hc read:*),Bash(hc wait:*)" -n <Name>` (Spec 01 §5).
  `<projekt>` ist der Projektschlüssel mit `_` für jedes Zeichen außer `[A-Za-z0-9_.-]` (`local:sp1` → `local_sp1`).
  Höchstens eine je Projekt: Prüfen und Starten laufen unter einer exklusiven Sperre
  (`<App-Home>/data/clankshire/leader/<projekt>.lock`); ein zweiter Start wird abgelehnt (Rückgabe 1), mit `--ensure` nur
  ihre Adresse; `--ensure --task <text>` stellt den Text dann mit `hc send` zu (abgelehnt, solange sie auf eine
  Entscheidung wartet: Rückgabe 1). Der Mod („Mit der Leitung sprechen“, Text an die Leitung) startet sie nur über
  diesen Befehl (`--task=<text>` als ein Element), wenn `<App-Home>/data/clankshire/tools.json` ihn nennt; fehlt die
  Datei, startet er sie nicht und zeigt einen Hinweis (eine Leitung ohne ihre Befehle würde die echte blockieren).
  Während ein Leitungs-Start für einen Space läuft, startet der Mod keinen zweiten.
- Persona-Datei: der installierte Pfad `<App-Home>/data/clankshire/build/characters/<id>/persona.md`.
- Die App meldet Kinder eines Agenten nicht selbst („braucht dich“ bleibt aus). Der Mod erzeugt seine Hinweise
  immer selbst aus `terminals()`.

## §10 Toasts
herdr-app 0.1.14 kannte die Layout-Wurzel-Option `"toast"` nicht; ein eigener Ordner `mods/toast` wirkt nur bis zum
nächsten Start, dann stellt die App ihren Toast wieder her (S2 Nr. 10). 0.1.15 kennt die Option (V1 geprüft: `notify()`
und App-Toasts erreichen die Senke nach 9 ms mit `{title, body, level, overlay}`, `timeout` und `action` nur wenn
gesetzt). Bis der Nutzer den Einbau beschließt, gibt es im MVP weiter **keine Toast-Senke**:
App-Toasts (Befehlsfehler, „<Name> needs you“) erscheinen unten rechts im mitgelieferten Stil. Die Welt zeichnet ihre
Hinweise selbst oben rechts und baut sie immer aus `terminals()` (§9), nie aus App-Toasts.
Einbau (ab 0.1.15 möglich): `"toast": "clankshire-toast"` im Layout, Senke nach
`spike/s2/mods/s2toast/` (sofort `closeOverlay`, vorher
`run("clankshire.notice:" + encodeURIComponent(JSON.stringify(props())))`).

## §11 Tasten in `keys.json`
Nur Akkorde, nie einzelne Buchstaben außerhalb von `mod:clankshire`. Festgelegt vom Nutzer bei G2, Wechsel-Akkord seit K1
(2026-11-12, vom Nutzer bestätigt) `ctrl-escape` statt `ctrl-g` (`keys/clankshire.json`;
der Vorschlag aus S2 steht in `spike/s2/keys.clankshire.json`):
| Abschnitt | Taste | Aktion | Zweck |
|---|---|---|---|
| `layout:clankshire` | `ctrl-space` | `clankshire.focus` | Tastatur auf die Karte (Notfall); schließt ein offenes Terminal |
| `layout:clankshire` | `ctrl-q` | `clankshire.close-terminal` | Terminal schließen |
| `layout:clankshire` | `ctrl-shift-w`, `ctrl-shift-x` | `clankshire.close-terminal` | Schutz: ersetzt in der Welt `tab.close`/`pane.close`, damit kein Agent versehentlich beendet wird |
| `layout:clankshire` | `ctrl-escape` | `{"command":"layout.switch","args":{"name":"main"}}` | Welt → klassische Ansicht (`close()` der Karte schließt ein offenes Terminal) |
| `global` | `ctrl-escape` | `{"command":"layout.switch","args":{"name":"clankshire"}}` | jede andere Ansicht → Welt |
| `mod:clankshire` | `tab`, `shift-tab` | `clankshire.tab` | Tab nimmt der Karte nicht die Tastatur (Spec 02 §10) |
Folgen: `ctrl-escape` erreicht in Herdr kein Programm im Terminal mehr; keines braucht es (`ctrl-g`, bis K1 der
Akkord, öffnet in Claude Code den Prompt im Editor und bleibt dort). `ctrl-space` ist die Standard-Umschalttaste von fcitx5; ob die echte Taste die App erreicht, prüft der
Nutzer (`wtype` geht an fcitx5 vorbei). „Terminal schließen“ steht in `layout:clankshire`, nicht in `global`. `F1` wird
nicht gebunden (Hilfe, Spec 04 §1). Nie `ctrl-shift-u` (fcitx5). Umbelegen im Menü: Paket M1.
`tools/clankshire install` trägt `keys/clankshire.json` in `<home>/keys.json` ein, auch bei `--real` (mit Sicherung);
`tools/clankshire keys install|uninstall|status` (C4) nutzt dieselbe Zusammenführung: die Akkorde aus `client.json`
des Menüs gehen vor, fremde Einträge bleiben, auch einer auf einer Akkord-Taste (der Akkord fällt dann weg wie im
Menü); `uninstall` entfernt nur clankshires Einträge. Befehlszeile: Spec 01 §8.

## §12 Fake-Quelle (`src/host/fake.js`)
Für Entwicklung und Tests ohne echte Sitzungen. Ein Szenario ist eine Datei `tests/fixtures/<name>.json`:
```json
{ "spaces": [ { "id": "sp1", "name": "Teichner", "machine": null } ],
  "terminals": [ { "address": "t1", "labels": { "herdr.space": "sp1", "herdr.tab": "tb1", "clankshire.task": "Sortierbot" },
                   "status": "working", "report": { "state": "working", "msg": "…" }, "reported": true } ],
  "timeline": [ { "at": 2000, "terminal": "t1", "set": { "labels.clankshire.act": "code" } },
                { "at": 9000, "terminal": "t1", "set": { "status": "blocked",
                  "report": { "state": "blocked", "kind": "permission", "msg": "approve Bash: npm test" } } } ] }
```
Die Form der Einträge entspricht den echten Dumps aus `spike/s3/dumps/`. Im Fake-Modus werden Aktionen nicht
ausgeführt, sondern in `world.fakeLog` aufgezeichnet (im Dump unter `fake_log`) und können per `react` im
Szenario eine Zustandsänderung auslösen: `{ "on": "keys:enter", "terminal": "t1", "set": { "status": "working" } }`.
Pflicht-Szenarien: `basic` (drei Agenten, alle Tätigkeiten nacheinander), `blocked` (Bestätigung, Frage,
Anmeldung, Fehler), `done`, `crowd` (zwölf Agenten, mehr als Bewohner), `two-projects`.

Ergänzungen aus B1 (Umsetzung `src/host/fake.js`, `src/host/herdr.js`, `src/systems/agents.js`):
- **Fundort:** `debug:fake:<name>` liest zuerst `<appHome>/data/clankshire/fixtures/<name>.json`, dann
  `tests/fixtures/<name>.json` (eine Entwicklungs-Instanz liegt in `<repo>/.dev/<INST>/home`); ein Name mit `/` ist
  ein Pfad. Weitere Szenarien: `empty` (kein Space, kein Terminal: keine Figur), `residents` (ein Space ohne Agenten:
  die Bewohner stehen zu Hause; zwei Besucher kommen und gehen), `interior` (eine Figur geht ins Zelt und wieder
  hinaus).
- **Befehle:** `debug:fake:<name>:paused` (die Fake-Uhr läuft nur mit `debug:step`), `debug:fake:pause` und
  `debug:fake:play` (anhalten, weiterlaufen), `debug:act:<verb>:<terminal>[:<arg>…]` (eine `hc`-Aktion über die
  Fake-Quelle, wie spätere Pakete sie senden: aufgezeichnet, Reaktionen greifen; Teile per `encodeURIComponent`).
  Solange ein Szenario lädt, warten `debug:step`, `debug:act` und `debug:fake:pause|play` und laufen danach der Reihe
  nach. Falsche Eingaben landen in `errors` und im Dump (`cmd_error`), nie als Fehler des Systems.
- **Zeitleiste:** außer `set` auch `{ "at": ms, "add": <terminal> }` (Terminal kommt hinzu), `{ "at": ms, "terminal":
  "t1", "remove": true }` (Terminal verschwindet) und `{ "at": ms, "focused": {…} }` (Fokus wechselt). `set` setzt
  `labels.<key>` einzeln (leer oder `null` entfernt), jeden anderen Pfad über seine Punkte.
- **Reaktionen:** `on` passt auf das Verb, das Verb mit allen Argumenten oder das Verb mit einem Argument;
  `terminal` begrenzt auf das handelnde Terminal; `set`, `add` oder `remove`; `after: <ms>` wirkt so viele Fake-ms
  später. `label` und `kill` ändern den Fake-Zustand wie der Core, `send` an ein blockiertes Terminal ohne `--force`
  endet mit Exit 9 wie `hc`.
