"""공통/참가자명단.xlsx 를 학과별 파일 output/학과별/명단_학과이름.xlsx 로 나눈다. 원본은 읽기만 한다.

사용법
  python split_by_dept.py            # 미리보기: 학과별 인원만 세어 보여줌
  python split_by_dept.py --apply    # 학과별 파일 저장 + 검증

방법: 원본 통합문서를 열어 다른 학과 행만 지우고 새 이름으로 저장한다.
      그래서 머리글 서식, 열 너비, 틀 고정 등이 원본과 똑같이 유지된다.
검증: 인원 합계(파일별 행 수 합 = 원본 인원), 머리글 값·굵게, 열 너비, 학과 섞임 여부, 원본 변경 여부.
"""
import argparse
import hashlib
import re
import sys
from collections import Counter
from pathlib import Path

import openpyxl

BASE = Path(__file__).resolve().parent
SRC = BASE.parent / "공통" / "참가자명단.xlsx"
OUT = BASE / "output" / "학과별"
SHEET = "명단"
DEPT_COL = "학과"


def safe(name):
    return re.sub(r'[\\/:*?"<>|]', "_", str(name)).strip() or "미기재"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    src_hash = hashlib.sha256(SRC.read_bytes()).hexdigest()
    wb0 = openpyxl.load_workbook(SRC)
    ws0 = wb0[SHEET]
    header = [c.value for c in ws0[1]]
    di = header.index(DEPT_COL)
    rows = [r for r in ws0.iter_rows(min_row=2, values_only=True) if any(v not in (None, "") for v in r)]
    counts = Counter((r[di] or "미기재") for r in rows)

    print(f"원본: {SRC}  총 {len(rows)}명, {len(counts)}개 학과\n")
    print("[학과별 인원]")
    for d, n in counts.most_common():
        print(f"  {d:<14} {n:>3}명  → 명단_{safe(d)}.xlsx")
    print(f"  {'합계':<13} {sum(counts.values()):>3}명")

    if not args.apply:
        print(f"\n미리보기입니다. 저장하려면:  python split_by_dept.py --apply  → {OUT.relative_to(BASE)}")
        return

    OUT.mkdir(parents=True, exist_ok=True)
    src_widths = {k: v.width for k, v in ws0.column_dimensions.items()}
    src_hdr_bold = [c.font.b for c in ws0[1]]

    print(f"\n[저장 및 검증] {OUT.relative_to(BASE)}")
    total, problems = 0, []
    for dept in counts:
        wb = openpyxl.load_workbook(SRC)
        ws = wb[SHEET]
        for r in range(ws.max_row, 1, -1):          # 아래에서부터 다른 학과 행 삭제
            if (ws.cell(r, di + 1).value or "미기재") != dept:
                ws.delete_rows(r)
        path = OUT / f"명단_{safe(dept)}.xlsx"
        try:
            wb.save(path)
        except PermissionError:
            sys.exit(f"{path.name} 이(가) 열려 있어 저장할 수 없습니다. 엑셀을 닫고 다시 실행하세요.")

        # 저장한 파일을 다시 열어서 확인
        chk = openpyxl.load_workbook(path)[SHEET]
        data = [r for r in chk.iter_rows(min_row=2, values_only=True) if any(v not in (None, "") for v in r)]
        hdr_ok = [c.value for c in chk[1]] == header and [c.font.b for c in chk[1]] == src_hdr_bold
        width_ok = {k: v.width for k, v in chk.column_dimensions.items()} == src_widths
        dept_ok = all((r[di] or "미기재") == dept for r in data)
        count_ok = len(data) == counts[dept]
        total += len(data)
        mark = "통과" if all([hdr_ok, width_ok, dept_ok, count_ok]) else "실패"
        if mark == "실패":
            problems.append(path.name)
        print(f"  {path.name:<28} {len(data):>3}명 | 머리글 {'O' if hdr_ok else 'X'} | 열 너비 {'O' if width_ok else 'X'}"
              f" | 학과 섞임 {'없음' if dept_ok else '있음'} | {mark}")

    files = sorted(OUT.glob("명단_*.xlsx"))
    print(f"\n인원 합계: 파일별 합 {total}명 = 원본 {len(rows)}명 → {'통과' if total == len(rows) else '실패'}")
    print(f"파일 수: {len(files)}개 = 학과 수 {len(counts)}개 → {'통과' if len(files) == len(counts) else '실패'}")
    same = hashlib.sha256(SRC.read_bytes()).hexdigest() == src_hash
    print(f"원본 변경 없음(해시 비교): {'통과' if same else '실패'}")
    print("→ 전체 검증 " + ("통과" if not problems and total == len(rows) and same and len(files) == len(counts)
                          else f"실패 {problems}"))


if __name__ == "__main__":
    main()
