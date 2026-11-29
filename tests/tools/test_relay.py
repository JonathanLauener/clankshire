"""F1: the relay relay/clankshire_relay.py (Spec 05 §3, §4), started as its own process, clients as plain TCP sockets.

    python3 -m unittest discover -s tests/tools -p 'test_relay*'
"""
import hashlib
import hmac
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
RELAY = os.path.join(ROOT, 'relay', 'clankshire_relay.py')
SECRET = 'f1-test-secret-0123456789abcdef0123'      # fixed in tests (Spec 05 §3: random in real use)
sys.path.insert(0, os.path.join(ROOT, 'relay'))
import clankshire_relay  # noqa: E402


def start_relay(state, ka=0.3, away=1.0, lan=None, port=0, idle=None):
    cfg = os.path.join(state, 'relay.json')
    with open(cfg, 'w') as f:
        json.dump({'secret': SECRET, 'lan': lan}, f)
    os.chmod(cfg, 0o600)
    p = subprocess.Popen([sys.executable, RELAY, '--port', str(port), '--state-dir', state, '--ka', str(ka),
                          '--away', str(away), '--log', os.path.join(state, 'events.jsonl')]
                         + (['--idle', str(idle)] if idle is not None else []),
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    line = p.stdout.readline()
    m = re.search(r'127\.0\.0\.1:(\d+)', line)
    if not m:
        p.kill()
        raise RuntimeError('relay did not start: %r %r' % (line, p.stderr.read()))
    return p, int(m.group(1)), line


class Client:
    def __init__(self, port, host='127.0.0.1'):
        self.s = socket.create_connection((host, port), timeout=3)
        self.buf = b''

    def send_raw(self, data):
        self.s.sendall(data)

    def send(self, obj):
        self.send_raw((json.dumps(obj) + '\n').encode())

    def recv(self, timeout=3, skip=('ka',)):
        """The next line (skipping keepalives); None at the end of the connection."""
        end = time.time() + timeout
        while True:
            i = self.buf.find(b'\n')
            if i >= 0:
                line, self.buf = self.buf[:i], self.buf[i + 1:]
                assert all(b < 128 for b in line), 'non-ASCII line from the relay: %r' % line
                m = json.loads(line)
                if m.get('t') in skip:
                    continue
                return m
            left = end - time.time()
            if left <= 0:
                raise TimeoutError('no line within %.1f s' % timeout)
            self.s.settimeout(left)
            try:
                chunk = self.s.recv(65536)
            except socket.timeout:
                raise TimeoutError('no line within %.1f s' % timeout) from None
            except ConnectionResetError:
                return None
            if not chunk:
                return None
            self.buf += chunk

    def until(self, t, timeout=3):
        while True:
            m = self.recv(timeout)
            if m is None or m.get('t') == t:
                return m

    def quiet(self, secs=0.3):
        """No line except keepalives for secs."""
        try:
            m = self.recv(secs)
        except TimeoutError:
            return True
        raise AssertionError('unexpected line %r' % m)

    def close(self):
        try:
            self.s.close()
        except OSError:
            pass


class RelayTest(unittest.TestCase):
    def setUp(self):
        self.state = tempfile.mkdtemp(prefix='clankshire-relay-')
        self.proc, self.port, self.banner = start_relay(self.state)
        self.clients = []

    def tearDown(self):
        for c in self.clients:
            c.close()
        self.proc.terminate()
        try:
            self.proc.wait(5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.proc.stdout.close()
        self.proc.stderr.close()
        shutil.rmtree(self.state, ignore_errors=True)

    def connect(self, host='127.0.0.1'):
        c = Client(self.port, host)
        self.clients.append(c)
        return c

    def join(self, name, cid=None, char='platzhalter', secret=SECRET, port=None):
        c = self.connect()
        ch = c.recv()
        self.assertEqual(ch['t'], 'challenge')
        self.assertRegex(ch['nonce'], r'^[0-9a-f]{32}$')
        self.assertEqual(ch['v'], 1)
        auth = hmac.new(secret.encode(), ch['nonce'].encode(), hashlib.sha256).hexdigest()
        c.send({'t': 'hello', 'name': name, 'char': char, 'v': 1, 'cid': cid or ('cid-' + name), 'auth': auth})
        w = c.recv()
        return c, w

    # ---- start and login ------------------------------------------------------------------------------------------
    def test_binds_loopback_only(self):
        self.assertIn('listening on 127.0.0.1:%d' % self.port, self.banner)
        self.assertNotIn('0.0.0.0', self.banner)

    def test_login_and_welcome(self):
        a, wa = self.join('Lau')
        self.assertEqual(wa['t'], 'welcome')
        self.assertEqual(wa['id'], 'p1')
        self.assertEqual(wa['players'], [])
        self.assertEqual(wa['world_v'], 0)
        self.assertEqual(wa['world'], {'format': 1, 'projects': {}})
        b, wb = self.join('Jürg')
        self.assertEqual(wb['id'], 'p2')
        self.assertEqual([p['id'] for p in wb['players']], ['p1'])
        self.assertEqual(wb['players'][0]['name'], 'Lau')
        j = a.recv()
        self.assertEqual((j['t'], j['id'], j['name'], j['char']), ('join', 'p2', 'Jürg', 'platzhalter'))

    def test_wrong_secret_refused_and_lock(self):
        for i in range(5):
            c, w = self.join('X%d' % i, secret='wrong-secret-wrong-secret-wrong-00')
            self.assertEqual(w, {'t': 'error', 'reason': 'auth'})
            self.assertIsNone(c.recv(), 'connection must close after a wrong auth')
        c = self.connect()
        self.assertEqual(c.recv(), {'t': 'error', 'reason': 'locked'})
        self.assertIsNone(c.recv())

    def test_auth_of_matches_hmac(self):
        # the client's side (mod/clankshire/src/pure/hmac.js) is checked against RFC 4231 in tests/unit/hmac.test.mjs
        self.assertEqual(clankshire_relay.auth_of('key', 'The quick brown fox jumps over the lazy dog'),
                         'f7bc83f430538424b13298e6aa6fb143ef4d59a14946175997479dbc2d1a3cd8')

    def test_messages_before_hello_ignored(self):
        c = self.connect()
        c.recv()
        c.send({'t': 'move', 'project': 'shared:sp1', 'map': 'm', 'from': [0, 0], 'to': [1, 1], 'dur': 1, 'dir': 'up'})
        c.quiet(0.3)

    def test_fifth_player_refused(self):
        for n in 'ABCD':
            self.join(n)
        c, w = self.join('E')
        self.assertEqual(w, {'t': 'error', 'reason': 'full'})
        self.assertIsNone(c.recv())

    # ---- distribution of every message --------------------------------------------------------------------------
    def test_move_at_talk_forwarded(self):
        a, _ = self.join('A')
        b, _ = self.join('B')
        a.until('join')
        mv = {'t': 'move', 'project': 'shared:sp3', 'map': 'lager', 'from': [10, 20], 'to': [42, 20], 'dur': 420,
              'dir': 'right', 'extra': 'dropped'}
        a.send(mv)
        got = b.recv()
        self.assertEqual(got, {'t': 'move', 'project': 'shared:sp3', 'map': 'lager', 'from': [10, 20], 'to': [42, 20],
                               'dur': 420, 'dir': 'right', 'id': 'p1'})
        a.send({'t': 'at', 'project': 'shared:sp3', 'map': 'lager', 'pos': [42, 20], 'dir': 'down'})
        self.assertEqual(b.recv(), {'t': 'at', 'project': 'shared:sp3', 'map': 'lager', 'pos': [42, 20], 'dir': 'down',
                                    'id': 'p1'})
        a.send({'t': 'talk', 'agent': 't7'})
        self.assertEqual(b.recv(), {'t': 'talk', 'agent': 't7', 'id': 'p1'})
        a.send({'t': 'talk', 'agent': None})
        self.assertEqual(b.recv(), {'t': 'talk', 'agent': None, 'id': 'p1'})
        a.quiet(0.2)                      # the sender gets nothing back
        # the state of a player reaches a later one in its welcome
        a.send({'t': 'talk', 'agent': 't2'})
        b.recv()
        c, wc = self.join('C')
        pa = next(p for p in wc['players'] if p['id'] == 'p1')
        self.assertEqual((pa['project'], pa['map'], pa['pos'], pa['dir'], pa['talk'], pa['away']),
                         ('shared:sp3', 'lager', [42, 20], 'down', 't2', False))

    def test_invalid_values_dropped(self):
        a, _ = self.join('A')
        b, _ = self.join('B')
        a.until('join')
        bad = [
            {'t': 'move', 'project': 'shared:sp3', 'map': 'lager', 'from': [0, 0], 'to': [1e9, 0], 'dur': 1, 'dir': 'up'},
            {'t': 'move', 'project': 'shared:sp3', 'map': 'lager', 'from': [0, 0], 'to': [1, 0], 'dur': -5, 'dir': 'up'},
            {'t': 'move', 'project': 'x' * 100, 'map': 'lager', 'from': [0, 0], 'to': [1, 0], 'dur': 5, 'dir': 'up'},
            {'t': 'at', 'project': 'shared:sp3', 'map': 'lager', 'pos': ['a', 1], 'dir': 'down'},
            {'t': 'talk', 'agent': 'rm -rf /'},
            {'t': 'exec', 'cmd': 'touch /tmp/x'},
            {'t': 'answer', 'agent': 't1'},
        ]
        for m in bad:
            a.send(m)
        b.quiet(0.4)
        a.quiet(0.1)

    def test_answer_first_wins(self):
        a, _ = self.join('A')
        b, _ = self.join('B')
        a.until('join')
        a.send({'t': 'answer', 'agent': 't7', 'prompt': 'abc123'})
        b.send({'t': 'answer', 'agent': 't7', 'prompt': 'abc123'})
        self.assertEqual(a.recv(), {'t': 'answer.ok', 'agent': 't7', 'prompt': 'abc123'})
        self.assertEqual(b.recv(), {'t': 'answer.taken', 'agent': 't7', 'prompt': 'abc123', 'id': 'p1'})
        # the same player again: still its own; another prompt: a new decision
        a.send({'t': 'answer', 'agent': 't7', 'prompt': 'abc123'})
        self.assertEqual(a.recv()['t'], 'answer.ok')
        b.send({'t': 'answer', 'agent': 't7', 'prompt': 'def456'})
        self.assertEqual(b.recv(), {'t': 'answer.ok', 'agent': 't7', 'prompt': 'def456'})

    def test_answer_simultaneous(self):
        """Both send at the same moment (one write each, no wait): exactly one ok."""
        a, _ = self.join('A')
        b, _ = self.join('B')
        a.until('join')
        line = (json.dumps({'t': 'answer', 'agent': 't9', 'prompt': 'h1'}) + '\n').encode()
        a.send_raw(line)
        b.send_raw(line)
        got = sorted([a.recv()['t'], b.recv()['t']])
        self.assertEqual(got, ['answer.ok', 'answer.taken'])

    def test_world_set_and_stale(self):
        a, wa = self.join('A')
        b, _ = self.join('B')
        a.until('join')
        w1 = {'format': 1, 'projects': {'shared:sp1': {'theme': 'buero', 'map': 'loft'}}}
        a.send({'t': 'world.set', 'v': 0, 'world': w1})
        self.assertEqual(a.recv(), {'t': 'world', 'v': 1, 'world': w1})
        self.assertEqual(b.recv(), {'t': 'world', 'v': 1, 'world': w1})
        # B still thinks v 0: refused, B alone gets the current state
        b.send({'t': 'world.set', 'v': 0, 'world': {'format': 1, 'projects': {}}})
        self.assertEqual(b.recv(), {'t': 'world', 'v': 1, 'world': w1, 'stale': True})
        a.quiet(0.3)
        with open(os.path.join(self.state, 'world.json')) as f:
            self.assertEqual(json.load(f), {'format': 1, 'v': 1, 'world': w1})
        # the stored world survives a restart of the relay
        self.proc.terminate()
        self.proc.wait(5)
        self.proc.stdout.close()
        self.proc.stderr.close()
        self.proc, self.port, _ = start_relay(self.state)
        c, wc = self.join('C')
        self.assertEqual((wc['world'], wc['world_v']), (w1, 1))

    def test_stats(self):
        with open(os.path.join(self.state, 'stats.json'), 'w') as f:
            json.dump({'figures': {'mira': {'xp': 120}}}, f)
        a, _ = self.join('A')
        a.send({'t': 'stats.get', 'range': '7d'})
        self.assertEqual(a.recv(), {'t': 'stats', 'range': '7d', 'stats': {'figures': {'mira': {'xp': 120}}}})
        a.send({'t': 'stats.get', 'range': 'bogus'})
        self.assertEqual(a.recv()['range'], 'all')

    def test_keepalive(self):
        a, _ = self.join('A')
        self.assertEqual(a.recv(timeout=2, skip=()), {'t': 'ka'})

    # ---- robustness -----------------------------------------------------------------------------------------------
    def test_broken_and_long_lines_harm_nothing(self):
        a, _ = self.join('A')
        b, _ = self.join('B')
        a.until('join')
        a.send_raw(b'{not json\n')
        self.assertEqual(a.recv(), {'t': 'error', 'reason': 'bad line'})
        a.send_raw(b'\xff\xfe\n')
        self.assertEqual(a.recv(), {'t': 'error', 'reason': 'bad line'})
        a.send_raw(b'[1,2]\n')
        self.assertEqual(a.recv(), {'t': 'error', 'reason': 'bad line'})
        a.send_raw(b'x' * (200 * 1024) + b'\n')
        self.assertEqual(a.recv(), {'t': 'error', 'reason': 'too long'})
        a.send_raw(b'{"t":"talk","agent":"' + b'y' * (70 * 1024) + b'"}\n')
        self.assertEqual(a.recv(), {'t': 'error', 'reason': 'too long'})
        # the connection and the other player go on
        a.send({'t': 'talk', 'agent': 't1'})
        self.assertEqual(b.recv(), {'t': 'talk', 'agent': 't1', 'id': 'p1'})
        # a client that dies mid-line does not hurt the others
        c = self.connect()
        c.recv()
        c.send_raw(b'{"t":"hel')
        c.close()
        b.send({'t': 'talk', 'agent': 't2'})
        self.assertEqual(a.recv(), {'t': 'talk', 'agent': 't2', 'id': 'p2'})

    def test_drop_gives_away_then_leave(self):
        a, _ = self.join('A')
        b, _ = self.join('B')
        a.until('join')
        b.send({'t': 'at', 'project': 'shared:sp1', 'map': 'lager', 'pos': [5, 6], 'dir': 'up'})
        a.recv()
        b.close()
        self.assertEqual(a.recv(), {'t': 'away', 'id': 'p2'})
        # a newcomer sees the away player at its last position
        c, wc = self.join('C')
        pb = next(p for p in wc['players'] if p['id'] == 'p2')
        self.assertEqual((pb['away'], pb['pos'], pb['map']), (True, [5, 6], 'lager'))
        a.until('join')
        t0 = time.time()
        self.assertEqual(a.recv(timeout=3), {'t': 'leave', 'id': 'p2'})
        self.assertLess(time.time() - t0, 2.5)

    def test_same_cid_comes_back_with_same_id(self):
        a, _ = self.join('A')
        b, wb = self.join('B', cid='laptop-1')
        a.until('join')
        b.close()
        self.assertEqual(a.recv(), {'t': 'away', 'id': 'p2'})
        b2, wb2 = self.join('B', cid='laptop-1')
        self.assertEqual(wb2['id'], 'p2')
        j = a.recv()
        self.assertEqual((j['t'], j['id']), ('join', 'p2'))
        a.quiet(1.3)                      # no leave after the away time: it is back

    def test_same_cid_replaces_open_connection(self):
        a, _ = self.join('A')
        b, wb = self.join('B', cid='laptop-2')
        a.until('join')
        b2, wb2 = self.join('B', cid='laptop-2')
        self.assertEqual(wb2['id'], wb['id'])
        self.assertIsNone(b.recv(), 'the old connection is closed')
        j = a.recv()
        self.assertEqual((j['t'], j['id']), ('join', wb['id']))
        a.quiet(0.4)                      # neither away nor leave
        for n in 'CD':
            self.join(n)
        c, w = self.join('E')
        self.assertEqual(w['reason'], 'full')

    def test_ascii_only(self):
        a, _ = self.join('A')
        b, _ = self.join('Zürich été')
        j = a.recv()                      # Client.recv asserts every line is ASCII
        self.assertEqual(j['name'], 'Zürich été')


    # ---- review fixes ---------------------------------------------------------------------------------------------
    def test_nan_and_infinity_are_bad_lines(self):
        """NaN, Infinity and 1e999 are no JSON for the mod (JSON.parse): refused, never stored or sent on."""
        a, _ = self.join('A')
        b, _ = self.join('B')
        a.until('join')
        for raw in (b'{"t":"world.set","v":0,"world":{"projects":{"shared:sp1":{"x":NaN}}}}\n',
                    b'{"t":"world.set","v":0,"world":{"projects":{"shared:sp1":{"x":-Infinity}}}}\n',
                    b'{"t":"world.set","v":0,"world":{"projects":{"shared:sp1":{"x":1e999}}}}\n',
                    b'{"t":"at","project":"shared:sp1","map":"m","pos":[NaN,1],"dir":"up"}\n'):
            a.send_raw(raw)
            self.assertEqual(a.recv(), {'t': 'error', 'reason': 'bad line'})
        b.quiet(0.3)
        self.assertFalse(os.path.exists(os.path.join(self.state, 'world.json')))
        c, wc = self.join('C')
        self.assertEqual((wc['world'], wc['world_v']), ({'format': 1, 'projects': {}}, 0))
        self.assertRaises(ValueError, clankshire_relay.dumps, {'x': float('nan')})

    def test_world_file_with_nan_is_not_served(self):
        self.proc.terminate()
        self.proc.wait(5)
        self.proc.stdout.close()
        self.proc.stderr.close()
        with open(os.path.join(self.state, 'world.json'), 'w') as f:
            f.write('{"format": 1, "v": 3, "world": {"projects": {"shared:sp1": {"x": NaN}}}}')
        self.proc, self.port, _ = start_relay(self.state)
        c, wc = self.join('C')
        self.assertEqual((wc['world'], wc['world_v']), ({'format': 1, 'projects': {}}, 0))

    def test_answer_decision_is_short_lived(self):
        """The relay settles answers given at the same moment; a decision is not kept for minutes (an identical prompt
        asked again later must not be "already answered"). The client also puts the turn into the key."""
        self.assertLessEqual(clankshire_relay.ANSWER_KEEP_S, 60)
        a, _ = self.join('A')
        b, _ = self.join('B')
        a.until('join')
        a.send({'t': 'answer', 'agent': 't7', 'prompt': '4-0123abcd'})
        self.assertEqual(a.recv()['t'], 'answer.ok')
        b.send({'t': 'answer', 'agent': 't7', 'prompt': '6-0123abcd'})      # the same dialog, a later turn
        self.assertEqual(b.recv(), {'t': 'answer.ok', 'agent': 't7', 'prompt': '6-0123abcd'})

    def test_answer_decision_expires(self):
        r = clankshire_relay.Relay(SECRET, self.state)

        class FakeConn:
            def __init__(self, pid):
                self.player = clankshire_relay.Player(pid, None)
                self.got = []

            def send(self, obj):
                self.got.append(obj)
        clock = [1000.0]
        old = clankshire_relay.now_s
        clankshire_relay.now_s = lambda: clock[0]
        try:
            ca, cb = FakeConn('p1'), FakeConn('p2')
            r.message(ca, {'t': 'answer', 'agent': 't7', 'prompt': 'x-abc'})
            r.message(cb, {'t': 'answer', 'agent': 't7', 'prompt': 'x-abc'})
            self.assertEqual([m['t'] for m in ca.got + cb.got], ['answer.ok', 'answer.taken'])
            clock[0] += clankshire_relay.ANSWER_KEEP_S + 1
            r.message(cb, {'t': 'answer', 'agent': 't7', 'prompt': 'x-abc'})
            self.assertEqual(cb.got[-1]['t'], 'answer.ok')
        finally:
            clankshire_relay.now_s = old

    def test_lock_covers_connections_opened_before(self):
        """Wrong hellos on connections opened before the lock: after the fifth the rest get "locked", not "auth"."""
        cs = [self.connect() for _ in range(7)]
        nonces = [c.recv()['nonce'] for c in cs]
        bad = hmac.new(b'wrong-secret-wrong-secret-wrong-00', nonces[0].encode(), hashlib.sha256).hexdigest()
        replies = []
        for c in cs:
            c.send({'t': 'hello', 'name': 'X', 'cid': 'x', 'auth': bad})
            m = c.recv()
            replies.append(m['reason'] if m else None)
        self.assertEqual(replies[:5], ['auth'] * 5)
        self.assertEqual(replies[5:], ['locked', 'locked'])
        c = self.connect()
        self.assertEqual(c.recv(), {'t': 'error', 'reason': 'locked'})

    def test_preauth_connections_capped(self):
        cs = [self.connect() for _ in range(clankshire_relay.PREAUTH_PER_IP)]
        for c in cs:
            self.assertEqual(c.recv()['t'], 'challenge')
        extra = self.connect()
        self.assertEqual(extra.recv(), {'t': 'error', 'reason': 'busy'})
        self.assertIsNone(extra.recv())
        cs[0].close()
        time.sleep(0.2)
        c, w = self.join('A')
        self.assertEqual(w['t'], 'welcome')

    def test_non_ascii_auth_is_a_wrong_auth(self):
        for i in range(5):
            c = self.connect()
            c.recv()
            c.send({'t': 'hello', 'name': 'X', 'cid': 'x', 'auth': '\u00fc' * 64})
            self.assertEqual(c.recv(), {'t': 'error', 'reason': 'auth'})
            self.assertIsNone(c.recv())
        c = self.connect()
        self.assertEqual(c.recv(), {'t': 'error', 'reason': 'locked'})
        self.proc.terminate()
        _, err = self.proc.communicate(timeout=5)
        self.assertNotIn('Traceback', err)
        self.assertNotIn('Unhandled exception', err)

    def test_me_forwarded(self):
        a, _ = self.join('A')
        b, _ = self.join('B')
        a.until('join')
        a.send({'t': 'me', 'name': 'Anna', 'char': 'du'})
        self.assertEqual(b.recv(), {'t': 'me', 'id': 'p1', 'name': 'Anna', 'char': 'du'})
        c, wc = self.join('C')
        pa = next(p for p in wc['players'] if p['id'] == 'p1')
        self.assertEqual((pa['name'], pa['char']), ('Anna', 'du'))


class RelayIdleTest(unittest.TestCase):
    """A logged-in client that goes silent (no FIN, e.g. a laptop asleep) is closed after --idle: away."""
    def test_silent_client_goes_away(self):
        state = tempfile.mkdtemp(prefix='clankshire-relay-')
        proc, port, _ = start_relay(state, ka=0.2, away=30, idle=0.8)
        cs = []
        try:
            def join(name):
                c = Client(port)
                cs.append(c)
                n = c.recv()['nonce']
                c.send({'t': 'hello', 'name': name, 'cid': 'cid-' + name,
                        'auth': hmac.new(SECRET.encode(), n.encode(), hashlib.sha256).hexdigest()})
                self.assertEqual(c.recv()['t'], 'welcome')
                return c
            a = join('A')
            b = join('B')
            a.until('join')
            t0 = time.time()
            for _ in range(8):                      # B keeps talking, A stays silent
                b.send({'t': 'at', 'project': 'shared:sp1', 'map': 'm', 'pos': [1, 1], 'dir': 'up'})
                time.sleep(0.2)
            self.assertEqual(b.until('away', timeout=3), {'t': 'away', 'id': 'p1'})
            self.assertLess(time.time() - t0, 3)
            self.assertIsNone(a.until('never', timeout=3))   # A's connection was closed
        finally:
            for c in cs:
                c.close()
            proc.terminate()
            proc.wait(5)
            proc.stdout.close()
            proc.stderr.close()
            shutil.rmtree(state, ignore_errors=True)


class RelayConfigTest(unittest.TestCase):
    def setUp(self):
        self.state = tempfile.mkdtemp(prefix='clankshire-relay-')

    def tearDown(self):
        shutil.rmtree(self.state, ignore_errors=True)

    def test_no_secret_no_start(self):
        with open(os.path.join(self.state, 'relay.json'), 'w') as f:
            json.dump({'secret': 'short'}, f)
        r = subprocess.run([sys.executable, RELAY, '--port', '0', '--state-dir', self.state],
                           capture_output=True, text=True, timeout=10)
        self.assertEqual(r.returncode, 2)
        self.assertIn('secret', r.stderr)

    def test_lan_never_wildcard(self):
        for bad in ('0.0.0.0', '::'):
            with self.assertRaises(ValueError):
                clankshire_relay.check_lan(bad)
        self.assertEqual(clankshire_relay.check_lan('192.168.178.10'), '192.168.178.10')
        self.assertIsNone(clankshire_relay.check_lan(None))

    def test_lan_address_listens_too(self):
        """relay.json "lan": the relay listens there as well (127.0.0.2 stands in for the LAN address)."""
        p, port, banner = start_relay(self.state, lan='127.0.0.2')
        try:
            self.assertIn('127.0.0.2:%d' % port, banner)
            c = Client(port, '127.0.0.2')
            self.assertEqual(c.recv()['t'], 'challenge')
            c.close()
        finally:
            p.terminate()
            p.wait(5)
            p.stdout.close()
            p.stderr.close()


if __name__ == '__main__':
    unittest.main()
