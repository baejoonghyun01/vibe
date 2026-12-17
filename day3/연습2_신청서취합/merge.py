"""신청서/ 폴더의 엑셀 파일을 하나로 합쳐 참가자명단.xlsx를 만듭니다.

만드는 시트
- 명단   : 최종 참가자 (번호, 이름, 학과, 학년, 연락처, 신청일, 원본파일)
- 집계   : 요약(원본/빈 행/중복/최종) + 학과 x 학년 표(행·열 합계)
- 차트   : 학과별 학년별 가로 누적 막대
- 지운 행: 버린 빈 행과 중복 행, 원본 위치와 이유

처리 규칙
- 열 이름 통일: '전화번호' -> '연락처'. 제목 줄이 있으면 '이름'이 있는 줄을 열 이름 줄로 씀
- 빈 행은 버림
- 이름 + 연락처(숫자만 비교)가 같으면 중복, 처음 나온 행만 남김
- 학과명 공백 제거, 연락처는 010-1234-5678 형식으로 통일, 학년 빈칸은 '미기재'로 집계

저장한 파일을 다시 열어 숫자가 맞는지 스스로 검사하고 '검증 통과/실패'를 출력합니다.

    python merge.py
"""

import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BASE = Path(__file__).resolve().parent
SRC_DIR = BASE / "신청서"
OUT_FILE = BASE / "참가자명단.xlsx"

COLUMNS = ["이름", "학과", "학년", "연락처", "신청일"]
RENAME = {"전화번호": "연락처"}
NO_GRADE = "미기재"

SHEET_LIST, SHEET_STATS, SHEET_CHART, SHEET_REMOVED = "명단", "집계", "차트", "지운 행"

HEADER_FONT = Font(bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor="1F3864")  # 남색
BOLD = Font(bold=True)
# 학년 색: 정해진 순서의 범주 색 (1~4학년), 미기재는 회색
GRADE_COLORS = ["257DE0", "F47230", "00B894", "F2A600"]
NO_GRADE_COLOR = "A6A6A6"


# ---------------------------------------------------------------- 읽기·정리
def clean(value):
    """앞뒤 공백 제거, 빈 문자열은 None."""
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def phone_digits(value) -> str:
    return re.sub(r"\D", "", str(value or ""))


def format_phone(value):
    """010-1234-5678 형식으로 통일. 형식이 맞지 않으면 원래 값 유지."""
    d = phone_digits(value)
    if len(d) == 11:
        return f"{d[:3]}-{d[3:7]}-{d[7:]}"
    if len(d) == 10:
        return f"{d[:3]}-{d[3:6]}-{d[6:]}"
    return value


def read_file(path: Path):
    """(원본 행 번호, {열이름: 값}) 목록. 빈 행은 값이 모두 None."""
    ws = load_workbook(path, read_only=True, data_only=True).active
    rows = list(ws.iter_rows(values_only=True))

    header_idx = next((i for i, row in enumerate(rows)
                       if any(clean(c) == "이름" for c in row)), None)
    if header_idx is None:
        raise ValueError(f"'이름' 열을 찾을 수 없습니다: {path.name}")

    header = [RENAME.get(clean(c), clean(c)) for c in rows[header_idx]]
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        raise ValueError(f"{path.name}: 열이 없습니다 {missing}")

    records = []
    for row_no, row in enumerate(rows[header_idx + 1:], start=header_idx + 2):
        rec = {}
        for col in COLUMNS:
            i = header.index(col)
            rec[col] = clean(row[i]) if i < len(row) else None
        records.append((row_no, rec))
    return records


def collect(files):
    kept, removed = [], []
    seen = {}  # (이름, 연락처 숫자) -> 남긴 행 위치
    total = blank = dup = 0
    for path in files:
        for row_no, rec in read_file(path):
            total += 1
            if all(v is None for v in rec.values()):
                blank += 1
                removed.append((path.name, row_no, rec, "빈 행"))
                continue
            if rec["학과"]:
                rec["학과"] = re.sub(r"\s+", "", rec["학과"])
            key = (rec["이름"], phone_digits(rec["연락처"]))
            if key in seen:
                dup += 1
                removed.append((path.name, row_no, rec, f"중복 (남긴 행: {seen[key]})"))
                continue
            seen[key] = f"{path.name} {row_no}행"
            rec["연락처"] = format_phone(rec["연락처"])
            kept.append((path.name, row_no, rec))
    return kept, removed, {"files": len(files), "total": total, "blank": blank, "dup": dup}


