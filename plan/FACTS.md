# Fakten (am laufenden Programm geprüft)

Höchste Quelle laut `CLAUDE.md`. Einzelheiten in `plan/facts/<ID>.md`. Stand: G1 (S1, S2, S3), 2026-11-10; V1 (Abgleich mit 0.1.15), 2026-11-12.

## Versionen und Umgebung (P0)
herdr-app 0.1.15, `hc` 0.1.20, Claude Code 2.1.316, Hyprland 0.56.2 (Lua), zwei Monitore 1920x1080 mit
Skalierung 1,25, Test-Arbeitsbereich 9 (`WS=<n>` für parallele Pakete). Mitgelieferte Doku von 0.1.15 in
`research/herdr-app-0.1.15/` geht vor `research/herdr-app-0.1.14/` (ältere Quelle) und `research/src/`.
S1–S3 liefen auf 0.1.14; V1 hat jede Festlegung gegen 0.1.15 abgeglichen (`plan/facts/V1.md`): unverändert außer
Toast-Senke.

## Festlegungen
| Thema | Festlegung | Quelle |
|---|---|---|
| Figuren-Technik | Weg A: ein Sheet je Figur im Clip-Fenster (`overflow_hidden`, Sheet mit negativem `left/top`). 0 abweichende Pixel | S1 Q1 |
| N und Skalierung | `dp(n) = n / (zoom × scale)`, `a(n) = dp(n × N)`. Zoom aus `settings().zoom` in jedem Render. Scale über PID → `hyprctl clients -j` → Monitor → `scale`, Ersatz Foto-Breite / `viewport_size().width`, Ersatz `client.json`. Hier N = 2 | S1 Q2, Q3 |
| Kachelgröße | Karten-Kacheln höchstens 1024 Gerätepixel | S1 Q8 |
| Animations-Takt | ein Zeitgeber 125 ms (8 Hz), `cx.notify()` nur bei geändertem Bild; bei 60 fps 1,9 % CPU und 1,27 ms je Frame (20 Figuren). Höchstens etwa 50 sichtbare Figuren; Takt bei inaktivem Fenster anhalten | S1 Q4, Q5 |
| Lauf-Technik | eine lange lineare Transition zur letzten freien Kachel, beim Loslassen auf die nächste Kachelmitte umgelenkt | S1 Q6 |
| Kamera | Welt-Ebene mit derselben Dauer und Kurve wie der Spieler (linear): kein Zittern. Zwei verschachtelte Ebenen mit gegenläufigen linearen Übergängen ergeben eine stehende Summe (0 abweichende Pixel), danach eine saubere Verschiebung (G2-4) | S1 Q6, G2-4 |
| Tiefe | nach y sortieren, jedes Element mit fester `.id()` (ohne springen Figuren) | S1 Q7 |
| Schild-Ebene | eigene Ebene mit gleicher Transition wie die Figur, Versatz konstant | S1 S4 |
| Schrift | immer Subpixel-Glättung mit Farbsäumen, nicht abschaltbar. MVP: hinnehmen, Größen in Vielfachen der Entwurfsgröße | S1 Q11 |
| Inaktives Fenster | Transitionen, Zeitgeber, `.loop`, `.frames` laufen weiter (nur etwa 28 Bilder/s), GIFs stehen. Keine GIFs für Figuren (20 GIFs = 6,9 % CPU dauerhaft) | S1 Q9 |
| Unsichtbares Fenster | `render()` läuft nicht (anderer Arbeitsbereich, Sperre, Bildschirm aus). Hinweise und Töne aus dem Logik-Takt. 0.1.15 verrät die Sichtbarkeit nicht: `window()` unverändert, `active` bleibt bei verstecktem Fenster mit Fokus true; erkennbar nur mittelbar (Zeitgeber ruft `cx.notify()`, `render()` bleibt aus: 16 Takte, 0 Zeichnungen in 2 s) | S1, S3, V1 |
| Installation | kopieren, nie verlinken (verlinkte Mods zeigen keine Bilder und laden nicht neu) | S1 Q14 |
| Laufzeit-Bilder | nach `data/clankshire/`, Name mit Inhalts-Hash (gleicher Name lädt nicht neu) | S1 Q10 |
| Mod-Andocken | Ein Mod-Ordner, der vor dem ersten Start in der Home liegt, wird nicht angedockt; `<mod>.<befehl>` erreicht nur Mods im gezeigten Layout | S3 |
| Label-Grenzen | jedes UTF-8; Mod sieht Änderungen im 500-ms-Takt (Median 330 ms) | S3 2a, 2c |
| `clankshire.last` | Klartext, Leerraum zusammengezogen, höchstens 300 Codepunkte, nur bei `Stop`, entfernt bei `SessionEnd` | S3 |
| Zustand | `blocked`/`error`/`working` roh, sonst `done` wenn `turn > herdr.seen`, sonst `idle`; `status_ms` immer `null` | S3 |
| Tasten für Ja und Nein | Bash und Dateiänderung: `enter` / `esc` über `hc keys`. Plan-Freigabe, Frage, Vertrauens-Dialog: keine Schnellantwort | S3 4a–4d |
| Senden | `hc send` verweigert bei `blocked`; `--force` bei `permission` bestätigt den Befehl: nie benutzen | S3 4e |
| „gesehen“ | `hc label <t> herdr.seen=<turn>` | S3 5 |
| Beenden | `hc kill <t>` oder `run("terminal.kill", { terminal })` | S3 8 |
| Starten | aus dem Mod `exec("herdr-app", ["do","tab.new",…])` + `hc label`; sonst `hc run --bg --json … --label herdr.seen=0` + `tab.rename` | S3 6, 7 |
| Hook | `PreToolUse`, `Stop`, `UserPromptSubmit`, `SessionEnd`; 6–34 ms, keine Ausgabe | S3 3 |
| Fokus-Muster | Vorlage `spike/s2/mods/focuslab/`: `focus()` in `init` **und** nach 300 ms (beide nur ohne offene Überlagerung, A4); Rückwege `focus`, `closed:<id>`, Klick, `focused()`-Änderung, „verloren“ (200 ms, nur ohne Fokus bei aktivem Fenster); beide letzten fragen erst `herdr-app status` und holen nur ohne offene Überlagerung. Weg „terminal“ öffnet den Dialog neu. Tab per `cx.bind_keys` unter eigenem `key_context`. Tastenmenge leeren bei Panel, Terminal, `!is_focused()`, `!window().active` | S2 1c, 2–4, 6 |
| Akkorde | vom Nutzer gewählt (G2), `keys/clankshire.json`: `layout:clankshire`: `ctrl-space` → `clankshire.focus`, `ctrl-q` (und zum Schutz `ctrl-shift-w`/`x`) → `clankshire.close-terminal`, `ctrl-escape` → `layout.switch main`; `global`: `ctrl-escape` → `layout.switch clankshire` (bis K1 `ctrl-g`, vom Nutzer am 2026-11-12 ersetzt, weil `ctrl-g` Claude Code gehört); `mod:clankshire`: `tab`/`shift-tab` → `clankshire.tab`. Nie `ctrl-shift-u` (fcitx5) | S2 5, G2, K1 |
| Befehle von außen | `herdr-app do clankshire.<befehl>[:<arg>]`: Text nach dem ersten Punkt, JSON verworfen, 5 ms; Mod muss sichtbar im gezeigten Layout sein (sonst Exit 1); jede gezeigte Kopie bekommt jeden Befehl, nur die Rolle `world` bearbeitet sie. Dump über Zwischendatei + `mv`, Token `debug:dump:<t>` → Feld `req`; Leser wartet auf gültiges JSON mit seinem Token (`spike/s2/drive.sh`). Echte Tasten: `wtype` nur ans aktive Fenster, `hl.dsp.send_shortcut` mit `window = "pid:<pid>"` auch ans inaktive | S2 11–13 |
| Terminal über der Karte | `kind: "dialog"` (Tastatur sofort, Esc ans Programm). Leiste ruft in `close()` `clankshire.closed:<id>` (nur wenn die Karte gezeigt wird); `close()` der Karte schließt den Dialog, eine neue Karte schließt fremde (`hello`/`termbar`). `exit` schließt nur `hc run`-Terminals; bei `tab.new` erkennt die Welt das Agenten-Ende selbst (Regel „beendet“, Spec 03 §2) und schließt den Dialog. Takt aus (≈ 2 Punkte CPU) | S2 6–8 |
| Toast-Senke | ab 0.1.15 möglich: Wurzel-Option `"toast": "<mod>"` im Layout; die Senke bekommt `notify()` und App-Toasts (9 ms) mit `{title, body, level, overlay}` (+ `timeout`, `action` nur wenn gesetzt) und schließt sich mit `closeOverlay`. Eingebaut ist keine: App-Toasts bleiben unten rechts (Spec 03 §10). Muster `spike/s2/mods/s2toast/`, `spike/v1/mods/v1toast/`. In 0.1.14 gab es die Option nicht | S2 10, V1 |
| Ton und Musik | Effekte MP3 mono 44,1 kHz, unter 2 s (ab 15 s bricht die App ab); `settings().sounds.enabled` selbst prüfen. Musik: `mpv` unter `setsid`-Wächter, Lautstärke per IPC, TERM in `close()`, PID-Datei `data/clankshire/music.pid` gegen Hot-Reload | S2 15, 16 |

