# Fakten (am laufenden Programm geprüft)

Höchste Quelle laut `CLAUDE.md`. Einzelheiten in `plan/facts/<ID>.md`. Stand: G1 Teil 1 (S1, S3), 2026-11-10.
S2 (Tasten, Fokus, Überlagerungen, Befehle von außen) steht noch aus; G1 Teil 2 ergänzt die offenen Zeilen.

## Versionen und Umgebung (P0)
herdr-app 0.1.14, `hc` 0.1.19, Claude Code 2.1.316, Hyprland 0.56.2 (Lua), zwei Monitore 1920x1080 mit
Skalierung 1,25, Test-Arbeitsbereich 9 (`WS=<n>` für parallele Pakete). Mitgelieferte Doku von 0.1.14 in
`research/herdr-app-0.1.14/` geht vor `research/src/` (neuerer Quellstand, dort z. B. Wurzel-Option `"toast"`).

## Festlegungen
| Thema | Festlegung | Quelle |
|---|---|---|
| Figuren-Technik | Weg A: ein Sheet je Figur im Clip-Fenster (`overflow_hidden`, Sheet mit negativem `left/top`). 0 abweichende Pixel | S1 Q1 |
| N und Skalierung | `dp(n) = n / (zoom × scale)`, `a(n) = dp(n × N)`. Zoom aus `settings().zoom` in jedem Render. Scale über PID → `hyprctl clients -j` → Monitor → `scale`, Ersatz Foto-Breite / `viewport_size().width`, Ersatz `client.json`. Hier N = 2 | S1 Q2, Q3 |
| Kachelgröße | Karten-Kacheln höchstens 1024 Gerätepixel | S1 Q8 |
| Animations-Takt | ein Zeitgeber 125 ms (8 Hz), `cx.notify()` nur bei geändertem Bild; bei 60 fps 1,9 % CPU und 1,27 ms je Frame (20 Figuren). Höchstens etwa 50 sichtbare Figuren; Takt bei inaktivem Fenster anhalten | S1 Q4, Q5 |
| Lauf-Technik | eine lange lineare Transition zur letzten freien Kachel, beim Loslassen auf die nächste Kachelmitte umgelenkt | S1 Q6 |
| Kamera | Welt-Ebene mit derselben Dauer und Kurve wie der Spieler (linear): kein Zittern | S1 Q6 |
| Tiefe | nach y sortieren, jedes Element mit fester `.id()` (ohne springen Figuren) | S1 Q7 |
| Schild-Ebene | eigene Ebene mit gleicher Transition wie die Figur, Versatz konstant | S1 S4 |
| Schrift | immer Subpixel-Glättung mit Farbsäumen, nicht abschaltbar. MVP: hinnehmen, Größen in Vielfachen der Entwurfsgröße | S1 Q11 |
| Inaktives Fenster | Transitionen, Zeitgeber, `.loop`, `.frames` laufen weiter (nur etwa 28 Bilder/s), GIFs stehen. Keine GIFs für Figuren (20 GIFs = 6,9 % CPU dauerhaft) | S1 Q9 |
| Unsichtbares Fenster | `render()` läuft nicht (anderer Arbeitsbereich, Sperre, Bildschirm aus). Hinweise und Töne aus dem Logik-Takt | S1, S3 |
| Installation | kopieren, nie verlinken (verlinkte Mods zeigen keine Bilder und laden nicht neu) | S1 Q14 |
| Laufzeit-Bilder | nach `data/castle/`, Name mit Inhalts-Hash (gleicher Name lädt nicht neu) | S1 Q10 |
| Mod-Andocken | Ein Mod-Ordner, der vor dem ersten Start in der Home liegt, wird nicht angedockt; `<mod>.<befehl>` erreicht nur Mods im gezeigten Layout | S3 |
| Label-Grenzen | jedes UTF-8; Mod sieht Änderungen im 500-ms-Takt (Median 330 ms) | S3 2a, 2c |
| `castle.last` | Klartext, Leerraum zusammengezogen, höchstens 300 Codepunkte, nur bei `Stop`, entfernt bei `SessionEnd` | S3 |
| Zustand | `blocked`/`error`/`working` roh, sonst `done` wenn `turn > herdr.seen`, sonst `idle`; `status_ms` immer `null` | S3 |
| Tasten für Ja und Nein | Bash und Dateiänderung: `enter` / `esc` über `hc keys`. Plan-Freigabe, Frage, Vertrauens-Dialog: keine Schnellantwort | S3 4a–4d |
| Senden | `hc send` verweigert bei `blocked`; `--force` bei `permission` bestätigt den Befehl: nie benutzen | S3 4e |
| „gesehen“ | `hc label <t> herdr.seen=<turn>` | S3 5 |
| Beenden | `hc kill <t>` oder `run("terminal.kill", { terminal })` | S3 8 |
| Starten | aus dem Mod `exec("herdr-app", ["do","tab.new",…])` + `hc label`; sonst `hc run --bg --json … --label herdr.seen=0` + `tab.rename` | S3 6, 7 |
| Hook | `PreToolUse`, `Stop`, `UserPromptSubmit`, `SessionEnd`; 6–34 ms, keine Ausgabe | S3 3 |
| Fokus-Muster | **offen (S2)** | |
| Akkorde | **offen (S2)** | |
| Befehle von außen | **offen (S2)**; `herdr-app do <mod>.<befehl>` erreicht Mods im gezeigten Layout (S3) | |
| Terminal über der Karte | **offen (S2)** | |
| Toast-Senke | **offen (S2)**; 0.1.14 kennt keine Wurzel-Option `"toast"` | P0 |
| Ton und Musik | **offen (S2)** | |

