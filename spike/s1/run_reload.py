#!/usr/bin/env python3
"""Q14: hot reload hygiene. (1) copied mod folder: 50 saves of main.js in a row (0.2 s apart, then 50 more at
0.05 s), afterwards the running version, `herdr-app status` errors and RSS. (2) symlinked mod folder
(LINK=1 install.sh): does it load, does a save in the link target reload it, does a changed image update?
Restores the source files afterwards. Writes results/q14_reload.json.
"""
import json
import os
import re
import shutil
import subprocess
import time

import lab
import pixcmp

SRC = os.path.join(lab.HERE, 'mods', 's1reload')
DST = os.path.join(lab.HOME, 'mods', 's1reload')


def install(link):
    env = dict(lab.ENV, INST=lab.INST, LINK='1' if link else '0')
    subprocess.run([os.path.join(lab.HERE, 'install.sh'), 's1reload'], env=env, check=True, capture_output=True)


def ping():
    p = os.path.join(lab.HOME, 'data', 's1reload.json')
    before = os.path.getmtime(p) if os.path.exists(p) else 0
    lab.do('s1reload.ping')
    for _ in range(60):
        time.sleep(0.05)
        if os.path.exists(p) and os.path.getmtime(p) != before:
            time.sleep(0.05)
            return json.load(open(p))['version']
    return None


def set_version(path, v):
    s = open(path).read()
    s = re.sub(r'const VERSION = \d+;', f'const VERSION = {v};', s)
    with open(path, 'w') as f:
        f.write(s)


def saves(path, n, gap, start):
    for i in range(n):
        set_version(path, start + i)
        time.sleep(gap)
    return start + n - 1


def pic_colour():
    s = pixcmp.load(lab.shot('q14_pic.png'))
    c = s.px(int(32 * 1.25) + 20, int(32 * 1.25) + 20).hex()
    pixcmp._cache.clear()
    return c


def main():
    res = {'t': time.strftime('%Y-%m-%d %H:%M:%S')}
    orig_main = open(os.path.join(SRC, 'main.js')).read()
    orig_pic = open(os.path.join(SRC, 'pic.png'), 'rb').read()
    try:
        install(False)
        lab.do('layout.switch', {'name': 's1reload'})
        time.sleep(1.5)
        p = lab.pid()
        res['copy_start'] = {'version': ping(), 'rss': lab.rss_mb(p), 'errors': lab.status().get('errors')}
        last = saves(os.path.join(DST, 'main.js'), 50, 0.2, 1)
        time.sleep(2.0)
        res['copy_after_50_slow'] = {'expected': last, 'version': ping(), 'rss': lab.rss_mb(p), 'errors': lab.status().get('errors')}
        last = saves(os.path.join(DST, 'main.js'), 50, 0.05, 101)
        time.sleep(2.0)
        res['copy_after_50_fast'] = {'expected': last, 'version': ping(), 'rss': lab.rss_mb(p), 'errors': lab.status().get('errors')}
        last = saves(os.path.join(DST, 'main.js'), 200, 0.05, 201)
        time.sleep(2.0)
        res['copy_after_200_more'] = {'expected': last, 'version': ping(), 'rss': lab.rss_mb(p), 'errors': lab.status().get('errors')}
        # symlink
        install(True)
        time.sleep(2.0)
        res['link_is_symlink'] = os.path.islink(DST)
        res['link_start'] = {'version': ping(), 'pic': pic_colour(), 'errors': lab.status().get('errors')}
        set_version(os.path.join(SRC, 'main.js'), 1001)
        time.sleep(2.0)
        res['link_after_source_save'] = {'expected': 1001, 'version': ping(), 'errors': lab.status().get('errors')}
        subprocess.run(['magick', '-size', '64x64', 'xc:#00a0ff', f"PNG32:{os.path.join(SRC, 'pic.png')}"], check=True)
        time.sleep(2.0)
        res['link_after_pic_change'] = {'expected': '00a0ff', 'pic': pic_colour()}
    finally:
        with open(os.path.join(SRC, 'main.js'), 'w') as f:
            f.write(orig_main)
        with open(os.path.join(SRC, 'pic.png'), 'wb') as f:
            f.write(orig_pic)
        install(False)
        lab.do('layout.switch', {'name': 's1lab'})
        time.sleep(1.0)
    lab.save('q14_reload.json', res)
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()
