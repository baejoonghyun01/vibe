"""주간 실행: 공지 수집(collect.py) -> 리포트 생성(report.py), 결과를 run_log.txt에 기록.

run.bat이 이 파일을 실행하고, 작업 스케줄러 "주간리포트"가 매주 월요일 09:00에 run.bat을 실행한다.
수집이 실패하면 리포트는 만들지 않는다.
"""
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
LOG = HERE / "run_log.txt"
STEPS = [
    ("수집", HERE / "연습문제1_웹데이터수집" / "collect.py"),
    ("리포트", HERE / "연습문제2_자동리포트" / "report.py"),
]


def log(msg):
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")


def main():
    log("시작")
    for name, script in STEPS:
        r = subprocess.run(
            [sys.executable, str(script)],
            cwd=script.parent,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**__import__("os").environ, "PYTHONUTF8": "1"},
        )
        out = (r.stdout + r.stderr).strip()
        if out:
            log(f"{name} 출력:\n{out}")
        if r.returncode != 0:
            log(f"[실패] {name} 단계 (종료 코드 {r.returncode}), 중단")
            return r.returncode
    log("완료")
    return 0


if __name__ == "__main__":
    sys.exit(main())
