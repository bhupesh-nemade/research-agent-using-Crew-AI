"""
services/html_renderer.py

Renders a ReportModel directly to a self-contained, interactive
report.html: sticky table of contents, in-page search, clickable
numbered references, and a small hover "citation icon" after every
finding that shows Title / Domain / URL / Retrieved Date and links to
the original page.

Pure presentation. No LLM calls. Renders straight from the same
ReportModel the PDF/DOCX pipeline uses, so all three outputs always
agree on content.
"""

from __future__ import annotations

import html
from pathlib import Path

from services.schemas import ReportModel


def _esc(text: str) -> str:
    return html.escape(text or "", quote=True)


def _slug(text: str) -> str:
    return "".join(c.lower() if c.isalnum() else "-" for c in text).strip("-")


def _citation_icon(finding_index: int, source_index: int, src) -> str:
    tooltip_id = f"cite-{finding_index}-{source_index}"
    retrieved = src.retrieved_at.strftime("%Y-%m-%d") if src.retrieved_at else "Unknown"
    return f"""
<span class="citation">
  <button class="citation-icon" data-tooltip="{tooltip_id}" aria-label="Show citation">&#9432;<span class="ref-num">[{src.ref_number or '?'}]</span></button>
  <span class="citation-tooltip" id="{tooltip_id}">
    <strong>{_esc(src.title)}</strong>
    <span class="cite-domain">{_esc(src.domain)}</span>
    <a href="{_esc(src.url)}" target="_blank" rel="noopener">{_esc(src.url)}</a>
    <span class="cite-date">Retrieved {retrieved}</span>
  </span>
</span>
""".strip()


