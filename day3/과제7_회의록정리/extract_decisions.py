"""회의록/*.docx에서 결정 사항을 뽑아 output/결정사항정리.xlsx로 저장합니다.

회의록마다 형식이 달라 세 가지를 모두 읽습니다.
- 글머리표: "내용 (담당: 이름, 기한: 11/10)"
- 번호 줄  : "1) 내용 / 담당 이름 / 12/20까지"
- 표       : 결정 내용 | 담당자 | 기한
'결정 사항'/'결정사항' 제목 아래부터 다음 제목 전까지를 결정 사항 구역으로 봅니다.

시트
- 결정사항   : 회의 날짜, 결정 내용, 담당자, 직책, 기한, 원본 파일 (기한 빠른 순)
- 회의록별 건수: 회의마다 건수(없으면 0), 형식, 구역 안 항목 수와 대조 결과

    python extract_decisions.py
"""

import re
import sys
from datetime import date
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BASE = Path(__file__).resolve().parent
SRC_DIR = BASE / "회의록"
OUT_FILE = BASE / "output" / "결정사항정리.xlsx"

SECTION_TITLE = re.compile(r"^결정\s*사항$")
NONE_TEXT = re.compile(r"결정(된)?\s*사항(이)?\s*없")
ROLES = ("회장", "부회장", "총무", "서기", "팀장")

BULLET = re.compile(r"^(?P<content>.+?)\s*\(\s*담당\s*[:：]\s*(?P<owner>[^,]+?)\s*,"
                    r"\s*기한\s*[:：]\s*(?P<due>[\d/.\-]+)\s*\)\s*$")
NUMBERED = re.compile(r"^\s*\d+[).]\s*(?P<content>.+?)\s*/\s*담당\s*[:：]?\s*(?P<owner>.+?)\s*/"
                      r"\s*(?P<due>[\d/.\-]+)\s*(까지)?\s*$")


def is_heading(p: Paragraph) -> bool:
    return p.style is not None and p.style.name.lower().startswith("heading")


def body_items(doc):
    """본문의 문단과 표를 문서 순서대로."""
    for el in doc.element.body.iterchildren():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "p":
            yield Paragraph(el, doc)
        elif tag == "tbl":
            yield Table(el, doc)


def meeting_date(doc, path: Path) -> date:
    for p in doc.paragraphs:
        m = re.search(r"일시\s*[:：]\s*(\d{4})-(\d{2})-(\d{2})", p.text)
        if m:
            return date(*map(int, m.groups()))
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", path.stem)  # 본문에 없으면 파일 이름에서
    return date(*map(int, m.groups()))


def parse_due(text: str, meeting: date) -> date:
    """'11/10', '3/06' 같은 월/일. 회의 날짜보다 앞서면 다음 해로 봅니다."""
    month, day = map(int, re.findall(r"\d+", text)[-2:])
    due = date(meeting.year, month, day)
    return due if due >= meeting else date(meeting.year + 1, month, day)


def split_owner(owner: str):
    owner = owner.strip()
    for role in ROLES:
        if owner.startswith(role + " "):
            return owner[len(role):].strip(), role
    return owner, ""


def extract(path: Path):
    """(회의 날짜, 결정 목록, 구역 안 항목 수, 형식들, 읽지 못한 줄)"""
    doc = Document(path)
    held = meeting_date(doc, path)
    decisions, raw_count, formats, unparsed = [], 0, set(), []
    in_section = False

    def add(content, owner, due_text, fmt):
        name, role = split_owner(owner)
        decisions.append({"회의 날짜": held, "결정 내용": content.strip(), "담당자": name,
                          "직책": role, "기한": parse_due(due_text, held), "원본 파일": path.name})
        formats.add(fmt)

    for item in body_items(doc):
        if isinstance(item, Paragraph):
            text = item.text.strip()
            if is_heading(item):
                in_section = bool(SECTION_TITLE.match(text.replace(" ", "")) or SECTION_TITLE.match(text))
                continue
            if not in_section or not text:
                continue
            if NONE_TEXT.search(text):
                formats.add("없음 문장")
                continue
            raw_count += 1
            if m := BULLET.match(text):
                add(m["content"], m["owner"], m["due"], "글머리표 (담당:, 기한:)")
            elif m := NUMBERED.match(text):
                add(m["content"], m["owner"], m["due"], "번호 줄 (1) … / 담당 / 까지)")
            else:
                unparsed.append(text)
        elif in_section:
            rows = item.rows
            header = [c.text.strip() for c in rows[0].cells]
            col = {name: header.index(name) for name in ("결정 내용", "담당자", "기한") if name in header}
            for r in rows[1:]:
                cells = [c.text.strip() for c in r.cells]
                if not any(cells):
                    continue
                raw_count += 1
                if len(col) == 3:
                    add(cells[col["결정 내용"]], cells[col["담당자"]], cells[col["기한"]], "표")
                else:
                    unparsed.append(" | ".join(cells))
    return held, decisions, raw_count, formats, unparsed


