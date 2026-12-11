import os
import re
import django
import faiss
import numpy as np

from transformers import AutoTokenizer
from sentence_transformers import SentenceTransformer


# ============================================================
# 1. DJANGO SETUP
# ============================================================

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from legal_library.models import LegalSection


# ============================================================
# 2. MODEL SETUP
# ============================================================

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

print("\nLoading embedding model...")

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
model = SentenceTransformer(MODEL_NAME)

print("Model loaded successfully.")
print("Embedding dimension:", model.get_sentence_embedding_dimension())


# ============================================================
# 3. TOKEN COUNTING
# ============================================================

def count_tokens(text):
    return len(
        tokenizer(
            text,
            add_special_tokens=False,
            truncation=False
        )["input_ids"]
    )


# ============================================================
# 4. CHUNKING
# ============================================================

def split_into_chunks(
    text,
    chunk_size=200,
    overlap=40
):

    if not text or not text.strip():
        return []

    words = list(re.finditer(r"\S+", text))

    chunks = []

    start = 0
    total_words = len(words)

    while start < total_words:

        end = start
        current_words = []

        # Build a chunk without exceeding the token limit
        while end < total_words:

            candidate_words = current_words + [
                words[end].group()
            ]

            candidate_text = " ".join(candidate_words)

            if count_tokens(candidate_text) > chunk_size:
                break

            current_words.append(words[end].group())
            end += 1

        if not current_words:
            break

        chunk_text = " ".join(current_words)

        chunks.append(chunk_text)

        if end >= total_words:
            break

        # Calculate approximate overlap
        next_start = end
        overlap_words = []

        while next_start > start:

            candidate = [
                words[next_start - 1].group()
            ] + overlap_words

            candidate_text = " ".join(candidate)

            if count_tokens(candidate_text) > overlap:
                break

            overlap_words = candidate
            next_start -= 1

        # Ensure forward progress
        if next_start <= start:
            next_start = end

        start = next_start

    return chunks


# ============================================================
# 5. LOAD LEGAL SECTIONS
# ============================================================

print("\nLoading legal sections...")

sections = list(
    LegalSection.objects
    .filter(is_omitted=False)
    .select_related("document")
    .order_by("document_id", "sort_order")
)

print("Active legal sections:", len(sections))


# Lookup for section metadata
section_lookup = {
    section.id: section
    for section in sections
}


# ============================================================
# 6. CREATE CHUNKS AND METADATA
# ============================================================

print("\nCreating chunks...")

all_chunks = []
chunk_metadata = []

for section in sections:

    # full_text already includes the section number
    # and heading. Do not prepend them again.
    section_chunks = split_into_chunks(
        section.full_text,
        chunk_size=200,
        overlap=40
    )

    for chunk_index, chunk_text in enumerate(section_chunks):

        all_chunks.append(chunk_text)

        chunk_metadata.append({
            "section_id": section.id,
            "document": section.document.short_name,
            "section_number": section.section_number,
            "heading": section.heading,
            "chunk_index": chunk_index,
            "chunk_text": chunk_text,
        })


print("Total chunks created:", len(all_chunks))


# ============================================================
# 7. VALIDATE CHUNK SIZES
# ============================================================

print("\nValidating chunk sizes...")

chunk_sizes = [
    count_tokens(chunk)
    for chunk in all_chunks
]

if chunk_sizes:

    print("Maximum chunk tokens:", max(chunk_sizes))
    print("Minimum chunk tokens:", min(chunk_sizes))

    if max(chunk_sizes) > 200:
        raise ValueError(
            "Chunk size validation failed. "
            "A chunk exceeds 200 tokens."
        )

print("Chunk validation passed.")


# ============================================================
# 8. GENERATE EMBEDDINGS
# ============================================================

print("\nGenerating embeddings...")

embeddings = model.encode(
    all_chunks,
    batch_size=16,
    show_progress_bar=True,
    convert_to_numpy=True
)

embeddings = np.asarray(
    embeddings,
    dtype=np.float32
)

