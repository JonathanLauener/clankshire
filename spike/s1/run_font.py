#!/usr/bin/env python3
"""Q11: pixel fonts loaded from the mod's fonts/ folder. For each font and size (device px) one row with a
shrink-wrapped black plate (left) and the same text centred in a wide black box (right). A crisp row has
exactly two colours (plate black, text white); anti-aliased edges add grey levels.
Writes results/q11_font.json.
"""
import time

import lab
import pixcmp

FONTS = {'Silkscreen': 8, 'Pixelify Sans': 8, 'Jacquarda Bastarda 9': 13}
SIZES = list(range(8, 41))


def plate_bbox(s, x0, y0, w, h):
    """Bounding box of black (#000000) inside a band."""
    xs, ys = [], []
    for y in range(y0, y0 + h):
        row = s.row(y, x0, w)
        k = row.find(b'\x00\x00\x00')
        while k >= 0 and k % 3:
            k = row.find(b'\x00\x00\x00', k + 1)
        if k >= 0:
            ys.append(y)
            xs.append(x0 + k // 3)
            k2 = row.rfind(b'\x00\x00\x00')
            while k2 >= 0 and k2 % 3:
                k2 = row.rfind(b'\x00\x00\x00', 0, k2)
            xs.append(x0 + k2 // 3)
    if not ys:
        return None
    return min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1


def run_pass(family, sizes, tag):
    rows, y = [], 20
    for sz in sizes:
        h = int(sz * 1.6) + 8
        rows.append({'family': family, 'size': sz, 'x': 20, 'y': y, 'mode': 'plate', 'h': h})
        rows.append({'family': family, 'size': sz, 'x': 900, 'y': y, 'mode': 'center', 'boxW': 701, 'boxH': h - 4, 'h': h})
        y += h + 4
    lab.cfg({'scene': 'font', 'N': 2, 'rows': rows, 'bg': '#101010', 'text': 'Hallo Mira 0123'}, settle=1.5)
    s = pixcmp.load(lab.shot(f'q11_{tag}.png'))
    out = []
    for r in rows:
        if r['mode'] == 'plate':
            bb = plate_bbox(s, r['x'], r['y'], 860, r['h'])
        else:
            bb = (r['x'], r['y'], r['boxW'], r['boxH'])
        n = len(pixcmp.colours(s, *bb)) if bb else None
        out.append({'family': family, 'size': sz_of(r), 'mode': r['mode'], 'colours': n, 'box': bb})
    pixcmp._cache.clear()
    return out


def sz_of(r):
    return r['size']


def main():
    lab.ensure_layout()
    lab.set_zoom(1.0)
    res = []
    for fam in FONTS:
        for part, sizes in (('a', SIZES[:15]), ('b', SIZES[15:27]), ('c', SIZES[27:])):
            res += run_pass(fam, sizes, f"{fam.replace(' ', '')}_{part}")
    lab.save('q11_font.json', {'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'rows': res})
    for fam in FONTS:
        crisp_plate = [r['size'] for r in res if r['family'] == fam and r['mode'] == 'plate' and r['colours'] == 2]
        crisp_center = [r['size'] for r in res if r['family'] == fam and r['mode'] == 'center' and r['colours'] == 2]
        print(f"{fam:22} crisp (2 colours) plate: {crisp_plate}  centred: {crisp_center}")
        print('   colours per size (plate):', {r['size']: r['colours'] for r in res if r['family'] == fam and r['mode'] == 'plate'})


if __name__ == '__main__':
    main()
