#!/usr/bin/env python3
"""comfy_run: generate images with the local ComfyUI (FLUX.2 klein 4B) and keep every parameter for CREDITS.md.

Only the Python standard library. ComfyUI must be running (tools/comfy.sh start). Builds the workflow itself,
so no workflow files are needed:

    # text to image (distilled model, 4 steps), single sprite LoRA
    python3 tools/comfy_run.py --out W --name edda --lora sprite \
        --prompt "pixel art sprite, chibi mercenary captain, short dark hair, red cape, standing, facing the viewer, \
plain magenta background"
    # edit / keep a character consistent: reference image(s) + instruction
    python3 tools/comfy_run.py --out W --name edda_left --ref W/edda_123.png --prompt "the same character facing left"
    # 4x4 walk sheet from one approved figure (base model + sheet LoRA, prompt built in)
    python3 tools/comfy_run.py --out W --name edda_sheet --preset sheet4 --ref W/edda_ok.png

Writes <out>/<name>_<seed>.png and <name>_<seed>.json (model files, LoRAs, prompt, seed, steps, cfg, size, refs).
Missing required node inputs are filled from the server's /object_info defaults.
"""
import argparse
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

MODELS = {
    'distilled': {'unet': 'flux-2-klein-4b-fp8.safetensors', 'steps': 4, 'cfg': 1.0},
    'base': {'unet': 'flux-2-klein-base-4b-fp8.safetensors', 'steps': 20, 'cfg': 5.0},
}
TEXT_ENCODER = 'qwen_3_4b.safetensors'
VAE = 'flux2-vae.safetensors'
LORAS = {
    # alias: (file in ComfyUI/models/loras, default strength, source, licence)
    'sprite': ('pixel-art-sprite_flux2-klein-4b.safetensors', 1.0,
               'https://huggingface.co/Limbicnation/pixel-art-lora', 'Apache-2.0'),
    'sheet4': ('pixel-4walk-small_flux2-klein-base-4b.safetensors', 1.0,
               'https://huggingface.co/svntax-dev/pixel_spritesheet_4walk_small_lora_v1', 'Apache-2.0'),
}
PRESETS = {
    # 4x4 grid, 128x128 drawing pixels at 512x512 (32x32 cells): rows down, left, right, up;
    # columns 0-2 walk, column 3 extra (arms raised, jump left, jump right, lying).
    'sheet4': {
        'model': 'base', 'lora': ['sheet4'], 'size': (512, 512), 'ref_mp': 1.0,
        'prompt': ('Create a pixel art spritesheet of the character in the image. The spritesheet is a 4 by 4 grid of '
                   'four rows of frames - first row is 3 walking frames facing down and 1 frame both arms raised, '
                   'second row is 3 walking frames facing left and 1 frame jumping left, third row is 3 walking frames '
                   'facing right and 1 frame jumping right, fourth row is 3 walking frames back view facing up and 1 '
                   'frame lying on floor.'),
    },
}


class Comfy:
    def __init__(self, host):
        self.base = 'http://' + host
        self.info = {}

    def get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=60) as r:
            return r.read()

    def post_json(self, path, obj):
        req = urllib.request.Request(self.base + path, data=json.dumps(obj).encode(),
                                     headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            sys.exit('ComfyUI refused the workflow (%d):\n%s' % (e.code, e.read().decode(errors='replace')[:3000]))

    def upload(self, path):
        boundary = uuid.uuid4().hex
        name = 'clankshire_' + uuid.uuid4().hex[:8] + '_' + os.path.basename(path)
        with open(path, 'rb') as f:
            data = f.read()
        body = (('--%s\r\nContent-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n'
                 '--%s\r\nContent-Disposition: form-data; name="image"; filename="%s"\r\n'
                 'Content-Type: image/png\r\n\r\n') % (boundary, boundary, name)).encode() + data + \
            ('\r\n--%s--\r\n' % boundary).encode()
        req = urllib.request.Request(self.base + '/upload/image', data=body,
                                     headers={'Content-Type': 'multipart/form-data; boundary=' + boundary})
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())['name']

    def spec(self, cls):
        if cls not in self.info:
            self.info[cls] = json.loads(self.get('/object_info/' + urllib.parse.quote(cls)))[cls]
        return self.info[cls]

    def fill_defaults(self, graph):
        for node in graph.values():
            req = self.spec(node['class_type'])['input'].get('required', {})
            for k, v in req.items():
                if k in node['inputs']:
                    continue
                opts = v[1] if len(v) > 1 and isinstance(v[1], dict) else {}
                if 'default' in opts:
                    node['inputs'][k] = opts['default']
                elif isinstance(v[0], list) and v[0]:
                    node['inputs'][k] = v[0][0]
        return graph


