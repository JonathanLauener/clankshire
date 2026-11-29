# Clankshire: Gesamtplan

Stand 2026-11-10. Dieser Plan ist die Übergabe an den ausführenden Orchestrator (Opus) und seine Unteragenten.
Regeln: `CLAUDE.md`. Verträge: `plan/specs/`. Aufträge: `plan/prompts/`. Start: `plan/START.md`.

## 1. Ziel
Eine eigene Oberfläche für die Herdr-Desktop-App als Mod: eine begehbare Pixel-Welt von oben, wie gather.town.
Der Nutzer läuft mit einer Figur über die Karte. Jeder KI-Agent ist eine Figur, die je nach Tätigkeit an einen Ort
geht, ein Namensschild trägt und auf sich aufmerksam macht, wenn sie den Nutzer braucht. Ansprechen öffnet erst
eine Dialogbox, dann das echte Terminal groß über der Karte. Jedes Projekt hat eine eigene Karte. Figuren, Karten
und Themen sind austauschbare Pakete. Das Ganze ist als täglich genutztes Werkzeug gedacht.

## 2. Leitentscheidungen
1. **Gerüst vor Stil.** Erst steht das komplette Gerüst, danach kommt der Zeichenstil. Der Nutzer legt später
   viele Stil-Vorlagen ab. Bis dahin entscheidet niemand über Stil.
2. **Eine Platzhalter-Figur.** Entwickelt und getestet wird mit genau einer Figur (`platzhalter`, aus dem
   vorhandenen kantigen Generator). Alle Figuren der Entwicklungs-Besetzung benutzen sie und unterscheiden sich
   nur durch Name und Farbe des Namensschilds.
3. **Alles Sichtbare ist Inhalt.** Figuren, Karten, Themen liegen als Pakete in `content/` in einem festen,
   stil-neutralen Format (Spec 01): beliebige Bildgröße, beliebige Animationen, fremde Sheet-Anordnungen.
   Fehlt eine Animation, greift eine Ersatzkette. Eine Figur mit einem einzigen Bild funktioniert.
4. **Erst prüfen, dann bauen.** Die Recherche stammt aus Quelltext. Phase 1 prüft sie am laufenden Programm.
5. **Prüfbar ohne Menschen.** Der Mod hat einen Debug-Kanal (Befehle von außen, Zustands-Dump) und eine
   Fake-Quelle für Agenten. Damit testen Agenten Verhalten selbst, ohne Bilder zu betrachten und ohne ständig
   echte Claude-Sitzungen zu starten.
6. **Kleine Pakete mit klaren Besitzern.** Jedes Paket hat eigene Dateien, einen Vertrag und Abnahme-Befehle.
7. **Sparsam mit Tokens.** Unteragenten lesen nur ihren Auftrag und die genannten Abschnitte. Der Orchestrator
   prüft über Befehle, nicht durch Nachlesen von Code.

## 3. Was am Ende da ist
Genaues Verhalten: Spec 04. Hier die Übersicht, wie mit dem Nutzer besprochen.

