
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from legal_library.services.pdf_parser import (
    extract_pdf_pages,
    extract_full_sections
)


pdf_path = (
    PROJECT_ROOT
    / "media"
    / "legal_documents"
    / "A2000-21.pdf"
)

pages = extract_pdf_pages(pdf_path)

sections = extract_full_sections(pages)


print("=" * 80)
print("LEXCITEAI - COMPLETE SECTION TEXT EXTRACTION")
print("=" * 80)

print("Total extracted sections:", len(sections))


# Inspect selected sections.
test_sections = [
    "1",
    "2",
    "20",
    "43A",
    "66A",
    "87",
    "88",
    "94"
]


for number in test_sections:

    matches = [
        section
        for section in sections
        if section["section_number"] == number
    ]

    if not matches:
        print(f"\nSection {number}: NOT FOUND")
        continue

    section = matches[0]

    print("\n" + "=" * 80)

    print("SECTION:", section["section_number"])
    print("HEADING:", section["heading"])
    print("START PAGE:", section["page_start"])
    print("END PAGE:", section["page_end"])
    print("OMITTED:", section["is_omitted"])
    print("TEXT LENGTH:", len(section["full_text"]))

    print("\nCOMPLETE TEXT PREVIEW:")
    print("-" * 80)

    print(section["full_text"][:1500])

    if len(section["full_text"]) > 1500:
        print("\n[Text preview truncated]")

print("\n" + "=" * 80)
print("EXTRACTION TEST COMPLETED")
print("=" * 80)
