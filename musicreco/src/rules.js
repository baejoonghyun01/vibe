// 선곡 규칙. AI의 답을 믿지 않고 여기서 검사한다.
export const GENRES = ['rap', 'korean', 'pop', 'jpop', 'kpop'];
export const FAMOUS_VIEWS = 50_000_000;
export const FAMOUS_RATIO = 0.7;

export const norm = s => String(s ?? '').normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');

// "宿命 (숙명)" 과 "宿命" 을 같은 곡으로 본다.
export const titleKey = t => {
  const s = String(t ?? '').normalize('NFKC');
  return norm(s.replace(/[([{].*?[)\]}]/g, '')) || norm(s);
};
export const songKey = (title, artist) => `${titleKey(title)}|${titleKey(artist)}`;

export const pickJpopMode = (random = Math.random) => (random() < FAMOUS_RATIO ? 'famous' : 'hidden');

export function jpopLabel(mode, views) {
  if (views == null) return '';
  if (views >= FAMOUS_VIEWS) return '유명한 곡';
  return mode === 'hidden' ? '숨은 곡' : '';
}

const CRISIS = /자살|자해|죽고\s*싶|죽어\s*버리|목숨을?\s*끊|살기\s*싫|사라지고\s*싶|유서/;
export const looksLikeCrisis = text => CRISIS.test(text);

// 문제가 있으면 AI에게 돌려줄 설명 목록을 만든다.
export function checkPlaylist(songs, { slots, recent = [], disliked = [], kept = [] }) {
  if (!Array.isArray(songs)) return ['songs 배열이 필요합니다.'];
  const errors = [];
  const got = songs.map(s => s?.genre).sort().join();
  if (got !== [...slots].sort().join()) {
    errors.push(`장르는 정확히 [${slots.join(', ')}]에서 한 곡씩이어야 합니다. 받은 값: [${songs.map(s => s?.genre).join(', ')}]`);
  }
  const blocked = new Map();
  for (const [list, why] of [[recent, '최근에 나온 곡'], [disliked, '사용자가 싫어하는 곡'], [kept, '이미 목록에 있는 곡']]) {
    for (const s of list) blocked.set(titleKey(s.title), why);
  }
  const seen = new Set();
  for (const s of songs) {
    if (!s?.title || !s?.artist || !s?.reason) {
      errors.push('모든 곡에 title, artist, reason이 있어야 합니다.');
      continue;
    }
    const k = titleKey(s.title);
    if (blocked.has(k)) errors.push(`"${s.title}"은(는) ${blocked.get(k)}이라 쓸 수 없습니다.`);
    if (seen.has(k)) errors.push(`"${s.title}"이(가) 중복됩니다.`);
    seen.add(k);
  }
  return errors;
}
