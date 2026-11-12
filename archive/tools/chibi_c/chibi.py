#!/usr/bin/env python3
"""chibi_c: hybrid chibi generator for the Herdr top-down world (attempt "c").

Charm is hand-pixelled, the rest is code:

* maps.py holds text pixel maps for everything on the head: skull, eyes, mouths, hair styles, beards,
  glasses and hats, one map per view (down / left / up; right is the mirrored left view).
* this file draws the body with code on a small skeleton: torso profile per build, limbs as thick
  poly-lines, garments as feature lists (collar, belt, hem, apron ...), capes as cloth with folds.

Every frame is 32x48 RGBA with the feet centred on x=16 and the soles on row 46.

    import chibi
    img = chibi.render(chibi.CAST['mira'], 'walk', 'left', 2)
    img = chibi.render({'hair_style': 'curly', 'top': 'hoodie', 'top_color': '#c8161d'})
"""
import os
import sys

sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from px import Img, col, mix  # noqa: E402
import maps as M  # noqa: E402

W, H = 32, 48
OUT = col('#1a1620')

DIRECTIONS = ('down', 'left', 'right', 'up')
ANIMS = {'idle': 2, 'walk': 4, 'hammer': 4, 'read': 2, 'sit': 1, 'jump': 4, 'cheer': 2, 'wonder': 2}

# ----------------------------------------------------------------------------------------------
# colours
# ----------------------------------------------------------------------------------------------
SKINS = {
    'pale': '#f9e2d2', 'light': '#f4ceac', 'tan': '#e2b086', 'olive': '#cc9b6c',
    'bronze': '#b98455', 'brown': '#99673f', 'dark': '#70472c',
}
HAIRS = {
    'black': '#322d38', 'dark_brown': '#4e3528', 'brown': '#74502f', 'chestnut': '#8f5732',
    'auburn': '#8f3b26', 'red': '#bb482a', 'ginger': '#d47d33', 'blond': '#e5c067', 'sand': '#c9aa78',
    'grey': '#a0a0aa', 'white': '#e8e5de', 'blue': '#4a6fa8', 'pink': '#d27a9a', 'teal': '#3f8a86',
    'purple': '#7a5aa8',
}
COLORS = {
    'blood': '#a10203', 'red': '#c8161d', 'bone': '#eee8e6', 'moon': '#a2b0ce', 'parchment': '#d9b98a',
    'torch': '#ff9a2e', 'steel': '#aeb7c6', 'iron': '#737a86', 'leather': '#8d5c37', 'dark_leather': '#5c3f2b',
    'tan': '#c9a878', 'brown': '#7c5437', 'green': '#4f7f47', 'forest': '#37633d', 'navy': '#303f69',
    'blue': '#4f7abb', 'sky': '#93badf', 'purple': '#6c4b90', 'grey': '#8c8e98', 'charcoal': '#42434b',
    'black': '#2d2a32', 'white': '#f2efe9', 'yellow': '#e0b53c', 'orange': '#d9762b', 'pink': '#d98aa6',
    'teal': '#3f8a86', 'denim': '#4c6893', 'olive': '#7c7c41', 'wine': '#7c2b3b', 'straw': '#dcc070',
    'gold': '#e0b53c',
}


def _c(v, table=None):
    """Colour from a name (skin / hair / general table) or '#hex'."""
    if isinstance(v, str) and not v.startswith('#'):
        if table and v in table:
            return col(table[v])
        if v in COLORS:
            return col(COLORS[v])
        raise ValueError('unknown colour name: %r' % (v,))
    return col(v)


def _lum(c):
    return (0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]) / 255.0


def ramp(c):
    """(highlight, base, shadow, deep) for cloth, hair, leather: hue-shifted, not just darker."""
    c = col(c)
    l = _lum(c)
    return (mix(c, '#fff4d8', 0.20 + 0.18 * (1 - l)), c, mix(c, '#2a1f40', 0.30), mix(c, '#1e1632', 0.54))


def skin_ramp(c):
    c = col(c)
    return (mix(c, '#fff3e4', 0.34), c, mix(c, '#93404a', 0.27), mix(c, '#5c2738', 0.47))


def metal_ramp(c):
    c = col(c)
    return (mix(c, '#ffffff', 0.66), c, mix(c, '#3a3f5c', 0.44), mix(c, '#23243a', 0.70))


def hair_ramp(c):
    c = col(c)
    l = _lum(c)
    return (mix(c, '#fff2d4', 0.30 + 0.24 * (1 - l)), c, mix(c, '#2a1c3c', 0.36), mix(c, '#1b1230', 0.62))


def darker(r):
    """A ramp one step down (far limbs, inside of a cape)."""
    return (r[1], r[2], r[3], mix(r[3], OUT, 0.4))


LEATHER = ramp(COLORS['leather'])
DLEATHER = ramp(COLORS['dark_leather'])
STEEL = metal_ramp(COLORS['steel'])
GOLD = (col('#ffe9a0'), col('#e0b53c'), col('#a8782a'), col('#6e4a1e'))
WOOD = ramp('#8a6238')
PAPER = (col('#fff6df'), col('#ecd9b0'), col('#c9ad7e'), col('#96795a'))

# ----------------------------------------------------------------------------------------------
# spec
# ----------------------------------------------------------------------------------------------
BUILDS = {
    # tw torso half width (front), aw arm thickness, lw leg thickness, sw torso depth (side), neck half width
    'slim':   dict(tw=5, aw=2, lw=3, sw=7, neck=1, belly=0),
    'normal': dict(tw=5, aw=3, lw=4, sw=8, neck=2, belly=0),
    'broad':  dict(tw=6, aw=4, lw=4, sw=10, neck=2, belly=0),
    'stocky': dict(tw=6, aw=3, lw=4, sw=9, neck=2, belly=1),
}

# A garment is a list of features that the three body painters (front, back, side) understand.
#   sleeve  long | short | rolled | wide | none      hem     rows the garment hangs below the waist
#   neck    round | v | collar | hood | gorget       floor   True: the hem reaches the ankles (robe, dress)
#   belt / sash / placket / pocket / strings / open (shows `detail_color` shirt) / apron / metal /
#   pauldron / ridge / fauld / folds / trim
TOPS = {
    'tshirt':        dict(sleeve='short', neck='round'),
    'shirt':         dict(sleeve='long', neck='collar', placket=True, cuff=True),
    'hoodie':        dict(sleeve='long', neck='hood', pocket=True, strings=True, hem=1, cuff=True, hood=True),
    'tunic':         dict(sleeve='long', neck='v', belt=True, hem=3, trim=True, cuff=True),
    'robe':          dict(sleeve='wide', neck='wrap', sash=True, hem=8, floor=True, flare=1, folds=True, trim=True),
    'plate':         dict(sleeve='long', neck='gorget', metal=True, pauldron=True, ridge=True, fauld=True, hem=2),
    'leather_apron': dict(sleeve='rolled', neck='round', apron=True, hem=3),
    'vest':          dict(sleeve='long', neck='v', open=True, sleeve_detail=True, cuff=True),
    # extras beyond the brief
    'jacket':        dict(sleeve='long', neck='collar', open=True, hem=1, cuff=True),
    'dress':         dict(sleeve='short', neck='round', hem=6, flare=2, folds=True, sash=True),
    'tank':          dict(sleeve='none', neck='round'),
}
BOTTOMS = ('trousers', 'shorts', 'skirt', 'armor_legs')

FIELDS = {
    # name: (allowed, default, note)
    'skin':         (sorted(SKINS) + ['#hex'], 'light', 'skin tone'),
    'build':        (list(BUILDS), 'normal', 'body build (stocky is an extra: broad with a belly)'),
    'height':       (['short', 'normal', 'tall'], 'normal', 'one pixel shorter / taller legs'),
    'hair_style':   (None, 'short', 'hand-pixelled hair map (see maps.HAIR)'),
    'hair_color':   (sorted(HAIRS) + ['#hex'], 'brown', 'hair, brows and beard colour'),
    'facial_hair':  (['none', 'stubble', 'moustache', 'short_beard', 'full_beard'], 'none', ''),
    'glasses':      (['none', 'round', 'rect', 'sun'], 'none', ''),
    'glasses_color': (['#hex', 'any colour name'], '#3b3644', 'frame colour'),
    'eye_color':    (['#hex', 'any colour name'], '#5a3d2a', 'iris colour'),
    'eyes':         (['big', 'normal', 'small'], 'big', 'eye size: 3x4, 3x3 or 2x3 px'),
    'lashes':       ([True, False], False, 'long outer lashes'),
    'brows':        (['none', 'thin', 'thick'], 'thin', ''),
    'blush':        ([True, False], True, 'cheek blush'),
    'age':          (['young', 'adult', 'old'], 'adult', 'old adds lines under the eyes'),
    'top':          (list(TOPS), 'tshirt', 'upper garment'),
    'top_color':    (['#hex', 'any colour name'], '#8fb6e0', ''),
    'detail_color': (['#hex', 'any colour name', None], None, 'second garment colour: shirt under a vest or jacket, apron, sash, trim'),
    'bottom':       (list(BOTTOMS), 'trousers', ''),
    'bottom_color': (['#hex', 'any colour name'], '#303f69', ''),
    'shoes_color':  (['#hex', 'any colour name'], '#5c3f2b', ''),
    'cape':         (['#hex', 'any colour name', None], None, 'cape / cloak colour or None'),
    'hood':         ([True, False], False, 'a hood worn down on the shoulders (cape colour, else top colour)'),
    'satchel':      ([True, False], False, 'shoulder bag'),
    'hat':          (['none', 'cap', 'straw', 'helmet'], 'none', ''),
    'hat_color':    (['#hex', 'any colour name', None], None, 'None: a default per hat'),
    'accent':       (['#hex', 'any colour name'], '#c8161d', 'hair tie, hat band'),
}


