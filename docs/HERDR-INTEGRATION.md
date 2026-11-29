# How Clankshire plugs into Herdr

Clankshire (mod id `clankshire`) is not a fork of Herdr and does not
patch it. It is a regular **Herdr app mod** plus a **layout**, a few **key chords**, a folder of **baked art**, and an
optional **Claude Code hook**. Everything it knows about your agents comes from the public mod API of the Herdr app
and from terminal labels in herdr-core.

This page explains every connection, with the file that implements it and the source that backs each claim.

**How to read the markers**

| Marker | Meaning |
|---|---|
| **[verified]** | measured on the running app 0.1.14 / core 0.1.19 (`plan/FACTS.md`, `plan/facts/S1.md`–`S3.md`) |
| **[code]** | implemented and merged on `main`; the file is named |
| **[spec]** | the agreed contract (`plan/specs/*.md`), not built yet |
| **[unverified]** | read from Herdr's source or docs, not tested by us |

Versions it was built and tested against: **herdr-app 0.1.14, hc 0.1.19** [verified] (`plan/FACTS.md`). The shipped
docs of that version are in `research/herdr-app-0.1.14/` (`AGENTS.md`, `herdr.d.ts`, `gpui-kit.d.ts`).

---

## 1. The big picture

```mermaid
flowchart LR
  subgraph core["herdr-core (hc)"]
    T1["terminal t1<br/>claude"]
    T2["terminal t2<br/>claude"]
    L["labels per terminal<br/>herdr.* · clankshire.*"]
  end
  subgraph app["herdr-app (window)"]
    LAY["layout clankshire.json<br/>one block: mod clankshire"]
    MOD["mod clankshire (QuickJS + GPUI)<br/>world · figures · panels"]
    DLG["dialog overlay<br/>real terminal over the map"]
  end
  HOOK["clankshire-hook.sh<br/>(Claude Code hook)"]
  T1 -- "OSC status: working / blocked / done" --> app
  HOOK -- "hc label clankshire.act / tool / last" --> L
  T1 -. "runs hooks" .-> HOOK
  MOD -- "terminals() · spaces() every 500 ms" --> core
  MOD -- "hc keys / send / label / kill" --> core
  MOD -- "openOverlay(kind: dialog)" --> DLG
  DLG -- "shows terminal t1 live" --> T1
```

Two programs make up Herdr ([unverified] for the wording, `research/herdr-app-0.1.14/AGENTS.md` "Two programs"):

- **herdr-core** (`hc`) runs every terminal and agent and draws nothing. Terminals keep running when the window closes.
- **herdr-app** is the native window (Rust + GPUI, no web view). Its whole chrome is made of mods and layouts.

Clankshire lives entirely inside herdr-app as one mod. It never talks to the core socket directly: it calls the
app's `herdr` module (`terminals()`, `spaces()`, `hc(args)`, …), which is the documented way for mods.

## 2. What gets installed, and where

`tools/clankshire install` (`--real` for `~/.config/herdr-app`) copies files into an app home. Files are
**copied, never symlinked**: linked mods show no images and do not hot-reload [verified] (`plan/FACTS.md`
"Installation"). [code] `tools/clankshirelib/cmd_install.py`

| Repo source | Installed to (`<home>` = `~/.config/herdr-app` or a dev instance) | Purpose |
|---|---|---|
| `mod/clankshire/` (`main.js`, `mod.json`, `src/**`) | `<home>/mods/clankshire/` | the mod: world, figures, input, panels |
| `layouts/clankshire.json` | `<home>/layouts/clankshire.json` | a layout whose only block is the mod (`{"mod":"clankshire"}`, no title bar) |
| `build/` (made by `tools/clankshire build`) | `<home>/data/clankshire/build/` | baked art: integer-scaled sheets, map tiles, `manifest.json` |
| `build/fonts/` | `<home>/mods/clankshire/fonts/` | the theme's pixel fonts (the app loads fonts from the mod folder) |
| `keys/clankshire.json` | merged into `<home>/keys.json` | the chords (section 8) |
| `hooks/clankshire-hook.sh` | not copied; registered by path in a Claude Code settings file | activity hook (section 6) |

At run time the mod writes only under `<home>/data/clankshire/` ([code] `mod/clankshire/src/host/store.js`):

