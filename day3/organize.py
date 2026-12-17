"""다운로드 폴더를 확장자별 하위 폴더로 정리합니다.

기본은 미리보기(dry-run): 어디로 옮길지 목록만 보여주고 실제로는 옮기지 않습니다.
실제로 옮기려면 --apply 를 붙이세요.

    python organize.py                      # sample_downloads 미리보기
    python organize.py --apply              # 실제로 이동
    python organize.py 다른폴더 --apply
"""

import argparse
import shutil
import sys
from pathlib import Path

RULES = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".heic"},
    "Documents": {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
                  ".txt", ".csv", ".hwp", ".md"},
    "Audio": {".mp3", ".m4a", ".wav", ".flac", ".aac", ".ogg"},
    "Videos": {".mp4", ".mov", ".avi", ".mkv", ".wmv", ".webm"},
    "Installers": {".exe", ".msi", ".dmg", ".pkg"},
    "Archives": {".zip", ".7z", ".rar", ".tar", ".gz"},
    "Code": {".py", ".js", ".ts", ".html", ".css", ".json", ".java", ".c", ".cpp"},
}
OTHERS = "Others"
CATEGORY_DIRS = set(RULES) | {OTHERS}


def category_for(path: Path) -> str:
    ext = path.suffix.lower()
    for category, exts in RULES.items():
        if ext in exts:
            return category
    return OTHERS


def unique_destination(dest: Path) -> Path:
    """같은 이름이 이미 있으면 '이름 (1).ext' 식으로 번호를 붙입니다."""
    if not dest.exists():
        return dest
    n = 1
    while True:
        candidate = dest.with_name(f"{dest.stem} ({n}){dest.suffix}")
        if not candidate.exists():
            return candidate
        n += 1


def plan_moves(folder: Path):
    moves = []
    for item in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
        if not item.is_file():
            continue  # 하위 폴더(이미 정리된 분류 폴더 포함)는 건드리지 않음
        category = category_for(item)
        moves.append((item, folder / category / item.name, category))
    return moves


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="확장자별로 파일을 정리합니다.")
    parser.add_argument("folder", nargs="?",
                        default=Path(__file__).parent / "sample_downloads",
                        type=Path, help="정리할 폴더 (기본: sample_downloads)")
    parser.add_argument("--apply", action="store_true",
                        help="실제로 파일을 이동 (없으면 미리보기만)")
    args = parser.parse_args()

    folder: Path = args.folder.resolve()
    if not folder.is_dir():
        print(f"폴더를 찾을 수 없습니다: {folder}")
        return 1

    moves = plan_moves(folder)
    if not moves:
        print("정리할 파일이 없습니다.")
        return 0

    mode = "이동" if args.apply else "미리보기 (실제로 옮기지 않음)"
    print(f"[{mode}] {folder}\n")

    width = max(len(src.name) for src, _, _ in moves)
    counts = {}
    for src, dest, category in moves:
        if args.apply:
            dest.parent.mkdir(exist_ok=True)
            dest = unique_destination(dest)
            shutil.move(str(src), str(dest))
        print(f"  {src.name:<{width}}  ->  {category}/{dest.name}")
        counts[category] = counts.get(category, 0) + 1

    print("\n요약: " + ", ".join(f"{c} {n}개" for c, n in sorted(counts.items())))
    if not args.apply:
        print("실제로 옮기려면 --apply 를 붙여 다시 실행하세요.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
