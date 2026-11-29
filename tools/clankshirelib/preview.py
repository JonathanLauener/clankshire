"""preview: pictures for humans of a figure (all slots, all directions, the close-up slots) and of a map (ground,
props, front, optionally collision and the dialog areas). Every function takes a formats.ThemeView."""
import os

import px
from px import Img

import bake
from formats import load_closeup, resolve_slot
from manifest import DEFAULT_TINT, collision_lines, map_lights

BG = '#4a6b4f'
LABEL = '#f4f1e4'


def character_sheet(view, cid, scale=3):
    sprite = view.sprite(cid)
    note = ''
    if sprite is None:
        fb = view.fallback_character()
        sprite = view.sprite(fb) if fb else None
        note = ' (ersatz: %s)' % fb
        if sprite is None:
            raise SystemExit('Figur "%s" hat kein Sprite und es gibt keine Platzhalter-Figur.' % cid)
    rows = sprite.rows()
    cw, ch = sprite.cell
    cols = max(len(sprite.anims[s][d]['cells']) for s, d in rows)
    lab = 2
    label_w = (max(len(s) + 1 + len(d) for s, d in rows) * 4 + 2) * lab
    pad = 4
    pkg = view.characters[cid]
    cu = None
    if pkg['data'] and pkg['data'].get('closeup') is not None:
        cu = load_closeup(pkg['data']['closeup'], pkg['dir'], pkg['file'])
    cu_rows = sorted(cu.anims) if cu else []
    cu_scale = max(1, scale // 2)
    W = label_w + cols * (cw * scale + pad) + pad
    if cu:
        label_w2 = (max(len(s) for s in cu_rows) * 4 + 2) * lab
        W = max(W, label_w2 + max(a['n'] for a in cu.anims.values()) * (cu.cell[0] * cu_scale + pad) + pad)
    top = 12 * lab
    H = top + len(rows) * (ch * scale + pad) + pad
    if cu:
        H += len(cu_rows) * (cu.cell[1] * cu_scale + pad) + pad
    out = Img(W, H, BG)
    px.text(out, 2, 2, '%s%s %dx%d' % (cid, note, cw, ch), LABEL, lab)
    for r, (slot, d) in enumerate(rows):
        y = top + r * (ch * scale + pad)
        px.text(out, 2, y + ch * scale // 2 - 5, '%s.%s' % (slot, d), LABEL, lab)
        a = sprite.anims[slot][d]
        for i in range(len(a['cells'])):
            x = label_w + i * (cw * scale + pad)
            out.rect(x, y, cw * scale, ch * scale, '#3f5a43')
            out.blit(sprite.frame(slot, d, i).scale(scale), x, y)
            ax, ay = sprite.anchor
            out.rect(x + ax * scale, y + ay * scale, scale, scale, '#ff3b3b')
    if cu:
        y0 = top + len(rows) * (ch * scale + pad) + pad
        for r, slot in enumerate(cu_rows):
            y = y0 + r * (cu.cell[1] * cu_scale + pad)
            px.text(out, 2, y + 2, slot, LABEL, lab)
            for i in range(cu.anims[slot]['n']):
                x = label_w2 + i * (cu.cell[0] * cu_scale + pad)
                out.rect(x, y, cu.cell[0] * cu_scale, cu.cell[1] * cu_scale, '#3f5a43')
                out.blit(cu.frame(slot, i).scale(cu_scale), x, y)
    return out


def _load(pkg, name):
    fn = (pkg['data'].get('layers') or {}).get(name)
    return Img.load(os.path.join(pkg['dir'], fn)) if fn else None


def map_picture(view, key, night=False, figures=False, collision=False, scale=1, areas=False):
    pkg = view.maps[key]
    d = pkg['data']
    t = d['tile']
    img = _load(pkg, 'ground')
    front = _load(pkg, 'front')
    if night:
        owner = view.content.view(pkg['theme'])
        tint = (owner.data.get('daynight') or {}).get('night_tint') or DEFAULT_TINT
        lights = [(x, y, r * t, c) for x, y, r, c in map_lights(d)]
        ng, nf = _load(pkg, 'night_ground'), _load(pkg, 'night_front')
        img = ng or bake.night_version(img, tint, lights)
        front = nf or (bake.night_version(front, tint, lights) if front is not None else None)
    items = []   # (y, x, image, left, top)
    for p in d.get('props') or []:
        im = Img.load(os.path.join(pkg['dir'], p['image']))
        n = p.get('frames', 1)
        fw = im.w // n
        a = p.get('anchor') or [fw // 2, im.h - 1]
        items.append((p['at_px'][1], p['at_px'][0], im.crop(0, 0, fw, im.h), p['at_px'][0] - a[0], p['at_px'][1] - a[1]))
    if figures:
        fb = view.fallback_character()
        sprite = view.sprite(fb) if fb else None
        if sprite:
            for pl in d.get('places') or []:
                for s in pl.get('spots') or []:
                    r = resolve_slot(sprite.anims, s.get('anim') or 'work.' + pl['kind'], s.get('face', 'down'))
                    if r is None:
                        continue
                    slot, face, _ = r
                    x, y = s['at'][0] * t + t // 2, s['at'][1] * t + t - 2
                    items.append((y, x, sprite.frame(slot, face, 0), x - sprite.anchor[0], y - sprite.anchor[1]))
    for _, _, im, x, y in sorted(items, key=lambda i: (i[0], i[1])):
        img.blit(im, x, y)
    if front is not None:
        img.blit(front, 0, 0)
    if collision:
        # one mark per blocked collision cell (collision_px drawing pixels, W1; without it one per tile)
        cp = d.get('collision_px') or t
        cp = cp if isinstance(cp, int) and cp >= 1 and t % cp == 0 else t
        mark = Img(cp, cp, (255, 40, 40, 110))
        for y, row in enumerate(collision_lines(pkg)):
            for x, ch in enumerate(row):
                if ch != '.':
                    img.blit(mark, x * cp, y * cp)
    if areas:
        for a in d.get('areas') or []:
            x, y, w, h = a['rect']
            for k in range(2):
                img.rect(x * t + k, y * t + k, w * t - 2 * k, 1, '#ffe14e')
                img.rect(x * t + k, (y + h) * t - 1 - k, w * t - 2 * k, 1, '#ffe14e')
                img.rect(x * t + k, y * t + k, 1, h * t - 2 * k, '#ffe14e')
                img.rect((x + w) * t - 1 - k, y * t + k, 1, h * t - 2 * k, '#ffe14e')
            px.text(img, x * t + 4, y * t + 4, a['id'], '#ffe14e', 1)
    for pl in d.get('places') or []:
        if pl.get('sign'):
            from formats import text_of
            px.text(img, pl['sign'][0] * t, pl['sign'][1] * t + 2, text_of(pl.get('name') or pl['id']), '#ffffff', 1)
    return img.scale(scale) if scale > 1 else img
