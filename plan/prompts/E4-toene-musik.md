# E4 Töne und Musik

**Modell:** Sonnet · **Braucht:** G4 · **Instanz:** `INST=e4` (mit `SOUND=1`) · **Nicht gleichzeitig mit anderen E-Paketen starten, wenn schon drei laufen**

## Stand 2026-11-13 (vom Orchestrator, geht dem Rest vor, wo er widerspricht)
Seit dieser Auftrag geschrieben wurde, sind abgenommen: I1, T1–T5, W1/W2, B1–B4, K1, M1, M2, N1, C1–C4, F1 und (vor
deinem Start) E1–E3; lies deren STATUS-Zeilen.
- **Einhängepunkte gibt es schon:** `ctx.sfx(key)` ist in `main.js` ein leerer Platzhalter (`sfx: () => {}`, „package
  E4“); Aufrufer sind u. a. `travel.js` (`travel`), `systems/notices.js` (`notify.*`, Erinnerung `notice_reminder`),
  E3 (`levelup`). Du ersetzt den Platzhalter, die Aufrufer bleiben. `time.phase` kommt aus E1.
- **Einstellungen gibt es schon (C4, `ui/settings.js`):** Abschnitt Sound mit `sounds_on`, `sounds_volume` (80),
  `music_on`, `music_volume` (60) in `client.json`; der Hinweis `T.later` im Abschnitt Sound fällt mit deinem Paket
  weg. Die klassische Ansicht hält laut C4 Welt-Takte und Musik an: dein `musicStop`/`musicPause` dort einhängen.
- **Themes:** `lager` und `platzhalter` haben `sounds: {}` und `music: { day: [], night: [], volume: 0.4 }`; `buero`
  erbt von `lager` (über `pure/theme.js`). Manifest seit T5 aufgeteilt (`load_built`/`assemble`); Töne gehören ins
  Theme `lager` (geerbt), Musik bleibt leer (eigene Stücke legt der Nutzer ab, `LIESMICH.md`).
- **Fakten:** `plan/facts/S2.md` Nr. 15/16 und der Abschnitt Musik (Wächter-Shell, `music.pid`, Hot-Reload).
  `tools/dev.sh` startet die App stumm (`HERDR_APP_NO_SOUND`); Tests prüfen über den Dump (`audio`), nicht über Gehör.
- **Aus E1–E3:** `time.phase` (`from`, `to`) und `weather.changed` kommen aus E1 (`systems/daynight.js`, `weather.js`);
  `debug:time:<HH:MM>` stellt die Tageszeit. E2 sendet `life.cheer`, `life.welcome`, `life.messenger` (passende Töne
  möglich), E3 ruft `ctx.sfx("levelup")`. Der gemeinsame Animations-Takt hat seit E1 den Einhängepunkt `animKey`;
  Musik braucht keinen Takt. `tools/e2e.py fresh()` schreibt Vorgaben (`daynight: false`, `weather: off`,
  `life: false`, `None` lässt einen Schlüssel weg): ergänze dort `music_on: false`, damit kein fremder Test `mpv` startet.
- **Tests:** nur über den gesperrten Runner des Orchestrators; nie `FOCUS=1`; nie Fenster des Nutzers anfassen.
  Ein Test, der `mpv` startet, beendet ihn sicher (auch bei Fehlschlag) und prüft, dass kein Abspieler übrig bleibt.

## Auftrag
Clankshire bekommt Töne (Hinweis, Tür, Bestätigung, Stufenaufstieg) und Musik je Tageszeit. Töne sind im
Arbeitsalltag wichtig: Der Nutzer hört, dass eine Figur ihn braucht, auch wenn er woanders hinschaut. Musik ist
Beigabe. Du baust das Ton-System, eine Wiedergabe für Musik in eigenem Prozess und einen Satz schlichter,
selbst erzeugter Platzhalter-Töne. Es wird nichts Fremdes eingebaut: keine Musikstücke, keine Klänge aus
bestehenden Werken. Echte Musik legt der Nutzer später selbst in den Themen-Ordner.

## Lies zuerst
- `plan/specs/04-bedienung.md` §17, §14. `plan/specs/02-engine.md` §8 (`ctx.sfx`).
- `plan/specs/01-inhalte.md` §5 (`sounds`, `music`). `plan/facts/S2.md` (Tonformat, Verzögerung, Musik-Verfahren).
- `mod/clankshire/src/host/audio.js` (Gerüst), Stellen, die `ctx.sfx` rufen (`grep -rn "sfx(" mod/clankshire/src`).

