# F0L Prüfen: Mehrspieler auf einem Rechner (2026-11-13)

**Modell:** Opus · **Braucht:** W1 · **Instanzen:** `INST=f0a` und `INST=f0b` (ein gemeinsamer Core), Arbeitsbereich 10
· **Issue:** #67

## Auftrag
Clankshire soll von zwei bis vier Personen gemeinsam benutzt werden (Spec 05). Der Nutzer hat am 2026-11-13
entschieden:
- **Erst lokal, Laptop später.** Alles, was ohne zweiten Rechner geht, prüfst du mit zwei App-Fenstern auf diesem
  Rechner. SSH, `hc machine add` und der Laptop kommen in einem späteren Schritt mit dem Nutzer.
- **Konto:** die geteilte Welt läuft unter dem eigenen Konto des Nutzers (kein eigenes Unix-Konto).
- **Netz:** später LAN-Port mit ufw-Regel für `192.168.178.0/24` und gemeinsamem Kennwort (statt SSH-Tunnel).
  In F0L bindet alles **nur an `127.0.0.1`**; ufw, systemd und SSH-Konfiguration fasst du nicht an.

Du klärst, was die App 0.1.15 dafür wirklich kann, und legst den Übertragungsweg für die Positionen fest.

## Bekannt (vom Orchestrator gefunden, nicht geprüft)
- `research/herdr-app-0.1.15/herdr.d.ts` kennt kein Netz-API. AGENTS.md nennt `fetch` als eingebautes Global.
  Das Programm enthält aber Zeichenketten zu `WebSocket.connect(url, options)` (read, write, close, Zeitüberschreitungen):
  ein undokumentiertes WebSocket für Mods. `net.connect` ist nicht zu finden.
- `tools/dev.sh`: jede Instanz hat eigenes App-Home (`HERDR_APP_HOME`) und eigene Core-Sitzung
  (`HC_SESSION=clankshire-$INST`). Zwei Instanzen mit **gleicher** `HC_SESSION` sollten zwei Clients desselben Cores
  sein, also zwei „Personen“ an einer geteilten Welt, wie Laptops am Server-Core.

## Lies zuerst
- `plan/specs/05-mehrspieler.md` ganz; `research/tech-input-data-multiplayer.md` Abschnitt 4 (Zeilen 419–527)
  und die Tabelle um Zeile 371; `plan/FACTS.md`; `tools/dev.sh`; `plan/prompts/F0-spike-mehrspieler.md` (die
  ursprüngliche Laptop-Fassung, zum Vergleich).

## Dir gehören
`spike/f0l/` (Versuchs-Mod, Versuchs-Dienst, Skripte, Rohdaten), `plan/facts/F0.md` (neu; Teil „lokal“),
`tools/dev.sh` nur für eine Umgebungsvariable, mit der zwei Instanzen eine Core-Sitzung teilen (z. B.
`CORE=<name>` → `HC_SESSION=clankshire-<name>`; ohne die Variable unverändert).

## Was zu prüfen ist
1. **Zwei Clients, ein Core:** `f0a` und `f0b` mit derselben Core-Sitzung. Sehen beide dieselben Spaces, Tabs,
   Agenten (echte Claude-Sitzungen nur mit `--model haiku`), Labels (`clankshire.char`) und Zustände? Wie schnell
   kommt ein von `f0a` gesetztes Label bei `f0b` an (Messung)? Kennungen auf beiden gleich?
2. **Gleichzeitig:** beide legen kurz nacheinander Tabs an; beide beantworten dieselbe Rückfrage (Hinweis
   „Yes“) kurz nacheinander; beide öffnen dasselbe Terminal (Größenwechsel beobachten). Was passiert jeweils?
3. **WebSocket aus dem Mod:** Gibt es `WebSocket` (oder ein anderes Netz-API) im Mod wirklich? Genaue Form
   (Aufruf, Ereignisse oder Promise, Lesen in einer Schleife mit `cx.spawn`, Schließen, Fehler), belegt mit einem
   Versuchs-Mod (`spike/f0l/mod/`, installiert mit `tools/dev.sh install-spike` oder wie die anderen Spikes).
   Zeigt sich ein Netz-Global nicht, prüfe `fetch` (lange Abfrage) als Ersatz und als letzten Weg `exec` mit einem
   Hilfsprozess plus `watchFolder`.
4. **Versuchs-Dienst:** `spike/f0l/relay.py`, nur Python-Standardbibliothek (`asyncio`), an `127.0.0.1`, mit dem
   kleinsten nötigen WebSocket-Teil (Handshake RFC 6455, Text-Frames, Ping/Pong, Schließen) oder dem Weg aus
   Punkt 3. Zwei Mod-Clients (`f0a`, `f0b`) melden sich an und schicken sich `move`-Nachrichten wie in Spec 05 §4.
   Miss die Verzögerung (Senden bis Empfang im anderen Fenster, Median und Maximum über mindestens 100
   Nachrichten), das Verhalten beim Abbruch des Dienstes und den Wiederaufbau. Last: Zeichnungen/s und CPU der App
   mit offener Verbindung bei Ruhe (Spec 02 §13 darf nicht schlechter werden).
5. **Nur-lokal:** ein Space nur in `f0a`s eigenem Core (andere Sitzung) bleibt für `f0b` unsichtbar.
6. **Kennwort und LAN:** nur auf dem Papier: wie der Dienst später an die LAN-Adresse bindet und ein gemeinsames
   Kennwort prüft (Vorschlag für Spec 05 §3), welche ufw-Regel der Nutzer freigeben müsste. Nichts davon einrichten.

## Ergebnis: `plan/facts/F0.md`
Tabelle (Nr · Frage · Ergebnis · Beleg · Folge), Abschnitt „Festlegungen“ (Übertragungsweg, Protokoll-Änderungen,
Umgang mit Doppelantwort und Größenwechsel), Abschnitt „Ungeklärt (braucht Laptop)“, Abschnitt „Vorschläge für
Spec 05“ (genaue Textänderungen, die der Orchestrator übernimmt). Kurz und mit Belegen (Befehle, Messwerte,
Dateien in `spike/f0l/`).

## Abnahme
- Jede Nummer beantwortet, mit Beleg; Messwerte mit Anzahl und Median/Maximum.
- Zwei App-Fenster sehen gegenseitig eine gesendete Bewegung über den Versuchs-Dienst.
- Keine Änderung an ufw, systemd, SSH oder außerhalb des Projekts; Dienst nur an `127.0.0.1`; nach dem Lauf sind
  alle Instanzen, Cores und Dienste beendet.
