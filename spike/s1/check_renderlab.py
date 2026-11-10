#!/usr/bin/env python3
"""Pixel check of the example mod renderlab (recommended technique) while it runs: in every shot a band of the
window (rows 60-260, the walker and the HUD are elsewhere) must equal map@N exactly at some camera position.
    INST=s1 python3 spike/s1/check_renderlab.py [shots]
Prints one JSON line; exit code 0 when every shot has 0 differing pixels.
"""
import json
import sys
import time

import lab
import pixcmp


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    st = lab.status()
    if st.get('layout') != 'renderlab':
        lab.do('layout.switch', {'name': 'renderlab'})
        time.sleep(2.5)
    res = []
    for k in range(n):
        s = pixcmp.load(lab.shot(f'renderlab_{k:02d}.png'))
        band = s.crop(0, 60, s.w, 200)
        best = None
        for N in (2, 3):
            m = pixcmp.load(f'{lab.HERE}/mods/s1lab/a/map@{N}x.png')
            if band.w > m.w:
                continue
            f = pixcmp.find(m, band)
            if f['diff'] is not None and (best is None or f['diff'] < best['diff']):
                best = dict(f, N=N)
        res.append({'shot': k, 'N': best and best['N'], 'map_x': best and best['x'], 'map_y': best and best['y'] and best['y'] - 60,
                    'diff': best and best['diff'], 'pixels': band.w * band.h})
        pixcmp._cache.pop((lab.SHOTS + f'/renderlab_{k:02d}.png', '#000000'), None)
        time.sleep(0.4)
    bad = [r for r in res if r['diff'] != 0]
    out = {'shots': len(res), 'diff_total': sum((r['diff'] or 0) for r in res if r['diff'] is not None),
           'unmatched': len(bad), 'camera_positions': len(set((r['map_x'], r['map_y']) for r in res)), 'status_errors': lab.status().get('errors')}
    lab.save('check_renderlab.json', {'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'summary': out, 'shots': res})
    print(json.dumps(out))
    sys.exit(0 if not bad and res else 1)


if __name__ == '__main__':
    main()
