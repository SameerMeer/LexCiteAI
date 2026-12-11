
from django.db import connection, transaction
import re


# Words that usually do not contribute useful legal search meaning.
STOP_WORDS = {
    "what", "are", "is", "the", "a", "an",
    "of", "under", "in", "on", "for", "to",
    "and", "or", "by", "with", "about",
    "explain", "describe", "tell", "me",
    "does", "do", "can", "could", "should",
    "would", "please", "how", "why",
    "act", "rules", "2023", "2025", "2000",
    "dpdp", "it",
}


# Map common question language to statutory terminology.
SYNONYMS = {
    "responsibilities": ["obligations", "duties"],
    "responsibility": ["obligation", "duty"],
    "responsible": ["obligations"],
    "requirements": ["obligations"],
    "required": ["obligations"],
    "must": ["shall"],
    "rights": ["right"],
    "penalties": ["penalty"],
}


def create_fts_table():
    with connection.cursor() as cursor:
        cursor.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS legal_sections_fts
            USING fts5(
                section_id UNINDEXED,
                section_number,
                heading,
                full_text,
                tokenize='unicode61'
            )
        """)


def rebuild_fts_index():
    """
    Rebuild the complete FTS5 index from LegalSection records.
    """

    from legal_library.models import LegalSection

    create_fts_table()

    sections = LegalSection.objects.all().iterator()

    count = 0

    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM legal_sections_fts")

        for section in sections:
            cursor.execute(
                """
                INSERT INTO legal_sections_fts (
                    section_id,
                    section_number,
                    heading,
                    full_text
                )
                VALUES (%s, %s, %s, %s)
                """,
                [
                    section.id,
                    section.section_number,
                    section.heading,
                    section.full_text,
                ]
            )

            count += 1

    return count


def schedule_fts_rebuild():
    """
    Schedule one FTS5 rebuild after the current transaction commits.
    """

    transaction.on_commit(rebuild_fts_index)


def build_fts_query(query):
    """
    Convert natural-language questions into a focused FTS5 query.
    """

    terms = re.findall(r"\w+", query.lower(), flags=re.UNICODE)

    processed_terms = []

    for term in terms:

        if term in STOP_WORDS:
            continue

        if term in SYNONYMS:
            alternatives = [term] + SYNONYMS[term]

            expression = "(" + " OR ".join(
                f'"{word}"' for word in alternatives
            ) + ")"

            processed_terms.append(expression)

        else:
            processed_terms.append(f'"{term}"')

    if not processed_terms:
        return ""

    return " AND ".join(processed_terms)


def execute_fts_search(fts_query, limit):
    """
    Execute a prepared FTS5 query.
    """

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                section_id,
                section_number,
                heading,
                snippet(
                    legal_sections_fts,
                    3,
                    '<mark>',
                    '</mark>',
                    '...',
                    40
                )
            FROM legal_sections_fts
            WHERE legal_sections_fts MATCH %s
            ORDER BY rank
            LIMIT %s
            """,
            [fts_query, limit]
        )

        return cursor.fetchall()


def search_legal_sections(query, limit=20):
    """
    Search legal sections using normalized FTS5 queries.
    """

    create_fts_table()

    if not query or not query.strip():
        return []

    fts_query = build_fts_query(query)

    if not fts_query:
        return []

    try:
        return execute_fts_search(fts_query, limit)

    except Exception:
        # Do not silently convert database or programming errors
        # into successful empty search results.
        raise
