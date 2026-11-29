# Spec 04: Bedienung und Oberfläche

Maße in Zeichenpixeln (zp) oder Kacheln (32 zp). Alle Texte stehen in `strings/<sprache>.js` (Englisch, Deutsch). Farben und Schrift kommen
aus dem Thema. Jedes Panel zeigt unten seine Tasten als Hinweiszeile.

## §1 Tasten (Standard, in den Einstellungen umstellbar)
| Aktion | Taste | Gilt |
|---|---|---|
| Laufen | `W A S D` oder Pfeile | Welt |
| Rennen | Umschalt halten | Welt |
| Ansprechen, Tür, Schild, Tor | `E` oder `Enter` | Welt |
| Terminal der nächsten Figur direkt | `T` | Welt, Listen (in der Dialogansicht eine eigene Taste, §5) |
| Zum dringendsten Hinweis teleportieren | `G` | Welt |
| Hinweis beantworten | `1`, `2`, `3` oder `Z`, `U`, `I` | Welt, wenn ein Hinweis Antworten anbietet |
| Hinweise durchgehen | `N` | Welt |
| Übersichtskarte | `M` | Welt |
| Filter | `F` | Welt, Übersichtskarte |
| Schnellsuche | `-` oder `/` | Welt |
| Befehle (Agent losschicken) | `O` | Welt |
| Projekte | `P` | Welt |
| Chronik (Stufen, Statistik) | `K` | Welt |
| Eigenes Terminal (Shell im Projektordner) | `C` | Welt |
| Hilfe | `H` | überall (in der Dialogansicht `Strg+G`: Buchstaben gehen ins Textfeld, §5) |
| Pausenmenü, zurück in Menüs der Welt | `Esc` | nur in der Welt und ihren Menüs; nie in der Dialogansicht, nie über einem Terminal (doppeltes `Esc` unterbricht Claude Code) |
| Dialogansicht verlassen | `Strg+Q` | Dialogansicht |
| Senden, neue Zeile | `Enter`, `Umschalt+Enter` oder `Alt+Enter` | Dialogansicht |
| Auswahl | Pfeile oder `W S`, `Enter` | Panels |
| Neues Projekt, Karte oder Thema ändern | `N`, `U` | Projektliste (§11) |
| Terminal schließen | `Strg+Q` (auch `Strg+Umschalt+W`/`X`) | Welt, Terminal |
| Klassische Ansicht ↔ Welt | `Strg+Esc` | überall |
| Notfall: Tastatur auf die Karte | `Strg+Leertaste` | Welt, Terminal |
Akkorde laut Spec 03 §11 (Taste der klassischen Ansicht seit K1 `Strg+Esc`). `Tab` hat keine Aktion: Es ist auf `clankshire.tab` gebunden, nur damit es der Karte nicht
die Tastatur nimmt (Spec 02 §10). Einzelne Buchstaben wirken nur, wenn die Karte den Fokus hat, nie in Terminals
oder Textfeldern.

**Standardtasten für die geteilte Tastatur des Nutzers (K1, 2026-11-12).** Vial-Tastatur, Betriebssystem-Layout
Deutsch QWERTZ; rechte Daumenreihe von innen nach außen Umschalt, Enter, Strg; linke Daumen Leertaste und Esc; linkes
Alt ist die innere Taste der linken Grundreihe (Zeigefinger), rechtes Alt ist AltGr. Ziffern nur auf Ebene 1; Pfeile
auf Ebene 2 (H J K L), dazu `↓` auf Ebene 0 links außen in der Grundreihe (kleiner Finger); keine F-Tasten, kein
Bild↑/↓, kein Pos1/Ende. Regeln: Hände in Grundstellung; Strg nur mit Tasten der linken Hand, Alt nur mit Tasten der
rechten; nie Strg+Umschalt mit einer Taste der rechten Hand; keine F-Taste, kein Bild↑/↓; jede Aktion hat eine Taste
ohne Ebenenwechsel und eine, die nicht zwei Tasten unter demselben Daumen braucht; keine Standardtaste kollidiert mit Claude Code oder der
Shell im Terminal (für Akkorde), dem Textfeld der Dialogansicht, Herdrs `keys.json`, Hyprland oder fcitx5
(`pure/keys.js` `TERMINAL_KEYS`, `TEXT_KEYS`; Prüfung `tests/unit/k1_keys.test.mjs`). Die Warnungen im
Einstellungsmenü bleiben immer sichtbar; mit den Standardtasten zeigt keine eine Warnung.

| Aktion | alt | neu | Finger | Grund |
|---|---|---|---|---|
| Klassische Ansicht ↔ Welt (Akkord, `global` und `layout:clankshire`) | `Strg+G` | `Strg+Esc` | rechter äußerer + linker mittlerer Daumen | `Strg+G` öffnet in Claude Code den Prompt im Editor; der globale Akkord nahm ihm die Taste in der klassischen Ansicht. `Strg+Esc` braucht kein Programm im Terminal, Herdr und Hyprland belegen es nicht |
| Hinweis beantworten 1 / 2 / 3 | `1` / `2` / `3` | `1` / `2` / `3`, dazu `Z` / `U` / `I` | Ebene 1 bzw. rechte obere Reihe (Zeige-, Zeige-, Mittelfinger) | Ziffern brauchen Ebene 1. Die Ziffern bleiben (dieselbe Zahl wie in Claude Codes Abfrage). Die Hinweiszeile unter einem Hinweis nennt bis zu zwei Tasten je Aktion („1/Z Ja“, W2), die Hilfe (`H`) beide. Nicht H J K L: dort liegen die Pfeile der Ebene 2, ein Abrutschen von der Ebenentaste darf nie „Ja“ senden |
| Schnellsuche | `/` | `-`, dazu `/` | rechter kleiner Finger, untere Reihe | `/` ist auf QWERTZ Umschalt+7 und 7 liegt auf Ebene 1; `-` liegt dort, wo US `/` liegt |
| Hilfe (Welt, Menüs) | `F1`, `H` | `H` | rechter Zeigefinger | keine F-Tasten |
| Hilfe (Dialogansicht) | `F1` | `Strg+G` | rechter Daumen + linker Zeigefinger | keine F-Tasten; `Strg+G` ist mit dem neuen Akkord frei |
| Seite zurück / weiter (Dialogansicht) | `Bild↑` / `Bild↓` | `Strg+R` / `Strg+F` | rechter Daumen + linker Zeigefinger (oben / Grundreihe) | kein Bild↑/↓ auf dieser Tastatur; kein Tastenkürzel des Textfelds |
| Option hoch / runter (Dialogansicht) | `↑` / `↓` | `↑` / `↓`, dazu `Strg+W` / `Strg+S` | rechter Daumen + linker Ring-/Mittelfinger | `↑` braucht Ebene 2 (`↓` liegt auch links außen auf Ebene 0); W/S wie beim Laufen |
| Neue Zeile (Dialogansicht) | `Umschalt+Enter` | `Umschalt+Enter`, dazu `Alt+Enter` | linker Zeigefinger (linkes Alt) + rechter Daumen | Umschalt und Enter liegen beide unter dem rechten Daumen (ein Daumen auf zwei Tasten); `Alt+Enter` verteilt es auf beide Hände; Herdr und Hyprland belegen es nicht, mit echten Tasten im Textfeld geprüft (`tests/e2e/test_k1_keys.py`) |
| unverändert gut | | `W A S D` (+ Pfeile), Umschalt, `E`/`Enter`, `T`, `G`, `N`, `R`, `X`, `M`, `F`, `O`, `P`, `K`, `C`, `Esc`; Dialog `Enter`, `Strg+T`, `Tab`; Akkorde `Strg+Leertaste`, `Strg+Q` | | eine Taste ohne Ebene oder Daumen + linke Hand. `Strg+Umschalt+W`/`X` bleiben als feste Schutzeinträge (sie ersetzen Herdrs Tab-/Pane-Schließen), drückt der Nutzer nicht |

