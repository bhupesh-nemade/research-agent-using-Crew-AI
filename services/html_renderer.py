"""
services/html_renderer.py

Self-contained HTML report renderer.

Features:

- Responsive professional layout
- Sticky table of contents
- Report search
- Clickable citations
- Citation tooltips
- Clean reference cards
- Responsive appendix
- No raw URLs in table columns
- Status badges
- Mobile-friendly layout
- Print-friendly layout

Pure presentation layer.

No LLM calls.
"""

from __future__ import annotations

import html
from pathlib import Path

from services.schemas import ReportModel


# ============================================================
# HELPERS
# ============================================================

def _esc(text: str | None) -> str:
    return html.escape(
        text or "",
        quote=True,
    )


def _short_title(
    title: str,
    max_length: int = 120,
) -> str:

    title = title or ""

    if len(title) <= max_length:
        return title

    return (
        title[:max_length].rstrip()
        + "..."
    )


# ============================================================
# CITATION
# ============================================================

def _citation_icon(
    finding_index: int,
    source_index: int,
    source,
) -> str:

    tooltip_id = (
        f"cite-{finding_index}-{source_index}"
    )

    retrieved = (
        source.retrieved_at.strftime("%Y-%m-%d")
        if source.retrieved_at
        else "Unknown"
    )

    return f"""
<span class="citation">
    <button
        class="citation-icon"
        data-tooltip="{tooltip_id}"
        aria-label="Show citation"
        type="button"
    >
        <span class="citation-symbol">ⓘ</span>
        <span class="ref-num">
            [{source.ref_number or "?"}]
        </span>
    </button>

    <span
        class="citation-tooltip"
        id="{tooltip_id}"
    >
        <strong>
            {_esc(source.title)}
        </strong>

        <span class="cite-domain">
            {_esc(source.domain)}
        </span>

        <span class="cite-date">
            Retrieved {retrieved}
        </span>

        <a
            href="{_esc(source.url)}"
            target="_blank"
            rel="noopener noreferrer"
            class="tooltip-link"
        >
            Open source ↗
        </a>
    </span>
</span>
""".strip()


# ============================================================
# HTML RENDERER
# ============================================================