## Umgebung für Agenten
- `hyprctl` braucht Lua: `hyprctl dispatch 'hl.dsp.exec_cmd("…", { workspace = "9 silent" })'`. Agenten-Shells haben
  weder `HYPRLAND_INSTANCE_SIGNATURE` noch `WAYLAND_DISPLAY`; `tools/dev.sh` setzt die Signatur.
- Jeder `hc`-Aufruf ohne `HC_SESSION` startet den Standard-Core. Immer `tools/dev.sh hc`.
- Gesperrte Sitzung: gedrosseltes Zeichnen (etwa 26 Bilder/s), Fokus lässt sich nicht setzen. Bildschirm aus: kein
  Zeichnen. Messungen von Bildrate und Fokus nur bei entsperrter Sitzung.
- `shot` liefert Gerätepixel in Fenstergröße; zwei Fenster auf einem Arbeitsbereich kacheln sich.
- Frische Home: `tools/dev.sh start` schreibt `"frame.welcomed":"finished"` nach `shared.json` (sonst bleibt die
  Begrüßung offen) und `update-notes.json` mit `last_run` (sonst zeichnet die App im ganzen ersten Lauf die Pille
  „Updated to …“ unten rechts, nicht in `status.overlays`; A3).
- Echte Claude-Sitzungen schreiben selbst nach `~/.claude/projects/`, `~/.claude/plans/`, `~/.claude.json`.
- Hot-Reload: Jedes Schreiben in eine Mod-Datei (auch `tools/dev.sh install` in eine laufende App) ersetzt die
  Kopie **ohne** `close()`. Ein Layoutwechsel ruft `close()`, schließt Dialoge aber nicht.
