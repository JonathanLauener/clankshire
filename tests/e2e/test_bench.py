"""A3 performance: 20 test figures walking on testfeld, values from the bench file (HERDR_APP_BENCH) compared
with Spec 02 §13. Needs a visible, active test window (FOCUS=1); otherwise the numbers say nothing (skipped)."""
import json
import os
import time

FRAME_LIMIT_MS = 4.0


def test_bench_20_walking(e):
    e.fresh('testfeld')
    if not e.window_active():
        e.skip('test window not active: frame times and CPU would not be comparable')
    e.clankshire('debug:spawn:20')
    time.sleep(1.5)
    m = e.measure(10)
    d = e.dump()
    tests = [f for f in d['figures'] if f.get('test')]      # not the residents of the instance's space (Spec 03 §4)
    m['figures'] = len(tests)
    m['steps'] = sum(f['steps'] for f in tests)
    print('      Bank 20 Figuren laufen:', json.dumps(m))
    out = os.path.join(e.dev_dir, 'bench-a3.json')
    with open(out, 'w') as f:
        json.dump({'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'walk20': m}, f, indent=1)
    assert m['active'], 'window lost focus during the measurement'
    assert m['frame_ms_avg'] < FRAME_LIMIT_MS, m
    assert d['errors'] == []


def test_bench_5_working(e):
    """5 standing figures with a work animation (4 frames, 8 fps), player stands: under 10 % of a core."""
    e.fresh('testfeld')
    if not e.window_active():
        e.skip('test window not active')
    e.clankshire('debug:spawn:5:stand:9,5')
    for f in e.dump()['figures']:
        if f.get('test'):                                  # not the residents of the instance's space (Spec 03 §4)
            e.clankshire('debug:fig:%s:anim:"work.forge"' % f['id'])
    time.sleep(1)
    m = e.measure(10)
    print('      Bank 5 arbeitende Figuren:', json.dumps(m))
    out = os.path.join(e.dev_dir, 'bench-a3.json')
    try:
        data = json.load(open(out))
    except (OSError, ValueError):
        data = {}
    data['work5'] = m
    with open(out, 'w') as f:
        json.dump(data, f, indent=1)
    assert m['cpu_pct'] < 10, m
    assert 6 <= m['draws_per_s'] <= 9, m          # the 8 Hz animation timer, nothing else


def test_bench_quiet(e):
    """Nothing animated: about 0 window draws per second (Spec 02 §13)."""
    e.fresh('testfeld')
    if not e.window_active():
        e.skip('test window not active')
    now = time.localtime()
    if now.tm_sec > 47:
        time.sleep(62 - now.tm_sec)
    time.sleep(1)
    m = e.measure(10)
    print('      Bank Ruhe:', json.dumps(m))
    out = os.path.join(e.dev_dir, 'bench-a3.json')
    try:
        data = json.load(open(out))
    except (OSError, ValueError):
        data = {}
    data['quiet'] = m
    with open(out, 'w') as f:
        json.dump(data, f, indent=1)
    assert m['draws_per_s'] < 0.5, m