def render_html(
    report: ReportModel,
    output_path: Path,
) -> Path:

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    sections: list[str] = []
    toc_items: list[str] = []

    # ========================================================
    # SECTION HELPER
    # ========================================================

    def add_section(
        anchor: str,
        heading: str,
        body_html: str,
    ) -> None:

        toc_items.append(
            f"""
<li>
    <a
        href="#{anchor}"
        class="toc-link"
    >
        {_esc(heading)}
    </a>
</li>
""".strip()
        )

        sections.append(
            f"""
<section
    id="{anchor}"
    class="report-section"
>
    <h2>{_esc(heading)}</h2>

    {body_html}
</section>
""".strip()
        )

    # ========================================================
    # EXECUTIVE SUMMARY
    # ========================================================

    executive_summary = (
        report.executive_summary
        or
        "Insufficient verified evidence found."
    )

    add_section(
        "executive-summary",
        "Executive Summary",
        f"""
<div class="summary-card">
    <p>{_esc(executive_summary)}</p>
</div>
""",
    )

    # ========================================================
    # RESEARCH OBJECTIVES
    # ========================================================

    research_objectives = (
        report.research_objectives
        or
        "Insufficient verified evidence found."
    )

    add_section(
        "research-objectives",
        "Research Objectives",
        f"""
<div class="info-card">
    <p>{_esc(research_objectives)}</p>
</div>
""",
    )

    # ========================================================
    # RESEARCH QUESTIONS
    # ========================================================

    if report.research_questions:

        question_items = "".join(
            f"""
<li>
    {_esc(question)}
</li>
"""
            for question in report.research_questions
        )

        questions_html = f"""
<ol class="question-list">
    {question_items}
</ol>
"""

    else:

        questions_html = """
<div class="empty-card">
    No research questions were planned.
</div>
"""

    add_section(
        "research-questions",
        "Research Questions",
        questions_html,
    )

    # ========================================================
    # METHODOLOGY
    # ========================================================

    methodology = (
        report.methodology
        or
        "Not specified."
    )

    add_section(
        "methodology",
        "Methodology",
        f"""
<div class="info-card">
    <p>{_esc(methodology)}</p>
</div>
""",
    )

    # ========================================================
    # MAIN FINDINGS
    # ========================================================

    finding_blocks: list[str] = []

    if report.findings:

        for finding_index, finding in enumerate(
            report.findings,
            start=1,
        ):

            citations = "".join(
                _citation_icon(
                    finding_index,
                    source_index,
                    source,
                )
                for source_index, source
                in enumerate(
                    finding.sources,
                    start=1,
                )
            )

            confidence = (
                finding.confidence
                or "Low"
            )

            confidence_class = (
                "confidence-"
                + confidence.lower()
            )

            source_chips = " ".join(
                f"""
<a
    href="#ref-{source.ref_number}"
    class="source-chip"
>
    [{source.ref_number}]
</a>
"""
                for source in finding.sources
                if source.ref_number > 0
            )

            finding_blocks.append(
                f"""
<article
    class="finding"
    id="finding-{finding_index}"
>
    <div class="finding-header">

        <div class="finding-heading">

            <h3>
                Finding {finding_index}
            </h3>

            <p class="finding-question">
                {_esc(finding.question)}
            </p>

        </div>

        <span class="confidence-badge {confidence_class}">
            {_esc(confidence)}
        </span>

    </div>

    <div class="finding-meta">

        <span>
            Evidence-backed
        </span>

        <span>
            {len(finding.sources)}
            {"source" if len(finding.sources) == 1 else "sources"}
        </span>

    </div>

    <div class="finding-block">

        <div class="finding-label">
            Finding
        </div>

        <p>
            {_esc(finding.finding)}
            {citations}
        </p>

    </div>

    <div class="finding-block">

        <div class="finding-label">
            Evidence
        </div>

        <p>
            {_esc(finding.evidence)}
        </p>

    </div>

    <div class="finding-block">

        <div class="finding-label">
            Analysis
        </div>

        <p>
            {_esc(finding.analysis)}
        </p>

    </div>

    <div class="source-strip">

        <span class="source-strip-label">
            Sources
        </span>

        <span>
            {source_chips}
        </span>

    </div>

</article>
""".strip()
            )

    else:

        finding_blocks.append(
            """
<div class="empty-card">
    Insufficient verified evidence found.
</div>
"""
        )

    add_section(
        "main-findings",
        "Main Findings",
        "\n".join(
            finding_blocks
        ),
    )

    # ========================================================
    # KEY STATISTICS
    # ========================================================

    if report.key_statistics:

        rows = "".join(
            f"""
<tr>
    <td class="stat-label">
        {_esc(stat.label)}
    </td>

    <td class="stat-value">
        {_esc(stat.value)}
    </td>

    <td>
        {_esc(stat.context)}
    </td>
</tr>
"""
            for stat in report.key_statistics
        )

        statistics_html = f"""
<div class="table-wrapper">

<table class="data-table statistics-table">

<thead>
<tr>
    <th>Statistic</th>
    <th>Value</th>
    <th>Context</th>
</tr>
</thead>

<tbody>
    {rows}
</tbody>

</table>

</div>
"""

    else:

        statistics_html = """
<div class="empty-card">
    No verifiable statistics were found.
</div>
"""

    add_section(
        "key-statistics",
        "Key Statistics",
        statistics_html,
    )

    # ========================================================
    # FUTURE OUTLOOK
    # ========================================================

    future_outlook = (
        report.future_outlook
        or
        "Insufficient verified evidence found."
    )

    add_section(
        "future-outlook",
        "Future Outlook",
        f"""
<div class="info-card">
    <p>{_esc(future_outlook)}</p>
</div>
""",
    )

    # ========================================================
    # RECOMMENDATIONS
    # ========================================================

    recommendations = (
        report.recommendations
        or
        "Insufficient verified evidence found."
    )

    add_section(
        "recommendations",
        "Recommendations",
        f"""
<div class="info-card">
    <p>{_esc(recommendations)}</p>
</div>
""",
    )

    # ========================================================
    # LIMITATIONS
    # ========================================================

    limitations = (
        report.limitations
        or
        "Not enough evidence was available to fully answer "
        "all research questions."
    )

    add_section(
        "limitations",
        "Limitations",
        f"""
<div class="warning-card">
    <p>{_esc(limitations)}</p>
</div>
""",
    )

    # ========================================================
    # CONCLUSION
    # ========================================================

    conclusion = (
        report.conclusion
        or
        "Insufficient verified evidence found."
    )

    add_section(
        "conclusion",
        "Conclusion",
        f"""
<div class="conclusion-card">
    <p>{_esc(conclusion)}</p>
</div>
""",
    )

    # ========================================================
    # REFERENCES
    # ========================================================

    if report.references:

        reference_items: list[str] = []

        for ref in report.references:

            retrieved = (
                ref.retrieved_at.strftime("%Y-%m-%d")
                if ref.retrieved_at
                else "Unknown"
            )

            reference_items.append(
                f"""
<li
    class="reference-card"
    id="ref-{ref.ref_number}"
>

    <div class="reference-number">
        [{ref.ref_number}]
    </div>

    <div class="reference-content">

        <div class="reference-title">
            {_esc(
                _short_title(
                    ref.title
                )
            )}
        </div>

        <div class="reference-meta">

            <span class="domain-pill">
                {_esc(
                    ref.domain
                    or "Unknown"
                )}
            </span>

            <span>
                Retrieved {retrieved}
            </span>

        </div>

        <div class="reference-action">

            <a
                href="{_esc(ref.url)}"
                target="_blank"
                rel="noopener noreferrer"
                class="open-source-link"
            >
                Open source ↗
            </a>

        </div>

    </div>

</li>
""".strip()
            )

        references_html = (
            '<ol class="reference-list">'
            +
            "\n".join(reference_items)
            +
            "</ol>"
        )

    else:

        references_html = """
<div class="empty-card">
    No verified references were collected.
</div>
"""

    add_section(
        "references",
        "References",
        references_html,
    )

    # ========================================================
    # APPENDIX
    # ========================================================

    if report.appendix:

        appendix_rows: list[str] = []

        for entry in report.appendix:

            retrieved = (
                entry.retrieved_at.strftime("%Y-%m-%d")
                if entry.retrieved_at
                else "Unknown"
            )

            success = (
                entry.status.lower()
                == "success"
            )

            status_class = (
                "status-success"
                if success
                else "status-failed"
            )

            status_label = (
                "Readable"
                if success
                else "Failed"
            )

            appendix_rows.append(
                f"""
<tr>

    <td class="appendix-title-cell">
        <div class="appendix-title">
            {_esc(
                _short_title(
                    entry.title
                )
            )}
        </div>
    </td>

    <td class="appendix-domain-cell">
        <span class="domain-pill">
            {_esc(
                entry.domain
                or "Unknown"
            )}
        </span>
    </td>

    <td class="appendix-status-cell">

        <span class="status-badge {status_class}">
            {status_label}
        </span>

    </td>

    <td class="appendix-size-cell">
        {entry.characters:,}
    </td>

    <td class="appendix-date-cell">
        {retrieved}
    </td>

    <td class="appendix-action-cell">

        <a
            href="{_esc(entry.url)}"
            target="_blank"
            rel="noopener noreferrer"
            class="open-source-link"
        >
            Open ↗
        </a>

    </td>

</tr>
""".strip()
            )

        appendix_html = f"""
<div class="table-wrapper appendix-wrapper">

<table class="data-table appendix-table">

<colgroup>
    <col class="appendix-col-title">
    <col class="appendix-col-domain">
    <col class="appendix-col-status">
    <col class="appendix-col-size">
    <col class="appendix-col-date">
    <col class="appendix-col-action">
</colgroup>

<thead>
<tr>

    <th>
        Title
    </th>

    <th>
        Domain
    </th>

    <th>
        Status
    </th>

    <th>
        Size
    </th>

    <th>
        Retrieved
    </th>

    <th>
        Source
    </th>

</tr>
</thead>

<tbody>
    {"".join(appendix_rows)}
</tbody>

</table>

</div>
"""

    else:

        appendix_html = """
<div class="empty-card">
    No webpages were processed.
</div>
"""

    add_section(
        "appendix",
        "Appendix",
        appendix_html,
    )

    # ========================================================
    # DOCUMENT
    # ========================================================

    html_doc = (
        _PAGE_TEMPLATE
        .replace(
            "__TITLE__",
            _esc(report.title),
        )
        .replace(
            "__TOPIC__",
            _esc(report.topic),
        )
        .replace(
            "__GENERATED__",
            report.generated_at.strftime(
                "%B %d, %Y"
            ),
        )
        .replace(
            "__TOC__",
            "\n".join(toc_items),
        )
        .replace(
            "__SECTIONS__",
            "\n".join(sections),
        )
    )

    output_path.write_text(
        html_doc,
        encoding="utf-8",
    )

    return output_path


