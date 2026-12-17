"""수료증 템플릿과 참가자명단으로 사람마다 수료증(.docx)을 만듭니다.

- 템플릿의 {{이름}} {{학과}} {{학년}} {{과정명}} {{발급일}} 자리를 채웁니다.
- 발급일: 2026년 12월 17일
- 파일 이름: 수료증_이름.docx (동명이인은 수료증_이름_2.docx, _3 ...)
- 결과: output/수료증/
- 학년이 비었거나 '미기재'면 '{{학년}}학년' 부분을 빼서 '소속: 심리학과'처럼 만듭니다.
- {{과정명}}을 처럼 뒤에 붙은 조사(을/를, 은/는, 이/가)는 값의 받침에 맞춥니다.
- 채우지 못한 {{ }} 자리가 남으면 그 사람은 실패로 표시합니다.

    python make_docs.py --limit 3     # 앞에서 3명만 (확인용)
    python make_docs.py               # 전체
    python make_docs.py --preview     # 만들지 않고 목록만
"""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

from docx import Document
from openpyxl import load_workbook

BASE = Path(__file__).resolve().parent
TEMPLATE = BASE / "templates" / "수료증_템플릿.docx"
LIST_FILE = BASE.parent / "공통" / "참가자명단.xlsx"
LIST_SHEET = "명단"
OUT_DIR = BASE / "output" / "수료증"

ISSUE_DATE = "2026년 12월 17일"
COURSE_NAME = "AI 부트캠프"   # 명단에 없는 값: 템플릿의 {{과정명}}에 들어감

PLACEHOLDER = re.compile(r"\{\{\s*(.+?)\s*\}\}")
WITH_JOSA = re.compile(r"\{\{\s*(.+?)\s*\}\}(?:(을|를|은|는|이|가)(?![가-힣]))?")
JOSA = {"을": ("을", "를"), "를": ("을", "를"), "은": ("은", "는"), "는": ("은", "는"),
        "이": ("이", "가"), "가": ("이", "가")}
NO_GRADE = (None, "", "미기재")


# ---------------------------------------------------------------- 명단
def read_people(path: Path):
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb[LIST_SHEET] if LIST_SHEET in wb.sheetnames else wb.active
    rows = ws.iter_rows(values_only=True)
    header = [str(h).strip() if h is not None else "" for h in next(rows)]
    people = []
    for row in rows:
        rec = {k: (v.strip() if isinstance(v, str) else v) for k, v in zip(header, row)}
        if rec.get("이름"):
            people.append(rec)
    return people


def file_names(people):
    """동명이인은 명단에서 두 번째로 나온 사람부터 _2, _3 (명단 전체 기준이라 --limit과 무관)."""
    seen = Counter()
    names = []
    for p in people:
        seen[p["이름"]] += 1
        n = seen[p["이름"]]
        names.append(f"수료증_{p['이름']}{'' if n == 1 else f'_{n}'}.docx")
    return names


# ---------------------------------------------------------------- 채우기
def has_batchim(word: str) -> bool:
    ch = word[-1] if word else ""
    return "가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28 != 0


def substitute(text, values):
    """자리표시를 값으로 바꾸고, 바로 뒤 조사를 값의 받침에 맞춥니다."""
    def repl(m):
        key, josa = m.group(1), m.group(2)
        if key not in values:
            return m.group(0)
        value = str(values[key])
        if josa:
            josa = JOSA[josa][0 if has_batchim(value) else 1]
        return value + (josa or "")
    return WITH_JOSA.sub(repl, text)


def iter_paragraphs(doc):
    """본문, 표, 머리글/바닥글의 모든 문단."""
    def from_container(c):
        yield from c.paragraphs
        for table in getattr(c, "tables", []):
            for row in table.rows:
                for cell in row.cells:
                    yield from from_container(cell)

    yield from from_container(doc)
    for section in doc.sections:
        for part in (section.header, section.footer):
            yield from from_container(part)


