# T1 Theme-Pakete, Anleitung, Projekt-Skill

**Modell:** Opus · **Braucht:** I1 · **Instanz:** `INST=t1`

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Der Nutzer will später eigene Themes bauen lassen
(Wortlaut: „each map, each background of talking with the characters (which are map based), the characters
themselves and anything view related (like animations when the character is in dialog mode etc) are easily
replaceable and themable … so that my agent does not have to do a lot of work to create new themes. It should also
know what it needs to add for a theme … a clear guide or a skill“). Entscheidungen des Nutzer (G2): ein Ordner je
Theme im Repo, ein Theme umfasst Aussehen **und** Besetzung (Namen, Rollen, Persona, Begrüßungen, Bestätigungs-Sätze),
Auswahl je Projekt mit Standard in den Einstellungen, Anleitung als Projekt-Skill **und** geschriebene Anleitung
(kein eigener Gerüst-Befehl). Du baust die Inhalte in selbsttragende Theme-Pakete um, passt Build und Mod an und
schreibst Anleitung und Skill so, dass ein frischer Agent damit allein ein neues Theme bauen kann.

## Lies zuerst
- `plan/specs/01-inhalte.md` ganz, besonders §0 (Vorgabe), `plan/specs/04-bedienung.md` §5 (Dialogansicht, braucht
  Hintergründe je Bereich und Nahansicht), `plan/specs/02-engine.md` §1.
- `tools/clankshire`, `tools/clankshirelib/` (Build, Prüfung, Installation aus A1), `docs/inhalte.md`,
  `mod/clankshire/src/host/assets.js`, `host/store.js`, `content/`.

## Dir gehören
`content/` (Umbau), `tools/clankshirelib/` (Build, `validate`, `install`, `preview` auf Theme-Pakete), `tests/tools/`,
`mod/clankshire/src/host/assets.js` und die Theme-Auswahl (in `main.js` nur Einhängepunkte), `docs/themes.md` (neu),
`docs/inhalte.md`, `.claude/skills/clankshire-theme/` (neu), `plan/specs/01-inhalte.md` (§1–§11 an die Umsetzung
angleichen; §0 bleibt Vorgabe), Anpassungen in `tests/e2e/`, wo Pfade oder Kennungen sich ändern.

## Was zu bauen ist
1. **Theme-Pakete** nach Spec 01 §0. Ein Platzhalter-Theme (Basis, füllt jede Lücke: Platzhalter-Figur, Karte
   `testfeld`, neutrale Farben, ein Dialog-Hintergrund) und das Theme `lager` (erbt per `extends`, bringt Karte
   `lager` mit beiden Zelten, Besetzung, Farben, Töne mit). Pfade und Kennungen so, dass bestehende Zustandsdateien
   und Tests weiter laden oder klar umgestellt sind.
