# B1 Nacharbeit 1: Bewohner ohne Agent, Figur nach Kartenwechsel, verwaiste Labels

**Modell:** Opus · **Braucht:** B1 (Stand `pkg/b1-agenten`, Commit „B1 WIP“) · **Instanz:** `INST=b1r1` (`WS=10`)

## Auftrag
B1 (Agenten als Figuren) ist gebaut und gegengeprüft. Der Orchestrator hat die offenen Punkte entschieden. Setze
diese Entscheidungen um, ohne das Übrige von B1 zu verschlechtern. Hintergrund: Bericht und Befunde in
`.dev/coord.md` (Einträge B1 und b1v1) und `plan/prompts/B1-agenten-figuren.md`.

## Lies zuerst
- `plan/prompts/B1-agenten-figuren.md`, Spec 03 §2, §4 und §12, Spec 02 §6 („Sprünge ohne Hereinfliegen“), §7, §11.
- `mod/clankshire/src/systems/agents.js` (Kopfkommentar, `pickProject`, `figures`, `SPAWN_HOLD_MS`),
  `mod/clankshire/src/pure/assign.js`, `mod/clankshire/src/ui/figure.js` (Kopfkommentar, `trackMotion`, `figureElement`),
  `mod/clankshire/src/ui/world.js`.

## Dir gehören
Alles aus „Dir gehören“ von B1, dazu für diese Nacharbeit: `mod/clankshire/src/pure/assign.js` und
`tests/unit/assign*.test.mjs`, `mod/clankshire/src/ui/figure.js` und `ui/world.js` (nur Punkt 2), `tests/unit/figure*.test.mjs`,
in `tests/e2e/test_world.py`, `test_pixel.py`, `test_theme.py`, `test_walk.py`, `test_bench.py`, `test_focus.py` nur
die Anpassung aus Punkt 1, `plan/specs/03-herdr.md` §4 und §12 und `plan/specs/02-engine.md` §11 (nur die unten
genannten Ergänzungen). `tests/e2e/agents_logic.test.mjs` ist als B1-Datei genehmigt und bleibt.

## Was zu tun ist
1. **Bewohner ohne Agent (Spec 03 §4 letzter Satz, B1-Auftrag Nr. 3).** Die Bewohner des gewählten Projekts stehen
   immer als `home`-Figuren auf der Karte, auch bevor es irgendeinen Agenten gibt. Projektwahl, solange
   `world.projectKey` nicht von außen gesetzt ist (vor C2): das gewählte Projekt bleibt, solange es Agenten hat;
   sonst der fokussierte Space mit Agenten, sonst der erste Space mit Agenten; gibt es nirgends Agenten: das bisher
   gewählte, solange sein Space besteht, sonst der fokussierte Space, sonst der erste Space. Ohne jeden Space: kein
   Projekt, keine Figur. Dieselbe Eingabe ergibt dieselbe Welt, unabhängig von der Vorgeschichte.
   - Ein neuer Agent lässt seinen Bewohner von zu Hause loslaufen (das hast du schon für die leere Welt).
   - Tests anderer Pakete dürfen nicht davon abhängen, ob die Instanz gerade einen Space hat. Passe nur ihre
     Zählung bzw. Auswahl an (z. B. nur Testfiguren `f['test']`, oder ein leeres Fake-Szenario, wo der Test eine
     leere Welt braucht). Keine Prüfung lockern: was der Test misst (Pixel, Zahl der Zeichnungen, Leistung), misst
     er weiter, und kein Bewohner darf in einem Pixelvergleich stehen.
   - Leistung: stehende Bewohner mit mehrbildigem `idle` halten Spec 02 §13 (Ruhe: wenige Zeichnungen je Sekunde).
     Miss es und nenne die Zahl.
