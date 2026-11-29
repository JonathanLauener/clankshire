"""manifest: bake all theme packages into build/ and write build/manifest.json (Spec 01 section 7).

build/manifest.json is an index; every theme entry is a file of its own, build/manifest/<id>.<hash>.json, named in
the index under "theme_files" (T5). load_built() reads both back as the one object, every theme under "themes".

Every theme appears in the manifest resolved against its chain (extends): its characters and maps (own and
inherited, each with "from": the theme it comes from), its merged settings and a map "from" of where each part
came from. Pictures are baked once per package that owns them and shared by every theme that inherits them:
build/themes/<theme>/characters/<id>/…, build/themes/<theme>/maps/<id>/…, build/themes/<theme>/dialog/…; fonts of
all themes in build/fonts/<name>.<hash>.<ext> (one flat folder, the app loads mods/clankshire/fonts/ without sub folders).

Same input gives byte-identical output. Unchanged packages are not baked again: a hash over the package files,
the scales and the baking code decides (kept in build/.cache.json). The check before baking (check.validate, the
slow part: every picture is decoded) is skipped when the whole content folder and the checking code are byte for
byte what the last successful build checked (key "valid" in build/.cache.json); `tools/clankshire validate` always
checks everything.
"""
import datetime
import json
import os

from px import Img

import bake
from check import validate
from formats import DIALOG_SLOTS, Content, closeup_factors, dialog_factors, load_closeup, load_sprite

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_TINT = '#2a3358'
SKIP_DIRS = {'__pycache__', '.git'}


# The mod reads build/manifest.json with readTextFile, which returns at most 1 MiB (herdr.d.ts, app 0.1.15) and cuts
# a bigger file silently: the world never loads (T4, 2026-11-13). The manifest is therefore split (T5): an index
# build/manifest.json with every field but "themes", which names one file per theme under "theme_files"
# (manifest/<id>.<hash>.json, the compact theme entry). Every file is written compact and must stay within the limit;
# the build warns from WARN_SHARE of it. load_built() puts the one object together again (Spec 01 section 7).
MOD_READ_LIMIT = 1 << 20
WARN_SHARE = 0.75
INDEX = 'manifest.json'
THEME_DIR = 'manifest'


def manifest_bytes(manifest):
    """A manifest file as written (index or theme file): compact JSON, UTF-8, one newline at the end."""
    return (json.dumps(manifest, separators=(',', ':'), ensure_ascii=False) + '\n').encode('utf-8')


class ManifestError(ValueError):
    """A theme file the index names is missing or broken (message names the file)."""


def split_manifest(manifest):
    """(index, {rel: bytes}): the index has every field of manifest in the same order, "themes" replaced by
    "theme_files" {id: "manifest/<id>.<hash>.json"}; each file holds manifest_bytes(themes[id])."""
    files, names = {}, {}
    for tid, entry in manifest['themes'].items():
        data = manifest_bytes(entry)
        rel = '%s/%s.%s.json' % (THEME_DIR, tid, bake.digest(data))
        files[rel] = data
        names[tid] = rel
    index = {}
    for k, v in manifest.items():
        if k == 'themes':
            index['theme_files'] = names
        else:
            index[k] = v
    return index, files


def assemble(index, read_theme):
    """The whole manifest from an index: read_theme(rel) -> text, UTF-8 bytes or None. An old manifest that still holds "themes"
    (no "theme_files") comes back unchanged. "themes" takes the place of "theme_files" (same key order as built)."""
    if not isinstance(index, dict) or 'theme_files' not in index:
        return index
    themes = {}
    for tid, rel in (index.get('theme_files') or {}).items():
        text = read_theme(rel)
        if text is None:
            raise ManifestError('build/%s fehlt (Theme %s): tools/clankshire build und install ausführen' % (rel, tid))
        try:
            if isinstance(text, bytes):
                text = text.decode('utf-8')
            themes[tid] = json.loads(text)
        except ValueError as e:  # UnicodeDecodeError is a ValueError too
            raise ManifestError('build/%s ist kaputt (Theme %s, %s): tools/clankshire build und install ausführen' % (rel, tid, e))
    out = {}
    for k, v in index.items():
        if k == 'theme_files':
            out['themes'] = themes
        else:
            out[k] = v
    return out


