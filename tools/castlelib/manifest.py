"""manifest: bake all packages into build/ and write build/manifest.json (Spec 01 section 7).

Same input gives byte-identical output. Unchanged packages are not baked again: a hash over the package files,
the scales and the baking code decides (kept in build/.cache.json).
"""
import datetime
import json
import os
import shutil

import px
from px import Img

import bake
from check import validate
from formats import Content, ContentError, load_json

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_TINT = '#2a3358'
SKIP_DIRS = {'__pycache__', '.git'}


class BuildError(Exception):
    def __init__(self, issues):
        super().__init__('\n'.join(str(i) for i in issues))
        self.issues = issues


def code_hash():
    h = []
    for fn in ('bake.py', 'formats.py', 'manifest.py'):
        with open(os.path.join(HERE, fn), 'rb') as f:
            h.append(f.read())
    return bake.digest(b'\0'.join(h))


def tree_hash(folder, skip=()):
    """Hash of names and bytes of all files below folder (sub folders named in skip are left out)."""
    parts = []
    for base, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and os.path.relpath(os.path.join(base, d), folder) not in skip)
        for fn in sorted(files):
            p = os.path.join(base, fn)
            with open(p, 'rb') as f:
                parts.append(os.path.relpath(p, folder).encode() + b'\0' + f.read())
    return bake.digest(b'\1'.join(parts))


class Out:
    """Writes files below the output folder and remembers which ones belong to the build."""

    def __init__(self, root):
        self.root = root
        self.keep = set()

    def put(self, rel, data):
        path = os.path.join(self.root, rel)
        self.keep.add(rel)
        if os.path.isfile(path):
            with open(path, 'rb') as f:
                if f.read() == data:
                    return rel
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(data)
        return rel

    def exists(self, rel):
        return os.path.isfile(os.path.join(self.root, rel))

    def gc(self):
        """Delete files and empty folders that no part of this build refers to."""
        for base, dirs, files in os.walk(self.root, topdown=False):
            for fn in files:
                rel = os.path.relpath(os.path.join(base, fn), self.root)
                if rel not in self.keep:
                    os.remove(os.path.join(base, fn))
            if base != self.root and not os.listdir(base):
                os.rmdir(base)


def hashed(out, stem, scale, data, ext='png', sub=''):
    """Write <stem>@<n>x.<hash>.<ext>; returns the path relative to the build folder."""
    name = '%s@%dx.%s.%s' % (stem, scale, bake.digest(data), ext)
    return out.put(os.path.join(sub, name) if sub else name, data)


# ----------------------------------------------------------------------------- figures
def bake_picture(content, owner, scales, out):
    """Sheet and default portrait of the figure that owns picture data. -> (fragment, files)"""
    sprite = content.sprite(owner)
    sheet, anims, cols, rows = bake.canonical_sheet(sprite)
    raw = bake.rgba(sheet)
    sub = 'characters/%s' % owner
    files, sheets = [], {}
    for n in scales:
        rel = hashed(out, 'sheet', n, bake.png_scaled(raw, sheet.w, sheet.h, n), sub=sub)
        sheets[str(n)] = rel
        files.append(rel)
    por = bake.default_portrait(sprite)
    pfiles = {}
    for n in scales:
        rel = hashed(out, 'portrait', n, bake.png_of(por, n), sub=sub)
        pfiles[str(n)] = rel
        files.append(rel)
    frag = {'sprite': {'cell': list(sprite.cell), 'anchor': list(sprite.anchor), 'head_top': bake.head_top(sprite),
                       'cols': cols, 'rows': rows, 'sheets': sheets, 'anims': anims},
            'portrait': {'size': [por.w, por.h], 'files': pfiles}}
    return frag, files


