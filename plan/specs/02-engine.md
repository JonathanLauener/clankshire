# Spec 02: Engine (der Mod `castle`)

Grundlage: `research/tech-rendering.md` (Abschnitt „Recommended technique per piece“) und
`research/tech-input-data-multiplayer.md` (Abschnitt 1). Wo `plan/FACTS.md` anderes sagt, gilt `plan/FACTS.md`.

## §1 Aufbau
```
mod/castle/
  mod.json
  main.js              Einstieg. Rolle aus props().role: "world" (Standard), "termbar"
  src/
    pure/              reine Logik ohne Import von herdr oder gpui (§14), mit Node getestet
    host/              herdr.js, actions.js, store.js, assets.js, units.js, audio.js, fake.js
    ui/                skin.js, world.js, figure.js, tag.js, hud.js und je Panel eine Datei
    systems/           je System eine Datei
    input.js           Fokus, gedrückte Tasten, Modi, Tastenbelegung
    registry.js        Liste der Systeme und Panels (eine Zeile je Eintrag)
    debug.js           Debug-Befehle, Dump
    strings.de.js      alle Texte der Oberfläche
  fonts/               vom Build kopiert
mod/castle-toast/      Toast-Senke (Spec 03 §10)
layouts/castle.json    ein Block mit { "mod": "castle" }, "titlebar": "none", "toast": Senke
```
Regeln: `pure/` importiert nur aus `pure/`. `ui/` und `systems/` greifen auf Herdr nur über `host/` zu.
Niemand außer `host/units.js` rechnet Längen um. Texte stehen nur in `strings.de.js`.

## §2 Einheiten und Schärfe
- Bilder sind nur scharf bei 1 Bildpixel = 1 Gerätepixel. Deshalb liefert der Build Stufen N (Spec 01 §7).
- `units.js`: `dp(n)` = n Gerätepixel als Skript-Länge = `n / (zoom × displayScale)`. `a(n)` = n Zeichenpixel =
  `dp(n × N)`. Werte für `.loop()` überspringen den Zoom (siehe Recherche): eigene Funktion `aLoop(n)`.
- `displayScale` ist für Mods nicht lesbar. Ermittlung (S1): `exec("sh", ["-c", "echo $PPID"])` → `hyprctl clients -j`
  (Eintrag mit dieser PID) → `monitor` → `hyprctl monitors -j` → `scale`. Ersatz: `herdr-app shot` nach
  `data/castle/`, PNG-Breite durch `window.viewport_size().width`. Ersatz: Wert in `client.json`. Neu ermitteln
  bei `on_size_change`. `zoom` aus `settings().zoom` in **jedem** Render lesen: `on_size_change` liefert logische
  Pixel ohne Zoom und meldet sich bei einer Zoom-Änderung nicht.
- N automatisch: größte ganze Zahl, bei der noch mindestens 24 Kacheln in die Fensterbreite passen und für die
  der Build Dateien hat. Überschreibbar in `client.json` (`"n": 2`).
- Jede Größe und Position in der Welt geht durch `a()`. Oberfläche und Schrift ebenfalls: Schriftgröße
  `a(font_px)`.

## §3 Weltzustand
Ein Objekt `World`, nur von der Hauptansicht geändert:
```
world = {
  now,                         // ms, Date.now()
  mapId, map,                  // aktuelle Karte aus dem Manifest, plus Gitter
  projectKey,                  // aktuelles Projekt (Spec 05 §2)
  player: { mapId, tile:[x,y], dir, leg|null, speed },
  figures: Map<figId, Figure>, // Bewohner und Agenten-Figuren ALLER Karten des aktuellen Projekts
  agents:  Agent[],            // normalisiert (Spec 03 §2), alle Projekte
  mode,                        // "walk" oder Kennung des offenen Panels, "terminal" bei offenem Terminal
  notices: Notice[],           // Spec 04 §4
  filter,                      // Spec 04 §8
  settings, theme, manifest, errors: []
}
Figure = { id, charId, agentId|null, mapId, tile, pos:[px,py], leg|null, path:[], dir, anim, frame,
           state, goal, spot|null, bubble|null, dim:false, since }
// state umfasst auch "rest" (freier Agent am Ruheort, Spec 04 §16). goal ist das letzte Ergebnis von
// nextGoal (Spec 02 §14) mit den Zusatzfeldern at, map, kind, stay; der Aufrufer legt es unverändert ab (A2).
leg = { from:[px,py], to:[px,py], t0, dur }     // px = Zeichenpixel des Ankerpunkts
```
Figuren-Zustände (`state`): `home` (kein Agent), `walking`, `working`, `needs_you`, `done`, `error`, `talking`.

