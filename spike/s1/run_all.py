#!/usr/bin/env python3
"""Runs every S1 measurement in order (about 15 minutes). Needs a rendering window: session unlocked, screens on,
our workspace shown (FOCUS=1). Stops early with the reason when the window does not render.

    INST=s1 python3 spike/s1/run_all.py [step ...]     steps: clip crisp scale cost motion bigmap freeze gen font reload renderlab
"""
import json
import subprocess
import sys
import time

import lab

STEPS = ['clip', 'crisp', 'scale', 'motion', 'freeze', 'gen', 'font', 'cost', 'bigmap', 'reload', 'renderlab']


def preflight():
    locked = lab.sh(['hyprctl', 'locked'], check=False).strip()
    mons = json.loads(lab.sh(['hyprctl', 'monitors', '-j']))
    info = {'locked': locked, 'dpms': {m['name']: m['dpmsStatus'] for m in mons}, 'pid': lab.pid()}
    if not info['pid']:
        subprocess.run([f'{lab.ROOT}/tools/dev.sh', 'start'], env=dict(lab.ENV, INST=lab.INST, FOCUS='1'))
        info['pid'] = lab.pid()
    lab.ensure_layout()
    lab.focus()
    info['visible'] = lab.visible()
    lab.cfg({'scene': 'freeze', 'N': 2}, settle=1.0)
    info['renders'] = lab.dump()['renders']
    return info


def main():
    steps = sys.argv[1:] or STEPS
    info = preflight()
    print('preflight', info, flush=True)
    if info['locked'] == 'true' or info['renders'] == 0:
        print('run_all: the window does not render (session locked, screens off or workspace hidden); nothing measured.')
        sys.exit(2)
    for s in steps:
        t0 = time.time()
        print(f'=== {s}', flush=True)
        script = {'renderlab': 'check_renderlab.py'}.get(s, f'run_{s}.py')
        args = ['python3', f'{lab.HERE}/{script}']
        r = subprocess.run(args, env=lab.ENV)
        print(f'=== {s} done in {time.time() - t0:.0f}s (exit {r.returncode})', flush=True)
        if s != 'renderlab':
            lab.ensure_layout()
    subprocess.run(['python3', f'{lab.HERE}/prune_shots.py'], env=lab.ENV)
    subprocess.run(['python3', f'{lab.HERE}/summary.py'], env=lab.ENV)


if __name__ == '__main__':
    main()
