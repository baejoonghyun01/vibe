import { fileURLToPath } from 'node:url';
import { createApp } from './src/app.js';
import { createGemini } from './src/gemini.js';
import { createYoutube } from './src/youtube.js';

const { GEMINI_API_KEY, YOUTUBE_API_KEY, GEMINI_MODEL, PORT } = process.env;
const port = Number(PORT) || 3058;
const ask = GEMINI_API_KEY ? createGemini({ key: GEMINI_API_KEY, model: GEMINI_MODEL || 'gemini-3.8-flash,gemini-3.5-flash-lite' }) : null;
const youtube = YOUTUBE_API_KEY
  ? createYoutube({ key: YOUTUBE_API_KEY, cacheFile: fileURLToPath(new URL('.cache/youtube.json', import.meta.url)) })
  : null;

const server = createApp({ ask, youtube });
server.on('error', e => {
  console.error(e.code === 'EADDRINUSE' ? `${port}번 포트를 이미 쓰고 있어요. .env의 PORT를 바꿔 주세요.` : e.message);
  process.exit(1);
});
server.listen(port, '127.0.0.1', () => {
  console.log(`http://localhost:${port} 에서 실행 중`);
  if (!ask) console.log('GEMINI_API_KEY가 없어 데모 모드로 실행해요.');
  else if (!youtube) console.log('YOUTUBE_API_KEY가 없어 재생 대신 유튜브 링크를 보여 줘요.');
});