## Dir gehören
`mod/clankshire/src/host/audio.js`, `mod/clankshire/src/systems/audio.js`, `tools/clankshirelib/mksfx.py`,
`content/themes/lager/sounds/`, `content/themes/lager/music/LIESMICH.md`, `content/themes/lager/CREDITS.md`,
`tests/tools/test_sfx*.py`, `tests/e2e/test_audio*.py`. In `registry.js`, `content/themes/lager/theme.json`
(Abschnitte `sounds`, `music`) die Einträge.

## Was zu bauen ist
1. **`mksfx.py`:** erzeugt die Töne aller Schlüssel aus Spec 04 §17 nur mit der Standardbibliothek (`wave`,
   `math`) als WAV-Zwischenstufe: einfache Rechteck-, Dreieck- und Rauschtöne mit Hüllkurve, je unter 1,5 s,
   eigene kleine Tonfolgen. Die WAV-Stufe ist byte-gleich bei jedem Aufruf. Ausgabe als MP3 mono 44,1 kHz nach dem
   Verfahren aus `plan/facts/S2.md` (`mpv x.wav --o=x.mp3 --oac=libmp3lame`).
2. **`host/audio.js`:** `play(key)` spielt den Ton des Themas über den Weg aus den Fakten, achtet auf den
   Schalter der App (`settings().sounds.enabled`), den eigenen Schalter und die Lautstärke, begrenzt
   Wiederholungen (derselbe Schlüssel höchstens alle 150 ms, höchstens vier Töne gleichzeitig).
   Musik: ein abgekoppelter Abspieler-Prozess mit Steuerkanal (Verfahren laut Fakten), Befehle `musicStart(list)`,
   `musicStop()`, `musicVolume(v)`, `musicPause(bool)`. Die Prozessnummer steht in einer Datei unter dem
   App-Home; beim Start wird ein übrig gebliebener Abspieler beendet.
3. **System `audio`:** füllt `ctx.sfx`, verbindet Ereignisse mit Tönen (`notice.new` nach Art, `ui.open`,
   `ui.close`, Auswahl, Tür, Reise, Aufstieg, Losschicken), wählt die Wiedergabeliste nach Tagesphase
   (`time.phase`), blendet beim Wechsel aus und ein (zwei Lautstärke-Stufen genügen), pausiert bei offenem
   Terminal (einstellbar), stoppt bei `close()`, beim Wechsel in die klassische Ansicht und wenn die Liste leer ist.
4. **`music/LIESMICH.md`:** erklärt dem Nutzer, wie er eigene Stücke ablegt und im Thema einträgt.
   `CREDITS.md`: „Alle Töne mit `mksfx.py` selbst erzeugt.“
5. Debug-Befehl `debug:sfx:<schlüssel>`; Dump: `audio` (letzte Töne, Musikzustand).

## Abnahme
- `python3 -m unittest discover -s tests/tools -p 'test_sfx*'` grün: alle Schlüssel als MP3 erzeugt (mono,
  44,1 kHz, Länge unter 1,5 s), WAV-Zwischenstufe beim zweiten Lauf byte-gleich.
- `INST=e4 python3 tools/e2e.py audio` grün: jedes Ereignis führt zum richtigen Schlüssel im Dump; Begrenzung
  greift (zehn schnelle Auslöser ergeben höchstens vier Töne); Schalter aus: nichts wird gespielt; Musik mit
  einer Test-Datei (von `mksfx.py` erzeugter 5-Sekunden-Ton): Start, Lautstärke, Pause bei offenem Terminal,
  Stopp bei `close()`: Danach läuft kein Abspieler-Prozess mehr (`pgrep` als Beleg), auch nach hartem Beenden
  und Neustart der Instanz und nach einem Hot-Reload des Mods (der ruft `close()` nicht; S2 Nr. 16).
- Im Projekt liegt keine Audiodatei, die nicht von `mksfx.py` stammt (`CREDITS.md` und Dateiliste als Beleg).

## Stolperfallen
- `playSound` beendet Abspieler nach 15 s und startet die Datei dann mit dem nächsten Programm neu: nur für
  kurze Töne. Musik nie darüber.
- Ein Musik-Prozess, der den Mod überlebt, spielt endlos weiter: Aufräumen bei jedem Start und jedem Ende.
- Töne nie im Render auslösen.
- Tests laufen stumm, wenn `HERDR_APP_NO_SOUND` gesetzt ist. Für die Hörprobe `SOUND=1` setzen und sie im
  Bericht als „vom Nutzer zu prüfen“ markieren.
