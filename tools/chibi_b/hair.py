"""hair: one generic, parameter-driven hair renderer for all views.

A style is a dict (see STYLES). The same numbers drive the front, side and back view:

  top, side, back   volume in px above / beside / behind the skull
  fringe            20 numbers, one per pixel column from head-centre-10 to head-centre+9 in the FRONT view:
                    hair covers the rows above (eye_row - value). 0 = down to the eyes, 2 = eyebrows show,
                    5 = high hairline, negative = hangs lower (side locks: -3 ear, -8 chin, -14 chest).
  nape              how far the back hair hangs below the head centre (4 = short, 9 = chin, 18 = mid-back)
  tufts             [(angle, length, width), ...] spikes on the silhouette (angle 0 = straight up, + = right)
  parts             optional extras by name: 'ponytail', 'braid', 'bun', 'twintails', 'curls', 'crest'
  bald_above        (balding) no hair above this row offset; tone / shine flags for buzz cuts

To add a style: add one entry to STYLES. To add a new extra: write a function and register it in PARTS.
"""
import math

from core import lit, union, sub, ell, cap

RX, RY = 9.5, 9.0          # skull radii


def _lr(left):
    """Mirror a 10-value half profile into 20 columns."""
    return list(left) + list(reversed(left))


STYLES = {
    'bald': None,
    'buzz': dict(top=0.5, side=0.3, back=0.4, nape=5, buzz=True, shine=False,
                 fringe=[0, -1, 0, 2, 4, 5, 5, 6, 6, 6, 6, 6, 6, 5, 5, 4, 2, 0, -1, 0]),
    'balding': dict(top=0.0, side=1.2, back=0.9, nape=6, bald_above=-4, shine=False,
                    fringe=[-4, -4, -3, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, -3, -4, -4]),
    'short': dict(top=1.9, side=1.1, back=1.1, nape=7,
                  fringe=[-2, -3, -1, 1, 1, 2, 2, 2, 3, 3, 2, 2, 3, 4, 4, 4, 3, -1, -3, -2],
                  tufts=[(24, 1.0, 2.4)]),
    'parted': dict(behind=5, top=2.0, side=1.4, back=1.1, nape=8, part=12,
                   fringe=[-5, -5, -3, 0, 0, 0, 1, 1, 2, 3, 4, 5, 7, 5, 3, 2, 1, -3, -5, -5]),
    'messy': dict(behind=7, top=2.3, side=1.7, back=1.5, nape=8, jag=[0, 1, 2, 0, 1, 0, 2, 1],
                  fringe=[-5, -4, -4, 1, 0, 0, 2, 1, -1, -1, 0, 2, 1, 0, 0, 1, 1, -4, -4, -5],
                  tufts=[(-64, 2.0, 1.9), (-30, 2.3, 2.0), (6, 2.0, 1.9), (40, 2.4, 2.0), (72, 1.9, 1.8)]),
    'spiky': dict(top=2.0, side=1.0, back=1.2, nape=6, jag=[0, 2, 0, 1],
                  fringe=[-2, -2, 0, 2, 3, 2, 3, 4, 3, 2, 3, 4, 3, 2, 3, 3, 2, 0, -2, -2],
                  tufts=[(-72, 2.8, 1.8), (-42, 4.0, 2.0), (-12, 4.6, 2.1), (20, 4.2, 2.0), (50, 3.4, 1.9), (78, 2.4, 1.7)]),
    'bob': dict(behind=9, top=1.9, side=1.8, back=1.3, nape=9,
                fringe=[-9, -9, -8, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, -8, -9, -9]),
    'long': dict(behind=19, top=1.9, side=1.6, back=1.4, nape=19,
                 fringe=[-15, -15, -13, -1, 0, 0, 1, 1, 2, 3, 3, 2, 1, 1, 0, 0, -1, -13, -15, -15]),
    'ponytail': dict(top=1.5, side=0.9, back=0.9, nape=6, parts=['ponytail'],
                     fringe=[-2, -3, -2, 1, 1, 2, 2, 3, 3, 4, 4, 3, 3, 2, 2, 1, 1, -2, -3, -2]),
    'braid': dict(behind=5, top=1.7, side=1.3, back=1.0, nape=7, parts=['braid'],
                  fringe=[-6, -6, -4, 0, 0, 1, 1, 2, 2, 2, 2, 2, 1, 1, 0, 0, 0, -4, -6, -6]),
    'curly': dict(behind=7, top=2.6, side=2.0, back=1.8, nape=7, parts=['curls'], shine=False,
                  fringe=[-5, -5, -4, 0, 1, 1, 0, 1, 2, 1, 1, 2, 1, 0, 1, 1, 0, -4, -5, -5]),
    # ---- extras beyond the required set
    'afro': dict(behind=6, top=4.4, side=3.2, back=3.0, nape=6, parts=['curls'], shine=False,
                 fringe=[-3, -3, -2, 1, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3, 2, 2, 1, -2, -3, -3]),
    'bun': dict(top=1.4, side=0.8, back=0.8, nape=6, parts=['bun'],
                fringe=[-2, -3, -1, 1, 2, 3, 3, 4, 4, 4, 4, 4, 4, 3, 3, 2, 1, -1, -3, -2]),
    'twintails': dict(top=1.7, side=1.1, back=1.0, nape=6, parts=['twintails'],
                      fringe=[-3, -3, -2, 0, 0, 0, 1, 1, 0, 0, 1, 1, 1, 0, 0, 0, 0, -2, -3, -3]),
    'mohawk': dict(top=0.4, side=0.2, back=0.3, nape=5, buzz=True, shine=False, parts=['crest'],
                   fringe=[0, -1, 0, 3, 5, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 5, 3, 0, -1, 0]),
    'quiff': dict(top=3.2, side=0.8, back=1.0, nape=6,
                  fringe=[-2, -3, -1, 2, 3, 4, 4, 5, 5, 5, 5, 5, 4, 4, 3, 3, 2, -1, -3, -2],
                  tufts=[(-20, 1.8, 2.6), (6, 1.6, 2.6)]),
    'wavy': dict(behind=15, top=2.0, side=2.0, back=1.6, nape=15, jag=[0, 1, 2, 1], wave=True,
                 fringe=[-12, -12, -10, 0, 0, 1, 2, 2, 3, 3, 2, 1, 1, 0, 0, -1, -1, -10, -12, -12]),
}


