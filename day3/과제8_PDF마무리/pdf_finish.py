"""수료증_전체.pdf 에 쪽 번호와 '사본' 워터마크를 넣은 새 파일 두 개를 만든다. 원본은 읽기만 한다.

결과 (output/)
  수료증_전체_쪽번호.pdf : 아래 가운데 '1 / 10' 형식 쪽 번호
  수료증_전체_사본.pdf   : 쪽 번호 + 모든 쪽에 연한 회색 '사본' 글자(45도, 반투명)

사용법
  python pdf_finish.py --first     # 첫 쪽만 만들어 PNG로 확인 (output/확인/)
  python pdf_finish.py             # 전체 쪽 + 검증
"""
import argparse
import hashlib
import io
import logging
import sys
from pathlib import Path

import pdfplumber
from pypdf import PdfReader, PdfWriter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

BASE = Path(__file__).resolve().parent
SRC = BASE / "수료증_전체.pdf"
OUT = BASE / "output"
NUM_PDF = OUT / "수료증_전체_쪽번호.pdf"
COPY_PDF = OUT / "수료증_전체_사본.pdf"

logging.getLogger("pdfminer").setLevel(logging.ERROR)   # 원본 글꼴의 FontBBox 경고 숨김 (결과와 무관)

FONT = "MalgunGothic"
pdfmetrics.registerFont(TTFont(FONT, r"C:\Windows\Fonts\malgun.ttf"))

NUM_SIZE = 10
NUM_Y = 28                      # 아래에서 28pt (약 1cm)
WM_TEXT = "사본"
WM_SIZE = 120
WM_GRAY = 0.6                   # 회색
WM_ALPHA = 0.18                 # 연하게 (뒤 글자가 비쳐 보이게)


def overlay(w, h, label, watermark):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(w, h))
    if watermark:
        c.saveState()
        c.setFillGray(WM_GRAY)
        c.setFillAlpha(WM_ALPHA)
        c.setFont(FONT, WM_SIZE)
        c.translate(w / 2, h / 2)
        c.rotate(45)
        c.drawCentredString(0, -WM_SIZE * 0.35, WM_TEXT)
        c.restoreState()
    c.setFillGray(0.25)
    c.setFont(FONT, NUM_SIZE)
    c.drawCentredString(w / 2, NUM_Y, label)
    c.save()
    buf.seek(0)
    return PdfReader(buf).pages[0]


def build(dst, pages, total, watermark):
    reader = PdfReader(SRC)
    writer = PdfWriter()
    for i in pages:
        page = writer.add_page(reader.pages[i])   # writer에 먼저 붙인 뒤 합침 (원본 객체는 건드리지 않음)
        w, h = float(page.mediabox.width), float(page.mediabox.height)
        page.merge_page(overlay(w, h, f"{i + 1} / {total}", watermark))
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "wb") as f:
        writer.write(f)


def lowest_text(path, i):
    """본문 글자 중 가장 아래 줄의 바닥 높이(pt, 아래 기준). 쪽 번호와 겹치는지 보려고."""
    with pdfplumber.open(path) as pdf:
        p = pdf.pages[i]
        words = p.extract_words()
        return p.height - max(w["bottom"] for w in words) if words else None


def render(path, png, i=0):
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(str(path))
    pdf[i].render(scale=1.5).to_pil().save(png)
    pdf.close()


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", action="store_true", help="첫 쪽만 만들어 확인")
    args = ap.parse_args()

    before = sha(SRC)
    total = len(PdfReader(SRC).pages)
    pages = [0] if args.first else list(range(total))

    if args.first:
        chk = OUT / "확인"
        num, cp = chk / "1쪽_쪽번호.pdf", chk / "1쪽_사본.pdf"
    else:
        num, cp = NUM_PDF, COPY_PDF
    try:
        build(num, pages, total, watermark=False)
        build(cp, pages, total, watermark=True)
    except PermissionError as e:
        sys.exit(f"파일이 열려 있어 저장할 수 없습니다: {e.filename}. PDF 뷰어를 닫고 다시 실행하세요.")

    print(f"원본: {SRC.name} ({total}쪽)")
    gap = lowest_text(SRC, 0) - (NUM_Y + NUM_SIZE)
    print(f"1쪽 본문 맨 아래 줄과 쪽 번호 사이 여백: {gap:.0f}pt → {'겹치지 않음' if gap > 0 else '겹침!'}")

    if args.first:
        for pdf in (num, cp):
            png = pdf.with_suffix(".png")
            render(pdf, png)
            print(f"  확인용 이미지: {png.relative_to(BASE)}")

    # 검증
    print("\n[검증]")
    for pdf in (num, cp):
        r = PdfReader(pdf)
        texts = [pg.extract_text() or "" for pg in r.pages]
        nums_ok = all(f"{i + 1} / {total}" in t for i, t in zip(pages, texts))
        orig = PdfReader(SRC)
        names_ok = all(orig.pages[i].extract_text().split("\n")[2] in t for i, t in zip(pages, texts))
        wm_ok = all(WM_TEXT in t for t in texts) if pdf == cp else all(WM_TEXT not in t for t in texts)
        print(f"  {pdf.relative_to(BASE)}: {len(r.pages)}쪽 | 쪽 번호 {'O' if nums_ok else 'X'}"
              f" | 원래 내용(성명 줄) 그대로 {'O' if names_ok else 'X'} | 워터마크 {'있음' if pdf == cp else '없음'} {'O' if wm_ok else 'X'}")
    same = sha(SRC) == before
    print(f"  원본 해시 실행 전후 같음: {same} ({before[:12]})")
    if not args.first:
        made = sorted(p.name for p in OUT.glob("*.pdf"))
        print(f"  output 폴더 결과 파일: {made} → {'새 파일 2개 통과' if len(made) == 2 else '확인 필요'}")


if __name__ == "__main__":
    main()
