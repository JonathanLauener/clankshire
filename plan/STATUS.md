# Stand

Gepflegt vom Orchestrator. Eine Zeile pro Paket. Zustände: offen, läuft, Korrektur, abgenommen, zurückgestellt.

Letzte Änderung: 2026-11-10, A4 abgenommen, G2 wartet auf den Nutzer.
Repo: https://github.com/JonathanLauener/herdr-castle (privat). Pro Paket ein Branch `pkg/<id>-<kurz>`, ein PR mit
`Closes #<Issue>`, Squash-Merge nach bestandener Abnahme.

| ID | Issue | Zustand | Commit | Anmerkung |
|---|---|---|---|---|
| P0 | #1 | abgenommen | 8b417d5 | App 0.1.14 / Core 0.1.19, `tools/dev.sh`, zwei Instanzen parallel möglich |
| S1 | #2 | abgenommen | f1ad060 | Weg A, N=2, 8 Hz; bei 60 fps: 1,9 % CPU (20 Figuren), Laufen gleichmäßig, Kamera ohne Zittern (Rest in #20) |
| S2 | #3 | abgenommen | 47f26d5 | 16 Nummern belegt, 13 Befunde der Nachprüfung behoben; `drive.sh walk 10` 3× grün |
| S3 | #4 | abgenommen | b15c4a5 | 10 Punkte belegt, 16 Dumps; Korrekturen an Spec 03 folgen in G1 |
| G1 | #5 | abgenommen | | Teil 1 (S1, S3) 2da5da8; Teil 2 (S2): Fokus-Muster, Akkorde, keine Toast-Senke in 0.1.14 |
| A1 | #6 | abgenommen | 254a776 | 96 Tool-Tests, Build byte-gleich; 7 Figuren (alle Platzhalter), Karten lager + testfeld mit Innenräumen |
| A2 | #7 | abgenommen | 9b8ab58 | 14 reine Module, 111 Unit-Tests; QuickJS-Verträglichkeit nur über verbotene Sprachmittel geprüft |
| A3 | #8 | abgenommen | f62f648 | e2e 15/15 zweimal, Pixelprobe N=2/N=3/Zoom 1,2 diff 0; 20 Figuren 1,31 ms je Frame; 14 Befunde behoben |
| A4 | #9 | abgenommen | | walk+focus 26/26 zweimal, Suite 41/41, echte Tasten; 14 Befunde (2 hoch) behoben |
| G2 | #10 | wartet auf Nutzer | | |
| B1 | #11 | offen | | |
| B2 | #12 | abgenommen | 195fcea | Hook + `castle hooks`; 57 Tests, 4,3 ms im Mittel; 20 Befunde aus Gegenprüfung behoben; Live-Test read→code→rest |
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
| Modell | 2026-11-10 | jede Aufgabe mit Opus 5.5 |

## Wünsche und Mängel aus den Gates
(leer)
