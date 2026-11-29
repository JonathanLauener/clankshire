# Tech research: input, overlays, live data, multiplayer, hooks

Topic `input-data-multiplayer` for the walkable pixel-art world on the Herdr desktop app.
Written 2026-11-10. Nothing was installed or launched; everything below comes from source code,
shipped docs, the local `claude` 2.1.316 binary and the local Herdr TUI 0.9.1 `--help`.

## Sources and how to read the citations

| Repo | Branch @ commit | Version |
|---|---|---|
| `herdrdev/herdr-app` | master @ `738fce4ec3` (2026-11-09) | app 0.1.14 (needs core >= 0.1.11) |
| `herdrdev/herdr-core` | master @ `513948ae1d` (2026-11-09) | core 0.1.19 |
| `herdrdev/herdr-layout-examples` | main @ `0ec967640b` (2026-11-01) | |

- Citations are `repo/path:line`. Every cited file is saved under
  `~/clankshire/research/src/<repo>/<path>`.
- Excerpts cut out of the local Claude Code binary are in `~/clankshire/research/evidence/`.
- Confidence words: **confirmed in source** (I read the code that does it), **documented** (only the
  docs say so), **inferred** (follows from code, not exercised), **unknown**.

## The short version

1. A mod gets every key it needs through its own focus handle: `on_key_down` and `on_key_up` both
   exist, with `key`, `keystroke`, `key_char`, `is_held` and `modifiers`. Plain letters and arrows
   are not bound by the shipped keys. The hard part is **keeping** the keyboard: the app only hands
   focus back to a mod it reached with `pane.go`, and that path does not work in a map-only layout.
   The map has to refocus itself.
2. The real terminal over the map is `openOverlay({ kind: "dialog", layout: { ...terminal block } })`.
   A dialog gives its terminal the keyboard by itself; a `window` never does. Esc always goes to the
   program, so closing needs a key binding (the shipped `ctrl-shift-w` / `ctrl-shift-x` already do it).
3. Live data is good: `terminals()` carries every label and the full status report (`state`, `kind`,
   `progress`, `msg`, sub-records, `parent`), refreshed at most 500 ms late. `shared()` is local to one
   app home. Core documents have no CLI verb and no mod API.
4. Sharing one world is native: each laptop runs the app plus its own core and adds the server as a
   machine over SSH; spaces, tabs and agents on that machine are shared, focus and selection are not.
   Player avatars are not part of it and need their own small channel. Whoever connects has a full
   shell as the server account.
5. Claude Code 2.1.316 speaks OSC 7501 by itself. Neither the app nor the core installs hooks.
   `kind` is `permission` for tool prompts and `question` for AskUserQuestion, and `msg` carries
   `approve Bash: <command>` or `answer: <question> (<options>)`.
6. Nothing is blocked. Five of six features need a workaround; all are listed at the end.

---

## 1. Keyboard and focus

### Answer

**Event fields.** `on_key_down((e, cx) => ...)` and `on_key_up(...)` both exist. The payload is

| Field | Meaning |
|---|---|
| `key` | The key, lower case: `"w"`, `"1"`, `"up"`, `"down"`, `"left"`, `"right"`, `"enter"`, `"escape"`, `"space"`, `"tab"`, `"backspace"` |
| `keystroke` | The chord as a binding spells it: `"ctrl-shift-s"`. Order `fn- ctrl- alt- cmd- shift-`; the platform key is always spelled `cmd` |
| `key_char` | The character it would type (`"W"`, `"%"`), absent for non-typing keys |
| `is_held` | `true` for an auto-repeat. Absent on key-up |
| `modifiers` | `{ shift, control, alt, platform, function }` |

`on_modifiers_changed` also exists. Handlers are honoured on `div`, `h_flex`, `v_flex` and a few
controls, and only fire for an element on the focus path, so `track_focus(handle)` is mandatory.

**Key-up and repeat.** Key-up exists and is never swallowed by a key binding. Repeat depends on the
display server:

- Wayland (Hyprland here): GPUI itself generates repeats with `is_held: true` from the compositor's
  rate and delay (fallback 16 per second). Only the most recently pressed key repeats, and it does not
  resume when a second key is released.
- X11: repeats arrive as ordinary key-downs with `is_held: false`; the fake release in between is
  filtered when it is within 20 ms.

Consequence for walking: do not walk on repeats. Start on the first key-down, keep a set of held
keys from key-down and key-up, and drive steps from `cx.timer` while the set is non-empty.

**Order of dispatch.** GPUI matches key bindings first. If a binding's action is handled, the
`on_key_down` listeners never run. Only unbound keys reach the mod. The shipped `keys.json` binds
only `alt-`, `ctrl-`, `ctrl-shift-` chords plus `f2` and `shift-f2`; the UI kit additionally binds
`tab`, `shift-tab` and `ctrl-c` inside every mod root. So arrows, WASD, digits, `enter`, `space`,
`escape` and `e` are free, and `tab` is not.

**The four `keys.json` sections are GPUI key contexts.**

| Section | Context | Applies when |
|---|---|---|
| `global` | `Herdr` on the window root | always |
| `layout:<name>` | `layout == <name>` on the window root | while that layout shows |
| `mod:<name>` | `mod == <name>` on the wrapper around each copy of that mod | focus is inside that mod |
| `terminal` | `Terminal` on a terminal view | a terminal has focus |

Deeper contexts win. An action is an app command, `send:<text>`, `<mod>.<command>` or the word
`terminal`, which switches a binding off in that section. `<mod>.<command>` is delivered to
`nextCommand()` of **every shown copy** of that mod, hidden copies get nothing. A payload works:
`"clankshire.go:up"` arrives as `"go:up"`.

Do not bind plain letters in `global` or `layout:clankshire`: the window root is on every focus path, so
such a binding would also eat that letter in terminals and in every text input. `mod:clankshire` is safe
because it only applies while the map has focus.

**How a mod gets the keyboard.** Three ways, only the first is reliable in a map-only layout:

1. The mod focuses itself: `this.handle = cx.focus_handle()` in `init`, `.track_focus(this.handle)`
   on the root element, `this.handle.focus()`. Shipped mods do exactly this in `init`
   (`confirm`, `tmux-prefix`), and `picker` refocuses from a `cx.timer.after(600, ...)`.
2. A click on a `track_focus` element. For a layout mod the app defers a `refocus_pane`, which only
   takes the keyboard back if the window itself still holds it.
3. `"focusable": true` in `mod.json` plus `pane.go`. The app then remembers the block
   (`focused_block`) and sends `"focus"` through `nextCommand()`. This is the only path where the
   app gives focus **back** by itself after a popup closes.

**Why path 3 fails here.** `pane.go` starts from the focused pane and needs that pane's on-screen
bounds. In a fullscreen map layout no pane is drawn, so `pane.go` has no starting point. And `focused_block`
is cleared whenever the model's focused pane changes (`tab.new`, `agent.focus`, a pane closing) or
any terminal takes focus, including a terminal in an overlay.

**What steals the keyboard from the map, and where it ends up.**

