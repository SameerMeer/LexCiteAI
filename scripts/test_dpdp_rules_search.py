from legal_library.services.fts_search import search_legal_sections

queries = [
    "reasonable security safeguards",
    "personal data breach",
    "retention period",
    "Consent Manager",
    "Significant Data Fiduciary",
]

for query in queries:

    print("\n" + "=" * 65)
    print("QUERY:", query)
    print("=" * 65)

    results = search_legal_sections(query, limit=10)

    for result in results:
        print(
            "ID:", result[0],
            "| SECTION:", result[1],
            "| HEADING:", result[2]
        )

    print("TOTAL RESULTS:", len(results))