# Clankshire

**Your AI coding agents as characters in a walkable pixel world.**

Clankshire is a mod for the [Herdr](https://herdr.dev) desktop app, a terminal multiplexer for coding agents such
as Claude Code. Instead of a wall of terminals you see a top-down pixel map. You walk around as your own character,
and every agent is a character too: it walks to the place that matches what it is doing, wears a name tag, and
waves when it needs you. Talk to it and you get quick answers, its last reply (with the optional hook) and, one
key further, the real terminal over the map.

[Deutsch](README.de.md)

| | |
|---|---|
| ![The world on the map lager2](docs/screenshots/world.png) | ![Dialog view with a character](docs/screenshots/dialog.png) |
| The world: agents walk to their work places | Talking to a character: last reply, quick answers, terminal |
| ![Notices top right](docs/screenshots/notices.png) | ![Settings menu](docs/screenshots/settings.png) |
| "Needs you" notices with quick answers | Settings: every key can be rebound |
| ![Start menu](docs/screenshots/start-menu.png) | |
| Start menu: continue, choose a project or map | |

## What works today

- **Walk the world.** Free movement with WASD or the arrow keys, a camera that follows you, doors and tents you can
  enter (interiors are small maps of their own).
- **Agents are characters.** Every agent terminal in Herdr gets a resident of the map. The status comes from Herdr
  (working, waiting for you, done, error). With the optional Claude Code hook the character also walks to a place
  per activity: writing code at the forge, reading and planning at the map table, tests at the training ground,
  web search at the lookout, idle at the camp fire (places of the bundled theme `lager`).
- **Name tags** like a gamertag: name, task and activity.
- **"Needs you" notices** top right when an agent waits for a permission or has a question. Simple yes/no prompts
  can be answered from the notice (`1` / `2`); otherwise jump there (`G`) or follow the waypoint (`R`).
- **Dialog view.** Talking to a character (`E`) shows a close-up, an input box and the options of the current
  prompt; with the activity hook also its last reply (paged, with the history of the session). `Ctrl+T` opens the
  real terminal over the map, `Ctrl+Q` closes it. Nothing is ever confirmed on its own.
- **Commands** (`O`): send a free character off with a task (it walks to the leader first, then to work), a "Troop"
  tab with everyone's state, a leader agent per project you can talk to, and "follow me".
- **Projects and travel** (`P` or a gate): every Herdr space is a project with its own map and theme; travel between
  them, create a new one (`N`), change its map or theme (`U`).
- **Overview, filter, quick search**: a mini map with every character and a list of every agent in every project
  (`M`), a filter by project, state, activity, character or text with three templates (`F`), and a fuzzy quick
  search (`-` or `/`) that jumps to a character.
- **Co-players** (optional): 2 to 4 people in one world through a small relay service (`relay/`), with names,
  "away" and answers that never collide.
- **Settings menu** (pause menu, `Esc`): rebind every key and chord (double bindings are refused or swapped),
  language, movement mode, rest behaviour, zoom, animations, your own character, filter templates. The switches for
  day and night, weather, life of the residents, sounds and music are already there and saved, and take effect once
  those parts are built.
- **Help** (`H`): the keys as they are bound now, what the signs mean, versions, and every problem in plain words.
- **Start menu** at the first start of the world: continue where you left off, choose a project or map, settings,
  or back to the classic Herdr view. `Ctrl+Esc` switches to the classic view and back at any time; the world keeps
  project, position and notices.
- **Robust**: missing or broken content, a missing map or character, a broken settings file, no `hc`, a core that
  does not answer: the world says what is wrong and what to do, and help and the classic view keep working.
- **English and German** interface, switchable at any time.
- **Themes.** Everything you see is a theme: maps, characters with close-ups and personas, dialog backgrounds, UI
  colours and fonts. The engine contains no art.

Planned, not built yet: day and night, weather, life of the residents, levels and a chronicle (`K`), sounds and
music, and the setup of a laptop as a second machine.

## Requirements

| Needed | Why | Check |
|---|---|---|
| Linux, tested on Hyprland | the display scale is read with `hyprctl`; other desktops fall back to a screenshot or a manual setting | `hyprctl version` |
| [Herdr desktop app](https://herdr.dev) 0.1.15 (`herdr-app`, with herdr-core `hc`) | Clankshire runs inside it | `herdr-app --version` |
| [Claude Code](https://claude.com/claude-code) | the agents; other agents Herdr knows show up too, without activities | `claude --version` |
| Python 3 (standard library only) | checks and builds the art | `python3 --version` |
| `jq` and `hc` in `PATH` | only for the optional activity hook | `jq --version` |

No npm, no pip, nothing to compile. macOS and Windows are untested.

## Install

```sh
git clone https://github.com/JonathanLauener/clankshire.git
cd clankshire
tools/clankshire build                      # checks the themes and bakes the art into build/ (a few minutes the first time)
tools/clankshire install --real --dry-run   # lists every file it would write, writes nothing
tools/clankshire install --real             # installs into ~/.config/herdr-app
tools/clankshire doctor --real              # checks the installation (reads only)
```

`install --real` first copies every existing file it would replace or remove to
`~/.config/herdr-app/clankshire-backup/<date>-<time>/`, then copies (never links) the mod, the layout, `build/` and the
fonts, enters the key chords into `~/.config/herdr-app/keys.json` (with a backup next to it; your own entries stay),
writes `~/.local/bin/clankshire` (a start script that runs `tools/clankshire`) and names the step for the hook. Nothing else outside
`~/.config/herdr-app` is touched. Running it again after `git pull` updates what changed. Without `--real` it
installs into a development instance under `.dev/` (see "Develop and test").

**Key chords.** `tools/clankshire keys install|uninstall|status [--real] [--dry-run]` enters or removes only Clankshire's
entries of [`keys/clankshire.json`](keys/clankshire.json) (sections `global`, `layout:clankshire` and `mod:clankshire`), with a
backup; running it twice changes nothing, and `uninstall` brings back the exact file while it is unchanged. They
give you:

| Chord | Action |
|---|---|
| `Ctrl+Esc` | switch between the world and the classic Herdr view |
| `Ctrl+Space` | give the keyboard back to the map |
| `Ctrl+Q` | close the terminal over the map |

Without the chords you can open the world with `herdr-app do layout.switch '{"name":"clankshire"}'`. The chords are
chosen so that terminal programs keep their keys: `Ctrl+Esc` sits in `global`, so it acts in every view, but no
terminal program needs it (`Ctrl+G` stays with Claude Code's "edit prompt in editor").

`tools/clankshire doctor` prints one line per point: tools, the app version (a newer app than the one recorded in
`plan/FACTS.md` warns), mod, layout, build, fonts, chords and hook of the installation, `client.json`, whether the
build matches `content/`, and the content itself; it returns 1 when something clankshire needs is missing. By default it
looks at the development instance under `.dev/`; `--real` checks `~/.config/herdr-app` (it only reads there).

### Activity hook (optional)

Without the hook characters already show working, waiting and done, and the dialog view offers quick answers and
the terminal. With it they also walk to a place per activity, and the dialog view shows the agent's last reply and
the history of the session. The hook is a small shell script (`hooks/clankshire-hook.sh`) that Claude Code runs on
every tool call; it writes labels to the agent's terminal in Herdr and never prints anything. For the history it
keeps every prompt and every whole reply on your machine under `~/.local/state/clankshire/` (details in
[SECURITY.md](SECURITY.md)).

```sh
tools/clankshire hooks install                     # writes hooks/settings.clankshire.json in this folder
claude --settings /path/to/clankshire/hooks/settings.clankshire.json   # start agents with it, inside Herdr
tools/clankshire hooks status                      # where the hook is registered
tools/clankshire hooks uninstall                   # removes exactly its own entries
```

To use it in every Claude Code session, `tools/clankshire hooks install --real` registers it in
`~/.claude/settings.json` (with a timestamped backup first); `tools/clankshire hooks uninstall --real` removes it again.
Details: [`docs/hook.md`](docs/hook.md) (German) and [SECURITY.md](SECURITY.md).

More on installing, updating and removing: [docs/INSTALL.md](docs/INSTALL.md). How the mod plugs into Herdr:
[docs/HERDR-INTEGRATION.md](docs/HERDR-INTEGRATION.md).

## Controls

| Key | Action |
|---|---|
| `W` `A` `S` `D` or arrow keys | walk |
| `Shift` (hold) | run |
| `E` or `Enter` | talk to a character, use doors, signs and gates |
| `T` | terminal of the nearest character |
| `C` | open a shell of your own |
| `1` / `2` / `3` or `Z` / `U` / `I` | answer the current notice (first option, second option, open the terminal) |
| `N` | cycle through notices |
| `G` | jump to the most urgent notice |
| `R` | show the way to the notice |
| `X` | mark the notice as read |
| `M` | overview map |
| `F` | filter |
| `-` or `/` | quick search |
| `O` | commands (send a character off) |
| `P` | projects (in the list: `N` new project, `U` map or theme) |
| `H` | help (keys, signs, versions and problems) |
| `Esc` | back, pause menu (settings, help, classic view) |
| `Ctrl+Esc` | classic Herdr view and back (anywhere) |
| `Ctrl+Space` | emergency: keyboard back to the map |

In the dialog view: `Enter` sends, `Shift+Enter` or `Alt+Enter` starts a new line, `Ctrl+R` / `Ctrl+F` turn pages
and the history, `↑` / `↓` or `Ctrl+W` / `Ctrl+S` move through the options, `Tab` opens the actions, `Ctrl+T` opens
the real terminal, `Ctrl+G` shows the keys, `Ctrl+Q` leaves. `Esc` deliberately does nothing there, so it can never
reach the agent by accident.

The defaults are chosen for a split keyboard with the hands in the home position: no F keys, no PgUp/PgDn, Ctrl
only with keys of the left hand, and none of them collides with Herdr, Hyprland or Claude Code (the settings menu
warns when a key you pick does).

All keys can be changed in the settings menu (`Esc`, then Settings). Single keys only act while the map has the
keyboard; `Ctrl+Space` takes it back.

Everything about daily use in German, from the first steps to every key, troubleshooting and uninstalling:
[`docs/bedienung.md`](docs/bedienung.md).

## Troubleshooting and uninstall

- Keys stop moving the character: `Ctrl+Space`. `Ctrl+Esc` does nothing: `tools/clankshire keys status --real`.
- A banner at the top of the world names a problem and what to do; the help (`H`, page "About") lists every one.
- Instead of the world a text page says it cannot start: the content is missing or broken. Run `tools/clankshire build`
  and `tools/clankshire install --real`, then `Ctrl+Esc` twice. On that page `H` shows the help and `Enter` the classic
  view.
- Anything else: `tools/clankshire doctor --real` and `herdr-app status`.

Uninstall: `tools/clankshire keys uninstall --real`, `tools/clankshire hooks uninstall --real` (if you registered the hook
globally), then remove `~/.config/herdr-app/mods/clankshire`, `~/.config/herdr-app/data/clankshire`,
`~/.config/herdr-app/layouts/clankshire.json`, `~/.local/bin/clankshire` and, when you no longer need them, the backups in
`~/.config/herdr-app/clankshire-backup/` (details in [docs/INSTALL.md](docs/INSTALL.md)).

## Themes

A theme is a folder `content/themes/<id>/` with `theme.json`, maps, characters (walk sheets, close-ups, personas),
dialog backgrounds, place names, UI colours and fonts. A theme can extend another one, so a single `theme.json`
already runs. Any sprite size and any number of animation frames work; missing animations fall back gracefully.
A new theme needs no code change.

Bundled themes:
- `platzhalter`: the plain base theme with one placeholder character, for theme makers.
- `lager`: a mercenary camp in the woods, with the maps `lager` and `lager2` and 21 characters.
- `buero`: a start-up loft that extends `lager`, with its own map, leader and five more characters.

Guide (German): [`docs/themes.md`](docs/themes.md). Check and bake with `tools/clankshire validate` and
`tools/clankshire build`; `tools/clankshire preview` renders a character or map to a PNG.

## Develop and test

Never test against your real Herdr home. `tools/dev.sh` runs isolated instances of the app with their own home and
core session under `.dev/<name>/`:

| Purpose | Command |
|---|---|
| start / stop an instance | `INST=<name> tools/dev.sh start` / `stop` (`stop-core` also ends its core) |
| copy mod, layout and build into it | `INST=<name> tools/dev.sh install` |
| send a command to the app | `INST=<name> tools/dev.sh do <command> [json]` |
| screenshot in device pixels | `INST=<name> tools/dev.sh shot <file.png>` |
| mod errors | `INST=<name> tools/dev.sh status` |
| check and build content | `tools/clankshire validate` / `tools/clankshire build` |

Tests:

```sh
node --test tests/unit/                     # pure logic
node --test tests/e2e/*.mjs                 # simulated world without the app (run tools/clankshire build first)
python3 -m unittest discover -s tests/tools # tools (build, install, hook, image tools)
python3 tools/e2e.py <pattern>              # behaviour in a dev instance of the app
```

`tools/dev.sh` and `tools/e2e.py` expect Hyprland; they place the test window on workspace 9 (override with
`WS=<n>`). The contracts (formats, interfaces, behaviour) are in [`plan/specs/`](plan/specs/) and the plan in
[`plan/PLAN.md`](plan/PLAN.md), both in German. Rules for contributions: [CONTRIBUTING.md](CONTRIBUTING.md).

Art for the bundled theme was generated with a local ComfyUI (FLUX.2 klein 4B and pixel-art LoRAs) through
`tools/comfy.sh`, `tools/comfy_run.py` and the batch scripts next to them, then cleaned to hard pixels with
`tools/pixelize.py`. These tools are optional; nothing else needs them.

## License

- **Code and everything else outside `content/`** (mod, tools, hook, tests, docs, plans, spikes and their
  recorded data, the scripts under `content/` such as `make.py` and `placeholders.py`): [GNU General Public License
  v3.0 or later](LICENSE) (`GPL-3.0-or-later`), except the third-party files below.
- **Generated content** under `content/` (characters, close-ups, maps, personas, lines) and the screenshots in
  `docs/screenshots/`: [Creative Commons Attribution 4.0](content/LICENSE) (`CC-BY-4.0`).
- **Third-party files keep their own licence** (texts in [`LICENSES/`](LICENSES/)):

  | Files | Copyright | Licence |
  |---|---|---|
  | Jacquard 12, Jacquard 24, Jacquarda Bastarda 9 (`*.ttf` in `content/themes/lager/fonts/`, `assets/fonts/`, `spike/s1/mods/*/fonts/`) | Copyright 2023 The Soft Type Project Authors | [OFL-1.1](LICENSES/OFL-1.1.txt) |
  | Pixelify Sans (same folders) | Copyright 2021 The Pixelify Sans Project Authors | [OFL-1.1](LICENSES/OFL-1.1.txt) |
  | Silkscreen (same folders) | Copyright 2001 The Silkscreen Project Authors | [OFL-1.1](LICENSES/OFL-1.1.txt) |
  | VT323 (same folders) | Copyright 2011, The VT323 Project Authors | [OFL-1.1](LICENSES/OFL-1.1.txt) |
  | JetBrains Mono Nerd Font (`content/themes/lager/fonts/`) | Copyright 2020 The JetBrains Mono Project Authors | OFL-1.1, text next to the font |
  | `research/herdr-app-0.1.14/` (documentation, type definitions and bundled mods shipped with the Herdr app, kept for reference) | the Herdr project | [Apache-2.0](LICENSES/Apache-2.0.txt) |

  The copyright notice of each font is also in the font file itself. Sources of everything in a theme are listed in
  its `CREDITS.md` ([`lager`](content/themes/lager/CREDITS.md),
  [`platzhalter`](content/themes/platzhalter/CREDITS.md)); paths under `drafts/` named there (prompts, seeds,
  sketch scripts) are the author's local working files and are not part of the repository.

Clankshire is an independent project and not affiliated with Herdr or Anthropic.
