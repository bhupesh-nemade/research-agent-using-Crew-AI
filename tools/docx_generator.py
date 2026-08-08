"""
tools/docx_generator.py

Renders a FormattedReport to a polished .docx file using python-docx,
mirroring pdf_generator.py so both outputs stay visually consistent:
- Markdown **bold** becomes real bold runs (services/text_utils).
- Typographic unicode is normalized (no more broken glyphs).
- Markdown tables become real Word tables with a shaded header row.
- A colored title block and generation date give it a "designed
  report" look instead of a plain text dump.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Pt, RGBColor

from services.report_formatter import FormattedReport
from services.text_utils import sanitize_text, split_bold_segments

TITLE_BG = "1A1A2E"
NAVY = RGBColor(0x0F, 0x34, 0x60)
DARK = RGBColor(0x1A, 0x1A, 0x2E)
BODY_GRAY = RGBColor(0x2B, 0x2B, 0x2B)
MUTED = RGBColor(0x6B, 0x6B, 0x6B)
HEADER_FILL = "0F3460"
ROW_ALT_FILL = "F2F5FA"


def generate_docx(report: FormattedReport, output_path: Path) -> Path:
    """Write `report` to `output_path` as a designed .docx and return the path."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()
    _set_base_style(doc)
    _add_title_block(doc, report.title)

    for section in report.sections:
        heading = doc.add_heading(level=2)
        heading.paragraph_format.space_before = Pt(18)
        heading.paragraph_format.space_after = Pt(4)
        run = heading.add_run(sanitize_text(section.heading))
        run.font.size = Pt(14)
        run.font.color.rgb = NAVY
        run.font.bold = True
        _add_bottom_border(heading)

        for block in section.blocks:
            if block.type == "paragraph":
                paragraph = doc.add_paragraph()
                paragraph.paragraph_format.space_after = Pt(8)
                _add_runs(paragraph, block.text, size=11)

            elif block.type == "bullet":
                paragraph = doc.add_paragraph(style="List Bullet")
                paragraph.paragraph_format.space_after = Pt(4)
                _add_runs(paragraph, block.text, size=11)

            elif block.type == "table":
                _add_table(doc, block.rows)
                doc.add_paragraph().paragraph_format.space_after = Pt(4)

    _add_page_numbers(doc)
    doc.save(str(output_path))
    return output_path


def _set_base_style(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.font.color.rgb = BODY_GRAY


def _add_title_block(doc: Document, title: str) -> None:
    # A shaded "band" paragraph behind the title, similar to the PDF header.
    band = doc.add_paragraph()
    band.paragraph_format.space_after = Pt(2)
    _shade_paragraph(band, TITLE_BG)
    band.paragraph_format.space_before = Pt(6)

    run = band.add_run(sanitize_text(title))
    run.font.size = Pt(24)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    subtitle = doc.add_paragraph()
    _shade_paragraph(subtitle, TITLE_BG)
    subtitle.paragraph_format.space_after = Pt(16)
    sub_run = subtitle.add_run(
        f"AI Research Report  |  Generated {datetime.now().strftime('%B %d, %Y')}"
    )
    sub_run.font.size = Pt(9.5)
    sub_run.font.color.rgb = RGBColor(0xC9, 0xD3, 0xE0)


def _shade_paragraph(paragraph, hex_color: str) -> None:
    pPr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    pPr.append(shd)


def _add_bottom_border(paragraph) -> None:
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), "C9D3E0")
    pBdr.append(bottom)
    pPr.append(pBdr)


def _add_runs(paragraph, text: str, size: int) -> None:
    """Split on **bold** markers and add properly formatted runs."""
    for segment_text, is_bold in split_bold_segments(text):
        if not segment_text:
            continue
        run = paragraph.add_run(segment_text)
        run.font.size = Pt(size)
        run.font.bold = is_bold
        run.font.color.rgb = BODY_GRAY


def _add_table(doc: Document, rows: list[list[str]]) -> None:
    header, *body = rows
    col_count = max(len(r) for r in rows)

    table = doc.add_table(rows=1, cols=col_count)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"

    header_cells = table.rows[0].cells
    for idx in range(col_count):
        text = header[idx] if idx < len(header) else ""
        cell = header_cells[idx]
        cell.text = ""
        run = cell.paragraphs[0].add_run(sanitize_text(text))
        run.font.bold = True
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        _shade_cell(cell, HEADER_FILL)

    for row_idx, row in enumerate(body):
        cells = table.add_row().cells
        for col_idx in range(col_count):
            text = row[col_idx] if col_idx < len(row) else ""
            cell = cells[col_idx]
            cell.text = ""
            run = cell.paragraphs[0].add_run(sanitize_text(text))
            run.font.size = Pt(9)
            run.font.color.rgb = BODY_GRAY
            if row_idx % 2 == 1:
                _shade_cell(cell, ROW_ALT_FILL)


def _shade_cell(cell, hex_color: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def _add_page_numbers(doc: Document) -> None:
    """Insert a 'Page X of Y' field into the document footer."""
    section = doc.sections[0]
    footer = section.footer
    paragraph = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.text = ""

    run = paragraph.add_run()
    run.font.size = Pt(8.5)
    run.font.color.rgb = MUTED

    def field(instr: str):
        fld_char_begin = OxmlElement("w:fldChar")
        fld_char_begin.set(qn("w:fldCharType"), "begin")

        instr_text = OxmlElement("w:instrText")
        instr_text.set(qn("xml:space"), "preserve")
        instr_text.text = instr

        fld_char_end = OxmlElement("w:fldChar")
        fld_char_end.set(qn("w:fldCharType"), "end")
        return fld_char_begin, instr_text, fld_char_end

    run.add_text("Page ")
    for el in field("PAGE"):
        run._r.append(el)
    run.add_text(" of ")
    for el in field("NUMPAGES"):
        run._r.append(el)