## §4 Zeichenreihenfolge
Kinder in genau dieser Reihenfolge (späteres liegt oben). Es gibt keinen z-index.
1. Sichtfenster `div().relative().size_full().overflow_hidden()`, darin die Welt-Ebene
   `div().id("world").absolute()` mit `left/top = a(-kamera)` und erklärter `transition` in jedem Render.
2. Boden-Kacheln (`ground`), bei Nacht darüber `night_ground` mit Deckkraft.
3. Tiefen-Ebene: Props, Figuren, Spieler, Mitspieler, sortiert nach y des Ankerpunkts. Jedes Element hat eine
   feste `.id()` und erklärt seine `transition` in jedem Render, auch im Stand.
4. Vordergrund-Kacheln (`front`), bei Nacht `night_front`.
5. Ebenen der Systeme `overWorld` (Lichtschein, Wetter).
6. Schild-Ebene: Namensschilder und Blasen, in Weltkoordinaten, mit derselben `transition` wie ihre Figur
   (gleiche Dauer, gleiche Kurve). Bestätigt `plan/FACTS.md` den Gleichlauf nicht, werden Schilder Kinder der Figur.
7. Bildschirm-Ebene außerhalb der Welt: HUD, Ebenen der Systeme `hud`, Hinweise, offenes Panel, Debug-Anzeige.

Figur zeichnen (Weg A, Clip-Fenster): äußeres `div` in Zellgröße an `pos - anchor`, darin ein `div` mit
`overflow_hidden()`, darin das Sheet als `image()` mit negativem `left/top` für Spalte und Zeile.
Weg B (falls `plan/FACTS.md` es verlangt): ein `image()` je Frame gestapelt, Deckkraft 1 nur beim aktuellen.
`ui/figure.js` kapselt das; der Rest der Engine kennt nur `figureElement(fig, r)`.
Nur Karten-Kacheln zeichnen, die das Sichtfenster schneiden (plus eine Kachel Rand).

## §5 Zeitgeber und Kosten
- **Kein Zeitgeber pro Frame.** Bewegung läuft über native `transition` auf `left/top`.
- **Animations-Takt:** ein gemeinsamer Zeitgeber (Standard 125 ms). Er erhöht Frame-Zähler und ruft
  `cx.notify()` nur, wenn sich bei einer sichtbaren Figur das Bild ändert. Er läuft nicht, wenn nichts animiert,
  das Fenster inaktiv ist, der Modus `terminal` ist oder „Animationen aus“ gesetzt ist.
- **Logik-Takt:** 500 ms. Regie, Systeme (`tick`), Hinweise. Läuft immer, außer der Mod ist versteckt.
  Hinweise und Töne entstehen nur hier: `render()` läuft nicht, solange das Fenster nicht gezeichnet wird (S3).
  Bei inaktivem, aber sichtbarem Fenster laufen Transitionen, Zeitgeber, `.loop` und `.frames` weiter (S1).
- **Einzel-Zeitgeber** (`cx.timer.after`) für das Ende eines Wegstücks und für Übergänge.
- `render()` muss unter 50 ms bleiben (harte Grenze der App), Ziel unter 4 ms. Keine Berechnung von Wegen im Render.
- Jeder Aufruf eines Systems ist in `try/catch` gekapselt. Fehler landen in `world.errors` und im Dump, das
  System wird nach drei Fehlern abgeschaltet. Die Welt bleibt bedienbar.

