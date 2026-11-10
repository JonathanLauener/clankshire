// px.js: tiny pixel-sprite renderer + fake terminal content for the v0 concept drafts.
// <div data-sp="merc:4" data-pal='{"c":"#c8161d"}' data-flip></div> -> crisp canvas sprite.
const PAL = {
  k: '#07070a', K: '#1c1820', s: '#5d6478', S: '#a2b0ce', B: '#eef2f9', b: '#ddd5d2',
  c: '#7a1216', C: '#4a080c', r: '#c8161d', R: '#e5383b', y: '#ffd27a', o: '#ff8a3d',
  w: '#4a2e1a', W: '#7a5030', f: '#d9a58a', p: '#c9ad7c', P: '#8a7650', h: '#e8e0c8',
  g: '#2a3328', G: '#46523f', v: '#8d7f9c', i: '#2a1a10',
};
const SPR = {
  merc: [
    '....kkkk....',
    '...kSSSSk...',
    '..kSSSSSSk..',
    '..kSkkkkSk..',
    '..kSSSSSSk..',
    '...kkSSkk...',
    '..kckSSkck..',
    '.kcckSSkcckB',
    '.kcksSSskckB',
    '.kc.kSSk.ckB',
    '.kc.kssk.ckB',
    '..c.kwwk.ckk',
    '....kssk....',
    '....k..k....',
    '...kk..kk...',
  ],
  sit: [
    '............',
    '...kkkk.....',
    '..kSSSSk....',
    '..kSkkSSk...',
    '..kSSSSSk...',
    '...kkSSk....',
    '..kcSSSSk...',
    '.kccSSSSSk..',
    '.kccSSSSSk..',
    '.kccksskkkkk',
    '..kkssssssk.',
    '...kwwwwwwk.',
    '....kk...kk.',
  ],
  fight: [
    '.........B..',
    '........Bk..',
    '.......Bk...',
    '....kkBk....',
    '...kSSkk....',
    '..kSkkkSk...',
    '..kSSSSSk...',
    '...kkSSkk...',
    '..kckSSSk...',
    '.kcckSSk....',
    '.kccksssk...',
    '.kc.kSSSk...',
    '....kssk....',
    '...k....k...',
    '..kk....kk..',
  ],
  banner: [
    'kkkkkkkk....',
    'krrrrrrk....',
    'krrBBrrk....',
    'krBrrBrk....',
    'krrrrrrk....',
    'kkkkkkkk....',
    'k...kkkk....',
    'k..kSSSSk...',
    'k..kSkkSk...',
    'k..kSSSSk...',
    'k...kSSk....',
    'kkkcSSSSck..',
    'k.kcSSSSck..',
    'k..cssssc...',
    'k...kssk....',
    'k...k..k....',
    'k..kk..kk...',
  ],
  bubble: [
    '.kkkkkk.',
    'kbbbbbbk',
    'kbbrrbbk',
    'kbbrrbbk',
    'kbbrrbbk',
    'kbbbbbbk',
    'kbbrrbbk',
    '.kkkkkk.',
    '..kk....',
    '..k.....',
  ],
  fire: [
    '.....y......',
    '....yoy.....',
    '...yooy.y...',
    '..yoorroyy..',
    '..orrrrroo..',
    '.WorrrrrroW.',
    'WWkWWkWWkWW.',
  ],
  tent: [
    '........k........',
    '.......kpk.......',
    '......kpPpk......',
    '.....kpPPPpk.....',
    '....kpPPPPPpk....',
    '...kpPPkkkPPpk...',
    '..kpPPPkyykPPpk..',
    '.kpPPPPkyyykPPpk.',
    'kkkkkkkkkkkkkkkkk',
  ],
  hawk: [
    'k..........k',
    'kk........kk',
    '.kkk....kkk.',
    '..kkkkkkkk..',
    '....kkkk....',
    '.....kk.....',
  ],
  tower: [
    'k.k.k.k',
    'kkkkkkk',
    '.kSSSk.',
    '.kSySk.',
    '.kSSSk.',
    '.kSSSk.',
    'kkkkkkk',
  ],
  piece: [
    '..kk..',
    '.kSSk.',
    '.kSSk.',
    '..kk..',
    '.kSSk.',
    'kSSSSk',
    'kkkkkk',
  ],
  flagpiece: [
    '.krrr.',
    '.krr..',
    '.k....',
    '.kkk..',
    'kSSSk.',
    'kSSSk.',
    'kkkkk.',
  ],
  candle: [
    '..y..',
    '.yoy.',
    '.yry.',
    '..k..',
    '.hhh.',
    '.hhh.',
    '.hhh.',
    '.hhh.',
    'kkkkk',
  ],
  portrait: [
    '....kkkkkkkk....',
    '...kSSSSSSSSk...',
    '..kSSSSSSSSSSk..',
    '..kSSSSkkSSSSk..',
    '.kSSSSSkkSSSSSk.',
    '.kSSSSSkkSSSSSk.',
    '.kkkkkkkkkkkkkk.',
    '.kSkkkkkkkkkkSk.',
    '.kSSSSSkkSSSSSk.',
    '.kSSSSSSSSSSSSk.',
    '..kSSSSSSSSSSk..',
    '...kSSSSSSSSk...',
    '..kcckSSSSkcck..',
    '.kccccckkccccck.',
    'kcccccccccccccck',
    'kkkkkkkkkkkkkkkk',
  ],
  portrait2: [
    '....kkkkkkkk....',
    '...khhhhhhhhk...',
    '..khhhhhhhhhhk..',
    '..khhkkkkkkhhk..',
    '.khhkffffffkhhk.',
    '.khkffkffkffkhk.',
    '.khkffffffffkhk.',
    '.khkfffkkfffkhk.',
    '.khhkffffffkhhk.',
    '.khhhkkffkkhhhk.',
    '.khhhhkffkhhhhk.',
    '.khhhkbbbbkhhhk.',
    '..kkkbbbbbbkkk..',
    '.kbbbbbkkbbbbbk.',
    'kbbbbbbbbbbbbbbk',
    'kkkkkkkkkkkkkkkk',
  ],
};

