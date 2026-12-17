"""sample_downloads 폴더를 확장자별 하위 폴더로 정리합니다.

규칙은 같은 폴더의 '파일정리_규칙.md' 표를 따릅니다.
- 기본은 미리보기: 어디로 옮길지 목록만 보여주고 옮기지 않습니다.
- --apply 를 붙이면 실제로 옮기고 organize_log.txt 에 기록합니다.
- 덮어쓰기 금지: 같은 이름이 있으면 '이름 (1).확장자'로 저장합니다.
- 설치파일과 다운로드 중인 파일은 그대로 둡니다.

    python organize.py
    python organize.py --apply
    python organize.py 다른폴더 --apply
"""

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path

RULES = {
    "문서": {".pdf", ".doc", ".docx", ".hwp", ".hwpx", ".txt", ".md", ".ppt", ".pptx"},
    "엑셀·데이터": {".xls", ".xlsx", ".csv"},
    "이미지": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".heic"},
    "오디오": {".mp3", ".m4a", ".wav", ".flac", ".aac", ".ogg"},
    "영상": {".mp4", ".mov", ".avi", ".mkv", ".wmv", ".webm"},
    "압축파일": {".zip", ".7z", ".rar", ".tar", ".gz", ".egg"},
    "코드": {".py", ".js", ".ts", ".html", ".css", ".json", ".java", ".c", ".cpp"},
}
OTHERS = "기타"

# 옮기지 않고 그대로 두는 파일: (확장자 묶음, 이유)
KEEP = [
    ({".exe", ".msi", ".dmg", ".pkg"}, "설치파일"),
    ({".crdownload", ".part", ".download", ".tmp"}, "다운로드 중"),
]

SCRIPT_DIR = Path(__file__).resolve().parent
LOG_FILE = SCRIPT_DIR / "organize_log.txt"


def keep_reason(path: Path):
    ext = path.suffix.lower()
    for exts, reason in KEEP:
        if ext in exts:
            return reason
    return None


def category_for(path: Path) -> str:
    ext = path.suffix.lower()
    for category, exts in RULES.items():
        if ext in exts:
            return category
    return OTHERS


def free_name(dest: Path, taken: set) -> Path:
    """덮어쓰기 금지: 이미 있거나 이번 실행에서 쓰기로 한 이름이면 번호를 붙입니다."""
    candidate, n = dest, 1
    while candidate.exists() or candidate.name.lower() in taken:
        candidate = dest.with_name(f"{dest.stem} ({n}){dest.suffix}")
        n += 1
    return candidate


def plan(folder: Path):
    moves, kept = [], []
    taken = {}  # 분류 폴더별로 이번 실행에서 쓸 이름 (Windows는 대소문자 구분 없음)
    for item in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
        if not item.is_file():
            continue
        reason = keep_reason(item)
        if reason:
            kept.append((item, reason))
            continue
        category = category_for(item)
        names = taken.setdefault(category, set())
        dest = free_name(folder / category / item.name, names)
        names.add(dest.name.lower())
        moves.append((item, dest, category))
    return moves, kept


def write_log(lines):
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n\n")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="확장자별로 파일을 정리합니다.")
    parser.add_argument("folder", nargs="?", type=Path,
                        default=SCRIPT_DIR / "sample_downloads",
                        help="정리할 폴더 (기본: sample_downloads)")
    parser.add_argument("--apply", action="store_true",
                        help="실제로 이동하고 로그를 남김 (없으면 미리보기만)")
    args = parser.parse_args()

    folder = args.folder.resolve()
    if not folder.is_dir():
        print(f"폴더를 찾을 수 없습니다: {folder}")
        return 1

    moves, kept = plan(folder)
    if not moves and not kept:
        print("정리할 파일이 없습니다.")
        return 0

    mode = "이동" if args.apply else "미리보기 (실제로 옮기지 않음)"
    print(f"[{mode}] {folder}\n")
    log = [f"=== {datetime.now():%Y-%m-%d %H:%M:%S}  {folder}"]

    counts, renamed, errors = {}, 0, 0
    for src, dest, category in moves:
        note = ""
        if dest.name != src.name:
            note = "  (같은 이름이 있어 이름 변경)"
            renamed += 1
        if args.apply:
            try:
                dest.parent.mkdir(exist_ok=True)
                if dest.exists():  # 마지막 안전장치: 절대 덮어쓰지 않음
                    raise FileExistsError(dest)
                shutil.move(str(src), str(dest))
                log.append(f"이동    {src.name} -> {category}/{dest.name}{note}")
            except OSError as e:
                errors += 1
                log.append(f"실패    {src.name}: {e}")
                print(f"  [실패] {src.name}: {e}")
                continue
        print(f"  {src.name}  ->  {category}/{dest.name}{note}")
        counts[category] = counts.get(category, 0) + 1

    if kept:
        print("\n그대로 둠:")
        for src, reason in kept:
            print(f"  {src.name}  ({reason})")
            log.append(f"그대로  {src.name} ({reason})")

    summary = ", ".join(f"{c} {n}개" for c, n in counts.items())
    summary += f" / 그대로 둠 {len(kept)}개 / 이름 변경 {renamed}개"
    if errors:
        summary += f" / 실패 {errors}개"
    print(f"\n요약: {summary}")

    if args.apply:
        log.append(f"요약    {summary}")
        write_log(log)
        print(f"로그: {LOG_FILE}")
    else:
        print("실제로 옮기려면 --apply 를 붙여 다시 실행하세요.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
