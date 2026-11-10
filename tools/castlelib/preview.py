"""preview: pictures for humans of a figure (all slots, all directions) and of a map (ground, props, front)."""
import os

import px
from px import Img

import bake
from formats import resolve_slot
from manifest import DEFAULT_TINT, map_lights

BG = '#4a6b4f'
LABEL = '#f4f1e4'


def character_sheet(content, cid, scale=3):
    sprite = content.sprite(cid)
    note = ''
    if sprite is None:
        fb = content.fallback_character()
        sprite = content.sprite(fb) if fb else None
        note = ' (ersatz: %s)' % fb
        if sprite is None:
            raise SystemExit('Figur "%s" hat kein Sprite und es gibt keine Platzhalter-Figur.' % cid)
    rows = sprite.rows()
    cw, ch = sprite.cell
    cols = max(len(sprite.anims[s][d]['cells']) for s, d in rows)
    lab = 2
    label_w = (max(len(s) + 1 + len(d) for s, d in rows) * 4 + 2) * lab
    pad = 4
    W = label_w + cols * (cw * scale + pad) + pad
    top = 12 * lab
    H = top + len(rows) * (ch * scale + pad) + pad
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
    return out


def _load(pkg, name):
    fn = (pkg['data'].get('layers') or {}).get(name)
    return Img.load(os.path.join(pkg['dir'], fn)) if fn else None


def map_picture(content, key, night=False, figures=False, collision=False, scale=1):
    pkg = content.maps[key]
    d = pkg['data']
    t = d['tile']
    img = _load(pkg, 'ground')
    front = _load(pkg, 'front')
    if night:
        tint = DEFAULT_TINT
        for th in content.themes.values():
            if (th['data'].get('daynight') or {}).get('night_tint'):
                tint = th['data']['daynight']['night_tint']
                break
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
        fb = content.fallback_character()
        sprite = content.sprite(fb) if fb else None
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
        mark = Img(t, t, (255, 40, 40, 110))
        for y, row in enumerate(d['collision'] if isinstance(d['collision'], list) else []):
            for x, ch in enumerate(row):
                if ch != '.':
                    img.blit(mark, x * t, y * t)
    for pl in d.get('places') or []:
        if pl.get('sign'):
            px.text(img, pl['sign'][0] * t, pl['sign'][1] * t + 2, pl['name'], '#ffffff', 1)
    return img.scale(scale) if scale > 1 else img
