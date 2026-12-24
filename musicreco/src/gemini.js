const URL_ = 'https://generativelanguage.googleapis.com/v1beta/interactions';

export class GeminiError extends Error {}

// Gemini Interactions API. store:false 라서 대화가 구글 쪽 기록으로 보관되지 않는다.
export function createGemini({ key, model, fetch = globalThis.fetch }) {
  return async function ask({ system, input, tools, signal }) {
    const body = JSON.stringify({
      model, input, tools, system_instruction: system, store: false,
      generation_config: { tool_choice: 'any' },
    });
    for (let attempt = 0; ; attempt++) {
      const res = await fetch(URL_, {
        method: 'POST', signal, body,
        headers: { 'Content-Type': 'application/json', 'x-goog-api-key': key },
      });
      if (res.ok) return (await res.json()).steps ?? [];
      if (res.status >= 500 && attempt === 0) continue;
      const detail = (await res.json().catch(() => ({}))).error?.message ?? '';
      console.error(`Gemini 오류 ${res.status}: ${detail.replaceAll(key, '***').slice(0, 300)}`);
      if (res.status === 429) throw new GeminiError('Gemini 사용 한도를 넘었어요. 잠시 뒤 다시 시도해 주세요.');
      if ([400, 401, 403].includes(res.status) && /api.?key|permission|credential/i.test(detail)) {
        throw new GeminiError('Gemini API 키를 확인해 주세요.');
      }
      if (res.status === 404) throw new GeminiError('Gemini 모델 이름을 확인해 주세요. (.env의 GEMINI_MODEL)');
      throw new GeminiError('Gemini가 응답하지 않았어요. 잠시 뒤 다시 시도해 주세요.');
    }
  };
}