# ============================================================
# HTML TEMPLATE
# ============================================================

_PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">

<head>

<meta charset="UTF-8">

<meta
    name="viewport"
    content="width=device-width, initial-scale=1.0"
>

<title>__TITLE__</title>

<style>

:root {
    --primary: #173f67;
    --primary-dark: #0f2d4a;
    --accent: #2f80ed;

    --text: #20262e;
    --muted: #697586;

    --surface: #ffffff;
    --surface-soft: #f6f8fb;

    --border: #dfe5ec;

    --success-bg: #e8f7ee;
    --success-text: #147a3e;

    --warning-bg: #fff6df;
    --warning-text: #a46300;

    --danger-bg: #fdebec;
    --danger-text: #b42318;

    --shadow:
        0 8px 24px
        rgba(15, 45, 74, 0.07);

    --radius: 12px;
}

* {
    box-sizing: border-box;
}

html {
    scroll-behavior: smooth;
}

body {
    margin: 0;

    font-family:
        Inter,
        -apple-system,
        BlinkMacSystemFont,
        "Segoe UI",
        Helvetica,
        Arial,
        sans-serif;

    color: var(--text);

    line-height: 1.65;

    background: #f3f5f8;
}

/* ==========================================================
   COVER
   ========================================================== */

.cover {
    background:
        linear-gradient(
            135deg,
            var(--primary-dark),
            var(--primary)
        );

    color: #ffffff;

    padding: 56px 32px;
}

