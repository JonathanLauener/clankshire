# Stand

Gepflegt vom Orchestrator. Eine Zeile pro Paket. Zustände: offen, läuft, Korrektur, abgenommen, zurückgestellt.

Letzte Änderung: 2026-11-10, P0 abgenommen. MVP = Pakete bis G3 (Meilenstein „MVP (bis G3)“ auf GitHub).
Repo: https://github.com/JonathanLauener/herdr-castle (privat). Pro Paket ein Branch `pkg/<id>-<kurz>`, ein PR mit
`Closes #<Issue>`, Squash-Merge nach bestandener Abnahme.

| ID | Issue | Zustand | Commit | Anmerkung |
|---|---|---|---|---|
| P0 | #1 | abgenommen | 8b417d5 | App 0.1.14 / Core 0.1.19, `tools/dev.sh`, zwei Instanzen parallel möglich |
| S1 | #2 | abgenommen (Rest offen) | | Weg A, N=2, 8-Hz-Takt bestätigt; Bildrate, Ruckeln, aktives/verstecktes Fenster nachmessen, sobald die Sitzung entsperrt ist: `INST=s1 python3 spike/s1/run_all.py cost motion freeze bigmap` |
| S2 | #3 | wartet | | braucht entsperrte Sitzung (Fokus, Tasten) |
| S3 | #4 | abgenommen | b15c4a5 | 10 Punkte belegt, 16 Dumps; Korrekturen an Spec 03 folgen in G1 |
| G1 | #5 | Teil 1 fertig | | Teil 1 (S1, S3) eingearbeitet, A1/A2 freigegeben; Teil 2 nach S2, vor A3 |
| A1 | #6 | abgenommen | | 96 Tool-Tests, Build byte-gleich; 7 Figuren (alle Platzhalter), Karten lager + testfeld mit Innenräumen |
| A2 | #7 | abgenommen | | 14 reine Module, 111 Unit-Tests; QuickJS-Verträglichkeit nur über verbotene Sprachmittel geprüft |
| A3 | #8 | offen | | |
| A4 | #9 | offen | | |
| G2 | #10 | offen | | |
| B1 | #11 | offen | | |
| B2 | #12 | offen | | |
| B3 | #13 | offen | | |
| B4 | #14 | offen | | |
| G3 | #15 | offen | | |
| C1 |  | offen | | |
| C2 |  | offen | | |
| C3 |  | offen | | |
| C4 |  | offen | | |
| G4 |  | offen | | |
| D1 |  | offen | | |
| D2 |  | offen | | |
| G5 |  | offen | | |
| E1 |  | offen | | |
| E2 |  | offen | | |
| E3 |  | offen | | |
| E4 |  | offen | | |
| G6 |  | offen | | |
| F0 |  | offen | | |
| F1 |  | offen | | |
| F2 |  | offen | | |
| G7 |  | offen | | |
| Z1 |  | offen | | |

## Freigaben des Nutzers
| Was | Datum | Antwort |
|---|---|---|
| App mit offiziellem Installer installieren (`~/.local/bin`) | 2026-11-10 | Ja |
| Test-Arbeitsbereich | 2026-11-10 | 9 (vorgeschlagen, frei) |
| Privates GitHub-Repo anlegen | 2026-11-10 | Ja („leg dafür ein neues Repo an“) |
| MVP-Umfang | 2026-11-10 | bis G3 |
| Vorgehen | 2026-11-10 | wie im Plan, mit Unteragenten |

## Wünsche und Mängel aus den Gates
(leer)
