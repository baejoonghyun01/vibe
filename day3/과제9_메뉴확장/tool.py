"""업무 자동화 도구 (시작용 예시)
자기 tool.py가 없는 학생이 이 파일에 기능을 추가해 쓰세요."""


def merge():
    print("[1] 신청서 취합 기능 자리입니다. merge.py를 연결하세요.")


def make_docs():
    print("[2] 수료증 생성 기능 자리입니다. make_docs.py를 연결하세요.")


MENU = {
    "1": ("신청서 취합", merge),
    "2": ("수료증 일괄 생성", make_docs),
}


def main():
    while True:
        print("\n업무 자동화 도구")
        for key, (name, _) in MENU.items():
            print(f"{key}. {name}")
        print("0. 종료")
        choice = input("번호를 고르세요 > ").strip()
        if choice == "0":
            break
        if choice in MENU:
            MENU[choice][1]()
        else:
            print("없는 번호입니다.")


if __name__ == "__main__":
    main()
