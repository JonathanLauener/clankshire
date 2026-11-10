"""chibi_retro: blocky retro chibi figures (flat colours, hard dark outline, square head, tall rectangular eyes).

Everything is drawn from rectangles on a 32x48 frame (feet on row 46, centre between x=15 and x=16), so shapes
stay angular. Same contract as the other attempts (see drafts/v2/BRIEF.md): DIRECTIONS, ANIMS, CAST, render(), describe().
Side views are drawn facing left and mirrored for 'right'. All characters are original.
"""
import sys
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)), '..', '..'))
from px import Img, col, shade, mix

DIRECTIONS = ('down', 'left', 'right', 'up')
ANIMS = {'idle': 2, 'walk': 4, 'hammer': 4, 'read': 2, 'sit': 1, 'jump': 4, 'cheer': 2, 'wonder': 2}
OUT = col('#0d0b10')
EYE = col('#17131c')
SKIN = {'light': '#f3cfa9', 'tan': '#e2aa78', 'olive': '#c98f5e', 'brown': '#a56a40', 'dark': '#74482c'}
HAIR = {'black': '#1f1c22', 'dark_brown': '#4b2b1b', 'chestnut': '#7b4a27', 'brown': '#6a4226', 'red': '#c9431f',
        'blond': '#e6c35a', 'grey': '#a3a3a8', 'white': '#e6e6ea'}
NAMED = {'steel': '#aab2be', 'iron': '#5a606c', 'blood': '#a10203', 'denim': '#3d5390'}
HAIR_STYLES = ('bald', 'balding', 'buzz', 'short', 'parted', 'messy', 'spiky', 'bob', 'long', 'ponytail', 'braid', 'curly')
DEFAULTS = dict(skin='light', build='normal', hair_style='short', hair_color='brown', facial_hair='none', glasses='none',
                glasses_color='#20242c', eye_color=None, top='shirt', top_color='#93badf', detail_color='#d9b98a',
                bottom='trousers', bottom_color='#303f69', shoes_color='#4a3528', cape=None, hood=False, satchel=False, hat='none')
BUILD_W = {'slim': 10, 'normal': 12, 'broad': 14, 'stocky': 14}

CAST = {
    'edda': dict(skin='olive', hair_style='ponytail', hair_color='dark_brown', top='plate', top_color='steel', bottom='armor_legs', bottom_color='steel', shoes_color='iron', cape='blood'),
    'bruno': dict(skin='brown', build='broad', hair_style='bald', hair_color='black', facial_hair='full_beard', top='leather_apron', top_color='#7a5236', bottom_color='#4a4248', shoes_color='#3f2e26'),
    'mira': dict(skin='light', build='slim', hair_style='messy', hair_color='red', top='tunic', top_color='#4f7f47', bottom_color='#6b5236', shoes_color='#5c3f2b', cape='#3f6b3c', hood=True),
    'anselm': dict(skin='light', hair_style='balding', hair_color='grey', facial_hair='short_beard', glasses='round', glasses_color='#8a6a2e', top='robe', top_color='#6c4b90', bottom_color='#42434b'),
    'till': dict(skin='tan', hair_style='parted', hair_color='blond', top='tunic', top_color='#c9a878', bottom_color='#7c5437', shoes_color='#5c3f2b', satchel=True),
    'du': dict(skin='light', hair_style='short', hair_color='chestnut', top='shirt', top_color='#93badf', bottom_color='#303f69'),
    'vater': dict(skin='light', build='stocky', hair_style='short', hair_color='grey', facial_hair='moustache', glasses='rect', top='shirt', top_color='#4f7abb', bottom_color='#7a7c86', shoes_color='#3a3038'),
    'bruder': dict(skin='light', hair_style='messy', hair_color='dark_brown', facial_hair='stubble', top='hoodie', top_color='#c8161d', bottom_color='denim', shoes_color='#e8e4dc'),
}


def describe():
    return dict(skin=list(SKIN) + ['#rrggbb'], build=list(BUILD_W), hair_style=list(HAIR_STYLES), hair_color=list(HAIR) + ['#rrggbb'],
                facial_hair=['none', 'stubble', 'moustache', 'short_beard', 'full_beard'], glasses=['none', 'round', 'rect', 'sun'],
                top=['tshirt', 'shirt', 'hoodie', 'tunic', 'robe', 'plate', 'leather_apron', 'vest'], bottom=['trousers', 'shorts', 'skirt', 'armor_legs'],
                cape='colour or None', hood=[False, True], satchel=[False, True], hat=['none', 'cap', 'straw', 'helmet'], defaults=DEFAULTS)


