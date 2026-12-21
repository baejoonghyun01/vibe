// 마감 관리 웹앱 동작
// - 추가 화면에서 저장하면 목록에 추가
// - 마감이 가까운 순서로, 완료한 것은 아래로
// - 3일 이내 마감은 강조 표시
// - 카드를 누르면 완료 체크
// - 저장소: config.js가 비어 있으면 localStorage, 채워져 있으면 Supabase

const STORAGE_KEY = "deadlines.v1";
const SOON_DAYS = 3;

const $list = document.querySelector("#deadline-list");
const $empty = document.querySelector("#empty");
const $error = document.querySelector("#error");
const $mode = document.querySelector("#storage-mode");
const $addScreen = document.querySelector("#add-screen");
const $form = document.querySelector("#add-form");

let deadlines = [];

/* ---------- 날짜 ---------- */

// "2026-12-24" 를 그 날 0시(내 컴퓨터 시간)로. 글자가 아니라 날짜로 비교하기 위함
function parseDate(text) {
  const [y, m, d] = text.split("-").map(Number);
  return new Date(y, m - 1, d);
}

function daysLeft(text) {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  return Math.round((parseDate(text) - today) / 86400000);
}

function ddayLabel(n) {
  if (n === 0) return "D-DAY";
  return n > 0 ? `D-${n}` : `${-n}일 지남`;
}

function isValidItem(x) {
  return (
    x && typeof x === "object" &&
    typeof x.id === "string" &&
    typeof x.subject === "string" &&
    typeof x.title === "string" &&
    typeof x.due === "string" && /^\d{4}-\d{2}-\d{2}$/.test(x.due) &&
    typeof x.done === "boolean"
  );
}

/* ---------- 저장소 1: localStorage ---------- */

const localStore = {
  label: "이 브라우저에 저장 중 (다른 기기에서는 보이지 않아요)",

  async load() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      const data = JSON.parse(raw);
      // 데이터가 깨져 있으면 빈 목록으로
      return Array.isArray(data) ? data.filter(isValidItem) : [];
    } catch {
      return [];
    }
  },

  save() {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(deadlines));
  },

  async add(item) {
    deadlines.push(item);
    this.save();
    return item;
  },

  async setDone(item, done) {
    item.done = done;
    this.save();
  },
};

/* ---------- 저장소 2: Supabase (도전) ---------- */

function makeSupabaseStore(url, key) {
  const base = url.replace(/\/+$/, "") + "/rest/v1/deadlines";
  const headers = { apikey: key, "Content-Type": "application/json" };
  // 예전 방식 anon 키(eyJ...)는 Authorization에도 넣고, 새 공개용 키(sb_publishable_)는 apikey만 보냅니다.
  if (key.startsWith("eyJ")) headers.Authorization = `Bearer ${key}`;

  async function request(path, options = {}) {
    const res = await fetch(base + path, { ...options, headers: { ...headers, ...options.headers } });
    if (!res.ok) {
      const body = await res.text();
      throw new Error(`Supabase ${res.status}: ${body.slice(0, 200)}`);
    }
    return res.status === 204 ? null : res.json();
  }

  // DB의 열 이름(due_date) ↔ 앱의 이름(due)
  const fromRow = (r) => ({ id: String(r.id), subject: r.subject, title: r.title, due: r.due_date, done: r.done });

  return {
    label: "클라우드(Supabase)에 저장 중 (다른 기기에서도 같은 목록)",

    async load() {
      const rows = await request("?select=id,subject,title,due_date,done&order=due_date.asc");
      return rows.map(fromRow).filter(isValidItem);
    },

    async add(item) {
      const rows = await request("", {
        method: "POST",
        headers: { Prefer: "return=representation" },
        body: JSON.stringify({ subject: item.subject, title: item.title, due_date: item.due }),
      });
      const saved = fromRow(rows[0]);
      deadlines.push(saved);
      return saved;
    },

    async setDone(item, done) {
      await request(`?id=eq.${encodeURIComponent(item.id)}`, {
        method: "PATCH",
        body: JSON.stringify({ done }),
      });
      item.done = done;
    },
  };
}

