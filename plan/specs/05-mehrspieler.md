# Spec 05: Mehrspieler und Nur-lokal

Grundlage: `research/tech-input-data-multiplayer.md` Abschnitt 4. Geprüfte Werte: `plan/facts/F0.md` (Teil „lokal“,
F0L, 2026-11-13; der Teil mit Laptop folgt). Entscheidungen des Nutzers (2026-11-13): erst lokal, Laptop später;
eigenes Konto; LAN-Port mit ufw-Regel und zufälligem Geheimnis, **kein SSH-Tunnel**; wer die Welt verlässt, bleibt
für die anderen als „abwesend“ stehen.

## §1 Aufbau
- Die geteilte Welt läuft auf dem Heimserver: Dort läuft ein herdr-core mit allen geteilten Spaces und Agenten.
- Jeder Laptop hat die App und einen eigenen lokalen Core und fügt den Server als Rechner hinzu:
  `hc machine add <konto>@<server> --name burg`. Herdr teilt damit Spaces, Tabs, Terminals, Zustände und Labels.
  Das ältere `herdr --remote` gehört zum Terminal-Programm und hat damit nichts zu tun.
- Nicht geteilt von Herdr: Positionen der Spieler, `world.json`, Statistik. Dafür läuft auf dem Server der Dienst
  `relay/` (§3).
- Mod, Layout und gebaute Inhalte müssen auf jedem Client installiert sein (gleicher Stand aus Git).
- Der Hook (Spec 03 §5) muss auf dem Server installiert sein, weil die Agenten dort laufen.
- Gleichzeitige Layout-Änderungen zweier Clients zeigen „Layout changed elsewhere“ und können Tab-Namen verlieren
  (F0: 8 von 9 Runden bei ≤ 200 ms Abstand, 0 von 6 bei ≥ 500 ms), nie Terminals oder Tabs. Die Welt erkennt Agenten an
  Labels, nie an Tab-Namen.
- Zwei App-Fenster an einem Core (lokal: `CORE=<name> tools/dev.sh start`) teilen Spaces, Tabs, Terminals, Zustände
  und Labels; ein Label braucht von Mod zu Mod im Median 264 ms, höchstens 471 ms (F0 Nr 1).

## §2 Realm und Projektschlüssel
- `client.json` nennt, wo die geteilte Welt liegt: `"shared_core": "self"` (dieser Rechner ist der Server),
  `"<name>"` (Name des Rechners aus `hc machine ls`) oder `null` (kein Mehrspieler).
- Realm eines Space: `shared`, wenn er auf dem geteilten Core liegt (`machine == shared_core`, oder `machine`
  ist null und `shared_core` ist `"self"`), sonst `local`.
- Projektschlüssel: `<realm>:<space-id ohne Rechner-Präfix>`, zum Beispiel `shared:sp3`. Derselbe Space hat so auf
  dem Server und auf jedem Laptop denselben Schlüssel.
- Alles, was zwischen Clients abgeglichen wird, benutzt Kennungen ohne Rechner-Präfix.
- Auf dem Heimserver steht von Anfang an `"shared_core": "self"`, damit später nichts umgeschlüsselt werden muss.

## §3 Der Dienst `relay/`
- Ein Python-Programm ohne Abhängigkeiten (`asyncio`), Protokoll: JSON-Zeilen über TCP. Mods verbinden sich mit
  `import { connect } from "net"` (geprüft in F0: `read()` liefert Bytes, `null` am Ende, wirft nach 30 s ohne Daten
  `os error 11` und liest danach weiter; Zeilen erst nach dem Trennen an `\n` dekodieren). WebSocket (`import
  { WebSocket } from "websocket"`) geht auch, ist aber langsamer (Median 32 statt 0 ms) und kostet dauerhaft ≈ 0,7
  Punkte CPU. Im Mod gibt es kein `setTimeout` (wirft); Zeitgeber über `cx.timer`.