def grade_label(value):
    return f"{value}학년" if value not in (None, "") else NO_GRADE


def crosstab(records):
    """(학과 목록[인원 많은 순], 학년 목록, {(학과, 학년): 인원})"""
    counts = Counter((r["학과"] or "(학과 미기재)", grade_label(r["학년"])) for r in records)
    dept_total = Counter()
    for (d, _), n in counts.items():
        dept_total[d] += n
    depts = sorted(dept_total, key=lambda d: (-dept_total[d], d))
    labels = {g for _, g in counts}
    grades = sorted((g for g in labels if g != NO_GRADE), key=lambda g: int(g[:-2]))
    if NO_GRADE in labels:
        grades.append(NO_GRADE)
    return depts, grades, counts


# ---------------------------------------------------------------- 서식
def display_width(value) -> int:
    """한글 등 전각 문자는 2칸으로 계산한 글자 폭."""
    if value is None:
        return 0
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in str(value))


def style_header_row(ws, row):
    for cell in ws[row]:
        if cell.value is not None:
            cell.font, cell.fill = HEADER_FONT, HEADER_FILL
            cell.alignment = Alignment(horizontal="center", vertical="center")


def fit_columns(ws):
    for col_cells in ws.columns:
        width = max(display_width(c.value) for c in col_cells)
        ws.column_dimensions[get_column_letter(col_cells[0].column)].width = width + 3


def write_table(ws, header, rows):
    ws.append(header)
    for r in rows:
        ws.append(r)
    style_header_row(ws, 1)
    fit_columns(ws)
    ws.freeze_panes = "A2"


# ---------------------------------------------------------------- 시트 만들기
def build_stats_sheet(ws, stats, kept_count, depts, grades, counts):
    """요약 + 학과 x 학년 표. 차트가 참조할 표 위치를 돌려줍니다."""
    summary = [
        ("읽은 파일", stats["files"]),
        ("원본 총 행 수 (열 이름 줄 제외)", stats["total"]),
        ("빈 행", stats["blank"]),
        ("중복", stats["dup"]),
        ("최종 인원", kept_count),
    ]
    ws.append(["항목", "값"])
    for item in summary:
        ws.append(list(item))
    ws.cell(ws.max_row, 1).font = ws.cell(ws.max_row, 2).font = BOLD
    style_header_row(ws, 1)

    ws.append([])
    ws.append(["학과별 학년별 인원"])
    ws.cell(ws.max_row, 1).font = Font(bold=True, size=12)

    header_row = ws.max_row + 1
    ws.append(["학과"] + grades + ["합계"])
    style_header_row(ws, header_row)
    for d in depts:
        row = [counts[(d, g)] for g in grades]
        ws.append([d] + row + [sum(row)])
    col_sums = [sum(counts[(d, g)] for d in depts) for g in grades]
    ws.append(["합계"] + col_sums + [sum(col_sums)])
    for cell in ws[ws.max_row]:
        cell.font = BOLD

    fit_columns(ws)
    ws.freeze_panes = "A2"
    return {"header_row": header_row, "first": header_row + 1,
            "last": header_row + len(depts), "grade_cols": len(grades)}


def build_chart_sheet(ws, stats_ws, table, grades):
    chart = BarChart()
    chart.type = "bar"           # 가로 막대: 긴 학과명이 잘 읽힘
    chart.grouping = "stacked"   # 학년을 한 막대에 쌓음
    chart.overlap = 100
    chart.gapWidth = 50
    chart.title = "학과별 학년별 참가 인원"
    chart.title.overlay = False

    data = Reference(stats_ws, min_col=2, max_col=1 + table["grade_cols"],
                     min_row=table["header_row"], max_row=table["last"])
    cats = Reference(stats_ws, min_col=1, min_row=table["first"], max_row=table["last"])
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)

    for series, grade in zip(chart.series, grades):
        color = NO_GRADE_COLOR if grade == NO_GRADE else GRADE_COLORS[int(grade[:-2]) - 1]
        series.graphicalProperties.solidFill = color
        series.graphicalProperties.line.solidFill = "FFFFFF"  # 조각 사이 흰 경계선
        series.graphicalProperties.line.width = 19050          # 1.5pt

    chart.x_axis.scaling.orientation = "maxMin"  # 인원 많은 학과가 위로
    chart.y_axis.crosses = "max"                 # 숫자 축은 아래에
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.y_axis.majorUnit = 1
    chart.y_axis.scaling.min = 0
    chart.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill="E0E0E0"))
    chart.legend.position = "b"
    chart.legend.overlay = False                 # 범례가 축 숫자를 가리지 않게
    chart.width, chart.height = 22, 12
    ws.add_chart(chart, "B2")


