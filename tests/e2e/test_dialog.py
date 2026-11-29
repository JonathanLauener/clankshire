"""B3 acceptance in the app: the dialog view (Spec 04 §5) with the fake source (tests/fixtures/dialog-*.json).

Scenarios are loaded paused (debug:fake:<name>:paused): the fake clock moves only with debug:step. The view opens with
debug:open:dialog:<figure> (or a real E next to a figure); checks go through the dump (panel: situation, bubble = the
answer panel's content, box = the input panel's, background, close-up, k, layout; fake_log for the actions), the one
picture check is the pixel probe of the common factor (#39). Theme lager (the content's default): residents edda
(leader), bruno, mira, anselm, till; the map lager2 (dialog backgrounds 960 × 540) when the build has it.
Real keys only while the test window is active (Spec 02 §12); otherwise those parts are skipped and reported.
"""
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from px import Img  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, 'tools', 'clankshirelib'))
from manifest import load_built  # noqa: E402  (index and theme files as one object, T5)

LAGER = 'lager'
LAGER_WORLD = {'format': 1, 'projects': {'local:sp1': {'map': LAGER}, 'local:sp2': {'map': LAGER}}}
BUILD = os.path.join(ROOT, 'build')
FIXTURES = os.path.join(ROOT, 'tests', 'fixtures')
OUTSIDE = (40, 20)          # lager: a free tile outside every area
FADE = 0.15


# ---- helpers ------------------------------------------------------------------------------------------------
def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def start(e):
    """A new world on lager, theme lager, no project settings, no sitting, no drift."""
    e.ensure_running()
    # N1: lager2 is the theme's start map for new projects; the fake spaces' projects stay on lager (world.json)
    e.write_state('world.json', LAGER_WORLD)
    d, _ = e.fresh(LAGER, client={'format': 1, 'sit_after_s': 0, 'free_drift_after_s': 0})
    assert d['theme'] == LAGER and d['map'] == LAGER, (d['theme'], d['map'])
    return d


def sysd(d):
    return d['systems']['agents']


def load(e, name, n_agents):
    e.clankshire('debug:fake:%s:paused' % name)

    def ok(d):
        s = sysd(d)
        return (s.get('fake') and s['fake']['name'] == name and s['fake']['t'] == 0 and not s['pending_build']
                and len(d['agents']) == n_agents and s['figures'])
    return e.wait(lambda: (lambda d: d if ok(d) else None)(e.dump()), 6, interval=0.1, what='scenario %s' % name)


def scenario(name):
    with open(os.path.join(FIXTURES, name + '.json')) as f:
        return json.load(f)


def fig_of(d, addr):
    return next((f for f in d['figures'] if f['agent'] == addr), None)


def panel(d):
    p = d.get('panel')
    return p if p and p.get('id') == 'dialog' and p.get('open') else None


def open_dialog(e, fig_id, history=True):
    """Opens the view (debug:open) and waits until it is shown (fade over) and, for an agent, its history is read."""
    e.clankshire('debug:open:dialog:' + fig_id)

    def ready(d):
        p = panel(d)
        if not p or p['figure'] != fig_id or p['phase'] != 'shown' or p['layout'] is None:
            return None
        if history and p['agent'] and p['history']['source'] is None:
            return None
        return d
    return e.wait(lambda: ready(e.dump()), 3, interval=0.05, what='dialog with %s shown' % fig_id)


def close_dialog(e):
    e.clankshire('debug:close')
    e.wait(lambda: (lambda d: d if d['panel'] is None else None)(e.dump()), 2, what='dialog closed')


def wait_panel(e, cond, timeout=3.0, what=''):
    return e.wait(lambda: (lambda d: d if panel(d) and cond(panel(d), d) else None)(e.dump()), timeout, interval=0.05,
                  what=what)


def theme(e):
    return load_built(BUILD)['themes'][LAGER]


def lines_of(char, lang='en'):
    return theme(None)['characters'][char]['lines'].get(lang) or {}


def active_window(e):
    if not e.window_active():
        e.focus_window()
    return e.window_active()


def wtype(e, *args):
    e.guard()
    subprocess.run(['wtype', *args], env=e.env, check=True)


def expected_k(bg_size, bg_ks, box):
    """Spec 01 §7 / #39 from the outside: the background alone decides, the largest of its factors with at most
    12.5 % per axis."""
    best = None
    for k in sorted(bg_ks):
        if bg_size[0] * k <= box[0] * 1.125 and bg_size[1] * k <= box[1] * 1.125:
            best = k
    return best if best is not None else min(bg_ks)


def closeup_k(k, cu_ks):
    """The close-up's factor: k when baked, else its largest below k (reported as k_mismatch), else its smallest."""
    if k in cu_ks:
        return k
    below = [f for f in cu_ks if f < k]
    return max(below) if below else min(cu_ks)


def armed(e, what='options armed'):
    """Options take Enter only ARM_MS after they appeared (dialog.js): wait for it."""
    return wait_panel(e, lambda p, d: p['box']['armed'] is True, 2, what=what)