- Lauscht auf `127.0.0.1:<port>` und, wenn `relay.json` eine `lan`-Adresse nennt, zusätzlich genau auf dieser Adresse
  (z. B. `192.168.178.10`), nie auf `0.0.0.0`. Zugang nur mit gemeinsamem Geheimnis (§4 `challenge`). Der Nutzer gibt
  dafür selbst eine ufw-Regel frei:
  `sudo ufw allow from 192.168.178.0/24 to any port <port> proto tcp comment 'clankshire relay'`.
  Das Geheimnis ist **zufällig** (mindestens 128 Bit, `secrets.token_hex(16)`), erzeugt von
  `tools/clankshire remote serve --install`, nie ein gewähltes Wort; auf dem Server in `~/.local/state/clankshire/relay.json`
  (Rechte 0600), auf Clients in `client.json` (`"relay": {"host": …, "port": …, "secret": …}`). Der Verkehr ist
  unverschlüsselt und nach der Anmeldung nicht geschützt (Positionen, `talk`, `stats`, `world.set`); TLS ist in der App
  nicht eingebaut (F0 Nr 3c). Der Nutzer hat das für sein Heimnetz angenommen (2026-11-13). Kein SSH-Tunnel.
- Läuft als systemd-Benutzerdienst auf dem Server (`relay/clankshire-relay.service`, Einrichtung nur nach Freigabe des
  Nutzers), Zustand in `~/.local/state/clankshire/`.
- Höchstens vier Spieler gleichzeitig.

