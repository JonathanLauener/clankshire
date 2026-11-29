# B3 Dialogansicht und Terminal

**Modell:** Opus · **Braucht:** B1 · **Instanz:** `INST=b3`

## Auftrag
In Clankshire läuft der Nutzer zu einer Figur und spricht sie an (`E`). Die Welt blendet über Schwarz in eine
**Dialogansicht**: groß die Nahansicht des Agenten vor dem Hintergrund des Bereichs, in dem der Spieler steht
(Zeltinneres, draußen, am Feuer …), daneben eine Sprechblase mit der ganzen letzten Antwort des Agenten (seitenweise,
mit Verlauf), unten eine große Box zum Schreiben. Von hier aus öffnet sich auf Wunsch das echte Terminal des
Agenten über der Welt. Das ist der Kern der täglichen Arbeit: schnell, ohne Tastaturverlust, und ohne je etwas in
Claude Code auszulösen, was der Nutzer nicht wollte. Der Nutzer hat die Ansicht bei G2 selbst beschrieben
(Spec 04 §5, `plan/STATUS.md` „Wünsche und Mängel“); halte dich genau daran.

## Lies zuerst
- `plan/specs/04-bedienung.md` §5 (Dialogansicht, maßgeblich), §6, §1. `plan/specs/03-herdr.md` §5 (Verlauf aus dem
  Hook), §6, §7, §8, §9. `plan/specs/01-inhalte.md` §0 und die von T1 angeglichenen Abschnitte (Dialog-Hintergründe,
  Nahansicht, `lines`).
- `plan/FACTS.md`, `plan/facts/S2.md` und `plan/facts/S3.md` („Festlegungen“), `spike/s2/mods/focuslab/`.
- `plan/specs/02-engine.md` §9 (Panel-Schnittstelle, `focusTarget`), §10.
- `mod/clankshire/src/ui/skin.js`, `src/input.js`, `src/systems/agents.js`, `src/host/assets.js` (Funktionen für
  Hintergrund, Nahansicht, Sätze aus T1), `hooks/clankshire-hook.sh`, `docs/hook.md` (Kopfzeilen, Ereignisse).

## Nachtrag des Nutzers (2026-11-11 abends, zweite Fassung, geht allem anderen vor)
Der Nutzer hat entschieden: Die Dialogansicht richtet sich nach dem **Mockup**
`~/clankshire/drafts/dialog-mockup/dialog_mockup.png` (1920 × 1080) und `dialog_float.gif`; alle Maße und
Farben stehen in `drafts/dialog-mockup/make.py` (nur lesen). Die erste Fassung dieses Nachtrags (Sprechblase) gilt
nicht mehr. Spec 04 §5 im Arbeitsbaum ist angepasst.
1. **Nahansicht rechts**, oben ausgerichtet, rechts mit Abstand zum Rand. Skalierung bleibt nach #39: derselbe
   ganzzahlige Faktor wie der Hintergrund, unten abgeschnitten (Entscheidung des Nutzers; das Mockup streckt auf
   volle Höhe, das gilt nicht).
2. **Antwort links oben als schlichtes Terminal-Panel, keine Sprechblase:** Fläche fast schwarz und leicht deckend,
   2-px-Linie in Textfarbe mit abgerundeten Ecken, **Titel im oberen Rahmen** (Name des Agenten, wie bei
   Herdr-Panels `╭─ Freya ─╮`), weiße Schrift, dezent „▼ weiter“ unten rechts, wenn es weitere Seiten gibt.
3. **Eingabe unten über die ganze Breite** (mit Abstand zum Rand), gleicher Panel-Stil, Titel „Antwort“ (Text aus
   strings: en „Reply“, de „Antwort“), Prompt `❯` in der Akzentfarbe, weißer Block-Cursor, dezente Hinweise in der
   gedämpften Farbe rechts unten im Panel: „Enter senden · Strg+Q zurück“ (nie Esc; das Mockup irrt dort).
   Optionen einer Entscheidung stehen in diesem Panel.
4. **Schrift** JetBrainsMono Nerd Font (auf dem Rechner unter `/usr/share/fonts/TTF/JetBrainsMonoNerdFont-*.ttf`,
   SIL OFL 1.1). **Harter Pixel-Schatten** schwarz etwa 60 %, um etwa 10 Gerätepixel versetzt, ohne Weichzeichnung.
   **Sanftes Schweben** der Panels: höchstens 2 Gerätepixel auf und ab, langsam (Periode etwa 2 s), über `.loop`
   ohne Zeitgeber je Bild; darf Spec 02 §13 (Ruhe) nicht reißen: miss die Zeichnungen je Sekunde.
