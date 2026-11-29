# A1 Inhalte und Build

**Modell:** Sonnet · **Braucht:** G1 · **Instanz:** `INST=a1` (nur für `install`) · **Gleichzeitig erlaubt mit:** A2

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Der Nutzer will später jeden beliebigen
Zeichenstil einsetzen können, ohne dass sich Code ändert. Du baust dafür das Fundament: das Paketformat für
Figuren, Karten und Themen, das Werkzeug `tools/clankshire`, das diese Pakete prüft und in die Laufzeitform backt,
und die Entwicklungs-Inhalte (eine Platzhalter-Figur, ein Lager, eine Testkarte). Der Maßstab für Erfolg: Eine
Figur mit einem einzigen Bild und ein Sheet in fremder Anordnung lassen sich ohne Codeänderung einsetzen.

## Lies zuerst
- `plan/specs/01-inhalte.md` ganz. Das ist dein Vertrag.
- `plan/FACTS.md` (Stufen N, Kachelgröße, ob Einzelbilder je Frame nötig sind, Kopie oder Symlink).
- `tools/px.py` (Bildbibliothek ohne Abhängigkeiten: laden, speichern, vergrößern, spiegeln, einfärben).
- `drafts/v2/BRIEF.md` Abschnitte „Chibi generator contract“ und „Prop contract“.
- `tools/chibi_retro/chibi.py` nur die Schnittstelle (`CAST`, `ANIMS`, `render`), `tools/camp_own/terrain.py` und
  `props.py` nur so weit, wie du sie zum Zusammensetzen der Karte brauchst.

## Dir gehören
`tools/clankshire`, `tools/clankshirelib/`, `tools/spritemakers/`, `tools/proplibs/`, `content/` (außer `_referenzen/`),
`tests/tools/`, `docs/inhalte.md`. `tools/chibi_retro` und `tools/camp_own` darfst du in die neuen Ordner
verschieben. `tools/px.py` nur ergänzen, nichts Bestehendes ändern.

## Was zu bauen ist
1. **`tools/clankshire`** mit automatisch gefundenen Unterbefehlen (Spec 01 §8). Von dir: `validate`, `build`,
   `install`, `preview`, `doctor`. Gemeinsame Bausteine in `tools/clankshirelib/`: `formats.py` (Laden, Prüfen,
   Auflösen von Kurzform, `cells`, `frames_dir`, `preset`, `mirror`, `use`), `bake.py` (Vergrößern, kanonisches
   Sheet, Karten-Kacheln, Nachtfassung, Lichtschein, Minikarte, Hash-Namen), `manifest.py`.
2. **Prüfregeln** vollständig nach Spec 01 §9, mit verständlichen deutschen Meldungen samt Datei und Feld.
3. **Build** nach Spec 01 §7. Gleiche Eingabe erzeugt byte-gleiche Ausgabe. Unveränderte Pakete werden nicht neu
   gebacken (Hash-Vergleich).
4. **`install`**: kopiert `mod/`, `layouts/`, `build/` in ein App-Home, kopiert Schriften des Themas nach
   `mods/clankshire/fonts/`, löscht verwaiste Dateien alter Builds. Das echte `~/.config/herdr-app` nur mit `--real`.
   Danach `tools/dev.sh install` auf `tools/clankshire install --home "$HERDR_APP_HOME"` umstellen (einzige erlaubte
   Änderung an `tools/dev.sh`).
5. **`preview`**: PNG einer Figur (alle Slots, alle Richtungen, beschriftet) und einer Karte (Boden, Props,
   Vordergrund, wahlweise Nacht, wahlweise Figuren an den Arbeitsplätzen, Kollision halb durchsichtig mit
   `--collision`). Für Menschen gedacht; Agenten prüfen über `validate`.
6. **Spritemaker `retro`** (Spec 01 §11): `tools/spritemakers/retro/make.py` umschließt den vorhandenen
   Generator, schreibt `sheet.png` und gibt das `sprite`-Objekt aus. `LOOK.md` listet die Felder.
7. **Requisiten-Bibliothek `camp`**: `tools/proplibs/camp/` aus `tools/camp_own/`, Schnittstelle unverändert.
8. **Entwicklungs-Inhalte** nach Spec 01 §10: `platzhalter`, sechs Figuren ohne Sprite mit `persona.md`,
   Karten `lager` (mit zwei Innenräumen) und `testfeld`, Thema `lager`. Die Karte `lager` entsteht durch ein
   Skript `content/maps/lager/make.py` aus der Bibliothek `camp`; Kollision aus den Grundflächen der Requisiten.
   Schriften aus `assets/fonts/` ins Thema kopieren.
9. **Anleitung `docs/inhalte.md`** (Deutsch, für den Nutzer, höchstens 150 Zeilen): eigene Figur einsetzen
   (drei Wege: Raster mit Zuordnung, Einzelbilder, Voreinstellung), eigene Karte einsetzen, was die Ersatzketten
   tun, wie man prüft und baut, wie die Vorschau geht (`imv`-Befehl).

## Abnahme
- `python3 -m unittest discover -s tests/tools` grün. Pflichtfälle: Kurzform, `cells`, `frames_dir`,
  `preset rpgmaker`, `mirror`, `use`, Figur mit genau einem Bild (alle Slots lösen sich über die Ersatzkette
  auf), fremdes Raster mit `offset` und `gap`, Zellgröße 48 × 64, jede Prüfregel mit einem Negativfall,
  unerreichbarer Arbeitsplatz, Karte ohne `front`, byte-gleicher zweiter Build.
- `tools/clankshire validate` ohne Fehler. `tools/clankshire build` erzeugt `build/manifest.json` in der Form aus Spec 01 §7.
- `tools/clankshire preview map lager -o /tmp/lager.png --figures` und `preview character platzhalter -o /tmp/p.png`
  erzeugen Bilder.
- `INST=a1 tools/dev.sh install` legt die Dateien unter `.dev/a1/home/data/clankshire/build/` ab.
- Im Code von `tools/clankshirelib/` kommt keine feste Zellgröße, kein fester Slot-Name außer denen aus Spec 01 §3
  und kein Figurenname vor (`grep` als Beleg).

## Stolperfallen
- Keine Stil-Arbeit: Grafik nicht verbessern, nur vorhandene Bausteine zusammensetzen.
- Das Sheet einer Figur mit `use` wird nur einmal gebacken; das Manifest verweist darauf.
- Nachtfassung nicht mit Schwarz abdunkeln, sondern mit der Farbe des Themas multiplizieren.
- Koordinaten im Manifest sind Zeichenpixel, nie vergrößerte Pixel.
- Bilder nicht betrachten. Prüfe Größen, Hashes und Pixelwerte per Test.