| Bereich | Verhalten |
|---|---|
| Welt | Vollbild-Karte von oben, eigene Figur läuft mit WASD oder Pfeilen, Kamera folgt. Zelte und Gebäude sind betretbar (Innenräume als eigene kleine Karten). |
| Figuren | Jede Figur ist Aussehen plus Persönlichkeit. Jede Karte hat feste Bewohner. Ein neuer Agent bekommt den nächsten freien Bewohner oder der Nutzer wählt. Bewohner ohne Auftrag leben ihr eigenes Leben. |
| Tätigkeit | Figuren gehen an Orte: Code schreiben = Schmiede, lesen und planen = Kartentisch, Tests = Übungsplatz, Websuche = Ausguck, Pause = Lagerfeuer. Keine Sprechblasen. |
| Namensschild | Wie ein Gamertag: Name, darunter Aufgabe und Tätigkeit, zum Beispiel „Teichner Sortierbot: Recherche“. |
| Braucht dich | Die Figur springt oder wundert sich. Oben rechts erscheint ein Hinweis „Mira braucht dich“. Einfache Bestätigungen lassen sich direkt im Hinweis beantworten. Bei echten Fragen: teleportieren oder selbst hinlaufen. |
| Ansprechen | Erst Dialogbox mit letzter Nachricht und Schnellantworten, eine Taste weiter das echte Terminal groß über der Karte. |
| Anführerin | Befehlsmenü (Figur, Projekt, Aufgabe wählen und losschicken) und zusätzlich ein echter, dauerhaft laufender Orchestrator-Agent, der Arbeit aufteilt und Figuren losschickt. |
| Projekte | Eine Karte pro Projekt (Herdr-Space), jede mit eigenem Thema möglich. Reisen über ein Tor oder die Projektliste. |
| Finden | Aufklappbare Übersichtskarte mit allen Agenten in Echtzeit, Filter (Projekt, Zustand, Tätigkeit, Figur), Schnellsuche, Teleport. |
| Erschaffen | Ein Skill: Der Nutzer gibt einem Agenten ein Foto und die Persönlichkeit, der Agent erzeugt die Figur und fügt sie ein. Auch per Beschreibung oder fertiger Sprite-Datei. Karten entstehen ebenso per Auftrag an Claude. |
| Extras | Tag und Nacht nach echter Uhrzeit, Wetter, Eigenleben der Figuren, Stufen und Statistik, Töne und Musik. |
| Mehrspieler | Später, erst 2, höchstens 4 Personen. Die Welt läuft auf dem Heimserver, jeder verbindet sich vom eigenen Laptop. Daneben ein rein lokaler Modus ohne Mehrspieler. |
| Themen | Orte, Besetzung, Aussehen der Oberfläche, Töne sind pro Thema gebündelt. Erstes Thema: Söldnerlager. |

## 4. Aufbau in Kürze
- **herdr-core** führt Terminals und Agenten aus und zeichnet nichts. **herdr-app** ist das Fenster. Die Welt ist
  ein Mod der App (`clankshire`) plus ein Layout (`clankshire.json`), das nur diesen Mod zeigt.
- **Mod `clankshire`** (Spec 02): reine Logik (Wege, Regie, Zuteilung: mit Node testbar), eine dünne Schicht zu Herdr
  (Daten lesen, Aktionen auslösen), Zeichnen (Karte, Figuren, Schilder, Panels), Eingabe und Fokus,
  austauschbare Systeme (Tag/Nacht, Wetter, Eigenleben, Statistik, Ton, Mitspieler).
- **Inhalte** (Spec 01): Quellen in `content/`, `tools/clankshire build` prüft und backt sie in die Laufzeitform
  (ganzzahlig vergrößerte Bilder, Karten in Kacheln geschnitten, ein `manifest.json`).
- **Anbindung an Agenten** (Spec 03): Zustand aus `terminals()`, Figur und Tätigkeit über Terminal-Labels
  (`clankshire.char`, `clankshire.act`), Tätigkeit geliefert von einem Claude-Code-Hook, Antworten über `hc keys`.
- **Mehrspieler** (Spec 05): Spaces und Agenten teilt Herdr selbst (`hc machine add` über SSH). Die Positionen
  der Mitspieler laufen über einen kleinen eigenen Dienst auf dem Server.

## 5. Ordner
| Ordner | Inhalt |
|---|---|
| `plan/` | dieser Plan, Verträge, Aufträge, Fakten, Stand |
| `mod/clankshire/` | der Mod (Toast-Senke `mod/clankshire-toast/` erst mit einer App-Version, die sie zulässt; S2) |
| `layouts/`, `keys/` | `clankshire.json`; Akkorde `clankshire.json` |
| `content/` | Theme-Pakete `themes/<id>/` mit Karten, Figuren, Dialog-Bildern (Quellen in Zeichengröße), `defaults.json` |
| `tools/` | `clankshire` (Befehlszeile), `dev.sh`, `e2e.py`, `px.py`, `spritemakers/`, `proplibs/`, `mapkit/` |
| `hooks/`, `.claude/skills/`, `relay/` | Claude-Code-Hook, Projekt-Skills, Mehrspieler-Dienst |
| `tests/` | `unit/` (Node), `tools/` (Python), `e2e/` |
| `spike/` | Versuche aus Phase 1 |
| `docs/` | Anleitungen für den Nutzer |
| `research/`, `drafts/`, `archive/` | Recherche, alte Entwürfe, Abgelegtes |
| `.dev/` | Entwicklungs-Instanzen der App (nicht in Git) |

