// 8일차 '실행 테스트' 다섯 가지 상황. Gemini와 유튜브는 가짜로 바꿔 서버 전체를 확인한다.
import test from 'node:test';
import assert from 'node:assert/strict';
import { GENRES } from '../src/rules.js';
import { TOOLS } from '../src/agent.js';
import { createGemini } from '../src/gemini.js';
import { createApp } from '../src/app.js';

const songs = GENRES.map(g => ({ genre: g, title: `T ${g}`, artist: `A ${g}`, reason: '이유', backup: { title: `B ${g}`, artist: `BA ${g}`, reason: '예비' } }));
const call = (name, args = {}) => ({ type: 'function_call', id: name, name, arguments: args });
const finish = call('set_playlist', { mood: '답답함', needs_support: false, songs });
const okTube = { find: async t => [{ id: 'id-' + t, views: 1234 }], trendingJapan: async () => [] };
const turns = (...list) => async () => list.shift() ?? [];
const normal = () => turns([call('get_history')], [call('search_song', songs[0]), call('search_song', songs[1])], [finish]);

async function serve(t, deps) {
  const app = createApp(deps);
  await new Promise(r => app.listen(0, '127.0.0.1', r));
  t.after(() => app.close());
  const url = `http://127.0.0.1:${app.address().port}/api/playlist`;
  return (body, headers) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json', ...headers }, body: typeof body === 'string' ? body : JSON.stringify(body) });
}
const quiet = t => t.mock.method(console, 'error', () => {});

test('1. 정상 입력: 5곡과 이유, 도구 기록이 정해진 형식으로 나온다', async t => {
  const post = await serve(t, { ask: normal(), youtube: okTube });
  const r = await (await post({ text: '취업이 안 돼서 답답하다' })).json();
  assert.deepEqual(r.songs.map(s => s.genre), GENRES);
  assert.ok(r.songs.every(s => s.title && s.artist && s.reason && s.link));
  assert.deepEqual(r.trace.map(x => x.tool), ['get_history', 'search_song', 'search_song', 'set_playlist']);
  assert.ok(r.trace.every(x => x.ok && x.why && x.result));
  assert.equal(r.trace[1].what, 'T rap - A rap');
  assert.match(r.trace[1].result, /1,234회/);
  assert.ok(!JSON.stringify(r.trace).includes('취업'), '기록에 사용자 문장이 들어가면 안 된다');
});

test('1. 정상 입력: 데모는 AI를 쓰지 않았다고 기록에 밝힌다', async t => {
  const post = await serve(t, {});
  const r = await (await post({ text: '졌다' })).json();
  assert.equal(r.trace.length, 1);
  assert.match(r.trace[0].result, /AI와 유튜브 검색 없이/);
});

test('2. 빈 입력: AI를 부르지 않고 안내한다', async t => {
  const ask = t.mock.fn(normal());
  const post = await serve(t, { ask, youtube: okTube });
  for (const body of [{}, { text: '' }, { text: '  \n ' }]) {
    const res = await post(body);
    assert.equal(res.status, 400);
    assert.match((await res.json()).error, /한 문장으로/);
  }
  assert.equal(ask.mock.callCount(), 0);
});

test('3. 이상한 입력: 긴 문장은 300자로 자르고, 형식이 틀리면 거절한다', async t => {
  let prompt;
  const next = normal();
  const ask = a => { prompt ??= a.input[0].content[0].text; return next(); };
  const post = await serve(t, { ask, youtube: okTube });
  assert.equal((await post({ text: '가'.repeat(5000) })).status, 200);
  assert.equal(prompt.match(/가/g).length, 300);
  for (const body of ['{깨진 JSON', 'null', '"글자"', { text: 123 }, { text: ['a'] }, { text: 'x', slots: ['없는 장르'] }, { text: 'x', pad: 'a'.repeat(70_000) }]) {
    const res = await post(body);
    assert.equal(res.status, 400, JSON.stringify(body).slice(0, 40));
    assert.ok((await res.json()).error);
  }
  assert.equal((await post('a=1', { 'Content-Type': 'text/plain' })).status, 400);
});

test('4. 도구 실패: 유튜브가 안 되면 멈추지 않고, 실패를 기록에 남긴다', async t => {
  quiet(t);
  const youtube = { ...okTube, find: async title => { if (title === 'T rap') throw new Error('접속 실패'); return okTube.find(title); } };
  const swapped = songs.map((s, i) => (i ? s : { ...s, title: 'New rap' }));
  const ask = turns(
    [call('search_song', songs[0])],
    [call('search_song', swapped[0]), call('search_song', swapped[1])],
    [call('set_playlist', { mood: 'm', needs_support: false, songs: swapped })],
  );
  const r = await (await (await serve(t, { ask, youtube }))({ text: '졌다' })).json();
  assert.equal(r.songs.length, 5);
  assert.deepEqual(r.trace.map(x => x.ok), [false, true, true, true]);
  assert.match(r.trace[0].result, /조회에 실패/);
});

