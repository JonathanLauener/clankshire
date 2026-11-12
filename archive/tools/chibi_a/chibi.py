"""chibi_a: hand-pixelled chibi character generator (attempt "a").

Every figure is a stack of small hand-drawn text pixel maps (head, face, hair, torso, garment
details, arms, legs, cape ...). The maps use *ramp letters* (see PALETTE LETTERS below) that are
recoloured per spec, so one drawing serves every skin, hair and cloth colour. Three views are
drawn by hand (down, side, up); 'left' is the side view, 'right' is its mirror image.

    import chibi
    img = chibi.render(chibi.CAST['mira'], 'walk', 'left', 2)      # px.Img, 32x48, feet at (16, 46)
    chibi.describe()                                               # all spec fields + allowed values

Files: parts_head.py (skull, face, beards, glasses, hats), parts_hair.py (hair styles),
parts_body.py (torso, arms, legs, garments, cape, satchel, held items), poses.py (animations).
"""
import importlib.util
import os
import sys

sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools'))
from px import Img, col, shade, mix  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    """Load a sibling module under a unique name (other attempts may use the same file names)."""
    full = 'chibi_a_' + name
    if full in sys.modules:
        return sys.modules[full]
    spec = importlib.util.spec_from_file_location(full, os.path.join(HERE, name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[full] = mod
    spec.loader.exec_module(mod)
    return mod


H = _load('parts_head')
HR = _load('parts_hair')
B = _load('parts_body')
PO = _load('poses')

W, HT = 32, 48
OUTLINE = '#1a1620'
HEAD_BOX = (2, 3)      # frame position of column 0 / row 0 of every head-box map (28 wide)
BODY_BOX = (2, 22)     # frame position of column 0 / row 0 of every body-box map (28 wide)

DIRECTIONS = ('down', 'left', 'right', 'up')
ANIMS = dict(PO.ANIMS)

# ------------------------------------------------------------------------------------------------
# colours
# ------------------------------------------------------------------------------------------------
SKIN = {            # light, base, shade, deep
    'pale':  ('#fdeadb', '#f7d6be', '#e3b199', '#b67f70'),
    'light': ('#fbdcc0', '#f0c4a2', '#d99d7e', '#a96c5a'),
    'tan':   ('#f1c89c', '#dda878', '#bd8058', '#8a5440'),
    'olive': ('#e2b27e', '#c7915f', '#a36d45', '#714530'),
    'brown': ('#bb855c', '#9b6642', '#784930', '#4f2f23'),
    'dark':  ('#8f624a', '#704834', '#563425', '#39211b'),
}
HAIR = {
    'black': '#2b2732', 'dark_brown': '#4b3026', 'brown': '#6e4629', 'chestnut': '#8e5330',
    'auburn': '#8a3324', 'red': '#c4482b', 'ginger': '#dc7a30', 'blond': '#e2ba58',
    'platinum': '#eedfa6', 'grey': '#9a9da8', 'white': '#e6e6ec', 'blue': '#4a6fb4',
    'pink': '#e088a8', 'purple': '#7a55a8', 'green': '#5b9a5a',
}
EYES = {
    'brown': '#7a4a2a', 'dark': '#3a2c30', 'blue': '#3f78c8', 'green': '#3f9a5a', 'grey': '#7c8798',
    'hazel': '#9a7a34', 'amber': '#c98a2a', 'violet': '#8a5ac0',
}
CLOTH = {           # handy names; any '#rrggbb' works too
    'white': '#e9e6e0', 'bone': '#eee8e6', 'cream': '#e6d7b4', 'tan': '#c9a878', 'parchment': '#d9b98a',
    'brown': '#7a5236', 'dark_brown': '#4e3626', 'leather': '#8a5a34', 'black': '#34313c',
    'grey': '#8a8d98', 'dark_grey': '#585b68', 'steel': '#aab4c6', 'navy': '#2f3d66', 'blue': '#3f69b0',
    'light_blue': '#8fb6e0', 'sky': '#a2b0ce', 'teal': '#2f8a86', 'green': '#4e8a48', 'forest': '#2f5e3c',
    'olive': '#7a7a3c', 'yellow': '#e2b93c', 'orange': '#dc7c2e', 'red': '#c8161d', 'blood': '#a10203',
    'crimson': '#b2283a', 'pink': '#e08aa6', 'purple': '#6c4a9c', 'violet': '#8f6cc4', 'denim': '#4a6a9c',
}
METAL = '#aab4c6'
LEATHER = '#8a5a34'
GOLD = '#e0b040'
PAPER = '#efe4c8'


def _lum(c):
    return (0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]) / 255.0


def ramp(c):
    """light, base, shade, deep for one material: hue-shifted (warm lights, cool violet shadows)."""
    c = col(c)
    lu = _lum(c)
    light = mix(shade(c, 1.12 + 0.25 * (1 - lu)), '#fff1d2', 0.20 + 0.12 * (1 - lu))
    sh = mix(shade(c, 0.80), '#3b2a5e', 0.14)
    deep = mix(shade(c, 0.60), '#2a1c48', 0.28)
    return light, c, sh, deep


def named(c, table=CLOTH):
    if isinstance(c, str) and not c.startswith('#'):
        if c in table:
            return col(table[c])
        if c in CLOTH:
            return col(CLOTH[c])
        if c in HAIR:
            return col(HAIR[c])
        raise ValueError('unknown colour name %r' % (c,))
    return col(c)


def skin_ramp(s):
    if isinstance(s, str) and s in SKIN:
        return tuple(col(x) for x in SKIN[s])
    c = named(s)
    return (mix(shade(c, 1.08), '#fff0dc', 0.25), c, mix(shade(c, 0.84), '#a04a48', 0.18), mix(shade(c, 0.62), '#5a2438', 0.25))


# ------------------------------------------------------------------------------------------------
# spec
# ------------------------------------------------------------------------------------------------
FIELDS = {  # name: (allowed values or a note, default)
    'skin': (sorted(SKIN) + ['#rrggbb'], 'light'),
    'build': (['slim', 'normal', 'broad'], 'normal'),
    'hair_style': (sorted(HR.STYLES), 'short'),
    'hair_color': (sorted(HAIR) + ['#rrggbb'], 'brown'),
    'facial_hair': (['none', 'stubble', 'moustache', 'short_beard', 'full_beard'], 'none'),
    'glasses': (['none', 'round', 'rect', 'sun'], 'none'),
    'eye_color': (sorted(EYES) + ['#rrggbb'], 'brown'),
    'top': (sorted(B.TOPS), 'tshirt'),
    'top_color': (sorted(CLOTH) + ['#rrggbb'], 'white'),
    'trim_color': (['None = garment default'] + sorted(CLOTH) + ['#rrggbb'], None),
    'bottom': (['trousers', 'shorts', 'skirt', 'armor_legs'], 'trousers'),
    'bottom_color': (sorted(CLOTH) + ['#rrggbb'], 'navy'),
    'shoes_color': (sorted(CLOTH) + ['#rrggbb'], 'dark_brown'),
    'cape': (['None'] + sorted(CLOTH) + ['#rrggbb'], None),
    'hood': ([False, True], False),
    'hood_up': ([False, True], False),
    'satchel': ([False, True], False),
    'hat': (['none', 'cap', 'straw', 'helmet'], 'none'),
    'hat_color': (['None = hat default'] + sorted(CLOTH) + ['#rrggbb'], None),
    'blush': ([True, False], True),
}


def describe():
    """Every spec field with its allowed values and default, plus the animation/direction lists."""
    out = {k: {'values': v[0], 'default': v[1]} for k, v in FIELDS.items()}
    out['_directions'] = list(DIRECTIONS)
    out['_anims'] = dict(ANIMS)
    out['_frame'] = {'size': (W, HT), 'feet': (16, 46)}
    return out


def normalise(spec):
    s = {k: v[1] for k, v in FIELDS.items()}
    for k, v in (spec or {}).items():
        if k not in FIELDS and k not in ('name', 'who'):
            raise ValueError('unknown spec field %r' % k)
        s[k] = v
    for k in ('build', 'hair_style', 'facial_hair', 'glasses', 'top', 'bottom', 'hat'):
        allowed = FIELDS[k][0]
        if s[k] is None:
            s[k] = 'none' if 'none' in allowed else FIELDS[k][1]
        if s[k] not in allowed:
            raise ValueError('%s=%r, allowed: %s' % (k, s[k], ', '.join(map(str, allowed))))
    return s


CAST = {
    'edda': dict(skin='olive', build='normal', hair_style='ponytail', hair_color='dark_brown', eye_color='hazel',
                 top='plate', top_color='steel', bottom='armor_legs', bottom_color='dark_grey',
                 shoes_color='dark_grey', cape='blood'),
    'bruno': dict(skin='brown', build='broad', hair_style='bald', hair_color='black', facial_hair='full_beard',
                  eye_color='dark', top='leather_apron', top_color='brown', bottom='trousers',
                  bottom_color='dark_brown', shoes_color='black'),
    'mira': dict(skin='light', build='slim', hair_style='messy', hair_color='red', eye_color='green',
                 top='tunic', top_color='green', bottom='trousers', bottom_color='brown',
                 shoes_color='dark_brown', cape='forest', hood=True),
    'anselm': dict(skin='light', build='normal', hair_style='balding', hair_color='grey', facial_hair='short_beard',
                   glasses='round', eye_color='grey', top='robe', top_color='purple', bottom='trousers',
                   bottom_color='dark_grey', shoes_color='brown'),
    'till': dict(skin='tan', build='slim', hair_style='parted', hair_color='blond', eye_color='blue',
                 top='tunic', top_color='tan', bottom='trousers', bottom_color='brown',
                 shoes_color='dark_brown', satchel=True),
    'du': dict(skin='light', build='normal', hair_style='short', hair_color='chestnut', eye_color='brown',
               top='shirt', top_color='light_blue', bottom='trousers', bottom_color='navy', shoes_color='dark_brown'),
    'vater': dict(skin='light', build='broad', hair_style='short', hair_color='grey', facial_hair='moustache',
                  glasses='rect', eye_color='blue', top='shirt', top_color='blue', bottom='trousers',
                  bottom_color='grey', shoes_color='black'),
    'bruder': dict(skin='light', build='normal', hair_style='messy', hair_color='dark_brown', facial_hair='stubble',
                   eye_color='brown', top='hoodie', top_color='red', bottom='trousers', bottom_color='denim',
                   shoes_color='white'),
}


# ------------------------------------------------------------------------------------------------
# palette letters
# ------------------------------------------------------------------------------------------------
# PALETTE LETTERS (the same in every map; light / base / shade / deep unless noted)
#   skin    S s d D      blush r      mouth x (line), X (open mouth)
#   hair    H h j J
#   eyes    o (dark) i (iris) I (iris light) w (highlight) W (soft white)
#   top     T t u U      trim / second colour of the garment  A a b B
#   bottom  P p q Q      shoes F f g G
#   cape    C c v V      metal M m n N      leather L l z Z      gold Y y
#   paper   2 (light) 3 (shade)      glasses frame E, lens 1, lens glint w      outline / dark line k
def build_palette(s):
    pal = {'k': col(OUTLINE), 'w': col('#ffffff'), 'W': col('#f4f0ea')}

    def put(letters, tones):
        for ch, c in zip(letters, tones):
            pal[ch] = tuple(c)

    sk = skin_ramp(s['skin'])
    put('SsdD', sk)
    pal['r'] = mix(sk[1], '#ea5a66', 0.38)
    pal['x'] = mix(sk[3], '#7a2030', 0.45)
    pal['X'] = col('#7a2430')
    put('HhjJ', ramp(named(s['hair_color'], HAIR)))
    eye = named(s['eye_color'], EYES)
    pal['o'] = mix(eye, '#17131c', 0.80)
    pal['i'] = eye
    pal['I'] = mix(shade(eye, 1.25), '#ffffff', 0.30)
    top = named(s['top_color'])
    put('TtuU', ramp(top))
    g = B.TOPS[s['top']]
    trim = s.get('trim_color') or g.get('trim') or shade(top, 0.7)
    put('AabB', ramp(named(trim)))
    put('PpqQ', ramp(named(s['bottom_color'])))
    put('FfgG', ramp(named(s['shoes_color'])))
    put('CcvV', ramp(named(s['cape'] or 'blood')))
    put('MmnN', ramp(METAL))
    put('LlzZ', ramp(LEATHER))
    put('Yy', ramp(GOLD)[:2])
    put('23', (col(PAPER), mix(PAPER, '#8a6a4a', 0.35)))
    pal['E'] = col('#2a2630')
    pal['1'] = (214, 232, 244, 150)
    return pal


# ------------------------------------------------------------------------------------------------
# map painting
# ------------------------------------------------------------------------------------------------
_PARSED = {}


def parse(m):
    """(text) | (oy, text) | (ox, oy, text) -> (ox, oy, rows). Rows are plain strings, '.' = empty."""
    key = id(m)
    hit = _PARSED.get(key)
    if hit is not None and hit[0] is m:
        return hit[1]
    if isinstance(m, str):
        ox, oy, text = 0, 0, m
    elif len(m) == 2:
        ox, (oy, text) = 0, m
    else:
        ox, oy, text = m
    rows = [r for r in text.split('\n')]
    while rows and not rows[0].strip():
        rows.pop(0)
    while rows and not rows[-1].strip():
        rows.pop()
    out = (ox, oy, rows)
    _PARSED[key] = (m, out)
    return out


def paint(img, m, pal, box, dx=0, dy=0, spread=0, mask=None, clip_top=None):
    """Draw one map. spread shifts the left half left and the right half right by that many pixels
    (builds). mask = Img: only draw where the mask is opaque. clip_top: skip rows above this frame y."""
    if m is None:
        return
    ox, oy, rows = parse(m)
    bx, by = box
    for y, row in enumerate(rows):
        fy = by + oy + y + dy
        if clip_top is not None and fy < clip_top:
            continue
        for x, ch in enumerate(row):
            if ch == '.' or ch == ' ':
                continue
            try:
                c = pal[ch]
            except KeyError:
                raise KeyError('letter %r (row %d: %r) is not in the palette' % (ch, y, row))
            lx = ox + x
            fx = bx + lx + dx + (0 if not spread else (-spread if lx < 14 else spread))
            if mask is not None and mask.get(fx, fy)[3] == 0:
                continue
            if c[3] == 255:
                img.set(fx, fy, c)
            else:
                img.put(fx, fy, c)


def _pick(table, *keys):
    """table[k] for the first key that exists (maps with fallbacks)."""
    for k in keys:
        if isinstance(table, dict) and k in table:
            return table[k]
    return None


# ------------------------------------------------------------------------------------------------
# rendering
# ------------------------------------------------------------------------------------------------
def render(spec, anim='idle', direction='down', frame=0):
    """One 32x48 RGBA frame, feet centred at x=16 with the soles on row 46."""
    s = normalise(spec)
    if anim not in ANIMS:
        raise ValueError('unknown anim %r (have: %s)' % (anim, ', '.join(ANIMS)))
    if direction not in DIRECTIONS:
        raise ValueError('unknown direction %r' % (direction,))
    view = {'down': 'down', 'up': 'up', 'left': 'side', 'right': 'side'}[direction]
    pose, view = PO.pose(anim, view, frame % ANIMS[anim])
    pal = build_palette(s)
    img = Img(W, HT)
    {'down': _down, 'side': _side, 'up': _up}[view](img, s, pal, pose)
    lift = pose.get('lift', 0)
    if lift:
        y0 = img.bbox()[1]
        lift = min(lift, y0 - 1)
        moved = Img(W, HT)
        moved.blit(img, 0, -lift)
        img = moved
    if direction == 'right' and view == 'side':
        img = img.flip_h()
    return img.outline(OUTLINE)


def _arm_pal(s, pal, far=False):
    """Arm maps use zone letters: A a b upper arm, 4 5 6 sleeve hem row, F f g forearm, 7 8 9 cuff row,
    S s d hand. The sleeve style of the garment decides what each zone is made of."""
    g = B.TOPS[s['top']]
    style = g.get('sleeve', 'long')
    p = dict(pal)
    skin = (pal['S'], pal['s'], pal['d'])
    cloth = (pal['T'], pal['t'], pal['u'])
    hem = (pal['u'], pal['u'], pal['U'])
    metal = (pal['M'], pal['m'], pal['n'])

    def put(letters, tones):
        for ch, c in zip(letters, tones):
            p[ch] = c

    if style == 'long':
        put('Aab', cloth), put('456', cloth), put('Ffg', cloth), put('789', hem)
    elif style == 'short':
        put('Aab', cloth), put('456', hem), put('Ffg', skin), put('789', skin)
    elif style == 'bare':
        put('Aab', skin), put('456', skin), put('Ffg', skin), put('789', skin)
    elif style == 'cuffed':     # long sleeve with a trim-coloured cuff (hoodie, robe)
        put('Aab', cloth), put('456', cloth), put('Ffg', cloth), put('789', (pal['A'], pal['a'], pal['b']))
    elif style == 'trim_long':  # sleeves of the shirt worn under a vest
        trim = (pal['A'], pal['a'], pal['b'])
        put('Aab', trim), put('456', trim), put('Ffg', trim), put('789', (pal['b'], pal['b'], pal['B']))
    elif style == 'plate':
        put('Aab', metal), put('456', (pal['n'], pal['n'], pal['N'])), put('Ffg', metal), put('789', (pal['n'], pal['n'], pal['N']))
        put('Ssd', (pal['L'], pal['l'], pal['z']))
    else:
        raise ValueError('unknown sleeve style %r' % style)
    if far:
        for ch in 'AabFfg456789':
            p[ch] = mix(p[ch], OUTLINE, 0.22)
    return p


def _hair_pal(pal, style):
    t = style.get('skin_tint')
    if not t:
        return pal
    p = dict(pal)
    for ch in 'HhjJ':
        p[ch] = mix(pal[ch], pal['s'], t)
    return p


def _head(img, s, pal, view, pose):
    hx, hy = pose.get('head', (0, 0))
    bx, by = pose.get('body', (0, 0))
    dx, dy = hx + bx, hy + by
    hat = s['hat'] if s['hat'] != 'none' else None
    clip = None
    if hat:
        clip = HEAD_BOX[1] + H.HATS[hat].get('clip_row', 0) + dy
    if s['hood_up'] and (s['hood'] or s['cape']):
        clip = HEAD_BOX[1] + B.HOOD_UP.get('clip_row', 0) + dy
    style = HR.STYLES[s['hair_style']]
    hp = _hair_pal(pal, style)
    paint(img, H.SKULL[view], pal, HEAD_BOX, dx, dy)
    if view != 'up':
        face = pose.get('face', 'neutral')
        if not s['blush']:
            pal = dict(pal, r=pal['s'])
        paint(img, _pick(H.FACE[view], face, 'neutral'), pal, HEAD_BOX, dx, dy)
        fh = H.FACIAL_HAIR[s['facial_hair']]
        paint(img, _pick(fh, view), _hair_pal(pal, fh), HEAD_BOX, dx, dy)
    paint(img, _pick(style, view), hp, HEAD_BOX, dx, dy, clip_top=clip)
    if view != 'up':
        paint(img, _pick(H.GLASSES[s['glasses']], view), pal, HEAD_BOX, dx, dy)
    return dx, dy, clip


def _hat(img, s, pal, view, dx, dy):
    if s['hood_up'] and (s['hood'] or s['cape']):
        paint(img, _pick(B.HOOD_UP, view), pal, HEAD_BOX, dx, dy)
    if s['hat'] != 'none':
        hat = H.HATS[s['hat']]
        c = named(s['hat_color'] or hat['color'])
        hp = dict(pal)
        for ch, tone in zip('TtuU', ramp(c)):
            hp[ch] = tone
        for ch, tone in zip('AabB', ramp(named(hat.get('band', shade(c, 0.6))))):
            hp[ch] = tone
        paint(img, _pick(hat, view), hp, HEAD_BOX, dx, dy)


def _torso(img, s, pal, view, pose):
    bx, by = pose.get('body', (0, 0))
    g = B.TOPS[s['top']]
    build = s['build']
    base = Img(W, HT)
    paint(base, _pick(B.TORSO[view], build), pal, BODY_BOX, bx, by)
    img.blit(base, 0, 0)
    paint(img, _pick(g, view), pal, BODY_BOX, bx, by, mask=base)


def _down(img, s, pal, pose):
    build = s['build']
    g = B.TOPS[s['top']]
    bx, by = pose.get('body', (0, 0))
    arm_spread = {'slim': -1, 'normal': 0, 'broad': 1}[build]
    leg_spread = {'slim': 0, 'normal': 0, 'broad': 1}[build]
    hair = HR.STYLES[s['hair_style']]
    hx, hy = pose.get('head', (0, 0))
    # behind everything
    if s['cape']:
        paint(img, _pick(B.CAPE['down_back'], pose.get('cape', 'hang'), 'hang'), pal, BODY_BOX, bx, by)
    paint(img, hair.get('down_back'), _hair_pal(pal, hair), HEAD_BOX, hx + bx, hy + by)
    # legs
    legs = pose.get('legs', 'stand')
    lp = _leg_pal(s, pal)
    paint(img, B.LEGS['down'][legs], lp, BODY_BOX, spread=leg_spread)
    paint(img, _pick(B.HIPS['down'], build), lp, BODY_BOX, 0, min(by, 0))
    low = _pick(B.BOTTOMS[s['bottom']], 'down_' + legs, 'down')
    paint(img, low, pal, BODY_BOX, 0, 0)
    # torso
    _torso(img, s, pal, 'down', pose)
    paint(img, _low(g, 'down_low', build), pal, BODY_BOX, bx, by)
    if s['satchel']:
        paint(img, B.SATCHEL['down_strap'], pal, BODY_BOX, bx, by)
    # arms
    ap = _arm_pal(s, pal)
    over_head = []
    for side_, key, sign in (('L', 'armL', -1), ('R', 'armR', 1)):
        name, ax, ay = pose.get(key, ('hang', 0, 0))
        m = B.ARMS['down'][name + '_' + side_]
        todo = [(m, ap, BODY_BOX, bx + ax + sign * arm_spread, by + ay)]
        if build == 'broad':        # thick arms: the same arm once more, one pixel further in
            todo.append((m, ap, BODY_BOX, bx + ax, by + ay))
        for args in todo:
            if name in B.ARMS_OVER_HEAD:
                over_head.append(args)
            else:
                paint(img, *args)
    if s['satchel']:
        paint(img, B.SATCHEL['down_bag'], pal, BODY_BOX, bx, by)
    paint(img, _pick(g, 'down_over'), pal, BODY_BOX, bx, by, spread=arm_spread)
    if s['cape']:
        paint(img, B.CAPE['down_front'], pal, BODY_BOX, bx, by)
    if s['hood'] and not s['hood_up']:
        paint(img, B.HOOD['down'], _hood_pal(s, pal), BODY_BOX, bx, by)
    item = pose.get('item')
    if item and item[0] in B.ITEMS_BEHIND_HEAD:
        paint(img, B.ITEMS[item[0]], pal, BODY_BOX, bx + item[1], by + item[2])
    dx, dy, clip = _head(img, s, pal, 'down', pose)
    _hat(img, s, pal, 'down', dx, dy)
    for args in over_head:
        paint(img, *args)
    if item and item[0] not in B.ITEMS_BEHIND_HEAD:
        paint(img, B.ITEMS[item[0]], pal, BODY_BOX, bx + item[1], by + item[2])
    hands = pose.get('hands')
    if hands:
        paint(img, B.ARMS['down'][hands], ap, BODY_BOX, bx, by)


def _hood_pal(s, pal):
    """The hood belongs to the cape if there is one, otherwise to the top."""
    if s['cape']:
        return pal
    p = dict(pal)
    for a, b in zip('CcvV', 'TtuU'):
        p[a] = pal[b]
    return p


def _leg_pal(s, pal, swap=False):
    """Leg maps: P p q Q = upper leg, 4 5 6 = lower leg (light, base, shade), F f g G = shoe.
    Side maps also draw the other leg with 1 2 3 / 7 8 9 / X x y; swap=True makes that one the near leg."""
    kind = s['bottom']
    upper = [pal[c] for c in 'Ppq']
    deep = pal['Q']
    if kind in ('shorts', 'skirt'):
        lower = [pal[c] for c in 'Ssd']
    elif kind == 'armor_legs':
        upper = [pal[c] for c in 'Mmn']
        lower = [pal[c] for c in 'Mmn']
        deep = pal['N']
    else:
        lower = upper
    shoe = [pal[c] for c in 'Ffg']
    far = lambda tones: [mix(c, OUTLINE, 0.24) for c in tones]   # noqa: E731
    p = dict(pal)
    front, back = ('PpqQ', '456', 'FfgG'), ('123', '789', 'Xxy')
    near_set, far_set = (back, front) if swap else (front, back)
    for letters, tones in zip(near_set, (upper + [deep], lower, shoe + [pal['G']])):
        for ch, c in zip(letters, tones):
            p[ch] = c
    for letters, tones in zip(far_set, (far(upper) + [deep], far(lower), far(shoe) + [pal['G']])):
        for ch, c in zip(letters, tones):
            p[ch] = c
    return p


def _low(g, key, build):
    low = _pick(g, key)
    return _pick(low, build, 'normal') if isinstance(low, dict) else low


def _side(img, s, pal, pose):
    build = s['build']
    g = B.TOPS[s['top']]
    bx, by = pose.get('body', (0, 0))
    hx, hy = pose.get('head', (0, 0))
    hair = HR.STYLES[s['hair_style']]
    hp = _hair_pal(pal, hair)
    if s['cape']:
        paint(img, _pick(B.CAPE['side'], pose.get('cape', 'hang'), 'hang'), pal, BODY_BOX, bx, by)
    paint(img, hair.get('side_back'), hp, HEAD_BOX, hx + bx, hy + by)
    # far arm
    far = pose.get('far')
    if far and far[0]:
        paint(img, B.ARMS['side'][far[0] + '_F'], _arm_pal(s, pal, far=True), BODY_BOX, bx + far[1], by + far[2])
    # legs
    legs = pose.get('legs', 'stand')
    lp = _leg_pal(s, pal, swap=pose.get('swap', False))
    paint(img, B.LEGS['side'][legs], lp, BODY_BOX)
    paint(img, _pick(B.HIPS['side'], build), lp, BODY_BOX, 0, min(by, 0))
    paint(img, _pick(B.BOTTOMS[s['bottom']], 'side_' + legs, 'side'), pal, BODY_BOX)
    # torso
    _torso(img, s, pal, 'side', pose)
    paint(img, _low(g, 'side_low', build), pal, BODY_BOX, bx, by)
    if s['satchel']:
        paint(img, B.SATCHEL['side_strap'], pal, BODY_BOX, bx, by)
    # near arm
    ap = _arm_pal(s, pal)
    over_head = []
    near = pose.get('near', ('hang', 0, 0))
    m = B.ARMS['side'][near[0] + '_N']
    todo = [(m, ap, BODY_BOX, bx + near[1], by + near[2])]
    if build == 'broad':
        todo.insert(0, (m, ap, BODY_BOX, bx + near[1] - 1, by + near[2]))
    for args in todo:
        if near[0] in B.ARMS_OVER_HEAD:
            over_head.append(args)
        else:
            paint(img, *args)
    paint(img, _pick(g, 'side_over'), pal, BODY_BOX, bx, by)
    if s['satchel']:
        paint(img, B.SATCHEL['side_bag'], pal, BODY_BOX, bx, by)
    if s['cape']:
        paint(img, B.CAPE['side_front'], pal, BODY_BOX, bx, by)
    if s['hood'] and not s['hood_up']:
        paint(img, B.HOOD['side'], _hood_pal(s, pal), BODY_BOX, bx, by)
    dx, dy, clip = _head(img, s, pal, 'side', pose)
    _hat(img, s, pal, 'side', dx, dy)
    for args in over_head:
        paint(img, *args)
    item = pose.get('item')
    if item:
        paint(img, B.ITEMS[item[0]], pal, BODY_BOX, bx + item[1], by + item[2])


def _up(img, s, pal, pose):
    raise NotImplementedError


if __name__ == '__main__':
    import pprint
    pprint.pprint(describe())
