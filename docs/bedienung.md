# Clankshire bedienen

Clankshire macht aus der Herdr-Desktop-App eine begehbare Pixel-Welt: Du läufst als eigene Figur über eine Karte,
jeder KI-Agent (Claude Code und andere, die Herdr kennt) ist eine Figur. Ein Agent geht zu dem Ort, der zu seiner
Tätigkeit passt, trägt ein Namensschild und winkt, wenn er dich braucht. Sprichst du ihn an, bekommst du
Schnellantworten, seine letzte Antwort und auf Tastendruck das echte Terminal über der Karte. Herdr selbst bleibt
unverändert: ein Akkord wechselt in die klassische Ansicht und zurück.

Englische Fassung der Übersicht: [README.md](../README.md). Installation im Detail (englisch):
[INSTALL.md](INSTALL.md).

## Installation

Voraussetzungen: Linux (geprüft mit Hyprland), Herdr-Desktop-App 0.1.15 mit `hc`, Python 3 (nur Standardbibliothek),
Claude Code. Für den freiwilligen Tätigkeits-Hook zusätzlich `jq`.

```sh
git clone https://github.com/JonathanLauener/clankshire.git
cd clankshire
tools/clankshire build                       # prüft die Themes und backt die Bilder nach build/
tools/clankshire install --real --dry-run    # zeigt jede Datei, die geschrieben würde, und schreibt nichts
tools/clankshire install --real              # installiert nach ~/.config/herdr-app
tools/clankshire doctor --real               # prüft die Installation (liest nur)
```

`install --real` macht in dieser Reihenfolge:

1. **Sicherung:** Jede vorhandene Datei, die ersetzt oder entfernt würde, kommt vorher nach
   `~/.config/herdr-app/clankshire-backup/<Datum>-<Zeit>/`.
2. **Kopieren** (nie verlinken): `mod/clankshire/` nach `mods/clankshire/`, `layouts/clankshire.json` nach `layouts/`,
   `build/` nach `data/clankshire/build/`, die Schriften nach `mods/clankshire/fonts/`.
3. **Tasten:** die Akkorde aus `keys/clankshire.json` in `~/.config/herdr-app/keys.json` (wie `tools/clankshire keys install`,
   mit Sicherung `keys.json.clankshire-backup-<Datum>-<Zeit>`; fremde Einträge bleiben, auch einer auf einer Akkord-Taste).
4. **Startskript** `~/.local/bin/clankshire`, das `tools/clankshire` dieses Checkouts aufruft (eine vorhandene andere Datei
   wird vorher gesichert; ein Symlink ginge nicht, `tools/clankshire` fände seine Unterbefehle dann nicht).
   Die Dateien, die Herdr selbst in den Mod-Ordner schreibt (`jsconfig.json`, `*.d.ts`), bleiben unberührt. Eine
   unlesbare `keys.json` bleibt, wie sie ist: alles andere wird installiert, eine Warnung nennt sie, Rückgabe 1.
   `--real` meint immer das echte Home; zusammen mit `--home` wird es abgewiesen.
5. **Hinweis auf den Hook:** den trägt ein eigener Schritt ein (siehe unten).

Mehrfaches Ausführen ändert nichts, was schon stimmt. Herdr übernimmt die Dateien im Lauf, ein Neustart ist nicht
nötig.

### Nur die Tasten

```sh
tools/clankshire keys install --real      # Akkorde eintragen (mit Sicherung)
tools/clankshire keys status --real       # stehen alle drin?
tools/clankshire keys uninstall --real    # nur die Einträge von Clankshire entfernen
```

Ohne `--real` (und ohne `--home <ordner>`) wirken alle Befehle auf die Entwicklungs-Instanz unter `.dev/`.
`--dry-run` zeigt, was geschähe. `uninstall` stellt die Sicherung genau wieder her, solange `keys.json` seit dem
Eintragen unverändert ist; sonst entfernt es nur die eigenen Einträge.

