"""E2 acceptance in the app (plan/prompts/E2-eigenleben.md, Spec 04 §16): the life of the free residents.

Theme lager, map lager, scenario residents (one space, five residents, no agent until 10 s of fake time). Life is
switched on per test (client.json "life": true; tools/e2e.py fresh() writes false otherwise). The life clock runs
fast (debug:life:fast) for "minutes of fake time", its time of day is set with debug:life:time. Checks go through the
dump: figures (tile, map, moving, anim, dir, bubble, life), systems.life (history, plans, gate, greet, messenger,
update), never through pictures. The messenger's update is a stub (debug:life:update): run("app.update") never runs.
"""
import importlib.util
import json
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('e2e_settings_c4_helpers', os.path.join(HERE, 'test_settings_c4.py'))
_C4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_C4)
inactive_window = _C4.inactive_window

LAGER = 'lager'
WORLD = {'format': 1, 'projects': {'local:sp1': {'map': LAGER}}}
RESIDENTS = ['anselm', 'bruno', 'edda', 'mira', 'till']
FAST = 6


def tap(e, key):
    e.clankshire('key:down:' + key)
    e.clankshire('key:up:' + key)


def life(d):
    return d['systems']['life']


def fig(d, fid):
    return next((f for f in d['figures'] if f['id'] == fid), None)


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    assert life(d)['last_error'] is None, life(d)['last_error']


def start(e, on=True, scenario='residents', n=5):
    """A new world on lager with the scenario loaded (paused) and its figures built."""
    e.write_state('world.json', WORLD)
    e.fresh(LAGER, client={'format': 1, 'sit_after_s': 0, 'free_drift_after_s': 0, 'life': on})
    e.clankshire('debug:fake:%s:paused' % scenario)
    ok = lambda d: ((d['systems']['agents'].get('fake') or {}).get('name') == scenario
                    and not d['systems']['agents']['pending_build'] and len(d['figures']) >= n)
    return e.wait(lambda: (lambda d: d if ok(d) else None)(e.dump()), 6, interval=0.1, what='scenario %s' % scenario)


def maps(e):
    return e.manifest(LAGER)['maps']


def grids(e):
    return {mid: e.tile_rows(m) for mid, m in maps(e).items()}


def check_tiles(d, rows):
    """Standing figures: never two on one tile, never on a blocked tile."""
    seen = {}
    for f in d['figures']:
        if f['moving'] or f['tile'] is None:
            continue
        x, y = f['tile']
        r = rows.get(f['map'])
        assert r and r[y][x] == '.', '%s stands on a blocked tile %s %s' % (f['id'], f['map'], f['tile'])
        k = (f['map'], x, y)
        assert k not in seen, '%s and %s on %s' % (f['id'], seen[k], k)
        seen[k] = f['id']


def face_to(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    if abs(dx) > abs(dy):
        return 'left' if dx < 0 else 'right'
    return 'up' if dy < 0 else 'down'


def free_neighbour(d, rows, f):
    taken = {(g['map'], tuple(g['tile'])) for g in d['figures']}
    for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1)):
        t = (f['tile'][0] + dx, f['tile'][1] + dy)
        if rows[f['map']][t[1]][t[0]] == '.' and (f['map'], t) not in taken:
            return t
    return None


# ---- tests ---------------------------------------------------------------------------------------------------------
def test_life_five_residents(e):
    """Five free residents, 3 minutes of life time (12:00, 6 x): every figure had at least two activities, no figure
    stands on a blocked tile, no tile is held twice."""
    start(e)
    rows = grids(e)
    e.clankshire('debug:life:time:12:00')
    e.clankshire('debug:life:fast:%d' % FAST)
    end = time.time() + 180.0 / FAST
    n = 0
    while time.time() < end:
        d = e.dump()
        check_tiles(d, rows)
        n += 1
        time.sleep(0.3)
    d = e.dump()
    hist = life(d)['history']
    for r in RESIDENTS:
        assert len(set(hist.get(r, []))) >= 2, '%s: %s' % (r, hist.get(r))
    assert life(d)['hooked'] and life(d)['on'], life(d)
    no_errors(e, d)
    print('      %d dumps checked, history %s' % (n, json.dumps(hist)))


