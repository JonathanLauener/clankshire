"""Engine, walking and world state outside the app: node --test tests/e2e/engine.test.mjs (A3)."""
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))


def test_engine_node(e):
    r = subprocess.run(['node', '--test', os.path.join(HERE, 'engine.test.mjs')], capture_output=True, text=True)
    keep = ('pass ', 'fail ', 'tests ')
    lines = [ln.lstrip('#ℹ ').strip() for ln in r.stdout.splitlines() if ln.lstrip('#ℹ ').startswith(keep)]
    print('      node --test engine.test.mjs: %s' % ', '.join(lines))
    assert r.returncode == 0, (r.stdout[-3000:] + r.stderr[-2000:])
