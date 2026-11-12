// strings/de.js - every text of the user interface in German (Spec 02 §1, Spec 04 §18). strings.js picks the
// language (client.json "lang", default English). Add new texts here and in en.js with the same keys and the same
// placeholders (function parameters), never inline; tests/unit/strings.test.mjs checks both tables.
const S = {
  title: "Herdr Castle",
  loading: "Lade die Welt …",
  noProject: "ohne Projekt",
  noMap: "keine Karte",
  manifestMissing: "Inhalte fehlen: tools/castle build und tools/castle install ausführen.",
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
  pauseItems: { resume: "Weiter", help: "Hilfe", movement: (name) => `Bewegung: ${name}`, rest: (name) => `Ruheplatz: ${name}` },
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
  helpNoErrors: "Keine Fehler.",
  keySelect: "wählen",
  keyConfirm: "bestätigen",
  keyBack: "zurück",
  // Actions of the key map (Spec 04 §1) as the help lists them
  actions: {
    walk: "Laufen", run: "Rennen (halten)", interact: "Ansprechen, Tür, Schild, Tor",
    terminal: "Terminal der nächsten Figur", teleport: "Zum dringendsten Hinweis", answer: "Hinweis beantworten",
    next_notice: "Hinweise durchgehen", overview: "Übersichtskarte", filter: "Filter", search: "Schnellsuche",
    commands: "Befehle", projects: "Projekte", chronicle: "Chronik", shell: "Eigenes Terminal", help: "Hilfe",
    back: "Zurück, Pausenmenü",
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
    leader: "Anführerin",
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
    options: { yes: "Ja", no: "Nein", terminal: (key) => `Im Terminal antworten (${key})`, open: (key) => `Terminal öffnen (${key})` },
    menuTitle: "Aktionen",
    menu: { terminal: "Terminal öffnen", interrupt: "Unterbrechen", seen: "Gelesen", dismiss: "Entlassen" },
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
    travel: (name, project) => `${name} ist in ${project}: Reisen kommt später.`,
    noFigure: (name) => `${name} ist nicht in dieser Welt.`,
    noTile: (name) => `Kein freier Platz neben ${name}.`,
    tiles: (n) => (n === 1 ? "1 Kachel" : `${n} Kacheln`),
    door: "Tür",
  },
};

export default S;