# ---- tests ----------------------------------------------------------------------------------------------------
def test_dialog_situations(e):
    """Every situation from the scenario: right content, right options, the character's close-up and lines."""
    start(e)
    d = load(e, 'dialog-states', 5)
    e.clankshire('debug:tp:%d,%d' % OUTSIDE)
    th = theme(e)
    words = th['activity_words'].get('en', th['activity_words']) if isinstance(th['activity_words'], dict) else {}
    want = {
        't1': ('working', 'activity', [], 'dialog.think'),
        't2': ('permission', 'prompt', ['yes', 'no', 'terminal'], 'dialog.idle'),
        't3': ('question', 'prompt', ['terminal'], 'dialog.idle'),
        't4': ('done', 'page', [], 'dialog.idle'),
        't5': ('error', 'error', [], 'dialog.idle'),
    }
    for addr, (sit, mode, opts, slot) in want.items():
        f = fig_of(d, addr)
        assert f, (addr, [x['id'] for x in d['figures']])
        d2 = open_dialog(e, f['id'])
        p = panel(d2)
        assert (p['situation'], p['bubble']['mode'], p['box']['options'], p['agent']) == (sit, mode, opts, addr), (addr, p['situation'], p['bubble'], p['box'])
        assert p['closeup']['slot'] == slot, (addr, p['closeup'])
        ch = th['characters'].get(f['char']) or {}
        if ch.get('closeup', {}).get('source') == 'closeup':
            assert p['closeup']['source'] == 'closeup', (addr, p['closeup'])
        text = ' '.join(p['bubble']['lines'])
        if addr == 't1':
            assert 'Reading the map files' in text, text
            w = words.get('read') if isinstance(words, dict) else None
            if w:
                assert w in p['bubble']['lines'][0], (w, p['bubble']['lines'])
        elif addr == 't2':
            assert p['bubble']['lines'][0] == 'Run Bash?' and 'npm test' in text, p['bubble']['lines']
            assert any(p['bubble']['code']), 'the command in the code font'
            assert p['box']['mode'] == 'options' and p['box']['sel'] == 0
        elif addr == 't3':
            assert 'Welche Farbe magst du?' in text and '1. Rot' in text and 'This is answered in the terminal.' in text, text
        elif addr == 't4':
            assert p['bubble']['role'] == 'agent' and p['bubble']['page'] == 0 and p['bubble']['pages'] > 1, p['bubble']
            assert p['bubble']['entry'] == 3 and p['bubble']['entries'] == 4, p['bubble']
            assert p['history']['source'] == 'fake' and p['history']['length'] == 4, p['history']
        elif addr == 't5':
            assert 'API Error: overloaded' in text, text
        close_dialog(e)
    # the leader without agent: her greeting, the box is a text field (a new task)
    d = e.dump()
    edda = next(f for f in d['figures'] if f['id'] == th['leader'])
    assert edda['agent'] is None
    d2 = open_dialog(e, edda['id'])
    p = panel(d2)
    assert (p['situation'], p['bubble']['mode'], p['box']['mode']) == ('leader', 'greeting', 'text'), p
    assert lines_of(edda['char'])['greeting'] in ' '.join(p['bubble']['lines']), p['bubble']['lines']
    close_dialog(e)
    no_errors(e, e.dump())


def test_dialog_follows_the_agent(e):
    """The agent's situation changes while the view is open: the content changes with it."""
    start(e)
    d = load(e, 'dialog-states', 5)
    mira = fig_of(d, 't1')['id']
    open_dialog(e, mira)
    e.clankshire('debug:step:10000')
    p = panel(wait_panel(e, lambda p, d: p['situation'] == 'plan', what='plan'))
    assert p['box']['options'] == ['terminal'] and p['bubble']['lines'][0] == 'Approve plan?', p
    e.clankshire('debug:step:10000')
    p = panel(wait_panel(e, lambda p, d: p['situation'] == 'working', what='working again'))
    assert p['box']['mode'] == 'text' and 'Writing the plan down' in ' '.join(p['bubble']['lines']), p['bubble']
    close_dialog(e)
    no_errors(e, e.dump())


def test_dialog_backgrounds(e):
    """The background of the area the player stands in: outside, at the fire, in a tent with its own picture, in a
    tent without one (the theme's); background and close-up in one factor (#39)."""
    start(e)
    d = load(e, 'dialog-states', 5)
    th = theme(e)
    maps = th['maps']
    fire = next(a for a in maps[LAGER]['areas'] if a['id'] == 'feuer')
    fx, fy = fire['rect'][0] + fire['rect'][2] // 2, fire['rect'][1] + fire['rect'][3] // 2
    with_bg = next(m for m in maps if m.startswith(LAGER + '/') and maps[m].get('dialog_bg'))
    without = next(m for m in maps if m.startswith(LAGER + '/') and not maps[m].get('dialog_bg'))
    places = [((OUTSIDE[0], OUTSIDE[1], LAGER), 'map', None, maps[LAGER]['dialog_bg']),
              ((fx, fy, LAGER), 'area', 'feuer', fire['dialog_bg']),
              (tuple(maps[with_bg]['spawns']['default'][:2]) + (with_bg,), 'map', None, maps[with_bg]['dialog_bg']),
              (tuple(maps[without]['spawns']['default'][:2]) + (without,), 'theme', None, th['dialog']['bg'])]
    bruno = fig_of(d, 't2')['id']
    cu = th['characters']['bruno']['closeup']
    cu_ks = sorted(int(k) for k in cu['anims']['dialog.idle']['files'])
    seen = []
    for (x, y, m), source, area, pic in places:
        e.clankshire('debug:tp:%d,%d,%s' % (x, y, m))
        e.wait(lambda: (lambda d: d if d['player']['map'] == m and d['player']['tile'] == [x, y] else None)(e.dump()), 3,
               what='player on %s %d,%d' % (m, x, y))
        p = panel(open_dialog(e, bruno))
        bg = p['background']
        assert (bg['kind'], bg['source'], bg['area']) == ('image', source, area), (m, x, y, bg)
        box = p['layout']['view']
        k = expected_k(pic['size'], sorted(int(k) for k in pic['files']), box)
        assert p['k'] == k and p['k_by'] == 'background', (m, p['k'], k, box)
        kc = closeup_k(k, cu_ks)
        assert bg['file'] == 'data/clankshire/build/' + pic['files'][str(k)], (bg['file'], pic['files'][str(k)])
        assert bg['rect']['w'] == pic['size'][0] * k and p['closeup']['rect']['w'] == cu['size'][0] * kc, (bg['rect'], p['closeup'])
        assert p['closeup']['k'] == kc and p['k_mismatch'] == (kc != k) and p['closeup']['baked'] == (kc == k), p['closeup']
        assert p['closeup']['file'].endswith(cu['anims']['dialog.idle']['files'][str(kc)]), p['closeup']
        seen.append((m, source, k, kc))
        close_dialog(e)
    print('      Hintergründe: %r' % seen)
    no_errors(e, e.dump())


