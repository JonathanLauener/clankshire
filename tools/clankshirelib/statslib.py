"""statslib: the statistics of Clankshire (Spec 04 section 13, Spec 03 section 5, package E3).

Reads the event log ${CLANKSHIRE_STATE_DIR:-~/.local/state/clankshire}/events.jsonl that the hook (hooks/clankshire-hook.sh) and
exactly one client (systems/stats.js: the start and end of every blockade) write, and keeps the sums per character and
per project for today, the last 7 days and all time in stats.json next to it. It writes nothing but stats.json: the
reading position, the open rounds and blockades, the table terminal -> character and the day sums live in that file
(key "state"), so a second run continues where the first stopped and never counts a line twice.

Log lines (one JSON object each; broken lines are counted in "bad" and skipped, a line still being written - no newline
yet - waits for the next run):
  hook  {"ts", "terminal", "event": "prompt"|"tool"|"stop"|"end", "act", "tool", "hcs"}    (hcs since E3)
  mod   {"ts", "terminal", "event": "block"|"unblock", "hcs", "char", "project", "kind"}
Points (as mod/clankshire/src/pure/stats.js): 10 per finished round ("stop"), 1 per tool change (the tool differs from the
previous tool of the round) and at most 20 per round, 5 per full 10 minutes of work time. Work time: from "prompt" (or
the first "tool" of a round without one) to "stop", split at local midnight onto the days it covers. A new "prompt"
starts the round again; "end" drops an open round. Waiting time: from "block" to "unblock" of the same terminal; any
hook event of that terminal ends a blockade as well (the agent goes on), a blockade counts at most BLOCK_MAX_MS. A
second "block" while one is open keeps the first start (the client restarted while the agent waited). A hook line
equal in ts, terminal, event and tool to one of the last RECENT ones, or equal in event and tool to the previous line
of its terminal and at most DUPE_MS from it, is a copy (the hook registered in two settings files: every copy reads
its own clock, a few ms apart) and counts once ("dupes" in state).
Rounds and tool points count on the day of their event; points of a range = 10 x rounds + tool points + 5 x full
10 minutes of the range's work time. The level of a character comes from its points of all time
(level n needs round(100 * n^1.5) points in total, level_for as pure/stats.js levelFor).

Owner of an event: a mod line names char and project itself; a hook line names only its terminal. The table
"terminals" maps "<hcs>|<terminal>" to a list of {"from", "char", "project"} sorted by "from" (set_terms: the mod
hands over the assignment of its agents with "since", the time the assignment began - the terminal's created_ms or
the moment the mod saw the character change -, tools/clankshire stats without --terms asks hc); "from" is that "since"
(without one: the run's time, right after an end the end's time, 0 for a terminal's first owner). An "end" line (the session in that terminal ended)
adds an entry without owner from its ts. An event belongs to the newest entry with from <= ts; when that entry has no
owner, to the next entry with one (the session after the end); without such an entry, or for an event older than
every entry, its points wait in "pending" ([ts, field, value] per terminal) and go to the next owner named for that
terminal whose "from" is not after them (older than KEEP_DAYS: dropped, counted in "lost"). So an event counts for
the character the terminal had when it happened, also when the mod runs only later (hidden clankshire, app closed, a core
restart that gives the same terminal id to another agent).
HC_SESSION is cut and cleaned exactly as the hook does (clean_hcs: 200 characters, [^A-Za-z0-9_.:-] -> "_").
A stats.json of another format or with values of the wrong type is not trusted: the statistics are made again from
the log (as for a stats.json that is no JSON).
Day sums are kept for the last KEEP_DAYS days ("days"); older ones are folded into "older" (all time).

stats.json (format 1):
  {"format": 1, "updated": <ms>, "today": "YYYY-MM-DD", "bad": <broken lines>,
   "ranges": {"today"|"7d"|"all": {"chars": {<char>: ROW + "projects": [..]},
                                   "projects": {<key>: ROW + "chars": [..]}}},
   "levels": {<char>: {"xp", "level", "into", "need"}},
   "names": {"projects": {<key>: <space name>}},
   "terminals": {...}, "state": {...}}
  ROW = {"xp", "rounds", "tools", "work_ms", "wait_ms"}
"""
import fcntl
import json
import math
import os
import re
import time
from datetime import date

