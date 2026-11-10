#!/usr/bin/env python3
"""Spritemaker "retro": wraps chibi.py, writes <out>/sheet.png and prints the `sprite` object (Spec 01 section 2).

    make.py --look look.json --out content/characters/platzhalter
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import chibi  # noqa: E402
from px import Img  # noqa: E402

CELL = (32, 48)
ANCHOR = (16, 46)
STORED = ('down', 'left', 'up')  # 'right' is mirrored from 'left' by the build
# (slot name in the sheet, chibi animation, frames, stored directions, fps)
LAYOUT = [
    ('idle', 'idle', 2, STORED, 2),
    ('walk', 'walk', 4, STORED, 8),
    ('work', 'hammer', 4, STORED, 8),
    ('work.table', 'read', 2, STORED, 3),
    ('sit', 'sit', 1, ('down',), 1),
    ('need', 'jump', 4, ('down',), 8),
    ('wonder', 'wonder', 2, ('down',), 3),
    ('cheer', 'cheer', 2, ('down',), 4),
]
LOOK_FIELDS = ('skin', 'build', 'hair_style', 'hair_color', 'facial_hair', 'glasses', 'eye_color', 'top', 'top_color',
               'bottom', 'bottom_color', 'shoes_color', 'cape', 'hood', 'hat')


def spec_from_look(look):
    """Neutral look.json -> chibi spec. Unknown fields are ignored; 'notes' is free text."""
    spec = {k: look[k] for k in LOOK_FIELDS if k in look and look[k] is not None}
    if look.get('satchel') is not None:
        spec['satchel'] = look['satchel']
    return spec


def make(look, out_dir):
    spec = spec_from_look(look)
    rows = sum(len(d) for _, _, _, d, _ in LAYOUT)
    cols = max(n for _, _, n, _, _ in LAYOUT)
    sheet = Img(CELL[0] * cols, CELL[1] * rows)
    anims = {}
    row = 0
    for slot, anim, frames, dirs, fps in LAYOUT:
        for d in dirs:
            for f in range(frames):
                sheet.blit(chibi.render(spec, anim, d, f), f * CELL[0], (row + dirs.index(d)) * CELL[1])
        entry = {'row': row, 'frames': frames, 'fps': fps}
        if len(dirs) == 1:
            entry['dirs'] = list(dirs)
        anims[slot] = entry
        if slot == 'work':
            anims['work.forge'] = dict(entry)
        row += len(dirs)
    os.makedirs(out_dir, exist_ok=True)
    sheet.save(os.path.join(out_dir, 'sheet.png'))
    return {'sheet': 'sheet.png', 'cell': list(CELL), 'offset': [0, 0], 'gap': [0, 0], 'anchor': list(ANCHOR),
            'directions': ['down', 'left', 'right', 'up'], 'mirror': {'right': 'left'}, 'anims': anims}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--look', required=True, help='look.json (style-neutral description)')
    ap.add_argument('--out', required=True, help='character folder')
    a = ap.parse_args()
    with open(a.look, encoding='utf-8') as f:
        look = json.load(f)
    json.dump(make(look, a.out), sys.stdout, indent=2, ensure_ascii=False)
    print()


if __name__ == '__main__':
    main()
