# Spec 02: Engine (der Mod `clankshire`)

Grundlage: `research/tech-rendering.md` (Abschnitt „Recommended technique per piece“) und
`research/tech-input-data-multiplayer.md` (Abschnitt 1). Wo `plan/FACTS.md` anderes sagt, gilt `plan/FACTS.md`.

## §1 Aufbau
```
mod/clankshire/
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
    strings/           en.js, de.js: alle Texte der Oberfläche; strings.js wählt nach client.json lang (Standard en)
  fonts/               vom Build kopiert
layouts/clankshire.json    ein Block mit { "mod": "clankshire" }, "titlebar": "none" (ohne "toast": Senke nicht eingebaut, Spec 03 §10)
keys/clankshire.json       Akkorde (Spec 03 §11), von tools/clankshire install in <App-Home>/keys.json eingetragen
```
`mod/clankshire-toast/` (Toast-Senke, Spec 03 §10) entfällt, bis der Nutzer den Einbau beschließt (die Wurzel-Option
`"toast"` gibt es ab 0.1.15, V1).
Regeln: `pure/` importiert nur aus `pure/`. `ui/` und `systems/` greifen auf Herdr nur über `host/` zu.
Niemand außer `host/units.js` rechnet Längen um. Texte stehen nur in `src/strings/<sprache>.js` (Englisch und
Deutsch, Standard Englisch, Nutzer bei G2); fehlt ein Schlüssel in einer Sprache, gilt Englisch. Texte der Besetzung
(Namen, Begrüßungen, `lines.ack`) kommen je Sprache aus dem Theme (Spec 01 §0).

## §2 Einheiten und Schärfe
- Bilder sind nur scharf bei 1 Bildpixel = 1 Gerätepixel. Deshalb liefert der Build Stufen N (Spec 01 §7).
- `units.js`: `dp(n)` = n Gerätepixel als Skript-Länge = `n / (zoom × displayScale)`. `a(n)` = n Zeichenpixel =
  `dp(n × N)`. Werte für `.loop()` überspringen den Zoom (siehe Recherche): eigene Funktion `aLoop(n)`.
- `displayScale` ist für Mods nicht lesbar. Ermittlung (S1): `exec("sh", ["-c", "echo $PPID"])` → `hyprctl clients -j`
  (Eintrag mit dieser PID) → `monitor` → `hyprctl monitors -j` → `scale`. Ersatz: `herdr-app shot` nach
  `data/clankshire/`, PNG-Breite durch `window.viewport_size().width`. Ersatz: Wert in `client.json`. Neu ermitteln
  bei `on_size_change`. `zoom` aus `settings().zoom` in **jedem** Render lesen: `on_size_change` liefert logische
  Pixel ohne Zoom und meldet sich bei einer Zoom-Änderung nicht.
- N automatisch: größte ganze Zahl, bei der noch mindestens `min_tiles` Kacheln in die Fensterbreite passen und für
  die der Build Dateien hat (keine: die kleinste gebaute). `min_tiles` kommt aus dem Theme, das die Welt zeigt
  (`theme.json` `view.min_tiles`, Spec 01 §5, erbt über `extends`; `pure/theme.js` `minTilesOf`), Standard 24.
  Überschreibbar in `client.json` (`"n": 2`) und im Einstellungsmenü; die Überschreibung geht vor (`host/units.js`
  `chooseN`).
- Jede Größe und Position in der Welt geht durch `a()`. Oberfläche und Schrift ebenfalls: Schriftgröße
  `a(font_px)`. Ausnahme: die Schriftgrößen der Dialogansicht (`ui.dialog` `text_px`, `title_px`, `hint_px`) sind
  logische Pixel, Skript-Länge = Wert, also Gerätepixel = Wert × displayScale × zoom, unabhängig von N (Spec 01 §12,
  W1).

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
  der Modus `terminal` ist oder „Animationen aus“ gesetzt ist. Bei inaktivem, aber sichtbarem Fenster läuft er
  weiter (N1). Im Modus „Pause, wenn verborgen“ (Standard, `client.json` `animations: "hidden"`) hält er nur an,
  wenn das Fenster verborgen ist (kein Monitor zeigt seinen Arbeitsbereich, Abfrage über `hyprctl`; ohne Hyprland
  gilt das Fenster als sichtbar) und seit 30 s weder Eingabe noch Agenten-Änderung kam; beides startet ihn sofort
  wieder (`pure/animclock.js`).
- **Logik-Takt:** 500 ms. Regie, Systeme (`tick`), Hinweise. Läuft immer, außer der Mod ist versteckt.
  Hinweise und Töne entstehen nur hier: `render()` läuft nicht, solange das Fenster nicht gezeichnet wird (S3).
  Bei inaktivem, aber sichtbarem Fenster laufen Transitionen, Zeitgeber, `.loop` und `.frames` weiter (S1).
- **Einzel-Zeitgeber** (`cx.timer.after`) für das Ende eines Wegstücks und für Übergänge.
- `render()` muss unter 50 ms bleiben (harte Grenze der App), Ziel unter 4 ms. Keine Berechnung von Wegen im Render.
- Jeder Aufruf eines Systems ist in `try/catch` gekapselt. Fehler landen in `world.errors` und im Dump, das
  System wird nach drei Fehlern abgeschaltet. Die Welt bleibt bedienbar.