def check_layout(p, where, th=None):
    """Spec 04 §5 (the user's mockup, 2026-11-11): close-up on the right; the answer panel at the top left, half the
    view wide and in front of the close-up where they meet (N1), its title the speaker's name; the input panel at the bottom over the whole width (off the edges),
    title "Reply", the hint "Enter send · Ctrl+Q back" (never Esc); nothing else (no tip, no plate, no key bar); the
    look from the theme's ui.dialog (Spec 01 §12): text sizes x scale x zoom, the rest through N."""
    lay, cu = p['layout'], p['closeup']
    W, H = lay['view']
    ax, ay, aw, ah = lay['answer']
    ix, iy, iw, ih = lay['input']
    m = lay['margin']
    assert set(lay) >= {'answer', 'input', 'titles', 'hint', 'shadow', 'lift'}, (where, sorted(lay))
    assert not set(lay) & {'tip', 'bubble', 'box', 'column', 'plate'}, (where, 'no speech bubble', sorted(lay))
    assert cu and cu['x'] + cu['rect']['w'] >= W - m and cu['x'] > W / 3, (where, 'close-up on the right', cu['x'], cu['rect'])
    assert ax == m and ay > m, (where, 'answer at the top left', lay['answer'])
    # N1 (the mockup): half the view wide; where it reaches the close-up it lies in front of it
    assert aw == min(round(W * 0.5), W - 2 * m), (where, 'answer 50 % wide', aw, W)
    fr = lay['front']
    assert fr.index('answer') > fr.index('closeup'), (where, 'answer in front of the close-up', fr)
    assert (ix, iw, iy + ih) == (m, W - 2 * m, H - m), (where, 'input over the whole width, off the edges', lay['input'], W, H, m)
    assert ay + ah <= iy, (where, 'answer above the input', lay['answer'], lay['input'])
    assert len(p['bubble']['lines']) <= lay['rows'], (where, len(p['bubble']['lines']), lay['rows'])
    assert lay['titles']['answer'] == p['bubble']['head'] and lay['titles']['input'] == 'Reply', (where, lay['titles'])
    want_hint = 'Enter send · Ctrl+Q back' if p['box']['mode'] == 'text' else '↑↓ choose · Enter confirm · Ctrl+Q back'
    assert lay['hint'] == want_hint and 'Esc' not in lay['hint'], (where, lay['hint'])
    assert 0 <= lay['lift'] <= lay['float'], (where, lay['lift'], lay['float'])
    ui = (th or {}).get('ui') or {}
    st = ui.get('dialog') if th else None
    if th:
        # W1: the text sizes of ui.dialog are logical pixels (x display scale x app zoom), independent of N; a missing
        # one falls back to ui.font_px in drawing pixels x N like the rest of the interface (review of W1)
        N, fs = lay['N'], lay['font_scale']
        for k, t in (('ts', 'text_px'), ('title_size', 'title_px'), ('hint_size', 'hint_px')):
            v = (st or {}).get(t)
            want = v * fs if v is not None else max(1, int(round(ui.get('font_px', 8) * N)))
            assert fs > 0 and abs(lay[k] - want) < 1e-6, (where, k, lay[k], want, fs)
    if st:
        N = lay['N']
        r = lambda v: int(round(v * N))
        assert (lay['border'], lay['radius'], lay['shadow'], lay['float']) == (
            r(st['line_px']), r(st['radius_px']), r(st['shadow_px']), r(st['float_px'])), (where, lay)
        assert (lay['fill_alpha'], lay['shadow_alpha'], lay['float_ms']) == (st['fill_alpha'], st['shadow_alpha'], st['float_ms']), (where, lay)
        assert lay['font'] == st['font'], (where, lay['font'])
        for k, v in st['colors'].items():
            assert lay['colors'][k] == v, (where, k, lay['colors'])


def test_dialog_layout(e):
    """The view as the user asked for it (Spec 04 §5, the mockup of 2026-11-11), with the theme's pictures: on lager
    outside and, when the theme has it, on lager2 (dialog backgrounds 960 × 540) with the characters' close-ups."""
    start(e)
    d = load(e, 'dialog-states', 5)
    th = theme(e)
    till = fig_of(d, 't4')['id']
    edda = next(f for f in d['figures'] if f['id'] == th['leader'])
    places = [(OUTSIDE[0], OUTSIDE[1], LAGER)]
    l2 = th['maps'].get('lager2')
    if l2 and l2.get('dialog_bg'):
        places.append(tuple(l2['spawns']['default'][:2]) + ('lager2',))
    else:
        print('      lager2 ohne Dialog-Hintergrund in diesem Build: nur lager geprüft')
    seen = []
    for x, y, m in places:
        e.clankshire('debug:tp:%d,%d,%s' % (x, y, m))
        e.wait(lambda: (lambda d: d if d['player']['map'] == m and d['player']['tile'] == [x, y] else None)(e.dump()), 3,
               what='player on %s' % m)
        # the reply (several pages: "▼ more"), the input before it in the history (title "You"), the greeting of
        # the leader (a short answer panel)
        p = panel(open_dialog(e, till))
        check_layout(p, (m, 'reply'), th)
        assert p['bubble']['pages'] > 1 and p['bubble']['more'] and p['layout']['more'], p['bubble']
        assert p['layout']['titles']['answer'] == 'Till', p['layout']['titles']
        full = p['layout']['answer'][3]
        for _ in range(p['bubble']['pages'] - 1):
            e.clankshire('key:down:ctrl-f')
        p = panel(e.dump())
        assert not p['bubble']['more'], ('the last page: no "▼ more"', p['bubble'])
        assert p['layout']['answer'][3] == full, ('paging keeps the size', p['layout']['answer'], full)
        for _ in range(p['bubble']['pages']):
            e.clankshire('key:down:ctrl-r')
        p = panel(wait_panel(e, lambda p, d: p['bubble']['role'] == 'user', what='an input of the history'))
        check_layout(p, (m, 'input'), th)
        assert p['bubble']['lines'] == ['Yes, fix it and explain.'] and p['layout']['titles']['answer'] == 'You', p['bubble']
        assert p['layout']['answer'][3] < full, ('a short text: a low panel', p['layout']['answer'], full)
        close_dialog(e)
        p = panel(open_dialog(e, edda['id']))
        check_layout(p, (m, 'greeting'), th)
        assert p['layout']['input'][3] < p['layout']['input_max_h'], ('the input: only the field', p['layout']['input'])
        bg, cu = p['background'], p['closeup']
        seen.append((m, bg['source'], bg['size'], cu['source'], cu['size'], p['k'], cu['k'], p['layout']['answer'],
                     p['layout']['input']))
        if m == 'lager2':
            assert bg['kind'] == 'image' and bg['size'] == l2['dialog_bg']['size'] or bg['source'] == 'area', bg
            assert bg['rect']['w'] == bg['size'][0] * p['k'] and cu['rect']['w'] == cu['size'][0] * cu['k'], (bg, cu)
        # Tab: the menu with its title in the input panel, which grows upwards; the answer panel stays above it
        e.clankshire('key:down:tab')
        p = panel(wait_panel(e, lambda p, d: p['box']['mode'] == 'menu', what='menu'))
        check_layout(p, (m, 'menu'), th)
        close_dialog(e)
        # a decision: the options in the input panel, the hint for choosing
        bruno = fig_of(e.dump(), 't2')['id']
        p = panel(open_dialog(e, bruno))
        check_layout(p, (m, 'options'), th)
        assert p['box']['mode'] == 'options' and p['layout']['input'][3] > p['layout']['line'] * 3, p['layout']['input']
        close_dialog(e)
    for x in seen:
        print('      %s: Hintergrund %s %r, Nahansicht %s %r, k=%d (Nahansicht %d), Antwort %r, Eingabe %r' % x)
    no_errors(e, e.dump())


