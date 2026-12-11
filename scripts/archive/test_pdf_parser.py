
import sys
from pathlib import Path
from collections import Counter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from legal_library.services.pdf_parser import (
    extract_pdf_pages,
    extract_section_headings
)


# --------------------------------------------------
# 1. EXTRACT PDF PAGES
# --------------------------------------------------

pdf_path = PROJECT_ROOT / "media" / "legal_documents" / "A2000-21.pdf"

pages = extract_pdf_pages(pdf_path)

print("=" * 60)
print("LEXCITEAI - SECTION DETECTION TEST")
print("=" * 60)

print("Total PDF pages:", len(pages))


# --------------------------------------------------
# 2. DETECT SECTIONS
# --------------------------------------------------

sections = extract_section_headings(pages)

print("Detected sections:", len(sections))


# --------------------------------------------------
# 3. DISPLAY FIRST 20 SECTIONS
# --------------------------------------------------

print("\nFIRST 20 DETECTED SECTIONS")
print("-" * 60)

for section in sections[:20]:
    print(
        f"Section {section['section_number']} | "
        f"{section['heading']} | "
        f"Page {section['page_start']}"
    )


# --------------------------------------------------
# 4. OMITTED SECTION AUDIT
# --------------------------------------------------

print("\nOMITTED SECTION AUDIT")
print("-" * 60)

for section in sections:

    if section["is_omitted"]:
        print(
            f"Section {section['section_number']} | "
            f"{section['heading']} | "
            f"Page {section['page_start']}"
        )


# --------------------------------------------------
# 5. SECTION BOUNDARY VALIDATION
# --------------------------------------------------

print("\nSECTION BOUNDARY VALIDATION")
print("-" * 60)

check_numbers = [
    "20", "21", "52B", "52C",
    "52D", "54", "55", "56", "57"
]

for number in check_numbers:

    matches = [
        section for section in sections
        if section["section_number"] == number
    ]

    if matches:

        section = matches[0]

        status = (
            "OMITTED" if section["is_omitted"]
            else "ACTIVE"
        )

        print(
            f"Section {number}: {status} | "
            f"{section['heading']}"
        )

    else:
        print(f"Section {number}: NOT DETECTED")


# --------------------------------------------------
# 6. DUPLICATE SECTION NUMBERS
# --------------------------------------------------

print("\nDUPLICATE SECTION NUMBERS")
print("-" * 60)

counts = Counter(
    section["section_number"]
    for section in sections
)

duplicates = {
    number: count
    for number, count in counts.items()
    if count > 1
}

print(
    duplicates
    if duplicates
    else "No duplicates detected."
)
