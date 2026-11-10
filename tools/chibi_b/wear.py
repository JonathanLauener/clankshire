"""wear: body, garments, cape, hood, hat, satchel and held props.

A garment is a dict of flags in TOPS / BOTTOMS; the generic torso(), arm() and leg() functions read
the flags, so a new garment is normally just a new table entry. Details are placed relative to the
torso anchor (tx = centre column, ty = first torso row, wy = waist row), so they follow the pose.
"""
import math

from core import GROUND, union, sub, inter, shift, lerp

TOPS = {
    # sleeve: 0..1 part of the arm covered; hem: px the garment hangs below the hip; flare: hem widening
    'tshirt':        dict(sleeve=0.42, neck='round'),
    'shirt':         dict(sleeve=1.0, neck='collar', placket=True, cuffs=0),
    'hoodie':        dict(sleeve=1.0, neck='hood', bulk=0.5, pocket=True, strings=True, cuffs=3, band=True),
    'tunic':         dict(sleeve=0.78, neck='v', belt=True, hem=2.6, flare=0.8, trim=True),
    'robe':          dict(sleeve=1.0, neck='v', sash=True, hem=8.4, flare=1.5, sleeve_flare=0.9, trim=True, front=True),
    'plate':         dict(sleeve=1.0, neck='gorget', material='metal', pauldron=True, belt=True, hem=1.6, flare=0.5,
                          ridge=True, gauntlet=True),
    'leather_apron': dict(sleeve=0.36, neck='round', apron=True, hem=0.4),
    'vest':          dict(sleeve=1.0, neck='collar', open=True, sleeve_ramp='top2'),
    # ---- extras beyond the required set
    'jacket':        dict(sleeve=1.0, neck='collar', open=True, bulk=0.4, hem=0.8, cuffs=3),
    'dress':         dict(sleeve=0.40, neck='round', hem=5.6, flare=2.2, sash=True),
    'tank':          dict(sleeve=0.0, neck='round'),
    'sweater':       dict(sleeve=1.0, neck='round', bulk=0.3, cuffs=3, band=True, stripes=True),
}
BOTTOMS = {
    'trousers':   dict(cover=1.0),
    'shorts':     dict(cover=0.5),
    'skirt':      dict(cover=0.0, skirt=4.2, flare=1.8),
    'armor_legs': dict(cover=1.0, material='metal', knee=True),
}


def limb(cv, a, b, c, r0, r1, r2):
    return union(cv.cap(a[0], a[1], r0, b[0], b[1], r1), cv.cap(b[0], b[1], r1, c[0], c[1], r2))


def _pt(a, b, t):
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t))


# ---------------------------------------------------------------- legs
def leg(C, nm):
    cv, R, bp, sp = C.cv, C.rig, C.bp, C.spec
    hip, kn, an = R.pt['hip' + nm], R.pt['kn' + nm], R.pt['an' + nm]
    r = bp['leg']
    B = BOTTOMS[sp['bottom']]
    side = C.view == 'left'
    end = (an[0], an[1] - 0.3)
    if side:
        shoe = cv.ell(an[0] - 1.0, an[1], r + 1.3, 1.75)
    else:
        shoe = cv.ell(an[0], an[1], r + 0.7, 1.75)
    cover = B['cover']
    if cover >= 1:
        cv.paint(limb(cv, hip, kn, end, r, r * 0.97, r * 0.92), C.bottom, line=True)
        if B.get('knee'):
            k = cv.ell(kn[0], kn[1] + 0.3, r * 0.75, 1.3)
            cv.paint(k, C.bottom, tone=0)
            cv.darken(shift(k, 0, 1), 1, only=(C.bottom,))
    else:
        bare = C.legwear or C.skin
        cv.paint(limb(cv, hip, kn, end, r * 0.86, r * 0.84, r * 0.78), bare)
        if cover > 0:
            cv.paint(cv.cap(hip[0], hip[1], r + 0.2, kn[0], kn[1] - 0.6, r + 0.35), C.bottom)
    if sp['boots']:
        top = _pt(kn, an, 0.45)
        cv.paint(cv.cap(top[0], top[1], r * 0.95 + 0.25, end[0], end[1], r * 0.95 + 0.1), C.shoes)
    cv.paint(shoe, C.shoes)
    # sole: darkest tone on the last row
    for (x, y) in shoe:
        if (x, y + 1) not in shoe and cv.p.get((x, y), (None,))[0] is C.shoes:
            cv.p[(x, y)] = (C.shoes, 3)


