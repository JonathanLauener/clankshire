# R1 Repo fertig für die Öffentlichkeit

**Modell:** Opus · **Braucht:** M2 · **Instanz:** `INST=r1` (Arbeitsbereich 10: `WS=10`, nur für Bildschirmfotos) ·
**Issue:** #52

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Das Repo `JonathanLauener/clankshire` ist privat.
Der Nutzer will es später selbst öffentlich schalten; bis dahin soll **alles so vorbereitet sein, dass nur noch der
Schalter „Sichtbarkeit“ fehlt**. Entscheidungen des Nutzers (2026-11-12):
- Name bleibt **Clankshire** / `clankshire` (kein Umbenennen in „Clankshire“).
- Lizenz Code (Mod, Werkzeuge, Hook, Tests): **GPL-3.0** (`GPL-3.0-or-later`, Text aus
  `/usr/share/licenses/spdx/GPL-3.0-only.txt`; Kopf „or later“ in README).
- Lizenz erzeugte Inhalte (Figuren, Nahansichten, Karten, Personas, Sätze unter `content/`): **CC BY 4.0**
  (Text aus `/usr/share/licenses/spdx/CC-BY-4.0.txt`). Fremde frei lizenzierte Teile behalten ihre Lizenz (Schriften
  OFL, Angaben in `content/**/CREDITS.md`).
- Das Theme `lager` wird so veröffentlicht, wie es ist. **Die Bilder der Figuren und Nahansichten werden nie
  verändert, beschnitten oder ersetzt** (wichtigste Regel des Nutzers). Öffentliche Bildschirmfotos zeigen eine
  männliche Figur (z. B. die Spielerfigur `du` oder `bruno`, `gerold`, `kofi`).
- Die Bildgenerator-Werkzeuge einer anderen Sitzung kommen ins Repo, die Entwürfe nicht (siehe Punkt 5).

## Lies zuerst
- `README.md` (falls vorhanden), `docs/` (alle), `plan/PLAN.md` §1 (Ziel), `plan/STATUS.md`.
- Vorarbeit einer anderen Sitzung (Material unter dem Namen „Clankshire“, nicht übernommen, nur Quelle):
  `~/clankshire/.claude/worktrees/agent-ae50b6989908158d1/` mit `README.md`, `README.de.md`,
  `CONTRIBUTING.md`, `.github/`, `docs/INSTALL.md`, `docs/HERDR-INTEGRATION.md`, `docs/MEDIA-PLAN.md`,
  `tools/install-clankshire.sh`, `assets/brand/`. Diesen Ordner nur lesen, nie ändern.

## Dir gehören
`README.md`, `README.de.md`, `LICENSE`, `content/LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`, `.github/`,
`docs/INSTALL.md`, `docs/HERDR-INTEGRATION.md`, `docs/screenshots/` (neu), `assets/brand/` (falls übernommen),
die unten genannten Werkzeug-Dateien, `.gitignore`, und für den Datenschutz-Durchgang (Punkt 4) Textänderungen in
`plan/`, `spike/`, `research/`, `docs/`, `tests/fixtures/`, `handoff.md`. Keine Änderung an `mod/` außer Kopfzeilen
mit dem Lizenzhinweis, falls du dich dafür entscheidest (dann einheitlich, eine Zeile).

## Was zu bauen ist
1. **README.md (Englisch) und README.de.md (Deutsch):** was es ist, Bildschirmfotos, Voraussetzungen (Herdr-App
   0.1.15, Claude Code), Installation (`tools/clankshire build`, `tools/clankshire install`, Hook mit `tools/clankshire hooks
   install`), Bedienung kurz (Tasten aus `mod/clankshire/src/input.js` DEFAULT_KEYS und den Akkorden, Einstellungsmenü,
   Startmenü), Themes (`docs/themes.md`), Entwickeln und Testen (die Befehle aus `CLAUDE.md`), Lizenzen. Keine
   Versprechen, die das Programm nicht hält; was fehlt (Mehrspieler F0–F2, Töne E4), als „geplant“.
2. **Lizenzen:** `LICENSE` (GPL-3.0), `content/LICENSE` (CC BY 4.0 mit Satz, wofür sie gilt und was ausgenommen ist),
   Abschnitt in beiden READMEs. Prüfe `content/**/CREDITS.md`: Jede fremde Quelle (Schriften, LoRAs, Modelle) steht mit
   Lizenz drin; fehlt etwas, unter „Braucht Klärung“ melden, nicht raten.
