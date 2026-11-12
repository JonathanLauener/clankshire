# Installing Herdr Castle

Herdr Castle turns the [Herdr](https://herdr.dev) desktop app into a walkable pixel world where every AI agent is a
character. It is a Herdr **mod plus a layout**: nothing in Herdr is patched, and one chord switches back to the
classic view.

## Requirements

| Needed | Why | Check |
|---|---|---|
| **Herdr desktop app** `herdr-app` 0.1.15 with herdr-core `hc` | Herdr Castle runs inside it | `herdr-app --version` |
| **Python 3** (standard library only) | validates and builds the art | `python3 --version` |
| **Linux**, tested on Hyprland | the display scale is read with `hyprctl`; other desktops fall back to a screenshot or a manual `scale` | `hyprctl version` |
| **Claude Code** | the agents | `claude --version` |
| `jq` and `hc` in `PATH` | only for the optional activity hook | `jq --version`, `hc --version` |

No npm, no pip, no compiler. macOS and Windows are untested.

## Install

```sh
git clone https://github.com/JonathanLauener/herdr-castle.git
cd herdr-castle
tools/castle build
tools/castle install --real
```

1. `tools/castle build` validates every theme under `content/themes/` and bakes it into `build/`: whole-number
   scaled images, map tiles and a `manifest.json`. The first build takes a few minutes; later builds only redo what
   changed.
2. `tools/castle install --real` copies into `~/.config/herdr-app` (copies, never links):

   | From the repository | To |
   |---|---|
   | `mod/castle/` | `~/.config/herdr-app/mods/castle/` |
   | `layouts/castle.json` | `~/.config/herdr-app/layouts/castle.json` |
   | `build/` | `~/.config/herdr-app/data/castle/build/` |
   | `build/fonts/` | `~/.config/herdr-app/mods/castle/fonts/` |

   Herdr picks the files up while it runs; no restart is needed.
3. **Chords.** `install --real` leaves `~/.config/herdr-app/keys.json` alone. Add the entries of
   [`keys/castle.json`](../keys/castle.json) to it by hand, section by section (`global`, `layout:castle`,
   `mod:castle`). If you have no `keys.json` yet, start from a copy of the app's defaults
   ([`research/herdr-app-0.1.14/keys.json`](../research/herdr-app-0.1.14/keys.json)) and add the entries. The chords:

   | Section | Key | Action |
   |---|---|---|
   | `global` | `ctrl-escape` | switch to the world (layout `castle`) |
   | `layout:castle` | `ctrl-escape` | back to the classic layout `main` |
   | `layout:castle` | `ctrl-space` | give the keyboard back to the map |
   | `layout:castle` | `ctrl-q`, `ctrl-shift-w`, `ctrl-shift-x` | close the terminal over the map (the last two replace closing a tab or pane inside the world, so an agent is never closed by accident) |
   | `mod:castle` | `tab`, `shift-tab` | kept inside the map so Tab does not take its focus |

   Without them, open the world with `herdr-app do layout.switch '{"name":"castle"}'`. The settings menu of the world
   can change the chords later; it edits only these entries. `ctrl-escape` sits in `global` and acts in every view;
   no terminal program needs it (`ctrl-g` stays with Claude Code's "edit prompt in editor"). If an older install put
   `ctrl-g` entries for `layout.switch` into your `keys.json`, remove them.
4. Check everything with `HERDR_APP_HOME=~/.config/herdr-app tools/castle doctor`. Without `HERDR_APP_HOME`,
   `doctor` checks the development instance under `.dev/` instead of your real installation. It compares
   `herdr-app --version` with the version recorded in `plan/FACTS.md` and only reads files.

The world keeps its own state in `~/.config/herdr-app/data/castle/state/` (settings, last position).

## Activity hook (optional)

Without the hook characters already show working, waiting for you and done, and the dialog view offers quick
answers and the terminal. With it they also walk to a place per activity (forge for code, map table for reading and
planning, training ground for tests, ...), and the dialog view shows the agent's last reply and the history of the
session. For that history the hook keeps every prompt and every whole reply on your machine in
`~/.local/state/castle/history/` (plus an event log `~/.local/state/castle/events.jsonl`; `CASTLE_STATE_DIR` moves
both).

```sh
tools/castle hooks install                                  # writes hooks/settings.castle.json
claude --settings "$PWD/hooks/settings.castle.json"         # start agents with it, inside Herdr
```

For every Claude Code session instead: `tools/castle hooks install --real` (backs up `~/.claude/settings.json`
first). `tools/castle hooks status` shows where it is registered, `tools/castle hooks uninstall [--real]` removes
exactly its own entries. The hook must be installed on every machine where agents run, with `jq` and `hc` in `PATH`.
What it writes and where: [`hook.md`](hook.md) (German) and [`../SECURITY.md`](../SECURITY.md).

## Update

```sh
git pull
tools/castle build
tools/castle install --real
```

The install mirrors the repository: files that are gone from it are removed from `mods/castle/` and
`data/castle/build/`. Your settings and positions in `data/castle/state/` stay.

## Uninstall

```sh
rm -r ~/.config/herdr-app/mods/castle ~/.config/herdr-app/data/castle
rm ~/.config/herdr-app/layouts/castle.json
tools/castle hooks uninstall --real   # only if you registered the hook globally
rm -r ~/.local/state/castle           # prompts, replies and events the hook kept (or your $CASTLE_STATE_DIR)
```

Then remove the entries of `keys/castle.json` from `~/.config/herdr-app/keys.json` if you added them.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Ctrl+Esc` does nothing | check that the chords are in `~/.config/herdr-app/keys.json`; `herdr-app do layout.switch '{"name":"castle"}'` must work in any case |
| black window or no map | the build is missing or old: `tools/castle build` and `tools/castle install --real`; `herdr-app status` lists mod errors |
| art is blurry or the wrong size | the display scale was not detected (non-Hyprland desktop): set it in `~/.config/herdr-app/data/castle/state/client.json`, e.g. `{ "format": 1, "scale": 1.25, "scale_via": "client" }` (keep any other keys already in the file) |
| keys stop moving the character | press `ctrl-space` |
| characters never walk to the forge | the hook is not active in that Claude session: `tools/castle hooks status`, start Claude with `--settings`, check that `jq` and `hc` are in `PATH` |
| `doctor` reports another `herdr-app` version | the world is checked against the version in `plan/FACTS.md`; another version may work: please open an issue with `herdr-app --version` and `herdr-app status` |
| the dialog view says "No reply yet." | the last reply comes from the activity hook: start that Claude session with the hook (see above) |

## For developers: test instances

Never test against your real home. `tools/dev.sh` runs isolated instances with their own app home and core:

```sh
INST=mytest tools/dev.sh start        # own home in .dev/mytest/home, own core session
INST=mytest tools/dev.sh install      # mod, layout, build/ and chords into that home (builds first if needed)
INST=mytest tools/dev.sh layout castle
INST=mytest tools/dev.sh shot out.png
INST=mytest tools/dev.sh stop-core
```

`tools/castle install` without `--real` targets such an instance (`HERDR_APP_HOME`, else `.dev/$INST/home`) and
does enter the chords into its `keys.json`.