function sprite(name, scale = 4, over = {}) {
  const rows = SPR[name];
  const w = Math.max(...rows.map((r) => r.length)), h = rows.length;
  const cv = document.createElement('canvas');
  cv.width = w * scale; cv.height = h * scale;
  const x = cv.getContext('2d');
  rows.forEach((row, j) => [...row].forEach((ch, i) => {
    if (ch === '.' || ch === ' ') return;
    x.fillStyle = over[ch] || PAL[ch];
    x.fillRect(i * scale, j * scale, scale, scale);
  }));
  return cv;
}

document.querySelectorAll('[data-sp]').forEach((el) => {
  const [name, sc] = el.dataset.sp.split(':');
  const over = el.dataset.pal ? JSON.parse(el.dataset.pal) : {};
  const cv = sprite(name, +sc || 4, over);
  if ('flip' in el.dataset) cv.style.transform = 'scaleX(-1)';
  el.appendChild(cv);
});

// deterministic star field: <div data-stars="120"></div>
function rng(seed) { return () => (seed = (seed * 16807) % 2147483647) / 2147483647; }
document.querySelectorAll('[data-stars]').forEach((el, n) => {
  const r = rng(1234 + n * 77), count = +el.dataset.stars;
  for (let i = 0; i < count; i++) {
    const s = document.createElement('i');
    const big = r() > 0.88;
    s.style.cssText = `position:absolute;left:${(r() * 100).toFixed(2)}%;top:${(r() * 100).toFixed(2)}%;` +
      `width:${big ? 4 : 2}px;height:${big ? 4 : 2}px;background:${r() > 0.8 ? '#e8b9c0' : '#c9d2e6'};opacity:${(0.35 + r() * 0.6).toFixed(2)}`;
    el.appendChild(s);
  }
});

const TERMS = {
  work: `<span class="t-acc">✻</span> <span class="t-b">Claude Code</span>  <span class="t-dim">~/code/api · opus</span>

<span class="t-prompt">❯</span> fix the flaky session test, then run the auth suite

<span class="t-ok">●</span> Read(<span class="t-b">src/auth/session.rs</span>)
  <span class="t-dim">⎿  Read 182 lines</span>

<span class="t-ok">●</span> Update(<span class="t-b">src/auth/session.rs</span>)
  <span class="t-dim">⎿  Updated with 4 additions and 2 removals</span>
      <span class="t-dim">41</span> <span class="t-del">-    let ttl = Duration::from_secs(30);</span>
      <span class="t-dim">41</span> <span class="t-add">+    let ttl = clock.session_ttl();</span>
      <span class="t-dim">42</span> <span class="t-add">+    let now = clock.now();</span>

<span class="t-ok">●</span> Bash(<span class="t-b">cargo test auth::</span>)
  <span class="t-dim">⎿  running 24 tests</span>
     <span class="t-dim">test auth::session::refresh ...</span> <span class="t-ok">ok</span>
     <span class="t-dim">test auth::session::expiry ...</span> <span class="t-ok">ok</span>
     <span class="t-dim">test auth::session::rotate ...</span> <span class="t-ok">ok</span>

<span class="t-ember">✶ Forging…</span> <span class="t-dim">(esc to interrupt · 41s · ↓ 2.1k tokens)</span>`,
  blocked: `<span class="t-acc">✻</span> <span class="t-b">Claude Code</span>  <span class="t-dim">~/code/web · opus</span>

<span class="t-prompt">❯</span> clean rebuild and deploy the preview

<span class="t-ok">●</span> Bash(<span class="t-b">rm -rf ./dist &amp;&amp; pnpm build</span>)
<span class="ask"><span class="t-b">Bash command</span>
  rm -rf ./dist &amp;&amp; pnpm build
  <span class="t-dim">Clean the dist folder and rebuild</span>

Do you want to proceed?
<span class="t-acc">❯ 1. Yes</span>
  2. Yes, and don't ask again for rm -rf
  3. No, and tell Claude what to do differently</span>`,
  shell: `<span class="t-path">~/code/infra</span> <span class="t-vio">on  main</span>
<span class="t-prompt">❯</span> hc ls
<span class="t-dim">ADDR  NAME   STATE  STATUS   APP</span>
t3    api    live   <span class="t-gold">working</span>  claude-code
t7    web    live   <span class="t-acc">blocked</span>  claude-code
t9    docs   live   <span class="t-ok">done</span>     claude-code
t12   infra  live   idle     zsh

<span class="t-path">~/code/infra</span> <span class="t-vio">on  main</span>
<span class="t-prompt">❯</span> <span style="background:#ddd5d2"> </span>`,
  done: `<span class="t-acc">✻</span> <span class="t-b">Claude Code</span>  <span class="t-dim">~/code/docs · opus</span>

<span class="t-prompt">❯</span> write the eclipse section of the guide

<span class="t-ok">●</span> Write(<span class="t-b">docs/eclipse.md</span>)
  <span class="t-dim">⎿  Wrote 96 lines</span>

<span class="t-ok">●</span> The section is in place: lore hook, the two states,
  and the lock screen. Linked from the index.

<span class="t-ok">✓ Fertig</span> <span class="t-dim">in 3m 12s</span>`,
};
document.querySelectorAll('[data-term]').forEach((el) => { el.innerHTML = TERMS[el.dataset.term]; });
