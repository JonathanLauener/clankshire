# G1 Fakten abgleichen (führt der Orchestrator selbst aus)

**Braucht:** S1, S2, S3 abgenommen.

## Schritte
1. Lies `plan/facts/S1.md`, `S2.md`, `S3.md` (nur die Abschnitte „Empfehlung“, „Festlegungen“, „Ungeklärt“; die
   Tabellen nur bei Bedarf).
2. Schreib `plan/FACTS.md` (höchstens 80 Zeilen): Versionen, dann je Thema eine Zeile mit der geltenden
   Festlegung und Verweis auf die Quelle: Figuren-Technik (Weg A oder B), N und Skalierung, Kachelgröße,
   Animations-Takt, Lauf-Technik, Kamera, Schild-Ebene, inaktives Fenster, Installation (Kopie oder Symlink),
   Fokus-Muster, Akkorde, Befehle von außen, Terminal (Dialog oder Stapel), Toast-Senke, Ton und Musik,
   Label-Grenzen, Tasten für Ja und Nein, „gesehen“, Beenden, Starten.
3. Gleiche die Specs ab. Für jede Abweichung: Spec ändern (02 §2, §4–§6, §10, §11; 03 §3, §6–§11; 01 §7), in
   `plan/FACTS.md` unter „Geänderte Verträge“ eine Zeile, betroffene Aufträge in `plan/prompts/` anpassen.
4. Trifft ein Risiko aus `plan/PLAN.md` §9 ein, den genannten Ausweichweg in Spec und Aufträge eintragen.
5. Sind zwei oder mehr Kernpunkte ohne Ausweichweg (Schärfe, Tastatur-Fokus, Terminal über der Karte, Zustand
   der Agenten lesen): anhalten, dem Nutzer die Lage in wenigen Sätzen schildern und Plan B vorschlagen (eigenes
   Programm direkt auf herdr-core). Nicht weiterbauen.
6. Sonst: Meldung an den Nutzer in fünf Sätzen (was bestätigt ist, was anders ist, was sich am Plan ändert),
   `plan/STATUS.md` und `handoff.md` aktualisieren, Commit `G1: facts`, weiter mit Phase 2 ohne auf Antwort zu warten.

## Abnahme
- `plan/FACTS.md` nennt für jedes Thema aus Schritt 2 genau eine Festlegung.
- Kein Auftrag in `plan/prompts/` widerspricht `plan/FACTS.md` (Stichprobe: A1, A3, A4, B2, B3, B4).