.cover-inner {
    max-width: 1320px;
    margin: 0 auto;
}

.cover h1 {
    margin: 0 0 10px;

    font-size: 34px;

    line-height: 1.25;

    letter-spacing: -0.02em;
}

.cover p {
    margin: 0;

    color:
        rgba(255,255,255,0.82);

    font-size: 14px;
}

.cover-meta {
    display: flex;

    flex-wrap: wrap;

    gap: 8px;

    margin-top: 18px;
}

.cover-chip {
    display: inline-flex;

    align-items: center;

    padding: 6px 10px;

    border-radius: 999px;

    background:
        rgba(255,255,255,0.10);

    border:
        1px solid
        rgba(255,255,255,0.16);

    font-size: 12px;
}

/* ==========================================================
   LAYOUT
   ========================================================== */

.layout {
    display: flex;

    width:
        min(
            1320px,
            calc(100% - 40px)
        );

    margin: 24px auto 0;

    align-items: flex-start;

    gap: 24px;
}

nav.toc {
    position: sticky;

    top: 20px;

    width: 250px;

    flex: 0 0 250px;

    padding: 18px;

    background: var(--surface);

    border:
        1px solid
        var(--border);

    border-radius: var(--radius);

    box-shadow: var(--shadow);
}

.toc-title {
    margin: 0 0 12px;

    font-size: 13px;

    font-weight: 700;

    color: var(--muted);

    text-transform: uppercase;

    letter-spacing: 0.06em;
}

