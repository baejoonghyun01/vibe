"""내자료/ 폴더에서 이름이 달라도 내용이 같은 파일을 찾는다. 파일은 절대 지우지 않는다.

사용법
  python find_dupes.py            # 1~3단계: 폴더별 파일 수, 중복 묶음 출력, 중복목록.csv 저장
  python find_dupes.py --choose   # 4단계: 묶음마다 남길 파일을 직접 골라 CSV에 기록 (삭제는 하지 않음)
  python find_dupes.py --keep "내자료/a.jpg,내자료/b.docx"   # 남길 파일을 경로로 바로 지정
"""
import argparse
import csv
import hashlib
import sys
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE / "내자료"
CSV_PATH = BASE / "중복목록.csv"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(p):
    return p.relative_to(BASE).as_posix()


def show_structure(files):
    print(f"[1] 폴더 구조와 파일 수 ({rel(ROOT)}/)")
    counts = defaultdict(int)
    for p in files:
        counts[p.parent] += 1
    for d in sorted({ROOT, *[x for x in ROOT.rglob("*") if x.is_dir()]}):
        name = rel(d) + "/"
        print(f"  {name:<28} {counts.get(d, 0)}개")
    print(f"  {'합계':<27} {len(files)}개\n")


def find_groups(files):
    # 크기가 같은 것끼리만 해시 비교 (빠르고 정확)
    by_size = defaultdict(list)
    for p in files:
        by_size[p.stat().st_size].append(p)
    by_hash = defaultdict(list)
    for same in by_size.values():
        if len(same) > 1:
            for p in same:
                by_hash[sha256(p)].append(p)
    groups = [sorted(g, key=rel) for g in by_hash.values() if len(g) > 1]
    return sorted(groups, key=lambda g: rel(g[0]))


def show_groups(groups):
    print("[2] 내용이 같은 파일 묶음 (지우지 않음)")
    if not groups:
        print("  중복 파일이 없습니다.\n")
        return
    for i, g in enumerate(groups, 1):
        size = g[0].stat().st_size
        print(f"  묶음 {i} ({size:,} 바이트, {len(g)}개)")
        for p in g:
            print(f"    - {rel(p)}")
    extra = sum(len(g) - 1 for g in groups)
    print(f"  → {len(groups)}묶음, 하나씩 남기면 정리 가능한 파일 {extra}개\n")


def save_csv(groups, keep=None):
    keep = keep or {}
    try:
        with open(CSV_PATH, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            header = ["묶음 번호", "파일 경로", "파일 크기"]
            if keep:
                header.append("결정")
            w.writerow(header)
            for i, g in enumerate(groups, 1):
                for p in g:
                    row = [i, rel(p), p.stat().st_size]
                    if keep:
                        row.append("남김" if keep.get(i) == p else "삭제 후보")
                    w.writerow(row)
    except PermissionError:
        sys.exit(f"{CSV_PATH.name} 이(가) 열려 있어 저장할 수 없습니다. 엑셀을 닫고 다시 실행하세요.")
    # 검증: 다시 읽어서 행 수 비교
    with open(CSV_PATH, encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))[1:]
    expected = sum(len(g) for g in groups)
    ok = len(rows) == expected
    print(f"[3] {CSV_PATH.name} 저장: {len(rows)}행 (예상 {expected}행) → 검증 {'통과' if ok else '실패'}")


def choose(groups):
    print("[4] 묶음마다 남길 파일을 고르세요. (파일은 지우지 않고 CSV에 결정만 기록합니다)")
    keep = {}
    for i, g in enumerate(groups, 1):
        print(f"\n  묶음 {i}")
        for j, p in enumerate(g, 1):
            print(f"    {j}) {rel(p)}")
        while True:
            ans = input(f"  남길 번호 (1~{len(g)}, 건너뛰기 Enter): ").strip()
            if ans == "":
                break
            if ans.isdigit() and 1 <= int(ans) <= len(g):
                keep[i] = g[int(ans) - 1]
                break
            print("  잘못된 입력입니다.")
    return keep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--choose", action="store_true", help="묶음마다 남길 파일 고르기")
    ap.add_argument("--keep", help="남길 파일 경로를 쉼표로 (예: 내자료/회비정리.xlsx,...)")
    args = ap.parse_args()

    files = sorted((p for p in ROOT.rglob("*") if p.is_file()), key=rel)
    show_structure(files)
    groups = find_groups(files)
    show_groups(groups)
    keep = None
    if args.keep:
        wanted = {s.strip().replace("\\", "/") for s in args.keep.split(",") if s.strip()}
        keep = {i: p for i, g in enumerate(groups, 1) for p in g if rel(p) in wanted}
        unknown = wanted - {rel(p) for p in keep.values()}
        if unknown:
            sys.exit(f"묶음에 없는 경로입니다: {', '.join(sorted(unknown))}")
        print(f"[4] 남길 파일 {len(keep)}개 지정 (묶음 {len(groups)}개 중)")
    elif args.choose and groups:
        keep = choose(groups)
    save_csv(groups, keep)
    if keep:
        print("  결정은 CSV의 '결정' 열에 기록했습니다. 실제 삭제는 직접 하세요.")


if __name__ == "__main__":
    main()
