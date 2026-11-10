"""camp_lpc.grade: one shared colour grade for all cut art.

The LPC sheets are drawn in a fairly saturated daylight palette (the grass above all). The brief asks for muted,
slightly desaturated mid-tones, so every prop and the ground go through the same mild grade: saturation x0.82,
greens x0.62, lightness untouched. Shapes, shading steps and outlines of the artists' pixels stay as they are.
Set the environment variable CAMP_LPC_RAW=1 to get the untouched sheet colours.
"""
import colorsys
import os

RAW = os.environ.get('CAMP_LPC_RAW') == '1'
SAT, SAT_GREEN = 0.82, 0.62
GREEN_HUES = (0.20, 0.47)          # hue window (0..1) treated as foliage
_cache = {}


def _one(c):
    r, g, b, a = c
    if a == 0:
        return c
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    k = SAT_GREEN if GREEN_HUES[0] < h < GREEN_HUES[1] else SAT
    r, g, b = colorsys.hls_to_rgb(h, l, s * k)
    return (round(r * 255), round(g * 255), round(b * 255), a)


def mute(img):
    """Grade an image in place and return it (no-op when CAMP_LPC_RAW=1)."""
    if RAW:
        return img
    out = []
    for c in img.p:
        v = _cache.get(c)
        if v is None:
            v = _cache[c] = _one(c)
        out.append(v)
    img.p = out
    return img
