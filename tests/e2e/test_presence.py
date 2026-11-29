"""F1 acceptance in the app: two windows (INST=<inst> and <inst>b with CORE=<inst>, plan/facts/F0.md) on one core, both
with "shared_core": "self", and the relay relay/clankshire_relay.py on 127.0.0.1 (started here, state in .dev/<inst>/relay,
a fixed test secret, away time AWAY_S instead of 30 min). Both load the fake scenario two-projects (paused): the same
spaces sp1/sp2 (projects shared:sp1, shared:sp2) and agents t1..t6 in both windows. Person A = <inst>, B = <inst>b.
Checks go through the dumps (systems.presence, figures, players, net, fake_log).
"""
import hashlib
import hmac
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RELAY = os.path.join(ROOT, 'relay', 'clankshire_relay.py')
SECRET = 'f1-e2e-secret-0123456789abcdef0123'
AWAY_S = 8
MAP = 'lager'
SCENARIO = 'two-projects'
WORLD = {'format': 1, 'projects': {'shared:sp1': {'map': MAP}, 'shared:sp2': {'map': MAP}}}
A_TILE = (40, 20)
B_TILE = (36, 20)
OTHER_MAP = ('lager/zelt_kommando', (6, 6))
ST = {}                      # shared between the tests of this file: relay, port, peer


# ---- relay ---------------------------------------------------------------------------------------------------------
def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


