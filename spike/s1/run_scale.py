#!/usr/bin/env python3
"""Q3: display scale two ways (hyprctl monitor of the window's pid / screenshot width : viewport width),
before and after the zoom keys (app.zoom_in, app.zoom_out, app.zoom_reset). Optional --move: move the test
workspace to the other monitor and back (both monitors here are 1.25, so this only checks re-detection).
Writes results/q3_scale.json.
"""
import json
import sys
import time

import lab


def detect(label):
    lab.cmd('detect')
    time.sleep(1.5)
    d = lab.dump()
    det = d.get('detect') or {}
    sizes = [e for e in d['log'] if e['kind'] == 'size']
    return {'label': label, 'zoom': d['zoom'], 'hypr': det.get('hypr'), 'client': det.get('client'), 'viewport': det.get('viewport'),
            'shot': det.get('shot'), 'shotRatio': det.get('shotRatio'), 'shotMs': det.get('shotMs'), 'size': d['size'],
            'size_events': len(sizes), 'errors': {k: det[k] for k in det if k.endswith('Err')}}


def main():
    lab.ensure_layout()
    lab.set_zoom(1.0)
    lab.cfg({'scene': 'clip', 'N': 2, 'items': [], 'bg': '#101010'}, settle=1.0)
    out = [detect('start')]
    for c in ('app.zoom_in', 'app.zoom_in', 'app.zoom_out', 'app.zoom_reset'):
        lab.do(c)
        time.sleep(1.0)
        out.append(detect(c))
    if '--move' in sys.argv:
        mons = json.loads(lab.sh(['hyprctl', 'monitors', '-j']))
        cur = next(m['name'] for m in mons if str(m['activeWorkspace']['id']) == lab.WS)
        other = next(m['name'] for m in mons if m['name'] != cur)
        lab.hypr(f'hl.dsp.workspace.move({{ workspace = "{lab.WS}", monitor = "{other}" }})')
        time.sleep(1.5)
        out.append(detect(f'moved to {other}'))
        lab.hypr(f'hl.dsp.workspace.move({{ workspace = "{lab.WS}", monitor = "{cur}" }})')
        time.sleep(1.5)
        out.append(detect(f'back on {cur}'))
    lab.set_zoom(1.0)
    lab.save('q3_scale.json', {'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'runs': out})
    for r in out:
        print(f"{r['label']:>16}: zoom={r['zoom']} hypr={r['hypr'] and r['hypr']['scale']} ({r['hypr'] and r['hypr']['name']}) "
              f"shot={r['shot']} viewport={r['viewport']} ratio={r['shotRatio']} size={r['size']} size_events={r['size_events']} {r['errors'] or ''}")


if __name__ == '__main__':
    main()