## 6. Phasen und Pakete
„Braucht“ nennt Pakete, die vorher abgenommen sein müssen. Gleichzeitig laufen höchstens drei Agenten.
Modell: Empfehlung. Opus für alles mit Fokus, Zeitverhalten oder Architektur, Sonnet für klar umrissene Fleißarbeit.

| Phase | ID | Paket | Modell | Braucht | Gleichzeitig mit | Ergebnis |
|---|---|---|---|---|---|---|
| 0 Setup | P0 | Einrichtung | Orchestrator selbst | Freigabe Installation | | Git, App installiert, `tools/dev.sh`, Ordner |
| 1 Prüfen | S1 | Zeichnen und Leistung | Opus | P0 | S3 | `plan/facts/S1.md` |
| | S2 | Tasten, Fokus, Überlagerungen, Steuerung von außen | Opus | S1 (Fenster muss aktiv sein) | S3 | `plan/facts/S2.md` |
| | S3 | Daten, Labels, Hook, Antworten, Agenten starten | Opus | P0 | S1, S2 | `plan/facts/S3.md`, echte Dumps |
| | G1 | Gate: Fakten abgleichen | Orchestrator | S1–S3 | | `plan/FACTS.md`, angepasste Specs |
| 2 Gerüst | A1 | Inhalte und Build | Sonnet | G1 | A2 | `tools/clankshire`, Entwicklungs-Inhalte |
| | A2 | Reine Logik | Opus | G1 | A1 | `mod/clankshire/src/pure/`, Unit-Tests |
| | A3 | Mod-Gerüst und Zeichnen | Opus | A1, A2 | | Welt sichtbar, Debug-Kanal, E2E |
| | A4 | Eingabe, Laufen, Kamera, Türen | Opus | A3 | | spielbare Welt |
| | G2 | Gate: Nutzer läuft herum | Nutzer | A4 | | |
| 2b Nacharbeit G2 | I1 | Sprachen Englisch/Deutsch (Standard Englisch) | Opus | G2 | | `strings/en.js`, `strings/de.js` |
| | T1 | Theme-Pakete, Anleitung, Projekt-Skill | Opus | I1 | | `content/themes/<id>/` selbsttragend, `docs/themes.md`, `.claude/skills/clankshire-theme/` |
| 3 Agenten | B1 | Agenten als Figuren | Opus | T1 | B2 | Figuren folgen Agenten |
| | B2 | Hook für Tätigkeit | Sonnet | G2 | B1 | `hooks/`, `clankshire hooks` |
| | B3 | Dialogansicht und Terminal | Opus | B1 | | Ansprechen in Nahansicht, Terminal über der Karte |
| | B4 | Hinweise und Schnellantworten | Opus | B3 | | „braucht dich“ oben rechts |
| | M1 | Einstellungsmenü mit Tastenbelegung und Sprache | Opus | B4 | | Wunsch aus G2 |
| | M2 | Startmenü (Fortsetzen, Projekt/Karte, Sitzung beitreten, Einstellungen) | Opus | M1 | | Wunsch aus G2 |
| | G3 | Gate: echter Agent in der Welt | Nutzer | B2, B4, M2 | | |
| 4 Führen und Finden | C1 | Befehle und Anführerin | Opus | G3 | C2 | Agenten aus der Welt starten |
| | C2 | Projekte und Reisen | Sonnet | G3 | C1 | Karte pro Projekt |
| | C3 | Übersichtskarte, Filter, Suche | Sonnet | C2 | | Finden und Teleport |
| | C4 | Alltagstauglichkeit | Opus | C1, C3 | | Einstellungen, Hilfe, echte Installation |
| | G4 | Gate: Alltag, einige Tage nutzen | Nutzer | C4 | | Wunschliste |
| 5 Erschaffen | D1 | Figuren-Skill | Sonnet | G4 | D2 | Figur aus Foto, Beschreibung, Datei |
| | D2 | Karten-Skill | Sonnet | G4 | D1 | Karte per Auftrag |
| | G5 | Gate: Nutzer erschafft Figur und Karte | Nutzer | D1, D2 | | |
| 6 Extras | E1 | Tag, Nacht, Wetter | Sonnet | G4 | E2, E3 | |
| | E2 | Eigenleben | Sonnet | G4 | E1, E3 | |
| | E3 | Stufen und Chronik | Sonnet | G4, B2 | E1, E2 | |
| | E4 | Töne und Musik | Sonnet | G4 | | |
| | G6 | Gate: Extras | Nutzer | E1–E4 | | |
| 7 Mehrspieler | F0 | Prüfen mit Laptop | Opus | G4, Nutzer am Laptop | | `plan/facts/F0.md` |
| | F1 | Dienst und Mitspieler | Opus | F0 | | `relay/`, Mitspieler sichtbar |
| | F2 | Einrichtung Laptop, Nur-lokal | Sonnet | F1 | | `clankshire remote` |
| | G7 | Gate: zwei Personen | Nutzer | F2 | | |
| 8 Abschluss | Z1 | Unabhängige Prüfung | Opus | alles | | Mängelliste, dann Korrekturen |

