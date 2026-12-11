
import sys
from pathlib import Path
from collections import Counter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from legal_library.services.pdf_parser import (
    extract_pdf_pages,
    extract_section_headings
)


pdf_path = (
    PROJECT_ROOT
    / "media"
    / "legal_documents"
    / "A2000-21.pdf"
)

pages = extract_pdf_pages(pdf_path)

sections = extract_section_headings(pages)

print("=" * 80)
print("LEXCITEAI - COMPLETE SECTION INVENTORY")
print("=" * 80)

print("Total PDF pages:", len(pages))
print("Detected sections:", len(sections))

print("\nCOMPLETE SECTION LIST")
print("-" * 80)

for index, section in enumerate(sections, start=1):

    status = (
        "OMITTED"
        if section["is_omitted"]
        else "ACTIVE"
    )

    print(
        f"{index:03d}. "
        f"Section {section['section_number']:<5} | "
        f"{status:<7} | "
        f"Page {section['page_start']:<3} | "
        f"{section['heading']}"
    )


print("\nSECTION STATISTICS")
print("-" * 80)

active_count = sum(
    not section["is_omitted"]
    for section in sections
)

omitted_count = sum(
    section["is_omitted"]
    for section in sections
)

print("Active provisions:", active_count)
print("Omitted provisions:", omitted_count)
print("Total provisions:", len(sections))


print("\nDUPLICATE AUDIT")
print("-" * 80)

counts = Counter(
    section["section_number"]
    for section in sections
)

duplicates = {
    number: count
    for number, count in counts.items()
    if count > 1
}

print(duplicates if duplicates else "No duplicates detected.")


print("\nPAGE-WISE DISTRIBUTION")
print("-" * 80)

page_counts = Counter(
    section["page_start"]
    for section in sections
)

for page_number in sorted(page_counts):

    print(
        f"PDF Page {page_number:02d}: "
        f"{page_counts[page_number]} sections"
    )