class S:  # resolved spec
    def __init__(self, spec):
        d = dict(DEFAULTS); d.update(spec)
        self.__dict__.update(d)
        self.skin = col(SKIN.get(d['skin'], d['skin']))
        self.hair = col(HAIR.get(d['hair_color'], d['hair_color']))
        for k in ('top_color', 'bottom_color', 'shoes_color', 'detail_color', 'glasses_color'):
            setattr(self, k, col(NAMED.get(d[k], d[k])))
        self.cape = col(NAMED.get(d['cape'], d['cape'])) if d['cape'] else None
        self.w = BUILD_W.get(d['build'], 12)


# pose: body dy, head dx/dy, arms (l, r), legs, whole-figure lift, extras
def pose(anim, view, f):
    p = dict(by=0, hx=0, hy=0, arms=('down', 'down'), legs='stand', lift=0, blink=False, prop=None, swing=0)
    if anim == 'idle':
        p['by'] = f % 2
    elif anim == 'walk':
        p['legs'] = ('stand', 'l', 'stand', 'r')[f % 4]; p['by'] = -1 if f % 2 else 0; p['swing'] = (0, -2, 0, 2)[f % 4]
    elif anim == 'hammer':
        p['arms'] = ('down', ('up', 'up', 'fwd', 'fwd')[f % 4]); p['prop'] = ('hammer', f % 4); p['by'] = 1 if f % 4 == 2 else 0
    elif anim == 'read':
        p['arms'] = ('fwd', 'fwd'); p['prop'] = ('paper', 0); p['hy'] = 1; p['blink'] = f % 2 == 1
    elif anim == 'sit':
        p['legs'] = 'sit'; p['by'] = 4
    elif anim == 'jump':
        p['arms'] = ('down', 'down') if f % 4 == 0 else ('up', 'up'); p['lift'] = (0, 2, 2, 1)[f % 4]; p['by'] = 1 if f % 4 == 0 else 0
    elif anim == 'cheer':
        p['arms'] = ('up', 'up'); p['by'] = -(f % 2)
    elif anim == 'wonder':
        p['arms'] = ('down', 'head'); p['hx'] = 1 if f % 2 == 0 else 0; p['blink'] = f % 2 == 1
    return p


def render(spec, anim='idle', direction='down', frame=0):
    s = S(spec)
    view = 'side' if direction in ('left', 'right') else 'back' if direction == 'up' else 'front'
    p = pose(anim, view, frame)
    im = Img(32, 48)
    (_side if view == 'side' else _front)(im, s, p, back=(view == 'back'))
    im = im.outline(OUT)
    if direction == 'right':
        im = im.flip_h()
    if p['lift']:
        o = Img(32, 48); o.blit(im, 0, -p['lift']); im = o
    return im


def _legs(im, s, p, x0, x1, side=False):
    b, bd, sh = s.bottom_color, shade(s.bottom_color, .75), s.shoes_color
    if s.bottom == 'shorts':
        low = s.skin
    else:
        low = b
    if p['legs'] == 'sit':
        im.rect(x0 - 1, 41, x1 - x0 + 3, 3, b); im.rect(x0 - 1, 43, x1 - x0 + 3, 1, bd)
        im.rect(x0 - 3, 43, 5, 4, sh); im.rect(x1 - 1, 43, 5, 4, sh)
        return
    if side:
        spread = p['legs'] in ('l', 'r')
        if spread:
            im.rect(11, 38, 4, 5, low if p['legs'] == 'l' else bd); im.rect(9, 43, 6, 3, sh)
            im.rect(17, 38, 4, 5, bd if p['legs'] == 'l' else low); im.rect(17, 43, 5, 3, shade(sh, .8))
        else:
            im.rect(13, 38, 6, 6, low); im.rect(11, 44, 8, 3, sh)
        return
    for i, lx in enumerate((x0 + 1, x1 - 4)):
        up = 1 if p['legs'] == 'lr'[i:i + 1] and p['legs'] in ('l', 'r') else 0
        im.rect(lx, 38, 4, 6 - up, low if s.bottom != 'shorts' else s.skin)
        if s.bottom == 'shorts':
            im.rect(lx, 38, 4, 3, b)
        if s.bottom == 'armor_legs':
            im.rect(lx, 40, 2, 1, shade(b, 1.25)); im.rect(lx, 42, 4, 1, bd)
        im.rect(lx - 1 + i, 44 - up, 5, 3, sh)
    if s.bottom == 'skirt':
        im.rect(x0, 38, x1 - x0 + 1, 4, b); im.rect(x0, 41, x1 - x0 + 1, 1, bd)