2. **Neue Inhaltsteile** (Formate in Spec 01 eintragen):
   - je Karte und Innenraum `dialog_bg`, dazu `areas` (Rechteck in Kacheln mit eigenem `dialog_bg`, z. B. „am
     Feuer“); Ersatz `dialog/` des Themes, dann Themenfarbe.
   - je Figur `closeup` (Bild oder Raster mit Slots `dialog.idle`, `dialog.talk`, `dialog.think`); Ersatz: Sprite
     ganzzahlig vergrößert.
   - je Figur `lines` je Sprache (`en`, `de`): `greeting`, `ack` (mehrere kurze Bestätigungs-Sätze wie „Alright,
     I'll look into that.“); Namen, Rollen, Tätigkeitswörter, Ortsnamen je Sprache, Ersatz Englisch.
   - Persona-Vorlage um die feste Regel ergänzen: Jede Antwort beginnt mit einem kurzen Satz, der den Auftrag
     bestätigt, in der Sprache des Nutzers.
   - optional Rahmen für Box und Sprechblase im Theme (sonst aus den Farben gezeichnet).
   - optional ein Titelbild des Themes für das Startmenü (M2), Ersatz ein Dialog-Hintergrund.
   Alle Platzhalter-Bilder per Skript selbst erzeugt (Standardbibliothek + `tools/px.py`), Herkunft in `CREDITS.md`.
3. **Build, Prüfung, Installation** je Theme, mit Vererbung. `tools/clankshire validate` nennt je Fehler, was genau
   fehlt und wie man es behebt (Datei, Größe, Slot, Sprache). Bestehende Befehle bleiben gleich zu bedienen.
4. **Mod:** lädt das Theme je Projekt (`world.json`) mit Standard aus `client.json theme`, Ersatz über `extends`
   bis zum Platzhalter-Theme; Befehl `debug:set:theme:<id>`; der Dump zeigt das Theme und woher jedes Teil kam
   (eigen oder geerbt). Die Dialogansicht selbst baut B3; du lieferst nur das Laden der Teile (Hintergrund für eine
   Kachel, Nahansicht einer Figur, Sätze in der gewählten Sprache) als Funktionen in `host/assets.js`.
5. **Anleitung** `docs/themes.md` (deutsch, für Menschen): Was ein Theme ist, Ordner, Pflicht und optional, jedes
   Teil mit Größe, Format und wo es im Spiel erscheint, Checkliste, Beispiel, Prüfen und Ausprobieren.
6. **Projekt-Skill** `.claude/skills/clankshire-theme/` (liegt schon als Entwurf vor, vom Nutzer geprüft und eventuell
   geändert: an die Umsetzung angleichen, Änderungen des Nutzers nicht überschreiben, Markierungen „vorläufig, T1
   legt fest“ auflösen). `SKILL.md` (mit `name`/`description` im Kopf, wird von jeder
   Claude-Sitzung im Projekt gefunden): Schritt für Schritt ein neues Theme anlegen, was Pflicht ist, wie man
   Bilder in Zeichengröße liefert, wie man prüft (`validate`, `build`, `install` in eine eigene Instanz,
   `debug:set:theme`, Dump), Regeln (eigene Inhalte, CREDITS). Verweist für Einzelheiten auf `docs/themes.md`.

7. **Offene Punkte aus dem Skill-Entwurf** (Orchestrator-Entscheid, Nutzer prüft am Morgen):
   - Standard-Theme steht in `client.json theme` (Nutzer: „Standard in den Einstellungen“); `world.json
     default_theme` entfällt oder ist nur Ersatz beim Laden alter Dateien.
   - `lines` nach Sprache zuerst: `lines.en.greeting`, `lines.en.ack`; Namen und Rollen je Sprache optional
     (`name`/`role` als Text oder `{ "en": …, "de": … }`). Eine `persona.md` je Figur (der Agent antwortet in der
     Sprache des Nutzers).
   - `portrait` bleibt für Hinweise und Leiste; die Dialogansicht nimmt `closeup`. Slot `talk` bleibt für zwei
     Figuren, die sich in der Welt unterhalten (Spec 04 §16); die Dialogansicht nutzt `dialog.*`.
   - Neues Theme-Feld für überzählige Agenten je Sprache (heute fest „Söldner n“ in `pure/assign.js`), z. B.
     `extra_name: { "en": "Mercenary {n}", "de": "Söldner {n}" }`, Standard „Agent {n}“; `assign.js` nimmt es als
     Argument (kleine Nacharbeit an A2, mit Unit-Test).
   - Nahansicht und Dialog-Hintergrund: Seitenverhältnis frei, Einpassung ganzzahlig und mittig, ohne Verzerrung;
     Empfehlung im Skill 16:9 für Hintergründe.
   - Schriften je Theme getrennt bauen (keine Kollision gleichnamiger Dateien in `build/fonts/`).
   - `props[].light.dx/dy` (vom Build schon benutzt) in Spec 01 §4 aufnehmen.
   - Spätere Skills (D1, D2) liegen ebenfalls unter `.claude/skills/`, nicht unter `skills/` (PLAN.md §5 anpassen
     ist Sache des Orchestrators: unter „Braucht Änderung außerhalb“ nennen).
   - Der Skill `.claude/skills/clankshire-theme/` ist noch nicht eingecheckt und wurde von einer anderen Sitzung um den
     lokalen Bildgenerator (ComfyUI, `tools/comfy*.py`, `tools/pixelize.py`) ergänzt: diese Teile unverändert
     lassen, nur die Theme-Formate angleichen. Die Werkzeuge dieser Sitzung (tools/comfy*, tools/pixelize.py,
     tools/figure_batch.py, tests/tools/test_pixelize.py, drafts/cast/, drafts/gen1/) nicht anfassen.

## Abnahme
- `tools/clankshire validate` ohne Fehler für alle Themes; `python3 -m unittest discover -s tests/tools` grün (neue
  Tests: Vererbung, fehlende Pflichtteile mit verständlicher Meldung, Sprachen, Dialog-Teile).
- `node --test tests/unit/` grün; `WS=10 FOCUS=1 INST=t1 python3 tools/e2e.py` zweimal komplett grün, darunter ein
  neuer Test: Umschalten zwischen Platzhalter-Theme und `lager` per `debug:set:theme`, Dump zeigt Herkunft der Teile,
  Hintergrund je Kachel (draußen, Zelt, Bereich am Feuer) und Nahansicht je Figur werden richtig aufgelöst.
- Pixelprobe aus A3 weiter null abweichende Pixel.
- Ein frischer Agent baut in der Gegenprüfung nur mit Skill und Anleitung ein kleines neues Theme; was ihm fehlte,
  wird ergänzt.

## Stolperfallen
- Stil-neutral bleiben: Die Engine nimmt keine Bildgröße und keine Animationszahl an; alles aus dem Manifest.
- Kopieren, nie verlinken (plan/FACTS.md); Laufzeit-Bilder mit Inhalts-Hash im Namen.
- Keine fremden Grafiken; nur selbst erzeugte Platzhalter.