WALK_MARGIN_S = 8.0     # real seconds: walking keeps its real speed (not the life clock), the way to the beds


def test_life_night_beds(e):
    """debug:life:time:23:30: after 2 minutes of life time at least three figures sleep at bed places. One deadline
    from setting the clock: 2 minutes of life time (120/FAST real seconds) plus WALK_MARGIN_S for the walk itself
    (walking runs at real speed); the strict 2-minute limit of the decisions alone is the node test's
    (life_logic.test.mjs)."""
    start(e)
    beds = set()
    for mid, m in maps(e).items():
        for p in m.get('places', []):
            if p['kind'] == 'bed':
                for s in p['spots']:
                    beds.add((mid, tuple(s['at'])))
    e.clankshire('debug:life:time:23:30')
    e.clankshire('debug:life:fast:%d' % FAST)
    t0 = time.time()

    def sleeping(d):
        return [f['id'] for f in d['figures'] if f.get('life') and f['life']['act'] == 'sleep' and not f['moving']
                and f['anim'] == 'sleep' and f['bubble'] == 'z' and (f['map'], tuple(f['tile'])) in beds]
    left = t0 + 120.0 / FAST + WALK_MARGIN_S - time.time()
    d = e.wait(lambda: (lambda d: d if len(sleeping(d)) >= 3 else None)(e.dump()), max(left, 0.5), interval=0.3,
               what='three asleep at beds within 2 min of life time plus the walk')
    print('      took %.1f s real (budget %.1f s)' % (time.time() - t0, 120.0 / FAST + WALK_MARGIN_S))
    assert life(d)['phase'] == 'night', life(d)['phase']
    check_tiles(d, grids(e))
    no_errors(e, d)
    print('      asleep at beds: %s' % sleeping(d))


def test_life_visit_then_work(e):
    """A figure in a visit gets work: it goes within 3 s, the visit ends (for both)."""
    start(e)
    e.clankshire('debug:life:time:12:00')
    e.clankshire('debug:life:do:bruno:visit:till')
    d = e.wait(lambda: (lambda d: d if (life(d)['figures'].get('bruno') or {}).get('phase') == 'talk'
                        and fig(d, 'bruno')['anim'] == 'talk' else None)(e.dump()), 30, interval=0.2, what='talking')
    assert fig(d, 'till')['bubble'] == '…' and fig(d, 'bruno')['bubble'] == '…', (fig(d, 'till'), fig(d, 'bruno'))
    e.clankshire('debug:step:10000')                     # t1 and t2 come
    t0 = time.time()
    d = e.wait(lambda: (lambda d: d if fig(d, 'bruno')['agent'] and fig(d, 'bruno')['moving'] else None)(e.dump()), 3,
               interval=0.1, what='bruno goes to work')
    took = time.time() - t0
    assert d['systems']['agents']['cast'].get('t1') == 'bruno', d['systems']['agents']['cast']
    assert 'bruno' not in life(d)['figures'] and 'till' not in life(d)['figures'], life(d)['figures']
    d = e.wait(lambda: (lambda d: d if fig(d, 'till')['bubble'] != '…' else None)(e.dump()), 2, what='till ends the visit')
    no_errors(e, d)
    print('      bruno left the visit after %.2f s' % took)


def test_life_turns_to_player(e):
    """The player steps next to a sitting figure: it looks at him."""
    start(e)
    rows = grids(e)
    e.clankshire('debug:life:time:12:00')
    e.clankshire('debug:life:do:anselm:sit')
    d = e.wait(lambda: (lambda d: d if (life(d)['figures'].get('anselm') or {}).get('act') == 'sit'
                        and not fig(d, 'anselm')['moving'] and fig(d, 'anselm')['tile'] == life(d)['figures']['anselm']['at']
                        else None)(e.dump()), 30, interval=0.2, what='anselm sits')
    a = fig(d, 'anselm')
    nb = free_neighbour(d, rows, a)
    assert nb, 'no free tile next to anselm %s' % a['tile']
    want = face_to(a['tile'], nb)
    e.clankshire('debug:tp:%d,%d,%s' % (nb[0], nb[1], a['map']))
    d = e.wait(lambda: (lambda d: d if fig(d, 'anselm')['dir'] == want else None)(e.dump()), 2, what='anselm looks at the player')
    time.sleep(1.2)
    d = e.dump()
    assert fig(d, 'anselm')['dir'] == want, fig(d, 'anselm')
    assert d['player']['tile'] == list(nb), d['player']
    no_errors(e, d)


