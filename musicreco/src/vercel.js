// Vercel에서 쓰는 입구. 화면 파일은 Vercel이 내보내고, 여기서는 /api 요청만 받는다.
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createHandler } from './app.js';
import { createGemini } from './gemini.js';
import { createYoutube } from './youtube.js';

const e = process.env;
export default createHandler({
  ask: e.GEMINI_API_KEY ? createGemini({ key: e.GEMINI_API_KEY, model: e.GEMINI_MODEL || 'gemini-3.8-flash,gemini-3.5-flash-lite' }) : null,
  youtube: e.YOUTUBE_API_KEY ? createYoutube({ key: e.YOUTUBE_API_KEY, cacheFile: join(tmpdir(), 'youtube.json') }) : null,
  hosts: [e.VERCEL_URL, e.VERCEL_BRANCH_URL, e.VERCEL_PROJECT_PRODUCTION_URL].filter(Boolean),
  // 비밀번호를 정하지 않으면 열어 두지 않고 막는다.
  code: e.DEMO_CODE ?? '',
});
