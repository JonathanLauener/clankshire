"""A3 acceptance: start, test figures, quiet, faulty system, panels, teleport, debug channel (Spec 02 §11)."""
import os
import subprocess
import time

START_LIMIT_S = 1.5


def e2e_dev():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools', 'dev.sh')


def collision(e, map_id):
    return e.tile_rows(e.manifest()['maps'][map_id])          # tile grid from the collision cells (W1)


def free(rows, t):
    x, y = t
    return 0 <= y < len(rows) and 0 <= x < len(rows[y]) and rows[y][x] == '.'


def tile_of(pos, tile):
    return [int(pos[0] // tile), int(pos[1] // tile)]


def spawned(d):
    """The test figures of debug:spawn (dump test: true). The residents of the current project stand on its map as
    soon as the instance has a space (agents system, Spec 03 §4): they are not counted here."""
    return [f for f in d['figures'] if f.get('test')]


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def test_start(e):
    """Dump shows map testfeld, N, scale, no errors; switch to clankshire until the first ready dump < 1.5 s."""
    d, secs = e.fresh('testfeld')
    print('      Start: %.3f s bis zum ersten Dump (im Mod %s ms bis zum ersten Bild), N %s, Skalierung %s (%s)'
          % (secs, d['start_ms'], d['n'], d['scale'], d['scale_how']))
    assert secs < START_LIMIT_S, 'start took %.2f s' % secs
    assert d['map'] == 'testfeld', d['map']
    assert d['n'] in e.manifest()['scales'], d['n']
    assert d['scale'] and d['scale'] > 0, d['scale']
    assert d['scale_how'] == 'hyprctl', d['scale_how']
    assert d['zoom'] == 1, d['zoom']
    assert d['renders'] >= 1
    assert d['player']['map'] == 'testfeld' and free(collision(e, 'testfeld'), d['player']['tile'])
    assert d['timers']['logic'] is True
    no_errors(e, d)


def proc_start(pid):
    """Start of a process on the wall clock, to the clock tick: now - (uptime - starttime). /proc/stat btime
    is cut to whole seconds and would add up to 1 s."""
    st = open('/proc/%d/stat' % pid).read().rsplit(')', 1)[1].split()
    now = time.time()
    up = float(open('/proc/uptime').read().split()[0])
    return now - (up - int(st[19]) / os.sysconf('SC_CLK_TCK'))


def test_cold_start(e):
    """App start (process start) until the first dump with a drawn world: under 1.5 s (Spec 02 §13). The dump is
    polled while tools/dev.sh start still runs (it asks herdr-app status only every 0.5 s)."""
    e.fresh('testfeld')                  # clankshire is the layout the app opens with
    e.dev('stop')
    e.seed_update_notes()                # the new launch shows no update pill (tools/e2e.py "launch state")
    t_launch = time.time()
    proc = subprocess.Popen([e2e_dev(), 'start'], env=e.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        pid = e.wait(lambda: (lambda r: int(r.stdout.strip()) if r.returncode == 0 else None)(e.dev('pid', check=False)),
                     10, interval=0.005, what='pid of the new app')
        started = proc_start(pid)
        d = e.wait(lambda: (lambda x: x if x and x.get('ready') and x.get('map') else None)(e.try_dump(0.3)),
                   10, interval=0.01, what='first ready dump after app start')
        seen = time.time()
    finally:
        out, err = proc.communicate(timeout=70)
    assert proc.returncode == 0, 'dev.sh start: %s %s' % (out, err)
    e.mark_launch()                      # the next tests keep this launch instead of restarting it
    secs = seen - started
    written = d['t'] / 1000.0 - started
    print('      Kaltstart: %.3f s vom Prozessstart bis zum ersten gelesenen Dump mit gezeichneter Welt '
          '(geschrieben nach %.3f s, Startbefehl bis Dump %.3f s, im Mod %s ms bis zum ersten Bild)'
          % (secs, written, seen - t_launch, d['start_ms']))
    assert 0 <= secs < START_LIMIT_S, 'cold start took %.2f s' % secs
    assert d['map'] == 'testfeld'
    no_errors(e, d)


def test_spawn_walk(e):
    """debug:spawn:20: after 10 s every figure has moved, none stands on a blocked tile, depth sorted by y."""
    e.fresh('testfeld')
    e.clankshire('debug:spawn:20')
    d0 = e.dump()
    assert len(spawned(d0)) == 20, len(spawned(d0))
    rows = collision(e, 'testfeld')
    tile = d0['map_size'][2]
    start = {f['id']: f['pos'] for f in spawned(d0)}
    t0 = time.time()
    samples = 0
    while time.time() - t0 < 10:
        time.sleep(0.5)
        d = e.dump()
        samples += 1
        for f in spawned(d):
            assert free(rows, f['tile']), '%s on blocked tile %r' % (f['id'], f['tile'])
            assert free(rows, tile_of(f['pos'], tile)), '%s at %r (blocked)' % (f['id'], f['pos'])
        ys = [y for _, y in d['depth']]
        assert ys == sorted(ys), 'depth layer not sorted by y: %r' % d['depth']
    d = e.dump()
    moved = [f['id'] for f in spawned(d) if f['steps'] > 0 or f['pos'] != start[f['id']]]
    still = [f['id'] for f in spawned(d) if f['id'] not in moved]
    assert not still, 'figures that never moved in 10 s: %r' % still
    drawn = {i for i, _ in d['depth']}
    assert all('fig-' + f['id'] in drawn for f in spawned(d)), 'not every figure in the depth layer'
    assert 'fig-player' in drawn
    assert d['timers']['anim'] is True or not d['window_active'], d['timers']
    print('      20 Figuren: %d Dumps, Schritte gesamt %d, Zeichnungen %d' % (samples, sum(f['steps'] for f in spawned(d)), d['renders']))
    no_errors(e, d)


def test_quiet(e):
    """Without figures the render counter does not grow within 5 s (sitting off: it may start inside the window)."""
    e.fresh('testfeld', client={'format': 1, 'sit_after_s': 0})
    now = time.localtime()
    if now.tm_sec > 50:                 # the HUD clock redraws once per minute: stay inside one minute
        time.sleep(62 - now.tm_sec)
    time.sleep(0.5)
    # The agents system builds the residents of the instance's space (if it has one) in its first logic ticks: on
    # the project's map lager, not on testfeld; wait for it, then nothing may draw.
    e.wait(lambda: (lambda x: x if x['systems']['agents']['syncs'] >= 2 else None)(e.dump()), 3, what='agents synced')
    d0 = e.dump()
    time.sleep(5)
    d1 = e.dump()
    print('      Ruhe: Zeichnungen %d -> %d, Takt %r' % (d0['renders'], d1['renders'], d1['timers']))
    assert d1['renders'] == d0['renders'], 'renders grew from %d to %d' % (d0['renders'], d1['renders'])
    assert d1['timers']['anim'] is False, d1['timers']
    no_errors(e, d1)


def test_faulty_system(e):
    """A deliberately broken system is switched off after three errors; the world runs on; errors in the dump."""
    e.fresh('testfeld')
    e.clankshire('debug:spawn:5')
    e.clankshire('debug:system:faulty')
    d = e.wait(lambda: (lambda x: x if not x['systems'].get('faulty', {}).get('on', True) else None)(e.dump()),
               4, interval=0.2, what='faulty switched off')
    sysd = d['systems']['faulty']
    assert sysd['errors'] == 3, sysd
    ticks = [x for x in d['errors'] if x['where'] == 'system faulty.tick']
    assert len(ticks) == 3 and 'deliberate test error' in ticks[0]['msg'], d['errors']
    assert any(x['where'] == 'system faulty' for x in d['errors']), d['errors']
    steps0 = sum(f['steps'] for f in spawned(d))
    r0 = d['renders']
    time.sleep(3)
    d2 = e.dump()
    assert len([x for x in d2['errors'] if x['where'] == 'system faulty.tick']) == 3, 'faulty still called'
    assert sum(f['steps'] for f in spawned(d2)) > steps0, 'figures stopped walking'
    assert d2['renders'] > r0, 'world stopped drawing'
    assert d2['systems']['wander']['on'] is True
    e.clankshire('debug:clear')
    assert e.dump()['errors'] == []


def test_panel_and_events(e):
    """debug:open/debug:close with the test panel; mode, panel field and the events ui.open / ui.close."""
    e.fresh('testfeld')
    e.clankshire('debug:open:test:hallo')
    d = e.dump()
    assert d['mode'] == 'test' and d['panel']['id'] == 'test' and d['panel']['args'] == 'hallo', (d['mode'], d['panel'])
    assert any(ev['type'] == 'ui.open' and ev['data']['panel'] == 'test' for ev in d['events']), d['events']
    e.clankshire('debug:close')
    d = e.dump()
    assert d['mode'] == 'walk' and d['panel'] is None, (d['mode'], d['panel'])
    assert any(ev['type'] == 'ui.close' for ev in d['events'])
    e.clankshire('debug:open:nichtda')
    d = e.dump()
    assert d['mode'] == 'walk' and any('unknown panel' in x['msg'] for x in d['errors']), d['errors']
    e.clankshire('debug:clear')
    # The way back from a panel to the engine: the test panel closes itself through ctx.after and ctx.closePanel.
    e.clankshire('debug:open:test:close-after-300')
    d = e.dump()
    assert d['mode'] == 'test' and d['panel']['ctx'] is True and d['panel']['timer'] is True, d['panel']
    d = e.wait(lambda: (lambda x: x if x['mode'] == 'walk' else None)(e.dump()), 2, interval=0.05,
               what='test panel closed itself')
    closes = [ev for ev in d['events'] if ev['type'] == 'ui.close' and ev['data']['panel'] == 'test']
    assert len(closes) == 2 and d['panel'] is None and d['timers']['jobs'] == 0, (closes, d['panel'], d['timers'])
    no_errors(e, d)


def test_teleport_and_maps(e):
    """debug:tp on the same map and into the interior; the camera follows; events player.moved / player.map."""
    e.fresh('testfeld')
    e.clankshire('debug:tp:3,8')
    d = e.dump()
    assert d['player']['tile'] == [3, 8] and d['player']['map'] == 'testfeld'
    e.clankshire('debug:tp:2,2,testfeld/haus')
    d = e.dump()
    assert d['map'] == 'testfeld/haus' and d['player']['map'] == 'testfeld/haus' and d['player']['tile'] == [2, 2], d['player']
    assert any(ev['type'] == 'player.map' and ev['data']['map'] == 'testfeld/haus' for ev in d['events'])
    e.clankshire('debug:tp:10,4,testfeld')
    d = e.dump()
    assert d['map'] == 'testfeld' and d['player']['tile'] == [10, 4]
    no_errors(e, d)


def test_lager_and_fallback(e):
    """The big map lager: chunks and props culled to the view, animated props run the animation timer;
    a character that the manifest does not know is drawn with the theme's fallback figure."""
    d, _ = e.fresh('lager', client={'format': 1, 'char': 'gibt-es-nicht'})
    assert d['map'] == 'lager', d['map']
    time.sleep(0.5)
    d = e.dump()
    lager = e.manifest()['maps']['lager']
    props = [i for i, _ in d['depth'] if i.startswith('prop-')]
    assert 0 < len(props) < len(lager['props']), 'props drawn %d of %d (culling)' % (len(props), len(lager['props']))
    animated = {'prop-' + p['id'] for p in lager['props'] if p.get('frames', 1) > 1}
    if d['window_active'] and animated & set(props):
        assert d['timers']['anim'] is True, d['timers']
    assert d['player']['char'] == 'gibt-es-nicht' and d['player']['fallback'] is True, d['player']
    assert 'fig-player' in {i for i, _ in d['depth']}, 'player with fallback figure not drawn'
    no_errors(e, d)


def test_figure_looks(e):
    """Bubble, hop (needs_you), dimmed figure and a work slot draw without errors; slot fallbacks hold."""
    e.fresh('testfeld')
    e.clankshire('debug:spawn:3:stand:5,5')
    d = e.dump()
    ids = [f['id'] for f in spawned(d)]
    e.clankshire('debug:fig:%s:state:"needs_you"' % ids[0])
    e.clankshire('debug:fig:%s:bubble:"!"' % ids[0])
    e.clankshire('debug:fig:%s:dim:true' % ids[1])
    e.clankshire('debug:fig:%s:anim:"work.forge"' % ids[2])
    e.clankshire('debug:fig:%s:dir:"left"' % ids[2])
    time.sleep(0.5)
    d = e.dump()
    f = {x['id']: x for x in spawned(d)}
    assert f[ids[0]]['bubble'] == '!' and f[ids[0]]['state'] == 'needs_you'
    assert f[ids[1]]['dim'] is True and f[ids[2]]['anim'] == 'work.forge'
    assert {'fig-' + i for i in ids} <= {i for i, _ in d['depth']}
    no_errors(e, d)


def test_scale_fallbacks(e):
    """Display scale without hyprctl: screenshot width / viewport width, then client.json."""
    d, _ = e.fresh('testfeld', client={'format': 1, 'scale_via': 'shot'})
    assert d['scale_how'] == 'shot' and abs(d['scale'] - 1.25) < 0.01, (d['scale_how'], d['scale'])
    d, _ = e.fresh('testfeld', client={'format': 1, 'scale_via': 'client', 'scale': 1.25})
    assert d['scale_how'] == 'client' and d['scale'] == 1.25, (d['scale_how'], d['scale'])
    d, _ = e.fresh('testfeld')
    assert d['scale_how'] == 'hyprctl'
    no_errors(e, d)