def describe():
    """Every spec field with its allowed values and default."""
    out = {}
    for k, (allowed, default, note) in FIELDS.items():
        if k == 'hair_style':
            allowed = list(M.HAIR)
        out[k] = {'allowed': allowed, 'default': default, 'note': note}
    out['_colors'] = {'skin': sorted(SKINS), 'hair': sorted(HAIRS), 'general': sorted(COLORS)}
    out['_anims'] = dict(ANIMS)
    out['_directions'] = list(DIRECTIONS)
    return out


def normalize(spec):
    if isinstance(spec, str):
        spec = CAST[spec]
    s = {k: v[1] for k, v in FIELDS.items()}
    for k, v in spec.items():
        if k not in FIELDS:
            raise KeyError('unknown spec field %r (see describe())' % k)
        s[k] = v
    if s['hair_style'] not in M.HAIR:
        raise ValueError('unknown hair_style %r' % s['hair_style'])
    for k, table in (('build', BUILDS), ('top', TOPS)):
        if s[k] not in table:
            raise ValueError('unknown %s %r' % (k, s[k]))
    if s['bottom'] not in BOTTOMS:
        raise ValueError('unknown bottom %r' % s['bottom'])
    return s


CAST = {
    'edda': dict(skin='olive', build='normal', hair_style='ponytail', hair_color='dark_brown', lashes=True,
                 eye_color='#6b4a2a', top='plate', top_color='steel', bottom='armor_legs', bottom_color='steel',
                 shoes_color='iron', cape='blood', accent='#c8161d'),
    'bruno': dict(skin='brown', build='broad', hair_style='bald', hair_color='black', facial_hair='full_beard',
                  brows='thick', eyes='normal', blush=False, eye_color='#3a2a20', top='leather_apron',
                  top_color='#7a5236', detail_color='#9a6a3e', bottom='trousers', bottom_color='#4a4248',
                  shoes_color='#3f2e26'),
    'mira': dict(skin='light', build='slim', hair_style='messy', hair_color='red', lashes=True,
                 eye_color='#3f8a5a', top='tunic', top_color='#4f7f47', bottom='trousers', bottom_color='#6b5236',
                 shoes_color='#5c3f2b', cape='#3f6b3c', hood=True),
    'anselm': dict(skin='light', build='normal', hair_style='balding', hair_color='grey', facial_hair='short_beard',
                   glasses='round', glasses_color='#8a6a2e', eyes='normal', age='old', blush=False,
                   eye_color='#4a5a7a', top='robe', top_color='#6c4b90', detail_color='#d9b98a',
                   bottom='trousers', bottom_color='#42434b', shoes_color='#4a3528'),
    'till': dict(skin='tan', build='normal', hair_style='parted', hair_color='blond', age='young',
                 eye_color='#4a78a8', top='tunic', top_color='#c9a878', bottom='trousers', bottom_color='#7c5437',
                 shoes_color='#5c3f2b', satchel=True),
    'du': dict(skin='light', build='normal', hair_style='short', hair_color='chestnut', eye_color='#4a6a8a',
               top='shirt', top_color='#93badf', bottom='trousers', bottom_color='#303f69', shoes_color='#4a3528'),
    'vater': dict(skin='light', build='stocky', hair_style='short', hair_color='grey', facial_hair='moustache',
                  glasses='rect', eyes='normal', age='old', blush=False, eye_color='#5a6a7a', top='shirt',
                  top_color='#4f7abb', bottom='trousers', bottom_color='#7a7c86', shoes_color='#3a3038'),
    'bruder': dict(skin='light', build='normal', hair_style='messy', hair_color='dark_brown',
                   facial_hair='stubble', eye_color='#5a4a3a', top='hoodie', top_color='#c8161d',
                   bottom='trousers', bottom_color='denim', shoes_color='#e8e4dc'),
}


# ----------------------------------------------------------------------------------------------
# drawing helpers
# ----------------------------------------------------------------------------------------------
def add(dst, lay, ring=(0.26, 0.52)):
    """Composite a part over what is there. `ring` darkens the pixels just outside the part (weaker on
    the lit top-left side, stronger on the bottom-right) so stacked parts get a soft inner outline."""
    if ring:
        a, b = ring
        lp, dp = lay.p, dst.p
        for y in range(H):
            for x in range(W):
                i = y * W + x
                if lp[i][3] or not dp[i][3]:
                    continue
                if (x > 0 and lp[i - 1][3]) or (y > 0 and lp[i - W][3]):
                    dp[i] = mix(dp[i], OUT, b)
                elif (x < W - 1 and lp[i + 1][3]) or (y < H - 1 and lp[i + W][3]):
                    dp[i] = mix(dp[i], OUT, a)
    dst.blit(lay, 0, 0)


def fill(lay, rows, r, top_hi=True):
    """Fill {y: (x0, x1)} with ramp r: lit left / top edge, shaded right / bottom edge."""
    for y, (a, b) in rows.items():
        up, dn = rows.get(y - 1), rows.get(y + 1)
        for x in range(a, b + 1):
            t = 1
            if x == a or (top_hi and (up is None or not up[0] <= x <= up[1])):
                t = 0
            if x == b or dn is None or not dn[0] <= x <= dn[1]:
                t = 2
            lay.set(x, y, r[t])


def limb(lay, pts, w, color_at):
    """Thick poly-line. pts are the top-left corners of w x w stamps; color_at(d, total) -> ramp for the
    stamp index d along the line. Shaded like a little cylinder. Returns the last stamp index."""
    cells = {}
    d = 0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for k in range(n + 1):
            bx = x0 + int(round((x1 - x0) * k / float(n)))
            by = y0 + int(round((y1 - y0) * k / float(n)))
            for yy in range(by, by + w):
                for xx in range(bx, bx + w):
                    cells.setdefault((xx, yy), d + k)
        d += n
    for (x, y), dd in cells.items():
        r = color_at(dd, d)
        t = 1
        if w > 2 and ((x - 1, y) not in cells or (x, y - 1) not in cells):
            t = 0
        if (x + 1, y) not in cells or (x, y + 1) not in cells:
            t = 2
        lay.set(x, y, r[t])
    return d


def stamp(lay, m, pal, dx=0, dy=0, tilt=0, clip=None):
    """Draw a text pixel map (y0, rows). Rows above the jaw shift by `tilt` (head tilt)."""
    y0, rows = m
    for r, line in enumerate(rows):
        y = y0 + r
        sx = tilt if y <= 19 else 0
        for c, ch in enumerate(line):
            if ch == '.':
                continue
            if clip and not clip(c, y):
                continue
            v = pal[ch]
            if v[3] == 255:
                lay.set(M.X0 + c + dx + sx, y + dy, v)
            else:
                lay.put(M.X0 + c + dx + sx, y + dy, v)


