"""
tools/pdf_generator.py

Renders a FormattedReport to a polished PDF using ReportLab. Pure
presentation logic -- no LLM calls, no external requests.

Design notes:
- Markdown **bold** is converted to real bold text (services/text_utils).
- Typographic unicode (en/em dashes, smart quotes, etc.) is normalized
  before rendering, since ReportLab's default font can't display some
  of those glyphs and would otherwise show black placeholder boxes.
- Markdown tables are rendered as real ReportLab Tables, not raw text.
- The title band WRAPS long titles onto up to two lines (measured with
  pdfmetrics.stringWidth) instead of truncating them -- the page's top
  margin is computed from the actual wrapped title height so the band
  and body content never overlap.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import (
    HRFlowable,
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from services.report_formatter import FormattedReport
from services.text_utils import sanitize_text, to_reportlab_markup

NAVY = colors.HexColor("#0f3460")
DARK = colors.HexColor("#1a1a2e")
BODY_GRAY = colors.HexColor("#2b2b2b")
LIGHT_GRID = colors.HexColor("#c9d3e0")
HEADER_FILL = colors.HexColor("#0f3460")
ROW_ALT_FILL = colors.HexColor("#f2f5fa")

TITLE_FONT = "Helvetica-Bold"
TITLE_FONT_SIZE = 19
TITLE_LINE_HEIGHT = 23
MAX_TITLE_LINES = 2
SIDE_MARGIN = 0.85 * inch


def _build_styles():
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="SectionHeading",
            fontName="Helvetica-Bold",
            fontSize=14.5,
            leading=18,
            spaceBefore=18,
            spaceAfter=4,
            textColor=NAVY,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BodyTextCustom",
            fontName="Helvetica",
            fontSize=10.5,
            leading=15.5,
            spaceAfter=6,
            textColor=BODY_GRAY,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BulletTextCustom",
            parent=styles["BodyTextCustom"],
            leftIndent=0,
        )
    )
    styles.add(
        ParagraphStyle(
            name="TableCell",
            fontName="Helvetica",
            fontSize=8.7,
            leading=11.5,
            textColor=BODY_GRAY,
        )
    )
    styles.add(
        ParagraphStyle(
            name="TableHeaderCell",
            fontName="Helvetica-Bold",
            fontSize=8.7,
            leading=11.5,
            textColor=colors.white,
        )
    )
    return styles


def _wrap_text(text: str, font_name: str, font_size: float, max_width: float) -> list[str]:
    """Greedy word-wrap using actual glyph widths (no truncation)."""
    words = text.split()
    if not words:
        return [text]

    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if stringWidth(candidate, font_name, font_size) <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _prepare_title_lines(title: str, max_width: float) -> list[str]:
    lines = _wrap_text(title, TITLE_FONT, TITLE_FONT_SIZE, max_width)
    if len(lines) <= MAX_TITLE_LINES:
        return lines

    # More than MAX_TITLE_LINES: keep the first N-1 lines as-is, and fit
    # as much of the remaining text as possible onto the final line with
    # an ellipsis -- but nothing is silently dropped from the *document*,
    # only from this decorative header (the full title still appears in
    # the PDF's metadata/title bar).
    kept = lines[:MAX_TITLE_LINES]
    last = kept[-1]
    while last and stringWidth(last + "...", TITLE_FONT, TITLE_FONT_SIZE) > max_width:
        last = last[:-1].rstrip()
    kept[-1] = (last + "...") if last else "..."
    return kept


def generate_pdf(report: FormattedReport, output_path: Path) -> Path:
    """Write `report` to `output_path` as a designed PDF and return the path."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    styles = _build_styles()

    clean_title = sanitize_text(report.title)
    max_title_width = LETTER[0] - 2 * SIDE_MARGIN
    title_lines = _prepare_title_lines(clean_title, max_title_width)

    # Band height = top padding + title lines + gap + subtitle + bottom padding.
    band_height = (
        0.45 * inch
        + TITLE_LINE_HEIGHT * len(title_lines)
        + 10
        + 14
        + 16
    )
    top_margin = band_height + 0.3 * inch

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        topMargin=top_margin,
        bottomMargin=0.85 * inch,
        leftMargin=SIDE_MARGIN,
        rightMargin=SIDE_MARGIN,
        title=report.title,
    )

    story = []

    for section in report.sections:
        story.append(Paragraph(to_reportlab_markup(section.heading), styles["SectionHeading"]))
        story.append(HRFlowable(width="100%", thickness=1, color=LIGHT_GRID, spaceAfter=8))

        bullet_items = []

        for block in section.blocks:
            if block.type == "paragraph":
                if bullet_items:
                    story.append(_flush_bullets(bullet_items, styles))
                    bullet_items = []
                story.append(Paragraph(to_reportlab_markup(block.text), styles["BodyTextCustom"]))

            elif block.type == "bullet":
                bullet_items.append(block.text)

            elif block.type == "table":
                if bullet_items:
                    story.append(_flush_bullets(bullet_items, styles))
                    bullet_items = []
                story.append(Spacer(1, 4))
                story.append(_build_table(block.rows, styles))
                story.append(Spacer(1, 10))

        if bullet_items:
            story.append(_flush_bullets(bullet_items, styles))

    doc.build(
        story,
        onFirstPage=lambda c, d: _draw_first_page_header(c, clean_title, title_lines, band_height),
        onLaterPages=lambda c, d: _draw_later_page_header(c, clean_title),
    )
    return output_path


