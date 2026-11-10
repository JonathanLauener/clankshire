#!/usr/bin/env python3
"""Compose layered LPC character sheets (palette recolour + z-ordered layers).

  lpc_compose.py <cast.json> <outdir> [anim ...]

cast.json: {"<name>": {"body": "male"|"female", "parts": [
              {"def": "hair/braids/hair_braid", "color": "dark_brown"},          # single-material recolour
              {"def": "head/heads/human/heads_human_male", "color": "olive"},    # color_1 of a multi recolour
              {"def": "headwear/accessories/glasses/facial_glasses", "variant": "black"}  # pre-coloured file
           ]}}
Output: <outdir>/<name>/<anim>.png (64x64 frames, rows up/left/down/right) + <outdir>/CREDITS.json.

Assets come from the Universal LPC Spritesheet Character Generator
(github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator; CC-BY-SA 3.0 / GPL 3.0 / OGA-BY 3.0,
per-file credits in each sheet definition). Downloads are cached in assets/lpc/cache/.
Needs ImageMagick (`magick`) for PNG decode/encode; everything else is stdlib.
"""
import json, os, subprocess, sys, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

RAW = "https://raw.githubusercontent.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator/master/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "assets", "lpc", "cache")
DEFAULT_ANIMS = ["walk", "idle", "slash", "sit", "emote", "jump", "spellcast"]
MISSING = set()


def fetch(path):
    """Return the local cache path of a repo file, or None if it does not exist upstream."""
    local = os.path.join(CACHE, path)
    if os.path.exists(local):
        return local
    if path in MISSING or os.path.exists(local + ".404"):
        return None
    os.makedirs(os.path.dirname(local), exist_ok=True)
    try:
        with urllib.request.urlopen(RAW + urllib.request.quote(path), timeout=30) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            MISSING.add(path)
            open(local + ".404", "w").close()
            return None
        raise
    with open(local, "wb") as f:
        f.write(data)
    return local


def load_json(path):
    local = fetch(path)
    if not local:
        raise SystemExit(f"missing upstream: {path}")
    with open(local) as f:
        return json.load(f)


def load_png(local):
    w, h = map(int, subprocess.check_output(["magick", "identify", "-format", "%w %h", local]).split())
    raw = subprocess.check_output(["magick", local, "-depth", "8", "RGBA:-"])
    return w, h, [raw[i:i + 4] for i in range(0, len(raw), 4)]


def save_png(path, w, h, pix):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    subprocess.run(["magick", "-size", f"{w}x{h}", "-depth", "8", "RGBA:-", "PNG32:" + path],
                   input=b"".join(pix), check=True)


def hexrgb(s):
    s = s.lstrip("#")
    return bytes(int(s[i:i + 2], 16) for i in (0, 2, 4))


_pal, _meta = {}, {}


def palette(material):
    if material not in _pal:
        _pal[material] = load_json(f"palette_definitions/{material}/{material}_ulpc.json")
        _meta[material] = load_json(f"palette_definitions/{material}/meta_{material}.json")
    return _pal[material], _meta[material]


def mapping(material, variant, base=None):
    """source colour (+-1 per channel) -> target colour, as an RGB-bytes dict."""
    pal, meta = palette(material)
    src, dst = pal[base or meta["base"]], pal[variant]
    m = {}
    for s, d in zip(src, dst):
        r, g, b = hexrgb(s)
        t = hexrgb(d)
        for dr in (-1, 0, 1):
            for dg in (-1, 0, 1):
                for db in (-1, 0, 1):
                    k = bytes((min(255, max(0, r + dr)), min(255, max(0, g + dg)), min(255, max(0, b + db))))
                    m.setdefault(k, t)
    return m


def recolor(pix, m):
    get = m.get
    return [(get(p[:3]) or p[:3]) + p[3:] if p[3] else p for p in pix]


def over(b, t):
    a = t[3]
    if a == 0:
        return b
    if a == 255 or b[3] == 0:
        return t
    ba, inv = b[3], 255 - a
    oa = a + ba * inv // 255
    return bytes((t[i] * a + b[i] * ba * inv // 255) // oa for i in range(3)) + bytes((oa,))


def part_layers(part, body):
    """-> list of (zPos, dir, recolour-maps, variant, definition)"""
    d = load_json(f"sheet_definitions/{part['def']}.json")
    maps = []
    rc = d.get("recolors")
    colors = part.get("colors") or ([part["color"]] if part.get("color") else [])
    if rc and colors:
        slots = [rc] if "material" in rc else [rc[k] for k in sorted(rc)]
        for slot, color in zip(slots, colors):
            if color:
                maps.append(mapping(slot["material"], color, slot.get("base")))
    out = []
    for k, layer in d.items():
        if k.startswith("layer_") and layer.get(body):
            out.append((layer["zPos"], layer[body], maps, part.get("variant"), d))
    return out


def compose(name, spec, anims, outdir, credits):
    layers = []
    for part in spec["parts"]:
        got = part_layers(part, spec["body"])
        if not got:
            print(f"  ! {name}: {part['def']} has no layer for body '{spec['body']}'")
        layers += got
    layers.sort(key=lambda l: l[0])
    for _, _, _, _, d in layers:
        for c in d.get("credits", []):
            credits.setdefault(c.get("file", "?"), {"authors": c.get("authors"), "licenses": c.get("licenses"), "urls": c.get("urls")})
    for anim in anims:
        files = []
        for z, path, maps, variant, _ in layers:
            p = path if path.endswith("/") else path + "/"
            files.append(f"spritesheets/{p}{anim}/{variant}.png" if variant else f"spritesheets/{p}{anim}.png")
        with ThreadPoolExecutor(8) as ex:
            locals_ = list(ex.map(fetch, files))
        base = None
        for (z, path, maps, variant, _), local in zip(layers, locals_):
            if not local:
                continue
            w, h, pix = load_png(local)
            for m in maps:
                pix = recolor(pix, m)
            if base is None:
                base = (w, h, pix)
            elif (w, h) != base[:2]:
                print(f"  ! {name}/{anim}: {path} is {w}x{h}, expected {base[0]}x{base[1]}; skipped")
            else:
                base = (w, h, [over(b, t) for b, t in zip(base[2], pix)])
        if base:
            save_png(os.path.join(outdir, name, anim + ".png"), *base)
            print(f"  {name}/{anim}.png {base[0]}x{base[1]}")


def main():
    cast = json.load(open(sys.argv[1]))
    outdir = sys.argv[2]
    anims = sys.argv[3:] or DEFAULT_ANIMS
    credits = {}
    for name, spec in cast.items():
        print(name)
        compose(name, spec, anims, outdir, credits)
    with open(os.path.join(outdir, "CREDITS.json"), "w") as f:
        json.dump(credits, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
