#!/usr/bin/env python3
"""Test material for the S1 spike, made with tools/px.py (nearest-neighbour upscales, no filtering).

    python3 spike/s1/gen_assets.py            -> spike/s1/mods/s1lab/a/ (+ a copy for renderlab)

Map: drafts/v2/camp_own/terrain-demo.png (1280x768 art px). Figure: tools/chibi_retro/chibi.py, cast 'mira'.
Every image exists at @1x (art), @2x and @3x. GIFs are assembled by ImageMagick from px.py frames.
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'chibi_retro'))
import px  # noqa: E402
import chibi  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'mods', 's1lab', 'a')
SCALES = (1, 2, 3)
CELL = (32, 48)
DIRS = ('down', 'left', 'right', 'up')
CAST8 = ('edda', 'bruno', 'mira', 'anselm', 'till', 'du', 'vater', 'bruder')
# the eight (anim, direction, frame) combos of the test sheet rows
ROWS8 = [('idle', 'down', 0), ('idle', 'down', 1), ('walk', 'down', 1), ('walk', 'down', 3),
         ('walk', 'left', 1), ('walk', 'right', 3), ('walk', 'up', 1), ('idle', 'left', 0)]
MARKS = {'m': '#ff00ff', 'c': '#00ffff', 'y': '#ffff00', 'g': '#00ff00', 'o': '#ff8000', 'b': '#0000ff', 'r': '#ff0000', 'w': '#ffffff'}
CHUNK = 1024


def save_scaled(img, name, scales=SCALES):
    for n in scales:
        img.scale(n).save(os.path.join(OUT, f'{name}@{n}x.png'))


def figure_sheet(spec):
    """rows 0-3: idle down/left/right/up (2 frames); rows 4-7: walk (4 frames); 4 columns."""
    w, h = CELL
    sh = px.Img(4 * w, 8 * h)
    for di, d in enumerate(DIRS):
        for f in range(2):
            sh.blit(chibi.render(spec, 'idle', d, f), f * w, di * h)
        for f in range(4):
            sh.blit(chibi.render(spec, 'walk', d, f), f * w, (4 + di) * h)
    return sh


def test_sheet():
    """8x8 cells, every cell different: opaque background unique per cell, 1 px border, a chibi frame."""
    w, h = CELL
    sh = px.Img(8 * w, 8 * h)
    for r in range(8):
        for c in range(8):
            bg = (30 + c * 28, 30 + r * 28, 200 - c * 12 - r * 6)
            border = (255 - c * 25, 60 + r * 20, 40 + c * 10)
            cell = px.Img(w, h, bg)
            cell.rect(0, 0, w, 1, border); cell.rect(0, h - 1, w, 1, border)
            cell.rect(0, 0, 1, h, border); cell.rect(w - 1, 0, 1, h, border)
            anim, d, f = ROWS8[r]
            cell.blit(chibi.render(chibi.CAST[CAST8[c]], anim, d, f), 0, 0)
            sh.blit(cell, c * w, r * h)
    return sh


def marker(colour):
    """32x48 art: transparent with an opaque block in one pure colour (for tracking in screenshots)."""
    im = px.Img(*CELL)
    im.rect(6, 8, 20, 38, colour)
    return im


def rect_svg(img, path):
    """The image as an SVG of <rect> runs (one per row run of equal colour)."""
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{img.w}" height="{img.h}" viewBox="0 0 {img.w} {img.h}" shape-rendering="crispEdges">']
    for y in range(img.h):
        x = 0
        while x < img.w:
            c = img.get(x, y)
            x1 = x
            while x1 < img.w and img.get(x1, y) == c:
                x1 += 1
            if c[3]:
                parts.append(f'<rect x="{x}" y="{y}" width="{x1 - x}" height="1" fill="{px.hexstr(c[:3])}"/>')
            x = x1
    parts.append('</svg>')
    with open(path, 'w') as f:
        f.write('\n'.join(parts))


def chunks(img, name, size=CHUNK):
    out = []
    for y in range(0, img.h, size):
        for x in range(0, img.w, size):
            w, h = min(size, img.w - x), min(size, img.h - y)
            fn = f'{name}-{x // size}-{y // size}.png'
            img.crop(x, y, w, h).save(os.path.join(OUT, fn))
            out.append({'file': fn, 'x': x, 'y': y, 'w': w, 'h': h})
    return out


def gif(frames, delay_cs, path):
    tmp = []
    for i, fr in enumerate(frames):
        p = path + f'.f{i}.png'
        fr.save(p)
        tmp.append(p)
    subprocess.run(['magick', '-delay', str(delay_cs), '-dispose', 'background', *tmp, '-loop', '0', path], check=True)
    for p in tmp:
        os.remove(p)


def tile(img, w, h):
    o = px.Img(w, h)
    for y in range(0, h, img.h):
        for x in range(0, w, img.w):
            o.blit(img, x, y)
    return o


def main():
    os.makedirs(OUT, exist_ok=True)
    info = {'cell': CELL, 'scales': SCALES, 'marks': MARKS, 'rows8': ROWS8, 'cast8': CAST8, 'chunk': CHUNK}

    terrain = px.Img.load(os.path.join(ROOT, 'drafts', 'v2', 'camp_own', 'terrain-demo.png'))
    info['map'] = [terrain.w, terrain.h]
    save_scaled(terrain, 'map')
    info['chunks'] = {}
    for n in (2, 3):
        info['chunks'][n] = chunks(terrain.scale(n), f'map{n}x')

    mira = figure_sheet(chibi.CAST['mira'])
    info['sheet'] = [mira.w, mira.h]
    save_scaled(mira, 'sheet')
    # one PNG per frame (route B): walk down, 4 frames
    for f in range(4):
        save_scaled(mira.crop(f * CELL[0], 4 * CELL[1], *CELL), f'walkdown{f}', (2, 3))
    # 20 different sheets for the cost scene (different people, so 20 textures like the real thing)
    info['people'] = []
    names = list(chibi.CAST)
    for i in range(20):
        spec = dict(chibi.CAST[names[i % len(names)]])
        spec['top_color'] = '#%02x%02x%02x' % ((70 + i * 37) % 256, (90 + i * 53) % 256, (110 + i * 71) % 256)
        save_scaled(figure_sheet(spec), f'p{i:02d}', (2, 3))
        info['people'].append(f'p{i:02d}')

    ts = test_sheet()
    info['testsheet'] = [ts.w, ts.h]
    save_scaled(ts, 'testsheet')

    fig = chibi.render(chibi.CAST['mira'], 'idle', 'down', 0)
    save_scaled(fig, 'fig')
    rect_svg(fig, os.path.join(OUT, 'fig.svg'))

    for k, c in MARKS.items():
        save_scaled(marker(c), f'mark_{k}', (1, 2, 3))

    # animated GIFs: mira walking down (8 fps), and a 4-colour blinker (250 ms) for freeze checks
    frames = [mira.crop(f * CELL[0], 4 * CELL[1], *CELL) for f in range(4)]
    for n in (2, 3):
        gif([fr.scale(n) for fr in frames], 12, os.path.join(OUT, f'walk@{n}x.gif'))
    blink = [px.Img(32, 32, c) for c in ('#ff0000', '#00ff00', '#0000ff', '#ffff00')]
    gif(blink, 25, os.path.join(OUT, 'blink.gif'))

    # big maps for the map-size question: 4096x3072 single image and its 1024 chunks
    t2 = terrain.scale(2)
    big = tile(t2, 4096, 3072)
    # make every patch unique: tint each copy differently and mark a grid-coded pixel every 32 px
    tints = {(0, 0): None, (1, 0): '#e8f0ff', (0, 1): '#fff0e0', (1, 1): '#f0ffe8'}
    for (cx, cy), tnt in tints.items():
        if tnt:
            part = big.crop(cx * t2.w, cy * t2.h, min(t2.w, 4096 - cx * t2.w), min(t2.h, 3072 - cy * t2.h)).multiply(tnt)
            big.blit(part, cx * t2.w, cy * t2.h)
    for gy in range(3072 // 32):
        for gx in range(4096 // 32):
            big.set(gx * 32 + 3, gy * 32 + 3, (gx, gy, 201, 255))
    big.save(os.path.join(OUT, 'big4096.png'))
    info['big'] = {'size': [4096, 3072], 'chunks': chunks(big, 'big')}

    with open(os.path.join(OUT, 'info.json'), 'w') as f:
        json.dump(info, f, indent=1)

    # fonts (OFL, from assets/fonts) into the mod's fonts/ folder
    fonts = os.path.join(HERE, 'mods', 's1lab', 'fonts')
    os.makedirs(fonts, exist_ok=True)
    for fn in ('Silkscreen-Regular.ttf', 'PixelifySans[wght].ttf', 'JacquardaBastarda9-Regular.ttf'):
        shutil.copy(os.path.join(ROOT, 'assets', 'fonts', fn), fonts)
    # renderlab (the example mod) gets its own copy of what it shows
    rl = os.path.join(HERE, 'mods', 'renderlab')
    os.makedirs(os.path.join(rl, 'a'), exist_ok=True)
    os.makedirs(os.path.join(rl, 'fonts'), exist_ok=True)
    for fn in os.listdir(OUT):
        if fn.startswith(('map2x-', 'map3x-')) or fn in ('sheet@2x.png', 'sheet@3x.png'):
            shutil.copy(os.path.join(OUT, fn), os.path.join(rl, 'a', fn))
    shutil.copy(os.path.join(ROOT, 'assets', 'fonts', 'Silkscreen-Regular.ttf'), os.path.join(rl, 'fonts'))
    print('assets ->', OUT, 'and', rl)


if __name__ == '__main__':
    main()
