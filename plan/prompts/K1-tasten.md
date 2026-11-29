# K1 Standardtasten für die geteilte Tastatur des Nutzers

**Modell:** Opus · **Braucht:** M1 · **Instanz:** `INST=k1` (Arbeitsbereich 10: `WS=10`) · **Issue:** #54

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Der Nutzer tippt auf einer geteilten Tastatur
(Vial, Betriebssystem-Layout **Deutsch QWERTZ**) und will (Wortlaut, 2026-11-12): „Always show [conflict warnings]
and for the defaults find some that are non conflicting. Keep in mind that I have a split keyboard. … For example
ctrl + shift + n is not cool since I have to move my hand because they are all on the bottom right. I would like to
keep my hands in the default position, so thumbs on the thumb rows and fingers on the home rows.“
Du wählst neue Standardtasten für Welt, Dialogansicht und Akkorde, die (1) mit den Händen in Grundstellung bequem
sind und (2) mit nichts kollidieren, und setzt sie um.

## Die Tastatur (aus der Vial-Ausgabe `.dev/keyboard.vil`, im Haupt-Arbeitsbaum `~/clankshire/.dev/`)
Physisch, je Hälfte von außen nach innen; Tastencodes sind US-Positionen, das Betriebssystem macht daraus QWERTZ
(KC_Y tippt „z“, KC_Z tippt „y“, KC_SCOLON „ö“, KC_QUOTE „ä“, KC_LBRACKET „ü“, KC_SLASH „-“, „/“ ist Umschalt+7).
- **Ebene 0 links:** oben `Tab Q W E R T [LT2]`, Grundreihe `↓ A S D F G [LAlt]`, unten `LGui Z(y) X C V B`,
  Daumen von außen nach innen `[LT1] Esc Space`.
- **Ebene 0 rechts:** oben `[Entf] Y(z) U I O P Backspace` (innen → außen), Grundreihe `[RAlt] H J K L ö ä`,
  unten `N M , . -(KC_SLASH) ü`, Daumen von innen nach außen `Shift Enter Ctrl`.
- **Ebene 1** (linker äußerer Daumen halten): Ziffern `1–5` links oben, `6–0` rechts oben, Sonderzeichen; Ctrl auch
  auf der linken inneren Taste.
- **Ebene 2** (linke innere obere Taste `LT2` halten, Zeigefinger): **Pfeiltasten auf H J K L** (← ↓ ↑ →).
- **Keine F-Tasten, kein Bild↑/Bild↓, kein Pos1/Ende** auf irgendeiner Ebene. Combo: `LCtrl+B`.
Folgen: **Ctrl ist der rechte äußere Daumen, Shift der rechte innere Daumen, Space und Esc linke Daumen.**
Bequem ist „Ctrl (rechter Daumen) + Taste der linken Hand“ und „Space/Esc (linker Daumen) + rechte Hand“. Schlecht:
Ctrl+Shift zusammen (zwei rechte Daumen) plus eine Taste rechts (z. B. Ctrl+Shift+N, das Beispiel des Nutzers); jede
F-Taste, Bild↑/↓ (gibt es nicht); Ziffern brauchen Ebene 1 (linker Daumen + linke/rechte obere Reihe: geht, ist aber ein
Griff mehr); Pfeile brauchen Ebene 2.

## Lies zuerst
- `plan/specs/04-bedienung.md` §1 (Tastenbelegung), §5 (Dialogansicht), §14 (Einstellungen); `plan/FACTS.md` Zeilen
  zu Akkorden und `keys.json`; `plan/facts/S2.md` (Tastenwiederholung, Akkorde).
- `mod/clankshire/src/input.js` (`DEFAULT_KEYS`), `keys/clankshire.json` (Akkorde), `mod/clankshire/src/ui/dialog.js` (Tasten der
  Dialogansicht, Schutzregeln von B3), `src/pure/keys.js` und `src/ui/settings.js` (Warnungen, Liste der belegten
  Tasten von Claude Code, Herdr, Hyprland), `src/ui/help.js`, `src/strings/*.js` (`keyNames`, Hinweiszeilen).
- Kollisionsquellen (nur lesen): `research/herdr-app-0.1.15/keys.json` bzw. `0.1.14` (Herdr-Standard),
  `~/.config/hypr/` (Hyprland-Bindungen des Nutzers, nur lesen), die Tastenliste von Claude Code (in `pure/keys.js`
  oder `ui/settings.js` hinterlegt; ergänze sie, wenn etwas fehlt, Quelle nennen).

