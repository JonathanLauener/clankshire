# A4 Eingabe, Laufen, Kamera, Türen

**Modell:** Opus · **Braucht:** A3 · **Instanz:** `INST=a4`

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Das Gerüst zeichnet Karte und Figuren. Du
machst daraus eine spielbare Welt: Die Karte hält die Tastatur, der Nutzer läuft mit seiner Figur, die Kamera
folgt, Türen führen in Innenräume. Das Paket endet mit dem ersten Test durch den Nutzer. Er wird vor allem
merken, ob das Laufen sich gut anfühlt und ob die Tastatur je „weg“ ist. Beides ist wichtiger als jede
Zusatzfunktion.

## Lies zuerst
- `plan/specs/02-engine.md` §6, §9, §10, §11. `plan/specs/04-bedienung.md` §1, §12, §14.
- `plan/facts/S2.md` Abschnitt „Festlegungen“ und `spike/s2/mods/focuslab/` (das erprobte Fokus-Muster: übernimm
  es, erfinde kein eigenes). `plan/facts/S1.md` zu Lauf-Technik und Kamera.
- `mod/clankshire/main.js`, `src/input.js` (Gerüst aus A3), `src/pure/motion.js`, `src/pure/grid.js` (Kopfzeilen).

## Dir gehören
`mod/clankshire/src/input.js`, `mod/clankshire/src/player.js` (neu), `mod/clankshire/src/camera.js` (neu),
`mod/clankshire/src/portals.js` (neu), `mod/clankshire/src/ui/pause.js` und `ui/help.js` (neu, einfache Fassung),
`tests/e2e/test_walk*.py`, `tests/e2e/test_focus*.py`, `keys/clankshire.json` (neu), in `tools/clankshirelib/cmd_install.py`
und `tests/tools/test_install*.py` nur das Eintragen der Akkorde. In `main.js` und `registry.js` nur die nötigen
Einhängepunkte.

## Was zu bauen ist
1. **Fokus** nach Spec 02 §10 und dem Muster aus S2: halten (`focus()` in `init` und nach 300 ms), alle Rückwege
   (`focus`, `closed:<id>`, Klick, `focused()`-Weg mit Prüfung der Überlagerungen, „verloren“), Tab-Selbstbindung
   per `cx.bind_keys` unter eigenem `key_context`, Befehl `tab` ohne Wirkung, Notfall-Akkord. Im Dump steht
   `focused` wahrheitsgemäß, dazu `window_active`.
1a. **Akkorde:** `keys/clankshire.json` mit dem Inhalt von `spike/s2/keys.clankshire.json` (Spec 03 §11).
   `tools/clankshire install --home <h>` trägt ihn in `<h>/keys.json` ein: Grundlage ist die vorhandene Datei, sonst
   `research/herdr-app-0.1.14/keys.json`; nur die Einträge aus `keys/clankshire.json` werden gesetzt, alles andere bleibt
   erhalten; zweimal installieren ändert nichts. Bei `--real` keine Tasten (das baut C4 mit Sicherung).
2. **Tasten zu Aktionen:** Belegung aus Spec 04 §1 als Tabelle, überschreibbar aus `client.json`. Menge
   gedrückter Tasten, geleert bei Panel, Terminal, Fokusverlust und inaktivem Fenster (Spec 02 §10). Befehle `key:down:<taste>` und `key:up:<taste>`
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
  - Palette (`app.palette`), Einstellungen, Hilfe: geöffnet bleibt die Tastatur dort (`focused` falsch, Esc
    schließt sie); nach Esc ist `focused` innerhalb von 0,5 s wieder wahr. Dasselbe bei offenem Pausenmenü und
    offener Hilfe des Mods: Danach reagiert das Panel wieder auf Tasten. Endet bei offener Palette das Terminal
    eines Tabs, behält die Palette die Tastatur.
  - Nach einem App-Neustart: echtes Tab, danach ist `focused` wahr und eine echte Taste bewegt die Figur.
  - Gehaltene **echte** Taste (`wtype -P` oder `hl.dsp.send_key_state` mit `state = "down"`, solange das
    Testfenster aktiv ist), dann wird ein anderes Fenster aktiv (zweite Instanz `INST=a4b` auf demselben
    Arbeitsbereich, per `hl.dsp.focus`), dann loslassen: Die Figur steht nach spätestens 0,5 s auf einer
    Kachelmitte und läuft nach der Rückkehr nicht weiter. (Über `key:` geht das nicht: Diese Tasten sind von der
    Prüfung ausgenommen.)
  - Die Tests mit echten Tasten, Palette, Einstellungen, Hilfe und der Test-Überlagerung (ohne Leiste kommt die
    Tastatur nur über den Weg „verloren“ zurück) laufen nur bei aktivem Testfenster (Spec 02 §12); vorher prüfen,
    sonst als übersprungen melden.
  - `tools/clankshire install` zweimal in eine Test-Home: `keys.json` enthält die Akkorde, sonst unverändert
    (`python3 -m unittest discover -s tests/tools` grün).
- Echte Tasten: derselbe Lauf-Test einmal mit echten Tastendrücken bei aktivem Testfenster (`wtype -P`/`-p` oder
  `hl.dsp.send_key_state`; Spec 02 §12). `send_shortcut` an ein inaktives Fenster nur für einzelne Drücke.
- Kein Zeitgeber läuft pro Kachel: Im Dump bleibt `renders` beim Lauf über 20 Kacheln unter 60.

## Stolperfallen
- Nicht auf Auto-Wiederholung (`is_held`) laufen. Start beim ersten Druck, Ende beim Loslassen.
- Es gibt kein Ereignis „Übergang fertig“: Die Position kommt immer aus `posAt(leg, now)`.
- Spieler und Kamera müssen dieselbe Dauer und Kurve haben, sonst zittert die Figur.
- Einzelne Buchstaben nur im Abschnitt `mod:clankshire` der Tastendatei, nie global.
- Kein blinder Fokus-Wächter: „verloren“ und der `focused()`-Weg holen die Tastatur nur, wenn `herdr-app status`
  keine Überlagerung außer Toasts listet.
- Tasten, die in `keys.json` gebunden sind, lösen kein `on_key_down` aus (nur `on_key_up`).
- `wtype` schickt an das aktive Fenster, auch wenn das nicht die Test-Instanz ist: vorher prüfen.
- Klicktests bewegen den Zeiger des Nutzers (`spike/s2/vpointer.py`): nur bei Bedarf und danach zurücksetzen.
