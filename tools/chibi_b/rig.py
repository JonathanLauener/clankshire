"""rig: the tiny skeleton of the parametric chibi.

Character space: X = the character's right, Y = up, Z = forward (where the character looks).
A pose is a small dict of joint angles and offsets; every animation is a list of key poses that is
interpolated over the phase t in [0, 1), so any number of in-between frames can be rendered.
solve() turns build + pose + view into screen-space joints for one of the three drawn views
('down', 'up', 'left'; 'right' is 'left' on a mirrored canvas).
"""
import math

from core import GROUND, lerp

KZ = 0.45        # front/back views: one unit forward moves a point this far down the screen
KX = 0.20        # side view: the far side sits this much higher per unit of X

# ---------------------------------------------------------------- build
BUILDS = {       # shoulder half-width, chest, waist, hip joint offset, arm radius, leg radius, body depth
    'slim':   dict(shw=4.0, chest=3.8, waist=3.5, hipw=1.95, arm=1.4, leg=1.7, depth=3.5),
    'normal': dict(shw=4.7, chest=4.5, waist=4.3, hipw=2.2, arm=1.65, leg=1.9, depth=4.1),
    'broad':  dict(shw=6.0, chest=5.8, waist=5.7, hipw=2.7, arm=2.2, leg=2.35, depth=5.0),
}
_ORDER = ('slim', 'normal', 'broad')


def build_params(build='normal', height=1.0, belly=0.0):
    """build: 'slim' | 'normal' | 'broad' or any number 0..1 in between."""
    if isinstance(build, str):
        b = dict(BUILDS[build])
    else:
        f = max(0.0, min(1.0, float(build))) * 2
        a, c = (_ORDER[0], _ORDER[1]) if f <= 1 else (_ORDER[1], _ORDER[2])
        f = f if f <= 1 else f - 1
        b = {k: lerp(BUILDS[a][k], BUILDS[c][k], f) for k in BUILDS[a]}
    b['waist'] += belly * 1.6
    b['depth'] += belly * 1.2
    b['belly'] = belly
    b['height'] = height
    return b


# ---------------------------------------------------------------- poses
REST_ARM = (0, 9, 5, 5, 1.0)        # upper swing, upper abduction, forearm swing, forearm abduction, stretch
REST_LEG = (0.0, 0.0, 0.0)          # foot forward, foot lift, foot sideways


def _base(**kw):
    p = dict(hop=0.0, bob=0.0, squash=0.0, lean=0.0, sway=0.0, hx=0.0, hy=0.0, tilt=0.0, hz=0.0,
             aL=REST_ARM, aR=REST_ARM, lL=REST_LEG, lR=REST_LEG, prop_a=0.0, swing=0.0)
    p.update(kw)
    return p


def _mix(a, b, f):
    out = {}
    for k in a:
        va, vb = a[k], b[k]
        if isinstance(va, tuple):
            n = max(len(va), len(vb))
            va = tuple(va) + (1.0,) * (n - len(va))
            vb = tuple(vb) + (1.0,) * (n - len(vb))
            out[k] = tuple(lerp(x, y, f) for x, y in zip(va, vb))
        else:
            out[k] = lerp(va, vb, f)
    return out


def _keys(keys, t, loop=True):
    n = len(keys)
    f = (t % 1.0) * n
    i = int(f)
    f -= i
    f = f * f * (3 - 2 * f)                      # smoothstep between keys
    return _mix(keys[i % n], keys[(i + 1) % n] if loop else keys[min(i + 1, n - 1)], f)


def _walk(t, stride=3.1, swing=30, lift=1.9, bob=0.65, lean=0.4):
    a = 2 * math.pi * t
    c, s = math.cos(a), math.sin(a)
    fl, fr = swing * -c, swing * c               # left arm goes back when the left leg is in front
    return _base(
        bob=-0.25 - bob * math.cos(2 * a), lean=lean, swing=math.sin(a + 0.6) * 1.1,
        lL=(stride * c, max(0.0, -s) * lift, 0.0), lR=(-stride * c, max(0.0, s) * lift, 0.0),
        aL=(fl, 7, fl + 10 + max(0, fl) * 0.5, 4, 1.0), aR=(fr, 7, fr + 10 + max(0, fr) * 0.5, 4, 1.0))


