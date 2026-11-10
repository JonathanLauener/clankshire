"""face: skull, ears, eyes, mouth, facial hair and glasses for the three drawn views.

Everything is placed relative to the head centre (C.hx, C.hy):
skull rows hy-9 .. hy+8, brows hy-2, eyes hy .. hy+3, mouth hy+6, chin hy+8.
"""
from core import union, sub, shift

# eye patterns: K lash, W glint, P pupil, I iris, i light iris, s white of the eye, . skin
EYES = {
    'big': {'open': ['KKK', 'WPP', 'PPI', 'III'], 'wide': ['KKK', 'WWP', 'PPI', 'III'],
            'up': ['KKK', 'WPP', 'IPP', 'sss'], 'read0': ['...', 'KKK', 'PPI', 'iii'], 'read1': ['...', 'KKK', 'IPP', 'iii'],
            'closed': ['...', '...', 'KKK', '...'], 'happy': ['...', '.K.', 'K.K', '...']},
    'normal': {'open': ['...', 'KKK', 'WPP', 'iIP'], 'wide': ['KKK', 'WPP', 'IPP', 'iiI'],
               'up': ['...', 'KKK', 'WPP', 'sss'], 'read0': ['...', '...', 'KKK', 'PiI'], 'read1': ['...', '...', 'KKK', 'IiP'],
               'closed': ['...', '...', 'KKK', '...'], 'happy': ['...', '.K.', 'K.K', '...']},
    'small': {'open': ['...', '.KK', '.WP', '.IP'], 'wide': ['.KK', '.WP', '.PP', '.iI'],
              'up': ['...', '.KK', '.WP', '.ss'], 'read0': ['...', '...', '.KK', '.PI'], 'read1': ['...', '...', '.KK', '.IP'],
              'closed': ['...', '...', '.KK', '...'], 'happy': ['...', '.K.', 'K.K', '...']},
}
SIDE_EYES = {
    'big': {'open': ['KK', 'WP', 'IP', 'iI'], 'closed': ['..', '..', 'KK', '..'], 'happy': ['..', '.K', 'K.', '..'],
            'read0': ['..', 'KK', 'PI', 'ii']},
    'normal': {'open': ['..', 'KK', 'WP', 'iP'], 'closed': ['..', '..', 'KK', '..'], 'happy': ['..', '.K', 'K.', '..'],
               'read0': ['..', '..', 'KK', 'Pi']},
    'small': {'open': ['..', 'KK', 'WP', 'IP'], 'closed': ['..', '..', 'KK', '..'], 'happy': ['..', '.K', 'K.', '..'],
              'read0': ['..', '..', 'KK', 'PI']},
}


def _eye(cv, C, x, y, rows):
    m = {'K': C.lash, 'W': C.white, 'P': C.pupil, 'I': C.iris, 'i': C.iris_hi, 's': C.sclera}
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch != '.':
                cv.dot(x + i, y + j, m[ch], 1)


def skull_shape(C):
    cv, hx, hy = C.hv, C.hx, C.hy
    p = {'slim': 2.2, 'normal': 2.3, 'broad': 2.5}.get(C.spec['build'], 2.3)
    if C.view == 'left':
        return cv.ell(hx, hy, 9.5, 9.0, 2.2)
    return cv.ell(hx, hy, 9.5, 9.0, p)


def skull(C):
    """Skin of the head: skull, ears and (front view) the whole face."""
    cv, hx, hy, view = C.hv, C.hx, C.hy, C.view
    sk = skull_shape(C)
    C.skull = sk
    if view == 'left':
        nose = cv.pts([(hx - 10, hy + 3), (hx - 10, hy + 4)])
        cv.paint(union(sk, nose), C.skin)
        return
    ears = union(cv.box(hx - 10, hy + 1, hx - 10, hy + 3), cv.box(hx + 9, hy + 1, hx + 9, hy + 3))
    cv.paint(ears, C.skin, tone=1)
    cv.paint(sk, C.skin)
    cv.dot(hx - 10, hy + 3, C.skin, 2)
    cv.dot(hx + 9, hy + 3, C.skin, 2)
    cv.dot(hx + 9, hy + 2, C.skin, 2)


