# 마감 관리 웹앱 v1

과제, 시험 마감을 한곳에 모아 가까운 순서로 보여 주는 웹앱입니다. 기획은 `PRD.md`에 있습니다.

## 실행
`index.html`을 브라우저로 엽니다. 설치할 것은 없습니다.

- `+ 마감 추가` → 과목, 내용, 날짜 입력 → 저장
- 카드를 누르면 완료 체크 / 다시 누르면 해제
- 3일 이내 마감은 주황 테두리, 완료한 마감은 아래로

## 저장 방식
| `config.js` | 저장 위치 | 다른 기기 |
|---|---|---|
| 비어 있음 (기본) | 이 브라우저의 localStorage (`deadlines.v1`) | 안 보임 |
| URL과 공개용 키 입력 | Supabase `deadlines` 표 | 같은 목록이 보임 |

저장 값 확인: F12 → Application → Local Storage → `file://` (또는 사이트 주소) → `deadlines.v1`

## Supabase 연결 (도전)
1. supabase.com 에서 GitHub로 로그인 → 새 프로젝트 만들기
2. SQL Editor 에 `supabase.sql`을 통째로 붙여넣고 Run (표 만들기 + RLS)
3. Project Settings → API Keys 에서 **Project URL**과 **공개용 키**(`sb_publishable_...` 또는 `anon`) 복사
4. `config.js`의 `SUPABASE_URL`, `SUPABASE_KEY`에 붙여넣기 → 새로고침
5. 화면 위에 "클라우드(Supabase)에 저장 중"이 보이면 연결 성공

### 키 주의
- 공개용 키는 브라우저 코드에 넣어도 되지만 **RLS가 켜져 있어야** 합니다.
- 비밀 키(`sb_secret_...`, `service_role`)는 절대 넣지 않습니다. 넣으면 앱이 거부하고 localStorage로 저장합니다.
- 비밀 키가 한 번이라도 GitHub 등에 올라갔다면 지우는 것으로 끝나지 않습니다. Supabase에서 재발급하세요.

### RLS 규칙 요약 (`supabase.sql`)
| 할 수 있는 일 | 공개용 키로 |
|---|---|
| 읽기, 추가 | 허용 |
| 완료 체크(done) 바꾸기 | 허용 |
| 과목, 내용, 날짜 고치기 | 막힘 |
| 삭제 | 막힘 |

로그인이 없는 실습용 규칙이라, 주소와 공개용 키를 아는 사람은 같은 목록을 함께 씁니다. 나 혼자만 보게 하려면 Supabase 로그인을 붙이고 "본인 데이터만" 규칙으로 바꿔야 합니다.

---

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
cd C:\vibe\day5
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
