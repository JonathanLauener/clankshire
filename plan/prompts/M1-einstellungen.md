# M1 Einstellungsmenü mit Tastenbelegung und Sprache

**Modell:** Opus · **Braucht:** B4 · **Instanz:** `INST=m1` (Arbeitsbereich 10: `WS=10`)

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Der Nutzer will bei G2 die Tasten in einem Menü
umbelegen können (Wortlaut: „Shortcuts should be different. I should have the options to change them in a menu.“) und
die Sprache umschalten (Englisch/Deutsch, Standard Englisch). Du baust das Einstellungsmenü. Es wird aus dem
Pausenmenü (`Esc` in der Welt) geöffnet und später auch aus dem Startmenü (M2). Alles wirkt sofort und steht in
`client.json`; die Akkorde stehen in `keys.json` der App.

## Lies zuerst
- `plan/specs/04-bedienung.md` §1 (alle Aktionen und Tasten, auch Dialogansicht §5), §14; `plan/specs/03-herdr.md`
  §11 (Akkorde, `keys.json`); `plan/specs/02-engine.md` §9, §10; `plan/specs/01-inhalte.md` §0, §6.
- `plan/FACTS.md` (Akkorde, Bewegungsarten, Sitzen), `keys/clankshire.json`, `tools/clankshirelib/cmd_install.py`
  (Zusammenführung der Akkorde), `mod/clankshire/src/input.js` (Tastenbelegung), `ui/pause.js`, `strings/`.

## Dir gehören
`mod/clankshire/src/ui/settings.js` (neu), `mod/clankshire/src/host/keysfile.js` (neu: `keys.json` lesen und die
clankshire-Einträge schreiben), Einträge in `ui/pause.js`, `input.js` (nur Belegung aus den Einstellungen),
`strings/en.js`, `strings/de.js`, `host/store.js` (Standardwerte), `tests/e2e/test_settings*.py`.

## Nachtrag des Orchestrators (2026-11-12)
Stand: B1 (Agenten als Figuren), B3 (Dialogansicht `ui/dialog.js`, `terminal.js`, `host/actions.js`) und T2 (Theme
`lager` mit 19 Figuren und neuer Spielerfigur `du`) sind in `main`.
1. **B4 baut gleichzeitig** in `~/clankshire/.worktrees/b4` (Hinweise, Schnellantworten, Teleport,
   Wegweiser). B4 ergänzt in `input.js` `DEFAULT_KEYS` nur `waypoint: ["r"]` und `mark_read: ["x"]`. Deine Liste der
   Aktionen liest darum `DEFAULT_KEYS` (und die Tasten der Dialogansicht) zur Laufzeit und enthält keine feste Kopie;
   sie muss die beiden neuen Aktionen ohne Änderung zeigen, sobald sie da sind (Test mit einer zusätzlichen Aktion).
   B4-Dateien (`systems/notices.js`, `ui/notices.js`, `ui/waypoint.js`, `teleport.js`, `pure/notices.js`,
   `tests/e2e/test_notice*`) nicht anfassen.
2. **Tasten der Dialogansicht** legt `ui/dialog.js` fest (B3). Wenn sie dort fest stehen, darfst du in `ui/dialog.js`
   nur so viel ändern, dass die Belegung aus `client.json keys` kommt (Standardwerte unverändert, gleiche Schutzregeln:
   nie `Esc`, Wiederholungen bestätigen nie). Die Tests von B3 (`tests/e2e/test_dialog*.py`, `test_terminal*.py`)
   bleiben unverändert grün.
3. Sichtbare Texte nur in `strings/en.js` und `de.js` unter eigenen Schlüsseln (`settings.*`), damit sich die
   gleichzeitigen Änderungen von B4 nicht mit deinen überschneiden.
4. **Eigene Figur:** Auswahl aus den Figuren des aktuellen Themes, Standard `player_character` des Themes (`du`).
5. `keys.json` nur im App-Home der eigenen Instanz (`.dev/<INST>/home`), nie `~/.config/herdr-app`.

