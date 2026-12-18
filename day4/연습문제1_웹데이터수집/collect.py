"""대구가톨릭대 학사공지(수업/학적) 첫 페이지에서 제목·날짜·링크를 모아 notices.csv로 저장.

- robots.txt 를 먼저 확인하고, 수집이 허용된 경우에만 진행
- 요청 사이 1초 이상 대기, 첫 페이지만 수집
- 제목에 장학/취업/마감이 있으면 표시
- 실패하면(사이트 접속 실패 / 결과 0건 / 저장 실패) 웹훅으로 어떤 오류인지 알리고 종료 코드 1로 끝냄
  웹훅 주소는 day4/.env 의 WEBHOOK_URL (또는 같은 이름의 환경 변수). 코드와 알림 내용에는 넣지 않음.
  결과가 0건이면 지난번 notices.csv를 덮어쓰지 않음.
표준 라이브러리만 사용 (설치 필요 없음).
"""
import csv
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

BASE = "https://www.cu.ac.kr"
LIST_URL = BASE + "/plaza/notice/lesson"
ROBOTS_URL = BASE + "/robots.txt"
USER_AGENT = "Mozilla/5.0 (student-practice-collector)"
DELAY = 1.5  # 요청 사이 대기(초), 1초 이상
KEYWORDS = ["장학", "취업", "마감"]
OUT = Path(__file__).with_name("notices.csv")
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"  # day4/.env


class CollectError(Exception):
    """수집 실패. kind: '사이트 접속 실패' / '결과 0건' / '저장 실패'"""

    def __init__(self, kind, detail):
        super().__init__(f"{kind}: {detail}")
        self.kind, self.detail = kind, detail


def webhook_url():
    if os.environ.get("WEBHOOK_URL"):
        return os.environ["WEBHOOK_URL"].strip()
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() == "WEBHOOK_URL":
                return value.strip().strip('"').strip("'")
    return ""


def notify_failure(err):
    """웹훅으로 실패 알림. 알림 내용에는 웹훅 주소나 개인정보를 넣지 않는다."""
    msg = (f"[공지 수집 실패] {err.kind}\n"
           f"- 시각: {datetime.now():%Y-%m-%d %H:%M}\n"
           f"- 대상: {LIST_URL}\n"
           f"- 내용: {err.detail}")
    url = webhook_url()
    if not url:
        print("웹훅 주소(WEBHOOK_URL)가 없어 알림을 보내지 못했습니다. day4/.env 를 확인하세요.")
        return False
    # Slack은 text, Discord는 content 를 읽는다. 둘 다 넣어 어느 쪽이든 받게 함.
    body = json.dumps({"text": msg, "content": msg}).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            print(f"실패 알림 보냄 (웹훅 응답 {r.status})")
            return True
    except (urllib.error.URLError, socket.timeout, OSError) as e:
        # 오류 내용에 웹훅 주소가 섞이지 않도록 종류만 출력
        print(f"실패 알림을 보내지 못했습니다: {type(e).__name__} {getattr(e, 'code', '')}".rstrip())
        return False


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise CollectError("사이트 접속 실패", f"{url} 응답 {e.code} {e.reason}") from e
    except urllib.error.URLError as e:
        raise CollectError("사이트 접속 실패", f"{url} 연결 안 됨 ({e.reason})") from e
    except (socket.timeout, TimeoutError) as e:
        raise CollectError("사이트 접속 실패", f"{url} 응답 시간 초과(20초)") from e


class NoticeParser(HTMLParser):
    """board_list 표의 <tbody> 각 행에서 제목 링크(mode=view)와 등록일(YYYY/MM/DD)을 뽑는다."""

    def __init__(self):
        super().__init__()
        self.in_tbody = False
        self.in_link = False
        self.in_td = False
        self.row = None
        self.rows = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "tbody":
            self.in_tbody = True
        elif self.in_tbody and tag == "tr":
            self.row = {"title": "", "date": "", "link": "", "pinned": False, "cells": []}
        elif self.row is not None and tag == "td":
            self.in_td = True
            self.row["cells"].append("")
        elif self.row is not None and tag == "a" and "mode=view" in (a.get("href") or ""):
            self.in_link = True
            self.row["link"] = urljoin(LIST_URL, a["href"])
            self.row["pinned"] = a.get("class") == "notice"

    def handle_endtag(self, tag):
        if tag == "tbody":
            self.in_tbody = False
        elif tag == "a":
            self.in_link = False
        elif tag == "td":
            self.in_td = False
        elif tag == "tr" and self.row is not None:
            r = self.row
            r["date"] = next((c.strip().replace("/", "-") for c in r["cells"]
                              if len(c.strip()) == 10 and c.strip().count("/") == 2), "")
            if r["link"]:
                self.rows.append(r)
            self.row = None

    def handle_data(self, data):
        if self.row is None:
            return
        if self.in_link:
            self.row["title"] += data
        if self.in_td:
            self.row["cells"][-1] += data