| Event | What the app does | Where the keyboard ends |
|---|---|---|
| App start | `restore_focus` runs right after the first `sync` | window root; a focus the mod took in `init` may be overridden (load order untested) |
| The model's focused pane changes | `sync` focuses that pane's terminal view, which is not drawn | GPUI reports focus lost, `restore_focus` puts it on the window root |
| A dialog or popup opens | its frame takes focus | the overlay |
| A dialog or popup closes | `restore_focus` | `focused_block` if set, else a visible terminal, else the window root |
| A `window` overlay opens | nothing | stays with the map |

So after a terminal overlay closes the keyboard is on the window root, not on the map. The map must
take it back. Recommended, in this order:

- Handle `"focus"` in the `nextCommand()` loop with `this.handle.focus()` (the app's own test does this).
- The overlay's header mod implements `async close(cx)` and calls `run("clankshire.focus")`.
- The map refocuses when `focused()` changes while none of its own overlays is open.
- Root `on_mouse_down` focuses, and one safe key in `layout:clankshire` (for example `f1`) maps to
  `clankshire.focus` as a manual fallback.
- At start, focus again after a short `cx.timer.after`.

A blind watchdog timer that refocuses whenever `handle.is_focused()` is false is not safe: a mod
cannot see that the palette or settings hold the keyboard, and would steal it from them.

Drawing the RPG dialog box inside the map mod itself avoids all of this, since focus never moves.

### Evidence

- Event payload: `herdr-app/vendor/gpui-kit/crates/shell/src/engine/quickjs/mod.rs:4388-4460`
  (`payload.set("key", ...)`, `"keystroke"`, `"key_char"`, `"is_held"` only when `Some`, `"modifiers"`);
  spelling `:9629-9648`; modifiers `:9651-9658`. Typings
  `.../shell/src/typings.rs:1120-1146` ("Whether the key is being held down. Absent on `on_key_up`"),
  `:1402-1424` (`on_key_down`, `on_key_up`, wired elements).
- Key-down and key-up wiring: `.../shell/src/materialize.rs:1800-1816`
  (`dispatch_key(callback, &event.keystroke, Some(event.is_held), ...)` and `None` for key-up).
- Key names: `herdr-app/vendor/gpui-pre-linux/src/linux/platform.rs:1397-1520`
  (`Keysym::Return => "enter"`, `space`, `Escape => "escape"`, `Left/Right/Up/Down`, letters lower-cased).
- Wayland repeat: `.../linux/wayland/client.rs:2126-2172` (`is_held: false`, then a timer source with
  `is_held: true`, `repeat.current_id += 1`), key-up `:2180-2193`, `RepeatInfo` `:1957-1959`,
  default rate `:1061`. X11: `.../linux/x11/client.rs:695-705`, `:1228-1233`, `:1236-1256`.
- Bindings before listeners: `herdr-app/vendor/gpui-pre/src/window.rs:6144-6160` (bindings),
  `:6162-6170` then `finish_dispatch_key_event` `:6211-6232` and `dispatch_key_down_up_event`
  `:6254` (key listeners). Key-up has no keystroke
  and goes straight to listeners `:6056-6066`.
- Sections as contexts: `herdr-app/src/keys.rs:118-129`; `"terminal"` becomes `NoAction` `:229-235`;
  reserved `escape` in context `Overlay` `:259-272`. Contexts set at
  `herdr-app/src/window.rs:4914` (`"Herdr layout = {}"`), `:4166` (`"Mod mod = {}"`),
  `herdr-app/src/terminal.rs:2043` (`"Terminal"`).
- Shipped keys: `herdr-app/defaults/keys.json` (no plain letter or arrow). Kit keys:
  `herdr-app/vendor/gpui-kit/crates/shell/src/root.rs:1124-1136`.
- Mod commands: `herdr-app/src/window.rs:2793-2800`, `herdr-app/src/mods.rs:667-682` `send_command`
  ("Delivers `command` to every shown copy of `mod`").
- `focusable`: `herdr-app/src/mods.rs:337-346`; `pane.go` `herdr-app/src/window.rs:3451-3497`
  (`let cur = *bounds.get(from)?;`, `focus_block`, `hand_keyboard` sends `"focus"`).
- `focused_block` cleared: `herdr-app/src/window.rs:1469-1471`, `:4880-4882`, `:3038`, `:3050`.
- `sync` focus rules `:1479-1509`; `restore_focus` `:1562-1579`; `refocus_pane` `:1634-1643`;
  focus-lost hook `:550`; start-up `restore_focus` `:733`.
- GPUI focus lost: `herdr-app/vendor/gpui-pre/src/window.rs:3466-3472`.
- A hidden pane cannot hold the keyboard: test `tab_shown_again`, `herdr-app/src/window.rs` around
  `:5670-5700` ("hidden, the pane can't hold the keyboard").
- A mod taking arrows after `"focus"`: test `focus_command_lets_a_mod_take_arrow_keys`,
  `herdr-app/src/mods/lifecycle_tests.rs:148-189` (asserts `["focus", "down", "up"]`).
- Self-focus in shipped mods: `herdr-app/defaults/mods/confirm/main.js` (`init`),
  `herdr-layout-examples/tmux-prefix/mods/tmux-prefix/main.js` (`this.handle.focus()` in `init`,
  `e.key`, `e.key_char`, `e.modifiers`), `herdr-app/defaults/mods/picker/main.js`
  (`cx.timer.after(600, () => this.input.focus())`).
- Docs: `herdr-app/defaults/AGENTS.md:502-516` (sections and actions), `:807-811` (`focusable`),
  `:826` (shown copies only); `herdr-app/defaults/herdr.d.ts:402-409`.

### Confidence

- Event fields, key-up, repeat, dispatch order, key contexts: **confirmed in source**.
- Arrow keys reaching a focused mod: **confirmed in source** (a test asserts it).
- `pane.go` not reaching the map in a map-only layout, and focus landing on the window root after
  overlays: **inferred** from the code paths above.
- Which refocus trigger is the most robust in practice: **unknown** until tried.

### Test in the spike

1. A mod that logs every `on_key_down` and `on_key_up`: arrows, WASD, digits, space, enter, escape,
   tab, shift+letter; hold one key, then two; note the repeat delay under Hyprland.
2. `handle.focus()` in `init` at app start versus after `cx.timer.after(300)`; check
   `handle.is_focused()`.
3. Run `tab.new` from the mod and see where the keyboard is afterwards; refocus from the
   `focused()` change.
4. Open and close the palette (`ctrl-shift-p`) and a terminal overlay; check each refocus trigger.
5. Held key, then an overlay opens before the key-up: make sure the avatar does not keep walking.
6. `keys.json`: `mod:clankshire` chord, `layout:clankshire` `f1` to `clankshire.focus`, and that a `terminal`
   entry with the action `terminal` really switches a binding off.

---

## 2. Overlays with terminals

### Answer

**The spec.** `openOverlay({ kind, layout, width, height, modal, frame, key, keep, at })` returns an
id. `layout` is a node tree exactly like a layout file; each mod block in it gets `props().overlay`.
The shipped peek is the model to copy:

```js
openOverlay({ kind: "dialog", width: 0.9, height: 0.9, layout: { type: "column", children: [
  { type: "block", size: { px: 34 }, content: { mod: "clankshire", props: { role: "termbar", terminal: addr } } },
  { type: "block", content: { terminal: addr } } ] } });
```

**Sizing.** `width` and `height` are px, or a share of the window when the value is 1 or less.
Defaults: dialog 420 wide and 0.85 high, window as big as its content, toast fixed at 340 by 72.
An overlay with a layout uses exactly the given height. Px values follow the app zoom.

**Keyboard.**

| Kind | Takes the keyboard on open | Its terminal gets focus | Click beside it |
|---|---|---|---|
| `dialog` | yes | yes, the first terminal block, automatically | closes it unless `modal: true` |
| `popup` | yes | yes | closes it |
| `window` | no | only when the person clicks into it | nothing, it stays |

There is no command that focuses a terminal inside an overlay: `pane.focus {terminal}` only looks at
the layout's own blocks and then at tab panes. So for "open the terminal and type at once" use
`dialog`, not `window`.

**Closing.** Esc is not available: the `Overlay` key context that binds Esc is left off for overlays
with a layout, so Esc reaches the program (Claude needs it to interrupt). The ways that work:

- The shipped `ctrl-shift-w` (`tab.close`) and `ctrl-shift-x` (`pane.close`): while a dialog or popup
  is open they close it instead of the tab.
- Any key bound to `overlay.close`; without an id it closes the top dialog or popup.
- `closeOverlay(id)` from a mod, for example from a `clankshire.close-terminal` command.
- A click beside a non-modal dialog, a button in the header mod.
- The terminal's program ending closes the overlay by itself.

**`terminal.peek {terminal}`** opens exactly such a dialog (0.8 by 0.8) with the shipped `peek` mod
as a 34 px header and the terminal below, under the fixed id `terminal-peek`; a second peek replaces
the first. Its "go to" button runs `pane.focus`, which shows nothing in a map-only layout, so an own
header mod is the better fit.

**Showing a terminal inside the layout instead.** Yes, with limits:

- `{ "agent": "focused" }` is the usable one. Put it in a `stack` beside the map, or give it
  `hidden: true`, and switch with `layout.select {stack, child}` or `layout.show|hide|toggle {id}`.
  `agent.focus {terminal}` chooses which agent it shows. While it is visible the app gives that
  terminal the keyboard on every agent or pane change.
- `{ "tab": "active" }` works the same way and shows the whole tab with its splits.
- `{ "terminal": "t7" }` is a fixed address. Changing it means rewriting the layout with
  `layout.set`, and when that terminal ends the app removes the block from the layout file. Not
  suitable for a terminal that changes.

**Side effects to know.**

- A terminal started while no tab block is on screen gets the core's headless size, 200 by 120,
  and is resized the first time a viewer shows it.
- The last active viewer sets a terminal's size. Two people opening the same agent in different
  window sizes will resize it back and forth.
- An agent only stops being `done` once it is drawn on screen in the active window. In a map-only
  layout that means: only after its overlay was opened. That suits the game.

### Evidence

- `herdr-app/src/window.rs:3552-3659` (`open_overlay`): sizes `:3584-3591`, layout parsing
  `:3568-3574`, frame focus `:3606-3610`, first terminal focus `:3647-3653`
  (`if kind.modal_keys() && let Some(t) = first_term ... t.focus.focus(window, cx)`).
- `modal_keys`: `herdr-app/src/window.rs:300-304` (`Dialog | Popup`); "Never holds the keyboard on
  its own" for `Window` `:295-297`.
- Esc: `herdr-app/src/window.rs:4345-4346`
  (`.when(o.layout.is_none() && o.kind.modal_keys(), |d| d.key_context("Overlay"))`).
- Size share and dimming: `:4334-4336`, `:4358-4369`; toast position `:4390-4392`.
- Implicit close on `tab.close` / `pane.close`: `:2718-2730`; `overlay.close` `:3333-3338`.
- Peek: `:3660-3674`; header mod `herdr-app/defaults/mods/peek/main.js`.
- Overlay closes when its terminal ends: `:2303-2306`. Layout terminal block removed on exit
  `:2311-2317`.
- `pane.focus {terminal}`: `:3032-3055` (searches `self.chrome.visible_blocks()`).
- Agent block focus: `:1491-1498`; `shown_agent` `:1343-1350`; content kinds
  `herdr-app/src/layout.rs:12-31`.
- Initial size: `herdr-app/src/window/pane_size.rs:132-166` (`context_area()?` needs a tab block);
  core default `herdr-core/crates/herdr-core/src/api/types.rs` ("default 200 columns by 120 rows").
- Size ownership: `herdr-core/schema/README.md` ("The last active viewer sets the size").
- Docs: `herdr-app/defaults/herdr.d.ts:339-368`, `herdr-app/defaults/AGENTS.md:1000-1002`.

### Confidence

Sizing, keyboard per kind, Esc, the close paths, peek: **confirmed in source**. The stack with an
agent block as an alternative: **inferred** (each piece is in the source, the combination is untried).

### Test in the spike

1. Open the dialog above for a running Claude: type at once, Esc interrupts Claude and does not
   close, `ctrl-shift-w` closes, focus returns to the map.
2. Same with `kind: "window"`: confirm it needs a click.
3. First open of an agent started from the map: watch the resize from 200 by 120.
4. Stack `[map, {agent:"focused"}]` with `layout.select`: speed and focus compared with the overlay.
5. `run("terminal.peek", {terminal})` and `run("overlay.close", {id: "terminal-peek"})`.

---

## 3. Live data for a mod

### Answer

**`agents()`** lists terminals that report a status **and** have a pane in a tab. Fields:
`address`, `pane`, `space`, `space_name`, `tab`, `tab_index`, `tab_name`, `status`, `app`,
`program`, `title`, `seq`, `pinned`, `focused`. `status` is one of `working`, `blocked`, `done`,
`idle`; the core's `error` is shown as `blocked`. No labels, no message, no parent.

**`panes()`**: `pane`, `terminal` (null for a mod pane, then `mod`), `tab`, `title`, `cwd`, `branch`,
`status`, `app`, `program`, `focused`, `zoomed`, `movable`.

**`terminals()`** is the rich one: every live core terminal, with or without a pane, including other
machines' as `machine/t7`. It is the core's record with three changes made by the app: `status`
becomes the plain word, the full report moves to `report`, and `program` is added.

| Field | Content |
|---|---|
| `address`, `name`, `argv`, `cwd`, `template` | identity; `name` is the `hc run --name` |
| `labels` | every label: `herdr.space`, `herdr.tab`, `herdr.seen`, `where`, `herdr.pinned`, and any custom one |
| `status` | raw word: `idle`, `working`, `done`, `blocked`, `error`, or null |
| `report` | `{ state, kind?, progress?, app, title, msg }` as the program sent it |
| `records` | sub-reports by id, same shape (Claude uses them for background tasks and sub-agents) |
| `turn`, `status_ms`, `reported` | turn counter (rises each time it leaves `working`), last word change, ever reported |
| `parent` | address of the terminal that started it with `hc run` |
| `title` | terminal title, spinner prefix removed |
| `foreground` | `{ pid, name, argv, cwd }` of what runs in it now, read about twice a second |
| `state`, `pid`, `exit_code`, `signal`, `reason`, `created_ms`, `finished_ms`, `keep`, `cols`, `rows`, `screen`, `identity`, `notify`, `die_with_parent`, `rm`, `first_message`, `submit`, `stop`, `paste_gap_ms` | process and bookkeeping |
| `program` | the app's program table entry: `key`, `name`, `icon`, `tint`, `tile`, `color`, `shell`, `agent` |

`focused()` gives `{ space, tab, pane, terminal, shown, agent, cwd }`; `spaces()` gives each space
with `machine` (null for this computer) and its tabs.

**Speed.** The app subscribes once to the core's event stream and drains it in a loop that sleeps
500 ms. So a status, label or title change reaches a mod at most about half a second late. Mods
re-render only when a snapshot they actually read has changed. Machines are polled every fifth tick.

**Terminal labels are live for mods**, through `terminals()[i].labels` only. Each `hc label` call
makes the core emit a `labels` event with the whole map. This is the cheapest shared, live,
per-agent channel there is, and it works across machines without extra code.

**`shared()` / `setShared()`** write `shared.json` in the app home (`~/.config/herdr-app`, or
`$HERDR_APP_HOME`). The value is seen by every mod of that one app instance and survives restarts.
It is not sent to the core and no other client sees it. One app home has one window. `localStorage`
is narrower still: one file per mod copy under `data/<mod>/`.

**Core documents.** `doc.get {name, on?}` and `doc.set {name, value, version, on?}` store opaque
JSON up to 1 MiB per name with compare-and-set versions, persisted in the core's `docs.json`. The app
keeps its spaces and tabs in the document `herdr-app`. But:

- There is no `hc doc` command: "These methods are API-only, with no CLI verb."
- Mods have no document function and get no document events.
- A mod can still reach them by piping one JSON-RPC line into `hc connect` through `exec`, and must
  poll. That is fine for slow shared settings (cast assignment defaults, world settings), not for
  anything live.

**What a mod can use for which kind of state.**

| Need | Use | Seen by |
|---|---|---|
| Per-agent facts, live (character id, activity) | terminal labels, read from `terminals()` | every client of that core |
| Per-client preferences (my avatar, volume, last position) | `shared()` or `localStorage` | this app instance |
| Slow shared settings | core document via `hc connect`, polled | every client of that core |
| Real-time presence | own WebSocket or TCP (mods have `WebSocket.connect` and `net.connect`, network unrestricted) | whoever connects |

### Evidence

- Snapshot building: `herdr-app/src/window.rs:1698-1770` (the `json!` objects for panes and agents
  at `:1725-1746`, `pinned` read from `/labels/herdr.pinned`), focused `:1751-1763`.
- `terminals()`: `herdr-app/src/window.rs:2011-2037` (`obj.remove("status")`, insert `status` word,
  `program`, `report`, cleaned `title`).
- `error` shown as `blocked`: `herdr-app/src/model.rs:535-543`.
- Core record: `herdr-core/crates/herdr-core/src/terminals.rs:14-141`, private fields removed
  `:406-424`. Report shape: `herdr-core/crates/herdr-core/src/status.rs:12-29`.
- Event stream and cadence: `herdr-app/src/window.rs:616-711` (`timer(Duration::from_millis(500))`
  at `:709`, machines `tick.is_multiple_of(5)` at `:653`); event application
  `herdr-app/src/hc.rs:148-193`. Event types: `herdr-core/schema/README.md` (table under "Events").
- Re-render only on change: `herdr-app/src/mods.rs:582-592` (`publish`), `:631-647` (`LiveReads`),
  `:659-665` (`snapshot_changed`).
- Label write emits an event: `herdr-core/crates/herdr-core/src/api.rs:355-368`.
- `shared`: `herdr-app/src/mods.rs:436-444`, `SharedStore` `:456-520` (file `shared.json` under
  `app_dir()`); one window per home `herdr-app/src/control.rs` ("One Herdr per home").
- Per-copy storage: `herdr-app/src/mods.rs:1177-1199` `prepare_load` (`data/<mod>/store*.json`).
- Documents: `herdr-core/schema/README.md` section "Documents";
  `herdr-core/crates/herdr-core/src/api/doc.rs`; app use `herdr-app/src/mirror_sync.rs:74-110`.
- `hc connect` is a plain pipe to the socket: `herdr-core/crates/herdr-core/src/cli.rs:859-869`.
- Mod capabilities: `herdr-app/src/mods.rs:1143-1152` (`ExecuteGrant::Unrestricted`,
  `NetworkGrant::Unrestricted`); WebSocket and TCP typings
  `herdr-app/vendor/gpui-kit/crates/shell/src/typings.rs:3824-3853`.
- `hc()` in mods runs the local `hc` binary by name with the default 30 s limit:
  `herdr-app/src/mods.rs:931` (`.async_function("hc", ...)`).
- Labels as the shared-state channel: `herdr-app/docs/labels.md` ("Labels suit small values that
  change at human speed ... Bigger or app-wide state belongs in documents").

### Confidence

Field lists, 500 ms cadence, labels in `terminals()`, `shared()` scope, no document CLI:
**confirmed in source**. Documents through `printf ... | hc connect` from `exec`: **inferred**
(`hc connect` pumps stdin to the socket and stdout back; whether it exits cleanly after one request
is untested).

### Test in the spike

1. `hc label <t> clankshire.act=forge` from a shell and time how long until the mod redraws.
2. Dump `terminals()` for a real Claude session in each state and compare with the table.
3. `exec("sh", ["-c", "printf '%s\\n' \"$1\" | hc connect", "sh", request])` for `doc.get` and
   `doc.set`, including the `on` parameter for another machine.
4. `setShared` on one client and confirm the other client does not see it.

---

## 4. Several people on one core

### Answer

**How the app connects.** The app never talks to a remote core directly. It starts the local
`hc connect` and speaks the framed protocol over that pipe. Other machines are added to the **local**
core:

```sh
hc machine add user@server --name burg     # on each laptop; --install copies hc there if missing
hc machine ls
```

The local core then runs `ssh -o BatchMode=yes ... <target> "sh -c '... exec herdr-core connect'"`,
keeps that line open, retries when it drops, and merges the machine's terminals and events into its
own list as `burg/t7`. The app shows the machine's spaces beside the local ones; `space.new {machine:
"burg"}` creates a space there and its tabs and terminals stay there.

**Two laptops on the same server core at once: yes.** Each machine's core holds one document
`herdr-app` with its spaces, tabs and split trees. Every connected app reads it, writes it with
compare-and-set, and re-reads on the `doc` event. What they see is the same spaces, the same tabs,
the same terminals and agents with the same status.

| Shared through the server core | Per client |
|---|---|
| Spaces, tabs, split trees, mod-pane props (document `herdr-app`) | Selected space and tab, focused pane, zoom |
| Terminals, their screens, status, turn counter | Settled tabs, recent spaces |
| Labels: `herdr.seen` (an agent looked at on one client stops being `done` on all), `herdr.pinned`, any custom label | Layout, theme, keys, mods and their `shared()` state |
| | Terminal view scroll position, selection |

Three things follow for the game:

- Simultaneous edits do not merge. The newest accepted document wins and the loser shows the toast
  "Layout changed elsewhere". A terminal that carries `herdr.space` and `herdr.tab` labels is adopted
  again on the next listing, so a lost edit does not lose the agent.
- Ids differ by client. On a laptop the server's ids carry the machine prefix (`burg/sp3`,
  `burg/t7`); on the server itself the same things are `sp3` and `t7`, and the space's `machine` is
  null. Anything the mod syncs between clients must use the id without the prefix. A check for
  "`machine` is null" does not mean "private" on the server.
- Player avatars are not shared by anything. They need their own channel: either labels on one kept
  "world" terminal on the server (no extra service, about 0.5 to 1 s behind, and every write saves
  the core's state file), or a small WebSocket relay on the server for smooth movement.

**Local-only mode next to it.** Spaces on this computer live in the laptop's own core and its own
document; nobody else sees them. The mod can treat every space whose `machine` is not the shared
server as private. A fully separate setup is a second app home and core session:
`HERDR_APP_HOME=... HC_SESSION=... herdr-app`.

**Security model.**

- The core listens on a Unix socket in a 0700 directory. No TCP port, no password, no per-client
  permission: "Anyone who can connect to its API can run commands, read and change files, and control
  its terminals with that access."
- Remote access is SSH and nothing else. The core adds no encryption or authentication of its own.
- So each person needs SSH access to the **account that runs the server core**, and gets that
  account's full shell, files and every terminal, including the Claude login in them.
- Sessions (`--session`) separate state, "not permissions".
- For anything but fully trusted people, run the shared world under a dedicated Unix account or in
  a VM or container on the server. That is the only real boundary.
- Mods are trusted code with unrestricted exec and network; each client runs its own copy, so the
  world mod and its art must be installed on every laptop.

**The TUI's `herdr --remote`** attaches the old terminal multiplexer to its own remote `herdr`
server over SSH. It has nothing to do with herdr-core: the core's manual says "`hc` ... is not
`herdr`, the older terminal multiplexer", the TUI uses its own socket (`HERDR_SOCKET_PATH`) and its
own hook integrations, and its agents are not visible to the app. The handoff's "TUI and app do NOT
share agents" stands.

### Evidence

- App to core: `herdr-app/src/hc.rs:1-2`, `:325-332` (`crate::core_bin::path()` with `connect`),
  required methods `:209`.
- Remote pipe: `herdr-core/crates/herdr-core/src/machines.rs:239-262`; target forms and retry
  `herdr-core/docs/machines.md` ("Your local core keeps the machine connection and combines terminal
  lists and events", "Once a machine is added, core retries a lost connection").
- Shared document: `herdr-app/src/mirror.rs:9-39` (`Document { spaces }`, `SharedSpace`, `SharedTab`
  with `root`), private view `:45-65` (`View`, `TabView { focused, before, zoomed, settled }`).
- Compare-and-set and conflict: `herdr-app/src/mirror_sync.rs:86-110`,
  `herdr-core/crates/herdr-core/src/api/doc.rs` (kind `conflict`), toast
  `herdr-app/src/window.rs:1962-1964`.
- Adoption of labelled terminals: `herdr-app/src/window.rs:2141-2155`.
- Docs: `herdr-app/defaults/AGENTS.md:95-102` ("Connected screens share that layout and live
  terminals, not their focus, zoom or attention ... the newest accepted document wins (no merging)"),
  `:138` ("Focus, zoom, recent spaces, settled tabs and seen attention stay on this screen"),
  `herdr-app/docs/labels.md` (seen and pinned shared between clients, "the desktop app, the phone app,
  a terminal UI"), `herdr-app/defaults/herdr.d.ts:85-87`.
- Security: `herdr-core/docs/security.md` (sections "Who can connect", "Sessions", "Remote trust"),
  `herdr-app/docs/security.md` ("Mods have your access", "Remote connections use SSH through the core").
- TUI: local `herdr --help` (0.9.1): "`--remote <target>` Attach through SSH to a remote Herdr
  server"; `herdr-core/crates/herdr-core/src/SKILL.md:3-4`.

### Confidence

Connection path, shared document, per-client view, security model: **confirmed in source** and
documented. Two apps at once: **documented** and consistent with the source; not exercised.
Presence through labels on a world terminal: **inferred**.

### Test in the spike

1. Server plus one laptop: `hc machine add`, create a space on the server from the laptop, confirm
   the server's own window shows it and both see the same agent status.
2. Create tabs from both clients at the same moment; watch for the conflict toast and that no agent
   is lost.
3. Open the same agent's terminal on both; watch the size fight.
4. Two clients writing `hc label burg/<world> clankshire.p.<name>=...` once or twice a second: measure
   lag and core load. Then the same with a WebSocket relay from the mod.
5. Confirm the id prefix difference between server and laptop for the same space and terminal.

---

## 5. Agent status and activity

### Answer

**OSC 7501, the Program Status Protocol.** The program writes into its own terminal:

```
ESC ] 7501 ; state=<word>:id=<id>:kind=<kind>:progress=<n>:app=<name>:title=<base64>:msg=<base64> ESC \
```

| Field | Values |
|---|---|
| `state` | `idle`, `working`, `done`, `blocked`, `error`, or `clear` (remove the record; without `id`, all records) |
| `id` | empty for the root record; otherwise a sub-record key, `a/b` nests |
| `kind` | `permission`, `question` or `auth`, only with `blocked` |
| `progress` | 0 to 100, with `working` or `blocked` |
| `app` | the program's name, for example `claude-code` |
| `title`, `msg` | base64 text |

BEL works as the terminator too. `ESC ] 7501 ; ? ESC \` asks whether the terminal supports it and the
core's terminal engine answers. The core stores reports as sent, keeps about 256 sub-records, raises
`turn` each time the root record leaves `working`, and never guesses from screen text.

**What the Claude integration installs: nothing.** Neither herdr-app nor herdr-core contains a hook
installer or touches `~/.claude`. Status comes from Claude Code itself. In the local binary
(2.1.316) the emitter builds `state=...:app=claude-code` plus `id`, `kind`, `progress`, `title`
(max 192) and `msg` (max 2048), after the terminal answered the support query. It is switched off by
`CLAUDE_CODE_DISABLE_TERMINAL_TITLE` and in background workers. Claude's mapping:

| Claude's situation | Report |
|---|---|
| Busy, or idle with queued input | `working`, `progress` = share of finished todo items, `msg` = its task summary |
| Tool permission prompt, plan approval, sandbox network request, goal proposal | `blocked`, `kind=permission`, `msg` = `approve <Tool>: <command, file or url>`, `approve plan`, `allow network: <host>` |
| AskUserQuestion, MCP input request | `blocked`, `kind=question`, `msg` = `answer: <question> (<option> · <option>)` or `MCP input: <server>` |
| Other open dialog | `blocked` without `kind`, or not reported as blocked at all |
| Sign-in failure | `blocked`, `kind=auth` |
| Turn finished | `done`, `msg` = its end-of-turn status detail |
| Stopped, or nothing yet | `idle` |
| Other failure | `error`, `msg` = the failure |
| Each background task or sub-agent | a sub-record with its own `id`, `title` = its description, `working` or `blocked` |

The table is read from minified code. All rows but the last follow one small function (`oMe` in the
evidence file) and are safe; the sub-record row is my reading of which task types Claude includes.

The only Claude hooks on this machine come from the **TUI** (`herdr integration install claude`):
`~/.claude/hooks/herdr-agent-state.sh` plus a SessionStart entry in `~/.claude/settings.json`. It
reports the session id to the TUI's socket and exits unless `HERDR_ENV=1`. It is irrelevant to the app.

**Environment inside the agent process.**

| Variable | Content |
|---|---|
| `HC_TERMINAL_ID` | the terminal's address on its own core, for example `t7`, never with a machine prefix |
| `HC_TERMINAL_SOCKET` | that core's socket path |
| `HC_SCOPE` | internal cleanup token |
| `HC_SESSION` | only when the core runs a named session |
| `TERM`, `COLORTERM`, `TERM_PROGRAM` | `xterm-256color`, `truecolor`, `ghostty` |

Space and tab are not in the environment. They are the labels `herdr.space`, `herdr.tab` and the
readable `where` ("<space> / <tab>"): `hc get "$HC_TERMINAL_ID" --json`.

**Best way for a Claude hook to publish "what I am doing now": terminal labels.**

```sh
# PreToolUse / PostToolUse / Stop hook command; does nothing outside a core terminal
[ -n "$HC_TERMINAL_ID" ] || exit 0
hc label "$HC_TERMINAL_ID" clankshire.act=forge clankshire.tool=Edit >/dev/null 2>&1 &
```

Hook input from the binary's schemas: PreToolUse `{tool_name, tool_input, tool_use_id}`, PostToolUse
adds `tool_response`, Notification `{message, title?, notification_type}`, Stop
`{stop_hook_active, last_assistant_message?}`. So a Stop hook can also publish the last message
without parsing the transcript.

| Channel | Live in mods | Across machines | Cost and risk | Verdict |
|---|---|---|---|---|
| `hc label` on the own terminal | yes, at most 500 ms late, via `terminals()[i].labels` | yes | one process and one state-file write per call; write only when the activity class changes | **use this** |
| OSC 7501 sub-record written by the hook to `/dev/tty` | yes, via `records` | yes | can land inside Claude's own output; Claude's root `clear` wipes all records | avoid |
| Core document | no events for mods, must poll | yes | compare-and-set per write | only for slow settings |
| File plus `watchFolder` | yes, local only | no | `watchFolder` works on this machine only | single-machine fallback |
| Claude's own `msg` | yes, free | yes | a task summary, not the current tool | fallback text for the name tag |

### Evidence

- Wire format and fields: `herdr-core/crates/herdr-core/src/status.rs:12-29` (`Status`), `:43-58`
  (`encode`, base64 for `title` and `msg`), `:98-127` (`apply`, `clear`, records limit `:10`), turn
  `:76-82`. Parser output: `herdr-core/crates/ghostty-vt/src/lib.rs:283-297`, `:330-343`
  (states and kinds). Examples and the support query:
  `herdr-core/crates/ghostty-vt/src/tests.rs:155-171`
  (`b"\x1b]7501;state=blocked:kind=permission:id=a/b:msg=QXBwbHk/\x07"`).
- "Status comes only from OSC 7501. No screen detection, no agent registry":
  `herdr-core/AGENTS.md:34`; `herdr-core/README.md` section "Status comes from the program".
- No installer: `grep` for `.claude`, `PreToolUse`, `integration` over `herdr-app/src` and
  `herdr-core/crates/herdr-core/src` finds nothing.
- Claude emitter (`jVr`), limits and capability gate:
  `research/evidence/claude-2.1.316-osc7501-emitter.txt`
  (`let r=[`state=${e.state}`,"app=claude-code"]`, `oe=2048,ie=192,se=32`,
  `CLAUDE_CODE_DISABLE_TERMINAL_TITLE`).
- Claude mapping (`oMe`, `OBo`, sub-records `FBo`/`BBo`):
  `research/evidence/claude-2.1.316-osc7501-state-mapping.txt`
  (`var OBo={"permission prompt":"permission",...,"input needed":"question","dialog open":void 0}`).
- Message texts and dialog kinds: `research/evidence/claude-2.1.316-misc-excerpts.txt`
  (`approve ${y}: ${s}`, `answer: ${h}${y?` (${y})`:""}`, `kind:"permission_ask_user_question"` with
  `waitingFor:"input needed"`, default `?? "permission prompt"`), inputs
  `research/evidence/claude-2.1.316-osc7501-inputs.txt`.
- Hook input schemas: same excerpts file (`hook_event_name:T("Stop") ... last_assistant_message`).
- Environment: `herdr-core/crates/herdr-core/src/api/run.rs:212-224` (`HC_TERMINAL_ID`,
  `HC_TERMINAL_SOCKET`, scope token), `:227-246` (`TERM`, `COLORTERM`, `TERM_PROGRAM` forced to
  `ghostty`, `HC_SESSION`); `herdr-core/crates/herdr-core/src/sweep.rs:8` (`HC_SCOPE`).
- Labels the app writes: `herdr-app/src/window.rs:2379` (`herdr.space`, `herdr.tab`, `herdr.seen`),
  `where` `:1784-1820`.
- TUI integration: local `herdr integration status` and `~/.claude/hooks/herdr-agent-state.sh`
  (`pane.report_agent_session`, `[ "${HERDR_ENV:-}" = "1" ] || exit 0`).

### Confidence

Protocol and core behaviour: **confirmed in source**. Claude's native reporting and mapping:
**confirmed in the shipped 2.1.316 binary**, read from minified code, and liable to change with any
Claude Code update. Labels from hooks as the best channel: **inferred** (each step is in the source,
the whole chain is untried).

### Test in the spike

1. Start Claude through the app and read `terminals()[i].report` in each state: tool prompt,
   AskUserQuestion, plan approval, finished turn, sub-agent running.
2. Install the label hook for PreToolUse, PostToolUse and Stop; watch latency and that Claude's
   screen stays clean.
3. Measure how many label writes per minute a busy agent produces with and without the
   "only when changed" guard.

---

## 6. Acting on an agent from a mod

### Answer

The app has **no** `terminal.send` or `terminal.keys` command. The only app-side sender is the
`send:<text>` key action, which types into the focused terminal. From a mod, use the `hc` CLI
through `hc([...])`.

| Goal | Call | Behaviour |
|---|---|---|
| Press keys in a prompt | `hc(["keys", t, "enter"])`, `"esc"`, `"1"`, `"down"`, `"shift+tab"` | Works while `blocked`; no refusal. 30 ms between keys |
| Send a text answer or a new task | `hc(["send", t, text])` | Pastes, waits 200 ms, presses Enter. **Refuses while `blocked`** (error kind `blocked`, exit 9) |
| Send while blocked | `hc(["send", "--force", t, text])` | "Type even if the program is blocked (it may answer its dialog)" |
| Only if in a known state | `--if idle` or `--if working` | Otherwise `status_mismatch`, nothing typed |
| Stop the current turn | `hc(["interrupt", t])` | Esc for programs that report status |
| Read the screen | `hc(["read", t, "--lines", "40", "--json"])` | `{ text, complete, how, why }`; while `working`, `blocked` or `error` only the visible screen is returned |

Two delays to know. Both commands wait until the person has not typed into that terminal for
3 seconds, and a send additionally waits for an unfinished draft up to 60 seconds after the last
key (`draft_wait` in the core's config). After typing in the overlay yourself, a quick answer from
the map can therefore lag a few seconds.

Use the full address (`burg/t7`) for a terminal on another machine. A send from a mod is normally
not wrapped in `<hc from=...>` tags, because the caller is not a core terminal. If the person's last
key in that terminal was Enter, a send waits only 200 ms.

**Reading the last message.** Three sources, best first:

1. `terminals()[i].report.msg`: free and live. For a blocked Claude it is the prompt in one line.
2. A Stop hook that writes `last_assistant_message` into a label or file.
3. `hc read`: the raw screen text including Claude's box drawing; needs cleaning.

**Telling a yes/no prompt from a real question.** For Claude Code 2.1.316 the report is enough:

- `kind === "permission"`: a tool prompt. `msg` starts with `approve `. Quick answers map to keys.
- `kind === "question"`: AskUserQuestion or an MCP input. `msg` starts with `answer: ` and lists the
  first question's option labels, or reads `MCP input: <server>`.
- `kind === "auth"`: needs a login. No `kind`: some other dialog; send the person to the terminal.

Limits: a permission prompt is not strictly yes or no (Claude offers "yes", "yes and don't ask
again", "no"; plan approval has its own options), other agents may not send `kind` at all, and the
mapping is Claude's internals. So the dialog box should show quick answers only for
`kind === "permission"` with a known `msg` prefix, and offer "open terminal" for everything else.

Which key answers which Claude option (Enter for the highlighted "yes", Esc for "no", digits for
numbered options) is Claude's UI behaviour and is not in any source I read.

A cleaner alternative for permissions exists in Claude Code: a `PermissionRequest` hook receives
`{tool_name, tool_input, permission_suggestions?}` and can decide instead of the prompt. A hook that
waits for the map's answer would remove the key guessing. I verified the hook's input schema in the
binary, not its output format.

### Evidence

- App commands: `herdr-app/src/commands.rs:30-107` (no send or keys); `send:` only in a terminal
  `herdr-app/src/window.rs:2711-2716`.
- Send: `herdr-core/crates/herdr-core/src/input.rs:328-382` (refusal `:343-356`, paste, gap, submit),
  `PASTE_GAP` `:11`; keys `:428-442`, `KEY_GAP` `:13`; quiet and draft waits `:179-189`;
  interrupt `:444-461`.
- Flags: `herdr-core/docs/commands.md` sections "hc send", "hc keys", "hc read", "hc interrupt";
  key names `herdr-core/crates/herdr-core/src/keys.rs:8-45`.
- Tagging only for terminal callers: `herdr-core/crates/herdr-core/src/notes.rs:143-164`.
- Read result and the "screen only while busy" rule:
  `herdr-core/crates/herdr-core/src/api.rs:370-391`, `herdr-core/crates/herdr-core/src/SKILL.md:73-76`.
- Exit codes: `herdr-core/crates/herdr-core/src/SKILL.md:303-304` ("9 blocked, 10 status_mismatch").
- Precedent for `hc(["keys", terminal, key])` from a mod:
  `herdr-layout-examples/tmux-prefix/mods/tmux-prefix/main.js`.
- `kind` and `msg`: see section 5 and `research/evidence/claude-2.1.316-misc-excerpts.txt`.

### Confidence

Send, keys, read behaviour: **confirmed in source**. `kind` and `msg` for Claude: **confirmed in the
2.1.316 binary**. Key-to-option mapping in Claude's prompts: **unknown**, must be tried.
`PermissionRequest` hook as an answer path: **inferred**.

### Test in the spike

1. Blocked on a Bash permission: `hc keys <t> enter`, `esc`, `2`; note what each does.
2. Blocked on AskUserQuestion with three options: digits, arrows plus Enter, and a multi-question form.
3. `hc send` while blocked (expect exit 9), then with `--force`.
4. Type in the overlay, close it, answer from the map at once: measure the 3 s quiet wait.
5. A `PermissionRequest` hook that waits on a file the mod writes.

---

## 7. Starting agents

### Answer

**App commands.** Both return the ids they made, but `run()` in a mod returns nothing.

| Command | Arguments | Notes |
|---|---|---|
| `space.new` | `name?`, `folder?`, `tab?` (first tab's name), `argv?`, `task?`, `machine?` | `machine`: a name from `hc machine ls`; `""` is this computer; from a script the default is this computer |
| `tab.new` | `name?`, `space?`, `folder?`, `argv?`, `task?` or `mod`, `props?` | makes the tab active |
| `terminal.open` | `argv?`, `folder?`, `place?` (`tab`, `right`, `down`), `name?` (the tab's name) | |

- `argv` is an array. The app runs it inside the person's interactive shell so the shell stays when
  the agent exits: `[$SHELL, "-ic", "\"$@\"; exec \"$0\" -i", $SHELL, ...argv, task]`.
- `task` is simply appended as the last argument. For Claude that is the positional prompt, its
  first message. Arguments are passed as argv, so quotes and newlines in a prompt are safe.
- There is **no** argument for labels or a terminal name. The app sets only `herdr.space`,
  `herdr.tab` and `herdr.seen`.
- To get the new address in a mod, call the CLI instead of `run()`:
  `await exec("herdr-app", ["do", "tab.new", JSON.stringify({...})])` prints
  `{ "space", "tab", "terminal" }`. Then `hc(["label", terminal, "clankshire.char=mira"])`.
- `tab.new` changes the model's focused pane, which takes the keyboard from the map (section 1).

**`hc run` with labels.** A terminal that carries the labels appears in the app, on every client:

```sh
hc run --bg --keep --json --name mira --cwd /srv/app \
  --label herdr.space=<space id> --label herdr.tab=<tab id> --label clankshire.char=mira \
  -- claude --append-system-prompt-file ~/clankshire/personas/mira.md -n Mira "first task"