def relay_start(e, fresh=False):
    state = os.path.join(e.dev_dir, 'relay')
    os.makedirs(state, exist_ok=True)
    cfg = os.path.join(state, 'relay.json')
    with open(cfg, 'w') as f:
        json.dump({'secret': SECRET, 'lan': None}, f)
    os.chmod(cfg, 0o600)
    if fresh:
        with open(os.path.join(state, 'world.json'), 'w') as f:
            json.dump({'format': 1, 'v': 0, 'world': WORLD}, f)
    port = ST.setdefault('port', free_port())
    p = subprocess.Popen([sys.executable, RELAY, '--port', str(port), '--state-dir', state, '--away', str(AWAY_S),
                          '--log', os.path.join(state, 'events.jsonl')],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    line = p.stdout.readline()
    assert '127.0.0.1:%d' % port in line, 'relay did not start: %r' % line
    ST['relay'] = p
    ST['state'] = state
    return p


def relay_stop():
    p = ST.pop('relay', None)
    if p:
        p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
        p.stdout.close()


def client(name, cid):
    return {'format': 1, 'start_menu': False, 'sit_after_s': 0, 'free_drift_after_s': 0, 'shared_core': 'self',
            'relay': {'host': '127.0.0.1', 'port': ST['port'], 'secret': SECRET}, 'name': name, 'cid': cid}


# ---- dumps ---------------------------------------------------------------------------------------------------------
def pres(d):
    return d['systems']['presence']


def fig(d, fid):
    return next((f for f in d['figures'] if f['id'] == fid), None)


def agent_fig(d, addr):
    return next((f for f in d['figures'] if f['agent'] == addr), None)


def until(e, cond, timeout=4.0, what=''):
    return e.wait(lambda: (lambda d: d if cond(d) else None)(e.dump()), timeout, interval=0.05, what=what)


def load(e):
    e.clankshire('debug:fake:%s:paused' % SCENARIO)

    def ok(d):
        s = d['systems']['agents']
        return s.get('fake') and s['fake']['name'] == SCENARIO and len(d['agents']) == 6 and d['project'] == 'shared:sp1'
    return until(e, ok, 8, 'scenario %s in project shared:sp1' % SCENARIO)


def world(e, name, cid, tile):
    e.ensure_running()
    e.write_state('world.json', WORLD)
    e.fresh(MAP, client=client(name, cid))
    load(e)
    e.clankshire('debug:tp:%d,%d,%s' % (tile[0], tile[1], MAP))
    return until(e, lambda d: pres(d)['connected'] and d['player']['tile'] == list(tile), 8, '%s connected' % name)


def projects_panel(d):
    p = d.get('panel') if d else None
    return p if p and p.get('id') == 'projects' and p.get('open') else None


def ids():
    return ST['a_id'], ST['b_id']


def peer_of(d, pid):
    return fig(d, 'peer-' + pid)


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def setup(e):
    if 'b' in ST:
        return ST['b']
    relay_stop()
    relay_start(e, fresh=True)
    da = world(e, 'Anna', 'e2e-a', A_TILE)
    b = e.peer()
    ST['b'] = b
    db = world(b, 'Bert', 'e2e-b', B_TILE)
    ST['a_id'], ST['b_id'] = pres(da)['id'] or da['net']['id'], pres(db)['id'] or db['net']['id']
    return b


# ---- tests ---------------------------------------------------------------------------------------------------------
def test_presence_two_windows_see_each_other(e):
    """Both windows log in (challenge + HMAC hello), each sees the other's figure with its name tag."""
    b = setup(e)
    a_id, b_id = ids()
    assert a_id and b_id and a_id != b_id, (a_id, b_id)
    da = until(e, lambda d: peer_of(d, b_id) is not None, 4, 'A draws B')
    db = until(b, lambda d: peer_of(d, a_id) is not None, 4, 'B draws A')
    print('      A=%s (hmac %s), B=%s (hmac %s)' % (a_id, da['net']['hmac'], b_id, db['net']['hmac']))
    assert da['net']['hmac'] in ('crypto', 'js') and db['net']['hmac'] in ('crypto', 'js')
    assert da['players'][b_id]['name'] == 'Bert' and db['players'][a_id]['name'] == 'Anna'
    assert peer_of(db, a_id)['tag'] == ['Anna', None], peer_of(db, a_id)['tag']
    assert peer_of(db, a_id)['pos'] == da['player']['pos'], (peer_of(db, a_id)['pos'], da['player']['pos'])
    no_errors(e, da)
    no_errors(b, db)


def test_presence_walk_same_tile(e):
    """A walks: B gets the legs (move) and draws A ending on exactly the same position and tile."""
    b = setup(e)
    a_id, _ = ids()
    n0 = pres(b.dump())['counts']['moves_in']
    e.clankshire('key:down:d')
    time.sleep(0.45)
    e.clankshire('key:down:s')
    time.sleep(0.3)
    e.clankshire('key:up:s')
    e.clankshire('key:up:d')
    da = until(e, lambda d: not d['player']['moving'], 4, 'A stands')
    time.sleep(0.2)
    da = e.dump()
    assert not da['player']['moving']
    db = until(b, lambda d: (lambda f: f and not f['moving'] and f['pos'] == da['player']['pos'])(peer_of(d, a_id)),
               3, 'B: A at the same position')
    f = peer_of(db, a_id)
    moves = pres(db)['counts']['moves_in'] - n0
    print('      A %s tile %s; B draws A at %s tile %s; %d legs received' % (da['player']['pos'], da['player']['tile'],
                                                                           f['pos'], f['tile'], moves))
    assert f['tile'] == da['player']['tile'], (f['tile'], da['player']['tile'])
    assert moves >= 2, moves
    assert any(x['dur'] > 0 for x in (f['drawn'] or [])), 'B drew no transition for A: %r' % f['drawn']


def overview_panel(d):
    p = d.get('panel') if d else None
    return p if p and p.get('id') == 'overview' and p.get('open') else None


def test_presence_overview_marker(e):
    """A opens the overview map (M, C3): B is a marker with its name on B's tile."""
    b = setup(e)
    _, b_id = ids()
    db = b.dump()
    e.clankshire('key:down:m')
    e.clankshire('key:up:m')
    d = until(e, lambda x: overview_panel(x) is not None, 3, 'A: overview open')
    d = until(e, lambda x: any(m['id'] == 'mate:' + b_id for m in (overview_panel(x) or {}).get('markers', [])), 3,
              'A: marker of B')
    m = next(m for m in overview_panel(d)['markers'] if m['id'] == 'mate:' + b_id)
    print('      overview marker of B: %r (B on %s)' % (m, db['player']['tile']))
    assert m['kind'] == 'mate' and m['name'] == 'Bert' and m['away'] is False, m
    assert m['tile'] == db['player']['tile'], (m['tile'], db['player']['tile'])
    e.clankshire('key:down:escape')
    e.clankshire('key:up:escape')
    until(e, lambda x: overview_panel(x) is None, 3, 'A: overview closed')


def test_presence_map_and_project(e):
    """A goes to another map, then another project: it leaves B's map, and comes back on its return."""
    b = setup(e)
    a_id, _ = ids()
    mp, t = OTHER_MAP
    e.clankshire('debug:tp:%d,%d,%s' % (t[0], t[1], mp))
    db = until(b, lambda d: peer_of(d, a_id) is None and d['players'][a_id]['map'] == mp, 3, 'A gone from B (map)')
    e.clankshire('debug:tp:%d,%d,%s' % (A_TILE[0], A_TILE[1], MAP))
    da = until(e, lambda d: d['player']['tile'] == list(A_TILE) and d['map'] == MAP, 3, 'A back')
    until(b, lambda d: (lambda f: f and f['pos'] == da['player']['pos'])(peer_of(d, a_id)), 3, 'A back on B')
    e.clankshire('debug:set:project:shared%3Asp2')
    until(e, lambda d: d['project'] == 'shared:sp2', 3, 'A in shared:sp2')
    until(b, lambda d: peer_of(d, a_id) is None and d['players'][a_id]['project'] == 'shared:sp2', 3, 'A gone (project)')
    # B's project list (P, C2) names A in shared:sp2 only
    b.clankshire('key:down:p')
    b.clankshire('key:up:p')
    dp = until(b, lambda d: projects_panel(d) is not None, 3, 'B: project list open')
    rows = {r['id']: r for r in projects_panel(dp)['rows']}
    print('      B project list: %s' % [r['text'] for r in projects_panel(dp)['rows'] if r['kind'] == 'project'])
    assert rows['project:shared:sp2']['others'] == ['Anna'], rows['project:shared:sp2']
    assert rows['project:shared:sp1']['others'] == [], rows['project:shared:sp1']
    assert 'Anna' in rows['project:shared:sp2']['text'], rows['project:shared:sp2']['text']
    b.clankshire('key:down:escape')
    b.clankshire('key:up:escape')
    until(b, lambda d: projects_panel(d) is None, 3, 'B: project list closed')
    e.clankshire('debug:set:project:shared%3Asp1')
    until(e, lambda d: d['project'] == 'shared:sp1', 3, 'A in shared:sp1')
    e.clankshire('debug:tp:%d,%d,%s' % (A_TILE[0], A_TILE[1], MAP))
    da = until(e, lambda d: d['player']['tile'] == list(A_TILE) and d['map'] == MAP, 3, 'A on its tile')
    db = until(b, lambda d: (lambda f: f and f['pos'] == da['player']['pos'])(peer_of(d, a_id)), 3, 'A back (project)')
    no_errors(b, db)


def test_presence_talk_shows_on_it(e):
    """A opens the dialog view of the agent t2: B shows "Anna is on it" on t2's tag (and its notice); closed: gone."""
    b = setup(e)
    a_id, _ = ids()
    da = e.dump()
    f2 = agent_fig(da, 't2')
    assert f2, 'no figure for t2 in A'
    e.clankshire('debug:open:dialog:' + f2['id'])
    db = until(b, lambda d: (lambda f: f and len(f['tag']) == 3)(agent_fig(d, 't2')), 3, 'B: t2 tag with a third line')
    tag = agent_fig(db, 't2')['tag']
    print('      B: tag of t2 %r' % tag)
    assert tag[2] == 'Anna is on it', tag
    assert db['players'][a_id]['talk'] == 't2'
    b.clankshire('debug:set:lang:de')
    db = until(b, lambda d: agent_fig(d, 't2')['tag'][2:] == ['Anna ist dran'], 2, 'German text')
    b.clankshire('debug:set:lang:en')
    e.clankshire('debug:close')
    until(b, lambda d: len(agent_fig(d, 't2')['tag']) == 2 and d['players'][a_id]['talk'] is None, 3, 'talk over')


def keys_t2(d):
    return [x for x in (d['fake_log'] or []) if x['verb'] == 'keys' and x['terminal'] == 't2']


def test_presence_answer_first_wins(e):
    """Both press 1 (Yes) on the same blocked agent within milliseconds: the relay lets exactly one key go out, the
    other window refuses with "already answered" (answer.taken)."""
    b = setup(e)
    time.sleep(1.0)                                   # the notice is older than FRESH_MS in both
    na, nb = len(keys_t2(e.dump())), len(keys_t2(b.dump()))
    procs = [subprocess.Popen([os.path.join(ROOT, 'tools', 'dev.sh'), 'do', 'clankshire.key:down:1'], env=x.env,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for x in (e, b)]
    for p in procs:
        p.wait(5)
    e.clankshire('key:up:1')
    b.clankshire('key:up:1')
    time.sleep(1.0)
    da, db = e.dump(), b.dump()
    ka, kb = len(keys_t2(da)) - na, len(keys_t2(db)) - nb
    la, lb = pres(da)['answers'][-1:], pres(db)['answers'][-1:]
    print('      keys out: A %d, B %d; guard A %r; guard B %r' % (ka, kb, la, lb))
    assert sorted([ka, kb]) == [0, 1], (ka, kb)
    loser = lb[0] if kb == 0 else la[0]
    winner = la[0] if kb == 0 else lb[0]
    assert loser['ok'] is False and loser['reason'] == 'answered' and loser['relay'] == 'taken', loser
    assert winner['ok'] is True and winner['relay'] == 'ok', winner


def test_presence_world_set(e):
    """A changes the theme of the project shared:sp1 (world.json through the relay): B switches without a restart."""
    b = setup(e)
    v0 = pres(b.dump())['world_v']
    logins = (e.dump()['net']['connects'], b.dump()['net']['connects'])
    key = urllib.parse.quote('shared:sp1', safe='')
    e.clankshire('debug:presence:project:%s:%s' % (key, urllib.parse.quote(json.dumps({'map': 'buero', 'theme': 'buero'}))))
    db = until(b, lambda d: d['theme'] == 'buero', 5, 'B switched to buero')
    # A's change, and the project system (C2) may fill in the entry's name once: then the version stays put (no
    # back and forth between the two windows)
    time.sleep(1.0)
    v1 = pres(b.dump())['world_v']
    time.sleep(1.0)
    v2 = pres(b.dump())['world_v']
    print('      B theme %s, world_v %s -> %s -> %s' % (db['theme'], v0, v1, v2))
    assert v0 + 1 <= v1 <= v0 + 3 and v2 == v1, (v0, v1, v2)
    with open(os.path.join(ST['state'], 'world.json')) as f:
        rel = json.load(f)['world']['projects']['shared:sp1']
    print('      relay entry shared:sp1: %r' % rel)
    assert rel['theme'] == 'buero', rel
    e.clankshire('debug:presence:project:%s:%s' % (key, urllib.parse.quote(json.dumps({'map': MAP}))))
    until(b, lambda d: d['theme'] == 'lager', 5, 'B back on lager')
    until(e, lambda d: d['theme'] == 'lager', 5, 'A back on lager')
    # a theme switch changes the player's character: {"t":"me"}, no new login (review fix)
    now = (e.dump()['net']['connects'], b.dump()['net']['connects'])
    assert now == logins, 'theme switch logged in again: %r -> %r' % (logins, now)
    for x, t in ((e, A_TILE), (b, B_TILE)):
        x.clankshire('debug:tp:%d,%d,%s' % (t[0], t[1], MAP))
    # statistics come from the relay in the shared realm
    with open(os.path.join(ST['state'], 'stats.json'), 'w') as f:
        json.dump({'figures': {'mira': {'xp': 120}}}, f)
    e.clankshire('debug:presence:stats:7d')
    da = until(e, lambda d: (pres(d)['stats'] or {}).get('source') == 'relay', 3, 'stats from the relay')
    assert pres(da)['stats']['stats'] == {'figures': {'mira': {'xp': 120}}}, pres(da)['stats']


def test_presence_relay_restart(e):
    """Relay gone: both worlds go on, the other player disappears; relay back: both see each other within 10 s."""
    b = setup(e)
    a_id, b_id = ids()
    until(b, lambda d: peer_of(d, a_id) is not None, 4, 'B draws A')
    relay_stop()
    until(e, lambda d: not pres(d)['connected'] and d['players'] == {} and peer_of(d, b_id) is None, 3, 'A alone')
    until(b, lambda d: not pres(d)['connected'] and d['players'] == {} and peer_of(d, a_id) is None, 3, 'B alone')
    e.clankshire('debug:tp:%d,%d,%s' % (A_TILE[0] + 1, A_TILE[1], MAP))     # the world goes on
    da = until(e, lambda d: d['player']['tile'] == [A_TILE[0] + 1, A_TILE[1]], 3, 'A moved without relay')
    no_errors(e, da)
    time.sleep(1.0)
    t0 = time.time()
    relay_start(e)
    seen = lambda d: pres(d)['connected'] and any(f['peer'] for f in pres(d)['figures'])     # noqa: E731
    until(e, seen, 10.5, 'A sees B again')
    until(b, seen, max(0.5, 10.5 - (time.time() - t0)), 'B sees A again')
    secs = time.time() - t0
    # a new relay process hands out ids afresh (same cid, same id holds within one relay run)
    da, db = e.dump(), b.dump()
    ST['a_id'], ST['b_id'] = pres(da)['id'], pres(db)['id']
    print('      both back %.1f s after the relay restart (A=%s, B=%s)' % (secs, ST['a_id'], ST['b_id']))
    assert secs <= 10.0, secs


def test_presence_local_project_and_away(e):
    """A's project becomes local (shared_core null): A has no connection and no other players; B sees A away (dimmed,
    "away" on its tag) and after the away time not at all; A shared again: back with the same id."""
    b = setup(e)
    a_id, b_id = ids()
    until(b, lambda d: peer_of(d, a_id) is not None, 10, 'B draws A')
    e.clankshire('debug:set:shared_core:null')            # no shared world any more: every space is local (Spec 05 §6)
    e.clankshire('debug:set:project:local%3Asp1')         # and A travels to the local project
    da = until(e, lambda d: d['project'] == 'local:sp1' and not d['net']['want'] and d['players'] == {}, 4, 'A local')
    assert peer_of(da, b_id) is None
    db = until(b, lambda d: d['players'].get(a_id, {}).get('away') is True, 3, 'A away in B')
    f = peer_of(db, a_id)
    assert f and f['tag'] == ['Anna', 'away'], f
    assert next(x for x in pres(db)['figures'] if x['peer'] == a_id)['away'] is True
    until(b, lambda d: a_id not in d['players'] and peer_of(d, a_id) is None, AWAY_S + 4, 'A left (leave)')
    # a shared project saved while A has no session reaches the relay with the next welcome (review fix)
    key = urllib.parse.quote('shared:sp9', safe='')
    e.clankshire('debug:presence:project:%s:%s' % (key, urllib.parse.quote(json.dumps({'map': MAP, 'note': 'offline'}))))
    shared_again(e)
    da = e.dump()
    until(b, lambda d: peer_of(d, pres(da)['id']) is not None, 4, 'B draws A again')
    ST['a_id'] = pres(da)['id']

    def raw():
        with open(os.path.join(ST['state'], 'world.json')) as f:
            return json.load(f)['world']['projects'].get('shared:sp9')

    def on_relay():   # no space sp9 runs: the project system (C2) marks the entry "gone" (kept 30 days)
        x = raw()
        return {k: v for k, v in x.items() if k != 'gone'} if isinstance(x, dict) else x
    e.wait(lambda: on_relay() == {'map': MAP, 'note': 'offline'} or None, 3, interval=0.1,
           what='offline entry on the relay (raw: %r)' % (raw(),))
    print('      offline entry on the relay: %r' % (raw(),))
    e.clankshire('debug:presence:project:%s:null' % key)
    e.wait(lambda: on_relay() is None or None, 3, interval=0.1, what='offline entry removed again')


def shared_again(e):
    e.clankshire('debug:set:shared_core:%22self%22')
    e.clankshire('debug:set:project:shared%3Asp1')
    return until(e, lambda d: d['project'] == 'shared:sp1' and pres(d)['connected'], 8, 'A shared again')


def sim_player(port, n, row, stop, stats):
    """A relay client walking back and forth on `row` (drawing pixels): one move leg every LEG_S."""
    s = socket.create_connection(('127.0.0.1', port), timeout=3)
    f = s.makefile('rb')
    ch = json.loads(f.readline())
    auth = hmac.new(SECRET.encode(), ch['nonce'].encode(), hashlib.sha256).hexdigest()
    s.sendall((json.dumps({'t': 'hello', 'name': 'Sim %d' % n, 'char': 'du', 'v': 1, 'cid': 'sim-%d' % n,
                           'auth': auth}) + '\n').encode())
    w = json.loads(f.readline())
    stats.append(w.get('id') if w.get('t') == 'welcome' else w)
    if w.get('t') != 'welcome':
        s.close()
        return
    (x0, x1, y), k = row, 0
    leg_s = 0.6
    while not stop.is_set():
        a, b = (x0, x1) if k % 2 == 0 else (x1, x0)
        s.sendall((json.dumps({'t': 'move', 'project': 'shared:sp1', 'map': MAP, 'from': [a, y], 'to': [b, y],
                               'dur': int(leg_s * 1000), 'dir': 'right' if b > a else 'left'}) + '\n').encode())
        k += 1
        stop.wait(leg_s)
    s.close()


def inactive_window(e):
    """C4: the measurement in a defined state: the test window visible but not active. An earlier test that focused
    it (e.focus_window, test_settings, test_walk, …) leaves it active, and an active window draws its transitions at
    the display's rate (60 per second here) instead of about 26 (plan/FACTS.md "Inaktives Fenster"): the same world
    then costs 10-12 % instead of 6.6 %. The keyboard goes to another monitor (the one the user works on). Returns
    whether the window was active."""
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


def test_presence_three_walking_players_performance(e):
    """Spec 02 §13 with three other players walking in A's view: frame time under 4 ms, CPU under 10 % of a core.
    Measured with the window visible and inactive (inactive_window), as it is when the test runs alone."""
    b = setup(e)
    a_id, b_id = ids()
    if not pres(e.dump())['connected']:
        shared_again(e)
    b.stop()                                          # four players at most: B leaves (away, then leave)
    until(e, lambda d: b_id not in d['players'], AWAY_S + 5, 'B left')
    e.clankshire('debug:tp:%d,%d,%s' % (A_TILE[0], A_TILE[1], MAP))
    rows = e.tile_rows(e.manifest()['maps'][MAP])
    lanes = []
    for y in range(A_TILE[1] - 4, A_TILE[1] + 5):
        xs = [x for x in range(A_TILE[0] - 6, A_TILE[0] + 7) if rows[y][x] == '.']
        if len(xs) >= 4 and y != A_TILE[1]:
            lanes.append((xs[0] * 32 + 16, xs[-1] * 32 + 16, y * 32 + 31))
    assert len(lanes) >= 3, lanes
    stop, got = threading.Event(), []
    th = [threading.Thread(target=sim_player, args=(ST['port'], i, lanes[i], stop, got), daemon=True) for i in range(3)]
    for t in th:
        t.start()
    try:
        until(e, lambda d: len([f for f in pres(d)['figures'] if not f['away']]) == 3 and not
              any(p['away'] for p in d['players'].values()), 5, 'A draws three walking players')
        assert all(isinstance(x, str) for x in got), got
        was_active = inactive_window(e)
        m = e.measure(6)
        d = e.dump()
    finally:
        stop.set()
        for t in th:
            t.join(3)
    print('      3 walking players: %.2f draws/s, frame %.3f ms (max %.3f), CPU %.2f %% (window active before: %s, '
          'while measuring: %s)' % (m['draws_per_s'], m['frame_ms_avg'], m['frame_ms_max_s'], m['cpu_pct'], was_active,
                                    m['active']))
    assert m['frame_ms_avg'] < 4.0, m
    assert m['cpu_pct'] < 10.0, m
    no_errors(e, d)


def test_presence_teardown(e):
    """Ends the relay and the second window (the runner stops both cores)."""
    relay_stop()
    b = ST.pop('b', None)
    if b:
        b.stop()