## §6 Bewegung
- Gitter aus `collision`. Vier Richtungen, keine Diagonalen. Geschwindigkeit in Kacheln pro Sekunde:
  Spieler 4,5 (mit Umschalt 8), Figuren 3 (auf dem Weg zum Nutzer oder zum Auftrag 4,5).
- **Spieler:** Taste gedrückt: Ziel ist die letzte freie Kachel in dieser Richtung, eine lineare `transition`
  dorthin. Loslassen: neues Ziel ist die nächste Kachelgrenze in Laufrichtung, berechnet aus der vergangenen
  Zeit. Richtungswechsel: an der nächsten Kachelgrenze. Zuletzt gedrückte Richtung gewinnt. Auto-Wiederholungen
  (`is_held`) werden ignoriert. Zeigt `plan/FACTS.md`, dass Kachel-für-Kachel besser läuft, wird nur
  `pure/motion.js` anders benutzt, die Schnittstelle bleibt.
- **Kamera:** folgt dem Spieler mit derselben Dauer und Kurve (linear), auf die Kartengrenzen begrenzt. Ist die
  Karte kleiner als das Fenster, steht sie mittig.
- **Figuren:** Weg per A*, gerade Stücke zusammengefasst, je Stück eine `transition`. Die Position zu jedem
  Zeitpunkt berechnet `pure/motion.js` aus `leg` und Zeit.
- Figuren und Spieler versperren einander nie. Zwei Figuren dürfen kurz auf derselben Kachel stehen, enden aber
  nie dort (Ausweichplatz über `nearestFree`).
- **Portale:** Betritt der Spieler eine `door`-Kachel: Eingabe sperren, 150 ms abblenden (Deckkraft einer
  schwarzen Fläche), Karte wechseln, an den Spawn setzen, aufblenden. Figuren: verschwinden an der Tür und
  erscheinen am Spawn der Zielkarte. Wege über Karten hinweg: erst zur Tür, dann weiter.

## §7 Regie (`pure/director.js`)
Eingang: Figur, zugehöriger Agent oder keiner, Zeit, Karte, Thema, belegte Plätze. Ausgang: Ziel der Figur.
| Lage | Ziel |
|---|---|
| Agent `blocked` | sofort stehen bleiben, Zustand `needs_you`, Slot `need` (Art `permission`, `auth`) oder `wonder` (Art `question`), Blase `!` oder `?` |
| Agent `error` | stehen bleiben, Zustand `error`, Blase `×` |
| Agent `done` | 3 s Slot `cheer`, Blase `✓` bis gesehen, dann zum Ort der Tätigkeit `rest` |
| Agent `working` mit Tätigkeit T | Ort der Art `activity_places[T]`, freier Arbeitsplatz, Slot `work.<art>`, Blick laut Platz |
| Agent `working` ohne Tätigkeit | Tätigkeit `plan` annehmen |
| Agent `idle` | Ort für `rest` |
| kein Agent | Zustand `home`: Stammplatz, Verhalten liefert das System Eigenleben (Spec 04 §16), ohne dieses System stehen |
Trägheit, damit Figuren nicht hin- und herrennen: Eine neue Tätigkeit gilt erst, wenn sie 2,5 s anhält. Eine Figur
bleibt mindestens 6 s an einem Ort, bevor sie zu einem anderen aufbricht. `blocked`, `error`, `done` gelten
sofort. Das Namensschild zeigt die neue Tätigkeit immer sofort.

## §8 Systeme
Erweiterungen hängen sich ein, ohne die Hauptansicht zu ändern. `registry.js` führt die Liste.
```js
export default {
  id: "daynight",
  init(ctx) {},                              // ctx: { world, assets, store, strings, emit, sfx, notify, units }
  tick(world, now) {},                       // Logik-Takt
  onEvent(evt, world) {},                    // Ereignisse siehe unten
  layers(world, r) { return { overWorld: [], hud: [] }; },   // Elemente für §4 Ebenen 5 und 7
  commands: { "debug:time": (arg, world) => {} },            // zusätzliche Debug-Befehle
  dump(world) { return {}; }                 // eigener Teil des Dumps
};
```
Ereignisse (`ctx.emit(type, data)`): `agent.new`, `agent.gone`, `agent.status` (alt, neu), `agent.activity`,
`agent.turn`, `figure.arrived`, `player.moved` (Kachel), `player.map`, `project.changed`, `notice.new`,
`notice.resolved`, `time.phase`, `ui.open`, `ui.close`, `settings.changed`.
`ctx.sfx(key)` spielt einen Ton des Themas. Bis Paket E4 ist es eine leere Funktion.