def _flush_bullets(items: list[str], styles) -> ListFlowable:
    return ListFlowable(
        [
            ListItem(
                Paragraph(to_reportlab_markup(item), styles["BulletTextCustom"]),
                bulletColor=NAVY,
            )
            for item in items
        ],
        bulletType="bullet",
        bulletFontSize=8,
        leftIndent=16,
        spaceBefore=2,
        spaceAfter=8,
    )


def _build_table(rows: list[list[str]], styles) -> Table:
    header, *body = rows
    col_count = max(len(r) for r in rows)

    def as_cell(text: str, is_header: bool) -> Paragraph:
        style = styles["TableHeaderCell"] if is_header else styles["TableCell"]
        return Paragraph(to_reportlab_markup(text), style)

    table_data = [[as_cell(cell, True) for cell in header] + [""] * (col_count - len(header))]
    for row in body:
        padded = row + [""] * (col_count - len(row))
        table_data.append([as_cell(cell, False) for cell in padded])

    available_width = LETTER[0] - 2 * SIDE_MARGIN
    col_width = available_width / col_count

    table = Table(table_data, colWidths=[col_width] * col_count, repeatRows=1)
    style_commands = [
        ("BACKGROUND", (0, 0), (-1, 0), HEADER_FILL),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, LIGHT_GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    for row_idx in range(1, len(table_data)):
        if row_idx % 2 == 0:
            style_commands.append(("BACKGROUND", (0, row_idx), (-1, row_idx), ROW_ALT_FILL))
    table.setStyle(TableStyle(style_commands))
    return table


def _draw_first_page_header(canvas, title: str, title_lines: list[str], band_height: float) -> None:
    canvas.saveState()
    page_width, page_height = LETTER

    canvas.setFillColor(DARK)
    canvas.rect(0, page_height - band_height, page_width, band_height, stroke=0, fill=1)
    canvas.setFillColor(NAVY)
    canvas.rect(0, page_height - band_height - 4, page_width, 4, stroke=0, fill=1)

    canvas.setFillColor(colors.white)
    canvas.setFont(TITLE_FONT, TITLE_FONT_SIZE)
    y = page_height - 0.45 * inch - TITLE_FONT_SIZE
    for line in title_lines:
        canvas.drawString(SIDE_MARGIN, y, line)
        y -= TITLE_LINE_HEIGHT

    canvas.setFont("Helvetica", 9.5)
    canvas.setFillColor(colors.HexColor("#c9d3e0"))
    canvas.drawString(
        SIDE_MARGIN,
        y - 4,
        f"AI Research Report  •  Generated {datetime.now().strftime('%B %d, %Y')}",
    )

    _draw_footer(canvas)
    canvas.restoreState()


def _draw_later_page_header(canvas, title: str) -> None:
    canvas.saveState()
    page_width, page_height = LETTER
    band_height = 0.55 * inch

    canvas.setFillColor(DARK)
    canvas.rect(0, page_height - band_height, page_width, band_height, stroke=0, fill=1)
    canvas.setFillColor(NAVY)
    canvas.rect(0, page_height - band_height - 4, page_width, 4, stroke=0, fill=1)

    max_width = LETTER[0] - 2 * SIDE_MARGIN
    running_title = title
    while running_title and stringWidth(running_title + "...", "Helvetica-Bold", 10.5) > max_width:
        running_title = running_title[:-1].rstrip()
    if running_title != title:
        running_title += "..."

    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 10.5)
    canvas.drawString(SIDE_MARGIN, page_height - 0.36 * inch, running_title)

    _draw_footer(canvas)
    canvas.restoreState()


def _draw_footer(canvas) -> None:
    page_width, _ = LETTER
    canvas.setFillColor(colors.HexColor("#8a8a8a"))
    canvas.setFont("Helvetica", 8.5)
    canvas.drawCentredString(page_width / 2, 0.5 * inch, f"Page {canvas.getPageNumber()}")
    canvas.drawRightString(page_width - SIDE_MARGIN, 0.5 * inch, "Generated by AI Research Agent")
    canvas.line(SIDE_MARGIN, 0.65 * inch, page_width - SIDE_MARGIN, 0.65 * inch)