"""E1 (#83): the weather (Spec 04 §15, Spec 02 §5, §13). debug:weather:<kind> fixes a kind: the layer is drawn and its
frame counter rises in the animation timer, with animations off it stands; no weather in interiors; the switch off
draws nothing; the real service is never asked in a test: a wrong address (silent fallback to random, nothing in
world.errors) or a local stub on 127.0.0.1. The measurement of rain at night with the scenario crowd against
Spec 02 §13 lands in .dev/<inst>/perf-e1.json. Every test reads the dump (systems.weather), never pictures."""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import quote, urlparse, parse_qs

LAGER = 'lager'
CLIENT = {'format': 1, 'movement': 'grid', 'free_drift_after_s': 0, 'daynight': True}
WRONG = 'http://127.0.0.1:9'          # nothing listens there: curl fails at once (connection refused)
EMPTY = {'format': 1, 'projects': {}}


def wx(d):
    s = d['systems'].get('weather')
    assert s and 'shown' in s, 'no weather system in the dump: %r' % list(d['systems'])
    return s


def no_errors(d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    assert d['systems']['weather']['errors'] == 0, d['systems']['weather']


def until(e, cond, what, timeout=3):
    return e.wait(lambda: (lambda x: x if cond(wx(x)) else None)(e.dump()), timeout, what=what)


def test_weather_rain_frames(e):
    """debug:weather:rain: layer drawn over the visible map, HUD sign, frame counter rising in the animation timer;
    animations off: it stands; fog and snow draw too; debug:weather:auto gives the kind back to the source."""
    th = e.manifest_raw()['themes'][LAGER]
    layers = th['weather'].get('layers') or {}
    assert {'rain', 'fog', 'snow'} <= set(layers), 'weather pictures missing in the bake: %r' % sorted(layers)
    e.fresh(LAGER, client=dict(CLIENT, weather='off'))
    e.clankshire('debug:weather:rain')
    s = wx(until(e, lambda s: s['shown'] == 'rain' and s['layer'] and s['hud'], 'rain drawn'))
    assert s['source'] == 'debug' and s['tiles'] > 0 and s['hud'] == 'Rain', s
    f0 = s['frames_drawn']
    time.sleep(1.5)
    s = wx(e.dump())
    assert s['frames_drawn'] - f0 >= 4, 'rain at 8 fps changed only %d frames in 1.5 s' % (s['frames_drawn'] - f0)
    assert e.dump()['timers']['anim'] is True
    e.clankshire('debug:set:animations:false')
    e.wait(lambda: not e.dump()['timers']['anim'], 3, what='animation timer off')
    time.sleep(0.3)
    f1 = wx(e.dump())['frames_drawn']
    time.sleep(1.5)
    s = wx(e.dump())
    assert s['frames_drawn'] == f1 and s['layer'], 'the rain moved with animations off: %d -> %d' % (f1, s['frames_drawn'])
    e.clankshire('debug:set:animations:"hidden"')
    for kind in ('fog', 'snow'):
        e.clankshire('debug:weather:' + kind)
        s = wx(until(e, lambda s, k=kind: s['shown'] == k and s['layer'], kind + ' drawn'))
        f0 = s['frames_drawn']
        time.sleep(1.6)
        assert wx(e.dump())['frames_drawn'] > f0, kind + ' does not move'
    e.clankshire('debug:weather:auto')
    s = wx(until(e, lambda s: s['source'] == 'off' and s['shown'] is None, 'weather off again'))
    assert s['tiles'] == 0 and s['hud'] is None, s
    no_errors(e.dump())


def test_weather_interior_and_switch(e):
    """No weather in an interior; the switch weather off draws nothing; random draws a kind of the theme."""
    th = e.manifest()
    inner = next(k for k in th['maps'] if k.startswith(LAGER + '/'))
    sx, sy = next(iter(th['maps'][inner]['spawns'].values()))[:2]
    e.fresh(LAGER, client=dict(CLIENT, weather='random'))
    s = wx(until(e, lambda s: s['source'] == 'random' and s['until_ms'], 'random weather'))
    assert s['kind'] in ('clear', 'rain', 'fog', 'snow') and 20 * 60000 - 5000 <= s['until_ms'] <= 90 * 60000, s
    e.clankshire('debug:weather:rain')
    until(e, lambda s: s['layer'], 'rain drawn')
    e.clankshire('debug:tp:%d,%d,%s' % (sx, sy, inner))
    s = wx(until(e, lambda s: s['shown'] is None and not s['layer'] and e.dump()['map'] == inner, 'no rain inside'))
    assert s['kind'] == 'rain' and s['hud'] is None and s['tiles'] == 0, s
    out = th['maps'][LAGER]['spawns']['default']
    e.clankshire('debug:tp:%d,%d,%s' % (out[0], out[1], LAGER))
    until(e, lambda s: s['shown'] == 'rain' and s['layer'], 'rain outside again')
    e.clankshire('debug:set:hide:weather')                     # hidden means not drawn (not drawn and frozen)
    until(e, lambda s: s['shown'] == 'rain' and not s['layer'] and s['tiles'] == 0, 'rain hidden')
    e.clankshire('debug:set:hide:')
    until(e, lambda s: s['shown'] == 'rain' and s['layer'], 'rain shown again')
    e.clankshire('debug:weather:auto')
    e.clankshire('debug:set:weather:off')
    s = wx(until(e, lambda s: s['mode'] == 'off' and s['shown'] is None and s['tiles'] == 0, 'weather off'))
    assert s['hud'] is None and s['source'] == 'off', s
    no_errors(e.dump())


def test_weather_real_unreachable(e):
    """weather real with a wrong address: no error anywhere, silent fallback to random (dump fallback true)."""
    e.fresh(LAGER, client=dict(CLIENT, weather='off', weather_place='Bern'))
    e.clankshire('debug:weather:url:' + quote(WRONG, safe=''))         # before real: never the real service
    e.clankshire('debug:set:weather:real')
    s = wx(until(e, lambda s: s['real']['fetches'] >= 1 and not s['real']['busy'] and s['real']['ok'] is False,
                 'attempt failed', timeout=15))
    assert s['url'] == WRONG and s['fallback'] is True and s['source'] == 'random' and s['mode'] == 'real', s
    assert s['real']['error'], s
    n = s['real']['fetches']
    time.sleep(1.5)
    s = wx(e.dump())
    assert s['real']['fetches'] == n, 'asked again within 30 minutes: %d -> %d' % (n, s['real']['fetches'])
    d = e.dump()
    no_errors(d)
    assert e.status().get('errors') == [], e.status().get('errors')


class Stub(BaseHTTPRequestHandler):
    seen = []

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        Stub.seen.append(u.path)
        if u.path == '/v1/search':
            body = {'results': [{'name': q.get('name', ['?'])[0], 'latitude': 46.95, 'longitude': 7.45}]}
        elif u.path == '/v1/forecast':
            body = {'current': {'time': '2026-11-13T12:00', 'weather_code': 73}}
        else:
            self.send_response(404)
            self.end_headers()
            return
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


def test_weather_real_stub(e):
    """weather real against a local stub (never the real service): place geocoded, weather code 73 -> snow drawn."""
    srv = HTTPServer(('127.0.0.1', 0), Stub)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        base = 'http://127.0.0.1:%d' % srv.server_address[1]
        Stub.seen = []
        e.fresh(LAGER, client=dict(CLIENT, weather='off', weather_place='Teststadt'))
        e.clankshire('debug:weather:url:' + quote(base, safe=''))
        e.clankshire('debug:set:weather:real')
        # hud and layer are what the last render drew: wait for the render after the change too (until then a random
        # kind from before the answer can still stand there)
        s = wx(until(e, lambda s: s['real']['ok'] is True and s['shown'] == 'snow' and s['hud'] == 'Snow',
                     'snow from the stub', timeout=15))
        assert s['source'] == 'real' and s['real']['code'] == 73 and s['fallback'] is False and s['hud'] == 'Snow', s
        assert Stub.seen == ['/v1/search', '/v1/forecast'], Stub.seen
        assert s['real']['coords']['lat'] == 46.95, s['real']
        no_errors(e.dump())
    finally:
        srv.shutdown()
        srv.server_close()


def inactive_window(e):
    """Measure as the runner shows the window: visible, not active (copy of tests/e2e/test_settings_c4.py)."""
    if not e.window_active():
        return False
    try:
        mons = json.loads(e.hypr('monitors', '-j') or '[]')
        me = json.loads(e.hypr('activewindow', '-j') or '{}').get('workspace', {}).get('id')
        other = next((m['name'] for m in mons if (m.get('activeWorkspace') or {}).get('id') != me), None)
    except ValueError:
        other = None
    if other:
        e.hypr('dispatch', 'hl.dsp.focus({ monitor = "%s" })' % other)
        e.wait(lambda: not e.window_active(), 2, what='test window inactive')
        time.sleep(0.5)
    return True


def test_weather_perf_night_rain_crowd(e):
    """Spec 02 §13: rain at night on lager with the scenario crowd, the window visible and inactive; compared with the
    same night without weather. Values in .dev/<inst>/perf-e1.json."""
    out = {}
    e.write_state('world.json', EMPTY)
    e.fresh(LAGER, client=dict(CLIENT, movement='free', weather='off'))
    out['window_active_before'] = {'active': inactive_window(e)}
    e.clankshire('debug:fake:crowd')
    e.wait(lambda: (lambda x: x if len([f for f in x['figures'] if f.get('agent')]) >= 11 else None)(e.dump()), 15,
           what='crowd figures')
    time.sleep(12)                                       # everyone walked to their places
    e.clankshire('debug:fake:pause')
    e.clankshire('debug:time:23:00')
    time.sleep(2)
    d = e.dump()
    out['night'] = dict(e.measure(6), figures=len(d['figures']))
    e.clankshire('debug:weather:rain')
    until(e, lambda s: s['layer'], 'rain drawn')
    time.sleep(1)
    d = e.dump()
    m = e.measure(6)
    out['night_rain'] = dict(m, figures=len(d['figures']), tiles=wx(d)['tiles'])
    e.clankshire('debug:fake:off')
    path = os.path.join(e.dev_dir, 'perf-e1.json')
    with open(path, 'w') as f:
        json.dump(out, f, indent=1)
    for k, v in out.items():
        print('      %-10s %s' % (k, json.dumps({x: v[x] for x in ('draws_per_s', 'frame_ms_avg', 'frame_ms_max_s', 'cpu_pct',
                                                                  'figures', 'tiles', 'active') if x in v})))
    r = out['night_rain']
    assert r['draws_per_s'] <= 9.5, 'rain draws more often than the animation timer (8/s): %r' % r
    assert r['frame_ms_avg'] < 4.0, r
    assert r['cpu_pct'] < 10.0, r
    no_errors(e.dump())