## Was zu bauen ist
1. **Menü** mit Abschnitten (Bedienung mit Pfeilen oder `W`/`S`, `Enter`, `Esc` zurück; `Esc` ist hier erlaubt, weil
   das Menü in der Welt liegt und nie über einem Terminal):
   - **Tasten:** Liste aller Aktionen (Welt, Menüs, Dialogansicht, Akkorde). Umbelegen: Aktion wählen, neue Taste
     oder Kombination drücken. Doppelte Belegung erkennen und Tausch anbieten. Zurücksetzen je Aktion und für alle.
     Warnungen: Tasten, die Claude Code im Terminal braucht (mindestens `esc`, `ctrl-c`, `ctrl-d`, `ctrl-r`,
     `ctrl-o`, `ctrl-t`, `ctrl-g`, `shift-tab`), und Akkorde, die Herdr oder Hyprland belegen (aus der
     mitgelieferten `keys.json` und `hyprctl binds -j` beim Öffnen). `esc` ist für Aktionen der Dialogansicht
     verboten (Nutzer-Entscheid G2). Einzelne Buchstaben nur für Aktionen in der Welt und in Menüs.
   - **Sprache:** English / Deutsch (sofort).
   - **Bewegung:** Bewegungsart (`free`, `corner`, `snap`, `grid`), Ruheplatz (frei / langsam zur Kachel, Zeiten),
     Sitzen nach … s.
   - **Darstellung:** Vergrößerung (automatisch, 2, 3), Animationen an/aus, Standard-Theme (aus den Themes von T1),
     eigene Figur, Spielername.
   - **Ton:** Töne an/aus und Lautstärke, Musik an/aus und Lautstärke (wirken ab E4; jetzt nur gespeichert).
2. **Speichern:** Welt-Tasten, Menü-Tasten und Tasten der Dialogansicht in `client.json keys`; Akkorde (alles, was
   in `keys.json` stehen muss, damit es aus dem Terminal oder der klassischen Ansicht wirkt) über
   `host/keysfile.js` in `<App-Home>/keys.json`: nur die clankshire-Einträge ersetzen, alles andere Byte für Byte
   lassen, über Zwischendatei und `mv` (die App lädt `keys.json` live). Prüfe am laufenden Programm, ob der Mod
   dorthin schreiben darf (`fs` oder `exec`); die Zusammenführung muss dieselbe sein wie in `cmd_install.py`
   (zweimal schreiben ändert nichts).
3. Pausenmenü und Einstellungen bekommen eine Höchstbreite und brechen lange Hinweiszeilen um (I1 fand: im halb
   breiten Fenster läuft das Pausenmenü über den Rand, wenn „Ruheplatz“ gewählt ist und die Bewegung nicht „Frei“;
   beide Sprachen). Dafür gehört dir auch `ui/skin.js` (nur Breite und Umbruch).
4. Nach dem Neuladen von `keys.json` fehlt die Tab-Bindung des UI-Kits (Spec 02 §10): Die Selbstbindung der Karte
   muss danach weiter greifen (Test).

## Abnahme
- `WS=10 INST=m1 python3 tools/e2e.py settings` grün, danach die ganze Suite zweimal grün:
  - Jede Aktion umbelegbar; die neue Taste wirkt sofort, die alte nicht mehr; Neustart der Welt: Belegung bleibt.
  - Akkord umbelegen (z. B. Terminal schließen auf `ctrl-w`): `keys.json` enthält ihn, fremde Einträge unverändert,
    der Akkord wirkt aus dem Terminal (echte Taste bei aktivem Testfenster); zurücksetzen stellt `ctrl-q` wieder her.
  - Doppelte Belegung: Warnung und Tausch; `esc` für eine Aktion der Dialogansicht wird abgewiesen.
  - Sprache, Bewegungsart, Ruheplatz, Vergrößerung, Animationen wirken sofort und überstehen einen Neustart.
- `node --test tests/unit/` und `python3 -m unittest discover -s tests/tools` grün.

## Stolperfallen
- `keys.json` gehört der App und dem Nutzer: nie ganz neu schreiben, nur die clankshire-Einträge.
- Tasten, die in `keys.json` gebunden sind, erreichen `on_key_down` nicht mehr (Spec 02 §10).
- Fremde Dateien im Arbeitsbaum (Bildgenerator-Werkzeuge einer anderen Sitzung) nicht anfassen.