XP_ROUND = 10
XP_TOOL = 1
XP_TOOL_MAX = 20
XP_WORK = 5
WORK_BLOCK_MS = 10 * 60 * 1000
KEEP_DAYS = 7                       # today and the 6 days before: the range "7d"
BLOCK_MAX_MS = 12 * 3600 * 1000     # one blockade counts at most this long (an agent that died while waiting)
TERM_ENTRIES = 8                    # entries kept per terminal in the table
TERM_KEEP_MS = 30 * 86400 * 1000    # a terminal not named for this long leaves the table
TAIL = 32                           # bytes before the reading position that must match to go on from there
RECENT = 64                         # hook events remembered to drop a second copy (the hook registered twice)
DUPE_MS = 250                       # two copies of one hook line are at most this far apart (each its own jq clock)
PENDING_MAX = 4000                  # waiting points kept per terminal (the oldest go first, counted in "lost")
RANGES = ('today', '7d', 'all')
FIELDS = ('rounds', 'tools', 'tool_xp', 'work_ms', 'wait_ms')
HOOK_EVENTS = ('prompt', 'tool', 'stop', 'end')


# ---- points and levels (the same as mod/clankshire/src/pure/stats.js) -----------------------------------------------
def js_round(x):
    """Math.round of JavaScript (halves up), not Python's round (halves to even)."""
    return int(math.floor(x + 0.5))


def xp_for_level(n):
    return 0 if n <= 0 else js_round(100 * math.pow(n, 1.5))


def level_for(xp):
    x = xp if isinstance(xp, (int, float)) and not isinstance(xp, bool) and math.isfinite(xp) and xp > 0 else 0
    n = int(math.floor(math.pow(x / 100, 2 / 3)))
    while n > 0 and xp_for_level(n) > x:
        n -= 1
    while xp_for_level(n + 1) <= x:
        n += 1
    base = xp_for_level(n)
    return {'level': n, 'into': x - base, 'need': xp_for_level(n + 1) - base}


