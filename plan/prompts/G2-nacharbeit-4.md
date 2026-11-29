# G2 Nacharbeit 4: Kamera geht beim Halt zurück

**Modell:** Opus · **Braucht:** T1 · **Instanz:** `INST=g2r4` (Arbeitsbereich 10: `WS=10`)

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Der Nutzer hat bei G2 verlangt: jede Taste wirkt
sofort, kein Einrasten, die Figur bleibt beim Loslassen dort stehen, wo sie gezeichnet ist (Bewegungsart `free`,
Spec 02 §6, `plan/FACTS.md` „Bewegungsarten“). Die Kamera darf beim Halt nie zurückgehen. Ein Test zeigt, dass sie
es manchmal doch tut. Finde die Ursache und behebe sie.

## Beleg
`tests/e2e/test_walk_modes.py::test_walk_mash_reaction`, Bewegungsart `free`, erster Stoß, `check_stop`:

    free burst 0: drawn 0.00 px (figure) / 1.26 px (camera) past the rest point (way [-363.53, 1.86];
    renders [(-102, 403.53, 828.5, [0, 575.27]), (15, 386.8, 828.59, [0, 575.26]), (31, 386, 829, [0, 574])])

(Zeit ab Loslassen in ms, Figur x, y, Kamera [x, y].) Die Kamera steht auf der y-Achse bei 575,27, fast am Ende des
kleinen Querwegs des Wegstücks (1,86 px), während die Figur dort erst bei 828,5 bis 828,59 gezeichnet ist; in Ruhe
steht die Kamera bei 574. Figur und Kamera laufen auf der Nebenachse also nicht im Gleichschritt.

- In der ganzen Suite (nach `test_walk_door_no_flyin`, 203 s in derselben App) zweimal von zwei Läufen rot, bei der
  Abnahme von I1 einmal von zwei. Allein (nur dieser Test) sechsmal von sechs grün. Es hängt also an Zeitablauf oder
  Zustand, nicht an T1.

## Lies zuerst
- `plan/specs/02-engine.md` §6, `plan/FACTS.md` (Bewegungsarten, Sprünge mit Dauer 0).
- `mod/clankshire/src/camera.js` (Kopfkommentar), `src/player.js` (Halt in `free`, `drawnAt`), `src/ui/figure.js`
  (`trackMotion`, `sampleMotion`), `src/pure/freemove.js`, `tests/e2e/test_walk_modes.py` (`check_stop`, `mash_events`).

## Dir gehören
`mod/clankshire/src/camera.js`, `src/player.js`, `src/ui/figure.js`, `src/ui/world.js` (nur falls nötig),
`src/pure/freemove.js`, `tests/e2e/test_walk_modes.py`, `tests/e2e/test_walk_camera*.py` (neu), `tests/unit/`
(nur Tests zu diesen Modulen).

## Was zu tun ist
1. **Nachstellen:** einen Test, der den Fehler zuverlässig zeigt (zum Beispiel ein Wegstück mit kleinem Querweg nach
   einer Wende, Halt kurz nach dem Start, viele Wiederholungen oder gezielte Zeitpunkte über `debug:`-Befehle). Er
   muss vor der Behebung rot sein; das gehört in den Bericht.
2. **Ursache finden und beheben**, nicht das Symptom: Figur und Kamera folgen auf beiden Achsen demselben gezeichneten
   Weg mit derselben Zeit. Ein Halt legt den Ruheplatz so, dass weder Figur noch Kamera zurückgezeichnet werden.
3. Prüfungen in `check_stop` und den übrigen Tests **nicht lockern**.
4. Nichts an Reaktionszeit, Wandgleiten, Hingleiten zur Kachel und Sitzen verschlechtern.

## Abnahme
- Neuer Test vor der Behebung rot, danach grün; `WS=10 INST=g2r4 python3 tools/e2e.py walk` grün.
- `test_walk_mash_reaction` zwanzigmal hintereinander grün, auch direkt nach `test_walk_door_no_flyin` in derselben
  App (eigenes Hilfsskript unter `.dev/g2r4/`).
- Die ganze Suite zweimal hintereinander grün; `node --test tests/unit/` und
  `python3 -m unittest discover -s tests/tools` grün.

## Stolperfallen
- GPUI animiert von dort, wo eine Ebene gerade gezeichnet ist; ein gleiches Ziel in einem neuen Render startet keine
  neue Transition, ein Ziel gleich dem Start einer laufenden Transition kürzt sie ab (Kopfkommentar `camera.js`).
- Kein Zeitgeber je Kachel, kein Render in einer Schleife.
- Fremde Dateien im Arbeitsbaum (Bildgenerator-Werkzeuge einer anderen Sitzung) nicht anfassen.