def skirt(C):
    cv, R, bp, sp = C.cv, C.rig, C.bp, C.spec
    B = BOTTOMS[sp['bottom']]
    if not B.get('skirt'):
        return
    pe = R.pt['pelvis']
    w = bp['depth'] if C.view == 'left' else bp['waist']
    y0 = pe[1] - 1.5
    s = cv.tube(pe[0], y0, w + 0.2, pe[0] + C.swing * 0.5, y0 + B['skirt'] + 1.5, w + B['flare'], rb=0.6)
    cv.paint(s, C.bottom)
    for (x, y) in s:                                   # pleats
        if (x + (0 if cv.m else 1)) % 3 == 0 and y > y0 + 2 and cv.p[(x, y)][1] == 1:
            cv.p[(x, y)] = (C.bottom, 2)


# ---------------------------------------------------------------- torso
def torso(C):
    cv, R, bp, sp = C.cv, C.rig, C.bp, C.spec
    T = TOPS[sp['top']]
    view = C.view
    ch, pe = R.pt['chest'], R.pt['pelvis']
    bulk = T.get('bulk', 0.0)
    if view == 'left':
        w0, w1 = bp['depth'] + bulk * 0.5, bp['depth'] * 0.94 + bulk * 0.5 + bp['belly'] * 0.4
    else:
        w0, w1 = bp['shw'] + bulk * 0.5, bp['waist'] + bulk * 0.5
    y0, y1 = ch[1] - 1.9, pe[1] + 0.9
    cx0, cx1 = ch[0], pe[0]
    if view == 'left' and bp['belly'] > 0:
        cx1 -= bp['belly'] * 0.8
    body = cv.tube(cx0, y0, w0, cx1, y1, w1, rt=2.2, rb=0.7)
    hem = T.get('hem', 0.0)
    step = abs(R.pt['anL'][0] - R.pt['anR'][0]) if view == 'left' else 0.0
    if hem:
        fl = T.get('flare', 0.0) + (step * 0.32 if hem > 3 else 0)
        bot = min(y1 + hem, GROUND - 1.6 - R.hop)
        sk = cv.tube(cx1, y1 - 1.2, w1, cx1 + C.swing * (0.5 if hem > 3 else 0.2), bot, w1 + fl, rb=0.9)
        body = union(body, sk)
    main = C.top2 if T.get('open') else C.top
    cv.paint(body, main)
    C.torso_shape = body
    tx = round(cx0)
    ty = math.ceil(y0 - 0.5)
    wy = round(pe[1] - 2.7)
    C.tx, C.ty, C.wy = tx, ty, wy
    bot_row = max(y for (_, y) in body)
    top = C.top

    def on(x, y):
        return (cv.PX(x), y) in body

    def put(x, y, r, t):
        if on(x, y):
            cv.dot(x, y, r, t)

    if T.get('open'):                                  # vest / jacket panels over the shirt
        def panel(x, y):
            return abs(x + 0.5 - cx0) > 1.1 + max(0.0, (ty + 6 - y)) * 0.42
        pan = cv.where(body, panel)
        cv.paint(pan, top)
        for (x, y) in pan:                             # inner edge of the panels
            ux = cv.PX(x)
            if not panel(ux + (1 if ux + 0.5 < cx0 else -1), y):
                cv.p[(x, y)] = (top, 2 if ux + 0.5 < cx0 else 0)
    if view == 'down':
        _front(C, T, tx, ty, wy, bot_row, put, on)
    elif view == 'up':
        _back(C, T, tx, ty, wy, bot_row, put, on)
    else:
        _side(C, T, tx, ty, wy, bot_row, put, on)
    if T.get('trim') and hem:
        for (x, y) in body:
            if y == bot_row - 1 and (x, y + 1) in body:
                cv.p[(x, y)] = (C.top2 if sp['top_color2'] else top, 1 if sp['top_color2'] else 0)
    if T.get('band'):
        for (x, y) in body:
            if (x, y + 1) not in body:
                cv.p[(x, y)] = (top, 3)


def _belt(C, T, tx, wy, put, w=7):
    cv = C.cv
    if T.get('belt'):
        for x in range(tx - w, tx + w):
            put(x, wy, C.leather, 2)
            if T.get('material') == 'metal':
                put(x, wy + 1, C.leather, 3)
    if T.get('sash'):
        for x in range(tx - w, tx + w):
            put(x, wy, C.top2, 1)
            put(x, wy + 1, C.top2, 2)


