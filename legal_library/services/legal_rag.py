
import re

from legal_library.services.evidence_verifier import verify_claims
from legal_library.services.ollama_service import generate_answer
from legal_library.services.hybrid_search import hybrid_search
from legal_library.models import LegalSection
from legal_library.services.citation_validator import validate_answer_citations


def normalize_section_number(number):
    """
    Normalize subsection references to their parent section.

    Examples:
        8       -> 8
        8(1)    -> 8
        8(5)(a) -> 8
        10(2)   -> 10
    """
    number = str(number).strip()
    match = re.match(r"^(\d+)", number)
    return match.group(1) if match else number


def build_context(sections):
    """Build legal context from retrieved database sections."""
    context_parts = []

    for section in sections:
        context_parts.append(
            f"""
Act: {section.document.title}
Section: {section.section_number}
Heading: {section.heading}

Legal Text:
{section.full_text}
"""
        )

    return "\n\n".join(context_parts)


def validate_sections(sections):
    """Confirm that retrieved sections exist and are not omitted."""
    valid_sections = []

    for section in sections:
        exists = LegalSection.objects.filter(
            id=section.id,
            document_id=section.document_id,
            is_omitted=False
        ).exists()

        if exists:
            valid_sections.append(section)

    return valid_sections


def build_source_metadata(valid_sections):
    """Build citation metadata from database records."""
    return [
        {
            "act": section.document.title,
            "section_number": section.section_number,
            "heading": section.heading,
            "section_id": section.id,
            "citation": (
                f"{section.document.title}, "
                f"Section {section.section_number}"
            )
        }
        for section in valid_sections
    ]


def build_closest_matches(retrieval_results):
    """Build metadata for closest retrieved sections."""
    return [
        {
            "act": item["act"],
            "section_number": item["section"],
            "score": item["score"],
            "retrieval_sources": item["retrieval_sources"]
        }
        for item in retrieval_results
    ]


def build_unsupported_claims(claims):
    """Extract claims that could not be fully supported."""
    return [
        {
            "claim": claim.get("claim"),
            "status": claim.get("status"),
            "reason": claim.get("reason")
        }
        for claim in claims
        if claim.get("status") != "SUPPORTED"
    ]


