#!/usr/bin/env python3
"""figure_batch: the standard set for one figure from a character card, with the local generator.

    python3 tools/figure_batch.py <card.json> --out <dir> [--emotions a,b,c|none] [--poses] [--no-sprite]
                                  [--redo name,name] [--force]

Per figure (ComfyUI must run: tools/comfy.sh start):
  1. close-up, neutral       raw/closeup_neutral_<seed>.png   -> closeup/neutral.png
  2. chibi from the close-up raw/chibi_<seed>.png
  3. walk sheet from chibi   raw/sheet_<seed>.png              -> sheet.png (128x128, 32x32 cells)
  4. one close-up per emotion: an edit of the neutral one, then ONLY THE FACE is pasted into the neutral image
     (body, arms and outfit stay pixel-identical)              -> closeup/<emotion>.png
  5. pin-up poses (women, card "poses": true): distilled model like everything else (option 1)
                                                               -> closeup/pose_<name>.png
  6. overview                overview.png
Existing results are kept (resume); --redo regenerates the named images (e.g. curious,pose_over_shoulder),
--force everything. Every raw image has its parameter JSON next to it for CREDITS.md.

Card (JSON): {"id": "edda", "name": "Edda", "sex": "f",
  "closeup": "adult woman ..., outfit ...",           # who, body, outfit (always an adult)
  "keep": "green eyes, fair skin, long wavy dark red hair, ...",  # never changes: eyes, skin tone, hair, beard, marks
  "chibi": "long wavy dark red hair, green eyes, ...", # visible features for the small sprite (covered outfit)
  "sheet_hint": "...", "poses": true,                 # optional
  "from": "<raw close-up>", "outfit": "...",          # optional: neutral = outfit change of a GENERATED
                                                      # close-up (never of an edit: style turns soft)
  "seeds": {"closeup": 5000, "chibi": 6000, "sheet": 6100, "emotion": 7000}}  # optional
Viewing copies with hard edges: sheet@8x.png and closeup@2x/ (image viewers blur small pixel art when zooming).
"""
import argparse
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pixelize  # noqa: E402

# Style = round 2 (user, 2026-11-11: "der Styl war perfekt"): short prompts, distilled model for everything (option 1),
# every image at most ONE edit away from a generated original (an edit of an edit turns soft and painterly).
CLOSEUP_STYLE = ('detailed pixel art character portrait, waist-up, three-quarter view facing the viewer, '
                 'calm neutral expression, dramatic warm side light with soft rim light, dark background, '
                 'rich detailed shading in crisp clean pixel clusters, high detail, no dithering, no text, '
                 'tasteful fantasy pin-up, no nudity')
CHIBI_STYLE = ('Full body, standing, facing the viewer, head as big as the body, small simple body, modest outfit, '
               'no cleavage, big eyes with one white highlight pixel, dark coloured outline, three shades per colour, '
               'no shadow on the ground, plain solid magenta background')
EDIT = ('Change only the facial expression to {name}: {features}. Keep the same character with exactly the same {keep}, '
        'the same eye size and shape, the same pose and framing, the same outfit, the same lighting and the same pixel '
        'art style, dark background.')
POSE = ('Change only the pose: {features}. Keep exactly the same face, {keep}, the same outfit, the same framing, the '
        'same lighting and the same pixel art style, dark background, tasteful fantasy pin-up, no nudity.')
OUTFIT = ('Change only the outfit to {outfit}. Keep exactly the same face, {keep}, the same pose and framing, the same '
          'lighting and the same pixel art style, dark background, tasteful fantasy pin-up, no nudity.')

