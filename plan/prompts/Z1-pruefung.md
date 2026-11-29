# Z1 Unabhängige Prüfung

**Modell:** Opus · **Braucht:** alle Pakete, die der Nutzer bis hierhin wollte · **Instanz:** `INST=z1`

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Oberfläche der Herdr-Desktop-App und soll das tägliche Werkzeug
des Nutzers sein. Viele Agenten haben Teile gebaut, jeder hat sein eigenes Paket geprüft. Du prüfst das Ganze
mit frischem Blick gegen die Verträge und suchst, was zwischen den Paketen durchgefallen ist. Du änderst keinen
Code. Dein Ergebnis ist eine Mängelliste, nach Schwere geordnet, mit Beleg und Vorschlag. Ein Mangel ohne Beleg
zählt nicht; such lieber zehn belegte Mängel als dreißig vermutete.

## Lies zuerst
- `plan/PLAN.md` §2, §3, §11. `plan/FACTS.md`. Alle fünf Specs.
- `plan/STATUS.md` (was abgenommen ist, Wünsche aus den Gates).
- Code nur gezielt, wenn eine Prüfung fehlschlägt oder ein Vertragspunkt nicht über Tests belegbar ist.

## Dir gehören
`plan/review/Z1.md` und `tests/e2e/test_review_*.py` (neue Tests, die gefundene Mängel belegen).

## Was zu prüfen ist
1. **Alles läuft:** `node --test tests/unit/`, `python3 -m unittest discover -s tests/tools`,
   `INST=z1 python3 tools/e2e.py`, `tools/clankshire validate`, `tools/clankshire doctor`.
2. **Vertragstreue:** Geh Spec 04 Abschnitt für Abschnitt durch und belege jede Zeile mit einem vorhandenen
   Test oder einem eigenen Versuch über Debug-Kanal und Dump. Liste, was fehlt oder abweicht.
3. **Stil-Neutralität** (Leitentscheidung 3): Lege testweise eine Figur mit Zellgröße 64 × 80 und nur einem
   Bild an sowie eine mit fremder Anordnung, baue, und prüfe in der Welt: Schild sitzt richtig, Tiefe stimmt,
   nichts ist abgeschnitten, kein Fehler. Suche im Code nach fest verdrahteten Größen, Namen, Farben.
   Danach die Testfiguren wieder entfernen.
4. **Zusammenspiel:** Terminal offen und neuer Hinweis; Reise während eine Figur blockiert; Filter aktiv und
   Teleport; Dialogbox offen und Agent endet; Tür betreten während Panel öffnet; klassische Ansicht und zurück
   mit laufender Musik; zwölf Agenten und Eigenleben und Regen bei Nacht.
5. **Fokus-Dauerlauf:** 200 zufällige Aktionen (laufen, Panels, Terminal auf und zu, Reise) mit festem
   Startwert: Am Ende und nach jeder zehnten Aktion muss `focused` wahr sein und eine Lauftaste wirken.
6. **Leistung:** Tabelle aus Spec 02 §13 neu messen, dazu eine Stunde Leerlauf mit fünf Fake-Agenten:
   Speicher und Last am Anfang und Ende.
7. **Sicherheit und Sorgfalt:** Wird irgendwo Text aus Agenten-Berichten, Labels oder dem Netz in einen
   Shell-Befehl eingesetzt? Schreibt etwas außerhalb der erlaubten Orte? Bleiben Prozesse zurück (Musik,
   Tunnel)? Gibt es Dateien fremder Herkunft ohne Eintrag in `CREDITS.md`?
8. **Anleitungen:** Folge `README.md` und `docs/inhalte.md` wörtlich in einer frischen Instanz. Wo bleibt man hängen?

## Ergebnis: `plan/review/Z1.md`
Tabelle: Nr · Schwere (blockiert Alltag / stört / Schönheitsfehler) · Was · Beleg (Befehl, Test, Dump-Auszug)
· Betroffenes Paket · Vorschlag. Darunter: was geprüft und in Ordnung ist (kurz), was nicht prüfbar war und warum.

## Abnahme
- Jeder Punkt 1 bis 8 hat einen Abschnitt mit Ergebnis.
- Jeder Mangel der Schwere „blockiert Alltag“ hat einen Test in `tests/e2e/test_review_*.py`, der ihn zeigt.
- Kein Code außerhalb der genannten Dateien geändert (`git status` als Beleg).

## Stolperfallen
- Nicht reparieren. Der Orchestrator verteilt die Mängel an die zuständigen Pakete.
- Geschmack ist kein Mangel. Grafik und Stil sind ausdrücklich nicht Gegenstand.
- Bilder nur ansehen, wenn ein Pixelvergleich fehlschlägt.