| File | Content |
|---|---|
| `data/clankshire/state/client.json` | per-machine settings: language `en`/`de`, movement mode, scale override, `n` |
| `data/clankshire/state/world.json` | projects and their themes (later shared between players) |
| `data/clankshire/state/positions.json` | where your character stood, per map |
| `data/clankshire/state/dump.json` | debug dump on request (section 9) |

`mod/clankshire/mod.json` is `{ "place": "none", "title": "Clankshire" }`: the mod never docks itself into your
existing layouts; it only appears where the `clankshire` layout puts it.

## 3. The mod at run time

[code] `mod/clankshire/main.js`, `mod/clankshire/src/engine.js`

- **Language and UI kit.** A mod is JavaScript on QuickJS describing GPUI elements via `gpui-kit` (`div()`, `image()`,
  `.transition()`, `.loop()`); Rust draws them. There is no DOM, no CSS, no `setTimeout` ([unverified] source:
  `research/herdr-app-0.1.14/AGENTS.md` "What mods are written in").
- **One class, two roles.** `export default class Clankshire extends View`. Role `world` (default) is the full-screen
  map. Role `termbar` is a second copy of the same mod drawn as a 34 px bar above a terminal dialog (section 7).
- **Clocks.** One shared animation timer at **125 ms (8 Hz)** that only notifies when a shown frame changes and stops
  when nothing animates, plus a **500 ms logic tick** for systems [verified] (`plan/FACTS.md` "Animations-Takt";
  20 figures cost 1.9 % CPU at 60 fps). Walking is a single native linear transition, not a timer per step.
- **Crisp pixels.** GPUI always samples images bilinearly, so the build pre-scales art by whole factors (`N` = 2 or
  3) and the mod sizes images in device pixels: `dp(n) = n / (zoom × scale)` [verified] (`plan/FACTS.md`
  "N und Skalierung"). The display scale comes from the window's PID → `hyprctl clients -j` → monitor scale, with
  fallbacks (screenshot width, `client.json`). [code] `mod/clankshire/src/host/units.js`
- **Hot reload.** Saving any file in `<home>/mods/clankshire/` replaces the running copy *without* calling `close()`
  [verified] (`plan/FACTS.md` "Hot-Reload"); the mod is written so that is safe.
- **Focus.** The map owns the keyboard with its own focus handle and re-takes it after overlays close, following a
  tested pattern (`spike/s2/mods/focuslab/`) [verified] (`plan/FACTS.md` "Fokus-Muster"). [code]
  `mod/clankshire/src/input.js`
- **Extension points.** Systems (`tick`, `onEvent`, `layers`, `commands`, `dump`) and panels (`open`, `render`,
  `key`) are registered in `mod/clankshire/src/registry.js`. Today it holds the agent system, notices, wandering test figures, the pause, help, settings, start
  and dialog panels; later systems (day/night, sounds, multiplayer) plug in there. [code]

## 4. What Clankshire reads from Herdr

| `herdr` API | Used for | Status |
|---|---|---|
| `terminals()` | the **only** source of agents: raw `status`, `report` (`state`, `kind`, `msg`, `title`), `labels`, `turn`, `parent`, `cwd`, `foreground`, `created_ms` | [verified] at most 500 ms old; `status_ms` is always `null` in 0.1.14 (`plan/FACTS.md`). Read by [code] `src/host/herdr.js` |
| `spaces()` | projects (a Herdr *space* = one project = one map), `machine`, tabs and their `changed_at` | [code] `src/host/herdr.js` |
| `focused()` | detecting that something else took the keyboard | [code] `src/input.js` |
| `settings()` | `zoom` (read in every render), `sounds.enabled` | [code] `src/host/units.js` |
| `window()` | `active`: pause animations and drop held keys when the window loses focus | [code] `main.js`, `src/input.js` |
| `layout()` | is the map in the shown layout (commands only reach shown mods) | [spec] Spec 03 §8 |
| `appHome()`, `fs/promises`, `readTextFile` | manifest and state files under `<home>/data/clankshire/` | [code] `src/host/store.js`, `src/host/assets.js` |
| `exec(cmd, args)` | `hyprctl` for the display scale, `herdr-app status` for open overlays | [code] `src/host/units.js`, `src/input.js` |
| `nextCommand()` | commands sent to the mod: `herdr-app do clankshire.<cmd>` (section 9) | [code] `main.js` |
| `notify()` | app toasts (only for agents the app does not announce itself) | [code] `main.js` passes it to the engine |

