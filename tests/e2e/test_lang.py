"""I1 acceptance: the interface in English (default) and German (Spec 02 §1, Spec 04 §18). The dump shows "lang"
and the texts of the pause menu, the help and the HUD hint; debug:set:lang:<en|de> switches them at once (with the
next dump, and the world is drawn again), client.json "lang" picks the language at start."""
import json
import os
import subprocess
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# The texts this test compares, from mod/clankshire/src/strings/<lang>.js (so the test does not repeat the wording).
PROBE = r'''
const out = {};
for (const lang of ["en", "de"]) {
  const S = (await import("./mod/clankshire/src/strings/" + lang + ".js")).default;
  out[lang] = {
    talk: S.hints.figure,
    pause: S.pauseTitle,
    labels: [S.pauseItems.resume, S.pauseItems.movement(S.movementNames.free), S.pauseItems.rest(S.restNames.tile),
             S.settings.pauseItem, S.pauseItems.help, S.pauseItems.classic],
    hint: S.movementHints.free,
    help: S.helpTitle,
    walk: S.actions.walk,
  };
}
console.log(JSON.stringify(out));
'''

_texts = None


def texts():
    global _texts
    if _texts is None:
        r = subprocess.run(['node', '--input-type=module', '-e', PROBE], cwd=ROOT, capture_output=True, text=True,
                           check=True)
        _texts = json.loads(r.stdout)
    return _texts


def resting(e, timeout=6.0):
    return e.wait(lambda: (lambda d: d if not d['player']['moving'] and not d['input']['held'] else None)(e.dump()),
                  timeout, interval=0.05, what='player at rest')


def no_errors(e, d):
    assert d['errors'] == [], 'errors in the dump: %r' % d['errors']
    st = e.status()
    assert st.get('errors') == [], 'mod errors in herdr-app status: %r' % st.get('errors')


def check_hint(d, lang):
    t = texts()[lang]
    h = d['player']['hints']
    assert h and h[0]['kind'] == 'figure' and h[0]['label'] == t['talk'], (lang, h)


def check_panels(e, lang):
    """Pause menu and help in `lang` (opened by the debug channel, closed again)."""
    t = texts()[lang]
    e.clankshire('debug:open:pause')
    p = e.dump()['panel']
    assert p and p['id'] == 'pause', p
    assert p['title'] == t['pause'] and p['labels'] == t['labels'] and p['hint'] == t['hint'], (lang, p)
    e.clankshire('debug:open:help')
    p = e.dump()['panel']
    assert p and p['id'] == 'help', p
    assert p['title'] == t['help'] and p['labels'] and p['labels'][0] == t['walk'], (lang, p)
    e.clankshire('debug:close')
    assert e.dump()['panel'] is None


def switch(e, lang):
    """debug:set:lang: the very next dump is in the new language, and the world is drawn again."""
    before = e.dump()
    e.clankshire('debug:set:lang:' + lang)
    d = e.dump()
    assert d['lang'] == lang and d['settings']['lang'] == lang, (d['lang'], d['settings'].get('lang'))
    check_hint(d, lang)
    d = e.wait(lambda: (lambda x: x if x['renders'] > before['renders'] else None)(e.dump()), 1.0,
               interval=0.02, what='a render after switching to %s' % lang)
    return d


def test_lang_switch(e):
    """Start in English (pause menu, help and HUD hint in the dump); debug:set:lang:de switches at once to German,
    debug:set:lang:en back; an unknown language is English; client.json "lang": "de" starts in German."""
    t = texts()
    assert t['en']['labels'] != t['de']['labels'] and t['en']['talk'] != t['de']['talk'], t
    d, _ = e.fresh('testfeld', client={'format': 1})
    assert d['lang'] == 'en' and d['settings']['lang'] == 'en', (d['lang'], d['settings'])
    # A figure in front of the player: the HUD hint says what E would do.
    e.clankshire('debug:tp:4,5')
    resting(e)
    e.clankshire('debug:spawn:1:stand:4,6')
    d = e.wait(lambda: (lambda x: x if x['player']['hints'] else None)(e.dump()), 2.0, what='HUD hint')
    check_hint(d, 'en')
    check_panels(e, 'en')
    switch(e, 'de')
    check_panels(e, 'de')
    switch(e, 'en')
    check_panels(e, 'en')
    # An unknown language: English (strings.js), the setting is kept as written.
    e.clankshire('debug:set:lang:de')
    e.clankshire('debug:set:lang:fr')
    d = e.dump()
    assert d['lang'] == 'en', d['lang']
    check_hint(d, 'en')
    e.clankshire('debug:spawn:0')
    no_errors(e, e.dump())
    # client.json "lang": "de": the world starts in German.
    d, _ = e.fresh('testfeld', client={'format': 1, 'lang': 'de'})
    assert d['lang'] == 'de', d['lang']
    check_panels(e, 'de')
    no_errors(e, e.dump())
    print('      en: %s · %s · %s; de: %s · %s · %s' % (t['en']['talk'], t['en']['labels'][0], t['en']['help'],
                                                     t['de']['talk'], t['de']['labels'][0], t['de']['help']))