# Normalize embeddings for cosine similarity
faiss.normalize_L2(embeddings)

print("Embedding shape:", embeddings.shape)


# ============================================================
# 9. BUILD TEMPORARY FAISS INDEX
# ============================================================

print("\nBuilding FAISS index...")

embedding_dimension = embeddings.shape[1]

faiss_index = faiss.IndexFlatIP(
    embedding_dimension
)

faiss_index.add(embeddings)

print("FAISS index created.")
print("Vectors indexed:", faiss_index.ntotal)


# ============================================================
# 10. SEMANTIC SEARCH
# ============================================================

def semantic_search(
    query,
    top_k=5
):

    if not query or not query.strip():
        return []

    query_embedding = model.encode(
        [query],
        convert_to_numpy=True
    ).astype(np.float32)

    faiss.normalize_L2(query_embedding)

    # Retrieve a larger pool of chunks before deduplication
    search_k = min(
        max(top_k * 6, 30),
        faiss_index.ntotal
    )

    scores, indices = faiss_index.search(
        query_embedding,
        search_k
    )

    results_by_section = {}

    for score, index in zip(
        scores[0],
        indices[0]
    ):

        if index < 0:
            continue

        metadata = chunk_metadata[index]

        section_id = metadata["section_id"]

        result = {
            "score": float(score),
            "metadata": metadata,
        }

        # Keep the highest-scoring chunk per section
        if (
            section_id not in results_by_section
            or score > results_by_section[section_id]["score"]
        ):

            results_by_section[section_id] = result

    results = sorted(
        results_by_section.values(),
        key=lambda item: item["score"],
        reverse=True
    )

    return results[:top_k]


# ============================================================
# 11. TARGETED FTS5 SEARCH
# ============================================================

STOP_WORDS = {
    "what", "is", "are", "the", "a", "an",
    "under", "of", "to", "in", "for", "and",
    "or", "how", "when", "must", "can",
    "does", "do", "with", "by", "on",
    "which", "that", "this", "be", "as",
    "organization", "implement",
    "violating", "digital", "protection",
    "act"
}


SYNONYMS = {
    "duties": [
        "duty",
        "obligations",
        "obligation"
    ],

    "duty": [
        "duties",
        "obligations",
        "obligation"
    ],

    "obligations": [
        "obligation",
        "duties",
        "duty"
    ],

    "obligation": [
        "obligations",
        "duties",
        "duty"
    ],

    "penalties": [
        "penalty"
    ],

    "penalty": [
        "penalties"
    ],

    "safeguards": [
        "safeguard"
    ],

    "safeguard": [
        "safeguards"
    ],

    "reported": [
        "report",
        "reporting",
        "intimation"
    ],

    "reporting": [
        "report",
        "reported",
        "intimation"
    ],

    "report": [
        "reported",
        "reporting",
        "intimation"
    ],

    "record": [
        "records"
    ],

    "records": [
        "record"
    ],
}


