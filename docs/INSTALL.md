# Installing Clankshire

Clankshire turns the [Herdr](https://herdr.dev) desktop app into a walkable pixel world where every AI agent is a
character. It is a Herdr **mod plus a layout**: nothing in Herdr is patched, and one chord switches back to the
classic view.

## Requirements

| Needed | Why | Check |
|---|---|---|
| **Herdr desktop app** `herdr-app` 0.1.15 with herdr-core `hc` | Clankshire runs inside it | `herdr-app --version` |
| **Python 3** (standard library only) | validates and builds the art | `python3 --version` |
| **Linux**, tested on Hyprland | the display scale is read with `hyprctl`; other desktops fall back to a screenshot or a manual `scale` | `hyprctl version` |
| **Claude Code** | the agents | `claude --version` |
| `jq` and `hc` in `PATH` | only for the optional activity hook | `jq --version`, `hc --version` |

No npm, no pip, no compiler. macOS and Windows are untested.

## Install

```sh
git clone https://github.com/JonathanLauener/clankshire.git
cd clankshire
tools/clankshire build
tools/clankshire install --real --dry-run   # optional: lists every write and backup, writes nothing
tools/clankshire install --real
tools/clankshire doctor --real
```

1. `tools/clankshire build` validates every theme under `content/themes/` and bakes it into `build/`: whole-number
   scaled images, map tiles and a `manifest.json`. The first build takes a few minutes; later builds only redo what
   changed.
2. `tools/clankshire install --real` first copies every existing file it would replace or remove to
   `~/.config/herdr-app/clankshire-backup/<date>-<time>/` (same paths below it), then copies into `~/.config/herdr-app`
   (copies, never links):

   | From the repository | To |
   |---|---|
   | `mod/clankshire/` | `~/.config/herdr-app/mods/clankshire/` |
   | `layouts/clankshire.json` | `~/.config/herdr-app/layouts/clankshire.json` |
   | `build/` | `~/.config/herdr-app/data/clankshire/build/` |
   | `build/fonts/` | `~/.config/herdr-app/mods/clankshire/fonts/` |

   It also writes `~/.config/herdr-app/data/clankshire/tools.json` (where `tools/clankshire` is, for the leader agent),
   writes `~/.local/bin/clankshire`, a two-line start script that runs this checkout's `tools/clankshire` (a different file
   there is backed up first), and prints the step for the hook. The files Herdr itself writes into the mod folder
   (`jsconfig.json`, `*.d.ts`) are left alone. An unreadable `keys.json` stays as it is: everything else is
   installed, a warning names it and the command returns 1. `--real` always means the real home; together with
   `--home` it is refused. Nothing else outside `~/.config/herdr-app` is written. Herdr picks the files up while it runs; no
   restart is needed.
