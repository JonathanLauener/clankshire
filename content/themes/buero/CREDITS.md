# Quellen: Theme `buero`

Zweites Theme: modernes Start-up-Loft. Erbt alles Übrige (Oberfläche, Schriften, Figuren des Lagers, Spielerfigur
`du`, Tag und Nacht) von `lager`.

## Karte `maps/buero/` (Start-up-Loft), 2026-11-13

- `maps/buero/` — selbst erzeugt. Boden, Wände, Fenster mit Stadtsilhouette, Teppiche, Kabel, Zettel, Schatten,
  Lichterkette und die Nachtfassung (`ground.png`, `night_ground.png`, `front.png`) prozedural mit eigenem Code
  (`drafts/maps/buero/loft/make_mockup.py`, `make_map.py`; Entwurf vom Nutzer freigegeben). Glaswände
  (`props/glass_*.png`) prozedural. Requisiten (`props/`): ComfyUI lokal, FLUX.2 klein 4B distilled (Black Forest
  Labs, Apache 2.0, https://huggingface.co/black-forest-labs) + LoRA pixel-art-sprite_flux2-klein-4b (Limbicnation,
  Apache 2.0, https://huggingface.co/Limbicnation/pixel-art-lora); Prompts und Seeds in
  `drafts/maps/buero/loft/props/raw/*.json`, nachbearbeitet mit `tools/pixelize.py` (`tools/prop_batch.py`).
  Dialog-Hintergründe (`dlg_*.png`): FLUX.2 klein 4B distilled ohne LoRA, Prompts in
  `drafts/maps/buero/loft/backgrounds/raw/*.json` (`tools/bg_batch.py`). Lizenz: eigen.

## Figuren `characters/maya/`, `characters/jade/`, `characters/nina/`, `characters/noah/`, `characters/ethan/`, 2026-11-12/13

- `characters/maya/`, `characters/jade/`, `characters/nina/`, `characters/noah/`, `characters/ethan/` — selbst
  erzeugt, eigene Entwürfe. Nahansichten (`closeup/neutral.png`): ComfyUI lokal, FLUX.2 klein 4B distilled (Black
  Forest Labs, Apache 2.0), ein Original im Stil der Lager-Nahansichten plus höchstens eine Outfit-Bearbeitung,
  freigestellt mit `tools/closeup_alpha.py`; `closeup/talking.png` = nur der Mund aus einer Ausdrucks-Bearbeitung
  in die neutrale Nahansicht kopiert (`drafts/cast/talk_batch.py`). Laufblätter (`sheet.png`): Chibi mit LoRA
  pixel-art-sprite_flux2-klein-4b (Limbicnation, Apache 2.0), Laufblatt mit FLUX.2 klein 4B base + LoRA
  pixel-4walk-small (Apache 2.0), nachbearbeitet mit `tools/pixelize.py` (`tools/figure_batch.py`). Karten, Prompts
  und Seeds in `drafts/cast/cards5/` und `drafts/cast/out5/<id>/raw/*.json`. Personas und Sätze selbst geschrieben.
  Lizenz: eigen.
