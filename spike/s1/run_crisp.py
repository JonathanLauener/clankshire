#!/usr/bin/env python3
"""Q2: crispness at display scale 1.25. Static: 1x PNG at art size (control), Nx PNG via dp(), rect-SVG at
2 and 3 device px per art px. Moving: Nx PNG and route-A sheet frame on a linear transition, many shots mid-way.
Reference = nearest-neighbour upscale made with tools/px.py, flattened on the background.
Writes results/q2_crisp.json.
"""
import os
import sys
import time

import lab
import pixcmp

sys.path.insert(0, os.path.join(lab.ROOT, 'tools'))
import px  # noqa: E402

BG = '#101010'
A = f'{lab.HERE}/mods/s1lab/a'


def ref_png(img, name):
    p = os.path.join(lab.RES, 'refs', name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    img.save(p)
    return p


def nearest(img, w, h):
    o = px.Img(w, h)
    for y in range(h):
        for x in range(w):
            o.p[y * w + x] = img.p[(y * img.h // h) * img.w + (x * img.w // w)]
    return o


def static(N):
    items = [{'kind': 'img1x', 'x': 40, 'y': 40}, {'kind': 'imgN', 'x': 140, 'y': 40},
             {'kind': 'svg', 'k': 2, 'x': 300, 'y': 40}, {'kind': 'svg', 'k': 3, 'x': 420, 'y': 40}]
    lab.cfg({'scene': 'crisp', 'N': N, 'items': items, 'bg': BG}, settle=1.5)
    shot = pixcmp.load(lab.shot(f'q2_static_N{N}.png'))
    fig1 = px.Img.load(f'{A}/fig@1x.png')
    out = {}
    # 1x at art size: 32x48 script px = 40x60 device px, compared with a nearest 1.25 upscale
    r = pixcmp.load(ref_png(nearest(fig1, 40, 60), 'fig_nearest_1.25.png'), BG)
    out['img1x'] = pixcmp.find_near(shot, r, 40, 40, 2)
    out['img1x']['colours_shot'] = len(pixcmp.colours(shot, 40, 40, 40, 60))
    out['img1x']['colours_art'] = len(set(c[:3] for c in fig1.p if c[3])) + 1
    for key, path, x in (('imgN', f'{A}/fig@{N}x.png', 140), ('svg2', f'{A}/fig@2x.png', 300), ('svg3', f'{A}/fig@3x.png', 420)):
        ref = pixcmp.load(path, BG)
        d = pixcmp.diff_at(shot, ref, x, 40)
        out[key] = {'diff': d, 'total': ref.w * ref.h, 'colours_shot': len(pixcmp.colours(shot, x, 40, ref.w, ref.h))}
        if d:
            out[key]['near'] = pixcmp.find_near(shot, ref, x, 40, 3)
    return out


def moving(N, dur=6000):
    items = [{'kind': 'move', 'what': 'imgN', 'x': 60, 'y': 300, 'x1': 1700, 'y1': 360, 'dur': dur},
             {'kind': 'move', 'what': 'sheet', 'x': 60, 'y': 560, 'x1': 1700, 'y1': 620, 'dur': dur}]
    lab.cfg({'scene': 'crisp', 'N': N, 'items': items, 'bg': BG}, settle=1.5)
    refs = {'imgN': pixcmp.load(f'{A}/fig@{N}x.png', BG)}
    sheet = pixcmp.load(f'{A}/sheet@{N}x.png', BG)
    refs['sheet'] = sheet.crop(32 * N, 4 * 48 * N, 32 * N, 48 * N)
    lab.cmd('go')
    time.sleep(0.3)
    shots = lab.shots_burst(f'q2_move_N{N}', dur / 1000 - 0.6, gap=0.08)
    res = []
    for t, p in shots:
        s = pixcmp.load(p)
        row = {'t': round(t, 3)}
        for key, band in (('imgN', (0, 280, s.w, 360 + 48 * N + 20)), ('sheet', (0, 540, s.w, 620 + 48 * N + 20))):
            f = pixcmp.find(s, refs[key], band)
            row[key] = {'x': f['x'], 'y': f['y'], 'diff': f['diff']}
        res.append(row)
        pixcmp._cache.clear()
    xs = {k: sorted(set(r[k]['x'] for r in res if r[k]['x'] is not None)) for k in ('imgN', 'sheet')}
    return {'shots': len(res), 'max_diff': {k: max((r[k]['diff'] if r[k]['diff'] is not None else 10 ** 9) for r in res) for k in ('imgN', 'sheet')},
            'distinct_x': {k: len(v) for k, v in xs.items()}, 'samples': res[:6] + res[-3:]}


def main():
    lab.ensure_layout()
    lab.set_zoom(1.0)
    out = {'t': time.strftime('%Y-%m-%d %H:%M:%S')}
    for N in (2, 3):
        out[f'static_N{N}'] = static(N)
        out[f'moving_N{N}'] = moving(N)
    out['win'] = lab.dump()['win']
    lab.save('q2_crisp.json', out)
    for N in (2, 3):
        s, m = out[f'static_N{N}'], out[f'moving_N{N}']
        print(f"N={N} static: img1x diff={s['img1x']['diff']}/{s['img1x']['total']} colours {s['img1x']['colours_shot']} (art {s['img1x']['colours_art']}), "
              f"imgN diff={s['imgN']['diff']}, svg2 diff={s['svg2']['diff']}, svg3 diff={s['svg3']['diff']}")
        print(f"N={N} moving: shots={m['shots']} max diff {m['max_diff']} distinct x {m['distinct_x']}")


if __name__ == '__main__':
    main()
