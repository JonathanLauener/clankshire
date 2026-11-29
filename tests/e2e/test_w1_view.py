"""W1 parts B and C in the app (G3 play test, 2026-11-12).

B: the step N comes from the theme of the world (theme.json view.min_tiles, Spec 01 §5, Spec 02 §2): the largest built
N that still shows min_tiles tiles across this window; client.json "n" (debug:set:n) wins. The test window may be
narrower than the user's: the expected N is computed from its width and the theme's value.
C: the dialog view's text sizes are logical pixels (Spec 01 §12): device pixels = value x display scale x app zoom, the
same with n 2 and 3; line, radius, shadow, floating and margin stay drawing pixels x N; the pages still fit.
"""
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUILD = os.path.join(ROOT, 'build')
sys.path.insert(0, os.path.join(ROOT, 'tools', 'clankshirelib'))
from manifest import load_built  # noqa: E402  (index and theme files as one object, T5)
_spec = importlib.util.spec_from_file_location('w1_dialog_helpers', os.path.join(ROOT, 'tests', 'e2e', 'test_dialog.py'))
D = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D)

DEFAULT_MIN_TILES = 24


def themes():
    return load_built(BUILD)['themes']


def min_tiles(th):
    v = (th.get('view') or {}).get('min_tiles')
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 8 else DEFAULT_MIN_TILES


def choose_n(width, scales, tile, mt):
    have = sorted(scales)
    ok = [n for n in have if width / (tile * n) >= mt]
    return ok[-1] if ok else have[0]


def built_scales(th, map_id):
    return [int(k) for k in th['maps'][map_id]['chunks']]


def wait_n(e, n, what):
    return e.wait(lambda: (lambda d: d if d['n'] == n else None)(e.dump()), 3, what=what)


def test_w1_view_n_from_theme(e):
    """lager (view.min_tiles of its own) and platzhalter (the default 24, or its own): N as computed from the window."""
    th = themes()
    assert 'view' in th['lager'] and min_tiles(th['lager']) == th['lager']['view']['min_tiles'], th['lager'].get('view')
    cases = [('lager', D.LAGER, D.LAGER_WORLD), ('platzhalter', 'testfeld', {'format': 1})]
    seen = []
    for tid, map_id, world in cases:
        e.ensure_running()
        e.write_state('world.json', world)
        d, _ = e.fresh(map_id, client={'format': 1, 'theme': tid, 'sit_after_s': 0, 'free_drift_after_s': 0})
        assert d['theme'] == tid and d['map'] == map_id, (d['theme'], d['map'])
        width, tile = d['view_dev'][0], d['map_size'][2]
        mt = min_tiles(th[tid])
        want = choose_n(width, built_scales(th[tid], map_id), tile, mt)
        assert d['n'] == want, (tid, 'N from the theme', d['n'], want, width, tile, mt)
        # the override stays first: client.json "n" (here for this run) over the theme
        for n in (2, 3):
            e.clankshire('debug:set:n:%d' % n)
            wait_n(e, n, '%s: n %d' % (tid, n))
        e.clankshire('debug:set:n:null')
        d = wait_n(e, want, '%s: back to the theme N' % tid)
        assert d['errors'] == [], d['errors']
        seen.append((tid, width, tile, mt, want))
    print('      (Theme, Fensterbreite, Kachel, min_tiles, N): %r' % seen)
    if len({w for _, w, _, _, _ in seen}) == 1 and seen[0][4] == seen[1][4]:
        print('      dieses Fenster unterscheidet die Werte nicht (zu schmal oder zu breit): N nur nachgerechnet')
    D.no_errors(e, e.dump())


def test_w1_view_dialog_font(e):
    """The same text sizes in the dump with n 2 and 3 (= value x scale x zoom); the N-bound parts scale with N; the
    reply's pages fit the panel (check_layout of the dialog tests: lines <= rows, answer above input)."""
    D.start(e)
    d = D.load(e, 'dialog-states', 5)
    th = D.theme(e)
    st = th['ui']['dialog']
    till = D.fig_of(d, 't4')['id']
    got = {}
    for n in (2, 3):
        e.clankshire('debug:set:n:%d' % n)
        wait_n(e, n, 'n %d' % n)
        d = D.open_dialog(e, till)
        p = D.panel(d)
        lay = p['layout']
        assert lay['N'] == n, (n, lay['N'])
        fs = d['scale'] * d['zoom']
        assert abs(lay['font_scale'] - fs) < 1e-9, (lay['font_scale'], d['scale'], d['zoom'])
        for k, t in (('ts', 'text_px'), ('title_size', 'title_px'), ('hint_size', 'hint_px')):
            assert abs(lay[k] - st[t] * fs) < 1e-6, (n, k, lay[k], st[t], fs)
        r = lambda v: int(round(v * n))
        assert (lay['border'], lay['radius'], lay['shadow'], lay['float']) == (
            r(st['line_px']), r(st['radius_px']), r(st['shadow_px']), r(st['float_px'])), (n, lay)
        assert lay['margin'] >= r(4), (n, lay['margin'])
        D.check_layout(p, ('n', n), th)
        # every page of the reply fits: no page longer than the panel's rows, the panel inside the view
        assert (p['bubble']['rows'] or 0) <= lay['rows'] and len(p['bubble']['lines']) <= lay['rows'], (n, p['bubble'], lay['rows'])
        ax, ay, aw, ah = lay['answer']
        assert ax + aw <= lay['view'][0] and ay + ah <= lay['input'][1], (n, lay['answer'], lay['input'])
        for _ in range(max(0, p['bubble']['pages'] - 1)):
            e.clankshire('key:down:ctrl-f')
            q = D.panel(e.dump())
            assert len(q['bubble']['lines']) <= lay['rows'] and q['layout']['answer'] == lay['answer'], (n, q['bubble'])
        got[n] = {k: lay[k] for k in ('ts', 'title_size', 'hint_size', 'line', 'cols', 'rows', 'border', 'margin')}
        got[n]['pages'] = p['bubble']['pages']
        D.close_dialog(e)
    print('      Dialog bei n 2 / 3: %r / %r' % (got[2], got[3]))
    for k in ('ts', 'title_size', 'hint_size', 'line'):
        assert got[2][k] == got[3][k], ('independent of N', k, got)
    e.clankshire('debug:set:n:null')
    D.no_errors(e, e.dump())
