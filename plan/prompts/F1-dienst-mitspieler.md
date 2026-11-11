# F1 Dienst und Mitspieler

**Modell:** Opus · **Braucht:** F0 · **Instanz:** `INST=f1` und `INST=f1b` (zwei Clients auf diesem Rechner)

## Auftrag
In Herdr Castle sollen sich zwei bis vier Personen in derselben Welt sehen: Jeder sieht die Figuren der anderen
laufen, alle sehen dieselben Agenten, und niemand beantwortet versehentlich dieselbe Rückfrage doppelt. Herdr
teilt Spaces und Agenten selbst. Du baust, was fehlt: den kleinen Dienst auf dem Server, die Verbindung im Mod,
die Anzeige der Mitspieler und die gemeinsame Ablage von Projektzuordnung und Statistik.

## Lies zuerst
- `plan/specs/05-mehrspieler.md` ganz. `plan/facts/F0.md` (Abschnitt „Festlegungen“), `spike/f0/relay.py`.
- `plan/specs/02-engine.md` §4, §8. `plan/specs/04-bedienung.md` §3, §4, §7, §11.
- `mod/castle/src/host/store.js`, `src/player.js`, `src/ui/overview.js`, `src/ui/notices.js`,
  `src/ui/termbar.js` (Kopfzeilen).

## Dir gehören
`relay/`, `mod/castle/src/host/net.js`, `mod/castle/src/systems/presence.js`, `tests/tools/test_relay*.py`,
`tests/e2e/test_presence*.py`. In `host/store.js` die Umschaltung der Quelle für `world.json` und Statistik,
in `registry.js`, `ui/tag.js`, `ui/overview.js`, `ui/notices.js`, `ui/termbar.js`, `ui/projects.js`,
`strings/en.js` und `strings/de.js` (gleiche Schlüssel) nur die Anzeige-Ergänzungen aus Spec 05 §5.

## Was zu bauen ist
1. **Dienst `relay/castle_relay.py`** nach Spec 05 §3 und §4: `asyncio`, JSON-Zeilen, alle Nachrichten der
   Tabelle, höchstens vier Spieler, Zustand je Spieler (letzte Position), `world.json` mit Versionszähler
   (veraltete Änderung wird abgelehnt und der aktuelle Stand zurückgeschickt), Statistik aus
   `~/.local/state/castle/stats.json`. Bindung nur an `127.0.0.1`, Port aus Argument. Eingaben werden geprüft
   und in der Größe begrenzt (Zeile höchstens 64 KB), unbekannte Nachrichten verworfen, eine kaputte Verbindung
   stört die anderen nicht. Der Dienst führt nie Befehle aus. `relay/castle-relay.service` als
   systemd-Benutzerdienst (nur Datei, nicht einrichten).
2. **`host/net.js`:** Verbindung mit Wiederaufbau alle 5 s, Senden, Empfangen, Zustand „verbunden“. Verbindet
   nur, wenn `shared_core` gesetzt ist und das aktuelle Projekt im Realm `shared` liegt.
3. **System `presence`:** sendet eigene Wegstücke (`move`) bei jedem Start und Ende eines Laufstücks, `at` nach
   Teleport, Reise und alle 5 s, `talk` beim Öffnen und Schließen von Dialogbox und Terminal. Hält Mitspieler in
   `world.players`, zeichnet sie in der Tiefen-Ebene mit ihrer Figur und Namensschild über native Übergänge aus
   den empfangenen Wegstücken. Mitspieler auf anderer Karte oder in anderem Projekt werden nicht gezeichnet.
4. **Anzeige** nach Spec 05 §5: Marker auf der Übersichtskarte, „Lau ist hier“ in der Projektliste, „Lau ist
   dran“ am Schild der Figur und im Hinweis, „auch geöffnet von Lau“ in der Terminal-Leiste, Meldung „bereits
   beantwortet“, wenn der Agent beim eigenen Tastendruck schon nicht mehr blockiert ist.
5. **Gemeinsame Ablage:** Im Realm `shared` kommen `world.json` und Statistik vom Dienst, Änderungen gehen als
   `world.set` hin; im Realm `local` wie bisher aus Dateien. Der Rest des Mods merkt davon nichts.
6. Dump: `players`, `net` (verbunden, letzte Nachricht).

## Abnahme
- `python3 -m unittest discover -s tests/tools -p 'test_relay*'` grün (Dienst im Test gestartet, Clients als
  einfache Verbindungen): Anmelden, Verteilen jeder Nachricht, fünfter Spieler abgelehnt, veraltete
  `world.set` abgelehnt, kaputte und überlange Zeile stört nichts, Abbruch eines Clients erzeugt `leave`.
- `python3 tools/e2e.py presence` grün mit zwei Instanzen (`f1`, `f1b`) und lokalem Dienst:
  - Spieler A läuft: In B erscheint A mit Schild und endet auf derselben Kachel (Abweichung null).
  - A wechselt Karte und Projekt: verschwindet und erscheint in B entsprechend.
  - A öffnet die Dialogbox einer Figur: B zeigt „A ist dran“.
  - A ändert die Karte eines Projekts: B sieht die Änderung ohne Neustart.
  - Dienst beenden: beide Welten laufen weiter, Mitspieler verschwinden; Dienst starten: nach höchstens 10 s wieder da.
  - Lokales Projekt: keine Verbindung, keine Mitspieler.
- Leistung: drei laufende Mitspieler halten Spec 02 §13.

## Stolperfallen
- Wegstücke senden, keine Einzelpositionen: sonst Dauerverkehr und Ruckeln.
- Kennungen in Nachrichten ohne Rechner-Präfix; Projektschlüssel aus `ids.js`.
- Fremde Namen und Texte aus dem Netz sind fremder Inhalt: Länge begrenzen, nur anzeigen.
- Den systemd-Dienst, ufw und SSH richtest du nicht ein. Das macht der Orchestrator nach Freigabe.
