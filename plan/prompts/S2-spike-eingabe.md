# S2 Prüfen: Tasten, Fokus, Überlagerungen, Steuerung von außen

**Modell:** Opus · **Braucht:** P0, S1 abgeschlossen (beide brauchen das aktive Fenster) · **Instanz:** `INST=s2`
· **Gleichzeitig erlaubt mit:** S3

## Auftrag
Die Welt ist ein Vollbild-Mod, der die Tastatur behalten muss, ein echtes Terminal über sich öffnet und danach
die Tastatur zurückbekommt. Außerdem sollen Agenten den Mod später von außen steuern und abfragen können, um ihn
ohne Menschen zu testen. Beides ist bisher nur aus Quelltext abgeleitet. Du prüfst es am laufenden Programm und
lieferst das erprobte Muster als Code, den Paket A4 übernimmt.

## Lies zuerst
- `research/tech-input-data-multiplayer.md` Abschnitte 1 und 2 (Zeilen 45–306) samt „Test in the spike“.
- `research/tech-rendering.md` Abschnitt 8 (Ton) und Zeile „Overlay on top“ der Schlusstabelle.
- `plan/specs/02-engine.md` §9, §10, §11 und `plan/specs/03-herdr.md` §8, §10, §11.
- `plan/facts/S1.md` (Abschnitt „Empfehlung“), `plan/FACTS.md`.
- Per `grep`: `research/src/herdr-app/defaults/AGENTS.md`, `…/herdr.d.ts`, `…/keys.json`, die mitgelieferten
  Mods `prompt`, `toast`, `peek`, `confirm` unter `research/src/herdr-app/defaults/mods/`.

## Dir gehören
`spike/s2/` und `plan/facts/S2.md`.

## Was zu tun ist
**A. Tasten und Fokus**
1. Protokoll aller `on_key_down` / `on_key_up`: Pfeile, WASD, Ziffern, Leertaste, Enter, Escape, Tab,
   Umschalt+Buchstabe, `/`, F1; eine Taste halten, dann zwei; Wiederholrate unter Hyprland.
2. Fokus beim Start: `handle.focus()` in `init` gegen verzögert; `handle.is_focused()` prüfen.
3. Wer nimmt der Karte die Tastatur und wie kommt sie zurück: `tab.new`, Befehlspalette, Einstellungen,
   Terminal-Überlagerung, Klick. Jeden Rückweg aus Spec 02 §10 einzeln testen.
4. Taste gehalten, dann öffnet eine Überlagerung vor dem Loslassen: kommt `key_up` an? Folge für die Menge
   gedrückter Tasten.
5. `keys.json`: Akkord in `mod:castle`, Notfall-Akkord in `layout:<name>` auf `<mod>.focus`, Eintrag `terminal`
   schaltet eine Belegung ab. Schlage freie, einhändige Akkorde vor für: Fokus auf die Karte, Terminal schließen,
   klassische Ansicht ↔ Welt. Finde den App-Befehl zum Layoutwechsel.
**B. Überlagerungen**
6. `openOverlay({ kind: "dialog", layout: Leiste + Terminal })` für eine laufende Shell: sofort tippen, Escape
   erreicht das Programm, Schließen über `ctrl-shift-w`, eigenen Akkord, `closeOverlay(id)`, Klick daneben. Wohin
   geht die Tastatur danach?
7. Dasselbe mit `kind: "window"` und mit dem Stapel im Layout (`{ "agent": "focused" }` plus `layout.select`):
   Tempo und Fokus im Vergleich. Empfehlung.
8. Kosten der Welt unter der Überlagerung (Beispiel-Mod aus S1 laufen lassen): Lohnt Pausieren?
9. Textfeld (`Input`, `InputState` aus `gpui-base`, Muster im Mod `prompt`) im eigenen Mod: tippen, absenden,
   danach Fokus zurück auf die Karte.
10. Toast-Senke: Wie nennt das Layout den Toast-Mod (`"toast"` an der Wurzel)? Welche `props()` bekommt er
    (Text, Art, Agent)? Kann er sich sofort schließen und den Inhalt an den Karten-Mod weiterreichen?
**C. Steuerung von außen**
11. Erreicht `herdr-app do <mod>.<befehl>` den `nextCommand()`-Strom des Mods? Genaue Schreibweise mit
    Argumenten (`castle.key:down:w`). Verzögerung messen.
12. Falls nein: Befehls-Eingang über einen überwachten Ordner (`watchFolder`) oder über eine Datei, die der
    Mod per Zeitgeber liest. Zusätzlich echte Tasten von außen: `wtype`, `hyprctl dispatch sendshortcut`.
13. Kann der Mod eine Datei unter `data/<mod>/` schreiben (Zustands-Dump) und wie schnell?
14. `mod.json`: welche Felder gibt es, welche braucht ein Vollbild-Mod? Bekommt ein Mod-Block im Layout
    `props` (für Rollen)?
**D. Ton**
15. `playSound` mit WAV, OGG, MP3: Verzögerung, Überlagerung dreier Töne, Verhalten bei 20 s Länge.
16. Musik in eigenem Prozess (`mpv` abgekoppelt): starten, Lautstärke, sicher beenden bei `close()` und beim
    Layoutwechsel.

## Ergebnis: `plan/facts/S2.md`
- Tabelle wie bei S1 (Nr · Frage · Ergebnis · Beleg · Folge).
- Abschnitt „Festlegungen“: das Fokus-Muster in Worten, die Akkorde, die Schreibweise der Befehle von außen,
  Dialog oder Stapel fürs Terminal, Form der Toast-Senke, Tonformat, Musik-Verfahren.
- `spike/s2/mods/focuslab/`: kleinster Mod, der das Fokus-Muster vollständig zeigt (Fokus halten, Terminal
  öffnen und schließen, Fokus zurück, Befehle von außen, Dump schreiben). Vorlage für A4.
- `spike/s2/drive.sh`: Beispielaufrufe für Befehl senden und Dump lesen. Vorlage für `tools/e2e.py`.

## Abnahme
- Jede Nummer beantwortet, mit Beleg.
- Ablauf ohne Mensch nachweisbar: `spike/s2/drive.sh` sendet „Taste w drücken“, liest den Dump und zeigt die
  geänderte Position, zehnmal hintereinander ohne Fehlschlag.
- `focuslab` läuft ohne Fehler in `tools/dev.sh status`.

## Stolperfallen
- Kein blinder Wächter, der ständig Fokus holt: Er würde ihn auch der Befehlspalette stehlen.
- Einzelne Buchstaben nie in `global` oder `layout:` binden (sie würden in Terminals verschluckt).
- Für Überlagerungs-Tests reicht eine Shell. Keine Claude-Sitzung starten.
- Fenster muss für Tastentests sichtbar und aktiv sein. Sag im Bericht, welche Tests das brauchen.