## §4 Protokoll (eine JSON-Zeile je Nachricht)
| Richtung | Nachricht | Zweck |
|---|---|---|
| Dienst → Client | `{"t":"challenge","nonce":"<32 hex>","v":1}` | erste Zeile nach dem Verbinden |
| Client → Dienst | `{"t":"hello","name":"Lau","char":"du","v":1,"cid":"<Geräte-Kennung>","auth":"<hex HMAC-SHA256(secret, nonce)>"}` | anmelden; falsch (auch: nicht genau 64 Hex-Zeichen): `{"t":"error","reason":"auth"}` und Schließen, nach 5 Fehlversuchen je Adresse und Minute 60 s Sperre (`"locked"`; offene, noch nicht angemeldete Verbindungen dieser Adresse werden dann geschlossen); fünfter Spieler: `{"t":"error","reason":"full"}`; mehr als 8 wartende Verbindungen je Adresse oder 64 insgesamt: `{"t":"error","reason":"busy"}` |
| Dienst → Client | `{"t":"welcome","id":"p1","players":[…],"world":{…},"world_v":7}` | Stand (`players` je mit `talk` und `away`); kommt 15 s nach dem Verbinden kein `welcome`, schließt der Client und verbindet neu |
| Client → Dienst | `{"t":"move","project":"shared:sp3","map":"lager","from":[x,y],"to":[x,y],"dur":420,"dir":"left"}` | ein Wegstück, in Zeichenpixeln |
| Client → Dienst | `{"t":"at","project":…,"map":…,"pos":[x,y],"dir":"down"}` | Stand nach Teleport, Reise, alle 5 s |
| Client → Dienst | `{"t":"talk","agent":"t7"}` / `{"t":"talk","agent":null}` | spricht mit Figur (nur Agenten im Realm `shared`) |
| Client → Dienst | `{"t":"me","name":"Lau","char":"du"}` | Name oder Figur geändert (z. B. anderes Theme), ohne neue Anmeldung |
| Client → Dienst | `{"t":"answer","agent":"t7","prompt":"<Zug>-<Dialog-Hash>"}` | vor einer Schnellantwort (§5); der Zug (`turn` aus `hc get`) macht eine später gleich lautende Rückfrage zu einem neuen Schlüssel |
| Dienst → Client | `{"t":"answer.ok","agent":…,"prompt":…}` / `{"t":"answer.taken","id":"p2","agent":…,"prompt":…}` | nur der erste je (Agent, Prompt) bekommt `ok`; der Dienst behält die Entscheidung 30 s (er schlichtet nur gleichzeitige Antworten, späte fängt der Wächter in §5) |
| Dienst → Client | `{"t":"ka"}` alle 15 s | Lebenszeichen |
| Client → Dienst | `{"t":"world.set","v":7,"world":{…}}` | die `shared:`-Projekte von `world.json` ändern; veraltetes `v`: Antwort `world` mit dem aktuellen Stand und `"stale":true`. Zeilen mit `NaN`/`Infinity` lehnt der Dienst ab (er schreibt und lädt nur gültiges JSON) |
| Client → Dienst | `{"t":"stats.get","range":"7d"}` | Statistik |
| Dienst → alle | dieselben `move`, `at`, `talk` mit `"id"`, dazu `{"t":"join",…}`, `{"t":"away","id":…}`, `{"t":"leave","id":…}`, `{"t":"world","v":8,"world":{…}}`, `{"t":"stats",…}` | Verteilung |
Wegstücke statt Einzelpositionen: Der Empfänger setzt eine native `transition` und bekommt flüssige Bewegung
ohne Dauerverkehr. Zeilen nur ASCII (Umlaute als `\u00fc`). Gleiche `cid` wie ein eingetragener Spieler: der Dienst
schließt die alte Verbindung, die neue übernimmt deren `id` (kein `leave`); nach einem Neustart des Dienstes werden
die `id` neu vergeben. Der Dienst speichert `world.json` als `{"format":1,"v":n,"world":{…}}`. Sendet eine angemeldete
Verbindung 90 s nichts (Schalter `--idle`; der Client sendet spätestens alle 5 s `at`), schließt der Dienst sie und
meldet den Spieler `away`.
**Abwesend (Nutzer 2026-11-13):** Die Verbindung lebt nur, solange der Welt-Mod gezeigt wird. Endet sie (Wechsel ins
Haupt-Layout, App zu, Netz weg), sendet der Dienst `away` und behält Figur, Karte und letzte Position 30 Minuten; erst
dann `leave`. Meldet sich dieselbe `cid` wieder, ist der Spieler zurück (`join` mit derselben `id`). Der Client
verbindet neu, wenn 45 s nichts kam (F0: tote Verbindung nach 30–46 s erkannt), Wiederaufbau alle 5 s.

## §5 Anzeige
- Mitspieler sind Figuren mit ihrer gewählten Figur und Namensschild, nur sichtbar auf derselben Karte desselben
  Projekts, in der Tiefen-Ebene. Auf der Übersichtskarte als eigene Marker, in der Projektliste als Zusatz
  „Lau ist hier“.
- Abwesende Mitspieler (§4) stehen an ihrer letzten Position, ausgegraut, mit „away“/„abwesend“ am Namensschild.
- „X ist dran“: Öffnet jemand Dialogbox oder Terminal eines Agenten, sehen es die anderen am Schild der Figur und
  im Hinweis. Antworten bleibt möglich. Beim Öffnen merkt sich die Welt den Hash des Rückfrage-Dialogs (Kasten bis
  „Esc to cancel“, Groß- und Kleinschreibung egal) und den Zug; auch wenn der Agent `blocked` wird. Vor jeder
  Schnellantwort fragt sie frisch ab (`hc get <t> --json` und `hc read`); nur bei `blocked` **und** gleichem Zug und
  Dialog-Hash geht die Taste raus, sonst Hinweis „bereits beantwortet“ bzw. „neue Rückfrage“ (unbekannter Zustand:
  „Zustand unbekannt“). Ersetzt eine neue Rückfrage die alte, während deren Dialogbox offen ist, nimmt die Box 1,5 s
  lang keine Taste an. Mit Verbindung zum Dienst fragt sie vorher `answer` (§4) und sendet nur bei `answer.ok`; kommt
  binnen 2 s keine Antwort, Hinweis „keine Antwort vom Dienst“. Ohne Dienst gilt
  nur der Wächter (F0: stoppt späte und ungesehene Antworten, nicht gleichzeitige ≤ 20 ms; eine Zweitantwort mit Esc
  bricht den Zug ab). Die Entscheidung im Dienst ist in F1 geprüft (`test_presence`: beide drücken gleichzeitig 1,
  genau eine Taste geht raus).