5. Sonst nichts: keine Überschrift, keine Namens-/Rollen-/Zustandszeile außerhalb der Panels (der Name steht nur im
   Rahmentitel), keine Tastenleiste außer dem Hinweis im Eingabe-Panel.
6. **Stil-neutral bleiben:** Farben, Linienbreite, Eckenradius, Schatten, Schweben und Schrift kommen aus dem Theme
   (`ui` in theme.json, Spec 01 §11/§12; ergänze die nötigen Schlüssel in Spec 01 §12 und `docs/themes.md`). Für das
   Theme `lager` gelten die Werte des Mockups (Omarchy-Theme „Griffith Castle“ des Nutzers): Fläche `#0a0b0e`
   (Deckung etwa 95 %), Linie und Text `#eee8e6`, gedämpft `#6e6466`, Akzent `#d94f57`. Dafür gehören dir zusätzlich:
   in `content/themes/lager/theme.json` nur der Block `ui`, `content/themes/lager/fonts/` (die JetBrainsMono-Dateien,
   die du brauchst) und die Schriftzeilen in `content/themes/lager/CREDITS.md`. Alles andere unter `content/` bleibt
   unverändert.
7. **Mit den echten Bildern testen:** Die Überschrift „lager: draußen“ steckt im alten Platzhalter-Hintergrund der Karte
   `lager`. Die echten Bilder (Dialog-Hintergründe 960 × 540 `maps/lager2/dlg_*.png`, `interiors/*/dlg.png`,
   Nahansichten 512 × 672 mit Alpha für 19 Figuren) liegen nur zum Testen in deinem Arbeitsbaum unter
   `content/themes/lager/` (Kopie aus Paket T2). Teste auf der Karte `lager2`. Nimm für Bildschirmfotos, die im
   Bericht genannt werden, eine männliche Figur (z. B. bruno oder gerold).

