import sys
from pathlib import Path

# Add the project root to Python's import path.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
from legal_library.services.pdf_parser import (
    extract_pdf_pages,
    extract_full_sections
)

from pathlib import Path
from collections import Counter
import re


# --------------------------------------------------
# 1. LOAD PDF
# --------------------------------------------------

PDF_PATH = Path(
    "media/legal_documents/A2000-21.pdf"
)

pages = extract_pdf_pages(PDF_PATH)

sections = extract_full_sections(pages)


# --------------------------------------------------
# 2. BASIC COUNTS
# --------------------------------------------------

print("=" * 65)
print("LEXCITEAI - PARSER QUALITY VALIDATION")
print("=" * 65)

print("\nTOTAL SECTIONS:", len(sections))

active = [
    section for section in sections
    if not section["is_omitted"]
]

omitted = [
    section for section in sections
    if section["is_omitted"]
]

print("ACTIVE SECTIONS:", len(active))
print("OMITTED SECTIONS:", len(omitted))


# --------------------------------------------------
# 3. REQUIRED FIELD VALIDATION
# --------------------------------------------------

missing_fields = []

for section in sections:

    required_fields = [
        "section_number",
        "heading",
        "full_text",
        "page_start",
        "page_end",
        "is_omitted"
    ]

    for field in required_fields:

        if field not in section or section[field] is None:
            missing_fields.append(
                (section.get("section_number"), field)
            )

print("\nMISSING REQUIRED FIELDS:", len(missing_fields))

for issue in missing_fields:
    print("  ", issue)


# --------------------------------------------------
# 4. EMPTY TEXT VALIDATION
# --------------------------------------------------

empty_active = [
    section["section_number"]
    for section in active
    if not section["full_text"].strip()
]

print("EMPTY ACTIVE SECTIONS:", len(empty_active))

for number in empty_active:
    print("  Section", number)


# --------------------------------------------------
# 5. DUPLICATE SECTION VALIDATION
# --------------------------------------------------

numbers = [
    section["section_number"]
    for section in sections
]

counts = Counter(numbers)

duplicates = [
    number
    for number, count in counts.items()
    if count > 1
]

print("DUPLICATE SECTION NUMBERS:", len(duplicates))

for number in duplicates:
    print("  Section", number)


# --------------------------------------------------
# 6. PAGE NUMBER VALIDATION
# --------------------------------------------------

invalid_pages = []

for section in sections:

    start = section["page_start"]
    end = section["page_end"]

    if start < 1 or end < start or end > len(pages):
        invalid_pages.append(
            (section["section_number"], start, end)
        )

print("INVALID PAGE RANGES:", len(invalid_pages))

for issue in invalid_pages:
    print("  ", issue)


# --------------------------------------------------
# 7. NEXT SECTION LEAKAGE CHECK
# --------------------------------------------------

leakage = []

for index, section in enumerate(sections[:-1]):

    next_section = sections[index + 1]

    next_number = next_section["section_number"]

    pattern = re.compile(
        rf"^\s*(?:\d+(?=\s*\[)\s*)?\[?"
        rf"{re.escape(next_number)}\.\s+",
        re.MULTILINE
    )

    # A later section's heading should not appear
    # as a new top-level provision in this section.
    matches = pattern.findall(section["full_text"])

    if matches:
        leakage.append(
            (section["section_number"], next_number)
        )

print("POSSIBLE SECTION LEAKAGE:", len(leakage))

for issue in leakage:
    print(
        f"  Section {issue[0]} may contain Section {issue[1]}"
    )


# --------------------------------------------------
# 8. FINAL STATUS
# --------------------------------------------------

print("\n" + "=" * 65)

if not any([
    missing_fields,
    empty_active,
    duplicates,
    invalid_pages,
    leakage
]):
    print("RESULT: ALL VALIDATION CHECKS PASSED")
else:
    print("RESULT: ISSUES FOUND - REVIEW REQUIRED")

print("=" * 65)