def test_dialog_pages_and_history(e):
    """A long reply with code: in pages; PgUp/PgDn page back into the history (inputs and replies) and forward."""
    start(e)
    d = load(e, 'dialog-states', 5)
    till = fig_of(d, 't4')['id']
    p = panel(open_dialog(e, till))
    pages = p['bubble']['pages']
    assert pages >= 3 and p['book'] == [{'role': 'user', 'pages': 1}, {'role': 'agent', 'pages': 1},
                                        {'role': 'user', 'pages': 1}, {'role': 'agent', 'pages': pages}], p['book']
    seen_code, texts, code = False, [], []
    for i in range(pages):
        p = panel(e.dump())
        assert (p['bubble']['entry'], p['bubble']['page']) == (3, i), p['bubble']
        assert len(p['bubble']['lines']) <= p['layout']['rows'], (len(p['bubble']['lines']), p['layout']['rows'])
        assert p['bubble']['more'] == (i < pages - 1), ('"▼ more" while a page follows', i, p['bubble'])
        seen_code = seen_code or any(p['bubble']['code'])
        texts += p['bubble']['lines']
        code += [t for t, c in zip(p['bubble']['lines'], p['bubble']['code']) if c]
        assert all(len(t) <= p['layout']['code_cols'] for t in code), ('code cut at its columns', p['layout']['code_cols'])
        e.clankshire('key:down:ctrl-f')
    p = panel(e.dump())
    assert (p['bubble']['entry'], p['bubble']['page']) == (3, pages - 1), 'the end stays'
    assert seen_code, 'the code block in the code font'
    joined = '\n'.join(texts)
    flat = ''.join(code)                             # a code line longer than the panel goes on in the next one
    assert 'def pack(items):' in flat and '        boxes.append(items[i:i + 10])' in flat, code
    assert '**' not in joined and '## ' not in joined and '`pytest -q`' not in joined, 'Markdown as plain text'
    assert 'Result' in texts and any(t.startswith('• Step 1:') for t in texts), texts[:12]
    # back through the history: the reply's pages, the input before it, the reply before, the first input
    for _ in range(pages - 1):
        e.clankshire('key:down:ctrl-r')
    e.clankshire('key:down:ctrl-r')
    p = panel(e.dump())
    assert (p['bubble']['entry'], p['bubble']['role'], p['bubble']['head']) == (2, 'user', 'You'), p['bubble']
    assert p['bubble']['lines'] == ['Yes, fix it and explain.'], p['bubble']
    e.clankshire('key:down:ctrl-r')
    e.clankshire('key:down:ctrl-r')
    e.clankshire('key:down:ctrl-r')
    p = panel(e.dump())
    assert (p['bubble']['entry'], p['bubble']['page']) == (0, 0), 'the start stays'
    e.clankshire('key:down:ctrl-f')
    p = panel(e.dump())
    assert (p['bubble']['entry'], p['bubble']['role']) == (1, 'agent'), p['bubble']
    close_dialog(e)
    no_errors(e, e.dump())


def test_dialog_send_ack_reply(e):
    """Text with quotes, umlauts and a line break goes out as one send exactly so; the character's acknowledgement at
    once (in the interface language), then the activity, then the new reply."""
    start(e)
    d = load(e, 'dialog-states', 5)
    till = fig_of(d, 't4')['id']
    open_dialog(e, till)
    text = 'Bitte prüfe "pack.py" — Größe & Umlaute äöü ß\nZweite Zeile mit \'Zitat\' 🏰'
    first, second = text.split('\n')
    e.clankshire('debug:dialog:type:' + _enc(first))
    e.clankshire('key:down:shift')
    e.clankshire('key:down:enter')                       # Shift+Enter: a new line
    e.clankshire('key:up:enter')
    e.clankshire('key:up:shift')
    e.clankshire('debug:dialog:type:' + _enc(second))
    p = panel(e.dump())
    assert p['box']['lines'] == [first] and p['box']['text'] == second and p['box']['compose'] == text, p['box']
    n0 = len(e.dump()['fake_log'] or [])
    e.clankshire('key:down:enter')
    d = wait_panel(e, lambda p, d: p['bubble']['mode'] == 'ack', 1.5, what='acknowledgement')
    p = panel(d)
    log = d['fake_log'][n0:]
    sends = [x for x in log if x['verb'] == 'send']
    assert len(sends) == 1 and sends[0]['terminal'] == 't4' and sends[0]['args'] == [text], log
    acks = lines_of('till')['ack']
    assert p['ack'] in acks and p['bubble']['lines'] == [p['ack']], (p['ack'], acks)
    assert p['box']['text'] == '' and p['box']['lines'] == [], p['box']
    assert p['closeup']['want'] == 'dialog.talk', p['closeup']
    e.clankshire('debug:step:500')
    p = panel(wait_panel(e, lambda p, d: p['situation'] == 'working' and p['bubble']['mode'] == 'activity', 4,
                         what='activity after the acknowledgement'))
    assert 'Editing pack.py' in ' '.join(p['bubble']['lines']), p['bubble']
    e.clankshire('debug:step:3000')
    p = panel(wait_panel(e, lambda p, d: p['situation'] == 'done' and p['bubble']['mode'] == 'page' and p['bubble']['entry'] == 5,
                         4, what='the new reply'))
    assert p['bubble']['lines'][0].startswith('Done: the quotes stay'), p['bubble']
    # the same in German: the acknowledgement from the German lines
    e.clankshire('debug:set:lang:de')
    e.clankshire('debug:dialog:type:' + _enc('Noch eine Frage'))
    e.clankshire('key:down:enter')
    p = panel(wait_panel(e, lambda p, d: p['bubble']['mode'] == 'ack', 1.5, what='German acknowledgement'))
    assert p['ack'] in lines_of('till', 'de')['ack'], p['ack']
    e.clankshire('debug:set:lang:en')
    close_dialog(e)
    no_errors(e, e.dump())