**Modell (Nutzer, 2026-11-10):** Alle Pakete laufen mit Opus 5.5, auch wo die Tabelle Sonnet nennt.

Phasen 5, 6 und 7 hängen nur von G4 ab und dürfen in anderer Reihenfolge laufen, wenn der Nutzer es wünscht.

## 7. Gates: was der Nutzer prüft
Vor jedem Nutzer-Gate schreibt der Orchestrator in `plan/STATUS.md`, was fertig ist, und gibt dem Nutzer auf
Deutsch eine kurze Liste zum Ausprobieren mit den nötigen Befehlen. Dann wartet er.

| Gate | Prüfung |
|---|---|
| G1 | Kein Nutzer-Test. Orchestrator meldet in fünf Sätzen: was bestätigt ist, was anders ist, was sich am Plan ändert. Bei zwei oder mehr unlösbaren Punkten: anhalten und mit dem Nutzer Plan B besprechen (eigenes Programm direkt auf herdr-core). |
| G2 | Herumlaufen im Lager, scharfe Pixel, Kamera, ein Zelt betreten und verlassen, 20 Test-Figuren bewegen sich, Fenster fühlt sich flüssig an. |
| G3 | Echten Claude-Agenten starten: Figur erscheint, geht beim Schreiben zur Schmiede, springt bei einer Rückfrage, Hinweis oben rechts, Bestätigung per Taste, Dialogbox, Terminal öffnen und schließen. |
| G4 | Einen Arbeitstag damit arbeiten: Agenten über das Befehlsmenü und über die Anführerin starten, zwei Projekte, Übersichtskarte, Filter, Suche, klassische Ansicht und zurück. Danach Wunschliste. |
| G5 | „Vater“ aus einem Foto erzeugen lassen, eine eigene Sprite-Datei einsetzen, eine neue Karte per Auftrag bauen lassen. |
| G6 | Abend und Nacht, Regen, Figuren am Feuer, Stufenaufstieg, Töne und Musik, alles einzeln abschaltbar. |
| G7 | Zwei Personen sehen sich laufen, sehen dieselben Agenten, beantworten nicht doppelt. Lokaler Modus getrennt. |

