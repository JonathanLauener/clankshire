# A3 Mod-Gerüst und Zeichnen

**Modell:** Opus · **Braucht:** A1, A2 · **Instanz:** `INST=a3`

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Die Inhalte (gebackene Karten und Figuren mit
`manifest.json`) und die reine Logik (Wege, Regie) liegen vor. Du baust das Gerüst des Mods, in das alle
späteren Pakete nur noch einhängen: Aufbau, Einheiten, Laden der Inhalte, Zeichnen der Welt in der richtigen
Reihenfolge, die Registrierung für Systeme und Panels, den Debug-Kanal und das Test-Werkzeug. Eingabe und
Laufen des Spielers kommen im nächsten Paket. Entscheidend ist, dass spätere Pakete keine deiner Dateien
umbauen müssen und dass Agenten das Ergebnis ohne Bildbetrachtung prüfen können.

## Lies zuerst
- `plan/specs/02-engine.md` ganz. `plan/FACTS.md` und `plan/facts/S1.md` Abschnitt „Empfehlung“.
- `spike/s1/mods/renderlab/` (erprobte Zeichen-Technik) und `spike/s2/mods/focuslab/`, `spike/s2/drive.sh`
  (erprobte Befehle von außen und Dump).
- `plan/specs/01-inhalte.md` §3, §7 (Slots, Manifest), `plan/specs/04-bedienung.md` §2, §3 (HUD, Schild).
- `mod/clankshire/src/pure/` nur die Kopfzeilen der Module.
- Per `grep`: `research/herdr-app-0.1.14/AGENTS.md`, `…/herdr.d.ts`.

## Dir gehören
`mod/clankshire/` außer `src/pure/`, `layouts/clankshire.json`, `tools/e2e.py`, `tests/e2e/`, `tests/fixtures/` (nur
Karten-Fixtures). Kein `mod/clankshire-toast/`: 0.1.14 lässt keine Toast-Senke zu (Spec 03 §10).

## Was zu bauen ist
1. Aufbau nach Spec 02 §1 mit `main.js`, Rollen-Weiche, `registry.js` (anfangs leer, mit Kommentar, wo Einträge
   hinkommen), `strings/en.js` und `strings/de.js` (gleiche Schlüssel).
2. `host/units.js` (Spec 02 §2) mit Ermittlung der Skalierung laut `plan/FACTS.md` und automatischem N.
   `host/assets.js`: Manifest laden, Pfade je N, Ersatz für fehlende Figur (Platzhalter des Themas).
   `host/store.js`: Zustandsdateien lesen und schreiben (Spec 01 §6), mit Standardwerten bei fehlender Datei.
3. `World` (Spec 02 §3) und die Zeichenreihenfolge (Spec 02 §4): Karten-Kacheln nur im Sichtbereich, Tiefen-Ebene
   mit Sortierung, Vordergrund, Schild-Ebene, Bildschirm-Ebene. `ui/figure.js` (Weg A oder B laut Fakten),
   `ui/tag.js` (Schild und Blase nach Spec 04 §3), `ui/hud.js` (Spec 04 §2, vorerst Projekt, Karte, Uhr, Zähler),
   `ui/skin.js` (Bausteine aus Spec 02 §9).
4. Zeitgeber nach Spec 02 §5, mit Fehlerkapselung der Systeme.
5. System- und Panel-Schnittstelle (Spec 02 §8, §9) samt Ereignissen (`ctx.emit`) und leerem `ctx.sfx`.
6. Debug-Kanal und Dump (Spec 02 §11): `debug:dump[:<token>]` (Feld `req`, geschrieben über Zwischendatei und
   `mv` wie in `focuslab`), `debug:tp`, `debug:spawn`, `debug:open`, `debug:close`.
   Test-Figuren aus `debug:spawn` laufen mit `findPath` zwischen zufälligen freien Kacheln (fester Startwert für
   den Zufall, damit Tests wiederholbar sind).
7. `tools/e2e.py` (Spec 02 §12) und erste Tests. `dump()` nach dem Muster von `spike/s2/drive.sh` (Token, auf
   gültiges JSON mit diesem `req` warten), dazu ein Helfer für echte Tasten (`wtype` nur bei aktivem Fenster,
   sonst `hl.dsp.send_shortcut` an die PID) und die Wartezeiten aus Spec 02 §12.
8. `layouts/clankshire.json` ohne Wurzel-Option `"toast"`.

## Abnahme
- `INST=a3 python3 tools/e2e.py` grün, mit diesen Tests:
  - Start: Dump zeigt Karte `testfeld`, N, Skalierung, keine Fehler; Start bis erster Dump unter 1,5 s.
  - `debug:spawn:20`: nach 10 s haben sich alle Figuren bewegt, keine steht auf gesperrter Kachel, die
    Reihenfolge der Tiefen-Ebene im Dump ist nach y sortiert.
  - Pixelprobe: Spieler und eine stehende Figur auf `testfeld`, Bildschirmfoto gegen eine mit `tools/px.py`
    zusammengesetzte Referenz aus den gebackenen Dateien: null abweichende Pixel im Kartenbereich (bei N = 2
    und, falls der Monitor es erlaubt, N = 3).
  - Ruhe: ohne Figuren steigt der Zähler `renders` im Dump innerhalb von 5 s nicht.
  - Ein absichtlich fehlerhaftes Test-System wird abgeschaltet, die Welt läuft weiter, der Fehler steht im Dump.
- `INST=a3 tools/dev.sh status` meldet keine Mod-Fehler; `tools/dev.sh check clankshire` läuft durch.
- Leistungswerte aus der Bench-Datei für „20 Figuren laufen“ im Bericht, verglichen mit Spec 02 §13.
- `grep -rn "32\b\|48\b" mod/clankshire/src/ui mod/clankshire/src/host` zeigt keine fest verdrahteten Bildgrößen
  (Größen kommen aus dem Manifest).

## Stolperfallen
- Jedes bewegte Element braucht eine feste `.id()` und erklärt seine `transition` in jedem Render, auch im Stand.
- `render()` rechnet keine Wege und liest keine Dateien.
- Zeitgeber anhalten, wenn der Mod versteckt oder das Fenster inaktiv ist; sie laufen sonst weiter.
- Größen aus `on_size_change` sind logische Pixel ohne Zoom (Spec 02 §2, S1 Q3); den Zoom in jedem Render aus `settings().zoom` lesen.
- Nach vielen Hot Reloads kann der Speicher des Mods volllaufen: Instanz neu starten, nicht den Code verdächtigen.
- Keine Eingabe-Logik, keine Agenten-Daten: Das sind A4 und B1.
- `clankshire.<befehl>` erreicht den Mod nur, wenn er sichtbar im gezeigten Layout steht (sonst Exit 1): e2e schaltet
  vor dem ersten Befehl auf `clankshire`.
- Ein Hot-Reload (jedes Schreiben in den Mod, auch `tools/dev.sh install` in die laufende App) ruft `close()`
  nicht. Was eine Kopie überleben kann (Prozesse, offene Dialoge), darf sich nicht allein auf `close()` verlassen.