def answer_legal_question(question, sections):
    """Generate and verify an answer using validated legal evidence."""

    # 1. Validate retrieved sections
    valid_sections = validate_sections(sections)

    if not valid_sections:
        return {
            "success": False,
            "refused": True,
            "refusal_stage": "section_validation",
            "reason": "No valid legal sections were available.",
            "answer": (
                "I could not find sufficient legal sources "
                "to answer this question."
            ),
            "sources": []
        }

    # 2. Generate answer using retrieved legal context
    context = build_context(valid_sections)
    result = generate_answer(question, context)

    if not result.get("success"):
        return {
            "success": False,
            "refused": False,
            "refusal_stage": "answer_generation",
            "reason": result.get(
                "error",
                "The local language model failed to generate an answer."
            ),
            "answer": "",
            "error": result.get("error"),
            "sources": []
        }

    # 3. Build source metadata
    sources = build_source_metadata(valid_sections)

    # 4. Validate all legal citations
    citation_validation = validate_answer_citations(
        result["answer"],
        sources
    )

    if not citation_validation.get("valid"):
        return {
            "success": False,
            "refused": True,
            "refusal_stage": "citation_validation",
            "reason": (
                "The generated answer contained missing or "
                "unverified legal citations."
            ),
            "answer": (
                "The generated answer contained citations that "
                "could not be verified against the retrieved legal "
                "sources. The answer has been withheld."
            ),
            "sources": [],
            "citation_validation": citation_validation
        }

    # 5. Prepare actual legal text for evidence verification
    evidence_sources = [
        {
            "act": section.document.title,
            "section_number": section.section_number,
            "heading": section.heading,
            "full_text": section.full_text
        }
        for section in valid_sections
    ]

    # 6. Verify individual factual claims
    evidence_validation = verify_claims(
        result["answer"],
        evidence_sources
    )

    if not evidence_validation.get("success"):
        return {
            "success": False,
            "refused": True,
            "refusal_stage": "evidence_verification",
            "reason": evidence_validation.get(
                "error",
                "The answer could not be verified against legal evidence."
            ),
            "answer": (
                "The answer could not be verified against the "
                "retrieved legal evidence. It has been withheld."
            ),
            "sources": [],
            "citation_validation": citation_validation,
            "evidence_validation": evidence_validation
        }

    # 7. Require every claim to be supported by available evidence
    claims = evidence_validation.get("claims", [])

    valid_source_pairs = {
        (
            source["act"],
            normalize_section_number(source["section_number"])
        )
        for source in evidence_sources
    }

    def valid_evidence_references(references):
        if not isinstance(references, list) or not references:
            return False

        for item in references:
            if not isinstance(item, dict):
                return False

            pair = (
                item.get("act"),
                normalize_section_number(
                    item.get("section_number", "")
                )
            )

            if pair not in valid_source_pairs:
                return False

        return True

    all_claims_supported = (
        isinstance(claims, list)
        and len(claims) > 0
        and all(
            isinstance(claim, dict)
            and claim.get("status") == "SUPPORTED"
            and valid_evidence_references(
                claim.get("cited_sections")
            )
            and valid_evidence_references(
                claim.get("supporting_sections")
            )
            for claim in claims
        )
    )

    if not all_claims_supported:
        unsupported_claims = build_unsupported_claims(claims)

        return {
            "success": False,
            "refused": True,
            "refusal_stage": "claim_support_validation",
            "reason": (
                "One or more factual claims were unsupported, "
                "uncertain, missing citations, or linked to "
                "unavailable evidence."
            ),
            "answer": (
                "Some claims in the generated answer could not "
                "be fully supported by the retrieved legal text. "
                "The answer has been withheld."
            ),
            "sources": [],
            "citation_validation": citation_validation,
            "evidence_validation": evidence_validation,
            "unsupported_claims": unsupported_claims
        }

    # 8. Return the fully verified answer
    return {
        "success": True,
        "refused": False,
        "refusal_stage": None,
        "reason": None,
        "answer": result["answer"],
        "model": result.get("model"),
        "sources": sources,
        "citation_validation": citation_validation,
        "evidence_validation": evidence_validation,
        "unsupported_claims": []
    }


def answer_question_with_retrieval(question, top_k=5):
    """
    Retrieve legal sections and apply a preliminary
    keyword-evidence gate before answer generation.
    """

    # 1. Hybrid retrieval
    results = hybrid_search(question, top_k=top_k)

    # 2. Extract keyword matches
    keyword_results = [
        item for item in results
        if "keyword" in item["retrieval_sources"]
    ]

    # 3. Build retrieval metadata
    retrieval_metadata = [
        {
            "section": item["section"].section_number,
            "act": item["section"].document.title,
            "score": item["score"],
            "retrieval_sources": item["retrieval_sources"]
        }
        for item in results
    ]

    # 4. Build closest matches
    closest_matches = build_closest_matches(
        retrieval_metadata
    )

    # 5. Refuse if no keyword evidence is retrieved
    if not keyword_results:
        return {
            "success": False,
            "refused": True,
            "refusal_stage": "keyword_retrieval",
            "reason": (
                "No keyword-supported legal provision was found "
                "in the available corpus."
            ),
            "answer": (
                "I could not identify a matching legal provision "
                "in the available sources. The retrieved sections "
                "are shown as closest matches, not supporting evidence."
            ),
            "sources": [],
            "closest_matches": closest_matches,
            "retrieval_results": retrieval_metadata
        }

    # 6. Use keyword-matched sections as evidence candidates
    sections = [
        item["section"]
        for item in keyword_results[:top_k]
    ]

    # 7. Generate and verify answer
    response = answer_legal_question(question, sections)

    # 8. Attach retrieval diagnostics
    response["retrieval_results"] = retrieval_metadata
    response["closest_matches"] = closest_matches

    return response
