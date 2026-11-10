"""px: dependency-free pixel-art helpers (RGBA images, PNG io, drawing primitives, tiny font, props).

Only the Python standard library. Colours are (r, g, b, a) tuples; every function also accepts
'#rgb', '#rrggbb', '#rrggbbaa' strings or 3-tuples.

    from px import Img, col, shade, mix, from_ascii, sheet, text, Prop

    im = Img(32, 48)                       # transparent
    im.rect(4, 4, 8, 8, '#a10203')
    im = im.outline('#15121a')             # 1px outline around opaque pixels (keep a 1px margin)
    im.save('out.png'); im.scale(6).save('preview.png')
"""
import struct
import zlib

CLEAR = (0, 0, 0, 0)


def col(c):
    """-> (r, g, b, a)"""
    if isinstance(c, str):
        s = c.lstrip('#')
        if len(s) in (3, 4):
            s = ''.join(ch * 2 for ch in s)
        v = [int(s[i:i + 2], 16) for i in range(0, len(s), 2)]
        return (v[0], v[1], v[2], v[3] if len(v) > 3 else 255)
    if len(c) == 3:
        return (c[0], c[1], c[2], 255)
    return tuple(c)


def shade(c, f):
    """Multiply rgb by f (f < 1 darker, f > 1 lighter)."""
    r, g, b, a = col(c)
    return (max(0, min(255, round(r * f))), max(0, min(255, round(g * f))), max(0, min(255, round(b * f))), a)


def mix(a, b, t):
    """Linear blend from a (t=0) to b (t=1), alpha included."""
    a, b = col(a), col(b)
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(4))


def hexstr(c):
    r, g, b, a = col(c)
    return '#%02x%02x%02x' % (r, g, b) + ('' if a == 255 else '%02x' % a)


