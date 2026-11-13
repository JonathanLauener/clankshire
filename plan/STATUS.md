# Stand

Gepflegt vom Orchestrator. Eine Zeile pro Paket. Zustände: offen, läuft, Korrektur, abgenommen, zurückgestellt.

Letzte Änderung: 2026-11-12, B1, T2, B3, B4, M1 und M2 abgenommen, G2 und G3 warten auf den Nutzer.
Repo: https://github.com/JonathanLauener/herdr-castle (privat). Pro Paket ein Branch `pkg/<id>-<kurz>`, ein PR mit
`Closes #<Issue>`, Squash-Merge nach bestandener Abnahme.

| ID | Issue | Zustand | Commit | Anmerkung |
|---|---|---|---|---|
| P0 | #1 | abgenommen | 8b417d5 | App 0.1.14 / Core 0.1.19, `tools/dev.sh`, zwei Instanzen parallel möglich |
| S1 | #2 | abgenommen | f1ad060 | Weg A, N=2, 8 Hz; bei 60 fps: 1,9 % CPU (20 Figuren), Laufen gleichmäßig, Kamera ohne Zittern (Rest in #20) |
| S2 | #3 | abgenommen | 47f26d5 | 16 Nummern belegt, 13 Befunde der Nachprüfung behoben; `drive.sh walk 10` 3× grün |
| S3 | #4 | abgenommen | b15c4a5 | 10 Punkte belegt, 16 Dumps; Korrekturen an Spec 03 folgen in G1 |
| G1 | #5 | abgenommen | | Teil 1 (S1, S3) 2da5da8; Teil 2 (S2): Fokus-Muster, Akkorde, keine Toast-Senke in 0.1.14 |
| A1 | #6 | abgenommen | 254a776 | 96 Tool-Tests, Build byte-gleich; 7 Figuren (alle Platzhalter), Karten lager + testfeld mit Innenräumen |
| A2 | #7 | abgenommen | 9b8ab58 | 14 reine Module, 111 Unit-Tests; QuickJS-Verträglichkeit nur über verbotene Sprachmittel geprüft |
| A3 | #8 | abgenommen | f62f648 | e2e 15/15 zweimal, Pixelprobe N=2/N=3/Zoom 1,2 diff 0; 20 Figuren 1,31 ms je Frame; 14 Befunde behoben |
| A4 | #9 | abgenommen | | walk+focus 26/26 zweimal, Suite 41/41, echte Tasten; 14 Befunde (2 hoch) behoben |
| G2 | #10 | wartet auf Nutzer | | Nacharbeit 3: Frei ohne Einrasten, Hingleiten nach 5 s über 10 s, dann Sitzen; Nacharbeit 4: Kamera geht beim Halt nie zurück (zwei Ebenen, Warten am Rand ohne Render), Suite 76/76 |
| I1 | #33 | abgenommen | | Englisch Standard, Deutsch umschaltbar; Suite 68/68; TEXT_DE (B4) und Söldner (T1) offen |
| T1 | #34 | abgenommen | | Themes `platzhalter` + `lager` selbsttragend, `docs/themes.md`; Build byte-gleich, Suite 74/74 zweimal (Nachbesserung), beim Orchestrator 73/74 zweimal: `test_walk_mash_reaction` (Kamera beim Halt, schon vor T1 gesehen, allein 6/6 grün, Nacharbeit G2-4); 24 Befunde, 21 behoben; Skill wartet auf Durchsicht des Nutzers (nicht im Repo) |
| B1 | #11 | abgenommen | 9cb0f02 | Agenten als Figuren (echte und Fake-Quelle), Zuteilung Spec 03 §4 mit reservierten castle.char, Bewohner immer zu Hause, kein Vorspringen neuer Figuren; Suite 85/85 zweimal; testfeld 2,0 Zeichnungen/s mit fünf Bewohnern |
| T2 | #41 | abgenommen | | Karte `lager2` (22 Innenräume, Türen repariert) und 19 erzeugte Figuren mit Nahansicht (28 Slots, 512 × 672), Spielerfigur `du` neu; Standardkarte bleibt `lager`; build/ 8,6 → 237 MB, Bau etwa 3 min; Personas der 15 neuen Figuren sind Entwürfe |
| B2 | #12 | abgenommen | 195fcea | Hook + `castle hooks`; 57 Tests, 4,3 ms im Mittel; 20 Befunde aus Gegenprüfung behoben; Live-Test read→code→rest |
| B3 | #13 | abgenommen | | Dialogansicht nach dem Mockup (Nahansicht rechts im Faktor des Hintergrunds, #39; Antwort-Panel links oben, Eingabe-Panel unten; Theme-Schlüssel `ui.dialog`), Terminal aus Welt und Dialog, Hook-Verlauf; Schutz gegen versehentliches Bestätigen; Live-Test mit haiku; 20 Befunde behoben |
| B4 | #14 | abgenommen | | Hinweise oben rechts (Bestätigung, Frage, Anmeldung, Fehler, fertig, Nachricht), Schnellantworten 1/2 nie doppelt (Wiederholung, ausstehend, 600-ms-Sperre, Serie 700 ms), 3 Terminal beim Loslassen, N, G Teleport (`world.teleport`), R Wegweiser, X gelesen; 7 Befunde behoben; Live-Test mit haiku; Suite 133/133 zweimal |
| M1 | #30 | abgenommen | | Einstellungsmenü (Pausenmenü → Einstellungen): jede Aktion umbelegbar, Akkorde in `keys.json` der Instanz (nur Akkord-Einträge, Rest Byte für Byte), Menü-Aktionen behalten immer eine Taste, Doppelbelegung mit Tausch, Esc für die Dialogansicht abgewiesen; Sprache, Bewegungsart, Ruheplatz, Vergrößerung, Animationen, eigene Figur, Töne, Erinnerungston; 8 Befunde behoben; Suite 124/124 zweimal |
| M2 | #31 | abgenommen | | Startmenü beim ersten Start der Welt (Continue · Projekt/Karte wählen · Sitzung beitreten gesperrt · Einstellungen · Klassische Ansicht), Takt und Systeme aus bis zur Wahl (0 Zeichnungen/s), Platzierung nach Spec 04 §11 (letzte Position, sonst `tor`, sonst `default`), Schalter `start_menu`; Klassische Ansicht auch im Pausenmenü; 6 Befunde behoben; Suite 147/147 zweimal |
| V1 | #51 | abgenommen | | Fakten gegen herdr-app 0.1.15 abgeglichen (`plan/facts/V1.md`, Doku in `research/herdr-app-0.1.15/`): alle Festlegungen gelten weiter; neu ist die Toast-Senke (Wurzel-Option `"toast"`, gebaut wird sie erst auf Wunsch); 0.1.15 verrät nicht, ob das Fenster sichtbar ist; Suite 147/147 auf 0.1.15 |
| R1 | #52 | abgenommen | | Öffentlich vorbereitet, Sichtbarkeit schaltet der Nutzer: README englisch/deutsch mit Bildschirmfotos, `docs/INSTALL.md`, `docs/HERDR-INTEGRATION.md`, CONTRIBUTING, SECURITY, `.github/` (Tests ohne App, Vorlagen); Code GPL-3.0, `content/` CC BY 4.0, `LICENSES/` (OFL, Apache-2.0); Home-Pfade, PIDs, Sitzungs-IDs ersetzt, Wächter-Test `tests/tools/test_privacy.py`; `drafts/` und Claude-Code-Auszüge nur noch lokal; Bildgenerator-Werkzeuge versioniert; 20 Befunde, 18 behoben; Suite 147/147 |
| P2 | #53 | abgenommen | | Personas der 13 überarbeiteten lager-Figuren nach der Durchsicht des Nutzers (offen sexuell, Henrike und Lars unverändert), `dialog.talk` für alle 19 Figuren, Sitzen für `du`; Suite 147/147 |
| N1 | #49 | abgenommen | | Nacharbeit G2: neue Projekte starten auf `lager2` (`map_template`); Antwort-Panel der Dialogansicht 50 % breit vor der Nahansicht; Animations-Takt läuft auch unfokussiert und hält nur, wenn das Fenster verborgen und 30 s ruhig ist (Einstellung An / Pause, wenn verborgen / Aus, `pure/animclock.js`); Sprung um 1 px nach Teleport behoben; 8 Befunde, 6 behoben, Specs 02 §5 und 04 §14 nachgezogen |
| T3 | #50 | abgenommen | | Bau nur der benutzten Nahansicht-Slots (`dialog.idle`, `dialog.talk`, `dialog.think`; der Rest wird geprüft und unter `unbaked` gelistet), Faktoren der Nahansicht bis 4 (deckt 4K); `build/` 242 MB → 76 MB, frischer Bau 3 min → 1,5 min, unveränderter Bau 0,2 s; `install` übernimmt Akkorde aus dem Menü (gleiche Regel wie `applyChordsText`, fremde Einträge bleiben), zweites install 48 s → 0,2 s; Werkzeug-Tests 7,5 → 4,6 min; 3 Befunde behoben |
| K1 | #54 | abgenommen | | Standardtasten für die geteilte Tastatur des Nutzers (Grundstellung, Strg nur links, keine F- und Bild-Tasten): Akkord Welt ↔ klassisch `Strg+Esc` statt `Strg+G`; Antworten auch `Z`/`U`/`I`; Suche `-`; Hilfe `H`, im Dialog `Strg+G`; Seiten `Strg+R`/`Strg+F`; Optionen auch `Strg+W`/`Strg+S`; neue Zeile auch `Alt+Enter`; keine Standardtaste kollidiert (Unit-Test), Warnungen im Menü immer sichtbar (neue Art „Textfeld“); README, Doku, FACTS, Spec 03 §11 nachgezogen; 7 Befunde, 5 behoben; Suite 153/153 zweimal |
| W1 | #63 | abgenommen | | Nacharbeit G3 (Spielbarkeit): feine Kollision `collision_px` (Kachel frei, wenn der Fußkasten am Anker frei ist; freie Bewegung stößt an Zellen; validate/build/preview mit derselben Regel), `lager2` mit 8-zp-Zellen (nur Sockel sperrt, Tiere und Kleinkram gar nicht; Bildgenerator-Sitzung), 69 abgeschnittene Requisiten aus denselben Rohbildern neu gepixelt; Theme-Schlüssel `view.min_tiles` (`lager` 19 → N 3 auf dem Fenster des Nutzers); Schrift der Dialogansicht in logischen Pixeln, nicht mehr × N; 10 Befunde, 8 behoben |
| W2 | #65 | abgenommen | | Feinschliff nach G3: Test-Instanzen suchen keine Updates (`UPDATES=0`, `HERDR_RELEASES_URL` auf eine abweisende Adresse; Toast „herdr-core 0.1.21 is ready“ störte die Pixel-Tests, `plan/facts/W2-update-toast.md`), g2 unverändert; Hinweiszeile nennt beide Tasten („1/Z Yes“), Terminal-Leiste nennt die wirkliche Taste; `test_start_after_launch` misst erst nach der Update-Prüfung (Grenze unverändert); 3 Befunde, 2 behoben; Suite 159 ok |
| T4 | #66 | abgenommen | | Zweites Theme `buero` (Start-up-Loft, `extends: lager`, Anführer ethan, 5 neue Figuren maya/ethan/jade/nina/noah plus 19 Lager-Figuren, Karte 22 × 15 mit `collision_px` 8, 46 Plätze, 15 Dialog-Hintergründe, eigene Nachtfassung; Bildgenerator-Sitzung); Manifest kompakt geschrieben und Build-Abbruch über 1 MiB (`readTextFile`-Grenze, mit `buero` sonst 1,21 MB und die Welt lud nicht); `tools/prop_batch.py` „fit: box“ gegen abgeschnittene Requisiten; e2e `test_theme_buero` |
| T5 | #78 | abgenommen | | Manifest je Theme: `build/manifest.json` ist ein Index mit `theme_files` (Inhalts-Hash im Namen), je Theme eine Datei unter `build/manifest/`; Abbruch über 1 MiB je Datei, Warnung ab 75 %, Größen in der Ausgabe von `build` (buero 36 %, lager 31 %); Lader `load_built` (Python) und `pure/manifest.js assemble` (JS) setzen dasselbe Objekt zusammen (byte-gleich), altes Format bleibt lesbar, kaputte oder fehlende Theme-Datei mit Namen gemeldet; alle Leser umgestellt; Start unverändert (55 ms im Mod); 3 Befunde behoben |
| C1 | #68 | abgenommen | | Befehle und Leitung: `tools/castle dispatch` (Persona, Labels, `--` vor der Aufgabe, `next` nach Spec 03 §4), `roster`, `leader start|status|stop` (eine Leitung je Projekt, `flock`), Befehlsmenü `O` mit Reiter Truppe, Figur geht über die Leitung zur Arbeit, Dialog „Auftrag geben“/„Befehle“/„Mit der Leitung sprechen“, „Folge mir“ (auch in Innenräume); `orchestrator.md` je Theme optional und geerbt, Persona der Figur `theme.leader` plus Rollentext (buero: ethan); `install` schreibt `tools.json`; Texte geschlechtsneutral („Leitung“); Live-Test haiku: Leitung schickte zwei Figuren los; 19 Befunde behoben; Suite 168 ok |
| C2 | #71 | abgenommen | | Projekte und Reisen: System `projects` trägt jeden Space in `world.json` ein (`auto`, `gone`, 30 Tage), Projektliste `P` (Geteilt/Lokal, Zähler, Reisen, `N` neues Projekt mit echtem Space, `U` Karte oder Thema), Tor öffnet die Liste (Abbrechen: Spieler vor dem Tor), Reise mit Blende und Ton, `project.travel` aus B4, Bewohner ohne Neustart; gemeinsamer Baustein mit dem Startmenü (`systems/projects.js`, `travel.js`); nie eingerichtete Projekte folgen dem Standard-Thema (Festlegung Orchestrator); `store.updateWorld`; 14 Befunde behoben; Suite 176 ok |
| G3 | #15 | offen | | |
| C3 | #76 | abgenommen | | Übersicht, Filter, Suche: Übersichtskarte `M` (Minikarte in ganzzahligem Faktor nach der Bau-Rechnung, Marker je Figur, Figuren in Innenräumen an der Tür, Mitspieler aus F1 mit Namen und „abwesend“, Liste aller Agenten aller Projekte einzeilig und gekürzt, `Enter` teleportiert oder reist und teleportiert, `R`/`T`/`F`), Filter `F` (alle Felder, drei Vorlagen, `0`/`X` löscht, Abdunkeln je Figur, Hinweise samt Ton und Erinnerung gefiltert, HUD-Marke, „Blockierte immer zeigen“, in `client.json`), Schnellsuche `-` (höchstens 8 Treffer, Tippfehler-tolerant, Feld/Liste), Rundgang nach Dringlichkeit; bei offener Übersicht steht die Welt (2 Zeichnungen/s im Logik-Takt); 12 Befunde behoben |
| C4 | #80 | abgenommen | | Alltag: Einstellungen wirken sofort und nach Neustart (Abschnitt Welt mit Wetter-Ort), N/U im Tastenmenü umbelegbar, Tausch gibt die alte Taste nur ab, wenn kein neuer Konflikt entsteht, jede neue Doppelbelegung abgewiesen; Hilfe, Pause, Notbildschirm und Meldungen nennen die echten Tasten; Versionen und `world.errors`; klassische Ansicht und zurück behält Projekt, Position und Hinweise, Welt-Takte und Musik stehen; Störungen (Manifest fehlt oder kaputt, Karte fehlt auch beim Start, Figur unbekannt, `client.json` kaputt, `hc` fehlt, Core antwortet nicht) zeigen eine lesbare Meldung (`alerts.js`); `install --real` mit Sicherung nach `castle-backup/<Zeit>/`, Startskript `~/.local/bin/castle`, App-Dateien bleiben, `--dry-run` listet jede Schreibung, `--real`+`--home` abgewiesen; `keys install\|uninstall\|status`; `doctor` eine Zeile je Punkt; README (en/de), `docs/INSTALL.md`, `docs/bedienung.md`, Bildschirmfotos aus dem Fake-Szenario; Messtabelle Spec 02 §13 (Start 62–74 ms, stehend 2,2 % CPU, laufend 7 %, Animationen aus 0 Zeichnungen/s); Leistungs-Spur geklärt (aktives Fenster zeichnet 60/s, Tests messen inaktiv); 19 Befunde behoben |
| G4 |  | offen | | |
| D1 |  | offen | | |
| D2 |  | offen | | |
| G5 |  | offen | | |
| E1 |  | offen | | |
| E2 |  | offen | | |
| E3 |  | offen | | |
| E4 |  | offen | | |
| G6 |  | offen | | |
| F0 | #67 | teilweise | | Teil „lokal“ (F0L): zwei Fenster an einem Core, Mod-Netz über `import { connect } from "net"` (TCP, Median 0 ms; WebSocket 32 ms), Versuchs-Dienst `spike/f0l/relay.py`, Doppelantwort, Terminal-Größe, Nur-lokal; `plan/facts/F0.md`, Spec 05 nachgezogen. Offen: Laptop-Teil, fokussierter Terminal-Dialog (wenn Nutzer weg) |
| F1 | #73 | abgenommen | | Dienst und Mitspieler: `relay/castle_relay.py` (asyncio, JSON-Zeilen über TCP, Challenge/HMAC mit Byte-Vergleich, Sperre nach 5 Fehlversuchen auch für schon offene Verbindungen, höchstens 8/64 wartende Verbindungen, `cid`-Übernahme, fünfter Spieler abgelehnt, 64-KB-Zeilen, nur ASCII, kein NaN, `world.set` mit Version, Antwort-Schlichtung je Zug und Dialog-Hash 30 s, `away` nach 90 s Stille oder Abbruch, `leave` nach 30 min; bindet nur 127.0.0.1 und die `lan`-Adresse), `host/net.js` (Verbindung nur bei `shared_core` und Projekt im Realm `shared`, Neuaufbau alle 5 s und nach 45 s Stille), `systems/presence.js` (Mitspieler als Figuren auf derselben Karte, abwesend ausgegraut, „X ist dran“, „auch geöffnet von“, Wächter vor Schnellantworten, `me` bei Name/Figur), „X ist hier“ in der Projektliste, geteiltes `world.json` über `store.updateWorld` (Datei bleibt Zwischenstand, „dirty“ bis bestätigt); HMAC über `crypto`, Ersatz in `pure/hmac.js`; zwei Fenster an `CORE=f1` geprüft (gleiche Kachel, Wiedersehen 4 s nach Neustart des Dienstes, CPU 6,8 %); 16 Befunde behoben |
| F2 |  | offen | | |
| G7 |  | offen | | |
| Z1 |  | offen | | |