## §6 Bewegung
- Gitter aus `collision` (`pure/grid.js`, W1): `collision` beschreibt Kollisions**zellen** von `collision_px`
  Zeichenpixeln (Spec 01 §4), k = `tile / collision_px` Zellen je Kachelseite (ohne den Schlüssel k = 1: eine Zelle
  je Kachel). Daraus entsteht das **Kachelgitter** für Wegsuche, Plätze, Ausweichplätze, die Raster-Arten und die
  Figuren: Eine Kachel ist frei, wenn der Fußkasten (`freemove.footBox(tile)`: halbe Breite `max(1, ⌊tile/4⌋)`, Höhe
  `⌊tile/2⌋ + 1`) einer Figur auf ihrem Ankerpunkt (unten Mitte, §3) keine gesperrte Zelle um mehr als ein Haar
  überlappt. Bei k = 1 liegt der Kasten ganz in seiner Kachel: frei genau dann, wenn ihr Zeichen `.` ist (wie vor W1,
  geprüft über alle Karten in `content/`). Die freie Bewegung (`free`) stößt mit dem Fußkasten an Zellen, nicht an
  Kacheln: Wandkontakt, Gleiten, Ecken-Korrektur, Ruhepunkt und Hingleiten rechnen an Zellkanten wie sonst an
  Kachelkanten. Kachelbezogen bleiben nächster Ankerpunkt, Fußkachel, Portale, `settleTarget`, `driftTarget` und die
  Ankerlinien der Ecken-Korrektur. Ob vor einer Ankerlinie eine Lücke ist, entscheidet bei k > 1 die Zellebene: Der
  Kasten muss quer auf die Linie gleiten können und von dort durch den ganzen Zellstreifen kommen, der ihn jetzt
  aufhält (ein dünner Zaun in den Randzellen einer freien Kachel ist keine Lücke; eine Lücke in einem Zaun in der
  eigenen Kachelzeile schon). Beim Wechsel in eine Raster-Art (`settleRoute`) endet die Figur nie auf einer gesperrten
  Kachel und geht nie durch eine gesperrte Zelle: erst der nächste freie Anker der neun um den nächsten, den der Kasten
  gerade erreicht (bei k = 1 immer der nächste); sonst ein Weg aus geraden Stücken über ein Punktgitter (Breitensuche
  bis 6 Kacheln weit); gibt es keinen, bleibt sie stehen. Bei k > 1 kann der Fußpunkt in einer Kachel stehen, die fürs
  Gitter gesperrt ist (ein kleines Ding darin), und der nächste Anker einer freien Stelle kann gesperrt sein;
  `blocked_entered` im Dump meldet dann nur einen Fußkasten auf einer gesperrten Zelle (in den Raster-Arten zusätzlich
  nur auf einer gesperrten Kachel; Review W1).
  Geschwindigkeit in Kacheln pro Sekunde: Spieler 4,5 (mit Umschalt 8), Figuren 3 (auf dem
  Weg zum Nutzer oder zum Auftrag 4,5). Figuren laufen immer auf dem Gitter, vier Richtungen.
- **Bewegungsarten des Spielers** (G2, zum Ausprobieren; `client.json movement`, Pausenmenü „Bewegung“,
  `debug:set:movement:<art>`): `free` (Standard: kein Gitter beim Laufen und in Ruhe, nur die Kollision ist
  zellbasiert (bei k = 1 kachelbasiert): Diagonale aus zwei Tasten mit normierter Geschwindigkeit, Kollision mit einem kleinen Fußkasten,
  Gleiten an Wänden; Logik in `pure/freemove.js`; Ruheplatz siehe unten), `corner` (Abbiegen sofort, diagonal auf
  die neue Zeile/Spalte gleiten), `snap` (Abbiegen sofort, Sprung auf die nächste Kachelmitte), `grid` (die Regeln
  unten: rechtwinklig an der nächsten Kachelmitte). In `free`, `corner`, `snap` wirkt Umschalt sofort, in `grid` an
  der nächsten Kachelmitte.
  Jeder Druck wirkt im nächsten Render (gemessen beim Durcheinanderdrücken aller vier Tasten, 15/s: Median 8 ms,
  höchstens 17 ms). Türen und Tore lösen aus, wenn die Kachel unter dem Fußpunkt ein Portal ist.
