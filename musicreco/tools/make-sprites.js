// 은발 캐릭터 스프라이트를 만든다. 글자 하나가 도트 하나.
// 실행: node tools/make-sprites.js  →  public/sprites/silver.png, silver.json
import { deflateSync } from 'node:zlib';
import { mkdirSync, writeFileSync } from 'node:fs';

const INK = {
  O: '#1b2140', // 외곽선
  W: '#ffffff', h: '#dbe2f3', g: '#aab6d6', G: '#7884ad', // 머리카락
  S: '#ffe9df', s: '#f5c3b3', r: '#f59a9a', // 피부, 볼
  K: '#18203f', E: '#1767d8', e: '#58bcff', m: '#a8445a', // 눈, 입
  J: '#f7f9ff', j: '#d5dcee', k: '#9ba7c8', // 재킷
  B: '#343b56', b: '#4c5676', n: '#76819f', // 검은 옷
  U: '#1f8fff', u: '#8fdcff', // 파란 포인트
  T: '#4a4050', t: '#75657a', // 스타킹
  M: '#b9c2d6', D: '#0c3640', c: '#4fd6da', // 태블릿
};
export const CELL = 48;
const OX = 10, OY = 3; // 머리 왼쪽 위 자리

const HEAD = [
  '..........OOOOOOOO..........',
  '.......OOOhhhhhhhhOOO.......',
  '.....OOhhhWWWWWhhhhhhOO.....',
  '....OhhhWWWWWWWhhhhhhhhO....',
  '...OhhhWWWWWhhWWhhhhhhhhO...',
  '..OhhhWWWWhhhhhWWhhhhhhhhO..',
  '..OhhhWWWhhhhhhhWhhhhUUUhO..',
  '.OhhhhWWhhhghhhhhhghhUOOUhO.',
  '.OhhhhhhhhhghhhhhhghhhUOUhO.',
  '.OhhhhghhhgghhhghhgghhhUUhO.',
  '.OhhhhghhhgSghhgShggShhhBhO.',
  '.OhhhgsghgsSsghgSsggSshhBhO.',
  '.OhhhgSsgsSSSsgsSSSsSSghBhO.',
  '.OhhhgSSSSSSSSSSSSSSSSghUhO.',
  '.OhhhgSSSSSSSSSSSSSSSSghUhO.',
  '.OhhhgSSSSSSSSSSSSSSSSghhhO.',
  '.OhhhgSSSSSSSSSSSSSSSSghhhO.',
  '.OhhhggSSSSSSSSSSSSSSgghhgO.',
  '.OghhhgsSSSSSSSSSSSSsghhhgO.',
  '..OghhgOssSSSSSSSSssOghhgO..',
  '..OOghgO.OOssssssOO.OghgOO..',
  '....OOO....OssssO....OOO....',
];
const BODY = [
  '...........OBBBBO...........',
  '........OOOBBnnBBOOO........',
  '.......OBBJBBBBBBJBBO.......',
  '.......OJJBJBUUBJBJjO.......',
  '.......OJJJBBUuBBJJjO.......',
  '.......OJJjBBBBBBjJjO.......',
  '.......OJJjBbBBbBjUjO.......',
  '.......OJJjnMUUMnjUkO.......',
  '.......OJjkBBBBBBkjkO.......',
  '.......OBBBbBBBBbBBBO.......',
  '........OOOBBOOBBOOO........',
];
const LEG = ['OSSsO', 'OSSsO', 'OtttO', 'OTtTO', 'OTtTO', 'OBBBO', 'OJUjO', 'OJJjO', 'OJJkO', 'OBBBO', 'OOOOO'];
const ARM = {
  down: { x: 2, y: 23, px: ['...OOO', '..OJJO', '.OJJjO', '.OJJjO', 'OJJjkO', 'OJJjkO', 'OBBBBO', '.OBUO.', '.OBSO.', '..OO..'] },
  up: { x: -5, y: 11, px: ['.OSOSO.......', '.OSOSO.......', '.OSSSO.......', '.OBSBO.......', '.OUBBO.......', 'OBBBBBO......', 'OJJJJjO......', 'OJJJjjO......', 'OJJJjjO......', 'OJJJJjOOOOO..', '.OJJJJJJJJJOO', '..OJJJjjjjjjO', '...OOkkkkkkkO', '.....OOOOOOO.'] },
  wave: { x: -5, y: 11, px: ['..OOO........', '.OSSSO.......', '.OSSSOO......', '.OSSSSO......', '.OBBOO.......', 'OBUBBBO......', 'OJJJJjO......', 'OJJJjjO......', 'OJJJjjO......', 'OJJJJjOOOOO..', '.OJJJJJJJJJOO', '..OJJJjjjjjjO', '...OOkkkkkkkO', '.....OOOOOOO.'] },
  hold: { x: 3, y: 23, px: ['..OOOO...', '.OJJJO...', 'OJJJjO...', 'OJJJjO...', 'OJJjjjOO.', '.OJJjBBUO', '..OkkBBSO', '...OOOOO.'] },
};

