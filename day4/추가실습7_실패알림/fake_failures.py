"""collect.py 의 세 가지 실패를 학교 사이트에 접속하지 않고 흉내 내 시험한다.
진짜 collect.py 파일은 고치지 않고, 불러온 뒤 메모리에서만 주소·함수를 바꿔 실행한다.

사용 (먼저 다른 창에서 python hook_receiver.py 실행):
    set WEBHOOK_URL=http://127.0.0.1:8799/hook      (PowerShell: $env:WEBHOOK_URL="http://127.0.0.1:8799/hook")
    python fake_failures.py connect   # 사이트 접속 실패 (없는 주소)
    python fake_failures.py zero      # 결과 0건 (공지 없는 페이지를 받은 것처럼)
    python fake_failures.py save      # 저장 실패 (없는 폴더에 저장하는 것처럼)
WEBHOOK_URL 을 안 정하면 day4/.env 의 진짜 웹훅(디스코드)으로 간다.
"""
import importlib.util
import sys
import tempfile
from pathlib import Path

path = Path(__file__).resolve().parent.parent / "연습문제1_웹데이터수집" / "collect.py"
case = sys.argv[1] if len(sys.argv) > 1 else "connect"
spec = importlib.util.spec_from_file_location("collect", path)
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
c.DELAY = 0

ROBOTS = "User-agent: *\nDisallow: /cmsware/\n"
ONE_ROW = ('<table><tbody><tr><td>1</td><td><a href="/plaza/notice/lesson?mode=view&x=1">시험 공지</a></td>'
           '<td>2026/12/18</td></tr></tbody></table>')

if case == "connect":
    c.BASE = "https://notexist.invalid"
    c.LIST_URL = c.BASE + "/plaza/notice/lesson"
    c.ROBOTS_URL = c.BASE + "/robots.txt"
elif case == "zero":
    c.fetch = lambda url: ROBOTS if url.endswith("robots.txt") else "<html><body>점검 중</body></html>"
elif case == "save":
    c.fetch = lambda url: ROBOTS if url.endswith("robots.txt") else ONE_ROW
    c.OUT = Path(tempfile.gettempdir()) / "no_such_dir_xyz" / "notices.csv"

try:
    c.main()
    print("성공(예상과 다름)")
except c.CollectError as e:
    print(f"[실패] {e.kind} - {e.detail}")
    c.notify_failure(e)
    sys.exit(1)