class Img:
    __slots__ = ('w', 'h', 'p')

    def __init__(self, w, h, fill=None):
        self.w, self.h = w, h
        self.p = [col(fill) if fill is not None else CLEAR] * (w * h)

    # ----- pixels -----
    def copy(self):
        o = Img(self.w, self.h)
        o.p = self.p[:]
        return o

    def get(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.p[y * self.w + x]
        return CLEAR

    def set(self, x, y, c):
        """Overwrite one pixel (no blending). Out of bounds is ignored."""
        if 0 <= x < self.w and 0 <= y < self.h:
            self.p[y * self.w + x] = col(c)

    def put(self, x, y, c):
        """Alpha-blend one pixel over what is there."""
        if 0 <= x < self.w and 0 <= y < self.h:
            i = y * self.w + x
            self.p[i] = _over(self.p[i], col(c))

    def rect(self, x, y, w, h, c):
        c = col(c)
        for yy in range(max(0, y), min(self.h, y + h)):
            row = yy * self.w
            for xx in range(max(0, x), min(self.w, x + w)):
                self.p[row + xx] = c
        return self

    def hline(self, x, y, w, c):
        return self.rect(x, y, w, 1, c)

    def vline(self, x, y, h, c):
        return self.rect(x, y, 1, h, c)

    def ellipse(self, cx, cy, rx, ry, c):
        """Filled ellipse, pixel-crisp (centre may be x.5)."""
        c = col(c)
        for yy in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for xx in range(int(cx - rx) - 1, int(cx + rx) + 2):
                if ((xx + 0.5 - cx) / rx) ** 2 + ((yy + 0.5 - cy) / ry) ** 2 <= 1.0:
                    self.set(xx, yy, c)
        return self

    def line(self, x0, y0, x1, y1, c):
        """Bresenham line."""
        c = col(c)
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx + dy
        while True:
            self.set(x0, y0, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy
        return self

    # ----- compositing -----
    def blit(self, src, dx, dy, flip=False, alpha=1.0):
        """Alpha-composite src over self at (dx, dy). flip mirrors src horizontally."""
        sw, sh, sp = src.w, src.h, src.p
        for sy in range(sh):
            y = dy + sy
            if y < 0 or y >= self.h:
                continue
            row, srow = y * self.w, sy * sw
            for sx in range(sw):
                x = dx + sx
                if x < 0 or x >= self.w:
                    continue
                c = sp[srow + (sw - 1 - sx if flip else sx)]
                if c[3] == 0:
                    continue
                if alpha != 1.0:
                    c = (c[0], c[1], c[2], round(c[3] * alpha))
                i = row + x
                self.p[i] = c if c[3] == 255 else _over(self.p[i], c)
        return self

    def crop(self, x, y, w, h):
        o = Img(w, h)
        for yy in range(h):
            for xx in range(w):
                o.p[yy * w + xx] = self.get(x + xx, y + yy)
        return o

    def flip_h(self):
        o = Img(self.w, self.h)
        for y in range(self.h):
            row = self.p[y * self.w:(y + 1) * self.w]
            o.p[y * self.w:(y + 1) * self.w] = row[::-1]
        return o

    def scale(self, n):
        """Nearest-neighbour integer upscale."""
        o = Img(self.w * n, self.h * n)
        for y in range(self.h):
            row = []
            for c in self.p[y * self.w:(y + 1) * self.w]:
                row += [c] * n
            for k in range(n):
                o.p[(y * n + k) * o.w:(y * n + k + 1) * o.w] = row
        return o

    def bbox(self):
        """(x0, y0, x1, y1) of opaque pixels, or None."""
        xs = [i % self.w for i, c in enumerate(self.p) if c[3]]
        ys = [i // self.w for i, c in enumerate(self.p) if c[3]]
        return (min(xs), min(ys), max(xs), max(ys)) if xs else None

    # ----- pixel-art operations -----
    def outline(self, c, diagonal=False):
        """New image: 1px outline in colour c around the opaque area (same size, so keep a 1px margin)."""
        c = col(c)
        o = self.copy()
        nb = [(1, 0), (-1, 0), (0, 1), (0, -1)] + ([(1, 1), (1, -1), (-1, 1), (-1, -1)] if diagonal else [])
        for y in range(self.h):
            for x in range(self.w):
                if self.p[y * self.w + x][3] == 0 and any(self.get(x + dx, y + dy)[3] > 127 for dx, dy in nb):
                    o.p[y * self.w + x] = c
        return o

    def recolor(self, mapping):
        """New image with exact colours replaced: {colour: colour} (alpha of the source pixel is kept)."""
        m = {col(k)[:3]: col(v)[:3] for k, v in mapping.items()}
        o = Img(self.w, self.h)
        o.p = [(m[c[:3]] + (c[3],)) if c[3] and c[:3] in m else c for c in self.p]
        return o

    def tint(self, c, amount):
        """New image: every opaque pixel blended towards colour c by amount (0..1)."""
        c = col(c)
        o = Img(self.w, self.h)
        o.p = [(round(p[0] + (c[0] - p[0]) * amount), round(p[1] + (c[1] - p[1]) * amount), round(p[2] + (c[2] - p[2]) * amount), p[3]) if p[3] else p for p in self.p]
        return o

    def multiply(self, c):
        """New image: rgb multiplied by colour c (night grading etc.)."""
        c = col(c)
        o = Img(self.w, self.h)
        o.p = [(p[0] * c[0] // 255, p[1] * c[1] // 255, p[2] * c[2] // 255, p[3]) if p[3] else p for p in self.p]
        return o

    # ----- PNG -----
    def save(self, path):
        raw = bytearray()
        for y in range(self.h):
            raw.append(0)
            for c in self.p[y * self.w:(y + 1) * self.w]:
                raw += bytes(c)

        def chunk(tag, data):
            return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

        with open(path, 'wb') as f:
            f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', self.w, self.h, 8, 6, 0, 0, 0))
                    + chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b''))
        return path

    @staticmethod
    def load(path):
        """8-bit non-interlaced PNG: grey, grey+alpha, RGB, RGBA, palette (with tRNS)."""
        with open(path, 'rb') as f:
            data = f.read()
        assert data[:8] == b'\x89PNG\r\n\x1a\n', 'not a PNG: ' + path
        pos, idat, plte, trns = 8, b'', None, None
        while pos < len(data):
            n, tag = struct.unpack('>I4s', data[pos:pos + 8])
            body = data[pos + 8:pos + 8 + n]
            if tag == b'IHDR':
                w, h, depth, ctype, _, _, interlace = struct.unpack('>IIBBBBB', body)
                assert depth == 8 and interlace == 0, 'only 8-bit non-interlaced PNG (convert with: magick in.png PNG32:out.png)'
            elif tag == b'PLTE':
                plte = body
            elif tag == b'tRNS':
                trns = body
            elif tag == b'IDAT':
                idat += body
            pos += 12 + n
        bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
        raw = zlib.decompress(idat)
        stride = w * bpp
        img = Img(w, h)
        prev = bytearray(stride)
        out = []
        i = 0
        for y in range(h):
            ft = raw[i]
            line = bytearray(raw[i + 1:i + 1 + stride])
            i += 1 + stride
            if ft == 1:
                for x in range(bpp, stride):
                    line[x] = (line[x] + line[x - bpp]) & 255
            elif ft == 2:
                for x in range(stride):
                    line[x] = (line[x] + prev[x]) & 255
            elif ft == 3:
                for x in range(stride):
                    line[x] = (line[x] + (((line[x - bpp] if x >= bpp else 0) + prev[x]) >> 1)) & 255
            elif ft == 4:
                for x in range(stride):
                    a = line[x - bpp] if x >= bpp else 0
                    b = prev[x]
                    c = prev[x - bpp] if x >= bpp else 0
                    pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                    line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
            prev = line
            for x in range(w):
                o = x * bpp
                if ctype == 6:
                    out.append((line[o], line[o + 1], line[o + 2], line[o + 3]))
                elif ctype == 2:
                    out.append((line[o], line[o + 1], line[o + 2], 255))
                elif ctype == 0:
                    out.append((line[o], line[o], line[o], 255))
                elif ctype == 4:
                    out.append((line[o], line[o], line[o], line[o + 1]))
                else:
                    k = line[o]
                    out.append((plte[k * 3], plte[k * 3 + 1], plte[k * 3 + 2], trns[k] if trns and k < len(trns) else 255))
        img.p = out
        return img


def _over(b, t):
    a = t[3]
    if a == 255 or b[3] == 0:
        return t
    if a == 0:
        return b
    ba, inv = b[3], 255 - a
    oa = a + ba * inv // 255
    return ((t[0] * a + b[0] * ba * inv // 255) // oa, (t[1] * a + b[1] * ba * inv // 255) // oa, (t[2] * a + b[2] * ba * inv // 255) // oa, oa)


def from_ascii(rows, palette, transparent='. '):
    """Build an image from text rows: one character per pixel, palette maps characters to colours.

        from_ascii(['.kk.', 'kssk', '.kk.'], {'k': '#15121a', 's': '#f1c9a5'})
    """
    rows = [r for r in rows]
    w = max(len(r) for r in rows)
    im = Img(w, len(rows))
    pal = {k: col(v) for k, v in palette.items()}
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch not in transparent:
                im.p[y * w + x] = pal[ch]
    return im


def sheet(imgs, cols, pad=2, bg=None):
    """Contact sheet: images laid out in a grid (cells sized to the largest image)."""
    cw = max(i.w for i in imgs) + pad * 2
    ch = max(i.h for i in imgs) + pad * 2
    rows = (len(imgs) + cols - 1) // cols
    out = Img(cw * cols, ch * rows, bg)
    for n, im in enumerate(imgs):
        out.blit(im, (n % cols) * cw + (cw - im.w) // 2, (n // cols) * ch + ch - pad - im.h)
    return out


# ----- tiny 3x5 font for labelling contact sheets (A-Z, 0-9, a few signs; lower case is drawn as upper) -----
_F = {
    'A': '010101111101101', 'B': '110101110101110', 'C': '011100100100011', 'D': '110101101101110', 'E': '111100110100111',
    'F': '111100110100100', 'G': '011100101101011', 'H': '101101111101101', 'I': '111010010010111', 'J': '001001001101010',
    'K': '101101110101101', 'L': '100100100100111', 'M': '101111111101101', 'N': '101111111111101', 'O': '010101101101010',
    'P': '110101110100100', 'Q': '010101101110011', 'R': '110101110101101', 'S': '011100010001110', 'T': '111010010010010',
    'U': '101101101101111', 'V': '101101101101010', 'W': '101101111111101', 'X': '101101010101101', 'Y': '101101010010010',
    'Z': '111001010100111', '0': '111101101101111', '1': '010110010010111', '2': '110001010100111', '3': '110001010001110',
    '4': '101101111001001', '5': '111100110001110', '6': '011100110101010', '7': '111001010010010', '8': '010101010101010',
    '9': '010101011001110', ' ': '000000000000000', '.': '000000000000010', ':': '000010000010000', '-': '000000111000000',
    '_': '000000000000111', '/': '001001010100100', '+': '000010111010000', '!': '010010010000010', '?': '110001010000010',
    '(': '001010010010001', ')': '100010010010100', ',': '000000000010100', "'": '010010000000000', '=': '000111000111000',
    'x': '000101010101000',
}


def text(img, x, y, s, c='#ffffff', scale=1):
    """Draw s in the 3x5 font (4px advance) at (x, y). Returns the x after the last glyph."""
    c = col(c)
    for ch in s:
        g = _F.get(ch) or _F.get(ch.upper()) or _F['?']
        for i, bit in enumerate(g):
            if bit == '1':
                img.rect(x + (i % 3) * scale, y + (i // 3) * scale, scale, scale, c)
        x += 4 * scale
    return x


class Prop:
    """One placeable map object.

    img        the art (RGBA), drawn with its `anchor` pixel on the map position
    anchor     (ax, ay) in img pixels: the ground contact point (usually bottom centre). Figures are
               y-sorted against the map y of this point, so tall things overlap correctly.
    footprint  (w, h) in tiles that the object blocks around the anchor (0, 0 = walk-through)
    frames     optional list of Img for a looping animation (img is frames[0])
    light      optional (dx, dy, radius_tiles, '#colour') light source relative to the anchor
    tags       free words for searching ('seat', 'work:forge', 'wall', ...)
    """

    def __init__(self, name, img, anchor=None, footprint=(1, 1), frames=None, light=None, tags=()):
        self.name, self.img = name, img
        self.anchor = anchor if anchor is not None else (img.w // 2, img.h - 1)
        self.footprint, self.frames, self.light, self.tags = footprint, frames or [img], light, tuple(tags)

    def __repr__(self):
        return f'Prop({self.name!r}, {self.img.w}x{self.img.h}, anchor={self.anchor}, footprint={self.footprint})'
