#!/usr/bin/env python3
"""v2_scene.py <attempt a|b|c> <out.png>: drop the chibi cast onto the own-art terrain demo (2x), no y-sorting."""
import os, sys, importlib
sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools'))
sys.path.insert(0, os.path.expanduser(f'~/herdr-castle/tools/chibi_{sys.argv[1]}'))
from px import Img
ch = importlib.import_module('chibi')
big = Img.load(os.path.expanduser('~/herdr-castle/drafts/v2/camp_own/terrain-demo.png'))
bg = Img(big.w // 2, big.h // 2)
bg.p = [big.p[(y * 2) * big.w + x * 2] for y in range(bg.h) for x in range(bg.w)]
# (key, anim, direction, frame, feet x, feet y) in art px
PLACE = [('bruno', 'hammer', 'left', 1, 196, 212), ('mira', 'jump', 'down', 1, 322, 118), ('du', 'walk', 'right', 1, 352, 196),
         ('anselm', 'read', 'down', 0, 376, 262), ('till', 'sit', 'down', 0, 236, 262), ('edda', 'idle', 'down', 0, 452, 372),
         ('vater', 'idle', 'down', 0, 300, 318), ('bruder', 'cheer', 'down', 0, 336, 322)]
for k, a, d, f, x, y in sorted(PLACE, key=lambda p: p[5]):
    for i, hw in enumerate((7, 9, 9, 7)):                       # soft drop shadow
        for xx in range(x - hw, x + hw):
            bg.put(xx, y - 2 + i, (0, 0, 0, 70))
    try: fig = ch.render(ch.CAST[k], a, d, f)
    except Exception: fig = ch.render(ch.CAST[k], 'idle', 'down', 0)
    bg.blit(fig, x - 16, y - 46)
bg.scale(2).save(sys.argv[2]); print(sys.argv[2])