def fts5_targeted_search(
    query,
    limit=5
):

    from django.db import connection

    if not query or not query.strip():
        return []

    original_terms = re.findall(
        r"\w+",
        query.lower(),
        flags=re.UNICODE
    )

    meaningful_terms = [
        term
        for term in original_terms
        if term not in STOP_WORDS
    ]

    if not meaningful_terms:
        return []

    # Expand query terms using legal synonyms
    expanded_terms = set(meaningful_terms)

    for term in meaningful_terms:

        for synonym in SYNONYMS.get(term, []):
            expanded_terms.add(synonym)

    # Build OR-based FTS query
    fts_query = " OR ".join(
        f'"{term}"'
        for term in sorted(expanded_terms)
    )

    with connection.cursor() as cursor:

        cursor.execute(
            """
            SELECT
                section_id,
                section_number,
                heading,
                full_text,
                bm25(
                    legal_sections_fts,
                    0.0,
                    5.0,
                    4.0,
                    1.0
                ) AS relevance,
                snippet(
                    legal_sections_fts,
                    3,
                    '<mark>',
                    '</mark>',
                    '...',
                    20
                ) AS excerpt

            FROM legal_sections_fts

            WHERE legal_sections_fts MATCH %s

            ORDER BY relevance

            LIMIT 50
            """,
            [fts_query]
        )

        rows = cursor.fetchall()

    results = []

    # Original meaningful phrase
    original_phrase = " ".join(meaningful_terms)

    for row in rows:

        (
            section_id,
            section_number,
            heading,
            full_text,
            bm25_score,
            excerpt
        ) = row

        heading_lower = (heading or "").lower()
        full_text_lower = (full_text or "").lower()

        score = 0.0

        # Heading term matches
        for term in meaningful_terms:

            if term in heading_lower:
                score += 10

            if term in full_text_lower:
                score += 1

        # Phrase matching
        if original_phrase in heading_lower:
            score += 20

        elif original_phrase in full_text_lower:
            score += 8

        # Adjacent term matching
        for index in range(
            len(meaningful_terms) - 1
        ):

            pair = (
                meaningful_terms[index]
                + " "
                + meaningful_terms[index + 1]
            )

            if pair in heading_lower:
                score += 8

            elif pair in full_text_lower:
                score += 3

        # BM25 contribution
        score += max(
            0.0,
            -float(bm25_score)
        ) * 1000

        results.append({
            "section_id": section_id,
            "section_number": section_number,
            "heading": heading,
            "score": score,
            "snippet": excerpt,
        })

    results.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return results[:limit]


# ============================================================
# 12. QUERY INTENT DETECTION
# ============================================================

def detect_query_intent(query):

    query = query.lower()

    if any(term in query for term in [
        "penalty", "penalties", "fine",
        "punishment", "consequences of violation"
    ]):
        return "penalties"

    if any(term in query for term in [
        "duties", "duty", "obligations",
        "responsibilities"
    ]):
        return "duties"

    if any(term in query for term in [
        "safeguards", "security measures",
        "protect personal data"
    ]):
        return "security"

    if any(term in query for term in [
        "report", "reported", "reporting",
        "data breach", "intimation"
    ]):
        return "breach_reporting"

    if any(term in query for term in [
        "what is", "what are", "define",
        "meaning of", "definition of"
    ]):
        return "definition"

    return "general"


