const URL_ = 'https://generativelanguage.googleapis.com/v1beta/interactions';
const REST = 60_000; // 막힌 모델은 1분 동안 뒤로 미룬다. 무료 한도가 분 단위로 풀린다.

export class GeminiError extends Error {}

// Gemini Interactions API. store:false 라서 대화가 구글 쪽 기록으로 보관되지 않는다.
// model에 쉼표로 여러 개를 적으면, 앞 모델이 붐비거나 느릴 때 다음 모델로 넘어간다.
export function createGemini({ key, model, fetch = globalThis.fetch, slow = 10_000, now = Date.now }) {
  const models = model.split(',').map(m => m.trim()).filter(Boolean);
  const blocked = new Map(); // 모델 → 다시 써도 되는 시각

  async function once(name, { system, input, tools, signal }, limit) {
    const signals = [signal, limit && AbortSignal.timeout(limit)].filter(Boolean);
    let res;
    try {
      res = await fetch(URL_, {
        method: 'POST', signal: signals.length ? AbortSignal.any(signals) : undefined,
        headers: { 'Content-Type': 'application/json', 'x-goog-api-key': key },
        body: JSON.stringify({
          model: name, input, tools, system_instruction: system, store: false,
          generation_config: { tool_choice: 'any' },
        }),
      });
      if (res.ok) return { steps: (await res.json()).steps ?? [] };
    } catch (e) {
      if (signal?.aborted) throw e;
      console.error(`Gemini ${name}: ${e.name === 'TimeoutError' ? '응답이 느림' : '연결 실패'}`);
      return { busy: 'Gemini가 응답하지 않았어요. 잠시 뒤 다시 시도해 주세요.' };
    }
    const detail = (await res.json().catch(() => ({}))).error?.message ?? '';
    console.error(`Gemini ${name} 오류 ${res.status}: ${detail.replaceAll(key, '***').slice(0, 300)}`);
    if (res.status === 429) return { busy: 'Gemini 사용 한도를 넘었어요. 1분쯤 뒤 다시 시도해 주세요.' };
    if (res.status >= 500) return { busy: '지금 Gemini를 쓰는 사람이 많아요. 잠시 뒤 다시 시도해 주세요.' };
    if ([400, 401, 403].includes(res.status) && /api.?key|permission|credential/i.test(detail)) {
      throw new GeminiError('Gemini API 키를 확인해 주세요.');
    }
    if (res.status === 404) throw new GeminiError('Gemini 모델 이름을 확인해 주세요. (.env의 GEMINI_MODEL)');
    throw new GeminiError('Gemini가 응답하지 않았어요. 잠시 뒤 다시 시도해 주세요.');
  }

  return async function ask(req) {
    const ready = models.filter(m => (blocked.get(m) ?? 0) <= now());
    const order = ready.length ? ready : models;
    let busy;
    for (const [i, name] of order.entries()) {
      // 마지막 모델은 넘어갈 곳이 없으니 전체 제한 시간까지 기다린다.
      const r = await once(name, req, i < order.length - 1 ? slow : 0);
      if (r.steps) return r.steps;
      busy = r.busy;
      blocked.set(name, now() + REST);
    }
    throw new GeminiError(busy);
  };
}
