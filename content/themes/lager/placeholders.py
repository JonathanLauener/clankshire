#!/usr/bin/env python3
"""Writes the placeholder pictures of the dialog view for the theme `lager` (self-made: flat colours, simple shapes
and a label; real pictures replace them file by file):

    python3 content/themes/lager/placeholders.py

maps/lager/dialog_bg.png                       320 x 180  the camp outside (map dialog_bg)
maps/lager/dialog_feuer.png                    320 x 180  area "feuer" around the campfire (areas[0].dialog_bg)
maps/lager/interiors/zelt_kommando/dialog_bg.png 320 x 180  inside the command tent
characters/edda/closeup.png                    96 x 128   still close-up (form: file name)
characters/bruno/closeup.png                   192 x 384  raster 2 x 3 cells of 96 x 128: dialog.idle (2 frames),
                                                          dialog.talk (2), dialog.think (1) (form: sheet)
characters/mira/closeup/neutral.png, thinking.png  96 x 128  one picture per slot (form: images)
The sleeping tent has no dialog background of its own: it shows the theme's (inherited from `platzhalter`).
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

CW, CH = 96, 128          # close-up cell


def background(w, h, top, bottom, label):
    im = Img(w, h, top)
    horizon = h * 3 // 5
    im.rect(0, horizon, w, h - horizon, bottom)
    im.hline(0, horizon, w, px.shade(px.col(bottom), 0.8))
    px.text(im, 4, 4, label, px.shade(px.col(top), 1.7), 2)
    return im


def figure(colour, label, mouth=0, arm=0):
    """A flat stand-in for a close-up: head, shoulders, one arm; mouth 0 closed / 1 open, arm 0 down / 1 raised."""
    im = Img(CW, CH)
    skin, dark = '#c8b4a0', px.shade(px.col(colour), 0.6)
    im.rect(18, 70, 60, 58, colour)                      # body
    im.rect(18, 70, 60, 4, dark)
    im.ellipse(48, 44, 20, 24, skin)                     # head
    im.rect(40, 36, 4, 4, '#202020')                     # eyes
    im.rect(52, 36, 4, 4, '#202020')
    im.rect(42, 54 - mouth * 2, 12, 2 + mouth * 4, '#603030')
    if arm:
        im.rect(78, 40, 10, 34, colour)                  # raised arm (thinking)
        im.ellipse(83, 38, 7, 7, skin)
    else:
        im.rect(78, 74, 10, 40, colour)
    px.text(im, 2, CH - 7, label, '#ffffff', 1)
    return im


def main():
    m = os.path.join(HERE, 'maps', 'lager')
    background(320, 180, '#6f9fd0', '#587a49', 'LAGER: DRAUSSEN').save(os.path.join(m, 'dialog_bg.png'))
    background(320, 180, '#20263a', '#4a3a2a', 'LAGER: AM FEUER').save(os.path.join(m, 'dialog_feuer.png'))
    background(320, 180, '#8f6e4a', '#6a4f35', 'KOMMANDOZELT').save(os.path.join(m, 'interiors', 'zelt_kommando', 'dialog_bg.png'))
    c = os.path.join(HERE, 'characters')
    figure('#c8161d', 'EDDA').save(os.path.join(c, 'edda', 'closeup.png'))
    sheet = Img(CW * 2, CH * 3)
    for col, row, kw in ((0, 0, {}), (1, 0, {}), (0, 1, {'mouth': 1}), (1, 1, {}), (0, 2, {'arm': 1})):
        slot = ('IDLE', 'TALK', 'THINK')[row]
        sheet.blit(figure('#ff9a2e', 'BRUNO %s %d' % (slot, col), **kw), col * CW, row * CH)
    sheet.save(os.path.join(c, 'bruno', 'closeup.png'))
    os.makedirs(os.path.join(c, 'mira', 'closeup'), exist_ok=True)
    figure('#6fae5a', 'MIRA').save(os.path.join(c, 'mira', 'closeup', 'neutral.png'))
    figure('#6fae5a', 'MIRA THINK', arm=1).save(os.path.join(c, 'mira', 'closeup', 'thinking.png'))
    print('ok')


if __name__ == '__main__':
    main()