- **Ruheplatz in `free`** (G2, dritte Rückmeldung: „I hate the snapping … only tile based collision“): Beim
  Loslassen bleibt die Figur dort stehen, wo sie gezeichnet ist, auf einem ganzen Zeichenpixel (scharf), nie zurück
  gegen die Laufrichtung: auf dem nächsten ganzen Zeichenpixel in Laufrichtung (höchstens 1 Zeichenpixel; einer mehr,
  wenn sonst die Kamera in Ruhe zurückginge: höchstens 2), quer dazu dem nächsten. Ein Wegstück von wenigen ms in der
  Geschwindigkeit des Laufs, das den Slot behält; nie in eine Tür (`restPoint`). Entschieden wird im ersten Render
  nach dem Loslassen aus der gezeichneten Stelle (`player.frame`): GPUI lässt die Lauf-Transition bis dahin
  weiterlaufen und startet die nächste vom dann gezeichneten Wert (Prüfung G2: an der Loslass-Stelle entschieden,
  wurden Figur und Kamera bis 4,5 px darüber hinaus gezeichnet und zurückgezogen). Kommt kein Render, entscheidet
  ein Einzel-Job nach 100 ms aus der logischen Stelle. Gegen eine Wand mit gehaltener Taste ebenso.
  Danach läuft keine Transition weiter (siehe Kamera). Die Kachel des Spielers ist in `free` die Kachel unter
  dem Fußpunkt (`player.tile` im Dump, `player.moved`, `E`, Speichern); die Raster-Arten behalten die Kachel der
  nächsten Kachelmitte (auf der Kachelmitte dieselbe).
  **Hingleiten** (Vorschlag des Nutzers, Standard an; `client.json free_drift_after_s` Standard 5, 0 = aus,
  `free_drift_s` Standard 10; Pausenmenü „Ruheplatz: frei / zur Kachel“; `debug:set`): Steht die Figur
  `free_drift_after_s` ohne Eingabe neben einer Kachelmitte, gleitet sie in einer einzigen linearen Transition von
  `free_drift_s` (nie schneller als Gehen) auf die nächste freie Kachelmitte, die der Fußkasten gerade erreicht (nie
  auf oder durch eine Tür: `driftTarget`; gibt es keine, bleibt sie stehen). Slot unverändert und still (kein
  Animations-Takt), die Kamera im Gleichschritt. Danach setzt sie sich, sobald `sit_after_s` vorbei ist. Gestartet
  vom Logik-Takt, kein eigener Zeitgeber. Jede frische Taste und Umschalt brechen das Gleiten sofort ab: Die Figur
  steht dort (gerundet), eine Bewegungstaste läuft im selben Durchgang aus der aktuellen Position los (gezeichnet im
  nächsten Render). Hingleiten aus: Die Figur setzt sich nach `sit_after_s` an ihrer freien Stelle. Hinter einem
  Panel (Pausenmenü, Hilfe, Dialog) und im Terminal läuft die Welt weiter: Hingleiten und Sitzen kommen wie ohne
  Panel (eine Taste im Panel zählt als Eingabe). Während der Blende einer Tür und solange eine andere Karte gezeigt
  wird, gleitet sie nicht; das Sitzen wartet dann nicht auf das Hingleiten.
  **Aus freier Position:** `E`-Ziel mit eigener Kachel = Kachel unter dem Fußpunkt, Nachbarkachel in Blickrichtung
  für Tür, Tor, Schild; eine Figur ist „vorn“, wenn ihr Ankerpunkt vor dem Fußpunkt liegt (höchstens 1,5 Kacheln in
  Blickrichtung, höchstens eine halbe Kachel daneben), „nah“ im Umkreis von 1,5 Kacheln um den Fußpunkt (in
  Zeichenpixeln). Eine Tür vorn betritt `E` nach den Regeln von `free` (gerade in Blickrichtung, Eckkorrektur,
  wenige Wegstücke). Die Eckkorrektur gleitet auf die Linie der nächsten Kachelmitte oder der Kachel unter dem
  Fußpunkt (in der oberen Hälfte einer Kachel liegt die nächste Kachelmitte eine Zeile höher): eine Tür neben der
  eigenen Kachel wird so von überall in ihr erreicht, mit `E` und mit gehaltener Taste. `debug:tp` setzt auf die Kachelmitte, `debug:pos:<px>,<py>[,<karte>[,<dir>]]` auf eine freie
  Stelle.
- **Sprünge ohne Hereinfliegen:** GPUI behält den Übergangszustand eines Elements über einen Kartenwechsel; ein neues
  Ziel wird vom zuletzt gezeichneten Wert aus animiert. Nach Teleport, Kartenwechsel und Sprung zeichnet der erste
  Render Figur und Kamera mit Dauer 0 an der Zielstelle, erst der nächste startet das Wegstück.
- **Spieler:** Taste gedrückt: Ziel ist die letzte freie Kachel in dieser Richtung, eine lineare `transition`
  dorthin. Loslassen: neues Ziel ist die nächste Kachelgrenze in Laufrichtung, berechnet aus der vergangenen
  Zeit. Richtungswechsel: an der nächsten Kachelgrenze. Zuletzt gedrückte Richtung gewinnt. Auto-Wiederholungen
  (`is_held`) werden ignoriert, auch ihre `modifiers` (GPUI kopiert sie unter Wayland vom ersten Druck; Umschalt
  zählt nur aus frischem Druck, `key_up` und `on_modifiers_changed`). Ein Wechsel der Geschwindigkeit (Umschalt
  während des Laufens, auch beim schnellen Tippen) wirkt an der nächsten Kachelmitte: GPUI behält die Dauer einer
  laufenden Transition, solange das Ziel gleich bleibt, darum wird das Wegstück dort geschnitten.
  **Reaktion (G2, Nutzer):** Druck aus dem Stand → Transition im selben Render (gemessen ≤ 3 ms). Umkehr wirkt
  sofort (zurück zur Kachel, von der die Figur kam). Kein Rückstau: Ein erneuter Druck in Laufrichtung heißt
  „mindestens eine Kachel über die nächste Kachelmitte hinaus“, nie eine Schlange (bei 10 Drücken/s läuft die Figur
  nach dem letzten Loslassen noch etwa 1,2 Kacheln). Ein rechtwinkliger Wechsel wirkt an der nächsten Kachelmitte;
  gemerkt wird nur die neueste Richtung, der neueste Druck gewinnt. `player.moved` kommt gesammelt (Ende eines
  Wegstücks, Umlenken, Logik-Takt, vor jedem Dump), nie über einen Zeitgeber je Kachel.
  **Sitzen:** Steht der Spieler `sit_after_s` Sekunden (`client.json`, Standard 10, 0 = nie) ohne Eingabe, zeigt
  seine Figur den Slot `sit` (Frames laut Inhalt; ohne `sit` bleibt sie im ersten `idle`-Bild). Geprüft im
  Logik-Takt. Jede Bewegungstaste läuft sofort los, `E` steht auf. In `free` wartet das Sitzen auf ein fälliges
  Hingleiten, das starten kann.
  `close()` der Karte speichert die Kachel, an der der Spieler beim Loslassen stünde (in `free` die Stelle:
  `positions.json` `[x, y, dir, px, py]` mit der freien Position in Zeichenpixeln und der Kachel unter dem Fußpunkt;
  `[x, y, dir]` alter Dateien und der Raster-Arten lädt auf die Kachelmitte) (über `exec`, weil
  `fs.writeFile` beim Schließen des Fensters nicht mehr fertig wird). Zeigt `plan/FACTS.md`, dass Kachel-für-Kachel besser läuft, wird nur
  `pure/motion.js` anders benutzt, die Schnittstelle bleibt.
