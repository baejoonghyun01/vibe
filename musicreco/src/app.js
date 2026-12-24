import http from 'node:http';
import { createHash, timingSafeEqual } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { GENRES, looksLikeCrisis, pickJpopMode } from './rules.js';
import { runAgent, resolveSong } from './agent.js';
import { demoPlaylist, demoSteps } from './demo.js';
import { GeminiError } from './gemini.js';

const FILES = {
  '/': ['index.html', 'text/html'], '/clean.css': ['clean.css', 'text/css'],
  '/dot': ['dot.html', 'text/html'], '/dot.css': ['dot.css', 'text/css'], '/dot.js': ['dot.js', 'text/javascript'],
  '/app.js': ['app.js', 'text/javascript'],
};
export const HEADERS = {
  'Content-Security-Policy': "default-src 'none'; script-src 'self' https://www.youtube.com; style-src 'self' https://cdn.jsdelivr.net; font-src https://cdn.jsdelivr.net; connect-src 'self'; img-src 'self' data: https://i.ytimg.com; frame-src https://www.youtube.com; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
  // 이 앱과 안에 든 유튜브 플레이어 모두 카메라, 마이크, 위치, 화면 공유를 요청할 수 없다.
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=(), display-capture=()',
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'strict-origin-when-cross-origin', // 유튜브 플레이어는 Referer가 없으면 오류 153을 낸다.
  'Cache-Control': 'no-store',
};

class BadRequest extends Error {}
const text = (v, max) => (typeof v === 'string' ? v.trim().slice(0, max) : '');
const song = s => ({ genre: GENRES.includes(s?.genre) ? s.genre : '', title: text(s?.title, 150), artist: text(s?.artist, 150) });
const songs = (v, max) => (Array.isArray(v) ? v : []).slice(-max).map(song).filter(s => s.title);

async function readJson(req) {
  if (!/^application\/json/.test(req.headers['content-type'] ?? '')) throw new BadRequest('JSON만 받을 수 있어요.');
  const parts = [];
  let size = 0;
  for await (const c of req) {
    if ((size += c.length) > 64_000) throw new BadRequest('요청이 너무 커요.');
    parts.push(c);
  }
  try {
    const v = JSON.parse(Buffer.concat(parts).toString('utf8'));
    if (v && typeof v === 'object') return v;
  } catch { /* 아래에서 처리 */ }
  throw new BadRequest('요청을 읽을 수 없어요.');
}

const hash = s => createHash('sha256').update(s).digest();
function sameCode(given, code) {
  try { return timingSafeEqual(hash(decodeURIComponent(given ?? '')), hash(code)); } catch { return false; }
}

export const createApp = deps => http.createServer(createHandler(deps));

// hosts: localhost 말고 허용할 주소. code: 접속 비밀번호. 정의하지 않으면 묻지 않고, 빈 값이면 모두 막는다.
export function createHandler({ ask, youtube, random = Math.random, hosts = [], code }) {
  const mode = !ask ? 'demo' : youtube ? 'full' : 'links';

  async function playlist(b, onStep) {
    const slots = Array.isArray(b.slots) ? GENRES.filter(g => b.slots.includes(g)) : GENRES;
    const req = {
      text: text(b.text, 300), feedback: text(b.feedback, 100), slots,
      direction: ['empathy', 'shift'].includes(b.direction) ? b.direction : 'auto',
      recent: songs(b.recent, 40), disliked: songs(b.disliked, 200), kept: songs(b.kept, 5),
    };
    if (!req.text) throw new BadRequest('지금 상황을 한 문장으로 적어 주세요.');
    if (!slots.length) throw new BadRequest('바꿀 곡이 없어요.');
    // 위험 신호가 있으면 AI를 부르기 전에 도움받을 곳부터 안내한다.
    if (b.supportSeen !== true && looksLikeCrisis(req.text + ' ' + req.feedback)) return { support: true, songs: [] };
    const jpopMode = pickJpopMode(random);
    if (mode === 'demo' && onStep) await demoSteps(onStep);
    const out = mode === 'demo' ? demoPlaylist(req) : await runAgent(req, { ask, youtube, jpopMode, onStep });
    return { ...out, support: out.support && b.supportSeen !== true, jpopMode };
  }

  async function resolve(b) {
    const s = { ...song(b.song), reason: text(b.song?.reason, 300) };
    if (!s.title || !s.genre) throw new BadRequest('곡 정보가 없어요.');
    const k = b.song.backup;
    if (k) s.backup = { title: text(k.title, 150), artist: text(k.artist, 150), reason: text(k.reason, 300) };
    const exclude = (Array.isArray(b.exclude) ? b.exclude : []).filter(x => typeof x === 'string').slice(0, 20);
    return resolveSong(s, exclude, { youtube, jpopMode: b.jpopMode === 'hidden' ? 'hidden' : 'famous' });
  }

  const routes = { '/api/playlist': playlist, '/api/resolve': resolve };

  const explain = e => {
    if (e instanceof BadRequest) return [400, e.message];
    if (e instanceof GeminiError) return [502, e.message];
    console.error(e.message);
    return [500, '문제가 생겼어요. 잠시 뒤 다시 시도해 주세요.'];
  };

  return async (req, res) => {
    const send = (code, body, type = 'application/json') => {
      res.writeHead(code, { ...HEADERS, 'Content-Type': type + '; charset=utf-8' });
      res.end(type === 'application/json' ? JSON.stringify(body) : body);
    };
    try {
      // 다른 사이트가 이 서버를 몰래 부르지 못하게 한다.
      const host = req.headers.host ?? '';
      if (!/^(localhost|127\.0\.0\.1)(:\d+)?$/.test(host) && !hosts.includes(host)) return send(403, { error: '허용되지 않은 주소예요.' });
      const path = new URL(req.url, 'http://localhost').pathname;
      if (req.method === 'GET' && path === '/api/status') return send(200, { mode });
      if (req.method === 'GET' && Object.hasOwn(FILES, path)) {
        const [file, type] = FILES[path];
        return send(200, await readFile(new URL('../public/' + file, import.meta.url)), type);
      }
      if (req.method === 'POST' && Object.hasOwn(routes, path)) {
        if (req.headers.origin && ![`http://${host}`, `https://${host}`].includes(req.headers.origin)) return send(403, { error: '허용되지 않은 요청이에요.' });
        if (code === '') return send(503, { error: '접속 비밀번호가 아직 설정되지 않았어요.' });
        if (code && !sameCode(req.headers['x-demo-code'], code)) return send(401, { error: '비밀번호가 맞지 않아요.' });
        const body = await readJson(req);
        if (req.headers.accept !== 'application/x-ndjson') return send(200, await routes[path](body));
        // 진행 상황을 한 줄씩 보내고 마지막 줄에 결과를 보낸다.
        res.writeHead(200, { ...HEADERS, 'Content-Type': 'application/x-ndjson; charset=utf-8' });
        const line = v => res.write(JSON.stringify(v) + '\n');
        try { line({ result: await routes[path](body, step => line({ step })) }); } catch (e) { line({ error: explain(e)[1] }); }
        return res.end();
      }
      send(404, { error: '없는 주소예요.' });
    } catch (e) {
      const [status, error] = explain(e);
      send(status, { error });
    }
  };
}
