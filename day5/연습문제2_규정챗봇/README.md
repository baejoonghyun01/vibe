# 회사 규정 챗봇 (RAG 실습)

가상회사 규정 18개(`data` 표)를 Gemini로 벡터화해 두고, 질문과 비슷한 규정을 찾아 그 규정만 근거로 답하는 챗봇입니다. 규정 내용은 실습용으로 지어낸 것입니다.

## 흐름
질문 → Gemini 임베딩(`gemini-embedding-001`, 768차원) → Supabase `match_data`로 비슷한 규정 4개 검색
→ Gemini(`gemini-3.5-flash-lite`)가 그 규정만 보고 답변 + 실제로 쓴 규정 번호 → 화면에 답변과 근거 칩

## 파일
| 파일 | 역할 |
|---|---|
| `data.sql` | `data` 표, 가상 규정 18개, pgvector, RLS, `match_data` 검색 함수 |
| `embed.py` | `content`를 벡터화해 `embedding` 열에 저장 (`--limit 3` 시험, `--search "질문"` 검색 확인) |
| `server.py` | 챗봇 서버. 비밀 키는 이 서버만 가짐 |
| `chat.html`, `chat.css`, `chat.js` | 챗봇 화면 |
| `.env` | 비밀 키 (Git에 올라가지 않음). `.env.example` 참고 |

## 실행
```
cd C:\vibe\day5\연습문제2_규정챗봇
python server.py
```
브라우저에서 http://127.0.0.1:8000 을 엽니다. 끄려면 서버 창에서 Ctrl+C.

규정을 추가하거나 고친 뒤에는 `python embed.py`를 다시 실행합니다 (embedding이 빈 행만 처리).
고친 규정은 Supabase Table Editor에서 그 행의 `embedding`을 비운(NULL) 뒤 실행하세요.

## 보안
- Gemini 키와 Supabase 비밀 키는 `.env`에만 있고, 브라우저로 보내지 않습니다.
- 서버는 내 컴퓨터(127.0.0.1)에서만 접속됩니다. 정해진 화면 파일 외에는 내보내지 않습니다(`.env` 요청 시 404).
- `data` 표는 RLS로 공개용 키 접근을 모두 막았습니다.
- 이 서버를 그대로 인터넷에 배포하지 마세요. 누구나 내 Gemini 키 사용량을 쓸 수 있게 됩니다 (배포는 7일차 서버리스 함수에서).
