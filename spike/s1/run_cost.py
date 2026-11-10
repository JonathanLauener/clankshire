#!/usr/bin/env python3
"""Q4 + Q5: cost of the target scene (1 map in 1024 chunks, 20 figures, 20 name tags), N = 2, measured with
HERDR_APP_BENCH (draws, frame time) and /proc (process CPU, RSS) over 10 s each:
idle; shared timer at 8/10/15/30 Hz (route A sheets, all figures cycling); route B (stacked frames) at 10 Hz;
20 animated GIFs; 5 walkers + gliding camera (with and without timer). Ceiling: 100 and 300 figures.
Writes results/q4_cost.json (and prints a table).
"""
import sys
import time

import lab

SECS = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0
BASE = {'scene': 'world', 'N': 2, 'map': 'chunks', 'cam': [100, 100], 'figs': 20, 'figKind': 'sheet', 'stand': 'walk',
        'tags': True, 'tagMode': 'child', 'tagStyle': 'text', 'animHz': 0, 'walkers': 0}

CASES = [
    ('idle 20+20', {}),
    ('timer 8 Hz', {'animHz': 8}),
    ('timer 10 Hz', {'animHz': 10}),
    ('timer 15 Hz', {'animHz': 15}),
    ('timer 30 Hz', {'animHz': 30}),
    ('route B 10 Hz', {'animHz': 10, 'figKind': 'stack'}),
    ('20 GIFs', {'figKind': 'gif'}),
    ('5 walkers + pan, no timer', {'walkers': 5, 'camMode': 'pan', 'panTo': [300, 220], 'panDur': 3000}),
    ('5 walkers + pan, 8 Hz', {'walkers': 5, 'camMode': 'pan', 'panTo': [300, 220], 'panDur': 3000, 'animHz': 8}),
    ('tags in layer, 5 walkers, 8 Hz', {'walkers': 5, 'animHz': 8, 'tagMode': 'layer'}),
    ('100 figs idle', {'figs': 100}),
    ('100 figs 8 Hz', {'figs': 100, 'animHz': 8}),
    ('100 figs 5 walkers + pan 8 Hz', {'figs': 100, 'animHz': 8, 'walkers': 5, 'camMode': 'pan', 'panTo': [300, 220], 'panDur': 3000}),
    ('300 figs 8 Hz', {'figs': 300, 'animHz': 8}),
    ('300 figs 5 walkers + pan 8 Hz', {'figs': 300, 'animHz': 8, 'walkers': 5, 'camMode': 'pan', 'panTo': [300, 220], 'panDur': 3000}),
    ('empty scene (map only)', {'figs': 0, 'tags': False}),
]


def main():
    lab.ensure_layout()
    lab.set_zoom(1.0)
    only = sys.argv[2:]  # optional case-name filters
    out = []
    for name, over in CASES:
        if only and not any(o in name for o in only):
            continue
        c = dict(BASE, **over)
        lab.cfg(c, settle=2.5)
        m = lab.measure(SECS, name)
        d = lab.dump()
        m['renders_total'] = d['renders']
        m['render_ms_avg'] = round(d['renderMs'] / max(1, d['renders']), 2)
        m['notifies'] = (d.get('scene') or {}).get('notifies')
        out.append(m)
        print(f"{name:34} cpu={m['cpu_pct']:5}% draws/s={m['draws_per_s']:5} frame={m['frame_ms_avg']:6}ms scripts/s={m['scripts_per_s']:5} "
              f"script={m['script_ms_avg']}ms mat/s={m['materialize_per_s']} mat={m['materialize_ms_avg']}ms render={m['render_ms_avg']}ms "
              f"rss={m['rss_mb']} gpu={m['gpu_mb']} active={m['active']} visible={m['visible']}", flush=True)
    lab.cfg({'scene': 'blank'})
    lab.save('q4_cost.json' if not only else f"q4_cost_{'_'.join(only)}.json", {'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'seconds': SECS, 'base': BASE, 'cases': out})


if __name__ == '__main__':
    main()