def _arm(im, s, x, by, mode, bare_from):
    t, td, sk = s.top_color, shade(s.top_color, .75), s.skin

    def seg(y, h):  # upper part garment, lower part maybe bare
        for yy in range(y, y + h):
            im.rect(x, yy, 2, 1, sk if bare_from is not None and yy - (26 + by) >= bare_from else t)
    if mode == 'down':
        seg(26 + by, 9); im.rect(x, 35 + by, 2, 2, sk)
    elif mode == 'up':
        im.rect(x, 17 + by, 2, 10, t if bare_from is None else sk); im.rect(x, 25 + by, 2, 2, t); im.rect(x, 15 + by, 2, 2, sk)
    elif mode == 'fwd':
        seg(26 + by, 5); im.rect(x, 31 + by, 2, 2, sk)
    elif mode == 'head':
        im.rect(x, 15 + by, 2, 12, t if bare_from is None else sk); im.rect(x - 1, 12 + by, 3, 3, sk)


def _torso(im, s, x0, x1, by, back):
    t, td, tl, d = s.top_color, shade(s.top_color, .75), shade(s.top_color, 1.22), s.detail_color
    w = x1 - x0 + 1
    y0, bot = 25 + by, (44 if s.top == 'robe' else 41 if s.top == 'tunic' else 39)
    im.rect(x0, y0, w, bot - y0 + 1, t)
    im.rect(x1, y0 + 1, 1, bot - y0, td); im.rect(x0, bot, w, 1, td)
    if back:
        return
    c = 15
    if s.top == 'shirt':
        im.rect(c - 1, y0, 4, 1, tl); im.rect(c, y0 + 1, 2, 1, s.skin)
        for yy in range(y0 + 3, bot - 1, 3):
            im.rect(c + 1, yy, 1, 1, td)
    elif s.top == 'tshirt':
        im.rect(c, y0, 2, 1, s.skin)
    elif s.top == 'hoodie':
        im.rect(x0, y0, w, 2, td); im.rect(c - 1, y0 + 2, 1, 3, '#f2ece8'); im.rect(c + 2, y0 + 2, 1, 3, '#f2ece8')
        im.rect(x0 + 2, bot - 5, w - 4, 3, td)
    elif s.top == 'tunic':
        im.rect(x0, 35 + by, w, 1, '#3a2616'); im.rect(c, 35 + by, 2, 1, '#d9b98a'); im.rect(x0, bot - 1, w, 1, tl); im.rect(c, y0, 2, 2, s.skin)
    elif s.top == 'robe':
        im.rect(c, y0, 2, bot - y0 + 1, d); im.rect(x0, 34 + by, w, 1, shade(d, .8)); im.rect(x0, bot - 1, w, 1, d)
    elif s.top == 'plate':
        im.rect(x0 + 1, y0 + 1, 3, 2, '#eef1f6'); im.rect(x0, 31 + by, w, 1, td); im.rect(c, y0 + 1, 2, 5, td)
        im.rect(x0, 37 + by, w, 1, '#3a2616'); im.rect(c, 37 + by, 2, 1, '#d9b98a')
    elif s.top == 'leather_apron':
        u = shade(t, .62)
        im.rect(x0, y0, w, bot - y0 + 1, u); im.rect(x0 + 2, y0 + 2, w - 4, bot - y0 + 1, t); im.rect(x0 + 2, y0, 1, 2, t); im.rect(x1 - 2, y0, 1, 2, t)
        im.rect(x0 + 2, 34 + by, w - 4, 1, shade(t, .7)); im.rect(x0 + 3, y0 + 3, 2, 1, tl)
    elif s.top == 'vest':
        im.rect(c - 1, y0, 4, bot - y0, '#e8e0d0')


