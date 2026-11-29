"""Agents as figures outside the app: node --test tests/e2e/agents_logic.test.mjs (B1; needs tools/clankshire build)."""
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))


def test_agents_logic_node(e):
    r = subprocess.run(['node', '--test', os.path.join(HERE, 'agents_logic.test.mjs')], capture_output=True, text=True)
    keep = ('pass ', 'fail ', 'tests ')
    lines = [ln.lstrip('#ℹ ').strip() for ln in r.stdout.splitlines() if ln.lstrip('#ℹ ').startswith(keep)]
    print('      node --test agents_logic.test.mjs: %s' % ', '.join(lines))
    assert r.returncode == 0, (r.stdout[-3000:] + r.stderr[-2000:])
