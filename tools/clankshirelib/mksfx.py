#!/usr/bin/env python3
"""mksfx.py - the self-made placeholder sounds of Clankshire (package E4, Spec 04 §17, plan/facts/S2.md "Tonformat").

Every sound key of Spec 04 §17 is a short sequence of square, triangle and noise tones with an envelope, computed
with the standard library only (math, wave, struct) and written as a WAV first. The WAV stage is byte-identical on
every run (fixed rate, fixed sample width, a fixed noise generator, no time stamps). Each WAV then becomes an MP3 mono
44.1 kHz as plan/facts/S2.md says: `mpv x.wav --o=x.mp3 --oac=libmp3lame` (plus --no-config, so that a personal mpv
configuration cannot change the result).

Usage:
  python3 tools/clankshirelib/mksfx.py [--out DIR] [--wav DIR] [--keys k1,k2]
      every key (or the listed ones) as DIR/<key with "." -> "_">.mp3 (default content/themes/lager/sounds/); --wav
      keeps the WAV stage in that folder (default: a temporary folder, removed afterwards)
  python3 tools/clankshirelib/mksfx.py --tone SECONDS --file OUT.mp3|OUT.wav
      a quiet test tune of that length (the E4 music test: a file the music player loops; not a theme file)

No downloaded or third-party audio: every sample comes from the formulas below.
"""
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

RATE = 44100
PEAK = 0.42                 # of full scale: room for overlapping voices without clipping
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT_DEFAULT = os.path.join(ROOT, 'content', 'themes', 'lager', 'sounds')

# The keys of Spec 04 §17, in that order.
KEYS = ('notify.permission', 'notify.question', 'notify.done', 'notify.error', 'ui.open', 'ui.close', 'ui.move',
        'ui.confirm', 'ui.deny', 'door', 'travel', 'levelup', 'dispatch', 'step')


def file_name(key):
    """notify.permission -> notify_permission.mp3"""
    return key.replace('.', '_') + '.mp3'


def note(name):
    """'A4' -> 440.0; sharps as 'C#5'."""
    steps = {'C': -9, 'D': -7, 'E': -5, 'F': -4, 'G': -2, 'A': 0, 'B': 2}
    n = steps[name[0]]
    rest = name[1:]
    if rest.startswith('#'):
        n += 1
        rest = rest[1:]
    return 440.0 * 2 ** ((n + 12 * (int(rest) - 4)) / 12.0)


class Noise:
    """A fixed linear congruential generator: the same samples on every run and every machine."""

    def __init__(self, seed):
        self.x = seed & 0x7fffffff

    def next(self):
        self.x = (1103515245 * self.x + 12345) & 0x7fffffff
        return self.x / float(0x3fffffff) - 1.0


def wave_at(kind, phase):
    """One sample of a periodic wave at phase (cycles, any real)."""
    p = phase - math.floor(phase)
    if kind == 'square':
        return 1.0 if p < 0.5 else -1.0
    if kind == 'pulse':                        # 25 % duty: thinner, brighter
        return 1.0 if p < 0.25 else -1.0
    if kind == 'triangle':
        return 4.0 * p - 1.0 if p < 0.5 else 3.0 - 4.0 * p
    raise ValueError(kind)


def envelope(i, n, attack, release):
    """Linear attack, flat, then an exponential-looking (quadratic) release; attack/release in samples."""
    if attack and i < attack:
        return i / float(attack)
    left = n - i
    if release and left < release:
        r = left / float(release)
        return r * r
    return 1.0


def render(parts, length):
    """Mixes tone parts into a list of floats of `length` seconds. A part is a dict:
    {at, dur, kind: square|pulse|triangle|noise, f0, f1 (sweep end, default f0), vol, attack, release, seed, lp}"""
    n = int(round(length * RATE))
    buf = [0.0] * n
    for p in parts:
        start = int(round(p['at'] * RATE))
        count = int(round(p['dur'] * RATE))
        f0 = p.get('f0', 0.0)
        f1 = p.get('f1', f0)
        vol = p.get('vol', 1.0)
        att = int(p.get('attack', 0.004) * RATE)
        rel = int(p.get('release', min(0.06, p['dur'] * 0.5)) * RATE)
        kind = p['kind']
        noise = Noise(p.get('seed', 1)) if kind == 'noise' else None
        lp = p.get('lp', 0.0)                    # one-pole low-pass for noise (0 = none, towards 1 = darker)
        prev = 0.0
        phase = 0.0
        for i in range(count):
            j = start + i
            if j >= n:
                break
            t = i / float(max(1, count - 1))
            f = f0 + (f1 - f0) * t
            if noise is not None:
                v = noise.next()
                if lp:
                    v = prev + (1.0 - lp) * (v - prev)
                    prev = v
            else:
                v = wave_at(kind, phase)
                phase += f / RATE
            buf[j] += v * vol * envelope(i, count, att, rel)
    return buf


