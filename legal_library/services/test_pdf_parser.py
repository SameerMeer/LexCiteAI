
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from legal_library.services.pdf_parser import (
    extract_pdf_pages,
    extract_section_headings
)


pdf_path = PROJECT_ROOT / "media" / "legal_documents" / "A2000-21.pdf"

pages = extract_pdf_pages(pdf_path)

sections = extract_section_headings(pages)

print("=" * 60)
print("LEXCITEAI - SECTION DETECTION TEST")
print("=" * 60)

print("Total PDF pages:", len(pages))
print("Detected sections:", len(sections))

print("\nFIRST 20 DETECTED SECTIONS")
print("-" * 60)

for section in sections[:20]:
    print(
        f"Section {section['section_number']} | "
        f"{section['heading']} | "
        f"PDF Page {section['page_start']}"
    )

print("\nCHECK IMPORTANT SECTIONS")
print("-" * 60)

for number in ["3A", "6A", "9", "10A", "20", "66B", "67A", "69A", "84B"]:

    matches = [
        section for section in sections
        if section["section_number"] == number
    ]

    print(number, "FOUND" if matches else "NOT FOUND")