def load_built(build_dir):
    """The manifest of a bake in build_dir (build/ or an instance's data/clankshire/build/) as one object, every theme
    under "themes" (the object the build put together before splitting it). OSError when manifest.json is missing,
    ValueError when it is not JSON, ManifestError (a ValueError) when a theme file is missing or broken."""
    with open(os.path.join(build_dir, INDEX), encoding='utf-8') as f:
        index = json.load(f)

    def read_theme(rel):
        try:
            with open(os.path.join(build_dir, rel), 'rb') as f:
                return f.read()  # decoded by assemble, so a bad file is reported by name
        except OSError:
            return None
    return assemble(index, read_theme)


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


def check_hash(content_dir, code):
    """Hash of everything validate reads: the content folder and the checking code (with the baking code `code`)."""
    h = [code.encode()]
    for fn in ('check.py', 'collision.py', os.path.join('..', 'px.py')):
        with open(os.path.join(HERE, fn), 'rb') as f:
            h.append(f.read())
    h.append(tree_hash(content_dir).encode())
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


def file_hash(path):
    with open(path, 'rb') as f:
        return bake.digest(f.read())


class Out:
    """Writes files below the output folder and remembers which ones belong to the build."""

    def __init__(self, root):
        self.root = root
        self.keep = set()
        self.recorders = []              # sets that collect every path written while a part is baked (cache)

    def put(self, rel, data):
        path = os.path.join(self.root, rel)
        self.keep.add(rel)
        for r in self.recorders:
            r.add(rel)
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


def pic_files(out, img, stem, sub, factors):
    """{factor: path} of one picture written at every factor."""
    raw = bake.rgba(img)
    return {str(n): hashed(out, stem, n, bake.png_scaled(raw, img.w, img.h, n), sub=sub) for n in factors}


def dialog_pic(out, img, stem, sub, scales):
    """A picture of the dialog view: {"size": [w, h], "files": {factor: path}} at 1 .. K (formats.dialog_factors)."""
    return {'size': [img.w, img.h], 'files': pic_files(out, img, stem, sub, dialog_factors(img.w, img.h, scales))}


def strip(frames):
    """Frames side by side (one row)."""
    w, h = frames[0].w, frames[0].h
    im = Img(w * len(frames), h)
    for i, f in enumerate(frames):
        im.blit(f, i * w, 0)
    return im


# ----------------------------------------------------------------------------- figures
def char_sub(pkg):
    return 'themes/%s/characters/%s' % (pkg['theme'], pkg['key'])


def bake_picture(pkg, scales, out):
    """Sheet, default portrait and default close-up of the figure that owns picture data. -> fragment"""
    sprite = load_sprite(pkg['data']['sprite'], pkg['dir'], pkg['file'])
    sheet, anims, cols, rows = bake.canonical_sheet(sprite)
    raw = bake.rgba(sheet)
    sub = char_sub(pkg)
    sheets = {str(n): hashed(out, 'sheet', n, bake.png_scaled(raw, sheet.w, sheet.h, n), sub=sub) for n in scales}
    por = bake.default_portrait(sprite)
    pfiles = {str(n): hashed(out, 'portrait', n, bake.png_of(por, n), sub=sub) for n in scales}
    # close-up substitute (Spec 01 section 0): the idle frames facing down, enlarged by whole factors
    dirs = sprite.anims.get('idle') or {}
    d = 'down' if 'down' in dirs else next(iter(dirs))
    a = dirs[d]
    frames = [sprite.frame('idle', d, i) for i in range(len(a['cells']))]
    cu = {'size': list(sprite.cell), 'source': 'sprite',
          'anims': {'dialog.idle': dict(_timing(a, len(frames)), files=pic_files(out, strip(frames), 'closeup.dialog.idle', sub,
                                                                                    closeup_factors(sprite.cell[0], sprite.cell[1], scales)))}}
    return {'sprite': {'cell': list(sprite.cell), 'anchor': list(sprite.anchor), 'head_top': bake.head_top(sprite),
                       'cols': cols, 'rows': rows, 'sheets': sheets, 'anims': anims},
            'portrait': {'size': [por.w, por.h], 'files': pfiles}, 'closeup': cu}


