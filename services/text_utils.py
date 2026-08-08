"""
services/text_utils.py

Shared text-processing helpers used by both the PDF and DOCX
generators, so bold/italic markdown and "smart" unicode punctuation
are handled identically in both output formats.

Why this exists: LLM-written Markdown often contains typographic
characters (non-breaking hyphens, en/em dashes, curly quotes) that
ReportLab's default fonts cannot render -- they show up as black
placeholder boxes. This module normalizes that punctuation to safe
ASCII equivalents before anything is rendered.
"""

from __future__ import annotations

import re
from typing import List, Tuple

# Characters that commonly appear in LLM output but aren't supported by
# ReportLab's default (WinAnsi/Helvetica) encoding, mapped to safe
# ASCII equivalents.
_UNICODE_REPLACEMENTS = {
    "\u2011": "-",   # non-breaking hyphen
    "\u2010": "-",   # hyphen
    "\u2012": "-",   # figure dash
    "\u2013": "-",   # en dash
    "\u2014": "--",  # em dash
    "\u2018": "'",   # left single quote
    "\u2019": "'",   # right single quote
    "\u201a": "'",
    "\u201c": '"',   # left double quote
    "\u201d": '"',   # right double quote
    "\u201e": '"',
    "\u2026": "...", # ellipsis
    "\u00a0": " ",   # non-breaking space
    "\u2022": "-",   # bullet
    "\u2212": "-",   # minus sign
    "\u00d7": "x",   # multiplication sign
}

_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_ITALIC_RE = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")
_CODE_RE = re.compile(r"`([^`]+)`")


def sanitize_text(text: str) -> str:
    """Normalize typographic unicode characters to safe ASCII equivalents."""
    for bad, good in _UNICODE_REPLACEMENTS.items():
        text = text.replace(bad, good)

    # Anything still outside Latin-1 (rare: emoji, exotic symbols) is
    # dropped rather than rendered as a broken glyph.
    return text.encode("latin-1", errors="ignore").decode("latin-1")


def escape_xml(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def to_reportlab_markup(text: str) -> str:
    """
    Sanitize text and convert Markdown bold/italic/inline-code into
    ReportLab's mini-XML markup (<b>, <i>), safe to pass to Paragraph().
    """
    text = escape_xml(sanitize_text(text))
    text = _CODE_RE.sub(r"\1", text)
    text = _BOLD_RE.sub(r"<b>\1</b>", text)
    text = _ITALIC_RE.sub(r"<i>\1</i>", text)
    return text


def split_bold_segments(text: str) -> List[Tuple[str, bool]]:
    """
    Sanitize text and split it into (segment_text, is_bold) pairs based
    on Markdown **bold** markers, for building DOCX runs.
    """
    text = sanitize_text(text)
    text = _CODE_RE.sub(r"\1", text)

    segments: List[Tuple[str, bool]] = []
    last_end = 0
    for match in _BOLD_RE.finditer(text):
        if match.start() > last_end:
            segments.append((text[last_end:match.start()], False))
        segments.append((match.group(1), True))
        last_end = match.end()

    if last_end < len(text):
        segments.append((text[last_end:], False))

    return segments or [(text, False)]


def strip_markdown_bullet(line: str) -> str:
    """Remove a leading '- ' / '* ' bullet marker, if present."""
    stripped = line.strip()
    if stripped.startswith(("- ", "* ")):
        return stripped[2:].strip()
    return stripped