"""신청명단.xlsx 와 출석부_현장.xlsx 를 대조해 출석/결석/현장 등록 시트로 나눈다. 원본은 읽기만 한다.

같은 사람 기준: 이름 + 연락처 숫자(하이픈·공백 제거)
  - 이름만으로는 부족: 신청명단에 김민준이 2명(경영학과/간호학과) → 누가 왔는지 구분 불가
  - 연락처는 출석부에 '010-1234-5678' 과 '01012345678' 이 섞여 있어 숫자만 비교

사용법
  python check_attendance.py            # 미리보기 (저장 안 함)
  python check_attendance.py --apply    # output/출석대조결과.xlsx 저장 + 검증
"""
import argparse
import re
import sys
from datetime import time
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

BASE = Path(__file__).resolve().parent
APPLY_FILE = BASE / "신청명단.xlsx"
ATTEND_FILE = BASE / "출석부_현장.xlsx"
OUT = BASE / "output" / "출석대조결과.xlsx"


def digits(v):
    return re.sub(r"\D", "", str(v or ""))


def fmt_phone(v):
    d = digits(v)
    return f"{d[:3]}-{d[3:7]}-{d[7:]}" if len(d) == 11 else str(v or "")


def to_time(v):
    """'9:56' 같은 문자열을 시각으로 (정렬·표시용)."""
    if isinstance(v, time):
        return v
    m = re.match(r"^\s*(\d{1,2}):(\d{2})", str(v or ""))
    return time(int(m.group(1)), int(m.group(2))) if m else None


def read(path):
    ws = load_workbook(path, read_only=True).active
    rows = ws.iter_rows(values_only=True)
    header = [str(h).strip() for h in next(rows)]
    out = []
    for r in rows:
        if all(v in (None, "") for v in r):
            continue
        rec = {h: (v.strip() if isinstance(v, str) else v) for h, v in zip(header, r)}
        out.append(rec)
    return header, out


def key(rec):
    return (str(rec["이름"]).replace(" ", ""), digits(rec["연락처"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    _, applied = read(APPLY_FILE)
    _, attended = read(ATTEND_FILE)
    arrive = {key(r): r for r in attended}
    applied_keys = {key(r) for r in applied}

    present = [{**r, "연락처": fmt_phone(r["연락처"]), "도착시간": to_time(arrive[key(r)]["도착시간"])}
               for r in applied if key(r) in arrive]
    absent = [{**r, "연락처": fmt_phone(r["연락처"])} for r in applied if key(r) not in arrive]
    walkin = [{**r, "연락처": fmt_phone(r["연락처"]), "도착시간": to_time(r["도착시간"])}
              for r in attended if key(r) not in applied_keys]
    present.sort(key=lambda r: r["도착시간"] or time(23, 59))
    walkin.sort(key=lambda r: r["도착시간"] or time(23, 59))

    print(f"신청명단 {len(applied)}명, 출석부 {len(attended)}행  (기준: 이름 + 연락처 숫자)")
    print(f"  출석 {len(present)}명 | 결석 {len(absent)}명 | 현장 등록 {len(walkin)}명")
    print("\n[결석]")
    for r in absent:
        print(f"  {r['이름']:<6} {r['학과']:<14} {r['연락처']}")
    print("\n[현장 등록] (신청명단에 없음)")
    for r in walkin:
        print(f"  {r['이름']:<6} {r['연락처']}  {r['도착시간']:%H:%M}")
    kim = [r for r in applied if r["이름"] == "김민준"]
    if kim:
        print("\n[동명이인 김민준]")
        for r in kim:
            print(f"  {r['학과']:<6} {fmt_phone(r['연락처'])} → {'출석' if key(r) in arrive else '결석'}")

    c1 = len(present) + len(absent) == len(applied)
    c2 = len(present) + len(walkin) == len(attended)
    print("\n[숫자 검증]")
    print(f"  출석 {len(present)} + 결석 {len(absent)} = {len(present) + len(absent)}  vs 신청 인원 {len(applied)} → {'통과' if c1 else '실패'}")
    print(f"  출석 {len(present)} + 현장 등록 {len(walkin)} = {len(present) + len(walkin)}  vs 출석부 행 수 {len(attended)} → {'통과' if c2 else '실패'}")

    if not args.apply:
        print(f"\n미리보기입니다. 저장하려면:  python check_attendance.py --apply  → {OUT.relative_to(BASE)}")
        return

    wb = Workbook()
    wb.remove(wb.active)
    sheets = [
        ("출석", ["이름", "학과", "학년", "연락처", "도착시간"], present),
        ("결석", ["이름", "학과", "학년", "연락처"], absent),
        ("현장 등록", ["이름", "연락처", "도착시간"], walkin),
    ]
    widths = {"이름": 12, "학과": 24, "학년": 8, "연락처": 16, "도착시간": 10}
    for title, cols, data in sheets:
        ws = wb.create_sheet(title)
        ws.append(cols)
        for r in data:
            ws.append([r.get(c) for c in cols])
        for i, c in enumerate(cols, 1):
            cell = ws.cell(1, i)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F3864")
            cell.alignment = Alignment(horizontal="center")
            ws.column_dimensions[cell.column_letter].width = widths[c]
            if c == "도착시간":
                for row in ws.iter_rows(min_row=2, min_col=i, max_col=i):
                    row[0].number_format = "h:mm"
        ws.freeze_panes = "A2"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    try:
        wb.save(OUT)
    except PermissionError:
        sys.exit(f"{OUT.name} 이(가) 열려 있어 저장할 수 없습니다. 엑셀을 닫고 다시 실행하세요.")

    # 저장한 파일을 다시 읽어 시트별 행 수 확인
    saved = load_workbook(OUT)
    n = {ws.title: ws.max_row - 1 for ws in saved}
    ok = n["출석"] + n["결석"] == len(applied) and n["출석"] + n["현장 등록"] == len(attended)
    print(f"\n저장: {OUT.relative_to(BASE)}  시트 {saved.sheetnames}")
    print(f"  저장된 행 수 출석 {n['출석']}, 결석 {n['결석']}, 현장 등록 {n['현장 등록']} → 검증 {'통과' if ok else '실패'}")


if __name__ == "__main__":
    main()