3. **Bildschirmfotos** in `docs/screenshots/` mit deiner Instanz (hinter der Sperre `.dev/applock.py`, `WS=10`):
   Welt auf `lager2`, Dialogansicht mit einer männlichen Figur, Hinweise oben rechts (Fake-Szenario `blocked`),
   Einstellungsmenü, Startmenü. PNG, verkleinert auf höchstens 1600 px Breite, keine Pfade oder Namen des Nutzers im
   Bild.
4. **Datenschutz-Durchgang über alle verfolgten Dateien** (`git ls-files`): Heute enthalten etwa 70 Dateien den
   Pfad `/home/<nutzer>`, manche die E-Mail-Adresse des Nutzers. Ersetze Home-Pfade durch `~` oder `$HOME` bzw.
   `<repo>`, entferne E-Mail-Adressen, Rechnernamen, Prozessnummern mit Bezug zum Nutzer, Session-IDs, Tokens. In
   aufgezeichneten Dumps (`spike/s3/dumps/`, `spike/s3/hook-inputs/`) ersetze sie so, dass Tests, die sie lesen,
   grün bleiben. Melde jede Fundstelle, die du nicht sicher ersetzen kannst. Prüfe auch die Git-Historie nur
   lesend (`git log -p | grep`) und berichte, ob dort Geheimnisse (Tokens, Passwörter) stehen; Historie nicht
   umschreiben.
5. **Bildgenerator-Werkzeuge ins Repo:** Im Haupt-Arbeitsbaum `~/clankshire` liegen unversioniert
   `tools/comfy.sh`, `tools/comfy_run.py`, `tools/pixelize.py`, `tools/figure_batch.py`, `tools/bg_batch.py`,
   `tools/closeup_alpha.py`, `tools/map_sketch.py`, `tools/prop_batch.py`, `tests/tools/test_pixelize.py`,
   `tests/tools/test_batch_raws.py` (gehören einer anderen Sitzung). Kopiere sie in deinen Arbeitsbaum (nicht
   verschieben), prüfe jede auf Home-Pfade, Geheimnisse und die Abhängigkeitsregel aus `CLAUDE.md` (Python nur
   Standardbibliothek plus `tools/px.py`), und nimm sie auf. Die Werkzeug-Tests laufen grün oder werden übersprungen,
   wenn ComfyUI fehlt (nie ein ComfyUI-Lauf in Tests). `drafts/` und die Referenzfotos `refrence*` kommen nie ins
   Repo: in `.gitignore` aufnehmen. Ergänze in `CLAUDE.md` nur die eine Zeile zum Bildgenerator unter
   „Abhängigkeiten“, so wie sie im Haupt-Arbeitsbaum steht (lies sie dort; sonst nichts aus jener Datei übernehmen).
6. **GitHub-Kleinkram:** `.github/ISSUE_TEMPLATE/` (Fehler, Wunsch), `.github/workflows/tests.yml` mit den Tests,
   die ohne App laufen (`node --test tests/unit/`, `node --test tests/e2e/*.mjs`, `python3 -m unittest discover -s
   tests/tools`, `tools/clankshire validate`), `CONTRIBUTING.md` (wie man ein Theme beiträgt; Regel „Eigene Inhalte“),
   `SECURITY.md` (Hinweis auf den Hook, der in `~/.claude/settings.json` eingetragen wird, und wie man ihn entfernt).
   Schlage im Bericht Beschreibung und Themen für das Repo vor (der Orchestrator setzt sie).

## Abnahme
- `git ls-files | xargs grep -l "/home/<nutzer>"` leer bis auf begründete Ausnahmen (im Bericht).
- Keine E-Mail-Adresse des Nutzers in verfolgten Dateien.
- `node --test tests/unit/`, `node --test tests/e2e/*.mjs`, `python3 -m unittest discover -s tests/tools`,
  `tools/clankshire validate`, `tools/clankshire build` grün; die ganze e2e-Suite einmal grün (`WS=10 INST=r1 python3
  tools/e2e.py`), weil der Datenschutz-Durchgang Testdaten berührt.
- READMEs lesen sich für jemanden, der das Projekt nicht kennt; jeder genannte Befehl existiert.

## Stolperfallen
- Nichts veröffentlichen, nichts pushen, Sichtbarkeit nie ändern: Das tut nur der Nutzer.
- `~/.claude`, `~/.config/herdr-app` und `.dev/g2` nie anfassen.
- Bilder der Figuren und Nahansichten nie verändern; Bildschirmfotos zeigen sie, wie sie sind.
- Der Ordner der anderen Sitzung (`.claude/worktrees/...`) und ihre Dateien im Haupt-Arbeitsbaum bleiben unverändert.