`agents()` and `panes()` are deliberately **not** used: they carry no labels and no report (Spec 03 §1).
`render()` does not run while the window is not drawn (other workspace, locked screen), so everything that must
keep happening (notices, sounds) runs in the 500 ms logic tick, never in render [verified] (`plan/facts/S3.md`, Spec 02 §5).

## 5. From terminal to figure

### 5.1 Which terminals are agents
[code] `mod/clankshire/src/pure/model.js` `normalizeAgents({ terminals, spaces, client, now, prev })` (pure, unit tested;
wired into the live loop by [code] `src/systems/agents.js`).

A terminal is an **agent** if it is running, carries `labels["herdr.space"]`, and has either `status != null` or the
label `clankshire.char`. Plain shells never become figures. A terminal opened with `tab.new` stays alive as a shell
after Claude exits, so a terminal with `status == null` whose foreground program is not `claude` counts as gone once
`turn > 0` or it is older than 15 s [verified] (`plan/facts/S3.md`; Spec 03 §2 rule "beendet").

### 5.2 Status
| Raw `terminals()[i].status` | Clankshire status |
|---|---|
| `blocked` | `blocked` (with `kind` = `permission` / `question` / `auth` from `report.kind`) |
| `error` | `error` |
| `working` | `working` |
| anything else | `done` if `turn > Number(labels["herdr.seen"])`, else `idle` |

[verified] (`plan/FACTS.md` "Zustand"). Marking an agent as seen is `hc label <t> herdr.seen=<turn>` [verified].

### 5.3 Which figure belongs to which agent
[code] `mod/clankshire/src/pure/assign.js` `assignCharacters()`. Every client computes the same answer:
1. A `clankshire.char` label naming an existing character wins (two agents of one project with the same character: the
   lower terminal number keeps it).
2. Unlabelled agents, oldest first, get the next free **resident** of the project's map. The theme's leader only goes
   to an agent labelled `clankshire.role=orchestrator`.
3. No resident left: an extra figure with the theme's fallback sprite and a numbered name (`"Mercenary 3"`).

The mod then writes rule-2 choices back as `clankshire.char` labels so the choice survives restarts and is the same
for every connected client (Spec 03 §4).

### 5.4 What the figure does
[code] `mod/clankshire/src/pure/director.js` `nextGoal(fig, agent, env)` (pure, unit tested), table from Spec 02 §7:

| Agent | Figure |
|---|---|
| `blocked` | stops at once, state `needs_you`, animation `need` or `wonder` (question), bubble `!` / `?` |
| `error` | stops, bubble `×` |
| `done` | cheers for 3 s, bubble `✓` until seen, then walks to the rest place |
| `working` with activity A | walks to a free spot of the place kind `theme.activity_places[A]` and plays `work.<kind>` |
| `working` without activity | treated as `plan` |
| `idle` | goes to the rest place (`activity_places.rest`) |
| no agent (resident) | stays at its home tile |

Inertia so figures do not run back and forth: a new activity counts after **2.5 s**, a figure stays at least **6 s**
at a place; `blocked`/`error`/`done` act immediately. The name tag shows the new activity at once.

The activity → place mapping is **theme data**, not code. The bundled `lager` theme
(`content/themes/lager/theme.json`):

| Activity (`clankshire.act`) | Place kind | In the camp |
|---|---|---|
| `code` | `forge` | the forge |
| `read`, `plan` | `table` | the map table |
| `test` | `training` | the training ground |
| `research` | `lookout` | the lookout |
| `shell` | `supply` | the supply tent |
| `delegate` | `command` | the command tent |
| `rest` | `campfire` | the campfire |

## 6. Activity: the Claude Code hook

Herdr knows whether Claude is working or waiting (Claude Code reports it via OSC), but not *which tool* is running.
`hooks/clankshire-hook.sh` adds that [code] (package B2, `docs/hook.md`, Spec 03 §5):