nav.toc input {
    width: 100%;

    padding: 10px 12px;

    border:
        1px solid
        var(--border);

    border-radius: 8px;

    margin-bottom: 12px;

    font-size: 13px;

    outline: none;
}

nav.toc input:focus {
    border-color: var(--accent);

    box-shadow:
        0 0 0 3px
        rgba(47,128,237,0.10);
}

nav.toc ul {
    list-style: none;

    padding: 0;
    margin: 0;
}

nav.toc li {
    margin-bottom: 4px;
}

nav.toc a {
    text-decoration: none;

    color: var(--text);

    font-size: 13px;

    display: block;

    padding: 8px 9px;

    border-radius: 8px;
}

nav.toc a:hover,
nav.toc a.active {
    background: #edf4fc;

    color: var(--primary);

    font-weight: 650;
}

/* ==========================================================
   MAIN
   ========================================================== */

main {
    flex: 1;

    min-width: 0;

    padding: 4px 0 80px;
}

.report-section {
    margin-bottom: 44px;

    scroll-margin-top: 24px;
}

.report-section h2 {
    margin: 0 0 18px;

    color: var(--primary);

    font-size: 23px;

    line-height: 1.3;

    padding-bottom: 10px;

    border-bottom:
        2px solid
        var(--border);
}

/* ==========================================================
   CARDS
   ========================================================== */

.summary-card,
.info-card,
.warning-card,
.conclusion-card,
.empty-card {
    background: var(--surface);

    border:
        1px solid
        var(--border);

    border-radius: var(--radius);

    padding: 20px 22px;

    box-shadow: var(--shadow);
}

.summary-card {
    border-left:
        4px solid
        var(--accent);
}

.warning-card {
    background: var(--warning-bg);

    border-color: #f0d48b;
}

.conclusion-card {
    background: #eef5fb;

    border-color: #cbddec;

    border-left:
        4px solid
        var(--primary);
}

.empty-card {
    color: var(--muted);

    text-align: center;

    padding: 32px;
}

.summary-card p,
.info-card p,
.warning-card p,
.conclusion-card p {
    margin: 0;
}

/* ==========================================================
   QUESTIONS
   ========================================================== */

.question-list {
    margin: 0;

    padding-left: 24px;
}

.question-list li {
    margin-bottom: 12px;

    padding-left: 4px;
}

/* ==========================================================
   FINDINGS
   ========================================================== */

.finding {
    background: var(--surface);

    border:
        1px solid
        var(--border);

    border-radius: var(--radius);

    padding: 22px;

    margin-bottom: 18px;

    box-shadow: var(--shadow);
}

.finding-header {
    display: flex;

    align-items: flex-start;

    justify-content: space-between;

    gap: 16px;
}

.finding-heading {
    min-width: 0;
}

.finding h3 {
    margin: 0 0 6px;

    font-size: 18px;

    color: var(--primary-dark);
}

.finding-question {
    margin: 0;

    color: var(--muted);

    font-size: 13px;
}

.confidence-badge {
    display: inline-flex;

    align-items: center;

    padding: 5px 10px;

    border-radius: 999px;

    font-size: 11px;

    font-weight: 750;

    text-transform: uppercase;

    letter-spacing: 0.04em;

    flex-shrink: 0;
}

