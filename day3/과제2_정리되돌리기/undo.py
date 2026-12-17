"""정리된폴더/log.txt 를 보고 파일을 원래 위치로 되돌린다.

사용법
  python undo.py           # 미리보기만 (아무것도 옮기지 않음)
  python undo.py --apply   # 실제로 되돌리기

규칙
  - log.txt 의 'sample_downloads/' 는 이 폴더의 '정리된폴더/' 를 가리킨다.
  - 나중에 옮긴 것부터 거꾸로 되돌린다 (이름이 겹친 파일도 안전하게).
  - 원래 위치와 옮긴 위치가 같은 기록은 '이미 제자리'로 센다.
  - 원래 위치에 이미 파일이 있으면 덮어쓰지 않고 건너뛴다.
  - 되돌린 뒤 비어 버린 분류 폴더는 지운다.
  - 실행할 때마다 undo_log_1.txt, undo_log_2.txt ... 새 파일로 기록한다.
"""
import argparse
import csv
import shutil
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = BASE / "정리된폴더"
LOG = ROOT / "log.txt"

PREFIX = "sample_downloads"


def to_local(p):
    parts = Path(p.strip()).parts
    if not parts or parts[0] != PREFIX:
        raise ValueError(f"예상하지 못한 경로: {p}")
    return ROOT.joinpath(*parts[1:])


def show(p):
    return p.relative_to(BASE).as_posix()


def load_records():
    with open(LOG, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    return [(r["시간"], to_local(r["원래 위치"]), to_local(r["옮긴 위치"])) for r in rows]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="실제로 되돌리기")
    args = ap.parse_args()

    records = load_records()
    print(f"log.txt 기록 {len(records)}건 — {'실제 실행' if args.apply else '미리보기 (옮기지 않음)'}\n")

    moved, in_place, already, skipped, lines = 0, 0, 0, 0, []
    for t, orig, dest in reversed(records):  # 나중에 한 것부터
        if orig == dest:
            status = "이미 제자리" if dest.exists() else "없음(건너뜀)"
            if dest.exists():
                in_place += 1
            else:
                skipped += 1
        elif not dest.exists() and orig.exists():
            status, already = "이미 되돌려짐", already + 1
        elif not dest.exists():
            status, skipped = "옮긴 파일 없음(건너뜀)", skipped + 1
        elif orig.exists():
            status, skipped = "원래 자리에 파일 있음(건너뜀)", skipped + 1
        else:
            renamed = " [이름 복원]" if orig.name != dest.name else ""
            status = "되돌림" + renamed
            if args.apply:
                orig.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dest), str(orig))
            moved += 1
        line = f"  {status:<12} {show(dest)}  →  {show(orig)}"
        print(line)
        lines.append(line)

    # 비게 되는 분류 폴더
    dirs = sorted({x.parent for _, o, x in records if x.parent != o.parent and x.parent != ROOT})
    empty = []
    for d in dirs:
        if args.apply:
            if d.exists() and not any(d.iterdir()):
                d.rmdir()
                empty.append(d)
        else:
            remaining = [p for p in d.iterdir() if p not in {x for _, o, x in records if o != x}] if d.exists() else []
            if not remaining:
                empty.append(d)
    if empty:
        print(f"\n  {'지운' if args.apply else '비게 되어 지울'} 빈 폴더: {', '.join(show(d) + '/' for d in empty)}")

    done = moved + in_place + already
    print(f"\n되돌림 {moved}건 + 이미 제자리 {in_place}건 + 이미 되돌려짐 {already}건 = {done}건, 건너뜀 {skipped}건")
    ok = done == len(records)
    print(f"검증: 처리 {done}건 {'=' if ok else '≠'} log.txt 기록 {len(records)}건 → {'통과' if ok else '실패'}")

    if args.apply:
        # 실제 파일 위치 확인
        missing = [show(o) for _, o, _ in records if not o.exists()]
        print(f"원래 위치 확인: {len(records) - len(missing)}/{len(records)}개 존재"
              + (f", 없음: {missing}" if missing else ""))
        n = 1
        while (BASE / f"undo_log_{n}.txt").exists():
            n += 1
        log_path = BASE / f"undo_log_{n}.txt"
        print(f"실행 기록: {log_path.name}")
        with open(log_path, "w", encoding="utf-8") as f:
            f.write(f"=== {datetime.now():%Y-%m-%d %H:%M:%S} undo 실행\n")
            f.write("\n".join(lines) + "\n")
            f.write(f"되돌림 {moved}, 제자리 {in_place}, 이미 되돌려짐 {already}, 건너뜀 {skipped}\n\n")
    else:
        print("\n실제로 되돌리려면:  python undo.py --apply")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
