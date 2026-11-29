# W2 Feinschliff nach G3 (2026-11-13)

**Modell:** Opus · **Braucht:** W1 · **Instanz:** `INST=w2` (Arbeitsbereich 10: `WS=10`) · **Issue:** #65

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Der Nutzer spielt G3 mit dem Stand nach W1 und will
**erst eine spielbare Version, nichts Neues** (kein Mehrspieler, keine neuen Funktionen). W2 räumt offene Kleinigkeiten
auf, die Tests oder die Bedienung stören.

## Was zu bauen ist
1. **Test-Instanzen ohne Update-Toast.** herdr-app zeigt unten rechts den eigenen Toast „herdr-core 0.1.21 is ready ·
   Open Updates“ (Core-Update, `https://releases.herdr.dev/core/latest.json`). Sein Schatten ändert Pixel, darum
   scheitern `test_pixel.py::test_pixel_probe` (N = 3) und `test_dialog.py::test_dialog_pixel_factor` auch auf main.
   Lösung in `tools/dev.sh` und/oder `tools/e2e.py`: Instanzen, die die Tests starten, suchen keine Updates (die App
   kennt die Umgebungsvariable `HERDR_RELEASES_URL`, Vorgabe `https://releases.herdr.dev`; prüfe, ob eine
   unerreichbare Adresse wie `http://127.0.0.1:9` den Toast verhindert, auch wenn die Instanz-Home schon einen
   Stand „ready“ kennt; sonst einen anderen Weg finden und belegen). **Die Instanz des Nutzers (`INST=g2`) bleibt
   unverändert**, ebenso das echte Home und `~/.local`. Danach sind beide Pixel-Tests grün. In `plan/facts/` einen
   kurzen geprüften Fakt ablegen (neue Datei `plan/facts/W2-update-toast.md`: was den Toast auslöst, wie er
   abgestellt wird, Beleg).
2. **Hinweiszeile der Meldungen nennt beide Tasten.** `mod/clankshire/src/ui/notices.js` (um Zeile 87) zeigt nur die
   erste Taste je Aktion („1 Yes“). Seit K1 gibt es je Aktion zwei (`1`/`Z`, `2`/`U`, `3`/`I`): zeige bis zu zwei,
   „1/Z Yes · 2/U No · 3/I Terminal“ (bei geänderter Belegung aus dem Menü die tatsächlichen Tasten). Spec 04 §1
   bzw. der Abschnitt der Meldungen nachziehen; e2e-Test.
3. **Terminal-Leiste ohne fest verdrahtete Taste.** `mod/clankshire/src/ui/termbar.js` Zeile 142 schreibt
   `keyName("ctrl-q")` fest. Die Taste kommt aus der tatsächlichen Belegung (Akkord „Terminal schließen“ aus
   `keys/clankshire.json` bzw. dem Tastenmenü, wie die anderen Hinweise); e2e-Test mit geänderter Belegung.
4. **Wackeliger Test `test_start.py::test_start_after_launch`.** Die Leistungsgrenze (`draws_per_s <= 0.5` bei
   offenem Startmenü u. a.) schlägt gelegentlich fehl. Ursache finden (Messfenster, Animationstakt nach dem Start,
   Last durch andere Prozesse) und den Test robust machen, **ohne die Grenze aus Spec 02 §13 aufzuweichen** (z. B.
   erst messen, wenn der Start-Takt sicher steht; Messung wiederholen und das Minimum nehmen ist nur erlaubt, wenn
   die Spec das hergibt). Belege mit mehreren Läufen.

## Lies zuerst
- `tools/dev.sh` (start, envs), `tools/e2e.py` (Start der Instanz, `fresh`), `plan/specs/02-engine.md` §13,
  `plan/specs/04-bedienung.md` §1 (Tasten) und den Abschnitt zu den Meldungen, `mod/clankshire/src/ui/notices.js`,
  `mod/clankshire/src/ui/termbar.js`, `tests/e2e/test_start.py`, `tests/e2e/test_notice.py`, `tests/e2e/test_terminal.py`.

## Dir gehören
`tools/dev.sh` (nur die Update-Umgebung für Test-Instanzen), `tools/e2e.py`, `mod/clankshire/src/ui/notices.js`,
`mod/clankshire/src/ui/termbar.js`, `mod/clankshire/src/strings/en.js` und `de.js` (falls nötig), `plan/specs/04-bedienung.md`
(betroffene Zeilen), `plan/facts/W2-update-toast.md` (neu), `tests/e2e/test_start.py`, `tests/e2e/test_notice.py`,
`tests/e2e/test_terminal.py`, neue Tests.

## Abnahme
- `node --test tests/unit/`, `python3 -m unittest discover -s tests/tools`, `tools/clankshire validate`, `tools/clankshire build` grün.
- App-Tests hinter der Sperre: `test_pixel test_dialog test_notice test_terminal test_start`, dann die ganze Suite
  (ohne FOCUS: Tests mit echten gehaltenen Tasten überspringen sich).
