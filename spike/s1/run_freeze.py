#!/usr/bin/env python3
"""Q9: what keeps running when the window is not active. Scene `freeze`: a transition mover, a 250 ms script
timer, an animated GIF, a .loop() and a .frames() text. Three states:
  active          our window has the keyboard (Hyprland activewindow = our pid)
  inactive        our workspace still shown, keyboard on the other monitor
  hidden          another workspace shown on our monitor
Per state: a shot series (distinct values per element = it moves), bench draws, timer ticks from the dump.
Also reads the reduce-motion flag of the XDG portal. Writes results/q9_freeze.json.
"""
import hashlib
import json
import subprocess
import time

import lab
import pixcmp


def sample(prefix, seconds=3.0):
    shots = lab.shots_burst(prefix, seconds, gap=0.09)
    vals = {'mover': [], 'timer': [], 'gif': [], 'loop': [], 'frames': []}
    for _, p in shots:
        s = pixcmp.load(p)
        b = pixcmp.bbox(s, '#ff00ff')
        vals['mover'].append(b and b['x'])
        vals['timer'].append(s.px(72, 232).hex())
        vals['gif'].append(s.px(172, 232).hex())
        vals['loop'].append(s.px(272, 232).hex())
        vals['frames'].append(hashlib.md5(s.crop(340, 200, 64, 64).b).hexdigest()[:8])
        pixcmp._cache.pop((p, '#000000'), None)
    return {k: {'distinct': len(set(v)), 'first': v[:4]} for k, v in vals.items()}, len(shots)


def state(name):
    t0 = lab.dump()['scene']['ticks']
    m = lab.measure(4, name)
    vals, n = sample(f'q9_{name}')
    d = lab.dump()
    return {'state': name, 'active': lab.active(), 'visible': lab.visible(), 'win_active': d['win']['active'], 'bench': m,
            'shots': n, 'elements': vals, 'timer_ticks_during': d['scene']['ticks'] - t0}


def other_monitor():
    mons = json.loads(lab.sh(['hyprctl', 'monitors', '-j']))
    mine = next((m for m in mons if str(m['activeWorkspace']['id']) == lab.WS), None)
    others = [m for m in mons if not mine or m['name'] != mine['name']]
    return mine, others[0] if others else None


def main():
    lab.ensure_layout()
    lab.set_zoom(1.0)
    portal = subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.freedesktop.portal.Desktop', '--object-path',
                             '/org/freedesktop/portal/desktop', '--method', 'org.freedesktop.portal.Settings.ReadOne',
                             'org.freedesktop.appearance', 'reduced-motion'], capture_output=True, text=True, env=lab.ENV)
    out = {'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'reduced_motion_portal': (portal.stdout or portal.stderr).strip(), 'states': []}
    lab.cfg({'scene': 'freeze', 'N': 2, 'bg': '#000000'}, settle=1.0)
    lab.focus()
    out['states'].append(state('active'))
    mine, other = other_monitor()
    if other:
        lab.hypr(f'hl.dsp.focus({{ monitor = "{other["name"]}" }})')
        time.sleep(0.6)
        out['states'].append(state('inactive'))
        # hidden: show the workspace that was on our monitor before (or the previous one)
        lab.focus()
        lab.hypr('hl.dsp.focus({ workspace = "19" })')  # an empty workspace on our monitor (vanishes when left)
        time.sleep(0.6)
        out['states'].append(state('hidden'))
        lab.focus()
        time.sleep(0.6)
        out['states'].append(state('active again'))
    lab.save('q9_freeze.json', out)
    print('portal reduced-motion:', out['reduced_motion_portal'])
    for s in out['states']:
        e = s['elements']
        print(f"{s['state']:12} active={s['active']} visible={s['visible']} win.active={s['win_active']} draws/s={s['bench']['draws_per_s']} "
              f"ticks={s['timer_ticks_during']} | mover {e['mover']['distinct']} timer {e['timer']['distinct']} gif {e['gif']['distinct']} "
              f"loop {e['loop']['distinct']} frames {e['frames']['distinct']} (shots {s['shots']})")


if __name__ == '__main__':
    main()