- Registered for `PreToolUse`, `UserPromptSubmit`, `Stop`, `SessionEnd`.
- Exits at once without `HC_TERMINAL_ID` (session not inside Herdr) or without `jq`.
- One `jq` call classifies the tool:

  | `clankshire.act` | Trigger |
  |---|---|
  | `code` | `Edit`, `Write`, `MultiEdit`, `NotebookEdit` |
  | `read` | `Read`, `Grep`, `Glob`, `LS` |
  | `research` | `WebSearch`, `WebFetch` |
  | `plan` | `TodoWrite`, `EnterPlanMode`, `ExitPlanMode`, `AskUserQuestion`, every `UserPromptSubmit` |
  | `delegate` | `Agent`, `Task`, `SendMessage`, `Workflow`, and any tool call of a sub-agent |
  | `test` | `Bash` whose command matches `pytest`, `node --test`, `npm test`, `cargo test`, `go test`, … |
  | `shell` | any other `Bash`, MCP tools, unknown tools |
  | `rest` | `Stop` (`delegate` while background tasks run) |
- Writes `hc label $HC_TERMINAL_ID clankshire.act=… clankshire.tool=…` **in the background, only when the class changes**;
  on `Stop` also `clankshire.last` (first 300 code points of the reply, plain text); `SessionEnd` clears all three.
- Never prints, always exits 0, about 4 ms per call in tests; hook calls take 6–34 ms end to end [verified]
  (`plan/FACTS.md` "Hook"). A label change reaches `terminals()` after a median 330 ms [verified].
- Each event is also appended to `~/.local/state/clankshire/events.jsonl` (basis for statistics later).

Install: `tools/clankshire hooks install` writes the project file `hooks/settings.clankshire.json`; start agents with
`claude --settings hooks/settings.clankshire.json`. `--real` targets `~/.claude/settings.json` with a timestamped backup;
`uninstall` removes exactly its own entries. Without the hook figures still show working / waiting / done, but
they don't walk to activity-specific places, and the dialog view has no last reply and no history (both come from
the hook: `clankshire.last` and `~/.local/state/clankshire/history/`, `src/host/history.js`).

## 7. Acting on agents (writing back to Herdr)

[code] Spec 03 §6–§9, `src/host/actions.js`, `src/terminal.js`. Every call goes through `hc(args)` of the app.

| Action | Call | Notes |
|---|---|---|
| quick answer "yes" / "no" | `hc keys <t> enter` / `hc keys <t> esc` | [verified] only for Bash and file-edit permission prompts (`approve Bash:`, `approve Update:`, `approve Write:`); plan approval and questions only offer "open terminal" |
| send text | `hc send <t> "…"` | refused while `blocked`; `--force` is never used (it would confirm a permission) [verified] |
| mark as seen | `hc label <t> herdr.seen=<turn>` | [verified] |
| end an agent | `hc kill <t>` | [verified]; only after asking |
| open the real terminal | `openOverlay({ kind: "dialog", layout: { column: [termbar mod, { terminal: <t> }] } })` | [verified] a dialog takes the keyboard immediately; `Esc` goes to the program; closed with `ctrl-q` |
| start an agent | `herdr-app do tab.new {space, name, folder, argv}` then `hc label <t> clankshire.char=… clankshire.task=…` | [verified]; from the CLI: `hc run --bg --json --label herdr.space=… --label clankshire.char=… -- claude …` |

Nothing is ever confirmed automatically.

## 8. Keys

`keys/clankshire.json`, merged into `<home>/keys.json` by `tools/clankshire install` for a dev instance (by hand for
`~/.config/herdr-app`, see `INSTALL.md`) [verified] (`plan/FACTS.md` "Akkorde"):

| Section | Key | Action |
|---|---|---|
| `global` | `ctrl-escape` | switch to the `clankshire` layout (the world) |
| `layout:clankshire` | `ctrl-escape` | back to the `main` layout |
| `layout:clankshire` | `ctrl-space` | emergency: keyboard back to the map |
| `layout:clankshire` | `ctrl-q`, `ctrl-shift-w`, `ctrl-shift-x` | close the terminal dialog (the last two replace tab/pane close inside the world, so an agent is never killed by accident) |
| `mod:clankshire` | `tab`, `shift-tab` | swallowed so Tab does not steal the map's focus |