# ----------------------------------------------------------------------------------------------
# geometry / context of one render
# ----------------------------------------------------------------------------------------------
class G(object):
    def __init__(self, spec, pose, d):
        self.spec, self.pose, self.d = spec, pose, d
        b = BUILDS[spec['build']]
        self.tw, self.aw, self.lw, self.sw, self.nk, self.belly = b['tw'], b['aw'], b['lw'], b['sw'], b['neck'], b['belly']
        hg = {'short': -1, 'normal': 0, 'tall': 1}[spec['height']]
        self.oy = -pose['lift']                      # whole figure (jump)
        self.by = self.oy + pose['dy'] - hg          # torso, arms, head
        self.T, self.B = 26 + self.by, 35 + self.by  # torso rows
        self.hx = pose['head'][0]
        self.hy = self.by + pose['head'][1]
        self.tilt = pose['tilt']
        self.top = TOPS[spec['top']]
        self.r_skin = skin_ramp(_c(spec['skin'], SKINS))
        self.r_hair = hair_ramp(_c(spec['hair_color'], HAIRS))
        tc = _c(spec['top_color'])
        self.r_top = metal_ramp(tc) if self.top.get('metal') else ramp(tc)
        dc = spec['detail_color']
        if dc is None:
            dc = COLORS['leather'] if self.top.get('apron') else COLORS['bone'] if self.top.get('open') else mix(tc, '#f2e2b0', 0.55)
        self.r_detail = ramp(_c(dc))
        bc = _c(spec['bottom_color'])
        self.r_bottom = metal_ramp(bc) if spec['bottom'] == 'armor_legs' else ramp(bc)
        self.r_shoes = ramp(_c(spec['shoes_color']))
        self.r_cape = ramp(_c(spec['cape'])) if spec['cape'] else None
        self.has_hood = bool(spec['hood'] or self.top.get('hood'))
        self.r_hood = self.r_cape if (spec['hood'] and self.r_cape) else self.r_top
        self.pal = head_palette(self)


def head_palette(g):
    sp = g.spec
    sk, hr = g.r_skin, g.r_hair
    eye = _c(sp['eye_color'])
    fr = _c(sp['glasses_color'])
    hat = sp['hat_color'] or {'cap': '#3f5f8a', 'straw': COLORS['straw'], 'helmet': COLORS['steel']}.get(sp['hat'], '#888888')
    hat_r = metal_ramp(_c(hat)) if sp['hat'] == 'helmet' else ramp(_c(hat))
    acc = ramp(_c(sp['accent']))
    brow = mix(hr[2], OUT, 0.25) if _lum(hr[1]) > 0.45 else hr[2]
    return {
        'S': sk[0], 's': sk[1], 't': sk[2], 'T': sk[3], 'e': sk[2],
        'H': hr[0], 'h': hr[1], 'd': hr[2], 'D': hr[3],
        'B': brow,
        'k': mix(eye, OUT, 0.86), 'K': OUT, 'w': col('#ffffff'),
        'p': mix(eye, OUT, 0.74), 'i': mix(eye, OUT, 0.10), 'j': mix(eye, '#ffffff', 0.34),
        'b': mix(sk[1], '#e9566e', 0.30),
        'u': mix(sk[2], hr[2], 0.38), 'U': mix(sk[1], hr[2], 0.22),
        'm': mix(sk[3], '#7a2630', 0.55), 'q': col('#c0505a'), 'v': mix(sk[1], sk[2], 0.7),
        'r': acc[1], 'R': acc[2],
        'f': fr, 'F': mix(fr, '#ffffff', 0.35), 'l': (255, 255, 255, 46), 'L': (255, 255, 255, 170),
        'z': mix(fr, OUT, 0.55), 'Z': mix(fr, '#9ab0d0', 0.45),
        'A': hat_r[0], 'a': hat_r[1], 'c': hat_r[2], 'C': hat_r[3],
        'G': STEEL[0], 'g': STEEL[1], 'x': STEEL[2], 'X': STEEL[3],
        'o': GOLD[1], 'O': GOLD[2],
    }


# ----------------------------------------------------------------------------------------------
# head (hand-pixelled maps)
# ----------------------------------------------------------------------------------------------
def _hp(lay, g, c, y, v):
    """Set one head pixel given in map coordinates (column, frame row at rest)."""
    sx = g.tilt if y <= 19 else 0
    x = M.X0 + c + g.hx + sx
    if v[3] == 255:
        lay.set(x, y + g.hy, v)
    else:
        lay.put(x, y + g.hy, v)


def _small(lay, g, rows, c0, y0):
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch != '.':
                _hp(lay, g, c0 + c, y0 + r, g.pal[ch])


def face(lay, g, view):
    sp, p, pal = g.spec, g.pose, g.pal
    size = sp['eyes']
    if sp['glasses'] in ('rect', 'sun') and size == 'big':
        size = 'normal'
    state = p['eyes']
    eye = M.EYES[size].get(state) or M.EYES[size]['open']
    brow_dy = p['brow']
    if view == 'down':
        off = 1 if size == 'small' else 0
        _small(lay, g, eye, 6, 14)
        _small(lay, g, eye, 15 + off, 14)
        if sp['lashes'] and state in ('open', 'wide', 'down', 'up'):
            ly = 15 if state == 'down' else 14
            for c in (5, 18):
                _hp(lay, g, c, ly, pal['k'])
                _hp(lay, g, c, ly + 1, pal['k'])
        if sp['brows'] != 'none':
            b = pal['B']
            thick = sp['brows'] == 'thick'
            for c in ((5, 6, 7, 8) if thick else (6, 7, 8)):
                _hp(lay, g, c, 12 + brow_dy, b)
            dy2 = brow_dy if p['brow2'] is None else p['brow2']
            for c in ((15, 16, 17, 18) if thick else (15, 16, 17)):
                _hp(lay, g, c, 12 + dy2, b)
            if thick:
                _hp(lay, g, 8, 13 + brow_dy, b)
                _hp(lay, g, 15, 13 + dy2, b)
        if sp['blush']:
            for c in (4, 5, 18, 19):
                _hp(lay, g, c, 19, pal['b'])
        if sp['age'] == 'old':
            for c in (6, 7, 16, 17):
                _hp(lay, g, c, 19, pal['v'])
        my = 22 if sp['facial_hair'] == 'moustache' else 21
        _small(lay, g, M.MOUTHS[p['mouth']], 10, my - 1)
    else:  # left
        e2 = [r[:2] for r in eye]
        _small(lay, g, e2, 5, 14)
        if sp['lashes'] and state in ('open', 'wide', 'down'):
            _hp(lay, g, 7, 15 if state == 'down' else 14, pal['k'])
        if sp['brows'] != 'none':
            for c in ((4, 5, 6, 7) if sp['brows'] == 'thick' else (4, 5, 6)):
                _hp(lay, g, c, 12 + brow_dy, pal['B'])
        if sp['blush']:
            for c in (6, 7):
                _hp(lay, g, c, 19, pal['b'])
        if sp['age'] == 'old':
            for c in (5, 6):
                _hp(lay, g, c, 19, pal['t'])
        my = 22 if sp['facial_hair'] == 'moustache' else 21
        _hp(lay, g, 3, my, pal['m'])
        _hp(lay, g, 4, my, pal['m'])
        if p['mouth'] in ('open', 'o', 'grin'):
            _hp(lay, g, 3, my + 1, pal['q'])
            _hp(lay, g, 4, my + 1, pal['m'])


def head_layers(g, view):
    """-> (back layer or None, head layer). view: down | left | up."""
    sp, pal = g.spec, g.pal
    hx, hy, tilt = g.hx, g.hy, g.tilt
    lay = Img(W, H)
    stamp(lay, M.HEAD[view], pal, hx, hy, tilt)
    if view != 'up':
        face(lay, g, view)
        fh = M.BEARDS.get(sp['facial_hair'], {}).get(view)
        if fh:
            stamp(lay, fh, pal, hx, hy, tilt)
        gl = M.GLASSES.get(sp['glasses'], {}).get(view)
        if gl:
            stamp(lay, gl, pal, hx, hy, tilt)
    hat = M.HATS.get(sp['hat'], {}).get(view)
    clip = None
    if hat:
        cy = hat['clip']
        clip = lambda c, y: y >= cy  # noqa: E731
    style = M.HAIR[sp['hair_style']].get(view, {})
    back = None
    if style.get('back'):
        back = Img(W, H)
        stamp(back, style['back'], pal, hx, hy, tilt, clip)
    if style.get('front'):
        hl = Img(W, H)
        stamp(hl, style['front'], pal, hx, hy, tilt, clip)
        # hair casts a soft shadow on the skin right below it
        skin = (pal['s'], pal['S'])
        for y in range(H - 1):
            for x in range(W):
                if hl.p[y * W + x][3] and not hl.p[(y + 1) * W + x][3] and lay.p[(y + 1) * W + x] in skin:
                    lay.p[(y + 1) * W + x] = pal['t']
        lay.blit(hl, 0, 0)
    if hat:
        hl = Img(W, H)
        stamp(hl, hat['map'], pal, hx, hy, tilt)
        if view != 'up':
            skin = (pal['s'], pal['S'])
            for y in range(H - 1):
                for x in range(W):
                    if hl.p[y * W + x][3] and not hl.p[(y + 1) * W + x][3] and lay.p[(y + 1) * W + x] in skin:
                        lay.p[(y + 1) * W + x] = pal['t']
        add(lay, hl, ring=(0.2, 0.45))
    return back, lay


