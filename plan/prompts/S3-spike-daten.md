# S3 Prüfen: Daten, Labels, Hook, Antworten, Agenten starten

**Modell:** Opus · **Braucht:** P0 · **Instanz:** `INST=s3` · **Gleichzeitig erlaubt mit:** S1, S2

## Auftrag
Die Welt zeigt KI-Agenten als Figuren. Dafür muss ein Mod den Zustand jedes Agenten lesen, erfahren, welches
Werkzeug gerade läuft, Rückfragen beantworten und neue Agenten starten können. Das ist aus Quelltext abgeleitet,
aber nie ausprobiert. Du prüfst es mit echten Claude-Code-Sitzungen und lieferst geprüfte Fakten sowie echte
Daten-Schnappschüsse, aus denen später Test-Szenarien werden.

## Lies zuerst
- `research/tech-input-data-multiplayer.md` Abschnitte 3, 5, 6, 7 (Zeilen 308–417 und 529–860) samt „Test in
  the spike“.
- `plan/specs/03-herdr.md` ganz (der Vertrag, den deine Ergebnisse bestätigen oder ändern).
- `plan/FACTS.md`.
- Per `grep`: `research/herdr-app-0.1.14/AGENTS.md`, `research/src/herdr-core/` (README, `hc`-Befehle),
  `research/evidence/*.txt`.

## Dir gehören
`spike/s3/` und `plan/facts/S3.md`.

## Was zu tun ist
Ein kleiner Mod `spike/s3/mods/datalab/` schreibt auf Befehl `terminals()`, `spaces()`, `focused()` als JSON nach
`data/datalab/`. Claude-Sitzungen startest du in der Instanz, immer mit dem kleinsten Modell
(`claude --model haiku`) und Ein-Satz-Aufgaben in einem Wegwerf-Ordner unter `spike/s3/work/`.
1. **Schnappschüsse:** `terminals()` einer Claude-Sitzung in jedem Zustand speichern unter `spike/s3/dumps/`:
   arbeitet, Bestätigung für Bash, Bestätigung für Dateiänderung, AskUserQuestion mit drei Optionen,
   Plan-Freigabe, fertig, frei, Unter-Agent läuft, Fehler (falls herstellbar). Mit Spec 03 §2 abgleichen.
2. **Labels:** `hc label <t> clankshire.act=code` von der Shell: Zeit bis zum Neuzeichnen des Mods. Höchstlänge und
   erlaubte Zeichen eines Label-Werts (Umlaute, Leerzeichen, Zeilenumbruch, 300 und 2000 Zeichen, base64).
3. **Hook:** Prototyp `spike/s3/hook.sh` nach Spec 03 §5, eingebunden nur über
   `claude --settings spike/s3/settings.json` (nichts in `~/.claude` ändern). Prüfen: Eingabe-JSON je Ereignis
   (Beispiele speichern), Verzögerung, saubere Claude-Anzeige, Zahl der Label-Schreibvorgänge pro Minute mit
   und ohne „nur bei Änderung“. Kommen `PreToolUse`, `Stop`, `UserPromptSubmit` wie erwartet?
4. **Antworten:** blockiert an einer Bash-Bestätigung: `hc keys <t> enter`, `esc`, `1`, `2`: was bewirkt jede
   Taste? Dasselbe für Dateiänderung, Plan-Freigabe und AskUserQuestion. `hc send` bei `blocked` (erwartet
   Ablehnung), mit `--force`. Die Wartezeit von etwa 3 s nach eigenem Tippen messen.
5. **Gesehen markieren:** Wie verliert ein Agent den Zustand „fertig“, ohne dass sein Terminal gezeigt wird
   (Label `herdr.seen`, App-Befehl)?
6. **Starten aus einem Mod:** `exec("herdr-app", ["do", "tab.new", …])` liefert `{ space, tab, terminal }`?
   Danach Label setzen. `--append-system-prompt-file` und `-n` wirken (Persona aktiv, Titel)?
7. **Starten von der Shell:** `hc run --bg --keep --json --label herdr.space=… --label herdr.tab=… --label
   clankshire.char=… -- claude …`: erscheint das Terminal in der App im richtigen Space? Mit neuer Tab-Kennung?
   Aus einem Agenten heraus gestartet: `parent`, Verhalten beim Ende des Elternteils, `--outlive-parent`.
   Wird `claude` ohne interaktive Shell gefunden?
8. **Beenden:** Wie beendet man einen Agenten sauber von außen (`hc kill`, Signal), was zeigt `terminals()` danach?
9. **Vertrauens-Dialog** in einem neuen Ordner: Wie meldet er sich, wie lässt er sich vermeiden?
10. **Optional, höchstens 30 Minuten:** `PermissionRequest`-Hook, der auf eine Datei wartet, die die Welt
    schreibt. Nur Machbarkeit und Ausgabeformat.

## Ergebnis: `plan/facts/S3.md`
- Tabelle (Nr · Frage · Ergebnis · Beleg · Folge).
- Abschnitt „Festlegungen“: Tasten für Ja und Nein je Rückfrage-Art, Kodierung und Länge von `clankshire.last`,
  Befehl für „gesehen“, Befehl zum Beenden, bester Weg zum Starten, Liste nötiger Korrekturen an Spec 03.
- `spike/s3/dumps/*.json`: echte Schnappschüsse, je Datei ein Zustand, Dateiname = Zustand.
- `spike/s3/hook-inputs/*.json`: echte Hook-Eingaben je Ereignis.

## Abnahme
- Jede Nummer beantwortet, mit Beleg.
- Mindestens acht Schnappschüsse in `spike/s3/dumps/`, als JSON lesbar (`jq . datei`).
- `~/.claude/settings.json` unverändert (Prüfsumme vorher und nachher im Bericht).

## Stolperfallen
- Sparsam: kleinstes Modell, kurze Aufgaben, Sitzungen beenden. Keine Sitzung offen lassen.
- `hc send` verweigert bei `blocked`. Das ist gewollt, kein Fehler.
- Adressen auf dem eigenen Core tragen kein Rechner-Präfix.
- Der Hook darf nie Ausgabe erzeugen oder Claude verzögern.
- Auf dieser Maschine gibt es einen älteren Hook des Terminal-Programms `herdr` (`~/.claude/hooks/herdr-agent-state.sh`).
  Er hat mit der App nichts zu tun: nicht anfassen.
