
from django.db import connection, transaction
from django.contrib.postgres.search import (
    SearchVector,
    SearchQuery,
    SearchRank,
    SearchHeadline,
)
from django.db.models import F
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


# ============================================================
# 1. DATABASE BACKEND
# ============================================================

def is_sqlite():
    return connection.vendor == "sqlite"


def is_postgresql():
    return connection.vendor == "postgresql"


# ============================================================
# 2. SQLITE FTS5 TABLE
# ============================================================

def create_fts_table():

    if not is_sqlite():
        return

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


# ============================================================
# 3. REBUILD SEARCH INDEX
# ============================================================

def rebuild_fts_index():
    """
    Rebuild the SQLite FTS5 index.

    PostgreSQL performs full-text search directly against
    LegalSection records, so it does not need this FTS5 table.
    """

    from legal_library.models import LegalSection

    if is_postgresql():
        return LegalSection.objects.count()

    if not is_sqlite():
        raise NotImplementedError(
            f"Unsupported database backend: {connection.vendor}"
        )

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
    Schedule index synchronization after the current
    database transaction commits.
    """

    transaction.on_commit(rebuild_fts_index)


# ============================================================
# 4. QUERY NORMALIZATION
# ============================================================

def build_fts_query(query):
    """
    Convert natural-language questions into SQLite FTS5 syntax.
    """

    terms = re.findall(
        r"\w+",
        query.lower(),
        flags=re.UNICODE
    )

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


def build_postgres_query(query):
    """
    Convert natural-language questions into PostgreSQL
    tsquery syntax.

    AND is used between meaningful terms.
    Synonyms are grouped using OR.
    """

    terms = re.findall(
        r"\w+",
        query.lower(),
        flags=re.UNICODE
    )

    processed_terms = []

    for term in terms:

        if term in STOP_WORDS:
            continue

        if term in SYNONYMS:

            alternatives = [term] + SYNONYMS[term]

            expression = "(" + " | ".join(
                alternatives
            ) + ")"

            processed_terms.append(expression)

        else:
            processed_terms.append(term)

    if not processed_terms:
        return ""

    return " & ".join(processed_terms)


# ============================================================
# 5. SQLITE FTS5 SEARCH
# ============================================================

def execute_sqlite_search(fts_query, limit):
    """
    Execute a prepared SQLite FTS5 query.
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


# ============================================================
# 6. POSTGRESQL FULL-TEXT SEARCH
# ============================================================

def execute_postgresql_search(fts_query, limit):
    """
    Execute PostgreSQL full-text search.

    Uses:
    - SearchVector for searchable document content.
    - SearchQuery for query processing.
    - SearchRank for relevance ranking.
    - SearchHeadline for highlighted snippets.
    """

    from legal_library.models import LegalSection

    search_query = SearchQuery(
        fts_query,
        search_type="raw",
        config="english"
    )

    search_vector = SearchVector(
        "section_number",
        "heading",
        "full_text",
        config="english"
    )

    results = (
        LegalSection.objects
        .annotate(
            search_vector=search_vector
        )
        .annotate(
            rank=SearchRank(
                F("search_vector"),
                search_query
            )
        )
        .annotate(
            snippet=SearchHeadline(
                "full_text",
                search_query,
                config="english",
                start_sel="<mark>",
                stop_sel="</mark>",
                max_words=40,
                min_words=15,
            )
        )
        .filter(
            search_vector=search_query
        )
        .order_by("-rank")
        .values_list(
            "id",
            "section_number",
            "heading",
            "snippet"
        )[:limit]
    )

    return list(results)


# ============================================================
# 7. UNIFIED SEARCH INTERFACE
# ============================================================

def search_legal_sections(query, limit=20):
    """
    Search legal sections using the active database backend.

    SQLite:
        FTS5 keyword search.

    PostgreSQL:
        PostgreSQL full-text search.

    Both return:
        (section_id, section_number, heading, snippet)
    """

    if not query or not query.strip():
        return []

    if limit <= 0:
        return []

    try:

        if is_sqlite():

            create_fts_table()

            fts_query = build_fts_query(query)

            if not fts_query:
                return []

            return execute_sqlite_search(
                fts_query,
                limit
            )

        elif is_postgresql():

            fts_query = build_postgres_query(query)

            if not fts_query:
                return []

            return execute_postgresql_search(
                fts_query,
                limit
            )

        else:

            raise NotImplementedError(
                f"Unsupported database backend: {connection.vendor}"
            )

    except Exception:
        # Do not silently hide database or programming errors.
        raise