def side_ear(C):
    cv, hx, hy = C.hv, C.hx, C.hy
    cv.paint(cv.box(hx + 1, hy + 1, hx + 3, hy + 3), C.skin, tone=1)
    cv.dots([(hx + 1, hy + 0), (hx + 2, hy + 0)], C.skin, 2)
    cv.dots([(hx + 2, hy + 2), (hx + 3, hy + 3), (hx + 3, hy + 2), (hx + 1, hy + 4), (hx + 2, hy + 4)], C.skin, 2)


def eye_box(C):
    """(x of the screen-left eye, x of the right eye, top row, width, height) of the drawn eyes."""
    size = C.spec['eyes']
    hx, hy = C.hx, C.hy
    top = hy if size == 'big' else hy + 1
    if C.view == 'left':
        return hx - 8, None, top, 2, hy + 4 - top
    return hx - 6, hx + 3, top, 3, hy + 4 - top


def features(C):
    """Brows, eyes, blush, mouth. Front and side view."""
    cv, hx, hy, view = C.hv, C.hx, C.hy, C.view
    sp, ex = C.spec, C.ex
    size = sp['eyes']
    state = ex['eyes']
    if view == 'up':
        return
    brow_y = hy - 2 + (1 if size != 'big' else 0) - (1 if state == 'wide' else 0)
    if sp['glasses'] != 'none':
        brow_y -= 1
    if view == 'down':
        pat = EYES[size].get(state) or EYES[size]['open']
        _eye(cv, C, hx - 6, hy, pat)
        _eye(cv, C, hx + 3, hy, pat)
        if sp['lashes'] and state not in ('closed', 'happy'):
            top = hy if pat[0] != '...' else hy + 1
            cv.dot(hx - 7, top, C.lash, 1)
            cv.dot(hx + 6, top, C.lash, 1)
        if sp['brows'] != 'none':
            lb = [(hx - 6, brow_y), (hx - 5, brow_y), (hx - 4, brow_y)]
            rb = [(hx + 3, brow_y - ex['brow']), (hx + 4, brow_y - ex['brow']), (hx + 5, brow_y - ex['brow'])]
            if sp['brows'] == 'thick':
                lb += [(hx - 7, brow_y + 1)]
                rb += [(hx + 6, brow_y + 1 - ex['brow'])]
            cv.dots(lb + rb, C.brow, 1)
        if sp['blush']:
            cv.dots([(hx - 8, hy + 4), (hx - 7, hy + 4), (hx + 6, hy + 4), (hx + 7, hy + 4)], C.blush, 1)
        if sp['freckles']:
            cv.dots([(hx - 7, hy + 5), (hx - 5, hy + 4), (hx + 4, hy + 4), (hx + 6, hy + 5)], C.skin, 2)
        if sp['age'] == 'old':
            cv.dots([(hx - 6, hy + 4), (hx - 5, hy + 4), (hx + 3, hy + 4), (hx + 4, hy + 4)], C.skin, 2)
        mouth = ex['mouth'] or sp['mouth']
        my = hy + 6
        if mouth == 'smile':
            cv.dots([(hx - 2, my - 1), (hx + 1, my - 1)], C.skin, 2)
            cv.dots([(hx - 1, my), (hx, my)], C.lip, 1)
        elif mouth == 'open':
            cv.dots([(hx - 1, my - 1), (hx, my - 1)], C.mouth_in, 1)
            cv.dots([(hx - 1, my), (hx, my)], C.tongue, 1)
        elif mouth == 'o':
            cv.dots([(hx - 1, my), (hx, my)], C.mouth_in, 1)
            cv.dots([(hx - 1, my - 1), (hx, my - 1)], C.lip, 1)
        elif mouth == 'frown':
            cv.dots([(hx - 1, my - 1), (hx, my - 1)], C.lip, 1)
            cv.dots([(hx - 2, my), (hx + 1, my)], C.skin, 2)
        else:
            cv.dots([(hx - 1, my), (hx, my)], C.lip, 1)
    else:
        pat = SIDE_EYES[size].get(state) or SIDE_EYES[size]['open']
        _eye(cv, C, hx - 8, hy, pat)
        if state not in ('closed', 'happy'):
            top = hy if pat[0] != '..' else hy + 1
            cv.dot(hx - 6, top, C.lash, 1)
        if sp['brows'] != 'none':
            cv.dots([(hx - 9, brow_y), (hx - 8, brow_y), (hx - 7, brow_y)], C.brow, 1)
        if sp['blush']:
            cv.dots([(hx - 6, hy + 4), (hx - 5, hy + 4)], C.blush, 1)
        mouth = ex['mouth'] or sp['mouth']
        if mouth in ('open', 'o'):
            cv.dots([(hx - 7, hy + 6), (hx - 6, hy + 6), (hx - 7, hy + 5)], C.mouth_in, 1)
        else:
            cv.dots([(hx - 6, hy + 6), (hx - 5, hy + 6)], C.lip, 1)


