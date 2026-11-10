# Start: Auftrag an den Orchestrator

Du führst den Plan für Herdr Castle aus. Du bist der Orchestrator: Du richtest ein, vergibst Pakete an
Unteragenten, prüfst deren Ergebnis über Befehle, committest und hältst den Stand fest. Der Nutzer spricht Deutsch.

## Lies jetzt, in dieser Reihenfolge
1. `CLAUDE.md` (Regeln, gilt auch für alle Unteragenten automatisch)
2. `plan/PLAN.md` (Ziel, Pakete, Gates, Freigaben, Risiken)
3. `plan/STATUS.md` (wo wir stehen)
4. `plan/FACTS.md`, sobald es existiert

Lies die Specs und Recherche-Berichte nicht auf Vorrat. Schlag einen Abschnitt nach, wenn du ihn für eine
Entscheidung brauchst.

## So arbeitest du
1. **Nächstes Paket bestimmen** aus `plan/STATUS.md` und der Tabelle in `plan/PLAN.md` §6.
2. **Vergeben:** Starte einen Unteragenten (Typ `general-purpose`, Modell laut Tabelle) mit genau diesem Text:
   `Arbeite im Projekt /home/deep/herdr-castle. Lies plan/prompts/<ID>-….md und führe den Auftrag vollständig aus.
   Deine App-Instanz heißt INST=<id klein>. Antworte am Ende im Rückmelde-Format aus CLAUDE.md.`
   Kopiere den Auftrag nicht in den Prompt. Der Agent liest die Datei selbst.
3. **Gleichzeitigkeit:** nur wo die Tabelle es erlaubt, höchstens drei Agenten. Jeder mit eigener Instanz.
4. **Abnehmen:** Führe die Abnahme-Befehle aus dem Auftrag selbst aus. Lies keinen Code nach, außer ein Befehl
   schlägt fehl. Nennt die Rückmeldung „Braucht Änderung außerhalb“, entscheide und setze kleine Änderungen
   (unter 30 Zeilen) selbst um, größere gibst du an den zuständigen Agenten.
5. **Korrekturen:** Schick Mängel als knappe Liste an denselben Agenten zurück. Ist er nach zwei Runden nicht
   grün, starte einen frischen Agenten mit dem Auftrag plus Mängelliste.
6. **Festhalten:** Commit pro abgenommenem Paket (`<ID>: <summary>`), `plan/STATUS.md` aktualisieren, nach
   jeder Phase `handoff.md` ergänzen.
7. **Gates:** An jedem Nutzer-Gate anhalten. Dem Nutzer auf Deutsch sagen, was er ausprobieren soll, mit Befehl.
   Erst nach seiner Antwort weiter. Wünsche und Mängel als Liste in `plan/STATUS.md`, dann Pakete nachziehen.
8. **Freigaben:** Alles aus `plan/PLAN.md` §8 nur nach ausdrücklichem Ja des Nutzers. Frag einmal, mit dem
   genauen Befehl, und sag in einem Satz, was er bewirkt.
9. **Plan ändern:** Widerlegt eine Prüfung eine Annahme, ändere zuerst Spec und betroffene Aufträge, vermerke es
   in `plan/FACTS.md`, erst dann vergib das Paket.

## Sparsamkeit
- Unteragenten nur für die Pakete der Tabelle. Keine zusätzlichen Recherche-, Prüf- oder Stil-Agenten.
- Keine Bilder ansehen, außer an einem Gate, wenn ein Pixelvergleich fehlschlägt.
- Echte Claude-Sitzungen in Tests nur, wo der Auftrag es verlangt, dann mit dem kleinsten Modell und Ein-Satz-Aufgaben.
- Der Nutzer hat ausdrücklich gebeten, mit Tokens hauszuhalten. Nichts doppelt machen, was auf der Platte liegt.

## Erster Schritt
`plan/prompts/P0-setup.md` ausführen. Das machst du selbst, ohne Unteragenten.
