# S1 Prüfen: Zeichnen und Leistung

**Modell:** Opus · **Braucht:** P0 · **Instanz:** `INST=s1` · **Gleichzeitig erlaubt mit:** S3 (nicht mit S2)

## Auftrag
Ein Recherche-Bericht hat aus dem Quelltext der Herdr-App abgeleitet, wie ein Mod eine Pixel-Welt zeichnen kann.
Nichts davon wurde je am laufenden Programm ausprobiert. Du probierst es aus und lieferst geprüfte Fakten mit
Messwerten und eine klare Empfehlung je Technik. Auf deinen Ergebnissen baut die ganze Engine auf: Ein falsches
„geht“ kostet später Tage. Miss, statt zu vermuten, und schreib auf, was du nicht klären konntest.

## Lies zuerst
- `research/tech-rendering.md` ganz (dein Fachgebiet). Die Abschnitte „Test in the spike“ und die Tabelle
  „What the hands-on spike must measure“ sind deine Aufgabenliste.
- `plan/specs/02-engine.md` §2, §4, §5, §6, §13 (was die Engine vorhat).
- `plan/FACTS.md` (installierte Version, Arbeitsbereich).
- Zum Nachschlagen per `grep`: `research/src/herdr-app/defaults/AGENTS.md`, `…/herdr.d.ts`,
  als Vorbild `research/src/world-of-codecraft/` und `research/src/herdr-app/defaults/mods/win98/`.

## Dir gehören
`spike/s1/` (Versuchs-Mods, Skripte, Testbilder, Messdateien) und `plan/facts/S1.md`.

## Was zu tun ist
Testmaterial selbst erzeugen mit `tools/px.py`: als Karte `drafts/v2/camp_own/terrain-demo.png`, als Figur ein
Sheet aus `tools/chibi_retro/chibi.py` (Aufruf laut `drafts/v2/BRIEF.md`, Abschnitt „Chibi generator contract“),
jeweils punktgenau auf 2x und 3x vergrößert. Dann die Fragen 1 bis 11 und 14 der Tabelle klären:
1. Sprite-Sheet über Clip-Fenster: richtiger Ausschnitt, kein Durchscheinen der Nachbarn, bei Zoom 1,0 und 1,2.
2. Schärfe bei Bildschirm-Skalierung 1,25: Bildschirmfoto gegen punktgenau vergrößerte Referenz, auch mitten in
   einer Bewegung. Ziel: null abweichende Pixel. Prüfung per Skript, nicht per Auge.
3. Bildschirm-Skalierung ermitteln: `hyprctl monitors -j` gegen Verhältnis Fotobreite zu Fensterbreite;
   Verhalten nach Zoom-Tasten und nach Verschieben auf einen anderen Monitor (falls vorhanden).
4. Kosten der Zielszene (1 Karte, 20 Figuren, 20 Schilder): Ruhe; gemeinsamer Zeitgeber mit 8, 10, 15, 30 Hz;
   20 animierte GIFs; 5 Läufer plus gleitende Kamera. Messung über die Datei aus `HERDR_APP_BENCH`.
5. Obergrenze: 100 und 300 Figuren.
6. Laufgefühl: Kachel für Kachel verkettete lineare Übergänge gegen einen langen, beim Loslassen umgelenkten
   Übergang. Kamera im Gleichschritt gegen federnd. Zittert die Figur um ein Gerätepixel?
7. Tiefensortierung während einer Bewegung: Geschwister umsortieren, die Bewegung muss weiterlaufen (`.id()`).
8. Kartengröße: ein Bild 4096 × 3072 gegen Kacheln zu 1024: Laden, Speicher, Ruckeln beim Schwenk.
9. „Bewegung reduzieren“ und inaktives Fenster: Was friert ein, was läuft weiter (Übergänge, Zeitgeber, GIFs)?
10. Bilder zur Laufzeit erzeugen (ImageMagick und reines JS) nach `data/<mod>/`: Erscheint eine geänderte Datei
    gleichen Namens ohne Neustart?
11. Pixelschrift aus `assets/fonts/` im Ordner `fonts/` des Mods: scharf bei `dp(8 × N)`? Schild als knappe
    Platte gegen mittig in breiter Fläche.
14. 50 Speicherungen hintereinander (Hot Reload) und Installation per Kopie gegen Symlink.
Zusätzlich für Spec 02 §4: Laufen ein Element in der Schild-Ebene und seine Figur in der Tiefen-Ebene bei
gleicher Dauer und Kurve pixelgenau im Gleichschritt? Und: Funktionieren Importe aus Unterordnern
(`./src/pure/x.js`) im Mod?

## Ergebnis: `plan/facts/S1.md`
- Tabelle: Nr · Frage · Ergebnis (bestätigt / widerlegt / anders) · Messwert oder Beleg (Datei in `spike/s1/`)
  · Folge für die Engine.
- Abschnitt „Empfehlung“ mit festen Werten: Weg A oder B für Figuren, Regel für N und Skalierungs-Ermittlung,
  Kachelgröße der Karte, Takt des Zeitgebers, Lauf-Technik, Kamera, Schild-Ebene oder Schild als Kind, was bei
  inaktivem Fenster zu tun ist, Kopie oder Symlink.
- Abschnitt „Ungeklärt“.
- Ein kleinster lauffähiger Beispiel-Mod `spike/s1/mods/renderlab/`, der die empfohlene Technik zeigt (Karte,
  eine animierte Figur, Kamera). Er dient Paket A3 als Vorlage.

## Abnahme
- `plan/facts/S1.md` beantwortet jede Nummer mit Ergebnis und Beleg.
- `INST=s1 tools/dev.sh install && INST=s1 tools/dev.sh layout renderlab` zeigt den Beispiel-Mod ohne Fehler in
  `tools/dev.sh status`.
- Das Pixelvergleichs-Skript liegt in `spike/s1/` und gibt für die empfohlene Technik 0 Abweichungen aus (oder
  der Bericht sagt klar, warum nicht, und was stattdessen gilt).

## Stolperfallen
- Messungen nur mit sichtbarem, aktivem Fenster (`FOCUS=1 tools/dev.sh start`). Sonst misst du Stillstand.
- Größen sind „Skript-Pixel“: Die App multipliziert mit dem Zoom, das Fenster mit der Skalierung.
- Ein Übergang muss schon im Render vor der Zieländerung erklärt sein, sonst springt das Element.
- Installiere nichts aus der Galerie. Fremde Mods nur lesen.
- Bilder nicht mit dem Lese-Werkzeug betrachten, außer ein Vergleich schlägt unerklärlich fehl.
