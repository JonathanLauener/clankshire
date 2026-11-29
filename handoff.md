# Clankshire: custom Herdr desktop app frontend (handoff)

Goal: an over-the-top custom frontend for the **Herdr desktop app** (herdr-app), built from mods/layouts,
in the style of the Griffith Castle Omarchy theme (`~/griffith-castle-theme/handoff.md`), maybe with pixel art.
Status (2026-11-09): **research done, v0 concept PNGs rendered, user is picking a direction. Nothing installed or built yet.**

## Research summary (sources: github.com/herdrdev/herdr-app defaults/AGENTS.md + defaults/herdr.d.ts, herdr-core schema/README.md)
- Two programs: **herdr-core** (`hc`, runs terminals + agents, draws nothing; JSON-RPC 2.0 over a Unix socket) and
  **herdr-app** (native Rust + GPUI window, NOT Electron/webview). App 0.1.14 / core 0.1.19 as of 2026-11-08.
- The whole UI chrome is mods: spaces sidebar, agents list, tabs, menu, toast, prompt/confirm, pane header, ...
  A **layout** (`~/.config/herdr-app/layouts/<name>.json`) is the whole window: tree of row/column/stack/block nodes;
  blocks hold `{mod}`, `{terminal}`, `{tab:"active"}`, `{agent:"focused"}`. Root: `titlebar:"none"`, `toast`, `terminal_menu`,
  theme/colors/font/ui_font/terminal_padding/terminal_opacity, backgrounds (color/gradient/image).
- Mods: `~/.config/herdr-app/mods/<name>/main.js` (+ `mod.json`, `fonts/*.ttf`, svg/png), JS on QuickJS describing GPUI elements
  (`div`, `h_flex`, `image()`, `svg()`, `window.paint_path`, absolute positioning). `herdr` module: `agents()`, `spaces()`, `panes()`,
  `terminals()`, `focused()`, `theme()`, `run(cmd,args)`, `exec`, `hc`, `fetch`, WebSocket, `notify`, `playSound(mp3)`,
  `openOverlay({kind:"dialog"|"popup"|"window"})`, `shared/setShared`, `nextCommand()`. Hot reload on save. Not sandboxed.
- Animation must be native (`.frames([...],ms)` cycles text, `.loop(prop,{from,to,period})`, `.transition`, `.spring` on
  opacity/left/top/width/height); timers redraw the whole window (battery). Idea: sprite frames as glyphs in a custom pixel font + `.frames`.
- Limits: no HTML/CSS/WebGL/shaders; terminal glyph rendering (Ghostty engine) not changeable (font/colours/padding/opacity are).
- Agent status from OSC 7501 only: working / blocked / done (finished unseen) / idle. Space/tab = most urgent.
- Precedent: shipped "Herdr 98" layout = whole Win98 desktop in one mod with pixel fonts (`mods/win98/fonts/`), MP3 sounds,
  generated art (`art/generate.ts`). Gallery: herdr.dev/layouts + /mods (repo topics `herdr-layout` / `herdr-mod`, RECIPE.md + preview.png).
- Tooling: `herdr-app check <mod>`, `herdr-app status`, `herdr-app shot [png]`, `herdr-app do layout.clone '{"name":"main","as":"x"}'`.
  Escape hatch `ctrl-alt-shift-escape`.
- Install (not done yet): `curl -fsSL https://releases.herdr.dev/app/install.sh | sh` → `~/.local/bin`, needs Vulkan (RTX 5060 here).
  The user currently runs **herdr TUI 0.9.1** (Omarchy package); TUI and app do NOT share agents.

## v0 concept drafts (`drafts/v0/`)
`drafts/render.sh <page> <out.png> [query]` (headless Chromium 1536x864 @1.25 = real monitors). Sources `drafts/v0/src/`
(`common.css`, `px.js` = pixel-sprite renderer + fake terminals). PNGs `drafts/v0/png/`:
01 Burg lebt (clankshire scene, torches = agents, banners = spaces) · 02 Lager der Falken (pixel camp strip, tent = space,
mercenary pose = status) · 03 Kriegsrat (parchment war map, wax seal = blocked) · 04 16-Bit-RPG-Menü (party, CTX bars,
permission as dialog box) · 05/06/07 style variants of one neutral layout: HD-2D mix / full 16-bit (VT323 in terminal) / pixel accents.
Assets: `assets/castle-hd.png`, `assets/px/*` (pixelated castle via magick, brand 30px), `assets/fonts/` (OFL: Jacquard 12/24,
Jacquarda Bastarda 9 = pixel blackletter, Pixelify Sans, Silkscreen, VT323).