- **Kamera:** folgt dem Spieler mit derselben Dauer und Kurve (linear), auf die Kartengrenzen begrenzt. Ist die
  Karte kleiner als das Fenster, steht sie mittig. Gerechnet in Bildschirmzeit (ab dem Render, der die Transition
  der Figur startet), damit beide gleich lang laufen. Positionen in ganzen Zeichenpixeln, am rechten und unteren Rand
  `floor(Karte - Sicht)`, auch während der Fahrt. Der Weg der Kamera beginnt dort, wo die Transition der Figur
  beginnt (die gezeichnete Stelle; nach einer Richtungsänderung holt die Figur quer zum neuen Weg auf).
  Die Welt hängt in **zwei verschachtelten Ebenen** (`world` und darin `world-wait`, `ui/world.js`), die Kamera ist
  ihre Summe; jede Achse hat eigene Dauern. Der ganze Kameraweg eines Wegstücks wird im Render festgelegt, der das
  Wegstück startet: stehen, fahren, oder am Rand warten. Beim Warten läuft die äußere Ebene schon mit Lauftempo, die
  innere gleich schnell dagegen, bis die gezeichnete Figur die Begrenzungslinie überquert: die Summe steht und fährt
  dann los, ohne Render (G2-4: ein Weck-Render kam unter Last zu spät, die Kamera hing nach und ging beim Halt
  zurück). Beide Ebenen einer Achse werden als Paar erklärt: beide behalten ihre Transition oder beide starten neu.
  GPUI behält eine laufende Transition bei gleichem Ziel und verkürzt eine, deren neues Ziel ihr eigener Start ist
  („reversing“); solche Ziele werden um Tausendstel Pixel verschoben (`camera.js` bildet `motion.rs` nach). Ein
  Einzel-Job je Wegstück weckt beim Überqueren nur noch den Dump und gibt den Teil der inneren Ebene an die äußere ab;
  er darf zu spät kommen. Weicht die gezeichnete Kamera mehr als `RESYNC_PX` von ihrem Weg ab (Fenstergröße
  geändert), fährt sie in `STAND_MS` zurück auf ihn. `debug:set:camera_wake_late:<ms>` verspätet den Job (nur als
  Nachweis), der Dump zeigt `camera_seg.log`.
- **Figuren:** Weg per A*, gerade Stücke zusammengefasst, je Stück eine `transition`. Die Position zu jedem
  Zeitpunkt berechnet `pure/motion.js` aus `leg` und Zeit.
- Figuren und Spieler versperren einander nie. Zwei Figuren dürfen kurz auf derselben Kachel stehen, enden aber
  nie dort (Ausweichplatz über `nearestFree`).
