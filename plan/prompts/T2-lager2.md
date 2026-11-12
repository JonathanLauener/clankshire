# T2 Theme `lager`: Karte `lager2` und die neuen Figuren

**Modell:** Opus · **Braucht:** T1 · **Instanz:** `INST=t2` (`WS=10`) · **Issue:** #41

## Auftrag
Die Bildgenerator-Sitzung (deep-0c) hat für das Theme `lager` eine neue Karte und zwölf Frauenfiguren im neuen Stil
fertig erzeugt; der Nutzer hat sie am 2026-11-11 freigegeben und will sie direkt im Theme haben. Übernimm sie aus
`drafts/` nach `content/themes/lager/`, ohne Code zu ändern und ohne Stil-Entscheidungen: Bilder werden kopiert, nicht
bearbeitet. Die sieben Männer (bruno, till, gerold, jun, kofi, lars, rafael) kommen später; dafür bleibt der Weg offen.

`drafts/` liegt nur im Hauptbaum: `/home/deep/herdr-castle/drafts/` (nur lesen, nichts dort ändern). Der Skill
`castle-theme` liegt unversioniert unter `/home/deep/herdr-castle/.claude/skills/castle-theme/` (nur lesen):
`SKILL.md`, `reference.md` (§3 Figur, §5 Nahansicht, §7 Besetzung, §8 Persona, §9 Karte, §10 Dialog-Hintergründe,
§16 CREDITS), `checklist.md`.

**Nachtrag (20:45):** Rollen, CREDITS-Quellen und der Stand der Transparenz stehen in
`/home/deep/herdr-castle/.dev/coord.md` (Eintrag „Orchestrator für T2“); sie gehen dieser Datei vor.