## Freigaben des Nutzers
| Was | Datum | Antwort |
|---|---|---|
| App mit offiziellem Installer installieren (`~/.local/bin`) | 2026-11-10 | Ja |
| Test-Arbeitsbereich | 2026-11-10 | 9 (vorgeschlagen, frei) |
| Privates GitHub-Repo anlegen | 2026-11-10 | Ja („leg dafür ein neues Repo an“) |
| MVP-Umfang | 2026-11-10 | bis G3 |
| Vorgehen | 2026-11-10 | wie im Plan, mit Unteragenten |
| Modell | 2026-11-10 | jede Aufgabe mit Opus 5.5 |
| Akkorde, Menüs (G2) | 2026-11-10 | `ctrl-space`/`ctrl-q`/`ctrl-g`; Tastenmenü und Startmenü (mit Beitreten) nach B4, vor G3 |
| Standardtasten (K1) | 2026-11-12 | `Strg+Esc` ersetzt `Strg+G`; Tabelle aus Spec 04 §1 ganz übernommen; `curl` erlaubt; Git-Historie erst beim Öffentlichschalten entscheiden |
| Mehrspieler, Umfang (F0L) | 2026-11-13 | große Pakete wieder erlaubt („continue with the big developments as well. Like multiplayer etc.“); Mehrspieler und C1–C4 parallel; erst lokal, Laptop später; geteilte Welt unter dem eigenen Konto; LAN-Port mit ufw-Regel (Regel gibt der Nutzer selbst frei) und zufälligem Geheimnis, unverschlüsselt im Heimnetz angenommen, kein SSH-Tunnel; Abwesende bleiben 30 min als „abwesend“ sichtbar; fokussierter Test nur, wenn der Nutzer nicht am Platz ist |
| Testbildschirm | 2026-11-13 | App-Tests dürfen den rechten Monitor (DP-1) auf Arbeitsbereich 10 schalten, Fokus geht auf den linken; danach zurück |

