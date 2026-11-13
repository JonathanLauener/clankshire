#!/usr/bin/env python3
"""prop_batch: map props (tents, fires, tables, trees ...) at figure scale with the local generator.

    python3 tools/prop_batch.py <props.json> --out <dir> [--redo id,id] [--only id,id] [--palette pal.png]

props.json:
  {"seed": 2100, "fit": "box",        # "box": the motif fills its size box in width or height (default: by height)
   "props": [
    {"id": "tent", "desc": "a medieval canvas tent with an open entrance, red and cream stripes",
     "size": [96, 88], "fig_h": 84, "footprint": [3, 2]},
    {"id": "fire", "desc": "a small campfire with logs inside a ring of stones", "size": [32, 32], "fig_h": 24,
     "footprint": [1, 1], "light": {"radius": 3, "colour": "#ffb060"}}, ...]}
Scale (2026-11-11, user): figures are 32x32 walk-sheet cells, about 26 px tall, tile 32. Sizes that fit: tent 96x88,
campfire 32x32, table 44x32, barrel 20x24, oak tree 64x80, weapon rack 40x36.

Per prop: raw/<id>_<seed>.png (+ parameter JSON for CREDITS.md) -> <id>.png (exact size, anchor bottom centre,
palette, hard alpha, trimmed to the motif, anchor = bottom centre point) and view/<id>.png (4x, hard edges). Also overview.png and index.json (size, anchor, footprint,
light) for the map script.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pixelize  # noqa: E402
from px import Img  # noqa: E402

STYLE = ('top-down three-quarter view, game asset, small pixel art sprite with big clear pixels, dark coloured outline, '
         'three shades per colour, no shadow on the ground, no people, plain solid magenta background')


def raws(raw, name):
    """Raw images of exactly this id (<name>_<seed>.png); 'forge' must not pick up 'forge_shed_4002.png'."""
    pat = re.compile(re.escape(name) + r'_\d+\.png$')
    return sorted(f for f in glob.glob(os.path.join(raw, name + '_*.png')) if pat.match(os.path.basename(f)))


def gen_size(w, h):
    """Generation size from the box aspect: the generator composes its subject to the frame, so a sofa asked for
    in a square frame comes out square-ish and then cannot fill a 100 x 46 box."""
    r = w / h
    if r >= 2.4:
        return '1152x512'
    if r >= 1.5:
        return '1024x640'
    if r <= 0.6:
        return '640x1024'
    return '768x768'


def box_fit_height(raw, bw_max, bh_max):
    """Motif height (drawing px) so that the keyed motif of `raw` fits a bw_max x bh_max box, aspect kept.
    Spec "fit": "box" (2026-11-12): fitting by height alone made wide props (sofas, counters) far too small."""
    im = Img.load(raw)
    k = pixelize.border_colour(im)
    im = pixelize.key_out(im, k, 70) if k else im
    bb = im.bbox()
    if not bb:
        return bh_max
    bw, bh = bb[2] - bb[0] + 1, bb[3] - bb[1] + 1
    return max(4, min(bh_max, round(bw_max * bh / bw)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('spec')
    ap.add_argument('--out', required=True)
    ap.add_argument('--redo', default='')
    ap.add_argument('--palette')
    ap.add_argument('--only', default='', help='comma list: only these ids (the rest of index.json stays)')
    a = ap.parse_args(argv)
    only = {r.strip() for r in a.only.split(',') if r.strip()}
    spec = json.load(open(a.spec, encoding='utf-8'))
    redo = {r.strip() for r in a.redo.split(',') if r.strip()}
    raw, view = os.path.join(a.out, 'raw'), os.path.join(a.out, 'view')
    os.makedirs(raw, exist_ok=True)
    os.makedirs(view, exist_ok=True)
    index_p = os.path.join(a.out, 'index.json')
    index = json.load(open(index_p)) if only and os.path.exists(index_p) else {}
    for i, p in enumerate(spec['props']):
        pid, (w, h) = p['id'], p['size']
        if only and pid not in only:
            continue
        seed = p.get('seed', spec.get('seed', 2100) + i)
        hits = raws(raw, pid)
        if hits and pid in redo:
            for old in hits:
                for f in (old, old[:-4] + '.json'):
                    if os.path.exists(f):
                        os.remove(f)
            hits = []
        if hits:
            src = hits[0]
        else:
            size = p.get('gen_size') or ('768x768' if (p.get('fit') or spec.get('fit')) != 'box' else gen_size(w, h))
            r = subprocess.run([sys.executable, os.path.join(HERE, 'comfy_run.py'), '--out', raw, '--name', pid,
                                '--lora', 'sprite', '--size', size, '--seed', str(seed),
                                '--prompt', 'pixel art sprite, %s, %s' % (p['desc'], spec.get('style', STYLE))],
                               capture_output=True, text=True)
            if r.returncode:
                sys.exit(r.stderr or r.stdout)
            src = r.stdout.strip().splitlines()[-1].split('  ')[0]
            print('  ' + os.path.relpath(src, a.out), flush=True)
        out = os.path.join(a.out, pid + '.png')
        # fit into a wide canvas (3x width, +16 px) so nothing is clipped when the motif is moved onto the anchor,
        # then trim to the motif (2026-11-12: a fixed box cut torches and banners in half)
        fig_h = p.get('fig_h')
        if fig_h is None and (p.get('fit') or spec.get('fit')) == 'box':
            fig_h = box_fit_height(src, w - 2, h - 2)       # motif fills the box in width OR height
        if fig_h is None:
            fig_h = h - 4
        cw, ch = 3 * w, max(h, fig_h) + 16
        ax, ay = cw // 2, ch - 2
        args = [src, out, '--fit', '%dx%d' % (cw, ch), '--anchor', '%d,%d' % (ax, ay),
                '--fig-h', str(fig_h), '--tol', '70']
        args += ['--palette', a.palette] if a.palette else ['--colors', str(p.get('colors', 20))]
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            pixelize.main(args)
        im = Img.load(out)   # remove magenta left over from keying, also enclosed (inside rings, between fence slats)
        im.p = [(0, 0, 0, 0) if c[3] and c[0] > c[1] + 45 and c[2] > c[1] + 35 and abs(c[0] - c[2]) < 90 else c
                for c in im.p]
        xs = [i % im.w for i, c in enumerate(im.p) if c[3]]
        ys = [i // im.w for i, c in enumerate(im.p) if c[3]]
        x0, x1 = min(min(xs), ax) - 1, max(max(xs), ax) + 1
        y0, y1 = min(ys) - 1, max(max(ys), ay + 1)
        im = im.crop(x0, y0, x1 - x0 + 1, y1 - y0 + 1)
        im.save(out)
        w, h, anchor = im.w, im.h, [ax - x0, ay - y0]
        subprocess.run(['magick', out, '-scale', '400%', 'PNG32:' + os.path.join(view, pid + '.png')], check=True)
        index[pid] = {'file': pid + '.png', 'size': [w, h], 'anchor': anchor,
                      'footprint': p.get('footprint', [max(1, p['size'][0] // 32), 1]), 'light': p.get('light')}
    json.dump(index, open(os.path.join(a.out, 'index.json'), 'w'), indent=1)
    tiles = [os.path.join(view, p['id'] + '.png') for p in spec['props']
             if os.path.exists(os.path.join(view, p['id'] + '.png'))]
    font = '/usr/share/fonts/noto/NotoSans-Bold.ttf'
    subprocess.run(['magick', 'montage', '-label', '%t'] + tiles +
                   ['-tile', '10x', '-geometry', '+6+6', '-gravity', 'south', '-background', '#4a6a3a',
                    '-font', font, '-fill', 'white', '-pointsize', '12', os.path.join(a.out, 'overview.png')],
                   check=False)
    print('done: %d props -> %s' % (len(index), a.out))


if __name__ == '__main__':
    main()
