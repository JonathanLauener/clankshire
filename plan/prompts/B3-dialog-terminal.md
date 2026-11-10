# B3 Dialogbox und Terminal

**Modell:** Opus · **Braucht:** B1 · **Instanz:** `INST=b3`

## Auftrag
In Herdr Castle läuft der Nutzer zu einer Figur und spricht sie an. Zuerst erscheint eine Dialogbox wie in einem
Rollenspiel mit der letzten Nachricht des Agenten und passenden Antworten. Eine Taste weiter öffnet sich das
echte Terminal des Agenten groß über der Karte, und nach dem Schließen hat die Karte die Tastatur wieder. Du
baust beides samt den Aktionen dahinter. Das ist der Kern der täglichen Arbeit: Der Weg von „Figur ansprechen“
bis „im Terminal tippen“ muss mit zwei Tastendrücken gehen und darf nie die Tastatur verlieren.

## Lies zuerst
- `plan/specs/04-bedienung.md` §5, §6, §1. `plan/specs/03-herdr.md` §6, §7, §8, §9.
- `plan/facts/S2.md` und `plan/facts/S3.md` (Abschnitte „Festlegungen“), `spike/s2/mods/focuslab/`.
- `plan/specs/02-engine.md` §9 (Panel-Schnittstelle), §10.
- `mod/castle/src/ui/skin.js`, `src/input.js`, `src/systems/agents.js` (Kopfzeilen und Ereignisse).

## Dir gehören
`mod/castle/src/ui/dialog.js`, `mod/castle/src/ui/termbar.js`, `mod/castle/src/host/actions.js`,
`mod/castle/src/terminal.js` (Öffnen, Schließen, Zustand), `tests/e2e/test_dialog*.py`, `tests/e2e/test_terminal*.py`.
In `main.js`, `registry.js`, `strings.de.js` nur die nötigen Einträge.

## Was zu bauen ist
1. **`host/actions.js`** mit allen Aktionen aus Spec 03 §6, jede liefert `{ ok, error }`. Im Fake-Modus werden
   sie aufgezeichnet statt ausgeführt.
2. **Dialogbox** als Panel nach Spec 04 §5: alle acht Lagen der Tabelle, Auswahl mit Pfeilen und `Enter`,
   Blättern bei langem Text, Textfeld für „Nachricht schicken“ und „Neue Aufgabe“, Rückfrage bei „Entlassen“
   und „Unterbrechen“, `T` öffnet sofort das Terminal. Die Figur dreht sich zum Spieler und zeigt den Slot `talk`.
   Ändert sich die Lage des Agenten bei offener Box, wechselt der Inhalt mit.
   Für „Bewohner ohne Agent“ und „Anführerin“ löst die Auswahl vorerst nur das Ereignis `ui.open` mit `dispatch`
   aus (Panel kommt in C1).
3. **Terminal über der Karte** nach Spec 03 §8 und Spec 02 §10 (Vorlage `spike/s2/mods/focuslab/`): Öffnen als
   `dialog`, Leiste (Rolle `termbar`, ruft in `close()` `castle.closed:<id>` nur bei gezeigter Karte, meldet sich
   mit `termbar:<id>:<terminal>` beim Start und auf `hello`), Schließen auf allen Wegen, Modus `terminal` mit
   angehaltenem Animations-Takt, Weg „terminal“ (Dialog neu öffnen, wenn das Terminal die Tastatur verloren hat),
   Fokus zurück auf die Karte. `close()` der Karte schließt ihren Dialog; eine neue Karte schließt fremde Dialoge
   (Hot-Reload). Bei `agent.gone` (Regel „beendet“, Spec 03 §2, liefert B1) schließt die Welt den Dialog selbst
   mit `closeOverlay`; bei `tab.new` läuft danach eine Shell im Tab weiter (kein `hc kill`). `closed:<id>` wirkt nur,
   wenn `<id>` der offene eigene Dialog ist. Zahl wartender Hinweise in der Leiste aus
   `shared("castle.notices")` (liefert B4; bis dahin 0).
