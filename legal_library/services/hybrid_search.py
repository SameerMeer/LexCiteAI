
import re

from legal_library.services.semantic_search import semantic_search
from legal_library.services.fts_search import search_legal_sections
from legal_library.models import LegalSection


STOP_WORDS = {
    "what", "which", "who", "where", "when", "why", "how",
    "does", "do", "did", "is", "are", "was", "were",
    "the", "a", "an", "to", "for", "of", "in", "on",
    "and", "or", "with", "can", "could", "would",
    "should", "explain", "describe", "provide", "tell",
    "me", "about", "under", "according", "please", "section",
    "given", "responsibilities", "responsibility",
    "dpdp", "act", "rules", "2023", "2025"
}


def tokenize(text):
    """Convert text into normalized meaningful terms."""
    return {
        term
        for term in re.findall(r"\w+", text.lower())
        if term not in STOP_WORDS
    }


def normalize_query(question):
    """Normalize natural-language questions for keyword retrieval."""

    query = re.sub(
        r"\b(?:information\s+technology\s+act|it\s+act)\b",
        "",
        question,
        flags=re.IGNORECASE
    )

    terms = re.findall(r"\w+", query.lower())

    return " ".join(
        term for term in terms
        if term not in STOP_WORDS
    )


def heading_relevance(question, heading):
    """
    Measure how closely a section heading matches
    the subject of the question.
    """

    question_terms = tokenize(question)
    heading_terms = tokenize(heading)

    if not question_terms:
        return 0.0

    overlap = question_terms.intersection(heading_terms)

    return len(overlap) / len(question_terms)


def subject_match_bonus(question, heading):
    """Prioritize direct statutory provisions for the requested subject."""

    q = question.lower()
    h = heading.lower()

    bonus = 0.0

    if "data fiduciary" in q:
        if "general obligations of data fiduciary" in h:
            bonus += 0.12
        elif "additional obligations of significant data fiduciary" in h:
            bonus += 0.04

        if "data principal" in h:
            bonus -= 0.05

    return bonus




def find_heading_matches(question):
    """Find sections whose complete heading terms appear in the question."""

    question_terms = tokenize(question)

    if not question_terms:
        return []

    sections = LegalSection.objects.filter(
        is_omitted=False
    ).select_related("document")

    matches = []

    for section in sections:
        heading_terms = tokenize(section.heading)

        if heading_terms and heading_terms.issubset(question_terms):
            matches.append(section)

    return matches


def hybrid_search(question, top_k=5, rrf_k=60):
    """
    Combine semantic retrieval, FTS5 keyword retrieval,
    heading relevance and legal-subject matching.
    """

    # 1. Semantic retrieval
    semantic_results = semantic_search(
        question,
        top_k=top_k * 2
    )

    # 2. Keyword retrieval
    normalized_question = normalize_query(question)

    keyword_results = []

    if normalized_question:
        keyword_results = search_legal_sections(
            normalized_question,
            limit=top_k * 2
        )

    fused_scores = {}
    retrieval_sources = {}

    # 3. Semantic ranking
    for rank, item in enumerate(semantic_results, start=1):
        section_id = item["section"].id

        fused_scores[section_id] = (
            fused_scores.get(section_id, 0.0)
            + 1 / (rrf_k + rank)
            + item["score"] * 0.02
        )

        retrieval_sources.setdefault(
            section_id, []
        ).append("semantic")

    # 4. Keyword ranking
    for rank, item in enumerate(keyword_results, start=1):
        section_id = item[0]

        fused_scores[section_id] = (
            fused_scores.get(section_id, 0.0)
            + 1 / (rrf_k + rank)
        )

        retrieval_sources.setdefault(
            section_id, []
        ).append("keyword")

    # 5. Exact heading matches
    heading_matches = find_heading_matches(question)

    for section in heading_matches:
        section_id = section.id

        fused_scores[section_id] = (
            fused_scores.get(section_id, 0.0) + 0.02
        )

        retrieval_sources.setdefault(
            section_id, []
        ).append("heading")

    # 6. Retrieve section records
    sections = LegalSection.objects.filter(
        id__in=fused_scores.keys(),
        is_omitted=False
    ).select_related("document")

    section_map = {
        section.id: section
        for section in sections
    }

    # 7. Relevance-aware ranking
    for section_id in list(fused_scores):
        section = section_map.get(section_id)

        if not section:
            continue

        heading_score = heading_relevance(
            question,
            section.heading
        )

        subject_bonus = subject_match_bonus(
            question,
            section.heading
        )

        fused_scores[section_id] += (
            heading_score * 0.06
            + subject_bonus
        )

    # 8. Final ranking
    ranked_ids = sorted(
        fused_scores,
        key=fused_scores.get,
        reverse=True
    )[:top_k]

    return [
        {
            "section": section_map[section_id],
            "score": fused_scores[section_id],
            "retrieval_sources": retrieval_sources[section_id]
        }
        for section_id in ranked_ids
        if section_id in section_map
    ]