def _enc(s):
    from urllib.parse import quote
    return quote(s, safe='')


def test_dialog_yes_no(e):
    """"Yes" and "No" at a Bash prompt send the keys of plan/facts/S3.md (enter, esc) through hc keys; after "No" the
    agent is marked seen as soon as it is no longer blocked (Spec 03 §7); never "Yes, always", never send --force."""
    start(e)
    d = load(e, 'dialog-states', 5)
    bruno = fig_of(d, 't2')['id']
    open_dialog(e, bruno)
    armed(e)
    n0 = len(e.dump()['fake_log'] or [])
    e.clankshire('key:down:enter')                       # Yes is selected first
    d = wait_panel(e, lambda p, d: p['answer'] == 'yes', 1.5, what='yes sent')
    log = d['fake_log'][n0:]
    assert [(x['verb'], x['terminal'], x['args']) for x in log] == [('keys', 't2', ['enter'])], log
    assert panel(d)['bubble']['mode'] == 'ack'
    e.clankshire('debug:step:600')
    p = panel(wait_panel(e, lambda p, d: p['situation'] == 'working' and p['answer'] is None, 3, what='working after yes'))
    close_dialog(e)
    # No: a fresh scenario
    d = load(e, 'dialog-states', 5)
    open_dialog(e, fig_of(d, 't2')['id'])
    armed(e)
    n0 = len(e.dump()['fake_log'] or [])
    e.clankshire('key:down:down')
    p = panel(e.dump())
    assert p['box']['sel'] == 1, p['box']
    e.clankshire('key:down:enter')
    d = wait_panel(e, lambda p, d: p['answer'] is None and p['situation'] != 'permission', 3, what='after no')
    log = [(x['verb'], x['terminal'], x['args']) for x in d['fake_log'][n0:]]
    assert log[0] == ('keys', 't2', ['esc']), log
    e.wait(lambda: (lambda d: d if ('label', 't2', ['herdr.seen=2']) in [(x['verb'], x['terminal'], x['args']) for x in d['fake_log']] else None)(e.dump()),
           3, what='markSeen after no')
    d = e.dump()
    assert not any(x['verb'] == 'send' for x in d['fake_log']), 'no send at a prompt'
    close_dialog(e)
    no_errors(e, e.dump())


def keys_sent(d, n0, term):
    return [x['args'] for x in (d['fake_log'] or [])[n0:] if x['verb'] == 'keys' and x['terminal'] == term]


def test_dialog_never_confirms_by_accident(e):
    """Nothing is confirmed that the user did not choose (Spec 03 §7, B3 checks): Enter right after the options appeared
    does nothing; Enter with text in the field does not choose (the text stays, a hint says why); a second Enter while
    the answer is on its way sends nothing; options that appear while the user types take no Enter."""
    start(e)
    d = load(e, 'dialog-states', 5)
    bruno = fig_of(d, 't2')['id']
    open_dialog(e, bruno)
    p = panel(e.dump())
    n0 = len(e.dump()['fake_log'] or [])
    if p['box']['armed'] is False:
        e.clankshire('key:down:enter')                   # too soon: not read yet
        p = panel(e.dump())
        assert keys_sent(e.dump(), n0, 't2') == [] and p['box']['last_blocked'] == 'unarmed', p['box']
    armed(e)
    e.clankshire('debug:dialog:type:' + _enc('nein, nimm pnpm'))
    e.clankshire('key:down:enter')
    p = panel(e.dump())
    assert keys_sent(e.dump(), n0, 't2') == [], 'Enter with text chose an option'
    assert p['box']['text'] == 'nein, nimm pnpm' and p['box']['last_blocked'] == 'typed', p['box']
    assert p['error'] == 'Text in the field: empty it first to choose an option.', p['error']
    e.clankshire('debug:dialog:clear')
    e.clankshire('key:down:enter')                       # now: Yes
    e.clankshire('key:down:enter')                       # a second Enter while the answer is on its way
    e.clankshire('key:down:enter')
    d = wait_panel(e, lambda p, d: p['answer'] == 'yes', 1.5, what='yes on its way')
    assert keys_sent(d, n0, 't2') == [['enter']], ('exactly one key', keys_sent(d, n0, 't2'))
    assert panel(d)['box']['last_blocked'] == 'pending', panel(d)['box']
    close_dialog(e)
    # options that appear while the user types (mira works, then waits for a plan; the plan's only option is the
    # terminal): the Enter meant the text
    d = load(e, 'dialog-states', 5)
    mira = fig_of(d, 't1')['id']
    open_dialog(e, mira)
    e.clankshire('debug:dialog:type:' + _enc('also look at the README'))
    n0 = len(e.dump()['fake_log'] or [])
    e.clankshire('debug:step:10000')
    wait_panel(e, lambda p, d: p['situation'] == 'plan', what='plan')
    time.sleep(0.7)
    e.clankshire('key:down:enter')
    d = e.dump()
    p = panel(d)
    assert d['overlay'] is None and p['box']['last_blocked'] == 'typed', ('the terminal opened', d['overlay'], p['box'])
    assert not [x for x in (d['fake_log'] or [])[n0:] if x['verb'] in ('keys', 'send')], d['fake_log'][n0:]
    assert p['box']['text'] == 'also look at the README', p['box']
    close_dialog(e)
    no_errors(e, e.dump())


def test_dialog_held_enter(e):
    """A held Enter (key repeat) never answers: one real press opens nothing twice and sends one key at most; held
    for a second at a Bash prompt it sends nothing beyond the first press (only with the active test window)."""
    start(e)
    d = load(e, 'dialog-states', 5)
    bruno = fig_of(d, 't2')['id']
    open_dialog(e, bruno)
    if not active_window(e):
        close_dialog(e)
        e.skip('test window not active: real key repeat not checked')
    e.wait(lambda: (lambda d: d if panel(d)['input_focused'] else None)(e.dump()), 1.5, what='text field focused')
    p = panel(armed(e))
    n0 = len(e.dump()['fake_log'] or [])
    e.clankshire('key:down:down')                        # "No" selected: the first press of the held Enter says No
    wtype(e, '-P', 'Return', '-s', '1000', '-p', 'Return')
    time.sleep(0.3)
    d = e.dump()
    p = panel(d) or {}
    sent = keys_sent(d, n0, 't2')
    assert sent in ([], [['esc']]), ('the repeats answered', sent)
    assert sent == [['esc']] or p.get('held_ignored', 0) > 0, (sent, p.get('held_ignored'))
    held = [k for k in (p.get('keys') or []) if k['what'] == 'held']
    print('      Enter 1 s gehalten: gesendet %r, Wiederholungen verworfen %d' % (sent, p.get('held_ignored', 0)))
    assert p.get('held_ignored', 0) >= 5 and held, ('no repeats seen: was the key held?', p.get('held_ignored'))
    close_dialog(e)
    no_errors(e, e.dump())