- **Portale:** Betritt der Spieler eine `door`-Kachel: Eingabe sperren, 150 ms abblenden (Deckkraft einer
  schwarzen Fläche), Karte wechseln, an den Spawn setzen, aufblenden. Figuren: verschwinden an der Tür und
  erscheinen am Spawn der Zielkarte. Wege über Karten hinweg: erst zur Tür, dann weiter. Eine gehaltene Taste läuft
  nach dem Aufblenden weiter. `gate`-Kacheln lösen beim Betreten und mit `E` das Ereignis `ui.open` aus.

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
  init(ctx) {},                              // ctx: siehe unten
  tick(world, now) {},                       // Logik-Takt
  onEvent(evt, world) {},                    // Ereignisse siehe unten
  key(e, world) { return false; },           // Taste ohne offenes Panel; true = verbraucht (A3)
  layers(world, r) { return { overWorld: [], hud: [] }; },   // Elemente für §4 Ebenen 5 und 7
  animKey(world, now) { return ""; },        // E1: Text, der sich mit einem gezeigten Bild ändert; "" = nichts animiert
  commands: { "debug:time": (arg, world) => {} },            // zusätzliche Debug-Befehle
  dump(world) { return {}; }                 // eigener Teil des Dumps
};
```
Ereignisse (`ctx.emit(type, data)`): `agent.new`, `agent.gone`, `agent.status` (alt, neu), `agent.activity`,
`agent.turn`, `figure.arrived`, `player.moved` (Kachel), `player.map`, `project.changed`, `project.updated` (C2: Eintrag
in `world.json` geändert oder Reise fertig, `why`), `project.travel` (B4/C2: zu einer Figur in einem anderen Projekt
reisen), `notice.new`,
`notice.resolved`, `time.phase` (E1: `from`, `to`), `weather.changed` (E1: `from`, `to`, die gezeigte Art oder
`null`), `ui.open`, `ui.close`, `settings.changed`, `filter.changed` (C3: `why`, `active`;
Hinweise, Zähler und Abdunkeln folgen sofort). E2 (`systems/life.js`, Spec 04 §16): `life.act` (`fig`, `act`, `from`),
`life.cheer` (`for`, `figs`), `life.welcome` (`n`, `figs`), `life.messenger` (`state`: `come`, `wait`, `leave`, `gone`;
`version`), `life.update` (`ok`, `stub`).
`animKey` (E1): Der gemeinsame Animations-Takt (§5) läuft, solange ein System einen nicht leeren Schlüssel liefert,
und zeichnet neu, wenn sich der Schlüssel ändert (`engine.animKey(now)`, `main.js animKey`). So bewegt sich das
Wetter ohne eigenen Zeitgeber und steht bei „Animationen aus“.
`ctx.sfx(key, why?)` spielt einen Ton des Themas (E4: über `world.sfx` ins System `audio`, `systems/audio.js`, und
`host/audio.js`; Regeln Spec 04 §17). Weitere Ereignisse: `dispatch.via` (C1: `fig`, `phase` `start`, `briefed`,
`done`, `cancel`), `dispatch.follow`, `theme.changed` (T1: `theme`, `from`, `map`).
`ctx` (A3, Kopf von `mod/clankshire/src/engine.js`): `{ world, assets, store, strings, units, emit, sfx, notify, walk,
walkTo, stop, redraw, openPanel, closePanel, after, focusMap, settle }`. `notify` ist der App-Toast (Spec 04 §4),
`walk(fig, path, speed)`/`walkTo(fig, tile, speed)`/`stop(fig)` setzen Wegstücke nach §6, `redraw()` fordert ein
Neuzeichnen an, `after(ms, fn)` ist ein Einzel-Job im gemeinsamen Zeitgeber, `focusMap()` gibt der Karte die
Tastatur zurück, `settle(cx)` am Ende eines Rückrufs, den die Engine nicht selbst gestartet hat (z. B. `submit`
eines Textfelds). Jedes System läuft als `Object.create(def)`: Zustand gehört in `init`, nie ins Modul-Objekt.
Tasten gehen zuerst an das offene Panel, ohne Panel der Reihe nach an `key()` der Systeme.

## §9 Panels und Modi
Ein Panel ist eine Datei in `ui/` mit:
```js
export default {
  id: "dialog",
  init(ctx) {},                              // optional, dasselbe ctx wie Systeme (§8)
  open(world, args) {}, close(world) {},
  focusTarget(world) { return null; },       // Textfeld des Panels oder null: Fokusziel der Rückwege (§10)
  key(e, world) { return true; },            // true = Taste verbraucht
  render(world, r) { return element; },
  dump(world) { return {}; }
};
```
Es ist höchstens ein Panel offen. `world.mode` ist dann dessen Kennung. Offenes Panel: Spieler bewegt sich
nicht, die Welt läuft weiter. `Esc` schließt, wenn das Panel die Taste nicht selbst verbraucht. Das Öffnen eines
Panels schließt das vorige. `ui/skin.js` liefert die Bausteine aus den Farben des Themas: `panel`, `title`,
`text`, `button`, `list` (mit Auswahl), `bar`, `portrait`, `keyHint`, `chip`, `input` (Textfeld aus `gpui-base`,
Muster: mitgelieferter Mod `prompt`). Textfelder bleiben im Mod (S2 Nr. 9): `input.focus()` beim Öffnen und nach
50 ms, nach `submit` oder Abbruch `handle.focus()` der Karte; solange ein Textfeld offen ist, bewegen Buchstaben
die Figur nicht.

## §10 Eingabe und Fokus
Muster laut `plan/facts/S2.md` „Festlegungen“, erprobte Vorlage `spike/s2/mods/focuslab/` (übernehmen, nicht neu
erfinden).
- Der Mod hält den Fokus selbst: `handle = cx.focus_handle()` in `init`, Wurzel mit `.track_focus(handle)` und
  eigenem `.key_context("ClankshireMap")`, fokussieren sofort **und** nach 300 ms (beim App-Start und beim
  Layoutwechsel hält der Aufruf in `init` allein nicht), beide Male erst nach `herdr-app status` und nur ohne
  offene Überlagerung außer Toasts (sonst nimmt eine neue Kopie der Karte offenen Einstellungen die Tastatur; A4).
- **Tab:** Das UI-Kit bindet Tab im Kontext `ShellRoot` und nimmt der Karte damit die Tastatur. Die Karte bindet
  in `init` per `cx.bind_keys` `tab` und `shift-tab` auf `clankshire.tab` unter `ClankshireMap`; zusätzlich stehen beide
  in `mod:clankshire` der `keys.json` (nach einem Neuladen der Datei gilt nur noch dieser Eintrag). `clankshire.tab` tut nichts.
- **Rückwege:** Befehl `focus` (auch Notfall-Akkord; schließt zuerst ein offenes Terminal und jede andere
  Überlagerung außer Toasts: Palette, Einstellungen, Hilfe über ihre Kennungen, sonst `overlay.close`), `closed:<overlay-id>`
  von der Terminal-Leiste (sofort und nach 50 ms fokussieren; nur wenn `<overlay-id>` der offene eigene Dialog ist,
  sonst als veraltete Meldung ignorieren, z. B. nach dem Neuöffnen durch den Weg „terminal“), Klick in die Karte
  (GPUI fokussiert selbst), Änderung von `focused()` (im Render vergleichen, 30 ms später prüfen) und Weg
  **„verloren“** (alle 200 ms, nur solange das Fokusziel die Tastatur nicht hat und das Fenster aktiv ist).
  Beide laufen in allen Modi außer `terminal`; Fokusziel ist das Textfeld eines offenen Panels, sonst `handle`
  (wie `refocus` in focuslab). `focused()`-Weg und „verloren“ fragen zuerst `exec("herdr-app", ["status"])` und
  holen den Fokus nur, wenn keine Überlagerung außer Toasts offen ist: Palette, Einstellungen, Hilfe und Dialoge
  behalten die Tastatur. Das ist kein blinder Wächter. Gilt nur in Layouts, in denen außer der Karte nichts die
  Tastatur halten kann (kein Terminal-Block, kein Stapel mit Agent).
- **Modus `terminal`:** Nur `closed:<id>` und `focus` holen die Tastatur auf die Karte. Weg **„terminal“** (alle
  200 ms, nur `kind: "dialog"`, Fenster aktiv, Dialog älter als 400 ms): Meldet `focused()` nicht
  `{ pane: null, terminal: <Dialog-Terminal> }` und listet `status` außer Toasts nur `layout`, öffnet die Karte den Dialog neu
  (Palette, Einstellungen, Hilfe oder ein Klick auf die Leiste hatten dem Terminal die Tastatur genommen).
- **Gedrückte Tasten** als Menge aus `on_key_down` und `on_key_up`; `is_held` ignorieren. Bewegt wird nur nach §6
  (eine lange Transition, kein Zeitgeber je Kachel). Solange Tasten gehalten werden, läuft ein Prüf-Zeitgeber
  (150 ms) ohne Bewegung und ohne `cx.notify()`: Sieht er `!handle.is_focused()` **oder**
  `window().active === false`, leert er die Menge (bei inaktivem Fenster bleibt `is_focused()` wahr, das `key_up`
  geht an das andere Fenster). Das Leeren wirkt wie Loslassen: Halt an der nächsten Kachelmitte. Zusätzlich
  prüft der Render, der beim (De-)Aktivieren des Fensters ohnehin läuft, `window().active` (schnellerer Halt). Geleert wird
  außerdem, wenn ein Panel oder das Terminal öffnet. Die Prüfung im Zeitgeber gilt nicht für Tasten, die über
  `key:` von außen kamen.
- Tastenbelegung als Tabelle Aktion → Tasten (Spec 04 §1), aus `client.json` überschreibbar.
  `input.js` übersetzt Tasten in Aktionen; Panels und Welt sehen nur Aktionen. Tasten, die in `keys.json`
  gebunden sind, lösen kein `on_key_down` aus.
- Befehle von außen (`nextCommand()`): `focus`, `close-terminal`, `closed:<overlay-id>`,
  `termbar:<overlay-id>:<terminal>`, `hello`, `tab`, `notice:<text>`, `key:<down|up>:<taste>`, `debug:<…>`.
  Eine Taste über `key:` nimmt denselben Weg wie eine echte Taste.

## §11 Debug-Kanal und Dump
Aufruf: `tools/dev.sh do clankshire.<befehl>[:<arg>…]`. Alles nach dem ersten Punkt kommt unverändert als Text in
`nextCommand()`; JSON-Argumente werden verworfen, Texte mit Sonderzeichen per `encodeURIComponent`. Die Karte muss
im gezeigten Layout stehen und sichtbar sein, sonst endet der Aufruf mit Exit 1. Befehle werden der Reihe nach
abgearbeitet; die Antwort kommt beim Zustellen, nicht nach der Bearbeitung. Jede gezeigte Kopie des Mods bekommt
jeden Befehl, auch die Terminal-Leiste: Bearbeitet werden sie nur von der Rolle `world`; die Leiste reagiert nur
auf `hello`, die Welt ignoriert `hello`.
| Befehl | Wirkung |
|---|---|
| `debug:dump[:<token>]` | schreibt `state/dump.json` über `state/dump.json.tmp` und `mv` (nie halb lesbar); das Token steht im Feld `req` |
| `key:down:<taste>`, `key:up:<taste>` | Taste drücken, loslassen |
| `debug:tp:<x>,<y>[,<karte>]` | Spieler versetzen |
| `debug:pos:<px>,<py>[,<karte>[,<dir>]]` | Spieler auf eine freie Stelle in Zeichenpixeln setzen (Bewegungsart `free`; Fußkasten muss frei sein) |
| `debug:spawn:<n>[:walk\|stand[:<x>,<y>]]` | n Test-Figuren ohne Agent, die umherlaufen oder stehen; `0` entfernt sie |
| `debug:fake:<szenario>` | Fake-Quelle mit `tests/fixtures/<szenario>.json` einschalten; `debug:fake:off` zurück |
| `debug:step:<ms>` | Fake-Zeit vorstellen |
| `debug:open:<panel>[:<argument>]`, `debug:close` | Panel öffnen, schließen (`test` = Test-Panel) |
| `debug:set:<key>:<wert>` | Einstellung nur für diesen Lauf: `n`, `animations`, `hide` (`hud,tags`), `debug_overlay`, `movement`, `sit_after_s`, `free_drift_after_s`, `free_drift_s` |
| `debug:fig:<id>:<feld>:<json>` | ein Feld einer Figur setzen (`state`, `bubble`, `dim`, `anim`, `dir`, `name`, `agentId`) |
| `debug:system:faulty`, `debug:clear[:errors]` | absichtlich fehlerhaftes Test-System; Fehlerliste leeren |
| `debug:overlay:<terminal>\|close` | Test-Dialog mit Terminal ohne Leiste (Fokus-Tests, A4) |
| `debug:time:<HH:MM>`, `debug:time:real` | E1: feste Uhrzeit für Tag und Nacht in diesem Lauf (springt ohne Übergang); zurück zur echten Uhr |
| `debug:weather:<clear\|rain\|fog\|snow>`, `debug:weather:auto` | E1: Wetterart festlegen (geht vor der Quelle, auch vor `off`); die Quelle entscheidet wieder |
| `debug:weather:url:<adresse>`, `debug:weather:fetch` | E1: beide Anfragen des echten Wetters an eine andere Adresse (URI-kodiert; Tests: falsche Adresse oder lokaler Stub, nie der echte Dienst); den letzten Versuch vergessen |
| weitere | aus `commands` der Systeme |
Dump (Felder dürfen wachsen, nie wegfallen):
```json
{ "t": 0, "seq": 0, "req": null, "mode": "walk", "focused": true, "window_active": true, "n": 2, "scale": 1.25, "zoom": 1, "view": [960, 540],
  "project": "shared:sp3", "map": "lager", "camera": [320, 96],
  "player": { "map": "lager", "tile": [30, 20], "dir": "down", "moving": false },
  "figures": [ { "id": "mira", "char": "mira", "agent": "t7", "map": "lager", "tile": [12, 8], "state": "working",
                 "anim": "work.forge", "dir": "up", "goal": "schmiede", "tag": ["Mira", "Sortierbot: Code"],
                 "bubble": null, "dim": false } ],
  "agents": [], "notices": [], "panel": null, "overlay": null,
  "timers": { "anim": true, "logic": true }, "renders": 0, "systems": {}, "errors": [] }