### Tätigkeits-Hook (freiwillig)

Ohne Hook zeigen die Figuren schon „arbeitet“, „wartet auf dich“ und „fertig“. Mit ihm gehen sie zusätzlich zu einem
Ort je Tätigkeit, und die Dialogansicht zeigt die letzte Antwort und den Verlauf der Sitzung.

```sh
tools/clankshire hooks install --real     # trägt den Hook in ~/.claude/settings.json ein (mit Sicherung)
tools/clankshire hooks status             # wo er eingetragen ist
```

Einzelheiten: [hook.md](hook.md).

## Erste Schritte

1. Herdr starten und `Strg+Esc` drücken: die Welt erscheint. Beim ersten Start nach dem App-Start zeigt sie das
   Startmenü: **Weiter** (letztes Projekt, letzte Position), **Projekt / Karte wählen**, **Einstellungen**,
   **Klassische Ansicht**.
2. Mit `W A S D` oder den Pfeiltasten laufen, `Umschalt` halten zum Rennen.
3. Zu einer Figur gehen und `E` drücken: die Dialogansicht. Schreiben und `Enter` schickt den Text an den Agenten,
   `Strg+T` öffnet sein Terminal, `Strg+Q` verlässt die Ansicht.
4. Braucht ein Agent dich, erscheint oben rechts ein Hinweis. `1`/`Z` und `2`/`U` beantworten einfache Ja/Nein-Fragen
   direkt, `G` springt hin, `R` zeigt den Weg.
5. `O` öffnet die Befehle (eine Figur mit einer Aufgabe losschicken), `P` die Projektliste (zu einem anderen Projekt
   reisen), `M` die Übersichtskarte, `F` den Filter, `-` die Schnellsuche.
6. `Esc` öffnet das Pausenmenü mit Einstellungen, Hilfe und der klassischen Ansicht. `H` zeigt jederzeit die Hilfe:
   Tasten, Zeichen und Versionen.

Die Welt merkt sich Projekt und Position. Wechselst du in die klassische Ansicht (`Strg+Esc`) und zurück, stehst du am
selben Fleck; Hinweise und Agenten sind unverändert, die Welt hält in der Zwischenzeit ihre Zeitgeber an.

## Alle Tasten

Alle Tasten lassen sich im Einstellungsmenü umbelegen (`Esc`, Einstellungen, Tasten); doppelte Belegungen lehnt das
Menü ab oder bietet einen Tausch an. Einzelne Buchstaben wirken nur, wenn die Karte die Tastatur hat, nie in einem
Terminal oder Textfeld.

### Welt

| Taste | Aktion |
|---|---|
| `W` `A` `S` `D` oder Pfeile | laufen |
| `Umschalt` (halten) | rennen |
| `E` oder `Enter` | ansprechen, Tür, Schild, Tor |
| `T` | Terminal der nächsten Figur |
| `C` | eigenes Terminal (Shell im Projektordner) |
| `1` `2` `3` oder `Z` `U` `I` | Hinweis beantworten (erste, zweite Antwort, Terminal) |
| `N` | Hinweise durchgehen |
| `G` | zum dringendsten Hinweis springen |
| `R` | Weg zum Hinweis zeigen |
| `X` | Hinweis als gelesen markieren |
| `M` | Übersichtskarte |
| `F` | Filter |
| `-` oder `/` | Schnellsuche |
| `O` | Befehle (Agent losschicken, Reiter Truppe) |
| `P` | Projekte |
| `K` | Chronik (Stufen und Arbeit jeder Figur und jedes Projekts: heute, 7 Tage, gesamt) |
| `H` | Hilfe (drei Seiten: Tasten, Zeichen, Über; links/rechts blättert) |
| `Esc` | Pausenmenü, zurück |

### Projektliste (`P`)

| Taste | Aktion |
|---|---|
| `↑` `↓` oder `W` `S` | Projekt wählen |
| `Enter` oder `E` | dorthin reisen |
| `N` | neues Projekt (eigener Space in Herdr) |
| `U` | Karte oder Thema des gewählten Projekts |
| `Esc` | schließen |

