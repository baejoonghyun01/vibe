import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { dirname } from 'node:path';
import { norm, titleKey, songKey } from './rules.js';

const API = 'https://www.googleapis.com/youtube/v3/';
const DAY = 86_400_000;
const KEEP = 29 * DAY; // 유튜브 정책상 30일 넘게 보관하지 않는다.
const BAD = /cover|커버|karaoke|노래방|カラオケ|reaction|리액션|instrumental|inst\.|\bmr\b|1\s*hour|1시간|nightcore|sped up|slowed|歌ってみた/i;

export class QuotaError extends Error {}

export const searchLink = (title, artist) =>
  'https://www.youtube.com/results?search_query=' + encodeURIComponent(`${title} ${artist}`);

export function seconds(iso) {
  const m = /^P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$/.exec(iso ?? '');
  return m ? (+m[1] || 0) * 86400 + (+m[2] || 0) * 3600 + (+m[3] || 0) * 60 + (+m[4] || 0) : 0;
}

export function playable(v, region = 'KR') {
  if (!v.status?.embeddable || v.status.privacyStatus !== 'public') return false;
  const r = v.contentDetails?.regionRestriction;
  if (r?.allowed && !r.allowed.includes(region)) return false;
  if (r?.blocked?.includes(region)) return false;
  const s = seconds(v.contentDetails?.duration);
  return s >= 60 && s <= 720;
}

// "거침없이 (Just do it)" 처럼 괄호 안에 다른 표기가 있으면 그것도 같은 곡명으로 본다.
const titleNames = title => [titleKey(title), ...[...String(title ?? '').matchAll(/[([{](.*?)[)\]}]/g)].map(m => norm(m[1]))].filter(x => x.length > 1 || x === titleKey(title)).filter(Boolean);

// 곡명이 맞는 영상만 남기고 그럴듯한 순서로 정렬한다. 가수만 맞으면 같은 가수의 다른 노래일 수 있어 뺀다.
export function rank(videos, title, artist) {
  const names = titleNames(title), a = titleKey(artist);
  const wantsVariant = BAD.test(`${title} ${artist}`);
  return videos
    .map((v, i) => {
      const name = norm(v.snippet?.title), channel = norm(v.snippet?.channelTitle);
      const hitT = names.some(t => name.includes(t));
      const hitA = a && (name.includes(a) || channel.includes(a));
      let score = (hitT ? 4 : 0) + (hitA ? 3 : 0) - i * 0.5;
      if (/official|공식|m\/?v|music video/i.test(v.snippet?.title ?? '')) score += 1;
      if (!wantsVariant && BAD.test(v.snippet?.title ?? '')) score -= 6;
      return { v, score, ok: hitT && playable(v) };
    })
    .filter(x => x.ok && x.score > 0)
    .sort((x, y) => y.score - x.score)
    .slice(0, 3)
    .map(({ v }) => ({ id: v.id, title: v.snippet.title, views: v.statistics?.viewCount == null ? null : Number(v.statistics.viewCount) }));
}

export function createYoutube({ key, cacheFile, fetch = globalThis.fetch, now = Date.now }) {
  let cache, saving = Promise.resolve();

  async function load() {
    if (cache) return cache;
    let saved = {};
    try { saved = JSON.parse(await readFile(cacheFile, 'utf8')); } catch { /* 첫 실행이거나 깨진 파일 */ }
    cache = Object.fromEntries(Object.entries(saved).filter(([, e]) => now() - e.at < KEEP));
    return cache;
  }
  function save() {
    saving = saving.then(async () => {
      await mkdir(dirname(cacheFile), { recursive: true });
      await writeFile(cacheFile, JSON.stringify(cache));
    }).catch(() => console.warn('검색 결과를 저장하지 못했어요.'));
    return saving;
  }

  async function call(path, params, signal) {
    const res = await fetch(API + path + '?' + new URLSearchParams(params), {
      headers: { 'X-Goog-Api-Key': key },
      signal: signal ?? AbortSignal.timeout(10_000),
    });
    if (res.ok) return res.json();
    const body = await res.json().catch(() => ({}));
    const reason = body.error?.errors?.[0]?.reason ?? '';
    if (res.status === 429 || /quota|rateLimit/i.test(reason)) throw new QuotaError('유튜브 검색 한도를 넘었어요.');
    throw new Error(`유튜브 요청 실패 (${res.status}${reason ? ' ' + reason : ''})`);
  }

  return {
    // 재생 가능한 후보를 최대 3개 돌려준다. 없으면 빈 배열.
    async find(title, artist, signal) {
      const c = await load(), k = songKey(title, artist), hit = c[k];
      const ttl = hit?.list.length ? KEEP : DAY;
      if (hit && now() - hit.at < ttl) return hit.list;
      const found = await call('search', {
        part: 'snippet', type: 'video', videoEmbeddable: 'true', maxResults: '8', regionCode: 'KR', q: `${title} ${artist}`,
      }, signal);
      const ids = (found.items ?? []).map(i => i.id?.videoId).filter(Boolean);
      let list = [];
      if (ids.length) {
        const info = await call('videos', { part: 'snippet,status,contentDetails,statistics', id: ids.join() }, signal);
        const byId = new Map((info.items ?? []).map(v => [v.id, v]));
        list = rank(ids.map(id => byId.get(id)).filter(Boolean), title, artist);
      }
      c[k] = { at: now(), list };
      await save();
      return list;
    },
    async trendingJapan(signal) {
      const c = await load(), hit = c['#trending-jp'];
      if (hit && now() - hit.at < DAY) return hit.list;
      const r = await call('videos', {
        part: 'snippet', chart: 'mostPopular', regionCode: 'JP', videoCategoryId: '10', maxResults: '20',
      }, signal);
      const list = (r.items ?? []).map(v => ({ title: v.snippet.title, channel: v.snippet.channelTitle }));
      c['#trending-jp'] = { at: now(), list };
      await save();
      return list;
    },
  };
}
