"""장학금_공고.pdf의 '신청 자격' 표를 엑셀로 옮기고, 원본과 행 수가 같은지 확인합니다.

- 표는 pdfplumber로 칸 경계를 읽어 그대로 옮깁니다 (값은 원본 글자 그대로).
- 확인 방법: 엑셀을 다시 열어 센 행 수와 PDF 표의 행 수, 그리고 PDF 본문 글에서
  '장학금명' 머리글 줄부터 '유의 사항' 전까지 따로 센 줄 수를 비교합니다.
  칸 값도 원본 줄 글자와 하나하나 대조합니다.

    python pdf_table_to_excel.py
"""

import logging
import re
import sys
from pathlib import Path

import pdfplumber
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BASE = Path(__file__).resolve().parent
PDF_FILE = BASE / "장학금_공고.pdf"
OUT_FILE = BASE / "output" / "장학금_신청자격.xlsx"
HEADER_FIRST = "장학금명"
SECTION_END = "유의 사항"

logging.getLogger("pdfminer").setLevel(logging.ERROR)  # 글꼴 정보 경고 숨김


def find_table(pdf):
    for page_no, page in enumerate(pdf.pages, start=1):
        for table in page.extract_tables():
            if table and table[0] and (table[0][0] or "").strip() == HEADER_FIRST:
                rows = [[(c or "").replace("\n", " ").strip() for c in r] for r in table]
                return page_no, rows
    raise ValueError(f"'{HEADER_FIRST}'로 시작하는 표를 찾지 못했습니다.")


def text_lines_of_table(pdf, page_no):
    """표 인식과 별개로, 본문 글에서 머리글 줄 ~ '유의 사항' 전까지의 줄."""
    lines = (pdf.pages[page_no - 1].extract_text() or "").splitlines()
    start = next(i for i, l in enumerate(lines) if l.strip().startswith(HEADER_FIRST))
    end = next((i for i, l in enumerate(lines) if l.strip() == SECTION_END), len(lines))
    return [l.strip() for l in lines[start:end] if l.strip()]


def save_excel(rows):
    wb = Workbook()
    ws = wb.active
    ws.title = "신청 자격"
    for r in rows:
        ws.append(r)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F3864")
        cell.alignment = Alignment(horizontal="center")
    for col in ws.columns:
        width = max(sum(2 if ord(ch) > 0x1100 else 1 for ch in str(c.value or "")) for c in col)
        ws.column_dimensions[get_column_letter(col[0].column)].width = width + 3
    ws.freeze_panes = "A2"
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_FILE)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    with pdfplumber.open(PDF_FILE) as pdf:
        page_no, rows = find_table(pdf)
        raw_lines = text_lines_of_table(pdf, page_no)

    if "--preview" in sys.argv[1:]:  # 저장하지 않고 읽은 표만 보여줌
        print(f"[미리보기 - 저장하지 않음] {PDF_FILE.name} {page_no}쪽 '신청 자격' 표\n")
        for r in rows:
            print("  " + " | ".join(r))
        print(f"\n  표 {len(rows) - 1}행 (본문 줄 세기 {len(raw_lines) - 1}행)")
        note = "  (이미 있는 파일을 덮어씁니다)" if OUT_FILE.exists() else ""
        print(f"  만들 파일: {OUT_FILE}{note}")
        return 0

    try:
        save_excel(rows)
    except PermissionError:
        print(f"저장 실패: {OUT_FILE.name}이 엑셀에서 열려 있으면 닫고 다시 실행하세요.")
        return 1

    saved = [list(r) for r in load_workbook(OUT_FILE).active.iter_rows(values_only=True)]
    squash = lambda s: re.sub(r"\s+", "", s or "")
    mismatched = [i for i, (row, line) in enumerate(zip(saved, raw_lines), start=1)
                  if squash("".join(str(c or "") for c in row)) != squash(line)]
    same_cells = saved == rows

    n_pdf, n_text, n_xlsx = len(rows) - 1, len(raw_lines) - 1, len(saved) - 1
    print(f"저장: {OUT_FILE}")
    print(f"  원본 {PDF_FILE.name} {page_no}쪽 '신청 자격' 표, 열 {len(rows[0])}개: {', '.join(rows[0])}\n")
    print("확인 (머리글 제외 행 수)")
    print(f"  PDF 표 인식      : {n_pdf}행")
    print(f"  PDF 본문 줄 세기 : {n_text}행")
    print(f"  저장한 엑셀      : {n_xlsx}행")
    print(f"  행 수            : {'일치' if n_pdf == n_text == n_xlsx else '불일치'}")
    print(f"  칸 값(표 인식 vs 엑셀) : {'모두 일치' if same_cells else '다름'}")
    print(f"  줄 글자(본문 vs 엑셀)  : {'모두 일치' if not mismatched else f'다른 줄 {mismatched}'}")
    passed = n_pdf == n_text == n_xlsx and same_cells and not mismatched
    print(f"\n{'확인 통과' if passed else '확인 실패'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