## §9 Panels und Modi
Ein Panel ist eine Datei in `ui/` mit:
```js
export default {
  id: "dialog",
  open(world, args) {}, close(world) {},
  key(e, world) { return true; },            // true = Taste verbraucht
  render(world, r) { return element; },
  dump(world) { return {}; }
};
```
Es ist höchstens ein Panel offen. `world.mode` ist dann dessen Kennung. Offenes Panel: Spieler bewegt sich
nicht, die Welt läuft weiter. `Esc` schließt, wenn das Panel die Taste nicht selbst verbraucht. Das Öffnen eines
Panels schließt das vorige. `ui/skin.js` liefert die Bausteine aus den Farben des Themas: `panel`, `title`,
`text`, `button`, `list` (mit Auswahl), `bar`, `portrait`, `keyHint`, `chip`, `input` (Textfeld aus `gpui-base`,
Muster: mitgelieferter Mod `prompt`).

## §10 Eingabe und Fokus
- Der Mod hält den Fokus selbst: `cx.focus_handle()` in `init`, `.track_focus(handle)` am Wurzelelement,
  `handle.focus()`. Erneut fokussieren: kurz nach dem Start, beim Befehl `focus`, wenn eine eigene Überlagerung
  schließt, bei Klick in die Karte, wenn sich `focused()` ändert und keine eigene Überlagerung offen ist.
  Kein blinder Wächter, der ständig den Fokus zurückholt. Das genaue Muster steht in `plan/facts/S2.md`.
- Gedrückte Tasten als Menge aus `on_key_down` und `on_key_up`. Die Menge wird geleert, wenn ein Panel oder
  das Terminal öffnet und wenn der Fokus verloren geht (sonst läuft die Figur weiter).
- Tastenbelegung als Tabelle Aktion → Tasten (Spec 04 §1), aus `client.json` überschreibbar.
  `input.js` übersetzt Tasten in Aktionen; Panels und Welt sehen nur Aktionen.
- Befehle von außen (`nextCommand()`): `focus`, `close-terminal`, `notice`, `key:<down|up>:<taste>`,
  `debug:<…>`. Eine Taste über `key:` nimmt denselben Weg wie eine echte Taste.

## §11 Debug-Kanal und Dump
Aufruf: `tools/dev.sh do castle.<befehl>` (genaue Form laut `plan/facts/S2.md`).
| Befehl | Wirkung |
|---|---|
| `debug:dump` | schreibt `state/dump.json` |
| `key:down:<taste>`, `key:up:<taste>` | Taste drücken, loslassen |
| `debug:tp:<x>,<y>[,<karte>]` | Spieler versetzen |
| `debug:spawn:<n>` | n Test-Figuren ohne Agent, die umherlaufen |
| `debug:fake:<szenario>` | Fake-Quelle mit `tests/fixtures/<szenario>.json` einschalten; `debug:fake:off` zurück |
| `debug:step:<ms>` | Fake-Zeit vorstellen |
| `debug:open:<panel>[:<argument>]`, `debug:close` | Panel öffnen, schließen |
| weitere | aus `commands` der Systeme |
Dump (Felder dürfen wachsen, nie wegfallen):
```json
{ "t": 0, "mode": "walk", "focused": true, "n": 2, "scale": 1.25, "zoom": 1, "view": [960, 540],
  "project": "shared:sp3", "map": "lager", "camera": [320, 96],
  "player": { "map": "lager", "tile": [30, 20], "dir": "down", "moving": false },
  "figures": [ { "id": "mira", "char": "mira", "agent": "t7", "map": "lager", "tile": [12, 8], "state": "working",
                 "anim": "work.forge", "dir": "up", "goal": "schmiede", "tag": ["Mira", "Sortierbot: Code"],
                 "bubble": null, "dim": false } ],
  "agents": [], "notices": [], "panel": null, "overlay": null,
  "timers": { "anim": true, "logic": true }, "renders": 0, "systems": {}, "errors": [] }
```

