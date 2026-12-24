const $ = id => document.getElementById(id);
const GENRE = { rap: '랩', korean: '한국 노래', pop: '팝', jpop: 'J-pop', kpop: 'K-pop' };
const PLAYING = 1, ENDED = 0;
// 화면마다 다른 연출(도트 DJ 등)은 이 이벤트를 듣고 따로 처리한다.
const emit = (name, detail) => document.dispatchEvent(new CustomEvent('dj:' + name, { detail }));

const store = {
  get(k) { try { const v = JSON.parse(localStorage.getItem(k)); return Array.isArray(v) ? v : []; } catch { return []; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* 저장이 막힌 브라우저 */ } },
};
let recent = store.get('recent'), disliked = store.get('disliked');
let state = { text: '', direction: 'auto', songs: [], cur: -1, jpopMode: 'famous' };
let failed = [], mode = 'demo', busy = false, held = null, supportSeen = false, player = null, turn = 0;

const say = msg => { $('status').textContent = msg; };
const brief = ({ genre, title, artist }) => ({ genre, title, artist });

// 인터넷에 올린 앱은 비밀번호를 묻는다. 이 탭을 닫으면 잊는다.
let code = '';
try { code = sessionStorage.getItem('code') ?? ''; } catch { /* 저장이 막힌 브라우저 */ }
function askCode(message) {
  return new Promise(resolve => {
    const box = document.createElement('dialog'), form = document.createElement('form'), label = document.createElement('label');
    const input = document.createElement('input'), row = document.createElement('div'), ok = document.createElement('button');
    form.method = 'dialog';
    label.textContent = message;
    input.type = 'password';
    input.className = 'code';
    input.required = true;
    row.className = 'chips';
    ok.className = 'strong';
    ok.value = 'ok';
    ok.textContent = '들어가기';
    row.append(ok);
    label.append(input);
    form.append(label, row);
    box.append(form);
    box.onclose = () => { box.remove(); resolve(box.returnValue === 'ok' ? input.value : ''); };
    document.body.append(box);
    box.showModal();
  });
}
async function send(path, body, headers = {}) {
  for (let first = !code;; first = false) {
    const res = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json', ...(code && { 'X-Demo-Code': encodeURIComponent(code) }), ...headers }, body: JSON.stringify(body) });
    if (res.status !== 401) return res;
    code = await askCode(first ? '접속 비밀번호를 입력해 주세요.' : '비밀번호가 맞지 않아요. 다시 입력해 주세요.');
    if (!code) return res;
    try { sessionStorage.setItem('code', code); } catch { /* 저장이 막힌 브라우저 */ }
  }
}

async function post(path, body) {
  let res;
  try {
    res = await send(path, body);
  } catch { throw new Error('서버에 연결할 수 없어요. 서버가 켜져 있는지 확인해 주세요.'); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || '문제가 생겼어요.');
  return data;
}

// 진행 상황을 받으면서 결과를 기다린다.
async function pick(body) {
  let res;
  try {
    res = await send('/api/playlist', body, { Accept: 'application/x-ndjson' });
  } catch { throw new Error('서버에 연결할 수 없어요. 서버가 켜져 있는지 확인해 주세요.'); }
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || '문제가 생겼어요.');
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  for (let buf = '';;) {
    const { value, done } = await reader.read();
    if (done) throw new Error('연결이 끊겼어요. 다시 시도해 주세요.');
    const lines = (buf + value).split('\n');
    buf = lines.pop();
    for (const l of lines) {
      const m = JSON.parse(l);
      if (m.error) throw new Error(m.error);
      if (m.result) return m.result;
      say(m.step);
      emit('step', m.step);
    }
  }
}

function setBusy(on) {
  document.body.classList.toggle('busy', on);
  busy = on;
  document.querySelectorAll('#ask button, .now button, #listen, [data-say]').forEach(b => { b.disabled = on; });
}