def pose(anim, t, view='down'):
    """-> (pose dict, extras dict) for an animation at phase t (0..1)."""
    ex = dict(eyes='open', mouth=None, prop=None, hand='L' if view == 'left' else 'R', sit=False, brow=0)
    a = 2 * math.pi * t
    if anim == 'idle':
        k = 0.5 - 0.5 * math.cos(a)
        return _base(squash=k, aL=(0, 9 + 2 * k, 5, 5, 1.0), aR=(0, 9 + 2 * k, 5, 5, 1.0)), ex
    if anim == 'walk':
        return _walk(t), ex
    if anim == 'run':
        p = _walk(t, stride=4.2, swing=48, lift=3.0, bob=0.9, lean=1.6)
        p['aL'] = (p['aL'][0], 8, p['aL'][0] + 70, 0, 1.0)
        p['aR'] = (p['aR'][0], 8, p['aR'][0] + 70, 0, 1.0)
        return p, ex
    if anim == 'hammer':
        ex['prop'] = 'hammer'
        h = ex['hand']
        o = 'R' if h == 'L' else 'L'
        off = (38, 6, 72, -6, 1.0)               # the other hand steadies the workpiece
        keys = [
            {'a' + h: (70, 10, 150, 4, 1.0), 'a' + o: off, 'lean': -0.3, 'bob': 0.0, 'prop_a': 205, 'hz': 0.0},
            {'a' + h: (150, 14, 195, 6, 1.1), 'a' + o: off, 'lean': -0.9, 'bob': 0.4, 'prop_a': 238, 'hz': -0.4},
            {'a' + h: (52, 8, 84, 2, 1.1), 'a' + o: off, 'lean': 1.6, 'bob': -1.0, 'prop_a': 82, 'hz': 0.8},
            {'a' + h: (62, 8, 112, 2, 1.0), 'a' + o: off, 'lean': 0.7, 'bob': -0.4, 'prop_a': 130, 'hz': 0.3},
        ]
        st = dict(lL=(1.6, 0, 0.3), lR=(-1.6, 0, 0.3))
        return _keys([_base(**dict(st, **k)) for k in keys], t), ex
    if anim == 'read':
        ex['prop'] = 'book'
        ex['eyes'] = 'read0' if t < 0.5 else 'read1'
        k = 0.5 - 0.5 * math.cos(a)
        arm = (26, 4, 104, -36, 1.0)
        return _base(squash=k * 0.9, hy=1.0, hz=0.6, aL=arm, aR=arm), ex
    if anim == 'sit':
        ex['sit'] = True
        arm = (28, 8, 66, -14, 1.0)
        return _base(bob=-4.4, lL=(4.2, 0, 0.9), lR=(4.2, 0, 0.9), aL=arm, aR=arm, lean=0.3), ex
    if anim == 'jump':
        ex['mouth'] = 'open'
        keys = [
            _base(bob=-1.6, squash=1.0, aL=(-28, 14, -6, 8, 1.0), aR=(-28, 14, -6, 8, 1.0), lL=(0, 0, 0.5), lR=(0, 0, 0.5)),
            _base(hop=3.0, aL=(0, 128, 0, 150, 1.15), aR=(0, 128, 0, 150, 1.15), lL=(0, 0, 0.2), lR=(0, 0, 0.2)),
            _base(hop=4.6, aL=(0, 148, 0, 168, 1.2), aR=(0, 148, 0, 168, 1.2), lL=(0.5, 1.6, 1.0), lR=(0.5, 1.6, 1.0)),
            _base(hop=1.4, bob=-0.6, aL=(0, 96, 0, 120, 1.1), aR=(0, 96, 0, 120, 1.1), lL=(0, 0, 0.7), lR=(0, 0, 0.7)),
        ]
        ex['eyes'] = 'wide'
        return _keys(keys, t), ex
    if anim == 'cheer':
        ex['mouth'] = 'open'
        ex['eyes'] = 'happy' if t >= 0.5 else 'open'
        keys = [
            _base(aL=(0, 132, 0, 150, 1.15), aR=(0, 132, 0, 150, 1.15)),
            _base(hop=1.6, aL=(0, 150, 0, 172, 1.2), aR=(0, 150, 0, 172, 1.2), lL=(0, 0.6, 0.9), lR=(0, 0.6, 0.9)),
        ]
        return _keys(keys, t), ex
    if anim == 'wonder':
        ex['eyes'] = 'up'
        ex['mouth'] = 'o'
        ex['brow'] = 1
        k = 0.5 - 0.5 * math.cos(a)
        scratch = (10, 128 + 5 * k, 0, 186 - 6 * k, 1.42)
        other = (0, 16, 30, -30, 1.0)
        return _base(tilt=0.13, hx=-0.6, aR=scratch, aL=other, squash=k * 0.6), ex
    if anim == 'wave':
        k = 0.5 - 0.5 * math.cos(a)
        ex['mouth'] = 'smile'
        return _base(aR=(0, 120, 0, 150 + 40 * k, 1.25), squash=k * 0.6), ex
    if anim == 'talk':
        ex['mouth'] = 'open' if t >= 0.5 else 'smile'
        k = 0.5 - 0.5 * math.cos(a)
        return _base(aR=(30, 10, 95 + 20 * k, 10, 1.0), squash=k * 0.5), ex
    raise KeyError('unknown animation: %r' % (anim,))