## Open questions for the user (asked once, user wanted PNGs first)
1. Concept (01–04 or a mix) · 2. Pixel dose (05–07) · 3. Lore level (full Golden Age / symbols only / own dark fantasy; affects gallery publishing)
· 4. Use (daily driver / try in parallel / showpiece). Then: layout space budget, fonts, status mechanics (Eclipse state, Brand bleeding),
sounds, boot sequence, extras (gamification, overlays), asset pipeline (procedural / pixelated BD frame / hand-drawn), publish or private.

## Direction change (2026-11-09, after the v0 drafts) — supersedes concepts 01–04
User wants a **gather.town-like walkable world**: top-down pixel RPG look, own avatar walks around, talk to a character
(= agent) → chat log opens; toast top right "<name> braucht dich" while that character jumps/wonders; different work
animations per character; **themes** bundle locations + characters; first theme = 1997-anime dark-fantasy mercenary camp
with the leader as orchestrator; custom characters (e.g. father, brother) and maps must be easy to add.
- Characters from the series are NOT drawn as sprites (protected characters): default cast = an original mercenary band
  in the same look; tiles/sprites original too (no recreation of a specific game). Character format stays open (own sprite sheets).
- Feasibility notes: tile-step movement via `.transition("left"/"top")`, keyboard via `focusable` mod + `on_key_down`,
  terminal via `openOverlay({kind:"window", layout:{terminal}})`, custom `toast` mod, quick answers via `hc send`.
  **Spike needed before the final plan:** how sprite frames animate (animated GIF in `image()`? `.frames` + glyph font?),
  key-hold walking (key repeat / key-up?), perf with ~20 sprites, read `gpui-kit.d.ts` on the machine after installing the app.
  Fallback (plan B): own game window on herdr-core (JSON-RPC socket), with its own terminal emulation.
- Interview: user wants to be questioned thoroughly, no terminal ASCII graphics, PNGs for visuals.
  Round 1 asked: cast, what opens on talk, what a character is, what the orchestrator does.
  Next rounds: world structure (one camp w/ zones vs map per project), screen layout, movement/controls, character creation
  (builder / photo / sprite sheet / "ask Claude"), multiplayer or agents only, animation depth (status vs tool-based places via
  Claude Code hooks), notifications, map authoring (Tiled?), art source (LPC generator?), usage (daily driver?), sounds, extras,
  fallback preference, publishing.

## Interview results (2026-11-09/10) — decisions so far
- **Cast:** original mercenary band as the camp's starting cast + parts library ("Baukasten"). Series characters are not drawn.
  Draft cast (original): Edda (Hauptfrau = leader/orchestrator), Bruno (smith), Mira (scout), Anselm (scholar), Till (messenger), "Du" (player).