# ---------------------------------------------------------------- helpers
def _relit(cv, shape, cx, cy, rx, ry):
    """Light the whole hair mass as one dome (so clumps share one light)."""
    cxs = cv.X(cx)
    out = {}
    for (x, y) in shape:
        dx = max(-1.0, min(1.0, (x + 0.5 - cxs) / rx))
        dy = (y + 0.5 - cy) / ry
        if dy > 0:
            dy = 0.10
        out[(x, y)] = lit(dx, dy)
    return out


def _profile(st, view, mirror):
    f = st['fringe']
    nape = st['nape']
    if view == 'down':
        return f
    jag = st.get('jag', [0, 0, 1, 0])
    if view == 'up':                          # rounded nape line: lowest in the middle
        out = [-(nape - jag[i % len(jag)] - round(((i - 9.5) / 9.5) ** 2 * 2.6)) for i in range(20)]
        out[0] = out[19] = min(out[0], f[0])
        out[1] = out[18] = min(out[1], f[1])
        return out
    out = []
    for i in range(20):                       # side view, facing left: column head-centre-10+i
        d = i - 10
        if d <= 0:                            # fringe centre at the brow, side lock just before the ear
            k = 10 + round((d + 10) / 8 * 7) if d <= -2 else 19 + d
            out.append(f[19 - k] if mirror else f[k])
        else:
            out.append(-(nape - jag[i % len(jag)]))
    return out