2. **Figur nach Kartenwechsel (Befund b1v1, coord.md).** Ein Element, das im vorigen Render nicht gezeichnet war
   (Kartenwechsel des Spielers, neue Figur), wird zuerst mit `posOf(fig, now)` und Dauer 0 gezeichnet; das nächste
   Render (sofort angefordert, kein Zeitgeber je Figur) erklärt den Rest des Wegstücks mit der Restdauer bis zum
   Ende des Wegstücks, nicht mit der ganzen Dauer. Modell dafür ist der Spieler (`jump.frame`, `jumpPos`) und der
   `fresh`-Fall von `trackMotion`. Danach braucht es `SPAWN_HOLD_MS` nicht mehr: entferne es, wenn deine Tests
   zeigen, dass neue Figuren und Türsprünge ohne den Halt hineinlaufen statt zu springen.
   - Probe des Prüfers: `.dev/b1v1/probe.py popahead` (Szenario `.dev/b1v1/fixtures/interior.json`) muss die Figur
     an ihrer logischen Stelle zeigen (Pixelvergleich), nicht am Ende des Wegstücks. Mach daraus einen e2e-Test.
   - Der Spieler, die Kamera und alle `test_walk*`-Tests bleiben unverändert grün; `drawnFigures` zeichnet weiter
     jede Figur der Karte.
3. **Verwaiste `clankshire.char` (Spec 03 §2 gegen §4 Regel 1).** Entscheidung: Ein Bewohner, dessen Name als
   `clankshire.char` an einem beendeten Terminal desselben Projekts steht (Agent zur Shell zurückgekehrt, Spec 03 §2),
   ist **reserviert**: Regel 2 vergibt ihn erst, wenn kein anderer Bewohner frei ist. So bekommt eine Shell, in der
   der Nutzer wieder `claude` startet, ihre Figur zurück, und ein arbeitender Agent verliert seine Figur nur, wenn
   die Bewohner ausgegangen waren (dann gilt Regel 1 wie geschrieben). Die Regel hängt nur an Labels, die alle Clients
   sehen, ist also deterministisch. Ergänze Spec 03 §4 Regel 2 um diesen Satz. Unit-Test in `tests/unit/assign*`
   mit dem Ablauf des Prüfers (t1/t2 beendet mit bruno, neuer Agent t5 bekommt nicht bruno, t2 startet wieder und
   bekommt bruno, kein Label wird umgeschrieben).
4. **Spec nachtragen:** die Fake-Erweiterungen aus B1 (`debug:fake:<name>:paused`, `debug:fake:pause|play`,
   `debug:act:<verb>:<terminal>[:<arg>]`, Zeitleisten-Einträge add/remove/focused, Reaktionen mit `after`,
   Fixtures erst unter `<appHome>/data/clankshire/fixtures/`, dann `tests/fixtures/`) in Spec 03 §12; die Dump-Felder
   (`fake_log`, je Figur slot/spot/target/stay/hop, `cmd_error`, `waiting`, `project_name`) in Spec 02 §11.
   Nur ergänzen, nichts anderes umschreiben.

## Abnahme
- `node --test tests/unit/` und `node --test tests/e2e/agents_logic.test.mjs` grün (neue Tests für 1 bis 3, jeder
  vor der Änderung rot).
- `WS=10 INST=b1r1 FOCUS=1 python3 tools/e2e.py agents` grün, darin der neue Test zu Punkt 2 und eine Prüfung, dass
  ohne Agenten mit einem Space die fünf Bewohner zu Hause stehen.
- Die ganze Suite zweimal hintereinander grün (`WS=10 INST=b1r1 FOCUS=1 python3 tools/e2e.py`);
  `python3 -m unittest discover -s tests/tools` grün; `tools/clankshire validate` ohne neuen Fehler.
- Im Bericht: Zahl der Fensterzeichnungen je Sekunde mit fünf stehenden Bewohnern und stehendem Spieler.

## Stolperfallen
- GPUI übernimmt den ersten Wert eines neuen Elements sofort; ein gleiches Ziel in einem neuen Render startet keine
  neue Transition (Kopfkommentar `ui/figure.js`). Kein Zeitgeber je Figur, kein Render in einer Schleife.
- Gleichzeitig baut B3 in `.worktrees/b3` auf deinem WIP-Stand. Meldet B3 in `.dev/coord.md` einen Fehler in deinen
  Dateien, behebe ihn mit.
