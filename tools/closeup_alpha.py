#!/usr/bin/env python3
"""closeup_alpha: transparent close-ups for figure_batch results (the theme format wants close-ups without background).

    python3 tools/closeup_alpha.py <out>/<id> [<out>/<id> ...] [--redo]

ComfyUI must run. Per figure:
  1. the neutral raw close-up is edited once onto a plain magenta background (raw/mask_neutral_<seed>.png);
  2. a mask is keyed from it (flood fill from the border, small erosion against a dark seam);
  3. that mask cuts out the neutral close-up and every emotion (their bodies are pixel-identical, figure_batch pastes
     only the face); every pose gets its own magenta edit and mask (raw/mask_pose_<name>_<seed>.png);
  4. results: closeup/<name>.png (alpha, 512x672), closeup@2x/<name>.png, overview_alpha.png on a checker colour.
"""
import argparse
import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pixelize  # noqa: E402

MAGENTA = ('Replace the background with a plain solid flat magenta colour (#ff00ff) everywhere around the character. '
           'Keep the character exactly the same: same pose, same outline, same colours, same lighting on the character. '
           'Nothing else changes.')


def magick(*args):
    subprocess.run(['magick'] + list(args), check=True, capture_output=True)


def magenta_edit(raw, name, src, seed, redo):
    hits = sorted(glob.glob(os.path.join(raw, name + '_*.png')))
    hits = [h for h in hits if not h.endswith('.mask.png')]
    if hits and not redo:
        return hits[0]
    for old in glob.glob(os.path.join(raw, name + '_*')):
        os.remove(old)
    r = subprocess.run([sys.executable, os.path.join(HERE, 'comfy_run.py'), '--out', raw, '--name', name,
                        '--seed', str(seed), '--size', '1024x1344', '--ref', src, '--prompt', MAGENTA],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr or r.stdout)
    return r.stdout.strip().splitlines()[-1].split('  ')[0]


def make_mask(magenta, mask):
    """White = character. Background = magenta-like colour (red and blue well above green; skin has little blue),
    only where it is connected to the border; holes inside the character are filled; small erosion against a seam."""
    magick(magenta, '-fx', '(r > g + 0.22 && b > g + 0.18 && r + b > 0.95) ? 0 : 1', '-colorspace', 'gray',
           '-morphology', 'Open', 'Disk:2',
           '-fill', 'gray50', '-draw', 'color 0,0 floodfill', '-draw', 'color 1023,0 floodfill',
           '-fill', 'white', '+opaque', 'gray50', '-fill', 'black', '-opaque', 'gray50',
           '-morphology', 'Erode', 'Disk:2', mask)


def cut(src, mask, out):
    magick(src, mask, '-alpha', 'off', '-compose', 'CopyOpacity', '-composite', 'PNG32:' + out)


def finish(src_alpha, cu, cu2, name):
    out = os.path.join(cu, name + '.png')
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        pixelize.main([src_alpha, out, '--block', '2', '--key', 'none', '--colors', '64'])
    magick(out, '-scale', '200%', 'PNG32:' + os.path.join(cu2, name + '.png'))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('figures', nargs='+')
    ap.add_argument('--redo', action='store_true', help='new magenta edits and masks')
    a = ap.parse_args(argv)
    for base in a.figures:
        raw, cu, cu2 = (os.path.join(base, d) for d in ('raw', 'closeup', 'closeup@2x'))
        alpha_dir = os.path.join(raw, 'alpha')
        os.makedirs(alpha_dir, exist_ok=True)
        neutral = sorted(p for p in glob.glob(os.path.join(raw, 'closeup_neutral_*.png')))[0]
        seed = int(neutral.rsplit('_', 1)[1][:-4]) + 900
        print(os.path.basename(base) + ':', flush=True)
        mag = magenta_edit(raw, 'mask_neutral', neutral, seed, a.redo)
        mask = os.path.join(alpha_dir, 'mask_neutral.png')
        make_mask(mag, mask)
        jobs = [('neutral', neutral, mask)]
        for face in sorted(glob.glob(os.path.join(raw, 'closeup_*_face.png'))):
            emo = os.path.basename(face)[len('closeup_'):].rsplit('_', 2)[0]
            jobs.append((emo, face, mask))
        for i, pose in enumerate(sorted(glob.glob(os.path.join(raw, 'pose_*.png')))):
            name = os.path.basename(pose).rsplit('_', 1)[0]
            pmag = magenta_edit(raw, 'mask_' + name, pose, seed + 10 + i, a.redo)
            pmask = os.path.join(alpha_dir, 'mask_' + name + '.png')
            make_mask(pmag, pmask)
            jobs.append((name, pose, pmask))
        for name, src, m in jobs:
            tmp = os.path.join(alpha_dir, name + '.png')
            cut(src, m, tmp)
            finish(tmp, cu, cu2, name)
        tiles = [os.path.join(cu, n + '.png') for n, _, _ in jobs]
        rows = []
        for r in range(0, len(tiles), 9):
            rows += ['(']
            for t in tiles[r:r + 9]:
                rows += ['(', t, '-background', '#3a4a5a', '-flatten', '-resize', '128x168', ')']
            rows += ['+append', ')']
        subprocess.run(['magick'] + rows + ['-background', '#222', '-append', os.path.join(base, 'overview_alpha.png')],
                       check=False)
        print('  done: %d close-ups with alpha' % len(jobs), flush=True)


if __name__ == '__main__':
    main()