## §12 Tests
- `tests/unit/*.test.mjs`: `node --test`, importiert direkt aus `mod/castle/src/pure/`.
- `tools/e2e.py`: startet bei Bedarf die Instanz, bietet `do(cmd)`, `dump()`, `shot(pfad)`,
  `wait(bedingung, timeout)`, `fake(szenario)`. Tests in `tests/e2e/test_*.py`, Aufruf
  `python3 tools/e2e.py [muster]`, Rückgabe 1 bei Fehlschlag. Tests prüfen den Dump, nicht Bilder.
  Einzige Bildprüfung: der Pixelvergleich aus A3.
- Fixtures: `tests/fixtures/*.json` (Spec 03 §12).

## §13 Leistungsziele (gemessen mit `HERDR_APP_BENCH`)
| Lage | Ziel |
|---|---|
| nichts animiert | etwa 0 Fenster-Zeichnungen pro Sekunde |
| 5 arbeitende Figuren, Spieler steht | unter 10 % eines Kerns |
| Spieler läuft, 20 Figuren sichtbar | Frame-Zeit unter 4 ms, kein sichtbares Ruckeln |
| Terminal offen | Animations-Takt aus |
| Start bis Welt sichtbar | unter 1,5 s |

## §14 Reine Module (`mod/castle/src/pure/`), Schnittstellen
```js
// grid.js
makeGrid(rows)                                   // -> { w, h, free(x, y) }
findPath(grid, from, to)                         // -> [[x,y],…] inkl. Start und Ziel, oder null. A*, 4 Richtungen
nearestFree(grid, at, taken, maxRadius = 6)      // taken: Set "x,y" -> [x,y] oder null
runLength(grid, from, dir, max = 99)             // freie Kacheln in Richtung dir
// motion.js
legsFromPath(path, tilesPerSec, tile)            // -> [{ from:[px,py], to:[px,py], dur }], gerade Stücke vereint
posAt(leg, now)                                  // -> { x, y, done }  (leg.t0 gesetzt)
stopAtNextTile(leg, now, tile)                   // -> { to:[px,py], dur }
tileCenter(tile, [x, y])                         // -> [px, py] des Ankerpunkts
// model.js
normalizeAgents({ terminals, spaces, client, now, prev })  // -> Agent[] (Spec 03 §2); statusMs: aus prev
                                                 //    übernommen, solange status gleich bleibt, sonst now
// assign.js
assignCharacters(agents, residents, fallback)    // -> { byAgent: {id: charId}, write: [{ address, char }] }
// director.js
nextGoal(fig, agent, env)                        // env: { now, map, theme, taken } -> { state, anim, bubble, place, spot, face, speed }
// spots.js
pickSpot(map, kind, taken, from)                 // -> { place, spot, at, face } mit Ersatzkette aus Spec 01 §5
// sort.js
byDepth(a, b)                                    // Vergleich nach y, dann id
// filters.js
matches(agent, filter)                           // Spec 04 §8
// fuzzy.js
score(query, text)                               // 0 = kein Treffer
// notices.js
buildNotices(agents, prev, now)                  // Spec 04 §4 -> Notice[]
parsePrompt(report)                              // Spec 03 §7 -> { kind, title, detail, options }
// daynight.js
phaseAt(date, hours)                             // -> { phase, blend }  blend 0 = Tag, 1 = Nacht
// stats.js
levelFor(xp)                                     // -> { level, into, need }
applyEvent(stats, evt)                           // -> stats (neues Objekt)
// ids.js
splitAddress("burg/t7")                          // -> { machine: "burg", id: "t7" }
projectKey(space, client)                        // Spec 05 §2
```
Alle Funktionen sind ohne Seiteneffekte und bekommen die Zeit als Argument.