## Lies zuerst
- Spec 01 §0–§3, §7 (Nahansicht-Formen, Slots `dialog.idle` und die vorgemerkten Gefühle, gemeinsamer Faktor #39),
  §9 (Karte). `docs/themes.md`. Die oben genannten Abschnitte des Skills.
- `content/themes/lager/theme.json`, `characters/edda/`, `characters/mira/`, `maps/lager/map.json`, `CREDITS.md`.

## Dir gehören
`content/themes/lager/**` (neu: `maps/lager2/`, `characters/<neue Figur>/`; geändert: `theme.json` `cast`,
`characters/edda/`, `characters/mira/`, `CREDITS.md`), `tests/e2e/test_theme_lager2.py` (neu),
in `docs/themes.md` höchstens ein Satz, falls die Anleitung etwas Neues braucht. Nicht `tools/`, nicht `mod/`.

## Was zu tun ist
1. **Karte:** `drafts/maps/lager2/map/` als `content/themes/lager/maps/lager2/` übernehmen (map.json, ground.png,
   front.png, props/, dlg_*.png, interiors/ mit allen 22 Innenräumen). Kartenname `lager2`, Tür-Ziele
   `lager2/<iid>` bleiben. Nimm den Stand, den du beim Kopieren vorfindest (die Karte wurde gerade neu gebaut).
   `make_map.py` und Rohdaten gehören nicht ins Theme.
   - Die **Standardkarte bleibt `lager`** (`map_template`, Tests anderer Pakete hängen an ihren Koordinaten).
     `lager2` ist eine weitere Karte des Themes, erreichbar per Teleport (`debug:tp:<x>,<y>,lager2` oder wie
     `debug.js` es vorsieht) und über `world.json`.
   - `residents` und `homes` von `lager2`: nur Figuren, die das Theme hat (die übernommenen Frauen und die
     vorhandenen bruno und till), in der Reihenfolge der Vorlage. Die Häuser der fehlenden Männer bleiben in einer
     Liste im Bericht, damit sie später nur eingetragen werden.
2. **Frauen:** edda, freya, henrike, ilse, kaja, liv, mei, mira, nadia, ottilie, runa, selma aus
   `drafts/cast/out4/<id>/`.
   - `sheet.png` (128 × 128, Zellen 32 × 32, Zeilen down/left/right/up, Spalten 0–2 Laufen, 3 Extra) als Sprite
     nach reference.md §3/§4; was fehlt (Arbeits-Posen, sit, cheer), fällt nach der Ersatzkette zurück.
   - Nahansicht in der Form „ein Bild je Slot“: `dialog.idle` = `closeup/neutral.png`, dazu `dialog.<gefühl>` für
     alle 26 Gefühle (Spec 01 §7 hat sie vorgemerkt). **Nur Figuren, deren Transparenz fertig ist**
     (`drafts/cast/out4/<id>/overview_alpha.png` existiert und `closeup/neutral.png` hat einen Alphakanal mit
     transparenten Pixeln; prüfe es mit `magick`, nicht durch Ansehen). Prüfe das kurz vor deinem Bericht noch
     einmal und nimm jede inzwischen fertige Figur mit. Figuren ohne fertige Transparenz bekommen character.json und
     Sprite, aber noch keine Nahansicht; nenne sie im Bericht.
   - edda und mira gibt es schon: Name, Rolle, Persona und Sätze bleiben, nur Sprite und Nahansicht werden ersetzt
     (alte Platzhalter-Nahansicht entfernen, CREDITS anpassen).
   - Die zehn neuen Figuren brauchen Name (aus der Karte `drafts/cast/cards4/<id>.json`), Rolle EN/DE, `tag_color`,
     `persona.md` und `lines` (greeting, mindestens drei `ack`, je Sprache) nach reference.md §7/§8. Gibt es dafür
     keine Vorlage der Bildgenerator-Sitzung, schreibe kurze, neutrale Entwürfe passend zum Söldnerlager und zur
     sichtbaren Ausstattung im `chibi`-Feld der Karte (z. B. Tränke → Heilerin); nenne sie im Bericht als Entwurf
     für den Nutzer. Keine anzüglichen Texte.
   - `theme.json` `cast` um die neuen Figuren ergänzen (anselm, bruno, till bleiben). `leader` bleibt edda.
3. **CREDITS:** Für die Karte den Text aus `drafts/maps/lager2/map/CREDITS-teil.md`, falls vorhanden; für die
   Figuren Herkunft, Werkzeug und Modell nach reference.md §16 (lokales ComfyUI, FLUX.2 klein 4B, Pixel-Art-LoRA,
   `tools/pixelize.py`, `tools/closeup_alpha.py`; die Namen der LoRAs aus `drafts/cast/*.log` oder den
   Werkzeugen). Was du nicht belegen kannst, nicht erfinden: als offene Frage nennen.
4. **Prüfen:** `tools/castle validate` ohne Fehler, `tools/castle build`; nenne die Größe von `build/` vorher und
   nachher (Spec 01 §7, Frage aus #39). `tools/castle preview map lager2 --collision --areas` erzeugt eine Vorschau
   (nur Zahlen prüfen, kein Bild nötig).
5. **e2e-Test `tests/e2e/test_theme_lager2.py`:** Teleport auf `lager2` und in zwei Innenräume (durch eine Tür):
   keine Mod-Fehler, Karte und Requisiten gezeichnet (Dump), die übernommenen Figuren stehen an ihren Häusern, sobald
   ein Space besteht (falls die Bewohner-Regel von B1 noch nicht im Stand ist: nur prüfen, dass die Karte lädt);
   Leistung auf `lager2` (Spieler läuft) nach Spec 02 §13. Ein Theme-Wechsel und die Rückkehr auf `lager` bleiben
   ohne Fehler.

## Abnahme
- `tools/castle validate` ohne Fehler; `tools/castle build` ok; Größe von `build/` im Bericht.
- `WS=10 INST=t2 FOCUS=1 python3 tools/e2e.py theme` grün (darin der neue Test), danach die ganze Suite zweimal
  grün; `node --test tests/unit/` und `python3 -m unittest discover -s tests/tools` grün.
- Im Bericht: welche Figuren eine Nahansicht haben, welche noch warten; die Liste der fehlenden Männer-Häuser.

## Stolperfallen
- Bilder nie verändern (kein Skalieren, kein Nachfärben); nur kopieren. Dateinamen nach reference.md §1.
- Die Werkzeuge der Bildgenerator-Sitzung (`tools/comfy*.py`, `pixelize.py`, `closeup_alpha.py`, …) und `drafts/`
  nicht anfassen und nicht ins Theme kopieren.
