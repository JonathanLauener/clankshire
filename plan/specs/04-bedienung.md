# Spec 04: Bedienung und Oberfläche

Maße in Zeichenpixeln (zp) oder Kacheln (32 zp). Alle Texte stehen in `strings.de.js`. Farben und Schrift kommen
aus dem Thema. Jedes Panel zeigt unten seine Tasten als Hinweiszeile.

## §1 Tasten (Standard, in den Einstellungen umstellbar)
| Aktion | Taste | Gilt |
|---|---|---|
| Laufen | `W A S D` oder Pfeile | Welt |
| Rennen | Umschalt halten | Welt |
| Ansprechen, Tür, Schild, Tor | `E` oder `Enter` | Welt |
| Terminal der nächsten Figur direkt | `T` | Welt, Dialog, Listen |
| Zum dringendsten Hinweis teleportieren | `G` | Welt |
| Hinweis beantworten | `1`, `2`, `3` | Welt, wenn ein Hinweis Antworten anbietet |
| Hinweise durchgehen | `N` | Welt |
| Übersichtskarte | `M` | Welt |
| Filter | `F` | Welt, Übersichtskarte |
| Schnellsuche | `/` | Welt |
| Befehle (Agent losschicken) | `O` | Welt |
| Projekte | `P` | Welt |
| Chronik (Stufen, Statistik) | `K` | Welt |
| Eigenes Terminal (Shell im Projektordner) | `C` | Welt |
| Hilfe | `F1` oder `H` | überall |
| Zurück, schließen, Pausenmenü | `Esc` | überall |
| Auswahl | Pfeile oder `W S`, `Enter` | Panels |
| Terminal schließen | `Strg+Umschalt+W` oder `Strg+Umschalt+X` | Welt, Terminal |
| Klassische Ansicht ↔ Welt | `Strg+Umschalt+G` | überall |
| Notfall: Tastatur auf die Karte | `Strg+Umschalt+Leertaste` | Welt, Terminal |
Akkorde laut Spec 03 §11. `Tab` hat keine Aktion: Es ist auf `castle.tab` gebunden, nur damit es der Karte nicht
die Tastatur nimmt (Spec 02 §10). Einzelne Buchstaben wirken nur, wenn die Karte den Fokus hat, nie in Terminals
oder Textfeldern.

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
  am kleinsten). Pixelgenaue Schilder als gebackene Bilder (`data/castle/`, Name mit Inhalts-Hash) kommen später.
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
  | Bestätigung | `1` Ja · `2` Nein · `3` Terminal · `G` hin |
  | Frage, Anmeldung, Fehler | `3` Terminal · `G` hin · `R` Weg zeigen |
  | fertig | `3` Terminal · `G` hin · `X` gelesen |
- `N` wählt den nächsten Hinweis als obersten. `G` teleportiert neben die Figur (anderes Projekt: erst reisen).
  `R` setzt den Wegweiser, der Nutzer läuft selbst.
- Nach einer Antwort: „gesendet …“, der Hinweis verschwindet, sobald der Agent weiterläuft (§7 in Spec 03).
- „fertig“ verschwindet nach 20 s aus der Ansicht, bleibt aber in der Liste (`N`), bis gesehen.
- Neuer Hinweis: Ton nach Art, einmal. `notify` ist in 0.1.14 keine Systemmeldung, sondern ein App-Toast unten
  rechts; die App meldet Agenten der obersten Ebene selbst, wenn niemand hinsieht. Darum ruft die Welt `notify` nur
  bei inaktivem Fenster und nur für Agenten, die die App nicht selbst meldet (Kinder mit `parent`, Spec 03 §9).
  Erinnerungston alle 2 Minuten bei offenen Bestätigungen (abschaltbar).
- Ein Mitspieler spricht gerade mit der Figur: Zusatz „Lau ist dran“.

## §5 Dialogbox (Ansprechen)
Auslöser: `E` bei einer Figur auf der Nachbarkachel in Blickrichtung oder im Umkreis von 1,5 Kacheln. Die Figur
dreht sich zum Spieler (Slot `talk`). Box unten mittig, Breite höchstens 20 Kacheln, Höhe 5 Kacheln: links
Porträt und Name mit Rolle, rechts Text, darunter Auswahl.
| Lage | Text | Auswahl |
|---|---|---|
| Bestätigung | Titel und Detail der Rückfrage | Ja · Nein · Terminal öffnen |
| Frage | Frage und Optionen zum Lesen | Terminal öffnen |
| arbeitet | „Ich bin an: <Aufgabe>.“, Tätigkeit, Fortschritt | Terminal öffnen · Nachricht schicken · Unterbrechen |
| fertig | Anfang der letzten Antwort (`last`), sonst `msg` | Terminal öffnen · Neue Aufgabe · Gelesen · Entlassen |
| Fehler | `msg` | Terminal öffnen · Entlassen |
| frei (Agent wartet) | Begrüßung der Figur | Neue Aufgabe · Terminal öffnen · Entlassen |
| Bewohner ohne Agent | Begrüßung der Figur | Auftrag geben (öffnet §10 mit dieser Figur) |
| Anführerin | Begrüßung | Befehle · Mit ihr sprechen (ihr Terminal; läuft sie nicht: starten) |
- „Nachricht schicken“ und „Neue Aufgabe“ öffnen ein Textfeld in der Box; `Enter` sendet, `Esc` bricht ab.
- „Entlassen“ und „Unterbrechen“ fragen nach („Wirklich?“ Ja · Nein).
- `T` öffnet aus jeder Lage sofort das Terminal. Langer Text blättert mit `Enter`.

