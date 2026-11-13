"""castle doctor: checks tools, the app version against plan/FACTS.md, the installation and the content."""
import os
import re
import shutil
import subprocess

import cli
from castlelib import ROOT
from check import validate
from manifest import load_built

TOOLS = [('python3', True), ('node', False), ('magick', False), ('jq', False), ('mpv', False), ('paplay', False),
         ('wtype', False), ('hyprctl', False), ('herdr-app', False), ('hc', False)]


def run(args):
    bad = 0

    def line(ok, text):
        print('%s %s' % ('ok    ' if ok else 'FEHLT ', text))

    for name, required in TOOLS:
        p = shutil.which(name)
        line(bool(p), '%s%s' % (name, ' (%s)' % p if p else ' (nicht gefunden)' + (', nötig' if required else '')))
        if required and not p:
            bad += 1
    expected = None
    try:
        with open(os.path.join(ROOT, 'plan', 'FACTS.md'), encoding='utf-8') as f:
            m = re.search(r'herdr-app\s+(\d+\.\d+\.\d+)', f.read())
            expected = m.group(1) if m else None
    except OSError:
        pass
    if shutil.which('herdr-app') and expected:
        try:
            out = subprocess.run(['herdr-app', '--version'], capture_output=True, text=True, timeout=10).stdout
            m = re.search(r'(\d+\.\d+\.\d+)', out)
            got = m.group(1) if m else '?'
        except (OSError, subprocess.SubprocessError):
            got = '?'
        line(got == expected, 'herdr-app Version %s, erwartet %s (plan/FACTS.md)' % (got, expected))
        if got != expected:
            bad += 1
    inst = os.environ.get('INST', 'main')
    home = os.environ.get('HERDR_APP_HOME') or os.path.join(ROOT, '.dev', inst, 'home')
    man = os.path.join(home, 'data', 'castle', 'build', 'manifest.json')
    try:
        load_built(os.path.dirname(man))             # index and every theme file it names (T5)
        why = ''
    except (OSError, ValueError) as e:
        why = ' (%s)' % e
    line(not why, 'Installation: %s%s' % (man, why))
    _, issues = validate(cli.content_dir())
    errs = [i for i in issues if i.level == 'error']
    line(not errs, 'Inhalte: %d Fehler, %d Warnungen (tools/castle validate)' % (len(errs), len(issues) - len(errs)))
    if errs:
        bad += 1
    return 1 if bad else 0


def register(sub):
    p = sub.add_parser('doctor', help='prüft Werkzeuge, App-Version, Installation und Inhalte')
    p.set_defaults(func=run)
