"""새 수료증 템플릿(templates/수료증_새템플릿.docx)을 만듭니다.

자리표시: {{이름}} {{학과}} {{학년}} {{발급일}}
A4 세로, 이중 테두리, 가운데 정렬. 원본 수료증_템플릿.docx는 건드리지 않습니다.

    python make_template.py
"""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

OUT = Path(__file__).resolve().parent / "templates" / "수료증_새템플릿.docx"
FONT = "맑은 고딕"
NAVY = RGBColor(0x1F, 0x38, 0x64)


def set_font(run, size, bold=False, color=None):
    run.font.name = FONT
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = color


def add_line(doc, text, size, bold=False, color=None, before=0, after=0, spacing=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    run = p.add_run(text)
    set_font(run, size, bold, color)
    if spacing:  # 글자 간격 (제목)
        sp = OxmlElement("w:spacing")
        sp.set(qn("w:val"), str(spacing))
        run._element.rPr.append(sp)
    return p


def add_info_table(doc, rows):
    """테두리 없는 2열 표: 이름 길이와 상관없이 '성명', '소속' 글자와 콜론이 세로로 맞음."""
    table = doc.add_table(rows=len(rows), cols=2)
    table.alignment = 1  # 가운데
    table.autofit = False
    widths = (Cm(4), Cm(8.5))
    for row, (label, value) in zip(table.rows, rows):
        for cell, width, text, align in zip(row.cells, widths, (f"{label} :", value),
                                            (WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT)):
            cell.width = width
            p = cell.paragraphs[0]
            p.alignment = align
            p.paragraph_format.space_after = Pt(10)
            set_font(p.add_run(("  " if align == WD_ALIGN_PARAGRAPH.LEFT else "") + text), 15)
    return table


def add_page_border(section):
    sectPr = section._sectPr
    borders = OxmlElement("w:pgBorders")
    borders.set(qn("w:offsetFrom"), "page")
    for side in ("top", "left", "bottom", "right"):
        b = OxmlElement(f"w:{side}")
        b.set(qn("w:val"), "double")
        b.set(qn("w:sz"), "18")
        b.set(qn("w:space"), "24")
        b.set(qn("w:color"), "1F3864")
        borders.append(b)
    sectPr.append(borders)


def main():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(3)
    sec.top_margin = sec.bottom_margin = Cm(3)
    add_page_border(sec)

    add_line(doc, "수 료 증", 36, bold=True, color=NAVY, before=90, after=60, spacing=60)
    add_info_table(doc, [("성      명", "{{이름}}"), ("소      속", "{{학과}} {{학년}}학년")])
    add_line(doc, "", 10, after=40)
    add_line(doc, "위 사람은 본 과정을 성실히 이수하였기에", 14, after=6)
    add_line(doc, "이 증서를 수여합니다.", 14, after=90)
    add_line(doc, "{{발급일}}", 14, after=20)
    add_line(doc, "대구가톨릭대학교 AI 부트캠프 운영위원회 (가상)", 15, bold=True)

    OUT.parent.mkdir(exist_ok=True)
    doc.save(OUT)
    print(f"만듦: {OUT}")


if __name__ == "__main__":
    main()