def build(a, ref_names):
    g, n = {}, [0]

    def node(cls, **inputs):
        n[0] += 1
        g[str(n[0])] = {'class_type': cls, 'inputs': inputs}
        return str(n[0])

    m = MODELS[a.model]
    model = [node('UNETLoader', unet_name=m['unet'], weight_dtype='default'), 0]
    clip = [node('CLIPLoader', clip_name=TEXT_ENCODER, type='flux2', device='default'), 0]
    vae = [node('VAELoader', vae_name=VAE), 0]
    for name, strength in a.loras:
        model = [node('LoraLoaderModelOnly', model=model, lora_name=name, strength_model=strength), 0]
    pos = [node('CLIPTextEncode', text=a.prompt, clip=clip), 0]
    neg = [node('CLIPTextEncode', text=a.negative, clip=clip), 0]
    for ref in ref_names:
        img = [node('LoadImage', image=ref), 0]
        img = [node('ImageScaleToTotalPixels', image=img, upscale_method='nearest-exact', megapixels=a.ref_mp), 0]
        lat = [node('VAEEncode', pixels=img, vae=vae), 0]
        pos = [node('ReferenceLatent', conditioning=pos, latent=lat), 0]
        neg = [node('ReferenceLatent', conditioning=neg, latent=lat), 0]
    w, h = a.size
    latent = [node('EmptyFlux2LatentImage', width=w, height=h, batch_size=1), 0]
    sigmas = [node('Flux2Scheduler', steps=a.steps, width=w, height=h), 0]
    sampler = [node('KSamplerSelect', sampler_name='euler'), 0]
    noise = [node('RandomNoise', noise_seed=a.seed), 0]
    guider = [node('CFGGuider', model=model, positive=pos, negative=neg, cfg=a.cfg), 0]
    out = [node('SamplerCustomAdvanced', noise=noise, guider=guider, sampler=sampler, sigmas=sigmas,
                latent_image=latent), 0]
    image = [node('VAEDecode', samples=out, vae=vae), 0]
    node('SaveImage', images=image, filename_prefix='clankshire/' + a.name)
    return g


