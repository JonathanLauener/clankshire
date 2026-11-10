# Draft round v2: brief for all art agents

## What this is for
We are designing a walkable pixel-art world for the Herdr desktop app (a window that manages AI coding agents).
The user walks an avatar around a top-down map; every AI agent is a character on the map. Characters walk to
places that match what their agent is doing, carry a name tag, and jump around when they need the user.
First theme: a medieval mercenary camp at night ("1997 cel-anime dark fantasy" mood). Characters and maps must
be easy to add later: a character will be generated from a short description or a photo by an agent, so
**everything a character is made of must be a named, parameterised part.**

This round produces PNG drafts so the user can confirm the art direction. The user's decision:
**scenes richly detailed, characters as pixel-art chibis.**

## References (level of detail only, never copy)
- `refs/ref-scene-density.jpg`: how dense and detailed a scene should be: 32 px tiles, top-down 3/4 view, many
  distinct props, clean readable shapes, small details on every object.
- `refs/ref-chibi-detail.png`: how detailed a chibi figure should be (big head, big eyes, soft 2-3 tone shading).
- Measured target for our figures: about **22-26 px wide and 40-44 px tall**, head including hair about **half
  the height**, eyes about 2x3 to 3x4 px with a highlight pixel, 2-3 tones per material, 1 px dark outline.
- `refs/previous-draft-scene.png`: the previous draft of our camp (layout idea, name tags, toast). Its
  environment was placeholder art and its figures were not chibi. Beat it clearly.

**Originality is a hard rule.** Every character, emblem, logo and prop is an original design. Do not reproduce
or imitate characters, emblems or artwork from any existing game, anime, manga, film or the reference images
(no look-alikes built from a recognisable combination of hair, scars, outfit and weapon either).
Banners use a plain original mark (a simple tent or tower shape, a chevron), never an existing emblem.

## Shared conventions
- **Tile** 32x32 art px. On screen everything is shown at 2x (1920x1080 shows 30x17 tiles).
- **View** top-down 3/4 like the scene reference: we see the front of objects, things further up the screen are
  behind. Objects and figures are y-sorted by their ground contact point.
- **Light** comes from the top-left. Art is drawn in neutral daylight colours; night grading and light sources
  are applied later by the compositor, so do not bake darkness in.
- **Palette mood**: muted, slightly desaturated mid-tones, 3-4 tone ramps per material. Accents: blood red
  `#a10203` / `#c8161d`, bone `#eee8e6`, moonlight blue-grey `#a2b0ce`, parchment `#d9b98a`, torch `#ff9a2e`.
- **Outlines**: figures get a full 1 px dark outline (`#1a1620`, not pure black). Props use a darker shade of
  their own colour on the outside (selective outline), darkest at the bottom and right.
- **Figure frame**: 32 wide x 48 tall RGBA, feet centred at x=16 with the soles on row 46 (row 47 holds the
  outline). The same frame for every direction and animation, so frames can be swapped in place.
- **Code**: Python 3 standard library only, plus `tools/px.py` (read it first: `Img`, `col`, `shade`, `mix`,
  `from_ascii`, `sheet`, `text`, `Prop`). Import with `sys.path.insert(0, '/home/deep/herdr-castle/tools')`.
  Do not edit `px.py`; put extra helpers in your own folder. No pip, no network (unless your role says so).
- **Look at your work.** Save an upscaled preview (`img.scale(6).save(path)` for sprites, `scale(2)` or `3` for
  sheets) and open it with the Read tool. Judge it honestly against the references, fix what looks weak, and
  repeat. Plan for at least four look-and-fix rounds; the first version is never good enough.
- **Write only inside your own folders** (given in your task). Other agents work in parallel next to you.

## Demo cast (all original; every chibi attempt must render exactly these eight)
| key | who | look |
|---|---|---|
| `edda` | Hauptfrau, leader of the camp | woman, olive-bronze skin, dark brown high ponytail, steel plate armour, blood-red cape |
| `bruno` | smith | broad man, brown skin, bald, big black beard, leather apron over a brown tunic, bare forearms |
| `mira` | scout | slim woman, light skin, short messy red hair, green tunic, green hooded cloak (hood down) |
| `anselm` | scholar | old man, light skin, bald on top with grey side hair, grey beard, round glasses, purple robe |
| `till` | messenger | young man, tan skin, blond parted hair, plain tan tunic, satchel |
| `du` | the player | light skin, short chestnut hair, light-blue shirt, navy trousers |
| `vater` | example "made from a photo" | man about 60, a bit stocky, short grey hair, grey moustache, rectangular glasses, blue shirt, grey trousers |
| `bruder` | example "made from a photo" | man about 25, messy dark brown hair, stubble, red hoodie, jeans |

## Chibi generator contract (`tools/chibi_<x>/chibi.py`)
```python
DIRECTIONS = ('down', 'left', 'right', 'up')
ANIMS = {'idle': 2, 'walk': 4, 'hammer': 4, 'read': 2, 'sit': 1, 'jump': 4, 'cheer': 2, 'wonder': 2}  # name -> frames (minimum set)
CAST = {...}                         # the eight demo specs above, by key
def render(spec, anim='idle', direction='down', frame=0) -> px.Img   # 32x48 RGBA, feet at (16, 46)
def describe() -> dict               # every spec field with its allowed values and default
```
`idle` and `walk` must exist for all four directions. `hammer` at least left/right (swinging a smith's hammer).
`read` = standing and looking at something held (down, or left/right). `sit` = sitting on the ground or a log
(down). `jump` = the "I need you!" hop (down). `cheer` = arms up (down). `wonder` = head tilt / scratching head (down).

Spec fields every attempt must support (add more if you like):
`skin`, `build` (slim | normal | broad), `hair_style` (at least: bald, balding, buzz, short, parted, messy, spiky,
bob, long, ponytail, braid, curly), `hair_color`, `facial_hair` (none | stubble | moustache | short_beard |
full_beard), `glasses` (none | round | rect | sun), `eye_color`, `top` (tshirt | shirt | hoodie | tunic | robe |
plate | leather_apron | vest), `top_color`, `bottom` (trousers | shorts | skirt | armor_legs), `bottom_color`,
`shoes_color`, `cape` (colour or None), `hood` (bool), `satchel` (bool), `hat` (none | cap | straw | helmet).

Deliverables per chibi attempt, in `drafts/v2/chibi_<x>/`:
- `lineup.png`: the eight cast figures (idle, down) at 6x on `#4a6b4f`, labelled with their keys.
- `poses.png`: for `mira`: idle and walk in all four directions (all frames), then hammer, read, sit, jump,
  cheer, wonder (all frames), at 4x, labelled.
- `variety.png`: 24 clearly different people from random-ish specs at 4x (shows the range for "any person").
- `ingame.png`: the eight cast figures at 2x standing on a grass-green field with soft drop shadows
  (this is the real on-screen size: they must still read well here).
- `tools/chibi_<x>/NOTES.md`: how it works, how to add a hair style or garment, what is weak.

## Prop contract (environment roles)
A module exposes `PROPS: dict[str, px.Prop]`. A `Prop` has `img`, `anchor` (ground contact point in the image,
usually bottom centre), `footprint` (blocked tiles, `(0, 0)` = walk-through), optional `frames` (looping
animation), optional `light` `(dx, dy, radius_tiles, '#colour')` and `tags`. Names are lower_snake_case and
descriptive (`tent_small_tan`, `forge_furnace`, `crate_stack`), because an agent will later place props by name.
