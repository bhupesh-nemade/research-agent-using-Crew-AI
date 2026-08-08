# AI Research Agent

A deterministic, multi-agent research pipeline built with **CrewAI**. Give it a
topic, get back a verified, sourced report — as Markdown, PDF, and DOCX —
with live progress streamed in a Streamlit UI.

Built to be explainable in a technical interview: every step is an explicit
function call, in a fixed order, every time. CrewAI is used for reasoning
(planning, organizing, verifying, writing), not for open-ended tool-calling
decisions.

## Why this project is architected the way it is

The most common mistake in CrewAI demos is letting the LLM decide *when* and
*how many times* to call external tools (search APIs, scrapers, etc.). That
makes behavior non-deterministic, expensive, and hard to demo reliably.

This project splits responsibilities cleanly:

| Layer | Responsibility | Calls external APIs? |
|---|---|---|
| **Agents** (`agents/`) | Reasoning only — plan, organize, verify, write | ❌ Never |
| **Research Service** (`services/research_service.py`) | Deterministic data collection | ✅ Exactly once per source |
| **Tools** (`tools/`) | Thin wrappers around Serper, Wikipedia, arXiv, page-reading, PDF/DOCX generation | Called by the Research Service or the crew orchestrator, never by an agent |
| **Crew orchestrator** (`crews/research_crew.py`) | Decides the fixed order of everything above | — |

No agent in this codebase has any `tools=[...]` populated. Search, scraping,
and file generation are all plain Python, called in a fixed sequence by
`ResearchCrew.run()`.

## Pipeline

```
User Topic
   │
   ▼
Planner Agent            (reasoning only — 4-6 research questions)
   │
   ▼
Research Service         (plain Python — Serper ×1, top 5 pages, Wikipedia ×1, arXiv ×1 if scientific)
   │
   ▼
Researcher Agent         (reasoning only — organizes raw material by question)
   │
   ▼
Verifier Agent           (reasoning only — dedupe, remove noise, confidence score)
   │
   ▼
Writer Agent             (reasoning only — final Markdown report)
   │
   ▼
PDF + DOCX generation    (plain Python — ReportLab + python-docx)
```

## Project structure

```
research-agent/
├── app.py                     # streamlit entrypoint
├── config.py                  # env vars, settings, LLM factory
├── requirements.txt
├── .env.example
│
├── agents/                    # CrewAI Agents — reasoning only, no tools
│   ├── planner.py
│   ├── researcher.py
│   ├── verifier.py
│   └── writer.py
│
├── crews/
│   └── research_crew.py       # deterministic pipeline orchestrator
│
├── tasks/                     # CrewAI Task builders, one per agent
│   ├── planning_task.py
│   ├── research_task.py
│   ├── verification_task.py
│   └── writing_task.py
│
├── tools/                     # plain Python wrappers, called deterministically
│   ├── serper_tool.py
│   ├── wikipedia_tool.py
│   ├── website_reader.py
│   ├── arxiv_tool.py
│   ├── pdf_generator.py
│   └── docx_generator.py
│
├── services/
│   ├── research_service.py    # NOT an agent — deterministic data collection
│   ├── report_formatter.py    # Markdown -> structured sections
│   ├── streaming_service.py   # Streamlit live progress panel
│   ├── logger.py              # JSONL logging per pipeline stage
│   └── schemas.py             # shared Pydantic models
│
├── ui/
│   └── streamlit_ui.py
│
└── outputs/                   # generated PDFs, DOCX files, logs.jsonl
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# then fill in OPENROUTER_API_KEY and SERPER_API_KEY in .env
```

Get keys:
- OpenRouter: https://openrouter.ai/keys
- Serper: https://serper.dev

## Run

```bash
streamlit run app.py
```

Enter a topic (e.g. `Future of Quantum Computing`), click **Research**, and
watch the live activity panel. When it finishes, the full report is shown in
the app with PDF and DOCX download buttons.

## Error handling

- **Serper fails** → retried twice, then the pipeline continues using
  Wikipedia and (if applicable) arXiv only.
- **A page can't be read** → that page is skipped; the rest continue.
- **PDF generation fails** → the Markdown report is still returned and shown.
- Every stage's timing, status, and any error is appended to
  `outputs/logs.jsonl`.

## Determinism guarantees

- Serper is called **exactly once** per research run.
- Each of the top 5 result pages is read **exactly once**.
- Wikipedia is called **exactly once**.
- arXiv is called **exactly once**, and only when the topic is
  scientific/academic (keyword-based check, no LLM call needed for this
  decision).
- No agent has tools attached, so there is no risk of the LLM deciding to
  search again, browse further, or call a tool the pipeline didn't
  explicitly invoke.

## Notes on the "researcher" agent

The spec's Research Service (`services/research_service.py`) does the actual
data collection. The **Researcher Agent** (`agents/researcher.py`) is a
separate reasoning step that takes that raw, unstructured material and
organizes it by research question before verification — it never touches
the network itself.
