#!/usr/bin/env python3
"""Working previews while pixelling (not a deliverable).

    preview.py cast [scale]            the cast in all four directions
    preview.py hair [scale]            every hair style, three views
    preview.py anim <key> [scale]      every animation frame of one cast member
    preview.py one <key> [scale]       one figure, front, very large
"""
import os
import sys

sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from px import Img, sheet, text  # noqa: E402
import chibi  # noqa: E402
import maps  # noqa: E402

OUT = os.environ.get('CHIBI_PREVIEW', '/tmp/claude-1000/-home-user/00000000-0000-4000-8000-000000000001/scratchpad')
BG = '#4a6b4f'


def grid(frames, cols, scale, name, labels=None):
    sh = sheet(frames, cols, pad=2, bg=BG).scale(scale)
    if labels:
        cw, ch = (32 + 4) * scale, (48 + 4) * scale
        for n, s in enumerate(labels):
            text(sh, (n % cols) * cw + 3, (n // cols) * ch + 3, s, '#ffffff', 2 if scale > 3 else 1)
    p = os.path.join(OUT, name)
    sh.save(p)
    print(p, sh.w, sh.h)


def main():
    a = sys.argv[1:] or ['cast']
    what = a[0]
    if what == 'cast':
        sc = int(a[1]) if len(a) > 1 else 4
        fr = []
        for d in chibi.DIRECTIONS:
            for k in chibi.CAST:
                fr.append(chibi.render(k, 'idle', d, 0))
        grid(fr, 8, sc, 'p_cast.png')
    elif what == 'hair':
        sc = int(a[1]) if len(a) > 1 else 4
        styles = a[2:] or list(maps.HAIR)
        cols = ['brown', 'red', 'blond', 'black', 'grey', 'dark_brown', 'chestnut', 'ginger']
        fr, lab = [], []
        for n, st in enumerate(styles):
            for d in ('down', 'left', 'up'):
                fr.append(chibi.render({'hair_style': st, 'hair_color': cols[n % len(cols)]}, 'idle', d, 0))
                lab.append(st if d == 'down' else '')
        grid(fr, 6 if len(styles) > 3 else 3, sc, 'p_hair.png', lab)
    elif what == 'anim':
        key = a[1]
        sc = int(a[2]) if len(a) > 2 else 4
        fr, lab = [], []
        for an, n in chibi.ANIMS.items():
            for d in chibi.DIRECTIONS:
                for f in range(4):
                    if f < n:
                        fr.append(chibi.render(key, an, d, f))
                        lab.append('%s %s' % (an[:4], d[0]) if f == 0 else '')
                    else:
                        fr.append(Img(32, 48))
                        lab.append('')
        grid(fr, 16, sc, 'p_anim.png', lab)
    elif what == 'one':
        sc = int(a[2]) if len(a) > 2 else 10
        fr = [chibi.render(a[1], 'idle', d, 0) for d in ('down', 'left', 'up')]
        grid(fr, 3, sc, 'p_one.png')


if __name__ == '__main__':
    main()