## Dir gehören
`mod/clankshire/src/input.js` (`DEFAULT_KEYS`), `keys/clankshire.json`, die Tastenteile von `ui/dialog.js` und `ui/help.js`,
`src/pure/keys.js` (Kollisionsliste), `src/strings/en.js`/`de.js` (Tastennamen, Hinweise), Tests, die Standardtasten
drücken oder erwarten (`tests/e2e/*.py`, `tests/unit/*.mjs`), `plan/specs/04-bedienung.md` §1/§5, neue Tests
`tests/e2e/test_k1*.py`, `tests/unit/k1*.test.mjs`.

## Was zu tun ist
1. **Bestandsaufnahme:** jede Standardtaste und jeder Akkord heute (Welt, Menüs, Dialogansicht, Akkorde), je mit
   „bequem / geht / schlecht“ auf dieser Tastatur und mit jeder Kollision (Claude Code im Terminal, Herdr global,
   Hyprland, Textfeld der Dialogansicht). Beachte, wo eine Taste wirkt: Akkorde in `global`/`layout:main` sieht auch
   ein Claude Code im Terminal der klassischen Ansicht (heute frisst `ctrl-g` dort Claude Codes „Prompt im Editor“).
2. **Neue Standardtasten** nach diesen Regeln: Grundstellung; Ctrl nur mit Tasten der linken Hand; kein Ctrl+Shift+
   rechte Hand; keine F-Tasten, kein Bild↑/↓; was der Nutzer oft drückt, ohne Ebenenwechsel; jede Aktion behält, wo
   sinnvoll, eine zweite Taste (z. B. Pfeile neben WASD). Was gut ist, bleibt (WASD, E/Enter, Esc fürs Pausenmenü,
   Strg+Leertaste, Strg+Q). Esc bleibt in der Dialogansicht unbelegt (B3). Schnellantworten 1/2/3 bleiben (gleiche Zahl
   wie in Claude Codes eigener Abfrage), bekommen aber je eine bequeme zweite Taste ohne Ebene, die nicht mit anderem
   kollidiert. Hilfe und Blättern in der Dialogansicht brauchen Tasten, die es auf dieser Tastatur gibt.
3. **Umsetzen:** `DEFAULT_KEYS`, `keys/clankshire.json`, Tasten der Dialogansicht, Hilfe, Hinweiszeilen, Spec 04 §1/§5
   (Tabelle alt → neu mit Grund). Die Warnungen im Einstellungsmenü bleiben immer sichtbar (Nutzer); mit den neuen
   Standardtasten zeigt keine Standardtaste mehr eine Warnung (Test).
4. **Tests anpassen**, die alte Standardtasten drücken: auf die neue Taste umstellen, keinen Test abschwächen. Die
   Schutzregeln (nie doppelt senden, Loslassen, 600 ms) bleiben unverändert grün.
5. Bericht mit der Tabelle alt → neu (Aktion, alte Taste, neue Taste, Finger/Daumen, Grund), damit der Orchestrator sie
   dem Nutzer zeigen kann.

## Abnahme
- `WS=10 INST=k1 python3 tools/e2e.py k1 settings dialog notice` grün, danach die ganze Suite einmal grün.
- `node --test tests/unit/`, `node --test tests/e2e/*.mjs`, `python3 -m unittest discover -s tests/tools` grün.
- Unit-Test: keine Standardtaste und kein Standardakkord kollidiert mit der Kollisionsliste; kein Standardakkord nutzt
  Ctrl+Shift mit einer Taste der rechten Hand; keine Standardtaste ist eine F-Taste oder Bild↑/↓.

## Stolperfallen
- `~/.config/hypr`, `~/.config/herdr-app`, `~/.claude` nur lesen; `.dev/g2` nie anfassen.
- Tastennamen in `keys.json` und im Mod sind Zeichen des Betriebssystem-Layouts (QWERTZ), nicht US-Positionen.
- App-Tests nur hinter der Sperre `.dev/applock.py` und mit `WS=10`; echte Tasten nur bei aktivem Testfenster.
- Parallel laufen N1 (Dialog-Panel-Breite in `ui/dialog.js`, Animations-Zeile in `ui/settings.js`) und T3/G4/R1:
  dort nichts anfassen außer den Tastenteilen; Überschneidungen unter „Braucht Änderung außerhalb“ melden.
