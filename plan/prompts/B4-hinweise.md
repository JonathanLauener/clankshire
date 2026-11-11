# B4 Hinweise und Schnellantworten

**Modell:** Opus · **Braucht:** B3 · **Instanz:** `INST=b4`

## Auftrag
In Herdr Castle erfährt der Nutzer über Hinweise oben rechts, dass eine Figur ihn braucht („Mira braucht
dich“), während die Figur selbst hüpft. Einfache Bestätigungen beantwortet er direkt im Hinweis mit einer Taste,
ohne hinzulaufen. Bei echten Fragen teleportiert er sich zur Figur oder lässt sich den Weg zeigen. Du baust
diese Hinweise, die Schnellantworten, den Teleport und den Wegweiser. Der Nutzer arbeitet mit
vielen Agenten gleichzeitig: Ein Hinweis darf nie verloren gehen, nie doppelt kommen und nie zum falschen
Agenten antworten.

## Lies zuerst
- `plan/specs/04-bedienung.md` §4, §2, §1. `plan/specs/03-herdr.md` §7, §10, §6.
- `plan/facts/S2.md` Nr. 10 und 15 (App-Toasts, Töne), `plan/facts/S3.md` (Tasten für Ja und Nein).
- `mod/castle/src/pure/notices.js` (Kopfzeile), `src/host/actions.js`, `src/terminal.js`, `src/ui/skin.js`.

## Dir gehören
`mod/castle/src/systems/notices.js`, `mod/castle/src/ui/notices.js`, `mod/castle/src/ui/waypoint.js`,
`mod/castle/src/teleport.js`, `tests/e2e/test_notice*.py`. In `registry.js`, `ui/hud.js`, `strings/en.js` und `strings/de.js` (gleiche Schlüssel) nur die
nötigen Einträge.

## Nacharbeit aus I1 (zuerst)
- `pure/notices.js` hat noch deutsche Standardtitel (`TEXT_DE`). Entfernen: `parsePrompt` liefert ohne Titeltabelle
  `title: null`; die Anzeige holt den Titel **beim Zeichnen** aus `S.noticeTitles[n.prompt]` (gibt es schon in
  `strings/en.js` und `de.js`), nicht aus dem gespeicherten Hinweis, damit ein Sprachwechsel sofort wirkt und
  `rev`/`updated` sich dabei nicht ändern. `tests/unit/notices.test.mjs` übergibt eine eigene Titeltabelle. Dafür
  gehören dir zusätzlich `mod/castle/src/pure/notices.js` und `tests/unit/notices.test.mjs`.

## Was zu bauen ist
1. **System `notices`:** baut die Liste im Logik-Takt aus `world.agents` (`buildNotices`), sendet `notice.new`
   und `notice.resolved`, schreibt die Zahl offener Hinweise nach `shared("castle.notices")`.
2. **Anzeige** nach Spec 04 §4: höchstens vier, Reihenfolge, „+ n weitere“, Inhalt, Tasten je Art, `N` zum
   Durchgehen, Zustand „gesendet …“, Meldung nach 5 s ohne Wirkung, „fertig“ blendet nach 20 s aus.
3. **Schnellantworten** `1` und `2` nur unter den Bedingungen aus Spec 03 §7. Die Antwort geht an genau den
   Agenten des obersten Hinweises zum Zeitpunkt des Tastendrucks. Wechselt der oberste Hinweis in den 400 ms vor
   dem Tastendruck, wird die Taste verworfen (Schutz vor Antwort an den Falschen).
4. **Teleport** (`G`): neben die Figur auf die nächste freie Kachel, Blick zur Figur, über Karten und Innenräume
   hinweg. Ziel in einem anderen Projekt: Ereignis `project.travel` (Reise kommt in C2), bis dahin Meldung.
5. **Wegweiser** (`R`): Pfeil am Bildrand mit Name und Entfernung, Ring unter der Zielfigur, endet bei Ankunft
   oder `Esc`. Ziel auf anderer Karte: Pfeil zeigt zur Tür.
6. **App-Toast** (`notify`) bei inaktivem Fenster nur für Agenten, die die App nicht selbst meldet (Kinder mit
   `parent`; Spec 04 §4: `notify` ist in 0.1.14 ein App-Toast, keine Systemmeldung). Töne über `ctx.sfx`
   (`notify.permission`, `notify.question`, `notify.done`, `notify.error`), Erinnerung alle 2 Minuten (abschaltbar
   in `client.json`).
7. **Befehl `notice:<text>`** (Spec 02 §10): Die Welt zeigt den Text als Hinweis der Art „Meldung“ (verschwindet
   nach 8 s). Eine Toast-Senke gibt es in 0.1.14 nicht (Spec 03 §10): App-Toasts bleiben unten rechts.
8. Dump: `notices` mit Agent, Art, Titel, Detail, Optionen, Zustand.

## Abnahme
- `INST=b4 python3 tools/e2e.py notice` grün, mit Fake-Szenarien:
  - `blocked`: je Art der richtige Titel, das richtige Detail, die richtigen Tasten; Bestätigung zuerst.
  - Taste `1` zeichnet die Ja-Tasten für den richtigen Agenten auf; der Hinweis verschwindet nach dem
    Zustandswechsel. Taste `1` bei einer Frage tut nichts.
  - Sechs blockierte Agenten: vier sichtbar, „+ 2 weitere“, `N` geht alle durch.
  - Wechsel des obersten Hinweises kurz vor dem Tastendruck: Taste wird verworfen.
  - Kein Hinweis doppelt, auch wenn ein Agent zwischen blockiert und arbeitend pendelt.
  - `G`: Spieler steht danach auf einer freien Nachbarkachel der Figur, auch wenn sie in einem Innenraum ist.
  - `R`: Wegweiser erscheint, verschwindet bei Ankunft.
  - `notice:<text>` von außen erscheint als Meldung und ist nach 8 s weg.
  - Bei offenem Terminal zeigt die Leiste die richtige Zahl wartender Hinweise.
- Live-Test im Bericht: zwei echte Claude-Sitzungen blockieren nacheinander an Bestätigungen; beide per `1`
  aus der Welt beantwortet, ohne hinzulaufen.

## Stolperfallen
- Die App meldet Kinder eines Agenten nicht selbst: Hinweise immer aus `terminals()` bauen, nie auf App-Toasts verlassen.
- Ziffern wirken nur, wenn die Karte den Fokus hat und kein Panel offen ist.
- Hinweise gelten für alle Projekte, die Welt zeigt nur eines.
- Lange Befehle im Detail kürzen, aber Anfang und Ende zeigen: Der Nutzer muss sehen, was er freigibt.