def _front(C, T, tx, ty, wy, bot_row, put, on):
    cv, sp, top = C.cv, C.spec, C.top
    neck = T.get('neck')
    skin = C.skin
    if neck in ('v', 'collar'):
        for x in range(tx - 2, tx + 2):
            put(x, ty, skin, 2)
        put(tx - 1, ty + 1, skin, 2)
        put(tx, ty + 1, skin, 2)
        if neck == 'collar':
            cr = C.top2 if T.get('open') else top
            for x, y in ((tx - 3, ty), (tx - 2, ty + 1), (tx - 3, ty + 1), (tx + 2, ty), (tx + 1, ty + 1), (tx + 2, ty + 1)):
                put(x, y, cr, 0)
            put(tx - 2, ty + 2, cr, 2)
            put(tx + 1, ty + 2, cr, 2)
        else:
            for x, y in ((tx - 3, ty), (tx - 2, ty + 1), (tx - 1, ty + 2), (tx + 2, ty), (tx + 1, ty + 1), (tx, ty + 2)):
                put(x, y, C.top2 if sp['top_color2'] else top, 1 if sp['top_color2'] else 2)
    elif neck == 'round':
        for x in range(tx - 2, tx + 2):
            put(x, ty, skin, 2)
        for x in range(tx - 2, tx + 2):
            put(x, ty + 1, top, 2)
    elif neck == 'gorget':
        for x in range(tx - 3, tx + 3):
            put(x, ty, top, 0 if x < tx else 1)
            put(x, ty + 1, top, 3)
    elif neck == 'hood':
        for s in (-1, 1):
            lump = cv.ell(tx + s * 3.6, ty + 0.6, 2.7, 1.9)
            cv.paint(lump, top, rim=True)
        for x in range(tx - 1, tx + 1):
            put(x, ty, skin, 2)
            put(x, ty + 1, top, 3)
    if T.get('placket'):
        for y in range(ty + 2, bot_row + 1):
            put(tx, y, top, 2)
        for y in range(ty + 3, bot_row, 3):
            put(tx - 1, y, top, 0)
    if T.get('strings'):
        for y in (ty + 2, ty + 3, ty + 4):
            put(tx - 2, y, C.bone, 1)
            put(tx + 1, y, C.bone, 1)
        put(tx - 2, ty + 4, C.bone, 2)
        put(tx + 1, ty + 4, C.bone, 2)
    if T.get('pocket'):
        for x in range(tx - 3, tx + 3):
            put(x, wy - 1, top, 2)
        for y in (wy, wy + 1):
            put(tx - 4, y, top, 2)
            put(tx + 3, y, top, 2)
    if T.get('stripes'):
        for y in range(ty + 3, bot_row, 3):
            for x in range(tx - 8, tx + 8):
                if on(x, y) and cv.ramp_at(x, y) is top:
                    put(x, y, C.top2, cv.p[(cv.PX(x), y)][1])
    if T.get('ridge'):
        for y in range(ty + 2, wy):
            put(tx - 1, y, top, 0)
            put(tx, y, top, 2)
        for x in (tx - 4, tx - 3, tx - 2, tx + 1, tx + 2, tx + 3):
            put(x, ty + 5, top, 2)
        put(tx - 4, ty + 3, top, 0)
        put(tx - 3, ty + 3, top, 0)
        for x in range(tx - 7, tx + 7):
            put(x, wy + 2, top, 2)
        for x in (tx - 3, tx + 2):
            put(x, wy + 3, top, 2)
    if T.get('front'):
        r2 = C.top2 if sp['top_color2'] else top
        t2 = 1 if sp['top_color2'] else 0
        for y in range(ty + 3, bot_row):
            put(tx - 1 if y < wy else tx, y, r2, t2)
    _belt(C, T, tx, wy, put)
    if T.get('belt'):
        put(tx - 1, wy, C.gold, 1)
        put(tx, wy, C.gold, 2)
    if T.get('sash'):
        put(tx + 2, wy + 2, C.top2, 1)
        put(tx + 2, wy + 3, C.top2, 2)
        put(tx + 3, wy + 2, C.top2, 2)
    if T.get('apron'):
        A = C.top2
        ap = union(cv.tube(tx, ty + 2, 3.8, tx, wy, 4.2, rt=0.8), cv.tube(tx, wy, 4.6, tx, bot_row + 3.4, 5.2, rb=1.2))
        cv.paint(ap, A)
        for x, y in ((tx - 4, ty + 1), (tx - 3, ty), (tx + 3, ty + 1), (tx + 2, ty)):
            cv.dot(x, y, A, 2)
        for x in range(tx - 5, tx + 5):
            if (cv.PX(x), wy) in ap:
                cv.dot(x, wy, A, 3)
        for x in range(tx - 2, tx + 2):
            cv.dot(x, wy + 3, A, 2)
        cv.dot(tx - 3, ty + 3, A, 0)
        cv.dot(tx - 2, ty + 3, A, 0)


