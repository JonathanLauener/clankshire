"""E1 (#83): day and night after the clock (Spec 04 §15, Spec 02 §4, §8). debug:time:<HH:MM> fixes the clock: night
with blend 1 and glows at the lights, day with blend 0, the transitions of morning and evening with values between;
interiors keep their own brightness; the switch "daynight" off draws nothing; a night without weather costs no
redraws. Every test reads the dump (systems.daynight), never pictures."""
import time

LAGER = 'lager'
GRID = {'format': 1, 'movement': 'grid', 'free_drift_after_s': 0, 'weather': 'off', 'daynight': True}


def dn(d):
    s = d['systems'].get('daynight')
    assert s and s['on'] is not None, 'no daynight system in the dump: %r' % list(d['systems'])
    return s


def no_errors(d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    assert d['systems']['daynight']['errors'] == 0, d['systems']['daynight']


def at(e, hhmm, cond, what):
    e.clankshire('debug:time:' + hhmm)
    return e.wait(lambda: (lambda x: x if cond(dn(x)) else None)(e.dump()), 3, what='%s at %s' % (what, hhmm))


def near_light(e, mp):
    """A walkable tile of the map next to its first light source (map light or prop with light)."""
    t = mp['tile']
    pts = [(l['at'][0], l['at'][1]) for l in mp.get('lights') or []]
    pts += [((p['at_px'][0] + p['light'].get('dx', 0)) // t, (p['at_px'][1] + p['light'].get('dy', 0)) // t)
            for p in mp.get('props') or [] if p.get('light')]
    assert pts, 'map %s has no light' % mp.get('name')
    rows = e.tile_rows(mp)
    lx, ly = pts[0]
    best = min(((abs(x - lx) + abs(y - ly), x, y) for y, row in enumerate(rows) for x, c in enumerate(row) if c == '.'))
    return best[1], best[2]


def tp(e, x, y, map_id):
    e.clankshire('debug:tp:%d,%d,%s' % (x, y, map_id))
    return e.wait(lambda: (lambda d: d if d['player']['map'] == map_id and d['player']['tile'] == [x, y]
                           and not d['player']['moving'] else None)(e.dump()), 3, what='player on %s %d,%d' % (map_id, x, y))


def test_daynight_phases(e):
    """23:00 night, blend 1, night version at 1, glows drawn; 12:00 day, blend 0, nothing drawn; the four transitions
    (15 minutes after each hour of the theme) with values between; time.phase events on the way."""
    th = e.manifest()
    hours = (e.manifest_raw()['themes'][LAGER].get('daynight') or {}).get('hours') or {}
    H = {k: hours.get(k, v) for k, v in {'dawn': 6, 'day': 8, 'dusk': 19, 'night': 21}.items()}
    mp = th['maps'][LAGER]
    e.fresh(LAGER, client=GRID)
    x, y = near_light(e, mp)
    tp(e, x, y, LAGER)
    s = dn(at(e, '23:00', lambda s: s['phase'] == 'night' and s['night'] == 1 and s['lights'] > 0, 'night'))
    assert s['blend'] == 1 and s['glow'] is True and s['override'] is True and s['clock'] == '23:00', s
    assert 'dark' in s['planes'] and 'dusk' not in s['planes'], s
    assert s['interior'] is False, s
    s = dn(at(e, '12:00', lambda s: s['phase'] == 'day' and s['night'] == 0 and not s['planes'], 'day'))
    assert s['blend'] == 0 and s['glow'] is False and s['lights'] == 0, s
    hm = lambda h: '%02d:%02d' % (int(H[h]), int(round((H[h] % 1) * 60)) + 15)
    s = dn(at(e, hm('dusk'), lambda s: s['phase'] == 'dusk' and s['planes'], 'dusk'))
    assert 0 < s['blend'] < 0.5 and 0 < s['night'] < 0.5 and s['dusk'] > 0 and 'dusk' in s['planes'], s
    s = dn(at(e, hm('night'), lambda s: s['phase'] == 'night' and s['night'] > 0.5, 'evening to night'))
    assert 0.5 < s['blend'] < 1 and 0 < s['dusk'] < 1, s
    s = dn(at(e, hm('dawn'), lambda s: s['phase'] == 'dawn', 'dawn'))
    assert 0.5 < s['blend'] < 1 and s['dusk'] == 0, s
    s = dn(at(e, hm('day'), lambda s: s['phase'] == 'day' and s['night'] > 0, 'morning to day'))
    assert 0 < s['blend'] < 0.5, s
    d = e.dump()
    phases = [ev['data'] for ev in d['events'] if ev['type'] == 'time.phase']
    assert {'from': 'dusk', 'to': 'night'} in phases and {'from': 'dawn', 'to': 'day'} in phases, phases
    e.clankshire('debug:time:real')
    d = e.wait(lambda: (lambda x: x if not dn(x)['override'] else None)(e.dump()), 3, what='real clock')
    assert dn(d)['clock'] == time.strftime('%H:%M') or dn(d)['clock'] == time.strftime('%H:%M', time.localtime(time.time() - 60))
    no_errors(e.dump())


def test_daynight_interior(e):
    """An interior keeps its own constant brightness at night: no night version, no planes, no glows; outside again
    the night is back at once."""
    th = e.manifest()
    inner = next((k for k in th['maps'] if k.startswith(LAGER + '/')), None)
    assert inner, 'no interior of %s in the bake' % LAGER
    mp = th['maps'][inner]
    sx, sy = next(iter(mp['spawns'].values()))[:2]
    e.fresh(LAGER, client=GRID)
    at(e, '23:00', lambda s: s['night'] == 1, 'night outside')
    tp(e, sx, sy, inner)
    d = e.wait(lambda: (lambda x: x if dn(x)['interior'] and dn(x)['night'] == 0 and not dn(x)['planes'] else None)(e.dump()),
               3, what='interior without night')
    s = dn(d)
    assert s['phase'] == 'night' and s['blend'] == 1 and s['lights'] == 0 and s['dusk'] == 0, s
    out = th['maps'][LAGER]['spawns']['default']
    tp(e, out[0], out[1], LAGER)
    s = dn(e.wait(lambda: (lambda x: x if dn(x)['night'] == 1 and dn(x)['planes'] else None)(e.dump()), 3, what='night again'))
    assert s['interior'] is False and s['fade_ms'] == 0, 'a map change jumps (no transition): %r' % s
    no_errors(e.dump())


def test_daynight_switch_off(e):
    """client.json daynight false (debug:set): nothing drawn at night, at once; on again: the night is back."""
    e.fresh(LAGER, client=GRID)
    at(e, '23:00', lambda s: s['night'] == 1 and s['planes'], 'night')
    e.clankshire('debug:set:daynight:false')
    s = dn(e.wait(lambda: (lambda x: x if dn(x)['night'] == 0 and not dn(x)['planes'] and dn(x)['lights'] == 0 else None)(e.dump()),
                  3, what='nothing drawn'))
    assert s['on'] is False and s['phase'] == 'night', s
    e.clankshire('debug:set:daynight:true')
    e.wait(lambda: (lambda x: x if dn(x)['night'] == 1 and dn(x)['planes'] else None)(e.dump()), 3, what='night again')
    no_errors(e.dump())


def test_daynight_quiet_night(e):
    """A night without weather on a map without animated props: no redraws in 5 s of rest (Spec 02 §13)."""
    e.fresh('testfeld', client=dict(GRID, sit_after_s=0))     # sitting (default after 10 s) would draw once
    started = time.time()
    at(e, '23:00', lambda s: s['night'] == 1, 'night')
    # the agents system builds the residents of the instance's space in its first logic ticks (as test_world::test_quiet)
    e.wait(lambda: (lambda x: x if x['systems']['agents']['syncs'] >= 2 else None)(e.dump()), 3, what='agents synced')
    # The mod's boot draws once more about 9.5 s after the start (measured 2026-11-13 with a dump diff around every
    # render: no event, no daynight value, no fade change, only the render itself; likely main.js boot, which sets
    # world.dirty when its hc probe answers). test_world::test_quiet ends before it; this test waits it out.
    time.sleep(max(0.0, 12.0 - (time.time() - started)))
    now = time.localtime()
    if now.tm_sec > 45:
        time.sleep(62 - now.tm_sec)                      # the HUD clock redraws once a minute (d0..d1 within it)
    time.sleep(2.0)                                      # the jump's second without transition is over
    d0 = e.dump()
    s = dn(d0)
    assert s['fade_ms'] == 60000 and s['night'] == 1, s
    assert d0['systems']['weather']['shown'] is None, d0['systems']['weather']
    time.sleep(5)
    d1 = e.dump()
    t0 = max([ev['t'] for ev in d0['events']] or [0])
    assert d1['renders'] == d0['renders'], 'renders rose by %d in 5 s of a quiet night; timers %r; events since %r' % (
        d1['renders'] - d0['renders'], d1['timers'], [ev for ev in d1['events'] if ev['t'] > t0])
    no_errors(d1)