def test_dialog_rest(e):
    """Rest (Spec 02 §13): with the view shown the world is out of the tree (its loops would redraw the window); a
    still view draws about as often as the text field's caret blinks; with floating (theme ui.dialog) the panels move
    by whole pixels on the animation clock, a few draws per second, never a draw per frame (only with the active test
    window: inactive windows draw differently)."""
    start(e)
    d = load(e, 'dialog-states', 5)
    e.clankshire('debug:tp:%d,%d' % OUTSIDE)
    till = fig_of(d, 't4')['id']
    p = panel(open_dialog(e, till))
    d = e.dump()
    assert d['world_hidden'] is True, 'the world is still drawn under the view'
    if not active_window(e):
        close_dialog(e)
        e.skip('test window not active: draws per second not comparable')
    out = {}
    e.clankshire('debug:set:animations:false')
    time.sleep(1.0)
    out['still'] = e.measure(4)
    e.clankshire('debug:set:animations:true')
    time.sleep(1.0)
    out['floating'] = e.measure(4)
    lay = panel(e.dump())['layout']
    print('      Ruhe Dialogansicht: %s' % json.dumps({k: {x: v[x] for x in ('draws_per_s', 'cpu_pct', 'active')} for k, v in out.items()}))
    with open(os.path.join(e.dev_dir, 'bench-dialog.json'), 'w') as f:
        json.dump(out, f, indent=1)
    assert out['still']['active'] and out['floating']['active'], 'window lost focus during the measurement'
    assert out['still']['draws_per_s'] < 4, ('a still view', out['still'])
    if lay['float'] > 0:
        per_s = 2.0 * lay['float'] * 1000.0 / lay['float_ms']
        assert out['floating']['draws_per_s'] < out['still']['draws_per_s'] + per_s + 2, ('floating', out['floating'], per_s)
    close_dialog(e)
    d = e.dump()
    assert d['world_hidden'] is False
    no_errors(e, d)


def test_dialog_esc_does_nothing_ctrl_q_leaves(e):
    """Esc in the dialog view changes nothing and sends nothing; Ctrl+Q (clankshire.close-terminal) leaves it over black:
    the map has the keyboard, the player stands where he stood (nothing flies in)."""
    start(e)
    d = load(e, 'dialog-states', 5)
    e.clankshire('debug:tp:%d,%d' % OUTSIDE)
    till = fig_of(d, 't4')['id']
    open_dialog(e, till)
    e.clankshire('debug:dialog:type:' + _enc('Entwurf'))
    before = e.dump()
    pb = panel(before)
    e.clankshire('key:down:escape')
    e.clankshire('key:up:escape')
    real = active_window(e)
    if real:
        e.key('Escape')
        time.sleep(0.2)
    d = e.dump()
    p = panel(d)
    assert p and p['box']['text'] == 'Entwurf' and p['bubble'] == pb['bubble'] and p['phase'] == 'shown', p
    assert (d['fake_log'] or []) == (before['fake_log'] or []), 'Esc sent something'
    assert p['esc_ignored'] >= (2 if real else 1), p['esc_ignored']
    assert d['mode'] == 'dialog' and d['overlay'] is None, d['mode']
    pos = d['player']['pos']
    if real:
        t0 = time.time()
        wtype(e, '-M', 'ctrl', '-k', 'q', '-m', 'ctrl')
    else:
        t0 = time.time()
        e.clankshire('close-terminal')
    d = e.wait(lambda: (lambda d: d if d['panel'] is None and d['mode'] == 'walk' else None)(e.dump()), 2, interval=0.02,
               what='dialog left')
    took = time.time() - t0
    assert took >= FADE * 0.8, 'left without the fade (%.2f s)' % took
    d = e.wait(lambda: (lambda d: d if d['focused'] is True else None)(e.dump()), 1.5, what='map focused')
    assert d['player']['pos'] == pos and not d['player']['moving'], (pos, d['player']['pos'])
    print('      Strg+Q %s, zurück nach %.2f s' % ('echt' if real else 'als Befehl', took))
    no_errors(e, d)


def test_dialog_resident_and_leader_task(e):
    """A resident without agent and the leader: the text is a new task (Spec 03 §9: tab.new with the character's
    persona, -n Name, clankshire.char, clankshire.task; the leader clankshire.role=orchestrator); the figure acknowledges and,
    once the agent is there, the view follows it."""
    start(e)
    d = load(e, 'dialog-quiet', 1)
    th = theme(e)
    anselm = next(f for f in d['figures'] if f['id'] == 'anselm')
    assert anselm['agent'] is None
    p = panel(open_dialog(e, 'anselm'))
    assert (p['situation'], p['box']['mode']) == ('resident', 'text'), p
    task = 'Prüfe die Karte auf fehlende Wege\nund schreib einen Bericht.'
    a, b = task.split('\n')
    e.clankshire('debug:dialog:type:' + _enc(a + '\n' + b))
    n0 = len(e.dump()['fake_log'] or [])
    e.clankshire('key:down:enter')
    d = wait_panel(e, lambda p, d: p['bubble']['mode'] == 'ack', 1.5, what='acknowledgement')
    runs = [x for x in d['fake_log'][n0:] if x['verb'] == 'run']
    assert len(runs) == 1 and runs[0]['terminal'] == 'tab.new', d['fake_log'][n0:]
    spec = json.loads(runs[0]['args'][0])
    persona = th['characters']['anselm']['persona']
    assert spec['argv'][0] == 'claude' and spec['argv'][1] == '--append-system-prompt-file', spec
    assert spec['argv'][2].endswith('/data/clankshire/build/' + persona), spec['argv']
    assert spec['argv'][3:] == ['-n', 'Anselm'], spec['argv']
    assert spec['space'] == 'sp1' and spec['folder'] == '/home/user/sp1', spec
    # tab.new's task is the first message: the whole text, once; the short name names tab and label
    assert spec['task'] == task and spec['name'] == 'Prüfe die Karte auf fehlende Wege', spec
    assert 'clankshire.char=anselm' in spec['labels'] and 'clankshire.task=' + spec['name'] in spec['labels'], spec['labels']
    assert not any(l.startswith('clankshire.role') for l in spec['labels'])
    assert panel(d)['ack'] in lines_of('anselm')['ack']
    # the reaction adds t9 for anselm: the view now shows his agent at work
    p = panel(wait_panel(e, lambda p, d: p['agent'] == 't9' and p['situation'] == 'working', 4, what='the new agent'))
    close_dialog(e)
    # the leader
    leader = th['leader']
    open_dialog(e, leader)
    e.clankshire('debug:dialog:type:' + _enc('Schick jemanden zum Tor.'))
    n0 = len(e.dump()['fake_log'] or [])
    e.clankshire('key:down:enter')
    d = e.wait(lambda: (lambda d: d if any(x['verb'] == 'run' for x in d['fake_log'][n0:]) else None)(e.dump()), 2,
               what='leader run')
    spec = json.loads(next(x for x in d['fake_log'][n0:] if x['verb'] == 'run')['args'][0])
    assert 'clankshire.role=orchestrator' in spec['labels'] and 'clankshire.char=%s' % leader in spec['labels'], spec['labels']
    close_dialog(e)
    no_errors(e, e.dump())