// 비밀 키를 실수로 넣었는지 검사
function looksSecret(key) {
  if (key.startsWith("sb_secret_")) return true;
  if (key.startsWith("eyJ")) {
    try {
      const payload = JSON.parse(atob(key.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
      return payload.role === "service_role";
    } catch {
      return false;
    }
  }
  return false;
}

function pickStore() {
  const cfg = window.DEADLINE_CONFIG || {};
  const url = (cfg.SUPABASE_URL || "").trim();
  const key = (cfg.SUPABASE_KEY || "").trim();
  if (!url || !key) return localStore;
  if (looksSecret(key)) {
    showError("config.js에 비밀 키가 들어 있어요. 공개용 키로 바꾸고, 비밀 키는 Supabase에서 재발급하세요. 지금은 이 브라우저에만 저장합니다.");
    return localStore;
  }
  return makeSupabaseStore(url, key);
}

let store = pickStore();

/* ---------- 화면 그리기 ---------- */

function showError(message) {
  $error.textContent = message;
  $error.hidden = !message;
}

function sorted(items) {
  // 완료 안 한 것 먼저, 그 안에서 마감이 가까운 순서
  return [...items].sort((a, b) => (a.done - b.done) || (parseDate(a.due) - parseDate(b.due)));
}

function render() {
  $mode.textContent = store.label;
  $list.replaceChildren();
  $empty.hidden = deadlines.length > 0;

  for (const item of sorted(deadlines)) {
    const left = daysLeft(item.due);
    const li = document.createElement("li");
    const card = document.createElement("button");
    card.type = "button";
    card.className = "card";
    if (item.done) card.classList.add("done");
    else if (left <= SOON_DAYS) card.classList.add("soon");
    card.setAttribute("aria-pressed", String(item.done));

    const check = document.createElement("span");
    check.className = "check";
    check.textContent = item.done ? "✓" : "";

    const info = document.createElement("span");
    info.className = "info";
    const subject = document.createElement("span");
    subject.className = "subject";
    subject.textContent = item.subject;
    const title = document.createElement("span");
    title.className = "title";
    title.textContent = item.title;
    const date = document.createElement("span");
    date.className = "date";
    date.textContent = item.due;
    for (const el of [subject, title, date]) {
      el.style.display = "block";
      info.append(el);
    }

    const dday = document.createElement("span");
    dday.className = "dday";
    dday.textContent = item.done ? "완료" : ddayLabel(left);

    card.append(check, info, dday);
    card.addEventListener("click", () => toggleDone(item));
    li.append(card);
    $list.append(li);
  }
}

/* ---------- 동작 ---------- */

async function toggleDone(item) {
  try {
    await store.setDone(item, !item.done);
    showError("");
  } catch (err) {
    showError("완료 체크를 저장하지 못했어요. " + err.message);
  }
  render();
}

function openAdd() {
  $form.reset();
  $form.elements.due.value = new Date().toLocaleDateString("sv-SE"); // 오늘 (YYYY-MM-DD)
  $addScreen.hidden = false;
  $form.elements.subject.focus();
}

function closeAdd() {
  $addScreen.hidden = true;
  document.querySelector("#open-add").focus();
}

$form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const item = {
    id: crypto.randomUUID ? crypto.randomUUID() : String(Date.now()),
    subject: $form.elements.subject.value.trim(),
    title: $form.elements.content.value.trim(),
    due: $form.elements.due.value,
    done: false,
  };
  if (!item.subject || !item.title || !item.due) return;
  try {
    await store.add(item);
    showError("");
    closeAdd();
    render();
  } catch (err) {
    showError("마감을 저장하지 못했어요. " + err.message);
    closeAdd();
  }
});

document.querySelector("#open-add").addEventListener("click", openAdd);
document.querySelector("#cancel-add").addEventListener("click", closeAdd);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$addScreen.hidden) closeAdd();
});

async function start() {
  try {
    deadlines = await store.load();
  } catch (err) {
    showError("Supabase에서 목록을 불러오지 못해 이 브라우저 저장으로 바꿨어요. " + err.message);
    store = localStore;
    deadlines = await store.load();
  }
  render();
}

start();
