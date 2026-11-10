// figures.js: the two figure styles for the v1 drafts.
//   A "gross": 64px LPC-style figures composed by tools/lpc_compose.py (assets/lpc/chars/<id>/<anim>.png)
//   B "chibi": 16x24 figures generated here from a small spec
// All characters are original designs (camp cast + two "from a photo" examples).

const DIR = { up: 0, left: 1, down: 2, right: 3 };

// ---------- A: composed sheets ----------
const LPC_ANIMS = ['walk', 'slash', 'sit', 'jump', 'spellcast', 'idle', 'emote'];
const LPC = {};
function loadLpc(ids) {
  return Promise.all(ids.flatMap((id) => LPC_ANIMS.map((a) => new Promise((res) => {
    const im = new Image();
    im.onload = () => { (LPC[id] ||= {})[a] = im; res(); };
    im.onerror = () => res();
    im.src = `../../../assets/lpc/chars/${id}/${a}.png`;
  }))));
}
const LPC_POSE = { stand: ['walk', 0], walk: ['walk', 3], work: ['slash', 3], sit: ['sit', 0], jump: ['jump', 2], cheer: ['spellcast', 3] };
// feet at (fx, fy) in art pixels
function drawLpc(ctx, id, pose, dir, fx, fy) {
  const [anim, col] = LPC_POSE[pose];
  const im = LPC[id]?.[anim];
  if (im) ctx.drawImage(im, col * 64, DIR[dir] * 64, 64, 64, Math.round(fx - 32), Math.round(fy - 62), 64, 64);
}

