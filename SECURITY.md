# Security

## What Clankshire touches on your machine

Clankshire has no server, no daemon and no network access of its own. It consists of:

- **The mod and layout**, copied by `tools/clankshire install --real` into `~/.config/herdr-app/mods/clankshire/`,
  `~/.config/herdr-app/layouts/clankshire.json` and `~/.config/herdr-app/data/clankshire/`. The mod runs inside the Herdr
  app and talks to your agents only through the app's own mod API and `hc` (the same commands Herdr uses itself:
  `hc keys`, `hc send`, `hc label`, `hc kill`). It never confirms a permission prompt on its own: a quick answer
  is always a key you pressed, and ending an agent always asks first.
- **The optional Claude Code hook** `hooks/clankshire-hook.sh` (see below).

## The Claude Code hook

`tools/clankshire hooks install` registers the hook in the project file `hooks/settings.clankshire.json`, which only takes
effect for Claude sessions you start with `claude --settings <that file>`.
`tools/clankshire hooks install --real` instead registers it in **`~/.claude/settings.json`**, so it runs in every
Claude Code session on this machine (for `PreToolUse`, `UserPromptSubmit`, `Stop` and `SessionEnd`). Before that
change the file is backed up next to itself as `settings.json.clankshire-backup-<date>-<time>`.

What the hook does on each call:
- reads the hook input with one `jq` call and never prints anything; it always exits 0;
- does nothing outside Herdr (no `HC_TERMINAL_ID`);
- writes the labels `clankshire.act`, `clankshire.tool` and `clankshire.last` (the first 300 characters of the last reply) to
  the agent's terminal with `hc label`;
- appends one line per event to `~/.local/state/clankshire/events.jsonl`, and every prompt and whole reply to
  `~/.local/state/clankshire/history/<session>/<terminal>.jsonl` (at most 200 entries or 1 MB per file; the dialog view
  shows them). These files stay on your machine; delete them at any time. `CLANKSHIRE_STATE_DIR` moves them elsewhere.

### Removing the hook

```sh
tools/clankshire hooks status             # shows every settings file the hook is registered in
tools/clankshire hooks uninstall          # removes it from hooks/settings.clankshire.json
tools/clankshire hooks uninstall --real   # removes it from ~/.claude/settings.json
```

`uninstall` removes exactly its own entries and leaves the rest of the file byte for byte; if the file is unchanged
since `install`, the backup is restored. To remove it by hand, delete the entries whose `command` points to
`hooks/clankshire-hook.sh` from the `"hooks"` section of `~/.claude/settings.json`. A Claude session that is already
running keeps the old setting until it is restarted.

## Removing Clankshire

Delete `~/.config/herdr-app/mods/clankshire/`, `~/.config/herdr-app/layouts/clankshire.json` and
`~/.config/herdr-app/data/clankshire/`, remove the entries of `keys/clankshire.json` from `~/.config/herdr-app/keys.json`
if you added them, uninstall the hook as above, and delete `~/.local/state/clankshire/` (or your `CLANKSHIRE_STATE_DIR`):
it holds the events and every prompt and reply the hook kept.

## Reporting a vulnerability

Please do not open a public issue for a security problem. Use GitHub's private vulnerability reporting
("Report a vulnerability" on the Security tab of the repository) and describe what you found and how to reproduce
it.