Single-letter keys (WASD, E, H, …) are handled inside the mod and only act while the map has focus. The settings
menu changes the chords in `keys.json` (only these entries) and copies them into `client.json` [code] `src/host/keysfile.js`.
`ctrl-escape` is bound in `global`, so it acts in every view; it was chosen because no terminal program needs it
(until K1 the chord was `ctrl-g`, which took Claude Code's "edit prompt in editor" away). `tools/clankshire install`
removes clankshire chords that are no longer in `keys/clankshire.json`.

## 9. Driving the mod from outside (commands and debug dump)

`herdr-app do clankshire.<command>[:<arg>]` delivers the text after the first dot to `nextCommand()` of every shown copy;
only the `world` role acts on it. The map must be visible in the shown layout, otherwise the call exits with 1
[verified] (`plan/FACTS.md` "Befehle von außen"). [code] `mod/clankshire/src/debug.js`, Spec 02 §11.

Useful ones: `debug:dump[:<token>]` (writes `data/clankshire/state/dump.json` atomically: player, figures, agents,
mode, errors), `key:down:<k>` / `key:up:<k>`, `debug:tp:<x>,<y>[,<map>]`, `debug:spawn:<n>[:walk|stand]` (test
figures without agents), `debug:fake:<scenario>` ([code] fake agents from `tests/fixtures/<name>.json`),
`debug:set:theme:<id>`, `debug:set:lang:<en|de>`. This channel is how the automated end-to-end tests
(`tools/e2e.py`) drive the app without looking at pixels.

## 10. Build pipeline: from theme folder to pixels

```mermaid
flowchart LR
  A["content/themes/&lt;id&gt;/<br/>theme.json · maps · characters · fonts"] --> B["tools/clankshire validate"]
  B --> C["tools/clankshire build<br/>resolve extends chain · integer scale x2 x3 · cut 1024px tiles"]
  C --> D["build/manifest.json + images"]
  D --> E["tools/clankshire install<br/>copy to &lt;home&gt;/data/clankshire/build"]
  E --> F["mod loads manifest<br/>image() paths with content hash"]
```

- Themes are pure data (`docs/themes.md`, Spec 01). A theme `extends` another; missing parts fall back to the parent,
  down to the base theme `platzhalter`. A new theme needs no code change.
- Art is authored at drawing size (1 file pixel = 1 drawing pixel). The build scales by whole factors with
  nearest-neighbour sampling; map layers are cut into tiles of at most 1024 device pixels [verified]
  (`plan/FACTS.md` "Kachelgröße"). Runtime image names carry a content hash, because the app does not reload an
  image whose name did not change [verified] ("Laufzeit-Bilder").

## 11. Status and known limits

| Area | State |
|---|---|
| Walking world, camera, doors, interiors, pause menu, help, EN/DE, theme packs, build and install, activity hook | [code] |
| Live agents as figures (`host/herdr.js`, `systems/agents.js`, fake scenarios in `tests/fixtures/`) | [code] |
| Dialog view with the terminal over the map (`ui/dialog.js`, `terminal.js`, `ui/termbar.js`) | [code] |
| "Needs you" notices with quick answers, teleport and waypoint (`systems/notices.js`, `ui/notices.js`) | [code] |
| Settings menu with key rebinding (`ui/settings.js`), start menu (`ui/start.js`) | [code] |
| Day/night after the clock and weather (`systems/daynight.js`, `systems/weather.js`) | [code] |
| Command menu and leader, projects and travel, overview map, sounds, multiplayer | [spec] planned (`plan/PLAN.md`) |

Built and tested against herdr-app 0.1.14 / hc 0.1.19 (`plan/FACTS.md`); the current target is 0.1.15. Known limits
of herdr-app 0.1.14 [verified]:
- No way to replace the app's toast: app toasts stay bottom right; Clankshire draws its own notices top right.
- Text is always rendered with subpixel colour fringes; fonts are used at multiples of their design size.
- A `tab.new` terminal stays open as a shell after Claude exits; the world detects that and closes the dialog itself.
- Agents on other machines need the hook installed on that machine as well, with `jq` and `hc` in its `PATH`.