const hex = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
const blank = () => new Uint8Array(CELL * CELL * 4);
function dot(f, c, x, y, w = 1, h = 1) {
  const [r, g, b] = hex(INK[c]);
  for (let yy = y; yy < y + h; yy++) for (let xx = x; xx < x + w; xx++) {
    if (xx < 0 || yy < 0 || xx >= CELL || yy >= CELL) continue;
    f.set([r, g, b, 255], (yy * CELL + xx) * 4);
  }
}
function stamp(f, rows, x, y, flip) {
  rows.forEach((row, r) => [...row].forEach((c, i) => { if (c !== '.') dot(f, c, flip ? 27 - x - i + OX * 2 : x + i, y + r); }));
}
function arm(f, kind, right, dx = 0, dy = 0) { const a = ARM[kind]; stamp(f, a.px, OX + a.x + dx, OY + a.y + dy, right); }

function face(f, y, { eyes = 'open', mouth = 'flat', look = 0 }) {
  const L = OX + 6 + look, R = OX + 18 + look, at = y;
  for (const [x, inner] of [[L, 3], [R, 0]]) {
    const outer = inner ? 0 : 3;
    if (eyes === 'happy') { dot(f, 'K', x, at + 14); dot(f, 'K', x + 1, at + 13, 2); dot(f, 'K', x + 3, at + 14); continue; }
    if (eyes === 'shut') { dot(f, 'K', x, at + 15, 4); continue; }
    if (eyes === 'wince') { dot(f, 'K', x + outer, at + 13); dot(f, 'K', x + 1, at + 14, 2); dot(f, 'K', x + outer, at + 15); continue; }
    const top = eyes === 'wide' ? 12 : 13, low = eyes === 'down';
    dot(f, 'K', x, at + top, 4); // 속눈썹
    if (!low) dot(f, 'K', x + outer, at + top + 1);
    dot(f, 'W', x + inner, at + top + 1, 1, 2);
    dot(f, 'E', x + 1, at + top + 1, 2, low ? 1 : 2); dot(f, 'e', x + 1, at + top + (low ? 2 : 3), 2);
    if (!low) dot(f, 'W', x + 1, at + top + 1);
    if (eyes === 'wide') dot(f, 'e', x + 1, at + top + 4, 2);
  }
  if (eyes === 'happy' || eyes === 'wide') { dot(f, 'r', L - 1 + 1, at + 16, 2); dot(f, 'r', R + 1, at + 16, 2); }
  const mx = OX + 13 + look;
  if (mouth === 'open') { dot(f, 'm', mx, at + 17, 2, 2); }
  else if (mouth === 'smile') { dot(f, 'm', mx - 1, at + 17); dot(f, 'm', mx, at + 18, 2); dot(f, 'm', mx + 2, at + 17); }
  else if (mouth === 'small') dot(f, 'm', mx, at + 18);
  else dot(f, 'm', mx, at + 18, 2);
}

// 팔짱
const CROSS = [
  '..OOO..........OOO..',
  '.OJJjO........OJJjO.',
  'OJJJjO........OJUjkO',
  'OJJJjjOOOOOOOOjJUjkO',
  'OJJJjjJJJJJJjBBSSjkO',
  '.OJjBBjjjjjjjBBSOkO.',
  '..OSSBOOOOOOOOOjkO..',
  '...OOOjjjjjkkkkOO...',
  '.....OOOOOOOOOO.....',
];

function tablet(f, lines) {
  const x = OX + 8, y = OY + 25;
  dot(f, 'O', x, y, 12, 9); dot(f, 'M', x + 1, y + 1, 10, 7); dot(f, 'D', x + 2, y + 2, 8, 5);
  lines.forEach((w, i) => dot(f, i % 2 ? 'u' : 'c', x + 3, y + 2 + i * 2, w));
}

