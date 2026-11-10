# Fakten (am laufenden Programm geprüft)

Höchste Quelle laut `CLAUDE.md`. Einzelheiten je Prüfpaket in `plan/facts/<ID>.md`. G1 ergänzt die Zusammenfassung.

## Kopf (P0, 2026-11-10)
| Was | Wert |
|---|---|
| herdr-app | 0.1.14 (offizieller Installer, `~/.local/bin/herdr-app` → `~/.local/share/herdr-app/`) |
| herdr-core | `hc 0.1.19` (`~/.local/bin/herdr-core`, `hc` als Link) |
| Hyprland | 0.56.2, Konfiguration in **Lua** |
| Monitore | zwei, je 1920x1080, Skalierung 1,25 |
| Test-Arbeitsbereich | 9 (in `.dev/workspace`) |
| Bisheriges `herdr` (TUI 0.9.1) | unberührt, `/usr/bin/herdr` |

## P0: was der Rauchtest gezeigt hat
1. **Mitgelieferte Doku gilt vor der Recherche-Kopie.** `research/src/herdr-app/defaults/` stammt aus einem
   neueren Quellstand als 0.1.14. Die Fassung, die 0.1.14 in jede Home legt, liegt in `research/herdr-app-0.1.14/`
   (`AGENTS.md`, `herdr.d.ts`, `gpui-kit.d.ts`) und hat Vorrang. Unterschiede: In 0.1.14 fehlt die Wurzel-Option
   `"toast": "<mod>"` für einen eigenen Toast-Mod (`notify()` zeichnet immer der Mod `toast`). Betrifft Spec 03 §10
   und die Toast-Senke in B4: S2 prüft, ob ein eigener Mod namens `toast` in der Home den mitgelieferten ersetzt.
   Außerdem fehlen die Zuordnung von `parent`-Adressen zu Rechnernamen und die Login-Hinweise für Rechner.
2. **Hyprland spricht Lua.** `hyprctl dispatch exec "[workspace 9 silent] …"` schlägt fehl. Richtig:
   `hyprctl dispatch 'hl.dsp.exec_cmd("befehl", { workspace = "9 silent" })'`, Fokus:
   `hyprctl dispatch 'hl.dsp.focus({ workspace = "9" })'`. Betrifft Ausweichweg R5 (`hyprctl sendshortcut`).
3. **Shells von Agenten haben weder `HYPRLAND_INSTANCE_SIGNATURE` noch `WAYLAND_DISPLAY`.** `tools/dev.sh` setzt
   die Signatur selbst und startet die App über Hyprland, damit sie dessen Umgebung erbt. Wer `hyprctl` oder
   `wtype` direkt aufruft, muss das ebenso tun.
4. **Zwei Instanzen gleichzeitig gehen.** Jede hat ihren Socket `.dev/<INST>/home/herdr-app.sock`. `do` und
   `shot` treffen nur die eigene (geprüft: `app.zoom_in` an `p0` änderte nur deren Zoom). App-Pakete dürfen also
   parallel laufen.
5. **`shot` liefert Gerätepixel in Fenstergröße.** Allein auf Arbeitsbereich 9: 1895x1023. Laufen zwei Fenster
   dort, kachelt Hyprland sie und die Größe halbiert sich (940x1023). Pixel-Messungen nur mit einem Fenster auf
   dem Arbeitsbereich oder mit festen Fenstergrößen.
6. **Der Core lebt nach dem Fenster weiter.** `tools/dev.sh stop` schließt nur das Fenster, `stop-core` beendet
   auch den Core der Instanz. Sein Zustand liegt in `~/.local/state/herdr-core/castle-<INST>/` (folgt aus
   `HC_SESSION`, außerhalb des Projekts, nicht auf der Verbotsliste).
7. **Erster Start einer frischen Home** zeigt die Überlagerung `frame-welcome`, Layout `main`.
8. **Nutzungsdaten** sind in den Test-Instanzen aus (`HERDR_TELEMETRY=0` in `tools/dev.sh`).
9. `~/.config/herdr-app` existiert nicht und wurde nicht angelegt.
