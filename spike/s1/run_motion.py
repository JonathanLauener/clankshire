#!/usr/bin/env python3
"""Motion questions, measured from screenshot bursts (herdr-app shot, about 20-40 per second):
  Q6  walking: tile-by-tile chained linear transitions vs one long transition retargeted on "release";
      camera in lockstep (same transition) vs spring. Avatar screen position, world position, stalls,
      timer lateness at tile boundaries (logged by the mod), map pixel-exact while the camera moves.
  Q7  y-sort: 6 walkers re-sorted by y 10x per second while their transitions run, with and without .id().
  S4  tag layer vs figure: same duration and easing, offset tag - figure in every shot (layer and child).
A fixed yellow landmark in the world gives the camera position in each shot.
Writes results/q6_walk.json, results/q7_ysort.json, results/s4_tags.json.
"""
import sys
import time

import lab
import pixcmp

N = 2
BG = '#101010'
MARK = {'m': '#ff00ff', 'c': '#00ffff', 'y': '#ffff00', 'g': '#00ff00', 'o': '#ff8000', 'b': '#0000ff', 'r': '#ff0000', 'w': '#ffffff'}
LM = {'x': 600, 'y': 400, 'k': 'y'}          # landmark (art px, image top-left)
BLOCK = (6, 8)                                 # opaque block offset inside a marker image (art px)


def origin(shot):
    b = pixcmp.bbox(shot, MARK['y'])
    if not b:
        return None
    return (b['x'] - (LM['x'] + BLOCK[0]) * N, b['y'] - (LM['y'] + BLOCK[1]) * N)


def map_check(shot, org, band=(0, 0, 1895, 200)):
    """Differing pixels between the shot's top band and map@N at the camera position (exactness while moving)."""
    m = pixcmp.load(f'{lab.HERE}/mods/s1lab/a/map@{N}x.png')
    x, y, w, h = band
    mx, my = x - org[0], y - org[1]
    if mx < 0 or my < 0 or mx + w > m.w or my + h > m.h:
        return None
    return pixcmp.diff_at(shot.crop(x, y, w, h), m.crop(mx, my, w, h), 0, 0)