def facial_hair(C):
    cv, hx, hy, view = C.hv, C.hx, C.hy, C.view
    kind = C.spec['facial_hair']
    if kind == 'none' or view == 'up':
        return
    sk = C.skull
    H = C.hair
    if view == 'down':
        if kind == 'stubble':
            reg = cv.where(sk, lambda x, y: y >= hy + 7 or (y >= hy + 5 and abs(x + 0.5 - hx) > 4.6) or
                           (y == hy + 5 and abs(x + 0.5 - hx) < 3))
            cv.paint(reg, C.stubble)
        elif kind == 'moustache':
            cv.paint(cv.span(hy + 5, hx - 3, hx + 2), H, tone=1)
            cv.dots([(hx - 4, hy + 6), (hx - 3, hy + 6), (hx + 2, hy + 6), (hx + 3, hy + 6)], H, 2)
            cv.dots([(hx - 3, hy + 5), (hx - 2, hy + 5)], H, 0)
        elif kind == 'goatee':
            cv.paint(cv.span(hy + 5, hx - 2, hx + 1), H, tone=1)
            cv.paint(cv.box(hx - 2, hy + 7, hx + 1, hy + 9), H)
            cv.dots([(hx - 2, hy + 6), (hx + 1, hy + 6)], H, 2)
        elif kind == 'short_beard':
            reg = cv.where(union(sk, shift(sk, 0, 1)),
                           lambda x, y: (y >= hy + 7) or (y >= hy + 3 and abs(x + 0.5 - hx) > 5.5) or
                           (y == hy + 5 and abs(x + 0.5 - hx) < 3.5))
            cv.paint(reg, H)
            cv.dots([(hx - 3, hy + 6), (hx + 2, hy + 6)], H, 2)
        elif kind in ('full_beard', 'long_beard'):
            long_ = kind == 'long_beard'
            b = cv.ell(hx, hy + 6.3, 8.4, 7.2 if not long_ else 9.0, 2.4)
            if long_:
                b = union(b, cv.cap(hx, hy + 9, 4.2, hx, hy + 18, 1.2))
            b = cv.where(b, lambda x, y: y >= hy + 5 or (y >= hy + 2 and abs(x + 0.5 - hx) > 5.6))
            b = union(b, cv.where(sk, lambda x, y: y >= hy + 2 and abs(x + 0.5 - hx) > 6.5))
            cv.paint(b, H)
            # moustache lobes and the lower lip gap
            cv.dots([(hx - 3, hy + 5), (hx - 2, hy + 5), (hx + 1, hy + 5), (hx + 2, hy + 5)], H, 0)
            cv.dots([(hx - 1, hy + 6), (hx, hy + 6)], C.mouth_in, 1)
            cv.dots([(hx - 4, hy + 8), (hx - 1, hy + 10), (hx + 3, hy + 9), (hx + 1, hy + 12)], H, 2)
            cv.dots([(hx - 5, hy + 7), (hx - 3, hy + 9)], H, 0)
    else:
        front = lambda x, y: x <= hx + 0
        if kind == 'stubble':
            cv.paint(cv.where(sk, lambda x, y: y >= hy + 5 and x <= hx - 1), C.stubble)
        elif kind == 'moustache':
            cv.dots([(hx - 10, hy + 5), (hx - 9, hy + 5), (hx - 8, hy + 5), (hx - 7, hy + 5)], H, 1)
            cv.dots([(hx - 7, hy + 6)], H, 2)
        elif kind == 'goatee':
            cv.paint(cv.box(hx - 9, hy + 7, hx - 6, hy + 9), H)
        elif kind == 'short_beard':
            reg = cv.where(union(sk, shift(sk, 0, 1)), lambda x, y: x <= hx - 1 and (y >= hy + 7 or (y >= hy + 4 and x >= hx - 4)))
            cv.paint(reg, H)
            cv.dots([(hx - 10, hy + 5), (hx - 9, hy + 5), (hx - 8, hy + 5)], H, 1)
        elif kind in ('full_beard', 'long_beard'):
            long_ = kind == 'long_beard'
            b = cv.ell(hx - 4.6, hy + 6.6, 5.8, 7.0 if not long_ else 9.0, 2.3)
            if long_:
                b = union(b, cv.cap(hx - 6, hy + 9, 3.6, hx - 6.5, hy + 17, 1.1))
            b = cv.where(b, lambda x, y: y >= hy + 5 or (y >= hy + 3 and x >= hx - 3))
            cv.paint(b, H)
            cv.dots([(hx - 9, hy + 5), (hx - 8, hy + 5), (hx - 7, hy + 5)], H, 0)
            cv.dots([(hx - 7, hy + 8), (hx - 4, hy + 10), (hx - 6, hy + 11)], H, 2)