```
Ergänzt durch E1: `systems.daynight` mit `on`, `interior`, `clock` (`HH:MM` der benutzten Uhr), `override`, `phase`,
`blend` (genau), `night` und `dusk` (gezeichnete Stufen, 0,001 = auf dem Weg hinein oder hinaus), `fade_ms`
(Deckkraft-Übergang, 0 nach einem Sprung), `lights` (gezeichnete Lichtschein-Bilder), `glow`, `planes` (`dark`,
`dusk`), `phases` (Zahl der Phasenwechsel); `systems.weather` mit `mode`, `kind`, `shown`, `source`
(`random`/`real`/`debug`/`off`), `fallback`, `until_ms`, `step`, `frame`, `frames_drawn` (gezeichnete Schritte),
`layer`, `tiles`, `real` (`place`, `at`, `ok`, `kind`, `code`, `error`, `fetches`, `busy`, `coords`), `url` (nur bei
anderer Adresse), `hud` (das Wort im HUD oder `null`).
Ergänzt durch B1: `fake_log` (Aktionen der Fake-Quelle, Spec 03 §12; `null` ohne Fake-Quelle); je Figur `slot`
(der tatsächlich gezeichnete Slot nach den Ersatzregeln), `spot`, `target` (`at`, `map`, `place`, `spot`, `kind`,
`intent` des Ziels der Regie), `stay` (Regie: stehen bleiben), `hop` (Zielkarte eines Türwegs) und `drawn` (was das
Element der Figur zuletzt erklärt hat, je Änderung ein Eintrag `{ t, frame, x, y, dur, fresh, map, leg }`; der
Spieler hat `player.drawn`); unter `systems.agents` `project_name` (Name des Spaces des aktuellen Projekts),
`cmd_error` (letzte falsche Eingabe eines Debug-Befehls) und `waiting` (Befehle, die auf ein ladendes Szenario
warten).
Ergänzt durch E2: je Figur `life` (`{ act, until, phase }`: Tätigkeit des Eigenlebens, bis wann in Millisekunden der
Eigenleben-Uhr, Abschnitt etwa `go`/`talk` eines Besuchs; `null` ohne Eigenleben); unter `systems.life` `on`,
`hooked`, `clock`, `time`, `factor`, `phase`, `seed`, `decisions`, `figures` (Pläne mit Ziel), `mem`, `history` (je
Figur die letzten Tätigkeiten), `cheers`, `away`, `gate`, `greet` (`n`, `text`), `messenger`, `update` (`ready`, `stub`,
`applied`, `dismissed`), `log`, `last_error`; Panel `news`: `version`, `headlines`, `items`, `sel`, `item`, `confirm`.
Debug-Befehle von E2: `debug:life:fast:<k>` (Eigenleben-Uhr k-mal so schnell, Gehen bleibt echt),
`debug:life:time:<HH:MM>|real` (Tageszeit der Eigenleben-Uhr; `debug:time` gehört E1), `debug:life:seed:<n>`,
`debug:life:do:<figur>:<tätigkeit>[:<gastgeber>]`, `debug:life:away:<minuten>`, `debug:life:back`,
`debug:life:update:<JSON von updates()>|off` (Ersatz für `updates()`; dann zählt „Neustart“ nur, `run("app.update")`
läuft nie).
Ergänzt durch E4: `audio` (oberste Ebene, `host/audio.js`): `muted` (`HERDR_APP_NO_SOUND`), `played`, `skipped`,
`playing` (Töne, die gerade zählen), `closed`, `last` (die letzten 20 Töne `{ t, key, why, played, skip, via, vol }`;
`skip`: `missing`, `app_off`, `off`, `volume0`, `step_off`, `again`, `busy`, `closed`; `via`: `playSound` oder
`paplay`), `music` (`state` `off`/`playing`/`paused`, `pid` des Wächters, `files`, `volume`, `paused`, `starts`,
`stops`, `killed_old` [{ pid, why, t, own }], `ops`, `ipc` (letzter Befehl an `mpv`), `error`, `probe` { volume,
pause, path } nach `debug:music:probe`, `why`, `socket`, `pidfile`); `systems.audio`: `phase`, `list`
(`day`/`night`/`debug`), `want` { files, volume, paused, list }, `applied`, `fade`, `override`, `terminal`, `keys`
(Tasten-Töne), `denies`, `counts` (gespielte Töne je Schlüssel), `events`. Befehle `debug:sfx:<schlüssel>[,<schlüssel>…]`
(jeder einmal, sofort; die Begrenzung gilt), `debug:music:file:<URI-kodierter absoluter Pfad>[,…]` (diese Liste
für Tag und Nacht in diesem Lauf), `debug:music:theme` (wieder die Listen des Themas), `debug:music:probe`.
Ergänzt durch E3: `systems.stats` (`tool`, `dir` Zustandsordner, `runs`, `busy`, `last` { code, ms, error, at },
`due_in`, `adopted`, `levels` { Figur: Stufe }, `levelups` [{ char, from, to, t, shown }], `banner`, `cheer`
(Figuren-Kennungen), `blocked` (Adressen mit offener Blockade), `logged` (geschriebene Blockade-Zeilen), `source`,
`updated`, `terms`, `since` { Terminal: Beginn der Zuteilung }, `polls` (Abfragen der verborgenen Welt), `fake`,
`every`, `cmd_error`); Panel `chronicle` (`tab`, `range`, `top`, `state`, `source`, `error`, `rows`, `lines`). Befehle
`debug:stats:run` (Auswertung sofort), `debug:stats:fake:on|off` (Blockaden und Zuordnung auch mit der Fake-Quelle),
`debug:stats:every:<ms>`, `debug:stats:poll` (die Abfrage der verborgenen Welt einmal, auch sichtbar). Ausnahme zu
§5: Ist die Welt verborgen, liest ein Auftrag von `systems/stats.js` alle 5 s eine Momentaufnahme der Quelle, nur
um Blockaden ins Protokoll zu schreiben (Spec 04 §13); sonst läuft dann keine Logik. Weltfelder `world.levels` { Figur: { level, xp, into, need } },
`world.stats` { data (stats.json), source, at, error }, `world.statsApi.refresh()`.

## §12 Tests
- `tests/unit/*.test.mjs`: `node --test`, importiert direkt aus `mod/clankshire/src/pure/`.
- `tools/e2e.py`: startet bei Bedarf die Instanz, bietet `do(cmd)`, `dump()`, `shot(pfad)`,
  `wait(bedingung, timeout)`, `fake(szenario)`. Tests in `tests/e2e/test_*.py`, Aufruf
  `python3 tools/e2e.py [muster]`, Rückgabe 1 bei Fehlschlag. Tests prüfen den Dump, nicht Bilder.
  Einzige Bildprüfung: der Pixelvergleich aus A3.
- `dump()` schickt `debug:dump:<token>` und wartet, bis gültiges JSON mit diesem `req` auf der Platte liegt
  (Vorlage `spike/s2/drive.sh`). Ein „neuerer `t`“ reicht nicht: Bei Rückstau kommt sonst ein älterer Dump.
- **Nur bei aktivem Testfenster** (vorher `hl.dsp.focus` auf die PID und prüfen wie `lab.guard()` in
  `spike/s2/lab.py`; geht das nicht, Test überspringen und melden): echte Tasten halten oder rennen, alles mit
  Palette, Einstellungen, Hilfe (Weg „verloren“), der Weg „terminal“, Überlagerungen ohne Leiste. Echte Tasten dann
  mit `wtype` (`-P`/`-p` für Drücken/Loslassen) oder `hl.dsp.send_key_state`.
- Bei inaktivem Fenster taugt `hyprctl dispatch 'hl.dsp.send_shortcut({ mods = "", key = "d", window = "pid:<pid>" })'`
  nur für einzelne Drücke (gehaltene Tasten leert der Prüf-Zeitgeber), vorher Befehl `focus`. In Terminal-Tests nie
  `focus` senden: Er schließt das Terminal.
- Wartezeiten: nach Esc auf Palette, Einstellungen, Hilfe bis `focused: true` (bis 0,5 s; gemessen 47–239 ms im
  Mod, dazu der Weg des Dumps); nach dem Öffnen des Terminals 50 ms, bevor getippt wird.
- Fixtures: `tests/fixtures/*.json` (Spec 03 §12).

## §13 Leistungsziele (gemessen mit `HERDR_APP_BENCH`)
| Lage | Ziel |
|---|---|
| nichts animiert | etwa 0 Fenster-Zeichnungen pro Sekunde |
| 5 arbeitende Figuren, Spieler steht | unter 10 % eines Kerns |
| Spieler läuft, 20 Figuren sichtbar | Frame-Zeit unter 4 ms, kein sichtbares Ruckeln |
| Terminal offen | Animations-Takt aus |
| Animierte Karte (Requisiten oder Figuren mit mehreren Bildern im Blick) | zeichnet mit ihrem Animations-Takt (bis 8 je Sekunde), auch sichtbar und unfokussiert; verborgen und 30 s ruhig 0 Zeichnungen pro Sekunde (N1) |
| Start bis Welt sichtbar | unter 1,5 s |

## §14 Reine Module (`mod/clankshire/src/pure/`), Schnittstellen
```js
// grid.js
makeGrid(rows, k = 1, tile = 2 * k)              // -> { w, h, free(x, y), k, cw, ch, cellFree(cx, cy) } (§6, W1)
gridOf(map)                                      // makeGrid(map.collision, tile / collision_px, map.tile)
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