def walk_case(name, mode, follow, extra=None):
    av = {'mode': mode, 'from': [15, 9], 'tiles': 9, 'speed': 4.5, 'kind': 'mark'}
    if mode == 'long':
        av['releaseAfter'] = 1150  # release mid-tile: must stop on the next tile centre
    c = {'scene': 'world', 'N': N, 'map': 'single', 'figs': 0, 'tags': False, 'landmarks': [LM], 'avatar': av,
         'camMode': 'follow', 'follow': follow, 'bg': BG}
    if extra:
        c.update(extra)
    lab.cfg(c, settle=1.5)
    lab.cmd('go')
    t_go = time.time()
    shots = lab.shots_burst(f'q6_{name}', 2.6)
    time.sleep(0.3)
    d = lab.dump()
    rows = []
    for t, p in shots:
        s = pixcmp.load(p)
        org = origin(s)
        av_b = pixcmp.bbox(s, MARK['m'])
        r = {'t': round(t - t_go, 3), 'origin': org, 'avatar': av_b and (av_b['x'], av_b['y'])}
        if org and av_b:
            r['world_x'] = av_b['x'] - org[0]
            r['map_diff'] = map_check(s, org)
        rows.append(r)
        pixcmp._cache.pop((p, '#000000'), None)
    ok = [r for r in rows if 'world_x' in r]
    screen_x = sorted(set(r['avatar'][0] for r in ok))
    wx = [r['world_x'] for r in ok]
    back = sum(1 for a, b in zip(wx, wx[1:]) if b < a)
    # stalls: same world x in consecutive shots while the avatar should move (not at start/end)
    moving = [r for r in ok if (wx[0] < r['world_x'] < wx[-1])]
    stalls = sum(1 for a, b in zip(moving, moving[1:]) if a['world_x'] == b['world_x'])
    # speed between consecutive shots in device px per second
    speeds = [round((b['world_x'] - a['world_x']) / (b['t'] - a['t'])) for a, b in zip(moving, moving[1:]) if b['t'] > a['t']]
    final = wx[-1] if wx else None
    sc = d['scene'] or {}
    return {
        'name': name, 'mode': mode, 'follow': follow, 'shots': len(rows), 'tracked': len(ok),
        'avatar_screen_x_distinct': screen_x[:20], 'n_screen_x': len(screen_x),
        'world_x_first_last': (wx[0], final) if wx else None,
        'final_on_tile_centre': (final is not None and ((final // N) - BLOCK[0] - 16 + 16) % 32 == 0),
        'final_world_art_x': final is not None and final / N - BLOCK[0] + 16,
        'backward_steps': back, 'stalls_mid_walk': stalls, 'moving_pairs': max(0, len(moving) - 1),
        'speed_px_s': {'min': min(speeds) if speeds else None, 'max': max(speeds) if speeds else None, 'n': len(speeds)},
        'map_diff_max': max((r.get('map_diff') or 0) for r in ok) if ok else None,
        'map_checked': sum(1 for r in ok if r.get('map_diff') is not None),
        'timer_lateness_ms': sc.get('lateness'), 'legs': (sc.get('avatar') or {}).get('legs'),
        'release': (sc.get('avatar') or {}).get('release'), 'rows': rows,
    }


def q6():
    cases = [walk_case('chain_lock', 'chain', 'lock'), walk_case('long_lock', 'long', 'lock'),
             walk_case('chain_spring', 'chain', 'spring'),
             walk_case('long_spring_current', 'long', 'spring', {'camTarget': 'current', 'animHz': 8})]
    lab.save('q6_walk.json', {'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'cases': cases})
    for c in cases:
        lat = c['timer_lateness_ms'] or []
        print(f"{c['name']:22} shots={c['shots']} tracked={c['tracked']} screen_x distinct={c['n_screen_x']} back={c['backward_steps']} "
              f"stalls={c['stalls_mid_walk']}/{c['moving_pairs']} speed={c['speed_px_s']} final={c['final_world_art_x']} "
              f"on_tile={c['final_on_tile_centre']} map_diff_max={c['map_diff_max']} ({c['map_checked']} checked) "
              f"lateness={lat[:12]}")


def track(shots, colours):
    rows = []
    for t, p in shots:
        s = pixcmp.load(p)
        rows.append({'t': t, **{k: (lambda b: b and (b['x'], b['y'], b['w'], b['h']))(pixcmp.bbox(s, MARK[k])) for k in colours}})
        pixcmp._cache.pop((p, '#000000'), None)
    return rows


def q7():
    out = []
    for noid in (False, True):
        c = {'scene': 'world', 'N': N, 'map': 'single', 'cam': [100, 100], 'figs': 6, 'figKind': 'mark', 'walkers': 6,
             'walk': 'lanes', 'area': [300, 150, 600, 450], 'ysort': True, 'resortHz': 10, 'tags': False, 'noid': noid, 'bg': BG}
        lab.cfg(c, settle=0.8)
        shots = lab.shots_burst(f'q7_noid{int(noid)}', 4.0)
        rows = track(shots, list(MARK)[:6])
        res = {'noid': noid, 'shots': len(rows), 'per_marker': {}}
        for k in list(MARK)[:6]:
            seq = [(r['t'], r[k]) for r in rows if r[k]]
            # x must stay in its lane; y moves at most speed*dt (+ margin) between shots, and full height kept
            xs = sorted(set(b[0] for _, b in seq))
            jumps = 0
            for (t1, b1), (t2, b2) in zip(seq, seq[1:]):
                vmax = 3 * 32 * N * 2.1 / 1000  # fastest lane: 3 tiles/s x 2.05, device px per ms
                if abs(b2[1] - b1[1]) > vmax * (t2 - t1) * 1000 + 6:
                    jumps += 1
            res['per_marker'][k] = {'seen': len(seq), 'x_values': xs[:6], 'jumps': jumps,
                                    'height_values': sorted(set(b[3] for _, b in seq))[:6]}
        res['jumps_total'] = sum(v['jumps'] for v in res['per_marker'].values())
        res['x_changes'] = sum(len(v['x_values']) - 1 for v in res['per_marker'].values())
        d = lab.dump()
        res['renders'] = d['renders']
        out.append(res)
        print(f"ysort noid={noid}: shots={res['shots']} renders={res['renders']} jumps={res['jumps_total']} lane changes={res['x_changes']} "
              f"{ {k: (v['seen'], v['jumps']) for k, v in res['per_marker'].items()} }")
    lab.save('q7_ysort.json', {'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'runs': out})


def s4():
    out = []
    for mode in ('layer', 'child'):
        c = {'scene': 'world', 'N': N, 'map': 'single', 'cam': [100, 100], 'figs': 1, 'figKind': 'mark', 'walkers': 1,
             'area': [250, 200, 800, 520], 'tags': True, 'tagMode': mode, 'tagStyle': 'block', 'camMode': 'pan',
             'panTo': [250, 180], 'panDur': 2000, 'animHz': 8, 'bg': BG}
        lab.cfg(c, settle=0.5)
        shots = lab.shots_burst(f's4_{mode}', 4.0)
        rows = track(shots, ['m', 'c'])
        offs = [(r['c'][0] - r['m'][0], r['c'][1] - r['m'][1]) for r in rows if r['m'] and r['c']]
        pos = [r['m'][:2] for r in rows if r['m']]
        res = {'mode': mode, 'shots': len(rows), 'pairs': len(offs), 'offsets': sorted(set(offs)),
               'distinct_positions': len(set(pos))}
        out.append(res)
        print(f"tags {mode}: shots={res['shots']} pairs={res['pairs']} moving positions={res['distinct_positions']} offsets={res['offsets'][:8]}")
    lab.save('s4_tags.json', {'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'expected_offset': [(-4 - BLOCK[0]) * N, (-12 - BLOCK[1]) * N], 'runs': out})


def main():
    lab.ensure_layout()
    lab.set_zoom(1.0)
    which = sys.argv[1:] or ['q6', 'q7', 's4']
    for w in which:
        globals()[w]()


if __name__ == '__main__':
    main()
