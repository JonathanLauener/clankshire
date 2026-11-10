"""props_preview: quick zoomed contact sheet of some props for looking at them while drawing.

    python3 props_preview.py OUT.png SCALE module[:name,name...] [module...]
"""
import importlib
import sys

sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..'))
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from px import Img, text  # noqa: E402

GRASS = '#5a7a4c'
DIRT = '#8a6f52'


def figure_ghost():
    """Plain size marker for a 24x42 figure (not a character design)."""
    im = Img(26, 44)
    im.ellipse(13, 12, 10, 11, (30, 26, 40, 110))
    im.rect(6, 22, 14, 14, (30, 26, 40, 110))
    im.rect(8, 36, 4, 7, (30, 26, 40, 110))
    im.rect(14, 36, 4, 7, (30, 26, 40, 110))
    return im


def strip(props, scale=6, per_row=6, bg=GRASS, ghost=True, all_frames=True):
    cells = []
    for p in props:
        frames = p.frames if all_frames else [p.img]
        for i, f in enumerate(frames):
            cells.append((p, f, i))
    rows = [cells[i:i + per_row] for i in range(0, len(cells), per_row)]
    gh = figure_ghost()
    pad = 6
    widths = []
    H = 0
    row_h = []
    for row in rows:
        w = sum(max(f.w, len(p.name) * 4 * 0 + 10) + pad for p, f, _ in row) + (gh.w + pad if ghost else 0)
        widths.append(w)
        hh = max(max(f.h for _, f, _ in row), gh.h) + 12
        row_h.append(hh)
        H += hh
    out = Img(max(widths) + pad, H + pad, bg)
    y = pad
    for row, hh in zip(rows, row_h):
        x = pad
        base = y + hh - 10
        if ghost:
            out.blit(gh, x, base - gh.h)
            x += gh.w + pad
        for p, f, i in row:
            # half dirt backdrop to check both grounds
            out.rect(x - 2, base - 6, f.w + 4, 10, DIRT) if i % 2 == 1 else None
            out.blit(f, x, base - f.h)
            out.set(x + p.anchor[0], base - f.h + p.anchor[1] + 1, '#ff00ff')
            x += max(f.w, 10) + pad
        y += hh
    big = out.scale(scale)
    y = pad
    for row, hh in zip(rows, row_h):
        x = pad + (gh.w + pad if ghost else 0)
        for p, f, i in row:
            text(big, x * scale, (y + hh - 7) * scale, p.name[:max(4, (max(f.w, 10) + pad) * scale // 8 - 1)] if i == 0 else str(i), '#ffffff', 2)
            x += max(f.w, 10) + pad
        y += hh
    return big


if __name__ == '__main__':
    out, scale = sys.argv[1], int(sys.argv[2])
    props = []
    for spec in sys.argv[3:]:
        mod, _, names = spec.partition(':')
        got = importlib.import_module(mod).build()
        if names:
            want = names.split(',')
            got = [p for p in got if p.name in want]
        props += got
    per = 6
    for a in sys.argv[3:]:
        pass
    strip(props, scale, per_row=int(__import__('os').environ.get('PER', '6'))).save(out)
    for p in props:
        print(p, 'frames', len(p.frames), p.light, p.tags)