def _timing(a, n):
    e = {'frames': n, 'fps': a['fps'], 'loop': a['loop']}
    if a.get('durations'):
        e['durations'] = list(a['durations'])
    return e


def bake_closeup(pkg, scales, out):
    """Own close-up: one strip per slot the dialog view uses (formats.DIALOG_SLOTS), every slot at the same whole
    factors (formats.closeup_factors). The other slots stay in the sources and are named under "unbaked"."""
    cu = load_closeup(pkg['data']['closeup'], pkg['dir'], pkg['file'], slots=DIALOG_SLOTS)
    w, h = cu.cell
    factors = closeup_factors(w, h, scales)
    anims = {}
    for slot, a in sorted(cu.anims.items()):
        if slot not in DIALOG_SLOTS:
            continue
        frames = [cu.frame(slot, i) for i in range(a['n'])]
        anims[slot] = dict(_timing(a, a['n']), files=pic_files(out, strip(frames), 'closeup.' + slot, char_sub(pkg), factors))
    return {'size': [w, h], 'source': 'closeup', 'form': cu.form, 'anims': anims,
            'unbaked': sorted(s for s in cu.anims if s not in DIALOG_SLOTS)}


def bake_portrait_file(pkg, scales, out):
    im = Img.load(os.path.join(pkg['dir'], pkg['data']['portrait']))
    return {'size': [im.w, im.h], 'files': pic_files(out, im, 'portrait', char_sub(pkg), scales)}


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


def map_sub(pkg):
    return 'themes/%s/maps/%s' % (pkg['theme'], pkg['key'])


def bake_map(pkg, scales, tint, out):
    data = pkg['data']
    t = data['tile']
    W, H = data['size'][0] * t, data['size'][1] * t
    sub = map_sub(pkg)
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
            stem = os.path.splitext(os.path.basename(p['image']))[0]
            cache[p['image']] = (im, pic_files(out, im, stem, sub + '/props', scales))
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
    mini_png = bake.png_of(mini)
    mini_rel = out.put(os.path.join(sub, 'mini.%s.png' % bake.digest(mini_png)), mini_png)
    # glow pictures per light radius (tiles)
    glows = {}
    for r in sorted({l[2] for l in map_lights(data)}):
        glows['%g' % r] = pic_files(out, bake.glow_image(r * t), 'glow_%g' % r, sub + '/glow', scales)
    # dialog view: background of the map and of its areas
    dbg = None
    if data.get('dialog_bg'):
        dbg = dialog_pic(out, Img.load(os.path.join(pkg['dir'], data['dialog_bg'])), 'dialog_bg', sub, scales)
    areas = []
    for a in data.get('areas') or []:
        e = {'id': a['id'], 'rect': list(a['rect']),
             'dialog_bg': dialog_pic(out, Img.load(os.path.join(pkg['dir'], a['dialog_bg'])), 'dialog_bg.' + a['id'], sub, scales)}
        if a.get('name') is not None:
            e['name'] = a['name']
        areas.append(e)
    frag = {'name': data['name'], 'tile': t, 'size': list(data['size']), 'collision': collision_lines(pkg),
            'collision_px': data.get('collision_px') or t,      # missing (or null, which validate rejects): the tile
            'spawns': data.get('spawns', {}), 'places': data.get('places', []), 'portals': data.get('portals', []),
            'points': data.get('points', {}), 'residents': data.get('residents', []), 'homes': data.get('homes', {}),
            'lights': data.get('lights', []), 'chunks': chunks, 'props': props_out,
            'mini': {'file': mini_rel, 'scale': scale}, 'glows': glows, 'dialog_bg': dbg, 'areas': areas}
    return frag


