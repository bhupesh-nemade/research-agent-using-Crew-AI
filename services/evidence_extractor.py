"""
services/evidence_extractor.py

Extracts compact evidence from webpages before they are sent to the LLM.

Purpose
-------
Reduce token usage while preserving important information.

This module is deterministic.
It NEVER calls an LLM.
"""

from __future__ import annotations

import re

MAX_FACTS = 12
MIN_SENTENCE_LENGTH = 40


def extract_evidence(text: str) -> str:
    """
    Convert a long webpage into a compact evidence block.

    Strategy

    1. Split into sentences.
    2. Remove duplicates.
    3. Keep informative sentences.
    4. Prioritize statistics.
    5. Limit output.
    """

    if not text:
        return ""

    # Normalize whitespace
    text = re.sub(r"\s+", " ", text)

    # Split sentences
    sentences = re.split(r"(?<=[.!?])\s+", text)

    seen = set()
    facts = []

    # ----------------------------
    # Pass 1
    # Keep sentences with numbers
    # ----------------------------

    for sentence in sentences:

        sentence = sentence.strip()

        if len(sentence) < MIN_SENTENCE_LENGTH:
            continue

        if sentence in seen:
            continue

        if re.search(r"\d", sentence):
            seen.add(sentence)
            facts.append(sentence)

        if len(facts) >= MAX_FACTS:
            break

    # ----------------------------
    # Pass 2
    # Fill remaining slots
    # ----------------------------

    if len(facts) < MAX_FACTS:

        for sentence in sentences:

            sentence = sentence.strip()

            if len(sentence) < MIN_SENTENCE_LENGTH:
                continue

            if sentence in seen:
                continue

            seen.add(sentence)
            facts.append(sentence)

            if len(facts) >= MAX_FACTS:
                break

    return "\n\n".join(facts)