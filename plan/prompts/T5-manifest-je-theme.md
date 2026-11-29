# T5 Manifest je Theme aufteilen

**Modell:** Opus · **Braucht:** T4 · **Instanz:** `INST=t5` · **Issue:** #78

## Auftrag
Der Mod liest `build/manifest.json` mit `readTextFile`, das höchstens 1 MiB liefert (`herdr.d.ts`, App 0.1.15; T4
hat das gefunden: ein zu großes Manifest lässt jeden Test mit „last: None“ hängen). Mit `lager` und `buero` sind es
0,73 MB (lager 332 KB, buero 386 KB, platzhalter 13 KB); ein drittes großes Theme sprengt die Grenze. Du teilst das
Manifest so auf, dass jede Datei weit unter der Grenze bleibt und **alle Leser dasselbe Objekt wie heute** bekommen:
der Rest des Mods und der Werkzeuge ändert sich nicht.

## Stand 2026-11-13 (geht dem Rest dieses Auftrags vor)
- Main enthält F1 (Mehrspieler), C1, C2; C3 (Übersichtskarte) läuft parallel in `.worktrees/c3` und fasst
  `host/assets.js` voraussichtlich nicht an. Konflikte in `registry.js`/`strings` sind nicht zu erwarten.
- App-Tests nur hinter der Sperre über
  `/tmp/claude-1000/-home-deep-clankshire/fc87ba1c-b630-42ef-8e11-7cb979d1c326/scratchpad/e2e_log.sh <worktree> t5 <log> <muster>`
  (ohne FOCUS; zeigt Arbeitsbereich 10 auf DP-1 und stellt zurück).

## Lies zuerst
- `plan/specs/01-inhalte.md` §7 (Build-Ergebnis, Abschnitt „Größe des Manifests“ und das JSON-Beispiel).
- `tools/clankshirelib/manifest.py` (`manifest_bytes`, `MOD_READ_LIMIT`, `build`, `Out.gc`), `tools/clankshirelib/cmd_build.py`.
- `mod/clankshire/src/host/assets.js` Kopf und `loadManifest`.
- Leser des Manifests: `grep -rln "manifest.json\|manifest_raw" tools tests mod` (u. a. `tools/e2e.py`
  `manifest_raw`/`is_installed`, `cmd_dispatch.py`, `cmd_doctor.py`, `cmd_install.py`, `tests/e2e/agents_logic.test.mjs`,
  `tests/tools/test_build.py`, `tests/tools/test_themes.py`).

## Dir gehören
`tools/clankshirelib/manifest.py`, `tools/clankshirelib/cmd_build.py`, `mod/clankshire/src/host/assets.js` (nur `loadManifest`
und Kopf), neu `mod/clankshire/src/pure/manifest.js`, `plan/specs/01-inhalte.md` §7. In den Lesern (`tools/e2e.py`,
`cmd_dispatch.py`, `cmd_doctor.py`, `cmd_install.py`, `tests/**`) nur der Wechsel auf den gemeinsamen Lader.

## Was zu bauen ist
1. **Aufteilung:** `build/manifest.json` wird ein Index: alle Felder wie heute außer `themes`; statt dessen
   `"theme_files": { "<id>": "manifest/<id>.<hash8>.json" }` (Inhalts-Hash im Namen wie bei den Bildern, damit
   „Index byte-gleich“ weiter „Bau gleich“ heißt). Jede Theme-Datei enthält genau den heutigen Eintrag
   `themes.<id>` (kompakt). Alte Theme-Dateien räumt `gc` weg.
2. **Grenze je Datei:** Der Build bricht ab, wenn der Index oder eine Theme-Datei größer als `MOD_READ_LIMIT` würde
   (Meldung nennt Datei und Größe); er warnt ab 75 % der Grenze je Datei (Zeile in der Ausgabe von
   `tools/clankshire build`).
3. **Lader Python:** `clankshirelib/manifest.py load_built(build_dir) -> dict` setzt das heutige Objekt zusammen
   (`themes` wieder gefüllt); alle Python-Leser benutzen ihn. Ein altes Manifest mit `themes` (ohne `theme_files`)
   liest er unverändert (Übergang, z. B. eine Instanz mit altem Bau).
4. **Lader JS:** `pure/manifest.js assemble(index, readTheme)` (rein, `readTheme(rel) -> Promise<text|null>`) und
   `host/assets.js loadManifest()` darauf: liest den Index, dann jede Theme-Datei mit `readTextFile`, setzt
   `m.themes` zusammen. Fehlt eine Theme-Datei oder ist sie kaputt: klare Fehlermeldung mit Dateiname (wie heute
   „run tools/clankshire build and install“). `tests/e2e/agents_logic.test.mjs` nutzt denselben `assemble`.
5. **Spec 01 §7** nachziehen: Index, `theme_files`, Grenze je Datei, Übergang.

## Abnahme
- `python3 -m unittest discover -s tests/tools` grün; neu in `test_build.py`: Index ohne `themes`, je Theme eine
  Datei mit Hash im Namen, zusammengesetzt gleich dem Objekt vor der Aufteilung (Vergleich gegen einen Bau ohne
  Aufteilung oder gegen die gespeicherte Struktur), Abbruch bei einer zu großen Theme-Datei (kleine Grenze per
  Parameter), Warnung ab 75 %, `gc` entfernt die alte Theme-Datei nach einer Änderung, `load_built` liest auch das
  alte Format.
- `node --test tests/unit/` grün; neu: `assemble` (zusammensetzen, fehlende Datei, kaputtes JSON, altes Format).
- `tools/clankshire validate` und `tools/clankshire build` grün; Ausgabe nennt die Größen je Datei.
- Ganze App-Suite über den Runner grün (`e2e_log.sh <wt> t5 <log>` ohne Muster): der Mod startet mit dem
  aufgeteilten Bau, Theme-Wechsel (`test_theme*`) und Dialog (`test_dialog`) unverändert.
- Messung im Bericht: Größe des Index und jeder Theme-Datei; Startzeit der Welt (Dump `boot` o. ä.) vorher/nachher.

## Stolperfallen
- `readTextFile` liefert über 1 MiB **still** abgeschnittenen Text (kein Fehler): deshalb die Grenze im Build,
  nicht im Mod.
- `tools/clankshire install` kopiert `build/` samt Unterordnern; prüfen, dass `manifest/` mitkommt und alte Dateien in
  der Instanz entfernt werden (`install` meldet „N entfernt“).
- `e.is_installed()` vergleicht nur `manifest.json`: mit Hash im Namen der Theme-Dateien bleibt das richtig.
- Keine Stil- oder Inhaltsänderung; kein Theme anfassen.
