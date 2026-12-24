// 오퍼레이터 화면 연출. 추천과 재생은 app.js가 맡고, 여기서는 이벤트에 맞춰 말하고 움직인다.
const $ = id => document.getElementById(id);
const still = matchMedia('(prefers-reduced-motion: reduce)');
let pose = 'hello'; // hello | idle | think | play | care

// ---------- 대화 ----------
let finish = () => {};
function speak(who, text, cls) {
  finish();
  const p = document.createElement('p'), b = document.createElement('b'), t = document.createElement('span');
  p.className = cls;
  b.textContent = who;
  p.append(b, t);
  $('log').append(p);
  while ($('log').children.length > 40) $('log').firstChild.remove();
  const bottom = () => { $('log').scrollTop = $('log').scrollHeight; };
  if (cls === 'me' || still.matches) { t.textContent = text; return bottom(); }
  // 화면 낭독기에는 전체 문장을 한 번에 주고, 눈에는 한 글자씩 보여 준다.
  const full = document.createElement('span'), typed = document.createElement('span');
  full.className = 'sr';
  full.textContent = text;
  typed.setAttribute('aria-hidden', 'true');
  t.append(full, typed);
  let n = 0;
  const chars = [...text];
  const timer = setInterval(() => {
    typed.textContent = chars.slice(0, ++n).join('');
    talking = n < chars.length;
    bottom();
    if (n >= chars.length) finish();
  }, 28);
  finish = () => { clearInterval(timer); typed.textContent = text; talking = false; finish = () => {}; bottom(); };
}
// 대화창 크기가 바뀌어도 마지막 말이 보이게 한다.
new ResizeObserver(() => { $('log').scrollTop = $('log').scrollHeight; }).observe($('log'));
// 지금 곡이 목록에서 가려지지 않게 한다. 페이지는 움직이지 않고 목록만 넘긴다.
function showCurrent() {
  const b = document.querySelector('#list [aria-current=true]'), l = $('list');
  if (b) l.scrollTop += b.getBoundingClientRect().top - l.getBoundingClientRect().top - 30;
}
let talking = false;
const dj = text => speak('디디', text, 'dj');
const on = (name, fn) => document.addEventListener('dj:' + name, e => fn(e.detail));
const intro = s => `『${s.title}』, ${s.artist}. ${s.reason}`;
const THINK = ['신호 잡았어요. 어울리는 곡을 찾는 중이에요.', '음, 어울리는 게 있을 것 같아요.', '들었어요. 바로 골라 볼게요.'];

on('user', t => { $('starters').hidden = $('pickLabel').hidden = true; $('text').value = ''; speak('나', t, 'me'); });
on('busy', () => { pose = 'think'; dj(THINK[Math.floor(Math.random() * THINK.length)]); });
on('songs', ({ mood, song, partial }) => {
  pose = 'idle';
  dj(`${mood ? mood.replace(/[.\s]+$/, '') + '. 그렇게 들렸어요. ' : ''}첫 곡은 ${intro(song)}${partial ? ' 시간이 부족해서 찾은 곡만 가져왔어요.' : ''}`);
});
on('song', s => { setTimeout(showCurrent, 50); pose = 'idle'; dj('이번 곡은 ' + intro(s)); });
on('revised', songs => {
  pose = 'idle';
  dj(songs.length ? `다음 곡부터 바꿔 뒀어요. ${songs.map(s => `『${s.title}』`).join(', ')} 순서예요.` : '바꿀 만한 곡을 못 찾았어요. 다르게 말해 줄래요?');
});
on('support', () => { pose = 'care'; dj('노래는 잠깐 멈출게요. 많이 힘들면 아래 번호로 먼저 이야기해 봐요. 듣고 싶어지면 그때 틀어도 괜찮아요.'); });
on('error', m => { pose = 'idle'; dj(m); });
on('end', () => { pose = 'idle'; dj('준비한 노래는 여기까지예요. 지금은 기분이 어때요?'); });
on('state', s => { if (pose !== 'think' && pose !== 'care') pose = s === 'playing' ? 'play' : 'idle'; });

