"""사진 파일 이름을 '촬영날짜_순번' 형식으로 바꿉니다. 예: 20261201_001.jpg

- 촬영날짜는 JPEG의 EXIF(DateTimeOriginal)에서 읽습니다.
  EXIF가 없으면 파일 수정 날짜를 대신 쓰고, 미리보기에 (수정일)로 표시합니다.
- 순번은 날짜별로 001부터 시작하며, 촬영 시각 순서대로 매깁니다.
- 기본은 미리보기(dry-run)이고, --apply 를 붙여야 실제로 이름을 바꿉니다.

    python rename_photos.py 사진
    python rename_photos.py 사진 --apply
"""

import argparse
import struct
import sys
from datetime import datetime
from pathlib import Path

PHOTO_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".webp", ".gif", ".bmp"}


def _exif_datetime_from_jpeg(path: Path):
    """JPEG의 EXIF에서 촬영 시각을 읽습니다. 없으면 None."""
    try:
        with path.open("rb") as f:
            if f.read(2) != b"\xff\xd8":
                return None
            while True:
                marker = f.read(2)
                if len(marker) < 2 or marker[0] != 0xFF:
                    return None
                if marker[1] in (0xD9, 0xDA):  # 이미지 끝 / 이미지 데이터 시작
                    return None
                size = struct.unpack(">H", f.read(2))[0]
                data = f.read(size - 2)
                if marker[1] == 0xE1 and data.startswith(b"Exif\x00\x00"):
                    return _parse_tiff_datetime(data[6:])
    except (OSError, struct.error):
        return None


def _parse_tiff_datetime(tiff: bytes):
    endian = {b"II": "<", b"MM": ">"}.get(tiff[:2])
    if endian is None:
        return None

    def read_ifd(offset):
        tags = {}
        count = struct.unpack(endian + "H", tiff[offset:offset + 2])[0]
        for i in range(count):
            entry = tiff[offset + 2 + i * 12: offset + 14 + i * 12]
            tag, typ, n = struct.unpack(endian + "HHI", entry[:8])
            if typ == 2:  # ASCII
                start = struct.unpack(endian + "I", entry[8:])[0] if n > 4 else None
                raw = tiff[start:start + n] if start is not None else entry[8:8 + n]
                tags[tag] = raw.rstrip(b"\x00").decode("ascii", "ignore")
            elif typ == 4:  # LONG
                tags[tag] = struct.unpack(endian + "I", entry[8:])[0]
        return tags

    try:
        ifd0 = read_ifd(struct.unpack(endian + "I", tiff[4:8])[0])
        exif = read_ifd(ifd0[0x8769]) if 0x8769 in ifd0 else {}
        text = exif.get(0x9003) or exif.get(0x9004) or ifd0.get(0x0132)
        return datetime.strptime(text, "%Y:%m:%d %H:%M:%S") if text else None
    except (struct.error, ValueError, TypeError, KeyError, IndexError):
        return None


def taken_at(path: Path):
    """(촬영시각, EXIF에서 읽었는지 여부)"""
    if path.suffix.lower() in (".jpg", ".jpeg"):
        dt = _exif_datetime_from_jpeg(path)
        if dt:
            return dt, True
    return datetime.fromtimestamp(path.stat().st_mtime), False


def plan_renames(folder: Path):
    photos = [p for p in folder.iterdir()
              if p.is_file() and p.suffix.lower() in PHOTO_EXTS]
    infos = sorted(((taken_at(p), p) for p in photos),
                   key=lambda x: (x[0][0], x[1].name.lower()))

    plan, counters = [], {}
    for (dt, from_exif), path in infos:
        day = dt.strftime("%Y%m%d")
        counters[day] = counters.get(day, 0) + 1
        new_name = f"{day}_{counters[day]:03d}{path.suffix.lower()}"
        plan.append((path, path.with_name(new_name), from_exif))
    return plan


def apply_renames(plan):
    # 새 이름이 다른 원본 이름과 겹칠 수 있어, 임시 이름을 거쳐 두 단계로 바꿉니다.
    temps = []
    for i, (src, dest, _) in enumerate(plan):
        if src == dest:
            continue
        tmp = src.with_name(f".__renaming_{i}{src.suffix}")
        src.rename(tmp)
        temps.append((tmp, dest))
    for tmp, dest in temps:
        if dest.exists():
            raise FileExistsError(f"이미 있는 파일입니다: {dest}")
        tmp.rename(dest)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="사진 이름을 촬영날짜_순번으로 바꿉니다.")
    parser.add_argument("folder", nargs="?", default=Path(__file__).parent / "사진",
                        type=Path, help="사진 폴더 (기본: 사진)")
    parser.add_argument("--apply", action="store_true",
                        help="실제로 이름을 바꿈 (없으면 미리보기만)")
    args = parser.parse_args()

    folder = args.folder.resolve()
    if not folder.is_dir():
        print(f"폴더를 찾을 수 없습니다: {folder}")
        return 1

    plan = plan_renames(folder)
    if not plan:
        print("사진 파일이 없습니다.")
        return 0

    print(f"[{'이름 변경' if args.apply else '미리보기 (실제로 바꾸지 않음)'}] {folder}\n")
    for src, dest, from_exif in plan:
        note = "" if from_exif else "  (수정일 기준: EXIF 촬영날짜 없음)"
        print(f"  {src.name}  ->  {dest.name}{note}")

    if args.apply:
        apply_renames(plan)
        print(f"\n{len(plan)}개 파일 이름을 바꿨습니다.")
    else:
        print("\n실제로 바꾸려면 --apply 를 붙여 다시 실행하세요.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