## 8. Freigaben, die nur der Nutzer geben kann
Der Orchestrator fragt jeweils einmal, kurz, mit dem genauen Befehl.
| Wann | Was |
|---|---|
| P0 | Herdr-App installieren (`curl -fsSL https://releases.herdr.dev/app/install.sh \| sh`, landet in `~/.local/bin`). Welcher Hyprland-Arbeitsbereich für Testfenster frei bleibt. |
| G3 | Hook in `~/.claude/settings.json` eintragen (mit Sicherung, rückbaubar). Bis dahin laufen Hooks nur über `claude --settings <datei>`. |
| G4 | Installation ins echte `~/.config/herdr-app`, `clankshire` nach `~/.local/bin`, Tasten in `keys.json`. |
| G5 | Skills nach `~/.claude/skills/` verlinken. |
| F0 | Welches Konto auf dem Server die geteilte Welt führt (eigenes Konto empfohlen), SSH-Zugang für die Laptops, Tunnel oder LAN-Port mit ufw-Regel. |
| jederzeit | Privates GitHub-Repository anlegen (`gh repo create --private`): nur auf Wunsch. |

## 9. Risiken und Ausweichwege
| Nr | Risiko | Ausweichweg |
|---|---|---|
| R1 | Ausschnitt aus einem Sprite-Sheet (Clip-Fenster) funktioniert nicht sauber | Build erzeugt ein Bild pro Frame, gestapelt mit Deckkraft 0/1 (in fremdem Mod erprobt) |
| R2 | Pixel bei Skalierung 1,25 nicht scharf zu bekommen | Skalierung manuell einstellen, Rechteck-SVG-Weg, notfalls leichte Unschärfe hinnehmen und dem Nutzer zeigen |
| R3 | Tastatur-Fokus geht der Karte verloren | Dialoge nur im Mod zeichnen, Terminal als Stapel im Layout statt Überlagerung, Notfall-Taste `clankshire.focus` |
| R4 | Dauer-Animation kostet zu viel | Gemeinsamer Zeitgeber langsamer, Welt pausiert unter dem Terminal und bei inaktivem Fenster, Schalter „Animationen aus“ |
| R5 | Mod-Befehle von außen (`herdr-app do clankshire.…`) gehen nicht | Befehls-Eingang über überwachten Ordner, sonst `wtype` / `hyprctl sendshortcut` |
| R6 | Welche Taste welche Claude-Rückfrage beantwortet, ist unzuverlässig | `PermissionRequest`-Hook, der auf die Antwort aus der Welt wartet |
| R7 | Labels vertragen keine langen Werte | Letzte Nachricht aus Datei (lokal) oder `hc read` (über Rechner hinweg) |
| R8 | App-Update ändert die Mod-Schnittstelle (Version 0.1.x, schnelle Folge) | Version in `plan/FACTS.md` festhalten, `clankshire doctor` warnt, Updates nur bewusst |
| R9 | Zwei Personen ändern gleichzeitig | Herdr meldet den Konflikt selbst; Anzeige „X spricht gerade mit Mira“; erste Antwort gilt |
| R10 | Unteragent kommt nach zwei Korrekturrunden nicht ans Ziel | Frischen Agenten mit Fehlerbericht starten, Paket notfalls teilen |

## 10. Eigene Sprites und Karten später einsetzen
Das ist der Kern von Leitentscheidung 3 und wird in A1 als Anleitung `docs/inhalte.md` geliefert (seit T1: `docs/themes.md` und Skill `clankshire-theme`):
- **Figur:** Ordner `content/themes/<theme>/characters/<id>/` mit `character.json` und einem Sheet in beliebiger Anordnung
  (Raster mit Zuordnung, einzelne Frame-Dateien oder eine Voreinstellung). `tools/clankshire build && tools/clankshire install`.
- **Karte:** Ordner `content/themes/<theme>/maps/<id>/` mit gemaltem Boden-Bild, optionalem Vordergrund-Bild und `map.json`
  (begehbare Fläche, Orte, Türen).
- **Ganzer Stil auf einmal:** ein neuer „Spritemaker“ (`tools/spritemakers/<name>/`) und eine neue
  Requisiten-Bibliothek (`tools/proplibs/<name>/`). Die Skills benutzen dann diese statt der Platzhalter.
- Stil-Vorlagen des Nutzers kommen nach `content/_referenzen/`. Erst wenn der Nutzer es sagt, baut ein eigenes
  Paket daraus einen Spritemaker. Dieses Paket ist nicht Teil dieses Plans.

