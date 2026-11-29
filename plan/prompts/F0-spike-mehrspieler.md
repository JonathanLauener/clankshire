# F0 Prüfen: Mehrspieler mit einem Laptop

**Modell:** Opus · **Braucht:** G4 und den Nutzer am Laptop · **Instanz:** `INST=f0` auf dem Server

## Auftrag
Clankshire soll von zwei bis vier Personen gemeinsam benutzt werden: Die Welt mit allen Agenten läuft auf dem
Heimserver (dieser Rechner), jede Person verbindet sich vom eigenen Laptop. Wie Herdr Spaces und Agenten über
Rechner hinweg teilt, ist bisher nur aus Quelltext abgeleitet. Du prüfst es mit einem echten zweiten Rechner und
legst fest, wie die Positionen der Mitspieler übertragen werden. Der Nutzer sitzt dabei am Laptop und führt
Befehle aus, die du ihm gibst: Halte seine Schritte kurz und eindeutig.

## Vorher klärt der Orchestrator mit dem Nutzer
Welches Konto auf dem Server die geteilte Welt führt (eigenes Konto empfohlen, siehe Spec 05 §7), dass der
Laptop per SSH-Schlüssel darauf zugreifen kann (`ssh laptop` existiert in umgekehrter Richtung bereits), und ob
der Dienst über SSH-Tunnel (empfohlen) oder LAN-Port mit ufw-Regel laufen soll. Das Ergebnis steht in
`plan/STATUS.md`.

## Lies zuerst
- `plan/specs/05-mehrspieler.md` ganz. `research/tech-input-data-multiplayer.md` Abschnitt 4 (Zeilen 419–527).
- `plan/FACTS.md`, `plan/STATUS.md` (Freigaben).

## Dir gehören
`spike/f0/` und `plan/facts/F0.md`.

## Was zu tun ist
1. **Verbinden:** Auf dem Laptop App und Core installieren (Befehl für den Nutzer), `hc machine add
   <konto>@<server> --name burg`. Vom Laptop einen Space auf dem Server anlegen. Sehen Server-Fenster und
   Laptop denselben Space, dieselben Agenten, denselben Zustand?
2. **Kennungen:** dieselbe Sache auf Server und Laptop: Space-, Tab-, Terminal-Kennungen mit und ohne Präfix.
   Stimmt der Projektschlüssel aus Spec 05 §2 auf beiden Seiten überein?
3. **Labels:** `clankshire.char` vom Server gesetzt: Wie schnell sieht der Laptop es? Und umgekehrt.
4. **Gleichzeitige Änderungen:** von beiden Seiten gleichzeitig Tabs anlegen: Konfliktmeldung, geht ein Agent verloren?
5. **Gleiches Terminal auf beiden:** Größenwechsel beobachten, Folgen beschreiben.
6. **Antworten von beiden Seiten:** beide beantworten dieselbe Rückfrage kurz nacheinander: Was passiert?
7. **Übertragungsweg für Positionen:** kleinster Versuchs-Dienst (`spike/f0/relay.py`, JSON-Zeilen über TCP,
   `asyncio`) auf dem Server an `127.0.0.1`. Vom Mod aus mit `net.connect` verbinden (lokal), vom Laptop über
   SSH-Tunnel. Verzögerung messen, Verhalten bei Abbruch und Wiederaufbau. Geht `net.connect` nicht: WebSocket
   prüfen. Zum Vergleich der Weg ganz ohne Dienst: Labels an einem dauerhaften „Welt“-Terminal, einmal pro
   Sekunde geschrieben (Verzögerung, Last).
8. **Mod auf dem Laptop:** Projekt klonen, bauen, installieren: läuft die Welt dort gegen die Server-Spaces?
   Hook auf dem Server: Tätigkeiten kommen auf dem Laptop an?
9. **Nur-lokal:** lokaler Space auf dem Laptop bleibt für den Server unsichtbar.

## Ergebnis: `plan/facts/F0.md`
Tabelle (Nr · Frage · Ergebnis · Beleg · Folge), Abschnitt „Festlegungen“ (Übertragungsweg, Tunnel oder Port,
Umgang mit Größenwechsel und Doppelantwort, nötige Korrekturen an Spec 05), Abschnitt „Ungeklärt“, dazu die
genaue Befehlsfolge, mit der ein Laptop eingerichtet wurde (Grundlage für Paket F2).

## Abnahme
- Jede Nummer beantwortet, mit Beleg.
- Versuchs-Dienst: zwei Clients sehen gegenseitig eine gesendete Bewegung, gemessene Verzögerung im Bericht.
- Keine dauerhaften Änderungen an ufw, systemd oder SSH-Konfiguration ohne Freigabe (Liste aller Änderungen im Bericht).

## Stolperfallen
- Wer per SSH auf das Server-Konto kommt, hat dort volle Rechte. Nichts freigeben, was der Nutzer nicht bestätigt hat.
- `herdr --remote` gehört zum älteren Terminal-Programm und hilft hier nicht.
- Kennungen in allem, was abgeglichen wird, ohne Rechner-Präfix.
- Dienste auf diesem Server nie an `0.0.0.0` binden.
