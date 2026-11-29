# P0 Einrichtung (führt der Orchestrator selbst aus)

**Ziel:** Das Projekt ist ein Git-Repository, die Herdr-App ist installiert, `tools/dev.sh` startet abgeschottete
Test-Instanzen, die Ordner stehen. Danach können die Prüf-Agenten sofort arbeiten.

## Schritte
1. **Freigaben einholen** (eine Frage, zwei Punkte):
   - Installation der App: `curl -fsSL https://releases.herdr.dev/app/install.sh | sh` (legt `herdr-app` und `hc`
     nach `~/.local/bin`, braucht Vulkan; die Grafikkarte ist vorhanden). Das bisherige Terminal-Programm
     `herdr` (0.9.1) bleibt unberührt.
   - Welcher Hyprland-Arbeitsbereich für Testfenster frei bleibt (Vorschlag: 9). Hinweis an den Nutzer: Während
     der Messungen in Phase 1 muss das Testfenster sichtbar und aktiv sein, es poppt also zeitweise auf.
2. **Git:** `git init` in `~/clankshire`. `.gitignore`: `.dev/`, `build/`, `__pycache__/`, `*.pyc`,
   `research/src/`, `assets/lpc/cache/`. Kein Remote anlegen (nur auf Wunsch des Nutzers, dann privat über `gh`).
3. **Aufräumen ohne Löschen:** nach `archive/` verschieben: `tools/chibi_a`, `tools/chibi_b`, `tools/chibi_c`,
   `tools/camp_lpc`, `tools/lpc_compose.py`, `tools/chibi_lineup.py`, `tools/v2_scene.py`, `assets/lpc`,
   `assets/tiles`. An Ort und Stelle bleiben: `tools/px.py`, `tools/chibi_retro`, `tools/camp_own`, `assets/fonts`,
   `drafts/`, `research/`. Die drei Vorlagen des Nutzers aus `drafts/v1/` (`refrence.jpg`, `guts.png`, die
   `.webp`-Datei) nach `content/_referenzen/` kopieren, dazu `content/_referenzen/LIESMICH.md`: „Vorlagen des
   Nutzers für Stil und Detailgrad. Der Build ignoriert diesen Ordner. Figuren aus bestehenden Werken dienen nur
   als Maß für Proportion und Detail und werden nicht nachgezeichnet.“
4. **Installieren** (nach Freigabe). Versionen festhalten: `herdr-app --version`, `hc --version`.
5. **`tools/dev.sh` schreiben** (POSIX-Shell, etwa 60 Zeilen). Verhalten:
   - `INST` (Standard `main`) wählt die Instanz. Umgebung für jeden Unterbefehl:
     `HERDR_APP_HOME=<projekt>/.dev/$INST/home`, `HC_SESSION=clankshire-$INST`,
     `HERDR_APP_BENCH=<projekt>/.dev/$INST/bench.jsonl`, `HERDR_APP_NO_SOUND=1` (außer `SOUND=1` ist gesetzt).
   - `start`: startet `herdr-app` über `hyprctl dispatch exec "[workspace <n> silent] …"` auf dem freigegebenen
     Arbeitsbereich (Nummer in `.dev/workspace`), wartet, bis `herdr-app status` antwortet. `FOCUS=1` holt das
     Fenster nach vorn (für Messungen).
   - `stop`, `status`, `check <mod>`, `shot <png>`, `do <befehl> [json]`, `hc <args…>`: reichen mit dieser
     Umgebung an `herdr-app` beziehungsweise `hc` durch.
   - `install`: kopiert `mod/*` nach `$HERDR_APP_HOME/mods/`, `layouts/*` nach `…/layouts/`, `build/` nach
     `…/data/clankshire/build/`. Ab Paket A1 ruft es stattdessen `tools/clankshire install --home "$HERDR_APP_HOME"`.
   - `layout <name>`: schaltet die Instanz auf dieses Layout.
6. **Rauchtest:** `INST=p0 tools/dev.sh start`, `status`, `shot .dev/p0/first.png`, `stop`. Dann zwei Instanzen
   gleichzeitig (`p0`, `p0b`) und prüfen, dass `do` und `shot` jeweils nur die eigene treffen. Schlägt das fehl:
   in `plan/STATUS.md` vermerken, dass App-Pakete nur nacheinander laufen dürfen.
7. **Gerüst anlegen:** leere Ordner `mod/`, `layouts/`, `content/`, `hooks/`, `skills/`, `relay/`, `tests/unit`,
   `tests/tools`, `tests/e2e`, `tests/fixtures`, `spike/`, `docs/`, `plan/facts/`. `plan/FACTS.md` mit Kopf:
   installierte Versionen, Datum, Arbeitsbereich, Ergebnis des Rauchtests. Liegt die installierte App über 0.1.14:
   vermerken und den Pfad zu ihrer mitgelieferten `AGENTS.md` und `herdr.d.ts` nennen (die gelten dann vor den
   Kopien in `research/src/herdr-app/defaults/`).
8. **Festhalten:** `plan/STATUS.md`, `handoff.md` (Abschnitt „Umsetzung gestartet“), Commit `P0: setup`.

## Abnahme
- `git status` sauber, `git log` zeigt den Commit.
- `INST=p0 tools/dev.sh start && INST=p0 tools/dev.sh status && INST=p0 tools/dev.sh shot /tmp/x.png && INST=p0 tools/dev.sh stop`
  läuft ohne Fehler, die PNG-Datei hat die Fenstergröße in Gerätepixeln.
- `~/.config/herdr-app` wurde nicht verändert (falls es existiert: Zeitstempel unverändert).