def style(ws, widths=None):
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3864")
        cell.alignment = Alignment(horizontal="center")
    for col in ws.columns:
        width = max(sum(2 if ord(ch) > 0x1100 else 1 for ch in str(c.value or "")) for c in col)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(width + 3, 60)
    ws.freeze_panes = "A2"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    files = sorted(p for p in SRC_DIR.glob("*.docx") if not p.name.startswith("~$"))
    if not files:
        print(f"회의록이 없습니다: {SRC_DIR}")
        return 1

    all_decisions, per_meeting, problems = [], [], []
    for f in files:
        held, decisions, raw, formats, unparsed = extract(f)
        all_decisions += decisions
        ok = len(decisions) == raw and not unparsed
        per_meeting.append((held, f.name, len(decisions), raw, ", ".join(sorted(formats)) or "구역 비어 있음", ok))
        problems += [f"{f.name}: 읽지 못한 줄 '{u}'" for u in unparsed]

    all_decisions.sort(key=lambda d: (d["기한"], d["회의 날짜"]))

    if "--preview" in sys.argv[1:]:  # 저장하지 않고 결과만 보여줌
        print(f"[미리보기 - 저장하지 않음] 회의록 {len(files)}개\n")
        for held, name, n, raw, fmt, ok in per_meeting:
            print(f"  {held}  {n}건  {'' if ok else '(확인 필요)'} {fmt}")
        print("\n  기한 빠른 순:")
        for d in all_decisions:
            who = f"{d['담당자']}({d['직책']})" if d["직책"] else d["담당자"]
            print(f"    {d['기한']}  {d['결정 내용']}  - {who}")
        for p in problems:
            print(f"  [확인 필요] {p}")
        note = "  (이미 있는 파일을 덮어씁니다)" if OUT_FILE.exists() else ""
        print(f"\n  만들 파일: {OUT_FILE}{note}")
        return 0

    wb = Workbook()
    ws = wb.active
    ws.title = "결정사항"
    cols = ["회의 날짜", "결정 내용", "담당자", "직책", "기한", "원본 파일"]
    ws.append(["번호"] + cols)
    for i, d in enumerate(all_decisions, start=1):
        ws.append([i] + [d[c] for c in cols])
    for row in ws.iter_rows(min_row=2):
        row[1].number_format = row[5].number_format = "yyyy-mm-dd"
    style(ws)
    ws.column_dimensions["B"].width = ws.column_dimensions["F"].width = 13

    ws2 = wb.create_sheet("회의록별 건수")
    ws2.append(["회의 날짜", "원본 파일", "결정 건수", "구역 안 항목 수", "대조", "형식"])
    for held, name, n, raw, fmt, ok in per_meeting:
        ws2.append([held, name, n, raw, "일치" if ok else "확인 필요", fmt])
    total = sum(n for _, _, n, _, _, _ in per_meeting)
    ws2.append(["합계", f"{len(files)}개 회의", total, sum(r for _, _, _, r, _, _ in per_meeting), "", ""])
    for cell in ws2[ws2.max_row]:
        cell.font = Font(bold=True)
    for row in ws2.iter_rows(min_row=2, max_row=ws2.max_row - 1):
        row[0].number_format = "yyyy-mm-dd"
    style(ws2)
    ws2.column_dimensions["A"].width = 13

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    try:
        wb.save(OUT_FILE)
    except PermissionError:
        print(f"저장 실패: {OUT_FILE.name}이 엑셀에서 열려 있으면 닫고 다시 실행하세요.")
        return 1

    print(f"저장: {OUT_FILE}\n")
    print("회의록별 건수")
    for held, name, n, raw, fmt, ok in per_meeting:
        print(f"  {held}  {n}건  (구역 안 항목 {raw}개, {'일치' if ok else '확인 필요'})  {fmt}")
    print(f"  합계 {total}건 / 결정사항 시트 {len(all_decisions)}행 "
          f"{'일치' if total == len(all_decisions) else '불일치'}")
    for p in problems:
        print(f"  [확인 필요] {p}")
    passed = all(ok for *_, ok in per_meeting) and total == len(all_decisions)
    print(f"\n{'대조 통과' if passed else '대조 실패'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