def build_workbook(kept, removed, stats):
    records = [rec for _, _, rec in kept]
    depts, grades, counts = crosstab(records)

    wb = Workbook()
    ws_list = wb.active
    ws_list.title = SHEET_LIST
    write_table(ws_list, ["번호"] + COLUMNS + ["원본파일"],
                [[i] + [rec[c] for c in COLUMNS] + [f"{f} {n}행"]
                 for i, (f, n, rec) in enumerate(kept, start=1)])

    ws_stats = wb.create_sheet(SHEET_STATS)
    table = build_stats_sheet(ws_stats, stats, len(kept), depts, grades, counts)

    build_chart_sheet(wb.create_sheet(SHEET_CHART), ws_stats, table, grades)

    ws_removed = wb.create_sheet(SHEET_REMOVED)
    write_table(ws_removed, ["원본파일", "행"] + COLUMNS + ["삭제 이유"],
                [[f, n] + [rec[c] for c in COLUMNS] + [reason]
                 for f, n, rec, reason in removed])
    return wb, table


# ---------------------------------------------------------------- 검증
def verify(path: Path, stats, table):
    """저장한 파일을 다시 열어 숫자가 맞는지 검사. (항목, 통과 여부, 설명) 목록."""
    wb = load_workbook(path)
    results = []

    def check(name, ok, detail):
        results.append((name, bool(ok), detail))

    need = [SHEET_LIST, SHEET_STATS, SHEET_CHART, SHEET_REMOVED]
    check("시트 4개", all(s in wb.sheetnames for s in need), f"있는 시트: {wb.sheetnames}")
    if not results[-1][1]:
        return results

    people = [r for r in wb[SHEET_LIST].iter_rows(min_row=2, values_only=True) if r[1]]
    n = len(people)
    expect = stats["total"] - stats["blank"] - stats["dup"]
    check("원본 - 빈 행 - 중복 = 명단", expect == n,
          f"{stats['total']} - {stats['blank']} - {stats['dup']} = {expect}, 명단 {n}명")

    removed = [r for r in wb[SHEET_REMOVED].iter_rows(min_row=2, values_only=True) if r[0]]
    check("지운 행 = 빈 행 + 중복", len(removed) == stats["blank"] + stats["dup"],
          f"지운 행 {len(removed)}행, 빈 행 {stats['blank']} + 중복 {stats['dup']}")

    ws = wb[SHEET_STATS]
    summary = {ws.cell(r, 1).value: ws.cell(r, 2).value for r in range(2, 7)}
    check("집계 요약 = 실제 값",
          summary.get("최종 인원") == n and summary.get("빈 행") == stats["blank"]
          and summary.get("중복") == stats["dup"],
          f"요약: {summary}")

    # 명단 시트에서 직접 다시 센 값과 집계표 비교
    recount = Counter(((r[2] or "(학과 미기재)"), grade_label(r[3])) for r in people)
    h = table["header_row"]
    grades = [ws.cell(h, c).value for c in range(2, 2 + table["grade_cols"])]
    total_col = 2 + table["grade_cols"]
    total_row = table["last"] + 1

    cell_errors, row_errors = [], []
    for r in range(table["first"], table["last"] + 1):
        dept = ws.cell(r, 1).value
        vals = [ws.cell(r, c).value for c in range(2, total_col)]
        for g, v in zip(grades, vals):
            if recount[(dept, g)] != v:
                cell_errors.append(f"{dept} {g}: 표 {v}, 실제 {recount[(dept, g)]}")
        if sum(vals) != ws.cell(r, total_col).value:
            row_errors.append(dept)
    depts_in_table = {ws.cell(r, 1).value for r in range(table["first"], table["last"] + 1)}
    check("집계표 칸마다 명단과 일치", not cell_errors and depts_in_table == {d for d, _ in recount},
          "; ".join(cell_errors) or f"학과 {len(depts_in_table)}개 x 학년 {len(grades)}칸 모두 일치")
    check("학과별 합계(행 합계)", not row_errors, ", ".join(row_errors) or "모두 일치")

    col_ok = all(sum(ws.cell(r, c).value for r in range(table["first"], table["last"] + 1))
                 == ws.cell(total_row, c).value for c in range(2, total_col + 1))
    grade_totals = {g: sum(v for (_, gg), v in recount.items() if gg == g) for g in grades}
    check("학년별 합계(열 합계)", col_ok, f"{grade_totals}")
    check("집계표 전체 합계 = 명단", ws.cell(total_row, total_col).value == n,
          f"집계표 {ws.cell(total_row, total_col).value}, 명단 {n}")

    charts = wb[SHEET_CHART]._charts
    if len(charts) != 1:
        check("차트가 집계표를 가리킴", False, f"차트 {len(charts)}개")
    else:
        last_col = get_column_letter(1 + table["grade_cols"])
        expect_cat = f"'{SHEET_STATS}'!$A${table['first']}:$A${table['last']}"
        series = charts[0].series
        refs_ok = len(series) == table["grade_cols"] and all(
            s.val.numRef.f == f"'{SHEET_STATS}'!${get_column_letter(i + 2)}${table['first']}"
                               f":${get_column_letter(i + 2)}${table['last']}"
            and (s.cat.strRef or s.cat.numRef).f == expect_cat
            for i, s in enumerate(series))
        check("차트가 집계표를 가리킴", refs_ok,
              f"계열 {len(series)}개, 범위 {SHEET_STATS}!B{table['first']}:{last_col}{table['last']}")
    return results


