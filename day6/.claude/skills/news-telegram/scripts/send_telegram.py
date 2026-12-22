"""텔레그램으로 텍스트 파일 내용을 보내는 스크립트 (표준 라이브러리만 사용).

사용법:
  python send_telegram.py <보낼_텍스트_파일>    # 파일 내용을 메시지로 전송
  python send_telegram.py --chat-id              # 봇에게 온 메시지로 내 채팅 ID 찾기
  python send_telegram.py --test                 # 연결 확인용 테스트 메시지 전송

비밀값은 C:\\vibe\\day6\\.env 에서 읽는다:
  TELEGRAM_BOT_TOKEN=...
  TELEGRAM_CHAT_ID=...
"""
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# 스크립트 위치: day6/.claude/skills/news-telegram/scripts/ -> day6 은 4단계 위
DAY6 = Path(__file__).resolve().parents[4]
ENV_PATH = DAY6 / ".env"
MAX_LEN = 4000  # 텔레그램 한 메시지 한도는 4096자, 여유를 둔다


def load_env():
    env = {}
    if not ENV_PATH.exists():
        sys.exit(f"[오류] {ENV_PATH} 파일이 없습니다. TELEGRAM_BOT_TOKEN 과 TELEGRAM_CHAT_ID 를 넣어주세요.")
    for line in ENV_PATH.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def api(token, method, params=None):
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = urllib.parse.urlencode(params).encode() if params else None
    try:
        with urllib.request.urlopen(url, data=data, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        sys.exit(f"[오류] 텔레그램 API {method} 실패 ({e.code}): {body}")
    except urllib.error.URLError as e:
        sys.exit(f"[오류] 텔레그램 서버에 연결하지 못했습니다: {e.reason}")
    except TimeoutError:
        # 요청은 이미 처리됐을 수 있으므로 자동으로 재시도하지 않는다 (중복 전송 방지)
        sys.exit(f"[오류] 텔레그램 API {method} 응답 시간 초과. 메시지가 이미 전송됐을 수 있으니 텔레그램을 확인한 뒤 다시 시도하세요.")


def split_message(text):
    """빈 줄(문단) 단위로 잘라 MAX_LEN 을 넘지 않게 나눈다."""
    chunks, cur = [], ""
    for para in text.split("\n\n"):
        piece = para if not cur else "\n\n" + para
        if len(cur) + len(piece) <= MAX_LEN:
            cur += piece
            continue
        if cur:
            chunks.append(cur)
        while len(para) > MAX_LEN:  # 문단 하나가 너무 길면 강제로 자른다
            chunks.append(para[:MAX_LEN])
            para = para[MAX_LEN:]
        cur = para
    if cur:
        chunks.append(cur)
    return chunks


def send(token, chat_id, text):
    chunks = split_message(text)
    for i, chunk in enumerate(chunks, 1):
        # parse_mode 없이 일반 텍스트로 보낸다: 기사 제목의 특수문자 때문에 전송이 실패하지 않게
        try:
            api(token, "sendMessage", {
                "chat_id": chat_id,
                "text": chunk,
                "disable_web_page_preview": "true",
            })
        except SystemExit as e:
            # 다시 보낼 때 중복을 판단할 수 있게 어디까지 보냈는지 알린다
            sys.exit(f"{e}\n[전송 상황] 전체 {len(chunks)}개 중 {i - 1}개 전송 완료, {i}번째에서 멈춤")
    print(f"[완료] 메시지 {len(chunks)}개 전송")


def find_chat_id(token):
    res = api(token, "getUpdates")
    chats = {}
    for u in res.get("result", []):
        msg = u.get("message") or u.get("channel_post") or {}
        chat = msg.get("chat")
        if chat:
            name = chat.get("username") or chat.get("first_name") or chat.get("title")
            chats[chat["id"]] = name
    if not chats:
        print("봇에게 온 메시지가 없습니다. 텔레그램에서 봇에게 아무 메시지나 보낸 뒤 다시 실행하세요.")
        return
    for cid, name in chats.items():
        print(f"채팅 ID: {cid}  ({name})")


def main():
    # Windows 콘솔 인코딩(cp949)에서 이모지 등을 출력하다 오류가 나지 않게 한다
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")

    if len(sys.argv) != 2:
        sys.exit(__doc__)
    env = load_env()
    token = env.get("TELEGRAM_BOT_TOKEN")
    if not token:
        sys.exit("[오류] .env 에 TELEGRAM_BOT_TOKEN 이 없습니다.")

    arg = sys.argv[1]
    if arg == "--chat-id":
        find_chat_id(token)
        return

    chat_id = env.get("TELEGRAM_CHAT_ID")
    if not chat_id:
        sys.exit("[오류] .env 에 TELEGRAM_CHAT_ID 가 없습니다. 먼저 --chat-id 로 찾아서 넣어주세요.")

    if arg == "--test":
        send(token, chat_id, "✅ 텔레그램 연결 테스트 성공")
        return

    path = Path(arg)
    if not path.exists():
        sys.exit(f"[오류] 파일이 없습니다: {path}")
    text = path.read_text(encoding="utf-8-sig")  # BOM 이 있으면 제거한다
    if not text.strip():
        sys.exit(f"[오류] 파일이 비어 있어 보내지 않았습니다: {path}")
    send(token, chat_id, text)


if __name__ == "__main__":
    main()
