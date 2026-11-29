# A2 Reine Logik

**Modell:** Opus · **Braucht:** G1 · **Instanz:** keine (du startest die App nicht) · **Gleichzeitig erlaubt mit:** A1

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App: Der Nutzer läuft über eine Karte, KI-Agenten
sind Figuren, die je nach Tätigkeit an Orte gehen. Du schreibst den Kern, der entscheidet und rechnet, aber
nichts zeichnet: Wege, Bewegung über die Zeit, Regie der Figuren, Zuteilung von Figuren zu Agenten, Filter,
Hinweise. Diese Module laufen im Mod (QuickJS) und unverändert in Node, wo sie getestet werden. Fehler hier
zeigen sich später als Figuren, die durch Wände laufen oder zwischen Orten pendeln, und sind dort schwer zu
finden. Darum: gründliche Tests, auch der Randfälle.

## Lies zuerst
- `plan/specs/02-engine.md` §3, §6, §7, §14 (deine Schnittstellen, wörtlich einzuhalten).
- `plan/specs/03-herdr.md` §2, §4, §7 und `plan/specs/04-bedienung.md` §4, §8, §13.
- `plan/specs/05-mehrspieler.md` §2 (Projektschlüssel).
- `plan/specs/01-inhalte.md` §3, §4, §5 (Slots, Karte, Thema: die Daten, die du bekommst).
- `spike/s3/dumps/*.json` (echte Form von `terminals()`), `plan/FACTS.md`.

## Dir gehören
`mod/clankshire/src/pure/` und `tests/unit/`.

## Was zu bauen ist
Alle Module aus Spec 02 §14 mit genau diesen Namen und Signaturen: `grid.js`, `motion.js`, `model.js`,
`assign.js`, `director.js`, `spots.js`, `sort.js`, `filters.js`, `fuzzy.js`, `notices.js`, `daynight.js`,
`stats.js`, `ids.js`. Dazu `anim.js`: `resolveAnim(sprite, slot, dir)` wendet die Ersatzketten aus Spec 01 §3 an
und liefert `{ row, frames, fps, loop, durations }`; `frameAt(anim, elapsedMs)` liefert den Frame-Index.
Regeln:
- ES-Module, keine Importe außer untereinander, keine Seiteneffekte, Zeit immer als Argument, kein `Date.now()`.
- Nur Sprachmittel, die QuickJS sicher kann (kein `structuredClone`, keine Node-Module).
- Regie mit der Trägheit aus Spec 02 §7 (2,5 s und 6 s als benannte Konstanten, überschreibbar über `env`).
- Zuteilung deterministisch: gleiche Eingabe, gleiche Ausgabe, unabhängig von der Reihenfolge der Eingabe.
- `parsePrompt` für alle Formen aus Spec 03 §7 und für Unbekanntes (liefert dann `kind: null`, nur Rohtext).

## Abnahme
- `node --test tests/unit/` grün, mindestens diese Fälle:
  - Wege: kein Weg, Start gleich Ziel, Sackgasse, kürzester Weg auf `testfeld`-ähnlichem Gitter, 60 × 34 in unter 5 ms.
  - Bewegung: Position zu Anfang, Mitte, Ende eines Stücks; Anhalten an der nächsten Kachelgrenze in allen vier Richtungen.
  - Regie: jede Zeile der Tabelle in Spec 02 §7; Tätigkeitswechsel alle 1 s führt zu keinem Ortswechsel;
    blockiert unterbricht sofort; voller Ort führt zum Ausweichplatz; fehlende Ortsart nutzt die Ersatzkette.
  - Zuteilung: jede Regel aus Spec 03 §4, doppelte Figur, mehr Agenten als Bewohner, Anführerin nur für Orchestrator.
  - Modell: jeder echte Schnappschuss aus `spike/s3/dumps/` wird zum erwarteten Agent-Datensatz.
  - Hinweise: Reihenfolge, ein Hinweis je Agent, Aktualisierung an Ort und Stelle, Verschwinden.
  - Filter, unscharfe Suche, Tagesphasen an den Grenzen, Stufenformel, Projektschlüssel für alle drei Fälle von `shared_core`.
  - Animation: jede Ersatzkette, Figur mit nur einem Bild.
- `grep -rE "from ['\"](herdr|gpui)" mod/clankshire/src/pure/` findet nichts.

## Stolperfallen
- Kachelkoordinaten und Zeichenpixel nicht mischen: Wege in Kacheln, Wegstücke in Zeichenpixeln des Ankerpunkts
  (Kachelmitte unten laut `tileCenter`).
- Adressen mit Rechner-Präfix (`burg/t7`) überall außer in `address` abschneiden.
- Die Regie gibt Ziele aus, keine Wege. Wege rechnet der Aufrufer mit `findPath`.