def save_xlsx(notices, fields):
    """엑셀용 notices.xlsx: 열 폭을 맞추고 링크는 클릭하면 열리게 (openpyxl 없으면 건너뜀).
    CSV를 엑셀로 열면 날짜가 ####, 긴 링크가 잘려 보이기 때문."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
    except ImportError:
        print("openpyxl이 없어 notices.xlsx는 건너뜁니다.")
        return
    wb = Workbook()
    ws = wb.active
    ws.title = "공지"
    ws.append(fields)
    for c in ws[1]:
        c.font = Font(bold=True)
    for n in notices:
        ws.append([n[f] for f in fields])
        cell = ws.cell(row=ws.max_row, column=fields.index("링크") + 1)
        cell.value = "열기"
        cell.hyperlink = n["링크"]
        cell.font = Font(color="0563C1", underline="single")
    for col, width in zip("ABCDEFGH", [70, 12, 8, 9, 12, 6, 6, 6]):
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "A2"
    wb.save(OUT.with_suffix(".xlsx"))
    print(f"엑셀용 -> {OUT.with_suffix('.xlsx').name}")


def main():
    # 1) robots.txt 확인
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(fetch(ROBOTS_URL).splitlines())
    if not rp.can_fetch(USER_AGENT, LIST_URL):
        print(f"robots.txt 가 {LIST_URL} 수집을 막고 있어 중단합니다.")
        return
    print("robots.txt 확인: 수집 허용")

    time.sleep(DELAY)  # 요청 사이 1초 이상

    # 2) 첫 페이지만 수집
    parser = NoticeParser()
    parser.feed(fetch(LIST_URL))

    notices, seen = [], set()
    for r in parser.rows:
        if r["link"] in seen:  # 같은 글이 두 번 나오면 한 번만
            continue
        seen.add(r["link"])
        title = " ".join(r["title"].split())
        hits = [k for k in KEYWORDS if k in title]
        notices.append({
            "제목": title,
            "날짜": r["date"],
            "링크": r["link"],
            "고정공지": "Y" if r["pinned"] else "",
            "키워드": ",".join(hits),
            **{k: "O" if k in hits else "" for k in KEYWORDS},
        })

    if not notices:  # 페이지 구조가 바뀌었거나 엉뚱한 페이지를 받은 경우. 지난 결과는 덮어쓰지 않음
        raise CollectError("결과 0건", f"{LIST_URL} 에서 공지를 하나도 찾지 못함 (페이지 구조 변경 의심, 지난 notices.csv는 그대로 둠)")

    # 3) CSV 저장 (엑셀에서 한글이 깨지지 않게 utf-8-sig)
    fields = ["제목", "날짜", "링크", "고정공지", "키워드"] + KEYWORDS
    try:
        with OUT.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(notices)
        save_xlsx(notices, fields)
    except OSError as e:  # PermissionError(엑셀에서 열려 있음), 디스크 문제 등
        name = Path(e.filename).name if e.filename else OUT.name
        hint = " (엑셀에서 열려 있으면 닫고 다시 실행)" if isinstance(e, PermissionError) else ""
        raise CollectError("저장 실패", f"{name} 저장 안 됨: {type(e).__name__}{hint}") from e

    print(f"수집 {len(notices)}건 -> {OUT.name}")
    for k in KEYWORDS:
        print(f"  {k}: {sum(1 for n in notices if n[k])}건")


if __name__ == "__main__":
    try:
        main()
    except CollectError as e:
        print(f"[실패] {e.kind} - {e.detail}")
        notify_failure(e)
        sys.exit(1)
