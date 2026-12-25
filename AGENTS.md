# Clankshire: Arbeitsregeln für jede Agenten-Sitzung in diesem Projekt

Begehbare Pixel-Welt als Oberfläche der Herdr-Desktop-App: Die Figur des Nutzers läuft über eine Karte, jeder KI-Agent
ist eine Figur. Gesamtplan: `plan/PLAN.md`. Stand: `plan/STATUS.md`. Übergabe zwischen Sitzungen: `handoff.md`.

## Welche Quelle gilt
Bei Widerspruch gilt die höhere Zeile. Einen Widerspruch nie still umgehen, sondern in der Rückmeldung nennen.
1. `plan/FACTS.md` und `plan/facts/*.md`: am laufenden Programm geprüft.
2. `plan/specs/*.md`: die Verträge (Formate, Schnittstellen, Verhalten).
3. `plan/PLAN.md`: Reihenfolge, Zuständigkeiten, Gates.
4. `research/herdr-app-0.1.15/`: die Doku der installierten App. Geht vor `research/herdr-app-0.1.14/` (ältere Quelle)
   und `research/src/` (neuerer Quellstand).
5. `research/*.md`: aus Quelltext gelesen, nicht am Programm geprüft.

## Feste Regeln
- **Stil-neutral.** Die Engine enthält keine Grafik und keine Annahme über Bildgröße, Animationszahl oder Zeichenstil.
  Alles Sichtbare und Hörbare kommt aus einem Theme-Paket `content/themes/<id>/` (Spec 01 §0): Karten,
  Dialog-Hintergründe, Figuren samt Persona, Animationen, Töne. Ein neues Theme braucht keine Code-Änderung. Niemand trifft Stil-Entscheidungen oder verbessert Grafik.
  Zum Entwickeln gibt es genau eine Platzhalter-Figur (`platzhalter`).
- **Eigene Inhalte.** Keine Figuren, Embleme, Grafiken, Töne oder Musik aus bestehenden Werken. Nur selbst Erzeugtes
  oder frei Lizenziertes mit Quellenangabe in `content/**/CREDITS.md`.
- **Sprache.** Pläne und Doku: Deutsch. Oberfläche: Englisch und Deutsch, umschaltbar, Standard Englisch (Nutzer, G2);
  jeder sichtbare Text steht in `mod/clankshire/src/strings/en.js` und `de.js`. Code, Bezeichner, Kommentare,
  Commit-Texte: Englisch.
- **Abhängigkeiten.** Python 3 nur mit Standardbibliothek plus `tools/px.py`. JavaScript ohne npm-Pakete.
  Shell: POSIX `sh`. Vorhanden und erlaubt: `node` (nur für Tests), `magick`, `jq`, `mpv`, `paplay`, `wtype`, `hyprctl`,
  `curl` (Nutzer, 2026-11-12).
  Bildgenerator: lokales ComfyUI in `~/ComfyUI` (FLUX.2 klein 4B, Pixel-Art-LoRAs), nur über `tools/comfy.sh`,
  `tools/comfy_run.py` oder den MCP-Server `comfy`; Ablauf im Skill `clankshire-theme` (Nutzer, 2026-11-11).
- **Nichts außerhalb des Projekts anfassen.** Erlaubt ist nur `.dev/` über `tools/dev.sh` und `~/ComfyUI` über
  `tools/comfy.sh` (starten, stoppen, erzeugen; weitere Modelle oder Knoten nur mit Freigabe). Verboten ohne ausdrückliche
  Freigabe des Nutzers (die holt nur der Orchestrator ein): `~/.config/herdr-app`, `~/.claude`, `~/.local/bin`, ufw,
  systemd, SSH-Konfiguration, Installieren von Programmen.
- **App nur über `tools/dev.sh` starten**, immer mit eigener Instanz (`INST=<paket-id>`), nie mit dem echten Home.
- **Tests gehören zum Paket.** Reine Logik: `node --test tests/unit/`. Werkzeuge: `python3 -m unittest discover -s tests/tools`.
  Verhalten in der App: `python3 tools/e2e.py <muster>`. Ein Paket ist erst fertig, wenn seine Abnahme-Befehle grün sind.
- **Git.** Unteragenten committen nicht. Der Orchestrator committet nach bestandener Abnahme, ein Commit pro Paket:
  Branch `pkg/<id>-<kurz>`, PR gegen `main` mit `Closes #<Issue>`, Squash-Merge. Repo: `JonathanLauener/clankshire` (privat).

