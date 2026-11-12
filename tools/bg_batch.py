#!/usr/bin/env python3
"""bg_batch: dialog backgrounds (960x540, same pixel density as the close-ups) with the local generator.

    python3 tools/bg_batch.py <backgrounds.json> --out <dir> [--redo id,id] [--closeup closeup.png]

backgrounds.json:
  {"seed": 7100, "style": "muted earthy dark fantasy colours, ...",
   "backgrounds": [
     {"id": "feuer", "place": "a mercenary camp around a big campfire at dusk",
      "details": "log benches, a cooking pot, tents in the background", "light": "warm firelight"}, ...]}
Recipe (assets-with-tools.md §0): distilled model, 1920x1088 -> pixelize --block 2 --key none --colors 48 ->
crop 960x540+0+2. Per background: raw/<id>_<seed>.png (+ parameter JSON for CREDITS.md) -> <id>.png (960x540) and
view/<id>.png (2x, hard edges). With --closeup also mock/<id>.png: the close-up in front, top-aligned and cut at the
bottom like the dialog view (issue #39). Plus overview.png (contact sheet).
"""
import argparse
import contextlib
import glob
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pixelize  # noqa: E402

PROMPT = ('pixel art background scene, {place} seen at eye level, {details}, no people, no characters, no text, '
          'calm empty centre, calm dark ground in the lower third, {light}, {style}, detailed, crisp clean pixel '
          'clusters, no dithering')
STYLE = 'muted earthy dark fantasy colours'


def raws(raw, name):
    """Raw images of exactly this id (<name>_<seed>.png); 'forge' must not pick up 'forge_shed_4002.png'."""
    pat = re.compile(re.escape(name) + r'_\d+\.png$')
    return sorted(f for f in glob.glob(os.path.join(raw, name + '_*.png')) if pat.match(os.path.basename(f)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('spec')
    ap.add_argument('--out', required=True)
    ap.add_argument('--redo', default='')
    ap.add_argument('--closeup', help='transparent close-up (512x672) for mock/<id>.png')
    ap.add_argument('--only', default='', help='comma list: only these ids')
    a = ap.parse_args(argv)
    spec = json.load(open(a.spec, encoding='utf-8'))
    redo = {r.strip() for r in a.redo.split(',') if r.strip()}
    only = {r.strip() for r in a.only.split(',') if r.strip()}
    raw, view, mock = (os.path.join(a.out, d) for d in ('raw', 'view', 'mock'))
    for d in (raw, view) + ((mock,) if a.closeup else ()):
        os.makedirs(d, exist_ok=True)
    done = []
    for i, b in enumerate(spec['backgrounds']):
        bid = b['id']
        if only and bid not in only:
            continue
        seed = b.get('seed', spec.get('seed', 7100) + i)
        hits = raws(raw, bid)
        if hits and bid in redo:
            for old in hits:
                for f in (old, old[:-4] + '.json'):
                    if os.path.exists(f):
                        os.remove(f)
            hits = []
        out = os.path.join(a.out, bid + '.png')
        if hits:
            src = hits[0]
        else:
            prompt = PROMPT.format(place=b['place'], details=b.get('details', ''), light=b.get('light', 'soft light'),
                                   style=spec.get('style', STYLE))
            r = subprocess.run([sys.executable, os.path.join(HERE, 'comfy_run.py'), '--out', raw, '--name', bid,
                                '--size', '1920x1088', '--seed', str(seed), '--prompt', prompt],
                               capture_output=True, text=True)
            if r.returncode:
                sys.exit(r.stderr or r.stdout)
            src = r.stdout.strip().splitlines()[-1].split('  ')[0]
            print('  ' + os.path.relpath(src, a.out), flush=True)
        if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(src):
            with contextlib.redirect_stdout(io.StringIO()):
                pixelize.main([src, out, '--block', '2', '--key', 'none', '--colors', str(b.get('colors', 48))])
            subprocess.run(['magick', out, '-crop', '960x540+0+2', '+repage', 'PNG24:' + out], check=True)
            subprocess.run(['magick', out, '-scale', '200%', os.path.join(view, bid + '.png')], check=True)
        if a.closeup:
            subprocess.run(['magick', out, '(', a.closeup, '-crop', '512x540+0+0', '+repage', ')',
                            '-geometry', '+%d+0' % b.get('closeup_x', 400), '-composite',
                            '-scale', '200%', os.path.join(mock, bid + '.png')], check=True)
        done.append(bid)
    font = '/usr/share/fonts/noto/NotoSans-Bold.ttf'
    tiles = [os.path.join(a.out, bid + '.png') for bid in done]
    if tiles:
        subprocess.run(['magick', 'montage', '-label', '%t'] + tiles +
                       ['-tile', '4x', '-geometry', '480x270+4+4', '-filter', 'point', '-background', '#16161c',
                        '-font', font, '-fill', 'white', '-pointsize', '14', os.path.join(a.out, 'overview.png')],
                       check=False)
    print('done: %d backgrounds -> %s' % (len(done), a.out))


if __name__ == '__main__':
    main()