## §2 HUD (immer sichtbar, klein)
- Oben links: Projektname, Kartenname, Uhrzeit, Wetterzeichen.
- Darunter, wenn aktiv: Filter-Marke („Filter: 2 Projekte“), Wegweiser zum gewählten Ziel (Pfeil am Bildrand
  mit Name und Entfernung in Kacheln).
- Unten links: Tastenhinweise passend zur Lage („E ansprechen“, wenn eine Figur in Reichweite ist).
- Oben rechts: Hinweise (§4). Unten rechts: Zähler „3 arbeiten · 1 wartet · 2 fertig“ über alle Projekte.
- Fehleranzeige: kleines Zeichen, wenn `world.errors` nicht leer ist; Hilfe-Panel zeigt die Liste.

## §3 Namensschild und Blasen
- Über jeder Figur, mittig, Unterkante 4 zp über dem Kopf (`head_top`). Dunkle, halb durchsichtige Platte,
  links ein 2 zp breiter Streifen in `tag_color`.
- Zeile 1: Name. Zeile 2, nur bei Figuren mit Agent: `<Aufgabe>: <Tätigkeitswort>` (zum Beispiel
  „Teichner Sortierbot: Recherche“), Aufgabe auf 28 Zeichen gekürzt. Bei `blocked`: „wartet auf dich“.
  Bei `done`: „fertig“. Bei `error`: „Fehler“. Fortschritt, falls gemeldet: dünner Balken unter Zeile 2.
- Der eigene Spieler hat kein Schild, Mitspieler haben eines mit ihrem Namen.
- Blase über dem Schild: `!` (Bestätigung, Anmeldung), `?` (Frage), `✓` (fertig, ungesehen), `×` (Fehler),
  `z` (schläft). Die Blase wippt (`.loop`), die Figur hüpft bei `needs_you` (Wrapper mit `.loop("top")`).
- Schrift (S1): Die App zeichnet Text immer mit Subpixel-Glättung, senkrechte Kanten bekommen Farbsäume. Im MVP
  wird das hingenommen; Schriftgrößen nur in ganzen Vielfachen der Entwurfsgröße der Schrift (dann sind die Säume
  am kleinsten). Pixelgenaue Schilder als gebackene Bilder (`data/clankshire/`, Name mit Inhalts-Hash) kommen später.
- Gefilterte Figuren: Deckkraft 0,35, kein Schild.
- Figuren auf anderen Karten des Projekts (Innenräume) sind hier nicht sichtbar; die Übersichtskarte zeigt sie.

## §4 Hinweise („braucht dich“, oben rechts)
- Ein Hinweis pro Agent, wird an Ort und Stelle aktualisiert. Höchstens vier sichtbar, darunter „+ n weitere“.
- Reihenfolge: Bestätigung, Frage, Anmeldung, Fehler, fertig; innerhalb nach Alter. Alle Projekte, außer der
  Filter schließt sie aus („Blockierte immer zeigen“ ist Standard).
- Inhalt: Porträt, Titel „Mira braucht dich“ (bei fertig „Mira ist fertig“, bei Fehler „Mira hat ein Problem“),
  Projekt und Aufgabe, eine Zeile Detail (aus `parsePrompt`), Tasten.
- Tasten je Art, sie gelten für den obersten Hinweis:
  | Art | Angebot |
  |---|---|
  | Bestätigung | `1/Z` Ja · `2/U` Nein · `3/I` Terminal · `G` hin |
  | Frage, Anmeldung, Fehler | `3/I` Terminal · `G` hin · `R` Weg zeigen |
  | fertig | `3/I` Terminal · `G` hin · `X` gelesen |
- Die Hinweiszeile des obersten Hinweises nennt je Aktion bis zu zwei ihrer Tasten in der Reihenfolge der Belegung
  (§1, umgestellt im Tastenmenü: die tatsächlichen Tasten), getrennt durch „/“; eine Aktion ohne Taste fehlt (W2).
- `N` wählt den nächsten Hinweis als obersten. `G` teleportiert neben die Figur (anderes Projekt: erst reisen).
  `R` setzt den Wegweiser, der Nutzer läuft selbst.
- Nach einer Antwort: „gesendet …“, der Hinweis verschwindet, sobald der Agent weiterläuft (§7 in Spec 03).
- „fertig“ verschwindet nach 20 s aus der Ansicht, bleibt aber in der Liste (`N`), bis gesehen.
- Neuer Hinweis: Ton nach Art, einmal. `notify` ist in 0.1.14 und 0.1.15 keine Systemmeldung, sondern ein App-Toast unten
  rechts; die App meldet Agenten der obersten Ebene selbst, wenn niemand hinsieht. Darum ruft die Welt `notify` nur
  bei inaktivem Fenster und nur für Agenten, die die App nicht selbst meldet (Kinder mit `parent`, Spec 03 §9).
  Erinnerungston alle 2 Minuten bei offenen Bestätigungen (abschaltbar).
- Ein Mitspieler spricht gerade mit der Figur: Zusatz „Lau ist dran“.

