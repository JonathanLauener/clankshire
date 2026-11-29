# Contributing to Clankshire

Bug reports, ideas, themes, maps, characters and code are welcome. Please open an issue first for anything bigger
than a small fix, so we can agree on the approach.

## Ground rules

- **Own content only.** No characters, emblems, graphics, sounds or music from existing works (games, films, anime,
  comics, brands), and no prompts that name them or living artists. Only material you made yourself, or freely
  licensed material with its source and licence in the theme's `CREDITS.md`.
- **Safe for work** in everything that goes into this repository.
- **Never test against your real Herdr home.** Use a dev instance: `INST=<name> tools/dev.sh start`.
- **No new dependencies.** Python 3 with the standard library only (plus `tools/px.py`), JavaScript without npm
  packages, shell scripts in POSIX `sh`.
- **The engine stays style-neutral.** Everything visible or audible belongs in a theme (`content/themes/<id>/`),
  never in code. A new theme must not need a code change.
- **Language.** Code, identifiers, comments and commit messages in English. Every visible text of the interface
  goes into both `mod/clankshire/src/strings/en.js` and `mod/clankshire/src/strings/de.js`. Plans and specs are in German.

## Contributing a theme

A theme is pure data. The guide is [`docs/themes.md`](docs/themes.md) (German); the short version:

1. Create `content/themes/<id>/theme.json` with `"extends": "platzhalter"` (or another theme). That alone already
   runs; add maps, characters, dialog backgrounds, UI colours and fonts one by one.
2. Draw at drawing size: one file pixel is one drawing pixel, hard edges, PNG with alpha. The build scales by whole
   factors; never pre-scale or blur.
3. List the source of every file in `content/themes/<id>/CREDITS.md`: made by you (with the tool or model and
   prompt), or third-party with author, URL and licence.
4. Check and bake:
   ```sh
   tools/clankshire validate content/themes/<id>
   tools/clankshire build
   tools/clankshire preview character <char-id> --theme <id> -o /tmp/char.png
   tools/clankshire preview map <map-id> --theme <id> --figures -o /tmp/map.png
   ```
5. Try it in a dev instance:
   ```sh
   INST=mytheme tools/dev.sh start
   INST=mytheme tools/dev.sh install
   INST=mytheme tools/dev.sh do clankshire.debug:set:theme:<id>
   ```
6. Open a pull request with a few screenshots.

Content you contribute under `content/` is published under [CC BY 4.0](content/LICENSE); third-party files keep
their own licence as listed in `CREDITS.md`.

## Code changes

1. Tests must stay green:
   ```sh
   node --test tests/unit/                     # pure logic
   tools/clankshire build                          # the simulated world reads build/manifest.json
   node --test tests/e2e/*.mjs                 # simulated world
   python3 -m unittest discover -s tests/tools # tools
   tools/clankshire validate
   python3 tools/e2e.py <pattern>              # behaviour in a dev instance of the app (needs Hyprland)
   ```
2. The contracts live in `plan/specs/` (German). If a change alters a format, an interface or behaviour, update the
   spec in the same pull request.
3. One topic per pull request; describe how you tested it.

Code you contribute is licensed under the [GPL-3.0-or-later](LICENSE).

## Reporting bugs

Use the issue templates. Please include `herdr-app --version`, the output of `tools/clankshire doctor` and
`herdr-app status`, and if possible a state dump: `herdr-app do clankshire.debug:dump` writes
`~/.config/herdr-app/data/clankshire/state/dump.json`. Check the dump for paths or names you do not want to share
before attaching it.