3. **Chords.** `install --real` enters the entries of [`keys/clankshire.json`](../keys/clankshire.json) into
   `~/.config/herdr-app/keys.json` (sections `global`, `layout:clankshire`, `mod:clankshire`), the same way as
   `tools/clankshire keys install --real`: a backup `keys.json.clankshire-backup-<date>-<time>` first, only clankshire's entries
   change, a foreign entry on one of the chord keys stays (that chord is then left out), running it again changes
   nothing. Without a `keys.json` it starts from the app's defaults
   ([`research/herdr-app-0.1.14/keys.json`](../research/herdr-app-0.1.14/keys.json)). `tools/clankshire keys status
   --real` says whether every chord is there, `tools/clankshire keys uninstall --real` removes clankshire's entries again
   (and brings back the backup byte for byte while the file is unchanged since). The chords:

   | Section | Key | Action |
   |---|---|---|
   | `global` | `ctrl-escape` | switch to the world (layout `clankshire`) |
   | `layout:clankshire` | `ctrl-escape` | back to the classic layout `main` |
   | `layout:clankshire` | `ctrl-space` | give the keyboard back to the map |
   | `layout:clankshire` | `ctrl-q`, `ctrl-shift-w`, `ctrl-shift-x` | close the terminal over the map (the last two replace closing a tab or pane inside the world, so an agent is never closed by accident) |
   | `mod:clankshire` | `tab`, `shift-tab` | kept inside the map so Tab does not take its focus |

   Without them, open the world with `herdr-app do layout.switch '{"name":"clankshire"}'`. The settings menu of the world
   can change the chords later; it edits only these entries. `ctrl-escape` sits in `global` and acts in every view;
   no terminal program needs it (`ctrl-g` stays with Claude Code's "edit prompt in editor"). If an older install put
   `ctrl-g` entries for `layout.switch` into your `keys.json`, remove them.
4. Check everything with `tools/clankshire doctor --real`: one line per point (tools, `herdr-app --version` against the
   version recorded in `plan/FACTS.md` with a warning for a newer app, mod, layout, build, fonts, chords, the hook
   on this machine, `client.json`, build up to date with `content/`, content), exit code 1 on errors. Without
   `--real` (or `--home <dir>`) it checks the development instance under `.dev/`. It only reads files.

The world keeps its own state in `~/.config/herdr-app/data/clankshire/state/` (settings, last position).

## Activity hook (optional)

Without the hook characters already show working, waiting for you and done, and the dialog view offers quick
answers and the terminal. With it they also walk to a place per activity (forge for code, map table for reading and
planning, training ground for tests, ...), and the dialog view shows the agent's last reply and the history of the
session. For that history the hook keeps every prompt and every whole reply on your machine in
`~/.local/state/clankshire/history/` (plus an event log `~/.local/state/clankshire/events.jsonl`; `CLANKSHIRE_STATE_DIR` moves
both).

```sh
tools/clankshire hooks install                                  # writes hooks/settings.clankshire.json
claude --settings "$PWD/hooks/settings.clankshire.json"         # start agents with it, inside Herdr
```

For every Claude Code session instead: `tools/clankshire hooks install --real` (backs up `~/.claude/settings.json`
first). `tools/clankshire hooks status` shows where it is registered, `tools/clankshire hooks uninstall [--real]` removes
exactly its own entries. The hook must be installed on every machine where agents run, with `jq` and `hc` in `PATH`.
What it writes and where: [`hook.md`](hook.md) (German) and [`../SECURITY.md`](../SECURITY.md).

## Update

```sh
git pull
tools/clankshire build
tools/clankshire install --real
```

The install mirrors the repository: files that are gone from it are removed from `mods/clankshire/` and
`data/clankshire/build/`. Your settings and positions in `data/clankshire/state/` stay.

Coming from Herdr Castle (the name before Clankshire): the same three commands migrate the install. `data/castle/`
becomes `data/clankshire/` with your settings, `mods/castle/`, `layouts/castle.json`, the old entries in `keys.json`
and `~/.local/bin/castle` are removed. Then run `tools/clankshire hooks install --real` once if you use the hook
globally: it replaces the old `castle-hook.sh` entries. The hook moves `~/.local/state/castle` to
`~/.local/state/clankshire` on its first run. Rename `CASTLE_*` environment variables to `CLANKSHIRE_*`.

## Uninstall

```sh
tools/clankshire keys uninstall --real    # clankshire's chords out of keys.json; foreign entries stay
tools/clankshire hooks uninstall --real   # only if you registered the hook globally
rm -r ~/.config/herdr-app/mods/clankshire ~/.config/herdr-app/data/clankshire
rm ~/.config/herdr-app/layouts/clankshire.json ~/.local/bin/clankshire
rm -r ~/.config/herdr-app/clankshire-backup   # the install's backups, once you no longer need them
rm -r ~/.local/state/clankshire           # prompts, replies and events the hook kept (or your $CLANKSHIRE_STATE_DIR)
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Ctrl+Esc` does nothing | `tools/clankshire keys status --real`; `herdr-app do layout.switch '{"name":"clankshire"}'` must work in any case |
| a banner at the top of the world | it names the problem (a project's map or a character missing, `client.json` broken and kept as `client.json.broken`, `hc` not found, the core not answering) and what to do; the help (`H`, page "About") lists every one |
| a text page "The world cannot start" instead of the map | the build is missing or broken: `tools/clankshire build` and `tools/clankshire install --real`, then `Ctrl+Esc` twice; on that page `H` shows the help and `Enter` the classic view; `herdr-app status` lists mod errors |
| art is blurry or the wrong size | the display scale was not detected (non-Hyprland desktop): set it in `~/.config/herdr-app/data/clankshire/state/client.json`, e.g. `{ "format": 1, "scale": 1.25, "scale_via": "client" }` (keep any other keys already in the file) |
| keys stop moving the character | press `ctrl-space` |
| characters never walk to the forge | the hook is not active in that Claude session: `tools/clankshire hooks status`, start Claude with `--settings`, check that `jq` and `hc` are in `PATH` |
| `doctor` reports another `herdr-app` version | the world is checked against the version in `plan/FACTS.md`; another version may work: please open an issue with `herdr-app --version` and `herdr-app status` |
| the dialog view says "No reply yet." | the last reply comes from the activity hook: start that Claude session with the hook (see above) |

## For developers: test instances

Never test against your real home. `tools/dev.sh` runs isolated instances with their own app home and core:

```sh
INST=mytest tools/dev.sh start        # own home in .dev/mytest/home, own core session
INST=mytest tools/dev.sh install      # mod, layout, build/ and chords into that home (builds first if needed)
INST=mytest tools/dev.sh layout clankshire
INST=mytest tools/dev.sh shot out.png
INST=mytest tools/dev.sh stop-core
```

`tools/clankshire install` without `--real` targets such an instance (`HERDR_APP_HOME`, else `.dev/$INST/home`) and
does enter the chords into its `keys.json`.
