// API 키가 없을 때 쓰는 데모. AI 없이 미리 확인해 둔 곡에서 고른다.
import { searchLink } from './youtube.js';
import { titleKey } from './rules.js';

// [장르, 분위기, 곡명, 가수, 영상, 이유]
const POOL = [
  ['rap', 'down', 'Born Hater', '에픽하이', '3s1jaFDrp5M', '다 꼴 보기 싫은 기분에 맞춰 독하게 시작해요.'],
  ['rap', 'up', 'METEOR', '창모', 'lOrU0MH0bMk', '제대로 떴다는 기분으로 들어요.'],
  ['rap', 'calm', 'Aqua Man', '빈지노', 'CDw9DpL_gNk', '힘을 빼고 누워서 듣기 좋아요.'],
  ['korean', 'down', '싸구려 커피', '장기하와 얼굴들', 'bL-ueHzY2yM', '구질구질한 기분을 덤덤하게 받아줘요.'],
  ['korean', 'up', '챔피언', '싸이', 'i1hT1vHx5e8', '다 같이 뛰면서 들어요.'],
  ['korean', 'calm', '수고했어, 오늘도', '옥상달빛', 'U3e4AOd-DzE', '아무도 몰라준 고생을 알아줘요.'],
  ['jpop', 'down', 'クリスマスソング (크리스마스 송)', 'back number', 'e7u2aPzWmU4', '혼자 마음 졸이는 사람의 노래예요.'],
  ['jpop', 'up', 'アイドル (아이돌)', 'YOASOBI', 'ZRtdQ81jPUQ', '주인공이 된 것 같은 기분을 내요.'],
  ['jpop', 'calm', '死ぬのがいいわ (시누노가 이이와)', '후지이 카제', 'dawrQnvwMTY', '나른하게 분위기에 잠기기 좋아요.'],
  ['pop', 'down', 'Bad Day', 'Daniel Powter', 'gH476CxJxfg', '그냥 안 풀리는 날이라고 가볍게 넘겨줘요.'],
  ['pop', 'up', 'Warriors', 'Imagine Dragons', 'fmI_Ndrxy14', '이긴 날의 하이라이트에 깔릴 노래예요.'],
  ['pop', 'calm', 'The Lazy Song', 'Bruno Mars', 'fLexgOxsZu0', '아무것도 안 해도 되는 핑계를 만들어 줘요.'],
  ['kpop', 'down', '한 페이지가 될 수 있게', 'DAY6', 'vnS_jn2uibs', '마지막은 밝게 끝내요.'],
  ['kpop', 'up', 'POP/STARS', 'K/DA', 'UOxkGD8qRB4', '자신감이 끝까지 차오르는 곡이에요.'],
  ['kpop', 'calm', 'Power Up', '레드벨벳', 'aiHSVQy9xN8', '쉬었으면 이제 충전할 차례예요.'],
].map(([genre, mood, title, artist, videoId, reason]) => ({ genre, mood, title, artist, videoId, reason }));

// 실제 모드에서 기다리는 화면을 데모에서도 볼 수 있게 흉내 낸다.
export async function demoSteps(onStep) {
  for (const s of ['기분을 읽고 있어요', '전에 나온 곡을 확인하고 있어요', '노래를 고르고 있어요', '순서를 맞추고 있어요']) {
    onStep(s);
    await new Promise(r => setTimeout(r, 700));
  }
}

const MOODS = { down: '답답하거나 화난 기분', up: '신나고 뿌듯한 기분', calm: '쉬고 싶은 기분' };

export function demoMood(text) {
  if (/신나|합격|찍었|이겼|좋아|최고|행복|기뻐|끝났/.test(text) && !/안\s*(신나|좋)/.test(text)) return 'up';
  if (/쉬|피곤|감기|졸려|잔잔|나른|아파/.test(text)) return 'calm';
  return 'down';
}

export function demoPlaylist({ text, direction, feedback, slots, recent, disliked, kept }) {
  const mood = demoMood(feedback && !feedback.startsWith('이 노래') ? feedback : text);
  const never = new Set([...disliked, ...kept].map(s => titleKey(s.title)));
  const old = new Set(recent.map(s => titleKey(s.title)));
  const justNow = new Set(recent.slice(-5).map(s => titleKey(s.title)));
  const songs = slots.map(g => {
    const all = POOL.filter(s => s.genre === g && !never.has(titleKey(s.title)));
    const fresh = all.filter(s => !old.has(titleKey(s.title)));
    // 데모는 곡이 적어서 기록보다 기분을 우선한다. 바꿀 때는 방금 나온 곡만 꼭 피한다.
    const revising = slots.length < 5;
    const usable = revising ? all.filter(s => !justNow.has(titleKey(s.title))) : all;
    const inMood = usable.filter(s => s.mood === mood);
    return inMood[0] ?? fresh[0] ?? usable[0] ?? all[0];
  }).filter(Boolean).map(({ mood: _, ...s }) => ({ ...s, checked: true, label: '', link: searchLink(s.title, s.artist) }));
  if (direction === 'shift' && !feedback) songs.reverse();
  const trace = [{ tool: '데모', what: '', why: 'API 키가 없어서', ok: true, result: `AI와 유튜브 검색 없이 준비된 15곡에서 ${songs.length}곡을 고름` }];
  return { mood: MOODS[mood], support: false, partial: false, quota: false, songs, trace };
}
