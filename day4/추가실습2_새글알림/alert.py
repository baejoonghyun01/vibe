"""새 공지만 골라 alert.md로 알리고, 본 글 목록(seen_links.txt)을 갱신한다.

입력
- 공지 목록: 4일차_추가실습파일/공지샘플/notices_sample.xlsx (시트 이름 notices_sample.csv)
- 이미 본 링크: seen_links.txt (없으면 공지샘플/seen_links.docx 로 처음 한 번 만든다)

규칙
- seen_links에 없는 링크만 새 글
- 같은 링크는 한 번만 (먼저 나온 행 유지)
- 날짜는 YYYY-MM-DD
- 새 글이 0건이면 alert.md에 '새 공지 없음'
- alert.md를 다 쓴 뒤에만 seen_links.txt 갱신

사용법
    python alert.py
두 번 연속 실행하면 두 번째에는 '새 공지 없음'이 나와야 정상.
"""
import re
import sys
import zipfile
from datetime import date, datetime
from pathlib import Path

import openpyxl

HERE = Path(__file__).parent
SAMPLE_DIR = HERE.parent / "4일차_추가실습파일" / "공지샘플"
NOTICES = SAMPLE_DIR / "notices_sample.xlsx"
SEEN_DOCX = SAMPLE_DIR / "seen_links.docx"
SEEN = HERE / "seen_links.txt"
ALERT = HERE / "alert.md"
ALERT_XLSX = HERE / "alert.xlsx"


def read_docx_lines(path):
    xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    lines = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        t = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p)).strip()
        if t:
            lines.append(t)
    return lines


def load_seen():
    if not SEEN.exists():
        links = read_docx_lines(SEEN_DOCX)
        SEEN.write_text("\n".join(links) + "\n", encoding="utf-8")
        print(f"seen_links.txt 처음 생성: {SEEN_DOCX.name}에서 {len(links)}개")
    return [l.strip() for l in SEEN.read_text(encoding="utf-8").splitlines() if l.strip()]


def to_ymd(v):
    """datetime, '2026.12.03', '2026/12/03', '2026-12-3' 등을 YYYY-MM-DD로."""
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    m = re.fullmatch(r"\s*(\d{4})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{1,2})\s*\.?\s*", str(v or ""))
    if not m:
        raise ValueError(f"날짜 형식을 알 수 없음: {v!r}")
    return date(*map(int, m.groups())).isoformat()


def load_notices():
    ws = openpyxl.load_workbook(NOTICES, read_only=True).worksheets[0]
    rows = ws.iter_rows(values_only=True)
    header = [str(h).strip() for h in next(rows)]
    out = []
    for r in rows:
        if not any(r):
            continue
        d = dict(zip(header, r))
        out.append({
            "번호": int(d["번호"]),
            "제목": str(d["제목"]).strip(),
            "분류": str(d["분류"]).strip(),
            "작성부서": str(d["작성부서"]).strip(),
            "등록일": to_ymd(d["등록일"]),
            "링크": str(d["링크"]).strip(),
        })
    return out


def save_xlsx(new, now):
    """엑셀로 볼 alert.xlsx: 날짜는 진짜 날짜 칸(정렬 가능), 링크는 '열기'를 누르면 열림."""
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "새 공지"
    fields = ["번호", "등록일", "분류", "제목", "작성부서", "링크"]
    ws.append(fields)
    head_fill = PatternFill("solid", fgColor="1F2A44")
    line = Side(style="thin", color="DDE0E8")
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = head_fill
        c.alignment = Alignment(horizontal="center")
    if not new:
        ws.append(["", "", "", "새 공지 없음", "", ""])
    for n in new:
        ws.append([n["번호"], date.fromisoformat(n["등록일"]), n["분류"], n["제목"], n["작성부서"], "열기"])
        r = ws.max_row
        ws.cell(r, 2).number_format = "yyyy-mm-dd"
        link = ws.cell(r, 6)
        link.hyperlink = n["링크"]
        link.font = Font(color="0563C1", underline="single")
    for row in ws.iter_rows(min_row=1, max_row=ws.max_row):
        for c in row:
            c.border = Border(top=line, bottom=line, left=line, right=line)
    for col, width in zip("ABCDEF", [8, 12, 8, 44, 12, 8]):
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "A2"
    if new:
        ws.auto_filter.ref = ws.dimensions
    ws.cell(ws.max_row + 2, 1, f"생성: {now} / 새 공지 {len(new)}건").font = Font(color="5B6475")
    wb.save(ALERT_XLSX)


def main():
    seen = load_seen()
    seen_set = set(seen)
    notices = load_notices()

    unique, dup = {}, 0
    for n in notices:
        if n["링크"] in unique:
            dup += 1
            continue
        unique[n["링크"]] = n
    new = sorted((n for l, n in unique.items() if l not in seen_set),
                 key=lambda n: (n["등록일"], n["번호"]))

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    md = [f"# 새 공지 알림 ({now})", ""]
    if not new:
        md += ["새 공지 없음", ""]
    else:
        by_cat = {}
        for n in new:
            by_cat[n["분류"]] = by_cat.get(n["분류"], 0) + 1
        md += [
            f"새 공지 **{len(new)}건** ({new[0]['등록일']} ~ {new[-1]['등록일']})",
            "",
            "분류별: " + ", ".join(f"{k} {v}건" for k, v in sorted(by_cat.items(), key=lambda x: -x[1])),
            "",
            "| 등록일 | 분류 | 제목 | 작성부서 | 링크 |",
            "|---|---|---|---|---|",
        ]
        md += [f"| {n['등록일']} | {n['분류']} | {n['제목']} | {n['작성부서']} | {n['링크']} |" for n in new]
        md.append("")
    md += [
        "---",
        f"- 전체 {len(notices)}행, 중복 링크 {dup}건 제외 → {len(unique)}건",
        f"- 이미 본 글 {len(unique) - len(new)}건 제외 → 새 글 {len(new)}건",
        "",
    ]
    ALERT.write_text("\n".join(md), encoding="utf-8")
    save_xlsx(new, now)

    if new:
        SEEN.write_text("\n".join(seen + [n["링크"] for n in new]) + "\n", encoding="utf-8")

    print(f"전체 {len(notices)}행 / 중복 {dup} / 이미 봄 {len(unique) - len(new)} / 새 글 {len(new)}")
    print(f"alert.md, alert.xlsx 저장, seen_links.txt {len(seen)} -> {len(seen) + len(new)}개")


if __name__ == "__main__":
    sys.exit(main())
