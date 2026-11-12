#!/usr/bin/env python3
"""Writes the placeholder pictures of the dialog view for the theme `lager` (self-made: flat colours, simple shapes
and a label; real pictures replace them file by file):

    python3 content/themes/lager/placeholders.py

maps/lager/dialog_bg.png                       320 x 180  the camp outside (map dialog_bg)
maps/lager/dialog_feuer.png                    320 x 180  area "feuer" around the campfire (areas[0].dialog_bg)
maps/lager/interiors/zelt_kommando/dialog_bg.png 320 x 180  inside the command tent
The sleeping tent has no dialog background of its own: it shows the theme's (inherited from `platzhalter`).
The figures' close-ups are generated pictures (see CREDITS.md): this script writes none.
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
    im = Img(w, h, top)
    horizon = h * 3 // 5
    im.rect(0, horizon, w, h - horizon, bottom)
    im.hline(0, horizon, w, px.shade(px.col(bottom), 0.8))
    px.text(im, 4, 4, label, px.shade(px.col(top), 1.7), 2)
    return im


def main():
    m = os.path.join(HERE, 'maps', 'lager')
    background(320, 180, '#6f9fd0', '#587a49', 'LAGER: DRAUSSEN').save(os.path.join(m, 'dialog_bg.png'))
    background(320, 180, '#20263a', '#4a3a2a', 'LAGER: AM FEUER').save(os.path.join(m, 'dialog_feuer.png'))
    background(320, 180, '#8f6e4a', '#6a4f35', 'KOMMANDOZELT').save(os.path.join(m, 'interiors', 'zelt_kommando', 'dialog_bg.png'))
    print('ok')


if __name__ == '__main__':
    main()
