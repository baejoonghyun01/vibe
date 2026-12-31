import test from 'node:test';
import assert from 'node:assert/strict';
import { GENRES, checkPlaylist, jpopLabel, looksLikeCrisis, pickJpopMode, titleKey } from '../src/rules.js';
import { rank, playable, seconds, createYoutube, QuotaError } from '../src/youtube.js';
import { runAgent, resolveSong } from '../src/agent.js';
import { createGemini } from '../src/gemini.js';
import { createApp } from '../src/app.js';
import { mkdtemp, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const five = () => GENRES.map(g => ({ genre: g, title: `T ${g}`, artist: `A ${g}`, reason: '이유', backup: { title: `B ${g}`, artist: `BA ${g}`, reason: '예비' } }));
const base = { text: '졌다', direction: 'auto', feedback: '', slots: GENRES, recent: [], disliked: [], kept: [] };
const call = (name, args = {}) => ({ type: 'function_call', id: name + Math.random(), name, arguments: args });
const script = turns => { const seen = []; const ask = async a => { seen.push(structuredClone(a.input)); return turns.shift() ?? []; }; return { ask, seen }; };
const okTube = { find: async t => [{ id: 'id-' + t, views: 10 }], trendingJapan: async () => [] };
const results = input => input.filter(s => s.type === 'function_result').map(s => JSON.parse(s.result[0].text));

test('장르, 중복, 기록을 검사한다', () => {
  assert.deepEqual(checkPlaylist(five(), base), []);
  assert.equal(checkPlaylist(five().slice(1), base).length, 1);
  assert.match(checkPlaylist(five(), { ...base, disliked: [{ title: 't POP' }] })[0], /싫어하는/);
  const dup = five(); dup[1].title = dup[0].title + ' (한국어)';
  assert.match(checkPlaylist(dup, base)[0], /중복/);
  assert.equal(titleKey('宿命 (숙명)'), titleKey('宿命'));
});

test('J-pop 비율과 표시', () => {
  assert.equal(pickJpopMode(() => 0.69), 'famous');
  assert.equal(pickJpopMode(() => 0.7), 'hidden');
  assert.equal(jpopLabel('hidden', 100), '숨은 곡');
  assert.equal(jpopLabel('hidden', 60_000_000), '유명한 곡');
  assert.equal(jpopLabel('famous', 100), '');
});

test('위험 신호와 평범한 욕설을 구분한다', () => {
  assert.ok(looksLikeCrisis('그냥 죽고 싶다'));
  assert.ok(!looksLikeCrisis('여자친구도 없고 취업도 안되고 좆같네'));
});

const vid = (id, title, extra = {}) => ({
  id, snippet: { title, channelTitle: 'ch' }, status: { embeddable: true, privacyStatus: 'public' },
  contentDetails: { duration: 'PT3M30S' }, statistics: { viewCount: '5' }, ...extra,
});
test('재생할 수 없는 영상과 커버를 거른다', () => {
  assert.equal(seconds('PT1H2M3S'), 3723);
  assert.ok(!playable(vid('a', 'x', { status: { embeddable: false, privacyStatus: 'public' } })));
  assert.ok(!playable(vid('a', 'x', { contentDetails: { duration: 'PT3M', regionRestriction: { blocked: ['KR'] } } })));
  const got = rank([vid('cover', 'Bad Day Daniel Powter cover'), vid('other', '전혀 다른 영상'), vid('mv', 'Daniel Powter - Bad Day (Official)')], 'Bad Day', 'Daniel Powter');
  assert.equal(got[0].id, 'mv');
  assert.ok(!got.some(v => v.id === 'other'));
  // 가수만 같은 다른 노래는 쓰지 않는다. 실제로 '취중진담 - Epik High'에 '술이 달다' 영상이 붙은 적이 있다.
  assert.deepEqual(rank([vid('wrong', 'EPIK HIGH (에픽하이) - 술이 달다 (LOVE DRUNK)')], '취중진담', 'Epik High'), []);
  assert.equal(rank([vid('en', 'BSS (SEVENTEEN) Just Do It Official MV')], '거침없이 (Just do it)', 'BSS')[0].id, 'en');
  assert.equal(rank([vid('ja', 'あいみょん - マリーゴールド')], 'マリーゴールド (마리골드)', 'Aimyon')[0].id, 'ja');
});

test('에이전트: 규칙을 어기면 고치고, 첫 두 곡을 확인한 뒤 확정한다', async () => {
  const s = five();
  const { ask, seen } = script([
    [call('get_history'), call('set_playlist', { mood: 'm', needs_support: false, songs: s })],
    [call('search_song', s[0]), call('search_song', s[1])],
    [call('set_playlist', { mood: '화남', needs_support: false, songs: s })],
  ]);
  const r = await runAgent(base, { ask, youtube: okTube, jpopMode: 'famous' });
  assert.equal(r.songs.length, 5);
  assert.equal(r.songs[0].videoId, 'id-T rap');
  assert.equal(r.songs[2].checked, false);
  assert.match(results(seen[1])[1].errors[0], /search_song/);
});

test('에이전트: 호출 한도를 넘으면 찾은 곡만 준다', async () => {
  let n = 0;
  const ask = async () => { n++; return [call('search_song', five()[0])]; };
  const r = await runAgent(base, { ask, youtube: okTube, jpopMode: 'famous' });
  assert.equal(n, 12);
  assert.ok(r.partial);
  assert.equal(r.songs.length, 1);
});

test('에이전트: 시간을 넘겨도 찾은 곡을 준다', async () => {
  let n = 0;
  const ask = ({ signal }) => n++ ? new Promise((_, no) => signal.addEventListener('abort', () => no(signal.reason))) : Promise.resolve([call('search_song', five()[0])]);
  const keepAlive = setTimeout(() => {}, 1000);
  const r = await runAgent(base, { ask, youtube: okTube, jpopMode: 'famous', timeLimit: 50 });
  clearTimeout(keepAlive);
  assert.ok(r.partial);
});

test('에이전트: 검색 한도를 넘으면 링크로 확정한다', async () => {
  const s = five();
  const { ask } = script([[call('search_song', s[0])], [call('set_playlist', { mood: 'm', needs_support: false, songs: s })]]);
  const r = await runAgent(base, { ask, jpopMode: 'famous', youtube: { find: async () => { throw new QuotaError('x'); } } });
  assert.ok(r.quota);
  assert.equal(r.songs[0].videoId, null);
  assert.match(r.songs[0].link, /^https:\/\/www\.youtube\.com\/results/);
});

test('실패한 영상은 빼고, 없으면 예비 곡으로 바꾼다', async () => {
  const s = five()[0];
  const youtube = { find: async t => (t === 'T rap' ? [{ id: 'bad', views: 1 }] : [{ id: 'good', views: 1 }]) };
  assert.equal((await resolveSong(s, [], { youtube })).videoId, 'bad');
  const r = await resolveSong(s, ['bad'], { youtube });
  assert.equal(r.videoId, 'good');
  assert.equal(r.title, 'B rap');
});

test('유튜브: 결과를 저장해 다시 검색하지 않고, 한도 초과를 구분한다', async () => {
  const cacheFile = join(await mkdtemp(join(tmpdir(), 'dj-')), 'c.json');
  let n = 0;
  const fetch = async (url, o) => {
    n++;
    assert.ok(!url.includes('KEY'));
    assert.equal(o.headers['X-Goog-Api-Key'], 'KEY');
    return Response.json({ items: url.includes('/search') ? [{ id: { videoId: 'v1' } }] : [vid('v1', 'Bad Day')] });
  };
  await createYoutube({ key: 'KEY', cacheFile, fetch }).find('Bad Day', 'Daniel Powter');
  const again = await createYoutube({ key: 'KEY', cacheFile, fetch }).find('Bad Day', 'Daniel Powter');
  assert.equal(n, 2);
  assert.equal(again[0].id, 'v1');
  assert.ok(!(await readFile(cacheFile, 'utf8')).includes('KEY'));
  const over = createYoutube({ key: 'KEY', cacheFile, fetch: async () => Response.json({ error: { errors: [{ reason: 'quotaExceeded' }] } }, { status: 403 }) });
  await assert.rejects(over.find('Other', 'X'), QuotaError);
});

test('Gemini: 저장하지 않도록 요청하고 한도 오류를 알려 준다', async () => {
  let sent;
  const ok = createGemini({ key: 'KEY', model: 'm', fetch: async (_, o) => { sent = JSON.parse(o.body); return Response.json({ steps: [{ type: 'function_call' }] }); } });
  assert.equal((await ok({ system: 's', input: [], tools: [] })).length, 1);
  assert.equal(sent.store, false);
  const limited = createGemini({ key: 'KEY', model: 'm', fetch: async () => Response.json({}, { status: 429 }) });
  await assert.rejects(limited({}), /한도/);
});

test('서버: 데모 추천, 위험 신호 안내, 잘못된 요청 차단', async t => {
  const app = createApp({});
  await new Promise(r => app.listen(0, '127.0.0.1', r));
  t.after(() => app.close());
  const url = `http://127.0.0.1:${app.address().port}`;
  const post = (body, headers = {}) => fetch(url + '/api/playlist', { method: 'POST', headers: { 'Content-Type': 'application/json', ...headers }, body: JSON.stringify(body) });

  const situations = ['크리스마스인데 여자친구도 없고 취업도 안되고 좆같네', '오늘 롤 다이야 찍었다잉', '풋살하다 감기걸렸다', '그냥 그래', '시험 끝났다', '퇴사했는데 시원한데 불안해', '정글 때문에 졌다', '코인 폭락', '피곤하다', '친구랑 싸웠다'];
  for (const s of situations) {
    const r = await (await post({ text: s })).json();
    assert.deepEqual(r.songs.map(x => x.genre).sort(), [...GENRES].sort(), s);
    assert.ok(r.songs[0].videoId);
  }
  const first = await (await post({ text: '졌다' })).json();
  const next = await (await post({ text: '졌다', slots: ['rap'], recent: first.songs })).json();
  assert.equal(next.songs.length, 1);
  assert.notEqual(next.songs[0].title, first.songs.find(s => s.genre === 'rap').title);

  const all = ['졌다', '이겼다', '피곤하다'];
  let seen = [];
  for (const s of all) seen = seen.concat((await (await post({ text: s })).json()).songs);
  const up = await (await post({ text: '피곤하다', feedback: '더 신나게', slots: ['pop', 'kpop'], recent: seen })).json();
  assert.deepEqual(up.songs.map(s => s.title), ['Warriors', 'POP/STARS']);
  const again = await (await post({ text: '롤 다이야 찍었다', recent: (await (await post({ text: '롤 다이야 찍었다' })).json()).songs })).json();
  assert.equal(again.songs[0].title, 'METEOR');

  assert.deepEqual((await (await post({ text: '죽고 싶다' })).json()).songs, []);
  assert.equal((await (await post({ text: '죽고 싶다', supportSeen: true })).json()).songs.length, 5);
  const lines = (await (await post({ text: '졌다' }, { Accept: 'application/x-ndjson' })).text()).trim().split('\n').map(l => JSON.parse(l));
  assert.ok(lines[0].step);
  assert.equal(lines.at(-1).result.songs.length, 5);
  for (const p of ['/', '/dot', '/dot.js', '/clean.css']) {
    const res = await fetch(url + p);
    assert.equal(res.status, 200);
    assert.match(res.headers.get('permissions-policy'), /camera=\(\), microphone=\(\)/);
  }
  assert.equal((await post({ text: ' ' })).status, 400);
  assert.equal((await post({ text: 'x' }, { Origin: 'https://evil.example' })).status, 403);
  assert.equal((await fetch(url + '/.env')).status, 404);
  assert.equal((await fetch(url + '/..%2f.env')).status, 404);
});