// L, R: [팔 모양, 가로, 세로]  legs: [왼다리 들기, 오른다리 들기, 벌리기]
function frame({ L = ['down'], R = ['down'], legs = [0, 0, 0], nod = 0, jump = 0, screen, ...mood }) {
  const f = blank(), front = k => k[0] === 'hold' || k[0] === 'cross';
  const y = OY - jump;
  if (!front(L)) arm(f, L[0], false, L[1], (L[2] || 0) - jump);
  if (!front(R)) arm(f, R[0], true, R[1], (R[2] || 0) - jump);
  stamp(f, LEG, OX + 9 + legs[2], y + 31 - legs[0]);
  stamp(f, LEG, OX + 9 + legs[2], y + 31 - legs[1], true);
  stamp(f, BODY, OX, y + 21);
  if (screen) tablet(f, screen);
  if (L[0] === 'cross') stamp(f, CROSS, OX + 4, y + 22);
  if (L[0] === 'hold') arm(f, 'hold', false, L[1], (L[2] || 0) - jump);
  if (R[0] === 'hold') arm(f, 'hold', true, R[1], (R[2] || 0) - jump);
  stamp(f, HEAD, OX, y + nod);
  face(f, y + nod, mood);
  return f;
}

const swing = n => ({ L: ['down', 0, n], R: ['down', 0, -n] });
const ANIM = {
  idle: [{}, { nod: 1 }, { eyes: 'shut' }],
  rest: [{ L: ['cross'], R: ['cross'] }, { L: ['cross'], R: ['cross'], nod: 1 }, { L: ['cross'], R: ['cross'], eyes: 'shut' }],
  walk: [
    { ...swing(1), legs: [2, 0, 1], look: 1 }, { look: 1, nod: 1 },
    { ...swing(-1), legs: [0, 2, 1], look: 1 }, { look: 1, nod: 1 },
  ],
  hello: [{ R: ['wave'], mouth: 'smile' }, { R: ['wave', 1, -1], mouth: 'smile', eyes: 'happy' }],
  listen: [{ R: ['wave', 1], look: 1, mouth: 'small' }, { R: ['wave', 1], look: 1, nod: 1, mouth: 'small' }],
  talk: [{ R: ['wave'], look: 1, mouth: 'open' }, { L: ['wave'], look: 1, mouth: 'flat' }],
  think: [
    { L: ['hold'], R: ['hold'], screen: [6, 3, 5], eyes: 'down', look: -1 },
    { L: ['hold'], R: ['hold'], screen: [3, 6, 4], eyes: 'down', look: 1 },
  ],
  hop: [{ jump: 2, eyes: 'wide', mouth: 'open' }],
  cheer: [{ L: ['up'], R: ['up'], eyes: 'happy', mouth: 'smile' }, { L: ['up'], R: ['up'], jump: 2, eyes: 'happy', mouth: 'open' }],
  dance: [{ L: ['up'], legs: [0, 2, 0], eyes: 'happy', mouth: 'smile' }, { R: ['up'], legs: [2, 0, 0], nod: 1, eyes: 'happy', mouth: 'smile' }],
  shake: [{ look: -1, eyes: 'wince', mouth: 'small' }, { look: 1, eyes: 'wince', mouth: 'small' }],
  care: [{ L: ['hold'], R: ['hold'], nod: 1, eyes: 'down', mouth: 'small' }, { L: ['hold'], R: ['hold'], nod: 2, eyes: 'down', mouth: 'small' }],
};

function png(w, h, rgba) {
  const crcT = Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; });
  const crc = b => { let c = ~0; for (const v of b) c = crcT[(c ^ v) & 255] ^ (c >>> 8); return ~c >>> 0; };
  const chunk = (type, data) => {
    const body = Buffer.concat([Buffer.from(type), data]), out = Buffer.alloc(body.length + 8);
    out.writeUInt32BE(data.length, 0); body.copy(out, 4); out.writeUInt32BE(crc(body), body.length + 4);
    return out;
  };
  const head = Buffer.alloc(13); head.writeUInt32BE(w, 0); head.writeUInt32BE(h, 4); head.set([8, 6, 0, 0, 0], 8);
  const raw = Buffer.alloc((w * 4 + 1) * h);
  for (let y = 0; y < h; y++) Buffer.from(rgba.buffer, y * w * 4, w * 4).copy(raw, y * (w * 4 + 1) + 1);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', head), chunk('IDAT', deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]);
}

const names = Object.keys(ANIM), cols = Math.max(...names.map(n => ANIM[n].length));
const W = cols * CELL, H = names.length * CELL, sheet = new Uint8Array(W * H * 4);
names.forEach((n, r) => ANIM[n].forEach((opt, c) => {
  const f = frame(opt);
  for (let y = 0; y < CELL; y++) sheet.set(f.subarray(y * CELL * 4, (y + 1) * CELL * 4), ((r * CELL + y) * W + c * CELL) * 4);
}));
mkdirSync('public/sprites', { recursive: true });
writeFileSync('public/sprites/silver.png', png(W, H, sheet));
writeFileSync('public/sprites/silver.json', JSON.stringify({ cell: CELL, rows: Object.fromEntries(names.map((n, r) => [n, { row: r, frames: ANIM[n].length }])) }, null, 2) + '\n');
console.log(W, H, names.join(' '));