test('4. 도구 실패: Gemini가 안 되면 서버가 살아 있고 키 없이 안내한다', async t => {
  const log = quiet(t);
  const replies = [
    () => Response.json({ error: { message: 'API key not valid: SECRET' } }, { status: 400 }),
    () => Response.json({}, { status: 429 }),
    () => { throw new TypeError('fetch failed'); },
  ];
  for (const reply of replies) {
    const post = await serve(t, { ask: createGemini({ key: 'SECRET', model: 'm', fetch: async () => reply() }), youtube: okTube });
    const res = await post({ text: '졌다' });
    const body = await res.text();
    assert.ok(res.status >= 500);
    assert.ok(JSON.parse(body).error);
    assert.ok(!body.includes('SECRET'));
    const lines = (await (await post({ text: '졌다' }, { Accept: 'application/x-ndjson' })).text()).trim().split('\n').map(l => JSON.parse(l));
    assert.ok(lines.at(-1).error);
  }
  assert.ok(!JSON.stringify(log.mock.calls.map(c => c.arguments)).includes('SECRET'));
});

test('5. 승인: 저장과 삭제는 AI 도구에 없고, 도움 안내는 확인 전까지 AI를 부르지 않는다', async t => {
  assert.deepEqual(TOOLS.map(x => x.name), ['get_history', 'get_trending_jpop', 'search_song', 'set_playlist']);
  const ask = t.mock.fn(normal());
  const post = await serve(t, { ask, youtube: okTube });
  const r = await (await post({ text: '죽고 싶다' })).json();
  assert.equal(r.support, true);
  assert.deepEqual(r.songs, []);
  assert.equal(ask.mock.callCount(), 0);
  assert.equal((await (await post({ text: '죽고 싶다', supportSeen: true })).json()).songs.length, 5);
});

test('4. 도구 실패: 앞 모델이 붐비거나 느리면 다음 모델로 넘어가고, 1분 뒤 되돌아온다', async t => {
  quiet(t);
  let time = 0, used = [], first = () => Response.json({}, { status: 503 });
  const fetch = async (_, o) => {
    const { model } = JSON.parse(o.body);
    used.push(model);
    return model === 'big' ? first(o) : Response.json({ steps: ['ok'] });
  };
  const ask = createGemini({ key: 'K', model: 'big, lite', fetch, slow: 30, now: () => time });
  assert.deepEqual(await ask({}), ['ok']);
  await ask({});
  assert.deepEqual(used, ['big', 'lite', 'lite']);
  time = 60_000; used = [];
  first = o => new Promise((_, no) => o.signal.addEventListener('abort', () => no(o.signal.reason)));
  const alive = setTimeout(() => {}, 1000);
  assert.deepEqual(await ask({}), ['ok']);
  clearTimeout(alive);
  assert.deepEqual(used, ['big', 'lite']);
  const down = createGemini({ key: 'K', model: 'big,lite', fetch: async () => Response.json({}, { status: 429 }) });
  await assert.rejects(down({}), /한도/);
});

test('4. 도구 실패: 최근 곡은 유튜브에서 찾지 않고, 끝내 못 고르면 싫어하는 곡만 빼고 다시 권한다', async t => {
  const find = t.mock.fn(okTube.find);
  const ask = async () => [call('search_song', songs[0])];
  const post = await serve(t, { ask, youtube: { ...okTube, find } });
  const recent = songs.map(({ genre, title, artist }) => ({ genre, title, artist }));
  const r = await (await post({ text: '졌다', recent, disliked: [recent[1]] })).json();
  assert.equal(find.mock.callCount(), 0);
  assert.ok(r.partial);
  assert.deepEqual(r.songs.map(s => s.genre).sort(), ['jpop', 'kpop', 'pop', 'rap']);
  assert.match(r.trace.at(-1).result, /전에 나온 4곡/);
});

test('4. 도구 실패: 최근 곡을 또 고르면 한 번은 돌려보내고, 그다음엔 직전 5곡만 막는다', async t => {
  const recent = [...songs, ...GENRES.map(g => ({ genre: g, title: `New ${g}`, artist: 'N' }))].map(({ genre, title, artist }) => ({ genre, title, artist }));
  const retry = [call('search_song', songs[0]), call('search_song', songs[1])];
  const r = await (await (await serve(t, { ask: turns([finish], retry, [finish]), youtube: okTube }))({ text: '졌다', recent })).json();
  assert.equal(r.partial, false);
  assert.equal(r.songs.length, 5);
  assert.deepEqual(r.trace.map(x => x.ok), [false, true, true, true]);
  const again = songs.map(s => ({ ...s, title: `New ${s.genre}` }));
  const stuck = async () => [call('set_playlist', { mood: 'm', needs_support: false, songs: again })];
  const last = await (await (await serve(t, { ask: stuck, youtube: null }))({ text: '졌다', recent })).json();
  assert.ok(last.partial, '직전 5곡은 끝까지 막는다');
});
