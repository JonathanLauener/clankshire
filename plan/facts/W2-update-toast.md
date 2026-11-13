# W2: Update-Pille der App in Test-Instanzen (geprüft 2026-11-13)

Geprüft mit herdr-app 0.1.15, `hc` 0.1.20, Instanz `w2` auf Arbeitsbereich 10. Quelle der Erklärung:
`research/src/herdr-app/src/update.rs` (`start`, `check_core`, `releases`) und `window.rs` (`update_label`, `poll`).

## Ergebnisse
| Nr | Frage | Ergebnis | Beleg | Folge |
|---|---|---|---|---|
| 1 | Was löst die Pille aus? | Die App prüft 10 s nach dem Start (dann stündlich) `<HERDR_RELEASES_URL>/core/latest.json`, Vorgabe `https://releases.herdr.dev`. Ist dort ein neuerer Core derselben Generation als der laufende (`hc` 0.1.20, angeboten 0.1.21), steht er nur im Speicher (`CORE.ready`); das Fenster zeichnet unten rechts „herdr-core 0.1.21 is ready · Open Updates“ samt Schatten über die Karte. Die Release-App prüft immer (beim Bauen gesetztes `HERDR_APP_RELEASE`) | Instanz `w2` ohne Variable gestartet, nach 25 s Bildschirmfoto: Unterschied zum Foto mit Variable nur im Rechteck 399×62 bei (1483, 960) unten rechts, dort 1814 statt 571 Farben | Pixel-Tests (`test_pixel_probe`, `test_dialog_pixel_factor`) sahen den Schatten |
| 2 | Wie abstellen? | `HERDR_RELEASES_URL=http://127.0.0.1:9` in der Umgebung des Fensters: Die Prüfung schlägt sofort fehl (Verbindung abgewiesen), `CORE.ready` bleibt leer, keine Pille. Kein Download, nichts unter `~/.local` geändert | dieselbe Instanz mit Variable: keine Pille; `/proc/<pid>/environ` zeigt die Variable | `tools/dev.sh start` setzt sie bei `UPDATES=0`; `tools/e2e.py` startet jede Instanz so und startet eine Instanz ohne die Variable neu |
| 3 | Merkt sich die Instanz-Home „ready“? | Nein. Nach einem Lauf mit Pille enthält `.dev/w2/home` keine Datei mit „0.1.21“ (`grep -rl` ohne Treffer); der nächste Start mit Variable zeigt keine Pille | Reihenfolge im Versuch: erst ohne, dann mit Variable, dieselbe Home | Kein Aufräumen der Home nötig |
| 4 | Zeichnet die Prüfung auch ohne Pille? | Ja, einmal: Ist die Prüfung fertig (auch fehlgeschlagen), ändert sich `update::status()`, `poll` lässt die Mods neu zeichnen. Gemessen mit Weltkarte und offenem Startmenü, drei Starts: je genau 1 Zeichnung 10–11 s nach dem Prozessstart, sonst 0 bis 22 s | `HERDR_APP_BENCH` je Sekunde gegen den Prozessstart (`/proc/<pid>/stat`) | Zählungen „etwa 0 Zeichnungen“ direkt nach einem Start warten bis 13 s nach dem Prozessstart (`tools/e2e.py` `LAUNCH_SETTLED_S`, `test_start_after_launch`) |

Die Instanz des Nutzers (`INST=g2`) startet ohne `UPDATES=0` wie bisher und sucht weiter Updates.