def points(row):
    return (XP_ROUND * row.get('rounds', 0) + row.get('tool_xp', 0)
            + XP_WORK * (int(row.get('work_ms', 0)) // WORK_BLOCK_MS))


# ---- days (local time) ------------------------------------------------------------------------------------------
def day_of(ts):
    return time.strftime('%Y-%m-%d', time.localtime(ts / 1000))


def next_midnight(ts):
    """The first local midnight after ts (ms)."""
    t = time.localtime(ts / 1000)
    return int(time.mktime((t.tm_year, t.tm_mon, t.tm_mday + 1, 0, 0, 0, 0, 0, -1)) * 1000)


def split_days(start, end):
    """[(day, ms)] of the span start..end (ms), cut at local midnight."""
    out = []
    t = start
    while t < end:
        m = min(next_midnight(t), end)
        if m <= t:                      # never loop on a clock oddity
            m = end
        out.append((day_of(t), m - t))
        t = m
    return out


def days_between(a, b):
    """Whole days from day a to day b ("YYYY-MM-DD")."""
    try:
        return (date.fromisoformat(b) - date.fromisoformat(a)).days
    except ValueError:
        return 0


def state_dir(env=None):
    e = os.environ if env is None else env
    d = e.get('CLANKSHIRE_STATE_DIR')
    return d if d else os.path.join(os.path.expanduser('~'), '.local', 'state', 'clankshire')


def add(dst, src):
    for k in FIELDS:
        v = src.get(k, 0)
        if v:
            dst[k] = dst.get(k, 0) + v


def owner_key(char, project):
    return '%s\t%s' % (char or '', project or '')


def split_owner(k):
    c, _, p = k.partition('\t')
    return c or None, p or None


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def clean_hcs(v):
    """HC_SESSION as the hook writes it (clankshire-hook.sh, jq def id): the first 200 characters, every character but
    [A-Za-z0-9_.:-] replaced by "_", "." and ".." as "_"."""
    s = re.sub(r'[^A-Za-z0-9_.:-]', '_', str(v)[:200])
    return '_' if s in ('.', '..') else s


def str_or_none(v):
    return v if isinstance(v, str) and v else None


def owned(entry):
    return bool(entry.get('char') or entry.get('project'))


# ---- reading a stats.json that may be damaged: only values of the expected type are kept --------------------------
def _dict(v):
    return v if isinstance(v, dict) else {}


def _row(v):
    return {k: x for k, x in _dict(v).items() if k in FIELDS and is_num(x)}


def _rows(v):
    return {k: _row(x) for k, x in _dict(v).items() if isinstance(x, dict)}


def _open_round(v):
    if not isinstance(v, dict) or not is_int(v.get('start')):
        return None
    return {'start': v['start'], 'tools': v['tools'] if is_int(v.get('tools')) else 0, 'last': str_or_none(v.get('last'))}


def _block(v):
    if not isinstance(v, dict) or not is_int(v.get('start')):
        return None
    return {'start': v['start'], 'char': str_or_none(v.get('char')), 'project': str_or_none(v.get('project'))}


def _entry(v):
    if not isinstance(v, dict) or not is_int(v.get('from')):
        return None
    return {'from': v['from'], 'char': str_or_none(v.get('char')), 'project': str_or_none(v.get('project'))}


def _item(v):
    if isinstance(v, list) and len(v) == 3 and is_int(v[0]) and v[1] in FIELDS and is_num(v[2]):
        return [v[0], v[1], v[2]]
    return None


def _recent(v):
    if isinstance(v, list) and len(v) == 4 and is_int(v[0]) and all(isinstance(x, str) for x in v[1:]):
        return list(v)
    return None


def _keep(table, fn):
    out = {}
    for k, v in _dict(table).items():
        x = fn(v)
        if x is not None:
            out[k] = x
    return out


def _keep_list(v, fn):
    return [x for x in (fn(y) for y in (v if isinstance(v, list) else [])) if x is not None]


class Stats:
    """The statistics as stats.json holds them, with the reading position and the open rounds."""

    def __init__(self, data=None, hcs='default'):
        d = data if isinstance(data, dict) else {}
        if d.get('format') != 1:
            d = {}                      # another format (or none): made again from the log
        st = _dict(d.get('state'))
        self.hcs = clean_hcs(hcs or 'default')
        self.pos = st.get('pos') if is_int(st.get('pos')) and st['pos'] >= 0 else 0
        self.ino = st.get('ino') if is_int(st.get('ino')) else None
        self.tail = st.get('tail') if isinstance(st.get('tail'), str) else ''
        self.last_ts = st.get('last_ts') if is_int(st.get('last_ts')) else None
        self.rounds = _keep(st.get('rounds'), _open_round)
        self.blocks = _keep(st.get('blocks'), _block)
        self.days = {k: _rows(v) for k, v in _dict(st.get('days')).items() if isinstance(v, dict)}
        self.older = _rows(st.get('older'))
        self.pending = {k: _keep_list(v, _item) for k, v in _dict(st.get('pending')).items()}
        self.pending = {k: v for k, v in self.pending.items() if v}
        self.terminals = {k: sorted(_keep_list(v, _entry), key=lambda e: e['from'])
                          for k, v in _dict(d.get('terminals')).items()}
        self.terminals = {k: v for k, v in self.terminals.items() if v}
        self.seen = {k: v for k, v in _dict(st.get('seen')).items() if is_int(v)}
        names = _dict(d.get('names'))
        self.names = {'projects': {k: v for k, v in _dict(names.get('projects')).items() if isinstance(v, str)}}
        self.bad = d.get('bad') if is_int(d.get('bad')) else 0
        self.lost = st.get('lost') if is_int(st.get('lost')) else 0
        self.recent = _keep_list(st.get('recent'), _recent)[-RECENT:]
        self.dupes = st.get('dupes') if is_int(st.get('dupes')) else 0
        self.lines = 0                  # lines read in this run

    # ---- owners -------------------------------------------------------------------------------------------------
    def term_key(self, terminal, hcs=None):
        return '%s|%s' % (clean_hcs(hcs) if hcs else self.hcs, terminal)

    def owner_of(self, key, ts):
        """(char, project) the terminal had at ts, or None (its points wait in "pending")."""
        entries = self.terminals.get(key)
        if not entries:
            return None
        i = -1
        for n, e in enumerate(entries):
            if e['from'] <= ts:
                i = n
        if i < 0:
            return None                 # older than every entry: from an agent nobody named
        for e in entries[i:]:
            if owned(e):                # an entry without owner (the session ended): the next owner named after it
                return e['char'], e['project']
        return None

    def name(self, key, char, project, now, pname=None, since=None):
        """Names the owner of terminal key from since (the time the assignment began; without it from now, the first
        owner of a terminal from 0); the new owner takes the pending points of the terminal from then on."""
        char = str_or_none(char)
        project = str_or_none(project)
        if pname and project:
            self.names['projects'][project] = str(pname)[:80]
        self.seen[key] = now
        entries = self.terminals.setdefault(key, [])
        last = entries[-1] if entries else None
        if last and owned(last) and last['char'] == char and last['project'] == project:
            return
        if is_int(since) and 0 < since <= now:
            start = since
        elif last and not owned(last):
            start = last['from']        # after an end: the next session began with it
        else:
            start = now if entries else 0
        if last:
            start = max(start, last['from'])
        entries.append({'from': start, 'char': char, 'project': project})
        del entries[:-TERM_ENTRIES]
        if char or project:
            self.drain(key, start, (char, project))

    def drain(self, key, start, own):
        """The pending points of terminal key from start on go to own; older ones keep waiting (until KEEP_DAYS)."""
        held = self.pending.get(key)
        if not held:
            return
        rest = []
        o = owner_key(*own)
        for item in held:
            ts, field, value = item
            if ts >= start:
                row = self.days.setdefault(day_of(ts), {}).setdefault(o, {})
                row[field] = row.get(field, 0) + value
            else:
                rest.append(item)
        if rest:
            self.pending[key] = rest
        else:
            del self.pending[key]

    def end_owner(self, key, ts):
        """The session in terminal key ended at ts: an entry without owner from then on (the next owner named for the
        terminal takes what follows). Nothing for a terminal nobody named yet."""
        entries = self.terminals.get(key)
        if not entries:
            return
        i = 0
        while i < len(entries) and entries[i]['from'] <= ts:
            i += 1
        if i > 0 and not owned(entries[i - 1]):
            return                      # already ended
        entries.insert(i, {'from': ts, 'char': None, 'project': None})
        del entries[:-TERM_ENTRIES]

    def set_terms(self, terms, now, hcs=None):
        """terms: {<terminal>: {"char", "project", "name"?, "since"?}} - the owners of the terminals now; since: when
        that owner took the terminal over (ms)."""
        for t, info in (terms or {}).items():
            if not isinstance(info, dict) or not t:
                continue
            self.name(self.term_key(str(t), hcs), info.get('char'), info.get('project'), now, info.get('name'),
                      info.get('since'))

    # ---- crediting ----------------------------------------------------------------------------------------------
    def credit(self, key, ts, field, value, owner=None):
        if not value:
            return
        own = owner if owner is not None else self.owner_of(key, ts)
        if own is None:
            held = self.pending.setdefault(key, [])
            held.append([ts, field, value])
            if len(held) > PENDING_MAX:
                self.lost += len(held) - PENDING_MAX
                del held[:-PENDING_MAX]
            return
        row = self.days.setdefault(day_of(ts), {}).setdefault(owner_key(*own), {})
        row[field] = row.get(field, 0) + value

    def credit_span(self, key, start, end, field, owner=None):
        own = owner if owner is not None else self.owner_of(key, start)
        t = start
        for _day, ms in split_days(start, end):
            self.credit(key, t, field, ms, own)     # each part lies in one day: its start names the day
            t += ms

    def close_block(self, key, ts):
        b = self.blocks.pop(key, None)
        if not b or not is_int(b.get('start')):
            return
        end = min(ts, b['start'] + BLOCK_MAX_MS)
        if end <= b['start']:
            return
        own = (b.get('char'), b.get('project')) if (b.get('char') or b.get('project')) else None
        self.credit_span(key, b['start'], end, 'wait_ms', own)

    # ---- one log line ---------------------------------------------------------------------------------------------
    def apply(self, ev):
        """Applies one event; False for a line that is no event (counted as bad by the caller)."""
        if not isinstance(ev, dict):
            return False
        ts, kind, term = ev.get('ts'), ev.get('event'), ev.get('terminal')
        if not is_int(ts) or not isinstance(kind, str) or not isinstance(term, str) or not term:
            return False
        key = self.term_key(term, str_or_none(ev.get('hcs')))
        if self.last_ts is None or ts > self.last_ts:
            self.last_ts = ts
        if kind in ('block', 'unblock'):
            char = str_or_none(ev.get('char'))
            project = str_or_none(ev.get('project'))
            entries = self.terminals.get(key)
            # the line names its owner; an older line never overrides an owner the table knows from later on
            if (char or project) and (not entries or ts >= entries[-1]['from']):
                if self.owner_of(key, ts) != (char, project):
                    self.name(key, char, project, ts)
            if kind == 'block':
                if key not in self.blocks:
                    self.blocks[key] = {'start': ts, 'char': char, 'project': project}
            else:
                self.close_block(key, ts)
            return True
        if kind not in HOOK_EVENTS:
            return True                 # an event of a later version: not broken, nothing to count
        # The same hook line twice (the hook in two settings files, e.g. --settings and ~/.claude/settings.json, an
        # older copy without "hcs"): equal in ts, terminal, event and tool to one of the last RECENT lines, or equal
        # in event and tool to the previous line of that terminal and at most DUPE_MS from it (every hook process
        # reads its own clock) -> counted once. Only the previous line: two tools used in parallel (Bash, Read, Bash
        # a few ms apart) are real changes.
        tool = ev.get('tool') if isinstance(ev.get('tool'), str) else ''
        prev = next((r for r in reversed(self.recent) if r[1] == term), None)
        if (prev and prev[2] == kind and prev[3] == tool and abs(prev[0] - ts) <= DUPE_MS) or any(
                r[0] == ts and r[1] == term and r[2] == kind and r[3] == tool for r in self.recent):
            self.dupes += 1
            return True
        self.recent.append([ts, term, kind, tool])
        del self.recent[:-RECENT]
        b = self.blocks.get(key)
        if b and is_int(b.get('start')) and ts > b['start']:
            self.close_block(key, ts)
        if kind == 'prompt':
            self.rounds[key] = {'start': ts, 'tools': 0, 'last': None}
        elif kind == 'tool':
            r = self.rounds.get(key)
            if r is None:
                r = self.rounds[key] = {'start': ts, 'tools': 0, 'last': None}
            tool = ev.get('tool') if isinstance(ev.get('tool'), str) else None
            if tool != r.get('last'):
                if r.get('tools', 0) < XP_TOOL_MAX:
                    self.credit(key, ts, 'tool_xp', XP_TOOL)
                self.credit(key, ts, 'tools', 1)
                r['tools'] = r.get('tools', 0) + 1
                r['last'] = tool
        elif kind == 'stop':
            r = self.rounds.pop(key, None)
            self.credit(key, ts, 'rounds', 1)
            if r and is_int(r.get('start')) and ts > r['start']:
                self.credit_span(key, r['start'], ts, 'work_ms')
        elif kind == 'end':
            self.rounds.pop(key, None)
            self.end_owner(key, ts)
        return True

    # ---- reading the log ----------------------------------------------------------------------------------------
    def read(self, path):
        """Applies the complete lines added to the log since the last run. A log that was cut or replaced (the bytes
        before the old position differ) is read from its start again, taking only lines newer than the newest
        event seen so far. -> number of lines applied."""
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        except OSError:
            return 0
        with os.fdopen(fd, 'rb') as f:
            st = os.fstat(f.fileno())
            if not (st.st_mode & 0o170000 == 0o100000):
                return 0
            size = st.st_size
            resume = False
            if self.pos == 0 and self.last_ts is None:
                resume = True
            elif self.ino == st.st_ino and 0 < self.pos <= size:
                a = max(0, self.pos - TAIL)
                f.seek(a)
                resume = f.read(self.pos - a).hex() == self.tail
            start = self.pos if resume else 0
            floor = None if resume else self.last_ts
            f.seek(start)
            data = f.read()
        cut = data.rfind(b'\n')
        whole = data[:cut + 1] if cut >= 0 else b''
        n = 0
        for raw in whole.split(b'\n'):
            if not raw.strip():
                continue
            try:
                ev = json.loads(raw.decode('utf-8', errors='replace'))
            except ValueError:
                self.bad += 1
                continue
            if floor is not None and isinstance(ev, dict) and is_int(ev.get('ts')) and ev['ts'] <= floor:
                continue
            if self.apply(ev):
                n += 1
            else:
                self.bad += 1
        self.pos = start + len(whole)
        self.ino = st.st_ino
        with open(path, 'rb') as f2:
            a = max(0, self.pos - TAIL)
            f2.seek(a)
            self.tail = f2.read(self.pos - a).hex()
        self.lines += n
        return n

    # ---- keeping it small -----------------------------------------------------------------------------------------
    def roll(self, now):
        today = day_of(now)
        for day in list(self.days):
            if days_between(day, today) >= KEEP_DAYS:
                for o, row in self.days.pop(day).items():
                    add(self.older.setdefault(o, {}), row)
        for key in list(self.pending):
            keep = [i for i in self.pending[key] if days_between(day_of(i[0]), today) < KEEP_DAYS]
            self.lost += len(self.pending[key]) - len(keep)
            if keep:
                self.pending[key] = keep
            else:
                del self.pending[key]
        for key, b in list(self.blocks.items()):
            if is_int(b.get('start')) and now - b['start'] > BLOCK_MAX_MS:
                self.close_block(key, now)
        for key in list(self.terminals):
            if now - self.seen.get(key, now) > TERM_KEEP_MS:
                self.terminals.pop(key, None)
                self.seen.pop(key, None)

    # ---- results --------------------------------------------------------------------------------------------------
    def rows(self, rng, now):
        """{owner key: summed fields} of one range."""
        today = day_of(now)
        out = {}
        if rng == 'all':
            for o, row in self.older.items():
                add(out.setdefault(o, {}), row)
        for day, owners in self.days.items():
            d = days_between(day, today)
            if rng == 'today' and d != 0:
                continue
            if rng == '7d' and not (0 <= d < KEEP_DAYS):
                continue
            for o, row in owners.items():
                add(out.setdefault(o, {}), row)
        return out

    def range(self, rng, now):
        chars, projects = {}, {}
        for o, row in self.rows(rng, now).items():
            c, p = split_owner(o)
            if c:
                e = chars.setdefault(c, {'projects': []})
                add(e, row)
                if p and p not in e['projects']:
                    e['projects'].append(p)
            if p:
                e = projects.setdefault(p, {'chars': []})
                add(e, row)
                if c and c not in e['chars']:
                    e['chars'].append(c)
        for table in (chars, projects):
            for e in table.values():
                e['xp'] = points(e)
                for k in FIELDS:
                    e.setdefault(k, 0)
                e.pop('tool_xp', None)
                for k in ('projects', 'chars'):
                    if k in e:
                        e[k].sort()
        return {'chars': chars, 'projects': projects}

    def result(self, now):
        ranges = {r: self.range(r, now) for r in RANGES}
        levels = {}
        for c, e in ranges['all']['chars'].items():
            levels[c] = dict(level_for(e['xp']), xp=e['xp'])
        return {
            'format': 1, 'updated': now, 'today': day_of(now), 'bad': self.bad, 'ranges': ranges, 'levels': levels,
            'names': self.names, 'terminals': self.terminals,
            'state': {'pos': self.pos, 'ino': self.ino, 'tail': self.tail, 'last_ts': self.last_ts,
                      'rounds': self.rounds, 'blocks': self.blocks, 'days': self.days, 'older': self.older,
                      'pending': self.pending, 'seen': self.seen, 'lost': self.lost, 'recent': self.recent,
                      'dupes': self.dupes},
        }


# ---- files ------------------------------------------------------------------------------------------------------
def load(path):
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save(path, obj):
    tmp = '%s.%d.tmp' % (path, os.getpid())
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
        os.replace(tmp, path)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


class Locked:
    """An exclusive flock on the state folder itself (no lock file): two runs never interleave."""

    def __init__(self, folder):
        self.folder = folder
        self.fd = None

    def __enter__(self):
        os.makedirs(self.folder, exist_ok=True)
        self.fd = os.open(self.folder, os.O_RDONLY)
        fcntl.flock(self.fd, fcntl.LOCK_EX)
        return self

    def __exit__(self, *a):
        try:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
        finally:
            os.close(self.fd)


def update(folder, terms=None, now=None, hcs=None):
    """Reads the new lines of <folder>/events.jsonl into <folder>/stats.json. -> the written object."""
    now = int(time.time() * 1000) if now is None else now
    hcs = clean_hcs(hcs or os.environ.get('HC_SESSION') or 'default')
    with Locked(folder):
        path = os.path.join(folder, 'stats.json')

        def run(data):
            s = Stats(data, hcs)
            if terms:
                s.set_terms(terms, now)
            s.read(os.path.join(folder, 'events.jsonl'))
            if terms:
                s.set_terms(terms, now)     # again: a session that ended in this run's lines has its owner back
            s.roll(now)
            out = s.result(now)
            out['lines'] = s.lines
            return out

        try:
            out = run(load(path))
        except (TypeError, AttributeError, KeyError, ValueError, IndexError):
            out = run({})               # a stats.json this code cannot use: made again from the log
            out['rebuilt'] = True
        save(path, out)
        return out


def append_event(folder, obj):
    """One line at the end of <folder>/events.jsonl, written with a single write (O_APPEND), only into a regular file
    (no link, no FIFO). -> True when written."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'events.jsonl')
    if os.path.lexists(path) and (os.path.islink(path) or not os.path.isfile(path)):
        return False
    line = (json.dumps(obj, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o644)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)
    return True


def read_result(folder):
    """stats.json as it is ({} when missing or broken)."""
    return load(os.path.join(folder, 'stats.json'))
