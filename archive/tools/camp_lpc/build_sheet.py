#!/usr/bin/env python3
"""Contact sheet of every prop at 3x with its name, anchor (red dot) and cut warnings.

    python3 -I build_sheet.py [out.png] [--debug]
"""
import os
import sys

sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import px  # noqa: E402
import cutlib  # noqa: E402
import props  # noqa: E402

OUT = os.path.expanduser('~/herdr-castle/drafts/v2/camp_lpc/sheet.png')
SCALE = 3
BG = '#4a6b4f'
WIDTH = 1500


def label_lines(name, maxc):
    """Break a snake_case name into lines of at most maxc characters."""
    lines, cur = [], ''
    for part in name.split('_'):
        nxt = part if not cur else cur + '_' + part
        if len(nxt) > maxc and cur:
            lines.append(cur + '_')
            cur = part
        else:
            cur = nxt
    lines.append(cur)
    return lines


def cell(p, debug):
    im = p.img.scale(SCALE)
    n = len(p.frames)
    maxc = max(12, (im.w + 8) // 8)
    lines = label_lines(p.name, maxc)
    info = '%dx%d' % (p.img.w, p.img.h) + (' %dF' % n if n > 1 else '') + (' L' if p.light else '')
    tw = max([len(s) * 8 for s in lines] + [len(info) * 4])
    w = max(im.w, tw) + 10
    h = im.h + 6 + 13 * len(lines) + 7 + 4
    c = px.Img(w, h)
    ox = (w - im.w) // 2
    c.blit(im, ox, 3)
    if debug:
        ax, ay = p.anchor
        c.rect(ox + ax * SCALE, 3 + ay * SCALE, SCALE, SCALE, '#ff2a2a')
    y = im.h + 7
    for s in lines:
        px.text(c, (w - len(s) * 8) // 2, y, s, '#f4f0e6', 2)
        y += 13
    px.text(c, (w - len(info) * 4) // 2, y, info, '#b9d0b4')
    return c


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    debug = '--debug' in sys.argv
    out = args[0] if args else OUT
    names = list(props.PROPS)
    cells = [cell(props.PROPS[n], debug) for n in names]
    # shelf packing in definition order, rows as tall as their tallest cell
    rows, cur, x = [], [], 6
    for c in cells:
        if cur and x + c.w + 6 > WIDTH:
            rows.append(cur)
            cur, x = [], 6
        cur.append(c)
        x += c.w + 6
    if cur:
        rows.append(cur)
    H = 30 + sum(max(c.h for c in r) + 8 for r in rows)
    sheet = px.Img(WIDTH, H, BG)
    px.text(sheet, 8, 8, 'CAMP_LPC: %d PROPS CUT FROM OPENLY LICENSED LPC TILE SHEETS (3X). SEE CREDITS.MD' % len(names), '#ffffff', 2)
    y = 30
    for r in rows:
        rh = max(c.h for c in r)
        x = 6
        for c in r:
            sheet.blit(c, x, y + rh - c.h)
            x += c.w + 6
        y += rh + 8
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sheet.save(out)
    print(out, sheet.w, sheet.h, len(names), 'props')
    # cut check: art that continues past a source rectangle
    for n in names:
        for (rel, x, y, w, h) in props.CUTS.get(n, ()):
            k = cutlib.leaks(cutlib.load(rel), x, y, w, h)
            if k:
                print('  cut-check %-28s %3d border px continue outside (%s %d,%d %dx%d)' % (n, k, rel.split('/')[-1], x, y, w, h))


main()