## §5 Dialogansicht (Ansprechen; Neufassung nach G2, Umsetzung B3)
Auslöser: `E` bei einer Figur (Nachbarkachel in Blickrichtung oder Umkreis 1,5 Kacheln). Gilt für Agenten,
Bewohner ohne Agent und die Anführerin gleich.
- **Wechsel:** Abblenden über Schwarz (wie bei Türen), dann die Dialogansicht; zurück genauso. Die Welt läuft im
  Logik-Takt weiter, der Spieler steht, die Figur dreht sich zu ihm.
- **Bild:** Hintergrund des Bereichs, in dem der Spieler steht (Zeltinneres, draußen, am Feuer …; Spec 01 §0).
  Davor groß **nur der Agent, rechts**, oben ausgerichtet (Nahansicht der Figur aus dem Theme, sonst ihr Sprite
  ganzzahlig vergrößert; Hintergrund und Nahansicht im **selben ganzzahligen Faktor**, den der Hintergrund bestimmt,
  unten abgeschnitten, Spec 01 §7, #39). Animationen der Nahansicht (`dialog.idle`, `dialog.talk`, `dialog.think`)
  aus dem Theme; ohne sie das Standbild.
- **Aufgeräumt, nach dem Mockup des Nutzers** (2026-11-11, `drafts/dialog-mockup/`): nur Hintergrund, Nahansicht und
  zwei Panels. Keine Überschrift, keine Namens-, Rollen-, Zustands- oder Aufgabenzeile, keine Tastenleiste. Beide
  Panels im Stil eines Terminal-Panels: fast schwarze, leicht deckende Fläche, Linie mit abgerundeten Ecken, **Titel
  im oberen Rahmen**, harter Pixel-Schatten, Abstand zum Rand, sanftes Schweben (höchstens 2 Gerätepixel). Farben,
  Linie, Radius, Schatten, Schweben und Schrift aus dem Theme (`ui`, Spec 01 §12).
- **Antwort-Panel** links oben, Titel = Name des Agenten: seine **ganze letzte Antwort** (Verlauf aus dem Hook,
  Spec 03 §5), Markdown als Klartext, Codeblöcke in Festbreitenschrift, **seitenweise** wie in einem Rollenspiel
  („▼ weiter“ unten rechts). Während der Agent arbeitet, zeigt es live die Tätigkeit („liest Dateien …“). Es lässt
  sich durch den **Verlauf** der laufenden Sitzung zurückblättern (frühere Eingaben und Antworten). Was ein Zustand
  sagen muss (arbeitet, wartet auf dich), sagt dieses Panel.
- **Eingabe-Panel** unten über die ganze Breite (mit Abstand zum Rand), Titel „Reply“/„Antwort“: Prompt `❯` in der
  Akzentfarbe, Textfeld mit Block-Cursor (`Enter` sendet, `Umschalt+Enter` neue Zeile, auch Umlaute), dezenter
  Hinweis „Enter senden · Strg+Q zurück“.
  Braucht der Agent eine Entscheidung (Bestätigung, Frage mit Optionen, Plan-Freigabe), stehen die Optionen in
  im Eingabe-Panel (Auswahl, dann senden). Frage-Arten, die sich nicht sicher per Taste beantworten lassen (S3), zeigen
  „Im Terminal antworten“.
- **Nach dem Senden** bleibt man in der Ansicht: Sofort spricht die Figur einen kurzen Satz aus ihren `lines.ack`
  („Alright, I'll look into that.“), zusätzlich weist die Persona den Agenten an, jede Antwort mit einem kurzen
  Bestätigungssatz zu beginnen. So weiß der Nutzer, dass er gehen kann; der Agent arbeitet weiter.
- **Bewohner ohne Agent und Anführerin:** dieselbe Ansicht; die Eingabe ist ein neuer Auftrag, die Figur bestätigt
  und geht los (Start nach Spec 03 §9).
- **Weitere Aktionen:** echtes Terminal öffnen (§6; nach dem Schließen zurück in die Dialogansicht), Unterbrechen
  (mit Rückfrage), Gelesen, Entlassen (mit Rückfrage). Ihre Tasten legt der Nutzer vor B3 fest (offen).
- **Tasten:** `Strg+Q` verlässt die Ansicht. `Esc` wirkt hier nie. `Enter` senden, `Umschalt+Enter` oder `Alt+Enter` neue Zeile,
  `Strg+R`/`Strg+F` Seite zurück/weiter, `↑`/`↓` oder `Strg+W`/`Strg+S` Optionen, `Strg+T` echtes Terminal,
  `Tab` Aktionsmenü, `Strg+G` Hilfe (K1, §1; keine F-Tasten, kein Bild↑/↓). Das Textfeld hat die Tastatur
  (Panel-`focusTarget`, Spec 02 §9/§10). Hat stattdessen die Karte die Tastatur, kommen dieselben Tasten über die
  Karte an, auch die mit Strg oder Alt (die Dialogansicht meldet sich dafür bei `input.js` an); Akkorde aus `keys.json`
  (`Strg+Q`) erreichen weder Karte noch Textfeld und kommen als Befehl.
- Text aus Antworten ist fremder Inhalt: nur anzeigen, nie als Befehl deuten.

## §6 Terminal über der Karte
Wie Spec 03 §8. Leiste oben: Porträt, Name, Aufgabe, Zustand, „2 warten“, Taste zum Schließen (der erste Akkord „Terminal
schließen“ der Belegung, Standard `Strg+Q`; im Tastenmenü umgestellt: der gespeicherte, ohne Akkord `Strg+Umschalt+W`;
wie die Hinweise der Dialogansicht, W2). Aus der
Dialogansicht geöffnet, führt das Schließen zurück in die Dialogansicht; sonst steht der Spieler, wo er war, und die
Karte hat die Tastatur. `C` öffnet auf dieselbe Art eine Shell
im Projektordner (ein Tab „Eigenes Zelt“ je Projekt, wird wiederverwendet).

## §7 Übersichtskarte (`M`)
Vollbild-Panel. Links die Minikarte der aktuellen Karte in ganzzahliger Vergrößerung mit Ortsnamen, Türen und
Markern: Spieler (Pfeil), Figuren (Punkt in `tag_color`, Rand in Zustandsfarbe, blinkend bei „braucht dich“),
Mitspieler. Figuren in Innenräumen: Marker an der Tür mit Haus-Zeichen. Aktualisierung im Logik-Takt.
Rechts die Liste aller Agenten, gruppiert nach Projekt (aktuelles zuerst), je Zeile: Zustandszeichen, Name,
Aufgabe, Tätigkeit, Ort. Auswahl mit Pfeilen hebt den Marker hervor.
`Enter` teleportieren (anderes Projekt: reisen und teleportieren) · `R` Weg zeigen · `T` Terminal ·
`F` Filter · `Esc` schließen.

## §8 Filter (`F`)
Felder: Projekte (mehrfach), Zustand (braucht mich = `blocked` oder `error`, arbeitet, fertig, frei), Tätigkeit, Figur, Text, Schalter
„Blockierte immer zeigen“ (Standard an). Wirkung: Liste der Übersichtskarte, Marker, Hinweise und Zähler zeigen
nur Treffer; in der Welt werden Nicht-Treffer abgedunkelt (§3). Drei speicherbare Vorlagen: Laden mit `1`–`3` im
Panel, zusätzlich mit den Tasten von `answer1`–`answer3` (Standard `Z`/`U`/`I`, K1: Ziffern liegen nur auf Ebene 1);
Speichern über die Zeile „Als Vorlage speichern“ (←/→ wählt den Platz, `Enter` speichert). `0` löscht den Filter,
zusätzlich die Taste von `mark_read` (Standard `X`). Aktiver Filter steht im HUD. Ton, App-Hinweis und Erinnerung
kommen nur für Hinweise, die der Filter zeigt; die Zahl „N warten“ in der Terminal-Leiste bleibt ungefiltert
(Festlegung Orchestrator, 2026-11-13: dort arbeitet man an einem Agenten, nicht in der gefilterten Welt). Die
Übersichtskarte und die Schnellsuche ordnen wie der Rundgang (wartet → fertig → folgt dir → zuletzt aktiv).
```
filter = { projects: [], states: [], activities: [], chars: [], text: "", keepBlocked: true }
```
Leere Liste = keine Einschränkung.

## §9 Schnellsuche (`/`)
Textfeld oben mittig, darunter höchstens acht Treffer über Name, Aufgabe, Projekt, Ort (unscharfe Suche, ein
vertauschtes Buchstabenpaar findet noch; der Filter gilt hier nicht). Zwei Zustände: Beim Tippen geht jeder
Buchstabe ins Feld (auch `T` und `R`); `Enter` teleportiert zum ersten Treffer, `↑`/`↓` geben die Tastatur an die
Trefferliste. In der Liste: `Enter` teleportieren · `T` Terminal · `R` Weg zeigen · `-` zurück ins Feld. `Esc`
schließt; danach hat die Karte die Tastatur.

## §10 Befehle (`O` oder über die Anführerin)
Formular: Figur (freie Bewohner des Projekts, erste Zeile „nächste freie“), Projekt (Standard: aktuelles),
Aufgabenname (kurz, fürs Schild), Aufgabe (Text), Modus (normal, Plan, Änderungen erlauben), Ordner (Standard:
Projektordner). `Enter` auf „Losschicken“ startet den Agenten (Spec 03 §9). Die Figur läuft zur Anführerin, bleibt
dort eine Sekunde und geht dann an die Arbeit. Scheitert der Start: Hinweis mit dem Fehlertext.
Zweiter Reiter „Truppe“: alle Figuren des Projekts mit Zustand; Auswahl wie in §7.
Umsetzung C1 (`ui/dispatch.js`): Zeilen Reiter · Figur · Projekt · Aufgabenname · Aufgabe · Modus · Ordner ·
„Losschicken“; `W`/`S` wählen, `A`/`D` (←/→) ändern eine Auswahl und auf der Reiterzeile den Reiter, `E`/`Enter`
schreibt eine Textzeile (Textfeld: `Enter` speichert, `Esc` bricht ab) oder schickt los, `Esc` schließt. Ein vergebener
Bewohner und die Leitung stehen nicht in der Figurenauswahl; reservierte Bewohner (Shell mit ihrem `clankshire.char`,
Spec 03 §4) stehen zuletzt, wie bei `clankshire dispatch --char next`. Der Gang zur Anführerin ist ein Zwischenziel, das die
Regie statt ihres eigenen zeigt (`world.goalOverride`, Ereignis `dispatch.via`); die Figur steht dort eine Sekunde zu ihr
gewandt (neben ihr oder auf der Kachel, die `besideTile` dafür wählt, nie auf der des Spielers). Truppe: `Enter`
hingehen (wie `G`), `T` Terminal.
**Dialogansicht, Aktionsmenü (`Tab`):** Bewohner ohne Agent „Auftrag geben“ (dieses Menü, Figur gewählt); Anführerin
„Mit der Leitung sprechen“ / „Talk to the leader“ (ihr Terminal, vorher gestartet, falls sie nicht läuft; ein zweites
Mal, solange der Start läuft, startet nichts) und „Befehle“; jede Figur „Folge mir“ /
„Nicht mehr folgen“ (PLAN §13): Die Figur geht dem Spieler nach (steht höchstens drei Kacheln entfernt, sonst geht sie
auf eine freie Kachel zwei Kacheln neben ihm), auch über Türen in die Innenräume des Projekts; ihr Agent arbeitet
weiter, Blase und Zustand bleiben. Mehrere Figuren gleichzeitig; Dump `systems.dispatch.follow`. Folgen und der Gang
zur Leitung gelten im Projekt, in dem sie begannen: ein Projektwechsel beendet beide.
Engine-Texte nennen die Leitung ohne Geschlecht („Leitung“ / „leader“); Name und Eigenart kommen aus dem Theme.

## §11 Projekte und Reisen (`P` oder Tor)
Liste aller Projekte, getrennt nach „Geteilt“ und „Lokal“ (Spec 05 §2): Name, Karte, Zähler arbeitet / wartet /
fertig. `Enter` reisen: abblenden, Karte des Projekts laden, Spieler an die letzte Position dort, sonst an den
Spawn `tor`, sonst `default`. `N` neues Projekt: Name, Ordner, Thema; legt den Space an (`space.new`) und trägt
ihn mit der Kartenvorlage des Themas in `world.json` ein. `U` Karte oder Thema des Projekts ändern.
Ein Space ohne Eintrag in `world.json` bekommt beim ersten Sehen das Standard-Thema. Die Welt zeigt immer die
Figuren des aktuellen Projekts; Hinweise und Zähler gelten für alle.
**Umsetzung C2** (`systems/projects.js`, `ui/projects.js`, `travel.js`): Das System `projects` trägt jeden Space mit
`"auto": true` ein (Name, Standard-Thema, dessen Kartenvorlage, `residents: null`). **Festgelegt (Orchestrator,
2026-11-13, statt „Standard-Thema beim ersten Sehen“ oben):** ein solcher Eintrag wählt weder Thema noch Karte (`pickTheme`, `agents`); ein Projekt ohne Einrichtung
folgt damit dem jeweils geltenden Standard-Thema (ändert sich mit `client.json theme`), statt das Standard-Thema beim
ersten Sehen festzuhalten. `residents` eines `auto`-Eintrags gelten dagegen. Erst die Wahl im Startmenü, `U` oder `N`
schreiben einen eingerichteten Eintrag (ohne `auto`); das Startmenü fragt bei `auto`-Einträgen weiter nach Thema und
Karte. Die Reise zu einem Projekt beendet ein Thema nur für den Lauf. Verschwundene Spaces bekommen `"gone": <ms>`, nach
30 Tagen fällt der Eintrag weg; kommt der Space wieder, fällt `gone` weg. Ohne jeden Space wird nichts als verschwunden
markiert. Liste, Schreiben und Platzierung teilen sich Startmenü, Panel und Reise. `N` und `U` sind die Panel-Aktionen
`project_new` und `project_change` (C4: im Tastenmenü umbelegbar, Gruppe „Projektliste“, `client.json` `keys`); sie
stoßen nur mit den Menü-Aktionen (Pfeile, Bestätigen, Zurück, Hilfe) zusammen, nie mit `N`/`U` der Welt. Auswahl,
Bestätigen, Zurück und Hilfe sind die Aktionen der Tastenbelegung und gehen vor `N`/`U`. Während einer Reise (Abblenden, schwarz) wirkt keine Taste der Welt.
Im Formular von `N` wechseln nur die Pfeiltasten die Zeile (Buchstaben gehen ins Feld). Reise: Abblenden 150 ms, Wechsel,
Aufblenden 150 ms, Ton `travel`; in der App `space.select` des Space, danach holt die Karte die Tastatur zurück.
Zum aktuellen Projekt schreibt `U` den Eintrag im schwarzen Moment einer Reise an den neuen Ort. Tor: Abbrechen der
Liste setzt den Spieler eine Kachel zurück (Blick zum Tor), wenn er im Tor steht; reist er durchs Tor, tritt er vorher
ebenso zurück (die gespeicherte Position liegt vor dem Tor). Teleport zu einer Figur in einem
anderen Projekt (`project.travel`, B4): reisen, schwarz bleiben, bis die Figuren stehen (höchstens 1,5 s), dann neben
die Figur. Die letzte Position gilt je Karte (`positions.json`, Spec 01 §6), nicht je Projekt.

## §12 Innenräume
Tür-Kachel betreten wechselt die Karte (Spec 02 §6). Im Innenraum gelten alle Tasten gleich. Hinweise und
Teleport funktionieren über Karten hinweg. Das HUD zeigt den Namen des Innenraums.

## §13 Chronik (`K`)
Reiter „Truppe“: je Figur Stufe, Balken bis zur nächsten Stufe, erledigte Runden, Arbeitszeit, Zeit, die sie
auf den Nutzer gewartet hat. Reiter „Projekte“: Summen je Projekt. Zeitraum heute / 7 Tage / gesamt.
Punkte: 10 je abgeschlossener Runde, 1 je Werkzeugwechsel (höchstens 20 je Runde), 5 je volle 10 Minuten
Arbeit. Stufe n braucht insgesamt `100 × n^1,5` Punkte (gerundet). Aufstieg: Hinweis „Mira ist jetzt Stufe 4“,
Ton, kurzer Jubel der Figur. Die Stufe steht klein neben dem Namen im Schild.

Umsetzung (E3):
- **Auswertung** `tools/clankshire stats [--range today|7d|all] [--json] [--update]` (`tools/clankshirelib/statslib.py`):
  liest `events.jsonl` im Zustandsordner (`CLANKSHIRE_STATE_DIR`, sonst `~/.local/state/clankshire`; Dev-Instanzen setzen ihn
  über `tools/dev.sh` auf `.dev/<inst>/state`) ab der gemerkten Leseposition und schreibt nur `stats.json` daneben
  (Format in der Kopfzeile von `statslib.py`: `ranges.<today|7d|all>.chars|projects`, `levels`, `names`, dazu
  Leseposition, offene Runden und Blockaden, Tagessummen der letzten 7 Tage und die Tabelle Terminal → Figur unter
  `state`/`terminals`). Zweimal Einlesen zählt nichts doppelt; ein gekürztes oder ersetztes Protokoll wird von vorn
  gelesen, gezählt werden dann nur Zeilen, die neuer als das neueste schon gesehene Ereignis sind. Kaputte Zeilen
  zählen in `bad`, eine halb geschriebene letzte Zeile wartet auf den nächsten Lauf. Eine Hook-Zeile, die in `ts`,
  Terminal, Ereignis und Werkzeug einer der letzten 64 gleicht oder in Ereignis und Werkzeug der vorigen Zeile ihres
  Terminals bei höchstens 250 ms Abstand, ist eine Kopie (Hook in zwei Einstellungsdateien, z. B. `--settings` und
  `~/.claude/settings.json`; im Live-Test so vorgefunden; jede Kopie liest ihre eigene Uhr) und zählt einmal. Zwei
  parallel benutzte Werkzeuge (Bash, Read, Bash in wenigen ms) bleiben echte Wechsel. Eine `stats.json` anderen
  Formats oder mit Werten falschen Typs wird verworfen und aus dem Protokoll neu gerechnet. Kann die Auswertung
  Protokollzeile oder `stats.json` nicht schreiben, endet sie mit Code 1. Zwei Läufe gleichzeitig sperrt ein `flock`
  auf den Ordner.
- **Regeln:** Runde und Werkzeugpunkte zählen am Tag ihres Ereignisses; Arbeitszeit von `prompt` (ohne `prompt` vom
  ersten `tool`) bis `stop`, an lokaler Mitternacht auf die Tage verteilt; ein neues `prompt` beginnt die Runde neu,
  `end` verwirft sie. Punkte eines Zeitraums = 10 × Runden + Werkzeugpunkte + 5 × volle 10 Minuten der Arbeitszeit des
  Zeitraums; die Stufe aus den Punkten von „gesamt“ (gleiche Formel wie `pure/stats.js levelFor`, an den Grenzen
  geprüft). Wartezeit: von `block` bis `unblock` desselben Terminals; jedes Hook-Ereignis des Terminals beendet eine
  Blockade ebenfalls, eine Blockade zählt höchstens 12 h, ein zweites `block` behält den ersten Beginn. 7 Tage = heute
  und die 6 Tage davor.
- **Zuordnung:** Hook-Zeilen nennen nur Terminal und Core-Sitzung (`hcs`, `HC_SESSION` gekürzt und bereinigt wie
  im Hook; die Auswertung bereinigt `HC_SESSION` genauso); die Figur steht in einer Tabelle `"<hcs>|<terminal>"` →
  `[{from, char, project}]`. Ein Ereignis zählt für die Figur, die das Terminal **zum Zeitpunkt des Ereignisses**
  hatte, auch wenn der Mod erst später läuft. Dazu übergibt der Mod bei jedem Lauf die Zuteilung seiner Agenten mit
  `since`, dem Beginn der Zuteilung (`created_ms` des Terminals, sonst der Moment, in dem die Welt den Wechsel der
  Figur sah; `--terms`, Spec 03 §4; Zusatzfiguren zählen nur für ihr Projekt); `tools/clankshire stats --update` ohne
  `--terms` fragt `hc` (nur mit gesetztem `HC_SESSION`, `since` = `created_ms`). Ein `end` schließt die Zuteilung
  ab seinem Zeitpunkt: Was danach im Terminal geschieht, geht an die nächste dafür genannte Figur. Punkte ohne
  Figur warten und gehen an die nächste genannte Figur, deren `since` nicht nach ihnen liegt (älter als 7 Tage:
  verworfen). Stufe gilt je Figur (Kennung) über alle Projekte.
- **Mod** (`systems/stats.js`): ruft die Auswertung über `exec` auf (höchstens alle 30 s, 1,5 s nach jedem
  `agent.turn`), liest das Ergebnis nur über `store.stats()` (`host/store.js`, im Mehrspieler vom Dienst) und hält
  `world.levels`. Der erste Stand einer Welt (auch nach Neustart oder Layoutwechsel) und der erste Stand einer anderen
  Quelle (Wechsel zwischen `stats.json` und Dienst beim Mitspielen, F1) werden still übernommen; ein Ergebnis ohne
  Statistik (`updated` fehlt: noch keine `stats.json`, Lesefehler, Dienst ohne Statistik) ändert die Stufen nicht.
  Ein fehlgeschlagener Lauf steht in der Chronik als eigene Zeile und als Störung `stats` (`alerts.js`), bis ein Lauf
  wieder gelingt. Aufstieg:
  Hinweis oben mittig 6 s (Ebene HUD, eigenes Band unter dem Störungsband, höchstens drei Zeilen), Ton `levelup`
  (`ctx.sfx`), 3 s Slot `cheer` an den Figuren der Figur im aktuellen Projekt (nicht beim Laufen, nicht unter einem
  Geleit). Blockaden schreibt der Mod über `tools/clankshire stats --log block|unblock` ins Protokoll; ist die Welt
  verborgen (kein Logik-Takt, Spec 02 §5), liest ein Auftrag alle 5 s die Zustände der Agenten selbst und schreibt
  die Blockaden ebenso. **Lücke:** Läuft der Mod gar nicht (klassische Ansicht, App geschlossen) oder steht das
  Startmenü offen, wird keine Blockade geschrieben; deren Wartezeit fehlt in der Chronik (Hook-Ereignisse zählen
  weiter).
- **Schild:** „Lv 4“ / „St. 4“ gedimmt neben dem Namen, ab Stufe 1, nicht für Mitspieler- und Testfiguren.
- **Chronik-Panel** (`ui/chronicle.js`): ←/→ Reiter, `E`/`Enter` Zeitraum (heute → 7 Tage → gesamt), ↑/↓ blättern,
  `Esc` oder `K` schließt; je Eintrag Name mit Stufe und Balken, darunter Punkte, Runden, Arbeit, Gewartet (Projekte:
  Anzahl Figuren); sortiert nach Punkten. Beim Öffnen läuft die Auswertung sofort.
- **Einstellung** „Stufen anzeigen“ (§14, `client.json levels`, Standard an): aus = keine Stufe im Schild und kein
  Aufstiegs-Hinweis, kein Ton, kein Jubel; die Chronik zeigt die Stufen weiter.

## §14 Einstellungen, Pause, Hilfe
- `Esc` in der Welt öffnet das Pausenmenü: Weiter · Bewegung (Art wechseln, Spec 02 §6) · Einstellungen · Hilfe ·
  Klassische Ansicht.
- Einstellungen: Spielername, eigene Figur, Vergrößerung (automatisch, 2, 3), Animationen (An, Pause wenn verborgen, Aus),
  Tag/Nacht an/aus, Wetter (echt, zufällig, aus) mit Ort, Eigenleben an/aus, Stufen anzeigen an/aus (E3, §13),
  Töne und Musik mit Lautstärke,
  Erinnerungston, Tastenbelegung, Filter-Vorlagen. Gespeichert in `client.json`, wirkt sofort.
- Hilfe: Tastenübersicht, Zeichenerklärung, Versionsangaben, Fehlerliste.
- Klassische Ansicht: wechselt auf das normale Herdr-Layout; derselbe Akkord führt zurück.
- Start: letztes Projekt, letzte Position.

## §15 Tag, Nacht, Wetter
Vier Phasen nach den Stunden des Themas mit weichem Übergang (je 30 Minuten): Morgen, Tag, Abend, Nacht.
Nacht: Nachtfassung der Karte eingeblendet, Lichtschein an Lichtquellen, Figuren leicht abgedunkelt. Wetter:
klar, Regen, Nebel, Schnee als Ebene über der Welt, im Animations-Takt (keine Dauer-Animation in voller
Bildrate). Echtes Wetter: Abfrage höchstens alle 30 Minuten bei einem freien Wetterdienst ohne Schlüssel für den
eingetragenen Ort. In Innenräumen kein Wetter.

Umsetzung E1 (`systems/daynight.js`, `systems/weather.js`, `pure/daynight.js`, `pure/weather.js`):
- **Helligkeit:** Phase und Mischwert (`phaseAt`, 0 Tag, 0,5 Morgen und Abend, 1 Nacht) im Logik-Takt. Gezeichnet
  wird in Stufen von 1/8 des Mischwerts (ein Übergang von 30 Minuten bewegt ihn um 0,5: vier Stufen, alle 7,5 Minuten
  ein neuer Wert; Abendfläche und Nacht hängen am selben gestuften Wert und wechseln im selben Takt), jede Stufe
  mit nativem Deckkraft-Übergang von 60 s: Nachtfassung der Kacheln (Deckkraft = Mischwert), eine Fläche in
  `night_tint` über der ganzen Karte (Figuren leicht dunkler, eine Fläche, nicht je Figur), die Lichtschein-Bilder
  des Builds an `lights` und an Props mit `light` (nur nachts; weiß mit weichem Rand, ohne Färbung, es gibt keine
  Mischmodi), am Abend (Phasen Abend und Nacht) eine Fläche in `dusk_tint`, am stärksten bei Mischwert 0,5. Kartenwechsel,
  Themenwechsel, der Schalter und `debug:time` springen ohne Übergang. Steht der Wert, wird nichts neu gezeichnet.
- **Innenräume** (Kennung `<karte>/<innenraum>`): eigene, konstante Helligkeit: keine Nachtfassung, keine Flächen,
  kein Lichtschein, kein Wetter.
- **Wetter-Quelle** (`client.json` `weather`, Einstellungen): `random` (Standard): gewichtete Art aus
  `weather.kinds` des Themas (klar 6, Regen 2, Nebel 1, Schnee 1,5, Schnee nur November bis März), gehalten 20 bis
  90 Minuten (fester Startwert ergibt dieselbe Folge); `real`: Open-Meteo ohne Schlüssel, der Ort aus
  `weather_place` einmal je Ort geokodiert, dann der aktuelle WMO-Wettercode (0–3 klar, 45/48 Nebel, Niesel, Regen,
  Schauer, Gewitter → Regen, Schnee und Schneeschauer → Schnee); ein Versuch höchstens alle 30 Minuten oder wenn sich
  der Ort ändert, nur im Logik-Takt über `curl` (8 s Zeitlimit), nie im Render; jeder Fehler (kein Ort, kein Netz,
  falsche Antwort) fällt still auf `random` zurück (nichts in `world.errors`); `off`: kein Wetter. Eine Art, die das
  Theme nicht hat, zeigt klar.
- **Wetter-Ebene:** das Bild der Art aus dem Theme (Spec 01 §5 `weather.layers`) über das sichtbare Rechteck
  gekachelt und auf die Karte beschnitten; Regen und Schnee wechseln ihre vier Bilder, Nebel verschiebt zwei
  Flächen in Schritten; der Schritt kommt aus der Uhr und wechselt nur im gemeinsamen Animations-Takt (Spec 02 §5).
  „Animationen aus“: die Ebene steht, die Helligkeit folgt weiter der Uhr.
- **HUD:** das Wort des gezeigten Wetters am Ende des Schilds oben links (`strings` `weather.sign`), nur wenn Wetter
  gezeigt wird (nicht klar, nicht aus, nicht im Innenraum).
- **Schalter** (Spec 04 §14, wirken sofort): Tag/Nacht aus zeichnet nichts davon; Wetter aus zeichnet keine Ebene.

## §16 Eigenleben
Nur für Figuren im Zustand `home` und für Agenten-Figuren in `rest`. Entscheidungen im Logik-Takt, gestaffelt
(je Figur höchstens alle 8 bis 20 s): am Feuer sitzen, zu einem Spazierpunkt gehen, eine andere freie Figur
besuchen (beide Slot `talk`, Blase `…`), nachts an einen `bed`-Platz gehen und schlafen, die Anführerin geht
ihre Runde. Kommt der Spieler näher als 2 Kacheln, dreht sich die Figur zu ihm. Ein Agent mit Arbeit geht immer vor.

Umsetzung E2 (`systems/life.js`, Entscheidung rein in `pure/life.js`, 2026-11-13):
- **Wahl** `nextIdle(fig, env)`: Gewichte je Tagesphase (`pure/daynight.js` `phaseAt` mit `daynight.hours` des
  Themes, selbst gelesen, unabhängig vom System `daynight`) mal einer Eigenart je Figur und Tätigkeit (0,6 bis 1,4 aus
  einem Hash). Nachts überwiegt Schlafen, am Tag schläft niemand. Dieselbe Tätigkeit wie zuletzt zählt ein Viertel,
  ein drittes Mal in Folge nie (Schlafen in der Nacht ausgenommen). Besuch nur mit einer zweiten freien, stehenden
  Figur; Runde nur für die Figur `leader` des Themes, über drei verschiedene Orte (Ortsschilder, sonst erster Platz,
  dazu `points.stroll` der Hauptkarte). Gleicher Startwert, gleiche Wahl. Die erste Entscheidung je Figur fällt
  gestaffelt in den ersten 6 s, danach nie früher als 8 s nach der letzten.
- **Ziele:** Sitzen an einem `campfire`-Platz, Schlafen an einem `bed`-Platz (Slot `sleep`, Blase `z`), jeweils mit
  der Ersatzkette von `pure/spots.js` (`campfire`, Stammplatz, `spawns.default`); Spaziergang zu einem freien Feld
  an einem Spazierpunkt der eigenen Karte (sonst der Hauptkarte); Besuch: der Gast geht neben den Gastgeber, der
  stehen bleibt, beide reden 6 bis 15 s und bleiben dann stehen; kommt der Gast nicht binnen 30 s an, endet der
  Besuch. „Zuhause“ heißt: kein eigenes Ziel, die Regie schickt die Figur an ihren Stammplatz. Belegt sind dabei
  alle Kacheln, auf denen Figuren stehen oder zu denen sie gehen, die Ziele der Regie, die Ziele der anderen Pläne,
  der Bote, der Spieler und jede Portalkachel: zwei Figuren enden nie auf derselben Kachel. Gibt die Regie ein Ziel
  währenddessen einer anderen Figur, wird sofort neu gewählt.
- **Vorrang:** Arbeit (Agent nicht mehr `idle`), Dialogansicht, Geleit und „Folge mir“ (C1) beenden das Eigenleben
  der Figur sofort und geben ihren Platz frei, ein Besuch endet dann für beide. In der Dialogansicht bleibt eine
  freie Figur stehen, wo sie ist, und schaut zum Spieler, bis die Ansicht schließt. Eingehängt über `world.goalOverride` (C1): das System legt sich
  um den vorhandenen Einhängepunkt, das Geleit wird zuerst gefragt; `systems/agents.js` bleibt unverändert.
- **Jubel:** Wird ein Agent fertig (`agent.status` nach `done`), zeigen alle stehenden freien Figuren derselben Karte
  in höchstens 8 Kacheln Abstand 2 s den Slot `cheer`, höchstens einmal je 30 s.
- **Schalter** „Eigenleben“ (§14, `client.json` `life`, Standard an): aus = alle Pläne, Wartezeiten am Tor und Jubel
  enden, alle gehen an ihren Stammplatz.
- **Willkommen am Tor** (PLAN §13): War das Fenster mindestens 10 min inaktiv (`window().active`), warten die in der
  Zeit fertig gewordenen, noch ungesehenen Agenten-Figuren des aktuellen Projekts am Tor (Portal `gate` der
  Hauptkarte, sonst Spawn `tor`), oben steht 15 s lang eine Begrüßung mit ihrer Zahl. Ansprechen (E oder
  Dialogansicht) beendet das Warten; die Figur geht zum Feuer (ihr Ruheplatz, als nächste Entscheidung Sitzen).
- **Bote von Herdr** (PLAN §13): Liegt ein heruntergeladenes Update bereit (`updates().app.ready`, alle 15 s gelesen)
  und ist diese Version nicht weggeklickt (`client.json` `news_seen`), kommt die Figur des Theme-Slots `messenger`
  (Spec 01 §5; Name aus den Texten: „Builder of Herdr“ / „Erbauer von Herdr“, keine echte Person) vom Tor ans Feuer.
  E auf ihr öffnet das Panel „Neues von Herdr“ (`ui/news.js`): Überschriften der Versionshinweise dieser Version,
  „Neustart ins Update“ mit Rückfrage (Nein vorgewählt; erst Ja ruft `run("app.update")`) und „Später“ (Version in
  `news_seen`, der Bote geht zurück zum Tor und verschwindet). Der Bote hängt nicht am Schalter Eigenleben.

## §17 Töne und Musik
Ton-Schlüssel des Themas: `notify.permission`, `notify.question`, `notify.done`, `notify.error`, `ui.open`,
`ui.close`, `ui.move`, `ui.confirm`, `ui.deny`, `door`, `travel`, `levelup`, `dispatch`, `step` (Standard aus).
Töne unter 2 s, als MP3 mono 44,1 kHz (ab 15 s bricht die App einen Ton ab und startet ihn neu; S2). Musik:
Wiedergabeliste des Themas für Tag und Nacht in eigenem Prozess (Verfahren `plan/facts/S2.md`), endet beim
Schließen des Mods, beim Wechsel in die klassische Ansicht und beim Hot-Reload (PID-Datei), pausiert bei offenem
Terminal (einstellbar). Schalter und Lautstärke getrennt für Töne und Musik. Die App-Einstellung „Töne aus“ gilt
auch hier: `playSound` prüft sie nicht selbst, also vor jedem Aufruf `settings().sounds.enabled` lesen.

Umsetzung E4 (`host/audio.js`, `systems/audio.js`, `tools/clankshirelib/mksfx.py`, 2026-11-13):
- **Töne des Themas:** `lager` hat alle 14 Schlüssel als selbst erzeugte Platzhalter (`mksfx.py`: Rechteck-,
  Dreieck- und Rauschtöne mit Hüllkurve, nur Standardbibliothek; WAV-Stufe byte-gleich, MP3 mono 44,1 kHz über
  `mpv … --oac=libmp3lame`, je unter 1,5 s); `buero` erbt sie. Musiklisten bleiben leer (`music/LIESMICH.md`).
- **Wer welchen Ton auslöst:** `ctx.sfx(key)` führt über `world.sfx` ins System `audio`. Hinweise
  (`systems/notices.js`: `notify.*` nach Art, Erinnerung `notify.permission`), `travel.js` (`travel`), E3
  (`levelup`) rufen es selbst; das System hört auf `ui.open` → `ui.open`, `ui.close` → `ui.close`, `player.map`
  außerhalb einer Reise → `door`, `dispatch.via` mit `phase: "start"` (Losschicken, C1) → `dispatch`,
  `player.moved` (gehen, kein Versetzen) → `step`, einen neuen fehlgeschlagenen Eintrag in `world.actions.log` →
  `ui.deny`. Tasten in einem offenen Panel (`main.js` umhüllt `engine.key`): eine benutzte Bewegungstaste →
  `ui.move`, Interagieren/Enter → `ui.confirm`; nichts, solange ein Textfeld des Panels die Tasten hat, und nichts,
  wenn die Taste ein Panel öffnet oder schließt.
- **Wiedergabe:** `playSound` bei Lautstärke 100 % (und immer unter `HERDR_APP_NO_SOUND`, dann stumm); darunter
  `paplay --volume=<0…65536>` über `exec` (`playSound` kennt keine Lautstärke; S2 Nr. 15: es spielt selbst über
  `paplay`), bei Fehler doch `playSound`. Nichts spielt bei App-Schalter aus (`settings().sounds.enabled === false`),
  eigenem Schalter aus (`client.json` `sounds_on`), Lautstärke 0 (`sounds_volume`, Standard 80), `step` ohne
  `sound_steps: true` (Standard aus). Begrenzung: derselbe Schlüssel höchstens alle 150 ms, höchstens vier Töne
  gleichzeitig (ein Ton zählt 1,5 s, ein `paplay` bis zu seinem Ende). Nie im Render.
- **Musik:** Liste `music.night` in der Phase Nacht, sonst `music.day` (Phase aus `time.phase`, die erste aus
  `phaseAt`); Lautstärke von `mpv` = `music_volume` (Standard 60) × `music.volume` des Themas. Ein `mpv` mit
  `--loop-playlist=inf` unter der Wächter-Shell aus `plan/facts/S2.md` (unter `HERDR_APP_NO_SOUND` mit
  `--ao=null`), Steuerkanal `<appHome>/data/clankshire/music.sock`, Wächter-PID in `<appHome>/data/clankshire/music.pid`.
  Beim Start der Welt und vor jedem Musikstart wird ein Wächter aus dieser Datei beendet, aber nur, wenn seine
  Kommandozeile den eigenen Socket-Pfad enthält (Hot-Reload, Absturz). Eine neue Liste während der Wiedergabe
  (Phasenwechsel, Themenwechsel) blendet in zwei Stufen über: halbe Lautstärke, nach 0,7 s die neue Liste auf halber
  Lautstärke, nach weiteren 0,7 s voll. Pause, solange ein Terminal über der Karte offen ist (`client.json`
  `music_terminal_pause`, Standard an, Einstellungen „Musik pausiert bei Terminal“). Stopp bei Musik aus, leerer
  Liste, `close()` des Mods (Layoutwechsel, Fenster zu) und beim Wechsel in die klassische Ansicht.
- **Einstellungen** (Abschnitt Ton): Töne, Lautstärke Töne, Musik, Lautstärke Musik, Erinnerungston, Musik pausiert
  bei Terminal, Schrittgeräusche; der Hinweis „kommt später“ ist weg.

## §18 Texte
Alle sichtbaren Wörter stehen in `strings/en.js` und `strings/de.js` mit genau denselben Schlüsseln (I1):
verschachtelte Tabellen; Texte mit Werten sind Funktionen (`needs: (name) => \`${name} needs you\``) oder Texte mit
`{name}`, die `fmt()` aus `strings.js` füllt. Die Oberfläche holt jeden Text beim Zeichnen (kein Festhalten im
Zustand), damit ein Sprachwechsel sofort wirkt. Sprache in `client.json lang`, Standard Englisch. Tätigkeitswörter und Ortsnamen kommen aus Thema und Karte.