# name -> facial features: round 2, changed only where the user's review (export/Bewertung.md) named a cause
EMOTIONS = {
    'happy': 'warm smile, eyes slightly narrowed, relaxed eyebrows',
    'proud': 'chin raised, confident smile, eyes bright',                         # review: no "chest out" (arms)
    'thinking': 'eyes looking up to the side, one eyebrow raised, lips pressed together',   # review: no hand (3rd arm)
    'focused': 'narrowed concentrated eyes, eyebrows slightly lowered, lips firmly closed',
    'curious': 'interested eyes, head tilted slightly, small open smile',         # review: eyes too big
    'flustered': 'blush on the cheeks, both eyes glancing to the side, wavy embarrassed mouth, a small sweat drop',
    'worried': 'inner eyebrows raised, lips pressed together, uneasy eyes',       # review: odd lip
    'scared': 'eyebrows raised high and drawn together, mouth slightly open, tense look',   # review: eyes, skin colour
    'surprised': 'eyebrows high, mouth open in a small round shape',              # review: eyes too big
    'confused': 'one eyebrow raised and the other lowered, puzzled eyes, mouth pulled to one side',
    'sad': 'inner eyebrows raised, eyes looking down, corners of the mouth down',
    'annoyed': 'eyebrows pulled down, narrowed eyes, mouth a flat line',
    'tired': 'heavy half-closed eyelids, a small yawn, light shadows under the eyes, clean face',  # review: no bruises
    'determined': 'firm gaze straight ahead, eyebrows slightly lowered, jaw set',
    'laughing': 'laughing out loud with the mouth wide open, eyes squeezed shut with joy',
    'smug': 'one eyebrow raised, confident half smile, eyes half-lidded',
    'relieved': 'eyes closed, gentle exhaling smile, relaxed eyebrows',
    'excited': 'big open smile, eyebrows raised with joy, bright eyes',           # review: eyes too big
    'sleepy': 'eyes nearly closed, a big yawn',
    'shy': 'a very light blush, eyes looking down, small timid smile',            # review: blush too strong
    'crying': 'a single tear on one cheek, eyebrows drawn together, lips pressed together',  # review: too much
    'skeptical': 'one eyebrow raised high, eyes narrowed, mouth pulled to one side in doubt',
    'bored': 'half-lidded eyes looking at the viewer, flat unimpressed mouth',    # review: lazy eye, looked sad
    'dizzy': 'dazed unfocused eyes, wobbly smile, a slight even blush, smooth cheeks',   # review: cuts, folds, swirls
    'apologetic': 'eyebrows raised apologetically, awkward smile, looking at the viewer',  # review: eyes
    'flirty': 'biting the lower lip, looking directly at the viewer, blush on the cheeks, half-lidded eyes',
}
# men: narrow intense "hunter eyes", masculine expressions (review)
EMOTIONS_M = {
    'flirty': 'confident smirk, one eyebrow raised, intense direct gaze at the viewer, masculine face',
    'excited': 'eager grin, eyebrows raised, intense narrow eyes',
    'crying': 'jaw clenched, glistening eyes, a single tear, eyebrows drawn together, masculine restraint',
    'shy': 'awkward half smile, glancing down, masculine face',
}
MALE_EYES = 'narrow intense hunter eyes, masculine face'

# pin-up poses (card "poses": true or --poses), round 2 texts; over_shoulder after the review. Line agreed with the
# user: holding the bust over the clothes is fine; no squeezing or groping, no nipples, no nudity.
POSES = {
    'hand_on_hip': 'one hand on the hip, weight shifted to one leg, confident smile, looking at the viewer',
    'leaning_forward': 'leaning forward towards the viewer, both hands resting on the thighs, playful smile',
    'hair_flip': 'running one hand through the hair, head tilted, eyes half-closed, soft smile',
    'over_shoulder': 'rear three-quarter view, body turned away, looking back over the shoulder at the viewer, curvy '
                     'hips and round buttocks clearly shaped in tight thin bottoms, one hand pushing the cape or cloak '
                     'aside, teasing smile',
    'arms_under_bust': 'arms crossed under the bust, flirty smile, looking directly at the viewer',
    'holding_bust': 'both hands holding her bust over the top in a teasing pin-up pose, flirty smile, light blush, '
                    'looking directly at the viewer',
    'wink': 'winking at the viewer and blowing a kiss with one hand, the other arm relaxed at the side',
}


def run(args):
    """comfy_run with captured output -> path of the PNG it wrote."""
    out = subprocess.run([sys.executable, os.path.join(HERE, 'comfy_run.py')] + args, capture_output=True, text=True)
    if out.returncode:
        sys.exit(out.stderr or out.stdout)
    return out.stdout.strip().splitlines()[-1].split('  ')[0]


def existing(raw, name):
    hits = sorted(p for p in glob.glob(os.path.join(raw, name + '_*.png'))
                  if not p.endswith(('.preview.png', '_face.png')))
    return hits[0] if hits else None


def quiet(fn, argv):
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        fn(argv)


def magick(*args, capture=False):
    r = subprocess.run(['magick'] + list(args), capture_output=True, text=True, check=True)
    return r.stdout.strip() if capture else None


