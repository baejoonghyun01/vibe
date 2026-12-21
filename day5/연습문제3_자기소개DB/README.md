# 배중현 자기소개 챗봇 (RAG 실습)

자기소개 문장을 Gemini로 벡터화해 Supabase에 저장해 두고, 질문과 비슷한 문장을 찾아 그 문장만 근거로 답하는 챗봇입니다.
회사 규정 챗봇(연습문제2)과는 **다른 Supabase 프로젝트**를 씁니다.

## 흐름
질문 → Gemini 임베딩(`gemini-embedding-001`, 768차원) → Supabase `match_profile`로 표 4개에서 비슷한 문장 검색
→ Gemini(`gemini-3.5-flash-lite`)가 그 문장만 보고 답변 (나이는 생년월일과 오늘 날짜로 계산) → 화면에 답변과 근거 칩

## 파일
| 파일 | 역할 |
|---|---|
| `profile.sql` | 표 4개(`profile_basic`, `profile_education`, `profile_hobby`, `profile_role_model`), 자기소개 데이터, RLS, `match_profile` 검색 함수 |
| `embed.py` | `content`를 벡터화해 `embedding` 열에 저장 (`--search "질문"` 검색 확인) |
| `server.py` | 챗봇 서버. 비밀 키는 이 서버만 가짐 |
| `chat.html`, `chat.css`, `chat.js` | 챗봇 화면 |
| `.env` | 비밀 키 (Git에 올라가지 않음). `.env.example` 참고 |

## 실행
```
cd C:\vibe\day5\연습문제3_자기소개DB
python server.py
```
브라우저에서 http://127.0.0.1:8001 을 엽니다. 끄려면 서버 창에서 Ctrl+C.
(규정 챗봇은 8000번이라 둘을 동시에 켤 수 있습니다.)

## 자기소개 고치기, 추가하기
1. `profile.sql`의 문장을 고치거나 줄을 추가 (예: `profile_hobby`에 `('독서', '배중현의 취미 중 하나는 독서이다.')`)
2. Supabase SQL Editor에서 `profile.sql`을 다시 Run (내용이 바뀐 줄만 embedding이 비워짐)
3. `python embed.py` 실행 (비어 있는 줄만 벡터화)

문장은 "배중현의 ~는 ~이다"처럼 한 줄만 읽어도 뜻이 통하게 써야 검색이 잘 됩니다.

## 임의로 채운 값
- `profile_role_model`의 **롤모델 이유**

실제 내용으로 바꾸려면 위 "고치기" 순서대로 하세요.

## 보안
- Gemini 키와 Supabase 비밀 키는 `.env`에만 있고, 브라우저로 보내지 않습니다.
- 서버는 내 컴퓨터(127.0.0.1)에서만 접속됩니다. 정해진 화면 파일 외에는 내보내지 않습니다(`.env` 요청 시 404).
- 표 4개 모두 RLS로 공개용 키 접근을 막았습니다.
- `profile.sql`에는 이름과 생년월일이 들어 있으니, GitHub에 올리기 전에 저장소 공개 여부를 확인하세요.