`N` und `U` stehen im Tastenmenü in der Gruppe „Projektliste“; sie stoßen nur mit den Menü-Tasten zusammen, nicht mit
`N` und `U` der Welt.

### Dialogansicht

| Taste | Aktion |
|---|---|
| `Enter` | senden |
| `Umschalt+Enter` oder `Alt+Enter` | neue Zeile |
| `Strg+R` / `Strg+F` | Seite zurück / weiter (auch Verlauf) |
| `↑` `↓` oder `Strg+W` `Strg+S` | Option wählen |
| `Tab` | Aktionen |
| `Strg+T` | echtes Terminal |
| `Strg+G` | Tasten der Dialogansicht |
| `Strg+Q` | Dialogansicht verlassen |

`Esc` tut in der Dialogansicht absichtlich nichts, damit es nie aus Versehen beim Agenten ankommt.

### Akkorde (überall, in `keys.json`)

| Akkord | Aktion |
|---|---|
| `Strg+Esc` | klassische Ansicht und zurück |
| `Strg+Leertaste` | Notfall: Tastatur zurück auf die Karte (schließt auch ein offenes Terminal) |
| `Strg+Q` | Terminal über der Karte schließen |

`Strg+Umschalt+W` und `Strg+Umschalt+X` schließen in der Welt ebenfalls nur das Terminal: so beendet niemand aus
Versehen einen Agenten.

## Einstellungen

Alles wirkt sofort und steht in `~/.config/herdr-app/data/clankshire/state/client.json`.

| Bereich | Inhalt |
|---|---|
| Tasten | jede Aktion umbelegen, zurücksetzen; Warnungen bei Tasten, die Claude Code, Herdr oder Hyprland brauchen |
| Sprache | English, Deutsch |
| Bewegung | Bewegungsart (frei, gleiten, einrasten, Raster), Ruheplatz, Hinsetzen nach |
| Darstellung | Vergrößerung (automatisch, 2, 3), Animationen (an, Pause wenn verborgen, aus), Standard-Thema, eigene Figur, Spielername, Startmenü |
| Welt | Tag und Nacht, Wetter (echt, zufällig, aus) mit Ort, Eigenleben, drei Filter-Vorlagen |
| Ton | Töne und Musik mit Lautstärke, Musik pausiert bei Terminal, Schrittgeräusche, Erinnerungston |

Tag und Nacht folgen der Uhr des Rechners (abends dunkler, nachts Nachtfassung der Karte und Lichtschein an Feuern
und Lampen). Wetter: „zufällig“ wechselt alle 20 bis 90 Minuten, „echt“ fragt höchstens alle 30 Minuten den freien
Dienst Open-Meteo (ohne Schlüssel) nach dem Wetter am eingetragenen Ort und fällt bei einem Fehler still auf
„zufällig“ zurück. Das gezeigte Wetter steht als Wort im Schild oben links; in Innenräumen gibt es kein Wetter und
keine Nacht. Beides wirkt sofort. Mit Eigenleben sitzen Figuren ohne Arbeit am Feuer, gehen umher, besuchen sich und
schlafen nachts; nach einer Pause warten die inzwischen fertigen Figuren am Tor. Töne kommen aus dem Theme und folgen
zusätzlich dem Ton-Schalter der App. Musik bringt Clankshire nicht mit: eigene Stücke trägst du im Theme ein
(Anleitung `content/themes/lager/music/LIESMICH.md`); sie läuft je nach Tageszeit und pausiert, solange ein echtes
Terminal offen ist (abschaltbar). „Animationen: aus“ bringt die Dauerlast auf etwa null (das Wetter steht
dann still).

## Mitspieler (freiwillig)

