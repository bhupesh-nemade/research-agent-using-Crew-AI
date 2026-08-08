"""
services/report_formatter.py

Parses the Writer Agent's Markdown report into a structured,
render-agnostic representation: a title plus an ordered list of
sections, each containing typed content blocks (paragraph, bullet,
table).

This gives the PDF and DOCX generators one shared parse of the
Markdown -- including real table support -- instead of each generator
re-implementing (and potentially disagreeing on) Markdown parsing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Literal, Optional

BlockType = Literal["paragraph", "bullet", "table"]


@dataclass
class Block:
    type: BlockType
    text: str = ""
    rows: List[List[str]] = field(default_factory=list)  # only for type == "table"


@dataclass
class ReportSection:
    heading: str
    level: int  # 2 = section heading, 3 = sub-heading
    blocks: List[Block] = field(default_factory=list)


@dataclass
class FormattedReport:
    title: str
    sections: List[ReportSection]
    raw_markdown: str


HEADING_RE = re.compile(r"^(#{1,3})\s+(.*)$")
TABLE_ROW_RE = re.compile(r"^\s*\|(.+)\|\s*$")
TABLE_SEPARATOR_RE = re.compile(r"^[\s|:\-]+$")


def parse_markdown_report(markdown_text: str) -> FormattedReport:
    """Convert Markdown into a structured, render-agnostic report object."""
    lines = markdown_text.strip().splitlines()

    title = "Research Report"
    sections: List[ReportSection] = []
    current: Optional[ReportSection] = None

    i = 0
    n = len(lines)

    def ensure_section() -> ReportSection:
        nonlocal current
        if current is None:
            current = ReportSection(heading="Overview", level=2)
            sections.append(current)
        return current

    while i < n:
        line = lines[i].rstrip()

        heading_match = HEADING_RE.match(line)
        if heading_match:
            hashes, heading_text = heading_match.groups()
            level = len(hashes)
            if level == 1:
                title = heading_text.strip()
            else:
                current = ReportSection(heading=heading_text.strip(), level=level)
                sections.append(current)
            i += 1
            continue

        if not line.strip():
            i += 1
            continue

        # --- Markdown table: a run of consecutive "| ... |" lines ---
        if TABLE_ROW_RE.match(line):
            table_lines = []
            while i < n and TABLE_ROW_RE.match(lines[i].rstrip()):
                table_lines.append(lines[i].rstrip())
                i += 1

            rows: List[List[str]] = []
            for table_line in table_lines:
                inner = TABLE_ROW_RE.match(table_line).group(1)
                cells = [c.strip() for c in inner.split("|")]
                # Skip markdown's header/body separator row, e.g. |---|---|
                if all(TABLE_SEPARATOR_RE.match(c or "-") for c in cells):
                    continue
                rows.append(cells)

            if rows:
                ensure_section().blocks.append(Block(type="table", rows=rows))
            continue

        # --- Bullet line ---
        if line.strip().startswith(("- ", "* ")):
            ensure_section().blocks.append(
                Block(type="bullet", text=line.strip()[2:].strip())
            )
            i += 1
            continue

        # --- Plain paragraph ---
        ensure_section().blocks.append(Block(type="paragraph", text=line.strip()))
        i += 1

    return FormattedReport(title=title, sections=sections, raw_markdown=markdown_text)