def _back(C, T, tx, ty, wy, bot_row, put, on):
    cv, top = C.cv, C.top
    _belt(C, T, tx, wy, put)
    if T.get('neck') == 'hood' and not C.spec['hood']:
        hood = cv.ell(tx, ty + 2.6, 4.6, 3.4)
        cv.darken(shift(hood, 0, 1), 1)
        cv.paint(hood, top, rim=True)
        for x in range(tx - 2, tx + 2):
            cv.dot(x, ty + 1, top, 2)
    if T.get('ridge'):
        for x in range(tx - 7, tx + 7):
            put(x, ty + 5, top, 2)
            put(x, wy + 2, top, 2)
        for y in range(ty + 1, ty + 5):
            put(tx - 1, y, top, 2)
    if T.get('apron'):
        A = C.top2
        for i in range(0, 6):
            cv.dot(tx - 3 + i, ty + 1 + i, A, 2) if on(tx - 3 + i, ty + 1 + i) else None
            cv.dot(tx + 2 - i, ty + 1 + i, A, 2) if on(tx + 2 - i, ty + 1 + i) else None
        for x in range(tx - 7, tx + 7):
            put(x, wy, A, 2)
        cv.dot(tx - 1, wy + 1, A, 2)
        cv.dot(tx, wy + 2, A, 2)
    if T.get('stripes'):
        for y in range(ty + 3, bot_row, 3):
            for x in range(tx - 8, tx + 8):
                if on(x, y):
                    put(x, y, C.top2, cv.p[(cv.PX(x), y)][1])


def _side(C, T, tx, ty, wy, bot_row, put, on):
    cv, top = C.cv, C.top
    _belt(C, T, tx, wy, put)
    if T.get('belt'):
        put(tx - 4, wy, C.gold, 1)
    if T.get('neck') == 'hood' and not C.spec['hood']:
        hood = cv.ell(tx + 3.4, ty + 1.4, 2.8, 2.6)
        cv.paint(hood, top, rim=True)
    if T.get('ridge'):
        for x in range(tx - 6, tx + 6):
            put(x, wy + 2, top, 2)
    if T.get('apron'):
        A = C.top2
        body = C.torso_shape
        ap = cv.where(body, lambda x, y: x < tx - 1 and y >= ty + 2)
        ap = union(ap, cv.tube(tx - 2.6, wy, 1.6, tx - 2.8, bot_row + 3.4, 1.9, rb=0.8))
        cv.paint(ap, A)
        for x in range(tx - 6, tx + 6):
            put(x, wy, A, 3)
    if T.get('stripes'):
        for y in range(ty + 3, bot_row, 3):
            for x in range(tx - 8, tx + 8):
                if on(x, y):
                    put(x, y, C.top2, cv.p[(cv.PX(x), y)][1])
    if T.get('front'):
        r2 = C.top2 if C.spec['top_color2'] else top
        for y in range(ty + 3, bot_row):
            put(tx - 3 if y < wy else tx - 3, y, r2, 1 if C.spec['top_color2'] else 0)