```

- Ids in labels are local to that core: strip the `machine/` prefix. An id the app does not know
  becomes a new space or tab.
- `--name` is unique among live terminals, 1 to 32 of `a-z 0-9 - _`, and is usable as an address.
- Run from inside an agent's terminal, the new terminal gets that agent as `parent`. Then the parent
  receives notes when the child blocks or ends, the child ends with the parent unless
  `--outlive-parent`, and the app does **not** raise its "needs you" toast or sound for it. The map
  mod sees every status in `terminals()` and should raise its own notifications anyway.
- `hc run` executes argv directly with the core's environment, not through the interactive shell.
  If `claude` is only on the PATH of an interactive shell, wrap it or use the app command.
- `--on <machine>` starts it on another machine.

**Templates** are core-side: `~/.config/herdr-core/templates/<name>.md` with a header
(`command`, `description`, `ready`, `submit`, `stop`, `paste_gap_ms`) and a body. `hc run <name>
"task"` starts `command`, waits for the first status report (30 s), then sends body plus task as the
**first message**, not as a system prompt. A persona file as a template body therefore lands in the
conversation; a persona as a real system prompt belongs in `command`.

**`programs.json`** in the app home is the display table: `name`, `icon`, `tint`, `tile`, `color`,
`match` (process or 7501 `app` names) and `run` (argv for the + menu, listed by `knownAgents()`).
A cast member can be an entry such as
`"mira": { "name": "Mira", "icon": "...", "run": ["claude", "--append-system-prompt-file", "...", "-n", "Mira"] }`,
but the program shown for a running terminal still follows what it runs and reports (`claude-code`),
so it does not identify the character.

**Claude Code flags** (local `claude --help`, 2.1.316):

| Flag | Meaning |
|---|---|
| `--append-system-prompt <prompt>` | "Append a system prompt to the default system prompt" |
| `--append-system-prompt-file <file>` | Same from a file. Not printed by `--help`, but present in the binary and named in the `--bare` help text |
| `--system-prompt <prompt>` | Replaces the system prompt |
| `-n, --name <name>` | "Set a display name for this session (shown in the prompt box, /resume picker, and terminal title)" |
| `--agent <agent>`, `--agents <json-or-file>` | A named custom agent for the session |
| `--settings <file-or-json>` | Extra settings, for example per-character hooks |
| `--permission-mode <mode>` | `acceptEdits`, `auto`, `bypassPermissions`, `manual`, `dontAsk`, `plan` |
| `--session-id <uuid>` | Fixed session id |

**Mapping a terminal to a character.** Use the label `clankshire.char=<id>`: it is on the terminal, live
in `terminals()`, shared with every client and gone when the terminal ends. Weaker options: the core
name (`--name`, only with `hc run`), the tab name (`agents()[i].tab_name`, people rename tabs), the
title set by `-n` (Claude prefixes and changes titles).

### Evidence

- Command table: `herdr-app/src/commands.rs:32-44`. Dispatch `herdr-app/src/window.rs:2880-2884`,
  `:2928-2938`, `:3081-3094`.
- `task` appended, shell wrapper: `herdr-app/src/window.rs:2405-2422` (`cmd.extend(task...)`),
  `:111-122` (`unix_agent_argv`), remote `herdr-app/src/remote_shell.rs:8-33`. Quoting test
  `herdr-app/src/window.rs:5431`.
- Labels at spawn: `herdr-app/src/window.rs:2379`; return values `:2440`, `:2457`.
- `run()` returns null: `herdr-app/defaults/herdr.d.ts:81`; `herdr-app do` prints the ids:
  `herdr-app/defaults/AGENTS.md` ("`herdr-app do` prints what the command made"),
  `herdr-app/src/control.rs:1-3`, `herdr-app/src/window.rs:3751-3756` (`control`).
- Adoption: `herdr-app/defaults/AGENTS.md:139-152`, `herdr-app/src/window.rs:2141-2188`
  (orphans, `start_adoption`), `adopt` `:2190`.
- `hc run` options: `herdr-core/docs/commands.md` section "hc run";
  `herdr-core/crates/herdr-core/src/api/types.rs` `RunParams`.
- No alert for children: `herdr-app/src/model.rs:505-510`
  (`if sub_agent || self.pane_of(addr).is_none() { return None; }`).
- Templates: `herdr-core/docs/templates.md`. Programs: `herdr-app/defaults/AGENTS.md` section
  "Programs: `programs.json`".
- Claude flags: local `claude --help` (lines for `--append-system-prompt <prompt>` and
  `-n, --name <name>`); the hidden file flag is in
  `research/evidence/claude-2.1.316-misc-excerpts.txt`, last block
  (`--append-system-prompt-file <file>` "Read system prompt from a file and append to the default
  system prompt").

### Confidence

Arguments, argv wrapping, labels, adoption, templates: **confirmed in source**. Claude flags:
**documented** by the local `--help`, except `--append-system-prompt-file`, which is **confirmed in
the binary** but hidden from `--help`. `exec("herdr-app", ["do", ...])` from inside a mod:
**inferred**.

### Test in the spike

1. `exec("herdr-app", ["do", "tab.new", ...])` from a mod: result JSON, no deadlock, then label it.
2. Claude with `--append-system-prompt` and `-n` through `tab.new`: persona active, title as expected.
3. `hc run --keep --label herdr.space=... --label herdr.tab=...` from a shell and from inside an
   agent: adoption, `parent`, what happens when the parent exits, with and without `--outlive-parent`.
4. `hc run -- claude ...` without the interactive shell: is `claude` found?
5. The first task with a workspace trust dialog in a new folder.

---

## Verdict per feature

| Feature | Verdict | Workaround | Must be tested hands-on |
|---|---|---|---|
| Walking with the keyboard | **Feasible with a workaround** | The map mod owns focus itself: own handle, refocus on the triggers in section 1, held-key set from key-down and key-up, steps from a timer. No plain-key bindings outside `mod:clankshire`. `pane.go` and `focusable` do not help in a map-only layout | Focus at start, after `tab.new`, after overlays and the palette; repeat and key-up under Hyprland; stuck keys |
| Dialog box with quick answers | **Feasible with a workaround** | Draw it inside the map mod. Prompt text and type from `terminals()[i].report` (`kind`, `msg`). Answer with `hc keys`, because `hc send` refuses while blocked. Quick answers only for `kind === "permission"`; everything else offers the terminal | Which keys answer which Claude option; the 3 s quiet wait; other agents' reports |
| Opening the real terminal over the map | **Feasible with a workaround** | `openOverlay({ kind: "dialog", layout })` with an own header mod. Esc cannot close it; use `ctrl-shift-w` or an own binding. The header's `close()` gives focus back to the map | Auto-focus, close keys, focus return, first resize, two viewers |
| Name tags with task and activity | **Feasible with a workaround** | Character from the label `clankshire.char`; task from the tab name or Claude's `msg`; activity from Claude Code hooks that write `clankshire.act` with `hc label`. Nothing built in reports the current tool | Label latency and cost; hook set on every machine that runs agents |
| An orchestrator that starts other characters | **Feasible** | Menu: `herdr-app do tab.new` through `exec`, then label. Orchestrator agent: `hc run --bg --keep --label herdr.space/tab --label clankshire.char` with a persona flag. Own notifications, because the app stays silent for children; `--outlive-parent` if they must survive | Adoption on all clients, parent notes, trust dialog, PATH for `hc run` |
| Two to four people sharing one world on the home server | **Feasible with a workaround** | Spaces, tabs and agents are shared natively: each laptop adds the server with `hc machine add` over SSH. Avatars need an own channel (labels on a world terminal, or a WebSocket relay). Shared per-agent state goes into labels, never `shared()`. Mod and art on every client. Everyone gets a full shell as the server account, so use a dedicated account for anyone not fully trusted | Two clients at once, conflict toast, size fight, presence lag, id prefixes |

## Things that are not possible as assumed

| Assumption in the handoff | What is true |
|---|---|
| Quick answers via `hc send` | `hc send` refuses while `blocked`; use `hc keys`, or `hc send --force` |
| Terminal via `openOverlay({ kind: "window", layout })` | A window never takes the keyboard; use `dialog` |
| Keyboard via `focusable` mod | Only reachable with `pane.go` from a visible pane; the map must focus itself |
| `herdr --remote` for multiplayer | TUI only. The app's way is `hc machine add` on each client |
| `hc doc get/set` from a mod | No such command; documents are API-only |
| Toast top right | The app places every toast bottom right, 340 by 72. A custom toast mod can close itself at once while the map draws its own notifications |
| Agent status only working, blocked, done, idle | `terminals()` also gives `kind`, `progress`, `msg`, sub-records and `error` |

## Worth asking upstream

The app repo has an issue template for mod API requests (`.github/ISSUE_TEMPLATE/mod-api.yml`).
Four small additions would remove most workarounds: a command that focuses a mod block by id and
keeps it as the focus target; labels and the report in `agents()`; a document read and write function
for mods; a position for toasts.
