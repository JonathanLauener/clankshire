#!/usr/bin/env python3
"""Q7 analysis from the saved shots: per marker, mid-leg reversals (direction change away from the lane ends),
lane changes (x), and steps larger than the lane speed allows. Updates results/q7_ysort.json ('analysis')."""
import glob
import json
import os

import lab
import pixcmp

MARK = {'m': '#ff00ff', 'c': '#00ffff', 'y': '#ffff00', 'g': '#00ff00', 'o': '#ff8000', 'b': '#0000ff'}
FACTOR = {'m': 1.0, 'c': 1.35, 'y': 1.7, 'g': 2.05, 'o': 1.0, 'b': 1.35}
N = 2


def analyse(prefix):
    files = sorted(glob.glob(os.path.join(lab.SHOTS, f'{prefix}_*.png')))
    seqs = {k: [] for k in MARK}
    for f in files:
        s = pixcmp.load(f)
        t = os.path.getmtime(f)
        for k, c in MARK.items():
            b = pixcmp.bbox(s, c)
            if b:
                seqs[k].append((t, b['x'], b['y'], b['h']))
        pixcmp._cache.clear()
    out = {}
    for k, seq in seqs.items():
        ys = [q[2] for q in seq]
        lo, hi = (min(ys), max(ys)) if ys else (0, 0)
        rev = 0
        last_dir = 0
        for (t1, x1, y1, _), (t2, x2, y2, _) in zip(seq, seq[1:]):
            d = (y2 > y1) - (y2 < y1)
            if d and last_dir and d != last_dir and lo + 8 < y1 < hi - 8:
                rev += 1
            if d:
                last_dir = d
        v = 3 * 32 * N * FACTOR[k]  # device px per second
        big = sum(1 for (t1, _, y1, _), (t2, _, y2, _) in zip(seq, seq[1:]) if abs(y2 - y1) > v * max(t2 - t1, 0.0) + v * 0.1 + 4)
        out[k] = {'seen': len(seq), 'lanes_x': sorted(set(q[1] for q in seq)), 'y_range': (lo, hi), 'mid_reversals': rev, 'too_big_steps': big,
                  'heights': sorted(set(q[3] for q in seq))}
    return out


def main():
    p = os.path.join(lab.RES, 'q7_ysort.json')
    r = json.load(open(p))
    r['analysis'] = {'with_id': analyse('q7_noid0'), 'without_id': analyse('q7_noid1'),
                     'note': 'too_big_steps: |dy| > lane speed x (dt + 100 ms) + 4 px; mid_reversals: direction change away from the lane ends'}
    json.dump(r, open(p, 'w'), indent=1)
    for k in ('with_id', 'without_id'):
        a = r['analysis'][k]
        print(k, {m: (v['seen'], len(v['lanes_x']), v['mid_reversals'], v['too_big_steps']) for m, v in a.items()})


if __name__ == '__main__':
    main()