# ---------------------------------------------------------------- arms
def arm(C, nm):
    cv, R, bp, sp = C.cv, C.rig, C.bp, C.spec
    T = TOPS[sp['top']]
    sh, el, wr, ha = R.pt['sh' + nm], R.pt['el' + nm], R.pt['wr' + nm], R.pt['ha' + nm]
    r = bp['arm']
    f = T['sleeve']
    fl = T.get('sleeve_flare', 0.0)
    bulk = T.get('bulk', 0.0) * 0.4
    rs = C.top2 if T.get('sleeve_ramp') == 'top2' else C.top
    hr = max(1.5, r * 0.98)
    hand = cv.ell(ha[0], ha[1], hr, hr)
    if f < 1:
        cv.paint(limb(cv, sh, el, wr, r * 0.92, r * 0.88, r * 0.82), C.skin)
    cv.paint(hand, rs if T.get('gauntlet') else C.skin, shift_=1 if T.get('gauntlet') else 0)
    sleeve = None
    if f >= 1:
        sleeve = limb(cv, sh, el, wr, r + 0.15 + bulk, r + 0.1 + bulk + fl * 0.45, r + 0.05 + bulk * 0.5 + fl)
    elif f > 0.5:
        p = _pt(el, wr, (f - 0.5) * 2)
        sleeve = limb(cv, sh, el, p, r + 0.2, r + 0.15, r + 0.15)
    elif f > 0:
        p = _pt(sh, el, f * 2)
        sleeve = cv.cap(sh[0], sh[1], r + 0.25, p[0], p[1], r + 0.3)
    if sleeve:
        cv.paint(sleeve, rs, line=True)
        cuffs = T.get('cuffs')
        if cuffs is not None and f >= 1:
            q = _pt(el, wr, 0.78)
            cuff = inter(cv.cap(q[0], q[1], r + 1.2, wr[0], wr[1], r + 1.2), sleeve)
            far = max(((x + 0.5 - cv.X(el[0])) ** 2 + (y + 0.5 - el[1]) ** 2 for (x, y) in cuff), default=0)
            for (x, y) in cuff:
                d = (x + 0.5 - cv.X(el[0])) ** 2 + (y + 0.5 - el[1]) ** 2
                if d > far * 0.62:
                    cv.p[(x, y)] = (rs, cuffs)
        if T.get('trim') and f < 1 and sp['top_color2']:
            pass
    if T.get('pauldron'):
        pa = cv.ell(sh[0], sh[1] - 0.1, r + 1.35, r + 0.95)
        cv.darken(shift(pa, 0, 1), 1, only=(rs,))
        cv.paint(pa, rs, rim=True)
    if T.get('gauntlet'):
        cv.dot(round(el[0] - 0.5), round(el[1] - 0.5), rs, 0) if not cv.m else None


def arm_slot(C, nm):
    """'behind' the torso, on the 'body', or in 'front' of the head."""
    R, view = C.rig, C.view
    ha = R.pt['ha' + nm]
    if ha[1] < C.hy + 7.5:
        return 'front'
    z = (R.z['el' + nm] + R.z['ha' + nm]) / 2
    if view == 'left':
        return 'body' if nm == 'L' else 'behind'
    return 'behind' if z < -0.9 else 'body'


# ---------------------------------------------------------------- cape, hood, satchel
def cape(C, phase):
    cv, R, bp, sp = C.cv, C.rig, C.bp, C.spec
    if not sp['cape']:
        return
    view = C.view
    ch, pe = R.pt['chest'], R.pt['pelvis']
    K = C.cape
    y0 = ch[1] - 1.2
    yb = GROUND - 4.2 - R.hop
    sw = C.swing
    hood_down = sp['hood'] == 'down'
    if view == 'down':
        if phase == 'behind':
            c = cv.tube(ch[0], y0, bp['shw'] + 1.7, pe[0] + sw * 0.4, yb, bp['shw'] + 3.0, rt=2.0, rb=1.4)
            cv.paint(c, K, shift_=1)
            for (x, y) in c:                           # folds of the lining
                if (x - cv.X(16)) % 4 == (2 if not cv.m else 1) and y > y0 + 6:
                    cv.p[(x, y)] = (K, 3)
        else:
            for nm in 'LR':
                sh = R.pt['sh' + nm]
                d = cv.ell(sh[0] + (0.3 if nm == 'R' else -0.3), sh[1] - 0.5, bp['arm'] + 1.3, 2.2)
                cv.paint(d, K)
            tx, ty = C.tx, C.ty
            if hood_down:
                roll = sub(cv.ell(tx, ty + 0.4, 6.4, 2.3), cv.ell(tx, ty - 0.6, 2.4, 1.6))
                cv.paint(roll, K, rim=True)
            cv.dots([(tx - 1, ty + 1), (tx, ty + 1)], C.gold, 1)
            cv.dots([(tx - 1, ty + 2), (tx, ty + 2)], C.gold, 2)
    elif view == 'up':
        if phase == 'over':
            c = cv.tube(ch[0], y0 - 0.4, bp['shw'] + 1.5, pe[0] + sw * 0.4, yb, bp['shw'] + 2.8, rt=2.6, rb=1.2)
            cv.paint(c, K)
            cxs = cv.X(16)
            for (x, y) in c:
                k = (x - cxs) % 5
                if y > y0 + 4 and (x, y + 1) in c:
                    if k == (1 if not cv.m else 3):
                        cv.p[(x, y)] = (K, 2)
                    elif k == (2 if not cv.m else 2) and cv.p[(x, y)][1] == 1 and x < cxs + 2:
                        cv.p[(x, y)] = (K, 0)
            if hood_down:
                hd = cv.ell(C.tx, C.ty + 2.4, 5.0, 3.6)
                cv.darken(shift(hd, 0, 1), 1)
                cv.paint(hd, K, rim=True)
    else:
        if phase == 'behind':
            d = bp['depth']
            c = cv.tube(ch[0] + d * 0.55, y0, 2.4, pe[0] + d * 0.8 + 1.2 + abs(sw) * 0.6 + R.P['lean'] * 0.5, yb, 2.9, rt=1.5, rb=1.2)
            cv.paint(c, K)
            for (x, y) in c:
                if (x + 1, y) in c and (x + 2, y) not in c and y > y0 + 5 and y % 2:
                    cv.p[(x, y)] = (K, 2)
        else:
            sh = R.pt['shL']
            dr = cv.ell(sh[0] + 0.6, sh[1] - 0.6, bp['arm'] + 1.6, 2.3)
            cv.paint(dr, K)
            if hood_down:
                hd = cv.ell(C.tx + 3.6, C.ty + 1.0, 3.0, 2.8)
                cv.paint(hd, K, rim=True)
            cv.dot(C.tx - 3, C.ty + 1, C.gold, 1)


