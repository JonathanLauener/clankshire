# V1 Fakten gegen herdr-app 0.1.15 abgleichen

**Modell:** Opus · **Braucht:** M2 · **Instanz:** `INST=v1` (Arbeitsbereich 10: `WS=10`) · **Issue:** #51

## Auftrag
Clankshire ist eine begehbare Pixel-Welt als Mod der Herdr-App. Alle geprüften Fakten (`plan/FACTS.md`,
`plan/facts/S1.md`–`S3.md`) und die mitgelieferte Doku (`research/herdr-app-0.1.14/`) stammen von herdr-app
0.1.14. Installiert ist inzwischen **0.1.15** (`herdr-app --version`). Die ganze e2e-Suite (147 Tests) lief bereits
grün auf 0.1.15, weil die Dev-Instanzen das installierte Programm starten. Du prüfst, was sich geändert hat und was
die Suite nicht abdeckt, bevor der Nutzer bei G3 echte Sitzungen anschließt.

## Lies zuerst
- `plan/FACTS.md` ganz; `plan/facts/S1.md`, `S2.md`, `S3.md` nur „Empfehlung“, „Festlegungen“, „Ungeklärt“.
- `research/herdr-app-0.1.14/LIESMICH.md` (woher die Doku kam und wie sie gewonnen wurde).
- `plan/prompts/G1-fakten-abgleich.md` (wie der erste Abgleich lief).

## Dir gehören
`research/herdr-app-0.1.15/` (neu), `plan/FACTS.md`, `plan/facts/V1.md` (neu), Abschnitte der Specs, die wegen
einer echten Abweichung geändert werden müssen (`plan/specs/*.md`, jede Änderung mit Zeile in FACTS unter „Geänderte
Verträge“), `CLAUDE.md` nur die Zeile „Welche Quelle gilt“ Nr. 4 (Versionsnummer), Prüf-Mods unter `spike/v1/`
(neu), `tests/e2e/test_v1*.py` falls ein Fakt dauerhaft geprüft werden soll.

## Was zu tun ist
1. **Doku von 0.1.15 holen**, genau wie LIESMICH es für 0.1.14 beschreibt, nach `research/herdr-app-0.1.15/`, mit
   eigener LIESMICH (Quelle, Datum, Version). Nur lesen, nichts am installierten Programm ändern.
2. **Unterschiede 0.1.14 → 0.1.15** auflisten (`diff -r`, bei großen Dateien gezielt: `AGENTS.md`, `gpui-kit.d.ts`,
   `herdr.d.ts`, `keys.json`, Layouts, Mod-Beispiele). Für jede Änderung: betrifft sie eine Festlegung in FACTS oder
   eine Schnittstelle, die der Mod benutzt (`grep` im Mod nach dem Namen)?
3. **Am laufenden Programm nachprüfen**, was die Suite nicht abdeckt und sich geändert haben könnte, je ein kurzer
   Versuch in deiner Instanz: Akkorde und `keys.json` (Abschnitte `global`, `layout:clankshire`, `mod:clankshire`), Befehle
   von außen (`dev.sh do`), `hc` (Version, Labels, Tasten senden an einen Pane), Hook-Ereignisse über
   `CLANKSHIRE_STATE_DIR` (Spec 03), Toasts, inaktives Fenster und Sichtbarkeit (ob 0.1.15 neu verrät, ob das Fenster
   sichtbar ist: das braucht Paket N1), Fokus-Muster und Terminal-Stapel. Echte Claude-Sitzungen höchstens eine kurze
   mit `--model haiku` und `--permission-mode default`, Hook über `claude --settings`, danach beenden.
4. **Ergebnis** in `plan/facts/V1.md` (Tabelle: Thema, 0.1.14, 0.1.15, geprüft wie, Folge) und `plan/FACTS.md`
   (Versionen auf 0.1.15, jede geänderte Festlegung, „Geänderte Verträge“). `CLAUDE.md` Nr. 4 auf
   `research/herdr-app-0.1.15/` umstellen, `research/herdr-app-0.1.14/` bleibt als ältere Quelle liegen.
5. Ist eine Abweichung so groß, dass ein Kernpunkt (Schärfe, Tastatur-Fokus, Terminal über der Karte, Zustand der
   Agenten lesen) nicht mehr trägt: anhalten und berichten, nichts umbauen.

## Abnahme
- `research/herdr-app-0.1.15/` mit LIESMICH; `plan/facts/V1.md` nennt jede Änderung der Doku mit Folge (auch „keine“).
- Jeder Versuch aus Schritt 3 mit Befehl und Ergebnis in V1.md.
- `node --test tests/unit/`, `node --test tests/e2e/*.mjs` grün; die ganze e2e-Suite einmal grün
  (`WS=10 INST=v1 python3 tools/e2e.py`).

## Stolperfallen
- Nie `~/.config/herdr-app`, `~/.local/share/herdr-app` oder `~/.claude` ändern; nur lesen, wo nötig.
- App-Tests nur hinter der Sperre `.dev/applock.py` und mit `WS=10`; `.dev/g2` (Instanz des Nutzers) nie anfassen.
- Fremde Dateien im Arbeitsbaum (Bildgenerator-Werkzeuge einer anderen Sitzung) nicht anfassen.
