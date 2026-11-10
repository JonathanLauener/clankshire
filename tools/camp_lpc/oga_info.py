#!/usr/bin/env python3
"""Print title, author(s), licence(s) and file links of saved OpenGameArt content pages (plain text parsing only)."""
import html, re, sys

for path in sys.argv[1:]:
    s = open(path, encoding='utf-8', errors='replace').read()
    title = re.search(r'<title>(.*?)</title>', s, re.S)
    print('==', path)
    print('title  :', html.unescape(title.group(1).strip()) if title else '?')
    m = re.search(r'class="field field-name-author-submitter.*?</div>\s*</div>', s, re.S)
    auth = re.findall(r'<span class=.username.>.*?<a href="/users/[^"]+"[^>]*>(.*?)</a>', s, re.S)
    print('authors:', sorted(set(html.unescape(a) for a in auth))[:6])
    lic = re.findall(r"class='license-name'>(.*?)<", s) or re.findall(r'class="license-name">(.*?)<', s)
    print('licence:', lic)
    files = re.findall(r'href="(https?://opengameart\.org/sites/default/files/[^"]+)"', s)
    seen = []
    for f in files:
        if f not in seen and not re.search(r'/(styles|oga-textures|css|js)/', f):
            seen.append(f)
    for f in seen:
        print('  file :', f)
