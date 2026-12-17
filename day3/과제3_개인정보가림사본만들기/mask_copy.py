"""참가자명단.xlsx 의 개인정보를 가린 공유용 사본을 만든다. 원본은 읽기만 한다.

사용법
  python mask_copy.py            # 미리보기: 규칙, 특별한 경우, 앞 5명 (저장 안 함)
  python mask_copy.py --apply    # 사본 저장 + 원본 변경 여부 확인

가림 규칙 (가림_규칙.md 참고)
  이름   : 첫 글자와 마지막 글자만 남기고 가운데를 * 로   권예지 → 권*지, 남궁선우하늘 → 남****늘
           두 글자 이름은 뒤 글자를 *                     김민 → 김*
  연락처 : 가운데 네 자리를 ****                         010-1234-5678 → 010-****-5678
  학과·학년 : 그대로 (학년 '미기재'도 그대로)
"""
import argparse
import hashlib
import re
import sys
from pathlib import Path

import openpyxl

BASE = Path(__file__).resolve().parent
SRC = BASE.parent / "공통" / "참가자명단.xlsx"     # 연습3_문서생성/make_docs.py 와 같은 명단
DST = BASE / "output" / "참가자명단_공유용.xlsx"
SHEET = "명단"


def mask_name(name):
    if not isinstance(name, str) or not name.strip():
        return name
    n = name.strip()
    if len(n) == 1:
        return n
    if len(n) == 2:
        return n[0] + "*"
    return n[0] + "*" * (len(n) - 2) + n[-1]


def mask_phone(phone):
    if phone is None or str(phone).strip() == "":
        return phone
    digits = re.sub(r"\D", "", str(phone))
    if len(digits) == 11:            # 010-1234-5678
        return f"{digits[:3]}-****-{digits[7:]}"
    if len(digits) == 10:            # 02-123-4567 / 011-123-4567 등
        return f"{digits[:3]}-***-{digits[6:]}"
    return "*" * len(str(phone))     # 형식을 모르면 전부 가림


def file_hash(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read_values(p):
    wb = openpyxl.load_workbook(p, read_only=True)
    data = {ws.title: [list(r) for r in ws.iter_rows(values_only=True)] for ws in wb}
    wb.close()
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="사본 저장")
    args = ap.parse_args()

    before_hash = file_hash(SRC)
    before_mtime = SRC.stat().st_mtime
    before_vals = read_values(SRC)

    wb = openpyxl.load_workbook(SRC)            # 서식까지 그대로 가져옴 (메모리에서만 수정)
    ws = wb[SHEET]
    header = [c.value for c in ws[1]]
    ci = {h: i + 1 for i, h in enumerate(header)}
    for need in ("이름", "연락처"):
        if need not in ci:
            sys.exit(f"'{need}' 열이 없습니다. 열 이름: {header}")

    changes = []
    for r in range(2, ws.max_row + 1):
        name_c, phone_c = ws.cell(r, ci["이름"]), ws.cell(r, ci["연락처"])
        if name_c.value is None and phone_c.value is None:
            continue
        old = (name_c.value, phone_c.value)
        name_c.value = mask_name(name_c.value)
        phone_c.value = mask_phone(phone_c.value)
        row = {h: ws.cell(r, ci[h]).value for h in header}
        changes.append((old, row))

    print(f"원본: {SRC}  ({len(changes)}명)")
    print("규칙: 이름 가운데 글자 → *, 연락처 가운데 네 자리 → ****, 학과·학년 그대로\n")

    def line(old, row):
        rest = ", ".join(f"{h} {row[h]}" for h in header if h not in ("이름", "연락처"))
        return f"  {old[0]:<7} → {row['이름']:<7} | {old[1]} → {row['연락처']} | {rest}"

    print("[특별한 경우]")
    special = [(o, r) for o, r in changes
               if len(str(o[0])) != 3 or r.get("학년") in (None, "", "미기재")
               or sum(1 for x, _ in changes if x[0] == o[0]) > 1]
    for o, r in special:
        tags = []
        if len(str(o[0])) != 3: tags.append(f"{len(str(o[0]))}글자 이름")
        if r.get("학년") in (None, "", "미기재"): tags.append("학년 미기재")
        if sum(1 for x, _ in changes if x[0] == o[0]) > 1: tags.append("동명이인")
        print(line(o, r) + f"   ← {', '.join(tags)}")
    print("\n[앞 5명]")
    for o, r in changes[:5]:
        print(line(o, r))

    # 가림 검사: 사본 값에 원본 이름·연락처가 그대로 남아 있으면 안 됨
    originals = {str(o[0]) for o, _ in changes} | {str(o[1]) for o, _ in changes}
    originals |= {re.sub(r"\D", "", str(o[1])) for o, _ in changes}
    leaks = [v for row in ws.iter_rows(values_only=True) for v in row if str(v) in originals]
    print(f"\n가림 검사: 원본 이름·연락처가 남은 칸 {len(leaks)}개 → {'통과' if not leaks else '실패 ' + str(leaks[:5])}")

    if not args.apply:
        print(f"\n미리보기입니다. 저장하려면:  python mask_copy.py --apply  → {DST.relative_to(BASE)}")
        return

    DST.parent.mkdir(parents=True, exist_ok=True)
    try:
        wb.save(DST)
    except PermissionError:
        sys.exit(f"{DST.name} 이(가) 열려 있어 저장할 수 없습니다. 엑셀을 닫고 다시 실행하세요.")

    # 저장된 사본 다시 읽어서 확인
    saved = read_values(DST)[SHEET]
    ok_rows = len(saved) - 1 == len(changes)
    ok_other = all(s[ci[h] - 1] == o[ci[h] - 1]
                   for s, o in zip(saved[1:], before_vals[SHEET][1:])
                   for h in header if h not in ("이름", "연락처"))
    print(f"\n사본 저장: {DST.relative_to(BASE)}")
    print(f"  행 수 {len(saved) - 1} = 원본 {len(changes)} → {'통과' if ok_rows else '실패'}")
    print(f"  학과·학년 원본과 동일 → {'통과' if ok_other else '실패'}")

    # 원본 그대로인지
    same_hash = file_hash(SRC) == before_hash
    same_mtime = SRC.stat().st_mtime == before_mtime
    same_vals = read_values(SRC) == before_vals
    print("\n원본 확인")
    print(f"  파일 해시(SHA-256) 같음: {same_hash}  ({before_hash[:12]})")
    print(f"  수정 시각 같음: {same_mtime}")
    print(f"  모든 셀 값 같음: {same_vals}")
    print(f"  → 원본 {'변경 없음, 통과' if same_hash and same_mtime and same_vals else '변경됨! 실패'}")


if __name__ == "__main__":
    main()
