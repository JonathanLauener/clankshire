# C1 Befehle und Anführerin

**Modell:** Opus · **Braucht:** G3 (Nutzer 2026-11-13: weiterentwickeln) · **Instanz:** `INST=c1` · **Issue:** #68

## Auftrag
In Clankshire startet der Nutzer neue KI-Agenten aus der Welt heraus. Zwei Wege, beide gewünscht: ein
Befehlsmenü (Figur, Projekt, Aufgabe wählen und losschicken) und eine Anführerin, die als echter, dauerhaft
laufender Orchestrator-Agent Arbeit aufteilt und selbst Figuren losschickt. Du baust das Menü, den Befehl
`tools/clankshire dispatch`, den beide Wege benutzen, und richtest die Anführerin ein. Jede gestartete Figur trägt
ihre Persönlichkeit als angehängten System-Prompt.

## Stand 2026-11-13 (geht dem Rest dieses Auftrags vor)
- Schon da: `host/actions.js` `startAgent(opts)` (Spec 03 §9, `herdr-app do tab.new`), benutzt von
  `ui/dialog.js` (um Zeile 743). Baue darauf auf, statt es neu zu schreiben; prüfe, was davon §10 schon abdeckt.
- Tasten: Spec 04 §1 (Tabelle aus K1) ist maßgeblich, Befehle = `O`; neue Tasten nur aus dieser Tabelle,
  Belegung über `keys/clankshire.json` und das Tastenmenü (M1/K1), keine Kollision (Unit-Test in K1).
- Themes: `lager` (Anführerin edda) und neu `buero` (extends lager, `leader: ethan`, Paket T4 läuft
  parallel). Die Anführer-Persona darf nicht an `lager` hängen: `orchestrator.md` je Theme **optional und
  geerbt**; fehlt sie, gilt die `persona.md` der Figur `theme.leader` plus ein theme-neutraler Rollentext
  (Engine-Text, Englisch, in `tools/clankshirelib/` oder `content/`-unabhängig). Spec 01 §5 nachziehen.
- Die Anführerin läuft im Projektordner des Nutzers, nicht in clankshire: Ein Skill unter `.claude/skills/`
  dieses Repos sieht sie dort nicht. Ihre Arbeitsanweisung (Befehle `clankshire roster`/`clankshire dispatch`, Grenzen)
  geht deshalb in den angehängten System-Prompt; `tools/clankshire` muss für sie aufrufbar sein (absoluter Pfad im
  Prompt). Kein Eingriff in `~/.claude`.
- Personas der Figuren sind vom Nutzer so gewollt (freizügig, ohne Sprachgrenzen); sie färben den Ton, nie die
  Gründlichkeit (Stolperfallen unten).
- App-Tests nur hinter der Sperre über `/tmp/claude-1000/-home-deep-clankshire/fc87ba1c-b630-42ef-8e11-7cb979d1c326/scratchpad/e2e_log.sh <worktree> c1 <log> <muster>`
  (ohne FOCUS; zeigt Arbeitsbereich 10 auf DP-1 und stellt zurück). Live-Test mit echtem Agenten nur
  `--model haiku`.

## Lies zuerst
- `plan/specs/04-bedienung.md` §10, §5 (Zeilen „Bewohner ohne Agent“ und „Anführerin“).
- `plan/specs/03-herdr.md` §3, §4, §9. `plan/facts/S3.md` Abschnitt „Festlegungen“ (Starten, Beenden, Pfade).
- `plan/specs/01-inhalte.md` §2 (`persona.md`), §5 (`leader`), §8.
- `mod/clankshire/src/host/actions.js`, `src/ui/dialog.js`, `src/ui/skin.js` (Kopfzeilen).

## Dir gehören
`tools/clankshirelib/cmd_dispatch.py`, `cmd_roster.py`, `cmd_leader.py`, `mod/clankshire/src/ui/dispatch.js`,
`skills/clankshire-orchestrator/`, `content/themes/lager/orchestrator.md`, `tests/tools/test_dispatch*.py`,
`tests/e2e/test_dispatch*.py`. In `host/actions.js` nur `startAgent`, in `registry.js` und `strings/en.js` und `strings/de.js` (gleiche Schlüssel) die Einträge.

