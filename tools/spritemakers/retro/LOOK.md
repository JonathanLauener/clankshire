# Spritemaker `retro`

Blockige Retro-Figuren (flache Farben, harte dunkle Kontur, 32 x 48 Zeichenpixel, Füße bei [16, 46]).
Aufruf: `python3 tools/spritemakers/retro/make.py --look look.json --out content/characters/<id>`
schreibt `sheet.png` und gibt das `sprite`-Objekt (Spec 01 §2) als JSON aus. Die Seitenansicht rechts wird beim
Build aus links gespiegelt.

Verstandene Felder der `look.json` (alle optional, unbekannte werden ignoriert):

| Feld | Werte |
|---|---|
| `skin` | `light`, `tan`, `olive`, `brown`, `dark` oder `#rrggbb` |
| `build` | `slim`, `normal`, `broad`, `stocky` |
| `hair_style` | `bald`, `balding`, `buzz`, `short`, `parted`, `messy`, `spiky`, `bob`, `long`, `ponytail`, `braid`, `curly` |
| `hair_color` | `black`, `dark_brown`, `chestnut`, `brown`, `red`, `blond`, `grey`, `white` oder `#rrggbb` |
| `facial_hair` | `none`, `stubble`, `moustache`, `short_beard`, `full_beard` |
| `glasses` | `none`, `round`, `rect`, `sun` |
| `eye_color` | Farbe oder `null` |
| `top` | `tshirt`, `shirt`, `hoodie`, `tunic`, `robe`, `plate`, `leather_apron`, `vest` |
| `top_color`, `bottom_color`, `shoes_color` | Farbname (`steel`, `iron`, `blood`, `denim`) oder `#rrggbb` |
| `bottom` | `trousers`, `shorts`, `skirt`, `armor_legs` |
| `cape` | Farbe oder `null` |
| `hood` | `true` / `false` |
| `hat` | `none`, `cap`, `straw`, `helmet` |
| `satchel` | `true` / `false` |
| `notes` | freier Text, wird nicht ausgewertet |

Erzeugte Slots: `idle`, `walk`, `work`, `work.forge`, `work.table`, `sit`, `need`, `wonder`, `cheer`.