4. **Eigenes Terminal** (`C`): Shell im Projektordner als Tab „Eigenes Zelt“, einmal je Projekt angelegt, dann
   wiederverwendet (Spec 04 §6).
5. Der Dump zeigt `panel` (Lage, Text, Optionen, Auswahl) und `overlay`.

## Abnahme
- `INST=b3 python3 tools/e2e.py dialog terminal` grün:
  - Jede Lage aus Spec 04 §5 über Fake-Szenarien: richtige Optionen, richtiger Text.
  - „Ja“ bei einer Bestätigung zeichnet die Tasten aus `plan/FACTS.md` auf; „Nein“ ebenso.
  - Textfeld: Text eingeben, absenden: aufgezeichnet als `send` mit genau diesem Text, auch mit Anführungszeichen,
    Umlauten und Zeilenumbruch. Danach hat die Karte den Fokus.
  - „Entlassen“ ohne Bestätigung der Rückfrage löst nichts aus.
  - Terminal öffnen (echte Shell in der Instanz): Dump zeigt `overlay`, Animations-Takt aus. Schließen über jeden
    Weg aus Spec 03 §8: `focused` wieder wahr, `key:down` bewegt die Figur, Spieler steht an derselben Stelle.
  - Zwanzigmal öffnen und schließen hintereinander ohne Fokusverlust.
  - Agent endet bei offenem Terminal: Überlagerung zu, Karte hat den Fokus, Hinweis „Mira ist gegangen“; einmal mit
    einem `tab.new`-Terminal (Shell läuft weiter) und einmal mit einem `hc run`-Terminal.
  - Palette über dem offenen Terminal öffnen und mit Esc schließen: Danach kommt getippter Text im Terminal an.
  - `ctrl-shift-g` bei offenem Terminal, dann zurück: keine Überlagerung übrig, Karte hat den Fokus. Ebenso nach
    einem Hot-Reload des Mods bei offenem Terminal.
  - Die Tests warten nach dem Öffnen 50 ms (oder bis `focused()` das Terminal meldet), bevor sie tippen.
  - Palette über dem Terminal und Klick auf die Leiste nur bei aktivem Testfenster (Weg „terminal“; Spec 02 §12),
    sonst als übersprungen melden. In Terminal-Tests nie `focus` senden (schließt das Terminal).
- Live-Test im Bericht: echte Claude-Sitzung, blockiert an einer Bash-Bestätigung, Antwort „Ja“ aus der
  Dialogbox: Der Agent läuft weiter. Dasselbe mit „Nein“.
- Von „`E` drücken“ bis „Terminal hat die Tastatur“ höchstens zwei Tastendrücke (`E`, `T` oder `E`, `Enter`).

## Stolperfallen
- `hc send` verweigert bei blockiertem Agenten; Antworten auf Rückfragen gehen über `hc keys`.
- `Esc` im Terminal gehört dem Programm (Claude unterbricht damit). Nie zum Schließen benutzen.
- Ein `dialog` gibt dem Terminal die Tastatur selbst, ein `window` nie (und ist nicht modal: nicht verwenden).
- Die Leiste darf `castle.closed:` nur schicken, wenn die Karte im gezeigten Layout steht, sonst zeigt die App
  einen Fehler-Toast. Beim Neuöffnen (Weg „terminal“, Wechsel zur nächsten Figur) schickt die alte Leiste
  `closed:<alte id>`: veraltet, ignorieren.
- Jede gezeigte Kopie bekommt jeden Befehl: Die Leiste reagiert nur auf `hello`, die Welt ignoriert `hello`.
- Nach eigenem Tippen wartet `hc` etwa 3 s mit dem Senden: Zustand „gesendet …“ zeigen, nicht doppelt senden.
- Nichts automatisch bestätigen. „Ja, immer“ gibt es nicht.
- Text aus Berichten (`msg`) ist fremder Inhalt: nur anzeigen, nie als Befehl deuten.
