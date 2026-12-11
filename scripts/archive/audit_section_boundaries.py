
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
print("LEXCITEAI - SECTION BOUNDARY AUDIT")
print("=" * 80)


# Check for missing text.
empty_sections = [
    section
    for section in sections
    if not section["full_text"].strip()
]

print("\nEMPTY SECTION CHECK")
print("-" * 80)

print("Empty sections:", len(empty_sections))

for section in empty_sections:
    print("Section:", section["section_number"])


# Inspect the endings of selected sections.
test_numbers = ["2", "43A", "87", "88"]

for number in test_numbers:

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
    print("SECTION:", number)
    print("HEADING:", section["heading"])
    print("START PAGE:", section["page_start"])
    print("END PAGE:", section["page_end"])

    print("\nLAST 600 CHARACTERS")
    print("-" * 80)

    print(section["full_text"][-600:])


# Check the first text of the next section.
print("\n" + "=" * 80)
print("SECTION START COMPARISON")
print("=" * 80)

for number in test_numbers:

    index = next(
        (
            i for i, section in enumerate(sections)
            if section["section_number"] == number
        ),
        None
    )

    if index is None:
        continue

    print("\nCurrent section:", number)

    if index + 1 < len(sections):

        next_section = sections[index + 1]

        print(
            "Next section:",
            next_section["section_number"]
        )

        print(
            "Next section heading:",
            next_section["heading"]
        )

        print(
            "Next section first line:",
            next_section["full_text"].splitlines()[0]
        )


print("\n" + "=" * 80)
print("BOUNDARY AUDIT COMPLETED")
print("=" * 80)
