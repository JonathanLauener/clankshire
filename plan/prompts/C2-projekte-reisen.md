# C2 Projekte und Reisen

**Modell:** Sonnet · **Braucht:** G3 · **Instanz:** `INST=c2` · **Gleichzeitig erlaubt mit:** C1

## Auftrag
In Herdr Castle hat jedes Projekt (ein Herdr-Space) seine eigene Karte, auf Wunsch mit eigenem Thema. Der Nutzer
reist über ein Tor auf der Karte oder über die Projektliste von Projekt zu Projekt und legt dort auch neue
Projekte an. Du baust die Zuordnung Projekt zu Karte, die Projektliste, das Reisen und das Anlegen.

## Lies zuerst
- `plan/specs/04-bedienung.md` §11, §12. `plan/specs/01-inhalte.md` §4, §5, §6.
- `plan/specs/05-mehrspieler.md` §2 (Realm und Projektschlüssel; hier schon richtig umsetzen).
- `plan/specs/02-engine.md` §3, §6 (Portale), §8, §9.
- `mod/castle/src/host/store.js`, `src/portals.js`, `src/systems/agents.js`, `src/teleport.js` (Kopfzeilen).

## Dir gehören
`mod/castle/src/systems/projects.js`, `mod/castle/src/ui/projects.js`, `mod/castle/src/travel.js`,
`tests/e2e/test_project*.py`, `tests/fixtures/two-projects*.json`. In `host/store.js` der Teil für `world.json`,
in `registry.js` und `strings/en.js` und `strings/de.js` (gleiche Schlüssel) die Einträge.

## Was zu bauen ist
1. **System `projects`:** hält `world.json` aktuell: Jeder Space bekommt einen Eintrag (Schlüssel nach
   Spec 05 §2), neue Spaces das Standard-Thema und dessen Kartenvorlage. Verschwundene Spaces bleiben 30 Tage
   eingetragen (für den Fall, dass sie wiederkommen), dann werden sie entfernt.
2. **Aktuelles Projekt:** `world.projectKey`, gespeichert in `client.json`. Wechsel lädt Karte und Thema,
   stellt die letzte Position her (sonst Spawn `tor`, sonst `default`), wählt in der App den Space aus (damit
   neue Tabs dort landen), sendet `project.changed`. Das System `agents` zeigt daraufhin die Figuren dieses Projekts.
3. **Reise:** Abblenden, Wechsel, Aufblenden, Ton `travel`. Bedient auch das Ereignis `project.travel` aus B4
   (Teleport zu einer Figur in einem anderen Projekt: erst reisen, dann neben die Figur).
4. **Projektliste** als Panel nach Spec 04 §11: Gruppen „Geteilt“ und „Lokal“, Zähler je Projekt, `Enter`
   reisen, `N` neues Projekt (Name, Ordner, Thema; legt den Space über die App an), `U` Karte oder Thema ändern
   (Auswahl aus dem Manifest).
5. **Tor:** `gate`-Portale öffnen die Projektliste. Der Spieler tritt danach eine Kachel zurück, damit er nicht
   im Tor steht.
6. **Bewohner je Projekt:** `residents` aus `world.json`, sonst aus der Karte. Änderungen wirken ohne Neustart.

## Abnahme
- `INST=c2 python3 tools/e2e.py project` grün:
  - Zwei Spaces im Fake: zwei Einträge in `world.json` mit richtigen Schlüsseln.
  - Reisen wechselt Karte und Figuren; zurückreisen stellt die Position her.
  - Projekt mit anderer Karte (`testfeld`) und Projekt mit `lager`: je die richtige Karte.
  - Tor betreten öffnet die Liste; Abbrechen lässt den Spieler vor dem Tor stehen.
  - Teleport zu einer Figur im anderen Projekt reist und setzt den Spieler neben sie.
  - Projektschlüssel für `shared_core` gleich `self`, gleich einem Rechnernamen und `null` (Fixtures mit
    `machine` gesetzt und nicht gesetzt).
  - Neustart der Instanz: gleiches Projekt, gleiche Position.
- Live-Test im Bericht: neues Projekt über das Panel anlegen (echter Space in der Instanz), hinreisen, einen
  Agenten dort starten (`tools/castle dispatch`), er erscheint auf der Karte dieses Projekts.

## Stolperfallen
- Space-Kennungen tragen auf Laptops ein Rechner-Präfix, auf dem Server nicht. Nur der Schlüssel aus `ids.js` zählt.
- Die Welt zeigt ein Projekt, Hinweise und Zähler gelten für alle.
- Befehle, die den fokussierten Bereich der App ändern, nehmen der Karte die Tastatur: danach neu fokussieren.
- `world.json` wird später geteilt (Spec 05). Schreib sie nur über eine Funktion in `host/store.js`, nie direkt.
- Theme je Projekt (T1): `src/themes.js` liest `w.worldFile.projects[w.projectKey].theme`. Nach jedem Schreiben von
  `world.json` auch `w.worldFile` erneuern; M2 setzt `world.projectKey` schon beim Wählen im Startmenü.