def seq(notes, step, kind='square', vol=0.8, gap=0.0, start=0.0, last=None, release=0.03):
    """Parts of a little melody: notes one after the other, each `step` long (the last one `last` long)."""
    out = []
    at = start
    for k, nm in enumerate(notes):
        dur = last if (last is not None and k == len(notes) - 1) else step
        out.append({'at': at, 'dur': dur, 'kind': kind, 'f0': note(nm), 'vol': vol, 'release': min(release, dur / 2)})
        at += dur + gap
    return out


# Each sound: (length in seconds, parts). All well under 1.5 s (Spec 04 §17: under 2 s; the MP3 adds ~0.07 s).
def designs():
    d = {}
    # a call for attention: two horn-like double notes
    d['notify.permission'] = (0.62, seq(['E5', 'A5'], 0.12, 'square', 0.7, gap=0.03)
                              + seq(['E5', 'A5'], 0.12, 'square', 0.7, gap=0.03, start=0.32))
    # a question: a rising slide and a short high blip
    d['notify.question'] = (0.5, [{'at': 0.0, 'dur': 0.26, 'kind': 'triangle', 'f0': note('A4'), 'f1': note('E5'),
                                   'vol': 0.9},
                                  {'at': 0.32, 'dur': 0.1, 'kind': 'pulse', 'f0': note('A5'), 'vol': 0.5}])
    # done: a bright major arpeggio ending on the octave
    d['notify.done'] = (0.62, seq(['C5', 'E5', 'G5', 'C6'], 0.09, 'triangle', 0.95, last=0.3, release=0.2))
    # an error: two low falling buzzes with a little grit
    d['notify.error'] = (0.55, seq(['A3', 'E3'], 0.2, 'square', 0.6, gap=0.04, release=0.08)
                         + [{'at': 0.0, 'dur': 0.44, 'kind': 'noise', 'vol': 0.12, 'seed': 7, 'lp': 0.6}])
    d['ui.open'] = (0.12, [{'at': 0.0, 'dur': 0.1, 'kind': 'triangle', 'f0': note('C5'), 'f1': note('G5'), 'vol': 0.8}])
    d['ui.close'] = (0.12, [{'at': 0.0, 'dur': 0.1, 'kind': 'triangle', 'f0': note('G5'), 'f1': note('C5'), 'vol': 0.8}])
    d['ui.move'] = (0.05, [{'at': 0.0, 'dur': 0.035, 'kind': 'pulse', 'f0': note('A5'), 'vol': 0.35, 'release': 0.015}])
    d['ui.confirm'] = (0.16, seq(['E5', 'B5'], 0.06, 'pulse', 0.5, gap=0.01, release=0.02))
    d['ui.deny'] = (0.22, [{'at': 0.0, 'dur': 0.2, 'kind': 'square', 'f0': 140.0, 'f1': 110.0, 'vol': 0.55}])
    # a door: a creak (dark noise with a slow wobble) and a low thump
    d['door'] = (0.42, [{'at': 0.0, 'dur': 0.26, 'kind': 'noise', 'vol': 0.5, 'seed': 11, 'lp': 0.92, 'release': 0.08},
                        {'at': 0.02, 'dur': 0.22, 'kind': 'triangle', 'f0': 330.0, 'f1': 260.0, 'vol': 0.25},
                        {'at': 0.28, 'dur': 0.12, 'kind': 'triangle', 'f0': 90.0, 'f1': 60.0, 'vol': 0.9}])
    # travel: a whoosh (noise swelling in and out) under a rising slide
    d['travel'] = (0.8, [{'at': 0.0, 'dur': 0.78, 'kind': 'noise', 'vol': 0.45, 'seed': 23, 'lp': 0.85,
                          'attack': 0.3, 'release': 0.4},
                         {'at': 0.1, 'dur': 0.6, 'kind': 'triangle', 'f0': note('C4'), 'f1': note('C5'), 'vol': 0.35,
                          'attack': 0.1, 'release': 0.3}])
    # level up: a fast rising fanfare and a held top note
    d['levelup'] = (0.85, seq(['C5', 'E5', 'G5', 'C6', 'E6'], 0.07, 'square', 0.5, last=0.42, release=0.3))
    # send-off: a little march call
    d['dispatch'] = (0.42, seq(['G4', 'G4', 'C5'], 0.08, 'triangle', 0.9, gap=0.02, last=0.18, release=0.1))
    d['step'] = (0.06, [{'at': 0.0, 'dur': 0.045, 'kind': 'noise', 'vol': 0.4, 'seed': 5, 'lp': 0.7, 'release': 0.03}])
    return d


