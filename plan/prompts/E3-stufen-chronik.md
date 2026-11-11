# E3 Stufen und Chronik

**Modell:** Sonnet · **Braucht:** G4, B2 · **Instanz:** `INST=e3` · **Gleichzeitig erlaubt mit:** E1, E2

## Auftrag
In Herdr Castle sammeln Figuren Erfahrung für erledigte Arbeit, steigen Stufen auf, und eine Chronik zeigt, was
jede Figur und jedes Projekt geleistet hat, auch wie lange Figuren auf den Nutzer warten mussten. Du baust die
Auswertung des Ereignisprotokolls, das der Hook schreibt, den Stufenaufstieg in der Welt und das Chronik-Panel.

## Lies zuerst
- `plan/specs/04-bedienung.md` §13, §3 (Stufe im Schild). `plan/specs/03-herdr.md` §5 (Ereignisprotokoll).
- `plan/specs/02-engine.md` §8, §9. `plan/specs/05-mehrspieler.md` §3, §6 (wo die Statistik später liegt).
- `mod/castle/src/pure/stats.js` (Kopfzeile), `hooks/castle-hook.sh`, `docs/hook.md`.

## Dir gehören
`tools/castlelib/cmd_stats.py`, `tools/castlelib/statslib.py`, `mod/castle/src/systems/stats.js`,
`mod/castle/src/ui/chronicle.js`, `tests/tools/test_stats*.py`, `tests/unit/stats.test.mjs`,
`tests/e2e/test_stats*.py`. In `registry.js`, `ui/tag.js` (Stufe), `strings/en.js` und `strings/de.js` (gleiche Schlüssel) die Einträge. Braucht der
Hook ein zusätzliches Feld im Protokoll (Figur, Projekt): als kleinste Änderung in `hooks/castle-hook.sh`
ergänzen, Tests dort anpassen und melden.

## Was zu bauen ist
1. **Auswertung `statslib.py`:** liest `~/.local/state/castle/events.jsonl` fortlaufend (merkt sich die
   Leseposition), ordnet Ereignisse Figuren und Projekten zu (Label `castle.char` und Space des Terminals zum
   Zeitpunkt des Ereignisses; die Zuordnung Terminal zu Figur hält sie in einer kleinen Tabelle fest), rechnet
   Punkte nach Spec 04 §13, Runden, Arbeitszeit (Zeit zwischen `prompt`/`tool` und `stop`), Wartezeit auf den
   Nutzer. Ergebnis: `stats.json` in `~/.local/state/castle/` mit Summen je Figur und Projekt für heute,
   7 Tage, gesamt. Verträgt kaputte Zeilen und ein gekürztes Protokoll.
   Wartezeit braucht den Zustand `blocked`: Der Mod schreibt dafür Beginn und Ende jeder Blockade als Ereignis
   in dasselbe Protokoll (nur der Client mit `shared_core` gleich `self` oder im lokalen Realm, damit nichts
   doppelt gezählt wird).
2. **`tools/castle stats [--range today|7d|all] [--json] [--update]`:** aktualisiert und zeigt die Tabelle.
3. **System `stats`:** ruft die Auswertung regelmäßig auf (höchstens alle 30 s und nach jedem `agent.turn`),
   liest `stats.json`, hält Stufe je Figur in `world`, erkennt Aufstiege: Hinweis „Mira ist jetzt Stufe 4“,
   Ton `levelup`, 3 s Slot `cheer`. Stufe klein neben dem Namen im Schild.
4. **Chronik** als Panel nach Spec 04 §13 mit beiden Reitern und Zeitraumwahl.
5. Schalter in den Einstellungen: Stufen anzeigen an/aus.

## Abnahme
- `python3 -m unittest discover -s tests/tools -p 'test_stats*'` grün: Punkte je Regel, Deckel von 20
  Werkzeugwechseln je Runde, Arbeitszeit über Mitternacht, Zeiträume, kaputte Zeile, zweimaliges Einlesen zählt
  nichts doppelt, Stufenformel an den Grenzen (gleich wie `pure/stats.js`).
- `node --test tests/unit/` grün.
- `INST=e3 python3 tools/e2e.py stats` grün: vorbereitetes Protokoll ergibt erwartete Stufen im Dump; ein
  weiteres Ereignis löst genau einen Aufstiegs-Hinweis aus; Chronik zeigt die erwarteten Zeilen; Neustart löst
  keinen erneuten Hinweis aus.
- Live-Test im Bericht: echte Claude-Sitzung mit Hook, eine Runde: `tools/castle stats --update` zeigt eine
  Runde und Punkte für die zugeteilte Figur.

## Stolperfallen
- Ein Schreiber: Das Protokoll schreiben der Hook und genau ein Client. Die Auswertung schreibt nur `stats.json`.
- Der Mod darf nur unter dem App-Home schreiben; die Auswertung läuft deshalb als `tools/castle stats` über `exec`.
- Im Mehrspieler liegt die Statistik später beim Dienst auf dem Server: Lies sie nur über eine Funktion in
  `host/store.js`, damit Paket F1 die Quelle tauschen kann.
- Aufstieg nie rückwirkend melden: beim Start die vorhandenen Stufen still übernehmen.