def hood(C, phase):
    """Hood worn up (spec hood=True). Painted into the head canvases."""
    sp = C.spec
    if sp['hood'] is not True:
        return
    view, hx, hy = C.view, C.hx, C.hy
    K = C.cape if sp['cape'] else C.top
    if phase == 'back':
        cv = C.hb
        if view == 'down':
            cv.paint(cv.ell(hx, hy + 0.5, 11.2, 10.6, 2.2), K, shift_=1)
        return
    cv = C.hv
    if view == 'down':
        outer = cv.ell(hx, hy - 0.2, 11.2, 10.8, 2.2)
        win = cv.ell(hx, hy + 1.6, 8.3, 7.6, 2.3)
        h = sub(outer, win)
        h = cv.where(h, lambda x, y: y < hy + 7)
        cv.darken(sub(shift(h, 0, 1), h), 1)
        cv.paint(h, K)
        for (x, y) in h:                                # dark inner rim of the opening
            if any(k in win for k in ((x + 1, y), (x - 1, y), (x, y + 1))) and (x, y) not in win:
                cv.p[(x, y)] = (K, 3 if y > hy - 4 else 2)
    elif view == 'up':
        h = union(cv.ell(hx, hy - 0.2, 11.2, 10.8, 2.2), cv.cap(hx, hy + 6, 5.0, hx, hy + 12.5, 1.0))
        cv.paint(h, K)
        for y in range(hy - 6, hy + 8):
            cv.dot(hx, y, K, 2)
    else:
        outer = union(cv.ell(hx + 0.8, hy - 0.2, 11.0, 10.8, 2.2), cv.cap(hx + 8, hy + 2, 3.0, hx + 11.5, hy + 8, 0.8))
        win = cv.ell(hx - 5.5, hy + 1.8, 6.2, 7.4, 2.3)
        h = cv.where(sub(outer, win), lambda x, y: y < hy + 8 or x > hx + 2)
        cv.paint(h, K)
        for (x, y) in h:
            if any(k in win for k in ((x + 1, y), (x - 1, y), (x, y + 1))):
                cv.p[(x, y)] = (K, 3)


def satchel(C):
    cv, R, sp = C.cv, C.rig, C.spec
    if not sp['satchel']:
        return
    view = C.view
    tx, ty, wy = C.tx, C.ty, C.wy
    L = C.leather
    body = C.torso_shape
    if view == 'down':
        strap = inter(cv.cap(tx - 4.5, ty + 0.5, 0.75, tx + 4.5, wy + 1.5, 0.75), body)
        cv.paint(strap, L, tone=2)
        for (x, y) in strap:
            if (x - 1, y) not in strap and (x, y - 1) not in strap:
                cv.p[(x, y)] = (L, 1)
        bx, by = tx + 5.6, wy + 2.8
    elif view == 'up':
        strap = inter(cv.cap(tx + 4.5, ty + 0.5, 0.75, tx - 4.5, wy + 1.5, 0.75), body)
        cv.paint(strap, L, tone=2)
        bx, by = tx - 5.6, wy + 2.8
    else:
        strap = inter(cv.cap(tx - 2.5, ty + 0.5, 0.75, tx + 2.0, wy + 1.0, 0.75), body)
        cv.paint(strap, L, tone=2)
        bx, by = tx + 1.6, wy + 3.0
    bag = cv.ell(bx, by, 3.3, 3.0, 3.2)
    cv.darken(sub(shift(bag, 1, 1), bag), 1)
    cv.paint(bag, L, rim=True)
    ix, iy = round(bx - 0.5), round(by - 0.5)
    for dx in (-2, -1, 0, 1, 2):
        cv.dot(ix + dx, iy, L, 2)                       # flap edge
    cv.dot(ix, iy + 1, C.gold, 1)