- Abläufe ohne Mensch: nach Esc auf Palette, Einstellungen, Hilfe warten, bis der Dump `focused: true` zeigt
  (bis 0,5 s); nach dem Öffnen eines Terminals 50 ms warten, sonst fehlt das erste Zeichen. Halten, Palette und
  Weg „terminal“ nur bei aktivem Testfenster prüfen (Spec 02 §12).

## Geänderte Verträge
| Spec | Änderung | Grund |
|---|---|---|
| 01 §7 | keine Einzelbilder je Frame (`--frames` entfällt); Kacheln 1024 Gerätepixel | S1 |
| 02 §2 | Skalierung über PID und hyprctl; Zoom in jedem Render | S1 |
| 02 §5 | Hinweise und Töne nur im Logik-Takt | S3 |
| 02 §14 | `normalizeAgents({ …, now, prev })` für `statusMs` | S3 |
| 03 §1–§3 | `status_ms` null, Agent-Bedingung, Zustandsregel, `task`, `activity`/`last` nur in passenden Zuständen, `clankshire.last` Klartext | S3 |
| 03 §5 | `SessionEnd`, Unter-Agenten, `background_tasks`, Zwischenspeicher je Sitzung, `CLANKSHIRE_STATE_DIR`; Zwischenspeicher `<act>/<tool>`, `end/` nach `SessionEnd`, `CLANKSHIRE_HC_TIMEOUT`, Ereignis `end` | S3, B2 |
| 03 §6, §7, §9 | `send --force` nie bei `permission`; Schnellantworten nur Bash/Datei; `hc run` mit `herdr.seen=0` + `tab.rename` | S3 |
| 04 §3 | Schrift mit Farbsäumen im MVP hingenommen | S1 |
| 02 §3, 03 §2, 04 §8 | Figuren-Zustand `rest`, Ziel-Felder; Agent-Feld `created`; „braucht mich“ umfasst `error` | A2 |
| 03 §7 | nach Schnellantwort „Nein“ `markSeen`, sonst gilt der Agent als `done` | A2, S3 |
| 02 §1, §9–§12 | ohne Toast-Senke, neu `keys/clankshire.json`; Fokus-Muster, Tab-Selbstbindung, Befehle `closed`/`termbar`/`hello`/`tab`; Dump mit Token, `mv`; e2e-Wartezeiten | S2 |
| 03 §2, §8, §9 | Regel „beendet“ für `tab.new`-Terminals; Leiste ruft `closed:<id>`; Karte schließt ihren und verwaiste Dialoge | S2, S3 |
| 04 §4 | `notify` ist ein App-Toast: nur für Agenten, die die App nicht selbst meldet (Kinder) | S2 |
| 01 §5, §8 | Töne als MP3; `install` trägt `keys/clankshire.json` ein (nicht bei `--real`) | S2 |
| 01 §6, 02 §6, §8–§11 | A3: `positions.json`/`client.json`-Felder; `ctx` erweitert, `key()` für Systeme, Panel-`init`/`focusTarget`; Debug-Befehle; A4: Umschalt an der Kachelmitte, Kamera in Bildschirmzeit, Position in `close()`; `focus()` nur ohne Überlagerung, Notfall schließt alle Überlagerungen außer Toasts | A3, A4 |
| 02 §6, 03 §11, 04 §1, §14, 01 §6 | sofortige Umkehr, kein Rückstau; Bewegungsarten `free` (Standard)/`corner`/`snap`/`grid`, Umschalt sofort; Sitzen nach `sit_after_s`; Akkorde `ctrl-space`/`ctrl-q`/`ctrl-escape` (K1, vorher `ctrl-g`); erstes Bild nach Sprung mit Dauer 0 (GPUI behält Übergänge über Kartenwechsel) | G2 |
| 02 §1, 04 §18, 03 §4 | Texte in `strings/en.js`/`de.js` (Standard en, beim Zeichnen geholt, Funktionen oder `{name}` mit `fmt`); Ersatzname aus Theme `extra_name` | I1 |
| 03 §10, §11, 04 §1, §17 | keine Toast-Senke in 0.1.14; Akkord-Tabelle (Schließen in `layout:clankshire`), Tab → `clankshire.tab` ohne Wirkung; Töne unter 2 s, MP3; Musik endet auch beim Hot-Reload | S2 |
| 03 §10, 02 §1, 04 §4 | Toast-Senke: Voraussetzung (Wurzel-Option `"toast"`) ab 0.1.15 erfüllt und geprüft; Senke bleibt bis zur Entscheidung des Nutzers ausgebaut | V1 |