def weather_entry(w, bake_pic):
    """theme.weather for the manifest (E1, Spec 01 section 5): "kinds" as written, every layer with a picture as
    {"size": [cell, cell], "frames", "fps", "drift"?, "files": {N: file}}; layers without a picture are left out."""
    e = {k: v for k, v in w.items() if k != 'layers'}
    layers = {}
    for kind, spec in sorted((w.get('layers') or {}).items()) if isinstance(w.get('layers'), dict) else ():
        if not isinstance(spec, dict) or not isinstance(spec.get('image'), str) or not spec['image']:
            continue
        pic = bake_pic(spec['image'])
        frames = spec.get('frames', 1)
        le = {'size': [pic['w'] // frames, pic['h']], 'frames': frames, 'fps': spec.get('fps', 4), 'files': pic['files']}
        if spec.get('drift') is not None:
            le['drift'] = [list(p) for p in spec['drift']]
        layers[kind] = le
    if layers:
        e['layers'] = layers
    return e


def collision_lines(pkg):
    col = pkg['data']['collision']
    if isinstance(col, list):
        return list(col)
    im = Img.load(os.path.join(pkg['dir'], col))
    return [''.join('#' if im.p[y * im.w + x][3] >= 128 else '.' for x in range(im.w)) for y in range(im.h)]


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


THEME_COPY = ('cast', 'leader', 'messenger', 'fallback_character', 'player_character', 'map_template', 'activity_places',
              'activity_words', 'extra_name', 'lines', 'ui', 'daynight', 'weather', 'spritemaker', 'proplib', 'view')


def build(content_root, out_dir, scales=(2, 3), force=False, log=None, limit=None):
    """Bake everything. Returns {'manifest': dict (whole, every theme under "themes"), 'baked': [keys],
    'reused': [keys], 'files': [(rel, bytes)] of the manifest files (index first), 'warnings': [text]}.
    limit: the largest manifest file in bytes (default MOD_READ_LIMIT). Raises BuildError."""
    log = log or (lambda s: None)
    limit = MOD_READ_LIMIT if limit is None else limit
    content = content_root if isinstance(content_root, Content) else Content(content_root)
    cache_path = os.path.join(out_dir, '.cache.json')
    ch = code_hash()
    c = {}
    if os.path.isfile(cache_path) and not force:
        try:
            with open(cache_path, encoding='utf-8') as f:
                c = json.load(f)
        except ValueError:
            c = {}
    c = c if isinstance(c, dict) else {}
    valid = check_hash(content.root, ch)
    if c.get('valid') != valid:
        _, issues = validate(content)
        errors = [i for i in issues if i.level == 'error']
        if errors:
            raise BuildError(errors)
    else:
        log('Prüfung übersprungen: Inhalte und Prüfcode seit dem letzten Build unverändert')
    scales = tuple(scales)
    out = Out(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    old = c.get('entries', {}) if c.get('code') == ch else {}
    entries, baked, reused = {}, [], []
    skey = ','.join(str(n) for n in scales)

    def cached(key, src, fn):
        if key in entries:
            return entries[key]['frag']
        src = bake.digest((src + '|' + skey).encode())
        e = old.get(key)
        if e and e['src'] == src and all(out.exists(f) for f in e['files']):
            out.keep.update(e['files'])
            for r in out.recorders:
                r.update(e['files'])
            entries[key] = e
            reused.append(key)
            return e['frag']
        log('bake ' + key)
        rec = set()                      # every file this part writes, whatever key of the fragment names it
        out.recorders.append(rec)
        try:
            frag = fn()
        finally:
            out.recorders.pop()          # LIFO: nested parts (none today) end before their caller
        entries[key] = {'src': src, 'frag': frag, 'files': sorted(rec)}
        baked.append(key)
        return frag

    def picture(pkg):
        return cached('characters/%s/%s' % (pkg['theme'], pkg['key']), tree_hash(pkg['dir']),
                      lambda: bake_picture(pkg, scales, out))

    def theme_pic(ref, stem):
        """A picture a theme.json names ("<tid>/<rel>"), baked once for every theme that inherits it."""
        tid, rel = ref.split('/', 1)
        path = content.theme_file(ref)
        sub = os.path.join('themes', tid, os.path.dirname(rel)).rstrip('/')
        return cached('files/%s' % ref, file_hash(path), lambda: dialog_pic(out, Img.load(path), stem, sub, scales))

    def weather_pic(ref):
        """A weather strip (E1): a world picture, enlarged for every scale N like the props."""
        tid, rel = ref.split('/', 1)
        path = content.theme_file(ref)
        sub = os.path.join('themes', tid, os.path.dirname(rel)).rstrip('/')
        stem = os.path.splitext(os.path.basename(rel))[0]

        def bake_it():
            im = Img.load(path)
            return {'w': im.w, 'h': im.h, 'files': pic_files(out, im, stem, sub, scales)}
        return cached('weather/%s' % ref, file_hash(path), bake_it)

    def copy_file(ref):
        tid, rel = ref.split('/', 1)
        with open(content.theme_file(ref), 'rb') as f:
            return out.put('themes/%s/%s' % (tid, rel), f.read())

    fonts_of = {}
    for tid, t in sorted(content.themes.items()):
        lst = []
        fdir = os.path.join(t['dir'], 'fonts')
        if os.path.isdir(fdir):
            for fn in sorted(os.listdir(fdir)):
                if not fn.lower().endswith(('.ttf', '.otf', '.ttc')):
                    continue
                with open(os.path.join(fdir, fn), 'rb') as f:
                    data = f.read()
                stem, ext = os.path.splitext(fn)
                lst.append(out.put('fonts/%s.%s%s' % (stem, bake.digest(data), ext.lower()), data))
        fonts_of[tid] = lst

    themes_out = {}
    for tid in sorted(content.themes):
        v = content.view(tid)
        d = v.data
        chars = {}
        fb_owner = v.fallback_sprite_owner()
        for cid, pkg in sorted(v.characters.items()):
            cd = pkg['data']
            e = {'name': cd['name'], 'from': pkg['theme']}
            for k in ('role', 'tag_color', 'lines', 'greeting'):
                if cd.get(k) is not None:
                    e[k] = cd[k]
            if cd.get('persona'):
                with open(os.path.join(pkg['dir'], cd['persona']), 'rb') as f:
                    e['persona'] = out.put('%s/persona.md' % char_sub(pkg), f.read())
            owner = v.sprite_owner(cid)
            src = owner or fb_owner
            pic = picture(src) if src else None
            if pic:
                e['sprite'] = pic['sprite']
                e['sprite_from'] = '%s/%s' % (src['theme'], src['key'])
            e['fallback'] = owner is None
            if cd.get('portrait'):
                e['portrait'] = cached('portraits/%s/%s' % (pkg['theme'], cid), tree_hash(pkg['dir']),
                                       lambda p=pkg: bake_portrait_file(p, scales, out))
            elif pic:
                e['portrait'] = pic['portrait']
            if cd.get('closeup') is not None:
                cu = cached('closeups/%s/%s' % (pkg['theme'], cid), tree_hash(pkg['dir']), lambda p=pkg: bake_closeup(p, scales, out))
                e['closeup'] = dict(cu, **{'from': pkg['theme']})
            elif pic:
                e['closeup'] = dict(pic['closeup'], **{'from': src['theme']})
            chars[cid] = e
        maps = {}
        for key, pkg in sorted(v.maps.items()):
            owner_view = content.view(pkg['theme'])
            tint = (owner_view.data.get('daynight') or {}).get('night_tint') or DEFAULT_TINT
            frag = cached('maps/%s/%s' % (pkg['theme'], key), tree_hash(pkg['dir'], skip=('interiors',)) + tint,
                          lambda p=pkg, t=tint: bake_map(p, scales, t, out))
            maps[key] = dict(frag, **{'from': pkg['theme']})
        te = {'id': tid, 'name': d.get('name'), 'extends': d.get('extends'), 'chain': list(v.chain)}
        for k in THEME_COPY:
            if k in d:
                te[k] = d[k]
        dg = d.get('dialog') if isinstance(d.get('dialog'), dict) else {}
        dialog = {'bg': theme_pic(dg['bg'], 'bg') if isinstance(dg.get('bg'), str) else None}
        for k in ('box', 'bubble'):
            spec = dg.get(k)
            if isinstance(spec, dict) and isinstance(spec.get('image'), str):
                dialog[k] = dict(theme_pic(spec['image'], k), border=list(spec['border']))
            else:
                dialog[k] = None
        te['dialog'] = dialog
        te['title'] = theme_pic(d['title'], 'title') if isinstance(d.get('title'), str) else None
        if isinstance(d.get('weather'), dict):
            te['weather'] = weather_entry(d['weather'], weather_pic)
        te['sounds'] = {k: copy_file(x) for k, x in sorted((d.get('sounds') or {}).items()) if isinstance(x, str) and x}
        mu = dict(d.get('music') or {})
        for k in ('day', 'night'):
            if isinstance(mu.get(k), list):
                mu[k] = [copy_file(x) for x in mu[k] if isinstance(x, str)]
        te['music'] = mu
        fonts = []
        for t in reversed(v.chain):
            fonts += [f for f in fonts_of.get(t, []) if f not in fonts]
        te['fonts'] = fonts
        te['from'] = dict(v.origin)
        te['characters'] = chars
        te['maps'] = maps
        themes_out[tid] = te
    all_fonts = sorted({f for lst in fonts_of.values() for f in lst})
    manifest = {'format': 1, 'built': None, 'scales': list(scales), 'base_theme': content.base_theme(),
                'default_theme': content.default_theme(), 'fonts': all_fonts, 'themes': themes_out}
    prev_built, same = None, False
    if os.path.isfile(os.path.join(out_dir, INDEX)):
        try:
            prev = load_built(out_dir)               # old single file or index with theme files
            prev_built = prev.get('built')
            prev['built'] = None
            same = prev == manifest
        except (OSError, ValueError, AttributeError):
            pass
    manifest['built'] = _now(prev_built, same)
    index, theme_files = split_manifest(manifest)
    files = [(INDEX, manifest_bytes(index))] + sorted(theme_files.items())
    warnings = []
    too_big = []
    for rel, data in files:
        if len(data) > limit:
            too_big.append('build/%s wäre %d Bytes groß; der Mod liest Textdateien nur bis %d Bytes (readTextFile, '
                           'herdr.d.ts). Weniger Inhalte in diesem Theme bauen.' % (rel, len(data), limit))
        elif len(data) >= WARN_SHARE * limit:
            warnings.append('Warnung: build/%s hat %d Bytes, %d %% der Lesegrenze des Mods (%d Bytes)'
                            % (rel, len(data), len(data) * 100 // limit, limit))
    if too_big:
        raise BuildError(too_big)
    for rel, data in files[1:]:                       # theme files before the index that names them
        out.put(rel, data)
    out.put(INDEX, files[0][1])
    out.keep.add('.cache.json')
    out.put('.cache.json', (json.dumps({'code': ch, 'valid': valid, 'entries': entries}, indent=1) + '\n').encode('utf-8'))
    out.gc()
    return {'manifest': manifest, 'baked': baked, 'reused': reused,
            'files': [(rel, len(data)) for rel, data in files], 'warnings': warnings}
