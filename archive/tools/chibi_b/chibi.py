"""chibi_b: parametric chibi character generator (attempt b).

    import chibi
    img = chibi.render(chibi.CAST['mira'], 'walk', 'left', 2)     # 32x48 px.Img, feet at (16, 46)
    img = chibi.render({'hair_style': 'curly', 'top': 'hoodie'})  # every missing field has a default
    chibi.describe()                                              # all spec fields, allowed values, defaults

Nothing is drawn by hand as a sprite: every part is generated from numbers (ellipses, tapered limbs,
masks), shaded by rule (light from the top-left picks one of four tones) and outlined automatically.
Poses come from a small skeleton (rig.py). See NOTES.md.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.expanduser('~/herdr-castle/tools'))
sys.path.insert(0, HERE)

from px import Img, col, mix, shade, hexstr  # noqa: E402
from core import Canvas, ramp, flat, shift, sub, W, H  # noqa: E402
import rig  # noqa: E402
import hair  # noqa: E402
import face  # noqa: E402
import wear  # noqa: E402

DIRECTIONS = ('down', 'left', 'right', 'up')
ANIMS = {'idle': 2, 'walk': 4, 'hammer': 4, 'read': 2, 'sit': 1, 'jump': 4, 'cheer': 2, 'wonder': 2,
         'run': 4, 'wave': 2, 'talk': 2}

# ---------------------------------------------------------------- named colours (any '#rrggbb' also works)
SKIN = {'pale': '#f8dfcb', 'light': '#f3d0b0', 'rosy': '#f0c4a8', 'tan': '#deae84', 'olive': '#c99a68',
        'bronze': '#bb8754', 'brown': '#98643f', 'dark': '#704732', 'deep': '#523426'}
HAIR = {'black': '#2c2834', 'dark_brown': '#4b3229', 'brown': '#6e472d', 'chestnut': '#8c5230', 'auburn': '#8f3d24',
        'red': '#bc4a2b', 'ginger': '#d2742e', 'blond': '#e2bb60', 'dirty_blond': '#b99b5e', 'platinum': '#ebe0ba',
        'grey': '#a0a0aa', 'white': '#e6e4e8', 'blue': '#4a6cc0', 'teal': '#3f9a94', 'pink': '#e08aa8',
        'purple': '#7b55b0', 'green': '#5a9a4c'}
EYE = {'brown': '#6b4126', 'dark': '#3b2b2c', 'hazel': '#8b6b31', 'amber': '#b97c24', 'green': '#3f8a4d',
       'blue': '#3f76c4', 'grey': '#6e8094', 'violet': '#7b56b6'}
CLOTH = {'red': '#b5343b', 'blood': '#a10203', 'crimson': '#c8161d', 'orange': '#d07b2d', 'yellow': '#d9b445',
         'green': '#4f8a49', 'forest': '#3d6a3b', 'olive': '#7b8149', 'teal': '#3f8a87', 'sky': '#8fbfe6',
         'blue': '#4a79c5', 'navy': '#2f3e67', 'denim': '#53698f', 'purple': '#7a4d9e', 'plum': '#5d3a6e',
         'pink': '#d98aa7', 'tan': '#c9a879', 'brown': '#8a6341', 'leather': '#7b5034', 'grey': '#8d9099',
         'charcoal': '#4b4c58', 'black': '#2e2c35', 'white': '#eceae6', 'bone': '#eee8e6', 'steel': '#aab3c6',
         'parchment': '#d9b98a', 'cream': '#e8dcc0', 'gold': '#d8a83a', 'straw': '#d9b65f'}


def _colour(v, table):
    if v is None:
        return None
    if isinstance(v, str) and v in table:
        return table[v]
    for t in (CLOTH, HAIR, SKIN, EYE):
        if isinstance(v, str) and v in t:
            return t[v]
    return hexstr(col(v))


# ---------------------------------------------------------------- spec
FIELDS = {
    # name: (default, allowed values or a description)
    'skin': ('light', list(SKIN) + ['#rrggbb']),
    'build': ('normal', ['slim', 'normal', 'broad', 'or a number 0.0 (slim) .. 1.0 (broad)']),
    'height': (1.0, 'number 0.88 .. 1.10 (body length; the head keeps its size)'),
    'belly': (0.0, 'number 0 .. 1 (stocky waist)'),
    'age': ('adult', ['young', 'adult', 'old']),
    'hair_style': ('short', list(hair.STYLES)),
    'hair_color': ('brown', list(HAIR) + ['#rrggbb']),
    'facial_hair': ('none', ['none', 'stubble', 'moustache', 'goatee', 'short_beard', 'full_beard', 'long_beard']),
    'glasses': ('none', ['none', 'round', 'rect', 'sun']),
    'glasses_color': ('#4a4556', ['#rrggbb'] + list(CLOTH)),
    'eye_color': ('brown', list(EYE) + ['#rrggbb']),
    'eyes': ('big', ['big', 'normal', 'small']),
    'lashes': (False, [False, True]),
    'brows': ('normal', ['none', 'normal', 'thick']),
    'mouth': ('neutral', ['neutral', 'smile', 'frown']),
    'blush': (True, [True, False]),
    'freckles': (False, [False, True]),
    'top': ('tshirt', list(wear.TOPS)),
    'top_color': ('sky', list(CLOTH) + ['#rrggbb']),
    'top_color2': (None, 'second colour: shirt under a vest/jacket, apron leather, sash, trim, stripes'),
    'bottom': ('trousers', list(wear.BOTTOMS)),
    'bottom_color': ('navy', list(CLOTH) + ['#rrggbb']),
    'legwear': (None, 'colour of stockings under shorts / skirt, or None for bare legs'),
    'shoes_color': ('brown', list(CLOTH) + ['#rrggbb']),
    'boots': (False, [False, True]),
    'cape': (None, 'colour or None'),
    'hood': (False, [False, True, 'down']),
    'satchel': (False, [False, True]),
    'hat': ('none', ['none', 'cap', 'straw', 'helmet']),
    'hat_color': (None, 'colour or None (default per hat)'),
}


def describe():
    """Every spec field with its allowed values and default."""
    out = {k: {'default': d, 'values': v} for k, (d, v) in FIELDS.items()}
    out['_animations'] = dict(ANIMS)
    out['_directions'] = list(DIRECTIONS)
    return out


def normalise(spec):
    sp = {k: d for k, (d, _) in FIELDS.items()}
    for k, v in (spec or {}).items():
        if k in sp:
            sp[k] = v
    for k, tbl in (('skin', SKIN), ('hair_color', HAIR), ('eye_color', EYE), ('top_color', CLOTH),
                   ('top_color2', CLOTH), ('bottom_color', CLOTH), ('shoes_color', CLOTH), ('cape', CLOTH),
                   ('hat_color', CLOTH), ('glasses_color', CLOTH), ('legwear', CLOTH)):
        sp[k] = _colour(sp[k], tbl)
    if sp['hair_style'] not in hair.STYLES:
        sp['hair_style'] = 'short'
    if sp['top'] not in wear.TOPS:
        sp['top'] = 'tshirt'
    if sp['bottom'] not in wear.BOTTOMS:
        sp['bottom'] = 'trousers'
    if sp['hood'] not in (False, True, 'down'):
        sp['hood'] = bool(sp['hood'])
    return sp


CAST = {
    'edda': dict(skin='#c2905c', build='normal', hair_style='ponytail', hair_color='dark_brown', eye_color='amber',
                 lashes=True, top='plate', top_color='steel', bottom='armor_legs', bottom_color='#98a2b8',
                 shoes_color='#6c7389', cape='blood'),
    'bruno': dict(skin='brown', build='broad', hair_style='bald', hair_color='black', facial_hair='full_beard',
                  eye_color='dark', eyes='normal', brows='thick', top='leather_apron', top_color='#8f6a45',
                  top_color2='#6a4330', bottom='trousers', bottom_color='charcoal', shoes_color='#4d382a', boots=True),
    'mira': dict(skin='light', build='slim', hair_style='messy', hair_color='red', eye_color='green', lashes=True,
                 freckles=True, top='tunic', top_color='#5a9450', bottom='trousers', bottom_color='#6d5b46',
                 shoes_color='leather', boots=True, cape='forest', hood='down'),
    'anselm': dict(skin='light', build='slim', age='old', hair_style='balding', hair_color='grey',
                   facial_hair='full_beard', glasses='round', glasses_color='#b8923e', eye_color='grey', eyes='normal', top='robe',
                   top_color='purple', top_color2='#d8b25a', shoes_color='brown'),
    'till': dict(skin='tan', build='slim', hair_style='parted', hair_color='blond', eye_color='blue', top='tunic',
                 top_color='tan', bottom='trousers', bottom_color='#75604c', shoes_color='leather', satchel=True),
    'du': dict(skin='light', build='normal', hair_style='short', hair_color='chestnut', eye_color='brown',
               top='shirt', top_color='sky', bottom='trousers', bottom_color='navy', shoes_color='#5b4737'),
    'vater': dict(skin='rosy', build=0.7, belly=0.6, age='old', hair_style='short', hair_color='grey',
                  facial_hair='moustache', glasses='rect', eye_color='blue', eyes='normal', top='shirt',
                  top_color='blue', bottom='trousers', bottom_color='grey', shoes_color='#3c3641'),
    'bruder': dict(skin='light', build='normal', hair_style='messy', hair_color='dark_brown', facial_hair='stubble',
                   eye_color='brown', top='hoodie', top_color='red', bottom='trousers', bottom_color='denim',
                   shoes_color='white'),
}


# ---------------------------------------------------------------- render
class Ctx:
    pass


def _context(sp, P, ex, view, mirror):
    C = Ctx()
    C.spec, C.view, C.ex = sp, view, ex
    C.bp = rig.build_params(sp['build'], sp['height'], sp['belly'])
    C.rig = rig.Rig(C.bp, P, ex, view)
    C.hx, C.hy = C.rig.hx, C.rig.hy
    C.swing = P.get('swing', 0.0)
    C.cv, C.hb, C.hv = Canvas(mirror), Canvas(mirror), Canvas(mirror)
    T, B = wear.TOPS[sp['top']], wear.BOTTOMS[sp['bottom']]
    skin = sp['skin']
    C.skin = ramp(skin, 'skin')
    C.hair = ramp(sp['hair_color'], 'hair')
    C.buzz = ramp(mix(skin, sp['hair_color'], 0.55), 'skin')
    C.stubble = ramp(mix(skin, mix(sp['hair_color'], '#555a66', 0.4), 0.24), 'skin')
    C.brow = flat(mix(shade(sp['hair_color'], 0.62), '#2a2230', 0.35))
    C.tie = ramp('#c8161d')
    C.top = ramp(sp['top_color'], T.get('material', 'cloth'))
    C.top2 = ramp(sp['top_color2'] or ('#6f4a32' if T.get('apron') else '#eee8e6' if T.get('open') else
                                       shade(sp['top_color'], 0.7)), 'cloth')
    C.bottom = ramp(sp['bottom_color'], B.get('material', 'cloth'))
    C.legwear = ramp(sp['legwear']) if sp['legwear'] else None
    C.shoes = ramp(sp['shoes_color'], 'metal' if B.get('material') == 'metal' else 'cloth')
    C.cape = ramp(sp['cape']) if sp['cape'] else None
    C.leather = ramp('#7b5034')
    C.gold = ramp('#e0b040', 'metal')
    C.bone = ramp('#eee8e6')
    C.wood = ramp('#9a6a3c')
    C.iron = ramp('#7d8598', 'metal')
    C.book = ramp('#8a2f2f')
    C.glass = ramp(sp['glasses_color'], 'metal')
    hat_default = {'cap': '#b5343b', 'straw': '#d9b65f', 'helmet': '#aab3c6', 'none': '#888888'}[sp['hat']]
    C.hat = ramp(sp['hat_color'] or hat_default, 'metal' if sp['hat'] == 'helmet' else 'cloth')
    C.hat2 = ramp('#a10203')
    C.gauntlet = bool(T.get('gauntlet'))
    eye = sp['eye_color']
    C.lash = flat(mix(shade(eye, 0.25), '#1f1a26', 0.6))
    C.pupil = flat(mix(shade(eye, 0.42), '#1f1a26', 0.35))
    C.iris = flat(mix(eye, C.pupil[1], 0.22))
    C.iris_hi = flat(mix(shade(eye, 1.25), '#ffffff', 0.32))
    C.white = flat('#ffffff')
    C.sclera = flat('#f3efee')
    C.blush = flat(mix(skin, '#e8686e', 0.34))
    C.lip = flat(mix(C.skin[3], '#8a3b3a', 0.22))
    C.mouth_in = flat('#6e2630')
    C.tongue = flat('#d2616a')
    C.hair_clip = wear.hat_clip(C)
    C.skull = {}
    return C


def _head(C):
    view = C.view
    st = hair.STYLES.get(C.spec['hair_style'])
    face.skull(C)
    ear_over = view == 'left' and (st is None or st['fringe'][18] > -6) and C.spec['hood'] is not True
    face.features(C)
    face.facial_hair(C)
    hair.render(C, 'front')
    if ear_over:
        face.side_ear(C)
    face.glasses(C)
    wear.hood(C, 'front')
    wear.hat(C)


def _merge_head(C, layer):
    R = C.rig
    C.cv.merge(layer, shear=R.tilt, pivot=C.hy + 9)


def _paint(C):
    cv, view, R = C.cv, C.view, C.rig
    slot = {nm: wear.arm_slot(C, nm) for nm in 'LR'}
    legs = sorted('LR', key=lambda nm: R.z['an' + nm])
    hair.render(C, 'back')
    wear.hood(C, 'back')
    if view == 'down':
        wear.cape(C, 'behind')
        _merge_head(C, C.hb)
        for nm in legs:
            wear.leg(C, nm)
        wear.skirt(C)
        for nm in 'LR':
            if slot[nm] == 'behind':
                wear.arm(C, nm)
        wear.torso(C)
        for nm in 'RL':
            if slot[nm] == 'body':
                wear.arm(C, nm)
        wear.cape(C, 'over')
        wear.satchel(C)
    elif view == 'up':
        for nm in 'LR':
            if slot[nm] == 'behind':
                wear.arm(C, nm)
        for nm in legs:
            wear.leg(C, nm)
        wear.skirt(C)
        wear.torso(C)
        for nm in 'LR':
            if slot[nm] == 'body':
                wear.arm(C, nm)
        wear.cape(C, 'over')
        wear.satchel(C)
        wear.prop(C, 'under')
    else:
        if slot['R'] != 'front':
            wear.arm(C, 'R')
        wear.cape(C, 'behind')
        _merge_head(C, C.hb)
        wear.leg(C, 'R')
        wear.leg(C, 'L')
        wear.skirt(C)
        wear.torso(C)
        wear.cape(C, 'over')
        wear.satchel(C)
    _head(C)
    # the head drops a soft shadow on the shoulders
    hm = C.hv.mask()
    cv.darken(sub(shift({k: 0 for k in hm}, 0, 2), hm), 1, cap_=2)
    _merge_head(C, C.hv)
    if view == 'left':
        if slot['R'] == 'front':
            wear.arm(C, 'R')
        wear.arm(C, 'L')
    else:
        for nm in 'LR':
            if slot[nm] == 'front':
                wear.arm(C, nm)
    wear.prop(C, 'over')


_cache = {}
_top = {}


def _key(sp):
    return tuple(sorted((k, str(v)) for k, v in sp.items()))


def render_phase(spec, anim='idle', direction='down', t=0.0):
    """Like render(), but at any phase t in [0, 1) of the animation (for more in-between frames)."""
    sp = normalise(spec)
    key = (_key(sp), anim, direction, round(t, 4))
    if key in _cache:
        return _cache[key].copy()
    view = 'left' if direction in ('left', 'right') else direction
    mirror = direction == 'right'
    P, ex = rig.pose(anim, t, view)
    if P['hop'] > 0:                                    # keep hats inside the frame when hopping
        k = _key(sp)
        if k not in _top:
            _top[k] = render_phase(spec, 'idle', 'down', 0.0).bbox()[1]
        P['hop'] = min(P['hop'], max(0, _top[k]))
    C = _context(sp, P, ex, view, mirror)
    _paint(C)
    img = C.cv.to_img()
    if len(_cache) > 4000:
        _cache.clear()
    _cache[key] = img
    return img.copy()


def render(spec, anim='idle', direction='down', frame=0):
    """-> px.Img, 32x48 RGBA, feet centred at x=16 with the soles on row 46."""
    n = ANIMS[anim]
    return render_phase(spec, anim, direction, (frame % n) / n)


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/chibi_b_test.png'
    from px import sheet
    sheet([render(CAST[k]) for k in CAST], 8, bg='#4a6b4f').scale(6).save(out)
    print(out)
