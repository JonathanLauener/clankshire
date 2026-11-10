"""Walking logic outside the app: node --test tests/e2e/walk_logic.test.mjs (G2 rework of A4, review a4r).

player.js and input.js with a fake clock: the newest press wins over a pending right angle, a press between the end
of a leg and its end job is still a press, Shift while tapping takes effect at the next tile anchor, no queue, the
sitting player plays the frames of its sit slot. Needs no app (runs inside `python3 tools/e2e.py walk`)."""
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))


def test_walk_logic_node(e):
    r = subprocess.run(['node', '--test', os.path.join(HERE, 'walk_logic.test.mjs')], capture_output=True, text=True)
    keep = ('pass ', 'fail ', 'tests ')
    lines = [ln.lstrip('#ℹ ').strip() for ln in r.stdout.splitlines() if ln.lstrip('#ℹ ').startswith(keep)]
    print('      node --test walk_logic.test.mjs: %s' % ', '.join(lines))
    assert r.returncode == 0, (r.stdout[-4000:] + r.stderr[-2000:])
