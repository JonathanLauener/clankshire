# Herdr Castle

**Deine KI-Agenten als Figuren in einer begehbaren Pixel-Welt.**

Herdr Castle ist ein Mod für die Desktop-App [Herdr](https://herdr.dev), einen Terminal-Multiplexer für
Coding-Agenten wie Claude Code. Statt einer Wand aus Terminals siehst du eine Pixel-Karte von oben. Du läufst mit
deiner eigenen Figur herum, und jeder Agent ist ebenfalls eine Figur: Er geht an den Ort, der zu seiner Tätigkeit
passt, trägt ein Namensschild und winkt, wenn er dich braucht. Sprichst du ihn an, siehst du Schnellantworten und
(mit dem optionalen Hook) seine letzte Antwort, eine Taste weiter das echte Terminal groß über der Karte.

[English](README.md)

| | |
|---|---|
| ![Die Welt auf der Karte lager2](docs/screenshots/world.png) | ![Dialogansicht mit einer Figur](docs/screenshots/dialog.png) |
| Die Welt: Agenten gehen an ihre Arbeitsplätze | Eine Figur ansprechen: letzte Antwort, Schnellantworten, Terminal |
| ![Hinweise oben rechts](docs/screenshots/notices.png) | ![Einstellungsmenü](docs/screenshots/settings.png) |
| Hinweise „braucht dich“ mit Schnellantworten | Einstellungen: jede Taste lässt sich umbelegen |
| ![Startmenü](docs/screenshots/start-menu.png) | |
| Startmenü: fortsetzen, Projekt oder Karte wählen | |

Die Oberfläche ist standardmäßig Englisch und lässt sich auf Deutsch umschalten (Einstellungen, Sprache).

## Was heute geht

- **Die Welt begehen.** Freie Bewegung mit WASD oder den Pfeiltasten, eine Kamera, die dir folgt, Türen und Zelte
  zum Betreten (Innenräume sind eigene kleine Karten).
- **Agenten sind Figuren.** Jedes Agenten-Terminal in Herdr bekommt einen Bewohner der Karte. Den Zustand liefert
  Herdr (arbeitet, wartet auf dich, fertig, Fehler). Mit dem optionalen Claude-Code-Hook geht die Figur zusätzlich
  je Tätigkeit an einen Ort: Code schreiben an der Schmiede, lesen und planen am Kartentisch, Tests auf dem
  Übungsplatz, Websuche am Ausguck, Pause am Lagerfeuer (Orte des mitgelieferten Themes `lager`).
- **Namensschilder** wie ein Gamertag: Name, Aufgabe und Tätigkeit.
- **Hinweise „braucht dich“** oben rechts, wenn ein Agent auf eine Erlaubnis wartet oder eine Frage hat. Einfache
  Ja/Nein-Abfragen lassen sich direkt im Hinweis beantworten (`1` / `2`); sonst hinspringen (`G`) oder dem
  Wegweiser folgen (`R`).
- **Dialogansicht.** Ansprechen (`E`) zeigt eine Nahansicht, ein Eingabefeld und die Optionen der aktuellen
  Abfrage, mit dem Tätigkeits-Hook auch die letzte Antwort (seitenweise, mit dem Verlauf der Sitzung). `Strg+T`
  öffnet das echte Terminal über der Karte, `Strg+Q` schließt es. Nichts wird je von selbst bestätigt.
- **Einstellungsmenü** (Pausenmenü, `Esc`): jede Taste und jeden Akkord umbelegen, Sprache, Bewegungsart, Ruheplatz,
  Vergrößerung, Animationen, eigene Figur. Die Schalter für Töne und Musik sind schon da und werden gespeichert,
  wirken aber erst, wenn Töne gebaut sind.
- **Startmenü** beim ersten Start der Welt: dort weitermachen, wo du warst, Projekt oder Karte wählen, Einstellungen
  oder zurück zur klassischen Herdr-Ansicht.
- **Englisch und Deutsch**, jederzeit umschaltbar.
- **Themes.** Alles Sichtbare ist ein Theme: Karten, Figuren mit Nahansicht und Persona, Dialog-Hintergründe,
  Farben und Schriften der Oberfläche. Die Engine enthält keine Grafik.

Geplant, noch nicht gebaut: ein Befehlsmenü und eine Anführerin, die Arbeit verteilt, Reisen zwischen Projekten, eine
Übersichtskarte mit Filtern und Schnellsuche, Tag und Nacht, Wetter, Stufen und Chronik, Töne und Musik sowie
Mehrspieler für 2 bis 4 Personen über einen Heimserver. Die Tasten `M`, `F`, `/`, `O`, `P` und `K` sind dafür
reserviert.

## Voraussetzungen

| Nötig | Wofür | Prüfen |
|---|---|---|
| Linux, geprüft mit Hyprland | die Bildschirmskalierung kommt aus `hyprctl`; andere Desktops fallen auf ein Bildschirmfoto oder eine Einstellung zurück | `hyprctl version` |
| [Herdr-Desktop-App](https://herdr.dev) 0.1.15 (`herdr-app`, mit herdr-core `hc`) | Herdr Castle läuft darin | `herdr-app --version` |
| [Claude Code](https://claude.com/claude-code) | die Agenten; andere Agenten, die Herdr kennt, erscheinen auch, aber ohne Tätigkeit | `claude --version` |
| Python 3 (nur Standardbibliothek) | prüft und baut die Grafik | `python3 --version` |
| `jq` und `hc` im `PATH` | nur für den optionalen Tätigkeits-Hook | `jq --version` |

Kein npm, kein pip, nichts zu kompilieren. macOS und Windows sind ungeprüft.

## Installation

```sh
git clone https://github.com/JonathanLauener/herdr-castle.git
cd herdr-castle
tools/castle build            # prüft die Themes und backt die Grafik nach build/ (beim ersten Mal einige Minuten)
tools/castle install --real   # kopiert Mod, Layout und build/ nach ~/.config/herdr-app
```

`tools/castle install` ohne `--real` installiert stattdessen in eine Entwicklungs-Instanz unter `.dev/` (siehe
„Entwickeln und testen“). Dateien werden kopiert, nie verlinkt; ein erneutes install nach `git pull` aktualisiert sie.

**Akkorde.** `install --real` ändert deine `~/.config/herdr-app/keys.json` nicht. Übernimm die Einträge aus
[`keys/castle.json`](keys/castle.json) dorthin (Abschnitte `global`, `layout:castle` und `mod:castle`). Sie bringen:

| Akkord | Wirkung |
|---|---|
| `Strg+Esc` | zwischen Welt und klassischer Herdr-Ansicht wechseln |
| `Strg+Leertaste` | die Tastatur zurück an die Karte |
| `Strg+Q` | das Terminal über der Karte schließen |

Ohne die Akkorde öffnet `herdr-app do layout.switch '{"name":"castle"}'` die Welt. Die Akkorde sind so gewählt,
dass Terminal-Programme ihre Tasten behalten: `Strg+Esc` steht in `global` und wirkt in jeder Ansicht, aber kein
Terminal-Programm braucht es (`Strg+G` bleibt bei Claude Codes „Eingabe im Editor bearbeiten“).

`tools/castle doctor` prüft Werkzeuge, App-Version (gegen die in `plan/FACTS.md` festgehaltene Version), Inhalte und
eine Installation. Ohne Angabe ist das die Entwicklungs-Instanz unter `.dev/`; die echte Installation prüft
`HERDR_APP_HOME=~/.config/herdr-app tools/castle doctor` (liest dort nur).

### Tätigkeits-Hook (optional)

Ohne Hook zeigen die Figuren schon „arbeitet“, „wartet“ und „fertig“, und die Dialogansicht bietet Schnellantworten
und das Terminal. Mit Hook gehen sie zusätzlich je Tätigkeit an einen Ort, und die Dialogansicht zeigt die letzte
Antwort und den Verlauf der Sitzung. Der Hook ist ein kleines Shell-Skript (`hooks/castle-hook.sh`), das Claude Code
bei jedem Werkzeugaufruf startet; er schreibt Labels an das Terminal des Agenten in Herdr und gibt nie etwas aus.
Für den Verlauf speichert er jede Eingabe und jede ganze Antwort auf deinem Rechner unter `~/.local/state/castle/`
(Einzelheiten in [SECURITY.md](SECURITY.md)).

```sh
tools/castle hooks install                     # schreibt hooks/settings.castle.json in diesen Ordner
claude --settings /pfad/zu/herdr-castle/hooks/settings.castle.json   # Agenten damit starten, in Herdr
tools/castle hooks status                      # wo der Hook eingetragen ist
tools/castle hooks uninstall                   # entfernt genau die eigenen Einträge
```

Für jede Claude-Code-Sitzung trägt `tools/castle hooks install --real` ihn in `~/.claude/settings.json` ein (vorher
mit Sicherung samt Zeitstempel); `tools/castle hooks uninstall --real` entfernt ihn wieder. Einzelheiten:
[`docs/hook.md`](docs/hook.md) und [SECURITY.md](SECURITY.md).

Mehr zu Installieren, Aktualisieren und Entfernen: [docs/INSTALL.md](docs/INSTALL.md) (Englisch). Wie der Mod an
Herdr andockt: [docs/HERDR-INTEGRATION.md](docs/HERDR-INTEGRATION.md) (Englisch).

## Bedienung

| Taste | Wirkung |
|---|---|
| `W` `A` `S` `D` oder Pfeiltasten | laufen |
| `Shift` (halten) | rennen |
| `E` oder `Enter` | Figur ansprechen, Türen, Schilder und Tore benutzen |
| `T` | Terminal der nächsten Figur |
| `C` | eigene Shell öffnen |
| `1` / `2` / `3` oder `Z` / `U` / `I` | aktuellen Hinweis beantworten (erste Option, zweite Option, Terminal öffnen) |
| `N` | durch die Hinweise blättern |
| `G` | zum dringendsten Hinweis springen |
| `R` | den Weg zum Hinweis zeigen |
| `X` | Hinweis als gelesen markieren |
| `-` oder `/` | Schnellsuche |
| `H` | Hilfe |
| `Esc` | zurück, Pausenmenü (Einstellungen, Hilfe, klassische Ansicht) |

In der Dialogansicht: `Enter` sendet, `Shift+Enter` oder `Alt+Enter` beginnt eine neue Zeile, `Strg+R` / `Strg+F`
blättern Seiten und Verlauf, `↑` / `↓` oder `Strg+W` / `Strg+S` wählen eine Option, `Tab` öffnet die Aktionen,
`Strg+T` das echte Terminal, `Strg+G` zeigt die Tasten, `Strg+Q` verlässt sie. `Esc` tut dort bewusst nichts, damit
es nie versehentlich beim Agenten landet.

Die Standardtasten sind für eine geteilte Tastatur mit den Händen in Grundstellung gewählt: keine F-Tasten, kein
Bild↑/↓, Strg nur mit Tasten der linken Hand, und keine kollidiert mit Herdr, Hyprland oder Claude Code (das
Einstellungsmenü warnt, wenn eine selbst gewählte Taste das tut).

Alle Tasten lassen sich im Einstellungsmenü ändern (`Esc`, dann Einstellungen). Einzelne Tasten wirken nur, solange
die Karte die Tastatur hat; `Strg+Leertaste` holt sie zurück.

## Themes

Ein Theme ist ein Ordner `content/themes/<id>/` mit `theme.json`, Karten, Figuren (Laufblätter, Nahansichten,
Personas), Dialog-Hintergründen, Ortsnamen, Farben und Schriften. Ein Theme kann ein anderes erweitern, schon eine
einzige `theme.json` läuft. Jede Bildgröße und jede Zahl von Animationsbildern geht; fehlende Animationen werden
ersetzt. Ein neues Theme braucht keine Code-Änderung.

Mitgeliefert:
- `platzhalter`: das schlichte Basis-Theme mit einer Platzhalter-Figur, für Theme-Bauer.
- `lager`: ein Söldnerlager im Wald mit den Karten `lager` und `lager2` und 21 Figuren.

Anleitung: [`docs/themes.md`](docs/themes.md). Prüfen und backen mit `tools/castle validate` und
`tools/castle build`; `tools/castle preview` zeichnet eine Figur oder Karte in ein PNG.

## Entwickeln und testen

Teste nie gegen dein echtes Herdr-Home. `tools/dev.sh` startet getrennte Instanzen der App mit eigenem Home und
eigener Core-Sitzung unter `.dev/<name>/`:

| Zweck | Befehl |
|---|---|
| Instanz starten / stoppen | `INST=<name> tools/dev.sh start` / `stop` (`stop-core` beendet auch den Core) |
| Mod, Layout und Build hineinkopieren | `INST=<name> tools/dev.sh install` |
| Befehl an die App | `INST=<name> tools/dev.sh do <befehl> [json]` |
| Bildschirmfoto in Gerätepixeln | `INST=<name> tools/dev.sh shot <datei.png>` |
| Mod-Fehler | `INST=<name> tools/dev.sh status` |
| Inhalte prüfen und bauen | `tools/castle validate` / `tools/castle build` |

Tests:

```sh
node --test tests/unit/                     # reine Logik
node --test tests/e2e/*.mjs                 # simulierte Welt ohne App (vorher tools/castle build)
python3 -m unittest discover -s tests/tools # Werkzeuge (Bau, install, Hook, Bildwerkzeuge)
python3 tools/e2e.py <muster>               # Verhalten in einer Entwicklungs-Instanz der App
```

`tools/dev.sh` und `tools/e2e.py` setzen Hyprland voraus; sie legen das Testfenster auf Arbeitsbereich 9 (anders mit
`WS=<n>`). Die Verträge (Formate, Schnittstellen, Verhalten) stehen in [`plan/specs/`](plan/specs/), der Plan in
[`plan/PLAN.md`](plan/PLAN.md). Regeln für Beiträge: [CONTRIBUTING.md](CONTRIBUTING.md) (Englisch).

Die Grafik des mitgelieferten Themes entstand mit einem lokalen ComfyUI (FLUX.2 klein 4B und Pixel-Art-LoRAs) über
`tools/comfy.sh`, `tools/comfy_run.py` und die Stapel-Skripte daneben und wurde mit `tools/pixelize.py` auf harte
Pixel gebracht. Diese Werkzeuge sind optional; sonst braucht sie nichts.

## Lizenz

- **Code und alles andere außerhalb von `content/`** (Mod, Werkzeuge, Hook, Tests, Doku, Pläne, Spikes samt
  aufgezeichneten Daten, die Skripte unter `content/` wie `make.py` und `placeholders.py`): [GNU General Public
  License v3.0 oder später](LICENSE) (`GPL-3.0-or-later`), bis auf die fremden Dateien unten.
- **Erzeugte Inhalte** unter `content/` (Figuren, Nahansichten, Karten, Personas, Sätze) und die Bildschirmfotos in
  `docs/screenshots/`: [Creative Commons Namensnennung 4.0](content/LICENSE) (`CC-BY-4.0`).
- **Fremde Dateien behalten ihre Lizenz** (Texte in [`LICENSES/`](LICENSES/)):

  | Dateien | Copyright | Lizenz |
  |---|---|---|
  | Jacquard 12, Jacquard 24, Jacquarda Bastarda 9 (`*.ttf` in `content/themes/lager/fonts/`, `assets/fonts/`, `spike/s1/mods/*/fonts/`) | Copyright 2023 The Soft Type Project Authors | [OFL-1.1](LICENSES/OFL-1.1.txt) |
  | Pixelify Sans (dieselben Ordner) | Copyright 2021 The Pixelify Sans Project Authors | [OFL-1.1](LICENSES/OFL-1.1.txt) |
  | Silkscreen (dieselben Ordner) | Copyright 2001 The Silkscreen Project Authors | [OFL-1.1](LICENSES/OFL-1.1.txt) |
  | VT323 (dieselben Ordner) | Copyright 2011, The VT323 Project Authors | [OFL-1.1](LICENSES/OFL-1.1.txt) |
  | JetBrains Mono Nerd Font (`content/themes/lager/fonts/`) | Copyright 2020 The JetBrains Mono Project Authors | OFL-1.1, Text neben der Schrift |
  | `research/herdr-app-0.1.14/` (Doku, Typdefinitionen und mitgelieferte Mods der Herdr-App, zum Nachschlagen) | das Herdr-Projekt | [Apache-2.0](LICENSES/Apache-2.0.txt) |

  Der Copyright-Hinweis jeder Schrift steht auch in der Schriftdatei selbst. Herkunft und Lizenz von allem in einem
  Theme stehen in dessen `CREDITS.md` ([`lager`](content/themes/lager/CREDITS.md),
  [`platzhalter`](content/themes/platzhalter/CREDITS.md)); dort genannte Pfade unter `drafts/` (Prompts, Seeds,
  Skizzen-Skripte) sind lokale Arbeitsdateien des Autors und nicht Teil des Repos.

Herdr Castle ist ein unabhängiges Projekt und gehört weder zu Herdr noch zu Anthropic.
