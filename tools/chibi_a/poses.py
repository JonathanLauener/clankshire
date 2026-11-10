"""Animations as data: for every (anim, view) a list of frame poses.

A pose is a dict; every key is optional:
    legs   name of the leg map                              default 'stand'
    body   (dx, dy) shift of torso + arms + head            default (0, 0)
    head   (dx, dy) extra shift of the head
    armL / armR   (map name, dx, dy) down / up views (viewer's left / right)
    near / far    (map name, dx, dy) side view
    face   expression name
    item   (item name, dx, dy)
    lift   whole figure moved up by this many pixels (jump)
"""

ANIMS = {'idle': 2, 'walk': 4, 'hammer': 4, 'read': 2, 'sit': 1, 'jump': 4, 'cheer': 2, 'wonder': 2}

POSES = {
    ('idle', 'down'): [
        {},
        {'body': (0, 1)},
    ],
    ('idle', 'side'): [
        {},
        {'body': (0, 1)},
    ],
    ('walk', 'side'): [
        {'legs': 'stride', 'body': (0, 1), 'near': ('back', 0, 0), 'far': ('fwd', 0, 0)},
        {'legs': 'pass', 'near': ('hang', 0, 0)},
        {'legs': 'stride', 'swap': True, 'body': (0, 1), 'near': ('fwd', 0, 0), 'far': ('back', 0, 0)},
        {'legs': 'pass', 'swap': True, 'near': ('hang', 0, 0)},
    ],
}


def pose(anim, view, frame):
    """-> (pose dict, view actually drawn). Falls back to the down view / idle if a pose is missing."""
    for key in ((anim, view), (anim, 'down'), ('idle', view)):
        if key in POSES:
            frames = POSES[key]
            return frames[frame % len(frames)], key[1]
    raise KeyError((anim, view))
