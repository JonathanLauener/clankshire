"""clankshire doctor [--home <pfad>] [--real]: checks this computer for Clankshire (package C4, Spec 01 section 8).

One line per point, "ok", "WARN" (works, but worth a look) or "FEHLER" (something clankshire needs is missing or broken);
the exit code is 1 when there is at least one FEHLER. Points:
  - tools: python3 (needed), the others clankshire uses when they are there (node, magick, jq, mpv, paplay, wtype,
    hyprctl, herdr-app, hc); `hc` is only looked up, never called (a call without HC_SESSION starts the default core);
  - versions: herdr-app --version against plan/FACTS.md (a newer app warns: clankshire was checked against the one there);
  - installation in the app home (without --home the dev instance, HERDR_APP_HOME or .dev/$INST/home; --real reads the
    real ~/.config/herdr-app, writes nothing): mod, layout, build and fonts the same as here, clankshire's chords in
    keys.json (tools/clankshire keys), the hook of this computer in ~/.claude/settings.json or hooks/settings.clankshire.json
    (only read; missing warns, the world runs without it, agents just show no activity);
  - client.json of the home: readable JSON object (missing: defaults, fine);
  - build up to date with content/ (the content hash the last build stored), content without errors (validate).
"""
import json
import os
import re
import shutil
import subprocess

import cli
from clankshirelib import ROOT
from check import validate
from manifest import load_built

TOOLS = [('python3', True), ('node', False), ('magick', False), ('jq', False), ('mpv', False), ('paplay', False),
         ('wtype', False), ('hyprctl', False), ('herdr-app', False), ('hc', False)]
OK, WARN, ERR = 'ok    ', 'WARN  ', 'FEHLER'


def version_tuple(v):
    try:
        return tuple(int(x) for x in v.split('.'))
    except (ValueError, AttributeError):
        return None


def facts_version(name):
    try:
        with open(os.path.join(ROOT, 'plan', 'FACTS.md'), encoding='utf-8') as f:
            m = re.search(r'%s`?\s+(\d+\.\d+\.\d+)' % re.escape(name), f.read())
            return m.group(1) if m else None
    except OSError:
        return None


def compare_version(got, want):
    """-> (level, text) for an installed version against the checked one."""
    g, w = version_tuple(got), version_tuple(want)
    if g is None or w is None:
        return WARN, 'Version %s, geprüft mit %s (nicht vergleichbar)' % (got, want)
    if g == w:
        return OK, 'Version %s (wie in plan/FACTS.md)' % got
    if g > w:
        return WARN, 'Version %s ist neuer als die geprüfte %s (plan/FACTS.md): Verhalten kann abweichen' % (got, want)
    return WARN, 'Version %s ist älter als die geprüfte %s (plan/FACTS.md)' % (got, want)


def app_home(args):
    import cmd_install
    if getattr(args, 'real', False):
        return cmd_install.resolve_home(getattr(args, 'home', None), True)   # --real with --home: refused
    return cmd_install.resolve_home(getattr(args, 'home', None), False)


def app_written(op):
    """Whether a sync_plan step only deletes a file the app itself writes into a mod folder."""
    if op[0] != 'delete':
        return False
    import cmd_install
    return cmd_install.app_file(os.path.basename(op[1]))


def install_points(home):
    """[(level, text)] for the installation in `home` (read only)."""
    import cmd_install
    import cmd_keys
    out = []
    if not os.path.isdir(home):
        return [(ERR, 'Installation: %s fehlt (tools/clankshire install)' % home)]
    mod_src = os.path.join(ROOT, 'mod', 'clankshire')
    mod_dst = os.path.join(home, 'mods', 'clankshire')
    if not os.path.isfile(os.path.join(mod_dst, 'main.js')):
        out.append((ERR, 'Mod: %s fehlt (tools/clankshire install)' % mod_dst))
    else:
        # files the app writes into every mod folder (jsconfig.json, gpui-kit.d.ts, herdr.d.ts: plan/facts/V1.md,
        # research/herdr-app-0.1.15/AGENTS.md) are no difference: the app makes them again at each start
        n = len([op for op in cmd_install.sync_plan(mod_src, mod_dst, keep=('fonts',)) if not app_written(op)])
        out.append((OK, 'Mod: %s' % mod_dst) if not n else
                   (WARN, 'Mod: %d Dateien weichen von mod/clankshire ab (tools/clankshire install)' % n))
    lay_src = os.path.join(ROOT, 'layouts')
    bad = [fn for fn in sorted(os.listdir(lay_src)) if fn.endswith('.json')
           and not cmd_install.same_file_ro(os.path.join(lay_src, fn), os.path.join(home, 'layouts', fn))]
    missing = [fn for fn in bad if not os.path.exists(os.path.join(home, 'layouts', fn))]
    if missing:
        out.append((ERR, 'Layout: fehlt %s (tools/clankshire install)' % ', '.join(missing)))
    elif bad:
        out.append((WARN, 'Layout: %s weicht ab (tools/clankshire install)' % ', '.join(bad)))
    else:
        out.append((OK, 'Layout: %s' % os.path.join(home, 'layouts')))
    build_src = cli.build_dir()
    build_dst = os.path.join(home, 'data', 'clankshire', 'build')
    if not os.path.isfile(os.path.join(build_dst, 'manifest.json')):
        out.append((ERR, 'Build: %s fehlt (tools/clankshire install)' % os.path.join(build_dst, 'manifest.json')))
    elif not os.path.isfile(os.path.join(build_src, 'manifest.json')):
        out.append((WARN, 'Build: installiert, aber build/ hier fehlt (tools/clankshire build)'))
    else:
        n = len([op for op in cmd_install.sync_plan(build_src, build_dst) if not op[-1].endswith('.cache.json')])
        out.append((OK, 'Build: %s' % build_dst) if not n else
                   (WARN, 'Build: %d Dateien weichen von build/ ab (tools/clankshire install)' % n))
        try:
            load_built(build_dst)                    # index and every theme file it names (T5)
        except (OSError, ValueError) as e:
            out[-1] = (ERR, 'Build: Manifest nicht lesbar (%s)' % e)
    fonts = os.path.join(build_src, 'fonts')
    if os.path.isdir(fonts):
        n = len(cmd_install.sync_plan(fonts, os.path.join(mod_dst, 'fonts')))
        out.append((OK, 'Schriften: %s' % os.path.join(mod_dst, 'fonts')) if not n else
                   (WARN, 'Schriften: %d Dateien fehlen oder weichen ab (tools/clankshire install)' % n))
    st = cmd_keys.installed(home)
    out.append({'ok': (OK, 'Tasten: Akkorde in %s' % os.path.join(home, 'keys.json')),
                'partial': (WARN, 'Tasten: unvollständig in keys.json (tools/clankshire keys install)'),
                'missing': (WARN, 'Tasten: keine Akkorde in keys.json; Strg+Esc und Strg+Leertaste fehlen '
                            '(tools/clankshire keys install)')}.get(st, (ERR, 'Tasten: %s' % st)))
    client = os.path.join(home, 'data', 'clankshire', 'state', 'client.json')
    if not os.path.exists(client):
        out.append((OK, 'client.json: noch keine (Standardwerte)'))
    else:
        try:
            with open(client, encoding='utf-8') as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError('kein Objekt')
            out.append((OK, 'client.json: lesbar'))
        except (OSError, ValueError) as e:
            out.append((ERR, 'client.json: nicht lesbar (%s); die Welt nimmt Standardwerte und sichert die Datei '
                        'als client.json.broken' % e))
    return out