def parse_size(s):
    w, h = s.lower().split('x')
    w, h = int(w), int(h)
    if w % 16 or h % 16:
        raise argparse.ArgumentTypeError('width and height must be multiples of 16')
    return w, h


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True, help='folder for the PNG and the parameter JSON (not content/)')
    ap.add_argument('--name', required=True, help='file name prefix')
    ap.add_argument('--preset', choices=sorted(PRESETS), help='fixed model, LoRA, size and prompt (prompt can be extended)')
    ap.add_argument('--prompt', default='', help='what to draw; with --preset appended to the built-in prompt')
    ap.add_argument('--prompt-file', help='read the prompt from a file')
    ap.add_argument('--negative', default='', help='negative prompt (only has an effect with cfg > 1, e.g. --model base)')
    ap.add_argument('--model', choices=sorted(MODELS), help='distilled (fast, 4 steps) or base (20 steps, needed by sheet4)')
    ap.add_argument('--lora', action='append', default=None,
                    help='alias (%s) or file in models/loras, optional :strength; repeatable' % ', '.join(sorted(LORAS)))
    ap.add_argument('--ref', action='append', default=[], help='reference image (edit mode); repeatable')
    ap.add_argument('--ref-mp', type=float, default=None, help='reference images are scaled to this many megapixels (1.0)')
    ap.add_argument('--size', type=parse_size, default=None, help='output WxH, multiples of 16 (1024x1024)')
    ap.add_argument('--steps', type=int)
    ap.add_argument('--cfg', type=float)
    ap.add_argument('--seed', type=int, help='first seed (random if missing)')
    ap.add_argument('--count', type=int, default=1, help='number of images, seeds seed, seed+1, ...')
    ap.add_argument('--host', default=os.environ.get('COMFY_HOST', '127.0.0.1:8188'))
    ap.add_argument('--timeout', type=int, default=900, help='seconds per image')
    a = ap.parse_args(argv)

    p = PRESETS.get(a.preset, {})
    if a.prompt_file:
        with open(a.prompt_file, encoding='utf-8') as f:
            a.prompt = f.read().strip()
    a.prompt = (p['prompt'] + (' ' + a.prompt if a.prompt else '')) if p else a.prompt
    if not a.prompt:
        ap.error('--prompt is required')
    a.model = a.model or p.get('model', 'distilled')
    a.size = a.size or p.get('size', (1024, 1024))
    a.ref_mp = a.ref_mp or p.get('ref_mp', 1.0)
    a.steps = a.steps or MODELS[a.model]['steps']
    a.cfg = a.cfg if a.cfg is not None else MODELS[a.model]['cfg']
    a.loras, lora_meta = [], []
    for spec in (a.lora if a.lora is not None else p.get('lora', [])):
        name, _, strength = spec.partition(':')
        file, default, src, lic = LORAS.get(name, (name, 1.0, 'local file', 'see source'))
        a.loras.append((file, float(strength) if strength else default))
        lora_meta.append({'file': file, 'strength': a.loras[-1][1], 'source': src, 'licence': lic})

    c = Comfy(a.host)
    try:
        stats = json.loads(c.get('/system_stats'))
    except (urllib.error.URLError, OSError) as e:
        sys.exit('ComfyUI is not reachable at %s (%s). Start it: tools/comfy.sh start' % (a.host, e))
    os.makedirs(a.out, exist_ok=True)
    ref_names = [c.upload(r) for r in a.ref]
    seed0 = a.seed if a.seed is not None else random.randrange(1, 2 ** 48)
    for i in range(a.count):
        a.seed = seed0 + i
        graph = c.fill_defaults(build(a, ref_names))
        pid = c.post_json('/prompt', {'prompt': graph, 'client_id': 'clankshire'})['prompt_id']
        t0 = time.time()
        while True:
            hist = json.loads(c.get('/history/' + pid)).get(pid)
            if hist and (hist.get('outputs') or hist.get('status', {}).get('completed') is not None):
                break
            if time.time() - t0 > a.timeout:
                sys.exit('timeout after %d s (prompt %s)' % (a.timeout, pid))
            time.sleep(1)
        status = hist.get('status', {})
        if status.get('status_str') == 'error':
            msgs = [m for m in status.get('messages', []) if m[0] == 'execution_error']
            sys.exit('generation failed: %s' % json.dumps(msgs)[:3000])
        images = [im for o in hist['outputs'].values() for im in o.get('images', [])]
        for k, im in enumerate(images):
            q = urllib.parse.urlencode({'filename': im['filename'], 'subfolder': im['subfolder'], 'type': im['type']})
            base = os.path.join(a.out, '%s_%d%s' % (a.name, a.seed, '' if k == 0 else '_%d' % k))
            with open(base + '.png', 'wb') as f:
                f.write(c.get('/view?' + q))
            meta = {
                'tool': 'ComfyUI %s (local)' % stats.get('system', {}).get('comfyui_version', '?'),
                'model': {'file': MODELS[a.model]['unet'], 'name': 'FLUX.2 klein 4B (%s)' % a.model,
                          'source': 'https://huggingface.co/black-forest-labs', 'licence': 'Apache-2.0'},
                'text_encoder': TEXT_ENCODER, 'vae': VAE, 'loras': lora_meta,
                'prompt': a.prompt, 'negative': a.negative, 'seed': a.seed, 'steps': a.steps, 'cfg': a.cfg,
                'size': list(a.size), 'refs': a.ref, 'ref_mp': a.ref_mp, 'preset': a.preset,
                'seconds': round(time.time() - t0, 1),
            }
            with open(base + '.json', 'w', encoding='utf-8') as f:
                json.dump(meta, f, indent=1, ensure_ascii=False)
            print('%s.png  (seed %d, %.0f s)' % (base, a.seed, meta['seconds']))


if __name__ == '__main__':
    main()