## Wünsche und Mängel aus den Gates
| Gate | Wunsch oder Mangel (Nutzer, 2026-11-10) | Umgang |
|---|---|---|
| G2 | Schnelles Tippen der Bewegungstasten reagiert nicht sofort, „a lot of input delay“ | Mangel, wird sofort behoben (Nacharbeit A4) |
| G2 | Nach etwa 10 s Stillstand soll die eigene Figur sich hinsetzen | Wunsch, wird mit der Nacharbeit A4 gebaut |
| G2 | Tore sollen beim Betreten auslösen | so gebaut, bestätigt |
| G2 | Andere Akkorde; Tasten in einem Menü umbelegen | Akkorde neu: `ctrl-space` Karte, `ctrl-q` Terminal schließen, `ctrl-g` Welt ↔ Herdr (sofort, mit Nacharbeit A4); Menü als Paket M1 nach B4, vor G3 |
| G2 | Startmenü beim Start: Karte wählen, in eine bestehende Sitzung einsteigen | Paket M2 nach B4, vor G3: Fortsetzen · Projekt/Karte wählen · Sitzung beitreten · Einstellungen; Beitreten über das Netz braucht F0–F2 |
| G2 | Schräges Durcheinanderdrücken (links+oben …) noch verzögert; jede Taste soll sofort wirken | Mangel: drei Bewegungsarten zum Ausprobieren (frei als Standard, Ecke schneiden, Einrasten), im Pausenmenü umschaltbar |
| G2 | Beim Betreten eines Zelts fliegt die Figur manchmal von der Seite herein | Mangel, wird mit den Bewegungsarten behoben |
| G2 | Strg+Leertaste ohne sichtbare Wirkung | wirkt wie gedacht (nur bei verlorener Tastatur oder offener Überlagerung), keine Rückmeldung gewünscht |
| G2 | Ansprechen: Nahansicht des Agenten mit Hintergrund je Bereich, große Eingabebox unten, Antworten in der Sprechblase (ganz, seitenweise, Verlauf), Optionen in der Box, Bestätigungs-Satz nach dem Senden, Strg+Q verlässt, kein Esc | Neufassung Spec 04 §5, Paket B3 |
| G2 | Oberfläche Englisch und Deutsch, Standard Englisch | Paket I1 |
| G2 | Karten, Dialog-Hintergründe, Figuren, Dialog-Animationen leicht austauschbar; Anleitung und Skill für den Agenten | Paket T1 (Spec 01 §0) |
| G2 | „Frei“ fühlt sich am besten an, aber kein Einrasten: freie Bewegung, nur Kollision auf Kacheln; nach 5 s langsam (≈10 s) zur nächsten Kachel gleiten, dann sitzen | Nacharbeit 3: Ruheplatz frei, Hingleiten als Option (Standard an, im Pausenmenü umschaltbar); Wandgleiten bleibt |
| G3 | Requisiten-Hitboxen viel zu groß, kaum begehbar | Mangel: feine Kollision (W1), `lager2` neu: nur Sockel sperrt |
| G3 | Zeichnungen hören an Stellen abrupt auf (Fackeln) | Mangel: 69 vom Pixelizer abgeschnittene Requisiten aus denselben Rohbildern neu (W1) |
| G3 | Laufansicht zu weit, näher heran | Mangel: `view.min_tiles` je Theme, `lager` 19 → N 3 (W1) |
| G3 | Schrift der Dialogansicht viel zu groß | Mangel: Dialogschrift in logischen Pixeln, unabhängig von N (W1) |
| G3 | Kein Mehrspieler, nichts Neues, erst eine spielbare Version | so umgesetzt: nur Mängel |
| G3 | Büro-Karte (modernes Start-up-Büro, neues Theme `extends: lager`) mit denselben Figuren, plus 5 neue Büro-Figuren | Planung mit der Bildgenerator-Sitzung (`drafts/maps/buero/PLAN.md`) |
