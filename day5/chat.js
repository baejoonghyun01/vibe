// 회사 규정 챗봇 화면 동작
// 질문을 server.py(/api/chat)로 보내고, 답변과 근거 규정을 말풍선으로 보여 줍니다.

const $messages = document.querySelector("#messages");
const $welcome = document.querySelector("#welcome");
const $form = document.querySelector("#chat-form");
const $input = document.querySelector("#input");
const $send = document.querySelector("#send");

const history = []; // { role: "user" | "model", text }
let busy = false;

function addMessage(kind, text, sources) {
  $welcome.hidden = true;
  const wrap = document.createElement("div");
  wrap.className = `msg ${kind}`;
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  wrap.append(bubble);

  if (sources && sources.length) {
    const list = document.createElement("div");
    list.className = "sources";
    sources.forEach((s, i) => {
      const chip = document.createElement("span");
      chip.className = "source" + (i === 0 ? " top-hit" : "");
      chip.textContent = `${s.category} · ${s.title} ${Math.round(s.similarity * 100)}%`;
      chip.title = "질문과 비슷한 정도";
      list.append(chip);
    });
    wrap.append(list);
  }

  $messages.append(wrap);
  $messages.scrollTop = $messages.scrollHeight;
  return wrap;
}

async function ask(question) {
  if (busy || !question) return;
  busy = true;
  $send.disabled = true;
  addMessage("user", question);
  const typing = addMessage("bot typing", "규정을 찾아보는 중…");

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: question, history }),
    });
    const data = await res.json();
    typing.remove();
    if (!res.ok) throw new Error(data.error || "알 수 없는 오류");
    addMessage("bot", data.answer, data.sources);
    history.push({ role: "user", text: question }, { role: "model", text: data.answer });
  } catch (err) {
    typing.remove();
    const msg = err instanceof TypeError
      ? "서버에 연결하지 못했어요. server.py 가 켜져 있는지 확인해 주세요."
      : err.message;
    addMessage("bot error", msg);
  } finally {
    busy = false;
    $send.disabled = false;
    $input.focus();
  }
}

$form.addEventListener("submit", (e) => {
  e.preventDefault();
  const q = $input.value.trim();
  $input.value = "";
  autosize();
  ask(q);
});

// Enter 는 보내기, Shift+Enter 는 줄바꿈 (한글 조합 중에는 보내지 않음)
$input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    $form.requestSubmit();
  }
});

function autosize() {
  $input.style.height = "auto";
  $input.style.height = Math.min($input.scrollHeight, 140) + "px";
  $input.style.overflowY = $input.scrollHeight > 140 ? "auto" : "hidden";
}
$input.addEventListener("input", autosize);

document.querySelectorAll(".example").forEach((btn) => {
  btn.addEventListener("click", () => ask(btn.textContent));
});
