
from legal_library.services.fts_search import search_legal_sections

queries = [
    "Data Fiduciary",
    "consent",
    "sensitive personal data",
]

for query in queries:

    print("\nQUERY:", query)

    results = search_legal_sections(query, limit=10)

    for result in results:
        print(
            "ID:", result[0],
            "| SECTION:", result[1],
            "| HEADING:", result[2]
        )

    print("TOTAL RESULTS:", len(results))