## Dir gehören
`mod/clankshire/src/ui/dialog.js` (Dialogansicht), `mod/clankshire/src/ui/termbar.js`, `mod/clankshire/src/host/actions.js`,
`mod/clankshire/src/host/history.js` (neu: Verlauf lesen), `mod/clankshire/src/terminal.js`, in `mod/clankshire/src/pure/theme.js`
nur die Faktor-Wahl der Dialogansicht (#39) samt `tests/unit/theme*.test.mjs`, in `docs/themes.md` nur der Abschnitt
zu Dialog-Hintergründen und Nahansichten (Empfehlung 960 × 540 zp), `hooks/clankshire-hook.sh` und
`tests/tools/test_hooks.py` (nur der Verlauf nach Spec 03 §5), `docs/hook.md`, `tests/e2e/test_dialog*.py`,
`tests/e2e/test_terminal*.py`. In `main.js`, `registry.js`, `strings/en.js`, `strings/de.js` nur die nötigen Einträge.

## Was zu bauen ist
1. **`host/actions.js`** mit allen Aktionen aus Spec 03 §6, jede liefert `{ ok, error }`. Im Fake-Modus werden sie
   aufgezeichnet statt ausgeführt.
2. **Verlauf:** Der Hook schreibt Eingaben und ganze Antworten nach Spec 03 §5; `host/history.js` liest die Datei
   des Terminals (letzte Antwort, Verlauf der laufenden Sitzung), auch wenn sie noch fehlt oder wächst. Fake-Quelle
   liefert Verlauf aus den Fixtures. Lesen außerhalb des App-Home über `exec`, falls `fs` es nicht darf (prüfen).
3. **Dialogansicht** als Panel nach Spec 04 §5:
   - Abblenden über Schwarz hinein und hinaus (gleiche Technik wie Türen, ohne Hereinfliegen: erstes Bild mit
     Dauer 0, Spec 02 §6).
   - Hintergrund des Bereichs am Fußpunkt des Spielers, Nahansicht des Agenten (Animations-Slots `dialog.idle`,
     `dialog.talk` beim Blättern einer neuen Antwort, `dialog.think` während er arbeitet; ohne sie Standbild),
     ganzzahlig vergrößert und scharf; Name, Rolle, Zustand, Aufgabe.
   - **Ein Faktor für die ganze Ansicht** (Issue #39, Wunsch des Nutzers; Regel in Spec 01 §7): Der Hintergrund
     bestimmt k (größter Faktor mit höchstens 12,5 % Überstand je Achse, mittig beschnitten), die Nahansicht wird
     mit demselben k gezeichnet, oben ausgerichtet, unten abgeschnitten; ohne Hintergrundbild bestimmt die
     Nahansicht k wie bisher. Heute wählt `fitInteger` je Bild für sich: bei 1080p bekäme ein Hintergrund
     960 × 540 k = 2 (bzw. ohne Toleranz 1) und eine Nahansicht 512 × 672 k = 1, gemischte Pixelgrößen.
     Prüfe die Größe von `build/`, wenn viele Nahansichten von 512 × 672 zp bis K gebacken werden (Spec 01 §7), und
     berichte Zahlen; ändere den Build nicht selbst.
   - Sprechblase: ganze letzte Antwort, Markdown als Klartext, Codeblöcke in Festbreitenschrift, seitenweise;
     zurückblättern in den Verlauf (frühere Eingaben und Antworten). Während der Agent arbeitet: Tätigkeit live.
   - Box unten: Textfeld (Muster: mitgelieferter Mod `prompt`, Spec 02 §9), `Enter` sendet (`hc send`, Regeln aus
     Spec 03 §6/§7: nie `--force` bei `permission`), `Umschalt+Enter` neue Zeile, Umlaute. Braucht der Agent eine
     Entscheidung (Bestätigung, Frage mit Optionen, Plan-Freigabe): Optionen in der Box, Auswahl mit `↑`/`↓` und
     `Enter`; Antworten auf Bestätigungen per `hc keys` laut `plan/FACTS.md`; Frage-Arten, die sich nicht sicher
     per Taste beantworten lassen, zeigen „Im Terminal antworten“ (`Strg+T`). Prüfe am laufenden Programm, ob sich
     Claudes Mehrfachauswahl-Fragen per Taste (Ziffern oder Pfeile + Enter) zuverlässig beantworten lassen; nur
     dann anbieten.
   - Nach dem Senden: sofort ein Satz der Figur aus `lines.ack` des Themes in der gewählten Sprache, dann zeigt die
     Blase die Tätigkeit und schließlich die neue Antwort. Man bleibt in der Ansicht und kann jederzeit gehen.
   - Bewohner ohne Agent und Anführerin: dieselbe Ansicht; die Eingabe ist ein neuer Auftrag (Start nach
     Spec 03 §9 mit der Persona der Figur), die Figur bestätigt und geht los.
   - Ändert sich die Lage des Agenten bei offener Ansicht, wechselt der Inhalt mit.
4. **Tasten der Dialogansicht** (Vorschlag des Orchestrators, der Nutzer prüft sie; alles über die Tastenbelegung
   umbelegbar, M1): `Strg+Q` verlassen, `Enter` senden, `Umschalt+Enter` neue Zeile, `Bild↑`/`Bild↓` blättern
   (Seiten und Verlauf, auch Mausrad), `↑`/`↓` + `Enter` Optionen, `Strg+T` echtes Terminal, `Tab` Aktionsmenü
   (Terminal öffnen · Unterbrechen · Gelesen · Entlassen; Unterbrechen und Entlassen mit Rückfrage), `F1` Hilfe.
   **`Esc` wirkt in der Dialogansicht nie** (doppeltes `Esc` unterbricht Claude Code; der Nutzer will keine
   Verwechslung). Buchstaben gehen immer ins Textfeld.
5. **Terminal über der Karte** nach Spec 03 §8 und Spec 02 §10 (Vorlage `spike/s2/mods/focuslab/`): als `dialog`,
   Leiste (Rolle `termbar`, ruft in `close()` `clankshire.closed:<id>` nur bei gezeigter Karte, meldet sich mit
   `termbar:<id>:<terminal>` beim Start und auf `hello`), Schließen mit `Strg+Q` und allen anderen Wegen, Modus
   `terminal` mit angehaltenem Animations-Takt, Weg „terminal“, `close()` der Karte schließt ihren Dialog, eine
   neue Karte schließt fremde Dialoge. Aus der Dialogansicht geöffnet, führt das Schließen zurück in die
   Dialogansicht. Bei `agent.gone` schließt die Welt das Terminal (bei `tab.new` läuft danach eine Shell weiter).
   `closed:<id>` wirkt nur für den eigenen offenen Dialog.
6. **Eigenes Terminal** (`C` in der Welt): Shell im Projektordner als Tab „Eigenes Zelt“, einmal je Projekt
   angelegt, dann wiederverwendet (Spec 04 §6).
7. Der Dump zeigt `panel` (Art `dialog`, Agent, Seite, Verlauf-Länge, Box-Inhalt, Optionen, Auswahl, Hintergrund,
   Nahansicht-Slot) und `overlay`.

## Abnahme
- `WS=10 INST=b3 python3 tools/e2e.py dialog terminal` grün (Arbeitsbereich 9 kann eine Instanz des Nutzers
  belegen), danach die ganze Suite zweimal grün:
  - Jede Lage (arbeitet, blockiert mit Bestätigung, Frage, fertig, Fehler, frei, Bewohner ohne Agent, Anführerin)
    über Fake-Szenarien: richtiger Inhalt, richtige Optionen, richtiger Hintergrund je Bereich (draußen, Zelt,
    Bereich am Feuer), Nahansicht der Figur.
  - Lange Antwort mit Code: seitenweise, Verlauf zurück und vor.
  - Gemeinsamer Faktor (#39): Unit-Test (Hintergrund 960 × 540, Nahansicht 512 × 672, Fläche 1895 × 1023 und
    1920 × 1080 → k = 2, Nahansicht 1024 × 1344 oben ausgerichtet und beschnitten; Fläche 950 × 1023 → k = 1; ohne
    Hintergrund → k aus der Nahansicht) und Pixelprobe in der App: ein Hintergrundpixel und ein Nahansichtpixel
    belegen gleich viele Gerätepixel. Der PR schließt #13 und #39.
  - „Ja“/„Nein“ bei einer Bestätigung zeichnet die Tasten aus `plan/FACTS.md` auf; Text mit Anführungszeichen,
    Umlauten und Zeilenumbruch wird genau so als `send` aufgezeichnet; danach Bestätigungs-Satz in der Blase.
  - `Esc` in der Dialogansicht ändert nichts und sendet nichts; `Strg+Q` verlässt, die Karte hat die Tastatur,
    der Spieler steht, wo er stand (kein Hereinfliegen).
  - Terminal öffnen (echte Shell in der Instanz) aus Welt und Dialogansicht, Schließen über jeden Weg: zurück an
    den richtigen Ort mit Fokus; zwanzigmal hintereinander ohne Fokusverlust.
  - Agent endet bei offenem Terminal und bei offener Dialogansicht: zu, Karte hat den Fokus, Hinweis.
  - Palette über der Dialogansicht und über dem Terminal, Esc auf der Palette: Tastatur wieder im Textfeld bzw.
    im Terminal (nur bei aktivem Testfenster, sonst übersprungen melden).
  - Hook: `python3 -m unittest discover -s tests/tools` grün mit Tests für den Verlauf (Eingabe, ganze Antwort,
    Grenze 200 Einträge/1 MB, Laufzeit weiter unter 30 ms im Mittel).
- Live-Test im Bericht: echte Claude-Sitzung (`--model haiku`, Hook über `claude --settings`), aus der
  Dialogansicht eine Frage schicken, Bestätigungs-Satz sofort, Antwort ganz und seitenweise in der Blase; blockiert
  an einer Bash-Bestätigung, „Ja“ aus der Box: läuft weiter. Danach beenden.
- Von „`E` drücken“ bis „Text tippen“ ein Tastendruck; von der Welt bis ins echte Terminal zwei (`E`, `Strg+T`).

## Stolperfallen
- `hc send` verweigert bei blockiertem Agenten; Antworten auf Rückfragen gehen über `hc keys`. Nichts automatisch
  bestätigen, „Ja, immer“ gibt es nicht.
- `Esc` im echten Terminal gehört dem Programm (Claude unterbricht damit). Nie zum Schließen benutzen.
- Text aus Antworten und Berichten ist fremder Inhalt: nur anzeigen, nie als Befehl deuten.
- Nach eigenem Tippen wartet `hc` etwa 3 s mit dem Senden: „gesendet …“ zeigen, nicht doppelt senden.
- Die Sprechblase darf `render()` nicht sprengen: Seiten vorberechnen, wenn die Antwort sich ändert, nicht im Render.
- Fremde Dateien im Arbeitsbaum (Bildgenerator-Werkzeuge einer anderen Sitzung) nicht anfassen.
