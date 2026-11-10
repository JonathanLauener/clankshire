#!/usr/bin/env python3
"""Q10: images made at run time and shown with image(): ImageMagick (exec) and pure JS (zlib + own PNG encoder),
written to data/s1lab/ and to mods/s1lab-gen/. gen1 = first write (red), gen2 = same names again (green),
gen3 = new names (blue). gen4 writes into the mod's own folder (does that reload the mod?).
Centre pixel of each 64x64 slot read from shots at several delays. Writes results/q10_gen.json.
"""
import time

import lab
import pixcmp

SLOTS = ['magick->data', 'js->data', 'magick->mods/s1lab-gen', 'js->mods/s1lab-gen']


def colours(tag):
    s = pixcmp.load(lab.shot(f'q10_{tag}.png'))
    out = {SLOTS[i]: s.px(40 + i * 100 + 32, 72).hex() for i in range(4)}
    pixcmp._cache.clear()
    return out


def clean():
    import glob
    import os
    for f in glob.glob(f'{lab.HOME}/data/s1lab/gen_*.png') + glob.glob(f'{lab.HOME}/mods/s1lab-gen/*.png'):
        os.remove(f)


def main():
    clean()
    lab.ensure_layout()
    lab.set_zoom(1.0)
    lab.cfg({'scene': 'gen', 'N': 2, 'bg': '#101010'}, settle=0.8)
    res = {'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'steps': []}
    for c in ('gen1', 'gen2', 'gen3'):
        lab.cmd(c)
        t0 = time.time()
        for delay in (0.3, 1.0, 2.5, 5.0):
            time.sleep(max(0, t0 + delay - time.time()))
            res['steps'].append({'cmd': c, 'after_s': delay, 'colours': colours(f'{c}_{delay}')})
    d = lab.dump()
    res['writes'] = (d.get('scene') or {}).get('writes')
    loaded0 = d['loadedAt']
    lab.cmd('gen4')
    time.sleep(2.0)
    d2 = lab.dump()
    res['gen4_reloaded_mod'] = d2['loadedAt'] != loaded0
    res['gen4_status_errors'] = lab.status().get('errors')
    lab.save('q10_gen.json', res)
    for s in res['steps']:
        print(s['cmd'], s['after_s'], s['colours'])
    print('gen4 (file in own mod folder) reloaded the mod:', res['gen4_reloaded_mod'], 'errors:', res['gen4_status_errors'])


if __name__ == '__main__':
    main()
