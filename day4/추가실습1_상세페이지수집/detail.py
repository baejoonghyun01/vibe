"""학사공지 최근 5건의 상세 페이지를 읽고, 대상·기한을 한 줄로 요약해 notices_detail.csv / .xlsx로 저장.

상세 페이지 구조 (div.board_view):
  div.view_info > h6           전체 제목
  div.view_info span            작성일 / 작성자 / 조회수
  div.view_content > div.se-contents   본문 (대부분 그림 한 장뿐)
  ul.attach a                   첨부파일 (PDF / HWPX)

본문 그림은 /cmsware/ 경로라 robots.txt가 막고 있어 받지 않는다.
대신 허용된 /bbs/ 경로의 첨부파일(PDF, HWPX)에서 글자를 읽는다.

규칙: robots.txt 확인, 요청 사이 1.5초, 최근 5건만.
받은 파일은 _cache/ 에 저장해서 다시 실행할 때는 서버에 요청하지 않는다.
"""
import csv
import hashlib
import html
import io
import json
import re
import time
import urllib.request
import urllib.robotparser
import zipfile
from pathlib import Path
from urllib.parse import urljoin

HERE = Path(__file__).parent
LIST_CSV = HERE.parent / "연습문제1_웹데이터수집" / "notices.csv"
CACHE = HERE / "_cache"
OUT = HERE / "notices_detail.csv"
TEXT_OUT = HERE / "notices_detail_text.txt"  # 요약 근거가 된 원문 (확인용)
SUMMARIES = HERE / "summaries.json"  # 원문을 읽고 정리한 대상·기한·한 줄 요약 (제목으로 찾음)
FIELDS = ["제목", "날짜", "링크", "대상", "기한", "한 줄 요약", "요약 근거"]
BASE = "https://www.cu.ac.kr"
USER_AGENT = "Mozilla/5.0 (student-practice-collector)"
DELAY = 1.5
LIMIT = 5

_robots = urllib.robotparser.RobotFileParser()
_last_request = [0.0]


def fetch(url):
    """robots.txt 허용 확인 → 캐시 확인 → 1.5초 간격으로 요청."""
    if not _robots.can_fetch(USER_AGENT, url):
        raise PermissionError(f"robots.txt가 막은 주소: {url}")
    CACHE.mkdir(exist_ok=True)
    path = CACHE / hashlib.sha1(url.encode()).hexdigest()
    if path.exists():
        return path.read_bytes()
    wait = DELAY - (time.time() - _last_request[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    _last_request[0] = time.time()
    path.write_bytes(data)
    return data


def strip_tags(s):
    s = re.sub(r"<br\s*/?>|</p>|</div>|</li>|</tr>", "\n", s, flags=re.I)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return "\n".join(" ".join(line.split()) for line in s.splitlines() if line.strip())


def parse_detail(page):
    view = re.search(r'<div class="board_view">(.*?)<!-- end board view-->', page, re.S).group(1)
    title = strip_tags(re.search(r"<h6>(.*?)</h6>", view, re.S).group(1))
    date = re.search(r"작성일</strong>\s*:\s*([\d/]+)", view).group(1).replace("/", "-")
    content = re.search(r'<div class="view_content">(.*?)<ul class="attach">', view, re.S)
    body = strip_tags(content.group(1)) if content else ""
    ul = re.search(r'<ul class="attach">(.*?)</ul>', view, re.S)
    links = re.findall(r'<a href="([^"]+)">\s*(.*?)</a>', ul.group(1), re.S) if ul else []
    attach = [(urljoin(BASE, html.unescape(h)), strip_tags(n)) for h, n in links]
    return title, date, body, attach


def pdf_text(data):
    import pdfplumber
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return "\n".join(p.extract_text() or "" for p in pdf.pages)


def hwpx_text(data):
    out = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in sorted(n for n in z.namelist() if re.match(r"Contents/section\d+\.xml", n)):
            xml = z.read(name).decode("utf-8", "replace")
            for para in re.findall(r"<hp:p\b.*?</hp:p>", xml, re.S):
                t = "".join(html.unescape(x) for x in re.findall(r"<hp:t>(.*?)</hp:t>", para, re.S))
                if t.strip():
                    out.append(t.strip())
    return "\n".join(out)


def attachment_text(attach):
    """읽을 수 있는 첫 첨부(PDF/HWPX)의 글자를 돌려준다."""
    for url, name in attach:
        ext = name.lower().rsplit(".", 1)[-1]
        if ext not in ("pdf", "hwpx"):
            continue
        data = fetch(url)
        text = pdf_text(data) if ext == "pdf" else hwpx_text(data)
        if text.strip():
            return name, text
    return "", ""


def main():
    with open(LIST_CSV, encoding="utf-8-sig") as f:
        rows = sorted(csv.DictReader(f), key=lambda r: r["날짜"], reverse=True)[:LIMIT]

    _robots.parse(urllib.request.urlopen(
        urllib.request.Request(BASE + "/robots.txt", headers={"User-Agent": USER_AGENT}), timeout=20
    ).read().decode().splitlines())
    _last_request[0] = time.time()

    summaries = json.loads(SUMMARIES.read_text(encoding="utf-8")) if SUMMARIES.exists() else {}
    results = []
    with TEXT_OUT.open("w", encoding="utf-8") as tf:
        for r in rows:
            title, date, body, attach = parse_detail(fetch(r["링크"]).decode("utf-8", "replace"))
            src, text = attachment_text(attach)
            text = re.sub(r"[\x00-\x08\x0b-\x1f]", "", text)  # PDF에서 딸려 온 제어문자 제거
            tf.write(f"##### {date} {title}\n[본문] {body or '(글 없음, 그림만 있음)'}\n[첨부] {src}\n{text}\n\n")
            s = summaries.get(title, {})
            results.append({
                "제목": title,  # 상세 페이지 h6: 목록과 달리 잘리지 않은 전체 제목
                "날짜": date,
                "링크": r["링크"],
                "대상": s.get("대상", ""),
                "기한": s.get("기한", ""),
                "한 줄 요약": s.get("한 줄 요약", "(요약 필요: notices_detail_text.txt를 읽고 summaries.json에 추가)"),
                "요약 근거": f"첨부 {src}" if src else ("본문" if body else "없음"),
            })
            print(date, title, "| 본문", len(body), "자 | 첨부", src, len(text), "자", "| 요약 있음" if s else "| 요약 없음")

    with OUT.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(results)
    save_xlsx(results)
    print(f"저장: {OUT.name}, {OUT.with_suffix('.xlsx').name} ({len(results)}건)")


def save_xlsx(results):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    wb = Workbook()
    ws = wb.active
    ws.title = "공지 상세"
    ws.append(FIELDS)
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in results:
        ws.append([r[k] for k in FIELDS])
        link = ws.cell(row=ws.max_row, column=FIELDS.index("링크") + 1)
        link.value, link.hyperlink = "열기", r["링크"]
        link.font = Font(color="0563C1", underline="single")
    for col, width in zip("ABCDEFG", [42, 12, 7, 32, 36, 60, 30]):
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    wb.save(OUT.with_suffix(".xlsx"))


if __name__ == "__main__":
    main()
