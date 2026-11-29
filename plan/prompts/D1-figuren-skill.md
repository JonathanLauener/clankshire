# D1 Figuren-Skill

**Modell:** Sonnet · **Braucht:** G4 · **Instanz:** `INST=d1` · **Gleichzeitig erlaubt mit:** D2

## Auftrag
In Clankshire will der Nutzer neue Figuren so einfach wie möglich anlegen: Er gibt einem Agenten ein Foto und
beschreibt die Persönlichkeit, und der Agent erzeugt das Sprite und fügt die Figur in die Welt ein. Ebenso per
reiner Beschreibung oder mit einer fertigen Sprite-Datei. Du baust dafür den Befehl `tools/clankshire character`
und einen Skill, der einem Agenten diesen Ablauf beibringt. Wichtig: Der Zeichenstil steht noch nicht fest. Der
Skill benutzt deshalb den im Thema eingetragenen „Spritemaker“ und funktioniert unverändert weiter, wenn der
Nutzer später einen anderen Spritemaker oder handgezeichnete Sheets einsetzt.

## Lies zuerst
- `plan/specs/01-inhalte.md` §2, §3, §8, §9, §10 (Persona-Vorlage), §11 (Spritemaker, `look.json`).
- `docs/inhalte.md` (Anleitung aus A1), `tools/spritemakers/retro/LOOK.md`.
- `tools/clankshirelib/formats.py` (Kopfzeilen), eine vorhandene Figur unter `content/themes/*/characters/`, `docs/themes.md`, Skill `.claude/skills/clankshire-theme/`.

## Dir gehören
`tools/clankshirelib/cmd_character.py`, `.claude/skills/clankshire-character/`, `tests/tools/test_character*.py`,
`docs/figuren.md`.

## Was zu bauen ist
1. **`tools/clankshire character`:**
   - `new <id> --name … [--role …] [--look <look.json>] [--persona <datei>] [--greeting …] [--tag-color …]`:
     legt den Ordner an; mit `--look` ruft es den Spritemaker des Standard-Themas und trägt das `sprite`-Objekt
     ein; ohne `--look` entsteht eine Figur ohne Sprite (Platzhalter). Persona aus Datei oder aus der Vorlage.
   - `import <id> <sheet.png> [--cell BxH] [--preset rpgmaker] [--map <zuordnung.json>]`: übernimmt eine fertige
     Sprite-Datei in beliebiger Anordnung und trägt die Zuordnung ein.
   - `inspect <sheet.png>`: schätzt Zellgröße, Spalten, Zeilen aus durchsichtigen Lücken und gleich großen
     Blöcken, gibt einen Vorschlag für `--cell` und eine Zuordnungs-Vorlage aus.
   - `assign <id> --map <karte>|--project <schlüssel> [--remove]`: nimmt die Figur als Bewohner auf.
   - `list`, `remove <id>` (verweigert, solange die Figur Bewohner oder einem laufenden Agenten zugeteilt ist).
   - Jeder ändernde Befehl endet mit `validate`; mit `--build` zusätzlich `build`, `install` und einer Vorschau
     nach `build/preview/<id>.png`.
2. **Skill `.claude/skills/clankshire-character/SKILL.md`** (Auslöser: „Figur anlegen“, „mach meinen Vater als Figur“,
   „neue Figur aus Foto“). Ablauf, den der Skill dem Agenten vorgibt:
   1. Klären, was vorliegt: Foto, Beschreibung oder Sprite-Datei; Name; Persönlichkeit in zwei, drei Sätzen.
      Fehlt etwas davon: einmal nachfragen.
   2. Foto: das Bild ansehen und ein `look.json` ausfüllen (nur Felder aus `LOOK.md` des aktiven
      Spritemakers, dazu `notes` mit zwei Sätzen zu Auffälligem). Beschreibung: ebenso aus dem Text.
      Sprite-Datei: `inspect`, dann `import`.
   3. `persona.md` nach der Vorlage schreiben (Wer du bist, Ton, feste Regel).
   4. `tools/clankshire character new … --build`, dann `assign` auf die gewünschte Karte.
   5. Dem Nutzer die Vorschau zeigen als einzeiligen Befehl (`imv <pfad>`) und fragen, ob etwas am Aussehen
      geändert werden soll. Änderung: `look.json` anpassen und erneut bauen.
   Regeln im Skill: Es entstehen eigene Figuren (Menschen aus dem Umfeld des Nutzers, erfundene Gestalten).
   Figuren aus Filmen, Serien, Spielen oder Comics werden nicht nachgebaut; der Skill bietet stattdessen eine
   eigene Figur mit ähnlicher Rolle an. Fotos bleiben auf der Platte, wo sie sind, und werden nicht ins Projekt kopiert.
3. **`docs/figuren.md`** (Deutsch, kurz): die drei Wege mit je einem Beispiel, wie man später einen anderen
   Spritemaker einträgt, wie man ein handgezeichnetes Sheet einsetzt.

## Abnahme
- `python3 -m unittest discover -s tests/tools -p 'test_character*'` grün: `new` mit und ohne Aussehen, `import`
  mit Raster, mit Voreinstellung, mit eigener Zuordnung; `inspect` erkennt Zellgröße bei drei Test-Sheets
  (32 × 48 ohne Lücke, 48 × 64 mit Lücke und Rand, Einzelbild); `assign` und `remove` mit Schutzregel; jede
  erzeugte Figur besteht `validate`.
- Probelauf des Skills durch dich selbst, im Bericht beschrieben: aus einer Textbeschreibung („Mann um die 60,
  kurze graue Haare, Schnurrbart, eckige Brille, blaues Hemd“) entsteht die Figur `vater` samt Persona, sie ist
  Bewohner von `lager`, `tools/clankshire build` läuft, die Vorschau existiert. Danach in der Instanz: `vater`
  erscheint als Bewohner im Dump.
- Der Skill nennt keinen Spritemaker beim Namen und keine feste Bildgröße (`grep` als Beleg).

## Stolperfallen
- Kein Stil-Urteil: Der Skill wählt Felder aus, er „verbessert“ keine Grafik.
- Kennungen nur `[a-z0-9_-]`, Name frei.
- Eine Figur, die gerade einem laufenden Agenten zugeteilt ist, nicht löschen oder umbenennen.
- `~/.claude/skills/` fasst du nicht an. Die Verknüpfung dorthin setzt der Orchestrator nach Freigabe.
