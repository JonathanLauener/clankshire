"""cli: paths and helpers shared by the sub commands."""
import os

from clankshirelib import ROOT


def content_dir():
    return os.path.join(ROOT, 'content')


def build_dir():
    return os.path.join(ROOT, 'build')


def parse_scales(s):
    try:
        v = tuple(int(x) for x in s.split(',') if x.strip())
    except ValueError:
        raise SystemExit('--scales: erwartet ganze Zahlen, durch Komma getrennt (zum Beispiel 2,3)')
    if not v or any(n < 1 or n > 8 for n in v):
        raise SystemExit('--scales: jede Stufe muss zwischen 1 und 8 liegen')
    return v