## 11. Annahmen, die ich gesetzt habe
Der Nutzer kann jede kippen. Der Orchestrator ändert dann Spec und Auftrag, bevor das Paket startet.
1. Texte der Oberfläche auf Deutsch, an einer Stelle gesammelt.
2. Namen der Entwicklungs-Besetzung: Edda (Anführerin), Bruno, Mira, Anselm, Till. Nur Platzhalter.
3. Tasten wie in Spec 04 §1, alle umstellbar.
4. Figuren versperren dem Nutzer nie den Weg.
5. Eine blockierte Figur bleibt stehen, wo sie ist, und macht dort auf sich aufmerksam.
6. Schnellantwort bietet nur „Ja“ und „Nein“, nie „Ja, immer“.
7. Tätigkeit „sonstige Shell-Befehle“ bekommt einen eigenen Ort (Vorratslager).
8. Wetter nach echtem Wetter ist abschaltbar und braucht einen eingetragenen Ort; sonst zufällig.
9. Musik: Es wird nichts Fremdes eingebaut. Platzhalter-Töne werden per Skript erzeugt, Musik legt der Nutzer ab.
10. Mitspieler-Dienst über SSH-Tunnel statt offenem LAN-Port.
11. Normale Shell-Terminals erscheinen nicht als Figuren. Eine Taste öffnet ein eigenes Terminal, eine andere
    wechselt in die klassische Herdr-Ansicht und zurück.

## 12. Nicht Teil dieses Plans
Endgültiger Zeichenstil und endgültige Grafik, Musikstücke, Veröffentlichung in der Herdr-Galerie, Import aus dem
Karten-Editor Tiled (als spätere Erweiterung in Spec 01 vorgemerkt), Unterstützung für macOS und Windows.

## 13. Wünsche aus dem Brainstorming zu herdr-app 0.1.15 (Nutzer, 2026-11-12)
Vom Nutzer ausgewählt; je einem geplanten Paket zugeordnet (der Auftrag dort nennt den Punkt).
| Wunsch | Paket | Kern |
|---|---|---|
| „Folge mir“ | C1 | Im Aktionsmenü der Dialogansicht „Follow me / Folge mir“: die Figur läuft dem Spieler nach, auch über Karten und Innenräume, und arbeitet weiter; „Stop following / Nicht mehr folgen“ schickt sie zurück an ihren Platz. Mehrere Figuren gleichzeitig möglich. |
| Rundgang nach Dringlichkeit | C3 | Die Taste für „nächster Agent“ geht der Reihe nach: wartet auf dich, dann fertig, dann folgt dir, dann zuletzt aktiv. Dieselbe Reihenfolge gilt in Herdrs eigener Agentenliste (`setAgentOrder`). |
| Willkommen am Tor | E2 | Kommt der Nutzer nach einer Pause zurück (Fenster wieder aktiv nach mindestens 10 min), warten die Figuren, die in der Zeit fertig wurden (`done`, nicht gesehen), am Tor; eine Begrüßung nennt die Zahl. Ansprechen schickt sie zufrieden ans Feuer. |
| Bote mit Neuigkeiten von Herdr | E2 | Liegt ein Update bereit (`updates()`), kommt eine Figur ins Lager, „der Erbauer von Herdr“, erzählt die Überschriften der Release Notes und bietet Neustart ins Update an (`run("app.update")`). Die Figur kommt aus dem Theme (neuer Slot, Platzhalter erlaubt). Ohne Name und Aussehen einer echten Person, solange deren Einverständnis nicht vorliegt (Regel „Eigene Inhalte“, Repo wird öffentlich). |

Vorgemerkt, nicht eingeplant: **Außenposten je Rechner** (jede mit Herdr verbundene Maschine ein eigener Posten am
Kartenrand, unerreichbare im Nebel; `machines()`, `space.new` mit `machine`). Aufwand groß, eher Stil. Der
Orchestrator fragt den Nutzer erneut, sobald die erste spielbare Fassung steht (nach G3).