.confidence-high {
    background: var(--success-bg);

    color: var(--success-text);
}

.confidence-medium {
    background: var(--warning-bg);

    color: var(--warning-text);
}

.confidence-low {
    background: var(--danger-bg);

    color: var(--danger-text);
}

.finding-meta {
    display: flex;

    flex-wrap: wrap;

    gap: 8px;

    margin: 12px 0 18px;

    color: var(--muted);

    font-size: 12px;
}

.finding-meta span {
    padding: 4px 8px;

    background: var(--surface-soft);

    border-radius: 999px;
}

.finding-block {
    margin-bottom: 18px;
}

.finding-label {
    margin-bottom: 5px;

    color: var(--primary);

    font-size: 11px;

    font-weight: 800;

    text-transform: uppercase;

    letter-spacing: 0.05em;
}

.finding-block p {
    margin: 0;
}

.source-strip {
    display: flex;

    align-items: center;

    flex-wrap: wrap;

    gap: 8px;

    padding-top: 14px;

    border-top:
        1px solid
        var(--border);
}

.source-strip-label {
    color: var(--muted);

    font-size: 12px;

    font-weight: 700;
}

.source-chip {
    display: inline-flex;

    text-decoration: none;

    padding: 3px 7px;

    border-radius: 6px;

    background: #edf4fc;

    color: var(--primary);

    font-size: 12px;

    font-weight: 700;
}

.source-chip:hover {
    background: #dceafb;
}

/* ==========================================================
   CITATIONS
   ========================================================== */

.citation {
    position: relative;

    display: inline-block;
}

.citation-icon {
    border: none;

    background: #edf4fc;

    color: var(--primary);

    border-radius: 999px;

    font-size: 11px;

    padding: 2px 7px;

    cursor: pointer;

    margin-left: 4px;
}

.citation-icon:hover {
    background: #dceafb;
}

.ref-num {
    margin-left: 2px;

    font-weight: 750;
}

.citation-tooltip {
    display: none;

    position: absolute;

    z-index: 50;

    bottom: 135%;

    left: 0;

    width:
        min(
            340px,
            calc(100vw - 32px)
        );

    background: var(--primary-dark);

    color: #ffffff;

    padding: 14px;

    border-radius: 10px;

    box-shadow:
        0 12px 30px
        rgba(0,0,0,0.22);

    font-size: 12.5px;
}

.citation-tooltip strong {
    display: block;

    margin-bottom: 6px;
}

.cite-domain,
.cite-date {
    display: block;

    color: #c9d3e0;

    margin-top: 5px;
}

.tooltip-link {
    display: inline-block;

    margin-top: 10px;

    color: #9ecbff;

    text-decoration: none;

    font-weight: 700;
}

.tooltip-link:hover {
    text-decoration: underline;
}

.citation:hover .citation-tooltip,
.citation-tooltip.pinned {
    display: block;
}

/* ==========================================================
   TABLES
   ========================================================== */

.table-wrapper {
    width: 100%;

    overflow-x: auto;

    border:
        1px solid
        var(--border);

    border-radius: var(--radius);

    box-shadow: var(--shadow);

    background: var(--surface);
}

table.data-table {
    width: 100%;

    border-collapse: collapse;

    table-layout: fixed;

    font-size: 13px;
}

table.data-table th,
table.data-table td {
    border-bottom:
        1px solid
        var(--border);

    padding: 11px 12px;

    text-align: left;

    vertical-align: top;

    overflow-wrap: anywhere;
}

table.data-table th {
    background: var(--primary);

    color: #ffffff;

    font-weight: 700;

    position: sticky;

    top: 0;

    z-index: 2;
}

table.data-table tbody tr:last-child td {
    border-bottom: none;
}

table.data-table tbody tr:nth-child(even) {
    background: var(--surface-soft);
}

