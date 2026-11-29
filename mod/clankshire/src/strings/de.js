// strings/de.js - every text of the user interface in German (Spec 02 §1, Spec 04 §18). strings.js picks the
// language (client.json "lang", default English). Add new texts here and in en.js with the same keys and the same
// placeholders (function parameters), never inline; tests/unit/strings.test.mjs checks both tables.
const S = {
  title: "Clankshire",
  loading: "Lade die Welt …",
  noProject: "ohne Projekt",
  noMap: "keine Karte",
  manifestMissing: "Inhalte fehlen: tools/clankshire build und tools/clankshire install ausführen.",
  errorsSign: "Fehler",
  errorsCount: (n) => `${n} Fehler`,

  // HUD counters over all projects (Spec 04 §2): "3 arbeiten · 1 wartet · 2 fertig"
  counter: (working, waiting, done) => `${working} arbeiten · ${waiting} wartet · ${done} fertig`,
  clock: (d) => `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`,

  // Name tags (Spec 04 §3)
  tagWaiting: "wartet auf dich",
  tagDone: "fertig",
  tagError: "Fehler",
  tagTaskMax: 28,
  bubbles: { permission: "!", auth: "!", question: "?", done: "✓", error: "×", sleep: "z" },

  // Test figures from debug:spawn
  testFigure: (n) => `Test ${n}`,

  // Test panel (debug:open:test)
  testPanelTitle: "Testfenster",
  testPanelText: "Das Panel-Gerüst funktioniert. Esc oder debug:close schließt.",
  keyClose: "schließen",

  // Debug overlay (debug:set:debug_overlay:true)
  debugLines: (i) => [
    `N ${i.N} · Skalierung ${i.scale} (${i.how}) · Zoom ${i.zoom}`,
    `Karte ${i.map} · Kamera ${i.camera.x},${i.camera.y} · Figuren ${i.figures}`,
    `Zeichnungen ${i.renders} · Takt ${i.anim ? "an" : "aus"} · Fehler ${i.errors}`,
  ],

  // Key hints in the HUD (Spec 04 §2): what E would do now (package A4, player.js)
  hints: { figure: "ansprechen", door: "eintreten", gate: "Projekte", sign: "lesen" },

  // Pause menu and help (Spec 04 §14, package A4)
  pauseTitle: "Pause",
  pauseItems: { resume: "Weiter", help: "Hilfe", classic: "Klassische Ansicht", movement: (name) => `Bewegung: ${name}`, rest: (name) => `Ruheplatz: ${name}` },
  // Movement modes of the player (G2, player.js MODES): name in the pause menu and one line about each
  movementNames: { free: "Frei", corner: "Gleiten", snap: "Springen", grid: "Raster" },
  movementHints: {
    free: "Frei laufen, auch schräg. Beim Loslassen bleibt die Figur genau dort stehen.",
    corner: "Raster. Abbiegen sofort: die Figur gleitet schräg auf die neue Reihe.",
    snap: "Raster. Abbiegen sofort: die Figur springt auf die Kachelmitte.",
    grid: "Raster. Abbiegen erst an der nächsten Kachelmitte.",
  },
  // Resting place in the movement mode free (third G2 user test, player.js drift): stay free, or drift slowly
  // onto the nearest tile after a while and sit there
  restNames: { free: "frei", tile: "zur Kachel" },
  restHints: {
    free: "Die Figur bleibt stehen, wo sie ist, und setzt sich dort.",
    tile: (after, dur) => `Nach ${after} s ohne Eingabe gleitet die Figur in ${dur} s langsam auf die nächste Kachel und setzt sich.`,
    onlyFree: "Gilt nur für die Bewegung „Frei“.",
  },
  keyChange: "ändern",
  helpTitle: "Hilfe",
  helpKeys: "Tasten",
  helpKeysOr: " oder ",
  helpNoErrors: "Keine Fehler.",
  keySelect: "wählen",
  keyConfirm: "bestätigen",
  keyBack: "zurück",
  // Actions of the key map (Spec 04 §1) as the help lists them
  actions: {
    walk: "Laufen", run: "Rennen (halten)", interact: "Ansprechen, Tür, Schild, Tor",
    terminal: "Terminal der nächsten Figur", teleport: "Zum dringendsten Hinweis", answer: "Hinweis beantworten",
    next_notice: "Hinweise durchgehen", waypoint: "Weg zum Hinweis zeigen", mark_read: "Hinweis als gelesen markieren",
    overview: "Übersichtskarte", filter: "Filter", search: "Schnellsuche",
    commands: "Befehle", projects: "Projekte", chronicle: "Chronik", shell: "Eigenes Terminal", help: "Hilfe",
    back: "Zurück, Pausenmenü",
    project_new: "Projektliste: neues Projekt", project_change: "Projektliste: Karte oder Thema",
    classic: "Klassische Ansicht und zurück", focus: "Tastatur zurück auf die Karte (Notfall)",
    close_terminal: "Terminal schließen",
  },
  // Hilfe (Spec 04 §14, Paket C4): drei Seiten, links/rechts wechselt
  helpPages: { keys: "Tasten", signs: "Zeichen", about: "Über" },
  helpDialogKeys: (key) => `In der Dialogansicht zeigt ${key} ihre eigenen Tasten.`,
  helpLegend: [
    ["!", "braucht dich: eine Erlaubnis oder eine Anmeldung"],
    ["?", "hat eine Frage an dich"],
    ["✓", "fertig, noch nicht angesehen"],
    ["×", "hat ein Problem (Fehler)"],
    ["z", "schläft"],
    ["…", "redet mit jemandem"],
    ["→ 4", "der Weg zur gewählten Figur, in Kacheln"],
    ["Filter: …", "ein Filter ist aktiv; abgedunkelte Figuren passen nicht"],
    ["3 · 1 · 2", "unten rechts: arbeiten · warten · fertig in allen Projekten"],
    ["⚠", "Fehler: stehen auf der Seite Über"],
  ],
  helpVersions: "Versionen",
  helpVersionRows: { app: "Herdr-App", core: "Herdr-Core", mod: "Clankshire-Mod", build: "Inhalte gebaut" },
  helpProblems: "Probleme",
  helpNoProblems: "Keine Probleme.",
  helpEmergency: (chord) => `Hängt etwas? ${chord} gibt der Karte die Tastatur zurück; tools/clankshire doctor prüft die Installation.`,
  helpUnknown: "unbekannt",
  alertHint: (key) => `${key}: Hilfe`,
  // Probleme in Worten (Paket C4, alerts.js): das Band oben und die Hilfe zeigen sie
  alerts: {
    manifest: (why) => `Die Inhalte der Welt fehlen oder sind kaputt (${why}). tools/clankshire build und tools/clankshire install ausführen, dann zurückwechseln.`,
    map_missing: (id, k) => `Die Karte „${id}“ dieses Projekts fehlt; du stehst auf der Startkarte des Themas. Mit ${k.projects}, dann ${k.change} eine andere Karte wählen.`,
    char_missing: (id) => `Die Figur „${id}“ gibt es in den Inhalten nicht; ein Ersatz wird gezeigt. client.json oder das Label clankshire.char prüfen.`,
    file_broken: (name) => `${name} ließ sich nicht lesen; es gelten die Standardwerte. Deine Datei liegt als ${name}.broken daneben.`,
    hc_missing: "hc (herdr-core) wurde nicht gefunden: Schnellantworten und Labels gehen nicht. Die Herdr-Installation prüfen.",
    core_down: (why) => `Der Herdr-Core antwortet nicht${why ? ` (${why})` : ""}: keine Agenten zu sehen. Herdr neu starten, wenn es bleibt.`,
    boot: (why) => `Die Welt konnte nicht starten: ${why}`,
    stats: (why) => `Die Chronik ließ sich nicht aktualisieren (${why}); sie zeigt ältere Zahlen. tools/clankshire stats --update sagt mehr.`,
  },
  // Der Notbildschirm, wenn keine Welt starten kann (main.js, Paket C4)
  safe: {
    what: "Die Welt kann nicht starten. Herdr selbst geht: in die klassische Ansicht wechseln und zurück, sobald die Inhalte stimmen.",
    keys: (help, enter, chord) => `${help} Hilfe · ${enter} klassische Ansicht · ${chord} klassische Ansicht von überall`,
    helpTitle: "Hilfe",
    classic: (chord) => `${chord}: klassische Ansicht und zurück (keys.json).`,
    focus: (chord) => `${chord}: die Tastatur zurück auf die Karte (Notfall).`,
    doctor: "tools/clankshire doctor prüft Werkzeuge, Installation, Tasten und Inhalte.",
    versions: (app, core, mod, build) => `Herdr-App ${app} · herdr-core ${core} · Clankshire ${mod} · Inhalte ${build}`,
  },
  // Key names as the user reads them
  keyNames: {
    up: "↑", down: "↓", left: "←", right: "→", updown: "↑↓", enter: "Enter", escape: "Esc", shift: "Umschalt",
    space: "Leertaste", tab: "Tab", f1: "F1",
  },

  // Titles of the "braucht dich" notices (Spec 03 §7, Spec 04 §4), by the notice's `prompt` (pure/notices.js
  // parsePrompt kind). The notice UI looks them up when it draws (S.noticeTitles[notice.prompt]), not the `title`
  // stored in the notice, so a language switch shows at once.
  noticeTitles: {
    bash: "Bash ausführen?", update: "Datei ändern?", write: "Datei schreiben?", plan: "Plan freigeben?", answer: "Frage",
  },

  // Dialogansicht (Spec 04 §5, Paket B3): Gespräch mit einer Figur. Namen, Rollen, Begrüßungen, Bestätigungen und
  // Tätigkeitswörter kommen aus dem Theme; hier stehen die Wörter der Ansicht selbst.
  dialog: {
    keyNames: { pageup: "Bild↑", pagedown: "Bild↓", "ctrl-q": "Strg+Q", "ctrl-t": "Strg+T", "shift-enter": "Umschalt+Enter" },
    states: {
      working: "arbeitet", blocked: "wartet auf dich", done: "fertig", error: "hat ein Problem", idle: "frei",
      starting: "macht sich bereit", home: "zu Hause",
    },
    leader: "Leitung",
    you: "Du",
    page: (i, n) => `${i}/${n}`,
    working: (word) => `${word} …`,
    workingPlain: "Bei der Arbeit …",
    starting: (name) => `${name} macht sich bereit …`,
    noReply: "Noch keine Antwort.",
    taskHint: "Gib einen Auftrag: unten schreiben, Enter drücken.",
    greeting: "Ja?",
    authTitle: "Anmeldung nötig",
    blockedTitle: "Braucht eine Entscheidung",
    questionChoices: "Auswahl:",
    answerInTerminal: "Das wird im Terminal beantwortet.",
    errorTitle: "Etwas ist schiefgegangen",
    options: { yes: "Ja", no: "Nein", terminal: (key) => (key ? `Im Terminal antworten (${key})` : "Im Terminal antworten"),
      open: (key) => (key ? `Terminal öffnen (${key})` : "Terminal öffnen") },
    menuTitle: "Aktionen",
    menu: { terminal: "Terminal öffnen", interrupt: "Unterbrechen", seen: "Gelesen", dismiss: "Entlassen",
      order: "Auftrag geben", commands: "Befehle", talk: "Mit der Leitung sprechen", follow: "Folge mir", unfollow: "Nicht mehr folgen" },
    menuEmpty: "Hier gibt es keine Aktionen.",
    confirm: {
      interrupt: (name) => `${name} unterbrechen?`,
      dismiss: (name) => `${name} entlassen? Der Agent endet.`,
    },
    sending: "Wird gesendet …",
    sent: "Gesendet.",
    failed: (why) => `Hat nicht geklappt: ${why}`,
    replyTitle: "Antwort",
    more: "▼ weiter",
    hint: (send, back) => `${send} senden · ${back} zurück`,
    hintChoose: (keys, send, back) => `${keys} wählen · ${send} bestätigen · ${back} zurück`,
    choiceTyped: "Text im Feld: erst leeren, dann eine Option wählen.",
    errors: {
      no_source: "keine Agenten-Quelle", no_agent: "kein Agent", empty: "nichts zu senden",
      blocked: "der Agent wartet auf eine Entscheidung", no_space: "Noch kein Projekt: erst einen Space öffnen.",
      no_terminal: "kein Terminal", terminal_failed: "Das Terminal ging nicht auf.", no_answer: "keine Antwort",
      exit: "der Befehl ist fehlgeschlagen",
      no_tool: "tools/clankshire ist hier unbekannt: einmal einen clankshire-Befehl ausführen (zum Beispiel tools/clankshire roster)",
      leader_starting: "die Leitung startet gerade, gleich noch einmal versuchen",
      answered: "bereits beantwortet", new_prompt: "neue Rückfrage: noch einmal ansehen",   // F1 (Spec 05 §5)
      unknown: "Zustand unbekannt: Terminal öffnen", relay_silent: "keine Antwort vom Dienst: noch einmal versuchen",   // F1
    },
    stillBlocked: "Wartet nach 5 s noch: Terminal öffnen.",
    blockedSend: "Wartet auf eine Entscheidung: erst eine Option wählen.",
    noSpace: "Noch kein Projekt: erst einen Space öffnen.",
    terminalFailed: "Das Terminal ging nicht auf.",
    gone: (name) => `${name} ist gegangen`,
    waiting: (n) => `${n} warten`,
    closeHint: (key) => `${key} schließt`,
    helpTitle: "Tasten der Dialogansicht",
    keys: {
      send: "Senden", newline: "Neue Zeile", page: "Blättern, Verlauf", choose: "Option wählen", terminal: "Echtes Terminal",
      menu: "Aktionen", help: "Diese Hilfe", leave: "Verlassen",
    },
  },
  // Einstellungen (Spec 04 §14, Paket M1): aus dem Pausenmenü (später auch aus dem Startmenü, M2). Jede Änderung
  // wirkt sofort und steht in client.json; Akkorde zusätzlich in keys.json.
  settings: {
    title: "Einstellungen",
    pauseItem: "Einstellungen",
    sections: { keys: "Tasten", language: "Sprache", movement: "Bewegung", display: "Darstellung", world: "Welt", sound: "Ton" },
    rows: {
      lang: "Sprache", movement: "Bewegung", rest: "Ruheplatz", drift_after: "Hingleiten nach", drift_s: "Hingleiten dauert",
      sit_after: "Hinsetzen nach", n: "Vergrößerung", animations: "Animationen", theme: "Standard-Theme",
      char: "Eigene Figur", name: "Spielername", sounds_on: "Töne", sounds_volume: "Lautstärke Töne", music_on: "Musik",
      music_volume: "Lautstärke Musik", notice_reminder: "Erinnerungston", music_terminal_pause: "Musik pausiert bei Terminal",
      sound_steps: "Schrittgeräusche", reset_all: "Alle Tasten zurücksetzen",
      start_menu: "Startmenü beim Start",
      daynight: "Tag und Nacht", weather: "Wetter", weather_place: "Wetter-Ort", life: "Eigenleben der Bewohner",
      levels: "Stufen anzeigen",
      filter_tpl1: "Filter-Vorlage 1", filter_tpl2: "Filter-Vorlage 2", filter_tpl3: "Filter-Vorlage 3",
    },
    weatherNames: { real: "echt (Ort)", random: "zufällig", off: "aus" },
    noPlace: "(kein Ort)",
    tplEmpty: "leer",
    tplSet: (n) => (n === 1 ? "1 Bedingung" : `${n} Bedingungen`),
    tplCleared: (n) => `Filter-Vorlage ${n} gelöscht.`,
    tplSaved: (n) => `Der aktive Filter ist jetzt Vorlage ${n}.`,
    tplNoFilter: "Kein Filter aktiv: erst mit F einen setzen.",
    worldLater: (names) => `${names} kommt in einer späteren Version; die Schalter werden jetzt gespeichert und wirken, sobald es da ist.`,
    systemNames: { daynight: "Tag und Nacht", weather: "Wetter", life: "Eigenleben der Bewohner" },
    langNames: { en: "English", de: "Deutsch" },
    on: "an",
    off: "aus",
    auto: "automatisch",
    animNames: { on: "An", hidden: "Pause, wenn verborgen", off: "Aus" },
    never: "nie",
    seconds: (n) => `${n} s`,
    percent: (n) => `${n} %`,
    factor: (n) => `${n}×`,
    themeDefault: (name) => `Standard des Themes (${name})`,
    noName: "(keiner)",
    driftOnlyTile: "Nur mit Ruheplatz: zur Kachel und Bewegung: Frei.",
    groups: { world: "Welt und Menüs", panel: "Projektliste", dialog: "Dialogansicht", chord: "Akkorde (keys.json, auch im Terminal)" },
    // Die Aktionen der Tastenliste (input.js DEFAULT_KEYS, pure/dialog.js KEYS, die Akkorde); eine Aktion ohne Text
    // hier zeigt ihre Kennung
    actions: {
      up: "Hoch gehen / Menü hoch", down: "Runter gehen / Menü runter", left: "Links gehen", right: "Rechts gehen",
      run: "Rennen (halten)", interact: "Ansprechen, Türen, bestätigen", terminal: "Terminal der nächsten Figur",
      teleport: "Zum dringendsten Hinweis", answer1: "Antwort 1", answer2: "Antwort 2", answer3: "Antwort 3",
      next_notice: "Nächster Hinweis", overview: "Übersichtskarte", filter: "Filter", search: "Schnellsuche",
      commands: "Befehle", projects: "Projekte", chronicle: "Chronik", shell: "Eigene Shell", help: "Hilfe",
      back: "Pausenmenü / zurück", waypoint: "Weg zeigen", mark_read: "Als gelesen markieren",
      dialog_send: "Senden", dialog_newline: "Neue Zeile", dialog_page_up: "Zurückblättern", dialog_page_down: "Weiterblättern",
      dialog_up: "Option hoch", dialog_down: "Option runter", dialog_terminal: "Echtes Terminal", dialog_help: "Hilfe",
      dialog_menu: "Aktionen",
      focus: "Tastatur auf die Karte (Notfall)", close_terminal: "Terminal schließen, Dialog verlassen",
      classic: "Klassische Ansicht und zurück",
      project_new: "Neues Projekt", project_change: "Karte oder Thema eines Projekts",
    },
    mods: { ctrl: "Strg", alt: "Alt", shift: "Umschalt", super: "Super", fn: "Fn" },
    keyNames: {
      pageup: "Bild↑", pagedown: "Bild↓", backspace: "Rücktaste", delete: "Entf", home: "Pos1", end: "Ende",
      insert: "Einfg", leftright: "←→",
    },
    add: "+",
    reset: "↺",
    noKey: "keine Taste",
    guard: (keys) => `Immer zusätzlich ${keys}: Sie schützen Agenten vor dem Schließen eines Tabs.`,
    slotHint: "←→ Taste, Enter ändern, Entf entfernen; + fügt eine Taste hinzu, ↺ setzt die Aktion zurück.",
    capture: (action) => `Neue Taste für „${action}“ drücken. Esc bricht ab.`,
    errors: {
      esc_dialog: "Abgewiesen: Esc wirkt in der Dialogansicht nie.",
      letter: "Abgewiesen: Einzelne Buchstaben, Ziffern und Zeichen nur für die Welt und Menüs.",
      needs_mod: "Abgewiesen: Ein Akkord braucht Strg, Alt oder Super.",
      no_mods: "Abgewiesen: Tasten der Welt und der Menüs wirken ohne Strg, Alt oder Super.",
      fixed: (key) => `Abgewiesen: ${key} ist fest vergeben.`,
      fcitx: "Abgewiesen: Strg+Umschalt+U gehört der Eingabemethode.",
      empty: "Abgewiesen: keine Taste.",
      required: (action) => `Abgewiesen: „${action}“ braucht mindestens eine Taste, die Menüs brauchen sie.`,
      duplicate: (key, a, b) => `Abgewiesen: ${key} wäre zugleich „${a}“ und „${b}“.`,
      taken: (key, action) => `Abgewiesen: keys.json belegt ${key} schon mit ${action}.`,
    },
    conflict: (key, actions) => `${key} gehört schon zu ${[].concat(actions).map((a) => `„${a}“`).join(" und ")}. Enter tauscht, Esc bricht ab.`,
    swapped: (key, actions) => `${key} mit ${[].concat(actions).map((a) => `„${a}“`).join(" und ")} getauscht.`,
    set: (action, keys) => `${action}: ${keys}`,
    removed: (key, action) => `${key} aus „${action}“ entfernt.`,
    resetOne: (action) => `„${action}“ hat wieder die Standardtasten.`,
    resetAll: "Alle Tasten haben wieder ihre Standardwerte.",
    cancelled: "Abgebrochen.",
    keysFile: {
      loading: "Lese keys.json …",
      written: "In keys.json gespeichert.",
      unchanged: "keys.json sagt das schon.",
      error: (why) => `keys.json nicht geschrieben: ${why}`,
      missing: (why) => `keys.json nicht lesbar, Akkorde werden nicht gespeichert: ${why}`,
      blocked: "keys.json belegt einen Akkord anders: dieser Akkord wurde ausgelassen.",
    },
    warn: {
      claude: (key) => `Warnung: Programme im Terminal (Claude Code, die Shell) brauchen ${key}.`,
      input: (key) => `Warnung: Das Textfeld der Dialogansicht braucht ${key} zum Bearbeiten.`,
      herdr: (key, action) => `Warnung: Herdr belegt ${key} (${action}); die Taste kommt womöglich nicht an.`,
      hypr: (key) => `Warnung: Hyprland belegt ${key}; die Taste erreicht Herdr nicht.`,
    },
    hint: { open: "Öffnen", change: "Ändern", key: "Taste", remove: "Entfernen", back: "Zurück", type: "Enter speichert · Esc bricht ab" },
  },
  // Eigene Shell eines Projekts (Taste C, Spec 04 §6): Name ihres Tabs
  ownTent: "Eigenes Zelt",
  // Die Hinweise „braucht dich“ oben rechts (Spec 04 §4, Paket B4); die Titel der Rückfragen stehen in noticeTitles.
  notices: {
    needs: (name) => `${name} braucht dich`,
    done: (name) => `${name} ist fertig`,
    problem: (name) => `${name} hat ein Problem`,
    message: "Meldung",
    auth: "Anmeldung nötig",
    more: (n) => `+ ${n} weitere`,
    keys: { yes: "Ja", no: "Nein", terminal: "Terminal", go: "hin", way: "Weg zeigen", read: "gelesen", next: "nächster", dismiss: "weg" },
    sent: "gesendet …",
    stillBlocked: "Hat nicht geklappt: Terminal öffnen.",
    failed: (why) => `Hat nicht geklappt: ${why}`,
    travel: (name, project) => `${name} ist in ${project}.`,
    noFigure: (name) => `${name} ist nicht in dieser Welt.`,
    noTile: (name) => `Kein freier Platz neben ${name}.`,
    tiles: (n) => (n === 1 ? "1 Kachel" : `${n} Kacheln`),
    door: "Tür",
  },
  // Das Befehlsmenü (Taste O, Spec 04 §10, Paket C1, ui/dispatch.js): eine Figur mit einem Auftrag losschicken; Reiter „Truppe“
  dispatch: {
    title: "Befehle",
    tabs: { orders: "Befehle", troop: "Truppe" },
    rows: { char: "Figur", space: "Projekt", title: "Aufgabenname", task: "Aufgabe", mode: "Modus", folder: "Ordner" },
    go: "Losschicken",
    next: (name) => (name ? `nächste freie (${name})` : "nächste freie (niemand)"),
    modes: { normal: "Normal", plan: "Plan", "accept-edits": "Änderungen erlauben" },
    folderDefault: (folder) => (folder ? `Projektordner (${folder})` : "Projektordner"),
    empty: "(leer)",
    noFree: "Alle Bewohner sind bei der Arbeit.",
    noTask: "Erst eine Aufgabe schreiben.",
    noSpace: "Noch kein Projekt: zuerst einen Space öffnen.",
    started: (name) => `${name} ist unterwegs.`,
    startFailed: (name, why) => `${name} konnte nicht starten: ${why}`,
    leaderStarting: (name) => `${name} macht sich bereit …`,
    states: { free: "frei", working: "arbeitet", waiting: "wartet", done: "fertig", starting: "startet", leader: "Leitung" },
    troopEmpty: "Niemand hier.",
    troopRow: (name, state, task) => (task ? `${name} · ${state} · ${task}` : `${name} · ${state}`),
    editHint: "Enter speichert · Esc bricht ab",
    keys: { tab: "Reiter", change: "Ändern", edit: "Schreiben", go: "Losschicken", teleport: "Hingehen", terminal: "Terminal öffnen" },
    following: (name) => `${name} folgt dir.`,
    unfollowed: (name) => `${name} geht zurück an die Arbeit.`,
  },
  // Das Startmenü (Paket M2, ui/start.js): beim ersten Start der Welt nach dem App-Start
  start: {
    items: { continue: "Fortsetzen", choose: "Projekt / Karte wählen", join: "Sitzung beitreten", settings: "Einstellungen",
      classic: "Klassische Ansicht" },
    lockedItem: (label) => `${label} (gesperrt)`,
    hints: {
      choose: "Die Projekte dieser Herdr-Sitzung und die Karten aller Themes.",
      settings: "Tasten, Sprache, Bewegung, Darstellung und Ton.",
      classic: "Wechselt auf das normale Herdr-Layout; derselbe Akkord führt zurück.",
    },
    continueHint: (map, project) => (project ? `Zurück zu ${project}, ${map}, wo du aufgehört hast.` : `Zurück nach ${map}, wo du aufgehört hast.`),
    joinLocked: "Beitreten über das Netz kommt mit dem Mehrspieler-Teil (F0 bis F2).",
    chooseTitle: "Projekt / Karte wählen",
    projectsHead: "Projekte dieser Sitzung",
    noProjects: "Keine Projekte in dieser Sitzung",
    mapsHead: "Karten",
    agents: (n) => (n === 1 ? "1 Agent" : `${n} Agenten`),
    projectRow: (name, agents, theme, map, isNew) => `${name} · ${agents} · ${theme} / ${map}${isNew ? " · neu" : ""}`,
    mapRow: (map, theme) => `${map} · ${theme}`,
    projectHint: "Hinreisen: Theme und Karte dieses Projekts.",
    newProjectHint: "Noch nicht eingerichtet: erst Theme und Karte wählen.",
    mapHint: "Diese Karte ohne festes Projekt besuchen.",
    noChoice: "Hier gibt es nichts zu wählen.",
    setupTitle: (name) => `Neues Projekt: ${name}`,
    setupRows: { theme: (name) => `Theme: ${name}`, map: (name) => `Karte: ${name}`, go: "Hier beginnen" },
    setupHint: "Links und rechts ändern Theme und Karte; die Wahl wird für dieses Projekt gespeichert.",
    leftRight: "←/→",
  },
  // Die Projektliste (Paket C2, ui/projects.js; Spec 04 §11): P oder ein Tor
  projects: {
    title: "Projekte",
    shared: "Geteilt",
    local: "Lokal",
    none: "keine",
    row: (name, map, theme, c, here, isNew) =>
      `${name} · ${map} (${theme}) · ${c.working} arbeitet · ${c.waiting} wartet · ${c.done} fertig${here ? " · du bist hier" : ""}${isNew ? " · neu" : ""}`,
    keyTravel: "Reisen",
    keyNew: "Neues Projekt",
    keyChange: "Karte oder Thema",
    hintTravel: (name) => `Nach ${name} reisen.`,
    hintHere: "Du bist hier. N legt ein neues Projekt an, U ändert Karte oder Thema dieses Projekts.",
    noProjects: "Keine Projekte in dieser Sitzung.",
    newTitle: "Neues Projekt",
    newRows: { name: "Name", folder: "Ordner", theme: (name) => `Thema: ${name}`, create: "Anlegen" },
    namePlaceholder: "Name des Projekts",
    folderPlaceholder: "Ordner (leer: dein Home-Ordner)",
    newHint: "↑/↓ Zeile wählen; in die Felder tippen; ←/→ ändert das Thema; Enter auf „Anlegen“ legt den Space an und bringt dich hin.",
    changeTitle: (name) => `Karte oder Thema: ${name}`,
    changeRows: { theme: (name) => `Thema: ${name}`, map: (name) => `Karte: ${name}`, save: "Speichern" },
    changeHint: "Links und rechts ändern Thema und Karte; Speichern behält es für dieses Projekt.",
    msgs: {
      noName: "Gib dem Projekt zuerst einen Namen.",
      creating: "Wird angelegt…",
      fake: "Aufgezeichnet (Testquelle): kein Space angelegt.",
      failed: (error) => `Das ging nicht: ${error}`,
      saved: "Gespeichert.",
      noSpace: "Der Space dieses Projekts ist weg.",
      busy: "Die Reise läuft schon.",
    },
  },

  // Mitspieler in der geteilten Welt (F1, Spec 05 §5). Namen kommen aus dem Netz: so gezeigt, wie sie sind, gekürzt.
  presence: {
    away: "abwesend",
    onIt: (names) => `${names} ${names.indexOf(", ") >= 0 ? "sind" : "ist"} dran`,
    alsoOpen: (names) => `auch geöffnet von ${names}`,
    here: (names) => `${names} ${names.indexOf(", ") >= 0 ? "sind" : "ist"} hier`,   // Projektliste (C2, ui/projects.js)
    player: "Spieler",
  },
  // Die Übersichtskarte (Taste M, Spec 04 §7, Paket C3, ui/overview.js)
  overview: {
    title: "Übersicht",
    here: (name) => `${name} (du bist hier)`,
    signs: { needs_you: "!", working: "»", done: "✓", idle: "·" },
    none: "Keine Agenten in dieser Sitzung.",
    noneFiltered: "Kein Agent passt zum Filter.",
    noMini: "Diese Karte hat kein Übersichtsbild.",
    keys: { teleport: "hingehen", way: "Weg zeigen", terminal: "Terminal öffnen", filter: "filtern" },
    msgs: {
      nobody: "Niemand gewählt.",
      no_agent: (name) => `${name} ist weg.`,
      no_figure: (name) => `${name} ist nicht in dieser Welt.`,
      no_tile: (name) => `Kein freier Platz neben ${name}.`,
      no_space: (name) => `Das Projekt von ${name} ist weg.`,
      busy: "Die Reise läuft schon.",
      no_travel: "Reisen geht hier nicht.",
      failed: (name) => `Das ging nicht (${name}).`,
    },
  },
  // Der Filter (Taste F, Spec 04 §8, Paket C3, ui/filterpanel.js, systems/filter.js)
  filter: {
    title: "Filter setzen",
    badge: (p) => {
      const parts = [];
      if (p.projects) parts.push(p.projects === 1 ? "1 Projekt" : `${p.projects} Projekte`);
      if (p.states) parts.push(p.states === 1 ? "1 Zustand" : `${p.states} Zustände`);
      if (p.activities) parts.push(p.activities === 1 ? "1 Tätigkeit" : `${p.activities} Tätigkeiten`);
      if (p.chars) parts.push(p.chars === 1 ? "1 Figur" : `${p.chars} Figuren`);
      if (p.text) parts.push(`„${p.text}“`);
      return `Filter: ${parts.join(", ")}`;
    },
    states: { needs_you: "braucht mich", working: "arbeitet", done: "fertig", idle: "frei" },
    rows: { projects: "Projekte", states: "Zustand", activities: "Tätigkeit", chars: "Figur", text: "Freitext",
      keepBlocked: "Blockierte immer zeigen", template: "Als Vorlage speichern" },
    textEmpty: "(beliebig)",
    on: "an",
    off: "aus",
    slot: (n, saved) => (saved ? `${n} ✓` : `${n} –`),
    noOptions: "(keine)",
    // load: die Tasten, die eine Vorlage laden („1–3 oder Z/U/I“), clear: die Tasten, die den Filter löschen („0 oder X“)
    hint: (load, clear) => `Nichts gewählt in einer Zeile heißt alles. ${load} laden eine Vorlage, ${clear} löscht den Filter.`,
    activeHint: (load, clear) => `Figuren, die nicht passen, sind in der Welt abgedunkelt. ${load} laden eine Vorlage, ${clear} löscht den Filter.`,
    or: (a, b) => `${a} oder ${b}`,
    editHint: "Enter übernimmt · Esc bricht ab",
    keys: { option: "Auswahl", toggle: "an/aus", load: "Vorlage laden", clear: "löschen" },
    msgs: {
      loaded: (n) => `Vorlage ${n} geladen.`,
      empty: (n) => `Vorlage ${n} ist leer: erst eine speichern.`,
      cleared: "Filter gelöscht.",
      saved: (n) => `Als Vorlage ${n} gespeichert.`,
    },
  },
  // Die Schnellsuche (Taste - oder /, Spec 04 §9, Paket C3, ui/finder.js)
  finder: {
    placeholder: "Name, Aufgabe, Projekt oder Ort",
    none: "Kein Treffer.",
    keys: { teleport: "hingehen", list: "zur Liste", terminal: "Terminal öffnen", way: "Weg zeigen", type: "tippen" },
  },
  // Eigenleben der Bewohner (Paket E2, Spec 04 §16, systems/life.js; das Panel des Boten ui/news.js)
  life: {
    welcome: (n) => (n === 1 ? "Willkommen zurück! Eine deiner Leute ist fertig und wartet am Tor auf dich."
      : `Willkommen zurück! ${n} deiner Leute sind fertig und warten am Tor auf dich.`),
    messengerName: "Erbauer von Herdr",
    news: {
      title: "Neues von Herdr",
      ready: (v) => `Herdr ${v} liegt bereit. Das ist neu:`,
      none: "Keine Versionshinweise.",
      restart: "Neustart ins Update",
      later: "Später",
      confirm: "Herdr jetzt ins Update neu starten?",
      yes: "Ja, jetzt neu starten",
      no: "Nein",
      failed: (e) => `Der Neustart ging nicht los: ${e}`,
    },
  },
  // Die Chronik (Taste K, Spec 04 §13, Paket E3, ui/chronicle.js) und die Stufen (systems/stats.js, ui/tag.js)
  stats: {
    title: "Chronik",
    tabs: { troop: "Truppe", projects: "Projekte" },
    ranges: { today: "Heute", "7d": "7 Tage", all: "Gesamt" },
    cols: { level: "St.", points: "Punkte", rounds: "Runden", work: "Arbeit", wait: "Gewartet", chars: "Figuren" },
    tagLevel: (n) => `St. ${n}`,
    levelUp: (name, n) => `${name} ist jetzt Stufe ${n}`,
    toNext: (into, need) => `${into}/${need} bis zur nächsten Stufe`,
    duration: (h, m) => (h > 0 ? `${h} h ${m} min` : `${m} min`),
    empty: "In diesem Zeitraum noch nichts erledigt.",
    loading: "Lese die Chronik …",
    error: (why) => `Die Chronik ließ sich nicht aktualisieren: ${why}`,
    noData: "Noch keine Chronik: Sie füllt sich, sobald Agenten mit dem Clankshire-Hook Runden beendet haben.",
    remote: "aus der geteilten Welt",
    updated: (t) => `Stand ${t}`,
    keys: { tab: "Reiter", range: "Zeitraum", scroll: "Blättern" },
  },
  // Wetter-Zeichen im HUD (Spec 04 §2, §15, Paket E1, systems/weather.js): das gerade gezeigte Wetter
  weather: {
    sign: { clear: "Klar", rain: "Regen", fog: "Nebel", snow: "Schnee" },
  },
};

export default S;