// ---------- 계기판에 띄울 실제 재생 정보 ----------
const STATE = { hello: '대기 중', idle: '대기 중', think: '선곡 중', play: '재생 중', care: '잠시 멈춤' };
const mmss = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
const info = { at: -1, total: 0, now: 0, all: 0 };
function read() {
  const rows = [...document.querySelectorAll('#list button')];
  const open = !$('deck').hidden;
  info.at = open ? rows.findIndex(b => b.getAttribute('aria-current') === 'true') : -1;
  info.total = open ? rows.length : 0;
  info.now = info.all = 0;
  if (open) try { const p = window.YT.get('player'); info.now = p.getCurrentTime() || 0; info.all = p.getDuration() || 0; } catch { /* 플레이어 준비 전 */ }
}
setInterval(() => {
  read();
  const d = new Date();
  $('gClock').textContent = `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
  $('gTrack').textContent = info.total ? `${info.at + 1} / ${info.total}` : '-';
  $('hudState').textContent = STATE[pose];
  $('hudTime').textContent = info.all ? `${mmss(info.now)} / ${mmss(info.all)}` : '';
  document.body.classList.toggle('live', pose === 'think' || pose === 'play');
}, 300);

// ---------- 도트 그림 ----------
const g = $('scene').getContext('2d');
const C = { line: '#4fd6da', soft: '#1c6b75', deep: '#0b323a', white: '#d9ffff', blue: '#1f8fff', red: '#ff5a4f' };
let W = 320, H = 300; // 계기판은 로봇보다 촘촘하게 그린다.
const seed = n => { const v = Math.sin(n * 127.1) * 43758.5453; return v - Math.floor(v); };
const box = (c, x, y, w, h, a = 1) => { g.globalAlpha = a; g.fillStyle = c; g.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h)); g.globalAlpha = 1; };
// 계단 현상이 그대로 보이는 원호. from, to 는 0~1 (12시 방향부터 시계 방향)
function arc(c, cx, cy, r, from, to, thick = 1, a = 1) {
  const n = Math.ceil(r * 7);
  for (let i = Math.ceil(from * n); i < to * n; i++) {
    const q = i / n * Math.PI * 2 - Math.PI / 2;
    for (let k = 0; k < thick; k++) box(c, cx + Math.cos(q) * (r - k), cy + Math.sin(q) * (r - k), 1, 1, a);
  }
}
function shape(c, pts, a) { g.globalAlpha = a; g.fillStyle = c; g.beginPath(); pts.forEach(([x, y]) => g.lineTo(x, y)); g.fill(); g.globalAlpha = 1; }
function line(c, x1, y1, x2, y2, a = 1) { const n = Math.max(Math.abs(x2 - x1), Math.abs(y2 - y1), 1); for (let i = 0; i <= n; i++) box(c, x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n, 1, 1, a); }
// 화면 크기에 맞춰 도트 크기를 정수 배로 정한다.
new ResizeObserver(([e]) => {
  const { width, height } = e.contentRect;
  if (!width || !height) return;
  const u = Math.max(1, Math.floor(Math.min(width / 112, height / 126)) / 2);
  W = $('scene').width = Math.ceil(width / u);
  H = $('scene').height = Math.ceil(height / u);
  $('scene').style.width = W * u + 'px';
  $('scene').style.height = H * u + 'px';
  g.imageSmoothingEnabled = false;
  for (const [id, x] of [['gClock', DIAL], ['gTrack', W - DIAL]]) {
    $(id).hidden = W < WIDE || H < TALL;
    $(id).style.left = x * u + 'px';
    $(id).style.top = DIALY * u + 'px';
  }
  last = 0;
}).observe(document.querySelector('.view'));
const DIAL = 40, DIALY = 92, WIDE = 300, TALL = 240;

function cockpit(t) {
  box('#02090d', 0, 0, W, H);
  for (let y = 8; y < H; y += 16) for (let x = 8; x < W; x += 16) box(C.soft, x, y, 1, 1, 0.6);
  // 조종석 창틀
  const e = Math.min(96, W * 0.25), k = e / 4;
  for (const f of [x => x, x => W - x]) {
    shape(C.soft, [[f(0), 0], [f(e), 0], [f(e - k), 30], [f(0), 54]], 0.35);
    line(C.line, f(e), 0, f(e - k), 30); line(C.line, f(e - k), 30, f(0), 54); line(C.soft, f(e + 5), 0, f(e - k + 4), 35); line(C.soft, f(e - k + 4), 35, f(0), 60);
    for (let i = 0; i < 4; i++) shape(i === Math.floor(t * 1.5) % 4 ? C.line : C.soft, [[f(6 + i * 11), 10], [f(14 + i * 11), 10], [f(11 + i * 11), 20], [f(3 + i * 11), 20]], 0.75);
    shape(C.soft, [[f(0), H], [f(0), H - 74], [f(e * 0.8), H - 34], [f(e), H]], 0.4);
    line(C.line, f(0), H - 74, f(e * 0.8), H - 34); line(C.line, f(e * 0.8), H - 34, f(e), H); line(C.soft, f(0), H - 81, f(e * 0.85), H - 38);
  }
  // 위쪽 눈금자
  const m = W / 2, span = Math.min(72, W / 2 - e - 6);
  if (span > 16) {
    line(C.line, m - span, 18, m + span, 18);
    for (let i = 0; i <= span; i += 4) for (const q of [-1, 1]) box(i % 16 ? C.soft : C.line, m + i * q, i % 16 ? 14 : 9, 1, i % 16 ? 4 : 9);
    const p = m + Math.sin(t * 0.7) * (span - 6);
    for (let i = 0; i < 4; i++) box(C.red, p - i, 21 + i, 1 + i * 2, 1);
  }
}

const mod = x => (x % 1 + 1) % 1;
function rings(t) {
  const cx = W / 2, cy = H * 0.43, r = Math.min(W * 0.45, H * 0.35), v = still.matches ? 0 : t * (pose === 'think' ? 0.4 : pose === 'play' ? 0.09 : 0.03);
  if (r < 48) return; // 화면이 아주 낮으면 고리를 그릴 자리가 없다.
  g.globalAlpha = pose === 'play' ? 0.1 + 0.08 * Math.abs(Math.sin(t * 6)) : 0.09; g.fillStyle = C.line; g.beginPath(); g.arc(cx, cy, r - 42, 0, 7); g.fill(); g.globalAlpha = 1;
  // 바깥 고리는 노래 진행률
  arc(C.deep, cx, cy, r, 0, 1, 5);
  if (info.all) arc(C.white, cx, cy, r, 0, Math.min(1, info.now / info.all), 5);
  arc(C.soft, cx, cy, r - 8, 0, 1);
  for (let i = 0; i < 120; i++) { const q = (i / 120 + v) * Math.PI * 2, long = i % 10 === 0; for (let k = 0; k < (long ? 6 : 3); k++) box(long ? C.white : C.soft, cx + Math.cos(q) * (r - 11 - k), cy + Math.sin(q) * (r - 11 - k), 1, 1); }
  for (const [a, b] of [[0, 0.22], [0.25, 0.31], [0.36, 0.55], [0.6, 0.64], [0.67, 0.94]]) { const o = mod(v * 1.4); arc(C.line, cx, cy, r - 22, a + o, b + o, 6, 0.6); }
  for (const [a, b] of [[0.08, 0.4], [0.5, 0.62], [0.66, 0.95]]) { const o = mod(-v * 2); arc(C.blue, cx, cy, r - 32, a + o, b + o, 2); }
  for (let i = 0; i < 48; i++) if (i % 6 < 4) { const q = (i / 48 - v * 1.2) * Math.PI * 2; box(C.line, cx + Math.cos(q) * (r - 38), cy + Math.sin(q) * (r - 38), 2, 2, 0.7); }
  arc(C.soft, cx, cy, r - 43, 0, 1);
  for (const q of [0.125, 0.375, 0.625, 0.875]) { const a = q * Math.PI * 2; line(C.line, cx + Math.cos(a) * (r + 3), cy + Math.sin(a) * (r + 3), cx + Math.cos(a) * (r + 11), cy + Math.sin(a) * (r + 11)); }
}

// 디디가 걸어다니는 바닥
const HORIZON = 0.77;
function ground() {
  const y0 = H * HORIZON;
  for (let i = 0; i < 6; i++) line(i ? C.deep : C.soft, 0, y0 + (H - y0) * (i / 6) ** 1.6, W, y0 + (H - y0) * (i / 6) ** 1.6);
  for (let i = -7; i <= 7; i++) line(C.deep, W / 2 + i * W * 0.07, y0, W / 2 + i * W * 0.17, H);
}
// 고리 가운데 뜨는 홀로그램. 지금 하는 일을 보여 준다.
function hologram(t) {
  const cx = W / 2, cy = H * 0.43, r = Math.min(W * 0.45, H * 0.35) - 48;
  if (r < 12) return;
  if (pose === 'think') {
    const a = still.matches ? 0 : t * 3;
    for (let i = 0; i < 14; i++) line(C.line, cx, cy, cx + Math.cos(a - i * 0.05) * r, cy + Math.sin(a - i * 0.05) * r, 0.5 - i * 0.035);
    arc(C.soft, cx, cy, r * 0.6, 0, 1); arc(C.soft, cx, cy, r * 0.3, 0, 1);
    for (let i = 0; i < 5; i++) { const q = seed(i + Math.floor(t)) * 6.28, k = r * (0.3 + seed(i * 3) * 0.6); box(C.white, cx + Math.cos(q) * k, cy + Math.sin(q) * k, 2, 2, Math.abs(Math.sin(t * 3 + i))); }
    return;
  }
  const icon = pose === 'care' ? ICON.heart : ICON.note, z = Math.max(2, Math.floor(r / 6)) + (pose === 'play' && !still.matches && t * 2 % 1 < 0.2 ? 1 : 0);
  pixels(icon, pose === 'care' ? '#ff9db0' : C.line, cx - icon[0].length * z / 2, cy - icon.length * z / 2, z, pose === 'play' ? 0.75 : 0.35);
}

function hex(c, x, y, r, a, full) {
  const p = Array.from({ length: 6 }, (_, i) => [x + Math.cos(i * Math.PI / 3) * r, y + Math.sin(i * Math.PI / 3) * r]);
  if (full) shape(c, p, a * 0.5);
  p.forEach(([px, py], i) => line(c, px, py, ...p[(i + 1) % 6], a));
}

function gauges(t) {
  const wide = W >= WIDE && H >= TALL;
  if (wide) {
    // 왼쪽은 시계와 초침, 오른쪽은 몇 번째 곡인지
    const rx = W - DIAL, n = info.total || 5;
    for (const x of [DIAL, rx]) { arc(C.soft, x, DIALY, 31, 0, 1); arc(C.deep, x, DIALY, 28, 0, 1, 5); arc(C.soft, x, DIALY, 21, mod(t * 0.1), mod(t * 0.1) + 0.6, 1); }
    arc(C.line, DIAL, DIALY, 28, 0, (new Date().getSeconds() + 1) / 60, 5);
    for (let i = 0; i < n; i++) if (i <= info.at) arc(C.line, rx, DIALY, 28, i / n + 0.012, (i + 1) / n - 0.012, 5);
    // 고리와 이어진 배선
    for (const f of [x => x, x => W - x]) {
      line(C.soft, f(DIAL), DIALY + 31, f(DIAL), DIALY + 48); line(C.soft, f(DIAL), DIALY + 48, f(16), DIALY + 48); box(C.line, f(16) - 2, DIALY + 46, 4, 4);
      for (let i = 0; i < 5; i++) { const y = DIALY + 58 + i * 8; box(C.soft, f(16) - 1, y, 2, 2); }
    }
    for (const [i, [x, y]] of [[26, 0], [38, 7], [26, 14], [38, 21]].entries()) for (const f of [q => q, q => W - q]) hex(C.line, f(x + 2), DIALY + 62 + y, 6, 0.75, Math.floor(t * 1.2) % 4 === i);
  }
  for (let i = 0; i < 12; i++) for (const side of [0, 1]) {
    const h = pose === 'play' ? 3 + (seed(Math.floor(t * 8) * 13 + i + side * 40) * 32 | 0) : 3;
    box(h > 27 ? C.white : C.line, side ? W - 7 - i * 4 : 4 + i * 4, H - 84 - h + i * 1.7, 3, h, 0.85);
  }
}

// ---------- 도트 로봇 디디 ----------
// 글자 하나가 도트 하나. 머리와 몸은 왼쪽 절반만 찍고 뒤집어 붙인다.
const INK = { O: '#0b0f24', D: '#2e3a60', M: '#53658f', L: '#8d9fc6', H: '#dbe6f7', S: '#070a18', C: '#d08a45', B: '#4fd6da' };
const HEAD = [
  '...........OOOOOO',
  '..........OMLHHHH',
  '.......OOOOMMMMMM',
  '.....OOLLLLLLLLLL',
  '....OLLHHHHHHHHHH',
  '...OLHHLLLLLLLLLL',
  '...OLHLOOOOOOOOOO',
  '...OLHOSSSSSSSSSS',
  '.OOOLHOSSSSSSSSSS',
  'OLMOLHOSSSSSSSSSS',
  'OHMOLLOSSSSSSSSSS',
  'OLMOLLOSSSSSSSSSS',
  'OLMOMLOSSSSSSSSSS',
  'OMDOMLOSSSSSSSSSS',
  'OMDOMMOSSSSSSSSSS',
  '.OOODMOSSSSSSSSSS',
  '...ODMMOOOOOOOOOO',
  '...OODMMMMMMMMMMM',
  '....OODDDDDDDDDDD',
  '......OOOOOOOOOOO',
];
const BODY = [
  '..........ODDDDDD',
  '........OOOOOOOOO',
  '........OLHHLLLLL',
  '........OLLMMOOOO',
  '........OLMMMOBBB',
  '........OMMMMOBBB',
  '........OMMMMOOOO',
  '........OMMMMMMMM',
  '........OOOOOOOOO',
  '........OHHHHHHHH',
  '........OHLOOOOOO',
  '........OLLLLLLLL',
  '........OOOOOOOOO',
  '........OCCMMO...',
  '........ODMMDO...',
  '........OLLMDO...',
  '.......OOOOOOO...',
  '.......OHHLMDO...',
  '.......OHLMMDO...',
  '.......OOOOOOO...',
];
const TORSO = BODY.slice(0, 13), LEG = BODY.slice(13).map(r => r.slice(0, 14));
const ARM = {
  down: ['....OOO', '...OLMO', '...OMDO', '..OOCOO', '..OLMO.', '.OLMMO.', '.OLMDO.', 'OOOOOO.', 'OHLLDO.', 'OHLMDO.', 'OLOMO..', '.O.O...'],
  up: ['.OO.OO.........', 'OHLOHLO........', 'OHLLLMO........', '.OLLMO.........', '.OOOOO.........', '.OLMMO.........', '.OLMDO.........', '.OMMDO.........', '.OCCCOO........', '.OLMMMOOOOOOOOOOO..', '..OMMMLLLLLLLMMMMO.', '...OOMMMMMMMMMMMDDO', '.....OOOOOOOOOODDDO', '...............OOO.'],
  ear: ['.OO.OO.........', 'OHLOHLO........', 'OHLLLMO........', '.OLLMO.........', '.OOOOO.........', '.OLMMO.........', '.OLMDO.........', '.OMMDO.........', '.OCCCOO........', '.OLMMMOOOOOOO..', '..OMMMLLLLMMMO.', '...OOMMMMMMMDDO', '.....OOOOOODDDO', '...........OOO.'],
  hold: ['..OOOO..', '.OLLMO..', '.OLMDO..', '.OOCOO..', '.OLMMOOO', '..OMMLHO', '...OOLLO', '.....OO.'],
};
const RW = 60, RH = 46, OX = 13, OY = 3;
const robot = document.createElement('canvas'), rim = document.createElement('canvas');
robot.width = rim.width = RW; robot.height = rim.height = RH;
const q = robot.getContext('2d'), edge = rim.getContext('2d');
const dot = (c, x, y, w = 1, h = 1) => { q.fillStyle = INK[c] || c; q.fillRect(x, y, w, h); };
// 빛은 왼쪽 위에서 온다. 오른쪽 바깥은 한 단계씩 어둡게 칠한다.
const SHADE = { H: 'L', L: 'M', M: 'D' };
function stamp(rows, x, y, flip) {
  rows.forEach((row, r) => [...row].forEach((c, i) => { if (c !== '.') dot(flip && i < 11 ? SHADE[c] || c : c, flip ? 33 - x - i + OX * 2 : x + i, y + r); }));
}
function arm(kind, right, dy = 0) {
  const [x, y] = { down: [2, 21], up: [-10, 10], ear: [-6, 10], hold: [2, 21] }[kind];
  stamp(ARM[kind], OX + x, OY + y + dy, right);
}

const ICON = {
  bang: ['XX', 'XX', 'XX', '..', 'XX'],
  ask: ['XXX.', '..XX', '.XX.', '....', '.XX.'],
  heart: ['.X.X.', 'XXXXX', 'XXXXX', '.XXX.', '..X..'],
  note: ['..XX', '..X.', '..X.', 'XXX.', 'XXX.'],
};
function pixels(rows, c, x, y, z, a = 1) { rows.forEach((row, r) => [...row].forEach((v, i) => { if (v === 'X') box(c, x + i * z, y + r * z, z, z, a); })); }

// ---------- 디디의 움직임 ----------
// 자리는 화면 비율(0~1)로 기억해서 창 크기가 바뀌어도 어긋나지 않는다.
const bot = { x: 0.5, y: 0.87, tx: 0.5, ty: 0.87, rest: 0, dir: 0, moving: false };
const wide = matchMedia('(min-width: 600px)'); // 대화창이 오른쪽에 있는 너비
const now = () => performance.now() / 1000;
let act = null, spoke = now(), heard = -9, pointer = null;
const react = (kind, len) => { act = { kind, at: now(), len }; };

on('user', t => { heard = -9; react(/말고|빼기/.test(t) ? 'shake' : 'hop', 0.7); });
on('songs', () => react('cheer', 1.5));
on('song', () => react('cheer', 1));
on('revised', list => react(list.length ? 'cheer' : 'shake', 1.2));
on('error', () => react('shake', 1.2));
on('end', () => react('wave', 2.4));
on('support', () => { act = null; });
for (const id of ['text', 'feedback']) for (const type of ['focus', 'input']) $(id).addEventListener(type, () => { heard = now(); });

function hit(e) {
  const r = $('scene').getBoundingClientRect(), z = r.width / W, u = size();
  const px = (e.clientX - r.left) / z, py = (e.clientY - r.top) / z;
  return { px, on: Math.abs(px - bot.x * W) < 17 * u && py < bot.y * H + 2 * u && py > bot.y * H - 44 * u };
}
$('scene').addEventListener('pointermove', e => { const h = hit(e); pointer = { px: h.px, at: now() }; $('scene').style.cursor = h.on ? 'pointer' : ''; });
$('scene').addEventListener('click', e => { if (hit(e).on && pose !== 'care' && pose !== 'think') react('poke', 1.3); });

const size = () => Math.max(H < 100 ? 1 : 2, Math.floor(H * 0.36 / RH));
// 지금 무엇을 하는 중인지 하나로 정한다. 위에 있을수록 먼저다.
function mode(t) {
  if (act && t - act.at > act.len) act = null;
  if (talking) spoke = t;
  if (pose === 'care') return 'care';
  if (act) return act.kind;
  if (pose === 'think') return 'think';
  if (t - heard < 4) return 'listen';
  if (t - spoke < 1.6) return pose === 'hello' ? 'wave' : 'talk';
  if (pose === 'hello') pose = 'idle';
  return pose === 'play' ? 'dance' : 'stroll';
}
function walk(t, dt, m) {
  bot.moving = false;
  if (still.matches) { bot.x = 0.5; return; }
  const u = size(), edgeX = Math.min(0.42, 24 * u / W), near = wide.matches ? 1 - edgeX : 0.5;
  let speed = 20;
  if (m === 'listen' || m === 'talk') { bot.tx = near; bot.ty = 0.88; speed = m === 'listen' ? 46 : 32; }
  else if (m === 'care') { bot.tx = 0.5; bot.ty = 0.9; }
  else if (m === 'think') { if (Math.abs(bot.x - bot.tx) < 0.01 || Math.abs(bot.tx - 0.5) > 0.17) bot.tx = bot.x > 0.5 ? 0.36 : 0.64; speed = 16; }
  else if (m === 'stroll' || m === 'dance') {
    if (t > bot.rest && Math.abs(bot.x - bot.tx) < 0.01) {
      // 도착해서 쉬었으면 다음 갈 곳을 고른다. 너무 가까운 곳은 피한다.
      const span = 1 - edgeX * 2;
      const k = (bot.x - edgeX) / span + 0.3 + Math.random() * 0.4;
      bot.tx = edgeX + mod(k) * span; bot.ty = 0.83 + Math.random() * 0.08;
      bot.rest = Infinity;
    }
    if (m === 'dance') speed = 14;
  } else return; // 반응하는 동안에는 제자리
  const dx = (bot.tx - bot.x) * W, step = speed * u * dt;
  if (Math.abs(dx) > step) {
    bot.x += Math.sign(dx) * step / W; bot.dir = Math.sign(dx); bot.moving = true;
    bot.y += (bot.ty - bot.y) * Math.min(1, dt * 1.5);
  } else { bot.x = bot.tx; if (bot.rest === Infinity || bot.rest < t - 9) bot.rest = t + (m === 'dance' ? 3 : 2) + Math.random() * 3; }
}

function face(t, y, m, look) {
  const x = OX, on = '#f4fbff', f = x + look;
  // 화면 유리에 비친 빛
  dot('#1a2145', x + 8, y + 7, 3); dot('#1a2145', x + 8, y + 8, 2); dot('#1a2145', x + 8, y + 9);
  const eye = (top, h, c = on) => { dot(c, f + 11, y + top, 3, h); dot(c, f + 20, y + top, 3, h); };
  const happy = m === 'dance' || m === 'cheer' || m === 'poke';
  if (happy) for (const e of [10, 19]) { dot('B', f + e, y + 11, 1, 2); dot('B', f + e + 1, y + 10); dot('B', f + e + 2, y + 9); dot('B', f + e + 3, y + 10); dot('B', f + e + 4, y + 11, 1, 2); }
  else if (m === 'think') {
    eye(9, 3, INK.B);
    for (let i = 0; i < 3; i++) dot(Math.floor(t * 4) % 3 === i ? on : 'D', f + 14 + i * 2 + (i > 1), y + 14);
    return;
  } else if (m === 'shake') { dot(on, f + 11, y + 11, 4); dot(on, f + 19, y + 11, 4); }
  else if (m === 'hop') eye(8, 5);
  else if (!still.matches && t % 3.7 < 0.14) eye(11, 1);
  else if (m === 'care') { eye(10, 3); dot('S', f + 11, y + 10); dot('S', f + 22, y + 10); }
  else eye(9, 4);
  // 말하는 동안에는 입이 움직인다.
  if (talking && Math.floor(t * 9) % 2 || m === 'hop') dot(on, f + 15, y + 13, 4, 2);
  else if (happy || m === 'wave' || m === 'listen') { dot(on, f + 14, y + 13); dot(on, f + 15, y + 14, 4); dot(on, f + 19, y + 13); }
  else dot(on, f + 15, y + 14, 4);
}

function drawRobot(t, m) {
  const live = !still.matches, tick = n => live ? Math.floor(t * n) % 2 : 0;
  const beat = tick(4), breath = tick(1.1), since = act ? t - act.at : 0;
  // 걸음: 네 박자로 다리를 번갈아 든다.
  const step = bot.moving ? Math.floor(t * (m === 'listen' ? 11 : 7)) % 4 : -1, swing = [1, 0, -1, 0][step] || 0;
  let nod = bot.moving ? step % 2 : m === 'dance' || m === 'talk' && talking ? beat : m === 'care' ? 1 : m === 'think' ? 0 : breath;
  // 시선: 걷는 쪽, 대화창 쪽, 마우스 쪽
  let look = bot.moving ? bot.dir * 3 : 0;
  if (!bot.moving) {
    if (m === 'shake') look = live ? [-3, 0, 3, 0][Math.floor(since * 10) % 4] : 0;
    else if (m === 'think') look = live ? [-2, -2, 0, 2, 2, 0][Math.floor(t * 3) % 6] : 0;
    else if (wide.matches && /listen|talk|hop/.test(m)) look = 3;
    else if (pointer && t - pointer.at < 2.5) look = Math.max(-3, Math.min(3, Math.round((pointer.px - bot.x * W) / (12 * size()))));
    else if (m === 'stroll') look = [0, 0, -2, 0, 2, 0][Math.floor(t * 0.7) % 6];
  }
  // 팔: [왼쪽, 오른쪽] = [모양, 위아래 흔들림]
  let L = ['down', swing || (bot.moving ? 0 : breath)], R = ['down', -swing || (bot.moving ? 0 : breath)];
  if (m === 'wave') R = ['up', -beat];
  else if (m === 'dance') { if (beat) L = ['up', 0]; else R = ['up', 0]; }
  else if (m === 'cheer' || m === 'poke') { L = ['up', -beat]; R = ['up', -beat]; }
  else if (m === 'think' || m === 'care') { L = ['hold', 0]; R = ['hold', 0]; }
  else if (m === 'listen' && !bot.moving) R = ['ear', 0];
  else if (m === 'talk' && !bot.moving) { const side = Math.floor(t * 1.4) % 3; if (side === 0) R = ['up', -beat]; else if (side === 1) L = ['up', -beat]; }

  q.clearRect(0, 0, RW, RH);
  const front = k => k === 'hold' || k === 'ear';
  if (!front(L[0])) arm(L[0], false, L[1]);
  if (!front(R[0])) arm(R[0], true, R[1]);
  const kick = m === 'dance' && !bot.moving;
  stamp(LEG, OX + (swing && bot.dir * swing), OY + 33 - (step === 1 || kick && beat ? 2 : 0));
  stamp(LEG, OX + (swing && bot.dir * swing), OY + 33 - (step === 3 || kick && !beat ? 2 : 0), true);
  stamp(TORSO, OX, OY + 20); stamp(TORSO, OX, OY + 20, true);
  // 가슴 불빛: 재생 중에는 음악 막대
  dot('S', OX + 14, OY + 24, 6, 2);
  for (let i = 0; i < 6; i++) { const h = pose === 'play' ? 1 + (seed(Math.floor(t * 8) * 7 + i) > 0.5) : i % 2 ? 0 : 1; if (h) dot(m === 'care' ? 'C' : 'B', OX + 14 + i, OY + 26 - h, 1, h); }
  if (m === 'think') {
    dot('O', OX + 9, OY + 23, 16, 10); dot('L', OX + 10, OY + 24, 14, 8); dot('M', OX + 10, OY + 31, 14); dot('#0c3640', OX + 11, OY + 25, 12, 6);
    for (let i = 0; i < 3; i++) dot('B', OX + 12, OY + 26 + i * 2, 3 + (seed(i + Math.floor(t * 5)) * 7 | 0));
  }
  if (L[0] === 'hold') arm('hold', false);
  if (R[0] === 'hold') arm('hold', true);
  stamp(HEAD, OX, OY + nod); stamp(HEAD, OX, OY + nod, true);
  // 귀(헤드폰) 불빛
  dot('B', OX + 1, OY + nod + 11, 1, 2); dot('B', OX + 32, OY + nod + 11, 1, 2);
  face(t, OY + nod, m, look);
  if (R[0] === 'ear') arm('ear', true, nod);
  // 어두운 배경에서 윤곽이 보이도록 테두리 빛을 만든다.
  edge.globalCompositeOperation = 'source-over'; edge.clearRect(0, 0, RW, RH);
  for (const [x, y] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) edge.drawImage(robot, x, y);
  edge.globalCompositeOperation = 'source-in'; edge.fillStyle = '#2b7f8c'; edge.fillRect(0, 0, RW, RH);
}

// 머리 위 말풍선
function bubble(t, m, cx, top, size) {
  const u = size + 1; // 멀리서도 보이게 몸보다 굵은 도트로
  const kind = { hop: 'bang', shake: 'ask', poke: 'heart', care: 'heart', cheer: 'note' }[m];
  if (!kind && m !== 'listen') return;
  const icon = ICON[kind] || ['.......', '.......', '.......'], w = (icon[0].length + 4) * u, h = (icon.length + 4) * u;
  const x = Math.round(Math.max(2, Math.min(W - w - 2, cx - w / 2))), y = Math.max(1, Math.round(top - h - 2 * u));
  box(C.line, x + u, y, w - 2 * u, h); box(C.line, x, y + u, w, h - 2 * u);
  box('#06202a', x + u, y + u, w - 2 * u, h - 2 * u);
  box(C.line, cx - u, y + h, 2 * u, u);
  if (kind) pixels(icon, { heart: '#ff9db0', bang: '#ffd45c' }[kind] || C.white, x + 2 * u, y + 2 * u, u);
  else for (let i = 0; i < 3; i++) box(C.white, x + (3 + i * 2) * u, y + (3 - (!still.matches && Math.floor(t * 5) % 3 === i)) * u, u, u);
}

let before = 0;
function character(t) {
  const m = mode(t);
  walk(t, Math.min(0.1, t - before), m); before = t;
  drawRobot(t, m);
  const u = size(), w = RW * u, h = RH * u, cx = Math.round(bot.x * W), floor = Math.round(bot.y * H);
  const jump = still.matches || !act || !/hop|cheer|poke/.test(m) ? 0 : Math.round(Math.abs(Math.sin((t - act.at) * (m === 'hop' ? 4.5 : 7))) * 7) * u;
  const x = cx - w / 2, y = floor - (RH - 3) * u - jump, rx = (17 - jump / u * 0.6) * u;
  // 발밑 그림자와 빛 고리
  g.globalAlpha = 0.6; g.fillStyle = '#000'; g.beginPath(); g.ellipse(cx, floor, rx, 3 * u, 0, 0, 7); g.fill(); g.globalAlpha = 1;
  for (let i = 0; i < 60; i++) { const a = i / 30 * Math.PI; box(C.line, cx + Math.cos(a) * rx, floor + Math.sin(a) * 3 * u, 1, 1, 0.8); }
  g.drawImage(rim, x, y, w, h); g.drawImage(robot, x, y, w, h);
  bubble(t, m, cx, y + 3 * u, u);
  if (m === 'dance' && !still.matches) for (let i = 0; i < 3; i++) {
    const k = mod(t * 0.35 + i / 3);
    pixels(ICON.note, i % 2 ? C.white : C.line, cx + (i % 2 ? 1 : -1) * (22 + i * 2) * u + Math.round(Math.sin(k * 9)) * 2, y + h * (0.4 - k * 0.5), u, 1 - k);
  }
}

// 기록 창은 바깥을 누르거나 Esc를 누르면 닫힌다.
addEventListener('click', e => { if (!e.composedPath().some(n => n === $('records') || n === $('confirm'))) $('records').open = false; });
addEventListener('keydown', e => { if (e.key === 'Escape' && !$('confirm').open) $('records').open = false; });

let last = 0;
function draw(ms) {
  if (ms - last > 60 || !last) {
    last = ms || 1;
    const t = ms / 1000;
    cockpit(t); ground(); rings(t); hologram(t); gauges(t); character(t);
  }
  requestAnimationFrame(draw);
}
requestAnimationFrame(draw);
dj('연결됐어요. 음악 담당 디디예요. 오늘 무슨 일 있었는지 말해 주면 어울리는 노래를 틀어 줄게요.');