// ---------- 유튜브 플레이어 ----------
const apiReady = new Promise((resolve, reject) => {
  window.onYouTubeIframeAPIReady = resolve;
  const s = document.createElement('script');
  s.src = 'https://www.youtube.com/iframe_api';
  s.onerror = reject;
  document.head.append(s);
  setTimeout(reject, 10000);
});
apiReady.catch(() => {});

function getPlayer(videoId) {
  player ??= apiReady.then(() => new Promise((resolve, reject) => {
    setTimeout(reject, 10000); // 프레임이 막히면 링크로 대신한다.
    const p = new YT.Player('player', {
      videoId,
      playerVars: { playsinline: 1, rel: 0 },
      events: { onReady: () => { document.querySelector('.screen').classList.add('ready'); resolve(p); }, onStateChange, onError },
    });
  })).catch(e => { player = null; throw e; });
  return player;
}

function onStateChange({ data }) {
  emit('state', data === PLAYING ? 'playing' : 'still');
  if (data === PLAYING && $('status').textContent.startsWith('재생 버튼')) say('');
  if (data === PLAYING) ensure(state.songs[state.cur + 1]);
  if (data === ENDED) play(state.cur + 1, true);
}

async function onError({ data }) {
  const i = state.cur, song = state.songs[i];
  if (!song?.videoId) return;
  if (data === 153) return say('유튜브 플레이어가 이 주소를 확인하지 못했어요. http://localhost 주소로 열어 주세요.');
  failed.push(song.videoId);
  song.videoId = null;
  song.checked = false;
  say('재생할 수 없는 영상이라 다른 영상을 찾고 있어요.');
  await play(i, true);
}

// ---------- 재생 목록 ----------
// 아직 확인하지 않은 곡의 영상을 찾는다. 서버가 예비 곡으로 바꿀 수도 있다.
function ensure(song) {
  if (!song || song.checked) return Promise.resolve();
  song.pending ??= post('/api/resolve', { song, exclude: failed, jpopMode: state.jpopMode })
    .then(r => { Object.assign(song, r); if (r.swapped) remember([song]); })
    .catch(() => { song.checked = true; song.videoId = null; })
    .finally(() => { song.pending = null; render(); });
  return song.pending;
}

async function play(i, auto, quiet) {
  const mine = ++turn;
  for (; i < state.songs.length; i++) {
    const song = state.songs[i];
    state.cur = i;
    render();
    await ensure(song);
    if (mine !== turn) return;
    if (!song.videoId) {
      // 자동으로 넘어가는 중이면 재생되는 곡이 나올 때까지 건너뛴다.
      if (auto && state.songs.slice(i + 1).some(s => s.videoId || !s.checked)) continue;
      const p = await player?.catch(() => null);
      p?.stopVideo();
      say('바로 재생할 수 없는 곡이에요. 링크로 들어 주세요.');
      return render();
    }
    render();
    if (!quiet) emit('song', song);
    try {
      const p = await getPlayer(song.videoId);
      if (mine !== turn) return;
      if (auto) p.loadVideoById(song.videoId); else p.cueVideoById(song.videoId);
      say(auto ? '' : '재생 버튼을 누르면 시작해요.');
    } catch {
      if (mine !== turn) return;
      say('유튜브 플레이어를 불러오지 못했어요. 링크로 들어 주세요.');
      $('open').hidden = false;
    }
    return;
  }
  if (state.songs.length) { state.cur = state.songs.length - 1; render(); say('끝까지 다 들었어요. 새로 골라 드릴까요?'); emit('end'); }
}

function remember(songs) {
  recent = [...recent, ...songs.map(brief)].slice(-30);
  store.set('recent', recent);
  renderRecords();
}