def test_life_switch_off(e):
    """Switch off: every resident back at its home tile."""
    start(e)
    homes = maps(e)[LAGER]['homes']
    e.clankshire('debug:life:time:12:00')
    e.clankshire('debug:life:fast:%d' % FAST)
    e.wait(lambda: (lambda d: d if len(life(d)['figures']) >= 2 else None)(e.dump()), 15, interval=0.3, what='life runs')
    e.clankshire('debug:set:life:false')

    def at_home(d):
        return all(not fig(d, r)['moving'] and fig(d, r)['tile'] == homes[r] and fig(d, r)['map'] == LAGER
                   and fig(d, r)['state'] == 'home' for r in RESIDENTS)
    d = e.wait(lambda: (lambda d: d if at_home(d) else None)(e.dump()), 40, interval=0.3, what='everyone at home')
    assert life(d)['figures'] == {} and not life(d)['on'], life(d)
    no_errors(e, d)


def test_life_welcome_gate(e):
    """After 10 minutes away the figures that finished meanwhile wait at the gate, a greeting counts them; talking to
    one (the dialog view) sends it to the fire."""
    start(e, scenario='done', n=5)
    e.clankshire('debug:life:away:11')
    e.clankshire('debug:step:20000')                     # t1 finishes while away
    e.wait(lambda: (lambda d: d if any(a['status'] == 'done' for a in d['agents']) else None)(e.dump()), 3, what='t1 done')
    e.clankshire('debug:life:back')
    d = e.wait(lambda: (lambda d: d if life(d)['greet'] else None)(e.dump()), 3, what='greeting')
    g = life(d)['gate']
    assert len(g) == 1 and life(d)['greet']['n'] == 1, (g, life(d)['greet'])
    fid = next(iter(g))
    assert 'welcome' in life(d)['greet']['text'].lower(), life(d)['greet']
    d = e.wait(lambda: (lambda d: d if not fig(d, fid)['moving'] and fig(d, fid)['tile'] == g[fid] else None)(e.dump()),
               30, interval=0.3, what='%s at the gate' % fid)
    assert fig(d, fid)['bubble'] == '✓' and fig(d, fid)['life']['act'] == 'gate', fig(d, fid)
    e.clankshire('debug:set:lang:de')
    d = e.dump()
    assert 'willkommen' in life(d)['greet']['text'].lower(), life(d)['greet']
    e.clankshire('debug:open:dialog:' + fid)
    d = e.wait(lambda: (lambda d: d if life(d)['gate'] == {} else None)(e.dump()), 3, what='gate wait ended')
    e.clankshire('debug:close')
    d = e.wait(lambda: (lambda d: d if fig(d, fid)['tile'] != g[fid] else None)(e.dump()), 10, interval=0.3,
               what='%s leaves the gate' % fid)
    no_errors(e, d)