# ----------------------------------------------------------------------------------------------
# body: front and back view
# ----------------------------------------------------------------------------------------------
def _hem_end(g):
    top = g.top
    hem = top.get('hem', 0)
    if g.pose['sit']:
        return g.B + min(hem, 1)
    if top.get('floor'):
        return 43 + g.oy
    return min(g.B + hem, 43 + g.oy)


def torso_front(g, back=False):
    lay = Img(W, H)
    top, r, sk, rd = g.top, g.r_top, g.r_skin, g.r_detail
    L, R, T, B = 16 - g.tw, 15 + g.tw, g.T, g.B
    rows = {}
    for y in range(T, B + 1):
        ins = 1 if y == T else 0
        if g.belly and y == T + 1:
            ins = 1
        if g.belly and y == T:
            ins = 2
        rows[y] = (L + ins, R - ins)
    he = _hem_end(g)
    n = max(1, he - B)
    for y in range(B + 1, he + 1):
        fl = int(round(top.get('flare', 0) * (y - B) / float(n)))
        rows[y] = (L - fl, R + fl)
    fill(lay, rows, r)

    def P(x, y, c):
        a = rows.get(y)
        if a and a[0] <= x <= a[1]:
            lay.set(x, y, c)

    # neck
    for x in range(16 - g.nk, 16 + g.nk):
        lay.set(x, T - 1, sk[2] if not back else sk[1])

    if top.get('metal'):
        for y in range(T + 1, B - 1):                # breastplate: lit upper left, centre ridge
            for x in range(L + 1, R):
                P(x, y, r[1])
        for x in range(L + 1, L + 4):
            P(x, T + 1, r[0])
        P(L + 1, T + 2, r[0]); P(L + 2, T + 2, r[0])
        if not back:
            for y in range(T + 1, B - 2):
                P(15, y, r[0]); P(16, y, r[2])
            for x in range(L + 1, R):
                if x not in (15, 16):
                    P(x, T + 5, r[2])
            P(L + 1, T + 4, r[2]); P(R - 1, T + 4, r[2])
        else:
            for y in range(T + 1, B - 2):
                P(15, y, r[2]); P(16, y, r[2])
            for x in (12, 13, 18, 19):
                P(x, T + 3, r[2])
        for x in range(L, R + 1):                    # waist + fauld plates
            P(x, B - 2, r[3])
        for y in range(B - 1, he + 1):
            for x in range(L, R + 1):
                k = (y - (B - 1)) % 2
                P(x, y, r[0] if (k == 0 and x < 16) else r[1] if k == 0 else r[2])
        for y in range(B - 1, he + 1):
            P(15, y, r[3]) if not back else None
        if not back:
            for x in range(13, 19):                  # gorget
                lay.set(x, T - 1, r[2])
                P(x, T, r[1])
            lay.set(13, T - 1, r[0]); lay.set(14, T - 1, r[0])
            P(13, T, r[0])
    else:
        neck = top.get('neck')
        if not back:
            if neck == 'round':
                P(15, T, sk[2]); P(16, T, sk[2])
            elif neck == 'v':
                for x in (14, 15, 16, 17):
                    P(x, T, sk[1] if x in (15, 16) else sk[2])
                P(15, T + 1, sk[2]); P(16, T + 1, sk[2])
                P(13, T, r[2]); P(18, T, r[2]); P(14, T + 1, r[2]); P(17, T + 1, r[2])
            elif neck == 'wrap':
                P(15, T, sk[2]); P(16, T, sk[2]); P(14, T, rd[1]); P(17, T, rd[1])
                P(15, T + 1, rd[1]); P(16, T + 1, sk[2]); P(17, T + 1, rd[1])
                P(16, T + 2, rd[1]); P(15, T + 2, rd[2])
                for k in range(3, 6):
                    P(15, T + k, r[2])
            elif neck == 'collar':
                P(15, T, sk[2]); P(16, T, sk[2])
                for x in (13, 14, 17, 18):
                    P(x, T, r[0])
                P(14, T + 1, r[0]); P(17, T + 1, r[0]); P(13, T + 1, r[2]); P(18, T + 1, r[2])
            elif neck == 'hood':
                P(15, T, sk[2]); P(16, T, sk[2])
        if top.get('open'):                          # vest / jacket: shirt shows in the middle
            if not back:
                for y in range(T, B + 1):
                    for x in (14, 15, 16, 17):
                        P(x, y, rd[1])
                    P(13, y, r[2]); P(18, y, r[2])
                    P(16, y, rd[2]) if y > T + 1 else None
                P(15, T, sk[2]); P(16, T, sk[2]); P(15, T + 1, sk[2]); P(14, T, rd[0]); P(17, T, rd[0])
                for y in (T + 3, T + 5, T + 7):
                    P(16, y, rd[0])
                P(14, B, r[1]); P(17, B, r[1])
            else:
                for y in range(T + 2, B):
                    P(16, y, r[2])
        if top.get('placket') and not back:
            for y in range(T + 1, B + 1):
                P(16, y, r[2])
            for y in (T + 3, T + 5, T + 7):
                P(16, y, r[0])
        if top.get('strings') and not back:
            bone = col('#eee8e6')
            for y in (T + 1, T + 2, T + 3):
                P(14, y, bone); P(17, y, bone)
            P(14, T + 4, mix(bone, OUT, 0.35)); P(17, T + 4, mix(bone, OUT, 0.35))
        if top.get('pocket') and not back:
            for x in range(13, 19):
                P(x, B - 3, r[2])
            P(12, B - 2, r[2]); P(19, B - 2, r[2]); P(12, B - 1, r[2]); P(19, B - 1, r[2])
            for x in range(13, 19):
                P(x, B - 2, r[0]) if x in (13, 14) else None
        if top.get('hem') == 1:                      # ribbed hem
            for x in range(L, R + 1):
                P(x, he, r[3] if x % 2 else r[2])
        if top.get('belt'):
            bl = DLEATHER
            for x in range(L, R + 1):
                P(x, B - 1, bl[0] if x == L else bl[2] if x == R else bl[1])
                P(x, B, r[2])
            if not back:
                P(15, B - 1, GOLD[1]); P(16, B - 1, GOLD[2])
        if top.get('sash'):
            for x in range(rows[B - 1][0], rows[B - 1][1] + 1):
                P(x, B - 1, rd[0] if x < 13 else rd[1] if x < R else rd[2])
                P(x, B, r[2])
            if not back:
                P(13, B, rd[1]); P(13, B + 1, rd[1]); P(13, B + 2, rd[2]); P(12, B - 1, rd[2]); P(14, B - 1, rd[2])
        if top.get('folds') and he > B + 2:
            for y in range(B + 2, he + 1):
                a, b = rows[y]
                P(a + 2, y, r[0] if y < he else r[2]); P(a + 3, y, r[2])
                P(b - 3, y, r[2]); P(b - 2, y, r[3] if y > B + 3 else r[2])
                if not back and y > B + 2:
                    P(16, y, r[2])
        if top.get('trim') and he > B:
            a, b = rows[he]
            for x in range(a, b + 1):
                P(x, he, rd[1] if x < b - 1 else rd[2])
        if top.get('apron'):
            la = g.r_detail
            if not back:
                for y in range(T + 1, he + 1):
                    a, b = rows[y]
                    if y < T + 5:
                        a, b = 13, 18
                    for x in range(a, b + 1):
                        t = 0 if (x == a or y == T + 1) else 2 if (x == b or y == he) else 1
                        P(x, y, la[t])
                P(13, T, la[1]); P(18, T, la[2])       # straps
                a, b = rows[T + 5]
                for x in range(a, b + 1):
                    P(x, T + 5, la[3] if x not in (a,) else la[2])   # waist tie
                for x in (14, 15, 16, 17):                             # pocket stitch
                    P(x, B, la[2])
                P(14, B + 1, la[2]); P(17, B + 1, la[2])
            else:
                for k in range(6):                                     # crossed straps
                    P(13 + k, T + k, la[1]); P(18 - k, T + k, la[2])
                a, b = rows[T + 5]
                for x in range(a, b + 1):
                    P(x, T + 5, la[1] if x < b else la[2])
                P(15, T + 6, la[1]); P(16, T + 6, la[2]); P(14, T + 7, la[1]); P(17, T + 7, la[2])
    # the head overhangs the chest: one soft shadow row
    for x in range(L + 1, R):
        c = lay.get(x, T)
        if c[3]:
            lay.set(x, T, mix(c, OUT, 0.16))
    return lay