# ---------------------------------------------------------------- 실행
def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    files = sorted(p for p in SRC_DIR.glob("*.xlsx") if not p.name.startswith("~$"))
    if not files:
        print(f"엑셀 파일이 없습니다: {SRC_DIR}")
        return 1

    kept, removed, stats = collect(files)

    if "--preview" in sys.argv[1:]:  # 저장하지 않고 결과만 보여줌
        depts, grades, counts = crosstab([rec for _, _, rec in kept])
        print(f"[미리보기 - 저장하지 않음] {SRC_DIR}")
        print(f"  읽을 파일      : {stats['files']}개")
        print(f"  원본 총 행 수  : {stats['total']}행 (빈 행 {stats['blank']}, 중복 {stats['dup']})")
        print(f"  최종 인원      : {len(kept)}명")
        print(f"  학과별 인원    : " + ", ".join(
            f"{d} {sum(counts[(d, g)] for g in grades)}" for d in depts))
        print("  지울 행:")
        for f, n, rec, reason in removed:
            print(f"    {f} {n}행  {rec['이름'] or '(빈 행)'}  - {reason}")
        note = "  (이미 있는 파일을 새로 만들어 덮어씁니다)" if OUT_FILE.exists() else ""
        print(f"\n  만들 파일: {OUT_FILE}{note}")
        print("  시트: 명단, 집계, 차트, 지운 행")
        return 0

    wb, table = build_workbook(kept, removed, stats)
    try:
        wb.save(OUT_FILE)
    except PermissionError:
        print(f"저장 실패: {OUT_FILE.name} 파일이 엑셀에서 열려 있으면 닫고 다시 실행하세요.")
        return 1

    print(f"저장: {OUT_FILE}")
    print(f"  읽은 파일      : {stats['files']}개")
    print(f"  원본 총 행 수  : {stats['total']}행 (열 이름 줄 제외, 빈 행 포함)")
    print(f"  빈 행          : {stats['blank']}행")
    print(f"  중복           : {stats['dup']}행")
    print(f"  최종 인원      : {len(kept)}명")

    results = verify(OUT_FILE, stats, table)
    print("\n검증")
    for name, ok, detail in results:
        print(f"  [{'통과' if ok else '실패'}] {name} - {detail}")
    passed = all(ok for _, ok, _ in results)
    print(f"\n{'검증 통과' if passed else '검증 실패'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