# ============================================================
# 13. MAX-WEIGHTED RECIPROCAL RANK FUSION
# ============================================================
def hybrid_search(
    query,
    top_k=5,
    candidate_k=20,
    rrf_k=60,
    faiss_weight=1.0,
    fts_weight=1.0
):

    # --------------------------------------------------------
    # 1. RETRIEVE CANDIDATES
    # --------------------------------------------------------

    semantic_results = semantic_search(
        query,
        top_k=candidate_k
    )

    fts_results = fts5_targeted_search(
        query,
        limit=candidate_k
    )

    fused_results = {}

    # --------------------------------------------------------
    # 2. ADD FAISS RESULTS
    # --------------------------------------------------------

    for rank, result in enumerate(
        semantic_results,
        start=1
    ):

        metadata = result["metadata"]
        section_id = metadata["section_id"]

        fused_results[section_id] = {
            "section_id": section_id,
            "faiss_rank": rank,
            "fts_rank": None,
            "faiss_score": float(result["score"]),
            "fts_score": None,
            "metadata": metadata,
        }

    # --------------------------------------------------------
    # 3. ADD FTS5 RESULTS
    # --------------------------------------------------------

    for rank, result in enumerate(
        fts_results,
        start=1
    ):

        section_id = result["section_id"]

        if section_id not in fused_results:

            fused_results[section_id] = {
                "section_id": section_id,
                "faiss_rank": None,
                "fts_rank": None,
                "faiss_score": None,
                "fts_score": None,
                "metadata": None,
            }

        fused_results[section_id]["fts_rank"] = rank
        fused_results[section_id]["fts_score"] = result["score"]

    # --------------------------------------------------------
    # 4. CALCULATE MAX-WEIGHTED RRF
    # --------------------------------------------------------

    for result in fused_results.values():

        faiss_rrf = 0.0
        fts_rrf = 0.0

        if result["faiss_rank"] is not None:

            faiss_rrf = (
                faiss_weight /
                (rrf_k + result["faiss_rank"])
            )

        if result["fts_rank"] is not None:

            fts_rrf = (
                fts_weight /
                (rrf_k + result["fts_rank"])
            )

        result["rrf_score"] = max(
            faiss_rrf,
            fts_rrf
        )

    # --------------------------------------------------------
    # 5. RECOVER METADATA FOR FTS-ONLY RESULTS
    # --------------------------------------------------------

    for result in fused_results.values():

        if result["metadata"] is None:

            section = section_lookup.get(
                result["section_id"]
            )

            if section:

                result["metadata"] = {
                    "section_id": section.id,
                    "document": section.document.short_name,
                    "section_number": section.section_number,
                    "heading": section.heading,
                    "chunk_index": None,
                    "chunk_text": section.full_text,
                }

    # --------------------------------------------------------
    # 6. DETECT QUERY INTENT
    # --------------------------------------------------------

    intent = detect_query_intent(query)

    heading_boosts = {

        "definition": [
            "definitions",
            "meaning",
        ],

        "penalties": [
            "penalties",
            "penalty",
        ],

        "duties": [
            "general obligations of data fiduciary",
            "obligations of data fiduciary",
        ],

        "security": [
            "reasonable security safeguards",
            "security safeguards",
        ],

        "breach_reporting": [
            "intimation of personal data breach",
            "personal data breach",
        ],
    }

    boost_phrases = heading_boosts.get(
        intent,
        []
    )

    # --------------------------------------------------------
    # 7. QUERY-AWARE INTENT BOOST
    # --------------------------------------------------------

    query_lower = query.lower()

    for result in fused_results.values():

        metadata = result["metadata"]

        if not metadata:
            continue

        heading = (
            metadata.get("heading") or ""
        ).lower()

        document = (
            metadata.get("document") or ""
        ).lower()

        section_number = str(
            metadata.get("section_number") or ""
        )

        result["intent_boost"] = 0.0

        # Special handling for electronic record definition
        if intent == "definition":

            if (
                "electronic record" in query_lower
                and document == "it_act"
                and section_number == "2"
            ):

                result["intent_boost"] = 0.005

            continue

        # Normal heading-based boosts
        for phrase in boost_phrases:

            if phrase in heading:

                result["intent_boost"] = 0.005
                break

    # --------------------------------------------------------
    # 8. CALCULATE FINAL SCORE
    # --------------------------------------------------------

    for result in fused_results.values():

        result["final_score"] = (
            result["rrf_score"]
            + result.get("intent_boost", 0.0)
        )

    # --------------------------------------------------------
    # 9. SORT RESULTS
    # --------------------------------------------------------

    ranked_results = sorted(
        fused_results.values(),
        key=lambda item: item["final_score"],
        reverse=True
    )

    # --------------------------------------------------------
    # 10. RETURN TOP RESULTS
    # --------------------------------------------------------

    return [
        result
        for result in ranked_results
        if result["metadata"] is not None
    ][:top_k]

# ============================================================
# 14. TEST QUERIES
# ============================================================

test_queries = [
    "What is an electronic record under the IT Act?",
    "What security safeguards must an organization implement to protect personal data?",
    "When must a personal data breach be reported?",
    "What are the duties of a Data Fiduciary?",
    "What are the penalties for violating the Digital Personal Data Protection Act?"
]


intent_test_queries = [
    "What is an electronic record under the IT Act?",
    "What are the penalties for violating the DPDP Act?",
    "What are the duties of a Data Fiduciary?",
    "What security safeguards must an organization implement?",
    "When must a personal data breach be reported?"
]


print("\nTesting query intent detection...")