def test_dialog_agent_gone(e):
    """The agent ends while the view is open: the view closes, the map has the keyboard, the world says so."""
    start(e)
    d = load(e, 'dialog-states', 5)
    mira = fig_of(d, 't1')['id']
    open_dialog(e, mira)
    e.clankshire('debug:act:kill:t1')
    d = e.wait(lambda: (lambda d: d if d['panel'] is None else None)(e.dump()), 2, what='view closed')
    d = e.wait(lambda: (lambda d: d if d['focused'] is True else None)(e.dump()), 1.5, what='map focused')
    assert d['dialog_notice'] and d['dialog_notice']['text'] == 'Mira is gone', d['dialog_notice']
    assert d['mode'] == 'walk'
    no_errors(e, d)


def test_dialog_menu_help(e):
    """Tab opens the action menu (terminal · interrupt · mark read · dismiss); interrupt and dismiss ask first
    ("No" is selected); Ctrl+G shows the keys (also the new page and option keys)."""
    start(e)
    d = load(e, 'dialog-states', 5)
    mira = fig_of(d, 't1')['id']
    open_dialog(e, mira)
    e.clankshire('tab')
    p = panel(e.dump())
    assert p['box']['mode'] == 'menu' and p['box']['options'] == ['terminal', 'interrupt', 'dismiss', 'follow'], p['box']
    e.clankshire('key:down:down')
    e.clankshire('key:down:enter')
    p = panel(e.dump())
    assert p['box']['mode'] == 'confirm' and p['box']['confirm'] == 'interrupt' and p['box']['sel'] == 1, p['box']
    n0 = len(e.dump()['fake_log'] or [])
    e.clankshire('key:down:enter')                       # "No": nothing happens
    d = e.dump()
    assert panel(d)['box']['mode'] == 'text' and len(d['fake_log'] or []) == n0, panel(d)['box']
    e.clankshire('tab')
    e.clankshire('key:down:down')
    e.clankshire('key:down:enter')
    e.clankshire('key:down:up')                          # "Yes"
    e.clankshire('key:down:enter')
    d = e.wait(lambda: (lambda d: d if any(x['verb'] == 'interrupt' for x in d['fake_log'][n0:]) else None)(e.dump()), 2,
               what='interrupt')
    assert [x['terminal'] for x in d['fake_log'][n0:] if x['verb'] == 'interrupt'] == ['t1']
    e.clankshire('key:down:ctrl-g')
    p = panel(e.dump())
    assert p['bubble']['mode'] == 'help' and any('Ctrl+T' in l for l in p['bubble']['lines']), p['bubble']
    assert any('Ctrl+R Ctrl+F' in l for l in p['bubble']['lines']), ('page keys in the help', p['bubble']['lines'])
    assert not any(x in l for l in p['bubble']['lines'] for x in ('F1', 'PgUp', 'PgDn')), p['bubble']['lines']
    e.clankshire('key:down:ctrl-g')
    assert panel(e.dump())['bubble']['mode'] != 'help'
    close_dialog(e)
    no_errors(e, e.dump())