def hook_point():
    import cmd_hooks
    found = []
    for path in (cmd_hooks.REAL_FILE, cmd_hooks.DEFAULT_FILE):
        try:
            text = cmd_hooks.read_text(path)
            if text is None:
                continue
            data, _ = cmd_hooks.parse(text)
            if all(cmd_hooks.found(data, ev) for ev in cmd_hooks.EVENTS):
                found.append(cmd_hooks.show(path))
        except Exception:      # noqa: BLE001  (a strange settings file is the hooks command's business)
            continue
    if found:
        return OK, 'Hook: eingetragen in %s' % ', '.join(found)
    return WARN, 'Hook: nicht eingetragen; Figuren zeigen keine Tätigkeit (tools/clankshire hooks install, docs/hook.md)'


def build_point():
    """Whether build/ was made from the content as it is now (the hash the last build stored in .cache.json)."""
    path = os.path.join(cli.build_dir(), '.cache.json')
    try:
        import manifest
        with open(path, encoding='utf-8') as f:
            cache = json.load(f)
        now = manifest.check_hash(cli.content_dir(), manifest.code_hash())
    except (OSError, ValueError, AttributeError, ImportError) as e:
        return WARN, 'Build aktuell: nicht prüfbar (%s)' % e
    if cache.get('valid') == now:
        return OK, 'Build aktuell zu content/'
    return WARN, 'Build älter als content/ oder die Werkzeuge (tools/clankshire build, dann install)'


def run(args):
    bad = 0

    def line(level, text):
        nonlocal bad
        print('%s %s' % (level, text))
        if level == ERR:
            bad += 1

    for name, required in TOOLS:
        p = shutil.which(name)
        line(OK if p else (ERR if required else WARN),
             '%s%s' % (name, ' (%s)' % p if p else ' (nicht gefunden)' + (', nötig' if required else '')))
    want = facts_version('herdr-app')
    if shutil.which('herdr-app') and want:
        try:
            out = subprocess.run(['herdr-app', '--version'], capture_output=True, text=True, timeout=10).stdout
            m = re.search(r'(\d+\.\d+\.\d+)', out)
            got = m.group(1) if m else '?'
        except (OSError, subprocess.SubprocessError):
            got = '?'
        level, text = compare_version(got, want)
        line(level, 'herdr-app %s' % text)
    home = app_home(args)
    print('       App-Home: %s' % home)
    for level, text in install_points(home):
        line(level, text)
    line(*hook_point())
    line(*build_point())
    from check import validate
    _, issues = validate(cli.content_dir())
    errs = [i for i in issues if i.level == 'error']
    line(OK if not errs else ERR, 'Inhalte: %d Fehler, %d Warnungen (tools/clankshire validate)' % (len(errs), len(issues) - len(errs)))
    print('Ergebnis: %s' % ('%d Fehler' % bad if bad else 'keine Fehler'))
    return 1 if bad else 0


def register(sub):
    p = sub.add_parser('doctor', help='prüft Werkzeuge, App-Version, Installation, Tasten, Hook und Inhalte')
    p.add_argument('--home', help='App-Home (Standard: das der Dev-Instanz)')
    p.add_argument('--real', action='store_true', help='das echte ~/.config/herdr-app prüfen (nur lesen)')
    p.set_defaults(func=run)