def _outer(cv, C, st, view):
    """Silhouette of the whole hair mass, ignoring where the face cuts into it."""
    hx, hy = C.hx, C.hy
    top, side, back = st['top'], st['side'], st['back']
    if view == 'left':
        cx, rx = hx + back / 2 - 0.1, RX + back / 2 + side * 0.25
    else:
        cx, rx = hx, RX + side
    ry = RY + top
    dome = cv.where(cv.ell(cx, hy, rx, ry, 2.15), lambda x, y: y < hy)
    length = max(st['nape'], -min(st['fringe'])) + 1
    taper = 1.2 if length > 10 else 0.4
    curtain = cv.tube(cx, hy, rx, cx, hy + length, rx - taper, rb=2.5 if length > 7 else 1.2)
    if st.get('wave'):
        curtain = cv.where(curtain, lambda x, y: abs(x + 0.5 - cx) < rx - 0.6 * (((y - hy) // 3) % 2))
    return union(dome, curtain), (cx, hy, rx, ry)


def _tufts(cv, C, st, view, dome):
    cx, cy, rx, ry = dome
    out = {}
    for ang, ln, w in st.get('tufts', ()):
        if view == 'up':
            ang = -ang
        a = math.radians(ang)
        x0, y0 = cx + (rx - 1.2) * math.sin(a), cy - (ry - 1.2) * math.cos(a)
        b = a * 1.12
        out.update(cv.cap(x0, y0, w, x0 + (ln + 1.2) * math.sin(b), y0 - (ln + 1.2) * math.cos(b), 0.35))
    return out


def _mask(cv, C, st, view, prof, outer):
    hx, hy = C.hx, C.hy
    ba = st.get('bald_above')

    def ok(x, y):
        i = x - (hx - 10)
        if i < 0 or i > 19:
            return False
        if ba is not None and y < hy + ba:
            return False
        return y < hy - prof[i]
    return cv.where(outer, ok)


def _shine(cv, C, shape, dome, st):
    """Broken highlight arc on the lit side of the dome (the classic chibi hair gloss)."""
    if st.get('shine') is False:
        return
    cx, cy, rx, ry = dome
    cxs = cv.X(cx)
    for (x, y) in shape:
        dx, dy = (x + 0.5 - cxs) / rx, (y + 0.5 - cy) / ry
        if dy > -0.25 or dx > 0.42 or dx < -0.80:
            continue
        r = math.hypot(dx, dy)
        col_ = int(x - cxs + 40)
        thick = 0.20 if dx < 0.05 else 0.11
        if 0.50 <= r < 0.50 + thick and col_ % 5 != 2:
            cv.p[(x, y)] = (C.hair, 0)


def _strands(cv, C, shape, prof, view):
    """Short dark lines above the steps of the hairline: separates the locks."""
    hx, hy = C.hx, C.hy
    for i in range(2, 17):
        a, b = prof[i], prof[i + 1]
        if abs(a - b) >= 1 and max(a, b) < 8 and min(a, b) > -6:
            x = hx - 10 + i                               # right edge of the left lock
            y0 = hy - max(a, b) - 1
            n = 3 if abs(a - b) >= 2 else 2
            for y in range(y0, y0 - n, -1):
                k = (cv.PX(x), y)
                if k in shape and cv.p.get(k, (None, 0))[1] < 2:
                    cv.p[k] = (C.hair, 2)


# ---------------------------------------------------------------- extras
def _ponytail(cv, C, st, view, phase, dome):
    hx, hy = C.hx, C.hy
    sw = C.swing
    if view == 'down' and phase == 'back':
        knot = cv.ell(hx + 3.5, hy - 10.6, 3.4, 2.6)
        tail = union(cv.cap(hx + 7.0, hy - 8.0, 2.6, hx + 11.2, hy - 2.0, 2.5),
                     cv.cap(hx + 11.2, hy - 2.0, 2.5, hx + 11.0 + sw, hy + 5.5, 1.9),
                     cv.cap(hx + 11.0 + sw, hy + 5.5, 1.9, hx + 9.6 + sw, hy + 10.5, 0.8))
        cv.paint(union(knot, tail), C.hair)
        cv.dots([(hx + 6, hy - 9), (hx + 7, hy - 8)], C.tie, 1)
    elif view == 'up' and phase == 'front':
        tail = union(cv.cap(hx, hy - 5.0, 3.0, hx + sw * 0.5, hy + 4.0, 2.7),
                     cv.cap(hx + sw * 0.5, hy + 4.0, 2.7, hx + sw, hy + 12.5, 1.1))
        cv.darken({(x + 1, y + 1): 0 for (x, y) in tail}, 1)
        cv.paint(tail, C.hair, rim=False)
        for y in range(hy - 2, hy + 9, 3):
            cv.dot(hx - 1, y, C.hair, 0)
        cv.dots([(hx - 2, hy - 5), (hx - 1, hy - 5), (hx, hy - 5), (hx + 1, hy - 5)], C.tie, 1)
        cv.dots([(hx - 2, hy - 4), (hx - 1, hy - 4), (hx, hy - 4), (hx + 1, hy - 4)], C.tie, 2)
    elif view == 'left' and phase == 'back':
        tail = union(cv.ell(hx + 8.6, hy - 6.6, 3.2, 3.0),
                     cv.cap(hx + 10.2, hy - 5.6, 2.6, hx + 13.2 - sw * 0.3, hy + 1.0, 2.5),
                     cv.cap(hx + 13.2 - sw * 0.3, hy + 1.0, 2.5, hx + 12.8 + sw, hy + 8.5, 1.0))
        cv.paint(tail, C.hair)
        cv.dot(hx + 12, hy - 3, C.hair, 0)
        cv.dot(hx + 13, hy - 1, C.hair, 0)
    elif view == 'left' and phase == 'front':
        cv.dots([(hx + 8, hy - 7), (hx + 9, hy - 6)], C.tie, 1)


def _braid(cv, C, st, view, phase, dome):
    hx, hy = C.hx, C.hy
    sw = C.swing

    def chain(x, y, n, dx=0.0):
        for i in range(n):
            r = 1.9 if i < n - 1 else 1.3
            seg = cv.ell(x + dx * i + (0.5 if i % 2 else -0.5), y + i * 2.4, r, 1.7)
            cv.paint(seg, C.hair, edge=2)
        cv.dot(round(x + dx * (n - 1)), round(y + (n - 1) * 2.4 - 2), C.tie, 1)
    if view == 'down' and phase == 'front':
        chain(hx + 7.0, hy + 6.0, 5, dx=-0.25 + sw * 0.15)
    elif view == 'up' and phase == 'front':
        chain(hx + 0.0, hy + 5.0, 6, dx=sw * 0.2)
    elif view == 'left' and phase == 'front':
        chain(hx + 9.0, hy + 5.0, 5, dx=0.2 + sw * 0.2)


def _bun(cv, C, st, view, phase, dome):
    hx, hy = C.hx, C.hy
    if view == 'down' and phase == 'back':
        cv.paint(cv.ell(hx, hy - 11.5, 4.2, 3.4), C.hair)
        cv.dot(hx - 2, hy - 13, C.hair, 0)
    elif view == 'up' and phase == 'front':
        b = cv.ell(hx, hy - 8.0, 4.4, 4.0)
        cv.darken({(x + 1, y + 1): 0 for (x, y) in b}, 1)
        cv.paint(b, C.hair, edge=2)
        cv.dots([(hx - 2, hy - 10), (hx - 1, hy - 10)], C.hair, 0)
    elif view == 'left' and phase == 'back':
        cv.paint(cv.ell(hx + 7.5, hy - 8.5, 4.0, 3.6), C.hair)
        cv.dot(hx + 6, hy - 10, C.hair, 0)


def _twintails(cv, C, st, view, phase, dome):
    hx, hy = C.hx, C.hy
    sw = C.swing

    def tail(x, s):
        t = union(cv.cap(x, hy - 2.0, 2.6, x + s * 2.2 + sw * 0.4, hy + 5.0, 2.8),
                  cv.cap(x + s * 2.2 + sw * 0.4, hy + 5.0, 2.8, x + s * 1.2 + sw, hy + 12.0, 1.0))
        cv.paint(t, C.hair)
        cv.dots([(round(x - 0.5), hy - 2), (round(x - 0.5), hy - 1)], C.tie, 1)
    if view in ('down', 'up') and phase == ('back' if view == 'down' else 'front'):
        tail(hx - 10.2, -1)
        tail(hx + 10.2, 1)
    elif view == 'left' and phase == 'front':
        tail(hx + 3.0, 1)


def _crest(cv, C, st, view, phase, dome):
    hx, hy = C.hx, C.hy
    if phase != 'front':
        return
    if view in ('down', 'up'):
        c = union(cv.cap(hx, hy - 6.0, 2.2, hx, hy - 12.5, 1.6), cv.tube(hx, hy - 9, 2.2, hx, hy - 3, 2.0))
        if view == 'up':
            c = union(c, cv.tube(hx, hy - 9, 2.2, hx, hy + 3, 1.6))
    else:
        c = union(*[cv.cap(hx - 7 + i * 3.2, hy - 7.5 + abs(i - 2) * 0.9, 2.0, hx - 7.6 + i * 3.4, hy - 12.5 + abs(i - 2) * 1.3, 0.5)
                    for i in range(6)])
        c = union(c, cv.cap(hx - 6, hy - 7.5, 1.6, hx + 9, hy - 3, 1.6))
    cv.paint(c, C.hair)
    for (x, y) in list(c)[::7]:
        if cv.p.get((x, y), (None, 3))[1] == 1:
            cv.p[(x, y)] = (C.hair, 0)


def _curls(cv, C, st, view, phase, dome):
    """Curl texture: little shadow hooks and light dots over the painted hair."""
    if phase != 'front':
        return
    for (x, y), (r, t) in list(cv.p.items()):
        if r is not C.hair:
            continue
        k = (x * 3 + y * 5) % 11
        if k == 0 and t < 2:
            cv.p[(x, y)] = (r, 2)
            if cv.p.get((x + 1, y + 1), (None, 0))[0] is r:
                cv.p[(x + 1, y + 1)] = (r, 2)
        elif k == 4 and t == 1 and cv.p.get((x + 1, y), (None, 0))[1] == 1 and (x - cv.X(C.hx)) < 3:
            cv.p[(x, y)] = (r, 0)


PARTS = {'ponytail': _ponytail, 'braid': _braid, 'bun': _bun, 'twintails': _twintails,
         'crest': _crest, 'curls': _curls}


def _bumpy(cv, shape, dome, r=1.9):
    """Curly silhouette: add small circles along the outer boundary."""
    cx, cy, rx, ry = dome
    out = dict(shape)
    edge = [(x, y) for (x, y) in shape if (x - 1, y) not in shape or (x + 1, y) not in shape or (x, y - 1) not in shape]
    for (x, y) in edge:
        if (x * 7 + y * 3) % 4 == 0:
            out.update(ell(x + 0.5, y + 0.5, r, r))
    return out


# ---------------------------------------------------------------- entry point
def render(C, phase):
    """phase 'back' = behind the skull, 'front' = over the face. Paints into C.hv."""
    st = STYLES.get(C.spec['hair_style'])
    if not st:
        return
    cv, view = (C.hb if phase == 'back' else C.hv), C.view
    hx, hy = C.hx, C.hy
    outer, dome = _outer(cv, C, st, view)
    prof = _profile(st, view, cv.m)
    clip = C.hair_clip                           # rows hidden under a hat / hood
    if phase == 'back':
        if view == 'down':
            # hair behind the head: only styles with `behind` show it next to the jaw
            low = st.get('behind', min(st['nape'], 3))
            back = cv.where(outer, lambda x, y: y < hy + low and y >= hy - 2)
            back = _relit(cv, back, *dome)
            cv.paint(back, C.hair, shift_=1)
        for nm in st.get('parts', ()):
            PARTS[nm](cv, C, st, view, phase, dome)
        return
    mask = _mask(cv, C, st, view, prof, outer)
    if st.get('bald_above') is None:
        mask = union(mask, _tufts(cv, C, st, view, dome))
    if 'curls' in st.get('parts', ()):
        keep = _mask(cv, C, st, view, [p - 1 for p in prof], union(outer, _bumpy(cv, outer, dome)))
        mask = union(mask, sub(_bumpy(cv, mask, dome), sub(outer, keep)))
        mask = cv.where(mask, lambda x, y: y < hy - prof[max(0, min(19, x - (hx - 10)))] + 1)
    if clip is not None:
        mask = cv.where(mask, clip)
    mask = _relit(cv, mask, *dome)
    hair = C.hair
    if st.get('buzz'):
        cv.paint(mask, C.buzz, edge=0)
    else:
        # the fringe drops a one-pixel shadow on the skin below it
        cv.darken({(x, y + 1): 0 for (x, y) in mask}, 1, only=(C.skin,), cap_=2)
        cv.paint(mask, hair)
        _shine(cv, C, mask, dome, st)
        if view != 'up':
            _strands(cv, C, mask, prof, view)
        else:
            for i in range(3, 17, 3):            # back view: lock lines rising from the nape
                x = hx - 10 + i
                y0 = hy - prof[i] - 2
                for y in (y0, y0 - 1, y0 - 2):
                    k = (cv.PX(x), y)
                    if k in mask and cv.p.get(k, (None, 0))[1] < 2:
                        cv.p[k] = (hair, 2)
    for nm in st.get('parts', ()):
        PARTS[nm](cv, C, st, view, phase, dome)