# ---------------------------------------------------------------- hats
def hat_clip(C):
    """Rows of hair hidden by the hat."""
    kind = C.spec['hat']
    hy = C.hy
    if C.spec['hood'] is True:
        return lambda x, y: y >= hy - 7
    if kind == 'none':
        return None
    lim = {'cap': -4, 'straw': -5, 'helmet': -3}[kind]
    return lambda x, y: y >= hy + lim


def hat(C):
    cv, hx, hy, view = C.hv, C.hx, C.hy, C.view
    kind = C.spec['hat']
    if kind == 'none':
        return
    K = C.hat
    back = 0.8 if view == 'left' else 0.0
    if kind == 'cap':
        dome = cv.where(cv.ell(hx + back, hy - 3.2, 10.6 + back * 0.4, 8.6, 2.2), lambda x, y: y < hy - 3)
        cv.paint(dome, K)
        if view == 'down':
            visor = cv.where(cv.ell(hx, hy - 3.6, 8.6, 2.6), lambda x, y: y >= hy - 4)
            cv.darken(shift(visor, 0, 1), 1, only=(C.skin, C.hair))
            cv.paint(visor, K, shift_=1)
            for x in range(hx - 6, hx + 6):
                cv.dot(x, hy - 4, K, 0 if x < hx + 1 else 1)
            cv.dots([(hx - 1, hy - 8), (hx, hy - 8)], K, 0)
        elif view == 'left':
            visor = cv.cap(hx - 7, hy - 3.6, 1.2, hx - 13.5, hy - 2.8, 0.9)
            cv.paint(visor, K, shift_=1)
            for x in range(hx - 9, hx + 9):
                if cv.has(x, hy - 4) and cv.ramp_at(x, hy - 4) is K:
                    cv.dot(x, hy - 4, K, 2)
        else:
            for x in range(hx - 3, hx + 3):
                cv.dot(x, hy - 4, C.hair if C.spec['hair_style'] != 'bald' else C.skin, 2)
            for x in range(hx - 9, hx + 9):
                if cv.ramp_at(x, hy - 4) is K and not (hx - 3 <= x < hx + 3):
                    cv.dot(x, hy - 4, K, 2)
        cv.dot(hx - 4, hy - 9, K, 0)
        cv.dot(hx - 5, hy - 8, K, 0)
    elif kind == 'straw':
        brim = cv.ell(hx + back * 0.5, hy - 4.6, 13.4, 3.5)
        crown = cv.where(cv.ell(hx + back, hy - 6.0, 7.6, 6.2, 2.4), lambda x, y: y < hy - 5)
        cv.darken(sub(shift(brim, 0, 2), brim), 1, only=(C.skin, C.hair))
        cv.paint(brim, K)
        cv.paint(crown, K)
        for (x, y) in crown:
            if (x, y + 1) not in crown or (x, y + 2) not in crown:
                cv.p[(x, y)] = (C.hat2, 1 if (x, y + 1) in crown else 2)
        for (x, y) in brim:                              # weave
            if (x + y * 2) % 4 == 0 and cv.p.get((x, y), (None, 0)) == (K, 1):
                cv.p[(x, y)] = (K, 2 if y > hy - 5 else 0)
    elif kind == 'helmet':
        dome = cv.where(cv.ell(hx + back, hy - 1.6, 10.8 + back * 0.3, 10.2, 2.2), lambda x, y: y < hy - 1)
        cv.darken(shift(dome, 0, 1), 1, only=(C.skin, C.hair))
        cv.paint(dome, K, rim=True)
        for (x, y) in dome:
            if (x, y + 1) not in dome:
                cv.p[(x, y)] = (K, 3)
            elif (x, y + 2) not in dome:
                cv.p[(x, y)] = (K, 0 if (x - cv.X(hx)) < 0 else 1)
        if view == 'down':
            cv.paint(cv.box(hx - 1, hy - 1, hx, hy + 2), K, tone=1)
            cv.dots([(hx, hy - 1), (hx, hy), (hx, hy + 1), (hx, hy + 2)], K, 2)
            for y in range(hy - 10, hy - 2):
                cv.dot(hx - 1, y, K, 0)
                cv.dot(hx, y, K, 2)
        elif view == 'left':
            cv.paint(cv.box(hx - 10, hy - 1, hx - 9, hy + 2), K, tone=2)
        else:
            for y in range(hy - 10, hy - 2):
                cv.dot(hx - 1, y, K, 0)
                cv.dot(hx, y, K, 2)