def fill_paragraph(paragraph, values):
    text = paragraph.text
    if "{{" not in text:
        return
    new_text = text
    if values.get("학년") in NO_GRADE:
        new_text = re.sub(r"\s*\{\{\s*학년\s*\}\}\s*학년", "", new_text)
    new_text = substitute(new_text, values)
    if new_text == text:
        return
    runs = paragraph.runs
    # 자리표시가 한 run 안에 있으면 run별로 바꿔 글자 서식을 그대로 유지
    if values.get("학년") not in NO_GRADE and \
            "".join(substitute(r.text, values) for r in runs) == new_text:
        for r in runs:
            if "{{" in r.text:
                r.text = substitute(r.text, values)
        return
    # 여러 run에 걸쳐 있거나 문장을 줄여야 하면 첫 run 서식으로 합침
    runs[0].text = new_text
    for r in runs[1:]:
        r.text = ""


def make_certificate(person, out_path: Path, template: Path = TEMPLATE, extra=None):
    values = {
        "이름": person["이름"],
        "학과": person.get("학과") or "",
        "학년": person.get("학년"),
        "과정명": COURSE_NAME,
        "발급일": ISSUE_DATE,
        **(extra or {}),
    }
    doc = Document(template)
    for p in iter_paragraphs(doc):
        fill_paragraph(p, values)
    left = sorted({m for p in iter_paragraphs(doc) for m in PLACEHOLDER.findall(p.text)})
    if left:
        raise ValueError(f"채우지 못한 자리: {left}")
    doc.save(out_path)


def describe(person):
    grade = person.get("학년")
    return f"{person.get('학과')} {'학년 미기재' if grade in NO_GRADE else f'{grade}학년'}"


# ---------------------------------------------------------------- 실행
def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="사람마다 수료증을 만듭니다.")
    parser.add_argument("--limit", type=int, help="앞에서 N명만 만들기 (확인용)")
    parser.add_argument("--list", type=Path, default=LIST_FILE, help="참가자명단 파일")
    parser.add_argument("--preview", action="store_true", help="만들지 않고 목록만 보여줌")
    parser.add_argument("--template", type=Path, default=TEMPLATE, help="템플릿 .docx")
    parser.add_argument("--out", type=Path, default=OUT_DIR, help="결과 폴더")
    parser.add_argument("--prefix", default="수료증", help="파일 이름 앞부분 (예: 참가확인서)")
    parser.add_argument("--names", help="이 사람들만 (쉼표로 구분, 예: 남궁선우하늘,강준혁)")
    parser.add_argument("--set", action="append", default=[], metavar="자리=값",
                        help="명단에 없는 자리 값 (예: --set 행사명=AI 부트캠프)")
    args = parser.parse_args()

    template = args.template if args.template.is_absolute() else (BASE / args.template)
    out_dir = args.out if args.out.is_absolute() else (BASE / args.out)
    extra = dict(s.split("=", 1) for s in args.set)

    people = read_people(args.list)
    pairs = [(p, n.replace("수료증_", f"{args.prefix}_", 1)) for p, n in zip(people, file_names(people))]
    if args.names:
        wanted = [w.strip() for w in args.names.split(",") if w.strip()]
        pairs = [x for x in pairs if x[0]["이름"] in wanted]
        missing = set(wanted) - {p["이름"] for p, _ in pairs}
        if missing:
            print(f"명단에 없는 이름: {', '.join(sorted(missing))}")
            return 1
    targets = pairs[: args.limit] if args.limit else pairs

    if args.preview:
        print(f"[미리보기 - 만들지 않음] 명단: {args.list} ({len(people)}명)")
        print(f"  템플릿: {template.name}, 발급일: {ISSUE_DATE}\n")
        for person, name in targets:
            print(f"  {name}  ({describe(person)})")
        existing = sum((out_dir / n).exists() for _, n in targets)
        print(f"\n  만들 파일: {len(targets)}개 -> {out_dir}")
        if existing:
            print(f"  이미 있는 같은 이름 {existing}개는 새로 만들어 덮어씁니다.")
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"명단: {args.list} ({len(people)}명), 템플릿: {template.name}")
    print(f"만들기: {len(targets)}명 -> {out_dir}\n")

    fails = 0
    for person, name in targets:
        try:
            make_certificate(person, out_dir / name, template, extra)
            print(f"  {name}  ({describe(person)})")
        except PermissionError:
            fails += 1
            print(f"  [실패] {name}: 파일이 Word에서 열려 있으면 닫고 다시 실행하세요.")
        except Exception as e:
            fails += 1
            print(f"  [실패] {name}: {e}")

    print(f"\n완료 {len(targets) - fails}개" + (f", 실패 {fails}개" if fails else ""))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
