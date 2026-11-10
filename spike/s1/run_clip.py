#!/usr/bin/env python3
"""Q1: sprite sheet through a clip window, every cell of the 8x8 test sheet, at zoom 1.0 and 1.2, N = 2 and 3.

Per shown cell: differing pixels against the nearest-neighbour reference crop (expected 0), best offset within
+-3 px (a shift would show here), and leaking pixels in the 1 px ring around the clip (expected 0).
Writes results/q1_clip.json.
"""
import json
import time

import lab
import pixcmp

BG = '#101010'


def run_one(N, zoom, rows):
    lab.set_zoom(zoom)
    cw, ch = 32 * N, 48 * N
    items = []
    for gi, r in enumerate(rows):
        for c in range(8):
            items.append({'c': c, 'r': r, 'x': 40 + c * (cw + 16), 'y': 40 + gi * (ch + 16)})
    lab.cfg({'scene': 'clip', 'N': N, 'items': items, 'bg': BG}, settle=1.5)
    name = f'q1_clip_N{N}_z{zoom}_r{rows[0]}.png'
    shot = pixcmp.load(lab.shot(name))
    sheet = pixcmp.load(f'{lab.HERE}/mods/s1lab/a/testsheet@{N}x.png')
    bgb = bytes(int(BG[i:i + 2], 16) for i in (1, 3, 5))
    cells = []
    for it in items:
        ref = sheet.crop(it['c'] * cw, it['r'] * ch, cw, ch)
        d = pixcmp.diff_at(shot, ref, it['x'], it['y'])
        near = pixcmp.find_near(shot, ref, it['x'], it['y'], 3) if d else {'x': it['x'], 'y': it['y'], 'diff': 0}
        ring = 0
        x0, y0 = it['x'] - 1, it['y'] - 1
        for x in range(x0, x0 + cw + 2):
            for y in (y0, y0 + ch + 1):
                ring += shot.px(x, y) != bgb
        for y in range(y0, y0 + ch + 2):
            for x in (x0, x0 + cw + 1):
                ring += shot.px(x, y) != bgb
        cells.append({'c': it['c'], 'r': it['r'], 'diff': d, 'best': near, 'ring_leak': ring})
    return {'N': N, 'zoom': zoom, 'zoom_in_app': lab.dump()['zoom'], 'shot': name, 'cells': len(cells), 'pixels': len(cells) * cw * ch,
            'diff_total': sum(c['diff'] for c in cells), 'ring_leak_total': sum(c['ring_leak'] for c in cells),
            'bad_cells': [c for c in cells if c['diff'] or c['ring_leak']][:10]}


def main():
    lab.ensure_layout()
    out = []
    for zoom in (1.0, 1.2):
        out.append(run_one(2, zoom, list(range(8))))
        out.append(run_one(3, zoom, [0, 1, 2, 3, 4, 5]))
        out.append(run_one(3, zoom, [2, 3, 4, 5, 6, 7]))
    lab.set_zoom(1.0)
    d = lab.dump()
    res = {'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'win': d['win'], 'detect': d.get('detect'), 'runs': out}
    lab.save('q1_clip.json', res)
    for r in out:
        print(f"N={r['N']} zoom={r['zoom']} (app {r['zoom_in_app']}) cells={r['cells']} diff={r['diff_total']}/{r['pixels']} ring_leak={r['ring_leak_total']}")


if __name__ == '__main__':
    main()