# ---------------------------------------------------------------- props
def prop(C, phase):
    """Held things. phase 'under' = before the hands/arms, 'over' = after."""
    cv, R, view = C.cv, C.rig, C.view
    kind = C.ex.get('prop')
    if not kind:
        return
    if kind == 'hammer' and phase == 'over':
        h = R.pt['ha' + C.ex['hand']]
        a = math.radians(R.P['prop_a'])
        if view == 'left':
            dx, dy = -math.sin(a), math.cos(a)
        elif view == 'down':
            dx, dy = 0.0, math.cos(a) + math.sin(a) * 0.45
        else:
            dx, dy = 0.0, math.cos(a) - math.sin(a) * 0.45
        n = math.hypot(dx, dy) or 1.0
        ln = 6.5 * max(0.55, n)
        dx, dy = dx / n, dy / n
        x0, y0 = h[0] - dx * 1.2, h[1] - dy * 1.2
        x1, y1 = h[0] + dx * ln, h[1] + dy * ln
        shaft = cv.cap(x0, y0, 0.75, x1, y1, 0.75)
        cv.paint(shaft, C.wood)
        px_, py_ = -dy, dx
        head = union(cv.cap(x1 - px_ * 2.4, y1 - py_ * 2.4, 1.9, x1 + px_ * 2.4, y1 + py_ * 2.4, 1.9),
                     cv.cap(x1 - px_ * 3.0, y1 - py_ * 3.0, 1.3, x1 + px_ * 3.0, y1 + py_ * 3.0, 1.3))
        if view != 'left':
            head = cv.ell(x1, y1, 3.2, 2.2, 3.0)
        cv.darken(sub(shift(head, 1, 1), head), 1)
        cv.paint(head, C.iron, rim=True)
        hr = cv.ell(h[0], h[1], 1.6, 1.6)
        cv.paint(hr, C.skin if not C.gauntlet else C.top, shift_=1 if C.gauntlet else 0)
    elif kind == 'book':
        hl, hr_ = R.pt['haL'], R.pt['haR']
        mx, my = (hl[0] + hr_[0]) / 2, (hl[1] + hr_[1]) / 2
        if view == 'down' and phase == 'over':
            bx, by = round(mx), round(my - 0.8)
            cover = cv.box(bx - 5, by - 2, bx + 4, by + 2)
            cv.darken(sub(shift(cover, 0, 1), cover), 1)
            cv.paint(cover, C.book)
            for x in range(bx - 5, bx + 5):
                cv.dot(x, by - 3, C.bone, 1 if x % 2 else 2)
            for y in range(by - 3, by + 3):
                cv.dot(bx - 1, y, C.book, 3)
                cv.dot(bx, y, C.book, 2)
            cv.dots([(bx - 4, by - 1), (bx - 3, by - 1)], C.gold, 1)
            for p in (hl, hr_):
                cv.paint(cv.ell(p[0] + (1.2 if p[0] < mx else -1.2) * (1 if not cv.m else 1), p[1] + 0.2, 1.6, 1.6),
                         C.skin if not C.gauntlet else C.top)
        elif view == 'left' and phase == 'over':
            h = R.pt['haL']
            bx, by = h[0] - 0.5, h[1] - 0.5
            pages = cv.poly([(bx - 3.2, by - 4.2), (bx + 1.6, by - 2.6), (bx + 1.4, by + 0.6), (bx - 3.4, by - 0.6)])
            cover = cv.poly([(bx - 4.2, by - 3.8), (bx - 3.0, by - 4.4), (bx - 3.2, by + 0.2), (bx - 4.4, by + 0.6)])
            cv.paint(union(cover, shift(pages, 0, 1)), C.book)
            cv.paint(pages, C.bone)
            cv.paint(cv.ell(h[0], h[1] + 0.6, 1.6, 1.5), C.skin if not C.gauntlet else C.top)
        elif view == 'up' and phase == 'under':
            bx, by = round(mx), round(my - 2.0)
            for x in range(bx - 6, bx + 6):
                cv.dot(x, by, C.bone, 1)
