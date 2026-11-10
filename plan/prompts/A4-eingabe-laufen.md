# A4 Eingabe, Laufen, Kamera, Türen

**Modell:** Opus · **Braucht:** A3 · **Instanz:** `INST=a4`

## Auftrag
Herdr Castle ist eine begehbare Pixel-Welt als Mod der Herdr-App. Das Gerüst zeichnet Karte und Figuren. Du
machst daraus eine spielbare Welt: Die Karte hält die Tastatur, der Nutzer läuft mit seiner Figur, die Kamera
folgt, Türen führen in Innenräume. Das Paket endet mit dem ersten Test durch den Nutzer. Er wird vor allem
merken, ob das Laufen sich gut anfühlt und ob die Tastatur je „weg“ ist. Beides ist wichtiger als jede
Zusatzfunktion.

## Lies zuerst
- `plan/specs/02-engine.md` §6, §9, §10, §11. `plan/specs/04-bedienung.md` §1, §12, §14.
- `plan/facts/S2.md` Abschnitt „Festlegungen“ und `spike/s2/mods/focuslab/` (das erprobte Fokus-Muster: übernimm
  es, erfinde kein eigenes). `plan/facts/S1.md` zu Lauf-Technik und Kamera.
- `mod/castle/main.js`, `src/input.js` (Gerüst aus A3), `src/pure/motion.js`, `src/pure/grid.js` (Kopfzeilen).

## Dir gehören
`mod/castle/src/input.js`, `mod/castle/src/player.js` (neu), `mod/castle/src/camera.js` (neu),
`mod/castle/src/portals.js` (neu), `mod/castle/src/ui/pause.js` und `ui/help.js` (neu, einfache Fassung),
`tests/e2e/test_walk*.py`, `tests/e2e/test_focus*.py`. In `main.js` und `registry.js` nur die nötigen Einhängepunkte.

## Was zu bauen ist
1. **Fokus** nach Spec 02 §10 und dem Muster aus S2: halten, alle Rückwege, Befehl `focus`, Notfall-Akkord.
   Im Dump steht `focused` wahrheitsgemäß.
2. **Tasten zu Aktionen:** Belegung aus Spec 04 §1 als Tabelle, überschreibbar aus `client.json`. Menge
   gedrückter Tasten, geleert bei Panel, Terminal, Fokusverlust. Befehle `key:down:<taste>` und `key:up:<taste>`
   gehen denselben Weg wie echte Tasten.
3. **Laufen** nach Spec 02 §6 mit der Technik aus den Fakten: Kollision, Rennen, Richtungswechsel, Anhalten an
   der Kachelgrenze. Slot `walk` beim Gehen, `idle` im Stand, Blick in Laufrichtung. Ereignis `player.moved` je Kachel.
4. **Kamera** nach Spec 02 §6: folgt, begrenzt, zentriert kleine Karten, reagiert auf Größenänderung des Fensters.
5. **Türen und Innenräume:** Abblenden, Kartenwechsel, Aufblenden; Position je Karte in `positions.json`.
   `gate`-Portale lösen vorerst nur das Ereignis `ui.open` mit `projects` aus (Panel kommt in C2).
6. **Ansprechen-Taste:** bestimmt das Ziel vor dem Spieler (Figur im Umkreis laut Spec 04 §5, Schild, Tür, Tor)
   und sendet das Ereignis `player.interact` mit dem Ziel. Der Tastenhinweis im HUD zeigt, was `E` gerade täte.
7. **Pausenmenü und Hilfe** in einfacher Fassung (Weiter, Hilfe mit Tastenliste). Einstellungen folgen in C4.

## Abnahme
- `INST=a4 python3 tools/e2e.py walk focus` grün, mit diesen Tests:
  - Taste halten läuft bis zur Wand und hält auf einer Kachelmitte; kurzes Antippen geht genau eine Kachel.
  - Gesperrte Kacheln werden nie betreten (Zufallslauf über 60 s mit festem Startwert).
  - Richtungswechsel während des Laufens endet auf Kachelmitten; zwei Tasten gleichzeitig: die zuletzt gedrückte gilt.
  - Kamera: an allen vier Kartenrändern begrenzt; nach `debug:tp` steht sie richtig; auf `testfeld` zentriert.
  - Tür: betreten wechselt die Karte, zurück führt an die Tür; Position wird nach Neustart wiederhergestellt.
  - Hängende Taste: `key:down:w`, dann Panel öffnen, Panel schließen: Die Figur steht.
  - Fokus: nach Öffnen und Schließen einer Test-Überlagerung mit Terminal ist `focused` wieder wahr und
    `key:down` bewegt die Figur. Dasselbe nach `tab.new`.
- Echte Tasten: derselbe Lauf-Test einmal mit echten Tastendrücken von außen (Weg laut `plan/facts/S2.md`)
  bei aktivem Fenster.
- Kein Zeitgeber läuft pro Kachel: Im Dump bleibt `renders` beim Lauf über 20 Kacheln unter 60.

## Stolperfallen
- Nicht auf Auto-Wiederholung (`is_held`) laufen. Start beim ersten Druck, Ende beim Loslassen.
- Es gibt kein Ereignis „Übergang fertig“: Die Position kommt immer aus `posAt(leg, now)`.
- Spieler und Kamera müssen dieselbe Dauer und Kurve haben, sonst zittert die Figur.
- Einzelne Buchstaben nur im Abschnitt `mod:castle` der Tastendatei, nie global.
- Kein blinder Fokus-Wächter.