- Geteiltes `world.json`: Mit Sitzung kommen die `shared:`-Projekte vom Dienst; die Datei bleibt der lokale Zwischenstand.
  Lokal geänderte `shared:`-Einträge bleiben „dirty“, bis der Dienst denselben Wert meldet, und gehen erneut hin (auch
  nach `stale`); beim `welcome` bleiben lokale `shared:`-Einträge, die der Dienst nicht kennt, und gehen hin (ein
  Spieler, der offline war, kann so einen inzwischen gelöschten Eintrag zurückbringen). Ein späteres `world` ohne den
  Eintrag gilt als Löschung durch einen anderen Spieler.
- Zwei Personen im selben Terminal, **Haupt-Layout**: Die Größe setzt der Client, der seine Ansicht zuletzt neu
  auslegt (Tab gewählt, Zoom geändert); der andere setzt nicht zurück. Kein Eingriff; die Leiste zeigt „auch geöffnet
  von Lau“ (aus `talk`). **Terminal-Dialog der Welt:** offen, bis ein fokussierter Dialog geprüft ist (F0 Nr 2c:
  unfokussiert ändert er die Größe nie). Die Prüfung braucht einen fokussierten Test und läuft, wenn der Nutzer nicht
  am Platz ist (Nutzer 2026-11-13).

## §6 Nur-lokal
- Lokale Spaces eines Laptops (Realm `local`) sieht nur dieser Laptop. Für sie gibt es keine Mitspieler und
  keinen Dienst; `world.json` und Statistik liegen dann in den lokalen Zustandsdateien.
- Die Projektliste trennt „Geteilt“ und „Lokal“. Reisen zwischen beiden ist möglich.
- Ganz ohne Server: Startbefehl `tools/clankshire remote down` beziehungsweise `"shared_core": null`. Dann zeigt
  die Welt nur lokale Projekte und baut keine Verbindung auf.

## §7 Sicherheit
- Die geteilte Welt läuft unter dem eigenen Konto des Nutzers (Entscheid 2026-11-13). Wer per SSH auf dieses Konto
  kommt (`hc machine add`), hat dessen volle Shell, alle Dateien und alle Terminals samt Claude-Anmeldung; das passt nur
  für voll vertraute Personen.
- Der Dienst lauscht auf `127.0.0.1` und der LAN-Adresse (§3), nur aus `192.168.178.0/24` (ufw), Zugang nur mit dem
  zufälligen Geheimnis. Restrisiko: Wer im LAN mithört, sieht und fälscht den Verkehr nach der Anmeldung (Positionen,
  `talk`, `world.set`); keine Verschlüsselung. Der Dienst führt keine Befehle aus.

## §8 Einrichtung (liefert F2)
`tools/clankshire remote setup --server <konto>@<host> --name burg`: prüft SSH, ruft `hc machine add`, klont oder
aktualisiert das Projekt-Repository, baut und installiert, trägt `shared_core` ein. Kein Tunnel: `remote setup` trägt
`relay.host`, `relay.port` und `relay.secret` in `client.json` ein; `remote status` zeigt Core-Verbindung und Dienst;
`remote down` setzt `shared_core` auf `null` (§6). Auf dem Server richtet `tools/clankshire remote serve --install` den Dienst ein, erzeugt das Geheimnis und nennt dem
Nutzer die ufw-Regel (§3), die er selbst freigibt.