def render_html(report: ReportModel, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    sections = []
    toc_items = []

    def add_section(anchor: str, heading: str, body_html: str) -> None:
        toc_items.append(f'<li><a href="#{anchor}" class="toc-link">{_esc(heading)}</a></li>')
        sections.append(
            f'<section id="{anchor}" class="report-section">'
            f'<h2>{_esc(heading)}</h2>{body_html}</section>'
        )

    add_section(
        "executive-summary",
        "Executive Summary",
        f"<p>{_esc(report.executive_summary) or 'Insufficient verified evidence found.'}</p>",
    )
    add_section(
        "research-objectives",
        "Research Objectives",
        f"<p>{_esc(report.research_objectives) or 'Insufficient verified evidence found.'}</p>",
    )

    if report.research_questions:
        rq_html = "<ol>" + "".join(f"<li>{_esc(q)}</li>" for q in report.research_questions) + "</ol>"
    else:
        rq_html = "<p>No research questions were answered.</p>"
    add_section("research-questions", "Research Questions", rq_html)

    add_section(
        "methodology",
        "Methodology",
        f"<p>{_esc(report.methodology) or 'Not specified.'}</p>",
    )

    findings_html = []
    if report.findings:
        for i, finding in enumerate(report.findings, start=1):
            cites = "".join(
                _citation_icon(i, j, src) for j, src in enumerate(finding.sources, start=1)
            )
            confidence_class = f"confidence-{_esc(finding.confidence).lower()}"
            findings_html.append(f"""
<article class="finding" id="finding-{i}">
  <h3>Finding {i}: {_esc(finding.question)}</h3>
  <p class="finding-badge {confidence_class}">Confidence: {_esc(finding.confidence)}</p>
  <p><strong>Finding.</strong> {_esc(finding.finding)} {cites}</p>
  <p><strong>Evidence.</strong> {_esc(finding.evidence)}</p>
  <p><strong>Analysis.</strong> {_esc(finding.analysis)}</p>
</article>
""".strip())
    else:
        findings_html.append("<p>Insufficient verified evidence found.</p>")
    add_section("main-findings", "Main Findings", "\n".join(findings_html))

    if report.key_statistics:
        rows = "".join(
            f"<tr><td>{_esc(s.label)}</td><td>{_esc(s.value)}</td><td>{_esc(s.context)}</td></tr>"
            for s in report.key_statistics
        )
        stats_html = f"""
<table class="data-table">
  <thead><tr><th>Statistic</th><th>Value</th><th>Context</th></tr></thead>
  <tbody>{rows}</tbody>
</table>
"""
    else:
        stats_html = "<p>No verifiable statistics were found in the collected evidence.</p>"
    add_section("key-statistics", "Key Statistics", stats_html)

    add_section("future-outlook", "Future Outlook", f"<p>{_esc(report.future_outlook) or 'Not specified.'}</p>")
    add_section("recommendations", "Recommendations", f"<p>{_esc(report.recommendations) or 'Not specified.'}</p>")
    add_section("limitations", "Limitations", f"<p>{_esc(report.limitations) or 'Not specified.'}</p>")
    add_section("conclusion", "Conclusion", f"<p>{_esc(report.conclusion) or 'Not specified.'}</p>")

    if report.references:
        ref_items = []
        for ref in report.references:
            retrieved = ref.retrieved_at.strftime("%Y-%m-%d") if ref.retrieved_at else "Unknown"
            ref_items.append(f"""
<li class="reference" id="ref-{ref.ref_number}">
  <span class="ref-number">[{ref.ref_number}]</span>
  <span class="ref-body">
    <strong>{_esc(ref.title)}</strong><br>
    <span class="ref-domain">{_esc(ref.domain)}</span><br>
    <a href="{_esc(ref.url)}" target="_blank" rel="noopener">{_esc(ref.url)}</a><br>
    <span class="ref-date">Retrieved {retrieved}</span>
  </span>
</li>
""".strip())
        refs_html = "<ol class=\"reference-list\">" + "\n".join(ref_items) + "</ol>"
    else:
        refs_html = "<p>No verified references were collected.</p>"
    add_section("references", "References", refs_html)

    if report.appendix:
        rows = []
        for entry in report.appendix:
            retrieved = entry.retrieved_at.strftime("%Y-%m-%d") if entry.retrieved_at else "Unknown"
            status_class = "status-success" if entry.status == "Success" else "status-failed"
            rows.append(
                f"<tr><td>{_esc(entry.title)}</td><td>{_esc(entry.domain)}</td>"
                f"<td><a href=\"{_esc(entry.url)}\" target=\"_blank\" rel=\"noopener\">{_esc(entry.url)}</a></td>"
                f"<td class=\"{status_class}\">{_esc(entry.status)}</td>"
                f"<td>{entry.characters}</td><td>{retrieved}</td></tr>"
            )
        appendix_html = f"""
<table class="data-table appendix-table">
  <thead><tr><th>Title</th><th>Domain</th><th>URL</th><th>Status</th><th>Characters</th><th>Retrieved</th></tr></thead>
  <tbody>{''.join(rows)}</tbody>
</table>
"""
    else:
        appendix_html = "<p>No webpages were processed.</p>"
    add_section("appendix", "Appendix", appendix_html)

    html_doc = _PAGE_TEMPLATE.format(
        title=_esc(report.title),
        topic=_esc(report.topic),
        generated=report.generated_at.strftime("%B %d, %Y"),
        toc="\n".join(toc_items),
        sections="\n".join(sections),
    )

    output_path.write_text(html_doc, encoding="utf-8")
    return output_path


_PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
  :root {{
    --navy: #0f3460; --dark: #1a1a2e; --body: #2b2b2b; --muted: #6b6b6b;
    --border: #d9e0ea; --alt: #f2f5fa; --accent: #3f8efc;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif;
    color: var(--body); line-height: 1.6; background: #fff;
  }}
  header.cover {{
    background: linear-gradient(135deg, var(--dark), var(--navy));
    color: #fff; padding: 48px 32px;
  }}
  header.cover h1 {{ margin: 0 0 8px; font-size: 28px; }}
  header.cover p {{ margin: 0; color: #c9d3e0; font-size: 14px; }}
  .layout {{ display: flex; max-width: 1200px; margin: 0 auto; align-items: flex-start; }}
  nav.toc {{
    position: sticky; top: 0; align-self: flex-start; width: 240px; flex-shrink: 0;
    padding: 24px 16px; max-height: 100vh; overflow-y: auto; border-right: 1px solid var(--border);
  }}
  nav.toc input {{
    width: 100%; padding: 8px 10px; border: 1px solid var(--border); border-radius: 6px;
    margin-bottom: 14px; font-size: 13px;
  }}
  nav.toc ul {{ list-style: none; padding: 0; margin: 0; }}
  nav.toc li {{ margin-bottom: 4px; }}
  nav.toc a {{
    text-decoration: none; color: var(--body); font-size: 13.5px; display: block;
    padding: 6px 8px; border-radius: 6px;
  }}
  nav.toc a:hover, nav.toc a.active {{ background: var(--alt); color: var(--navy); font-weight: 600; }}
  main {{ flex: 1; padding: 24px 40px 80px; min-width: 0; }}
  .report-section {{ margin-bottom: 40px; scroll-margin-top: 16px; }}
  .report-section h2 {{
    color: var(--navy); border-bottom: 2px solid var(--border); padding-bottom: 8px; font-size: 20px;
  }}
  .finding {{ border: 1px solid var(--border); border-radius: 10px; padding: 16px 18px; margin-bottom: 16px; }}
  .finding h3 {{ margin-top: 0; font-size: 16px; color: var(--dark); }}
  .finding-badge {{
    display: inline-block; font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 999px;
    margin-bottom: 8px; text-transform: uppercase; letter-spacing: 0.03em;
  }}
  .confidence-high {{ background: #e3f6e8; color: #1c7c3c; }}
  .confidence-medium {{ background: #fff4e0; color: #a3660a; }}
  .confidence-low {{ background: #fdecec; color: #b3261e; }}
  .citation {{ position: relative; display: inline-block; }}
  .citation-icon {{
    border: none; background: var(--alt); color: var(--navy); border-radius: 999px;
    font-size: 11px; padding: 1px 6px; cursor: pointer; margin-left: 2px;
  }}
  .citation-icon .ref-num {{ margin-left: 2px; font-weight: 700; }}
  .citation-tooltip {{
    display: none; position: absolute; z-index: 10; bottom: 130%; left: 0; width: 280px;
    background: var(--dark); color: #fff; padding: 10px 12px; border-radius: 8px; font-size: 12.5px;
  }}
  .citation-tooltip a {{ color: #9ecbff; word-break: break-all; }}
  .citation:hover .citation-tooltip, .citation-tooltip.pinned {{ display: block; }}
  .cite-domain, .cite-date {{ display: block; color: #c9d3e0; margin-top: 2px; }}
  table.data-table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
  table.data-table th, table.data-table td {{ border: 1px solid var(--border); padding: 8px 10px; text-align: left; }}
  table.data-table th {{ background: var(--navy); color: #fff; }}
  table.data-table tbody tr:nth-child(even) {{ background: var(--alt); }}
  .appendix-table td {{ font-size: 12.5px; word-break: break-word; }}
  .status-success {{ color: #1c7c3c; font-weight: 600; }}
  .status-failed {{ color: #b3261e; font-weight: 600; }}
  ol.reference-list {{ list-style: none; padding: 0; margin: 0; }}
  li.reference {{ display: flex; gap: 10px; padding: 10px 0; border-bottom: 1px solid var(--border); font-size: 13.5px; }}
  .ref-number {{ color: var(--navy); font-weight: 700; flex-shrink: 0; }}
  .ref-body a {{ color: var(--accent); word-break: break-all; }}
  mark {{ background: #ffe58a; }}
  @media (max-width: 860px) {{
    .layout {{ flex-direction: column; }}
    nav.toc {{ position: static; width: 100%; max-height: none; border-right: none; border-bottom: 1px solid var(--border); }}
  }}
</style>
</head>
<body>
<header class="cover">
  <h1>{title}</h1>
  <p>Research Topic: {topic} &nbsp;&middot;&nbsp; Generated {generated} &nbsp;&middot;&nbsp; Prepared by AI Research Agent</p>
</header>
<div class="layout">
  <nav class="toc">
    <input type="text" id="report-search" placeholder="Search report...">
    <ul>
      {toc}
    </ul>
  </nav>
  <main>
    {sections}
  </main>
</div>
<script>
  // Sticky TOC active-section highlighting
  const links = Array.from(document.querySelectorAll('.toc-link'));
  const sections = links.map(l => document.querySelector(l.getAttribute('href')));
  function updateActive() {{
    let activeIdx = 0;
    sections.forEach((sec, i) => {{
      if (sec && sec.getBoundingClientRect().top - 80 <= 0) activeIdx = i;
    }});
    links.forEach((l, i) => l.classList.toggle('active', i === activeIdx));
  }}
  document.addEventListener('scroll', updateActive);
  updateActive();

  // Click-to-pin citation tooltips (for touch devices)
  document.querySelectorAll('.citation-icon').forEach(btn => {{
    btn.addEventListener('click', (e) => {{
      e.stopPropagation();
      const tip = document.getElementById(btn.dataset.tooltip);
      document.querySelectorAll('.citation-tooltip.pinned').forEach(t => {{
        if (t !== tip) t.classList.remove('pinned');
      }});
      tip.classList.toggle('pinned');
    }});
  }});
  document.addEventListener('click', () => {{
    document.querySelectorAll('.citation-tooltip.pinned').forEach(t => t.classList.remove('pinned'));
  }});

  // Simple in-page search: highlights matches and scrolls to first hit
  const searchBox = document.getElementById('report-search');
  let marks = [];
  searchBox.addEventListener('input', () => {{
    marks.forEach(m => {{
      const parent = m.parentNode;
      parent.replaceChild(document.createTextNode(m.textContent), m);
      parent.normalize();
    }});
    marks = [];
    const query = searchBox.value.trim();
    if (!query || query.length < 2) return;
    const walker = document.createTreeWalker(document.querySelector('main'), NodeFilter.SHOW_TEXT);
    const targets = [];
    let node;
    while ((node = walker.nextNode())) {{
      if (node.textContent.toLowerCase().includes(query.toLowerCase())) targets.push(node);
    }}
    const re = new RegExp('(' + query.replace(/[.*+?^${{}}()|[\\]\\\\]/g, '\\\\$&') + ')', 'ig');
    targets.forEach(node => {{
      const span = document.createElement('span');
      span.innerHTML = node.textContent.replace(re, '<mark>$1</mark>');
      node.parentNode.replaceChild(span, node);
      span.querySelectorAll('mark').forEach(m => marks.push(m));
    }});
    if (marks.length) marks[0].scrollIntoView({{ behavior: 'smooth', block: 'center' }});
  }});
</script>
</body>
</html>
"""