## §6 Terminal über der Karte
Wie Spec 03 §8. Leiste oben: Porträt, Name, Aufgabe, Zustand, „2 warten“, Taste zum Schließen. Nach dem
Schließen steht der Spieler, wo er war, und die Karte hat die Tastatur. `C` öffnet auf dieselbe Art eine Shell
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
nur Treffer; in der Welt werden Nicht-Treffer abgedunkelt (§3). Drei speicherbare Vorlagen (`1`–`3` im Panel),
`0` löscht den Filter. Aktiver Filter steht im HUD.
```
filter = { projects: [], states: [], activities: [], chars: [], text: "", keepBlocked: true }
```
Leere Liste = keine Einschränkung.

## §9 Schnellsuche (`/`)
Textfeld oben mittig, darunter höchstens acht Treffer über Name, Aufgabe, Projekt, Ort (unscharfe Suche).
`Enter` teleportieren · `T` Terminal · `R` Weg zeigen · `Esc` schließen.

## §10 Befehle (`O` oder über die Anführerin)
Formular: Figur (freie Bewohner des Projekts, erste Zeile „nächste freie“), Projekt (Standard: aktuelles),
Aufgabenname (kurz, fürs Schild), Aufgabe (Text), Modus (normal, Plan, Änderungen erlauben), Ordner (Standard:
Projektordner). `Enter` auf „Losschicken“ startet den Agenten (Spec 03 §9). Die Figur läuft zur Anführerin, bleibt
dort eine Sekunde und geht dann an die Arbeit. Scheitert der Start: Hinweis mit dem Fehlertext.
Zweiter Reiter „Truppe“: alle Figuren des Projekts mit Zustand; Auswahl wie in §7.

## §11 Projekte und Reisen (`P` oder Tor)
Liste aller Projekte, getrennt nach „Geteilt“ und „Lokal“ (Spec 05 §2): Name, Karte, Zähler arbeitet / wartet /
fertig. `Enter` reisen: abblenden, Karte des Projekts laden, Spieler an die letzte Position dort, sonst an den
Spawn `tor`, sonst `default`. `N` neues Projekt: Name, Ordner, Thema; legt den Space an (`space.new`) und trägt
ihn mit der Kartenvorlage des Themas in `world.json` ein. `U` Karte oder Thema des Projekts ändern.
Ein Space ohne Eintrag in `world.json` bekommt beim ersten Sehen das Standard-Thema. Die Welt zeigt immer die
Figuren des aktuellen Projekts; Hinweise und Zähler gelten für alle.

## §12 Innenräume
Tür-Kachel betreten wechselt die Karte (Spec 02 §6). Im Innenraum gelten alle Tasten gleich. Hinweise und
Teleport funktionieren über Karten hinweg. Das HUD zeigt den Namen des Innenraums.

## §13 Chronik (`K`)
Reiter „Truppe“: je Figur Stufe, Balken bis zur nächsten Stufe, erledigte Runden, Arbeitszeit, Zeit, die sie
auf den Nutzer gewartet hat. Reiter „Projekte“: Summen je Projekt. Zeitraum heute / 7 Tage / gesamt.
Punkte: 10 je abgeschlossener Runde, 1 je Werkzeugwechsel (höchstens 20 je Runde), 5 je volle 10 Minuten
Arbeit. Stufe n braucht insgesamt `100 × n^1,5` Punkte (gerundet). Aufstieg: Hinweis „Mira ist jetzt Stufe 4“,
Ton, kurzer Jubel der Figur. Die Stufe steht klein neben dem Namen im Schild.

## §14 Einstellungen, Pause, Hilfe
- `Esc` in der Welt öffnet das Pausenmenü: Weiter · Einstellungen · Hilfe · Klassische Ansicht.
- Einstellungen: Spielername, eigene Figur, Vergrößerung (automatisch, 2, 3), Animationen an/aus,
  Tag/Nacht an/aus, Wetter (echt, zufällig, aus) mit Ort, Eigenleben an/aus, Töne und Musik mit Lautstärke,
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

## §16 Eigenleben
Nur für Figuren im Zustand `home` und für Agenten-Figuren in `rest`. Entscheidungen im Logik-Takt, gestaffelt
(je Figur höchstens alle 8 bis 20 s): am Feuer sitzen, zu einem Spazierpunkt gehen, eine andere freie Figur
besuchen (beide Slot `talk`, Blase `…`), nachts an einen `bed`-Platz gehen und schlafen, die Anführerin geht
ihre Runde. Kommt der Spieler näher als 2 Kacheln, dreht sich die Figur zu ihm. Ein Agent mit Arbeit geht immer vor.

## §17 Töne und Musik
Ton-Schlüssel des Themas: `notify.permission`, `notify.question`, `notify.done`, `notify.error`, `ui.open`,
`ui.close`, `ui.move`, `ui.confirm`, `ui.deny`, `door`, `travel`, `levelup`, `dispatch`, `step` (Standard aus).
Töne unter 2 s, als MP3 mono 44,1 kHz (ab 15 s bricht die App einen Ton ab und startet ihn neu; S2). Musik:
Wiedergabeliste des Themas für Tag und Nacht in eigenem Prozess (Verfahren `plan/facts/S2.md`), endet beim
Schließen des Mods, beim Wechsel in die klassische Ansicht und beim Hot-Reload (PID-Datei), pausiert bei offenem
Terminal (einstellbar). Schalter und Lautstärke getrennt für Töne und Musik. Die App-Einstellung „Töne aus“ gilt
auch hier: `playSound` prüft sie nicht selbst, also vor jedem Aufruf `settings().sounds.enabled` lesen.

## §18 Texte
Alle sichtbaren Wörter stehen in `strings.de.js` als flache Tabelle mit Platzhaltern (`"notice.needs": "{name}
braucht dich"`). Tätigkeitswörter und Ortsnamen kommen aus Thema und Karte.
