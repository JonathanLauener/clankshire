// strings/en.js - every text of the user interface in English, the default language (Spec 02 §1, Spec 04 §18).
// strings.js picks the language (client.json "lang") and falls back to this table key by key. Add new texts here
// and in de.js with the same keys and the same placeholders (function parameters), never inline;
// tests/unit/strings.test.mjs checks both tables.
const S = {
  title: "Clankshire",
  loading: "Loading the world…",
  noProject: "no project",
  noMap: "no map",
  manifestMissing: "Content missing: run tools/clankshire build and tools/clankshire install.",
  errorsSign: "Errors",
  errorsCount: (n) => `${n} ${n === 1 ? "error" : "errors"}`,

  // HUD counters over all projects (Spec 04 §2): "3 working · 1 waiting · 2 done"
  counter: (working, waiting, done) => `${working} working · ${waiting} waiting · ${done} done`,
  clock: (d) => `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`,

  // Name tags (Spec 04 §3)
  tagWaiting: "waiting for you",
  tagDone: "done",
  tagError: "error",
  tagTaskMax: 28,
  bubbles: { permission: "!", auth: "!", question: "?", done: "✓", error: "×", sleep: "z" },

  // Test figures from debug:spawn
  testFigure: (n) => `Test ${n}`,

  // Test panel (debug:open:test)
  testPanelTitle: "Test panel",
  testPanelText: "The panel frame works. Esc or debug:close closes it.",
  keyClose: "Close",

  // Debug overlay (debug:set:debug_overlay:true)
  debugLines: (i) => [
    `N ${i.N} · scale ${i.scale} (${i.how}) · zoom ${i.zoom}`,
    `Map ${i.map} · camera ${i.camera.x},${i.camera.y} · figures ${i.figures}`,
    `Renders ${i.renders} · timer ${i.anim ? "on" : "off"} · errors ${i.errors}`,
  ],

  // Key hints in the HUD (Spec 04 §2): what E would do now (package A4, player.js). Like every key hint label
  // (keyClose, keyChange, keySelect, keyConfirm, keyBack) capitalised, and never the name of a key (keyNames).
  hints: { figure: "Talk", door: "Open", gate: "Projects", sign: "Read" },

  // Pause menu and help (Spec 04 §14, package A4)
  pauseTitle: "Pause",
  pauseItems: { resume: "Resume", help: "Help", classic: "Classic view", movement: (name) => `Movement: ${name}`, rest: (name) => `Rest spot: ${name}` },
  // Movement modes of the player (G2, player.js MODES): name in the pause menu and one line about each
  movementNames: { free: "Free", corner: "Glide", snap: "Snap", grid: "Grid" },
  movementHints: {
    free: "Walk freely, diagonals too. Let go and your character stops right there.",
    corner: "Grid. Turns at once: your character glides diagonally onto the new row.",
    snap: "Grid. Turns at once: your character snaps to the middle of the tile.",
    grid: "Grid. Turns only at the middle of the next tile.",
  },
  // Rest spot in the movement mode free (third G2 user test, player.js drift): stay free, or drift slowly
  // onto the nearest tile after a while and sit there
  restNames: { free: "anywhere", tile: "nearest tile" },
  restHints: {
    free: "Your character stays right where it stopped and sits down there.",
    tile: (after, dur) => `After ${after} s idle, your character drifts to the nearest tile over ${dur} s and sits down.`,
    onlyFree: "Only with Movement: Free.",
  },
  keyChange: "Change",
  helpTitle: "Help",
  helpKeys: "Keys",
  helpKeysOr: " or ",   // between two keys of one action in the help ("- or /": "/" is a key there, not a separator)
  helpNoErrors: "No errors.",
  keySelect: "Select",
  keyConfirm: "Confirm",
  keyBack: "Back",
  // Actions of the key map (Spec 04 §1) as the help lists them
  actions: {
    walk: "Walk", run: "Run (hold)", interact: "Talk, use doors, signs, gates",
    terminal: "Nearest character's terminal", teleport: "Jump to the most urgent notice", answer: "Answer a notice",
    next_notice: "Cycle through notices", waypoint: "Show the way to the notice", mark_read: "Mark notice as read",
    overview: "Overview map", filter: "Filter", search: "Quick search",
    commands: "Commands", projects: "Projects", chronicle: "Chronicle", shell: "Open a shell", help: "Help",
    back: "Back / pause menu",
    project_new: "Project list: new project", project_change: "Project list: map or theme",
    classic: "Classic view and back", focus: "Keyboard back to the map (emergency)",
    close_terminal: "Close the terminal",
  },
  // Help (Spec 04 §14, package C4): three pages, left/right switch
  helpPages: { keys: "Keys", signs: "Signs", about: "About" },
  helpDialogKeys: (key) => `In the dialog view ${key} shows its own keys.`,
  helpLegend: [
    ["!", "needs you: a permission or a login"],
    ["?", "has a question for you"],
    ["✓", "done, not seen yet"],
    ["×", "has a problem (error)"],
    ["z", "sleeps"],
    ["…", "talks to someone"],
    ["→ 4", "the way to the chosen figure, in tiles"],
    ["Filter: …", "a filter is active; dimmed figures do not match"],
    ["3 · 1 · 2", "bottom right: working · waiting · done in every project"],
    ["⚠", "errors: listed on the page About"],
  ],
  helpVersions: "Versions",
  helpVersionRows: { app: "Herdr app", core: "Herdr core", mod: "Clankshire mod", build: "Content built" },
  helpProblems: "Problems",
  helpNoProblems: "No problems.",
  helpEmergency: (chord) => `Stuck? ${chord} gives the keyboard back to the map; tools/clankshire doctor checks the installation.`,
  helpUnknown: "unknown",
  alertHint: (key) => `${key}: help`,
  // Problems in words (package C4, alerts.js): the banner at the top and the help list them
  alerts: {
    manifest: (why) => `The world's content is missing or broken (${why}). Run tools/clankshire build and tools/clankshire install, then switch back.`,
    map_missing: (id, k) => `The map "${id}" of this project is missing; you are on the theme's start map. Choose another map with ${k.projects}, then ${k.change}.`,
    char_missing: (id) => `The character "${id}" is not in the content; a stand-in is shown. Check client.json or the clankshire.char label.`,
    file_broken: (name) => `${name} could not be read; the defaults apply. Your file is kept as ${name}.broken.`,
    hc_missing: "hc (herdr-core) was not found: quick answers and labels do not work. Check the Herdr installation.",
    core_down: (why) => `The Herdr core does not answer${why ? ` (${why})` : ""}: no agents are shown. Restart Herdr if it stays.`,
    boot: (why) => `The world could not start: ${why}`,
    stats: (why) => `The chronicle could not be updated (${why}); it shows older numbers. tools/clankshire stats --update tells more.`,
  },
  // The safe screen when no world can start (main.js, package C4)
  safe: {
    what: "The world cannot start. Herdr itself works: switch to the classic view and back once the content is fixed.",
    keys: (help, enter, chord) => `${help} help · ${enter} classic view · ${chord} classic view from anywhere`,
    helpTitle: "Help",
    classic: (chord) => `${chord}: classic view and back (keys.json).`,
    focus: (chord) => `${chord}: the keyboard back to the map (emergency).`,
    doctor: "tools/clankshire doctor checks tools, installation, keys and content.",
    versions: (app, core, mod, build) => `Herdr app ${app} · herdr-core ${core} · Clankshire ${mod} · content ${build}`,
  },
  // Key names as the user reads them
  keyNames: {
    up: "↑", down: "↓", left: "←", right: "→", updown: "↑↓", enter: "Enter", escape: "Esc", shift: "Shift",
    space: "Space", tab: "Tab", f1: "F1",
  },

  // Titles of the "needs you" notices (Spec 03 §7, Spec 04 §4), by the notice's `prompt` (pure/notices.js
  // parsePrompt kind). The notice UI looks them up when it draws (S.noticeTitles[notice.prompt]), not the `title`
  // stored in the notice, so a language switch shows at once.
  noticeTitles: {
    bash: "Run Bash?", update: "Edit file?", write: "Write file?", plan: "Approve plan?", answer: "Question",
  },

  // Dialog view (Spec 04 §5, package B3): talking to a character. The theme's texts (names, roles, greetings,
  // acknowledgements, activity words) come from the theme; these are the view's own words.
  dialog: {
    keyNames: { pageup: "PgUp", pagedown: "PgDn", "ctrl-q": "Ctrl+Q", "ctrl-t": "Ctrl+T", "shift-enter": "Shift+Enter" },
    states: {
      working: "working", blocked: "waiting for you", done: "done", error: "has a problem", idle: "free",
      starting: "getting ready", home: "at home",
    },
    leader: "Leader",
    you: "You",
    page: (i, n) => `${i}/${n}`,
    working: (word) => `${word}…`,
    workingPlain: "At work…",
    starting: (name) => `${name} is getting ready…`,
    noReply: "No reply yet.",
    taskHint: "Give a task: write it below and press Enter.",
    greeting: "Yes?",
    authTitle: "Login needed",
    blockedTitle: "Needs a decision",
    questionChoices: "Choices:",
    answerInTerminal: "This is answered in the terminal.",
    errorTitle: "Something went wrong",
    options: { yes: "Yes", no: "No", terminal: (key) => (key ? `Answer in the terminal (${key})` : "Answer in the terminal"),
      open: (key) => (key ? `Open the terminal (${key})` : "Open the terminal") },
    menuTitle: "Actions",
    menu: { terminal: "Open terminal", interrupt: "Interrupt", seen: "Mark as read", dismiss: "Dismiss",
      order: "Give a task", commands: "Commands", talk: "Talk to the leader", follow: "Follow me", unfollow: "Stop following" },
    menuEmpty: "No actions here.",
    confirm: {
      interrupt: (name) => `Interrupt ${name}?`,
      dismiss: (name) => `Dismiss ${name}? Its agent ends.`,
    },
    sending: "Sending…",
    sent: "Sent.",
    failed: (why) => `Did not work: ${why}`,
    replyTitle: "Reply",
    more: "▼ more",
    hint: (send, back) => `${send} send · ${back} back`,
    hintChoose: (keys, send, back) => `${keys} choose · ${send} confirm · ${back} back`,
    choiceTyped: "Text in the field: empty it first to choose an option.",
    errors: {
      no_source: "no agent source", no_agent: "no agent", empty: "nothing to send",
      blocked: "the agent waits for a decision", no_space: "No project yet: open a space first.",
      no_terminal: "no terminal", terminal_failed: "The terminal did not open.", no_answer: "no answer",
      exit: "the command failed",
      no_tool: "tools/clankshire is unknown here: run a clankshire command once (for example tools/clankshire roster)",
      leader_starting: "the leader is starting, try again in a moment",
      answered: "already answered", new_prompt: "a new question: look again",   // F1 (Spec 05 §5)
      unknown: "state unknown: open the terminal", relay_silent: "no answer from the relay: try again",   // F1
    },
    stillBlocked: "Still waiting after 5 s: open the terminal.",
    blockedSend: "Waiting for a decision: choose an option first.",
    noSpace: "No project yet: open a space first.",
    terminalFailed: "The terminal did not open.",
    gone: (name) => `${name} is gone`,
    waiting: (n) => `${n} waiting`,
    closeHint: (key) => `${key} closes`,
    helpTitle: "Keys of the dialog",
    keys: {
      send: "Send", newline: "New line", page: "Turn pages, history", choose: "Choose an option", terminal: "Real terminal",
      menu: "Actions", help: "This help", leave: "Leave",
    },
  },
  // Settings (Spec 04 §14, package M1): opened from the pause menu (later also from the start menu, M2). Every
  // change takes effect at once and lands in client.json; chords also in keys.json.
  settings: {
    title: "Settings",
    pauseItem: "Settings",
    sections: { keys: "Keys", language: "Language", movement: "Movement", display: "Display", world: "World", sound: "Sound" },
    rows: {
      lang: "Language", movement: "Movement", rest: "Rest spot", drift_after: "Drift after", drift_s: "Drift time",
      sit_after: "Sit down after", n: "Zoom", animations: "Animations", theme: "Default theme", char: "My character",
      name: "Player name", sounds_on: "Sounds", sounds_volume: "Sound volume", music_on: "Music",
      music_volume: "Music volume", notice_reminder: "Reminder sound", music_terminal_pause: "Pause music over a terminal",
      sound_steps: "Footstep sounds", reset_all: "Reset all keys",
      start_menu: "Start menu at launch",
      daynight: "Day and night", weather: "Weather", weather_place: "Weather place", life: "Life of the residents",
      levels: "Show levels",
      filter_tpl1: "Filter template 1", filter_tpl2: "Filter template 2", filter_tpl3: "Filter template 3",
    },
    weatherNames: { real: "real (place)", random: "random", off: "off" },
    noPlace: "(no place)",
    tplEmpty: "empty",
    tplSet: (n) => (n === 1 ? "1 condition" : `${n} conditions`),
    tplCleared: (n) => `Filter template ${n} cleared.`,
    tplSaved: (n) => `The active filter is now template ${n}.`,
    tplNoFilter: "No filter is active: set one with F first.",
    worldLater: (names) => `${names} come in a later version; the switches are saved now and work as soon as it is there.`,
    systemNames: { daynight: "Day and night", weather: "Weather", life: "Life of the residents" },
    langNames: { en: "English", de: "Deutsch" },
    on: "on",
    off: "off",
    auto: "automatic",
    animNames: { on: "On", hidden: "Pause when hidden", off: "Off" },
    never: "never",
    seconds: (n) => `${n} s`,
    percent: (n) => `${n} %`,
    factor: (n) => `${n}×`,
    themeDefault: (name) => `theme default (${name})`,
    noName: "(none)",
    driftOnlyTile: "Only with Rest spot: nearest tile and Movement: Free.",
    groups: { world: "World and menus", panel: "Project list", dialog: "Dialog view", chord: "Chords (keys.json, also in terminals)" },
    // The actions of the key list (input.js DEFAULT_KEYS, pure/dialog.js KEYS, the chords); an action without a
    // text here shows its id
    actions: {
      up: "Walk up / menu up", down: "Walk down / menu down", left: "Walk left", right: "Walk right",
      run: "Run (hold)", interact: "Talk, doors, confirm", terminal: "Nearest character's terminal",
      teleport: "Jump to the most urgent notice", answer1: "Answer 1", answer2: "Answer 2", answer3: "Answer 3",
      next_notice: "Next notice", overview: "Overview map", filter: "Filter", search: "Quick search",
      commands: "Commands", projects: "Projects", chronicle: "Chronicle", shell: "Own shell", help: "Help",
      back: "Pause menu / back", waypoint: "Show the way", mark_read: "Mark as read",
      dialog_send: "Send", dialog_newline: "New line", dialog_page_up: "Page back", dialog_page_down: "Page on",
      dialog_up: "Option up", dialog_down: "Option down", dialog_terminal: "Real terminal", dialog_help: "Help",
      dialog_menu: "Actions",
      focus: "Keyboard to the map (emergency)", close_terminal: "Close terminal, leave dialog",
      classic: "Classic view and back",
      project_new: "New project", project_change: "Map or theme of a project",
    },
    mods: { ctrl: "Ctrl", alt: "Alt", shift: "Shift", super: "Super", fn: "Fn" },
    keyNames: {
      pageup: "PgUp", pagedown: "PgDn", backspace: "Backspace", delete: "Del", home: "Home", end: "End",
      insert: "Ins", leftright: "←→",
    },
    add: "+",
    reset: "↺",
    noKey: "no key",
    guard: (keys) => `Always also ${keys}: they protect agents from closing a tab.`,
    slotHint: "←→ key, Enter change, Del remove; + adds a key, ↺ resets the action.",
    capture: (action) => `Press the new key for "${action}". Esc cancels.`,
    errors: {
      esc_dialog: "Rejected: Esc never works in the dialog view.",
      letter: "Rejected: single letters, digits and signs only for the world and menus.",
      needs_mod: "Rejected: a chord needs Ctrl, Alt or Super.",
      no_mods: "Rejected: keys of the world and menus work without Ctrl, Alt or Super.",
      fixed: (key) => `Rejected: ${key} is fixed.`,
      fcitx: "Rejected: Ctrl+Shift+U belongs to the input method.",
      empty: "Rejected: no key.",
      required: (action) => `Rejected: "${action}" needs at least one key, the menus use it.`,
      duplicate: (key, a, b) => `Rejected: ${key} would act as "${a}" and as "${b}" at once.`,
      taken: (key, action) => `Rejected: keys.json already binds ${key} to ${action}.`,
    },
    conflict: (key, actions) => `${key} already belongs to ${[].concat(actions).map((a) => `"${a}"`).join(" and ")}. Enter swaps, Esc cancels.`,
    swapped: (key, actions) => `${key} swapped with ${[].concat(actions).map((a) => `"${a}"`).join(" and ")}.`,
    set: (action, keys) => `${action}: ${keys}`,
    removed: (key, action) => `${key} removed from "${action}".`,
    resetOne: (action) => `"${action}" has its default keys again.`,
    resetAll: "All keys have their defaults again.",
    cancelled: "Cancelled.",
    keysFile: {
      loading: "Reading keys.json …",
      written: "Saved in keys.json.",
      unchanged: "keys.json already says so.",
      error: (why) => `keys.json not written: ${why}`,
      missing: (why) => `keys.json not readable, chords are not saved: ${why}`,
      blocked: "keys.json binds a chord to something else: that chord was left out.",
    },
    warn: {
      claude: (key) => `Warning: programs in the terminal (Claude Code, the shell) need ${key}.`,
      input: (key) => `Warning: the text field of the dialog view needs ${key} for editing.`,
      herdr: (key, action) => `Warning: Herdr binds ${key} (${action}); it may not arrive.`,
      hypr: (key) => `Warning: Hyprland binds ${key}; it does not reach Herdr.`,
    },
    hint: { open: "Open", change: "Change", key: "Key", remove: "Remove", back: "Back", type: "Enter saves · Esc cancels" },
  },
  // The own shell of a project (key C, Spec 04 §6): the name of its tab
  ownTent: "My tent",
  // The "needs you" notices at the top right (Spec 04 §4, package B4); the prompt titles are noticeTitles above.
  notices: {
    needs: (name) => `${name} needs you`,
    done: (name) => `${name} is done`,
    problem: (name) => `${name} has a problem`,
    message: "Message",
    auth: "Login needed",
    more: (n) => `+ ${n} more`,
    keys: { yes: "Yes", no: "No", terminal: "Terminal", go: "Go", way: "Show way", read: "Read", next: "Next", dismiss: "Dismiss" },
    sent: "Sent…",
    stillBlocked: "Did not work: open the terminal.",
    failed: (why) => `Did not work: ${why}`,
    travel: (name, project) => `${name} is in ${project}.`,
    noFigure: (name) => `${name} is not in this world.`,
    noTile: (name) => `No free spot next to ${name}.`,
    tiles: (n) => (n === 1 ? "1 tile" : `${n} tiles`),
    door: "door",
  },
  // The command menu (key O, Spec 04 §10, package C1, ui/dispatch.js): send a character off with a task; tab "Troop"
  dispatch: {
    title: "Commands",
    tabs: { orders: "Orders", troop: "Troop" },
    rows: { char: "Character", space: "Project", title: "Task name", task: "Task", mode: "Mode", folder: "Folder" },
    go: "Send off",
    next: (name) => (name ? `next free (${name})` : "next free (nobody)"),
    modes: { normal: "normal", plan: "plan", "accept-edits": "allow edits" },
    folderDefault: (folder) => (folder ? `project folder (${folder})` : "project folder"),
    empty: "(empty)",
    noFree: "Every resident is at work.",
    noTask: "Write a task first.",
    noSpace: "No project yet: open a space first.",
    started: (name) => `${name} is on the way.`,
    startFailed: (name, why) => `${name} could not start: ${why}`,
    leaderStarting: (name) => `${name} is getting ready…`,
    states: { free: "free", working: "working", waiting: "waiting", done: "done", starting: "starting", leader: "leader" },
    troopEmpty: "Nobody here.",
    troopRow: (name, state, task) => (task ? `${name} · ${state} · ${task}` : `${name} · ${state}`),
    editHint: "Enter saves · Esc cancels",
    keys: { tab: "Tab", change: "Change", edit: "Write", go: "Send off", teleport: "Go there", terminal: "Open terminal" },
    following: (name) => `${name} follows you.`,
    unfollowed: (name) => `${name} goes back to work.`,
  },
  // The start menu (package M2, ui/start.js): shown at the first start of the world after the app started
  start: {
    items: { continue: "Continue", choose: "Choose project / map", join: "Join a friend's session", settings: "Settings",
      classic: "Classic view" },
    lockedItem: (label) => `${label} (locked)`,
    hints: {
      choose: "The projects of this Herdr session and the maps of every theme.",
      settings: "Keys, language, movement, display and sound.",
      classic: "Switches to the normal Herdr layout; the same chord brings you back.",
    },
    continueHint: (map, project) => (project ? `Back to ${project}, ${map}, where you left off.` : `Back to ${map}, where you left off.`),
    joinLocked: "Joining a friend's session over the network comes with the multiplayer part (F0 to F2).",
    chooseTitle: "Choose project / map",
    projectsHead: "Projects in this session",
    noProjects: "No projects in this session",
    mapsHead: "Maps",
    agents: (n) => (n === 1 ? "1 agent" : `${n} agents`),
    projectRow: (name, agents, theme, map, isNew) => `${name} · ${agents} · ${theme} / ${map}${isNew ? " · new" : ""}`,
    mapRow: (map, theme) => `${map} · ${theme}`,
    projectHint: "Go there: the theme and map of this project.",
    newProjectHint: "Not set up yet: choose its theme and map first.",
    mapHint: "Visit this map without a fixed project.",
    noChoice: "Nothing to choose here.",
    setupTitle: (name) => `New project: ${name}`,
    setupRows: { theme: (name) => `Theme: ${name}`, map: (name) => `Map: ${name}`, go: "Start here" },
    setupHint: "Left and right change theme and map; the choice is saved for this project.",
    leftRight: "←/→",
  },
  // The project list (package C2, ui/projects.js; Spec 04 §11): P or a gate
  projects: {
    title: "Projects",
    shared: "Shared",
    local: "Local",
    none: "none",
    row: (name, map, theme, c, here, isNew) =>
      `${name} · ${map} (${theme}) · ${c.working} working · ${c.waiting} waiting · ${c.done} done${here ? " · you are here" : ""}${isNew ? " · new" : ""}`,
    keyTravel: "Travel",
    keyNew: "New project",
    keyChange: "Map or theme",
    hintTravel: (name) => `Travel to ${name}.`,
    hintHere: "You are here. N makes a new project, U changes this one's map or theme.",
    noProjects: "No projects in this session.",
    newTitle: "New project",
    newRows: { name: "Name", folder: "Folder", theme: (name) => `Theme: ${name}`, create: "Create" },
    namePlaceholder: "Name of the project",
    folderPlaceholder: "Folder (empty: your home folder)",
    newHint: "↑/↓ choose a line; type into the fields; ←/→ change the theme; Enter on Create makes the space and takes you there.",
    changeTitle: (name) => `Map or theme: ${name}`,
    changeRows: { theme: (name) => `Theme: ${name}`, map: (name) => `Map: ${name}`, save: "Save" },
    changeHint: "Left and right change theme and map; Save keeps it for this project.",
    msgs: {
      noName: "Give the project a name first.",
      creating: "Creating…",
      fake: "Recorded (test source): no space was made.",
      failed: (error) => `That did not work: ${error}`,
      saved: "Saved.",
      noSpace: "This project's space is gone.",
      busy: "Travelling already.",
    },
  },

  // Other players in the shared world (F1, Spec 05 §5). Names come from the network: shown as they are, cut short.
  presence: {
    away: "away",
    onIt: (names) => `${names} ${names.indexOf(", ") >= 0 ? "are" : "is"} on it`,
    alsoOpen: (names) => `also open by ${names}`,
    here: (names) => `${names} ${names.indexOf(", ") >= 0 ? "are" : "is"} here`,   // projects list (C2, ui/projects.js)
    player: "Player",
  },
  // The overview map (key M, Spec 04 §7, package C3, ui/overview.js)
  overview: {
    title: "Overview",
    here: (name) => `${name} (you are here)`,
    signs: { needs_you: "!", working: "»", done: "✓", idle: "·" },
    none: "No agents in this session.",
    noneFiltered: "No agent matches the filter.",
    noMini: "This map has no overview image.",
    keys: { teleport: "Go there", way: "Show way", terminal: "Terminal", filter: "Filter" },
    msgs: {
      nobody: "Nobody selected.",
      no_agent: (name) => `${name} is gone.`,
      no_figure: (name) => `${name} is not in this world.`,
      no_tile: (name) => `No free spot next to ${name}.`,
      no_space: (name) => `The project of ${name} is gone.`,
      busy: "Travelling already.",
      no_travel: "Travel is not possible here.",
      failed: (name) => `That did not work (${name}).`,
    },
  },
  // The filter (key F, Spec 04 §8, package C3, ui/filterpanel.js, systems/filter.js)
  filter: {
    title: "Filter",
    badge: (p) => {
      const parts = [];
      if (p.projects) parts.push(p.projects === 1 ? "1 project" : `${p.projects} projects`);
      if (p.states) parts.push(p.states === 1 ? "1 state" : `${p.states} states`);
      if (p.activities) parts.push(p.activities === 1 ? "1 activity" : `${p.activities} activities`);
      if (p.chars) parts.push(p.chars === 1 ? "1 character" : `${p.chars} characters`);
      if (p.text) parts.push(`"${p.text}"`);
      return `Filter: ${parts.join(", ")}`;
    },
    states: { needs_you: "needs me", working: "working", done: "done", idle: "free" },
    rows: { projects: "Projects", states: "State", activities: "Activity", chars: "Character", text: "Text",
      keepBlocked: "Show blocked always", template: "Save as template" },
    textEmpty: "(any)",
    on: "on",
    off: "off",
    slot: (n, saved) => (saved ? `${n} ✓` : `${n} –`),
    noOptions: "(none)",
    // load: the keys that load a template ("1–3 or Z/U/I"), clear: the keys that clear the filter ("0 or X")
    hint: (load, clear) => `Nothing chosen in a line means everything. ${load} load a template, ${clear} clears the filter.`,
    activeHint: (load, clear) => `Characters that do not match are dimmed in the world. ${load} load a template, ${clear} clears the filter.`,
    or: (a, b) => `${a} or ${b}`,
    editHint: "Enter keeps · Esc cancels",
    keys: { option: "Option", toggle: "On/off", load: "Load template", clear: "Clear" },
    msgs: {
      loaded: (n) => `Template ${n} loaded.`,
      empty: (n) => `Template ${n} is empty: save one first.`,
      cleared: "Filter cleared.",
      saved: (n) => `Saved as template ${n}.`,
    },
  },
  // The quick search (key - or /, Spec 04 §9, package C3, ui/finder.js)
  finder: {
    placeholder: "Name, task, project or place",
    none: "No match.",
    keys: { teleport: "Go there", list: "To the list", terminal: "Terminal", way: "Show way", type: "Type" },
  },
  // Life of the residents (package E2, Spec 04 §16, systems/life.js; the messenger's panel ui/news.js)
  life: {
    welcome: (n) => (n === 1 ? "Welcome back! One of your people is done and waits for you at the gate."
      : `Welcome back! ${n} of your people are done and wait for you at the gate.`),
    messengerName: "Builder of Herdr",
    news: {
      title: "News from Herdr",
      ready: (v) => `Herdr ${v} is ready. What is new:`,
      none: "No release notes.",
      restart: "Restart into the update",
      later: "Later",
      confirm: "Restart Herdr now into the update?",
      yes: "Yes, restart now",
      no: "No",
      failed: (e) => `The restart did not start: ${e}`,
    },
  },
  // The chronicle (key K, Spec 04 §13, package E3, ui/chronicle.js) and the levels (systems/stats.js, ui/tag.js)
  stats: {
    title: "Chronicle",
    tabs: { troop: "Troop", projects: "Projects" },
    ranges: { today: "Today", "7d": "7 days", all: "All time" },
    cols: { level: "Lvl", points: "Points", rounds: "Rounds", work: "Work", wait: "Waited", chars: "Characters" },
    tagLevel: (n) => `Lv ${n}`,
    levelUp: (name, n) => `${name} is now level ${n}`,
    toNext: (into, need) => `${into}/${need} to the next level`,
    duration: (h, m) => (h > 0 ? `${h} h ${m} min` : `${m} min`),
    empty: "Nothing done yet in this period.",
    loading: "Reading the chronicle …",
    error: (why) => `The chronicle could not be updated: ${why}`,
    noData: "No chronicle yet: it fills once agents with the Clankshire hook have finished rounds.",
    remote: "from the shared world",
    updated: (t) => `as of ${t}`,
    keys: { tab: "Tab", range: "Period", scroll: "Scroll" },
  },
  // Weather sign in the HUD (Spec 04 §2, §15, package E1, systems/weather.js): the weather shown now
  weather: {
    sign: { clear: "Clear", rain: "Rain", fog: "Fog", snow: "Snow" },
  },
};

export default S;
