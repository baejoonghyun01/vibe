"""업무 자동화 도구 — day3 의 모든 스크립트를 번호 메뉴로 묶은 프로그램.

    python main.py

번호를 고르면 먼저 미리보기를 보여 주고, 확인(y)을 받은 뒤에만 실제로 실행합니다.
미리보기가 없는 기능은 무엇을 하는지 설명을 보여 주고 확인을 받습니다.
"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# day3 폴더 찾기: 이 파일이 day3/, 과제9_메뉴확장/, 과제9_메뉴확장/output/ 어디에 있어도 동작
BASE = next((p for p in (HERE, *HERE.parents) if (p / "연습1_파일정리").exists()), HERE)
YES = {"y", "yes", "예", "네", "응", "ㅛ"}

# (분류, 메뉴 이름, 스크립트, 미리보기 인자 | None, 실행 인자, 설명)
TOOLS = [
    ("연습", "다운로드 폴더 정리", "연습1_파일정리/organize.py", [], ["--apply"],
     "sample_downloads 파일을 종류별 폴더로 옮깁니다. 설치 파일은 그대로, 덮어쓰기 없음, 로그 기록."),
    ("연습", "신청서 취합 (merge)", "연습2_신청서취합/merge.py", ["--preview"], [],
     "신청서 20개를 참가자명단.xlsx 하나로 합치고 중복·빈 행을 정리합니다."),
    ("연습", "수료증 일괄 생성 (make_docs)", "연습3_문서생성/make_docs.py", ["--preview"], [],
     "템플릿과 명단으로 사람마다 수료증 .docx 를 만듭니다."),
    ("연습", "새 수료증 템플릿 만들기", "연습3_문서생성/make_template.py", None, [],
     "templates/수료증_새템플릿.docx 를 새로 만듭니다 (있으면 덮어씀)."),
    ("연습", "PDF 표를 엑셀로", "연습4_PDF처리/pdf_table_to_excel.py", ["--preview"], [],
     "장학금_공고.pdf 의 신청 자격 표를 엑셀로 옮기고 행 수를 확인합니다."),
    ("과제", "중복 파일 찾기", "과제1_중복파일찾기/find_dupes.py", None, [],
     "내용이 같은 파일을 묶어 중복목록.csv 로 저장합니다. 파일은 지우지 않습니다."),
    ("과제", "정리 되돌리기 (undo)", "과제2_정리되돌리기/undo.py", [], ["--apply"],
     "log.txt 를 보고 정리된 파일을 원래 위치로 되돌립니다."),
    ("과제", "개인정보 가린 사본 만들기", "과제3_개인정보가림사본만들기/mask_copy.py", [], ["--apply"],
     "이름 가운데 글자·연락처 가운데 네 자리를 가린 공유용 사본을 만듭니다. 원본은 그대로."),
    ("과제", "학과별로 명단 나누기", "과제4_학과별로명단나누기/split_by_dept.py", [], ["--apply"],
     "명단을 학과별 파일 명단_학과이름.xlsx 로 나눕니다."),
    ("과제", "수료번호 붙여 수료증 만들기", "과제5_수료증번호/make_numbered.py", ["--list"], [],
     "DCU-AI-2026-001 번호를 가나다순으로 붙여 수료증과 발급대장.xlsx 를 만듭니다."),
    ("과제", "출석 대조", "과제6_출석대조/check_attendance.py", [], ["--apply"],
     "신청명단과 현장 출석부를 대조해 출석/결석/현장 등록 시트로 나눕니다."),
    ("과제", "회의록 결정 사항 정리", "과제7_회의록정리/extract_decisions.py", ["--preview"], [],
     "회의록에서 결정 사항·담당자·기한을 뽑아 결정사항정리.xlsx 로 저장합니다."),
    ("과제", "PDF 쪽 번호·워터마크", "과제8_PDF마무리/pdf_finish.py", ["--first"], [],
     "수료증_전체.pdf 에 쪽 번호와 '사본' 워터마크를 넣은 새 파일 두 개를 만듭니다."),
    ("기타", "사진 이름 바꾸기", "rename_photos.py", [], ["--apply"],
     "사진/ 폴더 사진 이름을 '촬영날짜_순번' 으로 바꿉니다."),
    ("기타", "다운로드 정리 (처음 버전)", "organize.py", [], ["--apply"],
     "sample_downloads 를 영어 폴더 이름으로 정리하는 처음 버전입니다."),
]

WELCOME = """
==================================================
  업무 자동화 도구
==================================================
 사용법
  1) 아래 목록에서 하고 싶은 일의 번호를 입력하세요.
  2) 먼저 '미리보기'가 나옵니다. 아직 아무것도 바뀌지 않습니다.
  3) 내용이 맞으면 y 를 눌러 실행하고, 아니면 Enter 로 취소하세요.
"""


def show_menu():
    group = None
    for i, (g, name, script, *_rest) in enumerate(TOOLS, 1):
        if g != group:
            group = g
            print(f"\n [{g}]")
        missing = "" if (BASE / script).exists() else "  (파일 없음)"
        print(f"  {i:>2}. {name}{missing}")
    print("\n   h. 도움말    0. 끝내기")


def run(script, args):
    path = BASE / script
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    print("-" * 50, flush=True)
    code = subprocess.call([sys.executable, path.name, *args], cwd=path.parent, env=env)
    print("-" * 50)
    return code


def confirm(msg):
    try:
        return input(f"{msg} (y = 실행, Enter = 취소) > ").strip().lower() in YES
    except EOFError:
        return False


def handle(n):
    g, name, script, preview, apply_args, desc = TOOLS[n - 1]
    if not (BASE / script).exists():
        print(f"\n'{script}' 파일을 찾을 수 없습니다.")
        return
    print(f"\n▶ {name}\n  {desc}\n  ({script})")
    if preview is not None:
        print("\n[미리보기] 아직 아무것도 바뀌지 않습니다.")
        if run(script, preview) != 0:
            print("미리보기에서 문제가 생겼습니다. 위 메시지를 확인하세요.")
            return
        if not confirm("\n위 내용대로 실제로 실행할까요?"):
            print("취소했습니다.")
            return
    elif not confirm("\n이 기능은 미리보기가 없습니다. 실행할까요?"):
        print("취소했습니다.")
        return
    print("\n[실행]")
    code = run(script, apply_args)
    print("완료했습니다." if code == 0 else f"끝났지만 문제가 있었습니다 (종료 코드 {code}).")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(WELCOME)
    while True:
        show_menu()
        try:
            choice = input("\n번호를 고르세요 > ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if choice in ("0", "q", "quit", "exit"):
            break
        if choice in ("h", "help", "?"):
            print(WELCOME)
            continue
        if choice.isdigit() and 1 <= int(choice) <= len(TOOLS):
            handle(int(choice))
            try:
                input("\nEnter 를 누르면 메뉴로 돌아갑니다...")
            except EOFError:
                break
        else:
            print(f"\n1~{len(TOOLS)} 사이 번호나 h, 0 을 입력하세요.")
    print("도구를 종료합니다.")


if __name__ == "__main__":
    main()