def test_dialog_e_and_real_keys(e):
    """From E to typing: one key. Real keys (only with the active test window): letters and umlauts into the field,
    Shift+Enter a new line, Ctrl+F a page, Ctrl+G help, Tab the menu, Esc nothing, Enter sends it all as one text."""
    start(e)
    d = load(e, 'dialog-states', 5)
    till = fig_of(d, 't4')
    tx, ty = till['tile']
    T = e.manifest(LAGER)['maps'][LAGER]['tile']
    e.clankshire('debug:pos:%d,%d,%s,up' % (tx * T + T // 2, (ty + 1) * T + T - 1, LAGER))
    e.wait(lambda: (lambda d: d if d['player']['tile'] == [tx, ty + 1] else None)(e.dump()), 2, what='player below till')
    e.clankshire('key:down:e')
    e.clankshire('key:up:e')
    d = e.wait(lambda: (lambda d: d if panel(d) and panel(d)['figure'] == till['id'] else None)(e.dump()), 2,
               what='E opens the view')
    if not active_window(e):
        close_dialog(e)
        e.skip('test window not active: real keys not checked (E opened the view)')
    e.wait(lambda: (lambda d: d if panel(d)['input_focused'] else None)(e.dump()), 1.5, what='text field focused')
    wtype(e, 'Grüße äöü')
    wtype(e, '-M', 'shift', '-k', 'Return', '-m', 'shift')
    wtype(e, 'zweite')
    p = panel(e.wait(lambda: (lambda d: d if panel(d)['box']['text'] == 'zweite' else None)(e.dump()), 2, what='typed'))
    assert p['box']['lines'] == ['Grüße äöü'], p['box']
    page0 = p['bubble']['page']
    wtype(e, '-M', 'ctrl', '-k', 'f', '-m', 'ctrl')
    p = panel(e.wait(lambda: (lambda d: d if panel(d)['bubble']['page'] == page0 + 1 else None)(e.dump()), 2, what='Ctrl+F'))
    assert p['box']['text'] == 'zweite', ('Ctrl+F must not reach the text field', p['box'])
    wtype(e, '-M', 'ctrl', '-k', 'g', '-m', 'ctrl')
    e.wait(lambda: (lambda d: d if panel(d)['bubble']['mode'] == 'help' else None)(e.dump()), 2, what='Ctrl+G help')
    wtype(e, '-M', 'ctrl', '-k', 'g', '-m', 'ctrl')
    wtype(e, '-k', 'Tab')
    e.wait(lambda: (lambda d: d if panel(d)['box']['mode'] == 'menu' else None)(e.dump()), 2, what='Tab menu')
    wtype(e, '-k', 'Tab')
    e.wait(lambda: (lambda d: d if panel(d)['box']['mode'] == 'text' else None)(e.dump()), 2, what='Tab closes the menu')
    wtype(e, '-k', 'Escape')
    time.sleep(0.2)
    d = e.dump()
    assert panel(d) and panel(d)['box']['text'] == 'zweite', 'Esc changed the view'
    n0 = len(d['fake_log'] or [])
    wtype(e, '-k', 'Return')
    d = e.wait(lambda: (lambda d: d if [x for x in d['fake_log'][n0:] if x['verb'] == 'send'] else None)(e.dump()), 2,
               what='send')
    sends = [x for x in d['fake_log'][n0:] if x['verb'] == 'send']
    assert len(sends) == 1 and sends[0]['args'] == ['Grüße äöü\nzweite'], sends
    wtype(e, '-M', 'ctrl', '-k', 'q', '-m', 'ctrl')
    e.wait(lambda: (lambda d: d if d['panel'] is None and d['focused'] is True else None)(e.dump()), 2, what='left with Ctrl+Q')
    no_errors(e, e.dump())


def test_dialog_pixel_factor(e):
    """Pixel probe (#39): one background pixel and one close-up pixel cover the same number of device pixels: the
    screenshot equals the background baked at k and the close-up baked at k (the same k) in a patch of each. On
    lager2 (background 960 × 540) when the build has it, else on lager; with bruno (a male figure for the picture)."""
    start(e)
    d = load(e, 'dialog-states', 5)
    th = theme(e)
    l2 = th['maps'].get('lager2')
    if l2 and l2.get('dialog_bg'):
        x, y = l2['spawns']['default'][:2]
        where, bg_pic = 'lager2', l2['dialog_bg']
    else:
        x, y = OUTSIDE
        where, bg_pic = LAGER, th['maps'][LAGER]['dialog_bg']
    e.clankshire('debug:tp:%d,%d,%s' % (x, y, where))
    e.wait(lambda: (lambda d: d if d['player']['map'] == where and d['player']['tile'] == [x, y] else None)(e.dump()), 3,
           what='player on %s' % where)
    e.clankshire('debug:set:animations:false')
    bruno = fig_of(e.dump(), 't2')
    p = panel(open_dialog(e, bruno['id']))
    k = p['k']
    assert p['background']['source'] in ('map', 'area') and not p['k_mismatch'], (p['background'], p['k_mismatch'])
    assert p['closeup']['k'] == k, ('one factor for both pictures', p['closeup'], k)
    bgr, cur = p['background']['rect'], p['closeup']['rect']
    cux = p['closeup']['x']
    lay = p['layout']
    assert lay['lift'] == 0, 'animations off: no floating'
    time.sleep(0.3)
    shot = os.path.join(e.dev_dir, 'dialog-probe.png')
    e.shot(shot)
    img = Img.load(shot)
    bg = Img.load(os.path.join(BUILD, p['background']['file'][len('data/clankshire/build/'):]))
    cu = Img.load(os.path.join(BUILD, p['closeup']['file'][len('data/clankshire/build/'):]))
    assert bg.w == p['background']['size'][0] * k and cu.h == th['characters'][bruno['char']]['closeup']['size'][1] * k
    grow = lay['shadow'] + lay['title_h'] + 2

    def inside(x, y, r):
        return r[0] - grow <= x < r[0] + r[2] + grow and r[1] - grow <= y < r[1] + r[3] + grow

    def panels(x, y):
        """Under a panel, its title or its shadow."""
        return inside(x, y, lay['answer']) or inside(x, y, lay['input'])

    # background: every 7th row and 5th column that only the background covers
    diff = n = 0
    bad = []
    W, H = lay['view']
    for y in range(0, min(img.h, H), 7):           # the shot may have a row more than the view (rounding)
        for x in range(0, min(img.w, W), 5):
            if panels(x, y) or (cux <= x < cux + cur['w'] and cur['y'] <= y < cur['y'] + cur['clip_h']):
                continue
            bx, by = x - bgr['x'], y - bgr['y']
            if 0 <= bx < bg.w and 0 <= by < bg.h:
                n += 1
                if img.get(x, y)[:3] != bg.get(bx, by)[:3]:
                    diff += 1
                    if len(bad) < 8:
                        bad.append((x, y, img.get(x, y)[:3], bg.get(bx, by)[:3]))
    assert n > 200, 'too few background pixels to compare: %d' % n
    assert diff == 0, '%d of %d background pixels differ from the bake at k=%d: %r (layout %r)' % (diff, n, k, bad, lay)
    # close-up: its opaque pixels where no panel lies over it
    cdiff = cn = 0
    seen = []
    for y in range(cur['y'], min(img.h, cur['y'] + min(cur['clip_h'], cu.h)), 3):
        for x in range(max(0, cux), min(img.w, cux + cur['w']), 3):
            c = cu.get(x - cux, y - cur['y'])
            if c[3] < 255 or panels(x, y):
                continue
            cn += 1
            if img.get(x, y)[:3] != c[:3]:
                cdiff += 1
                seen.append((x, y, img.get(x, y)[:3], c[:3]))
    assert cn > 100, 'too few close-up pixels to compare: %d' % cn
    assert cdiff == 0, '%d of %d close-up pixels differ from the bake at k=%d (first: %r)' % (cdiff, cn, k, seen[:4])
    print('      %s, k=%d: %d Hintergrund- und %d Nahansicht-Pixel gleich der Vergrößerung %d (%s)' % (
        where, k, n, cn, k, shot))
    e.clankshire('debug:set:animations:true')
    close_dialog(e)
    no_errors(e, e.dump())