def legs_front(g, back=False):
    lay = Img(W, H)
    p, lw = g.pose, g.lw
    kind = g.spec['bottom']
    rb, rs, sk = g.r_bottom, g.r_shoes, g.r_skin
    hip = g.B + 1
    if p['sit']:
        # knees towards the viewer: short thigh blocks in front of the torso, feet turned out
        for i, sgn in enumerate((-1, 1)):
            x0 = (14 - lw) if sgn < 0 else 17
            for y in range(40 + g.oy, 44 + g.oy):
                for x in range(x0, x0 + lw + 1):
                    r = rb if kind in ('trousers', 'armor_legs') or y < 42 + g.oy else sk
                    if kind == 'skirt':
                        r = sk
                    t = 0 if (y == 40 + g.oy or x == x0) else 2 if (x == x0 + lw or y == 43 + g.oy) else 1
                    lay.set(x, y, r[t])
            sx0 = x0 - (1 if sgn < 0 else -1)
            for y in range(44 + g.oy, 47 + g.oy):
                for x in range(sx0, sx0 + lw + 1):
                    t = 0 if y == 44 + g.oy and x < sx0 + 2 else 2 if (y == 46 + g.oy or x == sx0 + lw) else 1
                    lay.set(x, y, rs[t])
        return lay
    for i, sgn in enumerate((-1, 1)):
        dx, lift = p['legs'][i]
        x0 = (15 - lw + dx) if sgn < 0 else (17 + dx)
        foot = 43 + g.oy - lift
        for y in range(hip, foot + 1):
            for x in range(x0, x0 + lw):
                t = 1
                if x == x0 and sgn < 0:
                    t = 0
                if x == x0 + lw - 1:
                    t = 2
                r = rb
                if kind == 'shorts' and y > hip + 2:
                    r = sk
                if kind == 'skirt' and y > hip + 1:
                    r = sk
                lay.set(x, y, r[t])
            if kind == 'armor_legs':
                k = y - hip
                if k == 3:
                    for x in range(x0, x0 + lw):
                        lay.set(x, y, rb[0] if x < x0 + lw - 1 else rb[1])
                elif k == 4:
                    for x in range(x0, x0 + lw):
                        lay.set(x, y, rb[3])
                elif k > 4:
                    lay.set(x0, y, rb[0] if sgn < 0 else rb[1])
                    lay.set(x0 + 1, y, rb[0])
            if kind == 'shorts' and y == hip + 2:
                for x in range(x0, x0 + lw):
                    lay.set(x, y, rb[2])
        # shoe
        a = x0 - (1 if sgn < 0 else 0)
        b = x0 + lw - 1 + (1 if sgn > 0 else 0)
        for k in range(3):
            y = foot + 1 + k
            xa, xb = (x0, x0 + lw - 1) if k == 0 else (a, b)
            for x in range(xa, xb + 1):
                t = 1
                if k == 0 or (k == 1 and x == xa):
                    t = 0
                if k == 2 or x == xb:
                    t = 2
                lay.set(x, y, rs[t])
            if k == 2 and lift:
                for x in range(xa, xb + 1):
                    lay.set(x, y, rs[3])
    # pelvis
    for y in range(hip, min(hip + 2, 44 + g.oy)):
        for x in range(15 - lw, 17 + lw):
            t = 0 if x == 15 - lw else 2 if x == 16 + lw else 1
            lay.set(x, y, rb[t])
    if hip + 2 <= 43 + g.oy and kind not in ('skirt',):
        lay.set(15, hip + 1, rb[2]); lay.set(16, hip + 1, rb[2])
    return lay


def skirt_front(g):
    lay = Img(W, H)
    r = g.r_bottom
    hip = g.B + 1
    rows = {}
    for k in range(5):
        y = hip - 1 + k
        fl = (k + 1) // 2
        rows[y] = (15 - g.lw - fl, 16 + g.lw + fl)
    fill(lay, rows, r)
    ys = sorted(rows)
    for y in ys[1:]:
        a, b = rows[y]
        lay.set(a + 2, y, r[2]); lay.set(b - 2, y, r[2]); lay.set(15, y, r[2])
        lay.set(a + 3, y, r[0])
    return lay


def sleeve_fn(g, w, far=False):
    """-> color_at(d, total) for an arm."""
    top = g.top
    kind = top.get('sleeve', 'long')
    r = g.r_detail if top.get('sleeve_detail') else g.r_top
    sk = g.r_skin
    hand = sk
    if top.get('metal'):
        hand = (r[1], r[2], r[3], r[3])
    if far:
        r, sk, hand = darker(r), darker(sk), darker(hand)

    def f(d, total):
        if d >= total - 1:
            return hand
        if kind == 'long' or kind == 'wide':
            if top.get('cuff') and d == total - 2:
                return darker(r)
            if top.get('metal') and d in (2, total - 3):
                return darker(r)
            return r
        if kind == 'short':
            return r if d <= 1 else sk
        if kind == 'rolled':
            if d == 3:
                return (r[0], r[0], r[1], r[2])
            return r if d < 3 else sk
        return sk
    return f


def arm_front(g, i, lay):
    sgn = -1 if i == 0 else 1
    w = g.aw
    x0 = (16 - g.tw - w) if i == 0 else (16 + g.tw)
    y0 = g.T + 1
    pts = g.pose['arms'][i] or [(0, 10 - w)]
    path = [(x0, y0)] + [(x0 + sgn * dx, y0 + dy) for dx, dy in pts]
    limb(lay, path, w, sleeve_fn(g, w))
    if g.top.get('sleeve') == 'wide' and len(pts) == 1 and pts[0][0] == 0:
        r = g.r_top
        for y in range(y0 + 4, y0 + 9):              # bell sleeve
            x = x0 - 1 if i == 0 else x0 + w
            lay.set(x, y, r[0] if i == 0 else r[2])
        for x in range(x0 - (1 if i == 0 else 0), x0 + w + (1 if i == 1 else 0)):
            lay.set(x, y0 + 8, r[3])
    return path[-1]


def pauldron_front(g, lay):
    r = g.r_top
    for i in (0, 1):
        x0 = (16 - g.tw - g.aw - 1) if i == 0 else (16 + g.tw - 2)
        w = g.aw + 3
        y0 = g.T
        for k in range(4):
            a, b = x0, x0 + w - 1
            if k == 0:
                a, b = a + 1, b - 1
            for x in range(a, b + 1):
                t = 1
                if k == 0 or x == a:
                    t = 0
                if k == 3 or x == b:
                    t = 2
                if k == 1 and a < x < b - 1:
                    t = 0
                lay.set(x, y0 + k, r[t])
        for x in range(x0, x0 + w):
            lay.set(x, y0 + 3, r[3] if x not in (x0,) else r[2])


def cape_rows(g):
    """Cape seen from the front or back: {y: (x0, x1)} from the shoulders to the hem."""
    Lc, Rc = 16 - g.tw - g.aw - 1, 15 + g.tw + g.aw + 1
    top = g.T - 1
    hem = 42 + g.oy
    if g.pose['sit']:
        hem = 45 + g.oy
    n = float(hem - top)
    rows = {}
    for y in range(top, hem + 1):
        fl = int(round(2 * (y - top) / n))
        ins = 3 if y == top else 1 if y == top + 1 else 0
        rows[y] = (Lc - fl + ins, Rc + fl - ins)
    return rows


def _fold(u, nf, phase):
    f = (u * nf + phase) % 1.0
    return 0 if f < 0.2 else 1 if f < 0.58 else 2 if f < 0.84 else 3


def cape_layer(g, inside=False):
    """Cloth with vertical folds that fan out towards the hem. inside=True: the dark lining seen from the front."""
    lay = Img(W, H)
    r = g.r_cape
    rows = cape_rows(g)
    ys = sorted(rows)
    top, hem = ys[0], ys[-1]
    sway = g.pose['cape']
    for y in ys:
        a, b = rows[y]
        k = (y - top) / float(hem - top)
        sh = int(round(sway * k))
        for x in range(a, b + 1):
            u = (x - a + 0.5) / float(b - a + 1)
            t = _fold(u, 4, 0.1 + 0.08 * sway)
            if y - top < 3:
                t = min(t, 1) if y - top < 2 else min(t, 2)
            if x == a:
                t = 0 if y - top > 1 else t
            if x == b:
                t = max(t, 2)
            if y == hem:
                if t == 3:
                    continue                          # scalloped hem: deep folds end one row early
                t = min(3, t + 1)
            if inside:
                t = min(3, t + 2)
            lay.set(x + sh, y, r[t])
    return lay


def mantle_front(g, lay):
    """The front of a cape: cloth over both shoulders and a clasp at the throat."""
    r = g.r_cape
    T = g.T
    Lc, Rc = 16 - g.tw - g.aw, 15 + g.tw + g.aw
    for x in range(Lc + 1, Rc):
        if 14 <= x <= 17:
            continue
        lay.set(x, T - 1, r[0] if x < 14 else r[1])
    for x in range(Lc, Rc + 1):
        if 15 <= x <= 16:
            continue
        lay.set(x, T, r[0] if x == Lc else r[1] if x < 18 else r[2])
    for x in list(range(Lc, 13)) + list(range(19, Rc + 1)):
        lay.set(x, T + 1, r[1] if x < 13 else r[2])
    for x in (Lc, Lc + 1, Rc - 1, Rc):
        lay.set(x, T + 2, r[2])
    lay.set(15, T, GOLD[1]); lay.set(16, T, GOLD[2])