function render() {
  const song = state.songs[state.cur];
  $('deck').hidden = !song;
  if (!song) return;
  $('title').textContent = song.title;
  $('artist').textContent = `${song.artist} · ${GENRE[song.genre]}${song.label ? ' · ' + song.label : ''}`;
  $('reason').textContent = song.reason;
  $('open').href = song.link;
  $('open').hidden = !song.checked || !!song.videoId;
  $('list').replaceChildren(...state.songs.map((s, i) => {
    const li = document.createElement('li'), b = document.createElement('button');
    const title = document.createElement('b'), sub = document.createElement('small');
    title.textContent = s.title;
    sub.textContent = `${s.artist} · ${GENRE[s.genre]}${s.label ? ' · ' + s.label : ''}`;
    b.type = 'button';
    b.setAttribute('aria-current', i === state.cur);
    b.append(thumb(s), title, sub);
    // 깔끔한 화면에서는 고른 이유를 곡마다 보여 준다.
    if ($('trace') && s.reason) {
      const why = document.createElement('span');
      why.className = 'why';
      why.textContent = s.reason;
      b.append(why);
    }
    b.onclick = () => play(i, true);
    li.append(b);
    return li;
  }));
}

function thumb(s) {
  const el = document.createElement(s.videoId ? 'img' : 'i');
  el.className = 'thumb';
  if (s.videoId) { el.src = `https://i.ytimg.com/vi/${encodeURIComponent(s.videoId)}/mqdefault.jpg`; el.alt = ''; }
  return el;
}

function renderRecords() {
  $('recents')?.replaceChildren(...recent.slice(-7).reverse().map(s => {
    const li = document.createElement('li'), small = document.createElement('small');
    small.textContent = s.artist;
    li.append(s.title, small);
    return li;
  }));
  $('recentCount').textContent = recent.length;
  $('banned').replaceChildren(...(disliked.length ? disliked : [null]).map(s => {
    const li = document.createElement('li');
    if (!s) { li.textContent = '아직 없어요.'; return li; }
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = '빼기 취소';
    b.onclick = () => { disliked = disliked.filter(x => x !== s); store.set('disliked', disliked); renderRecords(); };
    li.append(`${s.title} - ${s.artist}`, b);
    return li;
  }));
}

// Agent가 쓴 도구 기록. 깔끔한 화면에만 있다.
const TOOL = { get_history: '기록 확인', get_trending_jpop: '일본 인기곡 조회', search_song: '유튜브 확인', set_playlist: '목록 확정' };
function renderTrace(rows = []) {
  if (!$('trace')) return;
  $('trace').hidden = !rows.length;
  $('traceList').replaceChildren(...rows.map(r => {
    const li = document.createElement('li'), b = document.createElement('b'), small = document.createElement('small');
    b.textContent = (TOOL[r.tool] ?? r.tool) + (r.what ? ' · ' + r.what : '');
    small.textContent = [r.why, r.result].filter(Boolean).join(' → ');
    li.append(b, small);
    return li;
  }));
}

// ---------- 요청 ----------
function show(r) {
  $('support').hidden = !r.support;
  if (r.support) { held = r.songs.length ? r : null; $('deck').hidden = true; emit('support'); return say(''); }
  held = null;
  failed = [];
  state = { ...state, songs: r.songs, cur: 0, jpopMode: r.jpopMode };
  $('mood').textContent = r.mood;
  say('플레이어를 준비하고 있어요.');
  remember(r.songs);
  renderTrace(r.trace);
  emit('songs', { mood: r.mood, song: r.songs[0], partial: r.partial });
  play(0, false, true);
  // 대화 화면에서는 DJ의 대답이 보이도록 그대로 둔다.
  if (matchMedia('(max-width:820px)').matches && !document.querySelector('.view')) $('deck').scrollIntoView({ block: 'start' });
  if (r.partial) say('다 고르지 못해서 찾은 곡만 먼저 보여 드려요.');
}

async function start() {
  setBusy(true);
  turn++;
  player?.then(p => p.stopVideo(), () => {});
  emit('busy');
  try {
    show(await pick({ text: state.text, direction: state.direction, recent, disliked, supportSeen }));
  } catch (e) { say(e.message); emit('error', e.message); }
  setBusy(false);
}

