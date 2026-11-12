#!/usr/bin/env python3
"""chibi_lineup.py <attempt-dir> <out.png>: lineup of CAST (idle/down) + walk frames of the first figure, via the v2 contract."""
import os, sys, importlib, traceback
sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools'))
sys.path.insert(0, sys.argv[1])
from px import Img, sheet, text
ch = importlib.import_module('chibi')
cast = ch.CAST
frames, bad = [], []
for k in cast:
    try: frames.append(ch.render(cast[k], 'idle', 'down', 0))
    except Exception as e: bad.append((k, repr(e)[:120]))
first = next(iter(cast))
for a, d, n in [('walk', 'down', 4), ('walk', 'left', 2), ('walk', 'up', 1), ('hammer', 'right', 2), ('sit', 'down', 1), ('jump', 'down', 2), ('cheer', 'down', 1)]:
    for f in range(n):
        try: frames.append(ch.render(cast[first], a, d, f))
        except Exception as e: bad.append((a + d, repr(e)[:120]))
if frames:
    sheet(frames, 11, pad=2, bg='#4a6b4f').scale(4).save(sys.argv[2])
print(sys.argv[1].split('/')[-1], 'frames', len(frames), 'cast', list(cast), 'errors', bad[:4])
