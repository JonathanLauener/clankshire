// strings.de.js - every text of the user interface (Spec 02 §1). German. Add new texts here, never inline.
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

  // Terminal bar placeholder (role termbar; package B3 builds the real bar)
  termbar: (terminal) => `Terminal ${terminal ?? ""}`,
};

export default S;