$('ask').onsubmit = e => {
  e.preventDefault();
  if (busy) return;
  const text = $('text').value.trim();
  if (!text) { say('지금 상황을 한 문장으로 적어 주세요.'); return $('text').focus(); }
  supportSeen = false;
  emit('user', text);
  state = { ...state, text, direction: document.querySelector('[name=direction]:checked').value };
  start();
};
$('text').onkeydown = e => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('ask').requestSubmit(); }
};
$('listen').onclick = () => {
  supportSeen = true;
  if (held) show({ ...held, support: false }); else start();
};

// 지금 곡만 바꾸거나(one), 뒤에 남은 곡을 반응에 맞춰 바꾼다.
async function revise(feedback, one) {
  if (busy) return;
  const from = state.cur, songs = state.songs;
  let targets = one ? [from] : songs.map((_, i) => i).filter(i => i > from);
  if (!targets.length) targets = [from];
  setBusy(true);
  emit('busy');
  try {
    const r = await pick({
      text: state.text, direction: state.direction, feedback, recent, disliked, supportSeen,
      slots: targets.map(i => songs[i].genre),
      kept: songs.filter((_, i) => !targets.includes(i)).map(brief),
    });
    if (r.support) { turn++; $('support').hidden = false; player?.then(p => p.pauseVideo(), () => {}); emit('support'); say(''); return; }
    state.jpopMode = r.jpopMode;
    // 기다리는 동안 재생이 시작된 곡은 끊지 않는다.
    const free = targets.filter(i => i === from || i !== state.cur);
    const added = r.songs.slice(0, free.length);
    added.forEach((s, n) => { songs[free[n]] = s; });
    remember(added);
    renderTrace(r.trace);
    render();
    say(added.length ? '바꿨어요.' : '바꿀 곡을 찾지 못했어요.');
    if (!free.includes(from)) emit('revised', added);
    if (free.includes(from) && state.cur === from && added.length) await play(from, true);
  } catch (e) { say(e.message); emit('error', e.message); } finally { setBusy(false); }
}

document.querySelector('.now .chips').onclick = e => {
  const kind = e.target.dataset.react;
  if (!kind || busy) return;
  emit('user', e.target.textContent);
  if (kind === 'skip') return revise('이 노래 말고 다른 곡으로', true);
  if (kind === 'ban') {
    disliked = [...disliked, brief(state.songs[state.cur])];
    store.set('disliked', disliked);
    renderRecords();
    return revise('이 노래는 싫어요. 다른 곡으로', true);
  }
  revise(kind, false);
};
$('react').onsubmit = e => {
  e.preventDefault();
  const v = $('feedback').value.trim();
  if (!v || busy) return;
  $('feedback').value = '';
  emit('user', v);
  revise(v, false);
};

document.querySelectorAll('[data-say]').forEach(b => {
  b.onclick = () => { $('text').value = b.dataset.say; $('ask').requestSubmit(); };
});

$('clear').onclick = () => $('confirm').showModal();
$('confirm').onclose = () => {
  if ($('confirm').returnValue === 'yes') {
    recent = []; disliked = [];
    store.set('recent', recent); store.set('disliked', disliked);
    renderRecords();
    say('기록을 모두 지웠어요.');
  }
  $('confirm').returnValue = '';
};

renderRecords();
fetch('/api/status').then(r => r.json()).then(r => {
  mode = r.mode;
  $('mode').hidden = mode === 'full';
  $('mode').textContent = mode === 'demo'
    ? '데모 모드: AI 없이 준비된 15곡에서 골라요. API 키를 넣으면 AI가 골라요.'
    : '유튜브 키가 없어 재생 대신 링크를 보여 드려요.';
  $('privacy').textContent = mode === 'demo'
    ? '입력한 문장은 이 컴퓨터 밖으로 나가지 않아요.'
    : '입력한 문장은 Google Gemini로 전송돼요. 무료 요금제에서는 Google의 서비스 개선에 쓰일 수 있어요. 이 앱은 문장을 저장하지 않아요.';
}).catch(() => say('서버에 연결할 수 없어요.'));
