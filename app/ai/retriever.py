"""Lightweight local keyword & phrase retriever for RAG context building."""

import re
from dataclasses import dataclass

from app.ai.knowledge_base import TAX_KNOWLEDGE_BASE, KnowledgeEntry

_STOP_WORDS = frozenset(
    {
        "the", "and", "for", "are", "was", "with", "that", "this", "from", "what",
        "how", "does", "can", "will", "about", "into", "your", "have", "please",
        "tell", "explain", "give", "why", "who", "when", "where", "which", "work",
    }
)

_PERSONAL_MARKERS = (
    "my ", "mine", "for me", "am i ", "should i ", "i have ", "my tax", "my calculation",
    "my income", "my deduction", "my regime", "in my ", "can i ", "how can i",
)


@dataclass(frozen=True)
class RetrievalResult:
    """Retrieved knowledge entries, prompt context text, and deduplicated sources."""

    entries: list[KnowledgeEntry]
    context_text: str
    sources: list[dict]
    is_personal_query: bool


def _tokenize(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9()]+", text.lower())
    return {t for t in tokens if len(t) >= 2 and t not in _STOP_WORDS}


def is_personal_question(query: str) -> bool:
    q = f" {query.lower().strip()} "
    return any(marker in q for marker in _PERSONAL_MARKERS)


def retrieve_relevant_knowledge(query: str, top_k: int = 4) -> RetrievalResult:
    """Score verified KB entries against a user question and return top matches."""
    q_lower = query.lower().strip()
    q_tokens = _tokenize(q_lower)

    scored: list[tuple[int, KnowledgeEntry]] = []
    for entry in TAX_KNOWLEDGE_BASE:
        score = 0

        # Exact phrase / keyword boost
        for kw in entry.keywords:
            kw_low = kw.lower()
            if kw_low in q_lower:
                score += 6 if " " in kw_low else 4

        # Section identifier boost (e.g., "80c", "80d", "87a", "24(b)", "115bac")
        section_lower = entry.section.lower()
        for tok in q_tokens:
            if tok in section_lower:
                score += 5
            if tok in entry.title.lower():
                score += 3
            if tok in entry.explanation.lower():
                score += 1

        if score > 0:
            scored.append((score, entry))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    selected = [entry for _, entry in scored[:top_k]]

    # If no verified KB entry matched, instruct the model not to invent tax rules
    if not selected:
        context_text = (
            "No directly matching rule was found in the local verified FY 2025-26 knowledge base. "
            "Inform the user clearly that verified guidance on this specific topic is unavailable "
            "and recommend checking incometax.gov.in or consulting a qualified tax professional."
        )
        return RetrievalResult(
            entries=[],
            context_text=context_text,
            sources=[],
            is_personal_query=is_personal_question(query),
        )

    context_blocks = [entry.format_for_prompt() for entry in selected]
    sources = [entry.to_source_dict() for entry in selected]
    return RetrievalResult(
        entries=selected,
        context_text="\n\n".join(context_blocks),
        sources=sources,
        is_personal_query=is_personal_question(query),
    )