/* ==========================================================
   STATISTICS
   ========================================================== */

.statistics-table th:nth-child(1),
.statistics-table td:nth-child(1) {
    width: 28%;
}

.statistics-table th:nth-child(2),
.statistics-table td:nth-child(2) {
    width: 18%;
}

.statistics-table th:nth-child(3),
.statistics-table td:nth-child(3) {
    width: 54%;
}

.stat-label {
    font-weight: 650;
}

.stat-value {
    font-weight: 750;

    color: var(--primary);
}

/* ==========================================================
   REFERENCES
   ========================================================== */

.reference-list {
    list-style: none;

    padding: 0;
    margin: 0;

    display: grid;

    gap: 12px;
}

.reference-card {
    display: flex;

    gap: 14px;

    padding: 16px;

    background: var(--surface);

    border:
        1px solid
        var(--border);

    border-radius: var(--radius);

    box-shadow: var(--shadow);
}

.reference-number {
    color: var(--primary);

    font-weight: 800;

    min-width: 34px;
}

.reference-content {
    min-width: 0;

    flex: 1;
}

.reference-title {
    font-weight: 700;

    line-height: 1.45;

    overflow-wrap: anywhere;
}

.reference-meta {
    display: flex;

    flex-wrap: wrap;

    gap: 8px;

    margin-top: 8px;

    color: var(--muted);

    font-size: 12px;
}

.domain-pill {
    display: inline-flex;

    align-items: center;

    padding: 4px 8px;

    border-radius: 999px;

    background: #eef2f7;

    color: #425466;

    font-size: 11px;

    font-weight: 700;
}

.reference-action {
    margin-top: 10px;
}

.open-source-link {
    display: inline-flex;

    align-items: center;

    gap: 4px;

    color: var(--accent);

    text-decoration: none;

    font-size: 12px;

    font-weight: 750;
}

.open-source-link:hover {
    text-decoration: underline;
}

/* ==========================================================
   APPENDIX
   ========================================================== */

.appendix-col-title {
    width: 38%;
}

.appendix-col-domain {
    width: 16%;
}

.appendix-col-status {
    width: 12%;
}

.appendix-col-size {
    width: 10%;
}

.appendix-col-date {
    width: 12%;
}

.appendix-col-action {
    width: 12%;
}

.appendix-table {
    min-width: 900px;
}

.appendix-title-cell {
    font-weight: 650;
}

.appendix-title {
    overflow-wrap: anywhere;

    line-height: 1.45;
}

.appendix-domain-cell {
    white-space: normal;
}

.appendix-status-cell {
    white-space: nowrap;
}

.appendix-size-cell,
.appendix-date-cell {
    color: var(--muted);

    white-space: nowrap;

    font-size: 12px;
}

.appendix-action-cell {
    white-space: nowrap;
}

.status-badge {
    display: inline-flex;

    align-items: center;

    padding: 4px 8px;

    border-radius: 999px;

    font-size: 11px;

    font-weight: 750;
}

.status-success {
    color: var(--success-text);

    background: var(--success-bg);
}

.status-failed {
    color: var(--danger-text);

    background: var(--danger-bg);
}

/* ==========================================================
   RESPONSIVE
   ========================================================== */

@media (max-width: 980px) {

    .layout {
        flex-direction: column;

        width:
            calc(100% - 24px);
    }

    nav.toc {
        position: static;

        width: 100%;

        flex: 0 0 auto;
    }

    main {
        width: 100%;
    }
}

@media (max-width: 700px) {

    .cover {
        padding: 36px 20px;
    }

    .cover h1 {
        font-size: 26px;
    }

    .layout {
        width: calc(100% - 20px);

        margin-top: 12px;
    }

    .finding-header {
        flex-direction: column;
    }

    .reference-card {
        gap: 10px;
    }

    .reference-number {
        min-width: 28px;
    }

    .citation-tooltip {
        left: auto;

        right: 0;
    }
}

