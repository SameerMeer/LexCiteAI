
import re


# --------------------------------------------------
# PATTERNS
# --------------------------------------------------

ACT_PATTERN = (
    r"(?:"
    r"Digital Personal Data Protection Rules|"
    r"Digital Personal Data Protection Act|"
    r"Information Technology Act|"
    r"DPDP Rules|"
    r"DPDP Act|"
    r"IT Act"
    r")"
    r"(?:,\s*\d{4})?"
)

SECTION_PATTERN = r"\d+[A-Za-z]?"

SECTION_LIST_PATTERN = (
    rf"{SECTION_PATTERN}"
    rf"(?:\s*(?:,|and|&)\s*{SECTION_PATTERN})*"
)

CITATION_UNIT = r"(?:Sections?|Rules?)"


# --------------------------------------------------
# CITATION EXTRACTION
# --------------------------------------------------

def extract_citations(answer):
    """
    Extract legal document names and section/rule numbers.

    Supported examples:

    1. Information Technology Act, 2000, Section 4
    2. Section 4 of the IT Act, 2000
    3. IT Act under Sections 4 and 5
    4. IT Act, Sections 4, 5 and 6
    5. The Information Technology Act recognizes
       electronic records under Sections 4 and 5.
    6. Rule 6 of the DPDP Rules, 2025
    """

    patterns = [

        # Pattern 1:
        # Act name directly followed by section/rule.
        (
            rf"(?P<act>{ACT_PATTERN})"
            rf"[\s,;:\-–—]*"
            rf"(?:(?:under|in|by)\s+)?"
            rf"{CITATION_UNIT}\s+"
            rf"(?P<sections>{SECTION_LIST_PATTERN})"
        ),

        # Pattern 2:
        # Section/rule followed by Act name.
        (
            rf"{CITATION_UNIT}\s+"
            rf"(?P<sections>{SECTION_LIST_PATTERN})"
            rf"\s+of\s+(?:the\s+)?"
            rf"(?P<act>{ACT_PATTERN})"
        ),

        # Pattern 3:
        # Act name followed by descriptive text,
        # then under/in Sections or Rules.
        (
            rf"(?P<act>{ACT_PATTERN})"
            rf"(?:(?![.!?\n]).){{0,180}}?"
            rf"\b(?:under|in)\s+"
            rf"{CITATION_UNIT}\s+"
            rf"(?P<sections>{SECTION_LIST_PATTERN})"
        )
    ]

    citations = []

    for pattern in patterns:

        matches = re.finditer(
            pattern,
            answer,
            flags=re.IGNORECASE
        )

        for match in matches:

            act_name = match.group("act").strip()

            section_numbers = re.findall(
                SECTION_PATTERN,
                match.group("sections")
            )

            for section_number in section_numbers:

                citation = (
                    act_name,
                    section_number
                )

                if citation not in citations:
                    citations.append(citation)

    return citations


# --------------------------------------------------
# ACT NAME NORMALIZATION
# --------------------------------------------------

def normalize_act_name(act_name):
    """
    Normalize full and abbreviated legal document names.
    """

    normalized = re.sub(
        r"[^a-z0-9]",
        "",
        act_name.lower()
    )

    normalized = re.sub(
        r"\d{4}",
        "",
        normalized
    )

    if (
        "informationtechnologyact" in normalized
        or normalized == "itact"
    ):
        return "itact"

    if (
        "digitalpersonaldataprotectionrules" in normalized
        or normalized == "dpdprules"
    ):
        return "dpdprules"

    if (
        "digitalpersonaldataprotectionact" in normalized
        or normalized == "dpdpact"
    ):
        return "dpdpact"

    return normalized


# --------------------------------------------------
# CITATION VALIDATION
# --------------------------------------------------

def validate_answer_citations(answer, sources):
    """
    Validate extracted citations against retrieved legal sources.

    Answers without recognizable citations are invalid.
    Every extracted citation must match a supplied source.
    """

    cited_citations = extract_citations(answer)

    valid_sources = {
        (
            normalize_act_name(source["act"]),
            str(source["section_number"])
        )
        for source in sources
    }

    verified = []
    unverified = []

    for act_name, section_number in cited_citations:

        citation = (
            normalize_act_name(act_name),
            section_number
        )

        if citation in valid_sources:
            verified.append(
                (act_name, section_number)
            )
        else:
            unverified.append(
                (act_name, section_number)
            )

    return {
        "valid": (
            len(cited_citations) > 0
            and len(unverified) == 0
        ),
        "cited_citations": cited_citations,
        "verified_citations": verified,
        "unverified_citations": unverified
    }