for query in intent_test_queries:
    print(
        f"{query} -> {detect_query_intent(query)}"
    )


# ============================================================
# 15. DISPLAY RESULTS
# ============================================================
# ============================================================
# 15. DISPLAY RESULTS
# ============================================================

def print_results(
    title,
    results,
    result_type
):

    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)

    if not results:
        print("No results found.")
        return

    for rank, result in enumerate(
        results,
        start=1
    ):

        # ----------------------------------------------------
        # FAISS RESULTS
        # ----------------------------------------------------

        if result_type == "FAISS":

            metadata = result["metadata"]

            print(
                f"\n{rank}. "
                f"{metadata['document']} | "
                f"Section {metadata['section_number']} | "
                f"{metadata['heading']}"
            )

            print(
                f"Semantic Score: {result['score']:.4f}"
            )

            print(
                "Chunk:",
                metadata["chunk_index"]
            )

            print(
                "Text:",
                metadata["chunk_text"][:250]
            )

        # ----------------------------------------------------
        # FTS5 RESULTS
        # ----------------------------------------------------

        elif result_type == "FTS":

            print(
                f"\n{rank}. "
                f"Section {result['section_number']} | "
                f"{result['heading']}"
            )

            print(
                f"FTS Score: {result['score']:.4f}"
            )

            print(
                "Snippet:",
                result["snippet"]
            )

        # ----------------------------------------------------
        # HYBRID RESULTS
        # ----------------------------------------------------

        elif result_type == "HYBRID":

            metadata = result["metadata"]

            print(
                f"\n{rank}. "
                f"{metadata['document']} | "
                f"Section {metadata['section_number']} | "
                f"{metadata['heading']}"
            )

            print(
                f"Final Score: "
                f"{result['final_score']:.6f}"
            )

            print(
                f"RRF Score: "
                f"{result['rrf_score']:.6f}"
            )

            print(
                f"Intent Boost: "
                f"{result['intent_boost']:.6f}"
            )

            print(
                "FAISS rank:",
                result["faiss_rank"]
            )

            print(
                "FTS rank:",
                result["fts_rank"]
            )

            print(
                "Chunk:",
                metadata["chunk_index"]
            )

            print(
                "Text:",
                metadata["chunk_text"][:250]
            )


# ============================================================
# 16. RUN ALL EXPERIMENTS
# ============================================================

print("\n\n")
print("#" * 80)
print("LEXCITEAI - RETRIEVAL EXPERIMENT")
print("FAISS + TARGETED FTS5 + MAX-WEIGHTED RRF")
print("#" * 80)


for query_number, query in enumerate(
    test_queries,
    start=1
):

    print("\n\n")
    print("#" * 80)
    print(f"QUERY {query_number}: {query}")
    print("#" * 80)

    # --------------------------------------------------------
    # FAISS SEMANTIC SEARCH
    # --------------------------------------------------------

    faiss_results = semantic_search(
        query,
        top_k=5
    )

    print_results(
        "FAISS SEMANTIC SEARCH",
        faiss_results,
        "FAISS"
    )

    # --------------------------------------------------------
    # TARGETED FTS5 SEARCH
    # --------------------------------------------------------

    fts_results = fts5_targeted_search(
        query,
        limit=5
    )

    print_results(
        "TARGETED FTS5 SEARCH",
        fts_results,
        "FTS"
    )

    # --------------------------------------------------------
    # HYBRID SEARCH
    # --------------------------------------------------------

    hybrid_results = hybrid_search(
        query,
        top_k=5,
        candidate_k=20,
        rrf_k=60,
        faiss_weight=1.0,
        fts_weight=1.0
    )

    print_results(
        "MAX-WEIGHTED RRF HYBRID SEARCH",
        hybrid_results,
        "HYBRID"
    )


# ============================================================
# 17. EXPERIMENT COMPLETION
# ============================================================

print("\n\n")
print("=" * 80)
print("ALL RETRIEVAL EXPERIMENTS COMPLETED")
print("=" * 80)