def glasses(C):
    cv, hx, hy, view = C.hv, C.hx, C.hy, C.view
    kind = C.spec['glasses']
    if kind == 'none' or view == 'up':
        return
    G = C.glass
    size = C.spec['eyes']
    top = hy - 1 if size == 'big' else hy
    bot = hy + 4
    if view == 'down':
        for ex in (hx - 6, hx + 3):
            l, r = ex - 1, ex + 3
            if kind == 'sun':
                cv.paint(cv.box(l, top, r, bot), G, tone=2)
                cv.dots([(l, top), (r, top), (l, bot), (r, bot)], C.skin, 1) if False else None
                cv.dots([(l + 1, top + 1), (l + 2, top + 2)], G, 0)
                continue
            ring = [(x, top) for x in range(l, r + 1)] + [(x, bot) for x in range(l, r + 1)] + \
                   [(l, y) for y in range(top, bot + 1)] + [(r, y) for y in range(top, bot + 1)]
            if kind == 'round':
                ring = [p for p in ring if p not in ((l, top), (r, top), (l, bot), (r, bot))]
            cv.dots(ring, G, 1)
            cv.dot(l + 1, top + 1, C.lens, 1) if False else None
        cv.dots([(hx - 2, top + 2), (hx - 1, top + 1), (hx, top + 1), (hx + 1, top + 2)], G, 1)
        cv.dots([(hx - 8, top + 1), (hx + 7, top + 1), (hx - 9, top + 1), (hx + 8, top + 1)], G, 1)
    else:
        l, r = hx - 9, hx - 5
        if kind == 'sun':
            cv.paint(cv.box(l, top, r, bot), G, tone=2)
            cv.dot(l + 1, top + 1, G, 0)
        else:
            ring = [(x, top) for x in range(l, r + 1)] + [(x, bot) for x in range(l, r + 1)] + \
                   [(l, y) for y in range(top, bot + 1)] + [(r, y) for y in range(top, bot + 1)]
            if kind == 'round':
                ring = [p for p in ring if p not in ((l, top), (r, top), (l, bot), (r, bot))]
            cv.dots(ring, G, 1)
        cv.dots([(x, top + 1) for x in range(r + 1, hx + 1)], G, 1)