Bis zu vier Personen können in derselben Welt laufen. Den Zustand der Agenten liefert weiter Herdr; was Herdr nicht
teilt (Positionen, wer mit wem spricht, wer eine Abfrage zuerst beantwortet, `world.json`), verteilt der kleine Dienst
in `relay/` (nur Python-Standardbibliothek). Jeder Mitspieler trägt dazu in seiner `client.json` den Eintrag
`"relay": {"host": …, "port": …, "secret": …}` ein; ohne diesen Eintrag ist die Welt rein lokal. Andere Spieler
erscheinen mit Namensschild, ein „abwesend“ zeigt, wer gerade in der klassischen Ansicht ist, und eine Antwort kommt
nie doppelt beim Agenten an. Die bequeme Einrichtung (`tools/clankshire remote …`) folgt in einer späteren Version.

## Themes

Alles Sichtbare kommt aus einem Theme: mitgeliefert sind `lager` (Feldlager, Standard), `buero` (Start-up-Loft) und
`platzhalter` (zum Entwickeln). Das Theme je Projekt wählst du in der Projektliste (`P`, dann `U`), das Standard-Theme
in den Einstellungen (Darstellung). Ein eigenes Theme baust du ohne Code-Änderung: [themes.md](themes.md).

## Zeichen in der Welt

| Zeichen | Bedeutung |
|---|---|
| `!` über einer Figur | braucht dich (Erlaubnis oder Anmeldung) |
| `?` | hat eine Frage |
| `✓` | fertig, noch nicht angesehen |
| `×` | hat ein Problem |
| abgedunkelte Figur | passt nicht zum aktiven Filter |
| `→ 4` oben links | Weg zur gewählten Figur, 4 Kacheln |
| unten rechts | arbeiten · warten · fertig über alle Projekte |
| `⚠ 2 Fehler` | technische Fehler; die Hilfe (Seite „Über“) listet sie |

## Fehlersuche

| Was | Abhilfe |
|---|---|
| Tasten bewegen die Figur nicht mehr | `Strg+Leertaste` (Notfall-Akkord) |
| `Strg+Esc` tut nichts | `tools/clankshire keys status --real`; ohne Akkorde öffnet `herdr-app do layout.switch '{"name":"clankshire"}'` die Welt |
| ein Band oben in der Welt meldet ein Problem | es sagt, was fehlt und was zu tun ist; die Hilfe (`H`, Seite „Über“) listet alle Probleme |
| statt der Welt eine Textseite „Die Welt kann nicht starten“ | die Inhalte fehlen oder sind kaputt: `tools/clankshire build`, `tools/clankshire install --real`, dann `Strg+Esc` zweimal. Auf der Seite gehen `H` (Hilfe) und `Enter` (klassische Ansicht) |
| `client.json` kaputt | die Welt startet mit Standardwerten und legt deine Datei als `client.json.broken` daneben |
| Figuren gehen nie zur Schmiede | der Hook fehlt in dieser Claude-Sitzung: `tools/clankshire hooks status` |
| sonst | `tools/clankshire doctor --real`: eine Zeile je Punkt (Werkzeuge, App-Version, Mod, Layout, Build, Schriften, Tasten, Hook, `client.json`, Build aktuell), Rückgabe 1 bei Fehlern; `herdr-app status` zeigt Mod-Fehler |

## Deinstallation

```sh
tools/clankshire keys uninstall --real        # Akkorde aus keys.json entfernen (fremde Einträge bleiben)
tools/clankshire hooks uninstall --real       # nur, wenn der Hook global eingetragen war
rm -r ~/.config/herdr-app/mods/clankshire ~/.config/herdr-app/data/clankshire
rm ~/.config/herdr-app/layouts/clankshire.json ~/.local/bin/clankshire
rm -r ~/.config/herdr-app/clankshire-backup   # die Sicherungen der Installation, wenn du sie nicht mehr brauchst
rm -r ~/.local/state/clankshire               # Verlauf und Ereignisse des Hooks (oder dein $CLANKSHIRE_STATE_DIR)
```
