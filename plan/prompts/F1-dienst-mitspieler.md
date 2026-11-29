# F1 Dienst und Mitspieler

**Modell:** Opus · **Braucht:** F0 (Teil lokal, F0L #67) · **Instanzen:** `INST=f1` und `INST=f1b` mit `CORE=f1` (zwei Clients an einem Core) · **Issue:** #73

## Auftrag
In Clankshire sollen sich zwei bis vier Personen in derselben Welt sehen: Jeder sieht die Figuren der anderen
laufen, alle sehen dieselben Agenten, und niemand beantwortet versehentlich dieselbe Rückfrage doppelt. Herdr
teilt Spaces und Agenten selbst. Du baust, was fehlt: den kleinen Dienst auf dem Server, die Verbindung im Mod,
die Anzeige der Mitspieler und die gemeinsame Ablage von Projektzuordnung und Statistik.

## Stand 2026-11-13 (geht dem Rest dieses Auftrags vor)
- **Grundlage ist F0L:** `plan/facts/F0.md` (ganz), Spec 05 (seit #72 mit den Entscheidungen des Nutzers), Versuchs-
  Dienst und -Mod in `spike/f0l/` (`relay.py`, `test_relay.py`, `mods/f0lnet/main.js`). `spike/f0/` gibt es nicht.
- **Netz im Mod:** `import { connect } from "net"` (TCP, JSON-Zeilen; Zeilen erst nach dem Trennen dekodieren;
  `read()` wirft nach 30 s ohne Daten `os error 11`, darum `ka` alle 15 s; kein `setTimeout`, Zeitgeber über
  `cx.timer`). Kein WebSocket.
- **Anmeldung:** `challenge` + `hello` mit `auth` = HMAC-SHA256(secret, nonce) und `cid` (Spec 05 §4). Ob der
  Mod `createHmac` aus `"crypto"` hat, ist **nicht geprüft**: zuerst prüfen; fehlt es, HMAC-SHA256 rein in JS
  (`pure/hmac.js`, Testvektoren aus RFC 4231 als Unit-Test). Geheimnis zufällig (Spec 05 §3); in Tests ein festes.
- **Bindung:** In F1 nur `127.0.0.1` (die LAN-Adresse über `relay.json` `lan` ist im Code vorgesehen und
  getestet, aber nicht eingerichtet). Kein ufw, kein systemd, kein SSH (nur die Dienstdatei schreiben).
- **Abwesend** (Nutzer): Verbindung weg → `away`, Figur bleibt 30 min ausgegraut mit „away“/„abwesend“ am Schild
  stehen, dann `leave`; gleiche `cid` → zurück mit derselben `id`.
- **Doppelantwort:** Dialog-Hash + frisches `hc get`/`hc read` vor jeder Schnellantwort, mit Dienst vorher
  `answer` → `answer.ok`/`answer.taken` (Spec 05 §5); diese Entscheidung im Dienst ist neu und gehört zur Abnahme.
- **Zwei Fenster, ein Core:** `CORE=f1 tools/dev.sh start` (seit F0L) für `f1` und `f1b`; beide mit
  `"shared_core": "self"` (alle Spaces dieses Cores sind `shared`). Der e2e-Rahmen braucht dafür eine zweite
  Instanz mit gleichem `CORE` (in `tools/e2e.py` ergänzen, ohne bestehende Tests zu ändern).
- **Nicht da / parallel:** `ui/overview.js` gibt es noch nicht (C3): Marker auf der Übersichtskarte entfallen
  vorerst. `ui/projects.js` (Projektliste) baut C2 gerade (Branch `pkg/c2-projekte`, noch nicht in main):
  „Lau ist hier“ dort **nicht** selbst einbauen, sondern als „Braucht Änderung außerhalb“ melden (genaue Stelle,
  Datenfeld in `world.players`). Ebenso parallel C1 (`pkg/c1-befehle`): gemeinsame Dateien (`registry.js`,
  `strings/*.js`, `ui/notices.js`, `ui/termbar.js`) nur an deinen Stellen ändern.
- **Der fokussierte Terminal-Dialog-Test** (Spec 05 §5) läuft nicht in F1: er braucht den Fokus und wartet, bis der
  Nutzer weg ist.
- App-Tests nur hinter der Sperre über
  `/tmp/claude-1000/-home-deep-clankshire/fc87ba1c-b630-42ef-8e11-7cb979d1c326/scratchpad/e2e_log.sh <worktree> f1 <log> <muster>`
  (ohne FOCUS; zeigt Arbeitsbereich 10 auf dem rechten Monitor und stellt zurück). Echte Agenten nur mit `--model haiku`.

## Lies zuerst
- `plan/specs/05-mehrspieler.md` ganz. `plan/facts/F0.md` (ganz), `spike/f0l/`.
- `plan/specs/02-engine.md` §4, §8. `plan/specs/04-bedienung.md` §3, §4, §7, §11.
- `mod/clankshire/src/host/store.js`, `src/player.js`, `src/ui/overview.js`, `src/ui/notices.js`,
  `src/ui/termbar.js` (Kopfzeilen).

## Dir gehören
`relay/`, `mod/clankshire/src/host/net.js`, `mod/clankshire/src/systems/presence.js`, `tests/tools/test_relay*.py`,
`tests/e2e/test_presence*.py`. In `host/store.js` die Umschaltung der Quelle für `world.json` und Statistik,
in `registry.js`, `ui/tag.js`, `ui/overview.js`, `ui/notices.js`, `ui/termbar.js`, `ui/projects.js`,
`strings/en.js` und `strings/de.js` (gleiche Schlüssel) nur die Anzeige-Ergänzungen aus Spec 05 §5.

## Was zu bauen ist
1. **Dienst `relay/clankshire_relay.py`** nach Spec 05 §3 und §4: `asyncio`, JSON-Zeilen, alle Nachrichten der
   Tabelle, höchstens vier Spieler, Zustand je Spieler (letzte Position), `world.json` mit Versionszähler
   (veraltete Änderung wird abgelehnt und der aktuelle Stand zurückgeschickt), Statistik aus
   `~/.local/state/clankshire/stats.json`. Bindung nur an `127.0.0.1`, Port aus Argument. Eingaben werden geprüft
   und in der Größe begrenzt (Zeile höchstens 64 KB), unbekannte Nachrichten verworfen, eine kaputte Verbindung
   stört die anderen nicht. Der Dienst führt nie Befehle aus. `relay/clankshire-relay.service` als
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
