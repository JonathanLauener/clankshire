# Spec 05: Mehrspieler und Nur-lokal

Grundlage: `research/tech-input-data-multiplayer.md` Abschnitt 4. Geprüfte Werte: `plan/facts/F0.md`.

## §1 Aufbau
- Die geteilte Welt läuft auf dem Heimserver: Dort läuft ein herdr-core mit allen geteilten Spaces und Agenten.
- Jeder Laptop hat die App und einen eigenen lokalen Core und fügt den Server als Rechner hinzu:
  `hc machine add <konto>@<server> --name burg`. Herdr teilt damit Spaces, Tabs, Terminals, Zustände und Labels.
  Das ältere `herdr --remote` gehört zum Terminal-Programm und hat damit nichts zu tun.
- Nicht geteilt von Herdr: Positionen der Spieler, `world.json`, Statistik. Dafür läuft auf dem Server der Dienst
  `relay/` (§3).
- Mod, Layout und gebaute Inhalte müssen auf jedem Client installiert sein (gleicher Stand aus Git).
- Der Hook (Spec 03 §5) muss auf dem Server installiert sein, weil die Agenten dort laufen.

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
  `net.connect` (prüfen in F0; Ersatz: WebSocket).
- Lauscht nur auf `127.0.0.1:<port>` des Servers. Laptops erreichen ihn über einen SSH-Tunnel, den
  `tools/castle remote up` aufbaut und hält. So gibt es keinen offenen Port und keine eigene Anmeldung.
  Alternative nach Wunsch des Nutzers: Bindung an die LAN-Adresse mit ufw-Regel für `192.168.178.0/24` und
  gemeinsamem Kennwort in `client.json`.
- Läuft als systemd-Benutzerdienst auf dem Server (`relay/castle-relay.service`), Zustand in
  `~/.local/state/castle/`.
- Höchstens vier Spieler gleichzeitig.

## §4 Protokoll (eine JSON-Zeile je Nachricht)
| Richtung | Nachricht | Zweck |
|---|---|---|
| Client → Dienst | `{"t":"hello","name":"Lau","char":"du","v":1}` | anmelden |
| Dienst → Client | `{"t":"welcome","id":"p1","players":[…],"world":{…},"world_v":7}` | Stand |
| Client → Dienst | `{"t":"move","project":"shared:sp3","map":"lager","from":[x,y],"to":[x,y],"dur":420,"dir":"left"}` | ein Wegstück, in Zeichenpixeln |
| Client → Dienst | `{"t":"at","project":…,"map":…,"pos":[x,y],"dir":"down"}` | Stand nach Teleport, Reise, alle 5 s |
| Client → Dienst | `{"t":"talk","agent":"t7"}` / `{"t":"talk","agent":null}` | spricht mit Figur |
| Client → Dienst | `{"t":"world.set","v":7,"world":{…}}` | `world.json` ändern; abgelehnt, wenn `v` veraltet |
| Client → Dienst | `{"t":"stats.get","range":"7d"}` | Statistik |
| Dienst → alle | dieselben `move`, `at`, `talk` mit `"id"`, dazu `{"t":"join",…}`, `{"t":"leave","id":…}`, `{"t":"world","v":8,"world":{…}}`, `{"t":"stats",…}` | Verteilung |
Wegstücke statt Einzelpositionen: Der Empfänger setzt eine native `transition` und bekommt flüssige Bewegung
ohne Dauerverkehr. Verbindung weg: Mitspieler verschwinden, die Welt läuft weiter, Wiederaufbau alle 5 s.

## §5 Anzeige
- Mitspieler sind Figuren mit ihrer gewählten Figur und Namensschild, nur sichtbar auf derselben Karte desselben
  Projekts, in der Tiefen-Ebene. Auf der Übersichtskarte als eigene Marker, in der Projektliste als Zusatz
  „Lau ist hier“.
- „X ist dran“: Öffnet jemand Dialogbox oder Terminal eines Agenten, sehen es die anderen am Schild der Figur und
  im Hinweis. Antworten bleibt möglich; die erste Antwort gilt, die zweite bekommt „bereits beantwortet“.
- Zwei Personen im selben Terminal: Die zuletzt aktive Ansicht bestimmt die Terminal-Größe. Die Leiste zeigt
  dann „auch geöffnet von Lau“.

## §6 Nur-lokal
- Lokale Spaces eines Laptops (Realm `local`) sieht nur dieser Laptop. Für sie gibt es keine Mitspieler und
  keinen Dienst; `world.json` und Statistik liegen dann in den lokalen Zustandsdateien.
- Die Projektliste trennt „Geteilt“ und „Lokal“. Reisen zwischen beiden ist möglich.
- Ganz ohne Server: Startbefehl `tools/castle remote down` beziehungsweise `"shared_core": null`. Dann zeigt
  die Welt nur lokale Projekte und baut keine Verbindung auf.

## §7 Sicherheit (dem Nutzer vor F1 vorlegen)
- Herdr kennt keine Rechte je Person. Wer per SSH auf das Konto kommt, das den Server-Core führt, hat dessen
  volle Shell, alle Dateien und alle Terminals samt Claude-Anmeldung.
- Empfehlung: ein eigenes Unix-Konto auf dem Server nur für die geteilte Welt, Projekte dort hineingeklont.
  Nur für voll vertraute Personen das eigene Konto.
- Der Dienst ist nur über den SSH-Tunnel erreichbar und führt keine Befehle aus: Er verteilt Positionen und
  verwaltet `world.json` und Statistik.

## §8 Einrichtung (liefert F2)
`tools/castle remote setup --server <konto>@<host> --name burg`: prüft SSH, ruft `hc machine add`, klont oder
aktualisiert das Projekt-Repository, baut und installiert, trägt `shared_core` ein. `remote up` / `down` /
`status` für den Tunnel. Auf dem Server: `tools/castle remote serve --install` richtet den Dienst ein.