def face_box(raw, neutral):
    """Face region of a figure: where its emotion edits differ most from EACH OTHER (low resolution, upper 40 %).
    Re-rendering noise and systematic edit drift are the same in all edits and drop out. Cached in raw/face_box.json."""
    cache = os.path.join(raw, 'face_box.json')
    edits = [f for f in sorted(glob.glob(os.path.join(raw, 'closeup_*.png')))
             if 'neutral' not in f and not f.endswith('_face.png')]
    if os.path.exists(cache):
        box = json.load(open(cache))
        if box.get('n', 0) >= min(len(edits), 8):
            return box
    if len(edits) < 3:
        return None
    import statistics
    gw, gh = 128, 168
    imgs = [subprocess.run(['magick', f, '-filter', 'box', '-resize', '%dx%d!' % (gw, gh), '-colorspace', 'gray',
                            '-depth', '8', 'gray:-'], capture_output=True, check=True).stdout for f in edits]
    std = [statistics.pstdev(im[i] for im in imgs) for i in range(gw * gh)]
    best = (-1, 0, 0)
    for y in range(2, int(gh * 0.4)):
        for x in range(2, gw - 2):
            v = sum(std[(y + dy) * gw + x + dx] for dy in range(-2, 3) for dx in range(-2, 3))
            if v > best[0]:
                best = (v, x, y)
    w, h = (int(v) for v in magick('identify', '-format', '%w %h', neutral, capture=True).split())
    cx, cy = best[1] * w // gw, best[2] * h // gh
    bw, bh = int(w * 0.36), int(h * 0.27)
    box = {'x0': max(0, cx - bw // 2), 'y0': max(0, cy - bh // 2), 'x1': min(w, cx + bw // 2),
           'y1': min(h, cy + bh // 2), 'w': w, 'h': h, 'n': len(edits)}
    json.dump(box, open(cache, 'w'))
    return box


def facepaste(neutral, edit, box, out):
    """Paste the face region of `edit` into `neutral` through a soft oval mask: body, arms and outfit stay identical."""
    tmp = out + '.mask.png'
    b = box
    magick('-size', '%dx%d' % (b['w'], b['h']), 'xc:black', '-fill', 'white', '-draw', 'ellipse %d,%d %d,%d 0,360' % (
        (b['x0'] + b['x1']) // 2, (b['y0'] + b['y1']) // 2, (b['x1'] - b['x0']) // 2 - 8, (b['y1'] - b['y0']) // 2 - 8),
        '-blur', '0x10', tmp)
    magick(neutral, edit, tmp, '-composite', 'PNG24:' + out)
    os.remove(tmp)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('card')
    ap.add_argument('--out', required=True)
    ap.add_argument('--emotions', help='comma list or none (default: all %d)' % len(EMOTIONS))
    ap.add_argument('--poses', action='store_true', help='also the pin-up poses (same as card "poses": true)')
    ap.add_argument('--no-sprite', action='store_true', help='close-ups only (no chibi, no walk sheet)')
    ap.add_argument('--no-poses', action='store_true', help='skip the poses even if the card has them')
    ap.add_argument('--redo', default='', help='regenerate these images, e.g. curious,pose_over_shoulder,neutral')
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args(argv)
    with open(a.card, encoding='utf-8') as f:
        card = json.load(f)
    seeds = {'closeup': 5000, 'chibi': 6000, 'sheet': 6100, 'emotion': 7000}
    seeds.update(card.get('seeds', {}))
    male = card.get('sex') == 'm'
    redo = {r.strip() for r in a.redo.split(',') if r.strip()}
    base = os.path.join(a.out, card['id'])
    raw, cu, cu2 = (os.path.join(base, d) for d in ('raw', 'closeup', 'closeup@2x'))
    for d in (raw, cu, cu2):
        os.makedirs(d, exist_ok=True)

    def step(name, args, short=None):
        p = existing(raw, name)
        if p and (a.force or (short or name) in redo):
            for old in glob.glob(os.path.join(raw, name + '_*')):
                os.remove(old)
            p = None
        if p:
            return p
        p = run(['--out', raw, '--name', name] + args)
        print('  ' + os.path.relpath(p, a.out), flush=True)
        return p

    def fresh(out, src):
        return not a.force and os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(src)

    def closeup(src, name):
        out = os.path.join(cu, name + '.png')
        if fresh(out, src) and os.path.exists(os.path.join(cu2, name + '.png')):
            return
        quiet(pixelize.main, [src, out, '--block', '2', '--key', 'none', '--colors', '64'])
        magick(out, '-scale', '200%', 'PNG32:' + os.path.join(cu2, name + '.png'))

    print(card['id'] + ':', flush=True)
    keep = card.get('keep', 'eye colour, skin tone, hair and details') + (', ' + MALE_EYES if male else '')
    if card.get('from'):
        neutral = step('closeup_neutral', ['--seed', str(seeds['closeup']), '--size', '1024x1344', '--ref', card['from'],
                                           '--prompt', OUTFIT.format(outfit=card['outfit'], keep=keep)], 'neutral')
    else:
        neutral = step('closeup_neutral', ['--seed', str(seeds['closeup']), '--size', '1024x1344',
                                           '--prompt', card['closeup'] + ', ' + keep + ', ' + CLOSEUP_STYLE], 'neutral')
    if not a.no_sprite:
        chibi = step('chibi', ['--lora', 'sprite', '--size', '768x768', '--seed', str(seeds['chibi']), '--ref', neutral,
                               '--prompt', 'Turn the character in the image into a cute chibi pixel art sprite of the '
                               'same person: ' + card['chibi'] + ', ' + card.get('keep', '') + '. ' + card.get('chibi_style', CHIBI_STYLE)])
        hint = (card.get('sheet_hint', '') + ' The character has ' + card.get('keep', '') + '.').strip()
        sheet = step('sheet', ['--preset', 'sheet4', '--ref', chibi, '--seed', str(seeds['sheet']), '--prompt', hint])
        if not fresh(os.path.join(base, 'sheet@8x.png'), sheet):
            quiet(pixelize.main, [sheet, os.path.join(base, 'sheet.png'), '--block', '4', '--inset', '0.3',
                                  '--cell', '32x32', '--colors', '24', '--preview', '4'])
            magick(os.path.join(base, 'sheet.png'), '-scale', '800%', 'PNG32:' + os.path.join(base, 'sheet@8x.png'))
    closeup(neutral, 'neutral')
    names = [] if a.emotions == 'none' else a.emotions.split(',') if a.emotions else list(EMOTIONS)
    made = []
    for i, emo in enumerate(names):
        if emo not in EMOTIONS:
            sys.exit('unknown emotion %r (known: %s)' % (emo, ', '.join(EMOTIONS)))
        feats = EMOTIONS_M.get(emo, EMOTIONS[emo]) if male else EMOTIONS[emo]
        made.append((emo, step('closeup_' + emo, ['--seed', str(seeds['emotion'] + i), '--size', '1024x1344',
                                                  '--ref', neutral, '--prompt',
                                                  EDIT.format(name=emo, features=feats, keep=keep)], emo)))
    box = face_box(raw, neutral) if made else None
    for emo, p in made:
        face = p[:-4] + '_face.png'
        if not fresh(face, p):
            if box:
                facepaste(neutral, p, box, face)
            else:
                magick(p, 'PNG24:' + face)
        closeup(face, emo)
    poses = list(POSES) if (a.poses or card.get('poses')) and not a.no_poses else []
    for i, pose in enumerate(poses):
        p = step('pose_' + pose, ['--seed', str(seeds['emotion'] + 500 + i), '--size', '1024x1344', '--ref', neutral,
                                  '--prompt', POSE.format(features=POSES[pose], keep=keep)])
        closeup(p, 'pose_' + pose)
    tiles = [os.path.join(cu, n + '.png') for n in ['neutral'] + names + ['pose_' + q for q in poses]]
    rows = []
    for r in range(0, len(tiles), 9):
        rows += ['('] + tiles[r:r + 9] + ['-resize', '128x168', '+append', ')']
    head = [] if a.no_sprite else ['(', os.path.join(base, 'sheet.preview.png'), '-resize', '336x336', ')']
    subprocess.run(['magick'] + head + rows + ['-background', '#222', '-gravity', 'west', '-append',
                                                os.path.join(base, 'overview.png')], check=False)
    with open(os.path.join(base, 'card.json'), 'w', encoding='utf-8') as f:
        json.dump(card, f, indent=1, ensure_ascii=False)
    print('  done: %s (%s%d close-ups, %d poses)' % (base, '' if a.no_sprite else 'sheet + ', 1 + len(names),
                                                     len(poses)), flush=True)


if __name__ == '__main__':
    main()