/* ==========================================================
   PRINT
   ========================================================== */

@media print {

    body {
        background: #ffffff;
    }

    nav.toc {
        display: none;
    }

    .layout {
        width: 100%;

        margin: 0;
    }

    main {
        padding: 20px;
    }

    .cover {
        print-color-adjust: exact;

        -webkit-print-color-adjust: exact;
    }

    .citation-tooltip {
        display: none !important;
    }

    .open-source-link {
        color: #000000;
    }
}

</style>

</head>

<body>

<header class="cover">

    <div class="cover-inner">

        <h1>
            __TITLE__
        </h1>

        <p>
            Research Topic:
            __TOPIC__

            &nbsp; · &nbsp;

            Generated:
            __GENERATED__

            &nbsp; · &nbsp;

            Prepared by AI Research Agent
        </p>

        <div class="cover-meta">

            <span class="cover-chip">
                Evidence-backed
            </span>

            <span class="cover-chip">
                Source-grounded
            </span>

            <span class="cover-chip">
                Deterministic references
            </span>

        </div>

    </div>

</header>


<div class="layout">

    <nav class="toc">

        <div class="toc-title">
            Contents
        </div>

        <input
            type="text"
            id="report-search"
            placeholder="Search report..."
            aria-label="Search report"
        >

        <ul>
            __TOC__
        </ul>

    </nav>


    <main>
        __SECTIONS__
    </main>

</div>


<script>

/* ==========================================================
   ACTIVE TOC ITEM
   ========================================================== */

const tocLinks = Array.from(
    document.querySelectorAll(".toc-link")
);

const tocSections = tocLinks
    .map(
        (link) =>
            document.querySelector(
                link.getAttribute("href")
            )
    )
    .filter(Boolean);


function updateActiveSection() {

    let activeIndex = 0;

    tocSections.forEach(
        (section, index) => {

            if (
                section.getBoundingClientRect().top
                <= 120
            ) {
                activeIndex = index;
            }

        }
    );

    tocLinks.forEach(
        (link, index) => {

            link.classList.toggle(
                "active",
                index === activeIndex
            );

        }
    );
}


window.addEventListener(
    "scroll",
    updateActiveSection
);

updateActiveSection();


/* ==========================================================
   CITATION TOOLTIP
   ========================================================== */

document
    .querySelectorAll(".citation-icon")
    .forEach(
        (button) => {

            button.addEventListener(
                "click",
                (event) => {

                    event.stopPropagation();

                    const tooltip =
                        document.getElementById(
                            button.dataset.tooltip
                        );

                    document
                        .querySelectorAll(
                            ".citation-tooltip.pinned"
                        )
                        .forEach(
                            (other) => {

                                if (
                                    other !== tooltip
                                ) {

                                    other.classList.remove(
                                        "pinned"
                                    );

                                }

                            }
                        );

                    tooltip.classList.toggle(
                        "pinned"
                    );

                }
            );

        }
    );


document.addEventListener(
    "click",
    () => {

        document
            .querySelectorAll(
                ".citation-tooltip.pinned"
            )
            .forEach(
                (tooltip) => {

                    tooltip.classList.remove(
                        "pinned"
                    );

                }
            );

    }
);


/* ==========================================================
   REPORT SEARCH
   ========================================================== */

const searchBox =
    document.getElementById(
        "report-search"
    );


searchBox.addEventListener(
    "input",
    () => {

        const query =
            searchBox.value
                .trim()
                .toLowerCase();

        document
            .querySelectorAll(
                ".report-section"
            )
            .forEach(
                (section) => {

                    if (!query) {

                        section.style.display =
                            "";

                        return;

                    }

                    section.style.display =
                        section.textContent
                            .toLowerCase()
                            .includes(query)
                        ? ""
                        : "none";

                }
            );

    }
);

</script>

</body>

</html>
"""