## Arbeitsweise mit dem Nutzer
- Lokale, nicht committete Regeln (Figuren, Personas, Historie vor dem Öffentlich-Machen): `CLAUDE.local.md`.
- **Effort:** Unteragenten standardmäßig `high` (abweichend von der globalen Vorgabe medium). Modell und Effort wählt der
  Orchestrator je Aufgabe: Engine, Timing, Fokus, GPUI und harte Fehlersuche Opus high; Reviewer und Korrekturrunde Opus
  medium oder high; mechanische Inhaltsarbeit und einfache Doku-Änderungen Sonnet oder Opus low/medium. Einen laufenden
  Workflow nie nur für einen Modellwechsel neu starten. Echte Claude-Sitzungen in Tests: kleinstes Modell (haiku).
- **Lieber zu viele Fragen als zu wenige:** vor Paketen mit sichtbarem Verhalten (Dialoge, Menüs, Steuerung) offene
  Designfragen gesammelt mit Optionen und Empfehlung stellen. Ist der Nutzer unsicher, umschaltbare Varianten zum
  Ausprobieren anbieten.
- An Gates (G2, G3 …) anhalten und dem Nutzer auf Deutsch sagen, was er ausprobieren soll. Messungen von Bildrate, Fokus
  und Tasten brauchen eine entsperrte Sitzung (gesperrt drosselt das Zeichnen und blockiert den Fokus): vorher fragen.
- **Tasten:** Der Nutzer tippt auf einer geteilten Tastatur (Vial, deutsches QWERTZ, Export `.dev/keyboard.vil`), Hände
  bleiben in der Grundstellung. Standardtasten und Akkorde von dort erreichbar (schlecht: Ctrl+Shift+N, alles unten
  rechts), keine Konflikte mit Claude Code, Herdr und Hyprland; Konfliktwarnungen im Einstellungsmenü immer sichtbar.
  Esc nie in der Dialogansicht oder in Menüs über einem Terminal (doppeltes Esc unterbricht Claude Code).
- **Bilder:** Ergebnisse sind Entwürfe in `drafts/`, nie live in `content/themes/`, außer auf Wunsch. Lieferung als Zip in
  `export/` plus Befehl `scp desktop:~/clankshire/export/<zip> ~/Downloads/`. Referenzbilder des Nutzers mit fremden
  Figuren nur ausmessen, nie als `--ref` oder Trainingsdaten. Nicht am Zeichenstil iterieren, außer auf Wunsch.

## Regeln für Unteragenten
- Lies zuerst deinen Auftrag in `plan/prompts/<ID>.md` und nur die dort genannten Dateien und Abschnitte.
  Große Dateien (`research/herdr-app-0.1.14/AGENTS.md`, 63 KB; `gpui-kit.d.ts`, 790 KB) mit `grep` durchsuchen, nicht ganz lesen.
- Dir gehören nur die im Auftrag genannten Dateien und Ordner. Brauchst du eine Änderung woanders: nicht selbst ändern,
  sondern in der Rückmeldung unter „Braucht Änderung außerhalb“ nennen.
- Bilder nur ansehen, wenn dein Auftrag es verlangt. Prüfe über Zahlen (Dump, Pixelvergleich), nicht über Bildbetrachtung.
- Blockiert oder unklar: anhalten und berichten. Nicht raten, nicht den Vertrag umdeuten.
- Rückmeldung am Ende, höchstens 30 Zeilen, in dieser Form:
  1. **Ergebnis:** fertig / teilweise / blockiert.
  2. **Abnahme:** jeder Punkt aus dem Auftrag mit Befehl und Ergebnis.
  3. **Abweichungen vom Vertrag** und warum.
  4. **Braucht Änderung außerhalb** (Datei, was, warum).
  5. **Offene Fragen an den Nutzer.**
  6. **Geänderte Dateien** (Liste).

## Befehle
| Zweck | Befehl |
|---|---|
| App-Instanz starten / stoppen | `INST=<name> tools/dev.sh start` / `stop` (`stop-core` beendet auch den Core) |
| Mod, Layout und Build in die Instanz kopieren | `INST=<name> tools/dev.sh install` (Prüf-Mods aus `spike/`: `install-spike`) |
| Befehl an die App | `INST=<name> tools/dev.sh do <befehl> [json]` |
| Bildschirmfoto in Gerätepixeln | `INST=<name> tools/dev.sh shot <datei.png>` |
| Mod-Fehler ansehen | `INST=<name> tools/dev.sh status` |
| `hc` der Instanz | `INST=<name> tools/dev.sh hc <argumente>` |
| Inhalte prüfen und bauen | `tools/clankshire validate` / `tools/clankshire build` |