## Was zu bauen ist
1. **`tools/clankshire dispatch --char <id|next> --task "<text>" [--title "<kurz>"] [--space <id|name>] [--cwd <ordner>]
   [--mode normal|plan|accept-edits] [--model <name>] [--outlive-parent] [--json] [--dry-run]`:** startet einen
   Agenten nach Spec 03 §9 mit Persona, Namen und Labels, gibt die Terminal-Adresse aus. `next` wählt den
   nächsten freien Bewohner nach Spec 03 §4. Ohne `--space`: der Space des aufrufenden Terminals
   (`HC_TERMINAL_ID`), sonst Fehler mit Hinweis. `--dry-run` zeigt nur den Befehl.
2. **`tools/clankshire roster [--space …] [--json]`:** Bewohner des Projekts mit Zustand (frei, arbeitet, wartet,
   fertig), Aufgabe, Terminal. Grundlage für die Anführerin.
3. **`tools/clankshire leader start|status|stop [--space …]`:** startet den Orchestrator-Agenten des Projekts
   (Label `clankshire.role=orchestrator`, Figur `theme.leader`, Persona aus dem Thema, dauerhaft:
   `--keep`), höchstens einer je Projekt.
4. **Persona der Anführerin** `content/themes/lager/orchestrator.md` und Skill
   `skills/clankshire-orchestrator/SKILL.md`: Sie zerlegt Aufträge, prüft mit `clankshire roster`, wer frei ist, schickt
   mit `clankshire dispatch` los, hält Aufgaben klein und unabhängig, gibt jeder Figur einen vollständigen Auftrag
   (Ziel, Ordner, Abnahme), verfolgt den Stand über `clankshire roster` und `hc`, fasst für den Nutzer zusammen,
   schreibt selbst keinen Code. Der Skill erklärt die Befehle mit Beispielen und nennt Grenzen (nie mehr
   Figuren als Bewohner frei sind, ohne den Nutzer zu fragen).
5. **Befehlsmenü** als Panel nach Spec 04 §10 mit beiden Reitern. Start über `actions.startAgent` (aus dem Mod:
   Weg laut Fakten). Danach läuft die Figur erst zur Anführerin, dann an die Arbeit (Ereignis an die Regie über
   ein kurzes Zwischenziel). Fehler beim Start als Hinweis mit Text.
6. **Verdrahten:** Dialog „Auftrag geben“ öffnet das Menü mit vorgewählter Figur; Dialog „Befehle“ öffnet das
   Menü; „Mit ihr sprechen“ öffnet das Terminal der Anführerin und startet sie vorher, falls sie nicht läuft.

7. **„Folge mir“ (Wunsch des Nutzers, PLAN §13):** Eintrag „Follow me / Folge mir“ im Aktionsmenü der Dialogansicht; die
   Figur folgt dem Spieler mit Abstand, auch über Karten und Innenräume, und arbeitet weiter; „Stop following / Nicht
   mehr folgen“ schickt sie zurück. Mehrere Figuren möglich; Zustand im Dump (`follow`).

## Abnahme
- `python3 -m unittest discover -s tests/tools -p 'test_dispatch*'` grün (mit Schein-`hc`): erzeugter Befehl für
  jede Option, `next` nach der Zuteilungsregel, Aufgabe mit Anführungszeichen und Zeilenumbruch bleibt heil,
  fehlender Space gibt eine klare Meldung, zweite Anführerin wird abgelehnt.
- `INST=c1 python3 tools/e2e.py dispatch` grün (Fake): Formular ausfüllen und losschicken zeichnet `startAgent`
  mit Figur, Projekt, Titel, Aufgabe, Modus auf; die Figur geht über die Anführerin zur Arbeit; ein vergebener
  Bewohner steht nicht in der Auswahl.
- Live-Test im Bericht (kleinstes Modell): `clankshire dispatch --char next --task "Lies README.md und fasse in
  einem Satz zusammen"` in der Instanz: Figur erscheint mit Label `clankshire.char` und `clankshire.task`, Persona ist
  aktiv (die Antwort trägt den Ton der Figur), Titel stimmt. `clankshire leader start`, dann der Anführerin den
  Auftrag geben, zwei Figuren mit je einer Ein-Satz-Aufgabe loszuschicken: Beide erscheinen.

## Stolperfallen
- Aufgaben als Argumentliste übergeben, nie in einen Shell-String kleben.
- Kennungen in Labels ohne Rechner-Präfix; eine unbekannte Kennung legt einen neuen Space oder Tab an.
- `tab.new` nimmt der Karte den Fokus: danach neu fokussieren.
- Kinder eines Agenten enden mit dem Elternteil, außer mit `--outlive-parent`. Für Figuren der Anführerin setzen.
- Die Persona färbt nur den Ton. Sie darf Gründlichkeit und Arbeitsregeln nie abschwächen.