def test_life_messenger(e):
    """A ready update (stub of updates()): the messenger of the theme slot comes to the fire; E opens the news with the
    headlines; "restart" asks first (No changes nothing), Yes counts the stub's restart (never run("app.update"));
    "later" stores the version and the messenger goes."""
    start(e, on=False)
    rows = grids(e)
    u = {'app': {'version': '0.1.15', 'ready': '9.9.9', 'updates': True},
         'notes': [{'version': '9.9.9', 'date': '2026-11-13', 'spotlight': False,
                    'items': [{'headline': 'Faster terminals', 'detail': '', 'fixed': False, 'media': []},
                              {'headline': 'A new theme', 'detail': '', 'fixed': False, 'media': []}]}],
         'core': {'version': None, 'managed': None, 'ready': None, 'updating': False, 'error': None},
         'checked': None, 'checks': True, 'checking': False}
    e.clankshire('debug:life:update:' + _enc(json.dumps(u)))
    d = e.wait(lambda: (lambda d: d if (life(d)['messenger'] or {}).get('state') == 'wait' else None)(e.dump()), 30,
               interval=0.3, what='messenger at the fire')
    m = fig(d, 'herdr-messenger')
    assert m and m['char'] == 'platzhalter' and m['tag'][0] == 'Builder of Herdr', m
    check_tiles(d, rows)
    nb = free_neighbour(d, rows, m)
    e.clankshire('debug:tp:%d,%d,%s' % (nb[0], nb[1], m['map']))
    time.sleep(0.3)
    tap(e, 'e')
    d = e.wait(lambda: (lambda d: d if d['panel'] and d['panel']['id'] == 'news' else None)(e.dump()), 3, what='news open')
    p = d['panel']
    assert p['version'] == '9.9.9' and p['headlines'] == ['Faster terminals', 'A new theme'], p
    assert p['items'] == ['restart', 'later'], p
    tap(e, 'enter')                                  # restart -> the question, "No" chosen
    d = e.wait(lambda: (lambda d: d if d['panel'] and d['panel']['confirm'] else None)(e.dump()), 2, what='question')
    assert d['panel']['item'] == 'no', d['panel']
    tap(e, 'enter')                                  # No: nothing happens
    d = e.wait(lambda: (lambda d: d if d['panel'] and not d['panel']['confirm'] else None)(e.dump()), 2, what='back')
    assert life(d)['update']['applied'] == 0, life(d)['update']
    tap(e, 'enter')
    tap(e, 'w')                                      # Yes
    d = e.wait(lambda: (lambda d: d if d['panel'] and d['panel'].get('item') == 'yes' else None)(e.dump()), 2, what='yes')
    tap(e, 'enter')
    d = e.wait(lambda: (lambda d: d if life(d)['update']['applied'] == 1 and not d['panel'] else None)(e.dump()), 2,
               what='restart counted by the stub')
    # later: open again, choose "later"
    tap(e, 'e')
    e.wait(lambda: (lambda d: d if d['panel'] and d['panel']['id'] == 'news' else None)(e.dump()), 3, what='news again')
    tap(e, 's')
    tap(e, 'enter')
    d = e.wait(lambda: (lambda d: d if not fig(d, 'herdr-messenger') else None)(e.dump()), 30, interval=0.3,
               what='messenger gone')
    assert life(d)['update']['dismissed'] == '9.9.9', life(d)['update']
    c = json.load(open(e.state_path('client.json')))
    assert c.get('news_seen') == '9.9.9', c
    e.clankshire('debug:life:update:off')
    no_errors(e, d)


def _enc(s):
    from urllib.parse import quote
    return quote(s, safe='')


def test_life_perf(e):
    """Spec 02 §13 ("5 working figures, player stands": under 10 % of a core) with five free figures living their own
    life, measured with the test window visible but inactive. The life clock runs FAST times as fast, so decisions and
    walks go on during the measurement; the test checks that they did (plans, decisions, figures walking)."""
    start(e)
    e.clankshire('debug:life:time:12:00')
    e.clankshire('debug:life:fast:%d' % FAST)
    was = inactive_window(e)
    time.sleep(8)                                    # the first decisions (staggered) are made
    now = time.localtime()
    if now.tm_sec > 48:                              # the HUD clock redraws once per minute: not inside
        time.sleep(62 - now.tm_sec)
    d0 = e.dump()
    m = e.measure(8)
    d = e.dump()
    plans = life(d)['figures']
    made = life(d)['decisions'] - life(d0)['decisions']
    walked = sum(1 for r in RESIDENTS if fig(d, r)['tile'] != fig(d0, r)['tile'] or fig(d, r)['moving'])
    print('      Bank Eigenleben, 5 freie Figuren, Spieler steht:', json.dumps(m), 'plans', len(plans),
          'decisions during', made, 'figures moved', walked, 'was active', was)
    assert not m['active'], 'window active during the measurement'
    assert len([r for r in RESIDENTS if r in plans]) >= 4, plans
    assert made >= 3, 'only %d decisions during the measurement' % made
    assert walked >= 2, 'only %d figures moved during the measurement' % walked
    assert m['cpu_pct'] < 10.0, m
    no_errors(e, d)
