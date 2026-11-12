#!/usr/bin/env python3
"""Crop a region of a tile sheet and save it upscaled on a checker background with a 32 px grid and
tile coordinates, to find crop rectangles by eye.

    python3 -I gridview.py sheet.png x y w h scale out.png [grid]
"""
import os
import sys
sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools'))
import px

def main():
    path, x, y, w, h, s, out = sys.argv[1], *map(int, sys.argv[2:7]), sys.argv[7]
    grid = int(sys.argv[8]) if len(sys.argv) > 8 else 32
    src = px.Img.load(path)
    w, h = min(w, src.w - x), min(h, src.h - y)
    reg = src.crop(x, y, w, h)
    bg = px.Img(w, h)
    for yy in range(h):
        for xx in range(w):
            bg.p[yy * w + xx] = (104, 96, 120, 255) if ((xx + x) // 8 + (yy + y) // 8) % 2 else (86, 80, 100, 255)
    bg.blit(reg, 0, 0)
    big = bg.scale(s)
    for gx in range((-x) % grid, w, grid):
        big.rect(gx * s, 0, 1, h * s, (255, 255, 0, 255) if ((gx + x) // grid) % 4 == 0 else (255, 255, 255, 110) and (230, 230, 230, 255))
    for gy in range((-y) % grid, h, grid):
        big.rect(0, gy * s, w * s, 1, (255, 255, 0, 255) if ((gy + y) // grid) % 4 == 0 else (230, 230, 230, 255))
    for gy in range((-y) % grid, h, grid):
        for gx in range((-x) % grid, w, grid):
            lab = '%d,%d' % ((gx + x) // grid, (gy + y) // grid)
            px.text(big, gx * s + 3, gy * s + 3, lab, '#000000')
            px.text(big, gx * s + 2, gy * s + 2, lab, '#ffff66')
    big.save(out)
    print(out, big.w, big.h)

main()
