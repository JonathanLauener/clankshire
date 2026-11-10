"""camp: prop library "camp" of Herdr Castle (own art, top-down 3/4 view, 32 px tiles).

Interface of every prop library (Spec 01 section 11, contract in drafts/v2/BRIEF.md "Prop contract"):

    import lib
    lib.TILE                 tile edge in drawing pixels
    lib.PROPS                dict[str, px.Prop], names are lower_snake_case
    lib.Ground(w, h, seed)   ground painter in tile units: dirt_blob, dirt_road, stone_area, render() -> px.Img
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from terrain_ground import Ground  # noqa: E402,F401
from terrain_util import TILE  # noqa: E402,F401
import props as _small  # noqa: E402
import terrain as _large  # noqa: E402

PROPS = {}
PROPS.update(_large.PROPS)
PROPS.update(_small.PROPS)