// ---------- B: generated chibi ----------
const CHIBI = {
  edda:   { skin: '#c08a5a', hair: '#4a2a1a', style: 'ponytail', top: '#8a909c', armor: true, cape: '#b0171c', legs: '#8a909c', boots: '#5d6370' },
  bruno:  { skin: '#a9683c', hair: '#1c1a1f', style: 'bald', beard: '#1c1a1f', top: '#6b4226', legs: '#3a3a40', boots: '#5a3a22' },
  mira:   { skin: '#f1c9a5', hair: '#c8401e', style: 'spiky', top: '#2f5d33', cape: '#3d7a3a', legs: '#6b4a2e', boots: '#8a5a2e' },
  anselm: { skin: '#f1c9a5', hair: '#9a9a9a', style: 'bald', beard: '#9a9a9a', glasses: true, top: '#6a3d9a', cape: '#27356b', legs: '#3a3a40', boots: '#1f1f24' },
  till:   { skin: '#e0a877', hair: '#e8c45a', style: 'parted', top: '#c9a96a', legs: '#6b4a2e', boots: '#5a3a22' },
  du:     { skin: '#f1c9a5', hair: '#7a4a26', style: 'short', top: '#a9d3f0', legs: '#2c3a66', boots: '#33343c' },
  vater:  { skin: '#f1c9a5', hair: '#8f8f8f', style: 'short', stache: '#8f8f8f', glasses: true, top: '#3a66c8', legs: '#8a8a8a', boots: '#5a3a22' },
  bruder: { skin: '#f1c9a5', hair: '#4a2a1a', style: 'spiky', stubble: true, top: '#c8262c', legs: '#2c3a66', boots: '#33343c' },
};
function shade(hex, f = 0.72) {
  const n = parseInt(hex.slice(1), 16);
  const c = (s) => Math.round(((n >> s) & 255) * f).toString(16).padStart(2, '0');
  return '#' + c(16) + c(8) + c(0);
}
const chibiCache = {};
// -> 18x27 canvas, feet bottom at row 25, centre x = 9
function chibi(id, pose = 'stand', dir = 'down') {
  const key = id + pose + dir;
  if (chibiCache[key]) return chibiCache[key];
  const s = CHIBI[id];
  const c = document.createElement('canvas'); c.width = 18; c.height = 27;
  const x = c.getContext('2d');
  const P = (col, X, Y, W = 1, H = 1) => { x.fillStyle = col; x.fillRect(X + 1, Y + 1, W, H); };
  const arms = pose === 'work' ? 'work' : (pose === 'jump' || pose === 'cheer') ? 'up' : 'down';
  if (s.cape) { P(s.cape, 2, 11, 12, 9); P(shade(s.cape), 2, 18, 12, 2); }
  // legs + feet
  if (pose === 'sit') { P(s.legs, 4, 18, 8, 3); P(s.boots, 2, 20, 4, 2); P(s.boots, 10, 20, 4, 2); }
  else if (pose === 'walk') { P(s.legs, 5, 18, 2, 4); P(s.legs, 9, 18, 2, 3); P(s.boots, 4, 22, 3, 2); P(s.boots, 9, 21, 3, 2); }
  else { P(s.legs, 5, 18, 2, 4); P(s.legs, 9, 18, 2, 4); P(s.boots, 4, 22, 3, 2); P(s.boots, 9, 22, 3, 2); }
  // torso
  P(s.top, 4, 11, 8, 7); P(shade(s.top), 4, 16, 8, 2);
  if (s.armor) { P('#b9c0cc', 5, 11, 6, 5); P('#eef1f6', 6, 12, 2, 1); P('#7d8494', 5, 15, 6, 1); }
  // arms (raised ones are drawn after the head, see below)
  if (arms === 'work') { P(s.top, 2, 11, 2, 4); P(s.skin, 2, 15, 2, 2); }
  else if (arms === 'down') { P(s.top, 2, 11, 2, 5); P(s.skin, 2, 16, 2, 2); P(s.top, 12, 11, 2, 5); P(s.skin, 12, 16, 2, 2); }
  // head
  P(s.skin, 4, 2, 8, 9); P(s.skin, 3, 3, 10, 7); P(shade(s.skin, 0.86), 4, 10, 8, 1);
  const ex = dir === 'left' ? [4, 8] : dir === 'right' ? [7, 11] : [5, 10];
  if (dir !== 'up') {
    if (s.stubble) P(shade(s.skin, 0.8), 4, 8, 8, 2);
    if (s.beard) { P(s.beard, 3, 7, 10, 3); P(s.beard, 4, 10, 8, 2); P(s.skin, 6, 7, 4, 1); }
    if (s.stache) P(s.stache, 5, 8, 6, 1);
    P('#1a1420', ex[0], 5, 1, 2); P('#1a1420', ex[1], 5, 1, 2);
    if (s.glasses) {
      for (const e of ex) { P('#2a2e38', e - 1, 4, 3, 1); P('#cfe0f5', e - 1, 5, 1, 2); P('#cfe0f5', e + 1, 5, 1, 2); P('#2a2e38', e - 1, 7, 3, 1); }
      P('#2a2e38', ex[0] + 2, 5, ex[1] - ex[0] - 3, 1);
    }
  }
  // hair
  const h = s.hair, hd = shade(h);
  if (s.style === 'bald') { P(h, 3, 4, 1, 3); P(h, 12, 4, 1, 3); if (dir === 'up') P(h, 4, 6, 8, 3); }
  else {
    P(h, 4, 1, 8, 3); P(h, 3, 2, 10, 2); P(h, 3, 4, 1, 3); P(h, 12, 4, 1, 3); P(hd, 4, 3, 8, 1);
    if (dir === 'up') { P(h, 3, 2, 10, 7); P(hd, 4, 8, 8, 1); }
    if (s.style === 'spiky') { P(h, 4, 0, 2, 1); P(h, 7, 0, 2, 1); P(h, 10, 0, 2, 1); P(h, 2, 3, 1, 2); P(h, 13, 3, 1, 2); }
    if (s.style === 'parted') { P(h, 4, 4, 3, 1); P(h, 9, 4, 3, 1); P(s.skin, 7, 3, 2, 1); }
    if (s.style === 'short') { P(h, 4, 4, 8, 1); }
    if (s.style === 'ponytail') { P(h, 4, 4, 2, 1); P(h, 13, 2, 2, 7); P(hd, 14, 8, 1, 2); P(h, 6, 0, 4, 1); }
  }
  if (arms === 'work') { P(s.top, 13, 7, 2, 5); P(s.skin, 13, 5, 2, 2); P('#6b4a2e', 14, 0, 1, 5); P('#9aa0ac', 13, -1, 3, 2); }
  if (arms === 'up') { P(s.top, 0, 6, 2, 6); P(s.skin, 0, 4, 2, 2); P(s.top, 14, 6, 2, 6); P(s.skin, 14, 4, 2, 2); }
  // 1px outline
  const o = document.createElement('canvas'); o.width = c.width; o.height = c.height;
  const ox = o.getContext('2d');
  for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) ox.drawImage(c, dx, dy);
  ox.globalCompositeOperation = 'source-in'; ox.fillStyle = '#15121a'; ox.fillRect(0, 0, o.width, o.height);
  ox.globalCompositeOperation = 'source-over'; ox.drawImage(c, 0, 0);
  return (chibiCache[key] = o);
}
function drawChibi(ctx, id, pose, dir, fx, fy) {
  ctx.drawImage(chibi(id, pose, dir), Math.round(fx - 9), Math.round(fy - 26));
}
