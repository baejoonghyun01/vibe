import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import http from 'node:http';
import { createApp, HEADERS } from '../src/app.js';

async function serve(t, deps) {
  const app = createApp(deps);
  await new Promise(r => app.listen(0, '127.0.0.1', r));
  t.after(() => app.close());
  return app.address().port;
}
const send = (port, headers = {}) => new Promise((resolve, reject) => {
  const req = http.request({ port, host: '127.0.0.1', path: '/api/playlist', method: 'POST', headers: { 'Content-Type': 'application/json', ...headers } }, res => { res.resume(); resolve(res.statusCode); });
  req.on('error', reject);
  req.end(JSON.stringify({ text: '졌다' }));
});

test('배포: 비밀번호가 맞아야 추천하고, 정하지 않았으면 막는다', async t => {
  const port = await serve(t, { code: '한글 code' });
  assert.equal(await send(port), 401);
  assert.equal(await send(port, { 'X-Demo-Code': 'wrong' }), 401);
  assert.equal(await send(port, { 'X-Demo-Code': '%' }), 401);
  assert.equal(await send(port, { 'X-Demo-Code': encodeURIComponent('한글 code') }), 200);
  assert.equal(await send(await serve(t, { code: '' }), { 'X-Demo-Code': '' }), 503);
  assert.equal(await send(await serve(t, {})), 200);
});

test('배포: 정해 둔 주소만 받는다', async t => {
  const port = await serve(t, { hosts: ['mood.example'] });
  assert.equal(await send(port, { Host: 'mood.example', Origin: 'https://mood.example' }), 200);
  assert.equal(await send(port, { Host: 'mood.example', Origin: 'https://evil.example' }), 403);
  assert.equal(await send(port, { Host: 'evil.example' }), 403);
});

test('배포: Vercel 화면에도 같은 보안 헤더를 쓰고, 키 파일은 올리지 않는다', async () => {
  const config = JSON.parse(await readFile(new URL('../vercel.json', import.meta.url), 'utf8'));
  assert.deepEqual(Object.fromEntries(config.headers[0].headers.map(h => [h.key, h.value])), HEADERS);
  const ignored = (await readFile(new URL('../.vercelignore', import.meta.url), 'utf8')).split(/\r?\n/);
  assert.ok(ignored.includes('.env') && ignored.includes('.env.*'));
});