def tune(seconds):
    """A quiet test tune of `seconds` (E4 music test): a slow triangle melody over a soft bass, repeated."""
    melody = ['C5', 'E5', 'G5', 'E5', 'D5', 'F5', 'A5', 'F5']
    parts, at, k = [], 0.0, 0
    while at < seconds - 0.05:
        dur = min(0.25, seconds - at)
        parts.append({'at': at, 'dur': dur, 'kind': 'triangle', 'f0': note(melody[k % len(melody)]), 'vol': 0.35,
                      'release': min(0.08, dur / 2)})
        if k % 4 == 0:
            parts.append({'at': at, 'dur': min(1.0, seconds - at), 'kind': 'triangle',
                          'f0': note('C3' if k % 8 == 0 else 'G2'), 'vol': 0.3, 'release': 0.2})
        at += 0.25
        k += 1
    return seconds, parts


def to_pcm(samples):
    """16-bit little-endian PCM; the loudest sample at PEAK of full scale (normalized per sound)."""
    top = max((abs(v) for v in samples), default=0.0) or 1.0
    k = PEAK * 32767 / top
    return b''.join(struct.pack('<h', max(-32768, min(32767, int(round(v * k))))) for v in samples)


def write_wav(path, samples):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(to_pcm(samples))


def to_mp3(wav, mp3):
    """plan/facts/S2.md: mpv x.wav --o=x.mp3 --oac=libmp3lame (mono 44.1 kHz follow from the WAV)."""
    tmp = mp3 + '.part.mp3'
    r = subprocess.run(['mpv', '--no-config', '--really-quiet', wav, '--o=' + tmp, '--oac=libmp3lame'],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0 or not os.path.isfile(tmp):
        if os.path.exists(tmp):
            os.remove(tmp)
        raise RuntimeError('mpv konnte %s nicht nach MP3 wandeln: %s' % (wav, (r.stderr or r.stdout).strip()))
    os.replace(tmp, mp3)


def make(out_dir, wav_dir=None, keys=None):
    """Writes the WAV stage and the MP3 of every key (or of `keys`); returns {key: (wav path, mp3 path)}."""
    d = designs()
    keys = list(keys or KEYS)
    unknown = [k for k in keys if k not in d]
    if unknown:
        raise ValueError('unbekannte Ton-Schlüssel: %s' % ', '.join(unknown))
    os.makedirs(out_dir, exist_ok=True)
    tmp = None
    if wav_dir is None:
        tmp = wav_dir = tempfile.mkdtemp(prefix='mksfx-')
    os.makedirs(wav_dir, exist_ok=True)
    out = {}
    try:
        for key in keys:
            length, parts = d[key]
            stem = key.replace('.', '_')
            wav = os.path.join(wav_dir, stem + '.wav')
            write_wav(wav, render(parts, length))
            mp3 = os.path.join(out_dir, file_name(key))
            to_mp3(wav, mp3)
            out[key] = (wav, mp3)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
            out = {k: (None, v[1]) for k, v in out.items()}
    return out


def make_tune(seconds, path):
    """The test tune as WAV (path ends in .wav) or MP3."""
    length, parts = tune(float(seconds))
    samples = render(parts, length)
    if path.lower().endswith('.wav'):
        write_wav(path, samples)
        return path
    tmp = tempfile.mkdtemp(prefix='mksfx-')
    try:
        wav = os.path.join(tmp, 'tune.wav')
        write_wav(wav, samples)
        to_mp3(wav, path)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return path


def main(argv):
    args = list(argv)

    def opt(name, default=None):
        if name in args:
            i = args.index(name)
            if i + 1 >= len(args):
                raise SystemExit('mksfx: %s braucht einen Wert' % name)
            v = args[i + 1]
            del args[i:i + 2]
            return v
        return default

    if '-h' in args or '--help' in args:
        print(__doc__)
        return 0
    tone = opt('--tone')
    if tone is not None:
        path = opt('--file')
        if not path:
            raise SystemExit('mksfx: --tone braucht --file OUT.mp3')
        make_tune(float(tone), path)
        print(path)
        return 0
    out = opt('--out', OUT_DEFAULT)
    wav = opt('--wav')
    keys = opt('--keys')
    if args:
        raise SystemExit('mksfx: unbekannte Argumente: %s' % ' '.join(args))
    res = make(out, wav, keys.split(',') if keys else None)
    for key in res:
        print('%-18s %s' % (key, os.path.relpath(res[key][1], ROOT)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
