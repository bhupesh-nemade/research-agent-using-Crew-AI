"""
tasks/verification_task.py

Creates the claim-level verification task.

The Verifier receives:

1. Organized findings produced by the Researcher.
2. The ORIGINAL evidence packages produced by Python.
3. The valid Python-assigned Source IDs.

The Verifier NEVER performs research.
The Verifier NEVER searches the web.

The Verifier validates claims against the original evidence.
"""

from __future__ import annotations

from crewai import Agent, Task

from services.schemas import (
    OrganizedFindingsOutput,
    VerifiedFindingsOutput,
)


def build_verification_task(
    agent: Agent,
    organized_findings: OrganizedFindingsOutput,
    source_evidence_by_id: dict[str, str],
) -> Task:
    """
    Build the verification task.

    source_evidence_by_id is controlled by Python.

    Example:

        {
            "P1": "...original evidence...",
            "P2": "...original evidence...",
        }

    The LLM must never create Source IDs.
    """

    # ==========================================================
    # VALID SOURCE IDs
    # ==========================================================

    valid_source_ids = set(
        source_evidence_by_id.keys()
    )

    valid_source_ids_text = (
        ", ".join(
            sorted(
                valid_source_ids,
                key=lambda value: int(
                    value[1:]
                )
                if value.startswith("P")
                and value[1:].isdigit()
                else 999999,
            )
        )
    )

    # ==========================================================
    # BUILD VERIFICATION MATERIAL
    # ==========================================================

    findings_blocks: list[str] = []

    for index, finding in enumerate(
        organized_findings.findings,
        start=1,
    ):

        researcher_source_ids = []

        for source_id in finding.source_ids:

            normalized = (
                str(source_id)
                .strip()
                .upper()
            )

            # --------------------------------------------------
            # Only allow IDs that Python actually assigned.
            # --------------------------------------------------

            if (
                normalized
                in valid_source_ids
                and normalized
                not in researcher_source_ids
            ):

                researcher_source_ids.append(
                    normalized
                )

        # ------------------------------------------------------
        # Retrieve ORIGINAL evidence.
        # ------------------------------------------------------

        original_evidence_blocks = []

        for source_id in researcher_source_ids:

            original_evidence = (
                source_evidence_by_id.get(
                    source_id,
                    "",
                )
            )

            if not original_evidence:
                continue

            original_evidence_blocks.append(
                f"""
======================================================================
ORIGINAL SOURCE {source_id}
======================================================================

{original_evidence}
"""
            )

        original_evidence_text = (
            "\n".join(
                original_evidence_blocks
            )
            if original_evidence_blocks
            else
            "NO ORIGINAL SOURCE EVIDENCE AVAILABLE."
        )

        findings_blocks.append(
            f"""
######################################################################
RESEARCH FINDING {index}
######################################################################

RESEARCH QUESTION:
{finding.research_question}

RESEARCHER SUMMARY:
{finding.summary}

RESEARCHER EVIDENCE:
{finding.evidence}

RESEARCHER SOURCE IDS:
{", ".join(researcher_source_ids)
 if researcher_source_ids
 else "NONE"}

----------------------------------------------------------------------
ORIGINAL SOURCE EVIDENCE
----------------------------------------------------------------------

{original_evidence_text}
"""
        )

    findings_text = (
        "\n".join(
            findings_blocks
        )
        if findings_blocks
        else
        "NO ORGANIZED FINDINGS WERE PRODUCED."
    )

    # ==========================================================
    # TASK
    # ==========================================================

    return Task(
        agent=agent,

        output_pydantic=VerifiedFindingsOutput,

        description=f"""
You are the Research Verification Agent.

Your job is to verify Researcher findings against the
ORIGINAL SOURCE EVIDENCE supplied below.

You are NOT a researcher.

You MUST NOT search the web.

You MUST NOT use your prior knowledge.

You MUST NOT infer facts that are not supported by the
original evidence.

======================================================================
VALID PYTHON-ASSIGNED SOURCE IDS
======================================================================

{valid_source_ids_text or "NONE"}

These are the ONLY Source IDs that may appear in your output.

You MUST NEVER create a new Source ID.

You MUST NEVER modify a Source ID.

You MUST NEVER convert a URL, title, domain, or reference number
into a Source ID.

======================================================================
RESEARCH FINDINGS TO VERIFY
======================================================================

{findings_text}

======================================================================
VERIFICATION PROCESS
======================================================================

For EACH Researcher finding:

STEP 1
Read the Researcher summary.

STEP 2
Read the Researcher evidence.

STEP 3
Identify the Source IDs claimed by the Researcher.

STEP 4
Locate the corresponding ORIGINAL SOURCE EVIDENCE.

STEP 5
Compare the Researcher claim against the ORIGINAL SOURCE
EVIDENCE.

STEP 6
Determine whether the original evidence actually supports
the claim.

STEP 7
Return a verification status.

======================================================================
VERIFICATION STATUS
======================================================================

SUPPORTED

Use when the original source evidence directly supports the
finding.

PARTIALLY_SUPPORTED

Use when the original evidence supports only part of the
finding, or the wording is broader/stronger than the evidence.

CONTRADICTED

Use when the original evidence directly conflicts with the
finding.

INSUFFICIENT_EVIDENCE

Use when the supplied original evidence does not contain
enough information to establish the finding.

======================================================================
SOURCE ID RULE
======================================================================

Source IDs are owned by Python.

The only valid Source IDs are:

{valid_source_ids_text or "NONE"}

The output source_ids MUST be a subset of those IDs.

Example:

If valid IDs are:

P1, P2, P3, P4

then these are valid:

["P1"]

["P1", "P3"]

["P2", "P4"]

These are invalid:

["P5"]

["P10"]

["https://example.com"]

["Source 1"]

If a Researcher supplied an invalid Source ID, ignore it.

Do NOT replace it with a guessed Source ID.

======================================================================
EVIDENCE RULE
======================================================================

The ORIGINAL SOURCE EVIDENCE is the authoritative evidence.

The Researcher's summary is NOT authoritative.

The Researcher's evidence is NOT authoritative.

If the Researcher says:

"Source P1 proves X"

but the original P1 evidence does not support X:

DO NOT mark the finding as SUPPORTED.

Use the appropriate verification status.

======================================================================
NO KNOWLEDGE OUTSIDE THE SOURCES
======================================================================

Do NOT use:

- prior knowledge
- general knowledge
- internet knowledge
- assumptions
- unstated context
- information from other sources
- information from your training data

The supplied original evidence is the ONLY factual basis
for verification.

======================================================================
CLAIM PRESERVATION
======================================================================

Do not strengthen a claim.

Do not introduce new statistics.

Do not introduce new dates.

Do not introduce new company names.

Do not introduce new product names.

Do not introduce facts absent from the original evidence.

If a claim is too strong, downgrade it or mark it
PARTIALLY_SUPPORTED.

======================================================================
DUPLICATES AND IRRELEVANT CONTENT
======================================================================

Remove:

- duplicate findings
- irrelevant findings
- advertisements
- cookie notices
- navigation text
- unrelated webpage content

Do not remove a finding merely because it has one source.

A single source can support a finding if the evidence is clear.

======================================================================
CONFIDENCE
======================================================================

Assign exactly one:

High
Medium
Low

HIGH:

- direct evidence
- clear support
- relevant source
- no material contradiction

MEDIUM:

- reasonable evidence
- limited source support
- minor uncertainty

LOW:

- weak evidence
- incomplete evidence
- major uncertainty
- insufficient evidence

Important:

Confidence does NOT override verification status.

For example:

A finding can be:

verification_status = "INSUFFICIENT_EVIDENCE"

confidence = "Low"

======================================================================
OUTPUT RULES
======================================================================

Return NO MORE findings than the number of findings provided.

Each output finding MUST contain:

research_question
finding
evidence
analysis
confidence
verification_status
source_ids

The research_question should exactly match the Researcher's
research question.

Keep finding under 2 sentences.

Keep evidence under 2 sentences.

Keep analysis under 2 sentences.

Do NOT output URLs.

Do NOT output source titles.

Do NOT output domains.

Do NOT output markdown.

Do NOT output explanations outside the structured output.

Do NOT output notes.

Do NOT output comments.

Do NOT output introductions.

Do NOT output conclusions.

Do NOT output recommendations.

Do NOT output planning text.

Do NOT output chain-of-thought.

Return ONLY a valid VerifiedFindingsOutput object.
""",

        expected_output="""
A valid VerifiedFindingsOutput object.

Each finding contains:

- research_question
- finding
- evidence
- analysis
- confidence
- verification_status
- source_ids

Return structured output only.
""",
    )