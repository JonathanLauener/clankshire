#!/usr/bin/env python3
"""Writes the placeholder pictures of the base theme `platzhalter` (self-made, flat colours and a label):

    python3 content/themes/platzhalter/placeholders.py

dialog/bg.png   320 x 180 drawing pixels (16:9): the dialog background of every map without its own one.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE
while not os.path.isfile(os.path.join(ROOT, 'tools', 'px.py')):        # the repository root above content/
    ROOT = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import px  # noqa: E402
from px import Img  # noqa: E402


def background(w, h, top, bottom, label):
    """Two flat bands (upper 60 %, lower 40 %), a thin line between them, the label in the top left corner."""
    im = Img(w, h, top)
    horizon = h * 3 // 5
    im.rect(0, horizon, w, h - horizon, bottom)
    im.hline(0, horizon, w, px.shade(px.col(bottom), 0.8))
    px.text(im, 4, 4, label, px.shade(px.col(top), 1.6), 2)
    return im


def main():
    os.makedirs(os.path.join(HERE, 'dialog'), exist_ok=True)
    background(320, 180, '#3a3a3a', '#2a2a2a', 'PLATZHALTER').save(os.path.join(HERE, 'dialog', 'bg.png'))
    print('dialog/bg.png')


if __name__ == '__main__':
    main()
