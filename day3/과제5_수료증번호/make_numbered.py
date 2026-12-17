"""수료번호를 붙여 수료증을 만든다. 채우기 로직은 연습3_문서생성/make_docs.py 를 그대로 재사용한다.

번호 규칙 (번호_규칙.md)
  형식   : DCU-AI-2026-001  (기관-과정-연도-세 자리 일련번호)
  순서   : 이름 가나다순, 동명이인은 학과 가나다순 → 연락처 순
  파일명 : 수료증_DCU-AI-2026-001_이름.docx  (번호가 있어 동명이인도 겹치지 않음)

사용법
  python make_numbered.py --limit 3     # 번호 1~3번 3명만 → output/샘플/
  python make_numbered.py --list        # 전체 번호표만 보기 (파일 안 만듦)
  python make_numbered.py               # 전체 50명 → output/수료증_번호/ + 발급대장.xlsx
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent / "연습3_문서생성"))
import make_docs  # noqa: E402  (read_people, make_certificate, describe, LIST_FILE)

TEMPLATE = BASE / "수료증_번호_템플릿.docx"
PREFIX = "DCU-AI-2026"
ISSUE_DATE = make_docs.ISSUE_DATE


def numbered(people):
    order = sorted(people, key=lambda p: (p["이름"], str(p.get("학과") or ""), str(p.get("연락처") or "")))
    return [(f"{PREFIX}-{i:03d}", p) for i, p in enumerate(order, 1)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="앞에서 N명만 (샘플)")
    ap.add_argument("--list", action="store_true", help="번호표만 출력")
    args = ap.parse_args()

    people = make_docs.read_people(make_docs.LIST_FILE)
    items = numbered(people)
    dup = {n for n, c in Counter(p["이름"] for p in people).items() if c > 1}

    if args.list:
        for no, p in items:
            print(f"  {no}  {p['이름']:<7} {make_docs.describe(p)}{'  ← 동명이인' if p['이름'] in dup else ''}")
        return

    sample = args.limit > 0
    out = BASE / "output" / ("샘플" if sample else "수료증_번호")
    out.mkdir(parents=True, exist_ok=True)
    targets = items[: args.limit] if sample else items

    print(f"명단 {len(people)}명, 번호 {items[0][0]} ~ {items[-1][0]} (이름 가나다순)")
    print(f"{'샘플 ' + str(len(targets)) + '명' if sample else '전체'} → {out.relative_to(BASE)}")
    made = []
    for no, p in targets:
        path = out / f"수료증_{no}_{p['이름']}.docx"
        make_docs.make_certificate(p, path, TEMPLATE, {"수료번호": no, "발급일": ISSUE_DATE})
        made.append((no, p, path))
        print(f"  {no}  {p['이름']:<7} {make_docs.describe(p):<24} → {path.name}")

    # 검증: 만든 파일을 다시 열어 번호·이름이 들어갔는지, 남은 {{ }} 없는지
    from docx import Document
    bad = []
    for no, p, path in made:
        text = "\n".join(par.text for par in Document(path).paragraphs)
        if f"제 {no} 호" not in text or p["이름"] not in text or "{{" in text:
            bad.append(path.name)
    nos = [no for no, _ in items]
    print(f"\n검증: 파일 {len(made)}개, 번호·이름 들어감, 남은 자리표시 없음 → {'통과' if not bad else '실패 ' + str(bad)}")
    print(f"      번호 중복 없음 {len(set(nos)) == len(nos)}, 빈 번호 없음 {nos == [f'{PREFIX}-{i:03d}' for i in range(1, len(nos) + 1)]}")

    if not sample:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        wb = Workbook()
        ws = wb.active
        ws.title = "발급대장"
        ws.append(["수료번호", "이름", "학과", "발급일", "파일 이름"])
        for no, p, path in made:
            ws.append([no, p["이름"], p.get("학과"), ISSUE_DATE, path.name])
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F3864")
        for col, w in zip("ABCDE", (18, 14, 24, 16, 42)):
            ws.column_dimensions[col].width = w
        ws.freeze_panes = "A2"
        reg = BASE / "output" / "발급대장.xlsx"
        try:
            wb.save(reg)
        except PermissionError:
            sys.exit("발급대장.xlsx 이(가) 열려 있어 저장할 수 없습니다. 엑셀을 닫고 다시 실행하세요.")

        # 검증: 대장 행 수 = 만들어진 파일 수 = 명단 인원, 대장의 파일 이름이 실제로 있는지
        from openpyxl import load_workbook
        rows = list(load_workbook(reg)["발급대장"].iter_rows(min_row=2, values_only=True))
        files = sorted(out.glob("수료증_*.docx"))
        exists = all((out / r[4]).exists() for r in rows)
        same_set = {r[4] for r in rows} == {f.name for f in files}
        ok = len(rows) == len(files) == len(people) and exists and same_set
        print(f"발급대장: {reg.relative_to(BASE)}")
        print(f"검증: 대장 {len(rows)}행 = 파일 {len(files)}개 = 명단 {len(people)}명"
              f", 대장 파일 이름 모두 존재 {exists}, 대장↔폴더 파일 일치 {same_set} → {'통과' if ok else '실패'}")


if __name__ == "__main__":
    main()