# ---------------------------------------------------------------- solver
def _dir(theta, alpha, side):
    th, al = math.radians(theta), math.radians(alpha)
    return (side * math.sin(al), -math.cos(al) * math.cos(th), math.cos(al) * math.sin(th))


def project(view, p):
    X, Y, Z = p
    if view == 'down':
        return (16 - X, GROUND - Y + Z * KZ, Z)
    if view == 'up':
        return (16 + X, GROUND - Y - Z * KZ, -Z)
    return (16 - Z + X * 0.3, GROUND - Y, -X)


class Rig:
    """Screen-space joints for one frame. pt[name] = (x, y), z[name] = depth (bigger = nearer)."""

    def __init__(self, bp, P, ex, view):
        self.bp, self.P, self.ex, self.view = bp, P, ex, view
        hf = bp['height']
        ankle = 1.8
        leg = 8.4 * hf
        off = round(P['hop'] + P['bob'])
        hop = round(P['hop'])
        pel_y = ankle + leg + off
        sh_y = pel_y + 10.0 * hf - round(P['squash'])
        lean, sway = P['lean'], P['sway']
        J = {'pelvis': (0.0, pel_y, 0.0), 'chest': (sway, sh_y, lean), 'neck': (sway, sh_y + 1.3, lean),
             'head': (sway, sh_y + 10.8, lean * 0.8 + P['hz'] + (0.9 if view == 'left' else 0.0))}
        half = leg / 2 + 0.05
        for nm, side in (('L', -1), ('R', 1)):
            fz, lift, spread = P['l' + nm]
            hip = (side * bp['hipw'], pel_y, 0.0)
            foot = (side * (bp['hipw'] + spread), ankle + hop + lift, fz)
            dy, dz = foot[1] - hip[1], foot[2] - hip[2]
            d = math.hypot(dy, dz) or 1e-6
            mid = ((hip[0] + foot[0]) / 2, (hip[1] + foot[1]) / 2, (hip[2] + foot[2]) / 2)
            k = math.sqrt(max(0.0, half * half - (d / 2) ** 2))
            # knee bends forward: perpendicular to hip->foot, pointing to +Z
            ky, kz = -dz / d, dy / d
            if kz < 0:
                ky, kz = -ky, -kz
            J['hip' + nm], J['an' + nm] = hip, foot
            J['kn' + nm] = (mid[0], mid[1] + ky * k, mid[2] + kz * k)
            t1, a1, t2, a2 = P['a' + nm][:4]
            st = P['a' + nm][4] if len(P['a' + nm]) > 4 else 1.0
            sh = (side * (bp['shw'] + 0.55) + sway, sh_y - 0.9, lean)
            d1, d2 = _dir(t1, a1, side), _dir(t2, a2, side)
            l1, l2 = 3.5 * st * hf ** 0.5, 3.3 * st * hf ** 0.5
            el = tuple(sh[i] + d1[i] * l1 for i in range(3))
            wr = tuple(el[i] + d2[i] * l2 for i in range(3))
            J['sh' + nm], J['el' + nm], J['wr' + nm] = sh, el, wr
            J['ha' + nm] = tuple(wr[i] + d2[i] * 0.9 for i in range(3))
            J['d2' + nm] = d2
        self.J = J
        self.pt, self.z = {}, {}
        for k, p in J.items():
            if k.startswith('d2'):
                continue
            x, y, z = project(view, p)
            if view == 'left' and k[-1] in 'LR' and k[:2] in ('hi', 'kn', 'an'):
                y -= (p[0] + bp['hipw']) * KX              # far leg sits a little higher
            self.pt[k], self.z[k] = (x, y), z
        for nm in 'LR':                                    # feet never sink below the ground line
            x, y = self.pt['an' + nm]
            lim = GROUND - 1.75 - hop
            if y > lim:
                self.pt['an' + nm] = (x, lim)
                kx, ky = self.pt['kn' + nm]
                self.pt['kn' + nm] = (kx, ky - (y - lim) * 0.5)
        hx, hy = self.pt['head']
        self.hx = round(hx + P['hx'])
        self.hy = round(hy + P['hy'])
        self.tilt = P['tilt']
        self.hop = hop

    def side(self, name):
        """Which arm/leg is on the screen-left of the unmirrored view (for draw order)."""
        return self.z[name]