def bake_portrait_file(pkg, cid, scales, out):
    im = Img.load(os.path.join(pkg['dir'], pkg['data']['portrait']))
    raw = bake.rgba(im)
    files, pfiles = [], {}
    for n in scales:
        rel = hashed(out, 'portrait', n, bake.png_scaled(raw, im.w, im.h, n), sub='characters/%s' % cid)
        pfiles[str(n)] = rel
        files.append(rel)
    return {'size': [im.w, im.h], 'files': pfiles}, files


# ----------------------------------------------------------------------------- maps
def map_lights(data):
    """[(centre_x_px, centre_y_px, radius_tiles, colour)] from `lights` and the props' `light`."""
    t = data['tile']
    out = []
    for l in data.get('lights') or []:
        out.append((l['at'][0] * t + t / 2, l['at'][1] * t + t / 2, l['radius'], l.get('color', '#ffc94e')))
    for p in data.get('props') or []:
        l = p.get('light')
        if l:
            out.append((p['at_px'][0] + l.get('dx', 0), p['at_px'][1] + l.get('dy', 0), l['radius'], l.get('color', '#ffc94e')))
    return out


def bake_map(content, key, pkg, scales, tint, out):
    data = pkg['data']
    t = data['tile']
    W, H = data['size'][0] * t, data['size'][1] * t
    sub = 'maps/%s' % key
    files = []
    layers = data.get('layers') or {}

    def load(name):
        fn = layers.get(name)
        return Img.load(os.path.join(pkg['dir'], fn)) if fn else None

    ground, front = load('ground'), load('front')
    lights = [(x, y, r * t, c) for x, y, r, c in map_lights(data)]
    night_g = load('night_ground') or bake.night_version(ground, tint, lights)
    night_f = load('night_front') or (bake.night_version(front, tint, lights) if front is not None else None)
    chunks = {}
    for n in scales:
        per = {}
        for lname, img in (('ground', ground), ('front', front), ('night_ground', night_g), ('night_front', night_f)):
            lst = []
            if img is not None:
                raw = bake.rgba(img)
                for (x, y, w, h) in bake.chunk_boxes(W, H, n):
                    if lname.endswith('front') and bake.is_empty(raw, W, (x, y, w, h)):
                        continue
                    rel = hashed(out, '%s.%d_%d' % (lname, x, y), n, bake.png_scaled(raw, W, H, n, (x, y, w, h)), sub=sub)
                    files.append(rel)
                    lst.append({'file': rel, 'x': x, 'y': y, 'w': w, 'h': h})
            per[lname] = lst
        chunks[str(n)] = per
    # props
    props_out = []
    cache = {}
    for p in data.get('props') or []:
        nfr = p.get('frames', 1)
        if p['image'] not in cache:
            im = Img.load(os.path.join(pkg['dir'], p['image']))
            raw = bake.rgba(im)
            stem = os.path.splitext(os.path.basename(p['image']))[0]
            fl = {}
            for n in scales:
                rel = hashed(out, stem, n, bake.png_scaled(raw, im.w, im.h, n), sub=sub + '/props')
                fl[str(n)] = rel
                files.append(rel)
            cache[p['image']] = (im, fl)
        im, fl = cache[p['image']]
        e = {'id': p['id'], 'at_px': list(p['at_px']), 'anchor': list(p['anchor']) if p.get('anchor') else [im.w // nfr // 2, im.h - 1],
             'size': [im.w // nfr, im.h], 'frames': nfr, 'fps': p.get('fps', 8), 'files': fl}
        if p.get('light'):
            e['light'] = p['light']
        props_out.append(e)
    # minimap: ground, props (first frame, sorted by depth), front
    flat = ground.copy()
    for p, e in sorted(zip(data.get('props') or [], props_out), key=lambda z: (z[1]['at_px'][1], z[1]['at_px'][0])):
        im = cache[p['image']][0]
        fw = e['size'][0]
        flat.blit(im.crop(0, 0, fw, im.h), e['at_px'][0] - e['anchor'][0], e['at_px'][1] - e['anchor'][1])
    if front is not None:
        flat.blit(front, 0, 0)
    mini, scale = bake.minimap(flat)
    mini_rel = out.put(os.path.join(sub, 'mini.%s.png' % bake.digest(bake.png_of(mini))), bake.png_of(mini))
    files.append(mini_rel)
    # glow pictures per light radius (tiles)
    glows = {}
    radii = sorted({l[2] for l in map_lights(data)})
    for r in radii:
        g = bake.glow_image(r * t)
        raw = bake.rgba(g)
        per = {}
        for n in scales:
            rel = hashed(out, 'glow_%g' % r, n, bake.png_scaled(raw, g.w, g.h, n), sub=sub + '/glow')
            per[str(n)] = rel
            files.append(rel)
        glows['%g' % r] = per
    grid = collision_lines(pkg)
    frag = {'name': data['name'], 'tile': t, 'size': list(data['size']), 'collision': grid,
            'spawns': data.get('spawns', {}), 'places': data.get('places', []), 'portals': data.get('portals', []),
            'points': data.get('points', {}), 'residents': data.get('residents', []), 'homes': data.get('homes', {}),
            'lights': data.get('lights', []), 'chunks': chunks, 'props': props_out,
            'mini': {'file': mini_rel, 'scale': scale}, 'glows': glows}
    return frag, files


def collision_lines(pkg):
    col = pkg['data']['collision']
    if isinstance(col, list):
        return list(col)
    im = Img.load(os.path.join(pkg['dir'], col))
    return [''.join('#' if im.p[y * im.w + x][3] >= 128 else '.' for x in range(im.w)) for y in range(im.h)]


# ----------------------------------------------------------------------------- themes
def bake_theme(tid, pkg, out):
    d = {k: v for k, v in pkg['data'].items() if k != 'format'}
    files = []

    def copy_tree(sub):
        src = os.path.join(pkg['dir'], sub)
        if not os.path.isdir(src):
            return []
        got = []
        for base, dirs, names in os.walk(src):
            dirs.sort()
            for fn in sorted(names):
                p = os.path.join(base, fn)
                rel_in = os.path.relpath(p, pkg['dir'])
                with open(p, 'rb') as f:
                    got.append(out.put('themes/%s/%s' % (tid, rel_in), f.read()))
        return got

    for sub in ('sounds', 'music', 'ui'):
        files += copy_tree(sub)
    fonts = []
    fdir = os.path.join(pkg['dir'], 'fonts')
    if os.path.isdir(fdir):
        for fn in sorted(os.listdir(fdir)):
            with open(os.path.join(fdir, fn), 'rb') as f:
                fonts.append(out.put('fonts/' + fn, f.read()))
    d['fonts'] = fonts
    pre = 'themes/%s/' % tid
    d['sounds'] = {k: pre + v for k, v in (d.get('sounds') or {}).items() if v}
    m = d.get('music') or {}
    d['music'] = {k: ([pre + x for x in v] if isinstance(v, list) else v) for k, v in m.items()}
    return d


# ----------------------------------------------------------------------------- build
def _now(prev_built, same):
    sde = os.environ.get('SOURCE_DATE_EPOCH')
    if sde:
        t = datetime.datetime.fromtimestamp(int(sde), datetime.timezone.utc)
    elif same and prev_built:
        return prev_built
    else:
        t = datetime.datetime.now(datetime.timezone.utc)
    return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def build(content_root, out_dir, scales=(2, 3), force=False, log=None):
    """Bake everything. Returns {'manifest': dict, 'baked': [keys], 'reused': [keys]}. Raises BuildError."""
    log = log or (lambda s: None)
    content = Content(content_root)
    _, issues = validate(content)
    errors = [i for i in issues if i.level == 'error']
    if errors:
        raise BuildError(errors)
    scales = tuple(scales)
    out = Out(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    cache_path = os.path.join(out_dir, '.cache.json')
    ch = code_hash()
    old = {}
    if os.path.isfile(cache_path) and not force:
        try:
            with open(cache_path, encoding='utf-8') as f:
                c = json.load(f)
            if c.get('code') == ch:
                old = c.get('entries', {})
        except ValueError:
            pass
    entries, baked, reused = {}, [], []
    skey = ','.join(str(n) for n in scales)

    def cached(key, src, fn):
        src = bake.digest((src + '|' + skey).encode())
        e = old.get(key)
        if e and e['src'] == src and all(out.exists(f) for f in e['files']):
            out.keep.update(e['files'])
            entries[key] = e
            reused.append(key)
            return e['frag']
        log('bake ' + key)
        frag, files = fn()
        entries[key] = {'src': src, 'frag': frag, 'files': files}
        baked.append(key)
        return frag

    themes = {tid: p for tid, p in sorted(content.themes.items())}
    fb = content.fallback_character()
    owners = sorted({content.sprite_owner(cid) for cid in content.characters} - {None})
    pics = {}
    for o in owners:
        pkg = content.characters[o]
        src = tree_hash(pkg['dir'])
        pics[o] = cached('characters/' + o, src, lambda o=o: bake_picture(content, o, scales, out))
    chars = {}
    for cid, pkg in sorted(content.characters.items()):
        d = pkg['data']
        e = {'name': d['name']}
        for k in ('role', 'greeting', 'tag_color'):
            if d.get(k):
                e[k] = d[k]
        if d.get('persona'):
            with open(os.path.join(pkg['dir'], d['persona']), 'rb') as f:
                e['persona'] = out.put('characters/%s/persona.md' % cid, f.read())
        owner = content.sprite_owner(cid)
        pic = pics.get(owner) or (pics.get(content.sprite_owner(fb)) if fb else None)
        if pic:
            e['sprite'] = pic['sprite']
        if d.get('portrait'):
            src = tree_hash(pkg['dir'])
            e['portrait'] = cached('portraits/' + cid, src, lambda p=pkg, c=cid: bake_portrait_file(p, c, scales, out))
        elif pic:
            e['portrait'] = pic['portrait']
        chars[cid] = e
    first_theme = next(iter(themes.values()), None)
    maps = {}
    for key, pkg in sorted(content.maps.items()):
        tint = DEFAULT_TINT
        owner_theme = next((t for t in themes.values() if t['data'].get('map_template') == key.split('/')[0]), first_theme)
        if owner_theme and (owner_theme['data'].get('daynight') or {}).get('night_tint'):
            tint = owner_theme['data']['daynight']['night_tint']
        maps[key] = cached('maps/' + key, tree_hash(pkg['dir'], skip=('interiors',)) + tint,
                           lambda k=key, p=pkg, t=tint: bake_map(content, k, p, scales, t, out))
    tmanifest = {tid: bake_theme(tid, p, out) for tid, p in themes.items()}
    manifest = {'format': 1, 'built': None, 'scales': list(scales), 'characters': chars, 'maps': maps, 'themes': tmanifest}
    man_path = os.path.join(out_dir, 'manifest.json')
    prev_built, same = None, False
    if os.path.isfile(man_path):
        try:
            with open(man_path, encoding='utf-8') as f:
                prev = json.load(f)
            prev_built = prev.get('built')
            prev['built'] = None
            same = prev == manifest
        except ValueError:
            pass
    manifest['built'] = _now(prev_built, same)
    out.put('manifest.json', (json.dumps(manifest, indent=1, ensure_ascii=False) + '\n').encode('utf-8'))
    out.keep.add('.cache.json')
    out.put('.cache.json', (json.dumps({'code': ch, 'entries': entries}, indent=1) + '\n').encode('utf-8'))
    out.gc()
    return {'manifest': manifest, 'baked': baked, 'reused': reused}

