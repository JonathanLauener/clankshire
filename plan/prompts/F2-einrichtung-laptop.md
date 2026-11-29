# F2 Einrichtung Laptop und Nur-lokal

**Modell:** Sonnet · **Braucht:** F1 · **Instanz:** `INST=f2`

## Auftrag
Clankshire läuft im Mehrspieler auf dem Heimserver, die Mitspieler verbinden sich von Laptops. Du machst die
Einrichtung eines Laptops zu einem einzigen Befehl, baut den Tunnel zum Dienst auf und ab, richtet den Dienst
auf dem Server ein und stellt sicher, dass der rein lokale Modus sauber getrennt bleibt. Zielgruppe ist auch
eine zweite Person, die das Projekt nicht kennt: Meldungen und Anleitung müssen ohne Vorwissen verständlich sein.

## Lies zuerst
- `plan/specs/05-mehrspieler.md` §2, §3, §6, §7, §8. `plan/facts/F0.md` (Befehlsfolge der Einrichtung).
- `plan/specs/01-inhalte.md` §8. `tools/clankshirelib/cmd_install.py`, `cmd_doctor.py`, `cmd_hooks.py` (Kopfzeilen).
- `relay/clankshire-relay.service`.

## Dir gehören
`tools/clankshirelib/cmd_remote.py`, `tests/tools/test_remote*.py`, `docs/mehrspieler.md`. In `cmd_doctor.py` die
Prüfpunkte für Mehrspieler.

## Was zu bauen ist
1. **`tools/clankshire remote setup --server <konto>@<host> --name <name> [--dry-run]`** (auf dem Laptop): prüft
   SSH-Zugang und dass `herdr-app` und `hc` vorhanden sind, ruft `hc machine add`, trägt `shared_core` in
   `client.json` ein, baut und installiert. Jeder Schritt meldet auf Deutsch, was er tut; bei Fehlern, was zu
   tun ist. `--dry-run` zeigt nur die Schritte.
2. **`remote up` / `down` / `status`:** SSH-Tunnel zum Dienst (lokaler Port auf `127.0.0.1` des Servers), hält
   ihn mit Wiederaufbau am Leben (Hintergrundprozess mit Prozessnummer-Datei), `status` zeigt Tunnel, Dienst,
   verbundene Spieler. `down` beendet sauber und setzt nichts an `shared_core`.
3. **`remote serve --install|--uninstall|--status`** (auf dem Server): richtet den systemd-Benutzerdienst ein
   oder entfernt ihn. `--install` nur mit Bestätigung auf der Befehlszeile (`--yes`), sonst zeigt es, was es täte.
4. **`remote local on|off`:** schaltet den Client auf rein lokal (`shared_core` gleich `null`, alter Wert wird
   gemerkt) und zurück.
5. **`doctor`:** zusätzliche Punkte: Rechner in `hc machine ls`, Tunnel, Dienst erreichbar, Stand von Mod und
   Build auf beiden Seiten gleich (Vergleich der Build-Kennung über den Dienst), Hook auf dem Server.
6. **`docs/mehrspieler.md`** (Deutsch): Aufbau in fünf Sätzen, Einrichtung Server, Einrichtung Laptop Schritt
   für Schritt, tägliche Benutzung, rein lokaler Modus, Sicherheit (Spec 05 §7 in einfachen Worten: Wer Zugang
   hat, hat volle Rechte auf dem Server-Konto), Fehlersuche.

## Abnahme
- `python3 -m unittest discover -s tests/tools -p 'test_remote*'` grün (mit Schein-`ssh`, Schein-`hc`,
  Schein-`systemctl`): Befehlsfolge von `setup`, Abbruch mit klarer Meldung bei fehlendem SSH-Zugang, `up`
  zweimal startet nur einen Tunnel, `down` räumt auf, `local on|off` stellt den alten Wert wieder her,
  `serve --install` ohne `--yes` ändert nichts.
- Trockenlauf im Bericht: `tools/clankshire remote setup --server test@localhost --name burg --dry-run` listet alle Schritte.
- Echte Einrichtung auf dem Laptop führt der Nutzer am Gate G7 nach `docs/mehrspieler.md` durch. Du bereitest
  dafür eine Prüfliste mit zehn Punkten am Ende der Anleitung vor.

## Stolperfallen
- Nichts an ufw, SSH-Konfiguration oder fremden Konten ändern. Der Befehl prüft und meldet, er richtet dort nichts ein.
- Dienste auf dem Server nie an alle Adressen binden.
- Der Tunnel-Prozess darf nach `down` und nach dem Abmelden nicht übrig bleiben.
- Meldungen ohne Fachwörter, mit dem nächsten Schritt für den Menschen.
