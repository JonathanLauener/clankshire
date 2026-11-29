# D2 Karten-Skill

**Modell:** Sonnet · **Braucht:** G4 · **Instanz:** `INST=d2` · **Gleichzeitig erlaubt mit:** D1

## Auftrag
In Clankshire hat jedes Projekt eine eigene Karte. Der Nutzer will neue Karten per Auftrag an Claude bauen
lassen („bau mir einen Burghof mit Schmiede links und drei Zelten“), auch mit betretbaren Innenräumen. Du baust
einen kleinen Karten-Baukasten in Python, den Befehl `tools/clankshire map` und einen Skill, der einem Agenten den
Ablauf beibringt. Der Zeichenstil steht noch nicht fest: Der Baukasten setzt Karten aus der im Thema
eingetragenen Requisiten-Bibliothek zusammen und funktioniert unverändert mit einer anderen Bibliothek oder mit
von Hand gemalten Bildern.

## Lies zuerst
- `plan/specs/01-inhalte.md` §4, §5, §7, §9, §11. `docs/inhalte.md`.
- `content/themes/lager/maps/lager/make.py` (so entstand die erste Karte) und `tools/proplibs/camp/` (Schnittstelle:
  Bodenmaler, benannte Requisiten mit Ankerpunkt, Grundfläche, Frames, Licht).
- `drafts/v2/BRIEF.md` Abschnitt „Prop contract“.

## Dir gehören
`tools/mapkit/`, `tools/clankshirelib/cmd_map.py`, `.claude/skills/clankshire-map/`, `tests/tools/test_map*.py`, `docs/karten.md`,
`content/themes/lager/maps/burghof/` (Beweis-Karte).

## Was zu bauen ist
1. **`tools/mapkit/`**: eine Klasse `MapBuilder(id, name, size, proplib)` mit
   `ground(…)` (Flächen, Wege, Wasser über den Bodenmaler der Bibliothek), `place(prop, at, …)` (Requisit setzen;
   trägt Grundfläche in die Kollision ein, trennt selbst in Boden-, Tiefen- und Vordergrundanteil nach den
   Angaben der Bibliothek), `block(rect)` / `free(rect)`, `spot(kind, name, at, face)`, `sign(…)`,
   `door(at, interior, spawn)`, `gate(at)`, `spawn(name, at, dir)`, `stroll(at)`, `light(at, radius, color)`,
   `resident(id, home=None)`, `interior(iid, …)` (liefert einen weiteren Builder mit Rücktür), `save()`.
   `save()` schreibt `map.json`, `ground.png`, `front.png`, `props/` nach `content/themes/<theme>/maps/<id>/` und ruft die Prüfung.
   Zusätzlich `MapBuilder.from_images(ground, front=None)` für gemalte Karten: Dann kommen nur Kollision, Orte,
   Türen, Spawns aus dem Skript.
   Hilfen: `fill_missing_kinds()` meldet fehlende Ortsarten, `ascii()` gibt die Kollision mit Orten als Text aus
   (zum Prüfen ohne Bild), `reachability()` listet unerreichbare Plätze.
2. **`tools/clankshire map new <id> --script <make.py>`** (führt das Skript aus und baut), **`list`**,
   **`assign <id> --project <schlüssel>`**, **`check <id>`** (Prüfung plus Erreichbarkeit plus `ascii`).
   `content/themes/lager/maps/lager/make.py` auf den Baukasten umstellen, Ergebnis muss gleich bleiben (gleiche `map.json`
   bis auf Reihenfolge, gleiche Bilder).
3. **Skill `.claude/skills/clankshire-map/SKILL.md`** (Auslöser: „neue Karte“, „bau eine Karte für Projekt X“). Ablauf:
   1. Wunsch klären: Thema, Größe (Standard 60 × 34), was wo stehen soll, welche Innenräume. Fehlt Wesentliches:
      einmal nachfragen.
   2. Requisiten der aktiven Bibliothek auflisten (`python3 -m tools.mapkit props`) und nur vorhandene benutzen.
   3. `content/themes/<theme>/maps/<id>/make.py` schreiben: erst Boden und Wege, dann große Bauten, dann Orte für alle acht
      Ortsarten, Türen und Innenräume, Tor, Spawns, Spazierpunkte, Lichter, Bewohner.
   4. `tools/clankshire map check <id>`: Kollision als Text lesen, Fehler beheben, bis alles erreichbar ist.
   5. Vorschau erzeugen (`tools/clankshire preview map <id> -o … --figures`) und dem Nutzer als einzeiligen
      `imv`-Befehl geben. Erst nach seinem Ja `assign` und `install`.
   Regeln: jede Ortsart mindestens zwei Arbeitsplätze, Wege mindestens zwei Kacheln breit, Tor am Kartenrand,
   keine Arbeitsplätze hinter Vordergrund, der sie ganz verdeckt, eigene Motive statt nachgebauter Orte aus
   bestehenden Werken.
4. **`docs/karten.md`** (Deutsch, kurz): Karte per Auftrag, Karte aus gemalten Bildern, neues Thema anlegen
   (Besetzung, Vorlage, Farben, Töne), andere Requisiten-Bibliothek eintragen.

## Abnahme
- `python3 -m unittest discover -s tests/tools -p 'test_map*'` grün: Requisit sperrt seine Grundfläche;
  Innenraum hat Rücktür; fehlende Ortsart wird gemeldet; unerreichbarer Platz wird gemeldet; `from_images`
  erzeugt eine gültige Karte aus zwei Bildern; umgestelltes `lager` ist inhaltsgleich zur Fassung aus A1.
- Probelauf des Skills durch dich selbst, im Bericht beschrieben: Karte `burghof` (48 × 30) mit allen acht
  Ortsarten, einem Innenraum, einem Tor; `tools/clankshire validate` und `map check burghof` ohne Fehler; Vorschau
  existiert. In der Instanz einem Fake-Projekt zugewiesen: Figuren erreichen dort jeden Ort (E2E mit Szenario `basic`).
- Der Skill nennt keine Requisiten-Bibliothek beim Namen.

## Stolperfallen
- Keine Stil-Arbeit: vorhandene Requisiten setzen, keine neuen zeichnen.
- `front.png` enthält nur, was Figuren verdecken soll. Zu viel Vordergrund versteckt Figuren.
- Kollision immer aus den Grundflächen ableiten und dann prüfen, nie von Hand schätzen.
- Bilder nicht betrachten. Prüfe über `ascii()` und Erreichbarkeit. Die Vorschau ist für den Nutzer.
