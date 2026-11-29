# I1 Sprachen Englisch und Deutsch

**Modell:** Opus · **Braucht:** G2-Nacharbeit abgenommen · **Instanz:** `INST=i1`

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Bisher stehen alle Texte der Oberfläche deutsch in
`mod/clankshire/src/strings.de.js`. Der Nutzer will die Oberfläche **umschaltbar Englisch/Deutsch, Standard Englisch**
(Entscheidung bei G2, `plan/STATUS.md`). Du stellst die Texte auf zwei Sprachen um, ohne Verhalten zu ändern. Das
Menü zum Umschalten baut M1; du lieferst die Einstellung und einen Debug-Befehl.

## Lies zuerst
- `CLAUDE.md` (Regel „Sprache“), `plan/specs/02-engine.md` §1, `plan/specs/04-bedienung.md` §18, §1.
- `mod/clankshire/src/strings.de.js` und per `grep` alle Stellen, die daraus importieren.

## Dir gehören
`mod/clankshire/src/strings/` (neu: `en.js`, `de.js`), `mod/clankshire/src/strings.js` (neu, Auswahl), Entfernen von
`strings.de.js`; in allen anderen Dateien unter `mod/clankshire/` nur die Import-Zeilen und Aufrufe der Texte;
`tests/unit/strings.test.mjs` (neu), Anpassungen in `tests/e2e/` nur dort, wo Tests deutsche Texte erwarten.

## Was zu bauen ist
1. `strings/de.js` = bisheriger Inhalt, `strings/en.js` = natürliches, knappes Englisch im Ton eines Spiels
   (Platzhalter wie `{name}` gleich). Beide mit genau denselben Schlüsseln.
2. `strings.js`: wählt nach `client.json lang` (`"en"` oder `"de"`, Standard `"en"`), Ersatz je Schlüssel Englisch.
   Umschalten zur Laufzeit wirkt sofort (Neuzeichnen), Befehl `debug:set:lang:<en|de>`; der Dump zeigt `lang`.
   Standardwert in `host/store.js` ergänzen (`lang: "en"`).
3. Texte, die aus dem Theme kommen (Tätigkeitswörter, Ortsnamen, Begrüßungen), bleiben unverändert; ihre
   Sprachfassungen baut T1.

## Abnahme
- `node --test tests/unit/` grün, darin ein Test: `en.js` und `de.js` haben dieselben Schlüssel und dieselben
  Platzhalter je Schlüssel.
- `WS=10 FOCUS=1 INST=i1 python3 tools/e2e.py` zweimal komplett grün (Arbeitsbereich 9 kann eine Instanz des
  Nutzers belegen), darunter ein neuer Test: Start auf Englisch (Pausenmenü, Hilfe, HUD-Hinweis im Dump englisch),
  `debug:set:lang:de` schaltet sofort auf Deutsch, zurück auf Englisch.
- `grep -rn` nach typisch deutschen Wörtern und Umlauten in `mod/clankshire/src` außerhalb von `strings/` findet nur
  Kommentare oder nichts. Ausnahmen (Orchestrator, nach I1): `pure/filters.js` (Umlaut-Faltung ist Logik),
  `pure/notices.js` `TEXT_DE` (entfernt B4), `pure/assign.js` Ersatzname „Söldner“ (ersetzt T1 durch `extra_name`).

## Stolperfallen
- Ein Text darf nicht beim Laden eines Moduls festgehalten werden, sonst wirkt das Umschalten erst nach einem
  Neustart: Texte bei jedem Render über die Auswahl holen.
- Keine Verhaltensänderung: Alle bisherigen Tests bleiben grün.
