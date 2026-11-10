#!/usr/bin/env python3
"""Q8: map size. One 4096x3072 PNG against the same map in twelve 1024x1024 chunks (N = 2, device px).
For each variant on a freshly started window: time from `load` to the first shot that shows the map exactly,
RSS and GPU memory before/after, then a camera pan across the whole map (ping-pong, 4 s per pass):
bench frame time and draws, and the pan's progression in a shot burst (stalls = same camera position twice).
Writes results/q8_bigmap.json.
"""
import subprocess
import time

import lab
import pixcmp

N = 2
BG = '#101010'


def restart():
    # the mod loads cfg.json at start: make it blank first, or the last map is decoded before we measure
    import json
    import os
    with open(os.path.join(lab.HOME, 'data', 's1lab', 'cfg.json'), 'w') as f:
        json.dump({'scene': 'blank'}, f)
    env = dict(lab.ENV, INST=lab.INST)
    subprocess.run([f'{lab.ROOT}/tools/dev.sh', 'stop'], env=env, capture_output=True)
    time.sleep(0.5)
    subprocess.run([f'{lab.ROOT}/tools/dev.sh', 'start'], env=env, capture_output=True)
    time.sleep(1.5)
    lab.ensure_layout()
    lab.cfg({'scene': 'blank'}, settle=1.0)


def variant(kind):
    restart()
    p = lab.pid()
    before = {'rss': lab.rss_mb(p), 'gpu': lab.gpu_mb(p)}
    big = pixcmp.load(f'{lab.HERE}/mods/s1lab/a/big4096.png')
    ref = big.crop(0, 0, 800, 400)
    c = {'scene': 'world', 'N': N, 'map': kind, 'cam': [0, 0], 'figs': 0, 'tags': False, 'bg': BG}
    lab.cfg(c, settle=0)
    t0 = time.time()
    first = None
    k = 0
    while time.time() - t0 < 10:
        s = pixcmp.load(lab.shot(f'q8_{kind}_load_{k:02d}.png'))
        d = pixcmp.diff_at(s, ref, 0, 0, limit=10)
        pixcmp._cache.clear()
        if d == 0:
            first = round(time.time() - t0, 3)
            break
        k += 1
    time.sleep(1.0)
    loaded = {'rss': lab.rss_mb(p), 'gpu': lab.gpu_mb(p)}
    # pan across the whole map: camera (0,0) <-> (2048-947, 1536-511) art px
    c.update({'camMode': 'pan', 'panTo': [1100, 1024], 'panDur': 4000, 'panDelay': 200})
    lab.cfg(c, settle=1.0)
    m = lab.measure(8, f'pan {kind}')
    shots = lab.shots_burst(f'q8_{kind}_pan', 3.0)
    pos = []
    for t, path in shots:
        s = pixcmp.load(path)
        f = pixcmp.find(big, s.crop(400, 300, 300, 120))
        pos.append((round(t, 3), f['x'] and f['x'] - 400, f['y'] and f['y'] - 300, f['diff']))
        pixcmp._cache.pop((path, '#000000'), None)
    found = [q for q in pos if q[1] is not None]
    stalls = sum(1 for a, b in zip(found, found[1:]) if (a[1], a[2]) == (b[1], b[2]))
    after = {'rss': lab.rss_mb(p), 'gpu': lab.gpu_mb(p)}
    return {'kind': kind, 'first_paint_s': first, 'shots_until_paint': k + 1, 'mem_before': before, 'mem_loaded': loaded,
            'mem_after_pan': after, 'pan_bench': m, 'pan_shots': len(pos), 'pan_found': len(found),
            'pan_stalls': stalls, 'pan_diff_max': max((q[3] for q in found), default=None), 'pan_positions': pos[:10]}


def main():
    out = [variant('big'), variant('bigchunks')]
    lab.save('q8_bigmap.json', {'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'runs': out})
    for r in out:
        b = r['pan_bench']
        print(f"{r['kind']:10} first paint {r['first_paint_s']}s mem before {r['mem_before']} loaded {r['mem_loaded']} after pan {r['mem_after_pan']} "
              f"pan: draws/s {b['draws_per_s']} frame {b['frame_ms_avg']}ms cpu {b['cpu_pct']}% stalls {r['pan_stalls']}/{r['pan_found']} diff max {r['pan_diff_max']}")


if __name__ == '__main__':
    main()