- **Talking to a figure:** RPG dialog box first (last message + quick answers), then one more key opens the real Claude terminal big over the map.
- **Character = look + personality** (own tone via persona prompt; works like any agent otherwise).
- **Orchestrator (leader):** both a menu (send a figure: pick figure/project/task) and a real, permanently running orchestrator agent that splits work and dispatches figures.
- **World:** one map per project (Herdr space), each map can have its own theme; **fixed residents per map** (theme cast; a new agent takes the next free resident, or the user picks). World fullscreen; dialog/terminal float above.
- **Multiplayer (later, 2 people first, max 4):** everything is hosted on THIS machine (the home server); each person connects from their laptop
  (user said `herdr --remote`; that is the TUI flag, the app equivalent is a core machine over SSH: verify in the spike). Shared agents.
  There must also be a **local-only mode** (open Herdr locally to change something on one's own PC, no multiplayer there).
  Note for the plan: whoever connects has full access to the server account (trusted people only); player positions need their own small sync channel.
- **Creating characters:** a **skill for an agent**: user gives a photo + the personality, the agent generates the sprite and adds the character
  (parts library + compositor behind it). Also: plain description, or dropping a finished sprite file. No in-app editor screen.
- **Activity → places:** figures walk to a place per activity (write code = forge, read/plan = map table, tests = training ground, web search = lookout,
  pause = campfire). No speech bubbles; instead a **name tag like a Minecraft gamertag** showing terminal/task + activity ("Teichner Sortierbot: research").
- **Overview map:** openable map with all agents in real time (to see where to go). **Filters** for agents (by project and more).
- **Maps:** built by asking Claude (a map skill), same idea as characters.
- **Getting to a figure:** simple confirmations (e.g. "may Claude read this directory") answerable straight from the notification without walking;
  for real questions: teleport or walk yourself.
- **Extras: all four** — day/night + weather by real time, figures' own life (idle behaviour, cheering), levels + statistics, sound + music.
- **Use: daily driver** (speed and shortcuts get priority).
- **Still open:** figure style A vs B (drafts v1). Then: tech spike, then the full written plan.

## v1 drafts (`drafts/v1/`) — figure styles in the walkable camp
`drafts/render1.sh <page> <out.png> [query]` = 1920x1080 at device scale 1 (crisp pixel art). PNGs in `drafts/v1/png/`:
01 camp scene with style A (large 64px figures) · 02 same scene with style B (generated 16x24 chibi) · 03 close-up line-up of both + comparison table.
Scenes show: name tags, toast "Mira braucht dich" with quick answers + teleport, place signs per activity, gate to another project map, player marker,
night lighting. Environment is procedural placeholder art (`drafts/v1/src/scene.html`), figures in `drafts/v1/src/figures.js`.
- Style A uses the **Universal LPC Spritesheet Character Generator** parts (github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator;
  CC-BY-SA 3.0 / GPL 3.0 / OGA-BY 3.0, attribution required; palette recolouring via `palette_definitions/`, layers + zPos in `sheet_definitions/`).
  `tools/lpc_compose.py <cast.json> <outdir> [anims]` downloads parts into `assets/lpc/cache/`, recolours, composes per-animation sheets
  (64x64 frames, rows up/left/down/right) into `assets/lpc/chars/<id>/` and writes `CREDITS.json`. Cast spec: `drafts/v1/cast.json`.
  This compositor is the natural backend for the character skill (agent picks parts + colours from a photo).
  Available animations: walk, run, idle, sit, jump, emote, slash, thrust, spellcast, shoot, hurt, climb, combat idle.
- My recommendation: A (likeness to real people, ready-made animations).

## Art direction decided (2026-11-10)
User: **scenes richly detailed, characters as pixel-art chibis** (neither v1 style A nor B). References the user put into `drafts/v1/`:
a gather.town office screenshot (scene density: 32px tiles, many props) and two chibi sprites (detail level). Measured target for figures:
about 22-26 px wide, 40-44 px tall, head with hair = half the height, 1px dark outline, 2-3 tones per material. Frame 32x48, feet at (16, 46).
One of the user's chibi references shows a character from the series: it is used for proportions only, never reproduced. Cast stays original.
- `tools/px.py`: dependency-free pixel library (Img, PNG io, from_ascii, outline, sheet, 3x5 font, `Prop`) = base of the asset pipeline.
- `drafts/v2/BRIEF.md`: conventions + contracts (chibi generator API, Prop contract, demo cast) for all art agents. Refs in `drafts/v2/refs/`.
- Round v2 runs as workflows (ultracode on): (1) art: three independent chibi generators `tools/chibi_{a,b,c}/` judged by three judges, own-art
  environment `tools/camp_own/{terrain,props}.py`, open-licence tiles `tools/camp_lpc/`; (2) tech research from the Herdr sources into
  `research/tech-*.md` (rendering/animation; input/data/multiplayer/hooks), each adversarially verified. Next: compose scenes with the winning
  chibi set (own-art vs open-licence environment), critique, fix, show PNGs to the user.

## 2026-11-10 01:15: workflows stopped to save tokens (user asked for less effort / fewer subagents)
Both workflows were stopped mid-run; nothing is lost, everything is on disk. **From now on: work solo, no subagents, few image reads.**
- **Chibi generators: all three attempts already render** the full cast via the contract (`tools/chibi_{a,b,c}/chibi.py`; A lacks `walk` up).
  Not judged by agents; `tools/chibi_lineup.py <dir> <out.png>` renders a quick lineup. A = hand-pixelled (flatter), B = parametric (most face
  detail), C = hybrid (cleanest). User to pick; then delete or archive the other two.
- **Own-art environment is done and good:** `tools/camp_own/terrain.py` (Ground + ~25 structures/nature props) and `tools/camp_own/props.py`
  (~45 props, animated fire/torch/banner). Demos: `drafts/v2/camp_own/*.png`.
- **Open-licence tiles (`tools/camp_lpc/`, `assets/tiles/`): unfinished**, no outputs. Only pick up again if the user wants that comparison.
- **Research reports are written but NOT verified** (verifiers were stopped): `research/tech-rendering.md`, `research/tech-input-data-multiplayer.md`,
  evidence in `research/evidence/`, sources in `research/src/`. Verdict of both: buildable inside one mod, nothing blocked, plan B not needed.
  Key points: image sampling is always bilinear and display scale is hidden from mods -> pre-scale art by a whole factor and size it in device px;
  no mirror/tint/z-index/transition-end -> bake variants, sort children, keep the clock in script; sprite sheets via an overflow_hidden clip
  window; key-down AND key-up exist -> walk from a held-key set + timer; the map mod must own and re-take focus; terminal over the map =
  `openOverlay({kind:"dialog", layout:{header mod, terminal}})`, close with a binding (Esc goes to the program); quick answers only for
  status kind `permission`, sent with `hc keys`; activity via Claude Code hooks writing terminal labels. All of it is from reading source:
  the hands-on spike (needs the app installed) is still to do, test lists are at the end of each report.
- v2 PNGs for the user: `drafts/v2/png/` (01 chibi sets A/B/C, 02 environment, 03 props, 04 scene with chibis B and C; `tools/v2_scene.py`).

## 2026-11-10: user feedback on v2 → retro chibi style
User: faces of sets A/B/C are "too weirdly round"; wants **exactly the reference style: retro, more angular**. Environment idea approved
("tents you can walk into" = interiors as sub-maps: put into the plan).
- New generator `tools/chibi_retro/chibi.py` (written solo, same contract): everything from rectangles, flat colours + one shade tone, hard
  near-black outline, square head, eyes = 2x3 dark rectangles with one white pixel, no nose. All 12 hair styles, beards, glasses, garments,
  cape/hood/satchel, 4 directions, all anims (jump lift is small in-frame; the scene adds the hop). Check sheet `drafts/v2/png/05-chibis-retro.png`,
  in scene `06-szene-mit-chibis-retro.png`. Waiting for the user's verdict; if approved, archive `tools/chibi_{a,b,c}`.
- Working mode: solo, lean (ultracode off since 2026-11-10).

## 2026-11-10 (later): direction change → scaffold first, style later. Full plan written.
User: stop iterating on the figure style ("du bekommst das nicht gebacken"). Build the whole scaffold first, with ONE
placeholder chibi for development; sprites must be swappable later in any style (user will drop many style references
when implementation starts). User wants a complete, very exact plan incl. subagents and their prompts, and will hand it
to Opus for execution.
- **Plan is written (German), nothing executed yet:** `plan/PLAN.md` (goal, decisions, phases, packages, gates, approvals,
  risks, assumptions), `plan/START.md` (kickoff prompt for the orchestrator), `plan/STATUS.md` (board),
  `plan/specs/01..05` (contracts: content formats + build, engine, Herdr integration, controls/UI, multiplayer),
  `plan/prompts/*.md` (P0, S1-S3, G1, A1-A4, B1-B4, C1-C4, D1-D2, E1-E4, F0-F2, Z1), `CLAUDE.md` (project rules).
- Key design: engine is style-neutral; everything visible is a content pack (`content/characters|maps|themes`), any cell
  size / sheet layout / animation set, fallback chains (a one-image sprite works); `tools/clankshire build` bakes integer-scaled
  runtime assets + `manifest.json`. Swappable "spritemaker" (first: `retro` = `tools/chibi_retro`) and prop library
  (first: `camp` = `tools/camp_own`). Mod has a debug channel + state dump + fake agent source so agents can test without
  looking at images or burning Claude sessions.
- Phase 1 verifies the unverified research hands-on (needs the app installed: user approval pending).
- Nothing was built in this step. `tools/chibi_{a,b,c}`, LPC and old tools get archived in P0 (not deleted).
- To start execution: open a session in `~/clankshire` with Opus and give it `plan/START.md`.

## Umsetzung gestartet (2026-11-10)
User: "Setz das erste MVP um, pfleg das gut mit Branches in GitHub, neues Repo." Decisions (asked once):
**official installer** (approved), **MVP = through G3** (packages P0, S1-S3, G1, A1-A4, G2, B1-B4, G3),
**subagents as in the plan**. Repo: https://github.com/JonathanLauener/clankshire (private), milestone
"MVP (bis G3)", issues #1-#15 = one per package (table in `plan/STATUS.md`). Workflow: branch `pkg/<id>-<slug>`,
PR with `Closes #n`, squash-merge after acceptance. Reference images without a cleared licence are gitignored.
- **P0 done:** app 0.1.14, core 0.1.19 in `~/.local/bin`. `tools/dev.sh` (start/stop/stop-core/status/shot/do/hc/
  install/layout/pid) runs isolated instances on workspace 9; two in parallel work. Facts in `plan/FACTS.md`:
  shipped 0.1.14 docs (`research/herdr-app-0.1.14/`) beat `research/src/` (newer source; e.g. no root `"toast"`
  option in 0.1.14), Hyprland 0.56 needs Lua dispatch syntax, agent shells lack Hyprland/Wayland env.
- Old tools archived under `archive/` (LPC assets local only).
- **Done so far:** P0, S1, S2, S3, G1 (both parts), A1, A2, B2 — each with issue, branch, squash-PR (hashes in
  `plan/STATUS.md`). Every agent runs on Opus (user, 2026-11-10); ultracode is on, so each package runs as a
  workflow with adversarial re-check and a fix round; the orchestrator re-runs the acceptance itself before merging.
- **S2 key facts** (all in `plan/FACTS.md`, details `plan/facts/S2.md`): focus pattern template
  `spike/s2/mods/focuslab/` (init + 300 ms focus, "lost" poll every 200 ms only when unfocused and only if
  `herdr-app status` lists no overlay, "terminal" path reopens the dialog, Tab self-bound via `cx.bind_keys`);
  chords in `spike/s2/keys.clankshire.json` (ctrl-shift-space focus, ctrl-shift-w/x close terminal, ctrl-shift-g
  switch); **no toast sink in 0.1.14**; `tab.new` wraps argv in a shell, so the world must close the terminal
  itself when an agent ends; hot reload never calls `close()`; dumps via tmp + mv with a token.
- **User environment:** idle/screensaver set to stay awake for tests (`omarchy toggle idle stay-awake`); switch
  back with `omarchy toggle idle allow-idle` when testing ends. A default herdr-core (started by
  mistake in S3) may still run: `env -u HC_SESSION hc server stop`.
- **A3 done** (f62f648): mod scaffold, engine (systems/panels/ctx), drawing, `tools/e2e.py`; pixel probe exact at
  N=2/N=3. The app draws an "Updated to 0.1.14" pill on a fresh home's first launch: `dev.sh start` seeds
  `update-notes.json`, e2e only runs in its own launch.
- **A4 done** (48df280): focus pattern, walking, camera, doors, pause/help, `keys/clankshire.json` merged by install.
- **G2 (now):** user test in instance `INST=g2` on workspace 9 (lager, 20 test figures). Open questions for the user:
  walking feel, keyboard ever lost, standing player still frame vs idle animation, gate on enter vs only E, chords.
  Record wishes under "Wünsche und Mängel aus den Gates" in `plan/STATUS.md`.
- **Then:** B1 (#11; also the "ended" rule in `pure/model.js`), B3 (#13), B4 (#14) → G3 user gate (#15, needs
  approval for `tools/clankshire hooks install --real`).
