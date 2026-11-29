# Eigene Musik für das Theme `lager`

Clankshire bringt keine Musik mit. Die Wiedergabelisten in `theme.json` sind leer, bis du eigene Stücke einträgst.
Lege nur Stücke ab, die du selbst gemacht hast oder frei verwenden darfst.

## So geht es
1. Lege die Dateien in diesen Ordner, z. B. `music/morgenlied.mp3` und `music/nachtwache.ogg`. Jedes Format, das
   `mpv` abspielt, geht (MP3, OGG, FLAC, WAV). Die Länge ist egal: Musik läuft in einem eigenen Abspieler, nicht über
   die Töne der App.
2. Trage sie in `content/themes/lager/theme.json` ein, Pfade relativ zum Theme-Ordner:
   ```json
   "music": { "day": ["music/morgenlied.mp3"], "night": ["music/nachtwache.ogg"], "volume": 0.4 }
   ```
   `day` spielt morgens, tagsüber und abends, `night` nachts (Stunden aus `daynight.hours`). Mehrere Stücke laufen
   der Reihe nach und dann von vorn. Eine leere Liste heißt: in dieser Tageszeit keine Musik. `volume` (0 bis 1) ist
   die Grundlautstärke des Themes; die Einstellung „Lautstärke Musik“ wird damit multipliziert.
3. Nenne jede Datei mit Herkunft und Lizenz in `content/themes/lager/CREDITS.md`
   (z. B. `| music/morgenlied.mp3 | selbst eingespielt | – | eigen |`). `tools/clankshire validate` warnt sonst.
4. `tools/clankshire build` und die Inhalte neu installieren (`tools/clankshire install`, siehe `docs/INSTALL.md`).

Musik einschalten („Musik“), „Lautstärke Musik“ und „Musik pausiert bei Terminal“: Pausenmenü → Einstellungen → Ton.
Ein abgeleitetes Theme (z. B. `buero`) erbt diese Listen; mit `"music": { "day": [], "night": [] }` schaltet es sie ab.