def hood_front(g, lay):
    """Hood worn down, front view: a soft roll around the neck."""
    r = g.r_hood
    T = g.T
    for x in range(10, 22):
        lay.set(x, T - 2, r[1] if x < 19 else r[2])
    for x in range(9, 23):
        if x in (15, 16):
            continue
        lay.set(x, T - 1, r[0] if x < 14 else r[1] if x < 20 else r[2])
    for x in range(10, 22):
        if 14 <= x <= 17:
            continue
        lay.set(x, T, r[1] if x < 14 else r[2])
    lay.set(14, T, r[2]); lay.set(17, T, r[3])


def hood_back(g, lay):
    """Hood worn down, back view: the empty hood hangs between the shoulders."""
    r = g.r_hood
    T = g.T
    shape = {T - 3: (10, 21), T - 2: (9, 22), T - 1: (9, 22), T: (9, 22), T + 1: (10, 21), T + 2: (10, 21),
             T + 3: (11, 20), T + 4: (12, 19), T + 5: (14, 17)}
    fill(lay, shape, r)
    for x in range(12, 20):                           # the dark opening
        lay.set(x, T - 1, r[3])
    for x in range(13, 19):
        lay.set(x, T, r[3] if x in (13, 18) else r[2])
    lay.set(15, T + 3, r[2]); lay.set(16, T + 3, r[2]); lay.set(15, T + 4, r[2])


def satchel_front(g, lay, back=False):
    T, B = g.T, g.B
    L, R = 16 - g.tw, 15 + g.tw
    # strap: from the far shoulder down to the bag
    x0, x1 = (L + 1, R) if not back else (R - 1, L)
    n = B - 2 - T
    for k in range(n + 1):
        x = x0 + int(round((x1 - x0) * k / float(n)))
        lay.set(x, T + k, DLEATHER[1])
        lay.set(x + (1 if not back else -1), T + k, DLEATHER[2]) if k < n else None
    return


def satchel_bag(g, lay, back=False):
    B = g.B
    x0 = (15 + g.tw - 1) if not back else (16 - g.tw - 4)
    r = LEATHER
    for k in range(6):
        y = B - 3 + k
        for x in range(x0, x0 + 6):
            t = 1
            if x == x0 or k == 0:
                t = 0
            if x == x0 + 5 or k == 5:
                t = 2
            lay.set(x, y, r[t])
    for x in range(x0, x0 + 6):
        lay.set(x, B - 1, r[3])
    lay.set(x0 + 2, B, GOLD[1]); lay.set(x0 + 3, B, GOLD[2])


def book_front(g, lay, turn=0):
    y = g.T + 4
    for k in range(5):
        for x in range(11, 21):
            t = 1
            if x in (15, 16):
                t = 2 if x == 16 else 1
            if k == 0:
                t = 0 if x not in (15, 16) else t
            if x == 20:
                t = 2
            lay.set(x, y + k, PAPER[t])
    for x in range(11, 21):
        lay.set(x, y + 5, WOOD[2])
    lay.set(10, y + 1, WOOD[1]); lay.set(21, y + 1, WOOD[2])
    for k in (1, 3):
        for x in (12, 13, 14, 17, 18, 19):
            if (x + k + turn) % 3:
                lay.set(x, y + k, PAPER[3])
    return


def hammer(lay, hx, hy, ex, ey):
    """Smith's hammer: handle from the hand (hx, hy) to (ex, ey), head across the end."""
    n = max(abs(ex - hx), abs(ey - hy), 1)
    for k in range(-1, n + 1):
        x = hx + int(round((ex - hx) * k / float(n)))
        y = hy + int(round((ey - hy) * k / float(n)))
        lay.set(x, y, WOOD[1] if k % 3 else WOOD[0])
    r = STEEL
    if abs(ex - hx) >= abs(ey - hy):                  # handle mostly horizontal -> upright head
        for yy in range(ey - 3, ey + 3):
            for xx in range(ex - 1, ex + 3) if ex < hx else range(ex - 2, ex + 2):
                t = 0 if (yy == ey - 3 or xx == min(ex - 1, ex - 2) + (0 if ex < hx else 0)) else 1
                lay.set(xx, yy, r[t])
        xs = range(ex - 1, ex + 3) if ex < hx else range(ex - 2, ex + 2)
        for xx in xs:
            lay.set(xx, ey + 2, r[2])
        for yy in range(ey - 3, ey + 3):
            lay.set(max(xs), yy, r[2])
            lay.set(min(xs), yy, r[0])
    else:                                             # handle mostly vertical -> head lies across
        ys = range(ey - 1, ey + 3) if ey < hy else range(ey - 2, ey + 2)
        for yy in ys:
            for xx in range(ex - 3, ex + 3):
                lay.set(xx, yy, r[1])
        for xx in range(ex - 3, ex + 3):
            lay.set(xx, min(ys), r[0])
            lay.set(xx, max(ys), r[2])
        for yy in ys:
            lay.set(ex - 3, yy, r[0])
            lay.set(ex + 2, yy, r[2])