## Umgebung für Agenten
- `hyprctl` braucht Lua: `hyprctl dispatch 'hl.dsp.exec_cmd("…", { workspace = "9 silent" })'`. Agenten-Shells haben
  weder `HYPRLAND_INSTANCE_SIGNATURE` noch `WAYLAND_DISPLAY`; `tools/dev.sh` setzt die Signatur.
- Jeder `hc`-Aufruf ohne `HC_SESSION` startet den Standard-Core. Immer `tools/dev.sh hc`.
- Gesperrte Sitzung: gedrosseltes Zeichnen (etwa 26 Bilder/s), Fokus lässt sich nicht setzen. Bildschirm aus: kein
  Zeichnen. Messungen von Bildrate und Fokus nur bei entsperrter Sitzung.
- `shot` liefert Gerätepixel in Fenstergröße; zwei Fenster auf einem Arbeitsbereich kacheln sich.
- Frische Home: `tools/dev.sh start` schreibt `"frame.welcomed":"finished"` nach `shared.json`, sonst bleibt die
  Begrüßung offen (`overlay.close` schließt sie nicht).
- Echte Claude-Sitzungen schreiben selbst nach `~/.claude/projects/`, `~/.claude/plans/`, `~/.claude.json`.

## Geänderte Verträge
| Spec | Änderung | Grund |
|---|---|---|
| 01 §7 | keine Einzelbilder je Frame (`--frames` entfällt); Kacheln 1024 Gerätepixel | S1 |
| 02 §2 | Skalierung über PID und hyprctl; Zoom in jedem Render | S1 |
| 02 §5 | Hinweise und Töne nur im Logik-Takt | S3 |
| 02 §14 | `normalizeAgents({ …, now, prev })` für `statusMs` | S3 |
| 03 §1–§3 | `status_ms` null, Agent-Bedingung, Zustandsregel, `task`, `activity`/`last` nur in passenden Zuständen, `castle.last` Klartext | S3 |
| 03 §5 | `SessionEnd`, Unter-Agenten, `background_tasks`, Zwischenspeicher je Sitzung, `CASTLE_STATE_DIR` | S3 |
| 03 §6, §7, §9 | `send --force` nie bei `permission`; Schnellantworten nur Bash/Datei; `hc run` mit `herdr.seen=0` + `tab.rename` | S3 |
| 04 §3 | Schrift mit Farbsäumen im MVP hingenommen | S1 |
| 02 §3, 03 §2 | Figuren-Zustand `rest`, Ziel-Felder; Agent-Feld `created` | A2 |
| 03 §7 | nach Schnellantwort „Nein“ `markSeen`, sonst gilt der Agent als `done` | A2, S3 |
| 04 §8 | „braucht mich“ umfasst `error` | A2 |
| 03 §5 | Zwischenspeicher `<act>/<tool>`, `end/` nach `SessionEnd`, `CASTLE_HC_TIMEOUT`, Ereignis `end` | B2 |
