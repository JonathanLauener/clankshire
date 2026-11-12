# Doku der installierten Herdr-App 0.1.15

Kopiert am 2026-11-12 aus einer frischen Home der Instanz `v1` (`WS=10 INST=v1 tools/dev.sh start`, erster Start,
vor `tools/dev.sh install`), genau wie `research/herdr-app-0.1.14/` (P0): `AGENTS.md`, `gpui-kit.d.ts`, `herdr.d.ts`,
`keys.json`, `layouts/`, `mods/` ohne Bilder, Töne und Schriften (nur `.js`, `.json`, `.md`, `.ts`). Programm:
`herdr-app 0.1.15` (`~/.local/share/herdr-app/herdr-app`, installiert 2026-11-10), nur gelesen. Kopiert vom Skript
`spike/v1/run_v1.py` (Schritt `docs`, Auswahl in `doc_wanted()`). Gilt vor `research/herdr-app-0.1.14/` (ältere
Quelle) und vor `research/src/`. Unterschiede zu 0.1.14 und ihre Folgen: `plan/facts/V1.md`.

Weggelassen: `mods/<mod>/gpui-kit.d.ts`. Diese Datei ist ein Laufzeit-Erzeugnis von gpui-shell (Kopf: „gpui-shell
rewrites this on every run, in every directory that imports one of them“, „add `gpui-kit.d.ts` to your .gitignore“):
`gpui-kit.d.ts` dieses Ordners mit den Deklarationen aus `herdr.d.ts` in einer Datei, nichts darüber hinaus. In welchen
Mod-Ordnern sie liegt, hängt davon ab, welche Mods bis dahin gelaufen sind; sie gehört nicht zur ausgelieferten Doku.