def _front(im, s, p, back=False):
    by, hx, hy = p['by'], p['hx'], p['by'] + p['hy']
    x0 = 16 - s.w // 2; x1 = x0 + s.w - 1
    h, hd = s.hair, shade(s.hair, .7)
    if s.cape:
        cd = shade(s.cape, .72)
        im.rect(x0 - 4, 26 + by, s.w + 8, 17 - by, s.cape)
        for xx in range(x0 - 3, x1 + 5, 4):
            im.rect(xx, 28 + by, 1, 14 - by, cd)
        im.rect(x0 - 4, 42, s.w + 8, 1, cd)
        if s.hood:
            im.rect(9, 22 + hy, 14, 5, s.cape); im.rect(9, 26 + hy, 14, 1, cd)
    if s.hair_style == 'long':
        im.rect(8, 20 + hy, 16, 13, h); im.rect(8, 32 + hy, 16, 1, hd)
    _legs(im, s, p, x0, x1)
    _torso(im, s, x0, x1, by, back)
    bare = 4 if s.top == 'tshirt' else 5 if s.top == 'leather_apron' else None
    al, ar = p['arms']
    for ax, mode, inner in ((x0 - 3, al, x0 - 1), (x1 + 2, ar, x1 + 1)):
        if mode in ('down', 'fwd'):
            im.rect(inner, 26 + by, 1, 9 if mode == 'down' else 5, OUT)
        _arm(im, s, ax, by, mode, bare)
    if s.top == 'plate':
        im.rect(x0 - 4, 25 + by, 4, 3, shade(s.top_color, 1.15)); im.rect(x1 + 1, 25 + by, 4, 3, shade(s.top_color, 1.15))
    if s.cape and back:
        cd = shade(s.cape, .72)
        im.rect(x0 - 3, 25 + by, s.w + 6, 18 - by, s.cape)
        for xx in range(x0 - 1, x1 + 3, 4):
            im.rect(xx, 27 + by, 1, 15 - by, cd)
    elif s.cape:
        im.rect(x0 - 1, 25 + by, s.w + 2, 1, s.cape); im.rect(15, 25 + by, 2, 2, '#e6cc9f')
    if s.satchel and not back:
        for i in range(s.w):
            im.rect(x0 + i, 26 + by + i * 10 // s.w, 1, 2, '#4a2f1a')
        im.rect(x1 - 1, 35 + by, 5, 5, '#8a5a2e'); im.rect(x1 - 1, 35 + by, 5, 1, '#4a2f1a'); im.rect(x1 + 1, 37 + by, 1, 1, '#e6cc9f')
    if p['prop'] and p['prop'][0] == 'paper':
        im.rect(11, 30 + by, 10, 6, '#e6d9b8'); im.rect(12, 32 + by, 7, 1, '#8a7650'); im.rect(12, 34 + by, 5, 1, '#8a7650')
        im.rect(10, 31 + by, 2, 2, s.skin); im.rect(20, 31 + by, 2, 2, s.skin)
    (_head_back if back else _head_front)(im, s, hx, hy, p['blink'])
    _hat(im, s, hx, hy)


def _head_front(im, s, hx, hy, blink):
    sk, skd, h, hd, hl = s.skin, shade(s.skin, .82), s.hair, shade(s.hair, .7), shade(s.hair, 1.3)
    R = lambda x, y, w, hh, c: im.rect(x + hx, y + hy, w, hh, c)
    st = s.hair_style
    bald = st in ('bald', 'balding')
    R(9, 13, 14, 9, sk); R(10, 22, 12, 1, sk); R(11, 23, 10, 1, skd)
    R(8, 17, 1, 3, sk); R(23, 17, 1, 3, sk)
    if bald:
        R(11, 6, 10, 1, sk); R(9, 7, 14, 6, sk); R(11, 8, 3, 1, shade(s.skin, 1.12))
    else:
        R(9, 13, 14, 1, skd)
    fh = s.facial_hair
    if fh == 'stubble':
        R(10, 20, 12, 3, mix(sk, h, .3)); R(11, 23, 10, 1, mix(skd, h, .35))
    elif fh == 'moustache':
        R(12, 20, 8, 1, h); R(12, 21, 2, 1, h); R(18, 21, 2, 1, h)
    elif fh == 'short_beard':
        R(9, 19, 2, 4, h); R(21, 19, 2, 4, h); R(10, 21, 12, 2, h); R(11, 23, 10, 2, hd); R(14, 20, 4, 1, h)
    elif fh == 'full_beard':
        R(9, 18, 14, 5, h); R(10, 23, 12, 3, h); R(11, 26, 10, 2, hd); R(12, 28, 8, 1, hd); R(14, 20, 4, 1, shade(s.skin, .7))
    if fh in ('none', 'stubble'):
        R(15, 21, 2, 1, shade(s.skin, .68))
    for ex in (11, 19):
        if blink:
            R(ex, 17, 2, 1, EYE)
        else:
            R(ex, 15, 2, 3, EYE); R(ex, 15, 1, 1, '#ffffff')
    g = s.glasses
    if g != 'none':
        gc = s.glasses_color
        for gx in (10, 18):
            if g == 'sun':
                R(gx, 14, 4, 5, '#17131c'); R(gx, 14, 1, 1, '#5a6070')
            else:
                R(gx + (g == 'round'), 14, 4 - 2 * (g == 'round'), 1, gc); R(gx + (g == 'round'), 18, 4 - 2 * (g == 'round'), 1, gc)
                R(gx, 15, 1, 3, gc); R(gx + 3, 15, 1, 3, gc)
        R(14, 15, 4, 1, gc); R(8, 15, 2, 1, gc); R(22, 15, 2, 1, gc)
    if st == 'bald':
        return
    if st == 'balding':
        R(7, 12, 2, 8, h); R(23, 12, 2, 8, h); R(7, 19, 2, 1, hd); R(23, 19, 2, 1, hd)
        return
    top = 6 if st == 'buzz' else 4
    R(11, top, 10, 1, h); R(9, top + 1, 14, 1, h); R(8, top + 2, 16, 11 - top, h)
    R(8, 13, 1, 4, h); R(23, 13, 1, 4, h); R(11, top + 2, 3, 1, hl); R(10, top + 3, 1, 1, hl)
    fr = {'short': ([9, 10, 11, 20, 21, 22], []), 'parted': (list(range(9, 16)) + [21, 22], [9, 10, 11, 12]),
          'messy': ([9, 10, 12, 13, 16, 17, 20, 21, 22], [9, 13, 17, 21]), 'spiky': ([9, 10, 12, 13, 16, 17, 20, 21, 22], [9, 13, 17, 21]),
          'bob': (list(range(9, 23)), [9, 10, 21, 22]), 'long': ([9, 10, 11, 20, 21, 22], [9, 22]),
          'ponytail': ([9, 10, 11, 12, 13, 21, 22], [9, 10]), 'braid': ([9, 10, 11, 12, 19, 20, 21, 22], [9, 22]),
          'curly': ([9, 11, 13, 15, 17, 19, 21, 22], [10, 14, 18, 22]), 'buzz': ([], [])}[st]
    for x in fr[0]:
        R(x, 13, 1, 1, h)
    for x in fr[1]:
        R(x, 14, 1, 1, hd)
    if st in ('messy', 'curly'):
        for x, y in ((10, 3), (14, 3), (15, 3), (19, 3), (14, 2), (7, 8), (24, 10), (7, 12), (24, 6)):
            R(x, y, 1, 1, h)
    if st == 'spiky':
        R(9, 2, 2, 2, h); R(13, 1, 3, 3, h); R(18, 2, 3, 2, h); R(22, 3, 1, 1, h); R(7, 7, 1, 2, h); R(24, 7, 1, 2, h); R(7, 11, 1, 1, h); R(24, 11, 1, 1, h)
    if st == 'curly':
        for x, y in ((7, 9), (7, 14), (24, 8), (24, 13), (12, 3), (17, 3), (21, 4), (9, 4)):
            R(x, y, 1, 2, h)
    if st == 'bob':
        R(7, 12, 2, 12, h); R(23, 12, 2, 12, h); R(7, 23, 2, 1, hd); R(23, 23, 2, 1, hd)
    if st == 'long':
        R(7, 12, 2, 20, h); R(23, 12, 2, 20, h)
    if st == 'ponytail':
        R(21, 3, 4, 3, h); R(21, 5, 4, 1, '#c8161d'); R(24, 6, 3, 11, h); R(25, 17, 2, 4, hd); R(24, 6, 1, 11, hd)
    if st == 'braid':
        for i in range(6):
            R(22, 20 + i * 2, 2, 2, h if i % 2 == 0 else hd)
        R(22, 32, 2, 1, '#c8161d')


def _head_back(im, s, hx, hy, blink):
    sk, skd, h, hd = s.skin, shade(s.skin, .82), s.hair, shade(s.hair, .7)
    R = lambda x, y, w, hh, c: im.rect(x + hx, y + hy, w, hh, c)
    st = s.hair_style
    R(11, 6, 10, 1, sk); R(9, 7, 14, 15, sk); R(10, 22, 12, 1, sk); R(12, 23, 8, 2, skd); R(8, 17, 1, 3, sk); R(23, 17, 1, 3, sk)
    if st == 'bald':
        return
    if st == 'balding':
        R(7, 13, 18, 8, h); R(9, 21, 14, 1, hd)
        return
    top = 6 if st == 'buzz' else 4
    bot = {'buzz': 19, 'bob': 24, 'long': 33}.get(st, 22)
    R(11, top, 10, 1, h); R(9, top + 1, 14, 1, h); R(8, top + 2, 16, bot - top - 2, h); R(9, bot, 14, 1, hd)
    for x in (11, 15, 19):
        R(x, top + 4, 1, bot - top - 6, hd)
    if st in ('messy', 'spiky', 'curly'):
        for x, y in ((10, 3), (14, 2), (15, 3), (19, 3), (7, 8), (24, 10), (7, 13), (24, 15)):
            R(x, y, 1, 2, h)
    if st == 'ponytail':
        R(14, 3, 4, 3, h); R(14, 6, 4, 1, '#c8161d'); R(14, 7, 4, 22, h); R(15, 29, 2, 3, hd); R(14, 7, 1, 22, hd)
    if st == 'braid':
        for i in range(8):
            R(15, 20 + i * 2, 2, 2, h if i % 2 == 0 else hd)


def _hat(im, s, hx, hy):
    R = lambda x, y, w, hh, c: im.rect(x + hx, y + hy, w, hh, c)
    if s.hat == 'helmet':
        R(10, 3, 12, 1, '#aab2be'); R(8, 4, 16, 8, '#aab2be'); R(8, 11, 16, 1, '#5a606c'); R(10, 5, 3, 1, '#eef1f6')
    elif s.hat == 'cap':
        R(9, 4, 14, 7, '#a10203'); R(8, 10, 18, 2, '#600507')
    elif s.hat == 'straw':
        R(10, 3, 12, 7, '#e6cc9f'); R(4, 9, 24, 2, '#c9ad7c'); R(10, 8, 12, 1, '#a10203')


def _side(im, s, p, back=False):
    by, hx, hy, sw = p['by'], -p['hx'], p['by'] + p['hy'], p['swing']
    w = max(7, s.w - 4)
    x0 = 16 - w // 2; x1 = x0 + w - 1
    sk, skd, h, hd, hl = s.skin, shade(s.skin, .82), s.hair, shade(s.hair, .7), shade(s.hair, 1.3)
    t = s.top_color
    R = lambda x, y, ww, hh, c: im.rect(x + hx, y + hy, ww, hh, c)
    st = s.hair_style
    if s.cape:
        cd = shade(s.cape, .72)
        im.rect(x1 - 1, 26 + by, 6, 17 - by, s.cape); im.rect(x1 + 4, 28 + by, 1, 15 - by, cd); im.rect(x1 + 1, 30 + by, 1, 12 - by, cd)
        if s.hood:
            im.rect(17, 21 + hy, 8, 6, s.cape)
    if st == 'long':
        R(17, 13, 8, 20, h)
    _legs(im, s, p, x0, x1, side=True)
    _torso(im, s, x0, x1, by, True)
    if s.top == 'leather_apron':
        im.rect(x0, 27 + by, 3, 13, t)
    if s.satchel:
        im.rect(x0 + 1, 35 + by, 5, 5, '#8a5a2e'); im.rect(x0 + 1, 35 + by, 5, 1, '#4a2f1a')
    # head
    R(8, 13, 10, 9, sk); R(9, 22, 9, 1, sk); R(10, 23, 8, 1, skd); R(7, 18, 1, 2, sk)
    R(16, 17, 2, 3, skd)
    if st in ('bald', 'balding'):
        R(10, 6, 11, 1, sk); R(8, 7, 15, 6, sk); R(17, 13, 6, 9, sk); R(18, 22, 4, 1, skd); R(10, 8, 3, 1, shade(s.skin, 1.12))
    else:
        R(8, 13, 9, 1, skd)
    fh = s.facial_hair
    if fh == 'stubble':
        R(8, 20, 8, 3, mix(sk, h, .3))
    elif fh == 'moustache':
        R(7, 20, 4, 1, h)
    elif fh == 'short_beard':
        R(8, 20, 9, 3, h); R(10, 23, 8, 2, hd)
    elif fh == 'full_beard':
        R(7, 19, 10, 5, h); R(8, 24, 9, 3, h); R(9, 27, 7, 2, hd)
    if p['blink']:
        R(10, 17, 2, 1, EYE)
    else:
        R(10, 15, 2, 3, EYE); R(10, 15, 1, 1, '#ffffff')
    if s.glasses != 'none':
        gc = s.glasses_color
        if s.glasses == 'sun':
            R(9, 14, 4, 5, '#17131c')
        else:
            R(9, 14, 4, 1, gc); R(9, 18, 4, 1, gc); R(9, 15, 1, 3, gc); R(12, 15, 1, 3, gc)
        R(13, 15, 4, 1, gc)
    if st == 'balding':
        R(17, 12, 8, 8, h); R(17, 19, 8, 1, hd)
    elif st != 'bald':
        top = 6 if st == 'buzz' else 4
        bot = {'buzz': 18, 'bob': 24, 'long': 22}.get(st, 22)
        R(10, top, 11, 1, h); R(8, top + 1, 15, 1, h); R(8, top + 2, 16, 11 - top, h); R(17, 13, 7, bot - 13, h); R(18, bot, 5, 1, hd)
        R(11, top + 2, 3, 1, hl)
        for x in ((8, 9, 10) if st != 'buzz' else ()):
            R(x, 13, 1, 1, h)
        if st in ('parted', 'ponytail', 'bob'):
            R(8, 14, 2, 1, hd)
        if st in ('messy', 'spiky', 'curly'):
            for x, y in ((10, 3), (14, 2), (18, 3), (24, 8), (24, 12), (25, 16), (7, 9)):
                R(x, y, 1, 2, h)
        if st == 'bob':
            R(13, 13, 3, 11, h)
        if st == 'ponytail':
            R(23, 4, 4, 3, h); R(23, 6, 4, 1, '#c8161d'); R(24, 7, 4, 11, h); R(25, 18, 3, 4, hd)
        if st == 'braid':
            for i in range(7):
                R(21, 20 + i * 2, 2, 2, h if i % 2 == 0 else hd)
    _hat(im, s, hx, hy)
    # arm (one, in the middle) and tools
    ax = 15 + sw
    mode = p['arms'][1]
    bare = s.top in ('tshirt', 'leather_apron')
    if p['prop'] and p['prop'][0] == 'hammer':
        f = p['prop'][1]
        if f in (0, 1):                                   # raised
            im.rect(ax, 18 + by, 2, 10, sk if bare else t); im.rect(ax, 16 + by, 2, 2, sk)
            hxp, hyp = (ax + 2, 9 + by) if f == 0 else (ax - 1, 8 + by)
            im.rect(ax, 10 + by, 1, 7, '#6b4a2e'); im.rect(hxp - 2, hyp, 5, 3, '#8a909c'); im.rect(hxp - 2, hyp, 5, 1, '#c3c9d4')
        else:                                             # struck forward
            im.rect(ax - 1, 26 + by, 2, 4, t); im.rect(ax - 6, 29 + by, 6, 2, sk if bare else t); im.rect(ax - 8, 29 + by, 2, 2, sk)
            im.rect(ax - 13, 30 + by, 6, 1, '#6b4a2e'); im.rect(ax - 15, 28 + by + (f == 2) * 2, 3, 5, '#8a909c'); im.rect(ax - 15, 28 + by + (f == 2) * 2, 3, 1, '#c3c9d4')
    elif p['prop'] and p['prop'][0] == 'paper':
        im.rect(ax - 1, 26 + by, 2, 5, t); im.rect(ax - 6, 30 + by, 6, 2, t); im.rect(ax - 8, 30 + by, 2, 2, sk)
        im.rect(ax - 11, 26 + by, 4, 7, '#e6d9b8'); im.rect(ax - 10, 28 + by, 2, 1, '#8a7650')
    elif mode in ('up', 'head'):
        im.rect(ax, 17 + by, 2, 10, sk if bare else t); im.rect(ax, 15 + by, 2, 2, sk)
    else:
        im.rect(ax - 1, 26 + by, 1, 9, OUT); im.rect(ax, 26 + by, 2, 9, t)
        if bare:
            im.rect(ax, 31 + by, 2, 4, sk)
        im.rect(ax, 35 + by, 2, 2, sk)