def draw_front(im, g, back=False):
    sp, p = g.spec, g.pose
    view = 'up' if back else 'down'
    hair_back, head = head_layers(g, view)
    if g.r_cape and not back:
        add(im, cape_layer(g, inside=True), ring=None)
    if g.has_hood and not back:
        lay = Img(W, H)
        r = g.r_hood
        for y in range(g.T - 4, g.T):                 # the bunched hood shows behind the jaw
            for x in range(8, 24):
                lay.set(x, y, r[2] if x < 20 else r[3])
        add(im, lay, ring=None)
    if hair_back and not back:
        add(im, hair_back)
    if not p['sit']:
        add(im, legs_front(g, back))
        if sp['bottom'] == 'skirt':
            add(im, skirt_front(g))
    add(im, torso_front(g, back))
    if sp['satchel']:
        lay = Img(W, H)
        satchel_front(g, lay, back)
        add(im, lay, ring=None)
    if p['sit']:
        add(im, legs_front(g, back))
    over = []
    prop = p['prop']
    for i in (0, 1):
        lay = Img(W, H)
        hand = arm_front(g, i, lay)
        if prop and prop[0] == 'hammer' and i == prop[1]:
            hl = Img(W, H)
            hammer(hl, hand[0] + g.aw // 2, hand[1] + g.aw // 2, hand[0] + g.aw // 2 + prop[2], hand[1] + g.aw // 2 + prop[3])
            hl.blit(lay, 0, 0)
            lay = hl
        if p['arm_over'][i]:
            over.append(lay)
        else:
            add(im, lay)
    if g.top.get('pauldron'):
        lay = Img(W, H)
        pauldron_front(g, lay)
        add(im, lay)
    if sp['satchel']:
        lay = Img(W, H)
        satchel_bag(g, lay, back)
        add(im, lay)
    if back:
        if g.r_cape:
            add(im, cape_layer(g))
        if g.has_hood:
            lay = Img(W, H)
            hood_back(g, lay)
            add(im, lay)
    else:
        if g.r_cape:
            lay = Img(W, H)
            mantle_front(g, lay)
            add(im, lay)
        if g.has_hood:
            lay = Img(W, H)
            hood_front(g, lay)
            add(im, lay)
    if prop and prop[0] == 'book' and not back:
        lay = Img(W, H)
        book_front(g, lay, prop[1])
        add(im, lay)
    add(im, head, ring=(0.3, 0.6))
    for lay in over:
        add(im, lay)


# ----------------------------------------------------------------------------------------------
# body: side view (facing left; right is mirrored)
# ----------------------------------------------------------------------------------------------
def torso_side(g):
    lay = Img(W, H)
    top, r, sk, rd = g.top, g.r_top, g.r_skin, g.r_detail
    T, B = g.T, g.B
    xf = 16 - (g.sw + 1) // 2
    xb = xf + g.sw - 1
    rows = {}
    for y in range(T, B + 1):
        a, b = xf, xb
        if y == T:
            a, b = a + 1, b - 1
        if g.belly and y >= T + 4:
            a -= 1
        rows[y] = (a, b)
    he = _hem_end(g)
    n = max(1, he - B)
    for y in range(B + 1, he + 1):
        fl = int(round(top.get('flare', 0) * (y - B) / float(n)))
        rows[y] = (rows[B][0] - fl, xb + fl)
    fill(lay, rows, r)

    def P(x, y, c):
        a = rows.get(y)
        if a and a[0] <= x <= a[1]:
            lay.set(x, y, c)

    for x in range(15, 15 + g.nk + 1):
        lay.set(x, T - 1, sk[2])
    if top.get('metal'):
        P(xf + 1, T + 1, r[0]); P(xf + 2, T + 1, r[0]); P(xf + 1, T + 2, r[0])
        for x in range(xf, xb + 1):
            P(x, T + 5, r[2]); P(x, B - 2, r[3])
        for y in range(B - 1, he + 1):
            for x in range(xf, xb + 1):
                k = (y - (B - 1)) % 2
                P(x, y, r[0] if (k == 0 and x < 15) else r[1] if k == 0 else r[2])
        for x in range(14, 18):
            lay.set(x, T - 1, r[2])
        lay.set(14, T - 1, r[0])
    else:
        neck = top.get('neck')
        if neck in ('v', 'round', 'wrap', 'hood'):
            P(xf + 1, T, sk[2]); P(xf + 2, T, sk[2])
        if neck == 'collar':
            P(xf + 1, T, r[0]); P(xf + 2, T, r[0]); P(xf + 1, T + 1, r[0])
        if neck == 'wrap':
            P(xf + 1, T + 1, rd[1]); P(xf, T + 2, rd[1])
        if top.get('open'):
            for y in range(T + 1, B + 1):
                P(rows[y][0], y, rd[1]); P(rows[y][0] + 1, y, r[2])
        if top.get('strings'):
            P(xf, T + 2, col('#eee8e6')); P(xf, T + 3, col('#eee8e6'))
        if top.get('hem') == 1:
            for x in range(rows[he][0], rows[he][1] + 1):
                P(x, he, r[3] if x % 2 else r[2])
        if top.get('belt'):
            for x in range(rows[B - 1][0], xb + 1):
                P(x, B - 1, DLEATHER[0] if x == rows[B - 1][0] else DLEATHER[1] if x < xb else DLEATHER[2])
                P(x, B, r[2])
            P(rows[B - 1][0], B - 1, GOLD[1])
        if top.get('sash'):
            for x in range(rows[B - 1][0], xb + 1):
                P(x, B - 1, rd[0] if x < 15 else rd[1] if x < xb else rd[2])
                P(x, B, r[2])
        if top.get('folds') and he > B + 2:
            for y in range(B + 2, he + 1):
                a, b = rows[y]
                P(a + 2, y, r[2]); P(b - 2, y, r[2]); P(a + 3, y, r[0] if y < he else r[2])
        if top.get('trim') and he > B:
            a, b = rows[he]
            for x in range(a, b + 1):
                P(x, he, rd[1] if x < b - 1 else rd[2])
        if top.get('apron'):
            la = g.r_detail
            for y in range(T + 1, he + 1):
                a = rows[y][0]
                wdt = 2 if y < T + 5 else 4
                for x in range(a, a + wdt):
                    t = 0 if x == a else 2 if (x == a + wdt - 1 or y == he) else 1
                    P(x, y, la[t])
            for x in range(xf + 2, xb + 1):
                P(x, T + 5, la[2])                      # tie string to the back
            P(xf + 2, T, la[1]); P(xf + 3, T, la[1])    # strap over the shoulder
    for x in range(xf, xb + 1):
        c = lay.get(x, T)
        if c[3]:
            lay.set(x, T, mix(c, OUT, 0.16))
    return lay, (xf, xb)


def leg_side(g, lay, i, far=False):
    p, lw = g.pose, g.lw
    kind = g.spec['bottom']
    rb, rs, sk = g.r_bottom, g.r_shoes, g.r_skin
    if far:
        rb, rs, sk = darker(rb), darker(rs), darker(sk)
    fwd, lift = p['legs'][i]
    hip = g.B + 1
    x0 = 16 - lw // 2 - (lw % 2)
    foot = 43 + g.oy - lift
    fx = x0 - fwd

    if p['sit']:
        # sitting on the ground: legs straight out in front
        y0 = 42 + g.oy - (1 if far else 0)
        for x in range(6, 17):
            for y in range(y0, y0 + 4):
                r = rb if (kind in ('trousers', 'armor_legs') or x > 11) else sk
                t = 0 if y == y0 else 2 if y == y0 + 3 else 1
                lay.set(x, y, r[t])
        for y in range(y0 - 1, y0 + 4):
            for x in range(3, 7):
                t = 0 if (y == y0 - 1 or x == 3) else 2 if y == y0 + 3 else 1
                lay.set(x, y, rs[t])
        return

    def colr(d, total):
        if kind == 'shorts' and d > 2:
            return sk
        if kind == 'skirt' and d > 1:
            return sk
        if kind == 'armor_legs' and d == 3:
            return (rb[0], rb[0], rb[1], rb[2])
        if kind == 'armor_legs' and d == 4:
            return (rb[3], rb[3], rb[3], rb[3])
        return rb
    end_y = foot - lw + 1
    if end_y < hip:
        end_y = hip
    limb(lay, [(x0, hip), (fx, end_y)], lw, colr)
    # shoe, toe to the left
    for k in range(3):
        y = foot + 1 + k
        a, b = (fx, fx + lw - 1) if k == 0 else (fx - 2, fx + lw - 1)
        for x in range(a, b + 1):
            t = 1
            if k == 0 or (k == 1 and x <= a + 1):
                t = 0
            if k == 2 or x == b:
                t = 2
            lay.set(x, y, rs[t])


def arm_side(g, lay, i, far=False):
    w = g.aw
    x0 = 16 - (w + 1) // 2
    y0 = g.T + 1
    pts = g.pose['arms'][i] or [(0, 10 - w)]
    path = [(x0, y0)] + [(x0 - fwd, y0 + dy) for fwd, dy in pts]
    limb(lay, path, w, sleeve_fn(g, w, far))
    return path[-1]


def cape_side(g, lay, xb):
    r = g.r_cape
    top, hem = g.T - 1, 42 + g.oy
    if g.pose['sit']:
        hem = 45 + g.oy
    sway = g.pose['cape']
    n = float(hem - top)
    for y in range(top, hem + 1):
        k = (y - top) / n
        a = xb - 3 + (1 if y == top else 0)
        b = xb + 1 + int(round((3 + sway) * k * k + 1.2 * k))
        if y == top:
            b = xb
        for x in range(a, b + 1):
            u = (x - a + 0.5) / float(b - a + 1)
            t = _fold(u, 2.2, 0.15)
            if x == a:
                t = 1
            if x == b:
                t = 2
            if y - top < 2:
                t = min(t, 1)
            if y == hem:
                if t == 3:
                    continue
                t = min(3, t + 1)
            lay.set(x, y, r[t])
    # over the near shoulder
    for x in range(xb - 5, xb - 2):
        lay.set(x, top, r[0]); lay.set(x, top + 1, r[1])
    lay.set(xb - 6, top + 1, GOLD[1])


def hood_side(g, lay, xb):
    r = g.r_hood
    T = g.T
    shape = {T - 3: (xb - 1, xb + 2), T - 2: (xb - 3, xb + 3), T - 1: (xb - 4, xb + 3), T: (xb - 4, xb + 3),
             T + 1: (xb - 2, xb + 3), T + 2: (xb, xb + 2)}
    fill(lay, shape, r)
    lay.set(xb + 1, T - 1, r[2]); lay.set(xb, T - 1, r[2]); lay.set(xb + 1, T, r[3])
    for x in range(xb - 9, xb - 4):                   # front edge under the chin
        lay.set(x, T - 1, r[1]); lay.set(x, T, r[2])


def satchel_side(g, lay, xb):
    B, T = g.B, g.T
    r = LEATHER
    x0 = xb - 2
    for k in range(6):
        y = B - 3 + k
        for x in range(x0, x0 + 6):
            t = 1
            if x == x0 or k == 0:
                t = 0
            if x == x0 + 5 or k == 5:
                t = 2
            lay.set(x, y, r[t])
    for x in range(x0, x0 + 6):
        lay.set(x, B - 1, r[3])
    lay.set(x0 + 2, B, GOLD[1])
    n = B - 4 - T
    for k in range(n + 1):                            # strap up to the shoulder
        x = x0 + 2 - int(round(3 * (n - k) / float(n)))
        lay.set(x, T + k, DLEATHER[1])


def book_side(g, lay, hand):
    x, y = hand
    for k in range(6):
        lay.set(x - 3, y - 4 + k, WOOD[1])
        lay.set(x - 2, y - 4 + k, PAPER[1] if k else PAPER[0])
        lay.set(x - 1, y - 4 + k, PAPER[0] if k < 5 else PAPER[2])
        lay.set(x, y - 4 + k, PAPER[2] if k else PAPER[1])
    lay.set(x - 3, y - 4, WOOD[0])
    lay.set(x - 3, y + 1, WOOD[2])


def draw_side(im, g):
    sp, p = g.spec, g.pose
    hair_back, head = head_layers(g, 'left')
    prop = p['prop']
    torso, (xf, xb) = torso_side(g)
    # far arm, far leg
    lay = Img(W, H)
    if p['arms'][1]:
        arm_side(g, lay, 1, far=True)
    leg_side(g, lay, 1, far=True)
    add(im, lay, ring=None)
    lay = Img(W, H)
    leg_side(g, lay, 0)
    add(im, lay)
    add(im, torso)
    if g.r_cape:
        lay = Img(W, H)
        cape_side(g, lay, xb)
        add(im, lay)
    if hair_back:
        add(im, hair_back)
    if sp['satchel']:
        lay = Img(W, H)
        satchel_side(g, lay, xb)
        add(im, lay)
    lay = Img(W, H)
    hand = arm_side(g, lay, 0)
    if prop and prop[0] == 'hammer':
        hl = Img(W, H)
        c = g.aw // 2
        hammer(hl, hand[0] + c, hand[1] + c, hand[0] + c - prop[2], hand[1] + c + prop[3])
        hl.blit(lay, 0, 0)
        lay = hl
    if prop and prop[0] == 'book':
        book_side(g, lay, hand)
    arm_lay = lay
    if not p['arm_over'][0]:
        add(im, arm_lay)
    if g.top.get('pauldron'):
        lay = Img(W, H)
        r = g.r_top
        x0 = 16 - (g.aw + 1) // 2 - 1
        shape = {g.T - 1: (x0 + 1, x0 + g.aw), g.T: (x0, x0 + g.aw + 1), g.T + 1: (x0, x0 + g.aw + 1), g.T + 2: (x0, x0 + g.aw + 1)}
        fill(lay, shape, r)
        for x in range(x0, x0 + g.aw + 2):
            lay.set(x, g.T + 2, r[3] if x > x0 else r[2])
        lay.set(x0 + 1, g.T, r[0]); lay.set(x0 + 2, g.T, r[0])
        add(im, lay)
    if g.has_hood:
        lay = Img(W, H)
        hood_side(g, lay, xb)
        add(im, lay)
    add(im, head, ring=(0.3, 0.6))
    if p['arm_over'][0]:
        add(im, arm_lay)


# ----------------------------------------------------------------------------------------------
# poses
# ----------------------------------------------------------------------------------------------
def pose(**kw):
    p = dict(dy=0, lift=0, head=(0, 0), tilt=0, legs=((0, 0), (0, 0)), arms=(None, None), arm_over=(False, False),
             prop=None, eyes='open', mouth='neutral', brow=0, brow2=None, sit=False, cape=0, sparks=None)
    p.update(kw)
    return p


def _pose(anim, d, f, spec):
    w = BUILDS[spec['build']]['aw']
    hang = 10 - w
    side = d == 'left'
    if anim == 'idle':
        return pose(dy=f)
    if anim == 'walk':
        if side:
            if f == 0:
                return pose(legs=((3, 0), (-3, 1)), arms=([(-2, hang - 1)], [(3, hang - 1)]), cape=1)
            if f == 1:
                return pose(dy=-1, legs=((0, 0), (1, 2)), arms=([(0, hang)], None))
            if f == 2:
                return pose(legs=((-3, 1), (3, 0)), arms=([(3, hang - 1)], [(-2, hang - 1)]), cape=1)
            return pose(dy=-1, legs=((1, 2), (0, 0)), arms=([(0, hang)], None))
        if f == 0:
            return pose(legs=((0, 0), (0, 2)), arms=([(0, hang - 1)], [(0, hang + 1)]), cape=-1)
        if f == 2:
            return pose(legs=((0, 2), (0, 0)), arms=([(0, hang + 1)], [(0, hang - 1)]), cape=1)
        return pose(dy=-1)
    if anim == 'hammer':
        if side:
            if f == 0:   # wind-up: hammer back over the shoulder
                return pose(arms=([(-3, -1), (-3, -5)], None), prop=('hammer', 0, -3, -7), arm_over=(True, False), head=(0, 0), brow=0)
            if f == 1:   # coming down in front of the face
                return pose(arms=([(3, -1), (5, -3)], None), prop=('hammer', 0, 4, -6), arm_over=(True, False))
            if f == 2:   # strike
                return pose(dy=1, head=(-1, 0), arms=([(3, 2), (6, 5)], None), prop=('hammer', 0, 5, 2), arm_over=(True, False),
                            eyes='closed', sparks=(2, 36))
            return pose(arms=([(3, 1), (6, 2)], None), prop=('hammer', 0, 5, -2), arm_over=(True, False))
        if f == 0:
            return pose(arms=([(2, -2), (3, -7)], None), prop=('hammer', 0, 0, -7), arm_over=(False, False))
        if f == 1:
            return pose(arms=([(2, 0), (3, -3)], None), prop=('hammer', 0, 2, -6))
        if f == 2:
            return pose(dy=1, arms=([(1, 3), (-2, 7)], None), prop=('hammer', 0, 3, 5), eyes='closed', sparks=(9, 44))
        return pose(arms=([(1, 2), (0, 6)], None), prop=('hammer', 0, 2, 2))
    if anim == 'read':
        if side:
            return pose(head=(0, 1), eyes='down', arms=([(1, 3), (4, 3 - f)], None), prop=('book', f))
        return pose(head=(0, 1), eyes='down', arms=([(0, 4), (-2, 5)], [(0, 4), (-2, 5 - f)]), prop=('book', f))
    if anim == 'sit':
        if side:
            return pose(dy=7, sit=True, arms=([(1, 3), (3, 6)], None))
        return pose(dy=6, sit=True, arms=([(0, 4), (-1, 6)], [(0, 4), (-1, 6)]))
    if anim == 'jump':
        up = [(2, -1), (4, -6)]
        if f == 0:
            return pose(dy=2, arms=([(1, 3), (2, 5)], [(1, 3), (2, 5)]), mouth='o', brow=-1)
        if f == 1:
            return pose(lift=2, arms=(up, up), arm_over=(False, False), mouth='open', eyes='wide', brow=-1, cape=1)
        if f == 2:
            return pose(lift=3, legs=((0, 1), (0, 2)), arms=([(2, -2), (5, -6)], [(2, -2), (5, -6)]), mouth='open', eyes='wide', brow=-1, cape=-1)
        return pose(dy=1, arms=([(2, 1), (4, 3)], [(2, 1), (4, 3)]), mouth='open', brow=-1)
    if anim == 'cheer':
        if f == 0:
            return pose(arms=([(2, -1), (4, -6)], [(2, -1), (4, -6)]), eyes='happy', mouth='grin')
        return pose(dy=-1, arms=([(2, -2), (3, -7)], [(2, -2), (3, -7)]), eyes='happy', mouth='grin', cape=1)
    if anim == 'wonder':
        if f == 0:
            return pose(tilt=1, arms=([(1, 3), (-1, 5)], [(2, -1), (2, -8)]), arm_over=(False, True), mouth='o', brow=0, brow2=-1, eyes='up')
        return pose(tilt=1, arms=([(1, 3), (-1, 5)], [(2, -2), (2, -9)]), arm_over=(False, True), mouth='o', brow=0, brow2=-1, eyes='up')
    raise KeyError(anim)


# ----------------------------------------------------------------------------------------------
# public API
# ----------------------------------------------------------------------------------------------
_cache = {}


def render(spec, anim='idle', direction='down', frame=0):
    """One 32x48 RGBA frame. spec: dict of spec fields (see describe()) or a CAST key."""
    spec = normalize(spec)
    if anim not in ANIMS:
        raise KeyError('unknown anim %r' % anim)
    if direction not in DIRECTIONS:
        raise KeyError('unknown direction %r' % direction)
    frame %= ANIMS[anim]
    key = (tuple(sorted(spec.items())), anim, direction, frame)
    if key in _cache:
        return _cache[key].copy()
    d = 'left' if direction == 'right' else direction
    p = _pose(anim, d, frame, spec)
    g = G(spec, p, d)
    im = Img(W, H)
    if d == 'left':
        draw_side(im, g)
    else:
        draw_front(im, g, back=(d == 'up'))
    im = im.outline(OUT)
    if p['sparks']:
        sx, sy = p['sparks']
        for dx, dy, c in ((0, 0, '#fff2a0'), (-2, -2, '#ffd45a'), (2, -3, '#ff9a2e'), (-3, 1, '#ff9a2e'), (3, 0, '#ffd45a')):
            im.set(sx + dx, sy + dy, c)
    if direction == 'right':
        im = im.flip_h()
    _cache[key] = im
    return im.copy()


if __name__ == '__main__':
    import json
    print(json.dumps(describe(), indent=1, default=str))
