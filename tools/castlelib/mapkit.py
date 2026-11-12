"""mapkit: helper for map scripts (content/themes/*/maps/*/make.py). Places props from a prop library, derives collision from
their footprints and writes map.json, ground.png, front.png and props/*.png (Spec 01 section 4).

    kit = MapKit(60, 34, PROPS)
    kit.put('forge_shed', 10, 9)           # tile of the anchor; even footprint widths sit on the tile border
    kit.block(0, 0, 60, 1)                 # extra blocked tiles
    kit.block_px(300, 200, 12, 12)         # with collision_px: blocked cells under a rectangle in drawing pixels
    kit.write(folder, ground_img, front_img, id='lager', name='Söldnerlager', ...)
"""
import json
import os

from px import Img


class MapKit:
    def __init__(self, w, h, props, tile, collision_px=None):
        """collision_px (W1, Spec 01 section 4): drawing pixels per collision cell (divides tile); None: one cell per
        tile, no key in map.json. block() and the footprints of props always work in tiles."""
        if collision_px is not None and (collision_px < 1 or tile % collision_px):
            raise ValueError('collision_px %r does not divide tile %r' % (collision_px, tile))
        self.w, self.h, self.tile, self.lib = w, h, tile, props
        self.cpx = collision_px
        self.k = tile // collision_px if collision_px else 1
        self.blocked = [[False] * (w * self.k) for _ in range(h * self.k)]
        self.placed = []          # dicts as in map.json "props"
        self.used = {}            # prop name -> Prop
        self.count = {}

    # -- collision
    def block(self, x, y, w=1, h=1, value=True):
        k = self.k
        self.block_cells(x * k, y * k, w * k, h * k, value)

    def block_cells(self, x, y, w=1, h=1, value=True):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if 0 <= xx < self.w * self.k and 0 <= yy < self.h * self.k:
                    self.blocked[yy][xx] = value

    def block_px(self, x, y, w, h, value=True):
        """Every collision cell that the rectangle (drawing pixels) overlaps."""
        c = self.tile // self.k
        x0, y0 = x // c, y // c
        x1, y1 = -(-(x + w) // c), -(-(y + h) // c)
        self.block_cells(x0, y0, x1 - x0, y1 - y0, value)

    def clear(self, x, y, w=1, h=1):
        self.block(x, y, w, h, False)

    def lines(self):
        return [''.join('#' if b else '.' for b in row) for row in self.blocked]

    # -- props
    def at_px(self, name, tx, ty):
        p = self.lib[name]
        fw = p.footprint[0]
        x = tx * self.tile + (0 if fw and fw % 2 == 0 else self.tile // 2)
        return [x, ty * self.tile + self.tile - 2]

    def put(self, name, tx, ty, block=True, draw=True):
        """Place a prop; (tx, ty) is the tile of its anchor. The footprint blocks tiles up from there."""
        p = self.lib[name]
        ax, ay = self.at_px(name, tx, ty)
        fw, fh = p.footprint
        if block and fw and fh:
            self.block(round((ax - fw * self.tile / 2) / self.tile), (ay - 1) // self.tile - fh + 1, fw, fh)
        n = self.count[name] = self.count.get(name, 0) + 1
        e = {'id': '%s_%d' % (name, n), 'image': 'props/%s.png' % name, 'at_px': [ax, ay], 'anchor': list(p.anchor)}
        if len(p.frames) > 1:
            e['frames'] = len(p.frames)
            e['fps'] = 6
        if p.light:
            dx, dy, r, c = p.light
            e['light'] = {'radius': r, 'color': c, 'dx': dx, 'dy': dy}
        self.used[name] = p
        if draw:
            self.placed.append(e)
        return e

    def strip(self, p):
        fr = p.frames
        im = Img(sum(f.w for f in fr), fr[0].h)
        x = 0
        for f in fr:
            im.blit(f, x, 0)
            x += f.w
        return im

    def blit_front(self, front, name, tx, ty):
        """Draw a prop's first frame into a front layer instead of placing it as a prop (and block its footprint)."""
        p = self.lib[name]
        ax, ay = self.at_px(name, tx, ty)
        front.blit(p.img, ax - p.anchor[0], ay - p.anchor[1])
        fw, fh = p.footprint
        if fw and fh:
            self.block(round((ax - fw * self.tile / 2) / self.tile), (ay - 1) // self.tile - fh + 1, fw, fh)

    # -- output
    def write(self, folder, ground, front=None, **fields):
        os.makedirs(os.path.join(folder, 'props'), exist_ok=True)
        ground.save(os.path.join(folder, 'ground.png'))
        layers = {'ground': 'ground.png', 'front': None, 'night_ground': None, 'night_front': None}
        if front is not None:
            front.save(os.path.join(folder, 'front.png'))
            layers['front'] = 'front.png'
        for name, p in sorted(self.used.items()):
            if any(e['image'] == 'props/%s.png' % name for e in self.placed):
                self.strip(p).save(os.path.join(folder, 'props', name + '.png'))
        data = {'format': 1, 'id': fields.pop('id'), 'name': fields.pop('name'), 'tile': self.tile, 'size': [self.w, self.h],
                'layers': layers, 'collision': self.lines()}
        if self.cpx:
            data['collision_px'] = self.cpx
        data.update(fields)
        data['props'] = self.placed
        with open(os.path.join(folder, 'map.json'), 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
            f.write('\n')
        return data
